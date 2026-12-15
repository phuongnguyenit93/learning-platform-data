# Subject

When an API receives a request to “approve an invoice”, knowing the action and the invoice ID is still not enough to decide whether to allow it. The system must also determine **which subject is requesting the action**, which scope that subject belongs to, what permissions it is using, and whether it is acting on behalf of another party.

In access control models, that entity is commonly called the **subject**. The subject is a central component of IAM: authentication provides the basis to identify the subject, RBAC and ABAC evaluate the subject’s permissions, and session management and identity lifecycle maintain or revoke the basis for access.

The term “subject” also appears in tokens and security frameworks with model-specific meanings. Therefore, it is necessary to distinguish the conceptual definition from how a product or protocol represents it.

## 1. The subject in an authorization decision

### 1.1. The entity requesting to perform an action

In a common authorization model, **the subject is the entity being evaluated when requesting to perform an action on a resource**.

A decision can be described as follows:

```text
authorize(subject, action, resource, context)
    → PERMIT or DENY
```

Example:

```text
subject: Lan in the access context of tenant A
action: invoice.approve
resource: invoice invoice-9001 of tenant A
context: current time, session state, authentication level
```

A subject can represent a human, a process, a service, or a workload. Some models represent the executing process as the subject and link it to a user identity; other application models directly represent the user as the subject of the decision.

What needs to be determined is not the class name in source code, but: **whose permissions are being used to decide this request?**

### 1.2. Subject and resource have different roles

In a request to read employee Minh’s profile:

- The subject may be Lan, who is calling the API.
- The resource is Minh’s profile.
- The action is reading the profile.
- The context may include the tenant, management relationship, and access time.

You must not take Minh’s identifier from the URL and treat Minh as the subject of the request. The person whose data is being accessed and the person performing the access occupy two different positions in the decision.

An entity can occupy different positions in different decisions. Lan’s account is the subject when Lan reads a document; that same account record can be the resource when an administrator changes its status.

### 1.3. Being a subject does not mean being permitted

The subject is an input to authorization, not an allow result.

An authenticated subject can still be denied because:

- Lacking permission for the action.
- Not belonging to the resource’s tenant.
- The account or membership has been disabled.
- The session does not meet the required authentication level.
- Delegation conditions do not match.
- The business state of the resource does not allow the operation.

Some public requests also have an unauthenticated subject or an anonymous subject. In that case, the system still authorizes according to the public policy; it does not need to fabricate a logged-in user.

## 2. Distinguishing subject from related concepts

| Concept | Focus | Relationship to subject |
|---|---|---|
| Identity | Represents an entity within a context | Provides identifiers and attributes to identify the subject |
| Account | A record managed by a system | Can be mapped to a subject in an access context |
| Principal | An identity recognized by a security mechanism | Often provides the identity basis for the subject |
| Subject | The entity being evaluated by the model or decision | May include the identity and attributes needed for the decision |
| Actor | The party actually performing an action or call under the model in use | May be the same as the subject or the party calling on behalf of the subject |
| Client | An application participating in a protocol flow or calling a service | May be an actor, a workload subject, or an application calling on behalf of a user |
| Role | A set of permissions or a position in an authorization model | Assigned to or used within the subject’s context, with a scope |
| Credential | Evidence or means used in authentication/access | Verified to establish context; not the subject itself |
| Session | An access context maintained across multiple interactions | Carries links to the subject and session authentication data |

There is no mandatory one-to-one mapping among these concepts.

For example, the same person may have a regular account and an administrative account. Two requests from those two accounts can produce two subjects with different permissions. Being associated with the same person does not automatically merge their permissions.

In one framework, `principal` may be the object directly representing the user. In Java JAAS, `Subject` can contain multiple `Principal` objects along with authentication information. A policy model may also use subject as a set of attributes passed into the permission evaluator.

Therefore, you should not establish a blanket rule that “subject always equals principal” or “subject is always a user row”. The mapping must be documented for the specific system.

Some platforms also allow assuming a role to create an effective session identity. In that case, you must read the platform’s semantics: a role in RBAC configuration and a session principal issued from that role are not the same kind of object, even though their names are related.

## 3. Common types of subjects

### 3.1. Human subjects

A subject can be a user mapped to an internal account, for example:

```text
type: human
account_id: account-2048
tenant_id: tenant-a
```

Applications use stable identifiers for references. Display names or email addresses should not be the sole basis because they can change, collide, or be reassigned.

