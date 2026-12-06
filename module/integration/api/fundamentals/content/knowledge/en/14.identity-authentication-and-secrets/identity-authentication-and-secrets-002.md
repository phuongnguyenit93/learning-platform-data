# User, Application, and Service Identities in a Single Call

An API call might begin when an employee clicks "Confirm Order" in a web app, pass through an API gateway, be handled by a sales service, and then call an inventory service. Looking at the whole chain, the question **"Who is calling the API?"** no longer has a single answer:

- Who is the **user** and which organization are they acting within?
- Which **application/client** is representing the user to call the API?
- Which **service/workload** is actually opening the connection and sending the request to the backend?
- Which **principal is authorized** to perform the business operation on that specific order?
- If service A calls service B, is B doing the work **on behalf of the user**, or under **service A's own permissions**?

These identities can coexist, yet they **cannot be equated**. An identified application does not prove a user is logged in; a microservice with a valid mTLS certificate does not automatically have permission to view every order; and a token carrying user information does not mean every downstream service is allowed to use that token.

The lesson **"User, Application, and Service Identities in a Single Call"** belongs to the **Identity, Authentication, and Secrets** chapter of the `INTEGRATION_API_FUNDAMENTALS` module. Its goal is to establish the foundation for designing APIs as **communication contracts between systems**, covering request–response semantics, HTTP, security, reliability, and compatibility. This lesson focuses on distinguishing identity types, propagating trustworthy context, and making authorization decisions; it is not an implementation guide for a specific identity provider.

After this lesson, you should be able to:

1. Distinguish **users**, **OAuth/client applications**, **service accounts/workloads**, and **business resources**.
2. Explain why **authentication**, **delegation**, **authorization**, and **actor tracing** are separate responsibilities.
3. Choose appropriately between **user-delegated access** and **application/service-only access**.
4. Understand which identities travel via HTTP tokens, mTLS connections, and trusted internal context.
5. Spot flaws such as trusting client-supplied `X-User-Id`, forwarding tokens with the wrong audience, or checking only scopes while ignoring object-level permissions.
6. Design unambiguous API contracts and audit logs when one service calls another or processes work asynchronously.

## 1. One request can carry multiple identities at once

Suppose employee `usr_17` uses the Sales Portal application to confirm order `ord_517` for organization `org_a`. The app calls the Orders API via a gateway; the Orders API calls the Inventory API to check stock.

~~~mermaid
flowchart LR
    U["User<br/>usr_17"] -->|"logs in & acts"| C["Sales Portal<br/>OAuth client: sales-portal"]
    C -->|"Bearer token for Orders API"| G["API Gateway"]
    G -->|"forwards authenticated request"| O["Orders Service<br/>workload: orders-api"]
    O -->|"calls with valid context"| I["Inventory Service<br/>workload: inventory-api"]
    O --> D[("Orders DB")]
    I --> W[("Inventory DB")]
~~~

In the diagram:

| Concept | Illustrative value | Role |
| --- | --- | --- |
| **End user** | `usr_17` | User performing the action in the UI |
| **Client application** | `sales-portal` | Application registered to use token/authorization mechanisms |
| **Calling workload** | `orders-api` | Service making the call to the Inventory API |
| **Target service** | `inventory-api` | Downstream service receiving the request |
| **Tenant/organization** | `org_a` | Data and business policy boundary |
| **Business resource** | `ord_517` | Object targeted by the operation |
| **Operation** | Confirm order, reserve stock | Behavior requiring permission checks |

User, application, and service are **distinct roles in the same flow**, not interchangeable ID strings. A request may lack a user identity, such as a nightly scheduled job; or lack an OAuth client ID if the system uses a different authentication protocol. Still, you must always determine **which principal is trusted and what permissions are granted under the specific mechanism**.

### The "who?" question has at least three layers

1. **Who is making the business request?** For example, employee `usr_17` wants to confirm an order.
2. **Who is identified at the current HTTP boundary?** For example, the gateway authenticates the access token; the Inventory API authenticates the `orders-api` service.
3. **Who is accountable / recorded in the audit log?** For example, the initiator is `usr_17`, the application is `sales-portal`, and the executing workload is `orders-api`.

Do not rely on a single `userId` field repeated across every hop. It cannot accurately represent scheduled machine jobs, third-party applications, or services acting on behalf of a user.

## 2. Distinguishing authentication, delegation, and authorization

Security terms are easily conflated:

| Concept | Question | Example |
| --- | --- | --- |
| **Authentication** | By what mechanism did the entity prove its identity? | Verifying signature/token, login session, mTLS |
| **Authorization** | Is the authenticated subject allowed to perform this action on this resource? | Is `usr_17` permitted to confirm `ord_517`? |
| **Delegation** | Is the application/service permitted to use limited permissions of a user/other subject on their behalf? | Sales Portal calls Orders API on behalf of `usr_17` |
| **Controlled impersonation** | Can the system operate as though it were another subject under a transparent policy? | Technical support accessing an account under an approved workflow |
| **Auditing** | Who initiated, who executed, who was affected, and why? | Recording actor, subject, client, service, resource, and permission decision |

In practice, "authentication" and "authorization" may involve multiple cooperating components. However, **an authenticated identity is never enough to permit every operation**.

For instance, a token with scope `orders:write` does not prove a user may modify every order in every tenant. The Orders API must check at least:

- Is the token valid for the **Orders API**?
- Are the subject and application authorized for this operation?
- Does `ord_517` belong to `org_a` and is it in a confirmable state?
- Does the user have the appropriate role/permissions within `org_a`?
- Are there restrictions by department, owner, monetary amount, or approval workflow?

That is authorization on a **specific object**, commonly called object-level authorization. Omitting it easily leads to **BOLA/IDOR**, where a caller guesses another party's resource ID and gains access despite holding a valid token.

## 3. User identity: who actually initiates the business action?

Users typically have a stable internal ID, such as `usr_17`, issued by an authoritative identity system or application.

Example business profile:

~~~json
{
  "userId": "usr_17",
  "displayName": "Nguyễn An",
  "organizationId": "org_a",
  "roles": ["sales-operator"]
}
~~~

**`displayName` and email should not be used as long-term identity keys**: they can change or collide. Integration APIs should reference scoped IDs and know **which issuer is authoritative** for those IDs.

