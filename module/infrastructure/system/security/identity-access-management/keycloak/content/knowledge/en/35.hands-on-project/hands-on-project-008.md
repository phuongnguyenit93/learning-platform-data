# Creating a Service Account for Machine-to-Machine Communication

Data sync jobs, queue workers, and scheduled tasks need to call APIs even when no human user is logged in. Rather than storing an employee's password or sharing an administrator account, you provision the workload with a machine identity having its own scoped permissions and explicit credential lifecycle.

In this hands-on lab, you create a service account in Keycloak, obtain an access token via **Client Credentials Grant**, call an API with least privilege, and test invalid credentials, wrong audience, missing permissions, and secret rotation. This lesson belongs to the **Hands-On Projects** chapter and applies independently of service language or framework.

## 1. Lab Model

A worker `catalog-sync-lab` imports tenant A's course catalog into `catalog-api`. It is allowed to create import requests, but must not delete courses, administer Keycloak, or touch tenant B's data.

| Component | Lab Identifier | Role |
| --- | --- | --- |
| Keycloak realm | `m2m-lab` | Issues tokens and manages machine identities |
| Calling client | `catalog-sync-lab` | Authenticates at token endpoint and obtains token |
| Service account | Bound to `catalog-sync-lab` | Holds roles for the calling workload |
| Resource server | `catalog-api` | Verifies tokens and enforces business authorization |
| Client role | `catalog-api / catalog-import` | Authorizes catalog import operations |
| Client scope | `catalog-api.import` | Restricts requested transaction scope |

Test API surface:

```text
POST   /internal/catalog/imports       allowed per contract
DELETE /internal/catalog/courses/{id}  denied
```

The API must enforce authorization on these endpoints. Creating a role in Keycloak does not automatically cause API code to check that role.

The addresses below are examples and must be replaced with valid HTTPS test addresses:

```text
Issuer:         https://sso.example.test/realms/m2m-lab
Token endpoint: https://sso.example.test/realms/m2m-lab/protocol/openid-connect/token
Catalog API:    https://catalog.example.test
```

Never perform this lab on clients serving production traffic. Import payloads, tenants, and credentials must all be created strictly for testing.

## 2. Understanding Machine Identities and Client Credentials

### 2.1. Client, Service Account, and Access Token Are Three Distinct Objects

**Client** is the application registered in Keycloak. It has a client ID, authentication method, and enabled protocol capabilities.

**Service account** is the identity attached to a client, used to determine the client's permissions in machine-to-machine flows. A service account is not a human account for opening a browser and typing a password.

**Access token** is the time-limited credential issued after successful client authentication. The token carries identity and configured permission claims, while the API decides whether a specific operation is allowed.

