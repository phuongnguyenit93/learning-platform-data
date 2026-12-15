# IAM in Application Architecture

## Lesson Objectives

In the **IAM Foundations** chapter, this lesson places identity and access management within the structure of a real-world application. After studying it, you will be able to:

- Identify the responsibilities of an identity provider, application, API gateway, business service, and data store.
- Distinguish identity management, authentication, session management, and resource permission enforcement.
- Trace human identities and workload identities across multiple trust boundaries.
- Recognize architectural choices concerning SSO, OAuth/OIDC, RBAC, ABAC, tokens, and sessions.
- Explain the impact of permission changes, access revocation, and IAM component failures on system operation.

## 1. IAM is a cross-cutting architectural responsibility

An application can have a login screen, a centralized identity service, and a user database yet still leak data by checking permissions in the wrong place. For instance, the API gateway confirms the caller is signed in, while the invoice service returns any invoice by passed-in ID. Identity was authenticated, yet permissions on the specific invoice were never checked.

Therefore, when placing **Identity and Access Management (IAM)** into an architecture, three groups of responsibilities must be defined:

1. **Identity and permission management:** where identities originate, who is granted what permissions, and how permissions change and terminate.
2. **Establishing access context:** how subjects are authenticated, which evidence is accepted, and how sessions or tokens are used.
3. **Protecting actions on resources:** which component decides and which component blocks invalid requests.

IAM does not have to be a single server. It is a coordination of policies, processes, and technical components. Some responsibilities can be centralized for shared use; constraints tied to data and business rules usually still need enforcement in the application owning the resource.

### End-to-end example

Consider an invoicing platform serving multiple companies. Users access it via a browser; a backend serving the UI calls an invoice API. A report export service processes tasks from a queue. The organization uses an identity provider to support centralized login and MFA.

The business requirements are: company A's accountant may only view invoices within their assigned scope; approvers can approve invoices within limits; the report export service only reads necessary data. When an employee leaves or transfers companies, access permissions must be adjusted across relevant components.

## 2. Start from subjects, resources, and trust boundaries

Before drawing a box labeled "IAM", identify what it must protect.

| Element | Architectural question | Example |
| --- | --- | --- |
| Human subject | Who signs in, belongs to which organization, and has what duties? | Accountant, approver, administrator |
| Software subject | Which workloads access resources without direct human interaction? | Reporting service, account sync job |
| Resource | Which data or functions must be controlled? | An invoice, a report set, permission grant functionality |
| Action | What does the subject want to do? | Read, create, approve, export data, assign role |
| Trusted information source | Who has authority to assert identity, attributes, or status? | IdP, HR system, company membership data |
| Trust boundary | From which domain to which domain does data flow, and where is it checked? | Browser to backend; invoice service to reporting service |

A **trust boundary** is where a claim cannot be accepted by default simply because it arrived at the system. A browser can send `userId`, `role`, or `companyId`, yet those values are not proof of the caller's identity and permissions.

Similarly, a connection arriving from an internal network does not suffice to prove which service is calling or what it is permitted to do. The receiving service needs mechanisms to authenticate the caller and appropriately restrict actions.

### Client-side data versus verified data

Distinguish two types of data:

- **Request parameters:** the invoice ID to read, the company currently selected in the UI, report filters.
- **Verified security context:** current principal, accepted identity issuer, set of accessible companies, permission status per policy.

A user may select company B in the UI; the backend accepts that context only if the current principal actually holds permissions in company B. User selection does not create membership rights on its own.

## 3. Reference architecture and component responsibilities

```mermaid
flowchart TD
    HR["HR or identity source"] --> Lifecycle["Account and permission lifecycle management"]
    Lifecycle --> IdP["Identity provider: IdP"]
    Lifecycle --> Access["Permission and policy data"]
    Browser["Browser"] --> BFF["Backend for Frontend: BFF"]
    Browser <-->|"Login flow"| IdP
    BFF <-->|"Auth protocol exchange"| IdP
    BFF --> Gateway["API gateway, if present"]
    Gateway --> Invoice["Invoice service: business permission checks"]
    Invoice --> Access
    Invoice --> DB["Invoice data store"]
    Invoice --> Queue["Report export task queue"]
    Queue --> Export["Report export workload"]
    Export --> Invoice
    IdP --> Audit["Security and audit logs"]
    Lifecycle --> Audit
    Invoice --> Audit
    Export --> Audit
```

