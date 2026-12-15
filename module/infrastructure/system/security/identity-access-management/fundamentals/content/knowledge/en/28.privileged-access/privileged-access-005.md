# Just-Enough Administration

## 1. What Is "Just-Enough" Administration?

**Just-enough administration**, abbreviated **JEA**, is the practice of restricting administrative capabilities to the exact operations needed to complete a task. An operator does not receive a full-privilege administrative session merely because their job includes a step requiring privilege.

For example, an on-call operations staff member needs to restart a payment-processing service. If granted administrative permissions over the entire server, they could also read secrets, modify accounts, alter security configurations, or stop unrelated services. JEA aims to allow only the operation "restart the specified service," with controlled resources, parameters, and conditions.

JEA is a way of applying the principle of least privilege in administrative work. This name is also used for specific product administration mechanisms; configuration details depend on the platform. This lesson focuses on design principles, boundaries that must be enforced, and how to test whether an administrative flow is truly "just enough."

A useful permission description does not stop at "allowed to be admin," but must answer:

- Who can request the operation?
- Which operations are allowed on which resources?
- Which parameters and conditions are accepted?
- Under which identity does the operation run, and what permissions does that identity hold?
- How does the system record, monitor, and terminate access?

## 2. Distinguishing JEA, JIT, Least Privilege, and PAM

These concepts can be combined, yet each addresses a different aspect.

| Concept | Core question | Example |
|---|---|---|
| Least privilege | Which permissions does the principal genuinely need? | Operations team only needs permissions to handle the services it owns |
| JEA | When administering, what exact tasks are allowed? | Only view status and restart two permitted services |
| Just-in-time access — JIT | When are permissions usable, and for how long? | Activate incident-handling permissions for 20 minutes |
| Privileged access management — PAM | How are privileges managed and controlled overall? | Approval, authorization, credential management, monitoring, and auditing |

JIT can reduce the duration permissions exist while still granting an overly broad role. JEA can tightly restrict operations while allowing continuous usage. When combined, users can perform only a limited set of operations within an appropriate time window.

For example, "administer the entire server for 20 minutes" is a time limit, not yet a full JEA limit. "Restart service `payment-worker-a` during the incident-handling window" controls operation, resource, and duration.

MFA verifies the person requesting access per the deployed mechanism. MFA does not by itself turn a broad set of permissions into just-enough permissions. A validly authenticated user can still make mistakes or submit requests beyond task scope.

## 3. Turning Administrative Work into Concrete Capabilities

A **capability** in this design is a clearly bounded business or operational ability, such as "view service status" or "restart a managed service." It is not necessarily the name of a specific product IAM object.

Instead of granting broad roles by job title, start from an inventory of actual tasks.

| Task | Grantable capability | Scope to restrict |
|---|---|---|
| Check whether a service is running | View status | Services and hosts owned by the responsible team |
| Recover a hung worker | Restart service | Exact service, exact environment, incident-handling conditions |
| Inspect application error signs | View a filtered log set | Log source, time range, sensitive data |
| Change deployment configuration | Apply approved configuration | Version, resources, and appropriate approvers |
| Manage privileged accounts | Execute separate IAM admin workflow | Account set, change types, and separation-of-duty controls |

A capability must be examined along these dimensions:

```text
Principal + operation + resource + parameters + conditions + returned output
```

Limiting the operation while ignoring the remaining dimensions can still leave very broad permissions. For example, "allowed to view log files" remains dangerous if users can pick arbitrary paths and read files containing private keys. Similarly, "allowed to start a service" is no longer narrow if users can replace the program that the service runs.

## 4. JEA Enforcement Architecture

A common model has users send requests to a restricted administrative endpoint. The endpoint checks permissions and invokes an execution component carrying appropriate privileges. Users do not directly receive credentials or a full-privilege shell of the execution component.

