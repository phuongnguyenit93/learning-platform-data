# Machine-to-Machine Access

## 1. What Is Machine-to-Machine Access?

**Machine-to-machine access**, often abbreviated as **M2M access**, is when a program accesses another system's resources using a system-recognized identity and permissions, rather than requiring a human to log in directly for every operation. The caller can be a service, batch job, pipeline, agent, or integration program.

For example, the `billing-sync` task reads approved invoices from an invoice API and transfers data to the accounting system. The task must prove it is an authorized program and only perform the exact operations granted to it.

In IAM, a service account is typically the principal representing that program. However, M2M describes an **access pattern**; it does not require every platform to use the same object type or the same name "service account." An API client or platform-managed workload identity can also fulfill the corresponding role.

M2M is not merely "successfully sending a token." A complete access path must connect caller identity, authentication proof, target resource, authorization decision, and revocation capability. This lesson focuses on designing those relationships under the principle of least privilege.

## 2. Components of an Access Decision

An M2M decision can be described by the tuple:

```text
principal + action + resource + context → allow or deny
```

| Component | Meaning | Example |
|---|---|---|
| Principal | Authenticated identity | `svc:prod:billing-sync` |
| Action | Specific requested operation | Read approved invoices |
| Resource | Target object acted upon | Invoices of business unit A |
| Context | Conditions relevant to the decision | Environment, tenant, invoice status |
| Policy | Rules combining the above info | Only read approved invoices within scope A |

Three questions must be kept separate:

1. **Who is allowed to use this identity?** For example, only the `billing-sync` workload in production may obtain credentials for `svc:prod:billing-sync`.
2. **Which credentials are issued to the identity?** For example, an access token scoped for the invoice API with a defined lifetime and scope.
3. **Which requests does that credential allow at the resource?** For example, a valid token still does not permit altering customer bank details.

Permission to obtain a token does not equate to permission to access every API. Conversely, assigning roles on a resource is meaningless if any workload can claim the identity holding those roles.

## 3. Designing Service Accounts for M2M

### 3.1. Separating identities by permission and lifecycle boundaries

Do not use one shared account for all programs, because when credentials leak it becomes very hard to bound impact or identify which party performed an action. Applications with different purposes, owners, or permissions generally need separate identities.

For example:

```text
svc:prod:billing-sync
svc:dev:billing-sync
svc:prod:invoice-report
```

`billing-sync` in production can read real invoices, whereas the development instance may only access test data. `invoice-report` only needs to read reporting data and must not receive the sync job's write permissions.

It is unnecessary to create a new principal for every replica if they share the same role and policy. One logical identity can serve the entire service while issuing separate per-instance credentials and logging instance info for auditing. Know what granularity revocation reaches: one credential, one instance, or the whole service identity.

### 3.2. Defining owner and intended purpose

Every service account needs an owner accountable for purpose, permissions, allowed consuming workloads, and retirement plan. Ownership should tie to the system-management team, not just an individual employee who created the account.

A governance description may record:

| Attribute | Example |
|---|---|
| Identity | `svc:prod:billing-sync` |
| Purpose | Sync approved invoices to accounting |
| Owner | Finance applications team |
| Consuming workloads | Approved production sync job |
| Target resources | Designated invoice API and accounting API |
| Primary permissions | Read approved invoices, create corresponding journal entries |
| Revocation criteria | Integration retired, owner changed, or compromise detected |

This information supports governance and auditing, not a universal IAM schema across all products.

### 3.3. Controlling who can modify identities and permissions

Permissions to manage a service account can sometimes carry greater impact than permissions to call a specific API. Someone might not directly read invoices, yet if allowed to self-issue credentials or attach arbitrary workloads to `billing-sync`, they can perform that action indirectly.

Therefore, inspect administrative permissions such as key creation, modifying federation config, attaching identities to workloads, editing policies, or granting impersonation. A service account with a low-privilege role in one place can still become an escalation path if allowed to assume another stronger identity.

## 4. Choosing Authentication Proof

M2M does not mandate a single credential type. The mechanism must fit the capabilities of caller, credential issuer, and target resource.

