# Client Credentials Flow for Machine-to-Machine Communication

An invoice-sync job, queue-processing worker, or backend service calling an API typically has no user sitting in front of a browser. The Client Credentials Flow lets a workload authenticate with its own identity and receive an access token according to governed permissions.

In Keycloak, this flow is typically tied to a confidential client and its service account. **The token represents machine identity—not a logged-in user and not implicitly permission to act on a user's behalf.**

This lesson covers how to configure, request tokens, restrict roles/audiences, and operate credentials/tokens in a system with multiple applications, tenants, and replicas.

## 1. When Should Client Credentials Flow Be Used?

The flow fits when an application can protect credentials and is authorized to perform work under its own application identity.

| Scenario | Recommended direction |
|---|---|
| Managed-infrastructure worker needs to read invoices to sync | Can use client credentials with appropriate machine permissions |
| Scheduled task updating search index | Can use client credentials |
| Backend running separately provisioned background jobs | Can use client credentials |
| User logs into web app to view personal data | Use an appropriate user login flow |
| SPA needs to call API under user identity | Do not put a machine secret into an SPA to use client credentials |
| Interactive CLI needs to act with user permissions | Consider a user flow matching the device/experience |
| Service must preserve user authorization context across hops | Needs dedicated delegation design; do not substitute a broad machine identity |

A backend receiving a user request and calling downstream using a service account makes downstream see the machine identity. If the business logic needs to know the initiator, the system must have a separate way to pass and verify that context.

Do not add a self-declared `X-User-Id` header and treat a machine token as that user's token. Downstream services must distinguish authenticated identity from unverified context data.

## 2. What Components Are in the Flow?

Example:

```text
billing-sync-worker
    -> requests token from Keycloak
    -> calls billing-api to read invoices
```

Each party has a distinct role:

| Component | Role |
|---|---|
| Client `billing-sync-worker` | Application identity requesting the token |
| Client's service account | Principal assigned permissions for the machine-to-machine flow |
| Client/resource `billing-api` | Role namespace and API recipient per design |
| Keycloak | Authenticates client and issues tokens per configuration |
| Billing API | Verifies token, permissions, and data scope |

```mermaid
sequenceDiagram
    participant W as billing-sync-worker
    participant K as Keycloak
    participant A as billing-api
    W->>K: POST token endpoint with client_credentials and client proof
    K->>K: Verify client, service account, grant, scope, and policy
    K-->>W: Access token and expiration info
    W->>A: Request with Bearer access token
    A->>A: Verify issuer, audience, expiration, permissions, and tenant
    A-->>W: Result or rejection
```

There is no step redirecting a user to a login page in this flow. If MFA or user consent is required for a transaction, that is a requirement for a different design; do not simulate it by putting a username onto a service account.

## 3. Client Credentials Is an OAuth Grant, Not an OIDC User Login

Keycloak uses the token endpoint under the OIDC path to handle multiple grants, including client credentials. That does not turn every grant into an OIDC user login.

Do not expect:

- An interactive user to have just completed an authentication flow.
- A nonce or ID token carrying that user's login semantics.
- End-user consent.
- User MFA attributes merely because the token is signed.

The parameter `scope=openid` is not a way to turn machine identity into user identity. The application needs an access token suitable for the API, not an ID token proving a human logged in.

The standard flow requests a new access token when needed. Do not design by default to rely on refresh tokens; if a deployment supports and explicitly enables refresh for client credentials, manage its lifecycle per that configuration. Do not extrapolate user authorization code experience into machine-to-machine flows.

## 4. Configuring the Client and Service Account in Keycloak

Setting names may vary by version, but the target state includes:

1. Client uses the appropriate OIDC protocol.
2. Client authentication is enabled with the chosen method.
3. Service accounts are enabled on the client to use the corresponding flow.
4. The service account is granted only the required roles.
5. Role scope mappings/client scopes permit issuing the exact set of permissions.
6. API audience is configured and verified.
7. Unneeded grants or features are not enabled merely for convenience.

For example, `billing-sync-worker` does not need browser login Standard Flow if it only performs client credentials. Do not use a human administrator account and password as credentials instead of a machine identity.

### The service account is a principal with its own permissions

In Keycloak, a service account is linked to the client and may carry an identifier/name reflecting that relationship. Do not rely on display names or assumptions about name prefixes as the sole audit identifier.

Know whether the service account's roles are granted directly or through structures, who can modify them, and which composites expand permissions.