This is a responsibility model for analysis, not a mandatory service count. In a small application, the BFF and invoice service may live in the same process; an API gateway or queue might not be needed. Arrows in the diagram do not depict every step of a login protocol.

| Component | IAM-related responsibilities | Responsibility limits to understand |
| --- | --- | --- |
| HR or identity source | Provides authoritative data on users, organizational relationships, employment status | Does not directly decide every permission on invoices |
| Lifecycle management | Creates, updates, disables accounts; grants and revokes permissions per process | Must track actual application status at target systems |
| IdP — Identity Provider | Authentication, MFA, federation support, and providing protocol-compliant results | Does not inherently know every business rule of the application |
| BFF — Backend for Frontend | Receives login results, manages app sessions, and calls APIs for the UI | Still must protect requests from the browser and scope permissions when calling APIs |
| API gateway | Checks at entry such as access evidence, API routes, or suitable scopes | Usually lacks enough data to decide permissions on individual invoices |
| Invoice service | Protects resources, checks company, action permissions, and business conditions | Must not skip checks just because requests passed through the gateway |
| Permission and policy data | Supplies roles, memberships, attributes, and rules | Must have clear authoritative sources, consistency, and update SLAs |
| Data store | Stores data, supports query scoping, and protects access via service accounts | Cannot infer end users unless the application passes proper context |
| Reporting workload | Processes tasks using a software identity with its own permission scope | Requires clear policies when executing work on behalf of users |

A good architecture must answer **who owns each decision**. If no component checks an invoice's company because each assumes another did, that gap can become an access vulnerability.

## 4. Separating permission management from permission enforcement

A permission change and an invoice read request are two distinct flows.

### 4.1. Identity and permission administration flow

This flow covers user enrollment, account linking, group or role assignment, privilege approvals, access reviews, and access revocation. Sources of change can be administrators, HR systems, or authorized automated workflows.

For example: a manager approves Lan as an invoice approver for company A for a set period. The system must store scope, expiration, approver, and the update outcome pushed to enforcement points.

### 4.2. Runtime access handling flow

When Lan sends a request to approve an invoice, the API must obtain valid identity context, locate the invoice, evaluate policy, and execute or block the operation. The earlier permission approval workflow supplies input data; it does not replace checking the current request.

Four logical responsibilities can be described:

| Responsibility | Question to answer | Example |
| --- | --- | --- |
| Policy administration — PAP | Who defines and modifies rules? | Rule that creators cannot approve their own invoices |
| Information provision — PIP | Where do attributes for evaluation come from? | Invoice-owning company, approver limits |
| Decision — PDP | Given current inputs, is it allowed? | Evaluating approval permissions and business conditions |
| Enforcement — PEP | Which component ensures invalid requests are blocked? | API handler before updating the invoice |

The names PAP, PIP, PDP, and PEP describe architectural roles, not a mandate to deploy four separate services. A function inside a monolith can handle policy evaluation; a shared library or a dedicated service can also do it.

What matters is that the enforcement point uses the decision properly. A decision service returning `DENY` does not protect resources if the API ignores the result and proceeds to query or update data.

## 5. Placing authentication, sessions, and tokens in the right roles

### 5.1. Centralized login and application sessions

In a web design with a BFF, the browser may be redirected to an IdP to authenticate. If using OIDC, the application receives and verifies the result per the chosen protocol flow, then establishes an application session. **OIDC adds an identity layer on OAuth 2.0; OAuth 2.0 is a resource access authorization framework.**

A single authentication at the IdP can support SSO across multiple applications. However, the IdP session and each application's session are distinct scopes. The design must specify how logout, session lifetimes, re-authentication, and revocation affect each scope.

