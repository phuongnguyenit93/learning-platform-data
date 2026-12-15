# UMA, Permission Tickets, and Requesting Party Tokens

## 1. The Problem UMA Solves

An authenticated user is not automatically permitted to access every resource. For instance, Lan owns document `DOC-1042`; Minh wants to read that document via an application. The API needs to determine whether Minh has `read` permission on that exact document, rather than merely checking that Minh has a valid account.

UMA, short for **User-Managed Access**, provides an authorization model for a resource server to coordinate with an authorization server when protecting resources. In Keycloak Authorization Services, this model closely involves three distinct types of artifacts:

- **Protection API Token — PAT:** allows an authorized component to use the Protection API within the granted scope.
- **Permission ticket:** represents a recorded permission request so the client can proceed to request a decision at the authorization server.
- **Requesting Party Token — RPT:** an access token carrying granted access permissions for the requesting party.

Key point to remember: a ticket is an input to the permission-request process; an RPT is the token used to prove granted permissions. Having a ticket does not mean you are already permitted to read the document.

UMA also does not mean every request must wait for the owner to click approve. A request can be handled automatically by configured policies; owner-managed sharing or approval only appears when the application implements corresponding capabilities.

## 2. Participants and Their Identities

| Participant | Role | Example |
| --- | --- | --- |
| Resource owner | Resource owner or subject empowered to manage sharing per app model | Lan |
| Requesting party | Subject wanting to access the resource | Minh |
| Client | Application acting on behalf of the requesting party | Document reader app |
| Resource server | API storing or serving protected resources | `document-api` |
| Authorization server | Evaluates conditions and issues permission tokens | Keycloak in realm `company` |

In a Keycloak deployment, a client typically represents the resource server and holds the Authorization Services configuration. The UI login client may be a separate client.

Keep three identities distinct:

```text
Lan          -> person who owns or manages document sharing permissions
Minh         -> person requesting to read the document
document-api -> service managing the resource domain
```

If the API uses its own service account token to request permissions and treats the outcome as Minh's permissions, the system is evaluating the wrong subject. A service identity may hold different permissions and cannot replace user context.

Similarly, a document having Lan as owner does not automatically grant permissions to Minh. Appropriate policies or sharing mechanisms must exist for Minh to be granted access.

## 3. Comparing PAT, Permission Ticket, and RPT

| Characteristic | PAT | Permission ticket | RPT |
| --- | --- | --- | --- |
| Purpose | Call Protection API with granted authority | Carry permission request to authorization server | Prove granted resource access permissions |
| Typical holder | Resource server or authorized resource management component | Client executing the permission request flow | Client or component calling the API |
| Directly proves document read permission? | No; not a default basis for user permissions | No | Yes, if containing the right permission and token is valid |
| Interchangeable? | No | No | No |
| Handling | Protect as privileged credentials | Treat as opaque value, protect in processing flow | Protect as a bearer access token |

A PAT is typically an OAuth access token tied to resource protection capabilities, associated with `uma_protection`. In Keycloak, service account permissions and configuration of the client representing the resource server play a crucial role in obtaining and using a PAT. Do not treat every token obtained via `client_credentials` as a PAT with full Protection API rights.

An RPT is also an access token, not an ID token and not a refresh token. It can carry specific permissions such as `read` on the resource corresponding to document `DOC-1042`.

A permission ticket is not a list of permissions for the API to trust directly. Clients should treat it as an authorization-server-issued string, never modifying, decoding and reconstructing it, or inferring permissions from its internal structure.

## 4. Preparing the Resource Domain in Keycloak

Before executing the UMA flow, foundational configuration must be in place:

1. A realm and clients configured with proper roles.
2. Authorization Services enabled for the client representing the resource server per deployed version requirements.
3. Resources representing documents or document domains.
4. Business scopes such as `read`, `edit`, `share`.
5. Permissions linking resources or scopes to policies.
6. An enforcement point in the API checking authorization outcomes.
7. Appropriate credentials and permissions for the component using the Protection API.

Mapping example:

```text
Resource server: document-api
Business object: DOC-1042
Resource ID in Keycloak: <resource-id-for-DOC-1042>
Scopes: read, edit
```

Business IDs and Keycloak resource IDs can differ. The API must maintain a reliable mapping; do not allow callers to arbitrarily supply another document's resource ID to bypass checks.

If the deployment allows owners to manage sharing, configure that capability explicitly at relevant levels, resource ownership, and supported permission management scopes. A resource owned by default by the resource server does not automatically become user-managed. Do not assume enabling Authorization Services provides a complete owner-sharing UI and workflow automatically.