A successful login does not automatically prove every attribute about the user. An account with a valid password does not mean the legal identity has been verified or a self-declared department is accurate.

### 3.2. Workload subjects

A report export job or an invoice processing service can call an API without an interactive user.

```text
type: workload
workload_id: workload-invoice-exporter
environment: production
```

Workload permissions need to be managed by purpose, environment, operational owner, and resource scope. Do not use a developer’s personal credentials so that every background job turns into an action by that person.

The workload owner is responsible for identity governance; this relationship does not automatically grant the workload all of the owner’s permissions.

### 3.3. Anonymous subjects

A public page may allow reading without an authenticated account.

```text
type: anonymous
authentication_state: unauthenticated
account_id: absent
```

An anonymous subject can be a shared object used to apply policy. It does not distinguish individual visitors and should not be used as an ownership key for temporary data.

If a feature needs a guest session, the session context must be managed separately. Having a guest session cookie does not mean the system has authenticated the account identity of the person using the browser.

### 3.4. Subjects in a delegated call

A reporting application may call an API on Lan’s behalf. In that case, it is necessary to preserve all of the following:

- The identity of the represented user.
- The identity of the application making the call.
- The delegated permission scope.
- The target resource and tenant.
- Relevant conditions of the session or delegation flow.

Do not force all of this information into a single `userId` field and discard the rest. In one model, Lan is the effective subject and the application is the actor; another model may evaluate multiple subjects or multiple policies in sequence.

What matters is not losing the information needed to decide and explain permissions.

## 4. Subject context: identity together with scope and basis

### 4.1. More than a single identifier string

A string `2048` is not enough if it can belong to multiple issuers, tenants, or subject types.

Subject context typically needs to identify:

- Subject type.
- Stable identifier and identity domain.
- Mapped internal account or identity.
- Authentication state.
- Relevant memberships and organizational scopes.
- Attributes from trusted sources.
- Delegation or actor context, if any.
- Links to session information needed for policy.

Not all data has to reside directly in the same object. Some values can be looked up during permission evaluation. What matters is that the source and meaning of each value are clear.

### 4.2. Example of server-established context

```json
{
  "subject": {
    "type": "human",
    "account_id": "account-2048",
    "identity_reference": {
      "issuer": "https://login.example.test",
      "subject": "person-7f31"
    },
    "authentication_state": "authenticated"
  },
  "membership": {
    "tenant_id": "tenant-a",
    "status": "active",
    "roles": ["invoice_viewer"]
  },
  "authentication_context": {
    "authenticated_at": "2026-10-01T08:00:00Z",
    "assurance_profile": "application-profile-basic"
  },
  "delegation": null
}
```

This is an illustrative structure, not a mandatory token schema or IAM standard. The name `application-profile-basic` is an internal policy label in the example, not a standardized assurance level.

The data above only has security meaning after being established from trusted authentication, mapping, and lookup mechanisms. The exact same JSON sent by the client does not create a trustworthy subject.

### 4.3. Attributes need appropriate sources and freshness

ABAC may use the subject’s department or employment status. In that case, you need to know:

- Which source is authoritative for the attribute.
- How the value was verified or synchronized.
- How stale the value is allowed to be at most.
- What happens if the source fails or the attribute is missing.
- Whether the user is allowed to edit that attribute themselves.

Do not use `department=finance` in the request body to conclude the caller belongs to the finance department. An attribute present in a token must also be checked for its issuer and authority before being used in policy.

### 4.4. Separating stable identity from mutable data

A subject’s identifier can remain stable while roles, memberships, account status, or session authentication level change.

If you embed all permissions into a long-lived token without a way to update or bound stale data, permission revocation may not take effect as expected.

A clear design should define which data is stable, which data must be checked live, and which data can tolerate staleness within a defined bound.

## 5. Establishing the subject from a request

### 5.1. Trust boundaries

A client can send a username, account ID, or target tenant to access. Those values help describe the request, but do not establish the caller’s identity on their own.

An authenticated flow typically includes:

1. Receiving evidence through the mechanism supported by the endpoint.
2. Verifying the evidence and its usage conditions.
3. Identifying the identity or principal provided by the authentication mechanism.
4. Mapping to an internal subject according to policy.
5. Checking current status and relevant relationships.
6. Evaluating permissions for the specific action and resource.
7. Recording the decision with the necessary identifiers.

