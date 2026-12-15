# Coarse-grained access

## 1. What is coarse-grained access?

Coarse-grained access is access control applied at a relatively broad scope, such as an application, module, feature group, or operation category. Rather than deciding separately for each record or field, the system answers questions like:

- Is the user allowed to open the billing module?
- Is this identity allowed to use the invoice-export feature?
- Is the support staff member allowed to access the ticket management tool?
- Is the service account allowed to call the reporting API group?

“Coarse” describes the granularity of the decision, not sloppy implementation. A rule allowing access to all public documentation may fit requirements completely. Conversely, a short role check is insufficient when users may read only records assigned to them.

For example, Lan holds `invoice.read` in tenant A. Checking this permission establishes that Lan can participate in the invoice-reading feature per the application contract. It does not specify which invoices Lan may read if data access is further restricted by customer, department, or assignment.

The key distinction to keep clear is:

~~~text
Permission to use a feature
differs from
permission on each specific object and data handled by that feature.
~~~

In an IAM platform, coarse-grained access is often an initial control layer limiting system capabilities. For features needing finer distinctions, it is paired with tenant scope, ownership, attributes, or resource relationships.

## 2. Granularity has multiple dimensions

There is no fixed record count separating coarse from fine policies. Examine what distinctions the decision actually makes.

| Dimension | Relatively coarse rule | Finer-grained rule |
|---|---|---|
| Feature | Allowed to enter Billing module | Allowed to read, adjust, or export invoices per action |
| Resource | Allowed to read invoices across a broad scope | Read only assigned invoices |
| Returned data | Allowed to view report | View only selected columns or masked fields |
| Context | Holds active permission | Also requires session assurance or operational conditions |
| Admin scope | Application admin | Manages members only within one specific tenant |

A policy can be fine-grained on actions yet broad on data. For example, `invoice.export` clearly distinguishes the export action, yet may permit exporting all tenant invoices when business rules grant that scope.

A permission’s name does not define data breadth automatically. Document actions, resource scopes, and required conditions explicitly.

### 2.1. Example of broad yet valid access

An accountant covering an entire tenant may be allowed to read every invoice in that tenant. If that is a confirmed requirement, the system does not need to invent an “owner must be the caller” condition just to appear more granular.

Still, clarify:

~~~text
All invoices of which tenant?
Which types of data are readable?
Are archived or highly sensitive invoices included?
Are file downloads or bulk exports allowed?
Is the permission still valid for the current request?
~~~

Intentional broad access still needs clear boundaries. It is not permission to read all data across the entire platform.

### 2.2. Example where a coarse gate is only an initial check

An invoice processor holds `invoice.read`, yet may view only assigned invoices. In that case:

~~~text
Holds invoice.read
    -> proceed to evaluate invoice-level permissions
    -> return data only if assignment and other conditions hold
~~~

Skipping the assignment check stretches a feature-level permission beyond its intended meaning.

## 3. How does coarse-grained access differ from RBAC, ABAC, and ReBAC?

RBAC, ABAC, and ReBAC describe ways to organize authorization criteria. Coarse-grained and fine-grained describe how finely a decision distinguishes cases. These two groups are not mutually exclusive choices.

| Model | Can be used coarsely | Can be used finely |
|---|---|---|
| RBAC | Role `BillingViewer` can open the module | Roles bound to specific projects or scopes |
| ABAC | Allow active employees to use internal tools | Combine subject, invoice, and environmental attributes |
| ReBAC | Organization members enter workspace | Assignees or collaborators read documents |
| Direct permission | Identity may call reporting APIs | Identity granted one action on one specific resource |

Do not equate “uses roles” with coarse or “uses a policy engine” with fine. A policy engine can still evaluate a very broad `isAdmin` flag. A resource-scoped role model can express quite detailed permissions.

Also distinguish granularity from deployment location. A centralized check at a gateway is not inherently coarse, and an in-service check is not inherently fine. Granularity depends on the facts and semantics used in the decision.

## 4. Role of coarse access in an IAM architecture

### 4.1. Authenticate first, authorize features next

Authentication establishes which identity makes the request. Coarse authorization determines whether that identity is allowed to use the requested feature group.

A valid token does not mean every endpoint is open. Likewise, belonging to tenant A does not automatically grant permission to export A’s data.

A reference flow:

~~~mermaid
flowchart TD
    A["Request"] --> B["Authenticate and build trusted context"]
    B --> C["Check functional permission"]
    C -->|"Denied"| D["Do not execute operation"]
    C -->|"Passed"| E["Identify resource and data scope"]
    E --> F["Apply appropriate data policy"]
    F -->|"Denied or error"| D
    F -->|"Passed"| G["Execute operation and return permitted data"]
~~~

If business rules genuinely allow all data within the resolved scope, the data-layer policy simply enforces that scope. Not every resource needs a separate per-item ACL.

### 4.2. How early blocking helps

An actor lacking `invoice.export` can be blocked before the system builds reports or reads bulk data. That clarifies functional boundaries and avoids unnecessary work.

However, “passed initial check” must not be recorded as the final decision when later steps can still deny. A gate-passed result means only that the coarse layer succeeded.

### 4.3. Default rule

New features or unrecognized permissions require explicit handling. Never grant access merely because a route has not been mapped in a permission table or a check branch has not been written yet.

OWASP recommends default deny and verifying permissions on every request. [Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html).

That does not require calling a remote IAM server on every request. Checks can use a valid permission snapshot, library, or service depending on architecture; the requirement is that enforcement preserves the authorization contract and data freshness.

## 5. Designing feature-level permissions

### 5.1. Name after business capabilities

An illustrative permission set for an invoicing module:

~~~text
billing.access
invoice.read
invoice.adjust
invoice.export
membership.manage
~~~

Meanings must be documented:

- `billing.access` allows opening the Billing section per design, without granting access to read all invoices.
- `invoice.read` is a prerequisite to use the read feature; permitted invoices are still governed by data policies.
- `invoice.adjust` permits evaluating adjustment operations, not modifying every invoice in every state.
- `invoice.export` is a separate permission for exports.
- `membership.manage` manages members within granted scope, without granting accounting privileges.

These are example conventions, not a universal permission list for all systems.

You do not always need both a module-open permission and permissions for every action. If `billing.access` serves only UI navigation, the backend must still enforce the concrete actions that affect data.

### 5.2. Mapping roles to permissions

| Role in tenant | Illustrative permissions |
|---|---|
| `BillingViewer` | `billing.access`, `invoice.read` |
| `BillingOperator` | `billing.access`, `invoice.read`, `invoice.adjust` |
| `BillingExporter` | `billing.access`, `invoice.read`, `invoice.export` |
| `MembershipAdmin` | `membership.manage` |

Roles merely group permissions suited to a job function. `MembershipAdmin` does not gain `invoice.read` just because its name contains “Admin”.

Role assignments must carry scope. Lan holding `BillingViewer` in tenant A does not mean Lan holds the same role in tenant B.

If a user holds multiple roles, permission union must obey the chosen policy. Holding a permission also does not satisfy separation-of-duties rules, such as preventing the creator of an adjustment from approving it.

### 5.3. Avoid “do-everything” permissions

A permission like `billing.manage` may feel convenient initially, yet becomes hard to maintain once the module adds bulk deletion, refunds, or payout-account edits.

If every new feature automatically falls under an existing wildcard, holders of legacy roles gain new privileges without re-evaluation.

Define explicitly which actions belong to broad permissions, how scope evolves, and who approves expansions. You do not need one permission per UI button, yet actions differing substantially in impact should be separated appropriately.

## 6. End-to-end example: reading invoices

Consider three employees in tenant A:

| User | Functional permission | Granted data scope |
|---|---|---|
| Lan | `invoice.read` | Invoices assigned to Lan |
| Minh | `invoice.read` | All tenant A invoices per business role |
| Ha | `invoice.export` without `invoice.read` | Per export job rules |

This table illustrates separating functional permission from data scope. Account status, session, and tenant checks must still hold.

### 6.1. Same coarse permission, different data rights

Both Lan and Minh pass the `invoice.read` check. When reading `inv-42`:

~~~text
Lan:
    holds invoice.read
    AND inv-42 belongs to tenant A
    AND inv-42 is assigned to Lan

Minh:
    holds invoice.read
    AND granted data scope TENANT_INVOICES in A
    AND inv-42 belongs to tenant A
~~~

If `inv-42` is assigned to someone else, Lan is denied while Minh is permitted. There is no contradiction: same coarse permission, different data policy.

`TENANT_INVOICES` is a scope name invented for this example. That scope must originate from governed grants restricted to tenant A. Never accept a client-sent flag claiming all-invoice access.

### 6.2. When a coarse policy is sufficient

A simple system might specify that everyone assigned `BillingViewer` reads all invoices in the tenant where the role is assigned. In that case, per-invoice assignment adds no value if business rules do not require it.

