# Dynamic Client Registration and Registration Permissions

## Goal and Context

When managing many applications or deployment instances, manually creating clients in the Admin Console can become a heavy operational step. Dynamic Client Registration (DCR) allows software to submit metadata to a registration service and receive a client ID along with accepted configuration details.

Automation does not mean anyone may create arbitrary clients. A client carries redirect URIs, scopes, authentication methods, and configurations that affect tokens; registration rights are therefore permissions requiring governance.

After this lesson, learners can:

- Distinguish DCR from user registration and from the Admin REST API.
- Choose credentials for client creation and post-registration client management.
- Understand how proposed metadata differs from server-accepted metadata.
- Constrain URIs, scopes, mappers, client counts, and client lifecycles.
- Design an audited DCR workflow with token rotation handling and permission verification.

Examples use HTTP/JSON and pseudocode, independent of language or framework. This lesson does not register clients against a live system.

## 1. DCR Registers Software, Not User Permissions

A client is an application or software instance participating in OAuth/OIDC. DCR creates or manages client details so that software can interact with the authorization server.

Basic flow:

```text
Authorized to use registration endpoint
→ Submit client metadata
→ Server validates permissions and policies
→ Receive client ID, accepted metadata, and credentials if applicable
→ Use client in permitted OAuth/OIDC flows
```

