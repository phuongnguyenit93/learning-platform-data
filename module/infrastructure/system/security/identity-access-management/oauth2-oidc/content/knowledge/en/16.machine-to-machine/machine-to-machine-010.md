# Managing Permissions and Lifecycle of Application Accounts

## Context and Objectives

This lesson belongs to the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC` module, in the **Machine-to-machine** chapter. The module helps learners distinguish OAuth 2.0 used for authorization from OpenID Connect used for authentication, and covers authorization code, PKCE, scopes, access tokens and ID tokens, token verification, session management, consent, refresh, revocation, and defenses against attacks across web, mobile, and service applications.

This is protocol-level security knowledge applicable across many platforms. Content does not depend on Java, Spring, or Spring Security.

In machine-to-machine communication, an application or workload needs its own identity to call APIs. This identity is typically represented as a service account, application identity, or workload identity. It enables the system to identify which service is calling, evaluate granted permissions, and manage the access lifecycle when the service is created, modified, rotates credentials, or is decommissioned.

Managing application accounts is not merely creating a `client_id` and storing a secret. It requires simultaneously managing the workload's identity, client registration at the Authorization Server, permissions on each resource server, credentials used for client authentication, accountable owners, and the entire permission grant/revocation lifecycle.

After this lesson, learners can:

- Distinguish OAuth client registration from a service account/workload principal.
- Design separate identities per service, environment, and workload.
- Grant scopes, roles, and audiences according to the principle of least privilege.
- Use the Client Credentials Grant or appropriate workload identity for machine-to-machine flows.
- Manage owners, permission approvals, credential rotation, and periodic access reviews.
- Revoke permissions, disable application accounts, and handle still-valid tokens when a service is decommissioned.

## Application accounts are workload identities

A service account is an identity that does not represent a specific human user. It represents an application, process, job, container, virtual machine, or workload requiring access to resources.

Examples:

- A payment service calling a ledger API to record transactions.
- A scheduled job reading reporting data from a data warehouse.
- An image processing service writing outputs to object storage.
- A deployment pipeline calling an infrastructure management API for a short window.

Each workload needs an independently identifiable and manageable principal. Never use an employee's personal account for automated tasks; never share one service account across unrelated services.

### Distinguishing client registration and service account

The two concepts are often related, yet not always identical:

| Component | Role | Example |
|---|---|---|
| OAuth client registration | Configuration of a client with the Authorization Server: `client_id`, redirect/grant policies, client authentication method, and related metadata | `billing-api-client` |
| Service account/workload principal | Identity assigned to a workload for policy enforcement and audit logging | `svc-billing-prod` |
| Credential | Proof that a client/workload holds authority to use the identity | Private key, client secret, certificate, or workload assertion |
| Access token | Time-bounded artifact carrying granted permissions to a resource server | Token with audience `ledger-api` and scope `ledger.write` |
| Resource server/API | System that validates the token and authorizes operations | Ledger API |

A platform may map one OAuth client registration one-to-one with a service principal, or separate them so one client represents multiple workloads/credentials. Regardless of the model, the system must explicitly define which principal is written to audit logs and which principal is used in authorization decisions.

`client_id` is a public identifier of a client registration, not a secret. Knowing `client_id` does not prove a caller is authorized to use that identity. The Authorization Server must verify the credential or workload assertion per the registered method.

### Human identity vs. workload identity

Machine-to-machine does not need to impersonate a human user. The Client Credentials Grant typically issues tokens for the client/service principal itself. Never place an employee's username/password into a job or store a user's refresh token as a credential for a service.

If a service accesses data on behalf of a user, that is a delegated access or token exchange scenario governed by appropriate architectures and standards. In that case, keep user context, client, and delegated permissions separate. Never turn a broadly privileged service account token into a token representing all users.

## Permission model for service accounts

A workload's permissions are typically determined across multiple layers:

1. **Client policy**: which grants, authentication methods, and types of scopes the client is permitted to request.
2. **Authorization grant**: which permissions the Authorization Server grants the client after applying policies and required approvals.
3. **Token restriction**: the access token limits audience, scopes, lifetime, and other security attributes.
4. **Resource policy**: the API verifies the token and enforces roles, tenants, resource ownership, or business rules before performing an action.

Scopes are part of the permission contract, but not necessarily the entire authorization model. An API can combine scopes with roles or fine-grained resource-level policies.

### Scope, role, and audience

| Component | Question answered | Example |
|---|---|---|
| Scope | Which group of actions/APIs is the client allowed to perform? | `invoice.read`, `invoice.create` |
| Role | Which role does the principal hold in the business domain? | `billing-operator`, `report-reader` |
| Audience (`aud`) | Which resource server is the token issued for? | `https://ledger-api.example` |
| Resource-level policy | Which specific resources may the principal operate on? | Read only ledgers belonging to tenant `north-region` |

