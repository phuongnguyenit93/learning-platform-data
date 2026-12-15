# Enabling the Client Credentials Flow

The Client Credentials Flow allows a service to obtain an access token using its own identity, without an interactive user logging in. In Keycloak, this model is typically implemented using an OpenID Connect client with client authentication enabled and a service account enabled.

For example, an inventory synchronization job needs to call the inventory API every night. The job should not use an employee's account or store that person's login password. It has its own client, is granted the exact permissions required, authenticates with Keycloak, and then uses the access token to call the API.

This lesson focuses on how to enable that capability, the conditions for obtaining a token, and how to confirm that the token grants only the intended permissions. The content applies to services, background jobs, and automated systems, independent of programming language.

## 1. Understanding the Principal in the Client Credentials Flow

Basic flow:

```mermaid
sequenceDiagram
    participant W as Service or background job
    participant K as Keycloak token endpoint
    participant A as Protected API
    W->>K: grant_type=client_credentials and client authentication
    K->>K: Verify client, capability, and service account permissions
    K-->>W: Access token
    W->>A: Authorization: Bearer access_token
    A->>A: Validate token and operation permissions
    A-->>W: Result or access denied
```

The identity inside the token is a machine/service identity under the service account model, not the identity of a person who just used a UI.

Distinguishing from other flows:

| Need | Appropriate Model to Evaluate |
|---|---|
| Service performs a task using its own permissions | Client Credentials Flow |
| User logs into an application | Interactive login flow, typically Authorization Code with appropriate safeguards |
| Service needs to act under a user's identity/permissions | Purpose-built identity propagation or delegation model; do not substitute with client credentials |
| Browser application unable to keep secrets | Do not embed a client secret to imitate a confidential client |

An API receiving a service account token must not record in its audit log that an employee performed the action unless backed by appropriate evidence and delegation design.

## 2. Three Components That Must Be Configured Separately

For a job to call an API successfully, three groups of conditions must be met:

1. **The client is permitted to obtain tokens under this grant.** This is a client capability in Keycloak.
2. **The client can prove its identity.** For example, via a client secret or another configured, supported client authentication method.
3. **The token carries appropriate permissions and scope, and the API enforces them.** Service account roles, role scopes, audience, and API policies must align.

Enabling the capability does not automatically grant business permissions. Successfully obtaining a token also does not prove the API will accept the token or allow all operations.

## 3. Sample Configuration and Ownership

Using an example:

| Component | Illustrative Value |
|---|---|
| Realm | `automation` |
| Job's client | `inventory-sync-worker` |
| Target API | `inventory-api` |
| Permitted client role | `stock-read` |
| Disallowed operations | Writing inventory or administering the realm |
| Token endpoint | `https://sso.example.org/realms/automation/protocol/openid-connect/token` |

The job's client and the client representing the API have distinct responsibilities:

- `inventory-sync-worker` requests tokens and holds machine credentials.
- `inventory-api` receives tokens and checks permissions against the API.

There is no need to share one client across all jobs calling the same API. Each separate workload can have its own identity, permissions, owner, and credential lifecycle.

## 4. Enabling Client Authentication and Service Accounts Roles

In the Keycloak Admin Console, select the correct realm and create or open an **OpenID Connect** client.

Common UI steps:

1. Set the Client ID, such as `inventory-sync-worker`.
2. Enable **Client authentication** so the client must authenticate with Keycloak.
3. Enable the **Service accounts roles** capability for the client.
4. Save the configuration.
5. Verify that the credentials section and the service account role management section are available.

Some older versions represent a confidential client with the **Access Type = confidential** option. Do not look for an old label and conclude the feature is missing in the new UI; what must be verified is that the client authenticates and the service account is enabled.

### Other Capabilities Do Not Replace Client Credentials

| Setting | Meaning | Sufficient to Enable Client Credentials? |
|---|---|---|
| Client authentication | Allows/requires the client to prove identity via the configured method | Not sufficient unless service account is also enabled |
| Service accounts roles | Enables the service account model for the client | Must be paired with valid client authentication |
| Standard Flow | Relates to the Authorization Code flow | Does not replace service account |
| Direct Access Grants | Relates to flows using user credentials | Not client credentials |
| Implicit Flow | Another login flow | Not needed to implement machine jobs under this model |

If a client serves only a machine workload, enable only the capabilities required by that workload. There is no need to open user flows for a job to request tokens via client credentials.

Redirect URIs are also not used to receive the result of this grant: tokens are returned directly to the client via the token endpoint, not through a browser.

## 5. Choosing a Client Authentication Method

The simple example in this lesson uses a client secret. This is client authentication material and must be protected as a machine credential.

Keycloak may support other methods depending on version and configuration, such as authentication via a client-signed JWT or an appropriate certificate mechanism. Not every method shares the same deployment requirements or the same level of access token binding.

Separate two concepts:

- How the client authenticates to the token endpoint.
- How the API verifies the access token issued afterward.

The API does not need to know the worker's client secret to verify a JWT signature issued by Keycloak. It uses the public key or verification mechanism appropriate for the issuer. If the API uses introspection, the identity and permissions to access introspection must also be designed separately.

