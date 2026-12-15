# How Access Control Differs from Authorization

## Lesson Objectives

In Identity and Access Management (IAM), knowing who the caller is does not suffice to protect resources. The system must also determine what the caller is permitted to do and ensure every access path obeys that decision.

After this lesson, you will be able to:

- Distinguish identity authentication, permission decisions, and access control mechanisms.
- Explain why a correct permission decision can still lead to unauthorized access if enforced improperly.
- Identify where policies are defined, facts are retrieved, decisions are made, and requests are blocked or allowed.
- Apply the least privilege principle to users, administrative accounts, and workload identities.

## 1. The core difference

**Authorization** is often translated as **permission assignment** or **delegation**, depending on context. In this lesson, when referring to a specific request, authorization is evaluating whether a subject is permitted to perform an action on a resource in the current context. Assigning roles, granting permissions, and revoking permissions are administrative activities that produce inputs for that evaluation process.

**Access control** is the set of policies, processes, and mechanisms used to restrict resource access. From this lesson's architectural perspective, it encompasses organizing policies, making decisions, and enforcing decisions across protected access paths.

For example, the system determining that "Lan may view invoice INV-42 because Lan belongs to the right tenant and has the invoice read permission" is an authorization decision. The API checking that decision and returning data only when allowed is the activity of enforcing access control. How permissions are granted, how data export APIs are protected, and how permissions are revoked also belong to the access control picture.

### Not two always-separated terms

In documentation, libraries, and products, these two terms may be used almost synonymously. One library calls middleware that blocks access "authorization middleware"; a platform calls its entire role system and permission evaluator "access control". Both usages can be reasonable within their respective scopes.

Therefore, do not assert that authorization is always just a function returning true/false, or that access control is always just a blocking step in middleware. In design discussions, state clearly whether you are discussing **policy administration**, **permission evaluation**, or **permission enforcement**.

| Perspective | Authorization in a request | Access control at the system level |
|---|---|---|
| Main question | Is this subject allowed to do this? | How does the system restrict and protect access paths? |
| Typical inputs | Identity, permissions or roles, action, resource, context | Policies, identity facts, evaluator, enforcement points, grant and revocation processes |
| Output | Allow, deny; sometimes with conditions or obligations to fulfill | Request executes within proper boundaries or is blocked |
| Example | Evaluating whether Lan may approve invoice INV-42 | Protecting APIs, data queries, background jobs, and admin tools related to invoices |
| Common mistakes | Overly broad policies or using wrong attributes | Bypass paths skipping checks, enforcement missing conditions, or using stale decisions |

## 2. Where does authentication stand?

**Authentication** verifies evidence to establish the subject's identity under the mechanism in use. Evidence can be a password with a second factor, a service certificate, or a token verified under proper rules.

Three questions must be distinguished:

1. **Authentication:** Which person or workload is calling? Is the evidence valid?
2. **Authorization:** Is that identity permitted to perform the requested action on this resource?
3. **Access control enforcement:** Which component ensures the request is only processed within the permitted scope?

A successful login does not mean viewing all data. MFA increases authentication confidence but does not grant administrative permissions on its own. A valid session also does not guarantee a user's permissions remain appropriate after they transfer departments.

Conversely, public resources may allow unauthenticated visitors access under a guest policy. That is still an access decision; not every resource requires an authenticated user.

## 3. What does a permission decision require?

A request can be represented by four components:

```text
request = (subject, action, resource, context)
decision = evaluate(policy, request, trusted_attributes)
```

| Component | Meaning | Example |
|---|---|---|
| Subject | The acting user or machine identity | Employee Lan, invoice processing service |
| Action | Business-meaningful operation | Read, create, edit, approve, export data |
| Resource | Protected object or dataset | Invoice INV-42, tenant A's invoice list |
| Context | Conditions relevant to the access attempt | Time, authentication level, session status, access channel |

Attributes of the subject and resource also influence the decision: tenant, department, approval limit, invoice creator, or record status. Not every system must store attributes in the same structure; what matters is an authoritative data source and consistent semantics.

A read policy might look like:

```text
Allow reading an invoice if:
  account is active
  AND subject has invoice:read permission in the target tenant
  AND subject's tenant matches the invoice's tenant.
All other cases are denied.
```

Checking only `invoice:read` while ignoring tenant can expose another customer's invoices. Checking only tenant while ignoring action can allow a read-only user to perform approval operations.

**Key takeaway:** permissions must bind to both the action and the resource scope. A role name like `manager` by itself does not fully describe that scope.

## 4. From policy to enforcement

A common model for analyzing systems has four responsibilities:

- **PAP — Policy Administration Point:** where policies are administered or provisioned, such as configuring roles, rules, and policy versions.
- **PIP — Policy Information Point:** where facts are provided for evaluation, such as a resource's tenant, account status, and memberships.
- **PDP — Policy Decision Point:** where requests are evaluated against policies and decisions are issued.
- **PEP — Policy Enforcement Point:** where decisions are enforced, such as blocking API calls or restricting the set of returned records.