MFA is usually performed by the IdP, while applications can request an appropriate authentication level for sensitive operations depending on integration capabilities. Completing MFA does not prove a user has permission to approve invoices; it only adds evidence regarding the authentication process.

### 5.2. BFF, browser applications, and mobile applications

With a BFF, tokens for calling downstream services can remain on the backend, while the browser holds a session identifier via an appropriately protected cookie. This design requires addressing session protection, CSRF, XSS, and state-changing endpoints. Moving tokens to the backend does not eliminate all browser-originating risks.

An application running in a browser or mobile app has different characteristics: secrets embedded in code distributed to users cannot be treated as server-only secrets. When using OAuth/OIDC, select flows and protections appropriate to the app type, such as PKCE in authorization code flows where supported. PKCE does not replace API authorization or protecting the app from malware.

The architectural challenge is specifying clearly where tokens live, which component may use them, and the impact if that component is compromised. Choices should not be driven solely by minimizing login steps.

### 5.3. Distinguishing types of evidence

| Mechanism | Conceptual role | Responsibility at the receiver |
| --- | --- | --- |
| Application session | Maintains access context within application scope | Verify session remains valid, maps to right principal, and applies current policies |
| ID token in OIDC | Provides authentication outcome to the receiving client app | Verify per OIDC and the corresponding login transaction; do not arbitrarily use as API call evidence |
| Access token | Enables caller to access resources per granted scope and conditions | API verifies token is intended for it, remains accepted, and holds sufficient permissions for the action |
| Refresh token | Lets eligible clients request new tokens per issuer policy | Keep only where permitted, protect, and manage lifecycle; do not send to invoice API instead of access tokens |

**JWT is a format, not a synonym for access token.** A token can use the JWT format or be an opaque string to the client. Do not infer a token's purpose solely because its payload is readable.

For signed JWTs, decoding the payload does not prove validity. The receiver must verify using trusted keys and algorithms, and check issuer, audience, expiration, and conditions for that token type. Opaque tokens may require verification via an authoritative service or an appropriate lookup mechanism.

## 6. Tracing an invoice read request

Suppose Lan is signed in and requests to read invoice `INV-104` in company A.

```mermaid
sequenceDiagram
    actor Lan as Lan
    participant BFF as Frontend Backend
    participant Gate as API Gateway
    participant API as Invoice Service
    participant Policy as Permission and Policy Data
    participant DB as Invoice Store
    Lan->>BFF: View INV-104 via app session
    BFF->>BFF: Check session and request context
    BFF->>Gate: Call API with appropriate access evidence
    Gate->>Gate: Check entry conditions
    Gate->>API: Forward over trusted channel
    API->>API: Verify received identity or context
    API->>Policy: Retrieve company scope and read permission
    API->>DB: Query invoice within permitted query scope
    DB-->>API: Invoice or no matching result
    API->>API: Check resource conditions before returning data
    API-->>BFF: Permitted result or denial
    BFF-->>Lan: Appropriate response
```

This flow separates three layers clearly: application session, API access conditions, and resource permissions. Some checks can be implemented commonly, yet ultimate responsibility for data must be clearly defined.

### Do not trust external identity headers

Suppose the gateway forwards headers such as `X-User-Id` and `X-Company-Id`. If users can send those headers directly to the service or the gateway fails to sanitize inputs properly, attackers can spoof context.

If choosing an architecture where the gateway authenticates and services trust gateway-emitted context, the entire transmission path and context origin must be protected: control direct access paths, sanitize client-claimed headers, and authenticate the forwarder. Another option is having services verify access tokens intended for them directly. Documentation cannot simply state "passed through gateway" while ignoring how that is proven.

### Where to block when conditions fail?

Invalid token checks can terminate requests at the entry gate. If a token is valid yet Lan lacks permission to read company B's invoices, the business layer must block the request before returning data. Error responses must also avoid disclosing resource details beyond permitted scope.