The effective authority must still hold its boundaries: role in A, resource in A, exact read action, and exact granted dataset. Never skip the tenant filter simply because the role is broad.

When a new requirement arises—“read only assigned customers”—update or add the data policy. Do not leave tenant-wide read logic intact and merely filter the list in the UI.

### 6.3. Actions do not implicitly imply one another

Ha holding `invoice.export` does not necessarily permit using the interactive invoice-read endpoint. Relationships between `export` and `read` must be specified in policy.

If the organization wants `export` to imply `read`, configure that explicitly. Otherwise, never infer it from action names or because both retrieve data.

Similarly, holding `invoice.adjust` does not imply `invoice.export`. Writing, viewing, and exporting carry different risks.

## 7. Java illustration of a functional gate

The following code targets Java 17+ and illustrates only the coarse gate. It does not validate tokens, load role assignments, or enforce per-invoice data policies.

The name `TrustedContext` expresses a precondition: the backend must construct it from verified sources. A constructor never makes client-supplied data trustworthy.

~~~java
import java.util.Objects;
import java.util.Set;

public class CoarseAccessExample {
    enum Permission {
        INVOICE_READ,
        INVOICE_ADJUST,
        INVOICE_EXPORT
    }

    enum GateDecision {
        DENIED,
        OBJECT_POLICY_REQUIRED
    }

    record TrustedContext(
            String subjectId,
            String tenantId,
            boolean active,
            Set<Permission> permissions) {

        TrustedContext {
            Objects.requireNonNull(subjectId, "subjectId");
            Objects.requireNonNull(tenantId, "tenantId");
            if (subjectId.isBlank() || tenantId.isBlank()) {
                throw new IllegalArgumentException(
                        "subjectId and tenantId must not be blank");
            }
            permissions = Set.copyOf(
                    Objects.requireNonNull(permissions, "permissions"));
        }
    }

    static GateDecision evaluateFeatureGate(
            TrustedContext context,
            Permission required) {

        if (context == null || required == null) {
            return GateDecision.DENIED;
        }
        if (!context.active()) {
            return GateDecision.DENIED;
        }
        if (!context.permissions().contains(required)) {
            return GateDecision.DENIED;
        }
        return GateDecision.OBJECT_POLICY_REQUIRED;
    }

    public static void main(String[] args) {
        var lan = new TrustedContext(
                "user-lan",
                "tenant-a",
                true,
                Set.of(Permission.INVOICE_READ));

        System.out.println(evaluateFeatureGate(
                lan, Permission.INVOICE_READ));
        System.out.println(evaluateFeatureGate(
                lan, Permission.INVOICE_EXPORT));

        var inactiveLan = new TrustedContext(
                "user-lan",
                "tenant-a",
                false,
                Set.of(Permission.INVOICE_READ));

        System.out.println(evaluateFeatureGate(
                inactiveLan, Permission.INVOICE_READ));
    }
}
~~~

Expected output in order:

~~~text
OBJECT_POLICY_REQUIRED
DENIED
DENIED
~~~

`OBJECT_POLICY_REQUIRED` is chosen to emphasize that passing the gate is not yet a decision to read a resource. Other models may name the outcome differently, yet the boundary between responsibilities must stay clear.

`Set.copyOf` keeps the permission set immutable within this example and rejects null elements. It does not verify whether permissions are still valid, belong to the right tenant, or who granted them; those belong to context construction.

### 7.1. Combining with resource reads

A service flow in pseudocode:

~~~text
readInvoice(session, selectedTenant, invoiceId):
    context = resolveAuthenticatedTenantContext(
        session, selectedTenant
    )

    gate = evaluateFeatureGate(context, INVOICE_READ)
    require gate == OBJECT_POLICY_REQUIRED

    invoice = repository.findByTenantAndId(
        context.tenantId, invoiceId
    )
    require invoice exists in that scope

    dataDecision = invoicePolicy.evaluate(
        context, action="invoice.read", resource=invoice
    )
    require dataDecision == ALLOWED

    return allowedInvoiceProjection(context, invoice)
~~~

If the data policy permits the entire tenant, `invoicePolicy` verifies that scoped grant and related conditions. If it permits only assigned invoices, it verifies the assignment relationship.

Never use another unchecked parameter to select the invoice when returning data. Decisions must protect the exact resource used.

### 7.2. Distinguishing evaluation errors from lacking permissions

