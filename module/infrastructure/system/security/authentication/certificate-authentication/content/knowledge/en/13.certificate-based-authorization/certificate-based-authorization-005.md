# Checking Permissions at the Operation and Specific Requested Resource Level

After authenticating a digital certificate, the system knows the connecting peer controls the private key corresponding to an identity confirmed by a CA under policy. However, a valid identity does not mean the peer is permitted to perform every operation or access all data. The system must make an authorization decision for **each operation on each specific resource**.

For example, a certificate may confirm a service is `reporting-service`. That identity may be allowed to read reports within a given scope, yet prohibited from modifying payment data, deleting another unit's reports, or altering administrative configurations. If the system only checks the certificate once at connection establishment and trusts all subsequent requests, an authenticated connection can become an overly broad access channel.

This lesson explains how to construct authorization decisions from principal, action, resource, and context; how to enforce permissions at the object and operation level; and how to handle multi-resource requests, state changes, default deny, and decision logging. The content falls within general security scope, independent of programming language and deployment platform.

## 1. Authentication and Authorization Answer Two Different Questions

Authentication answers "who is the peer and is the identity proof valid?". Authorization answers "what is that peer allowed to do, on which resource, and under what conditions?".

With certificate authentication, an overview workflow comprises:

1. Verify the certificate path to an accepted trust anchor.
2. Check validity period, revocation status, purpose, and certificate constraints.
3. Verify the peer proves control of the corresponding private key.
4. Map the authenticated identifier to an internal principal, such as a user, service, or device.
5. Evaluate the principal's permissions for the requested operation and resource.
6. Execute the operation only if the authorization decision permits it and all other mandatory checks pass.

```text
Certificate + proof of key possession
              │
              ▼
   Identity authentication
              │
              ▼
    Authenticated principal
              │
              ▼
  Request: principal + action + resource
              │
              ▼
      Policy evaluation
              │
        ┌─────┴─────┐
        ▼           ▼
      Permit       Deny
        │           │
        ▼           ▼
   Execute      Reject request
   operation    and log appropriately
```

A valid certificate does not inherently grant read, write, delete, or administrative rights. Similarly, a successfully mapped principal is not automatically permitted to access every resource. Both decisions must remain separate to avoid turning possession of a valid certificate into broad access rights.

## 2. Decision Model: Who Does What on Which Resource?

An authorization decision should be built from at least three components:

- **Principal:** the authenticated identity mapped into the governance domain, e.g., `service-reporting` or a user account.
- **Action:** the specific operation requested, e.g., read, create, update, delete, approve, or export data.
- **Resource:** the specific target object acted upon, e.g., a report, an invoice, a record, or a group of devices.

The decision may also depend on **context**, such as tenant, account status, time, data sensitivity level, device posture, request origin, or session assurance level.

A conceptual representation:

```text
AuthorizationRequest = {
    principal: authenticated principal,
    action: requested operation,
    resource: target resource,
    context: current context
}

Decision = policy.evaluate(AuthorizationRequest)
```

For example, `service-reporting` may be allowed to `read` reports in tenant `north`, yet denied `delete` on that same report and denied `read` on reports belonging to tenant `south`. Checking only a generic role like `reporting-service` without checking action and resource misses these critical boundaries.

## 3. Determining a Trusted Principal from a Certificate

Before checking permissions, the system must determine the principal consistently. The principal should be a stable internal identifier created or managed under a controlled workflow.

Information sources that can support mapping include:

- SAN URI or `otherName` under a CA-verified identity profile.
- Issuer namespace combined with a certificate identifier or governed attribute.
- A device or service identifier registered in the identity management system.
- A mapping record linking verified certificates to internal principals.

Never grant permissions directly from an arbitrary CN, OU, or Subject DN string. These fields can collide, change, or carry descriptive meaning rather than authority. Even a trusted CA does not mean every attribute written by the CA into a certificate can be used as an administrative role. Only attributes specified, verified, and constrained by the issuance profile should enter the decision.

The system must deny or route requests to a separate workflow if:

- The certificate is valid but cannot be mapped to a principal.
- One identifier matches multiple principals and cannot be disambiguated by policy.
- The issuer is not authorized to issue that type of identity.
- The principal is locked, disabled, or no longer permitted for use.
- Attributes required for policy are missing, malformed, or untrustworthy.

Never automatically create a privileged principal simply because a new certificate appears. Principal registration and permission assignment require separate governance workflows.

## 4. Checking Permissions Per Action

A principal may be permitted to perform one action while forbidden from performing another action on the same resource. Therefore, permissions must be described at the specific operation level rather than a generic flag like `authenticated` or `trusted`.