## 5. Discovering UMA Endpoints

Keycloak provides UMA discovery metadata at a path appropriate for the realm. Example URL structure:

```http
GET /realms/company/.well-known/uma2-configuration HTTP/1.1
Host: sso.example.com
```

Metadata provides required endpoints such as the token endpoint, resource registration endpoint, and permission endpoint.

Common paths in a Keycloak deployment take the form:

| Endpoint | Function |
| --- | --- |
| `/realms/company/protocol/openid-connect/token` | Accepts token requests, including supported UMA grants |
| `/realms/company/authz/protection/resource_set` | Manages resource registration via Protection API |
| `/realms/company/authz/protection/permission` | Creates permission tickets and related operations per API |

External addresses may have different hostnames or prefixes depending on reverse proxies and deployment configuration. Prefer metadata from a trusted issuer rather than scattering guessed URLs across the application.

Clients must not blindly trust an `as_uri` or any discovery URL received externally. Verify the authorization server against trusted configuration, use HTTPS, and avoid turning discovery into arbitrary requests to internal addresses or unapproved servers.

## 6. Overall Flow from Request to RPT

```mermaid
sequenceDiagram
    participant Client as Minh's Application
    participant API as Document API
    participant KC as Keycloak

    Client->>API: Request to read DOC-1042
    API->>API: Identify resource and read scope
    API->>KC: Request permission ticket using PAT
    KC-->>API: Permission ticket
    API-->>Client: UMA challenge with ticket
    Client->>KC: Request permission using ticket and Minh's context
    KC->>KC: Evaluate policies and permissions
    KC-->>Client: RPT if granted
    Client->>API: Retry call with RPT
    API->>API: Verify token, resource, and scope
    API-->>Client: Document content if all checks pass
```

The diagram shows a typical flow when the client lacks an appropriate permission token. If the client already holds a valid RPT containing the right permission, the API can process the request without issuing a new ticket.

Keycloak does not automatically block requests to the API just because resources and policies exist. The API or an enforcement component in front of the API must integrate the permission check and challenge-handling flow by design.

## 7. Step 1: Resource Server Obtains and Uses a PAT

A common approach is for the resource server to authenticate using its own client identity and obtain a token via `client_credentials`.

Illustrative request, assuming body-secret client authentication is appropriately configured:

```http
POST /realms/company/protocol/openid-connect/token HTTP/1.1
Host: sso.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&client_id=document-api&client_secret=<secret>
```

Whether the token can be used as a PAT depends on corresponding roles and configuration. Verify actual ability to call the Protection API rather than merely seeing the token endpoint return `200`.

The PAT must be kept on a trusted backend. Never put `document-api`'s secret or PAT into JavaScript sent to the browser. Credentials should be provisioned via a secrets manager and accessible only to workloads that need them.

Resource management permissions must also be scoped down. A component that only needs to create tickets for its own resource domain should not be granted unrelated realm admin permissions.

In particular, **a PAT is not proof that Minh has permission to read the document**. It represents authority to call resource protection APIs within the scope granted to the PAT's subject.

## 8. Step 2: Creating a Permission Ticket and Returning a Challenge

When the API determines the caller lacks appropriate permissions, it requests a ticket for the needed resource and scope. Example:

```http
POST /realms/company/authz/protection/permission HTTP/1.1
Host: sso.example.com
Authorization: Bearer <PAT>
Content-Type: application/json

[
  {
    "resource_id": "<resource-id-for-DOC-1042>",
    "resource_scopes": ["read"]
  }
]
```

A successful response may contain:

```json
{
  "ticket": "<opaque-permission-ticket>"
}
```

The API must determine the resource and scope itself from the request being handled. Do not accept an arbitrary pair provided by the caller and create a ticket using the PAT without checking. For instance, route `/documents/DOC-1042` must map to `DOC-1042`'s resource, not a different document declared by the caller in the body.

A typical UMA challenge:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: UMA realm="company", as_uri="https://sso.example.com/realms/company", ticket="<opaque-permission-ticket>"
```

This is a protocol illustration. How the API represents unauthenticated requests, insufficient permissions, or final denial must be agreed with clients and integration tooling. Avoid turning every `403` into an infinite re-login loop.

A ticket records a permission request; it does not affirm the request will be approved. Keycloak still has to evaluate the requester, policies, permissions, and required context when the client requests permission.

Do not hardcode a fixed lifetime or assume a ticket is always reusable. Clients must handle expired or invalidated tickets according to actual responses and the deployment's contract.

## 9. Step 3: Client Uses the Ticket to Request an RPT

The client sends the ticket to the token endpoint with the UMA grant. An example using the requesting party's access token to provide authenticated context:

```http
POST /realms/company/protocol/openid-connect/token HTTP/1.1
Host: sso.example.com
Authorization: Bearer <access-token-of-Minh>
Content-Type: application/x-www-form-urlencoded