Client Credentials fits when an application acts under its own authority. This grant involves no user login or consent step in the transaction; protocol rules are defined in [RFC 6749, Section 4.4](https://www.rfc-editor.org/rfc/rfc6749.html#section-4.4).

Never use this grant to impersonate a learner or employee. If business logic requires knowing which user authorized a service action, use an appropriate delegation model; a `user_id` field in a request body does not convert a machine token into that user's token.

### 2.2. Client Authentication Is Not API Authorization

Two separate questions must be answered:

1. Did Keycloak verify this is the legitimate `catalog-sync-lab`?
2. Does the API permit this identity to import catalog data into the requested tenant?

A client holding a valid secret can still receive a token lacking permissions to call an API. Conversely, the API must never accept a token merely because it carries a valid Keycloak signature if audience or scope is wrong.

```mermaid
sequenceDiagram
    participant W as Catalog sync worker
    participant K as Keycloak
    participant A as Catalog API
    W->>K: POST token endpoint, client_credentials
    K->>K: Authenticate client and compute effective permissions
    K-->>W: Time-limited access token
    W->>A: Authorization Bearer access_token
    A->>A: Verify token, audience, scope, role, and tenant
    A-->>W: Result or denial decision
```

## 3. Defining the Access Contract Before Creating Clients

This lab uses the following contract:

| Property | Requirement |
| --- | --- |
| Issuer | Exact issuer of realm `m2m-lab` |
| Allowed calling client | `catalog-sync-lab` in test environment |
| API audience | `catalog-api` |
| Import scope | `catalog-api.import` |
| Client role | `resource_access.catalog-api.roles` contains `catalog-import` |
| Tenant | `tenant-a`, determined by managed configuration |
| Permitted operation | Create catalog import request for tenant A |
| Unprivileged operations | Delete courses, access tenant B, administer identities |

The lab API checks both scope and role. Scope expresses the granted transaction boundary; role expresses the identity's permission within that boundary. This is the lab's contract choice; not every system mandates checking both, but all parties must agree on interpretation.

If a service operates exclusively for a single tenant, binding a fixed tenant per client via managed configuration can be appropriate. When a service operates across multiple tenants, model allowed tenants and validate every request; never let a service arbitrarily pick any tenant solely because it authenticated.

Separate environments and workload groups with distinct privilege boundaries should have separate clients. Never reuse test secrets in production or bundle all jobs under one shared client just to minimize configuration count.

## 4. Creating the Resource Server and Business Permissions

In realm `m2m-lab`, create OIDC client `catalog-api`. This client represents the receiving API; it does not need interactive login flows or a service account enabled merely to hold roles and serve as an audience.

In the Roles tab of `catalog-api`, create client role:

```text
catalog-import
```

Never add realm-admin, user-management, or data-deletion roles into a composite role for import permissions. If using composite roles, inspect all effective permissions after expansion.

On the API side, prepare synthetic data for two tenants and the import endpoint. Define explicit success criteria, such as creating an import job scoped to tenant A. Include a forbidden operation or an existing delete endpoint to verify the service account inherits no unintended privileges.

For asynchronous endpoints, enforce permissions across job creation, status checks, and result retrieval. Creating a job under the right tenant provides insufficient protection if the result-download endpoint omits subject or tenant checks.

## 5. Creating the Client for the Machine Worker

Under Clients, create OIDC client `catalog-sync-lab`. Set capabilities to target:

| Capability | Lab State |
| --- | --- |
| Client authentication | On |
| Service account roles | On |
| Standard flow | Off |
| Direct access grants | Off |
| Implicit flow | Off |
| Other unused grants or capabilities | Off |

Option names and locations may vary by version. This client must act as a confidential client; never embed its credentials in browser apps, mobile bundles, or software distributed to untrusted users.

Under Credentials, choose client secret for the lab's baseline track. Read the secret via a protected administrative channel and place it straight into the test environment's secret store. Never paste the secret into your lab report.

In Service Account Roles of `catalog-sync-lab`, assign strictly the client role `catalog-api / catalog-import`.

Also inspect role scope mappings: Keycloak computes token roles from the intersection of the service account's roles and the roles permitted by the client's scope. Guidance on enabling service accounts and this behavior is in the [Keycloak service account documentation](https://raw.githubusercontent.com/keycloak/keycloak/main/docs/documentation/server_admin/topics/clients/oidc/proc-using-a-service-account.adoc).

Never assign `realm-admin` or `manage-users` to resolve a `403` error at a business API. If a real worker genuinely requires the Admin REST API, design a separate identity with narrow admin permissions and a dedicated test suite.

## 6. Restricting Roles, Scopes, and Audience

### 6.1. Disallowing All Roles in Tokens

Open Client scopes of `catalog-sync-lab`, select its dedicated scope, and navigate to the Scope tab. If your version shows Full Scope Allowed, set it to Off. Never toggle this catch-all switch on just to make roles appear faster in tokens.

In this lab, import permissions are gated through the optional client scope created next. Do not add other roles to the dedicated scope or default scopes for convenience. Audit default roles and composite roles that could affect actual tokens.

Roles assigned to the service account form one set; role scope mappings form the issuable set:

```text
Roles in token = service account's roles
                 intersected with roles allowed in applied scopes
                 then emitted as claims by mappers
```

A role scope mapping never grants a role to a service account. Conversely, a role assigned to a service account will not appear in the token when excluded by scope restrictions.

### 6.2. Creating a Client Scope for the Import Operation

Create OIDC scope `catalog-api.import` and configure:

1. Enable Include in token scope so the API sees the scope name in the `scope` claim.
2. Under Scope, add role scope mapping `catalog-api / catalog-import`.
3. Under Mappers, add an Audience mapper with Included Client Audience set to `catalog-api`.
4. Enable adding audience to the access token; no need to include it in ID tokens.
5. Assign `catalog-api.import` to `catalog-sync-lab` as Optional.

The client must send `scope=catalog-api.import` when requesting tokens. Simply creating a scope in the realm does not make it available to every client.

Audit inherited role mappers: under standard configuration, the `roles` client scope places client roles under `resource_access`. You may retain standard mappers if they produce the exact contract without unintended roles. Never edit realm-wide shared scopes just to fix a single lab test.

### 6.3. Configuring the Managed Tenant

In `catalog-sync-lab`'s dedicated scope, add a Hardcoded claim mapper:

| Option | Value |
| --- | --- |
| Token Claim Name | `tenant_id` |
| Claim Value | `tenant-a` |
| Claim JSON Type | String |
| Add to access token | On |
| Add to ID token | Off |

This is a lab decision for a client operating strictly within one tenant. Workload operators must not be permitted to edit mappers or client settings arbitrarily to switch tenants. The API must still cross-check the tenant of requested data or operations; a claim does not automatically isolate databases.

### 6.4. Audience Must Identify the Receiving API

`catalog-sync-lab` is the calling client; `catalog-api` is the receiving API. `azp` indicates which client received the token in this Keycloak flow; never use it instead of `aud`.

Keycloak offers both an explicit Audience mapper and Audience Resolve inferred from client roles. This lab uses an explicit audience to keep the contract transparent; if an auto-resolving mapper remains inherited, verify it does not append unexpected APIs. Guidance on audience scoping and service-side verification is in the [Keycloak audience documentation](https://raw.githubusercontent.com/keycloak/keycloak/main/docs/documentation/server_admin/topics/clients/oidc/con-audience.adoc).

Never resolve an audience mismatch by disabling audience checks at the API or stuffing every API into one token.

## 7. Requesting an Access Token from the Token Endpoint

### 7.1. Protocol Request

Send an HTTPS POST to the realm's token endpoint. Using client secret via HTTP Basic, the request looks like:

```http
POST /realms/m2m-lab/protocol/openid-connect/token HTTP/1.1
Host: sso.example.test
Authorization: Basic {VALUE_COMPUTED_BY_CLIENT_LIBRARY}
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=client_credentials&scope=catalog-api.import
```

Bracketed text indicates a placeholder, not literal input. Use an OAuth or HTTP library handling client authentication encoding properly; never concatenate credentials into URLs.

HTTP Basic uses Base64 encoding, not encryption to hide secrets. TLS protects credentials in transit. Never disable certificate validation to work around connection errors.

Do not send multiple client authentication methods simultaneously in the same request. If an implementation passes client secret in the request body per supported configuration, still protect request bodies from access logs, tracing, and debug dumps; moving a secret's location does not make it less sensitive.

### 7.2. Sample Response

```json
{
  "access_token": "{ABBREVIATED_ACCESS_TOKEN}",
  "token_type": "Bearer",
  "expires_in": 300,
  "scope": "catalog-api.import"
}
```

`300` is an illustrative lifespan for the lab, not a mandatory Keycloak default. Inspect actual values and configured client/realm limits.

In default Client Credentials behavior described by Keycloak, no user session is created and no refresh token is returned. Workers obtain a fresh access token via client authentication when needed; do not build logic requiring refresh tokens or expect user-session screens to track all M2M activity.

This grant does not require `openid` to obtain a user-login ID token. The lab needs only an access token to call the API.

### 7.3. Verifying Payload Against Contract

The following synthetic payload illustrates expected claims, not a full token:

```json
{
  "iss": "https://sso.example.test/realms/m2m-lab",
  "sub": "opaque-service-account-identifier",
  "aud": "catalog-api",
  "azp": "catalog-sync-lab",
  "scope": "catalog-api.import",
  "tenant_id": "tenant-a",
  "resource_access": {
    "catalog-api": {
      "roles": ["catalog-import"]
    }
  }
}
```

`sub` is the system-issued service account subject identifier, not necessarily equal to the client ID. Do not rely on `service-account-` prefixed usernames as a durable identifier across all versions and token profiles.

Decoding the payload is strictly for observation. The API must verify signature, issuer, audience, and lifetime before reading claims. Never paste real tokens into online decoding sites or store them in lab logs.

## 8. Calling the API with the Access Token

Import job creation request:

```http
POST /internal/catalog/imports HTTP/1.1
Host: catalog.example.test
Authorization: Bearer {ACCESS_TOKEN}
Content-Type: application/json
Idempotency-Key: lab-import-run-001

{
  "tenant_id": "tenant-a",
  "source_batch": "synthetic-batch-001",
  "courses": [
    {
      "external_id": "course-lab-001",
      "title": "Test Course"
    }
  ]
}
```

Pass the bearer token in the `Authorization` header; never place it in query strings or shared URLs. Usage and protection of bearer tokens are covered in [RFC 6750](https://www.rfc-editor.org/rfc/rfc6750.html#section-2.1).

`Idempotency-Key` is an illustrative contract header for the lab API. The API must actually implement idempotency semantics if safe retries are tested; merely sending a header does not automatically prevent duplicate writes.

On the API side, verification order can be expressed as pseudocode:

```text
claims = accessTokenVerifier.verify(
    bearerToken,
    expectedIssuer,
    trustedKeySource,
    allowedAlgorithms,
    expectedAudience = "catalog-api"
)

require claims.azp in allowedMachineClients
require "catalog-api.import" in parseScopeSet(claims.scope)
require "catalog-import" in claims.resource_access["catalog-api"].roles
require claims.tenant_id == "tenant-a"
require request.tenant_id == claims.tenant_id

checkImportPayload(request)
createOrReturnIdempotentImportJob(claims, request)
```

The allowed-machine-clients list is a policy specific to this lab's M2M endpoint. It complements audience and roles, preventing the endpoint from accepting arbitrary user tokens holding similar claims. If a product authorizes multiple calling machines, manage allowlists or identity policies centrally rather than hardcoding across files.

The API must still validate input payloads, size bounds, data source permissions, and affected resources. A machine token does not make machine-sent payloads automatically trustworthy.

## 9. Managing Credentials and Tokens in the Worker

### 9.1. Two Secrets with Different Lifecycles

| Object | Role | Protection |
| --- | --- | --- |
| Client secret or private key | Proves identity at token endpoint | Secret vault, narrow read ACLs, scheduled and incident rotation |
| Access token | Grants API access during lifespan | Memory-only storage, scoped audience/permissions, excluded from logs |

Never store client secrets in source repositories, container images, shared config files, or documentation examples. Environment variables can deliver runtime secrets, but you must still evaluate environment read permissions, crash dumps, and observability tools.

Grant secret read access only to workloads that require it. If multiple independent services share one secret, a compromise in one forces rotating all of them and obscures accountability. Draw client boundaries around real privilege and operational scopes.

### 9.2. Bounded Token Caching

Do not fetch a new token before every request when a valid token for the exact scope remains usable. Neither should you cache tokens indefinitely or reuse one token across different tenants and APIs.

Token provider pseudocode:

```text
getToken(clientIdentity, requestedScopeSet, targetApi):
    key = normalize(clientIdentity, requestedScopeSet, targetApi)

    if cachedToken[key] has sufficient remaining lifetime:
        return cachedToken[key]

    execute single-flight for key:
        re-check cache after acquiring execution slot
        authenticate client and request new token
        validate token_type, expires_in, and required response fields
        compute early-refresh time ahead of expiration by safety margin
        store token in memory under key
        return token
```

The early-refresh margin must fit token lifespan, latency, and clock skew; never pick a margin larger than the token's entire lifetime. Across multiple replicas, add jitter to prevent synchronized token-request spikes.

Single-flight prevents concurrent requests from triggering a storm of token requests. Cache keys must isolate client, scope set, and target API; never return a broad-scoped token from another transaction merely because it is unexpired.

### 9.3. Error Handling and Retries

| Error or Observation | Handling |
| --- | --- |
| Token endpoint rejects client as invalid | Check client ID, secret, auth method, client enabled state, and realm; stop unbounded retries |
| Scope not granted as expected | Check assigned scopes and effective roles; do not broaden permissions automatically |
| Network or transient error | Bounded retries with backoff and jitter per policy |
| API rejects token as expired or invalid | Evict cached token and attempt bounded re-fetch if contract allows |
| API denies due to missing permissions | Do not hammer identical request; surface config or business error |
| Token endpoint unavailable | Valid cached tokens remain usable strictly within contract; halt protected calls once expired |

Never fall back to a backup admin account when a service account fails. Never bypass API authentication just to keep a job running.

If a write request might have succeeded before a connection dropped, acquiring a fresh token and resending can cause duplicate side effects. Token retries and business retries are distinct concerns; APIs need idempotency or reconciliation mechanisms.

## 10. Testing Least Privilege and Denial Cases

After every configuration change, obtain a new token. Already-issued JWTs do not change claims when you unassign roles or edit mappers.

| ID | Scenario | Required Outcome |
| --- | --- | --- |
| M01 | Valid credentials, import scope requested | Receive access token matching contract |
| M02 | Wrong secret | Receive no usable token |
| M03 | No client authentication | Receive no service account token |
| M04 | Valid token and tenant A payload | Creates import job for right tenant |
| M05 | Use same token to delete a course | Denied and course is untouched |
| M06 | Change tenant in body to tenant B | Denied; no job created for B |
| M07 | Validly signed token for different audience | API rejects |
| M08 | Remove role from service account, obtain new token | Import operation fails |
| M09 | Restore role, remove role scope mapping, obtain new token | Role no longer issued; API denies operation |
| M10 | Omit optional import scope in request | Does not receive lab contract import permission |
| M11 | Expired token or tampered signature | API rejects |
| M12 | Client disabled | Cannot obtain new tokens with that client |
| M13 | User token outside M2M client allowlist | Internal endpoint denies per policy |
| M14 | Credential rotation | New credential works; old credential rejected past cutover milestone |
| M15 | Concurrent requests near token expiration | No abnormal burst of token requests |
| M16 | Retry with identical import idempotency key | Creates no duplicate import side effects |

M08 and M09 verify two distinct permission sets. Testing only one fails to prove understanding of assigned roles versus issuable roles.

For M07, obtain a validly signed token intended for another test audience. Simply modifying the `aud` string inside an existing token invalidates its signature and fails to prove the API actually checks audience.

M10 does not require the token endpoint to return a specific error code. What must be proven is that import privileges are absent without the contract's required scope.

M12 tests new token issuance. Tokens issued before the client was disabled may still be accepted by locally verifying APIs until expiration absent extra controls; test separately and document that limit.

## 11. Planned Credential Rotation

A secret rotation plan requires explicit cutover milestones:

1. Inventory everywhere the credential is used and how runtime updates occur.
2. Check your Keycloak version's rotation capabilities and actual overlap window.
3. Generate the new credential per chosen workflow.
4. Push the new credential into the secret store and roll out to workloads.
5. Verify every workload acquires tokens with the new credential.
6. Invalidate or expire the old credential at the scheduled cutover.
7. Prove the old credential can no longer acquire new tokens.
8. Purge old copies across deployment systems and record redacted results.

Do not assume clicking Regenerate always provides two concurrently valid secrets with overlap. Behavior depends on rotation settings and release. If verified overlap is unavailable, schedule a maintenance cutover or plan a client-swap migration; never promise zero downtime without rehearsing it.

If migrating via a new client, update API allowlists, roles, scopes, and tenant policies before cutover. Then retire the old client so two parallel access paths do not linger indefinitely.

Rotating a client secret stops holders of the old secret from minting new tokens once the old secret is rejected. It does not magically purge already-issued access tokens at APIs. During suspected compromise, address live tokens via your revocation architecture and consumer capabilities.

## 12. Advanced: Asymmetric Key Client Authentication

Client secrets suit the baseline lab, yet introduce a shared secret between the client and verifier. For higher assurance, systems can authenticate clients using JWTs signed by private keys as supported.

In that model, the workload holds a private key, and Keycloak verifies the client assertion via a registered public key or controlled key source. The assertion authenticates the client to the token endpoint, whereas the access token is sent to the API. The two tokens have different purposes and rules.

JWT client authentication is defined in [RFC 7523](https://www.rfc-editor.org/rfc/rfc7523.html#section-2.2). Using assertions does not alter the grant choice: the lab transaction remains `grant_type=client_credentials` and does not turn into a user delegation grant.

If choosing this method, test signatures, client ID, assertion audience matching token endpoint configuration, short lifetimes, replay protection per platform capabilities, and key rotation. Never bake private keys into images or commit them to repos merely because they are no longer called client secrets.

Likewise, stronger client authentication does not bind the resulting bearer access token to the key-holding machine. If sender-constrained access tokens are required, design an appropriate token-binding mechanism and verify support on both Keycloak and APIs; that is a separate protection layer.

## 13. Observability and Troubleshooting M2M Flows

### 13.1. Essential Signals

Collect at minimum:

- Token request success rate and latency per client, without logging credentials.
- Client authentication failures, permission config updates, and authorized credential changes.
- API denial rates broken down by reason: token, audience, scope, role, and tenant.
- Worker cache hit rates, token fetches, and retry counts.
- Import job outcomes with correlation ID, machine subject, and verified tenant.

Never use tokens, secrets, or sensitive business payloads as metric labels. For machine identities, events matter by client, workload, and deployment rollout; do not expect human MFA or browser login sessions to explain M2M traffic.

### 13.2. Quick Diagnostic Table

| Observation | Checkpoints |
| --- | --- |
| Client cannot obtain token | Right realm, client auth enabled, service account enabled, credentials, and auth method |
| Gets token but lacks role | Service Account Roles, role scope mappings, actually applied scopes, and role mapper |
| Missing audience | Audience mapper, whether optional scope was requested, and inherited mappers |
| API returns 401 | Signature, issuer, audience, timestamps, key source, and token type |
| API returns 403 | Scope, client role, allowed machine identities, and resource conditions |
| Only one replica fails post-rotation | Secret version on that replica, reload mechanism, and token cache |
| Spike in token requests | Cache key, token expiry, single-flight, jitter, and retries |
| Duplicate jobs after network glitch | Idempotency contract and prior request state before retry |

These are investigation categories, not rigid HTTP status rules for every API. Document your system's error contract so operations does not confuse permission errors with availability outages.

When secret compromise is suspected, identify the client and secret stores, halt new token issuance within the needed scope, rotate credentials, audit prior access, and assess unexpired tokens. Never rotate a secret alone and assume all prior access has ended.

## 14. Deliverables and Completion Criteria

Your submission should include the permission table, client and role inventory, scope assignments, audience configuration, credential storage mechanism, and test matrix results. Store synthetic or redacted payloads alongside configuration versions; never commit secrets or real bearer tokens to shared documentation.

Specify explicitly what ran end-to-end: token issuance only, API calls, tenant checks, credential rotation, or retry checks. A token carrying the right role does not by itself prove the API enforces that role.

The lab is complete when `catalog-sync-lab` can import data into the right tenant under its own identity, all out-of-scope actions are denied, credentials can be rotated per plan, and the worker manages token lifecycles without human passwords or shared admin accounts.