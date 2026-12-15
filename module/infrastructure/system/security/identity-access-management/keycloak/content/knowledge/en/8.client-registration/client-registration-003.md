# Client ID, Client Secret, and Internal Identifier

In Keycloak, a client can simultaneously have a display name, a Client ID, an internal identifier, and credentials such as a client secret. These values serve different purposes. Confusing them often causes login failures, incorrect Admin REST API calls, or secrets leaking into browsers and source repositories.

The core distinction is:

- **Client ID** indicates which application is participating in the protocol.
- **Client secret** is a credential for an eligible client to prove its identity.
- **Internal identifier** helps Keycloak and administrative tools point to the exact client object.

An identifier does not become authentication proof just because it is hard to guess. Conversely, a secret must be protected throughout the credential lifecycle, even when the client name is completely public.

## 1. Quick Comparison Table

| Value | Illustrative Example | Common Usage | Is It a Secret? |
|---|---|---|---|
| Client ID | `finance-web` | `client_id` parameter, application configuration, protocol contract | Not a credential |
| Display name | `Finance Portal` | Admin UI or related UI | Not a credential |
| Client secret | A value provided by the credential management system | Authenticate confidential client per configured method | Yes |
| Client internal ID | `7b59b1a0-2b5c-4bc2-9d43-5d9cf8e6a012` | Admin REST API paths and administrative references | Does not replace secret |

Example of a client representation with many fields omitted:

```json
{
  "id": "7b59b1a0-2b5c-4bc2-9d43-5d9cf8e6a012",
  "clientId": "finance-web",
  "name": "Finance Portal",
  "protocol": "openid-connect",
  "enabled": true
}
```

Here:

```text
id        -> internal administrative object
clientId  -> name identifying client in protocol/configuration
name      -> human-readable name
```

Other responses and configuration files may carry additional sensitive information. Do not dump the full client representation to logs simply because the abbreviated example above contains no secret.

## 2. Client ID Is a Protocol Identifier

With OIDC, the client sends `client_id` so Keycloak can determine which application configuration is requesting login or tokens.

Example of a partial authorization request:

```text
client_id=finance-web
response_type=code
scope=openid
```

A complete request also needs a redirect URI, flow protection parameters, and other values per configuration. The Client ID only selects the application; it does not prove the sender of the request actually owns that application.

### Uniqueness Scope

Client IDs are managed at the realm scope. Two different realms can have the same Client ID `finance-web` yet represent two distinct objects.

Therefore, an actual configuration must specify at least:

```text
issuer/realm + client_id
```

Do not just write `client_id=finance-web` and let the application guess the realm from a username or untrusted data. For multi-tenant platforms, picking the wrong issuer can lead to mixing up identity and permission boundaries.

### Client ID Is Visible on the User Side

In a browser login flow, the Client ID typically appears in the request to the authorization endpoint. Therefore, do not design security around the assumption that outsiders do not know the Client ID.

A long or random name can be used if there is an operational reason, but unpredictability does not replace client authentication, redirect URI checks, PKCE, or token verification.

### Naming Conventions

A good name should be stable, have an owner, and reflect the application's role:

```text
finance-web
billing-api
billing-worker
support-portal
```

Avoid using display names as protocol identifiers or stuffing secrets into the name:

```text
Latest Finance Portal
finance-web-secret-...
my-temporary-client
```

Conventions like lowercase ASCII and hyphens help reduce mistakes, but they are organizational conventions, not security guarantees. Environment names should only be added when aligned with the deployment model; if environments are already separated by realms or distinct systems, keep configurations clear and consistent.

## 3. Client Secret Is a Client Credential

A client secret is a shared secret used in the corresponding client authentication method. It helps a secret-capable client prove its identity to Keycloak, such as when calling the token endpoint.

A client secret is not:

- A user's password.
- An access token or refresh token.
- The realm's token signing key.
- The client's internal identifier.
- Proof that the client is allowed to do everything.

Successful client authentication only answers the question "is this the client registered under that method?". Keycloak must also verify enabled flows, the authorization code or corresponding grant, subject permissions, scopes, and other policies.

### Confidential Client vs. Public Client

| Environment Type | Secret-Keeping Capability | Approach |
|---|---|---|
| Organization-operated backend | Can protect secret via appropriate server mechanisms | Can use confidential client and chosen auth method |
| Machine process running on managed infrastructure | Can use secrets store or machine credentials | Use machine identity, least privilege |
| App running entirely in browser | Cannot keep static secret from user | Public client, use appropriate flow protections such as Authorization Code with PKCE |
| Native app distributed to user devices | Cannot treat shared embedded secret as secure | Design public client per platform and appropriate flow |

Keycloak UI versions may represent this via Client authentication on/off or other configuration terms. Check the actual authentication method selected, not just whether a secret field appears.