For update operations, conditions that can change concurrently—such as invoice state or owner—must be constrained appropriately within the database transaction or operation. A single check at request start does not guarantee conditions still hold if state changed before writing.

## 7. Authorization at the business and data layers

### 7.1. Combining action permissions with resource scope

RBAC organizes permission sets by responsibilities like accountant or approver. ABAC allows evaluating attributes of the principal, resource, and context. In multi-company applications, both can work together: roles indicate invoice reading is allowed, while membership limits which companies can be read.

The pseudocode below represents backend handling responsibilities, not configuration for an IAM product:

```text
function readInvoice(request):
    principal = requireVerifiedPrincipal(request)
    companyId = parseRequestedCompany(request)

    access = loadTrustedAccessContext(principal.id)
    require(access.accountStatus == "ACTIVE")
    require(companyId in access.allowedCompanyIds)
    require(hasPermission(access, companyId, "invoice:read"))

    invoice = findInvoiceWithinCompany(request.invoiceId, companyId)
    require(invoice exists)
    require(resourcePolicyAllows(principal, "read", invoice))

    recordAccessDecision(principal, "read", invoice.id, "ALLOW")
    return permittedInvoiceFields(invoice)
```

Permission data must come from trusted sources. Denial handling, error processing, and event recording must be implemented consistently; the pseudocode only illustrates the main order of responsibilities. Responses must also restrict fields if certain sensitive details have separate policies.

### 7.2. Preventing cross-company reads at the data query

If querying solely by invoice ID and forgetting scope checks, a URL change can expose data. Putting company scope directly into the query expresses the constraint right where data is fetched:

```sql
SELECT id, company_id, amount, status
FROM invoices
WHERE id = :invoice_id
  AND company_id = :authorized_company_id;
```

This example uses bound parameters and assumes `authorized_company_id` has been backend-verified as belonging to the caller's scope. The SQL statement itself does not prove the user has access to that company, nor does it cover all business conditions or field-level permissions.

List, search, statistics, file download, and report export features all require the same scope restriction principle. Protecting a single-invoice read endpoint while allowing full invoice export still breaks access boundaries.

Service accounts accessing the database also need least privilege. If using additional row-level security in the database, design how context is set and cleared when connections are reused; this supplemental mechanism does not replace proper authentication and authorization in the application.

## 8. Identity when services call each other

In distributed applications, a call can simultaneously involve **the connecting service** and **the user that service is serving**. These two identities must not be conflated.

For example, the BFF is the workload calling the invoice service, while Lan initiated the operation. Authenticating the BFF does not prove every user passing through the BFF may read invoices. Conversely, knowing who Lan is does not prove the connecting party is a service authorized to call the internal API.

### 8.1. Distinguishing workload rights from delegated rights

| Access type | Subject to evaluate | Authorization question |
| --- | --- | --- |
| Workload performing its own task | Service identity | Is this service allowed to read datasets serving its assigned duty? |
| Workload acting on behalf of a user | Workload identity alongside reliably propagated user context | Is the service allowed to perform this action for the user, and does the user have permission on the resource? |
| Administrative task | Admin human or workload with privileged scope | Who authorized the admin operation, until when is it valid, and is approval required? |

For actions on behalf of a user, effective permissions must be bound by delegation scope and policies applying to the workload, user, and resource. A service holding broad technical database credentials should not use those rights to serve arbitrary resource IDs chosen by callers.

This is a form of **confused deputy** risk: a privileged component is leveraged by another party to perform actions the requester is not permitted to perform. The defense is explicitly checking on whose behalf the action runs, on which resource, and under what delegation.

### 8.2. Do not forward tokens across every service by default

An access token issued for the invoice API is not automatically suitable for the reporting API or storage service. Receivers must check the token's audience and policy. Depending on design, an intermediary service may need to obtain another token or use a supported delegation mechanism rather than passing raw tokens anywhere.

A self-constructed JSON user context also does not become trustworthy evidence simply by being placed in an internal header. It is necessary to specify who may issue it, who may accept it, and how context is protected from tampering or spoofing.

