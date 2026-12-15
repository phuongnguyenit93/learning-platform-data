# Authorization vs. Entitlement

## 1. Why Distinguish the Two Concepts?

In a system, the question **"what permissions has the user been granted?"** differs from the question **"is this specific request allowed to be executed right now?"**.

- **Entitlement** describes a right, capability, or privilege that has been **granted to a subject or scope**: a user belongs to the admin group, an employee has permission to view reports, a tenant purchased the data export feature, or an account has access to a specific object.
- **Authorization** is the process of **evaluating an access request** against policies and current facts to decide whether to allow or deny, and then enforcing that decision.

For example, a company purchased a plan with the report export feature (the tenant has entitlement `reports.export`). Employee An has the `analyst` role. However, An still cannot export a report belonging to another company, an unapproved report, or a report requiring multi-factor authentication when An's login session does not meet that condition. **Having an entitlement does not mean every request using that entitlement is allowed.**

In the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, this distinction forms the basis for designing permissions around **subject – action – resource – context**, combining RBAC, ABAC, object-level permissions, and tenant boundaries, while enforcing and auditing decisions on the server.

## 2. Definitions and Role in the System

| Aspect | Entitlement | Authorization |
| --- | --- | --- |
| Core question | Which permissions/capabilities **have been granted** to the subject or tenant? | Is the subject **allowed to perform this action** on this resource, in this context? |
| Nature | A state that is granted, assigned, or revoked; typically stored and governed | A decision applying policy to **a specific request** |
| Common inputs | Provisioning workflows, groups, roles, ACLs, service plans, approvals | Authenticated identity, entitlements, policies, resource attributes, tenant, timestamp, session assurance level |
| Output | Set of active roles, permissions, feature rights, or access relationships | `ALLOW` or `DENY` (optionally with reasons, obligations, conditions) |
| When does it change? | Upon new grants, plan upgrades, transfers, expiration, or revocation | Whenever **each request** is evaluated; the outcome can change even when entitlements do not |
| Typical location | Identity and access governance (IAM/IGA), subscription systems, permission databases | Middleware/API/service, policy decision point (PDP), policy enforcement point (PEP) |

**Authentication** is a separate step: verifying who the subject is or whether the session is valid. Successful authentication only provides a trusted identity as an input; it does not automatically grant access.

Related terminology:

- **Permission** is the right to perform an action on a resource type or scope, such as `report:read` or `report:export`.
- **Role** is a bundle of responsibilities/permissions commonly used in RBAC, such as `viewer`, `analyst`, `admin`; **role assignment** is one form of entitlement.
- **Entitlement** can be a permission, role, object-level right, membership relationship, or product feature entitlement. In access governance, the term usually means **granted rights**; in SaaS, it also refers to **capabilities enabled by a subscription plan**. Its exact meaning must be clearly defined in each system's data model and APIs.
- **Policy** is an evaluation rule, e.g., "Analysts may only export finalized reports in their tenant when MFA is present". Entitlement is one of the facts a policy may use.

> Memory tip: entitlement answers **"what was granted?"**; authorization answers **"is this request permitted?"**. A very simple policy may only check an entitlement, yet the decision must still be evaluated and enforced at the access point.

## 3. Flow from Granted Rights to Runtime Decisions

```mermaid
flowchart TD
    A["Request: subject + action + resource"] --> B["Authenticate session and verify trusted tenant"]
    B --> C["Load granted roles / entitlements / relationships"]
    C --> D["Load resource attributes and context"]
    D --> E{"Evaluate policy"}
    E --> H["Record audit decision"]
    H -->|ALLOW| F["Server executes action"]
    H -->|DENY| G["Server denies access"]
```

To avoid confusion, separate two groups of activities:

1. **Granting and managing entitlements (provisioning/governance):** admins assign roles, systems sync groups from identity providers, managers approve access requests, or subscription systems update features. This state requires an owner, scope, expiration date, and revocation mechanism.
2. **Evaluating and enforcing authorization (runtime):** when an API is called, the server identifies the subject, action, target object, and context; looks up relevant entitlements; applies policies; and actually blocks or allows the operation. Simply hiding a button in the UI does not replace this step.

In a PDP/PEP architecture, the **PDP** computes decisions according to policies; the **PEP** ensures an action is not performed without receiving an allow decision. Both functions can live in the same service in small systems, or be split into separate components in large systems.

## 4. Practical Example: Report Export in a Multi-Tenant SaaS

Suppose a report management application has the following data:

