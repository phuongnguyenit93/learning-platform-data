# Automated Client Registration and Registration Permissions

Automated client registration allows an application deployment system to create integration configurations with Keycloak without an administrator manually re-entering every field. However, creating a client creates a participant in a trust relationship: the new client has an identifier, endpoints, protocol capabilities, and potentially its own credentials.

Therefore, the question is not just which API to call. You must determine who is allowed to create clients, in which realm, which callbacks and capabilities may be declared, who manages the client afterward, and how configurations are revoked when the application ends.

## 1. Lesson Objectives

After this lesson, you will be able to:

- Distinguish provisioning via Admin REST API from Dynamic Client Registration.
- Explain the roles of initial access tokens and registration access tokens.
- Separate client creation permissions, single-client management permissions, and broad realm administration permissions.
- Design policies restricting endpoints, scopes, mappers, and capabilities of new clients.
- Handle retries, credential protection, registration token rotation, and ephemeral environment lifecycles.
- Test both permitted registrations and requests that must be rejected.

Examples use Keycloak with OIDC, independent of language or framework. Exact registration capabilities and policies must be verified on the deployed Keycloak version; do not assume every UI shares the same field names or initial defaults.

## 2. Why Is Client Creation a Sensitive Permission?

A new client can define:

- Which redirect URIs receive authentication results.
- Application type, secret-keeping capability, and client authentication method.
- Permitted grants or capabilities.
- Client scopes, mappers, and user data requested per policy.
- Audiences, roles, and related integration settings.
- Owner and credentials for subsequent operations.

Creating a client does not automatically grant all permissions in the realm. However, an overly broad client configuration can open a token issuance path or receive data mismatched with the application's trust level.

For example, a pipeline that only needs to create clients for preview environments should not simultaneously be allowed to edit callbacks of a production finance app or create a service account with realm-wide administrative privileges.

Registration permissions must be designed around task scope, not on the assumption that "this is just configuration data."

## 3. Two Different Automation Approaches

### 3.1. Admin REST API

A provisioning service granted appropriate administrative permissions calls the Admin REST API to create and manage clients.

```text
Authenticated pipeline
  -> provisioning service or Admin REST API
  -> client in target realm
```

This approach fits when the organization manages configurations centrally, needs specific Keycloak fields, and has processes controlling the service's administrative permissions.

Administrative endpoints typically live under paths like:

```text
/admin/realms/{realm}/clients
```

The token used here is one accepted for the corresponding administrative operation. It is not the registration access token of Dynamic Client Registration.

### 3.2. Dynamic Client Registration

Keycloak has a client registration service, including a provider using OIDC Dynamic Client Registration metadata and a provider using Keycloak's own representation depending on deployment capabilities.

Example paths:

```text
/realms/{realm}/clients-registrations/openid-connect
/realms/{realm}/clients-registrations/default
```

The two providers do not share the same JSON. The OIDC provider uses protocol metadata names, while the `default` provider uses Keycloak's client representation.

### Comparison

| Criterion | Admin REST Provisioning | Dynamic Client Registration |
|---|---|---|
| Purpose | API-based configuration administration | Register and manage client registrations via the corresponding service |
| Format | Keycloak administrative representation | OIDC metadata or selected provider representation |
| Common credentials | Access token with appropriate admin rights | Initial access token, registration access token, or supported mechanism |
| Scope to control | Create, read, update, delete permissions in admin system | Registration rights, registration policies, and per-client management |
| Risk when over-privileged | Service can modify many clients outside needs | Creating clients or editing registrations outside allowed scope |

Do not choose Dynamic Client Registration and assume it automatically replaces all governance mechanisms. Nor grant realm-wide admin tokens merely because that makes one client-creation call easy to run.

## 4. Token Types Must Not Be Confused

| Credential Type | Purpose | Should Not Be Used In Place Of |
|---|---|---|
| Initial access token | Permits initiating a limited number of registrations under configured conditions | Long-lived app credentials or permission to edit all clients |
| Registration access token | Manages the associated client's registration via corresponding service | Access token calling business APIs |
| Client secret or client credential | Client proves identity in configured protocol | Client registration administration rights |
| Administrative access token | Performs granted administrative operations | Narrow registration permission when broad scope isn't needed |
| User/service access token | Calls APIs within granted scope | Permission to create new trusted applications |