### 8.3. Managing workload identities

Each workload or group of workloads sharing a responsibility should have an identity with clear scope, an owner, and a managed lifecycle. Certificates, runtime platform identity mechanisms, or credentials suited to the architecture can be used.

Mutually authenticated connections can help prove the identities of connecting parties; they do not answer whether that service may read company A's invoices. Channel protection, workload authentication, and business authorization are coordinated responsibilities.

Where platform capabilities permit, short-lived credentials and automated issuance limit maintaining long-lived secrets. Whatever approach is used, storage, read permissions, rotation, and revocation must be controlled. Do not share one administrative key across the BFF, invoice service, and reporting service merely to reduce configuration.

## 9. IAM in queues and background jobs

Asynchronous flows introduce a time gap between when a user requests an action and when the system executes it. That is a critical shift for access permissions.

Suppose Lan requests a report export at 09:00. The task sits in the queue until 09:15. Meanwhile, Lan transfers to another company and loses permissions in company A. The architecture must determine whether the queued task is still allowed to run.

### 9.1. Three checkpoints to separate

1. **Upon request receipt:** check whether the user is permitted to create the task, along with permitted data scope and filters.
2. **Upon execution:** authenticate the processing workload and apply policy regarding permission validity at runtime.
3. **Upon result delivery:** check who may download the report, whether the result remains valid, and whether it may be shared with others.

Having created a job should not be treated as permanent permission to download its output. Even a validly generated report may contain data no longer permitted for distribution to the requester at download time.

### 9.2. Choosing policy by job semantics

Some jobs require re-evaluating current permissions before execution. Some business workflows require continuing a validly approved order under an independent authorization record with its own scope and expiration. Both cases must be explicitly modeled rather than letting outcomes depend on whether an old token happened not to expire yet.

In the reporting example, policy might require the job to re-evaluate Lan's permissions when running and when downloading. If work must continue after the creator loses permissions, the system needs an independent business-appropriate authorization basis, with an accountable owner and audit trail.

Messages in queues should contain task ID, requester, verified scope, and processing data per design. Do not use queues as arbitrary storage for user tokens or long-lived secrets. Message integrity and send/read permissions on the queue must also be protected.

## 10. IAM in monoliths and microservices

Protection goals are the same, yet responsibility distribution differs.

| Architecture | Common responsibility placement | Risks to identify |
| --- | --- | --- |
| Monolith | Auth filter or middleware; business service layer checks permissions; data layer scopes queries | Checking only at controllers, while background jobs or other call sites enter business logic directly |
| Modular monolith | Shared principal context, each module protects its own resources | One module assuming another already checked, or using wrong data scope |
| Microservices | Gateway checks at entry; each service protects resources; inter-workload auth exists | Losing user context, trusting arbitrary headers, forwarding tokens to wrong audience, overly broad inter-service permissions |

In a monolith, business rules should sit where all valid call paths pass through. If invoice approval permission is checked on one endpoint yet omitted in the shared handler function, a new endpoint or background job can accidentally bypass that constraint.

In microservices, not every service must reinvent its own permission system. Shared verification libraries, security context contracts, and platform rules can be reused. However, sharing must ensure policies stay updated and each service understands its responsibility for its own resources.

Splitting an application into many services does not automatically make IAM safer. It increases the number of boundaries requiring control and demands clearer context propagation, verification, and identity logging.

## 11. Centralized or application-local permission evaluation?

One design choice is where permission decisions execute. Distinguish **centralized policy management** from **making a network call to one central place for every request**. Policies can be managed centrally yet distributed for local evaluation.

| Organization model | Advantages | Challenges to solve |
| --- | --- | --- |
| Evaluation inside the application | Close to business data, low network dependency at runtime | Avoiding inconsistent scattered rules; managing changes across many apps |
| Calling a centralized decision service | Shared policies and unified decision explanations | Latency, availability, load, attribute data, and failure behavior |
| Distributing policies for local evaluation | Retains central management while reducing runtime network calls | Policy versioning, update latency, revocation, and cross-party compatibility |