| Component | Illustrative value | Meaning |
| --- | --- | --- |
| Subject | An, member of tenant `T_A` | Authenticated identity |
| Tenant entitlement | `reports.export` | Service plan allows the **tenant** to use report export |
| User entitlement | Role `analyst` in `T_A` | Role permits performing `report:export` according to the permission matrix |
| Resource | Report `R17`, belongs to `T_A`, status `finalized` | Resource to be checked at the object level |
| Context | MFA-verified session | Security condition for sensitive operation |

Illustrative policy:

```text
ALLOW export(report) IF AND ONLY IF:
  user is an active member of the active tenant
  AND tenant has entitlement "reports.export"
  AND user's role in the tenant permits "report:export"
  AND report.tenantId == tenant.id
  AND report.status == "finalized"
  AND session satisfies MFA
OTHERWISE: DENY
```

With the **same user and same entitlements**, the outcome changes by request:

| Scenario | Result | Why? |
| --- | --- | --- |
| An exports `R17` in `T_A`, report finalized, valid MFA | `ALLOW` | All conditions satisfied |
| An tries to export report `R90` belonging to `T_B` | `DENY` | Violates tenant boundary, even with identical role name |
| An exports `R18` in `draft` status | `DENY` | Resource state policy disallows |
| An exports `R17` after session no longer satisfies MFA | `DENY` | Security context not met |
| Tenant `T_A` cancels plan containing `reports.export` | `DENY` | Feature entitlement revoked |

Here, **two distinct layers of entitlement** exist: the **tenant's** feature entitlement and the **user's** action entitlement within the tenant. Neither is sufficient on its own if the resource or context does not satisfy conditions. A tenant entitlement must never be treated as proof that every member of the tenant has permission to export every report.

### Server-Side Enforcement Pattern

The TypeScript snippet below illustrates a **pure decision function** and API checkpoint. Data/session access functions are hypothetical interfaces to focus on security logic:

```ts
type Role = "viewer" | "analyst" | "admin";

type ExportContext = {
  tenant: { id: string; entitlements: ReadonlySet<string> };
  membership: { tenantId: string; role: Role; active: boolean } | null;
  report: { id: string; tenantId: string; status: "draft" | "finalized" } | null;
  mfaVerified: boolean;
};

// Every condition must pass; missing data defaults to deny.
function canExportReport(ctx: ExportContext): boolean {
  const { tenant, membership, report, mfaVerified } = ctx;
  if (!membership || !report) return false;

  const roleMayExport = membership.role === "analyst" || membership.role === "admin";
  return (
    membership.active &&
    membership.tenantId === tenant.id &&
    tenant.entitlements.has("reports.export") &&
    roleMayExport &&
    report.tenantId === tenant.id &&
    report.status === "finalized" &&
    mfaVerified
  );
}

async function handleExportReport(request: Request, reportId: string) {
  const session = await requireAuthenticatedSession(request);
  // Verify selected tenant based on session and membership on the server.
  const tenant = await getVerifiedActiveTenant(session);
  const membership = await getMembership(session.userId, tenant.id);
  // Query with tenant condition to avoid exposing/misreading another tenant's object.
  const report = await findReport({ id: reportId, tenantId: tenant.id });

  const allowed = canExportReport({
    tenant,
    membership,
    report,
    mfaVerified: session.mfaVerified,
  });
  await auditAccessDecision({
    subjectId: session.userId,
    tenantId: tenant.id,
    action: "report:export",
    resourceId: reportId,
    decision: allowed ? "ALLOW" : "DENY",
  });

  if (!allowed || !report) throw new ForbiddenError();
  return exportReportFromServer(report.id);
}
```

Trusted attributes (`session.userId`, valid tenant, membership, entitlements, report status) must be authenticated or queried from server-side sources. A client-sent report ID **is only a request to select an object**, not proof of permission. In real implementations, changes in permissions and state between check and execution must be controlled for sensitive operations; transactions or re-checking close to write/execution time may be used.

## 5. Relation to RBAC, ABAC, ACL, and Tenants

| Approach | How is entitlement represented? | What else must authorization examine? |
| --- | --- | --- |
| **RBAC** (Role-Based Access Control) | Assign role `editor` to user; role has permission `document:update` | Is the user in the right tenant/scope for the role? Does the document allow editing in its current state? |
| **ABAC** (Attribute-Based Access Control) | Entitlements like groups or clearance levels can be input attributes; attributes like department are not implicitly entitlements | Match attributes of subject, action, resource, and context, such as `department`, `classification`, access hours |
| **ACL / object-level permissions** | List of `read`/`write` permissions assigned directly to a subject or group on `document-123` | Verify the exact object, action, permission validity, and additional constraints |
| **Multi-tenancy** | Membership, tenant-scoped roles, and per-tenant feature entitlements | Ensure every query/job only touches data belonging to the verified tenant; do not trust client-declared `tenantId` |