```mermaid
flowchart TD
    A[Request and access evidence] --> B[Verify authentication]
    B --> C[Trusted identity from configured mechanism]
    C --> D[Map to internal subject]
    D --> E[Determine relevant status and scope]
    E --> F[Evaluate subject, action, resource, context]
    F --> G[Permit or deny]
    G --> H[Record audit]
```

This is a responsibility model; it does not require every architecture to have a separate service for each step.

### 5.2. Missing credentials and invalid credentials are not the same state

If an endpoint allows public access and the request has no credential, the system may create an anonymous subject.

If an endpoint requires authentication, missing credentials must be handled according to the endpoint’s authentication contract.

If the client sends an invalid credential, the system must not extract unverified claims from it to establish a subject. Endpoints with optional authentication must clearly specify whether to continue serving the public portion or return an error; partial permissions must never be retained from a credential that failed verification.

Dangerous example:

```text
Invalid token
    yet still read account_id from the payload
    and create a "logged-in" subject
```

Being able to read data and trusting data are two different things.

### 5.3. Do not accept a subject directly from an arbitrary header

```http
POST /api/invoices/invoice-9001/approve
X-Subject-Id: account-admin
```

If a client is allowed to set this header itself, the server must not treat it as proof that the caller has the identity `account-admin`.

A system with a trusted gateway may pass security context via headers or internal messages, but that relationship must be protected: authenticate the sender, control the routing path, and prevent spoofing or gateway bypass.

A header name does not create trust. An authenticated source and a data-passing contract determine which values can be used.

### 5.4. Pseudocode for an invoice application

```text
function approveInvoice(request, invoiceId):
    authResult = authenticateRequest(request)
    if authResult is not valid:
        rejectUnauthenticatedAndStop()

    subject = resolveApplicationSubject(authResult.trustedIdentity)
    if subject is missing or subject is disabled:
        denyAndStop()

    invoice = loadInvoice(invoiceId)
    membership = loadActiveMembership(subject.id, invoice.tenantId)
    if membership is missing:
        denyAndStop()

    decision = authorize(
        subject = subject,
        membership = membership,
        actor = authResult.trustedActor,
        delegation = authResult.trustedDelegation,
        action = "invoice.approve",
        resource = invoice,
        context = trustedRequestContext(authResult)
    )

    if decision != PERMIT:
        recordDeniedDecision()
        denyAndStop()

    applyApprovalWithApplicationConsistencyRules(invoice, subject)
    recordSuccessfulAction()
```

The pseudocode describes an application that requires a mapped subject with an active membership in the invoice’s tenant. A workload or public access model may require a different policy.

The fields `trustedActor` and `trustedDelegation` may only be used if the system has a trusted mechanism to establish them. You cannot add a field to a request and assume the information automatically has security validity.

## 6. Subject in RBAC and ABAC

### 6.1. RBAC: permissions via roles, with scope

In RBAC, a subject is typically assigned roles directly or via groups, memberships, or similar relationships.

```text
Subject: account-2048
Role: invoice_viewer
Scope: tenant-a
```

When the subject requests to read an invoice belonging to tenant A, the system checks whether the role grants read permission within that scope.

If the same account has the `invoice_approver` role in tenant B, this role does not automatically take effect for tenant A’s invoices.

A flawed modeling approach is taking the union of all roles across all tenants and placing them on the subject without preserving scope:

```text
subject.roles = [invoice_viewer, invoice_approver]
```

If policy only inspects role names, the subject can receive permissions where none were granted. The relationship between subject, role, and applicable scope must be preserved or looked up.

### 6.2. ABAC: subject attributes combined with resource and context

An illustrative policy:

```text
Allow invoice.read when:
  subject.type == "human"
  and membership.status == "active"
  and membership.tenant_id == resource.tenant_id
  and subject.department == resource.department
  and subject has invoice.read permission within the resource scope
```

Here, the department attribute does not replace all other checks. Being in the same department does not by itself create permission to read every resource.

ABAC can also apply to workloads, such as checking deployment environment, service type, or permitted data scope. These attributes must be established from a source trusted by the policy.

When a required attribute is missing, you should not default to a broader value such as “all tenants” or “all departments”. The policy must specify how missing data is handled.

### 6.3. Authentication conditions belong to context, not fixed permissions

A sensitive action may require additional authentication or recent authentication.

Example:

```text
Subject has invoice.approve permission
but current session does not meet the additional authentication condition
    → do not allow performing the action yet
```

After completing MFA via a supported mechanism, the subject remains the same entity, while the authentication context changes. The system needs to re-evaluate the policy.