There is no single placement suited to every system. A small app can check permissions within business code. Multiple apps sharing complex policies may need a shared mechanism. Decisions should consider permission complexity, consistency needs, latency, and operational capability.

Regardless of choice, the decision maker needs reliable inputs, and the enforcer must handle outcomes, errors, and attached conditions. For example, a decision allowing only specific fields has no effect if the API always returns the entire record.

## 12. Account lifecycle, permission changes, and consistency

IAM must connect **Joiner, Mover, Leaver** flows with components processing access.

- **Joiner:** create account, link identifier, enroll authentication, and grant initial permissions per duty.
- **Mover:** revoke old permissions no longer needed, update company or department, and grant new appropriately scoped permissions.
- **Leaver or end of need:** block access, revoke relevant permissions and credentials, and handle sessions and target application accounts.

Stable internal identifiers help link application accounts with externally issued identities. When using OIDC, subject identification must consider issuer scope alongside subject ID rather than treating every `sub` or email value as system-wide unique. Account linking is a sensitive operation requiring proper verification rules.

### 12.1. Why can old permissions remain effective?

Permission data can exist in multiple places: policy stores, application replicas, login sessions, token claims, or decision caches. These copies do not necessarily update simultaneously.

| Where permissions are stored or represented | Reason changes may reflect slowly | What architecture must clarify |
| --- | --- | --- |
| Claims in issued tokens | Old token contents do not mutate after issuance | Lifetimes, supplemental checks, and post-revocation validity limits |
| Application sessions | Roles copied into session at login | When to reload permissions, invalidate sessions, or re-check status |
| Permission caches | Evaluation results are reused | Cache keys, TTLs, resource scopes, and invalidation mechanisms |
| Target system accounts | Account sync or provisioning incomplete | Track outcomes, retry, and handle discrepancies |

If a cache is keyed solely by user while ignoring company, resource, or action, the system may reuse a decision valid in one context for another context. Cache designs must retain all decision-affecting factors and relevant policy version scope.

### 12.2. Revocation is a verifiable architectural requirement

Rather than merely requiring "lock account", define which access paths must stop working after a change and within what timeframe per system needs. Consider application sessions, ability to obtain new tokens, already issued access tokens, other credentials, and queued jobs.

Changing a password or ending an IdP session does not implicitly invalidate all application sessions and tokens immediately. Conversely, shortening token lifetimes does not replace revoking refresh tokens, disabling target accounts, or handling separate API keys.

Emergency revocation of a privileged account may need different mechanisms than expiring low-sensitivity read permissions. These differences must be intentional decisions, with accountable owners and ways to verify effectiveness.

## 13. When IAM components are unavailable

IAM sits on critical request paths, so architectural choices directly impact application availability.

### 13.1. Distinguishing failure types and blast radius

Temporary IdP unavailability may break new logins or token refreshes. Whether requests with existing valid sessions or tokens continue depends on design: does the receiver have enough data to verify locally, which status requires online lookup, and what is the policy in that scenario.

If the permission decision service stops responding, the API must not assume the user has permission. For protected resources, operations must not run without a policy basis permitting them. The system may return a temporary error; a dependency outage does not mean representing it as a business decision that the user definitively lacks permissions.

### 13.2. Continuing within defined policy bounds

A design may allow evaluating using local policies or still-valid cached data. In that case, specify maximum staleness, permitted operation types, mandatory stops, and how operational state is recorded.

There must not be a fallback branch like "if IAM call fails, skip check". Valid continuation must still produce permission decisions grounded in accepted data and rules, within pre-defined limits.

Beyond decision services, account for fetching verification keys, key rotation, clock skew, and service call timeouts. Stale keys or policies should not be accepted indefinitely merely to avoid operational errors.

## 14. Privileges, auditing, and investigability

### 14.1. Admin portals are also sensitive resources