| Mechanism | Usage in M2M | What must be controlled |
|---|---|---|
| Shared secret or API key | Caller presents issued secret value | Distribution, copying, permission scope, and rotation |
| Private key and signature | Caller proves ability to use key | Key protection, signed payload, and protocol replay protection |
| Client certificate, mTLS | Authenticates caller at connection layer | Trust anchors, certificate identity, and post-auth authorization |
| Access token | Caller invokes resource with issued token | Issuer, audience, lifetime, permissions, and revocation method |
| Platform identity or federation | Workload receives credentials via environment proof | Conditions to receive identity and trust level of environment |

An OAuth client credentials model can issue access tokens for a client acting under its own permissions. How the client authenticates to the authorization server may be a secret, key, or other supported mechanism. Do not equate this flow's name with mandatory use of long-lived passwords.

With federation, restrict the issuer and exact accepted workloads via subject, audience, or platform-appropriate attributes. Trusting any signed assertion from an issuer without bounding workloads can grant privileged identities to unintended parties.

When automated short-lived credentials are feasible, fewer long-lived secrets need distribution to apps. Even so, protect issued tokens and control eligibility to request credentials. Short-lived tokens do not stop an attacker from continuously requesting fresh tokens if they already control a trusted workload.

## 5. M2M Access Flow and Trust Boundaries

The following flow illustrates a workload acquiring an access token to call an invoice API:

```mermaid
sequenceDiagram
    participant W as Billing sync workload
    participant I as Identity issuer
    participant A as Invoice API
    participant P as Resource policy
    W->>I: Workload proof and token request for Invoice API
    I->>I: Verify identity and eligibility for token
    I-->>W: Time-limited access token
    W->>A: Invoice read request + access token
    A->>A: Verify token and establish trusted principal
    A->>P: Principal, action, resource, context
    P-->>A: Allow or deny
    A-->>W: Permitted data or error
```

The issuer, API, and policy evaluator components may be deployed together or separately. The diagram illustrates responsibilities; it does not require every request to call an external policy server.

At least three boundaries must be understood:

- **Workload → issuer:** what proof does the issuer verify, and why is the workload permitted to obtain the requested identity?
- **Workload → resource:** does the caller authenticate the target server properly, and does the resource validate the caller's credential properly?
- **Authenticated principal → business action:** are permissions checked for the exact object, tenant, and business state?

Transport channels must be protected. Callers must never send tokens to arbitrary URLs supplied by external input. If an attacker can alter the destination address of a request, a validly signed token does not stop the token from being sent to the attacker's server.

## 6. Audience, Scope, Role, and Resource Permissions

These concepts are related yet not equivalent:

| Concept | Key question | Limitation |
|---|---|---|
| Audience | Which recipient is the token intended for? | Right audience does not prove the request has sufficient permissions |
| Scope | Which access scope was granted to the token? | Meaning depends on issuer and API contract |
| Role | Which permission group does the principal hold in policy? | Role name alone does not reveal full effective permissions |
| Resource permission | May the principal perform the action on this object? | Must evaluate exact object and relevant conditions |

A token intended for `invoice-api` must not be accepted at `accounting-api` simply because both APIs trust the same issuer. Audience is the boundary where a token may be used; the resource server must enforce that boundary.

A scope like `invoice.read` also does not necessarily constrain business unit or tenant. If policy permits reading only Unit A's invoices, the API must enforce a binding condition rather than just checking the scope string and returning all data.

RBAC can group permissions by function, such as an invoice-reader role or journal-entry role. ABAC can add conditions over principal, resource, and request attributes. How allow, deny, inheritance, or conditions combine depends on each system's policy model; effective permissions cannot be deduced from a single standalone role.

The following pseudocode illustrates a business decision, not a specific policy language:

```text
principal = authenticate(request.credential)

require principal is authorized for "invoice.read"
require invoice.businessUnit is within principal's scope
require invoice.status == "APPROVED"

return exportable invoice fields
```

Caller-supplied `businessUnit` or `tenant` values do not grant permissions. The API must verify them against the principal and actual resource. If a caller can pass `tenant=B` to cross into B's data, successful authentication fails to protect tenant boundaries.

## 7. Design Example for Billing Sync

### 7.1. Defining minimal permissions

The `billing-sync` task needs to read approved invoices of Unit A and create corresponding journal entries. It does not need to modify invoices, change payment info, or delete accounting data.

