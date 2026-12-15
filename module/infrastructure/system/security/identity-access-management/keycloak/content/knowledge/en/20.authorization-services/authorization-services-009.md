# Protection API and Resource Management Permissions

Keycloak Authorization Services needs to know which resources are protected, which scopes those resources have, and which objects permission requests refer to. When the number of resources fluctuates with business data, manually registering each object in the Admin Console becomes hard to operate.

The **Protection API** allows a resource server to manage resource protection metadata remotely and participate in UMA flows. This is administrative authority over part of the authorization model and must be tightly controlled like other administrative operations. It differs from an end user's permission to read a document, edit an invoice, or use business features.

This lesson uses `document-api`, a document management service in realm `platform-prod`, as an example. The design applies to services across languages and platforms, independent of Java or Spring.

## 1. Where Does the Protection API Sit in the Architecture?

In the example, the system has four main components:

| Component | Responsibility |
|---|---|
| `document-api` | Stores and serves documents, verifies users, enforces permission decisions |
| Keycloak Authorization Services | Manages the resource model and evaluates permission requests |
| Protection API | Interface for the resource server to manage protection metadata and appropriate permission requests |
| User client | Calls view, edit, or share document features per granted permissions |

The Protection API does not store document contents in place of the business data store. A resource in Keycloak is a descriptor used for authorization: name, type, URI, scopes, owner, and attributes required by the model. File contents, document versions, and business transactions remain with the document management system.

```mermaid
flowchart LR
    U[User / client] -->|Business request| A[document-api]
    A -->|Store or read content| D[Document data store]
    A -->|PAT: manage resources / tickets| P[Protection API]
    P --> K[Authorization Services model]
    A -->|Decision request or permission check| Z[Authorization flow]
    Z --> K
```