These are logical responsibilities. A small application can implement all of them within the same process; deploying four separate services is not mandatory.

```mermaid
flowchart TD
    A[User or workload sends request] --> B[Establish identity and trusted context]
    B --> C[PEP receives request]
    C --> D[PDP evaluates permissions]
    E[PAP provides policy] --> D
    F[PIP provides attributes] --> D
    D --> G{Decision}
    G -->|Deny or unable to evaluate| H[PEP blocks access]
    G -->|Allow| I[PEP applies all conditions]
    I --> J[Execute operation within granted scope]
```

In this flow, the PDP makes the decision, but the PEP is what directly stops the request from proceeding. A "deny" decision has no effect if the application logs it and still returns data.

Some evaluators also return outcomes like "not applicable" or "indeterminate". For resources protected under default deny, the application must not convert those outcomes into allow. How multiple policies combine, such as deny-overrides or permit-overrides, must be explicitly defined; there is no single implicit order valid for every system.

### Decisions may carry obligations

For example, the system allows support staff to view a record but requires masking certain fields and logging the access reason. "Allow" then does not equate to returning the full record. If the PEP cannot fulfill a mandatory obligation, it must deny or fail per policy.

Similarly, if a policy requires step-up authentication before exporting sensitive data, the application must complete that step and re-evaluate before exporting. A permission decision does not generate MFA evidence on its own.

## 5. End-to-end example: approving an invoice in a multi-tenant application

Suppose an application has the following information:

| Object | Details |
|---|---|
| Lan | Active account, belongs to tenant A, permitted to approve Sales department invoices in tenant A |
| Invoice INV-42 | Belongs to tenant A, Sales department, created by Minh, pending approval, amount 30 million VND |
| Lan's limit | Maximum 50 million VND per invoice |
| Separation of duties rule | Creators cannot approve their own invoices |

The system only permits Lan to approve when all required conditions are true: holds approval permission in the corresponding scope, right tenant, right department, not the creator, invoice still pending approval, and within the limit.

The pseudocode below illustrates tying permission evaluation to data updates. It is not complete code for a specific framework.

```text
function approveInvoice(request):
    subject = requireAuthenticatedSubject(request)
    invoiceId = validateIdentifier(request.path.invoiceId)

    transaction:
        subjectState = loadCurrentAccountAndScopedGrants(subject.id)
        invoice = loadInvoiceForProtectedUpdate(invoiceId)

        decision = evaluateApprovalPolicy(
            subject = subjectState,
            action = "invoice:approve",
            resource = invoice,
            context = trustedRequestContext(request)
        )

        if decision != PERMIT:
            stopWithAccessDenied()

        updateInvoiceToApproved(invoice, subject.id)
        persistRequiredAuditEvent(subject.id, invoice.id, decision)

    return success
```

The `evaluateApprovalPolicy` function is responsible for evaluating all listed conditions, including account status and permission scope. The `if decision != PERMIT` check and the data update boundary represent enforcement responsibility. Saving the event in the example assumes it is a mandatory transaction audit record; if mandatory and it fails to persist, the transaction must not complete.

`loadInvoiceForProtectedUpdate` must be implemented with an appropriate mechanism such as record locking or version checking. If critical data changes between check and update, the prior conclusion may no longer hold. Transaction isolation levels and concurrent permission revocation handling must match business requirements; merely wrapping code in a transaction does not automatically resolve permission changes in external systems.

### Do not trust client-claimed attributes

Applications must not take `role=approver`, `tenant=A`, or `amount=30000000` from the request body and treat them as authoritative facts. Clients can alter these values.

Identity must come from a properly verified authentication mechanism. Permissions and tenant membership must come from a trusted source. The invoice's tenant, amount, department, and creator must be read or verified from authoritative data. If the client sends a tenant selection, that selection still must be verified against the scope granted to the subject.

### Why hiding the Approve button is not enough

Hiding a button helps the UI reflect user permissions, yet users can still send HTTP requests directly. The API must enforce access control itself. Likewise, protecting the approve API does not protect an API that directly edits invoice status if that second API allows bypassing controls.

This is the practical difference between "having authorization logic" and "having access paths fully controlled".

## 6. Where do RBAC, ABAC, SSO, and OAuth/OIDC fit?

These mechanisms solve different parts of an IAM platform and can work together.