| Caller | Target resource | Granted permissions | Excluded permissions |
|---|---|---|---|
| `svc:prod:billing-sync` | Invoice API | Read approved invoices of Unit A | Modify invoices, view all units |
| `svc:prod:billing-sync` | Accounting API | Create journal entries within integration scope | Delete entries, alter policies, administer users |
| `svc:prod:invoice-report` | Reporting data | Read aggregated dataset | Use Billing Sync's write permissions |

Entry-creation permissions must also restrict permitted data payloads and enforce business validations. A role named "integration" does not replace specifying accepted entry types, units, and fields.

### 7.2. Issuing appropriate tokens per target

`billing-sync` may need two access tokens: one for the Invoice API and one for the Accounting API, depending on the token-issuance design. Do not forward a token received from the first API to the second API unless audience and contract allow it.

The credential provider must key at least on the attributes determining token usage, such as principal, audience, and requested scope. Mis-caching tokens across two destinations or two identities can cause errors or break access isolation.

The workload acquires credentials using its approved execution identity. Do not let business-request senders arbitrarily select privileged service accounts or pass identity names for the workload to impersonate. Those values must be constrained by configuration and trust policies.

### 7.3. Handling requests and retries

```text
invoices = invoiceClient.readApprovedInvoices(allowedBusinessUnit)

for each invoice in invoices:
    entry = transformAndValidate(invoice)
    accountingClient.createEntry(
        entry,
        idempotencyKey = stableReferenceFor(invoice)
    )
```

This is illustrative business pseudocode, not a product API. `allowedBusinessUnit` must be verified by the resource server against the principal, not merely self-declared by the workload.

Idempotency keys help the system handle retries without creating duplicate entries per the designed contract. They are neither authentication proof nor a replacement for permission checks. The system must also specify key scope, behavior when reusing a key with different payloads, and retention duration for results.

When credentials expire, the workload can request a new token via supported mechanisms and retry with bounds. If the resource denies for insufficient permissions, repeating token requests will not fix policy. For timed-out writes, handle uncertain outcomes before retrying to avoid duplicate side effects.

## 8. Acting as the Service vs. Acting on Behalf of a User

A program may call APIs under its own authority, or participate in a flow acting on behalf of a user. The two cases carry different semantics.

| Case | Entity needing evaluation |
|---|---|
| Batch syncing invoices per approved task | Service account and its job scope |
| Intermediary API handling a user's view-invoice request | Caller workload plus user permissions or trusted delegation context |
| Job authorized to impersonate another principal | Origin workload, impersonation permission, and target principal permissions |

Client credentials tokens generally represent a client acting under its own permissions. Never assume such a token proves any specific end user logged in or was permitted to access an invoice.

If an intermediary API holds broad read permissions yet accepts requests from low-privilege users, it can become a **confused deputy**: tricked into performing actions the user is not permitted to perform. Enforce user permissions at the proper boundary and propagate delegation context via a trusted mechanism when downstream services need it.

Do not solve this by adding an `X-User-Id` header and trusting whatever the caller sends. The system must know who generated that info, how it is protected, and whether the receiver can verify it.

With impersonation, permission to use another identity is a distinct sensitive privilege. Restrict who can impersonate whom, for what purpose, under what conditions, and retain original actor trails per system capability. Logging only the target principal can strip vital attribution from investigations.

## 9. Additional Protective Layers

### 9.1. Network controls

Firewalls, network policies, or private endpoints help constrain connection sources and reduce attack surface. However, IP addresses or network co-location do not prove service account identity. A compromised process inside an allowed network can still send unauthorized requests if the resource skips authentication.

Similarly, a valid token does not mean every network source should reach the resource. Network controls and IAM can operate together where appropriate, yet monitor denial reasons separately so connectivity errors are not mistaken for permission errors.

### 9.2. Service mesh and proxies

A mesh can perform mTLS between proxies and supply workload identity at the network layer. If mTLS terminates at a proxy, the application needs a trusted channel to receive security context and must be protected against direct calls bypassing the proxy.

Proxy-generated identity headers are trustworthy only when the proxy controls them, strips forged values from untrusted sources, and the app accepts data solely over the protected path. Nor does mTLS automatically grant business permissions for every request; decisions by action and resource are still required.

### 9.3. Rate limiting and blast-radius bounds

Rate limits, quotas, and per-job volume caps can curb damage from buggy programs or abused credentials. They do not replace authorization: a rate-limited caller still must not access out-of-scope resources.

