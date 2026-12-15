# Zero Trust identity principle

## 1. Identities must be verified, permissions must have a basis

If an employee has connected to a VPN, is using a company laptop, and has logged in successfully, should they be allowed to access every resource on the internal network? Under Zero Trust thinking, those details are not enough to answer.

The **Zero Trust identity principle** requires access to be based on a verified identity, permissions appropriate to the resource, and current conditions. The system does not grant access by default just because a request originates from the internal network, an organization-owned device, or a session previously accepted.

For example, Mai is an accounting employee who logged in with MFA. Mai may be allowed to read invoices within the scope of her work, but she is not automatically allowed to modify IAM policies, approve her own requests, or download all customer data. Every action still requires its own authorization basis.

Zero Trust does not mean distrusting every component to the point that the system cannot operate. The system still needs trust roots, keys, policies, and enforcement components. What changes is **not granting implicit, overly broad, or long-lived trust solely from an initial piece of evidence**.

In IAM, this principle runs all the way from identity lifecycle management to authentication, authorization, sessions, workload identity, privileged access, and auditing.

## 2. Three lines of thinking tied to identity

### 2.1. Verify explicitly

Before granting access, the system must identify the principal and verify the evidence appropriate to the request. A principal can be a human, an application, a service, or an automated task.

Questions that typically need to be answered include:

- Which source does the identity come from, and is that source trusted within this scope?
- Is the authentication evidence valid, still in effect, and intended for the current recipient?
- Is the account or workload still active?
- Does the principal have permission for the requested action and resource?
- Are the required conditions regarding session, device, or context met?

A username string in a header is not an authenticated identity. A well-formed token is not necessarily a valid token. One successful MFA prompt also does not prove the user has permission to do everything.

### 2.2. Grant least privilege

Permissions must fit the task, resource, action, and duration of use. A successful login is not a transition into a "fully trusted" state.

For example, a support agent who needs to view the request status of one customer may only receive read permission scoped to that customer. Modifying configuration or exporting bulk data requires separate conditions.

For privileged access, this can combine dedicated administrative accounts, time-bound role activation, approval when required, and ending the session after the work is done. Temporary permissions must still be limited in scope; a short duration does not compensate for an overly broad permission set.

### 2.3. Design assuming compromise may have occurred

The system must account for the possibility that an account, device, token, or workload has been compromised. Valid evidence may be in the hands of an unintended party.

This assumption leads to design choices such as limiting token scope, checking actions at the resource, separating privileges, recording behavior, and preparing the ability to revoke access.

The goal is not to detect every attack before it starts. The goal is to reduce opportunities for abuse, limit blast radius, and have the ability to respond when evidence or conditions change.

## 3. Separating four questions often collapsed into one

| Question | Function in IAM | Example |
| --- | --- | --- |
| Who is the principal? | Identity authentication | Checking Mai's login session |
| What is the principal allowed to do? | Authorization | Mai is allowed to read invoices of her unit |
| Can that permission be used on this access attempt? | Policy and context evaluation | Account is still active, session meets requirements, correct data scope |
| Do the conditions remain true during use? | Session management and re-evaluation | Revoking access when Mai changes roles or when an incident is detected |

Confusing these questions often creates vulnerabilities:

- "Valid token" gets interpreted as "allowed to access every API."
- "Completed MFA" gets interpreted as "authorized to approve every transaction."
- "Coming from the internal network" gets interpreted as "no permission check needed."
- "Has the accountant role" gets interpreted as "allowed to view all financial data of every unit."

RBAC helps express permissions by role. ABAC can add conditions on principal, resource, and environment. Using RBAC or ABAC does not by itself create Zero Trust; what matters is whether the policies accurately reflect access boundaries and are thoroughly enforced.

## 4. Identity and context must come from trusted sources

An IAM decision may rely on multiple types of signals, but they do not carry the same meaning or trustworthiness.

| Signal | What can it help evaluate? | Limitations to understand |
| --- | --- | --- |
| Authentication evidence | The principal controls the authentication method per the designed mechanism | Does not by itself prove business permissions or that the device is uncompromised |
| Account state | The identity is still allowed to operate | Replicas or caches may not reflect the latest change |
| Roles, groups, attributes | Scope of granted permissions | May be wrong or excessive if permission lifecycle is not managed |
| Device state | Whether the device meets defined management conditions | Not an absolute guarantee that the device is secure |
| Network location or source address | A contextual factor or anomaly indicator | Does not replace identity and access permissions |
| Behavior and risk events | Whether there are signs needing further evaluation | Signals can be missing, delayed, or produce false alerts |
| Resource sensitivity level | What level of access control is required | Depends on properly managed classification data |

If a client sends `deviceCompliant=true` on its own, the system cannot simply trust that value. Device attributes must be established through a source and mechanism accepted by the organization, then properly bound to the context being evaluated.

Similarly, an application behind a gateway should only use identity information forwarded by the gateway when the transport path, sender, and header spoofing risk are controlled. If callers can bypass the gateway and send identical headers, the trust boundary is unprotected.