```mermaid
sequenceDiagram
    participant U as Operator
    participant E as Restricted Admin Endpoint
    participant P as Access Policy
    participant X as Execution Component
    participant T as Target Service
    participant A as Audit System
    U->>E: Request restart of specified service
    E->>P: Identity, capability, resource, and parameters
    P-->>E: Allow or deny
    E->>A: Log request and decision
    E->>X: Send restricted operation if allowed
    X->>T: Execute with appropriately scoped identity
    T-->>X: Operation status
    X->>A: Log result and actual resource
    X-->>E: Filtered output
    E-->>U: Operation result
```

The diagram describes responsibilities, not a requirement that every block be an independent service. One platform may provide the endpoint, role, execution mechanism, and audit out of the box; another requires integrating them.

The design must preserve at least two identities:

- **Requester identity**: who initiated the operation and for what purpose?
- **Execution identity**: which principal actually acts on the resource?

If every action runs under a single service account, logs recording only that service account name are insufficient to hold the requesting person accountable. Requester identity, approval or activation event, and execution outcome must be correlated. This information must come from a trustworthy security context, not merely a client-supplied `requestedBy` field.

## 5. Limiting Operations and Parameters

### 5.1. Provide Structured Operations

An endpoint like `restartManagedService(serviceId)` is easier to constrain than an endpoint accepting arbitrary administrative command strings. It enables the system to check the operation, map `serviceId` to a registered resource, and handle parameters with explicit data types.

Checking whether a command string starts with an allowed word should not be treated as sufficient. The string may be interpreted via a shell, accept additional flags, or invoke other components with broader permissions than expected.

An allowed set of operations should typically be defined as an allowlist. Operations outside the list are denied by default, even if the UI does not render a corresponding button. Checks must reside on the server side or a trusted enforcement point because users can send requests directly.

### 5.2. Validate Parameter and Resource Values

Even a legitimate operation can be abused via parameters. For example, an endpoint permitted to "view logs" must control log sources and time ranges; users must not be able to turn it into a tool to read arbitrary files on the host.

Resources should be identified by stable IDs and mapped server-side whenever possible. If paths must be accepted, the system must handle platform path resolution, symlinks, and actual file boundaries; checking a simple string prefix may not reflect the final destination.

Parameters such as executables, scripts, plugins, configuration files, or environment variables capable of changing the executed program must be treated as sensitive inputs. Allowing them arbitrarily can turn a narrow capability into broad code-execution rights.

### 5.3. Control Output Data

Read permissions for administration can still expose secrets or sensitive data. Outputs should be restricted to what is needed for the task, such as service name, status, and result code, rather than returning full environment variables or configuration contents.

If the endpoint returns logs, define which data types are viewable and mechanisms to minimize sensitive information. Logging or returning full stdout does not automatically ensure safety because the invoked program might print secrets.

## 6. Execution Identity and Escalation Risks

A restricted endpoint is a sensitive component because it can perform actions that the caller is not directly permitted to perform. Permissions of the execution identity must suffice for the capability, yet should not default to administering the entire infrastructure.

Depending on the platform, this identity may be a service account, temporary account, delegated principal, or system-managed privileged context. Any mechanism must be able to explain:

- Who can ask the endpoint to use that identity?
- On which resources does the identity hold permissions?
- Who can modify the endpoint's code, configuration, or policies?
- Can callers extract credentials or use the identity outside the endpoint?
- When permissions are revoked, how are running sessions or tasks handled?

For example, an operator is allowed to restart a service while simultaneously holding permission to edit the service's configuration file or binary. When the service runs under a strong identity, they can alter behavior executed with privileges. Therefore, JEA checks must inspect indirect permissions on code and configuration, not just the operation list at the endpoint.

Likewise, a parameter-restricting wrapper remains insufficient if the caller can modify the wrapper itself or replace a library it loads. Integrity of code, configurations, and dependencies used in privileged contexts must be protected.

Capability holders should also not simultaneously be able to expand that capability's policy unless the task requires it. Separating usage permissions from endpoint management permissions helps reduce self-escalation possibilities.

## 7. Example: Permitting Payment Worker Restart

### 7.1. Operational Requirement

The on-call team needs to restart `payment-worker-a` on a designated set of production hosts during incident response. They need to inspect status before and after the operation, without opening a shell, modifying accounts, reading secrets, or changing the service's executable.

A conceptual capability design:

