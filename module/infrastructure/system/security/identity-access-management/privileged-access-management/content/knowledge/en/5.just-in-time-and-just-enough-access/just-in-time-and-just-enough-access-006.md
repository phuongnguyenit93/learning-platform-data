# Restricting Resource Scope

In the **JIT and JEA** chapter, restricting resource scope answers the question: **which specific objects is a special privilege permitted to affect?** This is an essential part of Privileged Access Management (PAM): an access grant with the right operation, issued at the right time, but applied across the entire infrastructure can still cause severe damage.

This lesson focuses on administrative accounts, service accounts, and sensitive infrastructure. The goal is to turn an operational request into a set of resources that can be inventoried, approved, enforced, and reconciled during auditing or incident response.

## 1. Learning outcomes

After this lesson, learners can:

- Separate time restrictions, operation restrictions, and resource restrictions within an access grant request.
- Select the smallest set of resources sufficient to complete the job, based on trustworthy identifiers.
- Identify scope expansion through permission inheritance, labels, wildcards, shared accounts, or side access paths.
- Design checks at request time, provisioning time, and operation execution time.
- Prepare evidence proving that operations took place strictly within the approved scope.

## 2. JIT, JEA, and resource scope complement each other

**Just-in-time (JIT)** limits when access takes effect and how long it can be used. **Just-enough access (JEA)** limits permissions to what suffices for the job, covering permitted operations and target objects. In this lesson, JEA is used in the sense of an access design principle; examples are not configurations of a specific product.

Compare these three requests:

| Request | Time | Operations | Resources | Assessment |
|---|---|---|---|---|
| Grant production admin for 20 minutes | Bounded | Too broad | All of production | Time-bounded yet huge blast radius |
| Allow restarting services on all hosts for 20 minutes | Bounded | Narrowed | Still too broad | One operation can still disrupt the entire system |
| Allow restarting two designated service instances for 20 minutes | Bounded | Specific | Specific | More appropriate if the job only needs those two instances |

A request should express at least five components:

```text
Subject + operation + resource + usage conditions + duration
```

Example:

> Within the approved incident response window, the on-call engineer may view status and restart two `order-worker` instances belonging to tenant Acme, production environment. Access is valid for at most 20 minutes from activation; execution must pass through the PAM broker and be linked to the incident ID.

A short duration does not substitute for resource restrictions. A destructive or disruptive operation can finish before access expires.

## 3. Identify resources at the right granularity

A "resource" can be a cloud account, server, database, secret, namespace, network device, or a child object inside those systems. Granting access at a parent object level is often broader than actual operational need.

| Context | Overly broad scope | Scope to consider |
|---|---|---|
| Server administration | All servers in a cluster | A specific server, or a service instance on that server |
| Database operations | Entire database server | Specific database, schema, or object matching the required operation |
| Retrieving credentials from vault | Entire vault or all team secrets | Approved secret or credential path |
| Workload administration | All workloads in an environment | Specific workload and deployment scope |
| Network changes | Entire device fleet | Device and configuration objects relevant to the request |

Actual granularity depends on the capabilities of the target system and policy enforcement point. One should not write "only one schema" in a request if the actual credential holds full privileges across the entire database server and no mechanism enforces that restriction.

### 3.1. Distinguish display names from resource identifiers

Names like `orders-prod-02` are convenient for humans, yet can be renamed, reused, or duplicated across tenants. Approvals should bind to a stable identifier within a defined management domain, alongside attributes helping approvers understand the object.

Inventory example used throughout this lesson:

| Identifier in Acme domain | Resource type | Host containing object | Environment | Decision |
|---|---|---|---|---|
| `svc-72e8` | Service instance `order-worker` | `vm-04c2`, name `orders-prod-02` | Production | Selected |
| `svc-91a4` | Service instance `order-worker` | `vm-77b1`, name `orders-prod-03` | Production | Selected |
| `svc-33d0` | Service instance `payment-worker` | `vm-04c2`, name `orders-prod-02` | Production | Not selected |
| `svc-0fa2` | Service instance `order-worker` | `vm-b129`, name `orders-dev-01` | Development | Not selected |