Having "access token" in the name does not give these values the same purpose or permission scope. Systems must store them in appropriate locations with appropriate access controls.

For example, rotating a client secret should not be treated as invalidating a compromised registration access token. The two credentials serve two different paths and must be handled via their respective mechanisms.

## 5. Initial Access Tokens: Bounded Creation Rights

An initial access token is a mechanism allowing a party to initiate client registration. In Keycloak, issuance typically allows setting a lifetime and permitted creation count per configuration.

Example internal policy:

```text
Realm: staging-apps
Recipient: authenticated deployment pipeline
Purpose: create client for an approved deployment
Lifetime: short, matching task need
Creation count: only enough for assigned task
```

Lifetime and quota values must be chosen realistically; do not treat illustrative numbers as safe defaults for every system.

### Initial Access Tokens Do Not Replace Metadata Policies

A token usable to create only one client can still create a dangerous client if the request is allowed to declare overly broad callbacks or capabilities.

Both layers are needed:

```text
Permitted to perform registration
AND registration metadata falls within allowed policy
```

Creation quotas limit quantity. They do not verify hostname ownership, grant necessity, or permission to receive user data.

### Managing Issuance and Revocation

Do not place long-lived shared initial access tokens across repositories. Know to whom tokens were issued, for what task scope, and who can read them.

Expiring or revoking creation rights does not automatically delete clients already successfully created earlier. Resulting client inventories still need tracking and handling per application lifecycles.

If a token is exposed, inspect registrations created via that mechanism during the relevant window rather than merely issuing a new token and ignoring old clients.

## 6. Registration Access Tokens: Managing Registration After Creation

Upon successful registration, the response may provide a registration access token and registration management URI depending on the provider and protocol used.

Overview of roles:

```text
Initial access token
    -> create client
    -> receive client info and registration management credential

Registration access token
    -> read or modify associated client's registration
    -> delete registration per supported mechanism
```

Do not issue a registration access token to a user's browser just because the registered client is a web app. Registration management credentials must remain on the component responsible for client administration.

### Preparing for Token Rotation

Keycloak includes mechanisms that rotate the registration access token during use according to registration service behavior. Do not build tools on the assumption that this value will always stay static.

When a response returns a new token, save the new token securely and use it for subsequent requests per version/provider rules. If concurrent tasks manage the same client, coordinate to avoid one task using a stale value.

Do not log the new token to make it "easy to find again." Store it in secrets management with atomic updates or serialized operations per client.

### Single-Client Management Rights Still Need Content Limits

Registration access tokens typically bind to a specific registration, avoiding granting admin rights over all clients. Yet being permitted to edit one registration does not mean every metadata change should be accepted.

Policies must still govern callbacks, capabilities, scopes, and sensitive fields allowed to change post-creation.

## 7. Anonymous Registration Is Not a Default Fit for Every Realm

The registration service may have mechanisms for handling anonymous requests alongside registration policies per deployment. Do not infer from an endpoint's existence that any external party may create clients unconditionally.

Before permitting any form of anonymous registration, explicitly define the usage model and applied constraints.

In many internal systems, the sensible direction is requiring an auditable registration identity or credential, rather than opening trusted app creation to everyone on the network.

Policies for authenticated requests and anonymous requests can be configured separately. Check both; locking down one path does not guarantee the other shares the same constraints.

Do not rely on "nobody knows the endpoint URL yet" as a registration control mechanism.

## 8. Registration Policies and Client Policies

The two policy groups are related but not identical.

| Policy Group | Primary Area of Consideration |
|---|---|
| Registration policies | Acceptance conditions and configuration limits when registering or managing client registrations via corresponding mechanisms |
| Client policies and protocol configurations | Conditions clients must satisfy in supported contexts and flows |