| Mechanism | Contribution to the system | What still must be done |
|---|---|---|
| RBAC | Binds permissions to roles, then assigns roles to subjects | Define role scope and enforce permissions on each operation |
| ABAC | Evaluates attributes of subject, resource, action, and environment per policy | Ensure attributes come from trusted sources, are fresh enough, and are used consistently |
| SSO and identity federation | Allows applications to rely on a trust relationship with an identity system to establish sessions or identities | Map external identities to application accounts, tenants, and permissions |
| OAuth 2.0 | Provides a framework to grant resource access, typically via access tokens | Resource servers verify tokens and evaluate required permissions on specific resources |
| OpenID Connect | Adds an identity layer on OAuth 2.0, helping applications receive user authentication information | Establish sessions properly and apply application access policies |

For example, an access token containing the `invoice:read` scope is insufficient to conclude the caller may view every invoice. The resource server must also validate the token according to its token type and trust configuration—including validity, issuer, and intended audience—and then check resource scope and tenant. For signed tokens, a valid signature is a necessary condition in verification, not a replacement for full permission evaluation.

An OIDC ID token serves the client application to confirm authentication details; do not default to using it instead of an access token to call an API. A successful SSO login also does not automatically give a user administrative roles across all connected applications.

In the invoice example, RBAC can provide the `invoice:approve` permission, while conditions on tenant, department, amount, and creator can be expressed as attribute-based rules. All such decisions must still be enforced server-side.

## 7. Access control must follow the permission lifecycle

Permissions do not stay static after account creation. Employees transferring departments, contractors finishing contracts, services shutting down, or special permissions expiring must all be reflected in the system.

Activities that must connect together include:

- **Provisioning:** create identity, establish owner, and grant appropriate permissions for the right scope.
- **Modification:** update permissions when duties change; avoid only adding new permissions while retaining all old ones.
- **Review:** periodically review whether permissions remain necessary, especially special and administrative permissions.
- **Revocation:** disable accounts or permissions and determine how long changes take to apply across sessions, tokens, caches, and related systems.
- **Auditing:** record sufficient facts to explain who accessed what, when, under which decision, and under which policy.

Revoking a role in a database does not guarantee all access tokens or permission caches become invalid immediately. The design must define acceptable latency and select corresponding mechanisms, such as appropriate token lifetimes, cache updates, online status checks, or session revocation when needed. Do not promise "instant revocation" when access paths continue using cached permissions until the next expiration.

These principles also apply to **workload identity**: services, background jobs, or pipelines are subjects with their own permissions. A job that only reads invoices does not need system-wide administrative rights. If a service calls on behalf of a user, the system must distinguish the service's identity from the user it represents and check that delegation scope.

For special permissions, time-bound grants, approvals, step-up authentication, and risk-appropriate usage trails can be applied. The objective is to keep permissions at the necessary level, for the necessary time, and on the right resources.

## 8. Common design mistakes

### Only checking login

An API requiring a valid session without checking resource permissions can still let a signed-in user view another person's data. Successful authentication only resolves the identity question under the mechanism used.

### Having a decision engine but missing enforcement points

Normal APIs call the PDP, while export APIs, file download routes, or background jobs skip it. Every path capable of reaching protected resources must be covered, not just main screens.

### Checking only role, ignoring object

An `editor` permission does not default to allowing edits on every record. When the caller alters the resource ID in the URL, the server must re-check permissions on the actual requested object. Hard-to-guess IDs may reduce enumeration but do not replace access control.

### Granting access to handle evaluator errors

If required attributes cannot be read or the decision service is unreachable, failing open turns an outage into a permission bypass. For protected resources, default deny when permissions cannot be confirmed; the response may be a service error rather than concluding the user definitively lacks permissions. Continuity plans must be explicitly designed, avoiding an arbitrary "allow on error" branch.

### Confusing auditing with prevention

Logs aid detection, investigation, and accountability, but do not prevent data from being read on their own. Auditing complements enforcement points; logging an unauthorized access after already returning the data does not make that request safe.

### Returning data first and filtering permissions afterward

If data has already been sent to the client, filtering in the UI no longer protects confidentiality. For lists and searches, permission scopes must be applied server-side before data leaves the protected boundary, including for exports and aggregated results that require scope restrictions.

## 9. Scenario self-check

| Scenario | Issue to identify |
|---|---|
| User completes MFA but is denied invoice approval | Not necessarily a bug: strong authentication does not grant approval permission |
| PDP returns deny, yet handler still returns invoice contents | Access control enforcement failure |
| API checks permissions, yet policy lets every employee read every tenant | Authorization policy scope error |
| Read-only user calls full data export API and succeeds | Must check export permissions, data scope, and enforcement path of the export API |
| Permissions were revoked, yet old tokens are still accepted | Must inspect current permission verification mechanism and designed revocation latency |
| Service takes invoice ID from client and uses admin rights to return data | Must check caller's permissions on the invoice; broad service rights do not prove user rights |

When reading an IAM design, trace a specific request: where identity is established, which attributes are trusted, which policy decides, which component enforces, and what happens when permissions change. This trace clarifies whether the system has both accurate permission decisions and complete protection mechanisms, or only one of the two.