Do not grant `admin`, `*`, or catch-all scopes for deployment convenience if a workload only needs a few actions. A token for API A should not carry API B's audience. Resource servers must verify their own audience independently, not just token signatures.

### Example permission matrix

| Workload | Resource | Required permissions | Should not be granted |
|---|---|---|---|
| `svc-report-prod` | Reporting API | `report.read` | `report.write`, `user.admin` |
| `svc-billing-prod` | Ledger API | `ledger.read`, `ledger.write` | `ledger.admin`, `identity.manage` |
| `svc-image-worker` | Object Storage | Write to designated output bucket | Read all buckets, storage admin |
| `svc-deploy-job` | Deployment API | Deploy permission for one project during job window | Organization-wide admin privileges |

Matrices must record owner, environment, purpose, and approval expiration. Scopes are only one part; the resource server still needs to verify tenant, project, object, and business conditions.

## Issuing tokens for machine-to-machine

### Client Credentials Grant

The OAuth 2.0 Client Credentials Grant is appropriate when a workload accesses resources using its own permissions without an End-User participating in the grant. The client authenticates at the Token Endpoint using its registered method, then requests an access token with the required scopes.

Example token request:

```http
POST /token HTTP/1.1
Host: identity.example
Authorization: Basic <client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=ledger.read%20ledger.write&resource=https%3A%2F%2Fledger-api.example
```

The `resource` parameter in the example is an extension per RFC 8707 if supported by the Authorization Server; exact audience/resource selection depends on configuration and profile. Not all servers accept this parameter. Regardless of mechanism, the token must be restricted to the intended resource server.

Illustrative response example:

```json
{
  "access_token": "eyJ...",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "ledger.read ledger.write"
}
```

In the Client Credentials Grant, there is normally no refresh token per OAuth 2.0. When an access token expires, the client re-authenticates using its credential/workload identity and requests a new token. This allows the Authorization Server to re-evaluate current policies on each token issuance.

### Workload identity and federation

In cloud infrastructure or workload orchestrators, workload identity federation can replace static secrets. The workload obtains a short-lived identity assertion from a trusted environment (such as the platform running the workload), then exchanges the assertion with the Authorization Server for an access token per policy.

Federation avoids storing long-lived client secrets in images or configs. However, the source assertion must be strictly verified: issuer, subject, audience, lifetime, signature, and environment/workload conditions. Accept workload identities only from approved issuers and namespaces/projects/service accounts.

Never trust a claim like a service name or namespace merely because it appears in a JWT. Signatures must be verified with trusted keys and bound strictly to the registered workload conditions.

### Do not use ID Tokens as access tokens

An ID Token confirms the outcome of End-User authentication for an RP in OIDC. The machine-to-machine Client Credentials Grant does not require End-User login and therefore usually does not issue an ID Token. APIs accept access tokens and verify them against the API's audience, issuer, scopes, lifetime, and policy.

Do not send ID Tokens to APIs in place of access tokens. Do not assume every access token is a self-decodable JWT; opaque tokens must be verified via introspection or an agreed Authorization Server/resource server mechanism.

## Lifecycle of an application account

A service account must be managed from initial proposal through deletion. Each stage requires an accountable owner, approval evidence, and corresponding technical actions.

```mermaid
flowchart TD
    A[Propose workload identity] --> B[Define owner, purpose, environment]
    B --> C[Approve scopes, audience, and lifetime]
    C --> D[Create principal and client registration]
    D --> E[Provision credential or federation trust]
    E --> F[Issue tokens and access APIs]
    F --> G[Review permissions, credentials, and activity]
    G --> H{Still needed?}
    H -->|Yes| I[Adjust permissions/rotate per policy]
    I --> F
    H -->|No| J[Revoke grants and credentials]
    J --> K[Disable principal/client]
    K --> L[Verify old tokens are no longer accepted]
    L --> M[Archive audit and close record]
```

### 1. Proposal and owner assignment

Every service account must have an accountable individual or team owner, a specific business purpose, a consuming workload, an environment, and target resource systems. Never create ownerless accounts or generic shared accounts like `shared-service`.