A missing mandatory signal should not be interpreted as "condition satisfied." Policy must clearly define how missing, failed, or stale signals are handled: deny, require additional verification, or allow only a pre-designed limited scope.

## 5. An access flow following Zero Trust principles

The following example examines reading an invoice in an enterprise application:

```text
Mai or workload sends request
                |
                v
Verify authentication evidence and establish principal
                |
                v
Determine action, resource, and data scope
                |
                v
Read permissions and context signals from trusted sources
                |
                v
Evaluate policy
       |                    |
       v                    v
     Allow            Deny / require additional verification
       |
       v
Enforce exact scope + record result
       |
       v
Re-evaluate on subsequent requests or relevant changes
```

An allow decision needs to be enforced at the point protecting the resource. The decision component may be separate from the component that blocks or passes requests, but both must work together so actual execution does not exceed the decision made.

It is not enough if the application merely hides the "Export data" button in the UI. The export API must still check permissions. Nor is it enough if a gateway only authenticates and then every backend service allows requests by default.

Access to an application does not necessarily include access to every record in that application. In multi-tenant or multi-unit systems, tenant, unit, owner, and resource relationship scopes must still be evaluated at the appropriate place.

## 6. Policy example for reading and approving invoices

Mai has the `invoice-reviewer` role in unit `branch-A`. The organization wants Mai to read invoices in that unit, while approval must also follow business limits and separation-of-duties rules.

The pseudocode below illustrates the layers of checks. It is not the configuration of any specific product:

```text
evaluate(subject, action, invoice, context):
    if not subject.authenticated:
        return DENY("AUTHENTICATION_REQUIRED")

    if not subject.active:
        return DENY("SUBJECT_INACTIVE")

    if not trustedContextIsFreshEnough(context):
        return DENY("REQUIRED_CONTEXT_UNAVAILABLE")

    if not hasActiveRole(subject, "invoice-reviewer", invoice.branch):
        return DENY("ROLE_OR_SCOPE_MISMATCH")

    if action == "invoice.read":
        return ALLOW

    if action == "invoice.approve":
        if invoice.createdBy == subject.id:
            return DENY("SELF_APPROVAL_FORBIDDEN")

        if not withinApprovalLimit(subject, invoice):
            return DENY("APPROVAL_LIMIT_EXCEEDED")

        if not context.meetsSensitiveActionAuthenticationPolicy:
            return STEP_UP_REQUIRED

        return ALLOW

    return DENY("ACTION_NOT_GRANTED")
```

`STEP_UP_REQUIRED` is an intermediate result: the system has not executed the action yet and must complete the appropriate additional authentication step before re-evaluating. It is not a form of conditional allow that the application can skip.

Attributes such as the invoice's unit, creator, and approval limit must be retrieved from trusted server-side data. Active roles must also be looked up or verified through the system's authorization mechanism. Do not take these values directly from a client-supplied body.

Additional MFA can increase certainty about authentication. It does not turn someone without a role into someone with a role, does not expand limits, and does not disable the rule forbidding self-approval.

The example also shows that the same level of control is not necessarily required for every action. Reading a record and approving a payment can carry different risk levels, so access conditions are designed accordingly.

## 7. "Continuous verification" does not mean continuously re-entering passwords

The re-evaluation principle does not require users to enter a password or perform MFA before every API call. Systems can use sessions, tokens, permission states, context signals, and events to make decisions according to resource protection requirements.

Distinguish between:

- **Checking every protected request:** determining whether the request has evidence and permissions appropriate to the current action.
- **Re-authentication:** requiring the principal to prove identity again under defined conditions.
- **Session re-evaluation:** determining whether the session may continue, needs restriction, or must terminate after a change.
- **Permission revocation:** removing a permission or authorization relationship; actual effectiveness still depends on how the system checks and stores state.

Events that can trigger re-evaluation include an account being disabled, a role being revoked, a device no longer meeting conditions, signs of session hijacking, or a request to perform a more sensitive action.

Do not assume that locking an account invalidates all issued access tokens instantaneously. A self-contained token can continue to be accepted while still within its lifetime if the recipient only validates the token and has no mechanism for additional state updates.

The design must define revocation latency requirements and choose how to satisfy them: appropriate token lifetimes, state checks, session invalidation, policy updates, or event-response mechanisms supported by the system. There is no single token lifetime suitable for every resource.

Decision caches must also be bounded and invalidated appropriately. If a cache holds an allow result for too long after permissions change, theoretical re-evaluation will not be effective in practice.

## 8. Applying to human and workload identities

### 8.1. Users and privileged accounts

For users, identity provisioning sources, authentication, recovery methods, memberships, permissions, and sessions must all be managed. An account that no longer belongs to the organization yet remains active is invalid input for every downstream policy.

For administrators, the more sensitive the permission, the clearer the scope, duration of use, and session conditions must be. Privileged accounts should not become accounts used for all day-to-day activities.

Employees, partners, and guests all require an access lifecycle. A guest account that was validly invited should not retain indefinite permissions after the collaboration has ended.

### 8.2. Services, applications, and automated tasks