A single server can host multiple services. Permission to restart `svc-72e8` does not imply permission to restart host `vm-04c2`, because that action would also affect `svc-33d0`.

Stable identifiers also need lifecycle management. When a resource is deleted and recreated, or moved to another management domain, verify whether the new object still falls under the old approval decision. Never automatically treat identical names as the same resource.

### 3.2. Sufficient attributes to avoid targeting the wrong object

Depending on the system, an inventory record may need:

- Management domain or tenant, resource identifier, and object type.
- Environment, business owner, and sensitivity level.
- Parent–child relationships, host containing the object, and related dependencies.
- Inventory source, record version, and last verification timestamp.

Do not trust a network address or name entered by the requester as sole proof of resource identity. The enforcement point must map the approved identifier to the right target object from a controlled source.

## 4. Express scope as a finite set

Let:

- `R_need`: set of resources genuinely needed for the job.
- `R_request`: set of resources the user requests.
- `R_approve`: set of approved resources.
- `R_grant`: set of resources the newly issued access can actually affect.

A least-privilege provisioning design aims for:

```text
R_need ⊆ R_request
R_grant ⊆ R_approve ⊆ R_request
```

`R_request` must still be reviewed to strip out unnecessary objects. An overly broad request does not become appropriate simply because the granted access equals the request.

For a successful operation in this flow, the target resource must belong to `R_grant` and the operation must be within the permitted action set. Set comparisons are only meaningful when the system knows the exact members of each set and uses a consistent identification scheme.

The sets above describe a single grant. When assessing the subject's actual access capability, also account for standing privileges, inherited roles, open sessions, and held credentials. If the engineer still has a standing admin account on every host, a narrow JIT grant is insufficient to prove actual privileges have been narrowed.

### 4.1. Prefer explicit allowlists

For small operational requests, an explicit list of identifiers is usually easier to approve and audit:

```text
Management domain: acme
Resources: svc-72e8, svc-91a4
Operations: service.status, service.restart
```

Do not interpret this list as "all resources in the same team", "all services on both hosts", or "all instances whose names start with order". Those interpretations produce a different permission set from the one approved.

### 4.2. Handle selectors and labels in a controlled manner

Label-based selectors are useful when resource counts are large or infrastructure changes frequently. However, an expression such as `environment=production AND team=orders` can match additional resources after approval time.

Two design approaches must be distinguished:

| Design approach | Interpretation of approval decision | What to control |
|---|---|---|
| Freeze resource set | Approves the list resolved at a point in time | Save the list and version; new resources are not added automatically |
| Dynamic scope | Approves a rule defining membership that changes over time | State clearly this is dynamic access; govern labels, restrict resource types, and check membership at use time |

With dynamic scope, anyone able to edit labels or move resources into a group can indirectly expand access. Therefore, permissions to manage attributes that determine scope must be protected and monitored. Checking selector syntax alone is not enough.

When the approval UI displays a frozen list, the provisioning engine must enforce that exact list. Never silently switch to evaluating a broader selector at usage time.

## 5. From approval to execution: keep scope intact

An approval line or a ticket field does not restrict privileges by itself. A policy enforcement point is needed where credentials are issued, connections are opened, or operations on resources are processed.

Reference flow:

```text
Work request
    ↓
Resolve identifiers from trusted inventory
    ↓
Evaluate policy and approve specific resource set
    ↓
Grant time-bounded access with exact operations and targets
    ↓
Check at enforcement point before accepting operation
    ↓
Revoke access, handle sessions, and store evidence
```

### 5.1. Upon receiving the request

The system must confirm the job, subject, resource set, and proposed operations. Fields like environment name, tenant, or resource type must be verified against inventory, not taken purely from user claims.

Requests with unidentifiable targets, abnormally broad selector matches, or conflicting details must be rejected or sent back for clarification. Never substitute an empty set with "all" to let a request proceed.

### 5.2. At approval and provisioning