RFC 7591 describes registering metadata and returning client details; permission to use a registration endpoint does not equate to access to every protected resource. See [OAuth 2.0 Dynamic Client Registration](https://www.rfc-editor.org/rfc/rfc7591.html).

Three concerns to separate:

| Concern | Result |
|---|---|
| Client registration | Server knows the application and its metadata |
| Granting client registration/management rights | A principal or token is permitted to perform corresponding admin operations |
| Granting access rights to client/user | Scopes, roles, consent, audiences, and policies govern resource access |

A newly created client does not automatically become an organization member, realm administrator, or tenant data owner. If the system must bind clients to tenants, a separately governed process and mapping are required.

## 2. Choose the Right Endpoint and Metadata Format

Keycloak's OIDC DCR endpoint has the form:

```text
https://id.example.test/realms/workforce/clients-registrations/openid-connect
```

The registration endpoint can be obtained from the trusted issuer's discovery document. Check [Using the client registration service](https://www.keycloak.org/securing-apps/client-registration).

Keycloak historically provided multiple registration providers with different formats. As of 26.8, the `default`, `install`, and SAML Entity Descriptor providers are marked deprecated in documentation; new integrations should choose standard OIDC DCR or the Admin REST API depending on requirements.

Do not mix two representation styles:

```text
OIDC metadata: redirect_uris, client_name, token_endpoint_auth_method
Keycloak representation: clientId, redirectUris, publicClient, ...
```

Sending an Admin REST API body to the OIDC provider does not mean fields will be interpreted identically. Consult the schema and support level of the exact endpoint and version.

If full Keycloak-specific configuration management is required, the Admin REST API may be better suited. However, changing the client-creation path also changes which permission layer and policies apply; verify that administrative path as well.

## 3. Four Credentials Commonly Confused

| Credential | Primary purpose | Should not be used as |
|---|---|---|
| Initial Access Token (IAT) | Allows creating new clients within configured lifetime and count limits | A token to edit arbitrary clients or call business APIs |
| Registration Access Token (RAT) | Manages registration of a specific client per service capabilities | Realm-wide administrative permission |
| Access token of user/service account with appropriate rights | Performs granted registration operations | Proof every user in the realm may register clients |
| Client secret or client credential | Authenticates the client at the token endpoint per config | A registration management credential substituting for RAT by default |

An ID token is also neither a client registration nor a client administration credential.

### 3.1. Initial Access Tokens Constrain Creation Rights

Keycloak supports IATs with expiration and limits on how many clients can be created. The token value must be stored securely upon issuance; never distribute a long-lived, high-quota IAT as a shared credential across multiple partners.

For example, a design decision might issue an IAT for one specific registration request with a short lifetime and small quota. Exact numbers must reflect operational reality, not generic Keycloak defaults.

Expiration and quotas do not replace metadata validation. A party holding a valid IAT must still be prevented from registering out-of-scope redirect URIs, scopes, or token configurations.

### 3.2. Registration Access Token Is Authority to Manage One Registration

After registration, the service may return a RAT and a client management URI. The RAT allows reading/updating/deleting that client configuration per applied protocol and policies.

RFC 7592 describes registration management with `registration_client_uri` and `registration_access_token`. See [Dynamic Client Registration Management](https://www.rfc-editor.org/rfc/rfc7592.html).

RAT can modify sensitive settings, so protect it like a scoped administrative credential. Never store it alongside public configuration files merely because the client ID is public data.

### 3.3. Bearer Access Tokens Need Matching Registration Permissions

The registration service may also accept an access token from a user or service account with corresponding permissions. Creation, viewing, and updating/deleting are distinct permissions.

If only client creation is needed, select a principal with appropriate create rights rather than granting full realm privileges. Do not assume Admin REST API audience/scope requirements apply identically to every Client Registration Service endpoint; these are separate surfaces requiring version-specific verification.

## 4. Controlled Registration Workflow

A governance model might be:

```mermaid
sequenceDiagram
    participant Team as Deploying team or system
    participant Owner as Platform governance team
    participant DCR as Keycloak DCR
    participant Store as Protected credential store
    Team->>Owner: Propose application, URIs, and needed scopes
    Owner->>Owner: Verify owner and registration scope
    Owner-->>Team: Scoped IAT or approved registration mechanism
    Team->>DCR: POST metadata + registration credential
    DCR->>DCR: Validate token, quota, and metadata policies
    DCR-->>Team: Accepted client metadata + management info
    Team->>Store: Store credentials and ownership linkage
    Team->>Team: Verify login, callbacks, scopes, and operations
```

This diagram is a sample flow, not a requirement that every deployment use the same approval portal. What matters is knowing who is allowed to register which software and who owns that client's lifecycle.

Before registration, determine:

- Permitted target realm/issuer.
- Application owner and deployment environment.
- Public vs. confidential client, based on ability to safeguard credentials.
- Required redirect/logout URIs, grants, and scopes.
- Policy for issuing/storing RATs and client credentials.
- How to handle cases where registration succeeds yet deployment fails.
- Review milestones or cleanup for unused clients.

Never bundle a multi-client IAT or administrative RAT into a frontend bundle for arbitrary instances to use. If registration happens from a user-agent, explicitly design permissions and limit what data the user-agent receives.

## 5. Example OIDC Registration Request and Response

Assuming an approved server-side web app with a valid IAT:

```http
POST /realms/workforce/clients-registrations/openid-connect HTTP/1.1
Host: id.example.test
Authorization: Bearer <initial-access-token>
Content-Type: application/json
Accept: application/json

{
  "client_name": "Partner Billing Portal",
  "redirect_uris": [
    "https://billing.partner.example.test/oidc/callback"
  ],
  "grant_types": ["authorization_code", "refresh_token"],
  "response_types": ["code"],
  "token_endpoint_auth_method": "client_secret_basic",
  "scope": "openid profile"
}
```

URLs and metadata are illustrative; the server accepts only values meeting realm capabilities and policies. Do not add grants or scopes merely because the field allows sending an array or string.

Illustrative response:

```json
{
  "client_id": "generated-client-id",
  "client_name": "Partner Billing Portal",
  "client_secret": "<secret-if-issued>",
  "registration_client_uri": "https://id.example.test/realms/workforce/clients-registrations/openid-connect/generated-client-id",
  "registration_access_token": "<registration-access-token>",
  "redirect_uris": [
    "https://billing.partner.example.test/oidc/callback"
  ],
  "grant_types": ["authorization_code", "refresh_token"],
  "response_types": ["code"],
  "token_endpoint_auth_method": "client_secret_basic"
}
```

Not every client type receives a client secret; public clients cannot keep a secret distributed to end users confidential. Verify server-returned metadata and actual client type rather than retaining only the submitted request body.

This example does not specify a standard OIDC field named `require_pkce`. To enforce PKCE or other security policies, use mechanisms supported by Keycloak and your version—such as appropriate Client Policies—then verify the live flow.

Successful registration only proves the configuration was created. Verify accurate callbacks, token endpoint authentication, scopes/audiences, and logout behavior per application requirements.

## 6. Registration Rights Must Not Allow Arbitrary Metadata

Metadata can alter credential and data paths:

| Metadata/capability | Risk to constrain |
|---|---|
| Redirect URI | Authorization codes or login results sent to unauthorized destinations |
| Post-logout/logout endpoint | Misdirection or outbound calls to ungoverned destinations |
| JWKS URI, request URI, or related URLs | Server may reach unexpected network addresses |
| Grant types and authentication method | Application enabled for unsuitable flows |
| Client scopes | Pulls in unintended permissions, mappers, or data |
| Custom protocol mappers | Ability to shape sensitive claims/tokens |
| Web origins | Allows scripts on other origins into browser flows |
| Client logo/name | Misleading application identity or untrusted content sources |

Design principles:

- Verify domain/URI ownership via organizational process, not merely URL syntax checks.
- Use explicit origin/host/pattern allowlists and check exact host boundaries.
- Never treat broad wildcards as a workaround for deployment environment differences.
- Restrict server-fetched URLs alongside architectural outbound controls.
- Allow only genuinely required scopes and mappers; inspect configurations inside those client scopes.
- Separate configurations across development, staging, and production.

An innocuously named scope can still contain role scope mappings or broad mappers. Permitting a scope attachment is granting a configuration bundle, not merely accepting a label.

Also never treat end-user consent as a substitute for governing metadata. User consent acceptance does not make an unsafe redirect URI or server-fetched URL safe.

## 7. Client Registration Policies and Client Policies Must Be Distinguished

Keycloak provides registration policies covering trusted hosts, consent, mappers, client scopes, full scope, client count limits, or disabled-after-creation states. Verify names and defaults against your deployed version.

A policy configuration must answer:

```text
What is authenticated registration permitted to do?
What is anonymous registration permitted to do?
Do creation and updates share identical URI/scope limits?
Through which endpoints do policies apply?
Are new clients active immediately or pending approval?
```

Per current documentation, Trusted Hosts defaults to an empty allowed-host list, so anonymous registration is constrained under that policy. Do not rely on defaults as a substitute for testing the endpoint from unexpected sources.

An important point: Client Registration Policies apply to the Client Registration Service; they do not automatically run on every Admin REST API request. If a system allows creating/updating clients through both paths, ensure security requirements are enforced on each path.

Client Policies are a separate mechanism capable of enforcing broader requirements via conditions/executors depending on version. Do not assume similar names imply identical scope across the two policy sets.

Descriptions and limits of registration policies appear in [Keycloak Client Registration source documentation](https://github.com/keycloak/keycloak/blob/main/docs/guides/securing-apps/client-registration.adoc). Specifically, adding mappers may be constrained by both registration policies and realm settings; do not resolve that by allowing all mappers.

## 8. Anonymous Registration Does Not Mean Anonymous Management

Standards and Keycloak may support unauthenticated registration if policy permits. That is an architectural choice requiring deliberate intent, quotas, and strict metadata controls.

Even when creation is allowed anonymously, reading/updating/deleting the created client still requires a management credential per protocol. A client's RAT is a scoped credential, not proof that remaining policies can be bypassed.

Under Keycloak's model, anonymously originated registrations can remain subject to anonymous policies when managed via RAT. Consequently, creating successfully then updating from another host or attempting to disable consent may still be rejected per configuration.

CORS must also be configured if registration originates from a browser. Allowed origins do not replace registration authorization; non-browser clients are not restricted by CORS the way JavaScript is. Never open all web origins to work around a token or metadata policy error.

Across multiple partners/tenants, enforce quotas and owner-based tracking. A realm-wide total client limit does not answer how many clients each partner may create.

## 9. Managing Registrations and Token Rotation

When `registration_client_uri` is provided, use it strictly within configured trusted issuers/endpoints:

```http
GET /realms/workforce/clients-registrations/openid-connect/generated-client-id HTTP/1.1
Host: id.example.test
Authorization: Bearer <registration-access-token>
Accept: application/json
```

For updates/deletes, use operations and payloads supported by the provider; do not send Admin API Keycloak-representation JSON directly to the OIDC endpoint.

Some deployments enable RAT rotation. When an operation returns a new RAT, the tool must persist the latest credential alongside registration state consistently. Rotation behavior can vary by provider, operation, and policy; do not assume every GET across every provider consumes the token identically to an update.

Handling pattern:

```text
Lock or coordinate management operations on a single client.
Read registration URI and current RAT from credential store.
Send approved operation.
Check returned status and server metadata.
If a new RAT is returned: persist atomically with new state version.
If outcome is unclear: reconcile state before retrying.
```

This is a conceptual flow, not a library API. Two workers using the old RAT concurrently can cause errors or lose management access after rotation if they overwrite each other's credentials.

Lost or exposed RATs require an authorized administrative recovery/revocation workflow per version capability. Do not issue another IAT and create a duplicate client just to avoid handling the old registration.

## 10. Retries, Ownership, and Cleanup Must Accompany Registration

A timed-out POST may already have created the client on the server. Blind retries can create multiple clients, exhaust quotas, and leave unmanaged credentials behind.

Record registration requests with conceptual fields such as:

```yaml
requestId: partner-billing-staging-0042
ownerReference: platform-team-billing
issuer: https://id.example.test/realms/workforce
environment: staging
approvedRedirects:
  - https://billing.partner.example.test/oidc/callback
registrationStatus: planned
clientReference: NOT_YET_ISSUED
credentialReference: NOT_YET_STORED
reviewAt: PER_ORGANIZATION_POLICY
```

This is an illustrative application schema, not a Keycloak config file. Actual token/secret values belong in a protected vault, never in this public tracking record.

After an uncertain failure, use ownership metadata and appropriate administrative channels to reconcile. Never adopt an arbitrary client with a matching name as the outcome of a response-lost request.

When an application retires, define procedures to disable/delete the client, revoke credentials, handle the RAT, and evaluate session/token impacts per policy. Client deletion also requires strict scoping; never run a cleanup script matching fuzzy names for bulk deletion.

## 11. Auditing and Verifying Registration Permissions

Audits should track who or what mechanism received an IAT, which owner owns a registration request, which client ID was created, what metadata changed, which operations were denied, and which credentials were rotated/revoked via safe references.

Never log full IATs, RATs, client secrets, or `Authorization` headers. Client metadata itself can contain internal URLs and sensitive details requiring restricted sharing.

Recommended verification suite:

| Case | Expected outcome |
|---|---|
| Valid IAT, policy-compliant metadata | Client created within exact scope |
| Expired or quota-exhausted IAT | No additional client created |
| IAT used to edit an existing client | Creation right not treated as edit right |
| Client A's RAT used to manage client B | Denied |
| Update returns new RAT | Tool stores correctly; old token handled per policy |
| Two workers use same RAT | Does not lose management state or overwrite new token |
| Redirect/JWKS URI outside approved scope | Blocked by designed policy |
| Request for out-of-list scope/mapper | Gains no unintended permissions or config |
| Anonymous request from disallowed source | Denied per policy |
| Creation succeeds but update attempts broadening metadata | Update remains subject to corresponding controls |
| Go via Admin API instead of DCR | Security requirements verified along that path too |
| Timeout after POST | Retry/reconciliation leaves no unowned duplicate client |

These cases are implementation criteria, not test runs executed in this lesson.

DCR delivers value when automated client creation is paired with clear permissions, metadata governance, and owned lifecycles. IAT bounds initial creation, RAT bounds management of a specific registration, and policies govern acceptable configurations. These layers must work together so convenient registration never becomes an uncontrolled privilege expansion path.