Minimum metadata to track in an inventory system:

- Identifiable principal/client ID and workload name.
- Primary owner and supporting team.
- Purpose, source system, and target resource servers.
- Permitted environment/project/tenant.
- Approved scopes, roles, audiences, and policies.
- Authentication method, credential storage location, or federation trust.
- Creation date, next review date, and expiration date if applicable.
- Active status, exceptions, and change history.

### 2. Approval and permission provisioning

The owner describes the exact APIs and actions the workload truly needs. The resource owner or an authorized approver approves the permissions. Permissions must be bounded by scope, audience, environment, and resources.

Separate requester, approver, and implementer when risk warrants it. Authorization Server or resource policy administrative privileges should not automatically be granted to workload owners.

### 3. Provisioning principal and client

Create a dedicated service principal/client registration for the workload. Attach policies on grant types, client authentication method, requestable scopes, audience/resource, token lifetime, and rate limits.

If the same service runs in development, staging, and production, use separate identities for each environment. This prevents credentials or tokens from test environments from being used to access production.

### 4. Issuing and storing credentials

Credentials may be client secrets, private keys, mTLS certificates, or workload federation. Choose based on runtime protection capabilities and operational requirements.

- Prefer short-lived credentials/federation or asymmetric methods when supported by the platform.
- Never embed secrets in source code, images, repositories, public config files, or logs.
- Restrict read/use access on secrets; a workload may access only its own credentials.
- Bind credentials to a specific client/principal; never share one secret across multiple services.
- Set expiration dates and rotation/revocation procedures right at provisioning time.

### 5. Operations and monitoring

Monitor token issuance, resource access, scope/role changes, client logins, authentication failures, and anomalous activity. Logs should contain principal, client ID, audience, granted scopes, resource/action, timestamp, and correlation ID.

Never log access tokens, client secrets, private keys, or full assertions. For JWTs, log only necessary non-sensitive claims per policy; for opaque tokens, log a reference ID instead of the token value.

### 6. Periodic reviews and reviews upon change

Owners confirm that the workload still exists, retains its purpose, still needs its permissions, and keeps credentials secure. Review upon changes to team, owner, architecture, APIs, tenants, environments, or data sensitivity.

Remove unused scopes, narrow audiences, restrict resources, and revoke old credentials. Do not keep broad permissions merely out of uncertainty about whether a service still depends on them; inspect traffic/audit logs before changing to prevent outages, and always enforce expiration dates on exceptions.

### 7. Deprovisioning

When a workload is decommissioned, an owner leaves the organization, or a system is replaced:

1. Confirm the workload is no longer needed and plan dependency retirement.
2. Revoke authorization grants/consents or permissions granted to the client as supported by the Authorization Server.
3. Disable or delete credentials; revoke certificates/private keys or federation trust.
4. Disable client registration and service principal so new tokens cannot be requested.
5. Remove roles/scopes/policies at resource servers and supporting systems.
6. Handle already-issued, unexpired tokens: wait out short lifetimes, use introspection, denylists, event propagation, or architecture-appropriate revocation mechanisms.
7. Verify new requests using old tokens are rejected at relevant resource servers.
8. Record audit logs, deprovisioning timestamp, and approver.

Merely deleting a record from inventory without disabling credentials/grants is incomplete deprovisioning.

## Credential rotation and handling leaks

Credentials have a lifecycle independent of the service account. Rotating credentials does not necessarily require changing the principal or re-granting all permissions, but must ensure the old credential is removed after the transition window.

### Planned rotation

A safe rotation workflow typically includes:

1. Generate a new secret/key/certificate and register the public key/certificate if required by the method.
2. Configure the workload to use the new credential.
3. Verify the workload can authenticate and obtain new tokens with the new credential.
4. Monitor authentication errors during the transition window.
5. Disable the old credential and verify no requests continue using it.
6. Update inventory, owner, expiration, and audit records.

Do not leave two credentials valid indefinitely. Overlap windows should be brief, purposeful, and monitored.

### When a credential is leaked

If a secret/private key/certificate is exposed or suspected of being copied:

- Disable or revoke the affected credential immediately per incident procedures.
- Revoke grants or disable the client if remaining credentials cannot be trusted.
- Inspect token issuance and resource access logs to determine scope of impact.
- Invalidate active tokens via introspection/denylist/events or shorten token lifetimes as supported by the system.
- Generate new credentials only after identifying the root cause and securing the storage mechanism.
- Check whether other workloads shared the credential; if so, treat the blast radius as wider.
- Document the incident and improve provisioning, secret access, and monitoring controls.