Approvers must see the actual resource set or dynamic rule being granted, along with operations, expiration, and expected impact. Any post-approval adjustment expanding resources requires a new policy-compliant decision.

Before activation, the provisioning engine re-checks conditions that may have changed: the resource still exists, remains in the right tenant and environment, the request is still valid, and the recipient remains eligible. If the object no longer matches the approved decision, do not automatically pick a replacement resource with a similar name.

### 5.3. At execution

The enforcement point must bind both operation and target. For example, an intermediary API accepts only `service.status` and `service.restart`, then looks up the controlled mapping for `svc-72e8`.

If the API still allows passing arbitrary commands, executable paths, scripts, or self-selected connection targets, users can bypass the approved scope. Permissions to edit service configs, replace binaries, add plugins, or alter data executed by a privileged process can also create privilege-escalation paths.

Checkpoints should sit close to where access is used and repeat before operations when architecture allows. For systems checking only at session open or token issuance, account for policy propagation delay and remaining token lifetime. Do not treat prior approval as proof that every subsequent operation is valid.

### 5.4. At expiration or revocation

Distinguish:

- Stopping issuance of new tokens or credentials.
- Removing permissions bound to the subject.
- Invalidating still-valid tokens if supported by the target mechanism.
- Terminating or restricting active sessions per system capability.
- Verifying actual access has lost effect.

An already-logged-in session may retain operational capability after group removal, depending on target mechanisms. Therefore, request TTL and the actual TTL of tokens, sessions, and connections must be designed coherently. Revoking access also does not automatically reverse changes or stop all launched tasks; those must be handled separately during incidents.

## 6. Example: restarting exactly two service instances

Suppose incident `INC-2048` requires engineer `engineer-184` to restart two instances in the inventory table. There is no need to edit files, fetch secrets, open a shell, or touch payment services.

The specification below is **YAML illustrating a policy model**, not syntax directly loadable into a PAM product:

```yaml
request_id: INC-2048
subject_id: engineer-184
management_domain: acme
purpose: Restart two hung order-worker instances
scope_mode: fixed_resource_set
resource_type: os_service_instance
approved_resources:
  - resource_id: svc-72e8
    parent_host_id: vm-04c2
  - resource_id: svc-91a4
    parent_host_id: vm-77b1
allowed_actions:
  - service.status
  - service.restart
required_attributes:
  environment: production
  owner_team: orders
activation:
  maximum_duration_minutes: 20
  must_start_within_approved_window: true
  absolute_end_at_approved_window_close: true
execution:
  channel: pam_service_broker
  arbitrary_shell_allowed: false
  revalidate_before_each_action: true
  deny_if_target_mapping_is_uncertain: true
  automatic_scope_expansion: false
```

`required_attributes` is an additional constraint on the two selected objects; it does not mean every production object belonging to team orders is permitted. Field names are solely to clarify design decisions.

The broker, i.e., execution intermediary, accepts an identifier from the approved set and looks up the corresponding object from controlled inventory. It does not let the user alter `parent_host_id` or the service path to redirect the operation to another target.

The expiration time must be calculated specifically upon activation:

```text
expires_at = min(activated_at + 20 minutes, approved window close time)
```

Activation requests after the window closes must be denied. Time is measured by a trusted system clock, not arbitrarily taken from the requester's machine.

The following logic is **pseudocode** explaining the checks, not a complete authorization mechanism:

```text
function authorize(request, grant, trusted_now):
    require grant.is_activated
    require not grant.is_revoked
    require grant.activated_at <= trusted_now < grant.expires_at
    require request.subject_id == grant.subject_id
    require request.management_domain == grant.management_domain
    require request.action in grant.allowed_actions
    require request.resource_id in grant.approved_resource_ids

    target = trusted_inventory.resolve(
        grant.management_domain,
        request.resource_id
    )

    require target exists
    require target.type == grant.resource_type
    require target.parent_host_id == grant.approved_parent_of(target.id)
    require target.environment == grant.required_environment
    require target.owner_team == grant.required_owner_team
    require execution_channel == grant.required_channel

    return allow_for_this_action_and_target
```