`mfa_enabled=true` in a profile should not be treated as proof that the current session has completed MFA. Registering an MFA method and successfully using that method in an authentication flow are two different events.

Nor should completing MFA be turned into a permanent administrative role. Permissions and authentication assurance level are separate components of the decision.

## 7. Subject and actor in delegation

### 7.1. When both parties are the same

In a simple application model, Lan logs in directly and requests to read an invoice herself. Logs can record Lan as the subject and do not need a separate actor if there is no additional semantics.

However, the application can still record the client or access channel for operational purposes. A client is not necessarily a different user.

### 7.2. When an application calls on behalf of a user

The reporting application calls the API on Lan’s behalf:

```text
Effective subject: Lan's account
Actor/client: reporting application
Delegation scope: invoice.read
Resource: tenant A's invoice
```

In this example, the read decision needs to consider simultaneously:

- Whether Lan has permission to read that resource.
- Whether the application is allowed to use read permission on Lan’s behalf in this flow.
- Whether the delegation scope includes the action.
- Whether tenant, resource, and context constraints are satisfied.

Do not add Lan’s permissions and the application’s permissions together to create broader authority beyond the intended delegation. These are constraints that must be satisfied under the chosen model, not a permission-union formula applicable to every grant type and every API.

If the application is delegated read permission, the fact that Lan has delete permission does not grant the application delete permission.

### 7.3. When a service uses its own permissions

A background job can use a workload identity to read aggregated data under a service-specific policy.

In that case, the subject may be the workload; a represented user does not necessarily exist.

Do not automatically set the subject to the person who created the job to avoid designing workload permissions. If creating the job requires a human’s permission, there can be two separate decisions:

1. Is the user allowed to create or configure the job?
2. Is the workload allowed to perform the data operation when the job runs?

The two decisions occur at two different times and do not necessarily use the same subject.

### 7.4. Controlled impersonation must preserve the actual actor

A support tool may allow authorized staff to open the interface in a customer’s context.

If the system merely replaces the subject with the customer’s account and drops the support staff’s identity, logs will make the action look as if the customer performed it themselves.

An auditable model needs to preserve:

```text
Effective subject: customer account
Actual actor: support staff account
Mode: controlled impersonation
Scope: set of permitted operations
Approval/reference: operational basis if required
```

Not every product uses the same field names or token mechanisms. What is mandatory from a design standpoint is not losing the actual acting identity and not letting impersonation authority leak beyond the granted scope.

## 8. The subject in a token is not always the subject of every decision

### 8.1. The sub claim must be read according to token type

In a valid OIDC ID token, `sub` identifies the user at the issuer within the token issuance context. To link an external identity, an application usually needs the pair `iss` and `sub`, not a bare `sub`.

This identifier is not by default:

- The application’s internal account ID.
- Email.
- Role.
- Tenant ID.
- Client ID.
- Session identifier.

An issuer may issue pairwise subjects, causing the same person to be represented by different subject values in appropriate client contexts. Do not automatically merge or link accounts based on the assumption that every application will see the same `sub` string.

### 8.2. Access tokens have their own semantics

The subject described in an access token may be a user or an application/workload, depending on the flow and the issuing system’s conventions.

Do not apply the ID token’s meaning of `sub` to every access token. An access token can also be an opaque string rather than a JWT for the API to read directly.

An API must know:

- Which token types are accepted.
- Which issuers and intended usages are trusted.
- Whether the token is intended for this API.
- How to determine the subject and client/actor under the contract.
- How to interpret scopes and related constraints.
- How to map into internal policy.

An ID token serves as the authentication result at the client in OIDC; do not use it as an API access token merely because it contains user information.

### 8.3. From token to subject is a policy step

Example:

```text
Validated token
    ↓
External identity by issuer and subject
    ↓
Account or workload mapping accepted by the application
    ↓
Current status and relationship checks
    ↓
Subject context for the specific decision
```

A valid signature helps verify the source and integrity under the mechanism in use. It does not by itself guarantee the issuer has authority to grant every role inside the application.

Similarly, `aud` describes the intended recipient under token semantics; it is not the caller’s identity and does not replace permission checks on the resource.

## 9. Lifecycle of subject context and permission changes

### 9.1. A subject exists within a processing context

An account can exist for years, whereas the subject context of a request is the representation used at a single processing point in time.