For a client secret:

- Retrieve the secret from the credentials configuration of the correct client under authorized administrative privileges.
- Deliver it to the workload via a secret management system or controlled deployment mechanism.
- Do not embed it in source code, browser application bundles, or applications distributed to users as a secret that can be kept confidential.
- Establish an owner, rotation schedule, and revocation procedure before production use.

## 6. Assigning Roles to the Service Account

Keycloak creates/manages the service account identity bound to the client. Its display name often takes a form related to `service-account-<client-id>`, but that display name should not be used in place of client identifiers or configuration.

In the service account's roles section, assign the required permissions. For this example:

```text
Service account of inventory-sync-worker
  is assigned client role:
    inventory-api:stock-read
```

Do not assign realm administration roles to resolve a missing inventory read permission error. Administrative permissions and business permissions are two separate scopes.

### 6.1. Assigned Roles vs. Roles Appearing in the Token

Actual roles in the token depend on both:

- Roles assigned to the service account, including applied inheritance relationships.
- Effective role scope mappings of the client and client scopes.
- Settings such as Full Scope Allowed and role-issuing mappers.

You can think of it as:

```text
Service account roles
        ∩
Role scope permitted for the client to include in tokens
        ↓
Roles that may be issued per effective mappers/configuration
```

If Full Scope Allowed is enabled, the scope may be broader than a design restricted via role scope mappings. Even so, this setting does not create roles that the service account does not already have.

An easily controlled configuration for a narrowly scoped workload explicitly defines the service account's roles and the scope of roles included in the token. Inspect the actual token after saving changes.

### 6.2. The Scope Parameter Is Not a Self-Granting Switch

A client cannot receive an unauthorized role simply by sending:

```text
scope=stock-admin
```

OAuth scopes, Keycloak client scopes, and business roles are related concepts, not identical ones. An optional client scope may need to be requested when asking for a token, but the scope name itself does not replace permission configuration.

## 7. Configuring Audience for the API

A token validly signed by Keycloak is not necessarily issued for `inventory-api`. The API needs to verify the audience according to its token contract.

Therefore, define how the target audience is placed into the token—such as a properly configured audience mapper/client scope, or a role-based audience resolution mechanism once designed and verified.

Do not assume the requester's `client_id` automatically serves as the audience for every API called. Nor should `azp` arbitrarily substitute for `aud`:

- `azp`, when present in the token per configuration, typically helps identify the authorized/issued client in that context.
- `aud` indicates the intended recipient the token is meant for under the token contract.

The API should check the exact information it requires, rather than searching for a Client ID anywhere in the payload.

## 8. Requesting an Access Token from the Token Endpoint

The request has the form:

```http
POST /realms/automation/protocol/openid-connect/token HTTP/1.1
Host: sso.example.org
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&client_id=inventory-sync-worker&client_secret=<credential>
```

This is an illustrative representation. Fields must be properly form-encoded and sent over HTTPS. The secret belongs in the body or another supported client authentication mechanism, not in the URL query string.

Keycloak may accept methods such as HTTP Basic or a secret in the body depending on configuration and supported authentication methods. Choose one consistent method and use an OAuth or HTTP library that handles encoding properly, rather than manually concatenating credential strings that may contain special characters.

### PowerShell Example Using Runtime-Provisioned Credentials

The following example uses the secret in the form body to illustrate the call path. Environment variables must be provided beforehand by the deployment system; do not fill real secrets into code stored in a repository.

```powershell
$tokenEndpoint = 'https://sso.example.org/realms/automation/protocol/openid-connect/token'

if ([string]::IsNullOrWhiteSpace($env:KC_CLIENT_ID) -or
    [string]::IsNullOrWhiteSpace($env:KC_CLIENT_SECRET)) {
    throw 'Missing client credentials'
}

$tokenResult = Invoke-RestMethod `
    -Method Post `
    -Uri $tokenEndpoint `
    -ContentType 'application/x-www-form-urlencoded' `
    -Body @{
        grant_type    = 'client_credentials'
        client_id     = $env:KC_CLIENT_ID
        client_secret = $env:KC_CLIENT_SECRET
    }

$tokenResult | Select-Object token_type, expires_in
```

Do not print the entire `$tokenResult` to logs because it contains the access token. In production code, OAuth libraries and secret vault integrations can manage credential provisioning, token retrieval, and sensitive data masking more consistently.

This is a request template, not a command already executed against a live system.

## 9. Reading the Token Response for Its Intended Purpose

An illustrative response:

```json
{
  "access_token": "<access-token>",
  "expires_in": 300,
  "token_type": "Bearer"
}
```

The lifetime value is only an example; use the value returned by the actual configuration rather than hard-coding an assumed duration.

With client credentials, typically only the access token is needed. Do not build a user login flow based on a service account or assume an ID token must be present. Keycloak typically does not return a refresh token for client credentials under default configuration; optional capabilities in some versions should not become client assumptions.

The straightforward model is for the workload to request a new token when the current one is close to expiring, using the configured client authentication method. If a separate refresh mechanism is used, its policy must be clearly defined and deployment support verified.

