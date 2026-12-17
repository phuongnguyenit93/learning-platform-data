# Client Configuration Governance Permissions and Registration Lifecycle

Client registration is the step where an application is identified and configured within an Authorization Server or identity platform. The registration record defines which application is permitted to initiate OAuth/OIDC flows, which grant types it may use, where it may redirect, how it authenticates with the token endpoint, and which permissions it may request. Because this configuration establishes the trust boundary between the application and the authorization system, permissions to create, modify, read, and delete client registrations must be tightly governed throughout the application's entire lifecycle.

This lesson belongs to the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC` module. The module helps distinguish OAuth 2.0 for authorization from OpenID Connect for authentication, and covers authorization codes, PKCE, scopes, access tokens and ID tokens, token verification, session management, consent, refresh and revocation, and attack defenses across web, mobile, and service applications. The content is presented at the general protocol and security architecture level, independent of Java, Spring, or any specific framework.

## 1. What Is Client Registration and Why Does It Need Governance?

**Client registration** is the configuration record used by an Authorization Server to identify an OAuth/OIDC application. Each client typically has a `client_id`. Depending on client type and policy, the record may include:

- Application name, owner, operations team, and contact information.
- `redirect_uri` values permitted to receive responses after the user completes authorization.
- Permitted grant types and response types.
- Client authentication method at the token endpoint, if the client needs to authenticate.
- Public keys or a `jwks_uri` address used to verify signatures or authenticate the client.
- Scopes or permissions the client is allowed to request per Authorization Server policy.
- Relevant OIDC configuration, such as application type, logout URIs, or policy information when supported by the provider.

A client registration is neither a user account nor an access token. It is a trust configuration referenced by the Authorization Server when processing requests. If a redirect URI is altered to an attacker's address, authorization codes can be sent to the wrong destination. If unnecessary grants or scopes are enabled on a client, the application can obtain permissions beyond its original intent. If a client secret or private key is leaked, another party can impersonate the confidential client.

Therefore, client registration administration permissions affect the security of the entire system. Anyone with permission to edit configurations can alter how tokens are issued and where credentials are sent. This permission must be scoped by application, environment, and job responsibility.

## 2. Distinguishing Client Administration from Client Usage

There are two distinct groups of activities:

| Activity | Who or which component performs it? | Examples |
|---|---|---|
| Registration administration | Application owner, platform administrator, or authorized registration system | Creating a client, editing redirect URIs, rotating client secrets, disabling or deleting a registration. |
| Runtime client usage | Registered application | Redirecting users to the authorization endpoint, exchanging authorization codes, requesting access tokens, and calling APIs. |
| User and consent administration | Users or identity governance team per policy | Users approving permissions; administrators managing accounts or consent policies. |
| Resource protection | Resource Server and API owners | Verifying access tokens, checking scopes and resource permissions. |

An end user generally does not need permission to edit client registrations to sign in or approve scopes. Nor should an application automatically have permission to alter its own registration configuration merely because it uses `client_id`. Registration administration must go through a separate administrative channel, authenticated and authorized independently from runtime OAuth flows.

`client_id` is usually not secret and can appear in authorization requests. However, knowing `client_id` does not grant client administration rights. Administrative APIs must require separate administrative identities and permissions, and verify whether the caller is authorized to manage that specific client.

## 3. Administrative Role Assignment and Separation of Duties

A single all-powerful role should not be granted to all developers or operators. A governance model may divide responsibilities as follows. This is a reference model; specific role names depend on the organization and platform.

| Role | Appropriate permissions | Recommended limits |
|---|---|---|
| Application owner | Propose client creation, manage descriptive metadata, confirm purpose and responsible person | Manage only clients belonging to their own application or team. |
| Client administrator | Create and update metadata, redirect URIs, grants, allowed scopes, and credentials | Operate only within assigned tenants, projects, or environments; sensitive actions require approval if policy mandates. |
| Security approver | Review redirect URIs, grant types, scopes, client authentication methods, and risks | Can approve or reject changes; does not necessarily need permission to read secrets. |
| Platform administrator | Manage registration policies, tenant limits, authentication rules, and revocation capabilities | Broad privileges must be protected by strong authentication, monitoring, and emergency procedures. |
| Auditor | Read change history, actor, timestamp, and outcome | Read-only; cannot modify metadata or credentials. |
| Self-registering app (if permitted) | Create or manage clients within granted scope | Constrained by self-registration policies, quotas, client types, and allowed metadata subsets. |

Apply the following principles:

1. **Least privilege:** grant only administrative permissions needed for the job, scoped to specific clients or client groups.
2. **Separation of duties:** the requester of a sensitive change and the approver can be two distinct principals.
3. **Strong authentication:** administrative accounts require MFA or equivalent strong authentication; administrative sessions need appropriate lifetimes and controls.
4. **Environment-scoped permissions:** development, testing, and production configurations must be separated; permissions in test environments must not automatically extend to production.
5. **Auditability:** every significant change must be tied to the identity of the performing person or workload, timestamp, before/after values, and reason for change.
6. **Rapid revocation:** ability to lock administrative permissions or disable a client when an admin account or credential compromise is detected.

Being an application owner does not automatically mean that person can read client secrets, download private keys, or grant unlimited permissions. Descriptive application metadata and credentials used to prove client identity are two data categories with different sensitivity levels.

## 4. Key Metadata in Client Registration

An Authorization Server may support metadata fields per RFC 7591 and extension specifications. Field names and valid value sets must conform to the protocol and provider policy.

| Metadata | Governance role | Security notes |
|---|---|---|
| `client_id` | Identifies the client within the Authorization Server | Typically public; do not use as proof of authentication. |
| `client_name` | Display name for administrators and users to recognize the app | Use clear names; avoid impersonating brands or other applications. |
| `redirect_uris` | List of URIs receiving authorization responses | Strictly match against registered URIs; disallow overly broad patterns or arbitrary wildcards. |
| `grant_types` | Grant types the client is allowed to use | Enable only types needed for the architecture and actual flows. |
| `response_types` | Supported authorization response types | Modern user-facing apps typically use `code`; avoid enabling legacy types unnecessarily. |
| `token_endpoint_auth_method` | Method client uses to authenticate at the token endpoint | Choose based on public/confidential client and credential protection capability. |
| `jwks_uri` or public keys | Provides public keys to verify signatures or authenticate client | Protect permission to change key sources; track rotation and revoked old keys. |
| `scope` or allowed scope policy | Limits the set of permissions the client may request | The Authorization Server must still enforce authorization policies and consent. |
| `application_type` | Classifies application, e.g., web or native in supporting profiles | Configuration must accurately reflect the deployment environment. |
| `contacts`, `client_uri` | Contact details and application homepage | Used for operations, incident notifications, and owner identification; verify ownership of information. |

Illustrative metadata example for a confidential web client using Authorization Code:

```json
{
  "client_name": "Work Planner Web",
  "application_type": "web",
  "redirect_uris": [
    "https://planner.example.test/oauth/callback"
  ],
  "grant_types": ["authorization_code", "refresh_token"],
  "response_types": ["code"],
  "token_endpoint_auth_method": "private_key_jwt",
  "scope": "openid profile calendar.events.read"
}
```

This is an example of registration metadata, not a configuration to be copied verbatim to every provider. Providers may require other fields, restrict scopes, or not support a specific authentication method. `private_key_jwt` requires the client to protect its private key and the Authorization Server to trust the corresponding public key. Never put private keys or client secrets in public metadata.

### Redirect URIs Are Sensitive Configuration

The Authorization Server redirects the browser back to `redirect_uri` after the user completes a request. An authorization code can appear in the redirect response, so if an attacker controls an allowed URI, they can attempt to steal the code or route responses to an unwanted endpoint.

Governance rules should include:

- Register full, exact URIs controlled exclusively by the application.
- Match strictly according to Authorization Server rules; do not use wildcards on hostnames or paths unless governed by a defined secure profile.
- Do not use open redirector URLs as callbacks.
- Use HTTPS for web redirect URIs in production environments; loopback exceptions for native apps must follow native app profile rules.
- When changing domains or callback paths, verify domain ownership and remove old URIs after the application has migrated.
- Do not reuse development environment redirect URIs in production clients.

PKCE protects the authorization code exchange, but it does not make an incorrect redirect URI safe. Redirect URI governance and `state` validation remain necessary.

### Grants, Response Types, and Scopes Must Match Purpose

Do not enable all grants “just in case.” Applications with interactive users typically use Authorization Code + PKCE. Machine-to-machine services can use Client Credentials when permissions belong to the client/workload itself. Device Authorization fits devices with limited input capabilities if supported by the Authorization Server. Legacy grants or those no longer aligned with security best practices must be disabled per RFC 9700 and current policies.

Scopes should be restricted to business needs. Allowing a client to request `calendar.events.read` does not mean the server must issue that scope on every request; the Authorization Server still evaluates consent, user permissions, and policy. Broad administrative scopes should not be granted to an application that only needs to read data.

## 5. Public Clients, Confidential Clients, and Credential Management

Client classification determines how credentials are governed:

| Client type | Examples | Credentials and protection |
|---|---|---|
| Public client | Mobile apps, apps running completely in the browser | No reliable static client secret; use PKCE for Authorization Code, protect tokens in the app environment, and restrict permissions. |
| Confidential client | Web backends, server-side services with secure secret vaults | Can use client secret, private key JWT, or mutual TLS if supported; protect keys/secrets with a secret manager or suitable HSM. |

`client_id` is usually sent in authorization requests and is not a credential. Sensitive credentials include client secrets, private keys, certificates, signing keys, and registration management tokens. Never write them into source code, Git repositories, public documentation, tickets, or logs. Restrict which people and workloads can read credentials, encrypt at rest and in transit, and monitor access.

### Provisioning and Rotating Client Secrets

If using a client secret, generate a sufficiently random value, displaying or handing it over only through secure channels per platform capabilities. Store secrets in an access-controlled secret vault, never embed them in public apps, and never reuse them across multiple clients.

A secret rotation procedure can include:

1. Identify the owner, client, environment, and services currently using the secret.
2. Generate a new secret via a protected administrative channel; store the new secret in the secret manager.
3. Update services to use the new secret and verify client authentication succeeds.
4. During the transition window, retain the old credential only if the Authorization Server supports multiple concurrent credentials and the transition period is time-bounded.
5. Revoke the old secret, check error logs, and confirm no workloads are still using it.
6. Record timestamp, performer, credential version, and verification result without logging the secret value.

If the provider does not support two concurrent secrets, plan an appropriate cutover to avoid downtime; do not keep old secrets active indefinitely. When secret exposure is suspected, revoke immediately per incident response procedures and review tokens issued by that client.

### Rotating Keys and Certificates

With `private_key_jwt` or mutual TLS, the client uses a private key/certificate to prove identity. The Authorization Server needs the corresponding public key or trusted certificate information for verification. When rotating keys, systems typically need an overlap phase: publish the new key, confirm the server has fetched and trusted the new key, switch the client to sign with the new key, and then remove the old key when no longer needed.

Permission to update `jwks_uri` or registered key sets must be controlled. If an attacker can alter the public key source, they can inject keys they control and impersonate the client. Key sources must be protected with HTTPS, ownership controls, and change monitoring. Do not delete old keys before valid tokens or transactions needing them have expired, unless incident handling forces immediate revocation.

## 6. Static Registration and Dynamic Client Registration

There are two common ways to organize registration.

### Static Registration

Administrators or internal workflows create client registrations before applications run. Details such as redirect URIs, grants, scopes, client type, and authentication method are entered via an admin UI or internal API. This approach suits controlled application counts, enterprise environments, or systems requiring pre-authorization approval.

The advantage is the ability to verify owner, purpose, domain, grant types, and scopes before activation. The drawback is that the process can be slow if an organization has many applications or needs to automate multiple environments. Static registration can be automated via controlled pipelines, provided the pipeline is granted limited permissions and all changes are audited.

### Dynamic Client Registration

RFC 7591 defines a protocol allowing clients to submit metadata to a registration endpoint to request creation of a client registration. The Authorization Server validates metadata against policy and returns registration details, usually including `client_id` and provisioned fields. This approach is useful when many clients are created automatically or cross-organizational standards-based integration is required.

Dynamic registration does not mean anyone is permitted to create unlimited clients. An open registration endpoint can be abused to create rogue clients, exhaust quotas, register malicious redirect URIs, or inflate operational costs. The Authorization Server must decide who can register, which metadata is accepted, whether caller authentication or a software statement is required, rate and count limits, as well as review and revocation procedures.

A controlled dynamic workflow can proceed as follows:

1. The client or deployment system authenticates with the registration endpoint per policy.
2. The client submits required metadata, including name, redirect URIs, grants, response types, and intended authentication method.
3. The Authorization Server validates format, client type, registrant permissions, and trust rules.
4. If valid, the server creates the registration, issues `client_id`, and returns accepted metadata; credentials are issued only per client type and policy.
5. The owner stores the registration output in a controlled configuration store, then deploys the application and tests actual flows.
6. When modifications or deletion are needed, the owner uses an authorized registration management channel and records history.

**Software statement** is a signed assertion about software or client metadata, issued by a trusted party. The Authorization Server can use it to verify client provenance or policy in a managed ecosystem. Accept software statements only from trusted issuers and verify signature, expiration, audience, and content per the corresponding profile; do not treat self-declared JSON as trust proof.

## 7. Dynamic Registration Management Permissions and Registration Access Token

RFC 7592 describes the dynamic registration management protocol. When supported by the Authorization Server, registration output may provide a `registration_client_uri` and `registration_access_token` for the client or authorized party to read, update, or delete the registration via the registration management endpoint.

`registration_access_token` is a registration administration credential. It can allow modifying client metadata and therefore must be protected like a high-privilege secret. Do not confuse it with:

- `client_id`: client identifier, typically public.
- Client secret or private key: credential for confidential clients to authenticate at the token endpoint.
- Resource access token: token used to call a Resource Server.
- ID token: OIDC token verified by a client to obtain user authentication details.

If a registration access token is exposed, an attacker can attempt to read or alter configuration, such as adding redirect URIs, swapping keys, or deleting the client. Management systems must scope the token strictly to the registration, protect it in storage and transit, exclude it from logs, and revoke it when no longer needed. If exposure is suspected, revoke the management token, audit registration change history, restore trusted metadata, and evaluate runtime credentials or tokens that may have been impacted.

Not every Authorization Server supports RFC 7592 or offers the same management model. If a platform uses a proprietary admin API, apply equivalent principles: authenticate administrators, authorize per client, protect management credentials, record audit logs, and support revocation.

## 8. Client Registration Lifecycle

OAuth does not mandate organizations use a fixed internal state machine for the registration lifecycle. An operational workflow can model the stages below to ensure clear ownership and control checkpoints.

```mermaid
flowchart TD
    A[Propose client] --> B[Vet owner and purpose]
    B --> C{Configuration meets requirements?}
    C -- No --> D[Reject or request changes]
    D --> A
    C -- Yes --> E[Create registration and credentials]
    E --> F[Test redirects, grants, scopes, and tokens]
    F --> G{Tests pass?}
    G -- No --> H[Lock or fix configuration]
    H --> F
    G -- Yes --> I[Activate and monitor]
    I --> J[Periodic review or change]
    J --> K{Still needed?}
    K -- Yes --> I
    K -- No --> L[Revoke credentials and retire registration]
    L --> M[Retain audit records]