| Attribute | Proposed limit |
|---|---|
| Principal | Designated members of the on-call team |
| Capability | View status, restart Payment Worker |
| Resource | Server-managed set of `payment-worker-a` instances |
| Parameters | Select valid instance and reason or incident ID |
| Conditions | Valid active elevation and authentication requirements met |
| Execution identity | Principal holding only the permissions needed on target service set |
| Output | Filtered pre/post status and result code |

Activation duration, if used, is a JIT layer complementing JEA restrictions. A 20-minute example illustrates one choice for this scenario, not a universal standard duration for all organizations.

### 7.2. Request-Checking Pseudocode

```text
function restartPaymentWorker(request, securityContext):
    actor = securityContext.authenticatedPrincipal
    require actor has capability "payment-worker.restart"
    require activationOf(actor) is valid if policy requires

    target = managedInventory.resolve(request.instanceId)
    require target is within scope granted to actor
    require target.serviceId == "payment-worker-a"
    require request.reason satisfies business rules

    operation = buildFixedRestartOperation(target)
    recordDecision(actor, operation, request.reason)

    result = privilegedExecutor.execute(operation)
    recordExecution(actor, executorIdentity, target, result)
    return filterAllowedResultFields(result)
```

This is pseudocode expressing control boundaries, not a product configuration or API. `buildFixedRestartOperation` must build a predefined operation, never concatenating user input into an arbitrary shell string.

Resource attributes used to make decisions must come from trusted sources. If requests are queued before execution, handle the possibility that policies, activation permissions, or resources changed while waiting. Depending on design, systems may recheck at execution time or tightly bind approval to the specific operation and object.

### 7.3. Requests That Must Be Denied

| Request | Expected outcome | Reason |
|---|---|---|
| Restart granted instance during valid window | Allowed per policy | Matching capability and scope |
| Restart a database service outside task | Denied | Resource out of scope |
| Pass a new binary path for the service | Denied | Parameter not part of capability |
| Request running an arbitrary script | Denied | No general code-execution permission |
| Call endpoint after activation expired | Denied if policy requires activation | Time condition not met |
| Send `requestedBy=admin` to spoof requester | Value ignored as identity | Principal must come from authentication |

A restart can still impact availability or interrupt processing. JEA restricts the ability to perform an action, not the intrinsic risk of that action. Rate limits, maintenance workflows, or service health checks may still be needed.

## 8. Combining JEA with Approvals and JIT

A complete flow may include request, authentication, policy evaluation, approval when needed, capability activation, execution, and termination.

```text
Task-specific request
    → Verify requester and access conditions
    → Approve if required by policy
    → Activate restricted capability
    → Execute through controlled endpoint
    → Expire or revoke
    → Verify access state and review events
```

Approvals must state explicitly what is allowed: capability, resource, duration, and related conditions. A ticket reading "approved for incident handling" should not implicitly become permission for every production operation.

Not every status-reading operation needs direct human approval. Policy can allow certain capabilities under automated conditions, while high-impact operations require extra controls. "Just enough" lies in enforced permissions and constraints, not the number of steps on a form.

Expiration of activated permissions does not automatically roll back changes already made. Nor does it always terminate existing connections or running tasks immediately. Designs must specify when new operations stop being accepted, how to cancel tasks if needed, and behavior of issued credentials or sessions.

Do not renew permissions indefinitely just because work is unfinished. Extension requests should be evaluated against current status and remaining actual scope needed.

## 9. Enforcement Boundaries and Bypass Paths

A UI showing only three buttons is not JEA if the backend API still accepts every administrative command. Similarly, a restricted endpoint means little if the same user retains a standing full-privilege path outside the workflow.

Examine access paths to the same resource:

- Controlled administrative endpoint.
- Direct administrative shell or session.
- Deployment tools with permission to write configurations or code.
- Identity and permission management APIs.
- Credentials cached on operator machines or pipelines.

These paths do not necessarily need complete elimination, but each must have its own purpose, principal, and controls. Never assume that deploying a JEA endpoint automatically restricts every other privileged path.