There is no single way to store entitlements. Some systems store `(subject, permission)` pairs, some store roles and derive permissions, some store `(subject, relation, resource)` tuples or product rights `(tenant, feature)`. You must **standardize meaning, scope, and source of truth** before writing policies; for instance, `admin` in tenant A is not synonymous with system-wide `admin`.

## 6. Provisioning, Revocation, Caching, and Auditing

The separation between entitlement and authorization directly impacts the security lifecycle:

1. **Least-privilege provisioning:** entitlements should only be granted for the exact role, tenant, resource, or duration needed. Provisioning workflows should have owners and approvals where required.
2. **Effective revocation:** when an employee leaves a group, an account loses permissions, or a service plan expires, authorization must reflect the change promptly. If using JWTs carrying roles/permissions or entitlement caches, account for revocation latency, lifetimes, permission versions, and cache invalidation mechanisms.
3. **Deny by default:** missing membership, inability to load required policies, nonexistent resources, or missing mandatory information returns `DENY` under a safe policy; infrastructure failures should be logged and handled appropriately, never turning into default allow.
4. **Audit two distinct events:** log **entitlement changes** (who granted/revoked rights, for whom, what scope, when, reason/approval) and log **authorization decisions** (subject, action, resource, tenant, timestamp, decision, policy/version, and appropriate reason code). Do not include tokens, secrets, or unnecessary sensitive data in logs.
5. **Check at every access path:** REST/GraphQL APIs, background jobs, file downloads, list queries, bulk exports, and single-record operations all need corresponding policies; UI filters only improve user experience.

For APIs, `401 Unauthorized` typically signals **lack of valid authentication**; `403 Forbidden` signals **authenticated but denied permission**. A system may use `404 Not Found` to limit disclosing the existence of resources in another scope, provided this choice is consistent with API design.

## 7. Mistakes That Easily Cause Access Vulnerabilities

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Only checking `isAuthenticated` | Logged-in users view/edit resources not belonging to them | Check subject + action + resource + context on the server |
| Tenant has `reports.export` so every employee can export | Product entitlement equated with individual user permission | Combine tenant entitlement, membership, role, and object conditions |
| Trusting client-supplied role, `tenantId`, or `isAdmin` in request | Privilege escalation or cross-tenant access | Derive trusted scope from authenticated session and server-side data |
| Locking `/reports/export` only, skipping `/reports/{id}` or direct file download paths | Data leakage due to incomplete permission checks | Use shared enforcement points, check object-level permissions on every path |
| Using long-lived roles/entitlements in tokens without revocation strategy | Revoked permissions remain usable | Design appropriate lifetimes, permission versioning, re-lookups, or invalidation |
| Treating `DENY` as a UI error to ignore | Breaks control mechanism during exception handling | Clearly define `DENY` and policy errors; do not execute actions without `ALLOW` |

Especially dangerous is **Broken Object Level Authorization (BOLA/IDOR)**: an endpoint checks whether a person has `read` permission, but fails to check the **specific object** they are requesting. For example, changing `reportId=R17` to `reportId=R90` in the URL still returns data from another tenant. Entitlements may be completely accurate, yet the authorization decision omitted object binding.

## 8. Check Your Understanding

In the following three scenarios, identify which facts are entitlements and what the authorization decision must rely on:

1. **A user has the `editor` role, but the document is locked.** The `editor` role is an entitlement; authorization must additionally evaluate the lock status and deny the edit operation if policy forbids it.
2. **A tenant purchased the SSO feature, yet a guest account tries to edit the SSO configuration.** The SSO-enabled plan is a tenant entitlement; authorization to manage the configuration must also check the account's admin permissions, tenant, and required context.
3. **A user was once granted permission to download invoices, then removed from the tenant.** Granted permissions or memberships are entitlement data; once membership is no longer active, authorization must deny even if the browser still displays the download button.

When designing a new feature, answer four questions: **who** acts, **what action**, **on which object**, **in what context**. Then determine which entitlements are inputs, which policy produces the decision, and where on the server that decision is guaranteed to be enforced. That is the practical boundary between **granted rights** and **permitted access**.
