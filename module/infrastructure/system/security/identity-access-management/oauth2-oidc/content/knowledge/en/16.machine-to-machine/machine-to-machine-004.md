# Do Not Infer User Identity from Application Tokens

In OAuth 2.0 and OpenID Connect (OIDC), an application or service can call an API on its own behalf without a signed-in user. This is the machine-to-machine (M2M) model, commonly used for background jobs, internal services, schedulers, data processing pipelines, or communicating workloads. In this case, the access token expresses the client/workload's permissions under an agreed authorization mechanism; it does not prove that a specific user initiated the request.

The scope of this lesson covers identity and authorization security in M2M integrations in general: distinguishing application identity from human identity, understanding which grant issued a token, and maintaining the proper context when an API handles a request. The most important principle is **do not infer a user from an application token**. If a token represents a service principal, the API must process the request as an action of that service. To act on behalf of a user, the system must have an explicit delegation flow and the token must carry an authenticated user context.

## 1. Two distinct types of identity

An M2M system typically involves at least two types of principals:

- **Client/workload identity:** the identity of the application, service, job, or workload calling an API. Examples include **billing-worker**, **report-generator**, or a workload running in a cluster.
- **Human user identity:** the identity of an authenticated user, such as an employee opening an application and requesting to view a report.

Both identities may appear together in a delegated request, yet they are not synonymous. The **report-generator** service might run at 02:00 and call the report generation API with nobody logged in. The service's token proves the workload is allowed to invoke that function; the token does not indicate that any employee requested the operation.

| Question | M2M app-only | User-delegated |
|---|---|---|
| Who is authenticated? | Client or workload. | User and the client acting on the user's behalf. |
| Is an interactive user in the transaction? | Not necessarily; typically none. | There is a user context authenticated earlier or within the flow. |
| Whom do the permissions represent? | The application/workload under application permissions. | The user within the scope of permissions delegated to the client. |
| Example | Backup service reading authorized records. | Employee viewing records they themselves are permitted to see. |
| What the API should record | Client/workload as actor or caller. | User as subject; client/service as actor if the protocol provides that context. |

Do not use generic variable names or log fields like `currentUser` for both types. Represent `client_id`, workload identity, user subject, and actor/delegating client explicitly according to the model issued by the Authorization Server.

## 2. Client Credentials represents the application

The OAuth 2.0 Client Credentials Grant is designed for confidential clients accessing resources under the client's own name. The client authenticates with the Authorization Server using a registered method—such as a client secret, private key JWT, or mutual TLS—and requests an access token with appropriate scopes.

Overview flow:

~~~mermaid
sequenceDiagram
    participant W as Workload / Client
    participant AS as Authorization Server
    participant API as Resource Server
    W->>AS: Token request, grant_type=client_credentials
    W->>AS: Client authentication
    AS->>AS: Verify client and app permission policy
    AS-->>W: Access token for granted resource and scope
    W->>API: API request with access token
    API->>API: Verify token and workload permissions
    API-->>W: Result within allowed boundaries
~~~

Example token request:

~~~http
POST /oauth2/token HTTP/1.1
Host: identity.example.net
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <client-authentication>

grant_type=client_credentials&scope=reports.read
~~~

The client sends authentication details using the registered method. Never place client secrets in URLs, logs, source code, container images, or repositories. For workloads capable of holding private keys, `private_key_jwt` or mTLS often avoids distributing a long-lived shared secret across many places. In cloud or orchestration environments, workload identity/federation can issue short-lived identities based on the execution environment instead of embedding static credentials.

The token response may contain an access token, token type, and lifetime. Client Credentials is not an OIDC user login flow: typically there is no ID token, no user UserInfo, and no authenticated human subject in the transaction. Per OAuth 2.0, the Authorization Server should not issue a refresh token for the Client Credentials Grant; the client typically acquires a new access token by re-authenticating when the current token expires.

## 3. Scopes and application permissions are not user permissions

In M2M, scopes such as `reports.read`, `inventory.sync`, or `billing.export` usually represent application permissions the workload is allowed to exercise. Granted scopes depend on client registration, organizational consent/governance, and Authorization Server policy.

Scopes do not prove:

- That a specific user has logged in.
- That that user requested the task.
- That a user has permissions on all objects managed by the API.
- That the client is allowed to pick any user ID and ask the API to act as that person.

For example, **billing-worker** with scope `invoices.read` may be permitted to read invoices within a dataset for reconciliation. That scope does not turn the request into an action by accountant Alice. If the API needs to restrict access by tenant, customer account, or invoice type, the API must enforce additional resource policies.

The Authorization Server and Resource Server must distinguish app permissions from delegated permissions. Scope conventions or separate claims can be used, provided their semantics are defined in the contract between systems; do not infer semantics solely from scope names.