Do not assign `realm-admin` or a broad admin group just so a worker can read application data. If a workload administers Keycloak itself, administrative permissions must still be narrowed to the task and supported configuration capabilities.

## 5. Two Sides of Permissions: Service Account and Client Scope

A common mistake is doing only one of the two:

```text
Subject side:
  service account is assigned billing-api:invoice.read

Issuance side:
  billing-sync-worker's scope allows that role into the token
```

With standard role mappers and restricted scopes, you can model this as:

```text
candidate roles ≈ effective roles of service account
                  ∩ roles permitted by client scope
```

The permission set can expand through composites. When Full Scope Allowed is enabled, the issued scope may be broader than the narrow role mapping the operations team intended.

Role scope mapping does not grant missing roles to the service account. Conversely, an assigned role is not guaranteed to appear if scopes or mappers disallow it.

Hardcoded protocol mappers or custom extensions are claim-issuance paths that must be inventoried independently. Do not rely solely on the intersection model if those mechanisms exist in configuration.

### Example of least privilege

```text
Service account billing-sync-worker:
  billing-api:invoice.read

Does NOT have:
  invoice.approve
  invoice.export
  Keycloak admin permissions
```

If a task needs bulk data export, evaluate that as a distinct business permission; do not assume every read permission includes export.

## 6. Sending the Token Request

The token endpoint comes from discovery of a trusted issuer. For the illustrative realm:

```text
https://identity.example.test/realms/workforce/protocol/openid-connect/token
```

Example of a client authenticating with a shared secret over HTTP Basic:

```http
POST /realms/workforce/protocol/openid-connect/token
Authorization: Basic <value-built-by-OAuth-library-from-client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials
```

The library must handle credential encoding per the OAuth method. HTTPS is still required; Basic does not confidentially encrypt the secret on its own.

If requesting an already-linked and permitted optional client scope, the body may include scope per contract, such as:

```text
grant_type=client_credentials&scope=billing-read
```

`billing-read` here is a configured scope name, not an invented string that forces the server to grant read permission. It does not replace role assignments and scope applicability conditions.

### Other authentication methods

| Method | What the client must protect |
|---|---|
| Shared secret | The shared secret and its distribution path |
| `private_key_jwt` | Private key and profile-compliant assertion generation |
| X.509/mTLS per configuration | Private key, certificate, and trust chain/mapping |

Do not automatically downgrade methods if a request is rejected. If a client registers `private_key_jwt`, a leftover secret in app configuration should not become an out-of-policy fallback.

mTLS authentication at the token endpoint does not on its own prove the access token is certificate-bound. If sender-constrained tokens are required, both issuance and API enforcement of the binding must be configured per supported mechanisms.

## 7. Reading the Token Response and Machine Identity

The response may take the form:

```json
{
  "access_token": "<access-token>",
  "token_type": "Bearer",
  "expires_in": 300,
  "scope": "billing-read"
}
```

The 300-second lifetime is only an example. Do not rely on a guessed default lifetime; consumers must read the response contract and actual configuration.

A JWT access token might have a shortened payload:

```json
{
  "iss": "https://identity.example.test/realms/workforce",
  "sub": "service-account-user-id-42",
  "azp": "billing-sync-worker",
  "aud": "billing-api",
  "resource_access": {
    "billing-api": {
      "roles": ["invoice.read"]
    }
  },
  "platform": {
    "tenant_ids": ["tenant-a"]
  }
}
```

Structure depends on mappers and design; a tenant claim does not appear automatically just because a service account has a name mentioning tenant A.

Distinguish:

- `sub` is the service account subject identifier within the issuer context.
- `azp` can indicate the client in the issuance context.
- `aud` identifies the configured target API/recipient.
- Roles sit inside the namespace of the client owning the permissions.

Do not assume `sub` always equals the Client ID. Do not infer an acting end user from a `preferred_username` or display info on a service account.

## 8. Audience and Permissions at the API

A token requested by a worker is not automatically valid for every API. The Billing side must verify that the token is intended for Billing per the audience contract.

A role/audience mapper configuration can help emit audience, but actual tokens must be observed. Do not assume role scope mapping automatically adds the right `aud` in every deployment.

Pseudocode at the API:

```text
identity = verifyAccessToken(request.token)
require issuer in allowed set
require audience intended for billing-api
require identity has role invoice.read in billing-api namespace
require request.tenantId in scope granted to identity
require resource belongs to tenant and business rules allow
```