### Payload for Verifying Configuration

If the access token is a JWT, the payload may contain fields such as:

```json
{
  "iss": "https://sso.example.org/realms/automation",
  "sub": "<service-account-subject>",
  "aud": "inventory-api",
  "azp": "inventory-sync-worker",
  "exp": 1796000000,
  "resource_access": {
    "inventory-api": {
      "roles": ["stock-read"]
    }
  }
}
```

This is an illustrative payload, not a valid token. Specific claims depend on mappers and configuration; `aud` may also be represented as an array when multiple audiences exist.

Base64-decoding to inspect the payload only aids diagnostics. The API must verify the signature or check the token with an appropriate trust mechanism, along with issuer, audience, timestamps, and permissions.

## 10. Calling the API and Confirming Permissions

Once you have the token:

```powershell
$apiResult = Invoke-RestMethod `
    -Method Get `
    -Uri 'https://inventory.example.org/api/stock' `
    -Headers @{
        Authorization = 'Bearer ' + $tokenResult.access_token
    }
```

The API must enforce at least the chosen authentication/authorization contract:

- The token was issued by an allowed issuer.
- The token signature or status is valid per the mechanism used.
- The token is within its accepted validity window.
- The audience matches the API.
- The required roles/scopes for the specific operation are present.

Both directions should be tested:

```text
GET /api/stock
  → succeeds with stock-read

POST /api/stock-adjustments
  → rejected if lacking corresponding write permission
```

Successfully obtaining a token while the API returns an error does not mean you should grant all roles. Distinguish token authentication errors from insufficient permission errors. Many APIs use 401 for authentication issues and 403 for insufficient permissions, but you should read the API contract and logs rather than inferring solely from HTTP status codes.

## 11. Managing Tokens in the Workload

A workload does not need to request a token for every HTTP request if the current token is still valid and policy permits reuse. Common management practices include:

1. Keeping the token in the workload's memory.
2. Using `expires_in` or verified validity information to calculate when to request a new token.
3. Refreshing ahead of expiration by an appropriate margin to handle latency.
4. Preventing multiple threads from requesting tokens concurrently and causing load spikes.
5. Distinguishing permanent credential errors from transient connection errors; applying bounded retries for appropriate failures.

Do not persist access tokens long-term in logs or a shared file merely to avoid calling the token endpoint. A bearer token can be used by whoever holds it within its accepted scope.

Nor should you assume that authenticating the client with a stronger mechanism automatically makes every access token key-bound. Token binding, if present, must be configured and verified separately.

## 12. Common Errors When Enabling the Flow

| Symptom | Priority Check |
|---|---|
| `invalid_client` or client authentication failure | Correct realm, Client ID, credentials, authentication method, and client status |
| Client not allowed to use grant | Are client authentication and service account capability enabled/saved? |
| Encoding or request error | Form Content-Type, correct `grant_type`, properly encoded body |
| Has token but missing roles | Service account roles, role scope mappings, client scopes, and mappers |
| Has roles but wrong audience | Audience mapper/client scope or designed audience mechanism |
| API still rejects | Issuer, signature, audience, timestamps, and operation permissions |
| Some instances fail after secret rotation | Credentials not rolled out uniformly to instances or configuration still cached |
| User password required to get token | Confusing client credentials with user credential flows |

Specific error codes and detail messages may vary by configuration or version. Use them to pinpoint the error layer, not to conclude that broader flows or wider permissions must be opened.

## 13. Pre-Production Verification Matrix

The table below is a test plan, not executed test results:

| Case | Outcome to Verify |
|---|---|
| Correct client, valid credentials, enabled capabilities | Access token obtained |
| Wrong credentials | No token issued |
| Client or service account capability disallowed | No token issued under this grant |
| Read permission only | Read API succeeds, write operation rejected |
| Token not intended for the API | API rejects per audience check |
| Expired token | API rejects, workload requests a new token per design |
| Required optional client scope not requested | Token/scope accurately reflects configuration, no unrequested permissions appear |
| Role revoked | New token lacks permission; existing tokens evaluated per validity/revocation mechanism |
| Credentials rotated | Instances use new credentials and stop using old credentials as planned |
| Client disabled | Cannot obtain new tokens; already-issued tokens evaluated separately |

In particular, rotating a secret or disabling a client does not make an already-issued bearer JWT disappear from an API that only validates locally. Appropriate lifetime policies and revocation mechanisms are needed if rapid access termination is required.

## 14. A Complete Configuration Needs an Owner

Before considering a workload ready, document:

```text
Workload: inventory-sync-worker
Owner: designated business operations team
Realm: automation
Grant: client_credentials
Client authentication method: agreed upon
Role: inventory-api:stock-read
Audience: inventory-api
Credential provisioning: deployment secret management system
Token renewal: ahead of expiration per policy
Revocation: credential/client + permissions + token handling as required
Evidence: read API succeeds, write API rejected
```

Enabling the Client Credentials Flow is the step that opens the ability to receive tokens for a machine identity. Correct operational results also require protected client authentication, least-privilege service accounts, appropriate token audiences, and full enforcement of that contract by the API.