Three capabilities to distinguish in this API group are resource management, permission ticket management, and UMA-based permission management capabilities. [Keycloak's Protection API documentation](https://www.keycloak.org/docs/26.2.5/authorization_services/index.html#_service_protection_api) covers this scope.

## 2. PAT: Token Dedicated to Resource Protection Authority

### 2.1. What Is a PAT?

A **Protection API Token — PAT** is an access token used by a resource server for corresponding Protection API operations. In UMA, this authority is described by the `uma_protection` scope.

According to Keycloak 26.2.5 documentation, when creating a resource server, Keycloak creates the `uma_protection` client role on that client and assigns it to the client's service account. The resource server can obtain a PAT via the token endpoint, for instance using `client_credentials` and its configured client authentication method. The [PAT documentation](https://github.com/keycloak/keycloak/blob/26.2.5/docs/documentation/authorization_services/topics/service-protection-whatis-obtain-pat.adoc) describes this mechanism.

In live deployments, verify current settings: client authentication, service account, role mappings, and role scopes included in the token. Never infer that an arbitrary token is permitted to call the Protection API simply because the string `uma_protection` appears somewhere in the payload.

A token grant request can be visualized as follows:

```http
POST /realms/platform-prod/protocol/openid-connect/token HTTP/1.1
Host: identity.example.org
Authorization: Basic <configured-client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials
```

This example illustrates protocol structure only. Connections must use HTTPS and client authentication must match deployment settings. Resource server secrets or private keys must be retrieved from a secrets management system, never placed in frontend source code.

### 2.2. Distinguishing a PAT from Other Tokens and Tickets

| Artifact | What is it for? | What it must not be mistaken for |
|---|---|---|
| PAT | Resource server calling permitted resource protection operations | Default permission for users to view all documents |
| Regular user access token | Represents identity and scopes issued per configuration | Permission to manage resource registration just because the token is valid |
| RPT — Requesting Party Token | Carries granted permissions in an Authorization Services flow | Administrative credential for the resource server's resources |
| Permission ticket | Represents a permission request to continue the UMA flow | Access grant result or PAT |
| Token used with Admin REST API | Performs administrative operations per granted admin roles | A token that can substitute for all other token types without scope checks |

An access token serves as a PAT by virtue of its purpose and server-accepted permissions; it is not necessarily an entirely different token format. Even so, never mix these roles in application design.

`document-api`'s PAT belongs to that resource server's context. Do not design the system assuming that token has authority to manage resources of every other client in the realm. Nor should you grant extra realm admin roles just to work around an undiagnosed Protection API integration error.

### 2.3. PATs Must Stay on Trusted Components

PATs and credentials capable of minting PATs must remain inside authorized backends or workloads. Browser clients, mobile apps, or end users do not need a PAT merely to view documents.

If a frontend holds a PAT with resource management permissions, token exposure can allow modifying protection metadata, altering scopes, or deleting resource registrations within the token's scope. The impact reaches far beyond reading a single document.

## 3. Remote Resource Management Is an Intentional Choice

Resource server settings include a **Remote Resource Management** option to control remote resource management. If this option is disabled, resource management is restricted to configuration rather than allowing applications to write via the Protection API. See [Keycloak's resource server configuration](https://github.com/keycloak/keycloak/blob/26.2.5/docs/documentation/authorization_services/topics/resource-server-enable-authorization.adoc).

Choose an explicit configuration-ownership model:

- **Static resources:** change infrequently, managed through centralized configuration or admin workflows.
- **Dynamic resources:** created and modified alongside business objects, with authorized processes synchronizing via the Protection API.

Do not let both the application and administrators edit the same field without an authoritative source rule. For example, if the backend always overwrites the scope list from stale config, an intentional scope edit in the Admin Console could be wiped out on the next sync.

Disabling remote management also does not automatically block the business API from allowing access when a resource is missing. The application's enforcement point must still explicitly handle unregistered or unresolvable resources.

## 4. Resource Management Operations

The base endpoint in this example is:

```text
https://identity.example.org/realms/platform-prod/authz/protection/resource_set
```

| Operation | HTTP and relative path |
|---|---|
| Create resource | `POST /resource_set` |
| Read a resource | `GET /resource_set/{resource_id}` |
| Update resource descriptor | `PUT /resource_set/{resource_id}` |
| Delete resource | `DELETE /resource_set/{resource_id}` |
| Search resources | `GET /resource_set` with appropriate filters |

`resource_id` is the Keycloak-managed resource identifier, not by default the database record ID of the document. The endpoint contract is described in [managing resources via the Protection API](https://github.com/keycloak/keycloak/blob/26.2.5/docs/documentation/authorization_services/topics/service-protection-resources-api-papi.adoc).

To avoid mix-ups, the system should store a map containing at least:

```text
environment + realm + resource-server-client
    + business-object-id
    -> keycloak-resource-id
```

If the application serves multiple tenants, include the tenant in the business key or equivalent constraint. Never assume the same ID `271` across two tenants refers to the same document.

## 5. Registering a Resource with a PAT

Suppose a backend has authenticated a document creation request and verified the user is permitted to create documents in the corresponding tenant. The backend needs to register authorization metadata for document `271`.

In the Bash example below, `PAT` is a token obtained through the proper process. This value must never be printed to logs or shared with callers.

```bash
curl --silent --show-error --fail-with-body \
  --request POST \
  'https://identity.example.org/realms/platform-prod/authz/protection/resource_set' \
  --header "Authorization: Bearer ${PAT}" \
  --header 'Content-Type: application/json' \
  --data '{
    "name": "document:tenant-a:271",
    "type": "urn:document-api:resource:document",
    "uris": ["/documents/271"],
    "resource_scopes": ["view", "download"]
  }'
```

This is an illustrative resource description. The application records the returned resource ID per the API contract and stores it alongside the business object. A successful creation response does not mean document contents were saved successfully or that everyone was granted view permission.

In the example, the backend decides the scope list. Do not forward raw `type`, `uris`, `resource_scopes`, or `owner` submitted by the caller to the Protection API without validation. Those fields affect the authorization model, not merely display metadata.

Do not treat registered URIs as routes automatically protected by Keycloak. The application or enforcement point still must map real requests to the exact resource and scope and enforce the permission decision.

### 5.1. Reading Back and Matching the Exact Resource

```bash
curl --silent --show-error --fail-with-body \
  'https://identity.example.org/realms/platform-prod/authz/protection/resource_set/<KEYCLOAK_RESOURCE_ID>' \
  --header "Authorization: Bearer ${PAT}"
```

Replace the placeholder with the ID received and stored by the backend. Before returning metadata to a user, `document-api` still has to verify the user is allowed to view that object's information. Reading metadata with the backend's PAT does not replace the caller's business permissions.

### 5.2. Searching by Exact Name

When reconciling or recovering mappings, you can search by exact name:

```bash
curl --silent --show-error --fail-with-body --get \
  'https://identity.example.org/realms/platform-prod/authz/protection/resource_set' \
  --header "Authorization: Bearer ${PAT}" \
  --data-urlencode 'name=document:tenant-a:271' \
  --data-urlencode 'exactName=true' \
  --data-urlencode 'first=0' \
  --data-urlencode 'max=50'
```

Do not grab the first item from a fuzzy search result and immediately update it. Reconciliation workflows must verify environment, resource server, name, type, and required mapping details before deciding which object to modify.

### 5.3. Updates and Deletions Modify Protection Configuration

When updating with `PUT`, prepare the representation per the running version's contract. Do not treat it as an implicit PATCH operation: omitting existing fields can cause unintended changes depending on how the endpoint handles them. Read current state, build the desired representation using allowed fields, and verify after writing.

Deleting a resource from Keycloak only deletes or affects the corresponding authorization model; it does not replace deleting the document in the business database. Conversely, deleting the business document does not guarantee the resource registration is immediately cleaned up unless the application implements synchronization.

Do not assume deleting a resource immediately renders all already-issued RPTs or cached results unusable at the resource server. Token verification architecture, token lifetimes, and caches must be examined separately.

## 6. Owner, Resource Server, and Management Rights Are Three Different Aspects

### 6.1. Resource Owner

Per the Keycloak 26.2.5 contract, newly created resources default to having the resource server as owner. When binding to a user, `owner` can be specified by username or user identifier. Stable user identifiers typically help avoid confusion when names change.

Illustrative additional metadata snippet:

```json
{
  "name": "document:tenant-a:271",
  "owner": "<KEYCLOAK_USER_ID>",
  "ownerManagedAccess": true
}
```

This snippet illustrates relevant fields, not a full replacement payload for every document creation model.

Assigning an owner does not mean every policy automatically applies an "only owner may access" rule. Actual permissions, policies, and UMA settings must express the intended access rights.

### 6.2. User-Managed Access

According to documentation, resources created via the Protection API are not managed by owners via the Account Console by default. `ownerManagedAccess=true` is a required setting to enable corresponding user-managed resource capabilities; realm UMA and Account Console conditions must also align. These fields are described in [managing resources and owners](https://github.com/keycloak/keycloak/blob/26.2.5/docs/documentation/authorization_services/topics/service-protection-resources-api-papi.adoc).

Do not enable self-sharing for every document just because it has an owner. Organizational documents, for example, may require a sharing approval workflow even when the user is the content creator.

### 6.3. Check Before Accepting an Owner from the Caller

An endpoint such as `POST /documents` must not accept an arbitrary `ownerId` and use the PAT to register resources for that person. The backend must verify the caller has permission to assign the owner, that the owner belongs to the permitted tenant scope, and that the operation fits the business workflow.

If the feature only permits creating documents for the caller themselves, the backend can take the identifier from the verified authentication context. If administrators are allowed to create on someone's behalf, acting on behalf must be a separate requirement and audited.

A backend's elevated privileges do not prove each caller's permissions. This boundary must be upheld whenever a service acts on behalf of multiple users.

## 7. Avoid Turning the Backend into a Privileged Relay

A dangerous design is a public endpoint like:

```text
POST /proxy/keycloak-resource-update
body = resource ID + arbitrary metadata
```

If the backend simply attaches its PAT and forwards the request, callers can use the resource server's authority to alter other resources or modify fields affecting permissions.

Design should start from the business function—for example, "rename a document I manage"—and follow these steps:

1. Verify the caller and their management rights on the object.
2. Load the object from business data within the right tenant.
3. Retrieve the Keycloak resource ID from server-managed mapping.
4. Accept only fields permitted for modification by that feature.
5. Construct the protection representation per backend rules.
6. Call the Protection API with an appropriate PAT and record the outcome.

Fields such as type, owner, protected URIs, or scopes should not be updated through a generic metadata mechanism without dedicated permission rules.

Similarly, callers must never choose the target issuer, realm, or resource server for a call carrying a PAT. Those values come from trusted configuration and verified tenant context, avoiding sending administrative tokens to externally chosen endpoints.

## 8. Permission Tickets: Registering a Permission Request, Not Granting Permission

In addition to resource registration, the Protection API supports the resource server creating permission tickets in UMA flows.

For example, the resource server needs to register a `view` request on a document:

```http
POST /realms/platform-prod/authz/protection/permission HTTP/1.1
Host: identity.example.org
Authorization: Bearer <PAT>
Content-Type: application/json

[
  {
    "resource_id": "<KEYCLOAK_RESOURCE_ID>",
    "resource_scopes": ["view"]
  }
]
```

A ticket represents the permission request for the client to continue working with the authorization server. Having a ticket does not mean viewing the document is permitted. The client needs to complete the permission-request flow; the resource server must ultimately enforce permissions granted in an RPT or via the designed integration. [Permission ticket documentation](https://github.com/keycloak/keycloak/blob/26.2.5/docs/documentation/authorization_services/topics/service-protection-permission-api-papi.adoc) describes this role.

If the resource server attaches claims to a ticket, those claims must come from controlled data. Copying a caller-declared attribute like `isTenantAdmin=true` verbatim into the evaluation context can cause policies to rely on untrusted data.

The word `permission` easily causes confusion: creating a permission ticket, creating a permission in resource server settings, and finally granting permission to a subject are distinct operations.

## 9. Policy API and Managing Rights on Behalf of Users

Keycloak also provides UMA endpoints to manage resource permissions on behalf of users, such as the `authz/protection/uma-policy` path group. This flow requires a token representing the user's authorization for the resource server to manage permissions on their behalf. Do not assume a PAT obtained via a service account can substitute for owner context or consent across every endpoint. [Policy API documentation](https://github.com/keycloak/keycloak/blob/26.2.5/docs/documentation/authorization_services/topics/service-protection-policy-api.adoc) states this requirement clearly.

When designing document sharing features, determine:

- Who is allowed to request sharing or revoke sharing.
- Which documents that subject has authority to manage.
- Which scopes are included in shared permissions.
- Which token represents proper delegation at each endpoint.
- Which tenant, organizational, or approval workflow constraints remain mandatory.

Do not use a broad administrative token to bypass owner conditions of a sharing flow. Nor should you grant realm admin rights to users just so they can manage their own documents.

The Protection API is not a complete clone of the Admin REST API. The two APIs have different purposes and permission boundaries; select the API based on the needed operation and actual delegation model.

## 10. Synchronizing Resource Lifecycle with Business Data

The document database and Keycloak are two separate systems. A document creation operation does not automatically form an atomic transaction encompassing remote resource registration.

Scenarios that require explicit handling:

| Scenario | Risk | Required design |
|---|---|---|
| Document created, but resource registration fails | Object exists without a protection model | Pending-registration state; block protected operations until ready |
| Resource created, but saving mapping fails | Orphaned resource or duplicate creation on retry | Stable business key, reconciliation, and recovery mechanism |
| Updating owner or scope succeeds on only one side | Permissions out of sync with business state | Authoritative source, controlled retries, reconciliation |
| Document deleted, but resource remains | Stale metadata and shares persist | Cleanup queue, reconciliation, and orphaned-resource handling |
| Resource deleted before business workflow completes | Requests fail to resolve expected permissions | Fail closed when mapping is missing; recover state per workflow |

An outbox or equivalent coordination mechanism can durably record synchronization intent. This is application design, not a feature gained automatically by calling the Protection API.

Distinguish retries from idempotency. Resending a `POST` after a timeout can create a different side effect than updating an existing resource. After an ambiguous outcome, reconcile state using reliable keys and mappings before repeating a creation operation.

In multi-replica systems, two processes may attempt to register the same object concurrently. Unique constraints in business data or coordination mechanisms must prevent creating and storing conflicting mappings. Do not use fuzzy search results as a locking mechanism.

## 11. Protecting and Operating PATs

### 11.1. Minimize Scope and Exposure Time

Only workloads that need to register or manage resources should possess appropriate credentials. Do not distribute resource server credentials to every auxiliary service that does not need those rights.

If multiple tenants share one resource server and the PAT has broad management reach within that space, Keycloak does not automatically create tenant boundaries matching the application's database. The backend must enforce tenant constraints; when stronger isolation is required, evaluate client boundaries, realm boundaries, or appropriate architectures.

PATs have lifetimes. Manage them by `expires_in` or actual token expiration, with reasonable buffers for clock skew and latency. Do not assume a refresh token is always present in `client_credentials` responses; obtain fresh tokens using the chosen client authentication mechanism.

Credential rotation does not guarantee already-issued PATs lose validity immediately across all usage scenarios. When token or key compromise is suspected, assess both preventing new token issuance and the window during which old tokens remain usable.

### 11.2. Never Log Tokens into Observability Systems

Exclude PATs, client secrets, private keys, client assertions, and `Authorization` headers from logs. Do not leave HTTP debug modes enabled that print sensitive headers during production diagnostics.

Resource management logs should record details useful for investigation: business actor if applicable, managing client, tenant, document ID, resource ID, operation type, changed fields as appropriate, outcome, request ID, and timestamp.

Do not assume every Protection API operation appears with the same event type and detail level in Admin events as Admin Console actions. Verify actual events for the deployed version and endpoint; add auditing in the management service to satisfy traceability requirements.

### 11.3. Layered Error Diagnosis

| Symptom | Layers to inspect |
|---|---|
| Cannot obtain token | Endpoint/realm, client authentication, credentials, service account, and allowed grants |
| Token issued, but Protection API rejects | Token expired, role/scope for exact resource server, remote management setting, endpoint type, and required context |
| Resource not found | Wrong environment or realm, wrong resource server, stale mapping, business ID mistaken for resource ID |
| Metadata right, but business access wrong | Permissions, policies, requested scope, PEP mapping, and cached/stale token results |
| Intermittent failures on create/update | Timeouts, retries, replica contention, two-system sync |

HTTP status codes are signals, not substitutes for checking endpoint semantics. `401`, `403`, or `404` can reflect different layers depending on the scenario; avoid widening permissions by trial and error just to make errors disappear.

## 12. Expected Outcomes When Integrating

A complete Protection API integration has a clearly defined resource server, PATs kept on the backend, stable resource mappings, and business management permissions checked before exercising the service's elevated privileges.

Operators must be able to distinguish three events: the resource was registered, a permission request was created, and final access permission was granted and enforced. When these three layers are cleanly separated, the system can automate resource lifecycle management while preserving the boundary between administering the protection model and using business data.