A `.env` file bundled into frontend code is not a secrets store. Obfuscated code, compiled mobile apps, or secrets masked in the UI also do not turn a value into a secret that a public client can reliably protect.

If a system has both a frontend and a backend, you must determine where tokens are actually exchanged and credentials are held. Do not pass the backend's secret to the browser just to reuse configuration conveniently.

### Not Every Client Uses a Shared Secret

A confidential client may use another supported and appropriately configured authentication method, such as an asymmetric key-based mechanism. In that case, you must properly manage the private key, public key, and related algorithms rather than continuing to assume every client has a secret string.

The method choice must fit the version, client library, and operational requirements. Do not change the method in Keycloak without preparing the application side.

## 4. Usage Example at the Token Endpoint

Suppose backend `finance-web` uses Authorization Code and client secret authentication. A token request may look like:

```http
POST /realms/workforce/protocol/openid-connect/token
Authorization: Basic <value generated by OAuth library from client credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&code=<authorization-code>&redirect_uri=<encoded-redirect-uri>&code_verifier=<pkce-verifier>
```

The library must use the right Client ID and secret, while encoding them per the configured OAuth method. Do not manually concatenate strings without handling special characters and assume every secret works.

In the example:

- Client ID is used to identify `finance-web` in the client authentication step.
- Secret proves authorization to use the client's credentials.
- Authorization code links to the flow's grant result.
- Redirect URI and PKCE are checked per corresponding conditions.

A valid secret does not make an expired authorization code valid again. Nor does a valid secret allow using a code issued to a different client.

With client credentials, the client also needs to be configured for the flow and appropriate service account. A secret does not automatically assign roles to a service account or open all scopes.

Do not pass secrets in URL queries for authentication. URLs easily appear in history, logs, observability systems, and referrer information. Use the method agreed upon by server and client, over a secure connection, with tooling that does not log credentials.

## 5. Internal Identifier Used for Administration

Keycloak typically assigns an internal ID to the client object. In the Admin REST API, many paths require this ID rather than the Client ID.

For example:

```http
GET /admin/realms/workforce/clients/{client-internal-id}
Authorization: Bearer <admin-access-token>
```

If `{client-internal-id}` is replaced by `finance-web` when the API expects the internal ID, the request may fail to find the object. This does not prove the client does not exist.

### Looking Up the ID from the Client ID

You can query the client list by Client ID:

```http
GET /admin/realms/workforce/clients?clientId=finance-web
Authorization: Bearer <admin-access-token>
```

Administrative tooling should parse the response, verify the exact `clientId`, and extract the `id` field. Do not blindly pick the first element without verifying the query result.

Abbreviated result example:

```json
[
  {
    "id": "7b59b1a0-2b5c-4bc2-9d43-5d9cf8e6a012",
    "clientId": "finance-web",
    "name": "Finance Portal"
  }
]
```

Then call the resource by its internal ID:

```http
GET /admin/realms/workforce/clients/7b59b1a0-2b5c-4bc2-9d43-5d9cf8e6a012
Authorization: Bearer <admin-access-token>
```

Query parameters must be properly encoded. If tooling lists many clients, it must handle pagination and search parameters per the endpoint used.

### Do Not Use the Internal ID Instead of Client ID in OIDC

A symmetric mistake is taking the ID from the admin URL and sending:

```text
client_id=7b59b1a0-2b5c-4bc2-9d43-5d9cf8e6a012
```

If the real Client ID is `finance-web`, this is the wrong value for the protocol. Both IDs may be strings, but they are not interchangeable.

### Do Not Assume IDs Are Identical Across Environments

Development, staging, and production may share the same Client ID while having different internal IDs. When automating, resolve within the exact realm/environment or use verified deployment data.

Do not hardcode an admin ID from a test environment into production and treat it as a shared protocol identifier.

## 6. Do Not Confuse with Identifiers Inside Tokens

An OIDC access token may contain:

```json
{
  "iss": "https://identity.example.test/realms/workforce",
  "sub": "user-lan",
  "azp": "finance-web",
  "aud": "billing-api",
  "resource_access": {
    "billing-api": {
      "roles": ["invoice.read"]
    }
  }
}
```

This payload is illustrative only, not a complete token. Specific structure depends on mapper configurations and issuance flows.

| Field | Distinction to Note |
|---|---|
| `iss` | Issuer and realm context |
| `sub` | Token subject; not by default the Client ID |
| `azp` | Client identified in the corresponding issuance flow |
| `aud` | Intended recipient of the token |
| `resource_access` | Client role namespace per mapper configuration |
| `kid` in JWT header when present | Signing key identifier, not the client's internal ID |