Lacking a permission is an authorization outcome. Failing to load a permission snapshot or a policy service timeout is an indeterminate failure.

Both may stop the operation, yet audits and operations must distinguish them. Never turn an infrastructure error into default read permission or treat an empty error-fallback permission set as proof the account truly holds no permissions.

The Java example accepts an already-loaded permission set. It does not define HTTP codes or the application’s full error-handling flow.

## 8. Where should coarse gates be enforced?

### 8.1. UI for user experience

Hiding a Billing menu or Export button keeps users from seeing unavailable features. It does not prevent calling endpoints directly.

The backend must enforce corresponding permissions. Never ship all data to the browser and rely on hiding columns or tabs to keep secrets.

### 8.2. Gateways and routing layers

A gateway or middleware can check identity, matching audience, API-group access, or route-mapped actions. This is a useful place for common prerequisites.

However, gateways rarely know assignments, resource state, or record details. If requests require those conditions, the service guarding the resource must evaluate further.

If the service also has internal calls, background tasks, or alternate endpoints, ensure those paths enforce policy too. Never assume every request traverses one checked route unless architecture guarantees it.

### 8.3. Business services

The service knows the real action and the exact resource to be read or mutated. A business method invoked by multiple controllers needs an enforcement boundary so alternate paths cannot bypass one controller’s check.

You do not need to duplicate identical checks at every layer. Decide which layer guarantees which condition and ensure no execution path skips mandatory checks.

Actor context passed between services must be protected per the system’s trust boundary. A client-set `role=Admin` header never becomes authority merely because a service receives it.

## 9. Are OAuth scopes coarse permissions?

A scope such as `invoices.read` or `reports.export` often limits capabilities delegated to an access token. It can participate in functional checks at the resource server.