Workloads must also have their own identities and permissions. Two services being on the same network or in the same deployment cluster does not mean they are allowed to call every API on each other.

A workload identity should be tied to its required function and scope. For example, a reporting service may read authorized data without having permission to edit IAM policies or manage accounts.

A certificate-authenticated connection can prove the identity of a participant according to the designed mechanism. It does not by itself fully determine which business operations that party is allowed to perform. Channel authentication and resource authorization remain two distinct responsibilities.

When a service acts on behalf of a user, the system must also distinguish the requesting user from the executing workload. Broad permissions of the service should not automatically let the user request any action through that service. Policy must clearly express the delegation model and resource scope.

Do not use a personal admin account's password as a shared identity for automated tasks. That practice mixes permissions, audit accountability, and lifecycles of a human with a workload.

## 9. Role of MFA, SSO, and OAuth/OIDC

Familiar IAM mechanisms support Zero Trust, but they do not replace the full principle:

| Mechanism | Contribution | What still needs control |
| --- | --- | --- |
| MFA | Increases authentication certainty compared to relying on a single factor | Recovery, session hijacking, business permissions, and limitations of the MFA method |
| SSO | Centralizes login experience and part of session policy | Each application must still enforce its own permissions |
| OIDC | Supports authentication and passing identity information between parties per protocol | Token validation, trust configuration, and proper account linking |
| OAuth | Supports granting delegated access to clients | Scope, audience, resources, business policies, and token lifecycle |
| RBAC/ABAC | Expresses permissions and authorization conditions | Permission data quality, scope, and enforcement location |
| Privileged access management | Controls use of sensitive permissions | Permission lifecycle, task scope, sessions, and actual auditing |

Do not conclude a system satisfies Zero Trust just because MFA is enabled, SSO is deployed, or all applications moved to one login protocol. A hijacked SSO session or an over-privileged service can still cause major impact if resource-level controls are lacking.

Zero Trust also does not make network protection layers obsolete. Network segmentation and connection controls still help reduce the exposure surface; they are combined with authentication and authorization rather than used as the sole evidence to allow access.

## 10. Operating when conditions or components fail

Authorization evaluation depends on data sources and enforcement components. Therefore, designs must also account for cases where a context source updates slowly, is unreachable, or returns errors.

For actions requiring mandatory conditions, an inability to verify a condition must not automatically turn into allow. For example, the system failing to fetch account state does not mean the account should be treated as active.

Recovery policies may vary by resource: denying a privileged change, maintaining a pre-designed limited read scope, or using verified state within an allowed validity window. Every case must have clear bounds, observability, and a risk basis; never silently bypass authorization when the policy service fails.

Emergency access must also be designed in advance: who may use it, within what scope, how it is authenticated, how it is recorded, and how it is reviewed after the event. It is not a check-bypass branch for any user when normal login encounters difficulty.

Logs need to link principal, session, action, resource, scope, decision, and outcome. Do not log passwords, MFA codes, or secret tokens. Read access to monitoring data and retention periods must also be appropriately managed.

## 11. Common misconceptions

| Misconception | Why is it inaccurate? | Appropriate perspective |
| --- | --- | --- |
| Inside the corporate network means trusted | The network can contain compromised devices or workloads | Network is context; access still requires identity and permissions |
| Successful MFA is enough | Authentication does not establish all business permissions | Evaluate permissions and conditions separately for resources and actions |
| Zero Trust is a product | A single tool cannot automatically fix all permission relationships and access paths | It is a principle implemented across multiple components and processes |
| MFA is required on every API call | Confuses request verification with interactive authentication | Use sessions, evidence, and policy-driven re-evaluation |
| A valid token may call every service | Tokens have intended scope and audience | Verify evidence, then evaluate permissions at the resource |
| Removing from a group revokes everywhere instantly | Tokens, sessions, and caches may still retain old state | Design and verify actual revocation latency |
| A risk score replaces all permissions | Risk signals do not create missing business permissions | Combine risk with permissions and mandatory conditions |
| Only users need protection | Workloads can also be abused or carry excessive permissions | Manage both human and machine identities |

## 12. Starting from a concrete access flow

A verifiable way to implement this is to pick one critical resource and one workflow, rather than merely changing login slogans across the entire organization.

First identify the principal, identity source, action, target data, and enforcement point. Then define least-privilege permissions along with mandatory conditions for that flow. Clarify data sources, acceptable freshness, and behavior when evidence is missing.

Next, verify both the allow path and the deny paths:

- A valid principal with sufficient permissions can complete the work within scope.
- A valid login lacking permission is still denied.
- Changing a resource ID, unit, or tenant does not expand scope.
- A missing mandatory signal does not result in granting un-designed permissions.
- Account or permission revocation takes effect per defined requirements.
- Privileged actions and workload access can be traced.
- A failure in one component does not create an uncontrolled check-bypass path.

The Zero Trust identity principle is reflected through these decisions: verifying sufficient evidence, granting the right permissions to the right resources, enforcing limits, and adjusting access when state is no longer appropriate.