### Distinguish the logged-in user from the affected party

Employee `usr_17` might place an order **for customer** `cus_104`. Those are two different subjects:

~~~json
{
  "requestedByUserId": "usr_17",
  "customerId": "cus_104",
  "orderId": "ord_517"
}
~~~

Never treat `customerId` as the authenticated caller. `customerId` is a business reference, while `requestedByUserId` (if accepted in the schema) must be populated or verified from a **trusted context**, not blindly trusted from a client-supplied string.

### A user is not always present

A periodic inventory sync job may have no end user. If an API requires every call to carry a `userId`, teams tend to invent a "fake user" like `system-user` with overly broad permissions and ambiguous audit trails.

For machine-to-machine cases, support a **genuine workload/service identity** and clearly record which job/service initiated the action. If a historical user requested an asynchronous job, preserve that provenance as **protected audit data** rather than assuming the user's token remains valid indefinitely.

## 4. Application/client identity: which software is using the API?

In OAuth 2.0, a **client** is an application requesting or using access to protected resources. It can be:

- A browser-based SPA/web frontend used by a person.
- A native/mobile app.
- A Backend for Frontend (BFF).
- A server-to-server service registered as an OAuth client.
- A partner application accessing under a specific contract.

A **client ID** is typically the application's identifier in the authorization system, such as `sales-portal`. **A client ID is not inherently secret** and is not enough to authenticate a confidential client. You must distinguish an identified client from **client authentication** (when the grant mechanism requires authenticating the client).

### Public clients and confidential clients

| Type | Examples | Key point |
| --- | --- | --- |
| Public client | SPAs, mobile apps in user-controlled environments | Cannot reliably hold a shared client secret |
| Confidential client | Backends with secure secret/key storage | Can authenticate the client using supported methods |
| Workload as OAuth client | Batch processors or backend services | Can obtain tokens under application permissions, without an end user |

Never embed a long-lived `client_secret` in JavaScript shipped to browsers or in mobile binaries and treat it as a secret. Anyone possessing the app can extract it. For public applications, grants such as **Authorization Code with PKCE** are generally far more suitable than sharing a static secret.

**PKCE strengthens the authorization code flow, but does not turn a public client into a confidential client.** It does not replace user authentication, redirect URI validation, or other security controls.

### Application identity does not prove user identity

A request with `client_id = sales-portal` only states that a specific OAuth client is involved in the grant mechanism. It **does not prove** which employee clicked a button or what permissions exist on a particular order.

Similarly, if the client is `partner-billing`, you cannot assume it has access to all customers simply because the app is registered. The permission model must specify scope, audience, tenant, resource, and whether user delegation applies.

## 5. Service/workload identity: which process is communicating?

A service running in Kubernetes, a VM, serverless, or another environment may need its own **workload identity** to connect to other services.

Example:

~~~text
Workload: orders-api
Environment: production
Namespace/project: sales
Target: inventory-api
Purpose: check/reserve stock for orders
~~~

Workload identity can be proven via:

- Client certificates used for **mutual TLS (mTLS)**.
- Short-lived tokens issued by a workload identity system.
- Workload federation with an identity provider or cloud infrastructure.
- Specialized, designed and controlled service-authentication mechanisms.

These options are not identical. **A service name** in a URL like `orders.internal` or a source IP address **does not prove service identity**. A connection from within the internal network is not sufficient evidence for arbitrary access.

### "Service account" can have multiple meanings

Across different systems, the term "service account" may refer to:

1. A technical account that logs in like a user.
2. An infrastructure workload principal.
3. An OAuth client used for machine-to-machine grants.
4. An application-created account used to own automated resources.

To avoid confusion, contracts and diagrams should specify the **issuer**, **credential type**, **principal scope**, and **allowed targets**. Never use one omnipotent service account shared across all environments and applications.

### Workload authentication does not replace business authorization

The Inventory API can verify an mTLS connection and know the caller is `orders-api`. However, the question "is it allowed to reserve stock of this SKU for `ord_517`?" still requires its own policy. A workload might be permitted to call `reserve-stock` within an organization's scope, yet prohibited from arbitrarily adjusting sale prices or shipping goods for another organization.

## 6. User, application, workload, and resource identities do not live in the same place

A request traversing multiple hops can carry different identities in different places:

| Location | Data it may contain | What not to infer |
| --- | --- | --- |
| Client → API access token | Subject, client info, audience, scope, expiry per token profile | That every downstream service can reuse this token |
| Service-to-service mTLS connection | Peer identity verified via certificate/infrastructure | That a user initiated the upstream action |
| Internal HTTP headers | Correlation ID, context verified by a trusted proxy | That public clients cannot spoof them without protection |
| Business request body | `customerId`, `orderId`, `requestedAmount` | That the caller owns those objects |
| Database resource | Owner, tenant, state, business relationships | That a token with a broad scope bypasses ID checks |
| Audit record | Initiator, actor, service, client, decision, trace ID | That all IDs belong to a single "user" |

Consider this JSON request:

~~~http
POST /v1/orders/ord_517/confirmations HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json

{
  "customerId": "cus_104",
  "requestedBy": "usr_admin"
}
~~~

The server **must not trust client-supplied `requestedBy`** to grant `usr_admin`'s permissions. If this field is allowed for workflow reasons, it must be verified against a granted "act on behalf of" permission; otherwise, the server should populate it from the authenticated principal and ignore or disallow client input.

## 7. Two main models: user-delegated access and application-only access

In many integration APIs, two calling patterns can be distinguished:

### User-delegated access

A logged-in employee consents/is authorized for the application to perform operations within their permissions.

~~~text
User usr_17
   ↓ logs in, grants permission per policy
Client sales-portal
   ↓ access token for Orders API
Orders API
   ↓ checks scope + user + tenant + order
Acts on ord_517
~~~

The final authorization decision may simultaneously require:

~~~text
Allowed =
  valid token
  AND token intended for Orders API
  AND application permitted to be used
  AND user has appropriate permissions
  AND order belongs to permitted tenant scope
  AND order state allows the operation
~~~

This is a **conceptual expression**, not a standard policy language. In a real system, conditions may live in a gateway, a policy engine, and the Orders Service. The key point is that **application permissions must not amplify user permissions**.