For sensitive operations, approval workflows or time-bound permissions aligned with business needs can be designed. Approvals must bind to specific actions, data, or execution runs when necessary, rather than turning one approval into perpetual admin permissions.

## 10. Access Lifecycle and Incident Response

An M2M access path has a lifecycle spanning provisioning, operation, review, and revocation. Token management is only one part of this lifecycle.

| Stage | What needs control |
|---|---|
| Initial grant | Owner, purpose, eligible workloads, and least privilege |
| Active operation | Credential renewal, request validation, and auditing |
| Changes | Rotation, updating resources or permissions for new needs |
| Review | Reconciling existing permissions against ongoing tasks |
| Retirement or incident | Block new issuance, revoke credentials/permissions, handle active sessions |

When an instance is compromised, determine whether the attacker only grabbed one token or still controls the token-issuance source. Those two situations require different response scopes.

Measures may include stopping or isolating the workload, blocking it from obtaining new credentials, revoking relevant credentials, removing faulty federation links, and applying resource-side deny policies per supported mechanisms. Existing sessions or connections must also be evaluated.

Not every token invalidates immediately when an account is locked. Tokens verified offline can remain accepted until expiration if the resource server lacks extra revocation info. Certificates or open connections likewise behave according to deployed verification and session-management mechanics.

When an issuer is temporarily unavailable, systems may continue using valid cached credentials and validation material per policy. Never use expired tokens or skip signature verification to keep a batch job running. If identity cannot be verified, deny access per designed contract and log errors for operations to address.

## 11. Auditing M2M Access Paths

A useful access event should show the authenticated principal, action, resource, outcome, timestamp, and request correlation info. When federation or impersonation occurs, store the original actor and identity relationship if supported.

It should be possible to link the following events:

```text
Workload starts execution
    → Acquires credential under assigned identity
    → Calls API and receives authorization decision
    → Executes or denies business action
    → Completes run
```

Run IDs or correlation IDs help link events, yet are not identity proof. Caller-supplied values must be distinguished from authentication-system-generated data.

Do not log raw access tokens, client secrets, API keys, or private keys. Non-secret credential identifiers may be logged for investigation, provided you verify that value is genuinely safe to log. Invoice, customer, or tenant data in logs must also be minimized and appropriately protected.

| Signal | Investigation question |
|---|---|
| Service account calls API outside its task | Are granted permissions too broad or was the credential abused? |
| Token requested by unexpected workload | Were identity-eligibility conditions or runtime environments altered? |
| Repeated tenant-level denials | Is there a mapping bug, invalid input, or attempt to cross data boundaries? |
| Sharp spike in write operations | Faulty retries, business logic bug, or unauthorized behavior? |
| Identity remains active after job retirement | Are other credentials, sessions, or workloads still using it? |

Anomalous signals must be reconciled against run schedules, deployment changes, and account purpose. Do not treat every discrepancy as an intrusion, yet do not ignore it merely because the principal name resembles a legitimate service.

## 12. Applied Exercise

An organization has three workloads: invoice synchronization, report export, and application deployment. All three share one API key with administrative permissions. The deployment workload accepts code from multiple branches, while the reporting job only needs to read aggregated metrics.

Redesign M2M access by:

1. Defining service accounts, owners, and environment boundaries.
2. Choosing an authentication mechanism per workload and explaining the source of initial trust.
3. Listing principal, action, resource, and context for each access path.
4. Distinguishing permission to obtain credentials from permission at the target resource.
5. Constraining which workloads or deployment branches may receive the production deployment identity.
6. Describing how to detect and revoke access once the old API key has leaked.
7. Identifying audit data to retain and credentials excluded from logs.

A sound design might separate identities by task, use audience-scoped short-lived tokens where supported, restrict permissions by resource, and block unapproved code from obtaining the production deployment identity. If an integration still requires an API key, that key must be uniquely scoped, protected, and have a clear revocation lifecycle.

## 13. Key Takeaways

M2M access is the entire path from workload to action on a resource. Authentication proves identity; authorization decides whether that identity may execute a specific request. Service accounts must be governed on both sides: who may use them and what they may access.

A controllable design separates identities appropriately, protects credentials, restricts audience and permissions, preserves delegation context, and maintains realistic auditing and revocation. Once those boundaries are clear, automation can run reliably while upholding least privilege across the entire lifecycle.