A valid signature with the wrong audience must be rejected per policy. A same-named role on another client is also not a Billing permission.

Do not rely solely on Client ID or a source header to grant access. Knowing `billing-sync-worker` does not mean someone proved that machine identity.

## 9. Designing Identities by Workload and Environment

### Avoid one shared client for all processes

If multiple unrelated workloads share one client and credential:

- All receive the same permission scope.
- Rotation must coordinate across many consumers.
- It is hard to tell which workload made a request.
- One credential incident affects multiple functions.

Separate identities by responsibility and environment where governance makes sense. For instance, an invoice-reading worker and an account-management worker do not need the same client.

You do not have to give every replica its own client if not required. However, when multiple replicas share an identity, auditing must recognize the token's differentiation limits and supplement workload info from trusted infrastructure sources when needed.

### Multiple tenants

You may choose per-tenant clients, separate workloads, or a governed tenant-scoping model. The choice depends on isolation and operational scale.

A client holding `invoice.read` is not automatically restricted to any tenant. Tenant claims/registries and resource checks must be designed separately.

Do not take a tenant from the request body and treat it as the service account's permission. If a worker is allowed multiple tenants, the requested tenant must still be checked against the granted set.

### Preserve initiator accountability when business requires it

A job may be requested by a user and executed in the background by a machine. Auditing should distinguish:

```text
authenticated actor: worker's service account
initiator: recorded only when coming from a trustworthy source and link
job/task reference: job identifier
```

Do not log the user as the actor just because a job carries a `requested_by` field. The origin and mutability of that field must be governed.

## 10. Caching Access Tokens Instead of Requesting per Request

Workloads can generally reuse a still-valid access token across multiple appropriate requests. Requesting a token on every API call increases load, latency, and unnecessary dependency on Keycloak.

A sound cache needs a key reflecting context:

```text
issuer
client
requested scopes
audience/resource context per usage mechanism
```

Do not use a token fetched for API A as a shared token for API B just because the same client requested it.

### Managing lifetime

Use response expiration info and consumer policy to decide when to fetch a new token. Include a safety margin suited to latency, clock skew, and request duration rather than waiting until the exact second of expiration.

Do not decode and trust an unverified claim as a substitute for the response contract. With opaque tokens especially, consumers should not guess internal structure.

### Avoiding thundering herd

When many requests simultaneously see a token nearing expiration, only one task should fetch a new token within the designed cache scope; other requests wait or use the still-sufficiently-valid token per policy.

Across multiple replicas, separate caches with suitable coordination can be used rather than mandating one global cache. If a shared token store is used, protect it like a credential store, because access tokens are access proofs.

Add jitter to refresh schedules where appropriate so replicas do not hit Keycloak simultaneously.

## 11. Retries, Rate Limits, and Outages

Client credentials lacks the single-use authorization code of code flow, yet uncontrolled retries can still generate heavy load and issue many unnecessary tokens.

Distinguish errors:

| Error group | Handling direction |
|---|---|
| Wrong credential/method | Do not retry continuously; check configuration and rotation |
| Service account or grant not permitted | Fix configuration/permissions through process |
| Disallowed scope | Check links, conditions, and permissions; do not expand blindly |
| Transient network/5xx errors | Bounded retries with backoff and jitter per policy |
| Rate limited | Honor signals like `Retry-After` when present and reduce load |
| API returns insufficient permissions | Check roles/audience/tenant; do not spam token requests as a fix |

If Keycloak is temporarily unavailable, the workload may keep using a still-valid token within design limits. Do not extend old tokens indefinitely or drop Authorization when a new token cannot be obtained.

When the token expires and no valid proof exists, the system needs clear failure or pause behavior. For queues, design job retries and idempotency at the business layer; token mechanics do not replace job correctness.

## 12. Credential Management and Rotation

Credentials must be distributed using mechanisms suited to the workload:

- Shared secrets via a secrets manager with least-privilege read access.
- Private keys via a key store or managed signing component when appropriate.
- Certificates and private keys following PKI lifecycle.

Do not hardcode secrets in source code, images, command lines, or logs. Do not use production credentials in development environments to save setup steps.

### Rotation procedure

1. Inventory all consumers and replicas using the credential.
2. Determine whether the method supports old/new overlap in the current configuration.
3. Prepare the new credential and update the distribution source.
4. Cut over consumers, handling cache/configuration reloads.
5. Verify new token acquisition succeeds across representative consumers.
6. Remove the old credential per policy.
7. Record results by credential version without storing secret values.