### Application-only / machine-to-machine access

A reconciliation batch job performs work under **application or service** permissions, not on behalf of a logged-in user.

~~~text
Billing Reconciliation Job
   ↓ authenticates via workload identity
Authorization Server
   ↓ issues access token with application permissions
Billing API
   ↓ checks token, app role/scope, tenant, resource
Performs reconciliation
~~~

Do not create a `system` user and set `sub=system` as if it were always a real person, unless the identity contract explicitly defines such a principal. In an application-only model, audits should record the executing workload/client, schedule, and operational approval/rules as needed.

### Quick selection table

| Scenario | Typically appropriate model | Principals to evaluate |
| --- | --- | --- |
| Employee views their own orders | User-delegated | User, client, tenant, order |
| Mobile app acting on behalf of a shopper | User-delegated | Customer, application, resource |
| Nightly job syncing product prices | Application/workload-only | Job/service, system scope |
| Partner submitting reports under a B2B contract | App-only or contract-based delegation | Partner, tenant, data permissions |
| Microservice reading auxiliary data | Workload identity, plus user context if needed | Service caller, purpose permissions |
| Customer support accessing on behalf of a user | Controlled delegation/impersonation | Support agent, target subject, reason, permissions |

The right model depends on business requirements and trust levels. Not every system must use OAuth, but every system must have **identity proof and authorization mechanisms commensurate with its security requirements**.

## 8. OAuth 2.0: understand the roles before looking at the token

To read an OAuth diagram at a foundational level:

| OAuth role | Meaning | Example |
| --- | --- | --- |
| Resource owner | Entity capable of granting access to protected resources per model | User `usr_17` |
| Client | Application requesting access | `sales-portal` |
| Authorization server | System issuing tokens per policy | Identity/Authorization Service |
| Resource server | API protecting data/operations | Orders API |
| Access token | Credential representing granted access within scope | Token in `Authorization` |

These are **logical roles**, not necessarily five separate products. An application can be both an OAuth client when calling one API and a resource server when serving another.

### Example using a bearer token

~~~http
GET /v1/orders/ord_517 HTTP/1.1
Host: api.example.com
Authorization: Bearer <redacted-access-token>
Accept: application/json
~~~

`Authorization: Bearer` indicates the credential is presented under the bearer scheme. **Anyone possessing a valid token can use it according to its permissions and conditions**, unless sender-constraining mechanisms such as mTLS/DPoP apply per profile. Bearer tokens must therefore be protected in storage, transit, and logs.

Do not put access tokens in URLs:

~~~text
GET /v1/orders/ord_517?access_token=secret-value
~~~

Query parameters easily end up in access logs, browser history, telemetry, and intermediary systems. Use the authentication header or an appropriate formal mechanism.

### Access tokens are not always JWTs

Tokens can be JWTs or **opaque tokens**. With JWTs, the resource server usually verifies the signature and relevant claims; with opaque tokens, introspection or an issuer-backed validation mechanism may be needed. Clients must never treat decoding a token payload themselves as proof that a token is valid.

**Claim structure depends on the token profile and issuer.** Never assume every access token contains `email`, `roles`, or `client_id` in the exact same way.

## 9. Access tokens and ID tokens are not interchangeable

A dangerous integration mistake is sending an **ID token** to an API because the client sees `sub` and the user's name inside it.

- An **ID token** in OpenID Connect informs the client about the user authentication event, typically with the client as its audience.
- An **access token** is used to access a resource server, with audience/scope tailored to the target API.

Example of mistaken intent:

~~~http
GET /v1/orders HTTP/1.1
Authorization: Bearer <id-token-meant-for-client>
~~~

The Orders API **must not accept an ID token as an access token** merely because its signature is valid or `sub` exists. It must require and validate the token type and claims matching the **Orders API's authentication contract**.

### Identifying the user differs from deciding permissions

An ID token tells the client that user `usr_17` logged in. It does not state that `usr_17` is permitted to view `ord_517` in `org_a`. Resource access decisions still belong to the API or an authorization layer trusted by the API.

## 10. Interpreting claims in context, not mechanically

A JWT access token might carry claims such as the following (**illustrative payload, not a real token for use**):

~~~json
{
  "iss": "https://identity.example.com",
  "sub": "usr_17",
  "aud": "orders-api",
  "exp": 1796000000,
  "iat": 1795996400,
  "scope": "orders:read orders:confirm",
  "client_id": "sales-portal",
  "tenant_id": "org_a"
}
~~~

These claims illustrate what kinds of information may be present, **not a mandatory list or universal schema for all access tokens**.

| Claim/field | Common meaning | Further checks needed |
| --- | --- | --- |
| `iss` | Token issuer | Is it in the set of trusted issuers? |
| `sub` | Subject per token/profile semantics | Is it a user or a service? Which issuer scopes its uniqueness? |
| `aud` | Intended valid recipient | Does it include the current API? |
| `exp` | Expiration time | Is the token still valid considering appropriate clock skew? |
| `nbf` | Not valid before this timestamp, if present | Not being used too early? |
| `iat` | Issued-at timestamp | Does it comply with token/time policies? |
| `scope` / `scp` | Granted permissions/scopes per profile | Sufficient scope for the operation? |
| `client_id` / `azp` | Information about the client involved, depending on profile | Matches expected application and acceptance policy? |
| `tenant_id` | Tenant scope by custom convention | Verified and matches the resource? |

**Do not assume `sub` is always an end user.** In machine-to-machine tokens, the subject may represent a service principal or client per profile. To distinguish subjects, you must know the **issuer, grant/credential context, and claim rules**.

### Minimum validation steps at the resource server

A resource server receiving a JWT access token typically needs to:

1. Verify the token matches the format and profile supported by the API.
2. Verify the signature using an appropriate key from a **trusted issuer**, with an algorithm in a configured allowlist.
3. Verify `iss`, `aud`, `exp`, and applicable time constraints like `nbf`.
4. Verify token type/use case per profile so ID tokens are not accepted as access tokens.
5. Check scopes/roles/permissions granted for the current operation.
6. Evaluate tenant, resource, owner, state, and business policies.
7. When required, evaluate revocation, session policy, sender-constraining, or introspection per architecture.