Depending on version and provider, registration policies may support limiting hosts, client counts, client scopes, protocol mappers, client status, or options like broad role scopes. Inspect the actual policy set rather than assuming every item behaves identically.

### Business Conditions to Express

1. In which realm and environment is the client created?
2. Who owns the application and has permission to request creation?
3. Which callbacks, origins, and endpoints are accepted?
4. Which public/confidential types and authentication methods are allowed?
5. Which grants, service accounts, and advanced features are enabled?
6. Which client scopes and mappers are used?
7. Whether Full Scope Allowed and which permission scopes are permitted.
8. Client count and lifetime matching needs.

If built-in policies cannot express a critical condition, an intermediary provisioning service may be needed to enforce checks before calling Keycloak with the narrowest suitable permission. Do not assume a well-named policy satisfies all requirements.

### Do Not Confuse Host Checks with Application Ownership

A request arriving from an allowed host does not prove the caller owns every declared callback. Also understand whether the policy inspects source address, URIs inside metadata, or another attribute.

Network origin, callback domain, environment, and application owner are distinct conditions.

## 9. Controlled OIDC Registration Example

Suppose a pipeline is permitted to create a backend web client in realm `staging-apps`. It calls the OIDC provider with an initial access token issued for the task.

```http
POST /realms/staging-apps/clients-registrations/openid-connect
Authorization: Bearer <initial-access-token>
Content-Type: application/json

{
  "client_name": "inventory-web-staging",
  "redirect_uris": [
    "https://inventory-staging.example.internal/oidc/callback"
  ],
  "grant_types": ["authorization_code"],
  "response_types": ["code"],
  "token_endpoint_auth_method": "client_secret_basic"
}
```

This is illustrative metadata for an app with a backend holding credentials. Do not use secret-based methods for a public client just because the example includes that field.

The request must also satisfy live policies. If PKCE enforcement, scope limits, or other conditions that standard metadata does not fully express in the deployment are needed, enforce them via appropriate policy or configuration mechanisms and verify afterward.

### Treat the Response as the Authoritative Source

A successful response may include fields like:

```json
{
  "client_id": "<server-returned-id>",
  "client_name": "inventory-web-staging",
  "client_secret": "<if-issued>",
  "registration_access_token": "<registration-management-credential>",
  "registration_client_uri": "<registration-management-uri>"
}
```

This is an abbreviated response; actual fields depend on client type, provider, and configuration.

Do not treat `client_name` as guaranteed to set `client_id` to the exact same string. Save the identifier actually returned by the server. Do not assume public clients always receive a secret or that a secret only needs saving in logs.

Management URIs and credentials must only be used over connections to the configured trusted server. Tooling must verify the response belongs to the expected transaction and environment.

## 10. Do Not Mix API JSON Formats

Common fields have different names:

| Meaning | OIDC DCR Metadata | Keycloak Admin Representation |
|---|---|---|
| Client identifier | `client_id` in related protocol data, often server-returned on creation | `clientId` per admin model |
| Display name | `client_name` | `name` per corresponding representation |
| Callbacks | `redirect_uris` | `redirectUris` |
| Grants and response types | `grant_types`, `response_types` | Capabilities and config fields per Keycloak model |

This table distinguishes models, not serving as a complete converter. An OIDC field does not necessarily map one-to-one to an Admin Console toggle.

Do not send an Admin REST payload to the OIDC provider and assume unrecognized fields will be processed properly. Tooling must explicitly match endpoint, schema, and server-accepted fields.

After creation, read back or check the effective configuration to confirm callbacks, capabilities, scopes, and status match the target. HTTP success does not prove all business policy conditions were realized as expected.

## 11. Scoping Permissions for a Provisioning Service

An architecture may use an intermediary service:

```text
Requesting person or pipeline
  -> authenticate to provisioning service
  -> verify app ownership and environment
  -> normalize metadata per reviewed template
  -> call Keycloak with appropriate credential
  -> store identifier, secrets, and evidence
```

The service should not act merely as a proxy accepting arbitrary JSON and forwarding it with broad admin privileges.

### Limits to Consider