## 4. Reading tokens according to the authorization context

A JWT access token may contain claims such as `iss`, `sub`, `aud`, `exp`, `client_id`, `scope`, or custom claims. Opaque tokens can be checked by the Resource Server via introspection. Claim names and semantics depend on the token profile committed to by the Authorization Server; the API must rely on trusted configuration and contracts rather than guessing meaning from an arbitrary payload.

Points to check:

| Field/claim | Question to answer |
|---|---|
| `iss` | Which Authorization Server issued the token? Does it match the trusted issuer? |
| `aud` | Which API/resource is the token intended for? Does it include the API receiving the request? |
| `exp`, `nbf`, `iat` | Is the token within an acceptable time window? |
| `client_id` | Which client requested or is bound to the token? |
| `sub` | Who is defined as the subject under this token profile: a user or a client/workload? |
| `scope` or `roles` | Which permissions are granted and what do those values mean in this API? |
| `act` or actor-related claims | Is an actor acting on behalf of another subject, and which profile defines this? |
| `jti` | Is there a token identifier for auditing or supporting replay controls? |

**There is no safe rule allowing one to conclude that `sub` is always a human.** For M2M tokens, the subject may represent a client or service principal depending on the Authorization Server's profile. For delegated tokens, the subject may be the user while the client/actor is represented separately. The API must understand the agreed token profile, verifying `client_id`/actor and subject in the right context.

For JWTs, decoding the payload only reveals Base64URL-encoded data; it does not verify the signature. The Resource Server must verify the signature using trusted keys, allowed algorithms, issuer, audience, lifetime, and required claims. For opaque tokens, the API calls introspection over an authenticated channel to check token active state and permission metadata. Do not use an ID token in place of an access token.

## 5. Do not turn client identity into human identity

A dangerous design flaw is taking `client_id` or the workload's `sub` and assigning it to a `user_id` field in business systems. The API then records every workload action as if a specific user performed it. This corrupts the audit trail, can bypass individual permission checks, and creates conditions for a confused deputy attack.

Incorrect example:

~~~text
access_token:
  client_id = invoice-worker
  sub = invoice-worker
  scope = invoices.write

API:
  current_user = token.sub
  update_invoice(owner_user_id = current_user)
~~~

Here, the token only proves `invoice-worker` is a client granted the `invoices.write` permission. It does not prove `invoice-worker` is an employee or the invoice owner. Do not store `invoice-worker` in a `created_by_user_id` or `approved_by_user_id` column as though it were a human.

A proper design keeps context clear:

~~~text
authorization_context:
  actor_type = "workload"
  client_id = "invoice-worker"
  subject_type = "service_principal"
  subject_id = "invoice-worker"
  granted_scopes = ["invoices.write"]
  human_user_id = null

audit_event:
  actor = "invoice-worker"
  actor_type = "workload"
  delegated_user = null
  action = "invoice.update"
~~~

Exact field names depend on the data model, but never populate a fake user ID just to avoid null values. When no user is present, explicitly represent the operation as app-only.

## 6. When acting on behalf of a user is needed

If a service needs to call an API with a user's permissions, Client Credentials does not meet that requirement. The system must use a delegation model supported by the Authorization Server, such as:

- Authorization Code Flow so the user logs in and grants permissions to the client.
- Token Exchange per RFC 8693 to exchange an input token for a token suitable for the target service, if supported by the Authorization Server.
- An on-behalf-of flow defined by the platform/provider, with clear rules on subject, actor, and audience.

In a delegated model, the token must retain the authenticated user context and the client acting on their behalf. The API needs to distinguish:

- **Subject:** the user to whom the delegated access permissions belong.
- **Actor/client:** the application or service making the call on behalf of the subject.
- **Audience:** the specific API authorized to receive the token.
- **Scope/permission:** actions delegated within the granted boundaries.

Example: Alice logs into a reporting app and allows the app to read her reports. The backend calls the Reports API service using an on-behalf-of model. The API can record Alice as the subject and `reporting-backend` as the actor. If the backend instead used Client Credentials, the API would only know the backend has application permissions; it could not infer that Alice made the request.

Never self-attach `user_id` in a request header to simulate delegation. User context must be issued or confirmed by a trusted mechanism and verified by the API; headers sent arbitrarily by a client like `X-User-Id` are not proof of identity.

## 7. Distinguishing app-only and delegated tokens