Never roll an ad-hoc JWT verifier or accept algorithms declared by the token itself without configuration constraints. **Decoding a JWT ≠ validating a JWT ≠ authorizing resource access.**

## 11. Scope, role, permission, and tenant are different authorization layers

Suppose a token grants:

~~~text
scope = "orders:confirm"
tenant = "org_a"
subject = "usr_17"
~~~

Request:

~~~http
POST /v1/orders/ord_517/confirmations HTTP/1.1
Authorization: Bearer <redacted-access-token>
Content-Type: application/json

{"reason":"ready_to_ship"}
~~~

A sound permission decision might require:

~~~text
operation == confirm-order
AND scope permits confirm
AND user usr_17 has a valid role in org_a
AND order ord_517 belongs to org_a
AND order state permits confirmation
AND approval limits are satisfied
~~~

**Scope** expresses the range of permissions granted to the token under a specific mechanism. **Role** is a way of organizing permissions, potentially tied to a tenant/group. **Permission** is an allowed action on a resource. **Tenant** isolates the data space. They are not synonymous and do not imply one another.

### Two examples with the same scope but different outcomes

| Caller | Resource | Scope | Other conditions | Outcome |
| --- | --- | --- | --- | --- |
| `usr_17`, `org_a` | `ord_517` in `org_a` | `orders:confirm` | Authorized in assigned department | May be permitted |
| `usr_17`, `org_a` | `ord_901` in `org_b` | `orders:confirm` | Not in granted tenant | Must be denied |
| `usr_17`, `org_a` | `ord_518` in `org_a` | `orders:confirm` | Order already delivered, cannot confirm | Must be denied per business rules |

"Having a scope" is just one condition, not a pass for every ID. This is central to designing resource APIs and avoiding BOLA bugs.

### Tenant in the URL does not prove permission either

~~~http
GET /v1/organizations/org_b/orders/ord_901 HTTP/1.1
Authorization: Bearer <token-for-org_a>
~~~

The server must enforce tenant/object constraints. Never trust `organizationId` in the path or body just because it matches a string sent by the client. Depending on resource-hiding policy, the API can return `403 Forbidden` or `404 Not Found`, but the error body must not disclose data belonging to `org_b`.

## 12. Identity at the API gateway and identity at the backend are not automatically the same

An API gateway can authenticate an access token and forward the request to the Orders Service. This raises two questions:

1. Can the backend **trust the authentication result from the gateway**?
2. Does the backend have **enough context to perform object-level authorization**?

Diagram:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant O as Orders Service
    C->>G: GET /orders/ord_517 + token
    G->>G: Validate token, issuer/audience/scope
    G->>O: Request + protected identity context
    O->>O: Check permissions for ord_517 and tenant
    O-->>G: 200 or 403/404
    G-->>C: Response per contract
~~~

A gateway may pass the original token for the backend to **verify itself**, or establish a **trusted internal context** according to a defined architecture. There is no single approach suited to every system. What matters is that **the trust boundary is defined and tested**.

### Never trust `X-User-Id` provided by a public client

A spoofed request:

~~~http
GET /v1/orders/ord_901 HTTP/1.1
Host: api.example.com
X-User-Id: usr_admin
X-Tenant-Id: org_b
Authorization: Bearer <token-usr_17>
~~~

If the gateway forwards these headers and the backend relies on them instead of the verified token, an attacker can **impersonate users or access across tenants**.

Protective rules can include:

- The gateway at the **trust boundary** strips or overwrites internal-only headers before forwarding.
- The backend trusts context produced only by an authenticated proxy over a controlled trusted connection/network.
- For stronger requirements, use signed internal tokens with appropriate audiences or cryptographically protected context.
- The backend still enforces resource-level and tenant-level authorization.
- Never leave direct paths to the backend open that bypass the authentication layer the design depends on.

**A header named as though it were "authenticated" does not become trustworthy merely by being called `X-Authenticated-User`.** The issuing source and trust boundary are what determine trust.

## 13. Calling downstream services: propagate user permissions or use service identity?

After receiving a request, the Orders Service may call the Inventory Service. Two distinct semantics must be separated.

### A. Service calls under its own permissions

Inventory needs to know whether the **Orders service** is allowed to reserve stock, and receives `orderId`/`tenantId` as protected business context.

~~~text
Caller identity: orders-api (workload)
Allowed operation: inventory:reserve
Business context: order ord_517, tenant org_a
User context: may be logged for audit, not necessarily used for primary decision
~~~

For instance, Orders Service requests a token targeting the Inventory API and calls:

~~~http
POST /v1/inventory-reservations HTTP/1.1
Host: inventory.internal.example
Authorization: Bearer <inventory-scoped-service-token>
Content-Type: application/json
X-Request-Id: req_b417

{
  "orderId": "ord_517",
  "tenantId": "org_a",
  "items": [
    {"sku":"SKU-RED-01","quantity":2}
  ]
}
~~~

Inventory must validate the token intended for it and enforce service-to-service policies. `tenantId` and `orderId` in the body must have their relationships/permissions verified per contract; being an internal caller does not mean every ID can be trusted blindly.

### B. Service calls on behalf of the user

Some downstream APIs must continue enforcing **user permissions**. In that case, Inventory needs valid delegation proof rather than merely receiving `X-User-Id: usr_17` from Orders.

One mechanism is **OAuth 2.0 Token Exchange**: Orders presents a received credential and obtains a new token with **audience, scope, and lifetime tailored to Inventory**, reflecting the subject/actor per profile and policy.

~~~text
Access token for Orders API
           ↓ processed by Orders per policy
Token exchange / on-behalf-of
           ↓
Access token for Inventory API
           ↓
Inventory validates token and fine-grained permissions
~~~

Token exchange is an **optional architectural capability**; not every system supports it, and no single claim applies across all issuers. Services must follow the agreed issuer/profile.

### Do not forward every bearer token "for convenience"

The initial token might contain:

~~~json
{
  "aud": "orders-api",
  "scope": "orders:confirm"
}
~~~

If the Orders Service passes that exact token to the Inventory API, Inventory **must not accept** a token intended solely for `orders-api`. Doing so is an **audience confusion** bug. Never rewrite `aud` in the payload by manually editing a JWT; an altered JWT will no longer have a valid signature, and token issuance must be performed by an authoritative component.

