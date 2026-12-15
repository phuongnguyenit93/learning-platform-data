# Client-Bound Service Accounts and Machine Identities

A scheduled job, a synchronization service, or a background worker often needs to call an API without a logged-in user. If personal accounts and passwords are used for that work, the system struggles to distinguish human actions from automated actions and becomes hard to manage when ownership changes.

In Keycloak, a service account provides an identity for a client executing appropriate flows, typically OAuth 2.0 Client Credentials. The client proves its identity to Keycloak, receives an access token carrying the granted permissions, and uses the token to call the API.

This lesson explains the relationship between a client, a service account, and a machine identity; how effective permissions are determined; and operational requirements. The principles apply to services across any language and platform.

## 1. Three Roles in a Machine-to-Machine Flow

Consider an example of a daily reporting job that needs to read invoices:

```mermaid
sequenceDiagram
    participant J as daily-report-job
    participant K as Keycloak
    participant A as billing-api
    J->>K: Authenticate client and request client_credentials token
    K-->>J: Access token with scoped permissions
    J->>A: Call API with Bearer access token
    A->>A: Verify token and check permissions
    A-->>J: Data within permitted scope
```

In this example:

| Component | Role |
|---|---|
| `daily-report-job` | Workload using a machine identity |
| Job's client in Keycloak | Configuration allowing Keycloak to identify and authenticate the workload |
| Service account bound to the client | Machine principal granted roles per configuration |
| Keycloak | Authorization server issuing tokens |
| `billing-api` | Resource server verifying tokens and enforcing permissions |

The client used to request the token and the API receiving the token are two different roles. Clients can be organized differently depending on the system, but it must be clear which client is the caller and which resources the token is issued for.

## 2. How Are Clients and Service Accounts Related?

A client in Keycloak describes an application or integration component. When service account capability is enabled for an eligible client, Keycloak manages a service-account user associated with that client to represent the principal and assign permissions.

You can think of it as:

```text
Client: daily-report-job
  ├─ Client authentication policy
  ├─ Credential or authentication key
  ├─ Service account capability
  ├─ Related role scopes and mappers
  └─ Service account
       └─ Roles granted to the machine identity
```

A service-account user is an object managed by Keycloak within the identity model; it does not mean creating a regular user and setting a password for it.

In the UI or administrative data, you may see a display representation like `service-account-<client-id>`. Do not use that display name as an immutable identity contract for the application; renaming the client or changing deployment details may affect its representation.

### 2.1. Client ID Is Not a Secret

A Client ID is an identifier Keycloak uses to look up configuration. Knowing a client ID does not mean being authorized to request a token.

The client must prove its identity using the configured mechanism, such as a secret, a private key signature, or another client authentication mechanism supported by the deployed version.

Do not embed service account credentials in browser-based applications, frontend code, or software packages distributed to untrusted parties. A machine identity requires an environment capable of protecting its credentials.

### 2.2. A Machine Identity Does Not Represent an Interactive User

A service account token represents the workload as configured, and does not implicitly carry the permissions of the employee who requested the task.

For example, a user clicks "generate report", and then the job runs using `daily-report-job`. The API receiving the machine token sees the job's identity. If the business logic needs to know who requested it or needs to restrict access based on that person's permissions, a dedicated delegation mechanism and context propagation must be designed.

Do not trust an arbitrary `user-id` header set by the caller to simulate delegation. Actor context and on-behalf-of permissions must be protected under a separate contract.

## 3. When Should You Use a Service Account?

Appropriate use cases typically include:

- Scheduled jobs reading or updating data via APIs.
- Data synchronization services between systems.
- Queue workers needing to call another service.
- Partner integrations granted explicit machine permissions.
- Automated operational tools requiring a bounded set of administrative permissions.

Consider a different flow when the actual requirement is:

| Requirement | What Needs Clarification |
|---|---|
| User logging into an application | Use an appropriate user authentication flow |
| Service calling on behalf of a person | Design delegated permissions and user context |
| Infrastructure access outside OAuth API scope | What native identity and permission mechanisms does the target system have? |
| Access from a device unable to protect credentials | Are the credential distribution model and trust level appropriate? |

A Keycloak token is not automatically accepted by every database, server, or external API. The resource server must support and be configured to trust that token.

## 4. How Does Client Credentials Work?

The workload calls the realm's token endpoint, authenticates the client, and requests the `client_credentials` grant.

Abbreviated HTTP message example when using a client secret with HTTP Basic:

```http
POST /realms/workforce/protocol/openid-connect/token HTTP/1.1
Host: sso.corp.example
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <base64-encoded-client-credential-representation>

grant_type=client_credentials
```

This is a structural example; it contains no real credentials and is not a request to be used verbatim.

Base64 in Basic Authentication is merely an encoding representation, not cryptographic encryption. An HTTPS connection and avoiding logging the Authorization header are essential conditions.

Keycloak checks the client and grant configuration, then issues a token if the request is valid. The response may look like:

```json
{
  "access_token": "<access-token>",
  "expires_in": 300,
  "token_type": "Bearer"
}
```

The number 300 is illustrative only. The lifetime and returned fields depend on configuration.

### 4.1. No Reliance on Browser SSO Sessions

This flow does not require a user to open a browser, sign in with a username, or enter MFA at the time the job requests a token. The client authenticates using its own credentials.

That does not mean a machine identity has unbounded assurance. The trust level depends on how credentials are provisioned, stored, used, and rotated; where the workload runs; and the permissions granted to it.

### 4.2. How to Obtain a New Token

In common configurations, the workload uses the access token and then requests a new token via client authentication when needed. Do not design around the assumption that every client credentials token response includes a refresh token.

Certain capabilities related to refresh tokens or sessions may depend on Keycloak version and configuration. Only use them when there is an explicit contract and specific testing.

Workloads should reuse a still-valid access token within a safe margin instead of requesting a token for every API request. At the same time, they must refresh ahead of expiration with a reasonable buffer and coordinate across threads or processes to prevent all instances from requesting tokens simultaneously.

## 5. Client Authentication and Authorization Are Two Separate Decisions

A client with valid credentials may authenticate successfully yet still not be permitted to perform an operation on the API.

```text
Client authentication:
  Is this really daily-report-job?

Authorization:
  Is daily-report-job allowed to read invoices in this scope?
```

Creating a secret or enabling a service account does not automatically grant business permissions. Appropriate roles must be assigned, and the roles allowed to appear in the token must be restricted.

### 5.1. Service Account Roles and Role Scope

In Keycloak, the role permissions that can be issued for a service account are governed by both the roles assigned to the service account and the client's role scope, including related settings such as client scopes and composite roles.

A useful mental model is:

```text
Roles that can appear
  = Roles the service account actually has
    ∩ Roles permitted by the client's issuance scope
```

This is a conceptual model; composite roles and actual mapper configurations must be accounted for. After configuration, the issued token is the evidence that must be inspected.

An option like Full Scope Allowed can make the set of roles included in the token broader than intended. Do not treat toggling a single option as a substitute for checking the effective role set.

### 5.2. Least Privilege Example

The reporting job only needs:

```text
Resource: billing-api
Role:     invoice-read
```

It does not need:

```text
invoice-delete
payment-approve
Realm or user administration
```

Do not grant `realm-admin` or a broad set of administrative permissions to resolve a 403 error from a business API. First determine what the API actually requires, whether the role is present in the token, and whether the audience is correct.

### 5.3. OAuth Scope Does Not Automatically Become a Permission

A workload sending `scope=billing.read` does not mean it is automatically granted read permission. A scope must have meaning in the authorization server configuration and the resource server's policy.

Roles, client scopes, and the `scope` string in a token are related concepts, not identical ones. Clearly define whether the API uses roles, scopes, or a combination to make access decisions.

## 6. Audience: Which API Is the Token Issued For?