OAuth 2.0 defines scopes as strings whose semantics are set by the authorization server; there is no universal business permission list across all APIs. [RFC 6749, Section 3.3](https://www.rfc-editor.org/rfc/rfc6749.html#section-3.3).

Therefore, distinguish:

~~~text
Token is valid for the API and appropriate scope
differs from
the user or app holds rights on every requested invoice.
~~~

In a user-delegated flow, decisions may depend on both the user’s permissions and the scope delegated to the client app. When a workload acts autonomously, check the workload’s own grants within its assigned tenant and resource scope.

You do not have to pack every role, ownership link, or relation graph into every access token. The resource server can fetch additional data by design.

Scope names also do not replace token validity and audience validation. A token carrying `invoices.read` from an untrusted source is not authorization evidence.

## 10. Two vulnerability classes often confused with coarse checks

### 10.1. Function-level authorization bypass

If someone permitted only to read invoices can call member-management endpoints or an export endpoint reserved for another group, the system lacks or misapplies function-level checks.

OWASP describes unauthorized access to functions, especially administrative ones, as Broken Function Level Authorization. [OWASP API5:2023](https://api-security.owasp.org/editions/2023/en/0xa5-broken-function-level-authorization/).

Never assume an endpoint is safe merely because its path lacks “admin”. Nor assume all HTTP `GET` requests are low-sensitivity reads or all `POST` requests share one permission.

### 10.2. Object-level authorization bypass

Lan may use the invoice-reading endpoint yet read only assigned invoices. If changing `invoiceId` lets Lan read someone else’s invoice, the coarse gate worked while object-level authorization failed.

OWASP describes manipulating object IDs to reach unauthorized objects as Broken Object Level Authorization. [OWASP API1:2023](https://api-security.owasp.org/editions/2023/en/0xa1-broken-object-level-authorization/).

Random or hard-to-guess IDs do not replace object permissions. When a user learns an ID via email, logs, or a link, the backend must still enforce scope.

Both vulnerability classes require separate testing. Blocking admin endpoints does not prove objects inside read endpoints are protected.

## 11. When should coarse access be used?

### 11.1. Suitable cases

Coarse-grained access fits when all objects in scope share the same access rule for the granted group, or as a common prerequisite gate ahead of finer checks.

Examples:

- Active employees read a shared internal handbook.
- An accounting group reads all standard reports of its assigned tenant.
- Only operators can open an operations console, while individual actions enforce their own policies.
- A service account uses report-generation features across granted tenants.

Confirm whether broad access reflects genuine business requirements rather than a shortcut because the system has not yet modeled ownership or assignments.

### 11.2. Signs finer granularity is needed

If the answer to any of the following varies across resources or contexts, a standalone functional permission may be insufficient:

~~~text
May the caller read another customer's record?
May they edit after the record is approved?
May they view full bank account numbers?
May they act on behalf of another user?
May they access data in another tenant?
May they bulk-export the same data they view record-by-record?
~~~

You do not need to solve all of these by creating hundreds of roles. Keep roles for functions and use data conditions, scoped grants, or resource relationships for the rest.

### 11.3. Balancing tradeoffs

| Aspect | Clearly scoped coarse rights | Finer-grained rights |
|---|---|---|
| Comprehensibility of catalog | Often easier to read and discuss | Requires explaining data rules and conditions |
| Assignment volume | Can group by job function | May need per-object grants or relations |
| Expressing exceptions | Limited with only a few flags | Models differences across objects and contexts |
| Over-privilege risk | High if scope is left vague | Still present if policies or facts are wrong |
| Testing | Focuses on feature-by-scope matrix | Adds combinations of objects, attributes, and relations |
| Operations | Manage roles, scopes, and revocations | Must also govern decision data sources |

You cannot conclude every coarse check is fast or every fine check is slow. A role check may hit several remote stores; a fine policy may run on local snapshots or push filters into queries.

Choose granularity from authorization requirements first, then optimize execution while preserving semantics.

## 12. Caching and lifecycle of functional permissions

### 12.1. Permission snapshots do not remain valid forever

An access token or session may hold roles as of issuance time. If a user switches jobs or is removed from a tenant, that snapshot may no longer reflect current rights.

Specify acceptable staleness, cache lifetimes, and revocation handling. A token signature proves issuer and integrity under verification rules; it does not prove external assignments stayed unchanged afterward.

For sensitive actions like adjustments or bulk exports, design may require fresher state checks or higher session assurance. That belongs to action policy, not something coarse permissions provide automatically.

### 12.2. Do not cache a gate result as resource permission

A coarse gate cache key may depend on:

~~~text
subject identity
+ tenant scope
+ permission required
+ authorization state version
+ context conditions used by the gate
~~~

That result applies only to the gate. Never reuse it as permission to read an arbitrary `invoiceId` when data policies require checking assignment.

Object-decision caches must include the object and every input affecting the decision. Both cache layers have different scopes and must be named and logged accurately.

Also handle newly granted rights: caching Deny too long can keep blocking authorized users. TTL bounds time; it does not guarantee instant updates.

### 12.3. Granting and periodic reviews

Coarse rights often unlock substantial feature sets, so granting needs clear business justification and explicit scope.

Record who granted the role, target tenant, reason, timestamp, and expiration if any. When staff transfer departments, review accumulated roles rather than only adding new ones.

Avoid using a single `Admin` role to resolve every missing-permission request. Repeated requests often show the model needs finer action or data-scope separation, not universal privileges.

## 13. Expanding from coarse to fine policies

Suppose v1 allowed `BillingViewer` to read all tenant invoices. Later, the product requires processors to read only assigned invoices while general accountants continue reading tenant-wide.

A reference migration path:

1. Define both data scopes precisely: assigned and tenant-wide.
2. Identify authoritative data sources for assignment relations and tenant-wide read grants.
3. Keep `invoice.read` as a functional check if still appropriate.
4. Add data policy across every read path.
5. Verify listings, detail views, attachments, search, and export jobs.
6. Review legacy grants before mapping them into the new scopes.
7. Monitor both intended narrowing and legitimate workflows unexpectedly blocked.

You cannot narrow effective permissions simply by renaming roles or adding a scope field unused by queries.

Nor should every legacy grant automatically convert to the new tenant-wide scope if its historical meaning was ambiguous. Re-establish basis and scope against agreed requirements.

### 13.1. Keep access paths consistent

If the listing page filters by assignment while the detail endpoint checks only the role, users can bypass the list and call details directly.

If detail checks assignment yet export still pulls the entire tenant, the new data policy is not enforced uniformly.

You can extract a shared policy component or push predicates into queries cleanly. Regardless of approach, ensure policy governs every path executing the action.

### 13.2. Preserve semantics when combining policies

A combination pattern in the example is:

~~~text
functional permission
AND valid tenant scope
AND data policy
AND additional enforcement conditions
~~~

Changing an `AND` to `OR` lets someone with the functional role skip data constraints, or someone with an assignment skip functional permissions. Combining operators must reflect business requirements rather than convenient booleans.

Some systems have alternative valid grant paths, such as owner or assignee. Those branches can be `OR`-ed inside the data policy while mandatory boundaries like tenant remain outside by design.

## 14. Testing and auditing

### 14.1. Reference test matrix

The outcomes below are lesson expectations, not test reports from a concrete application.

| Scenario | What to assert |
|---|---|
| Unauthenticated call to protected feature | Operation does not execute |
| Valid identity lacking `invoice.read` | Does not pass read gate |
| Holds `invoice.read` without `invoice.export` | Does not pass export gate unless policy defines implication |
| Role assigned only in tenant A | Cannot be used in tenant B |
| Lan holds `invoice.read`, invoice unassigned | Data policy denies per Lan’s scope |
| Minh holds tenant-wide read in A | Reads valid invoices in A per grant |
| Minh requests invoice in B | Grant in A cannot read B |
| Allowed to open menu yet lacks real action permission | Backend still blocks the action |
| Swaps HTTP method or calls alternate route | Cannot bypass permission for the actual operation |
| New route lacks permission mapping | Does not grant access automatically |
| Permission snapshot fails to load | Error does not turn into Allow |
| Role revoked while cache holds stale data | Expires within published freshness guarantees |
| Listing endpoint filters properly | Detail and export endpoints still check independently |
| Workload calls API | Uses workload’s own grants and delegation scope |
| Only tenant membership | Does not automatically unlock all business features |

Tests must hit the backend rather than checking only whether menu items are hidden. Negative cases matter because they pinpoint where broad rights must stop.

### 14.2. Logging at the right decision layer

A coarse-gate event might log:

~~~json
{
  "request_id": "request-218",
  "subject_id": "user-lan",
  "tenant_id": "tenant-a",
  "required_permission": "invoice.read",
  "authorization_version": "permissions-42",
  "stage": "FUNCTION_GATE",
  "result": "PASSED",
  "next_step": "DATA_POLICY"
}
~~~

This is an illustrative schema. `PASSED` does not mean an invoice was returned.

Final enforcement events must reflect resource, action, data-policy outcome, and actual execution. When Lan passes the gate yet is denied because the invoice is unassigned, logs must not state “read permitted” based solely on the first event.

Missing-permission causes and permission-source errors should remain distinct internally. Never dump access tokens, passwords, or full invoice records into logs just to explain a coarse decision.

## 15. Common mistakes

| Mistake | Consequence | Correction |
|---|---|---|
| Treating login as entry to every feature | Users invoke ungranted actions | Check functional permissions |
| Treating `Admin` role as universal across all scopes | Tenant or domain privileges expand | Bind roles to explicit scopes and actions |
| Assuming passing a coarse gate allows reading every object | Bypasses ownership or assignments | Enforce data policies per requirements |
| Only hiding menus or buttons | Direct endpoint calls succeed | Enforce in the backend |
| Using one wildcard for all future features | Legacy grants silently gain sensitive actions | Review scope whenever adding actions |
| Protecting only gateway routes | Internal calls or jobs bypass checks | Protect every relevant execution path |
| Caching gate permissions as object rights | Results reused beyond scope | Separate gate caches from object decisions |
| Merging infrastructure failures with missing permissions | Hard to investigate and risks wrong handling | Keep decision and error contracts distinct |

## 16. Practice exercises

### Exercise 1: Read vs. export permissions

Lan holds `invoice.read`, not `invoice.export`. The Export button is hidden, yet an export URL still works if requested directly.

Identify which layer lacks enforcement and why checking invoice-read permission does not suffice to grant export.

### Exercise 2: Same role, different resources

Lan holds an invoice-reading role in A. One invoice in A is assigned to Lan; another is assigned to Ha.

Determine when a coarse policy suffices to let Lan read both, and when an assignment check is mandatory. Base your answer on grant semantics, not role name alone.

### Exercise 3: An overly broad permission

A system uses `billing.manage` for viewing invoices, adjusting, refunding, and changing payout accounts. One group of staff only needs to view and export reports.

Propose appropriate action and scope separations, and explain why you do not need a separate role per invoice.

### Exercise 4: Gate passes yet request is denied

Audits show Lan’s `invoice.read` gate was `PASSED`, yet the response returned no data because the invoice belonged to another tenant.

Explain why the two outcomes do not contradict each other. Identify the fields needed to distinguish functional rights, data scope, and final enforcement outcome.

Coarse-grained access is valuable when functional permissions and their scope are accurately defined. In flows requiring resource or context distinctions, treat coarse outcomes as one prerequisite of the full decision, then enforce policy on the exact data actually accessed.