### Pass only the minimum necessary permissions

If Inventory only needs to allow reserving stock, the token for Inventory should be scoped narrowly, such as `inventory:reserve` per policy. Do not forward full sales, user administration, or payment permissions to a service that does not need them.

That is **least privilege**: each service and each call receives only the permissions required for its defined task.

## 14. Delegation, impersonation, and actor chains

Not all cases of "acting on behalf of" share the same meaning:

| Model | Meaning | Audit data to preserve |
| --- | --- | --- |
| **Delegation** | A subject/application is granted a subset of permissions to act on behalf per policy | User, client, service, delegated scope |
| **Controlled impersonation** | A person/agent is allowed to operate in the identity context of another user | Real actor, impersonated subject, reason/approval |
| **Service-only** | Service uses its own permissions, without relying on an active user | Service identity, job, policy, tenant |
| **System workflow** | Long-running task triggered by an earlier request | Initial initiator and current actor, distinguished in time |

Customer support example:

~~~json
{
  "action": "order.read",
  "resourceId": "ord_517",
  "effectiveSubject": "cus_104",
  "performedBy": "support_usr_93",
  "clientId": "support-console",
  "reasonCode": "CUSTOMER_SUPPORT_SESSION"
}
~~~

This is an **illustrative audit structure**, not a standard token format. The `performedBy` field must come from an authenticated context backed by policy evidence, never allowing the UI to arbitrarily fill in another account.

### Why is an actor chain needed?

If only `effectiveSubject = cus_104` is stored, an action performed by a support agent looks as if the customer performed it. That undermines auditing, dispute resolution, and anomaly detection.

If only `performedBy = support_usr_93` is stored, you may lose context on **which customer was assisted**. The audit contract should simultaneously answer: **who executed, for whom, through which application, on which resource, and with what permission decision**.

### Do not assume the `act` claim exists in every token

Some token-exchange/delegation profiles can carry actor information, but **there is no guarantee that all OAuth access tokens carry the same claim or interpret actor chains identically**. Specify the profile/issuer and contract version when relying on such data.

## 15. mTLS: service connection authentication differs from user permissions

**TLS** protects the transport channel. When **mutual TLS (mTLS)** is configured, both the server and client ends of the connection can authenticate each other using certificates per trust configuration. In a microservice network, mTLS lets Inventory verify that the connecting peer is a workload authenticated under policy.

~~~mermaid
flowchart LR
    O["orders-api workload"] -->|"mTLS: peer authentication"| I["inventory-api workload"]
    O -->|"Bearer token or valid context<br/>if contract requires"| I
    I --> P["Policy check: operation + tenant + resource"]
~~~

Three layers must be distinguished:

1. **Transport identity:** which peer established the mTLS connection?
2. **API principal/context:** what token or permission info accompanies the request?
3. **Business authorization:** is the action on `ord_517` and this warehouse permitted?

mTLS does not automatically transfer `usr_17`'s permissions to `orders-api`, and a token does not automatically prove the network peer is the Orders Service. One system may require **both**; another may use only one mechanism by design.

### Identity from sidecar/service mesh

If a service mesh terminates TLS and delivers plain internal HTTP requests into the container, the application may not directly see the peer certificate. This makes the **trust boundary** between sidecar and application even more critical. The path to the application must be protected so requests cannot bypass the sidecar or spoof the context the application trusts.

### Never treat IP addresses as identity

Service IPs can change during autoscaling, NAT, proxying, or failover. Allowing access solely based on "an IP inside the internal network" rarely satisfies accurate workload identification requirements. Network controls are useful as a defense-in-depth layer, but they do not replace verifying service principals and permissions when risk demands it.

## 16. Choosing credentials for each identity type

A credential is **evidence** used in an authentication mechanism; it is not synonymous with the subject itself.

| Credential/mechanism | Use case | What to protect |
| --- | --- | --- |
| Session cookie | Users interacting with a web app | Cookie flags, CSRF, session lifecycle and revocation |
| OAuth access token | Clients accessing a resource server | Audience, scope, expiry, storage and logs |
| OAuth refresh token | Obtaining new access tokens per grant/profile | Secure storage, rotation/revocation per policy |
| Client secret | Confidential client authenticating to an authorization server when supported | Never place in frontend/public repositories |
| Private key/certificate | Proving client/workload identity or signing per mechanism | Key protection, rollover, expiration |
| Workload identity token | Services requesting permissions from an issuing system | Short-lived tokens, exact audience, avoid copying |
| API key | Identifying/authenticating an application under certain contracts | Restricted permissions, rotation, never used as user identity |

An API key may suffice for certain low-risk public APIs or systems with matching policies, but **an API key does not distinguish logged-in users**. If per-user authorization is needed, the application must provide authentication and delegation context through another mechanism.

### Identity and credentials have different lifecycles

`orders-api` can be a **stable workload identity**, whereas the access tokens it uses are short-lived and reissued frequently. Never use a token string as a long-lived service ID or business ID.

Conversely, revoking or expiring a token **does not erase** the audit record of an operation that already occurred. Audits must store the minimal verified IDs/claims at decision time, according to data retention and access policies.

## 17. Secrets: protect them even when the lesson focus is "identity"

A system can have clearly designed principals yet still suffer account takeover if credentials leak.

### Places where secrets do not belong

- Query parameters, URLs, or fragments in insecure designs.
- Verbatim request/response logs.
- Source code or configuration files committed to a repository.
- Public frontend JavaScript containing `client_secret`.
- Error `detail` messages or stack traces returned to partners.
- Events/queues containing long-lived bearer tokens.
- Metric tags or tracing attributes containing raw tokens.

Example **not to send**:

~~~http
GET /v1/orders/ord_517?token=eyJ... HTTP/1.1
~~~

Example using a header:

~~~http
GET /v1/orders/ord_517 HTTP/1.1
Authorization: Bearer <redacted-access-token>
~~~

The `Authorization` header is also a secret when it carries a token; never log its raw value, and always transmit it over protected channels. Using a header follows standard practice, but does not remove secret-management responsibilities.

### Credential lifecycle

A basic policy includes:

1. **Provisioning:** which principal receives the credential, and for what purpose?
2. **Storage:** secret manager, key store, or equivalent secure mechanism.
3. **Distribution:** who/what can retrieve the credential?
4. **Usage:** audience, scope, expiry, and attached conditions.
5. **Rotation:** replacing credentials without unintended disruption.
6. **Revocation/expiry:** blocking leaked or expired credentials per architecture.
7. **Auditing:** tracking who issued/retrieved/used it with the minimum necessary data.

Prefer **short-lived** credentials and least privilege where feasible. Not every secret can be expired or revoked instantaneously; understand the real capabilities of the issuing system.

## 18. Distinguishing request identifiers, trace identifiers, and security identities

A request passing through a gateway and multiple services often carries many types of IDs:

| Field | Purpose | Used to grant permissions? |
| --- | --- | --- |
| `requestId` | Track a single request across layers | No |
| `traceId` | Link spans in distributed tracing | No |
| `userId` | User identifier per issuer/system | Only a datum; requires authentication and policy |
| `clientId` | Application identifier | Not sufficient by itself |
| `serviceId` | Workload identifier | Requires authentication and policy |
| `tenantId` | Data/organization boundary | Requires permission binding |
| `orderId` | Business resource | No |
| `idempotencyKey` | Identify a write intent to prevent duplicates | Not a credential |

**A request ID is not an access token.** Never allow anyone holding a `requestId` to view log data containing another customer's information. Conversely, an access token is not a correlation ID and should not be used as a telemetry key.

Illustrative audit event example:

~~~json
{
  "eventId": "evt_9001",
  "occurredAt": "2026-11-27T10:12:30Z",
  "operation": "orders.confirm",
  "resourceId": "ord_517",
  "tenantId": "org_a",
  "initiatingUserId": "usr_17",
  "clientId": "sales-portal",
  "executingService": "orders-api",
  "decision": "allowed",
  "requestId": "req_b417",
  "traceId": "trace_723"
}
~~~

This audit record must be generated from a **trusted context**. The `initiatingUserId` field may be absent when a standalone job runs; never invent a fake user unless explicitly defined by policy. Audit logs, retention periods, and personal data must be protected.

## 19. Asynchronous calls and queues: does identity stay intact?

An order flow can outlive the lifetime of an access token:

~~~mermaid
sequenceDiagram
    participant U as User usr_17
    participant O as Orders API
    participant Q as Queue
    participant W as Fulfillment worker
    participant I as Inventory API
    U->>O: POST confirm order + user token
    O->>O: Authenticate and decide current permissions
    O->>Q: Event/job with business ID and audit context
    O-->>U: 202 Accepted + jobId
    Note over Q,W: Processed minutes or hours later
    Q->>W: Job with verified publisher source
    W->>I: Dedicated workload token for Inventory
    I-->>W: Result per policy
~~~

When a worker processes a job hours later, the original user access token may have expired or been revoked. **Do not arbitrarily copy the user's bearer token into a queue for later reuse.** Queues can persist for long periods, multiple services may read them, and replay can expose credentials.

An alternative design:

1. The API authenticates the user and checks permissions **at request receipt time**.
2. Persist a durable business request containing ID, state, tenant, and **verified initiator provenance**.
3. The job is executed using the worker's **workload identity** with the required permissions.
4. For high-risk operations or sensitive changes, define whether **re-checking permissions at execution time** is needed.
5. Audits record the **initiator** separately from the **executing service**.
6. Provide idempotency/reconciliation because queues can redeliver messages.

### Permissions at enqueue time or execution time?

There is no single universal answer:

- A legitimately approved and recorded payment order may be allowed to complete after the approver logs out.
- A sensitive data export request may need permissions re-checked when the file is downloaded.
- A data deletion job scheduled days later may require fresh confirmation or permission evaluation at runtime.

The contract must specify **when permission decisions occur** and **the impact of permission changes**, rather than relying on an old token still being alive.

## 20. B2B APIs and multi-tenancy: organization identity is not user identity

A partner can integrate with an API under an application-to-application model representing one or more organizations.

Example:

~~~text
Partner application: partner-erp
Authorized organization: org_a
Allowed operations: orders:read, inventory:read
End user: none in this call
~~~

Client sends:

~~~http
GET /v1/organizations/org_a/orders/ord_517 HTTP/1.1
Authorization: Bearer <partner-app-token>
Accept: application/json
~~~

The API must verify:

- Which API is the token for? Is the issuer trusted?
- Is the partner principal permitted to access `org_a`?
- Does `ord_517` actually belong to `org_a`?
- Is the `orders:read` operation within granted permissions?
- Are there restrictions by customer, branch, region, or data type?

**An authenticated partner application cannot automatically access all tenants.** Even if the token lists allowed organizations, the backend must verify the actual resource's relationships against an authoritative data source.

### Avoiding the "confused deputy"

A highly privileged intermediary service can be tricked into acting on resources that the original caller is not allowed to touch. For example, Sales Portal is only permitted to view orders for `org_a` yet asks Reporting Service (which has global read access) to export reports for `org_b`. If Reporting Service only checks **its own permissions** and ignores the caller/tenant context, it becomes a **confused deputy**.

Mitigations include binding scopes and tenants, checking objects, issuing audience-limited tokens, performing proper user delegation when needed, and disallowing clients from choosing an unverified delegated identity.

## 21. Distinguishing authentication and authorization from HTTP errors

Two frequently confused errors:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders"
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/authentication-required",
  "title": "Authentication required",
  "status": 401
}
~~~

`401` indicates the request lacks valid authentication credentials suitable for the resource, and the response must include an appropriate `WWW-Authenticate` challenge.

Another case:

~~~http
HTTP/1.1 403 Forbidden
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/access-denied",
  "title": "Not authorized to perform operation",
  "status": 403,
  "code": "INSUFFICIENT_PERMISSION"
}
~~~

The caller may be authenticated, yet is not allowed to access the resource or perform the action. Depending on security policy, the server may return `404 Not Found` to avoid disclosing hidden resources. Never put another customer's name or tenant ID in the error body just to explain why access was denied.

### Other identity-related errors