| Attribute | App-only / Client Credentials | Delegated / On-behalf-of |
|---|---|---|
| Permission source | App permissions granted to the client/workload. | User permissions granted to the client, combined with organizational policy. |
| Human user | Not required. | Has a user subject in the delegation context. |
| Actor | Workload/client. | Workload/client acting on behalf of the subject. |
| `sub` | Per profile, may be client/service principal; do not assume human. | Typically identifies the delegated user per token profile. |
| Audit | Record app/workload as actor; leave human user empty. | Record both user subject and actor/client. |
| Data permissions | Constrained by app permissions and resource policy. | Must satisfy both delegated permissions and the user's resource policy. |
| Token acquisition | Client authenticates directly at token endpoint via Client Credentials. | Involves user authentication/consent or trusted token exchange. |

Grant name is not the only information to inspect. Some systems use token exchange or custom profiles to create tokens for services. The API must know the issuer's token contract and avoid guessing that all tokens from a given client are app-only or delegated.

## 8. Checking permissions at the Resource Server

The Resource Server must make its own authorization decision for each request. A valid access token only proves the token was issued and remains valid per verification checks; it does not implicitly permit every action on every resource.

General process:

1. Receive the bearer access token via the `Authorization` header.
2. Verify the token via JWT validation or introspection depending on token type.
3. Check issuer, audience, lifetime, token type, and client/workload identity.
4. Determine whether the token is app-only or delegated per the configured profile.
5. Check scopes/permissions required for the endpoint.
6. Check tenant, resource ownership, relationships, resource state, and current policy.
7. If it is a delegated request, additionally verify whether the subject and actor are permitted to perform that action.
8. Audit with actor, subject, client, resource, and decision outcome based on factual data.

Do not let clients select a subject via query parameter or header and treat it as an authenticated identity. If the API supports administrative operations across multiple users, that permission must be explicitly defined in app permissions and policies; audit logs must still record the workload as the actor.

## 9. Confused deputy risk

A confused deputy occurs when a broadly privileged service is tricked by a client or caller into performing an unintended action. In M2M, a backend might have permission to read multiple tenants while a caller is only allowed to access its own tenant. If the backend accepts `tenant_id` or `user_id` from a request and uses its own broad permissions without checking relationships, the backend becomes a confused deputy.

Example:

1. `data-exporter` has app permissions to read data across multiple tenants for scheduled jobs.
2. An external client calls the export endpoint and sends `tenant_id=tenant-B`.
3. The backend uses its own M2M access token to read `tenant-B` data.
4. The backend fails to verify whether the caller is authorized to request `tenant-B`.
5. `tenant-B` data is exported unlawfully even though the workload's token is completely valid.

Controls:

- Limit audience and scope per API/function.
- Use separate workload identities per service and environment.
- Do not use credentials of a broadly privileged service for arbitrary callers.
- If a service receives requests on behalf of users, pass verifiable delegation context.
- Enforce tenant/resource policies at the service with data access.
- Do not trust `user_id`, `tenant_id`, `role`, or `X-Forwarded-User` arbitrarily supplied by callers.
- Audit the original caller, workload actor, and delegated subject if present.

## 10. Protecting workload credentials

Client Credentials requires a strong client authentication mechanism. The greatest risk is credentials leaking via repositories, scraped environment variables, container images, logs, memory dumps, CI/CD pipelines, or compromised hosts.

Best practices:

- Prefer workload identity or federation when supported by the platform to reduce static credentials.
- With `private_key_jwt` or mTLS, protect private keys/certificates in a secret manager or suitable hardware-backed key store.
- If client secrets must be used, generate strong random values, store them in a secret manager, distribute under strict access control, and do not share across environments.
- Rotate credentials on schedule and upon signs of compromise; support a short overlap window for non-disruptive transitions.
- Revoke old credentials after verifying the workload uses the new ones.
- Issue a separate client identity per workload, environment, and trust boundary.
- Restrict secret read access; audit accesses and alert on anomalous behavior.
- Never log credentials, tokens, or private keys.

Do not embed client secrets in SPAs, mobile apps, or binaries distributed to end users. Those apps cannot keep secrets long-term; use Authorization Code + PKCE for user login or a workload/native identity model suited to the environment.

## 11. M2M access token lifecycle

M2M access tokens should have lifetimes suited to task duration and risk level. Overly long tokens increase the window of misuse if stolen; overly short tokens can cause excessive token endpoint calls. Clients should cache tokens by issuer, client identity, audience/resource, and scope, requesting a new token only when the old one is near expiration or no longer suitable.

With Client Credentials, clients typically re-authenticate to obtain a new access token when the token expires. Do not store a long-lived refresh token as if that were the default requirement of this grant. If a provider has a custom extension, understand the lifecycle, bindings, and revocation mechanism of that extension.

When a workload is decommissioned or credentials are compromised:

1. Disable the workload identity or client credential at the issuing system.
2. Revoke tokens/consents per mechanisms supported by the Authorization Server.
3. The Resource Server checks token status via introspection, denylist, or appropriate policy mechanisms if immediate revocation is needed.
4. Terminate untrusted jobs, pods, runners, or workload instances.
5. Rotate keys/secrets and update dependent services.
6. Inspect audit logs to determine which APIs, scopes, and data were accessed.

Self-contained JWT access tokens may continue to be accepted until `exp` if the Resource Server only verifies signatures and lacks extra status checks. Therefore, short lifetimes and revocation strategies must align with the system's response-time goals.

## 12. Auditing: recording who did what?

The audit trail must reflect the true identities of actor and subject. For app-only requests, `actor_type` can be `workload` and `subject_user_id` must be empty/not applicable. For delegated requests, record both the delegated user and the executing client/service.

Two illustrative records:

~~~json
{
  "event": "report.generated",
  "actor": {
    "type": "workload",
    "client_id": "report-generator"
  },
  "subject": null,
  "authorization": {
    "mode": "app_only",
    "scopes": ["reports.create"]
  }
}
~~~

~~~json
{
  "event": "report.viewed",
  "actor": {
    "type": "client",
    "client_id": "reporting-backend"
  },
  "subject": {
    "type": "user",
    "issuer": "https://identity.example.net",
    "sub": "user-784"
  },
  "authorization": {
    "mode": "delegated",
    "scopes": ["reports.read"]
  }
}
~~~

These are illustrative structures, not mandatory OAuth/OIDC schemas. Never write access tokens, client secrets, or full authentication credentials into audit logs. Use transaction IDs and token identifiers when event correlation is needed, while protecting logs from tampering and restricting read access.

## 13. Signs that tokens are being misinterpreted

Signs that an API or audit system is conflating workloads with human users:

- Client Credentials tokens are saved into `user_id` or `created_by_user_id` columns.
- The API accepts a client-sent `X-User-Id` without delegation proof.
- Every request from a service account is recorded as a specific employee.
- The API infers user permissions from `client_id`, service name, or application scopes.
- Client Credentials tokens are used to call UserInfo or create user login sessions.
- The API accepts ID tokens as bearer tokens for business endpoints.
- A multi-tenant-privileged service uses those permissions without checking the caller's tenant.
- Audits only log the service or only log the user without distinguishing actor and subject in delegated flows.

When detected, identify the grant type, issuer, audience, client identity, token profile, and API policy before fixing. Do not resolve this by renaming claims or assigning a fake user ID.

## 14. Comprehensive example

A platform has **nightly-reconciliation**, a workload running nightly to reconcile invoices. The workload authenticates with the Authorization Server using workload identity and obtains an access token for the Billing API with scopes `invoices.read` and `invoices.reconcile`. No employee needs to sign in for the task to run.

The Billing API verifies signature or introspection, issuer, audience, lifetime, client identity, and scopes. The API checks whether the workload is permitted to run reconciliation on the specified tenant. The audit log records `nightly-reconciliation` as the actor and does not assign a human user.

In another flow, Alice signs into the admin interface and chooses to view her invoices. The backend uses a delegated token issued via a user flow or trusted token exchange. The Billing API verifies subject Alice and actor `admin-portal-backend`, then checks whether Alice has permission to view the specific invoice. If the backend had only used Client Credentials, the API could not conclude that Alice was the requester.

Both flows can call the same API yet carry different authorization contexts. The Resource Server must maintain that distinction in policy and auditing.

## 15. Principles to remember

1. Client Credentials authenticates the client/workload and grants application permissions; it does not authenticate a user.
2. M2M tokens do not inherently contain a human identity; `sub` must be interpreted according to the issuer's token profile.
3. App permissions and delegated permissions have distinct semantics; scopes do not prove a user requested the action.
4. If acting on behalf of a user is needed, use a trusted delegation/token exchange flow and keep subject and actor distinct.
5. APIs must not infer user IDs from client IDs, service names, scopes, or caller-asserted headers.
6. The Resource Server must independently verify access tokens, audience, issuer, lifetime, client/workload, and scopes.
7. Check permissions on specific tenants and resources, even when the M2M token is valid.
8. Protect workload credentials using identity federation, secret managers, key rotation, and least privilege.
9. Manage token, credential, and workload lifecycles upon expiration, decommissioning, or incidents.
10. Audit app-only actions as workload actions; audit delegated actions with both user subject and actor/client.

In M2M integration, determine whether a token represents a workload or a delegated user before applying policy. When there is no human subject, keep the user field not applicable and record the workload actor accurately. When delegation is present, verify the grant source and keep subject separate from actor. Doing so prevents identity spoofing, reduces confused deputy risks, and ensures audit logs accurately reflect who or what component performed the action.