Do not use the client secret as the signature verification key for a JWT signed with an asymmetric algorithm like RS256. APIs must verify using the issuer's public key and metadata, along with algorithm, audience, expiration, and required conditions.

If an API calls the introspection endpoint using client credentials, that authenticates the introspection request. It is different from using a secret to verify JWT signatures locally.

## 7. SAML Also Has a Client Identifier, but Different Mechanisms

In a SAML client, the Client ID typically corresponds to the service provider's Entity ID/issuer per integration configuration. Do not mechanically apply the OIDC token endpoint semantics of `client_id` and client secret to SAML.

SAML typically requires considering elements such as:

- Service provider Entity ID.
- Assertion Consumer Service URL and related endpoints.
- Request/assertion signatures.
- Corresponding certificates and private keys.
- Assertion audience, recipient, and validity period.

A public certificate is not a client secret. A private key is a secret that must be protected. Keycloak's signing key and the service provider's key are also not the same object simply because both participate in one integration.

The internal identifier still serves client administration in Keycloak. Thus, even with SAML, protocol identifiers, administrative identifiers, and cryptographic secrets must be distinguished.

## 8. Client Registration Also Involves Other Credentials

In supported client registration flows, you may encounter initial access tokens or registration access tokens. They are not client secrets.

| Value | Typical Purpose |
|---|---|
| Initial access token | Permits performing client registration within the granted scope |
| Registration access token | Manages client registration under the corresponding registration mechanism |
| Admin access token | Performs administrative operations per the admin subject's permissions |
| Client secret | Authenticates a client via the configured shared secret method |

Do not put a registration access token into the client secret field. Do not use an admin access token as a long-lived application credential just because it can call many APIs.

Exported configuration files or registration responses may contain multiple types of sensitive data at once. Distribute each value only to the exact component that needs it and manage it according to its lifecycle.

## 9. Storing and Distributing Secrets

An application configuration can separate public data from secret references:

```yaml
identity:
  issuer: https://identity.example.test/realms/workforce
  client_id: finance-web
  client_secret_reference: secrets/production/finance-web/oauth-client
```

This is an illustrative application configuration, not a mandatory Keycloak configuration schema. The deployment component must resolve the secret reference through a managed mechanism.

Operational principles:

- Each application and environment uses appropriate credentials, avoiding sharing one secret across unrelated responsibilities.
- Only necessary workloads and operators are allowed to read the secret.
- Do not log secrets in logs, error messages, tickets, screenshots, or documentation.
- Do not commit secrets or export files containing secrets to source repositories.
- Do not let the frontend build process bundle backend secrets.
- Track credential versions and update timestamps without storing secret values in evidence.

Environment variables are a configuration delivery mechanism in some systems, not a complete protection solution on their own. Assess who can read process configurations, deployment logs, and diagnostic tools. Choosing a secrets store must go hand in hand with access controls and update procedures.

Do not share a production client secret with development to avoid reconfiguration. An incident in a less protected environment can directly impact production credentials.

## 10. Rotating Client Secrets

Rotation replaces the active secret with a new credential. This requires coordinating Keycloak and all application instances using the secret.

### Do Not Assume an Overlap Window Always Exists

The ability to keep the old secret during a transition period, expiration policies, and regeneration behavior depend on version, authentication method, and configured client policies.

Do not assume Keycloak always accepts two secrets or that the old secret will remain valid after clicking regenerate. If the system has not configured and verified an overlap mechanism, the plan must account for a coordinated cutover point.

### Rotation Procedure

1. Inventory consumers: replicas, workers, background jobs, and environments using the credential.
2. Identify the rotation mechanism and behavior of the old secret in the current configuration.
3. Generate the new credential through a controlled administrative operation.
4. Update the secrets store and consumers per plan, including caches or processes needing configuration reload.
5. Verify client authentication using the new credential.
6. Stop accepting the old credential per supported policy.
7. Verify consumers no longer depend on the old version and record completion evidence.

For shared secrets, the Admin REST API has an administrative operation to generate/regenerate at the corresponding resource, such as:

```http
POST /admin/realms/{realm}/clients/{client-internal-id}/client-secret
Authorization: Bearer <admin-access-token>
```

This is a credential-mutating operation, not a harmless status check request. Do not test-call it in diagnostic scripts and do not blindly retry without knowing whether the previous call already generated a new secret. The response may contain sensitive credentials, so it must be handled via the secrets management path, never printed to logs.

### Rotation Does Not Automatically Revoke All Issued Tokens

Changing a client secret primarily affects the client's ability to continue authenticating with that credential. Already signed access tokens do not vanish or alter their payloads automatically.

What can happen:

- New token requests using the old secret are rejected.
- Old access tokens are still accepted by APIs until expiration per deployment mechanism.
- Refresh requests from the confidential client fail if the app has not loaded the new credential.
- One replica updates successfully while another still uses the old secret, causing intermittent failures.