Do not assume Keycloak always accepts two secrets after regeneration. For JWKS, account for caching and `kid`; for certificates, account for trust, mapping, expiration, and TLS termination.

One replica holding an old secret can cause intermittent errors after rotation. Checking a single instance is not enough to conclude the entire workload has cut over.

## 13. Revoking Credentials Does Not Automatically Revoke Access Tokens

This is an important operational boundary:

```text
revoking/rotating credentials
    -> affects ability to continue authenticating to get tokens

invalidating already-issued access tokens
    -> depends on token mechanism, Keycloak, and recipient
```

APIs verifying JWTs locally can continue accepting unexpired old tokens unless additional appropriate revocation mechanisms exist. Disabling the client or removing roles also does not rewrite signed token payloads.

Policy must define:

- Maximum window to tolerate stale permissions.
- Suitable access token lifetime.
- Revocation/state mechanisms the recipient actually supports.
- Introspection caches or permission caches, if any.
- Handling of sender-constrained tokens when used.

Introspection can be part of a design, but it does not automatically guarantee every change takes effect instantaneously. Verify the specific revocation types and actual latency.

Do not assume a service account has a browser session that can be logged out like an interactive user. Grant session/token lifecycle must be checked per deployment configuration.

## 14. Observability and Auditing Machine Identity

Useful metrics include token acquisition success/failure rate, latency, errors by category, token endpoint load, and new credential reload status.

Auditing at the API should distinguish:

```text
issuer
subject/service account
client in token context when present
workload/job reference from trusted source
action and resource
outcome
timestamp and correlation reference
```

Do not log a nonexistent end user or infer identity from a service account's display name.

Do not log raw access tokens, client secrets, private keys, or JWT client assertions. Token request bodies and responses should be filtered from automatic tracing if they contain sensitive proofs.

Permissions to view/edit clients, service account roles, scopes, and credential sources must be reviewed. Someone able to assign broad roles to a service account can escalate machine permissions without changing worker code.

## 15. Applied Scenario

A tenant-A invoice-sync worker is configured with client credentials. The deployment team assigned its service account read, export, and approve permissions to avoid permission errors. The worker only uses the read endpoint, yet its token carries the full permission set.

The design should be adjusted by responsibility:

1. Clearly separate `billing-sync-worker` and the `billing-api` API.
2. Assign only the roles needed for the approved sync task.
3. Restrict role scope mappings/client scopes and check Full Scope Allowed.
4. Configure Billing audience and the tenant-A scope source.
5. Block other tenants at the API even if the token carries the right read role.
6. Cache tokens appropriately and manage credentials in a secrets store.
7. Review old tokens and revocation lifecycle when narrowing permissions.

If the sync task genuinely needs bulk export, that requirement must be described and approved separately. Do not use a past rejected request as proof that all broader permissions are needed.

The outcome to demonstrate is that the worker performs its authorized work, cannot approve invoices, cannot access the wrong tenant, and cannot continue obtaining tokens with removed credentials.

## 16. Machine-to-Machine Flow Verification Matrix

| Case | Expected outcome |
|---|---|
| Right client, right credential, grant enabled | Receives access token per permissions |
| Public client without suitable auth mechanism | Cannot be used as a confidential machine client |
| Service account disabled or missing conditions | Grant rejected per configuration |
| Right credential but role not assigned | Does not automatically have API permissions |
| Role assigned but scope/mapper blocks issuance | Missing token permission detected and fixed at right layer |
| Same-named role exists on another API | Not misunderstood by Billing API |
| Token with wrong audience | API rejects |
| Token with right role but wrong tenant | API rejects out-of-scope resource |
| Disallowed optional scope | Cannot self-expand permissions via request strings |
| Token near expiry, many concurrent requests | Does not create an unplanned token-request storm |
| Transient Keycloak failure | Bounded retry; never uses expired token or skips auth |
| Old credential after rotation | Cannot keep acquiring tokens beyond allowed window |
| Old access token after rotation | Validity evaluated separately, not assumed revoked |
| Multiple replicas | Configuration and credentials rolled over consistently |
| Logs and tracing | Do not contain raw tokens/secrets/assertions |
| Job with human initiator | Audit separates executing machine from verifiable requester context |

Client Credentials Flow gives workloads clear identity and permissions. The value of the flow comes from granting the right permissions to the service account, issuing tokens to the right recipients, and operating credentials/tokens under control—rather than treating a server secret as a master key for the entire system.