A valid token issued by Keycloak is not necessarily valid for every API that trusts the same realm. A resource server must verify an audience appropriate for itself.

Example token for `daily-report-job` designed to call `billing-api`:

```json
{
  "iss": "https://sso.corp.example/realms/workforce",
  "sub": "service-account-subject-example",
  "aud": "billing-api",
  "azp": "daily-report-job",
  "preferred_username": "service-account-daily-report-job",
  "resource_access": {
    "billing-api": {
      "roles": ["invoice-read"]
    }
  }
}
```

This is an illustrative claim set omitting expiration timestamps and many other fields. Do not assume every token has the same structure or audience by default; mappers and appropriate scopes must be configured.

In this example:

- `iss` identifies the issuing realm.
- `sub` identifies the subject per the identity contract.
- `aud` indicates the intended recipient resource of the token.
- `azp`, when issued under this configuration, identifies the client associated with the token.
- `preferred_username` is a display name, not the sole basis for deciding whether this is an authorized machine identity.
- `resource_access` contains roles in the Keycloak structure chosen for the integration.

Do not use `azp` in place of an audience check. Nor should an API accept a token merely because the signature is valid and the client name looks familiar.

### 6.1. If the API Allows Only Specific Workloads

An API may also need to check that the caller belongs to an allowlist, in addition to business roles. Use an identifier or claim issued and verified per contract, with an explicit issuer scope.

Do not identify a service account solely by the `service-account-` string prefix in a display name. Likewise, do not let the caller pass a client ID in a header and treat it as proof of authentication.

## 7. What Must the Resource Server Check?

An API receiving an access token needs to use an appropriate verification mechanism, typically via a maintained standard library or an explicitly configured authentication component.

Conditions to verify include:

1. The token is of the expected type and format accepted by the API.
2. The signature or token verification result satisfies the trust mechanism.
3. The issuer matches the allowed realm.
4. The validity period is valid, with controlled clock skew.
5. The audience includes the target API.
6. The roles or scopes are sufficient for the operation.
7. Resource, tenant, and business data constraints are enforced.

Do not use an ID token instead of an access token for an API just because both are signed. In client credentials, the goal is a token granting resource access, not a browser user login session.

### 7.1. Roles Do Not Replace Tenant Checks

A service account with `invoice-read` might still only be allowed to read invoices for one tenant. If the API accepts a tenant ID in the URL or payload, it must verify that the machine identity is authorized to access that tenant.

Creating separate clients per tenant can help separate identities and credential lifecycles, but the API must still enforce resource constraints. Separate clients do not automatically make the API's data filters correct.

## 8. Client Authentication Methods

Keycloak may support multiple client authentication mechanisms depending on deployment version and configuration.

| Method | What the Workload Must Protect | Key Considerations |
|---|---|---|
| Client secret | Shared secret with the authorization server | Easy to implement; requires secure provisioning, storage, and rotation |
| Private key signature, such as private key JWT when supported | Client's private key | Requires public key management, assertion lifetime, audience, and proper replay protection |
| Certificate-based or mTLS mechanisms when supported | Private key and corresponding certificate | Requires PKI, TLS termination path, and accurate configuration on both sides |

Using a private key instead of a shared secret still requires protecting credentials. Do not call a design secretless merely because the secret is a private key rather than a password string.

### 8.1. Client Authentication and Token Binding Are Not Identical

A client using mTLS to request a token does not automatically prove that the access token can only be used by that exact client at every API. If sender-constrained tokens are required, an appropriate token-binding mechanism must be configured and verified at both the issuer and the resource server.

With standard Bearer tokens, any party holding the token can use it while the token remains valid. Therefore, protecting access tokens is just as important as protecting the credentials used to request them.

## 9. Separating Machine Identities for Better Control

Do not share a single client across all jobs and all environments. When multiple workloads share the same credentials, the system cannot easily identify which party caused an error, and rotation or revocation can affect all of them.

A possible separation scheme is:

```text
daily-report-job-dev
 daily-report-job-staging
 daily-report-job-prod
 inventory-sync-prod
 partner-fulfillment-prod
```

Names are illustrative; leading spaces are not part of the client ID. Actual naming conventions should be clear and consistent.

Each identity should have:

- A business and technical owner.
- A defined purpose.
- An environment and data scope.
- Permitted target APIs.
- Approved roles and scopes.
- Workload runtime location and credential provisioning mechanism.
- A review schedule and revocation procedure.

There is no need to create a new client for every job execution if they share the same trust boundary and permissions. Choose identity granularity based on permission separation, ownership, and incident response needs.

## 10. Procedure for Configuring a Service Account

### Step 1: Define Required APIs and Permissions

Write down a concrete requirement, for example:

> The production reporting job may only read invoice data within its granted scope to generate daily reports.

From this requirement, determine the audience, roles, tenants, and data boundaries. Do not start by creating an overly broad client and only narrowing it when an incident occurs.

### Step 2: Create a Client That Can Authenticate Securely

In the appropriate realm, configure the client with the required OAuth/OIDC capabilities, enabling client authentication and service account capability according to the deployed version's UI.

Only enable flows that serve actual needs. A machine-to-machine job typically does not need browser login flows just to request client credentials tokens.

### Step 3: Assign Permissions to the Service Account

Assign the exact business roles. Inspect composite roles and role scopes so the effective permission set is no broader than intended.

For automation tools calling the Keycloak Admin REST API, select administrative permissions per required operation. An administrative service account needs the principle of least privilege just as much as a business API service account.

### Step 4: Configure Audience and Required Claims

Ensure the token targets the destination API and contains only necessary data. If there are tenants, integration identifiers, or other constraints, establish their source and modification rights.

Do not issue credentials, internal secrets, or unnecessary personal data in tokens.

### Step 5: Provision Credentials via a Secret Management Mechanism

Credentials are delivered to the workload through a secret manager, key vault, or appropriate platform mechanism. Restrict read permissions and avoid exposing them in source code, shell history, build logs, or container images.

The workload should be able to receive new credentials through an established operational process, without depending on error-prone manual edits across many locations.

### Step 6: Request a Token and Test API Calls

Confirm both outcomes:

```text
Token endpoint accepts the right client
API accepts only valid permissions and resource scope
```

A successful token response does not prove the API is properly protected. An API returning data successfully is also insufficient if tests do not include denied cases.

## 11. Minimum Test Matrix

| Scenario | Expected Outcome |
|---|---|
| Valid credentials, permissions, and audience | Receives token and performs granted operation |
| Wrong client secret or signature | Fails to obtain token |
| Client or service-account capability disabled | Cannot continue issuing tokens under the disallowed flow |
| Token missing required role | API rejects operation requiring that role |
| Token has a different audience | API rejects despite valid issuer and signature |
| Expired token or wrong issuer | API rejects |
| Token issued before role removal | Behavior matches defined acceptance policy for existing tokens |
| Calling another tenant's resource | API rejects if not authorized |
| New credentials after rotation | Workload operates with new configuration |
| Old credentials after transition period ends | Cannot obtain new tokens |
| Multiple instances refreshing tokens concurrently | Does not cause token request storm or coordination failures |

Inspect logs and audit trails as well to confirm actions are recorded under the correct machine identity. Do not use a test account with overly broad administrative permissions, as it will mask role scope and authorization check bugs.

## 12. Credential Lifecycle and Revocation

Machine credentials must be managed throughout their lifecycle:

```text
Identity request
→ Permission approval
→ Credential provisioning
→ Workload deployment
→ Monitoring
→ Rotation and review
→ Revocation when no longer used
```

### 12.1. Credential Rotation

Support for keeping old and new credentials active simultaneously depends on version and authentication method. Do not assume every client automatically has two active secrets or that public key changes take effect immediately.

A rotation plan must specify update order, rollback capability, how workload instances are verified, and when old credentials are rejected. With asymmetric keys, publishing new keys and managing related key caches must also be handled.