Anyone with permission to assign roles can alter access capabilities across many accounts. Therefore, IAM administrative permissions require least privilege, separation of duties, and management as privileges—not just ordinary configuration screens.

Depending on impact, use separate admin accounts, MFA, approvals, permission expirations, re-authentication, and Privileged Access Management (PAM) mechanisms. Someone unable to approve invoices directly who can grant themselves the approver role can still bypass control objectives if grant flows lack constraints.

Temporary and emergency permissions need scope, expiration, owners, and usage trails. Revocation must also encompass actual access artifacts rather than merely deleting a role name in the UI.

### 14.2. Correlating events across multiple components

An investigation must connect events: IdP login, application session creation, API requests, permission decisions, data changes, and related background jobs.

A useful access event may contain:

```text
time: event timestamp
request_id: correlation ID managed by trusted infrastructure
actor: verified principal
calling_workload: calling service, if any
action: invoice.read
resource: resource identifier needed for tracing
company_scope: verified company scope
decision: ALLOW or DENY
policy_version: policy version, if applicable
reason_code: reason code suitable for operations and auditing
```

This is a conceptual structure example, not a mandatory field list for every system. Data collection must align with retention policies and investigation needs while avoiding unnecessary sensitive data logging.

Do not write passwords, private keys, session cookies, or full bearer tokens to logs. Logs must have access controls and integrity protection. If a privileged user can both alter permissions and edit or delete all related trails undetected, accountability weakens.

Operational monitoring should also distinguish login failures, token verification failures, permission denials, attribute load failures, and policy dependency errors. Grouping everything as "IAM error" makes troubleshooting hard to pinpoint to the right component.

## 15. Reading a design and finding responsibility gaps

Consider an initial proposal for the invoicing platform:

> The gateway verifies tokens. The invoice service trusts all requests from the internal network. Anyone with the accountant role can query invoices by ID. The reporting service shares an admin key. When an employee leaves, the IdP account is locked.

This design leaves several critical questions unanswered:

| Gap | How to clarify responsibilities in the architecture |
| --- | --- |
| Service cannot prove origin of identity context | Define how callers are authenticated, tokens or context verified, and bypass paths prevented |
| Accountant role lacks data scoping | Service checks action permissions alongside memberships, owning company, and resource policies |
| Workload holds admin rights beyond duty | Separate reporting service identity, scope to read permissions, and manage credentials independently |
| Jobs lack policy when creator permissions change | Define checks at creation, execution, and result retrieval; model delegation if needed |
| Locking IdP does not prove access ended | Design revocation for sessions, tokens, target accounts, and related access artifacts |
| Unclear where permission decisions are logged | Define events at IdP, app, services, and permission admin; correlate via traceable context |

From here, target responsibilities can be clearly defined: the IdP authenticates and manages login context; the app manages sessions; the API gateway checks call conditions; the invoice service enforces resource permissions; workloads hold distinct identities; and permission lifecycles propagate to enforcement points and are verified via events.

## 16. Questions to answer during design

When reviewing IAM in an application, seek concrete answers to these groups:

1. **Identity:** which humans and workloads exist; who is authoritative; how are identifiers scoped; how are accounts created and linked?
2. **Authentication and sessions:** which component performs MFA, receives OIDC results, holds tokens, creates sessions, recovers accounts, and terminates access?
3. **Authorization:** who manages policies; who provides attributes; who decides; who enforces; where are company, object, and field permissions protected?
4. **Context propagation:** when crossing gateways, services, or queues, how are subject, caller, and delegation scope proven without trusting self-declared data?
5. **Lifecycle:** when do permission changes reflect in sessions, tokens, caches, and target systems; how are privileged or temporary permissions terminated?
6. **Failure and investigation:** when lacking sufficient data to allow access, how are requests handled; can decision origins and actual impacts be traced?

Each answer should map to a component, a data source, and an observable behavior. That allocation of responsibilities connects authentication, MFA, sessions, RBAC, ABAC, SSO, OAuth/OIDC, workload identity, and auditing into one coherent IAM architecture.