Examples of distinct actions on the same record:

| Action | Meaning | Separately Grantable Permission |
|---|---|---|
| `read` | View contents | May be allowed for data within assigned scope |
| `create` | Create a new object | May be constrained by object type and tenant |
| `update` | Modify attributes | May be limited to modifying specific fields |
| `delete` | Delete an object | Usually requires separate permission and stricter conditions |
| `approve` | Approve or confirm | May require a role independent from the creator |
| `export` | Export or download data | May need extra conditions because data leaves the control domain |
| `administer` | Modify configuration or permissions | Granted only to approved administrative principals |

Never infer that `read` permission includes `export`, or that `update` permission includes `delete`. If two actions carry different security impacts, they must be represented and checked separately.

### 4.1. Checking Both Action Type and Scope of Change

An `update` request might modify ordinary descriptive fields or sensitive fields like owner, tenant, approval state, or access permissions. If the system only checks whether the action is `update`, a principal could alter fields beyond its duties.

Policies can break operations down further, for example:

- `update-description`: edit descriptive text.
- `change-owner`: transfer ownership.
- `change-classification`: alter data classification level.
- `grant-access`: grant permissions to another principal.
- `approve-payment`: approve a transaction.

If actions cannot be split, the system must inspect specific fields and values before applying changes. Authorizing an operation does not automatically authorize all side effects of that operation.

## 5. Checking Permissions on Each Specific Resource

Permission at the resource-type level does not imply permission on every object of that type. A principal may read reports for its own tenant while barred from reading another tenant's reports. An individual may update records they manage while barred from editing another person's records.

Object-level authorization must verify:

- Does the resource exist and belong to the right governance domain?
- Which tenant, organization, project, or owner does the resource belong to?
- Does the principal have a valid relationship with the resource?
- Do the resource's classification and state permit the operation?
- Are there specific constraints on that resource, such as locks, archival, approvals, or legal holds?

For example, `read-report` permission may be granted to the reporting service, but only for resources whose `tenant_id` attribute matches the tenant assigned to the principal. Changing the resource ID in the request must never allow the service to access out-of-scope data.

### 5.1. Preventing Object Access Flaws via Guessable IDs

A common flaw occurs when a system verifies the authenticated principal but fails to check permissions on the object ID submitted in the request. If a caller changes the ID from `report-100` to `report-101`, the system may return someone else's data despite a completely valid TLS session and certificate.

This is an object-level access control failure. Hard-to-guess IDs do not replace authorization checks. Every read, edit, delete, or export of an object must verify the relationship among principal, action, and the exact target resource.

## 6. RBAC and ABAC in Certificate-Based Authorization

Two commonly used models are Role-Based Access Control (RBAC) and Attribute-Based Access Control (ABAC). They can be combined.

### 6.1. RBAC: Granting Permissions Through Roles

RBAC assigns principals to one or more roles; roles contain sets of permitted actions on certain resource types.

Example:

| Principal | Role | General Permissions |
|---|---|---|
| `svc-reporting` | `report-reader` | Read reports within configured scope |
| `svc-report-writer` | `report-editor` | Create and update assigned reports |
| `svc-audit` | `audit-reviewer` | Read logs and export audit reports per policy |
| `svc-admin` | `security-admin` | Administer policies within approved scope |

Certificates help authenticate the principal; the identity management system assigns the principal to roles. Never infer roles solely from CN or OU strings unless the CA has a clear issuance profile and governance mechanism for that attribute.

### 6.2. ABAC: Decisions Based on Attributes

ABAC evaluates attributes of the principal, resource, action, and context. For example, allow reading when:

- Principal has type `service`.
- Principal is assigned `tenant_id = north`.
- Resource has `tenant_id = north`.
- Resource classification does not exceed permitted level.
- Action is `read`.
- Certificate and authentication session still satisfy policy.

ABAC fits when decisions depend on multiple attributes and conditions. However, attributes must come from trusted sources. Attributes from certificates are trustworthy only within accepted CAs and issuance profiles; resource attributes must come from authoritative data stores, never from caller-submitted values.

### 6.3. Combining RBAC and ABAC

A design may use RBAC to determine baseline action groups, then use ABAC to constrain tenant, owner, data classification, and context. For example, the `report-reader` role permits reading reports generally, while ABAC allows reading only reports belonging to the tenant bound to the principal.

Broad roles should never override resource constraints. Even if a principal holds an administrative role, policies still must specify administrative scope, sensitive actions, and approval requirements.

## 7. Building Policies by Principal, Action, Resource, and Context

A rule may be described in the form:

```text
PERMIT when:
  principal.status == "active"
  AND principal.role == "report-reader"
  AND action == "read"
  AND resource.type == "report"
  AND principal.tenant_id == resource.tenant_id
  AND resource.classification <= principal.clearance
  AND session.authentication_level >= required_level
```

This rule only illustrates decision structure. Production systems must clearly define sources, data types, default values, and behavior when attributes are missing or cannot be checked.

A sound policy must answer:

1. Which principals may perform the action?
2. Which actions are permitted?
3. On which resource types and individual objects?
4. Which principal and resource attributes must match?
5. Which contextual conditions must be satisfied?
6. When multiple allow and deny rules apply, which combining rule takes effect?
7. When no matching rule exists or data is incomplete, what does the system do?

Rules must be specific enough to be testable. A condition like "trusted services can access data" is too vague unless it specifies which service, which data, which operation, and which scope.

## 8. Default-Deny Principle and Conflict Handling

A secure authorization system should **deny by default**: if no explicit rule permits the request, the request is denied. This covers cases such as:

- Principal not found.
- Principal no longer active.
- Action or resource cannot be determined.
- Mandatory attributes are missing, invalid, or unreachable.
- No matching allow rule exists.
- Rules conflict and the combining policy yields no safe decision.

A common combining model is "deny overrides": if any deny rule applies, the request is denied even if another rule permits it. Some systems use priority ordering or other combining algorithms, which must be clearly defined and tested. Configuration loading order or random record order must never decide permissions.

Policy service failures, attribute read errors, or timeouts must also have defined behavior. For sensitive operations, inability to check permissions should generally result in denial rather than falling back to stale permissions or default allow.

## 9. Do Not Trust Caller-Supplied Attributes

In a request, a client may send fields such as `user_id`, `tenant_id`, `role`, `owner`, or `scope`. These fields are input data, not trustworthy proof that the client is authorized to represent those values.

The system must fetch attributes from authoritative sources:

| Attribute | Source to Use |
|---|---|
| Principal ID | Mapping result from authenticated certificate and identity management system |
| Issuer or CA domain | Certificate chain validation and trust policy result |
| Principal's tenant | Principal management record or CA-verified attribute under an approved profile |
| Resource's tenant/owner | Authoritative resource database or management service |
| Roles | Permission management system, not arbitrary CN strings |
| Account status | Current account management source |
| Certificate status | Certificate validation workflow and revocation data per policy |
| Data sensitivity level | Metadata managed by data owner or classification system |

If a request contains a caller-supplied `tenant_id`, the system may use it to locate the target resource, yet must cross-check it against the actual tenant of both the principal and the resource from trusted sources. Never use that value as the sole basis to grant access.

## 10. Enforcing Permissions at Every Operation Execution Point

Checking permissions at the UI or API gateway layer is useful, but insufficient if other access paths can directly call business services or data stores. Decisions must be enforced at the authoritative boundary for the operation and resource.

Principles:

- Check on the server side or authoritative decision component, rather than relying on clients hiding UI buttons or fields.
- All paths leading to the same operation must enforce equivalent policies.
- Check access via APIs, background jobs, queues, admin interfaces, or batch workflows alike.
- Never trust that a single check at TLS connection establishment replaces per-request business authorization.
- For state-changing operations, verify permissions right before committing changes or ensure conditions remain valid within the transaction.
- Never allow an intermediary component to fabricate a stronger principal or role than the authenticated identity.

If a gateway authenticates the certificate and forwards the request to a backend service, principal information must travel over a trusted channel protected from tampering. The backend service must verify the identity assertion's source and still enforce permissions on the resources it manages.

## 11. Checking Permissions Across Multiple Resources and Batch Operations

A single request may affect multiple objects, such as exporting a set of reports, updating multiple records, or deleting a group of resources. Never check permissions on the first object and assume all remaining objects share the same scope.

Two common handling approaches:

- **Per-object check:** evaluate permissions for each action/resource pair. This is explicit, though potentially costly for large sets.
- **Constrained-set check:** identify a resource set via a query already constrained by the principal's permissions, then apply the operation only to the allowed result set.

If a batch request contains both permitted and unpermitted resources, policy must clearly define behavior:

- Deny the entire request to preserve atomicity.
- Process only permitted objects and return partial results, if business rules permit.
- Split the request into groups by permission and execute under controlled workflows.

Never silently skip denied objects if doing so misleads callers into believing the entire request succeeded. Partial results must clearly indicate status without leaking data about objects the caller is unauthorized to access.

## 12. Checking Permissions When Resources or State Change