grant_type=urn:ietf:params:oauth:grant-type:uma-ticket&ticket=<permission-ticket>
```

Actual body values must be properly form-encoded. How the client authenticates and supplies requester context must fit the flow, client type, and Keycloak configuration in use. The example above does not mean every client can skip its own authentication requirements.

Keycloak evaluates the relevant policies and permissions. Possible outcomes include:

- Permission granted, returning an access token usable as an RPT.
- Request denied.
- Flow requires additional processing or request is persisted for resolution per configured permission-management capabilities.

Do not interpret "request persisted" as "permitted". When appropriate permissions are missing, the client must not fabricate an RPT or let the API proceed as if successful.

A token grant response may look like this in compact form:

```json
{
  "access_token": "<RPT>",
  "token_type": "Bearer",
  "expires_in": 300
}
```

`300` is merely an illustrative value, not a mandatory default lifetime. Clients should rely on response data and deployment expiration policies.

Some flows support passing an existing RPT in the request to evaluate or upgrade permissions. Do not assume passing an old RPT always preserves all old permissions, or that every permission request grants all of the user's permissions by default. The API must verify the permissions actually present in the received token.

## 10. Step 4: API Verifies the RPT Before Returning the Resource

The client calls the API again:

```http
GET /documents/DOC-1042 HTTP/1.1
Host: api.example.com
Authorization: Bearer <RPT>
```

An illustrative payload excerpt:

```json
{
  "iss": "https://sso.example.com/realms/company",
  "sub": "<Minh-user-id>",
  "aud": "document-api",
  "authorization": {
    "permissions": [
      {
        "rsid": "<resource-id-for-DOC-1042>",
        "rsname": "document:DOC-1042",
        "scopes": ["read"]
      }
    ]
  }
}
```

This excerpt is not a full token. Audience may be represented differently depending on configuration and must be validated with appropriate libraries or logic. Certain permission-description fields may depend on configuration; the enforcement contract must be clearly defined.

The API must verify at least:

1. The token was issued by a trusted issuer, has a valid signature, and is within its accepted time window.
2. The token is used for the exact target audience per the API contract.
3. The subject and necessary context are properly identified.
4. There is a permission for the resource corresponding to `DOC-1042`.
5. That permission includes the `read` scope.
6. Remaining business conditions, such as tenant and document status, are still satisfied.

Do not check only for the presence of `authorization.permissions`. A permission list for a different document or containing only `edit`—where the model does not imply `read`—may not satisfy the current request. Relationships between scopes must be explicitly designed; do not assume scope names create inheritance automatically.

`rsname` can be helpful for observability, but the resource mapping used to protect access must be sufficiently stable and not confused with a mutable display name.

If using introspection, an `active=true` response does not prove the token has the right resource and scope. You still need to inspect permission contents and API conditions. If validating JWTs locally, decoding the payload is not token verification either.

## 11. Ticket-Based UMA vs. Direct Permission Requests

Keycloak Authorization Services also support other ways to request permissions depending on the integration flow, such as specifying the resource server and desired permissions at the token endpoint.

Distinguish:

| Approach | Prominent input | Meaning |
|---|---|---|
| Ticket flow | Ticket created by the resource protection mechanism | Client continues a previously recorded permission request |
| Direct permission request | Resource server and requested resource/scope per supported protocol | Client proactively specifies permissions to evaluate |

Both using a UMA-related grant or receiving a permission token does not make tickets mandatory in every design. Conversely, a request with `permission` does not mean it went through a UMA challenge from the API.

Choose the flow based on client capabilities, how resources are identified, and sharing requirements. Do not mix parameters from multiple examples without identifying which identity is evaluated and which endpoint actually grants permissions.

## 12. Resource-Owner-Managed Sharing

Suppose Lan wants to let Minh read a document without editing it:

```text
Owner: Lan
Resource: DOC-1042
Recipient: Minh
Shared: read
Not shared: edit
```

The design must specify clearly:

- Who has authority to share that resource?
- Which scopes is Lan allowed to share?
- Does sharing require additional organizational policies?
- Under which identity does Minh receive permissions?
- When Lan revokes sharing, how are permissions residing in tokens or caches handled?

Owner-managed permissions do not automatically override every policy or organizational boundary. The application must decide the relationship between user sharing and mandatory conditions such as tenant, data classification, or partner restrictions.

Never allow changing owner or tenant via unauthenticated or unverified data. An improper metadata change can turn into a permission change on the resource.

A user submitting an access request and an owner actually approving it are two distinct states. The UI must reflect the exact state; the API grants access only when there is a valid decision and proof of permission.

## 13. Revocation, Lifetimes, and Changing State

An RPT may continue to be accepted by the API for some time after a policy or share changes, especially if the API validates tokens locally without re-evaluating permissions.

Example:

```text
09:00 -> Minh is issued an RPT with read permission
09:05 -> Lan revokes sharing
09:06 -> Minh resends the previously issued RPT
```

The outcome at 09:06 depends on the enforcement mechanism, token lifetime, caching, and revocation capabilities in use. Do not assume revoking a share immediately alters the contents of an already-issued JWT.

Determine acceptable lag and choose appropriate measures:

- RPT lifetime short enough for the risk level.
- Re-evaluation or status checks when operations require the freshest permissions.
- Cache management with clear scope and lifetime bounds.
- Tested emergency blocking measures if a token or client is compromised.

Introspection should not be oversimplified as "re-running every policy on every request". Verify precisely what information the endpoint checks and reflects in the deployed model.

Similarly, rotating the resource server's secret does not guarantee every already-issued PAT or RPT becomes invalid immediately. Test both requesting new tokens and using existing tokens separately.

## 14. Common Design Mistakes

| Mistake | Consequence | Remedy |
| --- | --- | --- |
| Using a ticket as a bearer token to read data | Trusting a permission request as a granted permission | Only accept appropriate permission tokens at the API |
| Sending a PAT to the browser | Exposing credentials capable of managing resources | Keep PATs and secrets in trusted components |
| Requesting an RPT with a service account identity and treating it as user permissions | Decision based on the wrong subject | Preserve requesting party context |
| Checking only token expiration | Missing resource, scope, or audience checks | Verify the full access contract |
| Letting caller choose resource ID to create a ticket without matching | Creating requests for resources outside intended access path | Map requests to resources server-side |
| Returning the resource as soon as a ticket is issued | Skipping permission evaluation | Wait for valid permission evidence |
| Blindly trusting an authorization server URL from a challenge | May send tokens to untrusted locations | Only use configured trusted issuers and endpoints |
| Using `read` permission on document A for document B | Accessing the wrong object | Match resource ID against the actual object |
| Assuming share revocation takes immediate effect on old tokens | Unintended access window | Design and test lifetimes, caches, and revocation |
| Only hiding buttons in the UI | API can still be called directly | Enforce permissions at the API boundary |

Tokens, tickets, and data responses all require selective logging. Never log full `Authorization` headers, PATs, RPTs, or secrets. Tickets should not be broadcast either even though a ticket alone is not access permission.

## 15. Test Matrix for the UMA Flow

Use dedicated test resources and accounts to verify both protocol and authorization:

| Test case | Expected result |
| --- | --- |
| Minh lacks permission; API issues challenge for exact document and scope | Client receives a valid ticket per flow |
| Minh satisfies policies and exchanges ticket | Receives RPT with expected permissions |
| Minh fails policies or has not been shared with | Cannot read document |
| Minh has `read` but invokes `edit` operation | Denied |
| RPT issued for `DOC-1042` used against a different document | Denied |
| User from another tenant with the same role | Still blocked by tenant boundary |
| Invalid, expired, or stale ticket | Flow terminates or restarts cleanly; never auto-grants |
| PAT lacks Protection API permissions | Cannot create or manage resources outside scope |
| RPT with wrong issuer, wrong audience, or expired | Denied |
| Owner revokes share | Observed effect matches agreed lifetime policy |
| Keycloak unavailable when fresh decision is required | Does not automatically permit to bypass check |
| Direct API call bypassing UI | Same permission boundaries enforced |

When investigating errors, record token type in use, subject, client, realm, resource ID, requested scope, and the step where denial occurred. Never copy real tokens into reports.

UMA separates requesting permission from using permission: the resource server records the need with a ticket, the authorization server evaluates and issues an RPT, and the API verifies the RPT for the specific resource. The model is secure when the three artifacts—PAT, ticket, and RPT—are used in their proper roles and the API always maintains the boundary between valid identity and granted access permissions.