If rotation is due to secret exposure, evaluate tokens and sessions created during the affected window, as well as service account permissions and API actions. Rotation alone does not prove the entire incident has been resolved.

## 11. Changing Client ID and Deleting–Recreating a Client

The Client ID often becomes an integration contract. Changing it can affect:

- `client_id` configuration in applications and deployment tools.
- Claims or audiences configured by Client ID.
- Client role namespaces in tokens.
- Policies, mappers, API call configurations, and operational tools.
- Related login, logout, and session integrations.

The exact impact depends on how the system is configured and what references exist. Do not treat changing the Client ID like editing a display label.

If only the human-visible name needs changing, evaluate the display name field instead of immediately changing the Client ID. If changing the identifier is truly required, inventory consumers and plan token/session and claim contract migration.

Deleting and recreating a client with the same Client ID can generate a different internal ID and lose configurations, role mappings, or administrative bindings. Having the same name does not prove it is the same object as before.

Deployment tools can use logic such as:

```text
find client by Client ID in the right realm
verify expected object and state
if exists:
    update managed and approved fields
if not exists:
    create via registration workflow
do not delete-recreate just to avoid handling diffs
```

Do not regenerate the secret on every deployment run unless rotation is required. That operation can desynchronize consumers without adding real security value.

## 12. Diagnosing Errors by Value Type

### `invalid_client`

This error can stem from many causes: wrong realm, wrong Client ID, disabled client, mismatched authentication method, wrong secret, or rotated secret. Do not immediately conclude you just need to generate a new secret.

Verification sequence:

```text
right issuer/realm?
right protocol Client ID?
client enabled?
do authentication methods match on both sides?
is the consumer using the right credential version?
is the request properly encoded?
```

Verify secret existence and version only via safe operational metadata; never ask users to paste secrets into tickets.

### Admin API Cannot Find Client

Check the realm and whether the endpoint expects an internal ID or a Client ID. Use an administrative query to resolve it instead of guessing random ID strings.

Administrative permissions can also affect the ability to view or manipulate resources. Do not grant realm-wide permissions just to fix a lookup error before identifying the cause.

### `unauthorized_client` or Grant Errors

The client may have authenticated yet not be permitted to use the requested flow type. A valid secret does not override the configuration for Authorization Code, service accounts, or the corresponding grant.

### `invalid_grant`

The error may lie in the authorization code, redirect URI, PKCE, refresh token, or flow conditions. Do not take this as definitive proof that the client secret is wrong. Inspect logs and responses in context while avoiding leaking credentials when increasing diagnostic verbosity.

### Errors Appearing Per Replica

Check the loaded secret version, update timestamp, and configuration cache on each consumer. Differences across replicas can cause sporadic errors after rotation even when Keycloak is functioning normally.

## 13. Applied Scenario

A system has an SPA `finance-ui`, a backend `finance-backend`, and an API `billing-api`. The deployment team accidentally placed the backend's secret into the SPA's build configuration. At the same time, an administrative script used `clientId` in an endpoint expecting an internal ID.

The two errors must be handled independently:

1. The secret distributed to the browser must be assessed as a potentially compromised credential. Remove it from the frontend, rotate it following the procedure, and audit related usage.
2. The script needs to resolve `clientId` to `id` in the right realm before calling the administrative resource.

Do not fix the first error by changing the Client ID to something hard to guess. Do not fix the second error by regenerating the secret. Each value serves a different purpose.

The target model must clearly distinguish which component is a public client, which authenticates with server credentials, where tokens are exchanged, and which audience/roles the API checks. Browser configuration contains only public-safe information; secrets reside with consumers capable of protecting them.

## 14. Verifications to Complete

| Case | Result to Confirm |
|---|---|
| OIDC request uses right Client ID and right realm | Selects the right client configuration |
| Request uses internal ID instead of `client_id` | Not treated as a valid protocol identifier |
| Admin API uses Client ID where internal ID is required | Tooling detects and resolves properly |
| Someone knows Client ID without required credentials | Cannot authenticate as a confidential client |
| Frontend code and release config are inspected | Contains no server secret |
| Service account has valid secret but lacks permissions | Not granted missing business permissions |
| Rotation across multiple replicas | Consumers use new credential consistently |
| Old secret is removed | Client can no longer authenticate with the old version |
| Access tokens issued prior to rotation | Validity evaluated separately; not assumed revoked |
| Client ID changed or client recreated | Dependencies inventoried and verified |
| SAML integration | Distinguishes Entity ID, administrative ID, and keys/certificates |

Clear client management starts by asking the right question: do we need to identify the application, identify the administrative object, or prove the client's identity? When these three purposes are separated cleanly, registration, integration, rotation, and troubleshooting become far more accurate.