An application may restore information from a session to build a new subject context for each request. Data such as roles or memberships may be retrieved from cache, tokens, or the authoritative permission source depending on the design.

Accordingly, it is necessary to specify clearly:

- Which values are retained from login time.
- Which values are re-checked when processing a request.
- What lifetime and invalidation/update mechanism caches have.
- How a revoked account or membership status takes effect.
- How long the system can tolerate stale data.

A person remaining the same subject by identifier does not mean they always keep the same set of permissions.

### 9.2. Revoking an account does not automatically revoke all issued contexts

Suppose Lan logs in at 09:00, is disabled at 09:10, and sends a still-unexpired token at 09:12.

If the API relies solely on data inside the token without an appropriate update or revocation mechanism, the request may continue to be accepted.

A design must consider accounts, sessions, refresh tokens, access tokens, permission caches, and data replicas in connected systems.

You should not claim “instant revocation” merely because status changed in one table. You must determine how the authorization decision point receives or checks the change.

### 9.3. Keep contexts isolated between requests

A privileged subject context must be bound to the right request and have a clear lifecycle.

A dangerous example is storing the current user in an application-wide shared variable:

```text
global currentSubject = subjectOfLatestRequest
```

Two concurrent requests can use the wrong subject. The system might record Lan’s data as Minh’s action or apply administrative permissions to another request.

You should use the framework’s context management mechanism and understand how it behaves with asynchronous processing. Propagating context to threads, tasks, or callbacks must not rely on an assumption that “current user” always follows along automatically.

Within the evaluation of a single request, avoid arbitrarily mutating the subject’s identifier, actor, or membership. If a context switch is needed, there must be an explicit, controlled transition step.

### 9.4. For queued tasks, distinguish the requester from the executing subject

A user may create a report export request, while a worker executes it a few minutes later.

There may be separate pieces of information:

```text
requested_by: person who created the request
executing_subject: workload performing the execution
represented_subject: represented person, if the design has one
target_scope: tenant and resources of the task
```

Do not assume `requested_by` is always the effective subject when the worker runs.

If the model requires the user’s permissions to still be valid at execution time, the worker must re-evaluate that condition. If the task is accepted by the service and executed under its own authority, a corresponding policy is needed for the workload and the accepted scope of work.

Copying the entire subject context along with all roles from task creation time and using it indefinitely makes stale permissions continue to take effect unintentionally.

## 10. Auditing subject and actor

Audit records must help answer: which subject was evaluated, who made the call, what scope was used, what action was requested, and what the outcome was.

Example:

```json
{
  "event": "authorization_decision",
  "subject_type": "human",
  "subject_account_id": "account-2048",
  "actor_client_id": "reporting-app",
  "delegation_mode": "on_behalf_of_user",
  "target_tenant_id": "tenant-a",
  "action": "invoice.read",
  "resource_id": "invoice-9001",
  "decision": "DENY",
  "reason": "MISSING_DELEGATED_PERMISSION",
  "request_id": "request-c82a",
  "occurred_at": "2026-10-01T08:00:00Z"
}
```

This is an illustrative schema. A workload task may not have a human `subject_account_id`; a direct call may not need delegation fields.

Principles to maintain:

- Use stable identifiers rather than recording only display names.
- Preserve the scope needed to distinguish tenants or identity domains.
- Record both the effective subject and the actor when the model distinguishes them.
- Distinguish the authorization decision from the actual operation outcome.
- Use a request ID or appropriate event correlation to link steps.
- Do not log passwords, private keys, session cookies, or full bearer tokens.
- Log only necessary information, with appropriate access controls and retention periods.

An event “Lan read invoice” missing the actor can obscure the fact that a reporting application or support staff acted on Lan’s behalf. Conversely, recording only the service name can lose the represented user in the decision.

Identifiers used in logs can also enable activity correlation. Removing real names should not be treated as having removed all sensitive factors.

## 11. Examples of reasoning about subjects

### 11.1. Viewing one’s own profile

Lan calls the endpoint to view her profile.

A rule may require the subject to be authenticated and the subject’s account identifier to match the account owning the profile, or the subject to hold appropriate support/admin permissions.

Do not take `accountId` sent by the client as the subject and compare that same value against the URL. That approach only compares two pieces of client-controlled data.

Furthermore, matching the owner satisfies only part of the policy. Certain sensitive fields or actions may still have additional conditions.

### 11.2. Same person, two privilege contexts

Lan has a regular account and an administrative account.