### 12.2. Revoking Credentials Does Not Automatically Delete Issued Access Tokens

If a self-contained access token is still valid and the API only verifies it locally, the API may continue accepting it under existing checks. Changing a secret or blocking new token issuance does not alter the contents of existing tokens.

Therefore, incident response design must distinguish between:

- Preventing the workload from requesting new tokens.
- Limiting or revoking permissions of already-issued tokens using mechanisms supported by the system.
- Disabling access paths for the compromised workload.
- Auditing actions that occurred within the exposure window.

For sensitive operations, token lifetimes and runtime permission or status checks at the API must meet revocation objectives. Do not treat browser logout as a universal remedy for machine identities.

## 13. Monitoring and Auditing Machine Identities

Recommended items to monitor:

- Successful and failed token requests per client, using observability data provided by the system.
- Sudden spikes in token request rates or client authentication errors.
- APIs called, operations, resources, and outcomes under machine identities.
- Usage from unexpected locations or workloads if infrastructure provides sufficient evidence.
- Stale credentials overdue for rotation, ownerless clients, or unneeded permissions.

Do not log secrets, private keys, or full access tokens. For correlation, use request IDs, verified principal identifiers, and bounded metadata per data policy.

### 13.1. Proving Which Workload Performed an Action

If multiple services share a client, logs can only show that shared identity. They cannot independently prove which specific instance performed the action.

When granular traceability is required, combine the machine identity with platform-protected workload metadata and task correlation IDs. Do not rely on a self-reported hostname string as sole evidence.

## 14. Common Mistakes

| Mistake | Consequence |
|---|---|
| Using a personal account as a machine account | Permissions and lifecycle tied improperly to personnel |
| Using one client for all environments | Test credentials can impact production |
| Assigning roles without checking role scope | Tokens lack expected permissions or carry overly broad sets |
| Trusting every token with a valid signature | Tokens issued for another API may be accepted by mistake |
| Identifying machines by display name | Names can change or are not suitable security attributes |
| Granting admin roles to fix access errors | Workload can perform unintended actions |
| Requesting a token for every API request | Adds unnecessary dependency and load on Keycloak |
| Keeping tokens too long to reduce load | Extends the window of exposure if leaked or permissions change |
| Rotating a secret and assuming all old access stopped | Unexpired access tokens may still be accepted by APIs |
| Placing secrets in frontend code or logs | Unauthorized parties can impersonate the client |

## 15. Practical Scenario

A reporting job initially used the accounting team lead's account to call the API. When that person transferred departments, their password was changed and the job broke. Audits also could not distinguish requests made by that person from requests made by the job.

The platform team created a `daily-report-job` client with a service account in the production realm. The service account was given only the `invoice-read` role for `billing-api`; the token carried the appropriate audience. Credentials were delivered to the workload via the platform's secret mechanism.

The API verifies the issuer, expiration, audience, and permissions, while filtering data to the granted business scope. The job reuses valid tokens and requests new ones on an appropriate schedule.

During testing, tokens missing the role and tokens intended for other APIs were rejected. The operations team tested credential rotation, confirmed the old credential could not obtain new tokens after the transition period, and documented the policy for already-issued access tokens.

As a result, the job has its own identity and lifecycle, least privilege, and an explainable audit trail without relying on personal accounts.

## 16. Completion Criteria

A properly designed service account should have:

- A client with a clear owner and purpose.
- Credentials protected within an appropriate workload environment.
- Service account roles and issuance scope restricted to actual needs.
- Audience and claims matching the target API.
- API token verification checking both permissions and resource scope.
- Testing of both allowed and denied cases.
- Verified rotation, monitoring, and revocation procedures.
- Clear understanding of the difference between blocking new token issuance and blocking existing tokens.

Machine identities allow Keycloak to manage automated access under the same core principles of identity management: knowing who is acting, for what purpose, to what extent, and how that access is revoked.