After this decision, the broker must still ensure the connection and execution command target the exact object just verified. If the resource mapping changes between check and use, detect and re-verify, or bind the transaction to the verified mapping version. A function returning `allow` does not by itself close a time-of-check to time-of-use gap.

### 6.1. Permitted and denied operations

| Request while grant is valid | Expected outcome | Basis |
|---|---|---|
| View status of `svc-72e8` via broker | Allow | Right target, right operation, right channel |
| Restart `svc-91a4` via broker | Allow | Within approved set |
| Restart `svc-33d0` on the same host as `svc-72e8` | Deny | Not in resource set |
| Restart host `vm-04c2` | Deny | Wrong resource type and operation |
| Edit config or binary of `svc-72e8` | Deny | Not in operation set |
| Add a new instance labeled `owner_team=orders` | Does not automatically receive access | Scope is a fixed list |
| Direct access using a standing admin account | Not derived from this grant | Must inspect and control that separate access path |
| Restart the exact target after `expires_at` | Deny | Past expiration deadline |

Restart permission still carries disruption risk and can be abused through repeated calls. Depending on requirements, policy can add execution count caps, cooldown intervals, or confirmation for subsequent operations. These are impact controls complementary to resource scope restrictions.

## 7. Credentials, vaults, and sessions must maintain the same scope

### 7.1. Shared accounts can re-expand scope

Suppose a vault only lets a user check out a credential named `orders-prod-02`, yet that credential can also log into many other servers. Restricting secret checkout does not equate to restricting actual permissions on a single server.

Simultaneously verify:

1. Who may request use of the credential.
2. On which resources the credential holds permissions.
3. Whether the user receives the secret value or uses it only through a broker.
4. Where connections and operations are restricted.
5. Upon revocation, which credentials, tokens, or sessions remain usable.

Prefer mechanisms issuing narrowly scoped, appropriately time-bounded identities or credentials where the target system supports them. For shared accounts, ensure accountability from request to session and operation; logging only the shared account name usually cannot identify who used it.

### 7.2. Credential rotation supports revocation without replacing every step

If a secret was exposed or risks having been copied, rotation is a vital part of cleaning up lingering privileges. However, changing a password does not guarantee all previously issued tokens or sessions lose validity. Verify authenticator behavior and handle related sessions.

For service accounts, scope must bind to workload identity and required resources, with suitable issuance and renewal mechanisms. Do not copy an engineer's manual approval workflow verbatim onto a workload and leave services depending on a human remembering to renew. Nor should service admin secrets be handed to users merely because they need to run one narrow operational task.

### 7.3. Network restrictions are a complementary control layer

Allowing the broker to connect only to selected hosts reduces access paths. However, restricting connectivity to a host does not distinguish two services on that host. Operation controls are still needed at the layer suited to the resource type.

If the target resource allows pivoting to other systems, reading shared credentials, or modifying configs of privileged components, the blast radius can exceed the initial target list. Factor these dependencies into authorization reviews and execution channel design.

## 8. Common design mistakes

| Mistake | Consequence | Remediation |
|---|---|---|
| Using wildcards in targets while approval screen lists only a few examples | Grants access to more objects than approvers realize | Display and store the full set or clearly describe dynamic rules |
| Assigning a role on a parent object to operate on one child object | Permissions can cascade to sibling objects | Assign at the narrowest supported level and verify effective permissions |
| Trusting labels editable by the grantee | Grantee can pull other resources into scope | Protect operations modifying scope-defining labels; audit changes |
| Checking resources only at ticket creation | Resources can change tenant, owner, or mapping before use | Re-verify at grant time and appropriate usage points |
| Granting narrow access via PAM while keeping broad standing admin paths | Users can still exceed scope | Inventory overall privileges and remediate leftover access paths |
| Granting a shell and relying on instructions to "touch only the right host/service" | No strong technical enforcement on operations | Use narrow operation interfaces or verified restricted execution |
| Automatically adding dependent resources after an operation fails | Expands privilege outside approval | Create an approved addendum linked to the original request |
| Logging only session openings | Cannot prove actual targets and operations | Log events per request, grant, resource, and operation |