A pre-computed authorization decision can become stale if ownership, tenant, resource state, or principal permissions change before the operation completes. This is a form of time-of-check to time-of-use (TOCTOU) issue.

For example, the system verifies a principal has permission to update a record. Before writing data, the record moves to another tenant or the principal's permissions are revoked. If the system uses stale results without ensuring consistency, the operation may exceed the new scope.

Measures:

- Perform permission checks as close to execution time as possible.
- Use transactions or appropriate locking so resource attributes cannot change between check and update.
- For long-running tasks, re-check permissions or state before high-impact steps.
- When permissions are revoked, provide mechanisms to invalidate decision caches or bound cache lifetimes.
- Never use cached authorization results indefinitely simply because the certificate remains valid.

For reading sensitive data, consider the moment data is retrieved and returned. For writing, ensure allowed conditions remain valid at commit time.

## 13. Certificates, TLS Sessions, and Permission Freshness

Certificates typically authenticate identity during the TLS handshake. Connections may stay open long-term or resume via session tickets/PSKs. However, a principal's permissions can change faster than certificate or TLS session lifetimes.

For example, a service holds a valid certificate yet has been removed from the `report-reader` role. If the system checks the certificate only at connection time and caches permissions until the connection closes, the service can continue reading data after its permissions are revoked.

Therefore:

- Check principal status and permissions per policy at request time or using clearly bounded caches.
- Distinguish certificate revocation from permission revocation. A certificate may remain cryptographically valid while the principal is locked or loses a role.
- When a certificate is revoked or key compromised, handle both open connections and resumable sessions per policy.
- When permissions change, invalidate decision caches and related application sessions as needed.
- Never infer current permissions solely from a previously established TLS session.

## 14. Delegation and Acting on Behalf of Another Subject

A service may call another service on behalf of a user or another principal. In such cases, distinguish the direct connection identity from the identity on whose behalf the request is made.

For example, `gateway-service` establishes mTLS to `document-service`, executing a request on behalf of user `user-42`. The mTLS certificate authenticates `gateway-service`; it does not prove that `user-42` was authenticated or authorized that action.

A secure delegation mechanism must:

- Verify the direct connection principal.
- Verify the delegation assertion or token issued by a trusted source.
- Bind the assertion to the represented subject, audience, lifetime, and action scope.
- Constrain intermediary service permissions to prevent self-escalation of user privileges.
- Record both the direct calling principal and the represented principal in audit logs.
- Apply combined policy: the calling service is authorized to delegate and the represented subject is authorized to perform the corresponding action.

Never pass a bare `user_id` field inside an internal request and treat it as trustworthy delegation. Delegation context must have verified provenance and integrity.

## 15. Decision Logging and Auditing

An authorization decision requires enough information to explain why a request was allowed or denied. Logs may record:

- Mapped principal ID.
- Issuer namespace or certificate reference needed for investigation.
- Requested action and resource type.
- Resource identifier at an appropriate level, without unnecessarily exposing sensitive data.
- Attributes and policies involved in the decision.
- `permit` or `deny` outcome and reason code.
- Timestamp, request origin, and correlation ID.
- Direct principal and represented principal, if delegation applies.

Never write private keys, passwords, secret tokens, or full sensitive resource contents into logs. Logs must be protected from tampering, access-restricted, and retained per policy. Logging should be sufficient to detect anomalous access, such as a principal reading excessive resources or repeatedly probing out-of-scope IDs.

## 16. Policy Example for a Reporting Service

Suppose a system has certificate-authenticated service principals. Each principal maps to a tenant and a role. A simple policy might be:

| Principal/Role | Action | Resource | Condition | Outcome |
|---|---|---|---|---|
| `report-reader` | `read` | Report | Same tenant, principal active | Permit |
| `report-reader` | `export` | Report | Only with separate export permission and exportable data | Permit or Deny per condition |
| `report-reader` | `delete` | Report | No allowing rule | Deny |
| `report-editor` | `update` | Report | Same tenant; no owner or classification change | Permit |
| `report-editor` | `change-owner` | Report | Requires separate permission and approval | Deny if condition missing |
| `security-admin` | `grant-access` | Another principal's permissions | Approved and within administrative scope | Permit per condition |

A report read request must be evaluated using actual principal and resource data:

```text
principal = authenticatedPrincipal()
resource = loadResourceFromAuthoritativeStore(request.resourceId)

decision = evaluate(
    principal = principal,
    action = "read",
    resource = resource,
    context = currentRequestContext
)

if decision == PERMIT:
    return resource.data
else:
    denyRequest()
```