- Operate only on assigned realms.
- Use only necessary APIs and operations.
- Do not modify production clients if serving only preview or staging.
- Do not assign realm admin rights to new clients.
- Do not let callers pick arbitrary protocol mappers or sensitive scopes.
- Do not return registration management credentials to parties without need.
- Record owner and deletion conditions immediately upon creation.

A service account's client administration privileges can be broader than expected if selecting a built-in admin role solely by name. Verify effective permissions and version-supported authorization mechanisms; do not assume "manage clients" means only creating clients for oneself.

### Separate Request Permission from Execution Permission

A pipeline can be allowed to request a predefined configuration, while the provisioning service holds Keycloak credentials. This prevents callers from directly declaring arbitrary callbacks or capabilities.

If a pipeline directly holds an initial access token or admin access token, the token's scope and server policies must be sufficiently restrictive for that model.

## 12. Retries, Timeouts, and Duplicate Clients

A client creation call can time out after the server already created it successfully. If tooling retries immediately, logically duplicate clients or unmanaged extra credentials may appear.

Do not assume DCR endpoints support a tool-defined idempotency key. Identical display names are also not proof of the same registration.

### Designing Reconciliation

The orchestration system should store:

```text
internal requestId
application and environment
realm and provider
request submission state
actual client_id upon success
credential storage location
owner and revocation time
```

After an ambiguous timeout, reconcile via authorized mechanisms and reliable correlation data before deciding to recreate.

With Admin REST provisioning, deterministic client identifiers can be designed per organizational rules and checked for conflicts before creation. However, matching names do not allow overwriting a client belonging to another application.

### Save Credentials and State Atomically in the Same Workflow

If a client was created yet saving the secret failed, do not mark the task complete. A reconciliation-needed state is required, along with handling the credential or deleting the unused registration under appropriate permissions.

Never work around this by printing every secret to the screen for operators to copy manually.

## 13. Automated Client Lifecycle

Creation is only the beginning. An automated client needs:

| Phase | Items to Manage |
|---|---|
| Request | Caller permissions and application purpose |
| Creation | Metadata, callbacks, capabilities, scopes, and registration rights |
| Handover | Actual identifier, credentials, and right recipient |
| Change | Owner, endpoints, keys, scopes, and review conditions |
| Rotation | Client credentials and registration management tokens per respective mechanisms |
| Decommission | Stop token issuance or access per plan; handle sessions and credentials |
| Deletion | Delete registration, clean secrets, inventories, and related configs |

### Previews and Ephemeral Environments

A destroyed preview environment whose client still retains callbacks can leave an unmanaged trusted address. If the hostname or hosting is later taken by another party, the risk goes beyond leftover resources.

Bind clients to deployments and lifetimes per policy. Cleanup tasks must check exact ownership and status, avoiding accidentally deleting production clients due to similar names.

Initial access token expiration is not a client expiration mechanism. Separate cleanup or lifecycle governance workflows are mandatory.

### Disabling and Deleting Do Not Handle All Old Tokens Automatically

Disabling or deleting a client affects corresponding protocol operations, yet do not assume all already issued access tokens are immediately rejected by every API.

Behavior depends on token lifetimes, sessions, refresh mechanisms, API verification, and revocation needs. During incidents, investigate existing access paths separately from blocking new registrations or issuances.

## 14. Registration Permission Test Matrix

In a test realm, prepare actors with differing permissions.

| Case | Result to Verify |
|---|---|
| No credential, policy disallows anonymous | Cannot create client |
| Valid initial access token and policy-compliant metadata | Client created within scope |
| Expired or quota-exhausted initial access token | Cannot create further |
| Token used on wrong realm or endpoint | Rejected out of scope |
| Callback outside approved domain/endpoint list | Request rejected or handled per enforced policy, never widening trust unintentionally |
| Requesting capability outside allowed template | Client not created with that capability |
| Requesting disallowed mapper or client scope | Does not receive out-of-contract data or permission scope |
| Client A's registration access token used for B | Cannot manage B's registration |
| Using client secret instead of registration management token | No management permission inferred from protocol credential |
| Registration token rotated yet tool uses old value | Detected and handled per actual rotation behavior |
| Concurrent updates on one registration | Does not lose new token or overwrite configs unexpectedly |
| Timeout after creation request | Does not create duplicates without reconciliation |
| Preview environment ends | Client and related secrets handled per lifecycle |