If multiple services share one client secret, an incident in one service can force rotating all of them. This is why distinct identities and credentials are needed per workload.

## Token lifetime, revocation, and active permissions

Access tokens usually have short lifetimes. When a token expires, the workload requests a new token by re-authenticating the client/workload. In the Client Credentials Grant, do not rely on refresh tokens to extend permissions indefinitely.

Revoking a client credential prevents the client from using that credential for new token requests, yet does not always invalidate already-issued access tokens immediately. The outcome depends on how the resource server verifies tokens:

| Resource server verification method | Effect when client is disabled/revoked |
|---|---|
| Self-verified JWT signatures and claims offline | Already-issued tokens may remain accepted until `exp` if the API lacks a denylist or extra status checks. |
| Opaque tokens via introspection | The Authorization Server can return `active=false` after token/grant revocation; effective latency depends on caching and introspection frequency. |
| JWT combined with denylist/events | The API can reject specific tokens or disabled principals prior to `exp`, provided status propagates promptly. |

Therefore, deprovisioning must combine disabling the principal, revoking credentials/grants, removing API permissions, and handling old tokens. For high-risk systems, design token lifetimes, cache TTLs, and revocation event propagation appropriately.

## Security controls for service accounts

| Risk | Control |
|---|---|
| Sharing an account across multiple services | Create separate principals per workload and environment. |
| Overly broad permissions | Minimal scopes/roles, dedicated audiences, resource-level policies, and periodic reviews. |
| Secrets exposed in source or images | Secret manager, federation, scanning, rotation, and fast revocation. |
| Workload impersonation | Verify client credentials or workload assertions; bind issuer/subject/audience. |
| Token reused at another API | Verify `aud`, issuer, expiration, scopes, and sender constraints if present. |
| Tokens still valid after service retirement | Short-lived tokens, introspection/denylist/events, and post-deprovisioning checks. |
| Ownerless accounts | Mandate owners, purpose, review dates, and procedures when owners depart. |
| Stale permissions persisting after architecture changes | Re-certification, revoking scopes/roles, and removing unused trusts. |
| Audits unable to identify caller | Record distinct principal/client ID, resource/action, audience, and correlation ID. |

## Comprehensive example

An e-commerce system has three workloads: an invoicing service, a reporting job, and a notification worker. All three call the Authorization Server for access tokens yet require different permissions.

1. The team creates three separate service principals: `svc-invoice-prod`, `svc-report-prod`, and `svc-notification-prod`; each principal has an owner and purpose.
2. Each workload has its own client registration/credential. Staging uses different principals from production.
3. The invoice service owner is approved only for `invoice.read` and `invoice.create` for the Invoice API audience. Reporting gets only `report.read`; notification gets only `notification.send`.
4. Workloads authenticate via `private_key_jwt` or federation depending on platform capabilities, then use the Client Credentials Grant to get short-lived access tokens.
5. APIs verify signature or introspection, issuer, audience, expiry, and scopes, then apply tenant/resource policies.
6. The system logs audits per distinct principal to show which service read invoices, generated reports, or sent notifications.
7. When the notification worker is replaced, the owner revokes credentials and grants, disables the principal, removes API scopes, and verifies old tokens are no longer accepted after expiration/revocation mechanisms.

If all three workloads shared one service account, audits could not pinpoint the source of actions, one service's privileges could be abused by another, and revocation could disrupt the entire system. Separating principals limits incident scope and enables clear lifecycle management.

## Key principles

- Service accounts/workload identities represent workloads, not human users. Never use employee accounts or user refresh tokens for background jobs.
- OAuth client registration, service principal, credential, and access token are distinct components; map and audit them explicitly.
- The Client Credentials Grant fits when a client accesses resources using its own permissions; client authentication does not equate to End-User authentication.
- Grant scopes, roles, audiences, and resource policies under least privilege; avoid wildcards or admin permissions unless necessary.
- Create separate principals/credentials per workload and environment; every account must have an owner, purpose, and review schedule.
- Prefer short-lived credentials or workload federation when suitable; protect secrets/private keys/certificates and rotate in a controlled manner.
- Deprovisioning must revoke credentials/grants, disable principals, remove API permissions, and address issued tokens; deleting from inventory alone is insufficient.
- Revoking credentials does not guarantee already-issued JWT access tokens lose validity immediately. Design token lifetimes, introspection, denylists/caches, and event propagation according to risk.