```

### Proposal and Vetting

Requesters must state the application name, purpose, business owner, operations team, environment, APIs to access, user types, intended grants, and data to be processed. Reviewers check whether the application truly needs OAuth/OIDC, appropriate client type, whether redirect URIs are under control, whether scopes are minimal, and whether app-only or delegated permissions are required.

If the client requests sensitive permissions, administrative scopes, multi-tenant data access, or broad app-only privileges, separate policy-based approval is needed. Approving a client registration does not mean all subsequent consent requests are automatically approved.

### Creation and Configuration

When creating a registration, issue `client_id`, configure redirect URIs, grants, response types, allowed scopes, client authentication method, and keys/credentials per application type. Record the owner along with creation date and next review date. For public clients, configure PKCE for Authorization Code and do not issue artificial client secrets.

### Pre-Activation Testing

Test at least the following cases:

- Registered redirect URIs are accepted; unregistered URIs, invalid wildcards, and out-of-scope domains are rejected.
- Enabled grants and response types function properly; disallowed grants are rejected.
- PKCE is enforced for applicable flows; codes cannot be exchanged if `code_verifier` is missing or wrong.
- Client authenticates via the registered method; wrong secrets, keys, or certificates are rejected.
- Scopes outside the allowed list are not granted; Resource Servers verify audience and resource permissions.
- Consent, refresh, revocation, and logout behave per system policy.
- Logs contain no secrets, private keys, access tokens, refresh tokens, or registration access tokens.

### Operation and Periodic Review

During operation, monitor failed client authentications, redirect URI modifications, anomalous scope requests, signature errors, expiring credentials, ownership changes, and administrative activities. Periodically review to confirm the client is still used, the owner remains valid, scopes are still required, redirect URIs remain under control, and credentials remain within permitted lifetimes.

When an application changes domain, provider, architecture, or client type, re-evaluate the registration. For example, an application moving from a public client to a confidential backend should not merely flip a client-type label; credential storage, authentication method, redirect flows, and access permissions must be redesigned.

### Suspension, Revocation, and Deletion

When risk is detected, suspend the client or revoke credentials to block new requests. When an application is no longer needed, decommission deployment, revoke secrets/keys and registration access tokens, delete or disable the registration per policy, and handle issued refresh tokens and grants.

Deleting a client registration does not necessarily invalidate every previously issued access token automatically. How tokens are affected depends on format, lifetime, introspection/revocation mechanisms, and how Resource Servers check state. Therefore, decommissioning must also include revoking active tokens or grants per platform capabilities, invalidating refresh tokens, checking application sessions, and updating API policies.

Audit records should retain information needed for post-deletion traceability: client ID, owner, purpose, creation/retirement timestamps, approvers, significant changes, and decommissioning rationale. Do not keep revoked credential values in regular records.

## 9. Change Management and Auditing

Any change that can affect where authorization codes are sent, client permissions, or client authentication capability must be treated as a security change. A useful change record includes:

| Audit field | Content to record |
|---|---|
| Target | `client_id`, tenant or environment, operation type. |
| Actor | Identity of administrator or workload, role, and request source. |
| Timestamp | Start time, completion time, and outcome. |
| Change content | Before/after metadata or diff with secret data stripped. |
| Reason | Associated ticket, change request, or incident. |
| Approval | Approver and approval evidence when required by policy. |
| Verification result | Post-change tests of callbacks, grants, scopes, client authentication, and tokens. |

Never write secret or token values into audit logs. If proof of which credential was deployed is needed, record the version ID in the secret manager or the public key fingerprint. Logs must be protected against unauthorized modification/deletion and readable only by authorized personnel.

To reduce errors, manage non-secret metadata as versioned configuration. Changes require review, testing, and per-environment deployment. Credentials are stored in a dedicated secret management system, linked by reference or version rather than written directly into configuration files. Do not grant CI/CD pipelines administrative rights over all clients if they only need to update one registration group.

## 10. Handling Incidents Related to Client Registration

When there are signs a client or registration has been compromised, determine the scope of impact before recovery:

1. Identify `client_id`, environment, owner, client type, and related APIs.
2. Check audit logs for unusual changes in redirect URIs, grants, scopes, authentication method, `jwks_uri`, or credentials.
3. If registration management credentials are exposed, revoke the registration access token or associated admin privileges and audit changes made using that credential.
4. If a client secret, private key, or certificate is exposed, disable or rotate the credential; evaluate tokens and sessions that may have been issued during the exposure window.
5. Temporarily suspend the client or restrict scopes/audiences if needed to block new requests during investigation.
6. Revoke refresh tokens, grants, or access tokens per platform-supported mechanisms; require Resource Servers to check state or wait for short-lived tokens to expire when immediate revocation is unavailable.
7. Restore metadata from a trusted version, verify redirect URIs and public keys, then re-test before re-enabling.
8. Document root cause, impact, timeline, remediation measures, and actions to prevent recurrence.

If a redirect URI was altered without authorization, examine where authorization codes or tokens may have been redirected. If public keys or `jwks_uri` were modified, inspect client authentications and signatures occurring during that interval. If an administrator account was compromised, review every client within that account's permission scope, not just the first client discovered.

## 11. Common Mistakes

- **Assuming `client_id` is a secret.** `client_id` only identifies the client. Administrative permissions must be protected by separate administrative channels and credentials.
- **Allowing anyone to self-register clients.** Dynamic registration needs authentication policies, quotas, metadata validation, and monitoring; open client-creation endpoints can be abused.
- **Using wildcard redirect URIs for deployment convenience.** Overly broad configuration increases the risk of sending authorization codes to unintended endpoints.
- **Granting all grants and scopes to a client.** Each client should have only the flows and permissions required for its vetted purpose.
- **Embedding client secrets in mobile apps or frontends.** Public clients cannot hold static secrets; use PKCE and platform-appropriate mechanisms.
- **Treating registration access tokens like API-calling access tokens.** Registration management tokens can alter client configuration; protect them as administrative credentials.
- **Missing an owner or review date.** Orphaned clients can continue holding permissions and credentials with no accountable party.
- **Deleting a registration and assuming all tokens are invalidated.** Issued access tokens have their own lifecycles; grants, refresh tokens, and state-checking mechanisms must be addressed.
- **Writing secrets to logs for easier debugging.** Logs should record events and credential versions, never secret values.
- **Sharing one client registration across all apps and environments.** Separating clients by purpose and environment limits blast radius when credentials or configurations are compromised.

## 12. Takeaways

Client registration is the trust configuration enabling an Authorization Server to identify an application and govern flows, redirect URIs, authentication methods, and requestable permissions. Registration governance permissions must be separated from client runtime usage, user management, and consent. Assign permissions by role and scope, apply least privilege, require approval for sensitive changes, and record secret-free audit logs. Registration can be static or dynamic, though dynamic registration still requires controls. Public clients cannot hold static client secrets; confidential clients must protect secrets, keys, and certificates. The lifecycle must cover proposal, vetting, creation, testing, activation, review, modification, suspension, and decommissioning. When revoking or deleting a client, also address credentials, grants, refresh tokens, and access tokens per platform capabilities.

## Reference Standards

- RFC 6749 — *The OAuth 2.0 Authorization Framework*.
- RFC 7591 — *OAuth 2.0 Dynamic Client Registration Protocol*.
- RFC 7592 — *OAuth 2.0 Dynamic Client Registration Management Protocol*.
- RFC 8252 — *OAuth 2.0 for Native Apps*, reference for native app redirect rules.
- RFC 8705 — *OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens*.
- RFC 9700 — *Best Current Practice for OAuth 2.0 Security*.
- OpenID Connect Dynamic Client Registration 1.0 — client metadata and registration in the OIDC ecosystem.