Beyond checking whether the API returned success or error, read back effective configuration and test flows the client is allowed to run. Simultaneously test out-of-contract grants, endpoints, and data scopes to confirm they are blocked.

## 15. Observability and Evidence

For every creation or modification request, it must be possible to answer:

- Who or which pipeline requested it?
- Which application and environment were created?
- What are the actual realm, provider, and client ID?
- Which policy or template was applied?
- Which callbacks, capabilities, and scopes were accepted?
- To whom and where were credentials delivered, without recording secret values?
- When must the client be reviewed or deleted?
- Did the request experience retries, timeouts, or need reconciliation?

Admin event configs, registration service data, and provisioning logs must be verified per deployment. Do not assume a single event source records all activities across all providers.

Do not log Authorization headers, initial access tokens, registration access tokens, or client secrets. If responses must be saved to inspect schemas, strip secret fields before storing anywhere others can read.

Monitor anomalies such as spikes in client count, many new callbacks on unfamiliar domains, bulk capability changes, or a registration credential appearing in out-of-scope pipelines.

## 16. Handling Compromised Registration Credentials

### Compromised Initial Access Token

Stop or revoke creation capability via supported mechanisms, inspect clients created within the related scope, and review their metadata. Do not merely replace the token and let all spawned clients keep operating without reconciliation.

### Compromised Registration Access Token

Handle the management credential of that exact registration via appropriate admin mechanisms. Audit changes made to callbacks, capabilities, scopes, mappers, and client settings.

If the client's protocol credentials could have been changed or exposed in that process, handle them separately. Rotating the management token does not replace checking client authentication secrets or keys.

### Compromised Provisioning Admin Access Token

Investigation scope depends on the service's effective permissions: it may extend beyond one registration. Check other clients that could have been created, edited, or deleted, as well as privilege changes if the token held related permissions.

In every case, blocking new requests does not resolve already issued access or tokens. Incident plans must examine all actually impacted systems.

## 17. Common Mistakes

| Mistake | Correction |
|---|---|
| Client creation is a low-sensitivity config operation | Review as a change to trust relationships |
| Short-lived initial access token makes all metadata safe | Combine token limits with content policies |
| Registration access token is the client secret | Separate purpose, storage, and revocation |
| Sending Admin REST JSON to OIDC provider | Select exact endpoint and schema |
| `client_name` guarantees created client ID | Store official identifier returned by server |
| All pipelines share one broad admin token | Separate scope, identity, and permissions by job |
| Timeout means definitely not created | Reconcile before retrying to avoid duplicate registrations |
| Token rotates without atomic saving | Serialize operations and update secrets safely |
| When initial access token expires, client expires | Manage client lifecycle separately |
| Testing only creation success | Test prohibited requests and effective configurations |
| Preview deleted means no callback cleanup needed | Revoke clients and trusted addresses alongside hosting lifecycle |

## 18. Self-Assessment Questions

1. When should Admin REST provisioning be used, and when should Dynamic Client Registration be considered?
2. How do initial access tokens and registration access tokens differ in lifecycle stage and usage scope?
3. Why does limiting registration count not replace checking redirect URIs?
4. What should a provisioning service verify before sending metadata to Keycloak?
5. Why should client name not be treated as a default idempotency key?
6. When a registration management token rotates, how must tooling handle storage and concurrency?
7. If an initial access token was revoked, what other resources may need investigation or cleanup?
8. Why must anonymous registration policies be distinguished from authenticated registration policies?
9. What lifecycle metadata should a preview client carry right from creation?
10. Why does HTTP success not prove a new client has the right permission and capability configurations?

Automated client registration is effective when creation permissions are bounded, metadata is validated, and management credentials are kept in the right place. Treat every registration as an object with a clear owner, trust scope, and lifecycle. Then automation reduces manual effort while preserving auditability, revocation, and reconciliation.