Emergency access, often called break-glass, requires a separate mechanism suited to platform outages and properly monitored, audited, and reviewed post-use. It should not become an automatic fallback granting full permissions whenever the JEA endpoint denies a normal request.

If legitimate work needs a missing operation, administrators should evaluate and add an appropriate capability or use a controlled exception workflow. Do not solve it by adding a "run any command" capability and calling that just-enough privilege.

## 10. Auditing and Handling Control Failures

An access record should suffice to link the requester to the actual action. Useful details typically include:

| Information | Purpose |
|---|---|
| Authenticated requester identity | Attribute accountability to the actor |
| Accepted capability, resource, and parameters | Know the exact operation scope |
| Policy decision and approval or activation reference | Explain why the action was allowed |
| Execution identity and relevant tool version | Identify actual privileged context |
| Request, start, and completion timestamps | Reconcile time and activity conditions |
| Outcome, errors, and resource state | Distinguish allowed, attempted, and actually succeeded |
| Correlation ID or operation ID | Connect events across components |

An approved request does not prove the operation succeeded. A log saying "command sent" also does not prove the service returned to the desired state. Record outcomes from the execution point and verify state commensurate with the capability.

Do not log secrets, private keys, or credentials in administrative logs. Parameters, outputs, and session recordings may contain sensitive data and must be filtered or protected by access scope and retention period. Logs must also be protected from unauthorized modification or deletion by the person performing administration, consistent with the system model.

If the system cannot evaluate policy, it should not default to allowing execution merely because the caller is signed in. For operations requiring mandatory auditing, predefine behavior when events cannot be recorded: such as using a designed durable recording mechanism or denying the operation. Never silently skip auditing to continue administration.

## 11. Evaluating a JEA Design

A design must be tested on both valid paths and out-of-scope requests. Proving an operator can restart a service does not prove they cannot exercise privileges in other ways.

| Evaluation area | Evidence to look for |
|---|---|
| Identification | Unauthorized users cannot call the capability |
| Resources | Changing identifiers cannot cross into other services or environments |
| Parameters | Inputs cannot be turned into arbitrary commands or code |
| Indirect permissions | Users cannot edit code, configs, or policies to expand capabilities |
| Execution identity | Executor permissions and credential-retrieval paths are bounded |
| Time | New operations are blocked once activation conditions expire |
| Outcomes and logs | Can link actor to actual action without exposing secrets |
| Other access paths | Direct administrative or emergency paths have separate controls |

Do not rely solely on role names like "operator" or "limited admin." Check effective operations, permission inheritance sources, and which resources can be modified. A narrowly named role assigned at the organization scope can still far exceed the on-call team's needs.

When adding a new capability, re-examine combined effects with existing capabilities. Two individually narrow permissions can form an escalation path when used together, such as editing executed content and asking a privileged process to reload it.

## 12. Applied Exercise

A production support team currently holds full server administrative permissions. Their daily work consists only of checking application status, viewing error logs, and restarting one worker. Occasionally they need to deploy a new configuration version as requested by the development team.

Design a JEA approach by:

1. Splitting tasks into capabilities with clear names, resources, and parameters.
2. Determining which operations are used regularly and which require activation or additional approval.
3. Selecting execution identities and least privileges for each capability.
4. Explaining how to prevent configuration or code edits from becoming an arbitrary program-execution path.
5. Defining outputs returned to support staff and data that must be masked.
6. Designing logs connecting requester, decision, executor, and outcome.
7. Describing how to handle out-of-scope work and situations where the admin endpoint is unavailable.

One approach can provide restricted status-and-log-reading capabilities, a restart capability for the exact worker, and a separate configuration-deployment workflow tied to approved versions. Direct full-privilege access is governed for separate purposes rather than maintained as the default path for every task.

## 13. Key Takeaways

JEA restricts administrative work to the necessary set of operations, on the right resources, with controlled parameters and conditions. Limits must be enforced at a trusted point while protecting the executor identity, code, and configurations it uses.

When combined with JIT, appropriate authentication, impact-based approvals, and auditing, JEA helps reduce standing privileges and the blast radius of mistakes or compromised accounts. The key measure is what the authorized user can actually do, including via indirect permissions and alternative access paths.