| Status | Common scenario | What should the client do? |
| --- | --- | --- |
| `400` | Malformed identity/context in request | Fix the request |
| `401` | Missing or invalid token per profile | Perform supported authentication flow |
| `403` | Identity established, but lacks permission | Do not retry endlessly |
| `404` | Resource does not exist or is hidden per policy | Do not conclude the object does not exist in any tenant |
| `409` | Conflicting business state | Re-read state and resolve |
| `429` | Rate limit exceeded | Throttle per policy, check `Retry-After` |
| `502`/`503`/`504` | Temporary gateway/backend error | Consider bounded retries, avoid duplicating write operations |

Never return `500` for every permission error, and never return `200` with body `{"authorized":false}` when a resource access request is denied—unless the API is **truly a policy-query endpoint** where `authorized` is the read result rather than a request failure.

## 22. Complete example flow: employee confirms order across multiple services

**Context:** Employee `usr_17` is permitted to confirm orders for `org_a`. Sales Portal is an OAuth client. Orders API must check permissions and call Inventory API.

### Step 1 — User logs in, client receives appropriate permissions

The application uses a supported login/token-issuance flow. For browser/mobile public clients, Authorization Code + PKCE is commonly a good choice. An access token is issued for **Orders API** with defined scope and lifetime.

### Step 2 — Client sends business request

~~~http
POST /v1/orders/ord_517/confirmations HTTP/1.1
Host: api.example.com
Authorization: Bearer <orders-access-token>
Content-Type: application/json
Idempotency-Key: confirm-ord_517-action_1

{
  "note": "Customer confirmed delivery details."
}
~~~

### Step 3 — Gateway and Orders API process the request

- The gateway checks credentials per configuration, applies rate limits, and routes.
- Orders API verifies the principal/context received from the trust boundary.
- Orders API verifies `ord_517` belongs to `org_a`, `usr_17` has confirmation permission, and order state is valid.
- Orders API records processing intent with the idempotency key to prevent duplicate creation per contract.

**Do not take `userId` from the body as a substitute for authenticated identity.** If the token only contains an external issuer's user ID, the system may need to map it to an internal ID using a trusted mechanism.

### Step 4 — Orders calls Inventory with appropriate permissions

Orders API authenticates as the `orders-api` workload to Inventory while passing order/tenant context per contract. If Inventory must enforce user permissions, an appropriate delegation/token exchange mechanism is required; otherwise, Inventory applies workload policies and checks necessary business data.

### Step 5 — Return result reflecting accurate business state

If the request created the confirmation resource and completed:

~~~http
HTTP/1.1 201 Created
Location: /v1/orders/ord_517/confirmations/conf_91
Content-Type: application/json

{
  "id": "conf_91",
  "orderId": "ord_517",
  "status": "confirmed"
}
~~~

If only accepted for later processing:

~~~http
HTTP/1.1 202 Accepted
Location: /v1/orders/ord_517/confirmations/conf_91
Content-Type: application/json

{
  "id": "conf_91",
  "orderId": "ord_517",
  "status": "pending"
}
~~~

**`202 Accepted` does not guarantee the order confirmation is finished.** The client must track status at the published URI. On network errors/`504`, look up status or retry safely with the idempotency key; never assume the system did not process it.

### Step 6 — Unambiguous auditing

~~~json
{
  "operation": "orders.confirm",
  "orderId": "ord_517",
  "tenantId": "org_a",
  "initiator": {
    "kind": "user",
    "id": "usr_17"
  },
  "client": "sales-portal",
  "executingWorkloads": ["orders-api", "inventory-api"],
  "authorizationDecision": "allowed",
  "requestId": "req_b417"
}
~~~

This audit schema is illustrative only. Production systems must decide where permission results are collected, privacy policies, and log immutability—never accepting `initiator` as arbitrary input from external applications.

## 23. Contrasting example flow: batch job without a user

**Context:** Every night, the Reporting Service aggregates order data for organizations authorized under B2B contracts.

~~~mermaid
sequenceDiagram
    participant J as Reporting Job
    participant S as Authorization Server
    participant O as Orders API
    J->>S: Authenticate workload/client credentials
    S-->>J: Access token for Orders API
    J->>O: GET /orders?updatedSince=... + token
    O->>O: Verify app/workload, scope, tenant
    O-->>J: 200 + authorized list
~~~

Here:

- **There is no logged-in end user.**
- The job/service is the principal requiring authentication and authorization.
- The token must target Orders API and be scoped to the corresponding app role/scope and tenant.
- Audits record `reporting-job` and schedule context, **without attributing it to an arbitrary employee**.
- Tokens should be issued/refreshed safely rather than hardcoding secrets in scripts or repositories.

An API can support both user-delegated and app-only access, but must explicitly define which operations accept which mode. A sensitive administrative endpoint might **reject app-only tokens** even if they carry scopes similar to user permissions, or vice versa depending on policy.

## 24. Common misconceptions

| Misconception | Risk | Accurate understanding |
| --- | --- | --- |
| "One call has only one identity" | Loses user, client, and workload context | Distinguish principals/actors by role |
| "Client ID is a secret" | Using client ID as authentication proof | Client ID only identifies the client in the scheme |
| "OAuth-registered app means a user is logged in" | Mistaking app identity for end user | Check grant type and user delegation |
| "A token with `sub` is always a user" | Confusing app/service with user | Check issuer and token profile |
| "ID tokens can also be used to call APIs" | Token confusion, wrong audience | Accept only appropriate access tokens |
| "Decoding a JWT is enough to trust it" | Trusting spoofed/expired payloads | Verify signature, issuer, audience, and timestamps |
| "Having a scope grants access to any order" | BOLA/IDOR | Check resource/tenant permissions |
| "Having mTLS guarantees a user is present" | Confusing peer workload with end user | mTLS authenticates the connection, not user permissions |
| "An internal network IP is a service identity" | Breaks behind NAT/proxies, weak against spoofing | Workload identity + policy |
| "`X-User-Id` from the client is always trustworthy" | Identity spoofing | Establish trust boundary and strip spoofed headers |
| "Forward the initial token to every backend" | Wrong audience, privilege creep | Dedicated tokens per target or proper delegation |
| "A powerful service can do anything the client asks" | Confused deputy | Constrain permissions and caller context |
| "Delayed jobs can reuse the old user token" | Expired/leaked tokens, stale permissions | Use workload identity, retain audit context |
| "Logging out guarantees queued tasks are cancelled" | Unclear permission evaluation timing | Specify authorization at enqueue vs. execution |
| "Storing tokens as correlation IDs is convenient" | Credential leaks in logs | Use separate request IDs / trace IDs |
| "An API key is a user identity" | Cannot tell who the real user is | Choose an appropriate identity model |
| "If the token is valid, no need to check tenant in the URL" | Cross-tenant access | Check both scope and resource relationships |
| "`401` and `403` are the same" | Clients handle login/permission failures wrongly | Distinguish authentication from authorization |