When logged into the regular account, the subject must not automatically receive the administrative account’s permissions just because both accounts link to the same HR profile.

When privileged operations are needed, the system must establish the proper permitted identity or context, verify activation conditions, and record it appropriately.

Linking to the same person aids auditing; it is not an instruction to merge permissions.

### 11.3. Application has read permission, user has delete permission

Lan has permission to delete invoices, whereas the reporting application is only delegated to read on Lan’s behalf.

A delete request sent by the application must be denied if it does not satisfy the delegation scope. Having Lan as the subject does not remove the limits applied to the actor/client.

If the application needs to operate using its own workload permissions, that is a different permission model and must be designed, authenticated, authorized, and audited accordingly.

### 11.4. One workload serving multiple users

A backend uses the same service identity to call an API for many users.

You cannot look solely at the workload identity and conclude that every user is allowed to read the same data. A trusted mechanism is needed to preserve user context, or policy must be designed at the layer responsible for the corresponding authorization.

Self-declared `userId` data passed across multiple layers does not become an authenticated identity on its own. Each boundary needs to know which party is authorized to assert the subject and the delegation scope.

### 11.5. Membership expires before a job runs

Lan creates a report export job in tenant A while her membership is active. Before the worker executes, her membership expires.

The system needs to apply the defined execution-time policy. If the job requires Lan to still have permission at runtime, it must re-check and deny or cancel per workflow when the condition is no longer met.

If the service is authorized to complete an already-accepted workflow independently of Lan’s current permissions, the workload subject, basis of acceptance, and permitted scope must be explicitly documented. Do not solve this by silently keeping a copy of old user permissions.

## 12. Common mistakes

| Mistake | Consequence | Appropriate design |
|---|---|---|
| Using client-sent account ID as an authenticated subject | Impersonating another user’s identity | Establish subject from authentication and trusted mapping |
| Confusing the data owner with the accessor | Checking permissions against the wrong entity | Separate subject, resource, and resource owner |
| Using name/email as the sole identifier | Merging wrong subjects or granting wrong permissions | Use stable, scoped identifiers |
| Putting all roles from all tenants into one list | Permissions leak into ungranted tenants | Preserve scope on role assignments and memberships |
| Treating any signed claim as internal permission | Over-trusting issuer or attributes | Verify source, purpose, and mapping rules |
| Dropping actor information in delegated calls | Unable to explain delegation and accountability | Preserve effective subject, actor, and relevant scope |
| Treating enrolled MFA as performed MFA | Bypassing session authentication conditions | Check trusted authentication context when required |
| Storing subject in a shared variable across requests | Mixing identities and permissions under concurrency | Use appropriately scoped context |
| Copying permissions into a job indefinitely | Executing with expired permissions | Define re-evaluation policy and executing subject |
| Locking an account while ignoring sessions/tokens | Old access continues | Design revocation and bound stale data |
| Logging tokens instead of audit identifiers | Logs become a credential leak source | Log necessary references, separate from access secrets |

## 13. Design questions you must be able to answer

1. For each request type, is the subject a human, a workload, an anonymous subject, or a delegated context?
2. Within which domain is the identifier unique, and how is it mapped from a principal or external identity?
3. Which source is authoritative for each attribute used for authorization?
4. Is tenant the scope of the account, membership, or resource, and how are the relationships checked?
5. Which roles, permissions, and authentication conditions apply to the action under consideration?
6. When the actor differs from the effective subject, how is that information established and protected?
7. For how long does disabling an account or revoking a role affect sessions, tokens, and caches?
8. Can the subject context be shared or mispropagated across requests and asynchronous tasks?
9. Do logs distinguish the requester, the represented subject, and the executing workload?
10. When the subject cannot be sufficiently identified or a required attribute is missing, does the system deny or follow which policy?

The answers should be reflected in the data model, trust boundaries, and policy enforcement, rather than existing only in a variable named `currentUser`.

## 14. Key takeaways

The subject is the entity that an authorization model evaluates for an action and a resource. Identity, principal, account, and session provide the parts that establish the subject; roles and attributes contribute to determining permissions.

A subject needs scoped identifiers, data from trusted sources, and a context appropriate to the processing time. An authenticated subject does not automatically hold every permission, and a token’s subject is not by default the internal account or the actual actor of every operation.

In delegation flows, workloads, and asynchronous tasks, the effective subject, actor, and scope of responsibility must be kept clear. This is the foundation for applying least privilege, managing privileges, revoking access, and auditing in an explainable way.