If the target system cannot support the desired granularity, honestly describe the broader access actually granted. Brokers, dedicated accounts, or other intermediaries can be used if they genuinely enforce the limits. If broad scope still remains, process it under an organization-approved exception workflow; do not mark JEA achieved based solely on ticket text.

## 9. Retaining evidence for auditing and incident response

Evidence must connect **what was requested, what was approved, what was granted, and what was actually done**.

| Evidence group | Information to correlate |
|---|---|
| Request | Work ticket ID, subject, purpose, requested operations and resources |
| Approval | Decision-making person or policy, timestamp, final resource set, policy version |
| Inventory | Management domain, target identifiers, attributes, and mapping version used for checks |
| Provisioning | Grant ID, effective identity, actual permissions, activation and expiration timestamps |
| Execution | Subject, grant, actual target, operation, timestamp, allow/deny decision, and execution result |
| Revocation | Expiration/revocation event, handling of related sessions or credentials, verification outcome |

Authorization decision and execution result are two separate events. An authorized request that fails due to a service error should not be logged as "restarted successfully". Conversely, an operation happening directly on the target system without a corresponding broker event must be investigated as an alternate access path.

Logs need sufficiently consistent timestamps to correlate events, protections against tampering/deletion, and retention per organizational requirements. Never place passwords, tokens, or secret contents in logs. Session recordings and command output can contain sensitive data and thus require access restrictions as well.

When an out-of-scope operation is detected, response steps may include: revoking the grant, blocking further issuance, handling active sessions and credentials, preserving evidence, and identifying which permission allowed that operation. Then compare actually affected resources against the approved set to bound the incident scope. Never assume removing one role eliminated all access paths.

## 10. Design exercise and acceptance criteria

### Scenario

The operations team requests "admin rights for the orders group for 20 minutes" to restart two service instances `svc-72e8` and `svc-91a4`. Host `vm-04c2` also runs payment service `svc-33d0`. A new instance for orders may spin up during handling.

### Practice tasks

1. Rewrite the request with subject, purpose, two target identifiers, operations, and specific duration.
2. Choose fixed or dynamic scope, explaining whether the new resource enters scope.
3. Point out which enforcement point prevents accessing `svc-33d0`, rebooting the host, and editing binaries.
4. Identify which credential or account executes the operation and where else it holds privileges.
5. Design handling for expiration, early revocation, and resource mapping changes.
6. List evidence sufficient to trace a restart back to the request and approval decision.

### Reference solution approach

Select a fixed set of the two service instances, limit operations to status viewing and restart, and execute via a broker that validates target mappings. Do not grant group-wide or host-wide admin rights. New instances must be added through an appropriate approval decision if action is truly required. Duration ends per the approved window while handling tokens and sessions per target mechanisms.

### Acceptance testing in a lab environment

Run test cases only on authorized lab resources with actions causing no impact outside the exercise.

| Test case | Outcome to observe |
|---|---|
| Right person, right target, right operation, within duration | Operation succeeds with logs linked to the grant |
| Different target on the same host, team, or environment | Denied, no changes at target |
| Right target but config-edit or host-reboot operation | Denied |
| New resource tagged after fixed-set approval | Does not automatically receive access |
| Resource changes mapping or lacks required attributes | Does not proceed under unverified mapping |
| Grant expires or is revoked while session stays open | Does not continue privileged operations under grant; verify session handling |
| Attempt direct access path bypassing broker | Result reflects overall policy; any remaining broad paths must be detected and addressed |
| Reconcile broker logs with target resource logs | Identifies actually affected resources and execution outcome |

A design meets its objective when resource limits are represented consistently from request to effective permissions and actual operations. Evidence must demonstrate both legitimate actions executed and out-of-scope actions blocked, rather than merely proving the request was approved.