## 25. Checklist for designing API identity boundaries

- [ ] Clearly identify **end user**, **OAuth client**, **workload/service**, **tenant**, and **business resource**.
- [ ] Contract explicitly specifies whether the API accepts **user-delegated**, **app-only**, or both.
- [ ] User identity is not replaced by email, displayName, or a client-declared field.
- [ ] Client ID is not treated as authentication proof for confidential clients.
- [ ] Public clients do not embed extractable shared client secrets.
- [ ] Resource server verifies **issuer, audience, expiry, token profile, and scope** per supported mechanism.
- [ ] ID tokens are never used in place of access tokens.
- [ ] Scopes/app roles do not replace per-resource and per-tenant authorization.
- [ ] Gateway and backend define a clear trust boundary and reject client-spoofed identity headers.
- [ ] Service-to-service calls use appropriate workload identities and **least privilege**.
- [ ] Downstream services reject tokens issued for other services.
- [ ] When delegation is needed, use a trusted mechanism, actor chain, and bounded scope.
- [ ] Workload mTLS and token/authorization context are kept distinct.
- [ ] Queue/job flows do not store long-lived bearer tokens and define permission checks at appropriate times.
- [ ] Audits clearly record initiator, executing actor, client, tenant, resource, and permission decision.
- [ ] Access tokens, refresh tokens, API keys, client secrets, and private keys are protected, rotated, and never logged verbatim.
- [ ] `401`, `403`, `404`, and error bodies do not leak other users' or tenants' information.
- [ ] Reconciliation/idempotency exists for write operations if responses are lost.
- [ ] Contract tests cover wrong audience, expired tokens, missing scopes, wrong tenants, direct-to-backend access, and spoofed headers.
- [ ] When changing identity models or issuers, compatibility for older clients and SDKs is evaluated.

## 26. Practice through integration scenarios

**Scenario A — client and user differ**

Sales Portal is registered with client ID `sales-portal`. Employee `usr_17` logs in, but the app sends `client_id` as a JSON field instead of an access token. Can the Orders API conclude `usr_17` is calling?

**Hint:** No. Client ID proves neither the user nor permissions. Proper authentication/authorization mechanisms and trusted tokens/context are required.

**Scenario B — decoded JWT**

Orders API reads a JWT payload showing `{"sub":"usr_17","scope":"orders:read"}` and allows viewing orders without verifying signature or `aud`. What is the flaw?

**Hint:** Decoding does not prove token validity. Signature/issuer/audience/time/profile must be verified before authorizing against resources.

**Scenario C — valid scope, wrong tenant**

A valid token has `orders:read` for `org_a`. The caller requests `GET /organizations/org_b/orders/ord_901`. Should data be returned?

**Hint:** Never rely on scope alone. Must verify the token/tenant and which organization owns the order; deny per `403` or `404` policy.

**Scenario D — gateway forwards headers**

A client sends `X-Authenticated-User: admin` to the public API. The gateway validates `usr_17`'s token yet forwards the incoming header. The backend reads that header and grants admin rights. What is wrong?

**Hint:** An identity header from an untrusted edge was treated as evidence. The gateway must strip/overwrite it, and the backend must trust only verified context and enforce permissions.

**Scenario E — token for the wrong target**

Orders receives a token with `aud=orders-api` and forwards the exact token to Inventory. What should Inventory do?

**Hint:** Reject tokens not intended for it. Orders needs appropriate credentials/tokens for Inventory; use delegation/token exchange when business logic requires user permissions.

**Scenario F — job running hours later**

An employee requests a report export; the worker processes it 4 hours later after the user token has expired. Should the original token be stored in the queue for reuse?

**Hint:** Never arbitrarily. Store job state and verified provenance context; the worker uses workload identity and checks permissions at the appropriate time per contract.

**Scenario G — actor and subject**

Support agent `support_usr_93` reads customer `cus_104`'s order using support permissions. The audit only records `cus_104`. Is that sufficient?

**Hint:** No. It must distinguish the executing actor, impersonated subject, application, reason/approval, and resource, subject to privacy policies.

**Scenario H — mTLS and business permissions**

Inventory authenticates peer `orders-api` via mTLS. Orders sends a body requesting stock reservation for `org_b` while only authorized for `org_a`. Can the request be trusted?

**Hint:** Not yet. mTLS authenticates the workload; the API still must evaluate permissions and tenant/resource relationships per policy.

**Scenario I — app-only in a sensitive API**

A batch client uses client credentials grant with order-read scope. An endpoint viewing personal data only allows user-delegated access. Should the app token turn itself into a user token by setting `sub=system`?

**Hint:** No. The contract may forbid app-only access. If machine-to-machine permissions are genuinely needed, design dedicated scopes and policies without spoofing an end user.

**Scenario J — security and observability**

The operations team logs the raw `Authorization` header to correlate requests across gateway and backend. What is the alternative?

**Hint:** Use request IDs/trace IDs or correlation metadata; never log bearer tokens, API keys, or secret credentials.

## Key Takeaways

**A single request can involve multiple types of identity:** the user initiating the business action, the application/client calling the API, and the service/workload executing the call. **Authentication** answers whether the credential/subject is valid; **authorization** answers whether that subject may act on a **specific resource** in a specific tenant; **delegation** is a separately granted and controlled mechanism; and **audits** must preserve both the initiator and the executor.

Never treat client IDs, internal IPs, service names, self-declared headers, or unverified JWT payloads as proof of permission. Never substitute ID tokens for access tokens, forward bearer tokens to APIs with different audiences, or embed secrets in logs or queues. Only when user-delegated and app-only models are explicitly chosen, permissions are constrained by **least privilege**, service-to-service calls are authenticated, and every hop preserves a proper trust context can an API integration contract operate securely, auditably, and adaptably over time.