This snippet is illustrative pseudocode, independent of any specific API or language. The key point is that the resource is loaded from an authoritative store, after which policy checks tenant and permissions on the exact object. Never use a client-sent `tenant_id` as the sole attribute for deciding access.

## 17. Common Pitfalls

- **Treating a valid certificate as sufficient permission:** authentication only confirms identity and key control; authorization must still be evaluated separately.
- **Checking roles without checking resources:** principals may access objects belonging to other tenants or owners.
- **Using CN/OU directly as roles:** descriptive fields are not inherently verified permission attributes.
- **Checking permissions only at the UI or gateway:** alternate access paths can bypass that enforcement layer.
- **Checking only coarse actions:** `update` permission might unintentionally permit modifying sensitive fields or altering access controls.
- **Trusting caller-submitted resource IDs:** an ID only identifies the target object; it does not prove the caller has permission to access it.
- **Defaulting to allow when no policy is found:** errors or missing data can turn into unauthorized access.
- **Caching permissions for too long:** permissions are revoked while stale decisions continue to be used.
- **Failing to check each object in batch requests:** one permitted object can open access to others.
- **Confusing connection principal with represented subject:** mTLS authenticates the intermediary service, not the end user behind it.
- **Failing to log denial reasons:** impedes investigation and detection of resource probing.

## 18. Authorization Testing Matrix

Testing must cover principal, action, resource, and context—not merely whether the certificate is valid.

| Case | Expected Outcome |
|---|---|
| Active principal with `read` permission on same-tenant resource | Permit |
| Same principal requests `delete` when holding only `read` permission | Deny |
| Principal holds right role, but resource belongs to another tenant | Deny |
| Caller changes resource ID to an out-of-scope object | Deny |
| Principal cannot be mapped from certificate | Deny or route to separate enrollment flow; do not auto-grant permissions |
| Valid certificate, but principal is locked | Deny |
| Resource tenant attribute cannot be retrieved | Deny for operations requiring that attribute |
| `update` request modifies only permitted fields | Permit if all other conditions pass |
| `update` request alters owner or access permissions without separate privilege | Deny |
| Batch request contains both permitted and unpermitted objects | Enforce published atomic or partial-result policy; never silently skip |
| Permissions revoked while long-running task is in progress | Re-check before impactful steps or commit per policy |
| Service calls on behalf of user with invalid assertion | Deny delegation |
| Calling service has permission, but represented user lacks permission | Deny per combined policy |
| Policy service unavailable | Deny for operations requiring fresh decisions, unless a clearly defined safe fallback policy exists |

Test happy paths, permission failures, boundary inputs, non-existent resources, missing attributes, and mid-session permission changes. Tests must verify that no alternate access path bypasses object-level checks.

## 19. Pre-Operation Review Checklist

For each certificate-based request, confirm:

- Certificate verified against appropriate trust anchor and policy.
- Proof of private key possession verified in the current session.
- Certificate identifier mapped to a stable principal, without relying directly on arbitrary CNs.
- Principal is active and currently holds permissions.
- Action is specifically defined, including security-impacting side effects.
- Resource is loaded from an authoritative source and checked at the individual object level.
- Tenant, owner, classification, and relationship to principal are verified.
- Necessary context comes from trusted sources rather than caller self-assertion.
- Policy applies default deny and explicit conflict-resolution rules.
- Every operation execution path checks permissions at an authoritative boundary.
- Batch requests have clear partial/atomic behavior.
- Permissions are re-checked when state could change before operation completion.
- Delegation is verified and constrained by audience, lifetime, and scope.
- Decisions are logged sufficiently for auditing without exposing secrets.
- Permission changes, certificate revocations, and session states are enforced per policy.

## 20. Key Principles to Remember

Digital certificates help verify identity and private key control; they do not inherently grant access rights. An authorization decision must evaluate the authenticated principal, specific action, specific resource, and trusted context. Read permission does not automatically include edit, delete, or export; permission on a resource type does not automatically include every object of that type.

Secure design requires mapping certificates to stable principals, sourcing attributes from authoritative registries, enforcing permissions at the operation execution boundary, defaulting to deny when conditions are missing, and properly handling multi-resource requests. Permissions must also be evaluated with appropriate freshness because certificates, TLS sessions, account states, and policies have distinct lifecycles. Execute the operation only after an allow decision applies to the exact principal, action, and resource.

## Standard References

- NIST SP 800-162 — Guide to Attribute Based Access Control (ABAC) Definition and Considerations.
- NIST SP 800-207 — Zero Trust Architecture.
- RFC 5280 — Internet X.509 Public Key Infrastructure Certificate and Certificate Revocation List (CRL) Profile.
