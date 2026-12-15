# Client Secrets in OAuth/OIDC: Application Authentication and Credential Lifecycle Management in IAM

A **client secret** is a **secret value shared between an OAuth 2.0 client and an Authorization Server (AS)**, which can be used to **authenticate the client** in appropriate interactions, primarily at the **token endpoint**. In a backend application, batch job, or service-to-service integration, the secret helps the AS verify whether the caller holds the credential registered for that client. The secret **is not a user's identity**, **is not an access token**, and **does not automatically grant the client access to all resources**.

For example, the `billing-etl-prod` service registers an OAuth client `client-billing-prod` with the IdP/Authorization Server. When the job needs to call `finance-api` with machine-to-machine permissions, the backend authenticates using an AS-supported method—potentially **client ID + client secret**—to request an **access token** constrained by audience, scope, and time. The target API receives the **access token**, validates it, and enforces **RBAC/ABAC**; it **does not need to know the client secret**. When a developer changes teams, a secret is suspected of leaking, or a job is retired, the organization must review **owners, credential copies, OAuth client permissions, active tokens, and all related issuance paths**.

This lesson belongs to the **Tokens and Credentials** chapter in the **Security — Identity and Access Management (IAM) — Identity Lifecycle** module. The module focuses on **Joiner–Mover–Leaver (JML)**: from verification, account creation, and entitlement provisioning through reviews and revocation when relationships/roles change, connecting **IdP, SSO, SCIM, RBAC/ABAC, service accounts, workload identities, and auditing**. For client secrets, the JML of **human owners/app administrators** and the lifecycle of **machine identities** must be governed together yet **not conflated**.

> **Core takeaway:** `client_id` **identifies the client**, while `client_secret` can **prove the caller holds the client's credential**; an **access token** represents a conditional authorization grant. If a secret is copied, the AS may struggle to distinguish the legitimate service from anyone holding a copy. Therefore, **confidentiality, least privilege, rotation, revocation, and auditing** are all necessary.

## 1. Components Involved with Client Secrets

An OAuth/OIDC system typically includes these roles:

| Component | Role | Should It See the Client Secret? |
| --- | --- | --- |
| **OAuth client** | Application/service requesting tokens or initiating flows per configuration. | Only the protected **confidential** component authorized to hold the secret. |
| **Authorization Server (AS)** | Registers clients, authenticates clients per supported methods, issues tokens, enforces policies. | Authorized to manage/verify the secret; storage depends on AS. |
| **Resource Owner / End User** | Person or entity whose privileges a flow delegates, if an end-user context exists. | Needs no knowledge of the application's client secret. |
| **Resource Server (RS)** | API/service receiving access tokens and enforcing authorization. | Typically **does not receive the client secret**. |
| **Identity Provider (IdP)** | System authenticating users/workloads; may also act as AS in OIDC deployments. | May manage client registrations and secrets if acting as AS. |
| **Service/technical owner** | Accountable for governing client, scopes, rotation, environment, incidents. | Does not necessarily need plaintext secret read access to serve as owner. |
| **Secrets manager / vault** | Stores/distributes secrets per identity and policy. | May store the credential, yet does not substitute target authorization decisions. |

### 1.1. A Client Does Not Always Represent a Person

A client can be:
- A backend web application handling the Authorization Code flow for users.
- A machine-to-machine service using the Client Credentials grant.
- A batch/ETL job or scheduled automation.
- A CI/CD service integration.
- A server-side gateway or Backend for Frontend (BFF).
- A public application such as an SPA/mobile app, which **generally cannot reliably hold a client secret**.

**Do not equate an OAuth client with an OS service account.** A service can have an OS account, a workload identity, and one or more distinct OAuth client registrations. Conversely, sharing one OAuth client across too many workloads creates ownership, credential rotation, and attribution challenges.

### 1.2. Two Properties to Distinguish

~~~text
OAuth client registration:
  client_id:     client-billing-prod           # usually a public identifier
  client_secret: <secret-placeholder>         # secret, never print/log
  allowed_grant: client_credentials
  allowed_scope: finance:summary.write
  intended_api:  finance-api
  owner:         finance-data-platform
  environment:   production
~~~

This example is conceptual; scope/audience/owner declarations and field names vary by AS. **Client names or client IDs must not be used as credentials**; resource policies must still evaluate tokens/roles/actions.

## 2. What Is a Client Secret and What Is It Not?

| Artifact | Primary Purpose | Intended Recipient | Risk If Exposed |
| --- | --- | --- | --- |
| **Client ID** | Identifies a client registration. | AS, client, and other configs. | Usually not secret; may aid reconnaissance but does not authenticate alone. |
| **Client secret** | One authentication method for a **confidential client**. | AS over secure channel; authorized client runtime. | Holder can impersonate the client on flows/endpoints allowed by the AS. |
| **Authorization code** | Temporary code exchanged for tokens in Authorization Code flow. | Client and AS, bound to redirect URI/PKCE per policy. | Can be abused if associated bindings/checks are missing. |
| **Access token** | Proves to resource servers a grant has API rights within scope/expiry. | Client → resource server. | Holder of a bearer token can use it before expiry/revocation. |
| **Refresh token** | Obtains new access tokens per grant and AS policy. | Client → AS. | Can prolong access if stolen; requires rotation/binding/revocation. |
| **OIDC ID token** | Delivers end-user authentication details to relying party. | OIDC client/relying party. | Auth/privacy risks; **never use as an API access token**. |
| **Private key** | Proves possession in asymmetric methods, signing client assertions or mTLS. | Kept secret at client, never sent plaintext to AS. | Can impersonate principal until key/trust is revoked. |
| **Session cookie** | Maintains app session after login. | Browser/application per design. | Can cause session hijacking; distinct from client secret. |

### 2.1. A Secret Proves “Holding the Secret,” Not “Running the Right Process”

Because it is a **shared secret**, anyone holding a valid copy can present the same secret to the AS. Do not infer “token issued with client secret ⇒ request definitely came from a legitimate Pod.” Additional layers like **workload federation, workload attestation, trusted execution paths, audience restrictions, or mTLS** can help constrain trust, depending on design.

### 2.2. Client Secret Exposure Does Not Equal Every User Access Token Leaked

Impact depends on:
- Which **grant types** the client is allowed to use.
- Whether the client has **application-only** privileges or requires user consent/authorization codes.
- Whether PKCE, redirect URI validation, client authentication, and other constraints exist.
- Which tokens, scopes/roles/audiences the AS has issued.
- Whether **refresh tokens**, token exchange, or other admin privileges exist.
- Whether attackers also hold authorization codes/user credentials.

Leaking the secret of an app-only client can allow an attacker to **obtain new access tokens with application privileges**. For a backend Authorization Code client, the secret alone is typically **not enough to obtain every user's tokens**, yet it remains a serious incident requiring assessment.

## 3. Confidential Clients vs. Public Clients

### 3.1. Confidential Client

A **confidential client** can maintain the confidentiality of its credentials or use a client authentication method with an equivalent trust level per deployment and AS policy.

Typical examples:
- Organization-controlled backend servers.
- Services running in protected server/cluster infrastructure.
- A BFF keeping tokens and credentials server-side, never sending them to browser JavaScript.
- Jobs running on managed runners, if secrets are securely distributed.

**Confidential does not mean unhackable**: secrets can still leak via repos, logs, CI runners, memory dumps, backups, or insiders. Confidentiality is a design/threat-model property, not a self-enforcing label.

### 3.2. Public Client

A **public client** cannot reliably keep a shared credential secret from users/attackers who have access to copies of the application.

Examples:
- JavaScript Single-Page Applications (SPAs) running in browsers.
- Native mobile/desktop apps distributed to users.
- CLIs installed on user machines if packaged with an embedded shared secret.

**Never embed client secrets in frontend bundles, APKs/IPAs, desktop executables, or public repositories**, even if obfuscated or encrypted with a key bundled in the same app. Any value packaged for all users can be extracted and **is not an effective client authentication secret**.

### 3.3. Quick Decision Table

| Architecture | Use Static Client Secret? | Recommended Approach |
| --- | --- | --- |
| Backend web app keeping secrets server-side. | Possible, if AS supports and policy permits. | Vault, TLS, rotation, scoped grants, consider stronger methods. |
| Cloud service-to-service. | Possible, not necessarily optimal. | Prefer managed identity/federation/short-lived assertions where feasible. |
| Pure browser SPA. | **No**. | Authorization Code + PKCE, public client registration. |
| User-distributed mobile/native app. | **No** if secret is shared/embedded. | Authorization Code + PKCE or suitable flow. |
| BFF with browser frontend. | **Possible at backend BFF**, never in browser. | BFF protects client auth and tokens server-side, cookie/session controls. |
| CI/CD runner. | Avoid when suitable federation exists. | OIDC workload federation or isolated/rotated secret vault. |
| Legacy integration supporting only secrets. | May use temporarily per policy. | Narrow scope, inventory, owner, rotation, and migration plan. |

### 3.4. PKCE Is Not a Client Secret

**PKCE (Proof Key for Code Exchange)** protects authorization code exchange via `code_verifier`/`code_challenge`, especially vital for public clients. PKCE **does not turn a browser into a confidential client** and **does not create a long-lived shared secret**.

For server-side confidential clients, PKCE is also an additional layer of protection in modern designs and policies. **Do not treat PKCE and client authentication as mutually exclusive functions.**

## 4. Where Does the Client Secret Appear in OAuth 2.0?

### 4.1. The Token Endpoint Is the Common Location

In OAuth, clients can authenticate to the AS at the **token endpoint** when:
- Exchanging an **authorization code** for tokens.
- Using **client credentials** to obtain an app-only access token.
- Using a **refresh token** to obtain a new access token.
- Other grants/endpoints if defined by profile and AS.

**Never send the client secret to a Resource Server just to call an API.** The RS typically validates **access tokens**, rather than authenticating the OAuth client with the raw client secret.

### 4.2. Client Credentials Grant

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Confidential client
    participant AS as Authorization server / IdP
    participant RS as Resource server
    C->>AS: POST token endpoint, client authentication + grant_type=client_credentials
    AS->>AS: Validate secret/method, allowed scope, client registration
    AS-->>C: Access token with limited audience/scope/expiry
    C->>RS: Authorization: Bearer access_token
    RS->>RS: Validate token and RBAC/ABAC/resource policy
    RS-->>C: Permit or Deny
~~~

The Client Credentials grant represents **the application/client's own privileges**, carrying no implicit end-user identity. Tokens/scopes issued by the AS must satisfy policy; clients cannot simply pass `role=GlobalAdmin` in the request and expect to receive it.

### 4.3. Authorization Code Flow and OIDC

A backend web app may:
1. Redirect the user to the IdP's authorization endpoint.
2. User authenticates (MFA/SSO per policy).
3. IdP returns an authorization code to the registered redirect URI.
4. Backend exchanges the code for tokens at the token endpoint, **potentially authenticating with client secret** and PKCE binding.
5. Backend verifies the OIDC ID token for Authentication; uses the access token per API/grant.

~~~mermaid
sequenceDiagram
    autonumber
    actor U as End user
    participant B as Browser
    participant APP as Backend confidential client
    participant AS as OIDC Authorization server
    U->>B: Open application
    B->>APP: Start login
    APP-->>B: Redirect with state, PKCE challenge, OIDC nonce as appropriate
    B->>AS: Authorization request
    AS->>U: Authentication / MFA / consent if required
    AS-->>B: Redirect to registered URI with code + state
    B->>APP: Deliver code
    APP->>AS: Token request with code, PKCE verifier and client authentication
    AS-->>APP: ID token, access token; maybe refresh token
    APP->>APP: Validate state/nonce, issuer, audience and session
    APP-->>B: Server-side app session
~~~

**Never push `client_secret` into redirect URIs or browsers.** `client_secret` is not `state`, `nonce`, or `code_verifier`; they solve different problems.

### 4.4. Access Tokens Do Not Become Client Secrets

An issued bearer token is used to **call APIs** until expired/revoked per policy. A client secret is used to **authenticate the client when requesting or exchanging tokens**; their lifecycles are independent. Rotating the secret **does not guarantee** all previously issued access tokens are invalidated immediately.

## 5. Client Authentication Methods at the Token Endpoint

Common methods depending on the OAuth AS/OIDC provider:

| Method | Mechanism | Key Points |
| --- | --- | --- |
| **`client_secret_basic`** | Sends client ID and secret via HTTP Basic Authentication at the token endpoint. | Widely supported; TLS only; protect `Authorization` header/logs. |
| **`client_secret_post`** | Sends client ID and secret in the form body. | Never send in URL query; body must still be kept out of logs/traces. |
| **`client_secret_jwt`** | Creates a signed client assertion using HMAC with the shared secret. | Same symmetric secret nature; must validate `iss`/`sub`/`aud`/`exp`/`jti` per profile. |
| **`private_key_jwt`** | Client signs assertion with private key; AS verifies with registered public key. | No plaintext private key sent to AS; manage JWKs/key rotation. |
| **`tls_client_auth` / `self_signed_tls_client_auth`** | Client authentication via certificate/mTLS per supported profile. | Verify cert mapping, trust, PoP, and lifecycle. |
| **`none`** | No client authentication per public client configuration. | Must enforce appropriate controls: PKCE, redirect URIs, etc. |

Standard OIDC/OAuth client metadata method names are listed for **conceptual understanding**; do not assume every AS supports all of them or configures them identically. Read the metadata/contract of **your actual provider** and never switch methods arbitrarily if the server disallows it.

### 5.1. `client_secret_basic` Example

~~~http
POST /oauth2/token HTTP/1.1
Host: idp.example.invalid
Authorization: Basic <base64-of-encoded-client-id-and-secret>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=client_credentials&scope=finance%3Asummary.write
~~~

- `Authorization: Basic` carries **the client credential in Base64 encoding**, which is **not encryption**. Transport must be protected with TLS and header values never logged.
- Per the OAuth Basic scheme, **client ID and secret are form-encoded before creating the Basic string**, especially important when special characters appear. Never concatenate strings ad hoc assuming ASCII-safe characters.
- `scope` is a request **bounded by registered permissions/policies**, not an arbitrary choice by the client.
- Endpoint path is illustrative; actual paths are published by the provider.

### 5.2. `client_secret_post` Example

~~~http
POST /oauth2/token HTTP/1.1
Host: idp.example.invalid
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=client_credentials&client_id=client-billing-prod&client_secret=<percent-encoded-secret-placeholder>&scope=finance%3Asummary.write
~~~

**Never use query strings** like `GET /token?client_secret=...`. URLs are routinely written to web server logs, proxy access logs, monitoring, and browser history. Both headers and bodies still require **redaction** and restricted trace access.

### 5.3. Response Example

~~~json
{
  "access_token": "<access-token-placeholder>",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "finance:summary.write"
}
~~~

This is an **illustrative response**; not all ASs return these exact fields or identical token formats. Resource servers must validate **issuer/audience, signature or introspection, expiry, and permission/resource-level policies** per the actual token model.

### 5.4. When Client Authentication Fails

Distinguish these scenarios:
- Wrong secret or secret revoked/expired.
- Wrong `client_id`, tenant/issuer, or token endpoint.
- Using `client_secret_post` while the client is configured for Basic-only.
- Client disabled, grant type disallowed.
- Invalid scope/resource.
- Wrong clock/issuer/key for assertion methods.
- Rate limit, outage, or TLS/network error.

**Never automatically fall back to an old revoked client secret on token endpoint errors**, and never log plaintext secrets to debug.

## 6. Choosing Secrets vs. Other Authentication Methods

A static client secret is a **shared credential**: easy to integrate, yet hard to guarantee it hasn't been copied. Where supported, consider alternatives:

| Mechanism | Advantages | Risks / Limitations |
| --- | --- | --- |
| **Client secret** | Broad compatibility, easy confidential client setup. | Secret theft/reuse; distribution/rotation and copies require governance. |
| **`private_key_jwt`** | Client never transmits private key; keys can live in HSM/KMS. | Managing key pairs, issuer/`jti`/audience, and rotation. |
| **mTLS client authentication** | Proves private key possession over TLS; binds certs to clients. | Certificate issuance, trust chains, proxy topology, and revocation. |
| **Workload identity federation** | Reduces static cross-cloud secrets; exchanges short-lived assertions/tokens. | Trust policy/issuer/subject/audience must be tight; bootstrap compromise still dangerous. |
| **Managed identity** | Platform handles most credential distribution/rotation per capability. | Cloud/platform-specific; grants must still be least privilege. |
| **Public client + PKCE** | Fits SPAs/mobile apps unable to keep secrets. | Not strong client auth like confidential clients; needs redirect/auth safeguards. |

**No option exempts RBAC/ABAC, token validation, or owner lifecycle.** A short-lived workload token with a trust policy allowing every pipeline in the org can still over-privilege.

### 6.1. Only Use Client Secrets When Secrecy Can Be Maintained

Questions before choosing:
1. Where does the client run? Browser, mobile, server, CI runner, or Kubernetes?
2. Can the secret be protected from end-users and unauthorized processes?
3. Are managed identity, mTLS, private-key JWT, or federation supported?
4. Is client attestation required, or only possession of a shared value?
5. Is non-disruptive rotation/rollover available?
6. Can network, target, scope, and environment be constrained?
7. Is there a real owner and decommission process?

### 6.2. Do Not Call Every Solution “Passwordless”

A client using `private_key_jwt` may lack a static **password-like shared secret**, yet still relies on a **private key** requiring protection. Managed identities reduce app secret storage work, yet still have trust bootstraps/token issuance and permissions that can be abused if the runtime is compromised.

## 7. Client Registration: Issuing Secrets by Identity and Policy

A client secret only has meaning within its corresponding **client registration** at the AS. Registrations may contain:

| Metadata Group | Example | Why It Matters |
| --- | --- | --- |
| **Client identity** | `client_id`, display name, owner, service catalog reference. | Attribution and lifecycle governance. |
| **Client type/auth method** | confidential and `client_secret_basic`. | Prevents using secrets in the wrong context. |
| **Allowed grant types** | `client_credentials` or `authorization_code`. | Limits how tokens can be requested. |
| **Redirect URI** | Exact callback for Authorization Code. | Prevents codes/tokens from redirecting to unauthorized endpoints. |
| **Scopes/resources** | Application/API privileges and resource audience. | Least privilege by action/resource. |
| **Environment/tenant** | Production, staging, `tenant-vn`. | Prevents dev secrets from holding prod rights. |
| **Secret lifecycle** | Issue time, expiry, rotation plan. | Prevents indefinite credential lifetimes. |
| **Approval/risk** | Owner, Security approval for sensitive rights. | Prevents self-granting app-only GlobalAdmin. |
| **Status** | Active, Suspended, Retired. | Revokes client access when basis ends. |

### 7.1. Service Identity and OAuth Clients Are Not Always 1–1

Options:
- A workload may have **separate client registrations per target API/trust boundary**, or
- One client registration shared across multiple instances of the same logical service when properly designed.

Never use **one client secret across development and production** or across unrelated services merely to save registration effort. Sharing secrets across services obscures actor attribution and complicates rotation if one workload is compromised.

### 7.2. Do Not Let Developers Arbitrarily Self-Assign Scopes

A developer allowed to register an OAuth app must not automatically be able to grant `payments:refund-all`, `directory:write-all`, or admin rights over all users. **Application permission assignment**, admin consent, or role grants must undergo **risk-based approval/SoD** per policy, separate from creating client IDs/secrets.

## 8. Generating Secrets: Entropy, Randomness, and Predictability

Client secrets must be generated using a **cryptographically secure random generator** or via the AS/secret management platform's mechanism. Do not pick:
- Service name + current year.
- Strings like `secret123` or hashed IDs.
- A single password reused across multiple clients.
- A literal stored in source code and cloned across environments.
- Predictable strings derived from timestamps/hostnames.

### 8.1. No Universal Length Fits All Providers

Required entropy/formatting depends on the AS, client authentication method, and security requirements. Use **provider-generated high-entropy secrets** and configure length/attributes per policy; do not assume a fixed character count suffices for all platforms.

### 8.2. Client Secrets Do Not Need to Be Human-Memorable

Machine clients can retrieve secrets from a vault via workload identity. Secrets never need to be short or easy to type. Requiring humans to copy secrets into UIs introduces a **distribution/operational risk** to minimize and monitor.

### 8.3. One-Time Display and Secret References

Many systems display plaintext secrets **only once at creation**. This aligns with safe operations, yet means losing a secret requires **creating a replacement/rotating** rather than expecting “show again” or unmanaged plaintext backups.

~~~text
Credential metadata (safe to store):
  credentialId: cred-billing-v3
  clientId: client-billing-prod
  createdAt: 2026-11-20T03:00:00Z
  expiresAt: 2027-02-20T03:00:00Z
  vaultRef: secret://finance/billing/oauth-client-v3
  ownerTeam: finance-data-platform

DO NOT put into inventory/logs:
  plaintext client_secret
  full access_token
  private key / full session cookie
~~~

`secret://...` is an **illustrative reference**, not a universal URI across all vaults.

## 9. Storing and Distributing Client Secrets

### 9.1. Preferred Storage

Depending on infrastructure, use:
- Secrets manager/vault with IAM, audit, and access policies.
- Orchestrator-integrated secret store with encryption-at-rest and runtime permissions.
- Platform-managed client credentials.
- HSM/KMS when asymmetric key auth can replace shared secrets.

**A vault does not guarantee safety** if workloads have `secrets:read-all`, any developer can export plaintext, or secrets get copied into logs.

### 9.2. Never Store in Places Not Intended for Secrets

- Git repositories or IaC templates containing plaintext.
- Frontend JavaScript, mobile/desktop app packages.
- Dockerfiles/image layers and public build artifacts.
- Tickets, emails, chats, and wikis lacking secret controls.
- Request/response logs, APM spans, and crash dumps.
- URL query strings, bookmarks, or auto-synced clipboards.
- Unprotected CI/CD variables printable in logs/forked pipelines.
- Unencrypted backups or snapshots lacking access control.

### 9.3. Environment Variables: Convenient, Not a Vault

Apps can read secrets via environment variables injected by the platform. Yet values can still leak through:
- Process inspection/debugging.
- Crash dumps or diagnostic tooling.
- Commands printing the environment.
- Child process inheritance.
- Verbose CI output or logs.
- Unprotected configurations.

Env vars are merely **a runtime delivery vehicle**; **vault sources, access restrictions, rotation, least privilege, and redaction** are still required.

### 9.4. Kubernetes Secrets Do Not Solve Everything Alone

Kubernetes Secrets can deliver credentials to Pods, yet:
- Secret read permissions must be restricted via Kubernetes RBAC.
- Encryption-at-rest/etcd protection must be configured properly.
- Workloads/containers can read mounted Secrets.
- CI/CD and operators can leak secrets via YAML/debug commands.
- Updating a Secret does not guarantee every process reloaded it or the AS rotated it.
- ServiceAccount/Pod permissions might expose other Secrets.

With proper workload federation/managed identity, you can **avoid distributing static client secrets** across clusters altogether.

## 10. CI/CD, Java Backends, and Runtime Configuration

### 10.1. Pipelines Should Use Their Own Identity Instead of Employee Secrets

Never use an OAuth client secret tied to an engineer's profile for production deployments. When that person undergoes Mover/Leaver, pipelines may break or retain a known credential. Instead:
- Use workload identity/federation for CI runners where supported.
- If secrets are needed, fetch from vault scoped by environment and job identity.
- Allow only protected branches/environments/workflows to receive production credentials.
- Require independent deployment approval if SoD policy demands it.
- Block builds from untrusted forks/PRs from reading secrets.
- Redact logs, disable unnecessary command tracing, and limit artifact retention.

### 10.2. Spring Security OAuth Client Configuration Example

~~~yaml
# application.yml - illustrative configuration layout, contains no real secrets
spring:
  security:
    oauth2:
      client:
        registration:
          billing-api:
            provider: internal-idp
            client-id: "<runtime-client-id>"
            client-secret: "<runtime-injected-secret>"
            authorization-grant-type: client_credentials
        provider:
          internal-idp:
            token-uri: "https://idp.example.invalid/oauth2/token"
~~~

In real Java/Spring applications, both `client-id` and `client-secret` should be **bound via access-controlled runtime configuration/secret stores**, never committed as real values in YAML. Client authentication method config (Basic/Post or other) must align with provider and framework versions. The snippet above **is not runnable** without HTTP client config, resource scopes, connection/TLS settings, and runtime secret injection.

### 10.3. Illustrative Java Code Reading a Secret

~~~java
// Java pseudocode: illustrates responsibility boundaries,
// not for printing secrets or rolling custom OAuth protocol code.
String clientId = runtimeConfig.require("BILLING_OAUTH_CLIENT_ID");
SecretHandle secret = secretsManager.open("finance/billing/oauth-client");

try {
    oauthClient.authenticateAtTokenEndpoint(
        clientId,
        secret,
        requestedScopes,
        tokenEndpointFromTrustedProviderMetadata
    );
} finally {
    secret.close();
}
~~~

**`SecretHandle`, `secretsManager`, and `oauthClient` are hypothetical APIs**, not built-in JDK/Spring classes. In practice, use a **maintained OAuth client library** to handle encoding, token caching, TLS, refresh, retries, log redaction, and endpoint authentication. Never write custom parsers or concatenate URLs containing secrets.

### 10.4. Protecting HTTP Logging

Even with standard libraries, middleware may log request bodies/headers. When debugging `invalid_client`:
- Log only `client_id`, credential reference/version, endpoint identifier, error code, and correlation ID.
- Never log `Authorization` headers containing Basic credentials.
- Never log `client_secret` in form bodies.
- Never log full token responses.
- Verify APM/proxy/tracing middleware actually performs redaction.
- Restrict log access and retention.

### 10.5. Debugging Without Pasting Secrets into Chat

A safe investigation path:
1. Confirm `client_id` and correct AS/tenant.
2. Confirm credential **version/expiry/status** via metadata.
3. Confirm configured client authentication method.
4. Check clock/TLS/network/AS status.
5. Check permitted grant types and scopes.
6. Test with runtime-protected secrets rather than pasting plaintext into tickets.
7. If exposure is suspected, transition to incident response/rotation.

## 11. Client Secret Rotation: Replacing Credentials Without Downtime

**Rotation** is the process of creating a new secret, migrating workloads to it, and **revoking the old secret** with verification. Often the hardest part is not clicking “Generate secret,” but **identifying every place using it**.

### 11.1. Controlled Rotation Plan

1. **Inventory** client ID, owner, target AS, replicas/jobs/environments, and credential references.
2. Check if the AS supports **multiple active secrets** or a grace period.
3. Create the new secret with policy-compliant entropy and expiry.
4. Store the new secret in vault and assign a credential/version ID.
5. Distribute to target workloads via trusted pipelines.
6. Roll out groups of instances and verify token acquisition succeeds.
7. Verify API authorization with **valid** scopes/resources.
8. Monitor AS sign-in/token issuance by credential version if the provider offers telemetry.
9. Ensure no approved workload still relies on the old secret.
10. Revoke the old secret and verify **the old secret is rejected by the AS**.
11. Reconcile surviving grants/tokens and update inventory/audits.

~~~mermaid
flowchart TD
    A["Credential V1 active"] --> B["Create V2 in AS + vault"]
    B --> C["Distribute V2 to verified workloads"]
    C --> D["Canary/rollout + token endpoint test"]
    D --> E{"All valid instances on V2?"}
    E -->|No| F["Remediate dependencies; do not delete V1 blindly"]
    F --> D
    E -->|Yes| G["Disable/revoke V1"]
    G --> H["Readback: V1 rejected, V2 works"]
    H --> I["Audit, owner acknowledgement, next rotation"]
~~~

### 11.2. When the AS Allows Only One Active Secret

If the provider supports only a single secret without overlap:
- Prepare a **maintenance/cutover plan**, readiness across all consumers, and a rollback policy.
- Consider creating a new client registration and migrating workloads gradually if grants allow and risk is met.
- Never silently break production and claim rotation was “zero downtime.”
- Test in staging or an equivalent isolated environment.

### 11.3. Do Not Keep the Old Secret Forever as “Rollback”

An indefinitely active old secret expands the attack surface. Rollbacks must have an **expiry, owner, and remediation plan**. If V1 was suspected exposed, **never restore V1** to fix a rollout bug; issue a new credential and recover within safe limits.

### 11.4. Rotation Is Not Just Expiry Metadata

The AS may store `expiresAt` for a secret, yet a runtime might cache the old secret or another replica remain unupdated. Verify:
- Old credential is genuinely rejected by the AS.
- Legitimate apps use V2.
- No shadow clients/secrets exist outside inventory.
- Surviving old tokens are addressed per risk.
- Target permissions were not broadened during registration migration.

## 12. Expiration, Revocation, Disabling Clients, and Token Validity

Four distinct changes:

| Operation | Primary Effect | Do Not Infer |
| --- | --- | --- |
| **Secret expires** | AS stops accepting expired secret per config. | All live access tokens are blocked immediately. |
| **Secret revoked/deleted** | Old secret can no longer be used for client authentication. | Client holds no other credentials or old tokens. |
| **Client disabled/registration removed** | AS restricts/halts client interactions per policy. | RSs everywhere instantly stop accepting self-contained JWTs. |
| **Token/session revoked** | Invalidates a grant/token/session per capability. | Every offline resource server receives the event instantly. |
| **Entitlement grant removed** | Client/principal loses resource/policy permissions. | Old token/authorization caches have definitely expired. |

### 12.1. Residual Privilege Scenario

~~~text
09:00 Client uses secret V1 to get access token with exp=10:00
09:10 Security detects V1 leaked
09:12 AS revokes V1
09:15 Attacker tries V1 to get new token -> invalid_client
09:20 Access token issued at 09:00 is still accepted by RS,
      if RS checks only signature/exp and does not re-evaluate rights.
10:00 Token finally expires
~~~

**Revoking a client secret closes one path to mint new tokens**, yet may still require **revoking access/refresh tokens, adjusting target authorization, and session controls** to halt issued rights. Immediate JWT invalidation depends on token, AS/RS, and cache architecture.

### 12.2. Token TTL and Runtime Access Controls

Reducing access-token lifetime shrinks the residual window, yet does not replace:
- Introspection or current authorization checks when appropriate.
- Event-driven role revocation.
- Session invalidation.
- Audience/scope enforcement.
- Resource/tenant-level ABAC.
- Detection and containment when client identity is compromised.

### 12.3. Do Not Interpret `invalid_client` as Application Deleted

`invalid_client` at the token endpoint can result from a wrong secret, wrong auth method, disabled client, or other registration issues. Distinguish **authentication failures** from **authorization denials** like insufficient scopes/permissions, and from network/rate-limiting errors.

## 13. Detecting and Responding When a Client Secret Leaks

Common leak sources:
- Git commits, pull requests, artifacts, and dependency caches.
- CI logs/terminal output.
- Unauthorized reads of Kubernetes Secrets/Pod environments.
- Server logs, APM traces, support bundles.
- Tickets/chats/emails or screenshots.
- Compromised developer laptops.
- Memory/core dumps.
- Docker image layers or infrastructure templates.
- Shared credentials copied across teams/environments.

### 13.1. Prioritized Response

~~~mermaid
flowchart TD
    L["Suspected client secret exposure"] --> I["Identify client, AS, owner, credential version"]
    I --> R["Assess grants, scopes, tenants, token issuance and blast radius"]
    R --> C["Contain: revoke/disable affected secret and access path"]
    C --> N["Issue clean replacement via protected channel"]
    N --> A["Rotate workloads, verify token acquisition and API behavior"]
    A --> T["Review existing access/refresh tokens, sessions and target grants"]
    T --> H["Hunt misuse: anomalous token requests, new apps/roles, resources"]
    H --> V["Readback, audit, incident closure and root-cause fixes"]
~~~

In emergencies, containment may trigger as soon as the credential is identified, **without waiting for a perfect inventory**. If revocation halts a critical service, the incident coordinator must balance **stopping abuse and operational safety**, following a playbook with clear owners and decision authority.

### 13.2. Investigation Questions

1. Which client, environment, and tenant does the secret belong to?
2. Where was the secret actually present and since when?
3. Does the AS still accept the secret, or was it revoked?
4. Does the client have `client_credentials` and sensitive app-only rights?
5. Are there anomalous token requests by IP, region, time, agent, or source workload?
6. Were scopes/permissions expanded or client registration modified?
7. Are access/refresh tokens or sessions issued before containment still active?
8. Did target APIs log actions outside business purpose?
9. Was the secret copied into other workloads or shadow CI pipelines?
10. Is there runtime/issuer trust compromise letting the attacker request new credentials even after rotation?

### 13.3. Rotation Does Not Stop an Attacker Controlling the Workload

If the attacker still controls the runtime/CI runner with vault read access, they can grab **V2** as soon as it is issued. Remediate **initial access, host/container compromise, vault permissions, deployment/trust policies, and secrets distribution**, not just swap one string.

### 13.4. Do Not “Edit Logs” to Hide a Secret Leak

If a secret appeared in a repository or logs, treat it as **potentially exposed** per risk, perform necessary rotation/revocation, and handle artifacts/permissions/retention per policy. Never delete incident audit evidence improperly; apply authorized redaction/log protection.

## 14. Machine Identity, Service Accounts, and Client Secret Ownership

An OAuth client typically maps to a **non-human identity** or backend app:

~~~text
Service catalog entry:   billing-etl
Logical workload ID:     workload-billing-etl-prod
Cloud/OS account:        workload runtime principal
OAuth registration:      client-billing-prod
Credential metadata:     billing-client-secret-v3
Vault reference:         finance/billing/oauth-client
Target application:      finance-api
Owner team:              finance-data-platform
Approver:                finance-api/resource owner
~~~

This map answers **who can rotate the secret**, who operates the job, and who confirms role/scope justification. Never rely solely on display names or the creator's email.

### 14.1. The Person Who “Created the Secret” Is Not Forever the Owner

An employee might create the registration during setup. When they change roles, the service keeps running. Ownership should bind to a **team/service catalog**, with accountable people and administrative permissions updated per JML.

### 14.2. Who Gets to View the Secret?

**Owners do not inherently need permission to read plaintext secrets.** Owners can be granted ability to:
- View metadata/expiry/usage.
- Request rotation per policy.
- Approve permission changes.
- Monitor vault audits.
- Deploy via pipelines without ever seeing the raw value.

This reduces the chance an admin copies credentials, especially when the owner undergoes Mover/Leaver.

### 14.3. Avoid Using Human Passwords as Client Secrets

Never let automation use a developer's username/password as a routine credential to fetch tokens. That turns a human account into an operational dependency, breaks MFA/SSO/JML, and destroys workload attribution. Use a **dedicated client/workload identity** and suitable client auth method.

## 15. Joiner: New Employees and Workload Secrets

When an engineer Joins the Finance team:
- HRIS/contractor registry confirms identity and effective assignment.
- IAM/IdP creates a named human account, assigns MFA/SSO, and minimal supporting permissions.
- The engineer may receive permissions to **view client metadata, deploy, or request rotations** per role.
- Reading/exporting production secrets requires special controls and is not granted by default.
- Never send secrets over chat as “fast onboarding.”
- If production operations are needed, use PAM/JIT or approved CI workflows rather than humans directly holding secrets.
- Audit who created/changed credentials and under which request.

### 15.1. Machine Joiner Is a Separate Lifecycle

A new service must:
1. Have a **business/service owner** and purpose.
2. Register workload/client by environment, tenant, and target API.
3. Define grant types, scopes, roles, and token method.
4. Create appropriate credentials or federation trust.
5. Store/distribute secrets securely if used.
6. Test token acquisition and API authorization.
7. Register rotation, expiry, and access recertification.
8. Verify **negative permissions** out of scope are blocked.

**Human Joiner does not automatically permit reading client secrets** of all services in the team.

## 16. Mover: Changing Owners, Service Roles, and Admin Rights

**Mover** changes position, department, team, or project. When an engineer managing `billing-etl` switches teams, separate two tracks:

| Track | Appropriate Action |
| --- | --- |
| **Human Mover** | Revoke personal rights in vault, IdP admin, OAuth registration management, CI/CD, and cloud IAM where basis ended. |
| **Service continuity** | Keep the OAuth client serving valid jobs, while confirming the new owner/team. |
| **Credential exposure review** | Assess whether the former owner viewed/copied the secret; rotate if warranted by risk. |
| **Entitlement review** | Do scopes/roles and targets still fit the service? |
| **Approval route change** | Replace approver/sponsor if the former one no longer holds authority. |
| **Audit/reconciliation** | Verify former owner's access is gone and client/app access matches desired state. |

### 16.1. Do Not Wait for New Rights Before Removing Old Rights

If an engineer no longer administers production secrets, remove vault access at **Mover `effectiveAt`**, rather than leaving old rights until a new manager approves another role. If handover is needed, create a separate narrow/time-bound authorized exception.

### 16.2. Service Moving Between Environments

If a workload promotes from staging to production:
- Never copy the staging secret and widen its scope to production.
- Assess separate registration/client identity per trust boundary.
- Attach production owner and approvals.
- Isolate credentials/vault/issuer/tenant.
- Revoke unneeded staging grants after cutover.
- Verify token audience, resource scope, and negative tests.

## 17. Leaver: Employee Departure Does Not Mean Service Shutdown

When someone who managed a client secret leaves the organization:
1. Disable human IdP/SSO and privileged accounts per policy.
2. Remove their rights across vault, app registrations, CI/CD, deployment, cloud roles, and monitoring.
3. Revoke personal access tokens, SSH keys, and delegated approvals.
4. Identify which secrets they **could have viewed/exported**.
5. Rotate/revoke at-risk secrets alongside plans to keep valid services running.
6. Hand over owner/team, escalation, and rotation authority.
7. Check associated access tokens/sessions/target grants.
8. Reconcile direct/indirect admin rights and audit post-Leaver.

### 17.1. Do Not Delete an Active Client Registration Just Because Its Creator Left

Client `billing-etl-prod` may remain a valid machine identity. Abruptly deleting the registration stops the service from obtaining tokens and can halt transaction processing. The right action is to **offboard the person**, assess exposure, and govern the service owner separately.

### 17.2. When the Client/Service Truly Retires

If `billing-etl` shuts down:
- Disable application/client credentials at the AS.
- Revoke all secrets, client assertions/trust bindings, and OAuth grants needing revocation.
- Revoke app-only roles, resource permissions, and direct grants at targets.
- Stop CI pipelines, scheduled tasks, and secret syncs that could re-provision credentials.
- Handle surviving tokens/sessions per risk and capability.
- Read back desired vs. actual and verify no new tokens or out-of-scope API calls succeed.
- Retain audit evidence per retention policy.

### 17.3. Rehires Must Not Reuse Old Secrets

A rehired engineer only receives administrative roles based on current assignments and approvals. Never automatically restore access to previously known client secrets or vault roles from prior employment.

## 18. IdP, SSO, SCIM, and OAuth Client Credentials

### 18.1. IdP/SSO and Client Authentication

An IdP may simultaneously:
- Authenticate human users via SSO/OIDC/SAML.
- Serve as the OAuth/OIDC Authorization Server for backend apps.
- Manage client registrations, client secrets, and access/refresh tokens.
- Issue workload assertions or support federation.
- Issue roles/groups/claims per policy.

**A client secret is not a user's SSO password.** In Client Credentials grant, there may be no browser, redirect, or human session; in Authorization Code, users authenticate via IdP while **backend client authentication** is a distinct layer.

### 18.2. SCIM Is Not a Universal Standard to Rotate OAuth Client Secrets

**SCIM 2.0** standardizes common provisioning operations for **Users/Groups**, with provider extensions. It **does not standardize creating/rotating/revoking client secrets across all OAuth clients**. Managing OAuth registrations usually occurs through **Authorization Server admin APIs/consoles, dynamic client registration where supported, secret managers, and custom workflows**.

SCIM-deprovisioning a User/Group does not automatically revoke another service's client secret. Inventory and remediate at the **correct credential source**.

### 18.3. Application Assignment Differs from Client Secret

A user may be assigned an application via IdP/SSO; a service OAuth client has independent **app-only roles/scopes**. Removing a user from an app group does not necessarily remove a service's application-only rights. Conversely, revoking a client secret may stop a service from calling an API without blocking user SSO to the app.

## 19. RBAC/ABAC: Client Secrets Do Not Replace Authorization

After authenticating the client, an AS may issue an access token per **allowed grants**. The Resource Server must still evaluate:
- Correct token issuer and audience.
- Valid token expiry/signature or introspection.
- Whether AS-issued scopes/app roles permit the action.
- Which resource/tenant/object is in scope.
- Whether the subject/client is active and the service still needs access.
- ABAC policies by environment, classification, and context.
- SoD/transaction constraints where applicable.
- Whether grants were revoked or tokens/sessions invalidated.

~~~text
permitWriteSummary =
    authenticatedClientId == "client-billing-prod"
    AND token.issuer == trustedAS
    AND token.audience == "finance-api"
    AND token.scope contains "finance:summary.write"
    AND resource.tenantId == "tenant-vn"
    AND resource.table == "monthly_summary"
    AND clientLifecycleState == ACTIVE
    AND currentPolicyAllows("summary:write", resource)
~~~

This is **conceptual pseudocode**. In practice, never trust client-supplied `tenantId` or `role` solely from headers/bodies; obtain context/claims from trusted sources and check resources server-side.

### 19.1. Do Not Self-Elevate Scopes in Token Requests

If registered only for `report:read`, sending `scope=finance:admin` does not prove admin privileges. The AS must restrict tokens based on **approved grants/roles**, not client wishes.

### 19.2. Least Privilege When Granting Application Permissions

- Separate `finance:summary.read` and `finance:summary.write`.
- Never grant `directory:write-all` to a read-only reporting job.
- Isolate production vs. staging and tenants.
- Avoid secrets permitted to mint tokens for unrelated resources.
- Check direct grants/resource policies outside OAuth scopes.
- Use expirations and reviews for temporary privileges.
- Assess whether the client can create new secrets or self-assign roles; that is a privilege escalation path.

### 19.3. SoD in App-Only Automation

A pipeline whose client secret allows **building, approving releases, deploying to production, and editing IAM policies** can complete a sensitive chain unilaterally. Separate identities/authorities and enforce independent approvals per risk. A machine-to-machine token is not exempt from SoD simply because no end user is present.

## 20. Privileged Governance: PAM, JIT, and Client Secrets

### 20.1. PAM Primarily Controls Privileged Use, Not Just Secret Storage

Secrets managers/vaults store secrets; **PAM** can add checkouts, approvals, session controls, JIT activation, rotation, and auditing for privileged workflows depending on the product. If a client secret can request **cloud-admin app-only tokens**, it is a privileged credential deserving strict governance.

### 20.2. Temporary Privileges Must Truly Expire

A long-lived service secret may remain permitted in a vault per policy, yet a `GlobalAdmin` permission needed for an incident should be granted **time-bound** via separate JIT/grants/policies rather than promoting the whole app to standing admin and forgetting to downgrade it.

When the incident closes:
- Revoke temporary app roles/grants.
- Downgrade client privileges if expanded.
- Revoke/rotate credentials if exposed or required by policy.
- Check whether surviving access tokens/sessions still permit privileged actions.
- Read back targets and audit.

### 20.3. Break-Glass Does Not Mean Sharing Admin Client Secrets in Chat

During an IdP/SSO/PAM outage, recovery paths must be **pre-designed and tested**, with credential custody, identifiable actual users, and fallback logging/evidence. Never drop an OAuth admin client secret into a group chat for “the whole team to use temporarily.” If a recovery workflow uses a non-human identity, it still requires an owner, scope, duration, audit, and post-use credential controls.

## 21. Separating Environments, Tenants, and Resource Audiences

A production secret leaked in a dev environment creates a cross-environment attack path if registrations/trusts/scopes are shared.

| Attribute | Development | Production |
| --- | --- | --- |
| Client registration | `client-billing-dev` | `client-billing-prod` |
| Secret/vault path | Dev-scoped. | Protected production secret store. |
| Token issuer/tenant | Dev issuer/tenant per design. | Trusted prod issuer/tenant. |
| API audience | Dev finance API. | Prod finance API. |
| Scopes | Synthetic test data. | Only approved production resources. |
| CI job authority | Dev pipeline/runner. | Protected production environment/workflow. |
| Approval/rotation | Dev owner. | Production owner, Security when required by risk. |
| Audit | Development telemetry. | Protected production audit. |

### 21.1. Suffixing “prod” Does Not Create a Security Boundary

If a dev secret can still request tokens for a production resource server due to misconfigured issuers/trusts, display names offer no protection. Enforce truly separated **issuers, audiences, registrations, permissions, and resource-side tenant policies**.

### 21.2. Multi-Tenant Applications

A backend may serve multiple tenants. Successful client authentication does not let it read all tenants. Determine:
- Which tenants the client is permitted to process.
- App-only vs. delegated on-behalf-of user flow.
- Whether token audience/scopes suffice.
- Resource ownership and object-level policies.
- Whether tenant context is verified server-side.
- If the client acts as a user's deputy, whether user authorization is verified.

## 22. Confused Deputy Risks and Backend Client Secrets

A backend with a powerful app-only secret can become a **confused deputy** if it uses its own privileges to execute a user's request without checking user authorization.

Example:
- Lan may only view `document-1`.
- `portal-api` holds a secret requesting `documents:read-all` access tokens.
- Frontend sends `documentId=document-999`.
- Backend uses its app-only token to read the document **without checking Lan's permissions**.

**Valid client secrets and valid access tokens do not prevent this bug.**

### 22.1. Control Options

- Resource API checks authorization against **end-user context** when actions are user-delegated.
- Use delegated/OBO flows or token exchange where supported and compliant with trust policy.
- Restrict app-only permissions strictly to required backend tasks.
- Enforce object/tenant permissions at the resource, not only the gateway.
- Never trust browser-supplied `userId` or `tenantId`.
- Audit both **workload actor** and **human actor** when both are involved.

### 22.2. App-Only Is Not Always Wrong

An independent ETL batch generating scheduled reports can legitimately use an app-only token with no end user. What matters is the **right authorization model**, not forcing every machine request to carry a user token.

## 23. State Machine for Credentials and OAuth Clients

**Client registration**, **client secret**, **token**, and **service lifecycle** can have independent states:

| Entity | Illustrative States | Meaning |
| --- | --- | --- |
| Client registration | `REGISTERED`, `ACTIVE`, `DISABLED`, `RETIRED` | Can the client still request tokens per policy? |
| Client secret | `CREATED`, `ACTIVE`, `ROTATING`, `REVOKED`, `EXPIRED` | Does the AS still accept this specific credential? |
| Workload/service | `DEPLOYED`, `CHANGED`, `SUSPENDED`, `RETIRED` | Does the service still have a business basis? |
| Access token | `ISSUED`, `VALID`, `EXPIRED`, `REVOKED/INVALID` | Do resource servers still accept the token per mechanism? |
| Entitlement | `REQUESTED`, `APPROVED`, `PROVISIONED`, `REMOVED`, `VERIFIED` | Do current target rights match desired state? |
| JML human owner | `JOINER`, `MOVER`, `LEAVER` | Who retains authority to manage registrations/secrets? |

These are **conceptual states**, not standard enums in OAuth, OIDC, SCIM, or any specific product.

~~~mermaid
stateDiagram-v2
    [*] --> CREATED
    CREATED --> ACTIVE: securely issued to confidential client
    ACTIVE --> ROTATING: issue replacement V2
    ROTATING --> ACTIVE: V2 works; V1 retired
    ACTIVE --> SUSPENDED: compromise/control failure
    SUSPENDED --> REVOKED: permanent revoke
    ACTIVE --> REVOKED: decommission or emergency
    ACTIVE --> EXPIRED: expiry time reached
    EXPIRED --> [*]
    REVOKED --> [*]
~~~

**Do not infer `secret in REVOKED state ⇒ client and all tokens are VERIFIED_CLOSED`.** Track **all** credential versions, live access tokens, and target grants as needed.

## 24. Auditing and Detection for Client Secrets

### 24.1. Events to Capture

| Event | Metadata to Log | Do Not Log |
| --- | --- | --- |
| Client registered | Client ID, owner, actor, grant types, policy, timestamp. | Plaintext secret. |
| Secret generated | Credential reference/version, actor, expiry, vault path. | Secret value. |
| Secret read/checkout | Actor/workload identity, source, purpose, vault audit ID. | Plaintext secret in logs. |
| Token request | Client ID, grant type, requested/issued scopes, method, result, source signals. | `Authorization` Basic header, raw body secret, full token. |
| Failed client auth | Error code, client ID if identifiable, correlation ID, risk signal. | Attempted secret and raw body. |
| Credential rotated | Old/new credential refs, approver, execution time, target outcome. | V1/V2 plaintext. |
| Client disabled | Owner, reason, policy, approvals, resulting status. | Unnecessary sensitive incident payload. |
| Grant changed | Role/scope/resource diff, actor, risk approval. | Raw tokens. |
| Target verification | Desired/actual permission, test/evidence ref, timestamp. | Test credentials. |

### 24.2. Valuable Alerts

- Anomalous token requests from **sources outside registered runtimes**.
- Client credentials used while the app is retired.
- Spikes in `invalid_client` after rotation (unmigrated old workloads or brute force).
- App-only client suddenly requesting new scopes/admin rights.
- Secrets created/changed by personnel who lost owner authority.
- Vault reads from developer workstations outside approved runbooks.
- Production secrets detected in CI logs/repo scans.
- Multiple clients sharing the same secret if provider telemetry supports checking.
- Expired or soon-expiring credentials lacking an owner/rotation plan.
- Attacker using surviving tokens after secret revocation.
- Clients re-created by stale automation after disable/deprovision.

### 24.3. Do Not Overclaim from Logs

A token request using a valid client ID does not prove the original workload made it. Correlate **workload identity, network/context, issuer, credential version, trusted runtime telemetry, and target actions**. IP alone is inconclusive given NATs/proxies/ephemeral infrastructure.

## 25. Illustrative Client Secret Governance JSON Record

~~~json
{
  "clientRegistrationId": "client-billing-prod",
  "identityType": "CONFIDENTIAL_OAUTH_CLIENT",
  "serviceCatalogRef": "billing-etl",
  "ownerTeamRef": "finance-data-platform",
  "environment": "production",
  "tenant": "tenant-vn",
  "authorizationServerRef": "internal-idp-prod",
  "authentication": {
    "tokenEndpointMethod": "client_secret_basic",
    "allowedGrantTypes": ["client_credentials"],
    "credentialRefs": [
      {
        "credentialId": "billing-secret-v3",
        "status": "ACTIVE",
        "vaultRef": "finance/billing/oauth-client/v3",
        "rotateBefore": "2027-02-01T03:00:00Z"
      }
    ]
  },
  "authorization": {
    "intendedAudience": "finance-api",
    "allowedScopes": ["finance:summary.write"],
    "approvalPolicyRef": "finance-api-app-permissions"
  },
  "lifecycle": {
    "status": "ACTIVE",
    "reviewPolicyRef": "nhi-prod-quarterly"
  },
  "verification": {
    "validCredentialRef": "billing-secret-v3",
    "apiPermissionScope": "VERIFIED_SCOPED"
  }
}
~~~

This is an **illustrative internal schema**, not a standard OIDC Dynamic Client Registration or SCIM schema. Never store plaintext secrets in the record; `vaultRef` is only a reference. A `VERIFIED_SCOPED` status requires actual target evidence, never assumed solely from metadata.

### 25.1. Rotation Event

~~~json
{
  "eventType": "OAUTH_CLIENT_SECRET_ROTATED",
  "clientId": "client-billing-prod",
  "oldCredentialRef": "billing-secret-v2",
  "newCredentialRef": "billing-secret-v3",
  "actorIdentityId": "person-901",
  "ownerTeamRef": "finance-data-platform",
  "decisionRef": "ROT-2026-041",
  "execution": {
    "newCredentialWorks": true,
    "oldCredentialRejected": true
  },
  "verifiedAt": "2026-11-23T09:25:00+07:00"
}
~~~

Timestamps and IDs are illustrative. In production systems, rotation logs should include **correlationId, target AS, token endpoint test scope, and evidence reference**, without request headers/secret values.

## 26. Pseudocode: Selecting OAuth Client Authentication

~~~text
function chooseClientAuthentication(application):
    if application.runsInBrowserOrDistributedNativeApp:
        return PUBLIC_CLIENT_WITH_PKCE_AND_NO_EMBEDDED_SECRET

    if application.platformSupportsManagedIdentityOrFederation:
        return WORKLOAD_FEDERATION_WITH_SCOPED_SHORT_LIVED_CREDENTIAL

    if application.platformSupportsPrivateKeyJwtOrMutualTLS:
        return EVALUATE_ASYMMETRIC_CLIENT_AUTHENTICATION

    if application.canProtectSecretServerSide
       and authorizationServerSupportsClientSecretAuthentication:
        return CONFIDENTIAL_CLIENT_WITH_VAULT_ROTATION_AND_MONITORING

    return REDESIGN_OR_REJECT_INSECURE_CREDENTIAL_ARCHITECTURE
~~~

This is a **suggested decision rule**, not an assertion that one method is always best for every threat model. Specific choices depend on AS/RS interoperability, standards profiles, trust, availability, cost, and rotation.

## 27. Pseudocode: Using Secrets Safely in a Workload

~~~text
function requestAppOnlyToken(workload, targetResource):
    require workload.identityIsRegisteredAndActive
    require workload.ownerTeamExists
    require targetResource in workload.approvedResources

    credential = vault.getCredentialForCurrentRuntimeIdentity(
        workload.identityId,
        workload.environment
    )

    request = oauthLibrary.buildClientCredentialsRequest(
        tokenEndpoint = trustedProviderMetadata.tokenEndpoint,
        clientId = workload.oauthClientId,
        authMethod = workload.registeredTokenEndpointAuthMethod,
        credentialHandle = credential,
        scope = workload.approvedMinimalScopeFor(targetResource)
    )

    token = oauthLibrary.requestTokenOverValidatedTLS(request)

    require token.issuerIsTrusted
    require token.audienceMatches(targetResource)
    require token.expiresWithinPolicy
    require token.scopeDoesNotExceedApprovedGrant

    return token
~~~

Functions here are **pseudocode**, not built into Java/JDK. In production, **never decode a JWT and blindly trust client-received claims while skipping signature/issuer/audience checks**; resource-server verification is the final authorization boundary. Never save plaintext credentials via debug logs.

### 27.1. Token Caching and Secret Rotation

A client may cache an issued access token until `exp`. During secret rotation:
- API requests may keep using the valid old token.
- New token acquisition requires secret V2.
- Old workers may keep using cached V1 secrets if not redeployed.
- Readiness/health checks should distinguish **API success via cached token** from **token acquisition using V2**.

**Never conclude rotation succeeded solely because the API returns 200 for the first few minutes**, since cached tokens can mask client authentication failures.

## 28. Scenario A: Removing Client Secrets from Source Code

**Context:** `order-service` uses OAuth Client Credentials to call `inventory-api`. A developer previously placed client ID/secret into `application-prod.yml` and committed it.

### 28.1. Problems

- The secret sits in Git history and possibly build artifacts.
- Anyone with repo read access can obtain the credential.
- The secret appears in staging when configs are copied.
- Hard to tell how many runtimes use it.
- The creator may have switched teams.
- Rotation risks outage if client IDs/secrets are not environment-isolated.

### 28.2. Remediation

1. Identify client registration, AS, scopes, and owner.
2. Assess exposure and put the old secret through revoke/rotation—do not just delete the line from HEAD.
3. Generate a new credential via AS/provider and store in vault.
4. Grant secret retrieval only to the exact production workload identity.
5. Inject at runtime safely and redact logs.
6. Canary test **acquiring a new token** with V2, not just testing cached API tokens.
7. Revoke V1 and verify the AS rejects V1.
8. Check surviving tokens and API permissions.
9. Audit Git/build logs/backups and remediate access per policy.
10. Update service owner, rotation schedule, and alerts for secret recurrence.

### 28.3. When Must the Client ID Change?

Not every rotation needs a new client ID. If the AS supports rotating secrets on the same registration and grants are clean, you can keep the client ID. However, if the registration/trust was severely compromised or permissions were poorly designed, evaluate **registering a new client, narrowing scopes/roles, or changing trust boundaries**.

## 29. Scenario B: Owner Leaver While ETL Keeps Running

**Context:** Lan created OAuth client `billing-etl-prod` for a nightly summary job. Lan leaves on Dec 02. The job must keep running, and secret V2 has three months left before expiry.

### 29.1. What Not to Do

- Paste client secret V2 into group chat for “handover.”
- Leave Lan with vault read access because “she created the client.”
- Immediately delete the client registration and halt production jobs.
- Trust that disabling Lan in the IdP automatically revokes the service secret.
- Keep renewing V2 indefinitely because the new owner hasn't taken over.

### 29.2. Proper Workflow

| Step | Action | Evidence |
| --- | --- | --- |
| **Human offboarding** | Disable SSO; revoke Lan's vault/CI/CD/app admin/PAM roles. | HRIS event, IdP/PAM readback. |
| **Owner transfer** | Assign new Finance Data owner/team. | Updated service catalog and approver routes. |
| **Credential exposure** | Determine whether Lan read/copied V2. | Vault/audit records; if uncertain, risk assessment. |
| **Secret rotation** | Rotate if at risk or per policy; transition job safely. | V3 token acquisition, V2 rejection. |
| **Entitlement review** | Job still only needs `summary.write` on `tenant-vn`. | Approved scopes/target verification. |
| **Audit** | Record decision, owner, AS event, and residual token/session checks. | Correlation IDs/evidence. |

### 29.3. Expected Outcome

Lan has no administrative paths to the OAuth client/secret; `billing-etl` keeps running with valid accounts/credentials, a clear new owner, and no excess app-only privileges. **Human Leaver** differs from **machine identity retirement**.

## 30. Scenario C: Secret Leaked While Old Access Tokens Remain Valid

**Context:** Security finds `report-exporter`'s secret in CI logs at 09:10. The AS revokes the secret at 09:15, yet the resource server still accepts tokens issued earlier.

### 30.1. Why?

Some access tokens are self-contained and verified by the RS via signature/expiry without querying the AS on every request. Secret revocation makes the **token endpoint** reject future client credential calls, yet **does not alter already-issued tokens**.

### 30.2. What Must Be Done?

- Assess audience/scopes/token TTL and resource impact.
- Revoke tokens/sessions if supported by AS and RS; or apply resource-side deny/re-evaluate current grants where appropriate.
- Narrow privileges/disable client registration when containment requires it.
- Inspect token issuance logs and target actions.
- Rotate credentials **without re-opening old broad privileges**.
- Remediate the CI log leak source and runner trust.
- Measure **the last timestamp actual access was still permitted**, not just when the secret was revoked.
- Close only with evidence that targets block unauthorized actions.

## 31. Scenario D: Public SPA Trying to “Hide” a Client Secret

An SPA puts `client_secret` in `REACT_APP_SECRET`, runs a bundler/minifier, and assumes it is hidden.

### 31.1. Core Flaw

The browser must receive all code/data needed to run the app, so users/attackers can extract the secret from bundles, runtime memory, or network traffic. Base64 encoding, obfuscation, or encryption with a key bundled in the app **never turns an SPA into a confidential client**.

### 31.2. Architectural Fix

- Use a **public** client registration with Authorization Code + PKCE and redirect URI controls, or
- Move confidential client authentication to a **backend/BFF** capable of protecting credentials, keeping tokens/secrets server-side, and securing browser sessions.

Never move the secret into `localStorage`/`sessionStorage` and call it a “secure vault.” Implement frontend/session security, CSRF/XSS mitigations, and proper token handling alongside the OAuth flow.

## 32. Client Secret Test Matrix

| Test | Scenario | Expected Result |
| --- | --- | --- |
| **T1** | Valid client ID, right secret, right auth method. | AS authenticates client; issues tokens only within permitted grants. |
| **T2** | Right client ID, wrong secret. | `invalid_client` or equivalent auth error; no token issued. |
| **T3** | Secret expired/revoked. | Cannot be used to request new tokens. |
| **T4** | New secret V2, real token acquisition. | Acquires token with V2, not just cached API token. |
| **T5** | Secret V1 after rotation. | AS rejects V1 by deadline. |
| **T6** | SPA/browser bundle contains secret. | Security review fails; do not deploy credential that way. |
| **T7** | Backend uses Client Credentials for app-only token. | Does not spoof end-user session; right audience/scopes. |
| **T8** | Backend Authorization Code + PKCE. | Client auth and PKCE code binding both pass per policy. |
| **T9** | Client secret sent in URL query. | Blocked/flagged by linter/detection; never log raw secret. |
| **T10** | Proxy/APM has HTTP debugging enabled. | Headers/bodies/token responses are redacted. |
| **T11** | CI from untrusted fork tries reading prod secret. | No access permission. |
| **T12** | Dev secret used to request production token. | Denied due to tenant/issuer/trust boundary. |
| **T13** | Client with read scope tries requesting admin scope. | Denied/constrained per app grants. |
| **T14** | App-only client calls another tenant's resource. | Target RBAC/ABAC denies without grant. |
| **T15** | Client secret leaked, AS revoked, old tokens still usable. | Residual access detected, containment executed. |
| **T16** | Owner Mover loses vault role. | Can no longer read/rotate secret; service continues running. |
| **T17** | Owner Leaver, job needs to run. | Human access revoked, new owner, credential risk review. |
| **T18** | Service retired, client still active. | Closure failed; deprovision/reconciliation. |
| **T19** | OAuth app self-grants `directory:write-all`. | Blocked by approval/SoD/permission governance. |
| **T20** | Secret rotation misses hidden consumer. | Detected in pre-check/canary or remediated safely. |
| **T21** | Workload compromised and reads secret V3 after rotation. | Root-cause runtime/vault trust remediated, not just rotated. |
| **T22** | Redirect URI changed without approval for confidential web client. | Change governance/monitoring, registered redirect validation. |
| **T23** | Client secret sent to Resource Server. | Design flaw; RS accepts only protocol-appropriate tokens/credentials. |
| **T24** | OAuth client disabled while old JWT unexpired. | Check resource-side revocation/authorization per SLA. |
| **T25** | Provider accepts Basic only, client sends Post. | Auth failure classified; never log secret while fixing. |
| **T26** | One secret shared between production and staging. | Risk review fails; separate registrations/credentials. |

### 32.1. Testing AuthN, AuthZ, and Lifecycle Together

- **Client AuthN:** right credential/method/client registration.
- **Token issuance:** exact grant, scope, token expiry, and audience.
- **Target AuthZ:** API permits exact action/resource/tenant, denies out-of-scope.
- **Rotation:** V2 genuinely acquires tokens; V1 is rejected by AS.
- **Revocation:** tokens/sessions/grants no longer usable against policy.
- **JML:** former admin loses rights; workload has valid owner.
- **Audit:** evidence present **without plaintext secrets**.

Never test by using real secrets on personal machines or unauthorized endpoints; use **authorized test environments and accounts**, synthetic credentials, and owner-controlled automation.

## 33. Operational KPIs and Residual Risk

| KPI | Meaning | Pitfalls |
| --- | --- | --- |
| **Client inventory coverage** | OAuth registrations mapped to service owners. | Missing SaaS apps, shadow clients, and other tenants. |
| **Owner coverage** | Clients with active owning team/person. | Departed creators are not valid owners. |
| **Secret expiry compliance** | Credentials rotated on/before deadline. | Expiry does not guarantee issued tokens are revoked. |
| **Secret age** | Age of static secrets by risk class. | A brand-new secret with `admin-all` rights is still dangerous. |
| **Static secret reduction** | Share of clients migrated to federation/managed auth. | Broad trust policies still create risk. |
| **High-privilege app-only clients** | Count of clients holding sensitive roles/scopes. | Look beyond app names; check target grants. |
| **Credential read anomalies** | Secrets read from sources outside valid runtimes. | Owners can rotate without seeing plaintext. |
| **Rotation success** | V2 works, V1 rejected, all consumers covered. | API 200 via cached tokens hides rotation failures. |
| **Residual token exposure** | Tokens/sessions still usable past revocation deadline. | Do not measure using secret-only status. |
| **Provisioned-without-approval** | App-only grants lacking valid authorization. | Major governance failure. |
| **Owner Leaver remediation** | Time to revoke human control + review secrets. | Do not delete live running services. |
| **Stale client rate** | Active clients lacking business/service purpose. | Rarely run DR clients may still be valid. |
| **Credential incident response** | Time to contain credentials and related access. | Rotating one secret does not fix compromised runtimes. |
| **Effective-access verification** | Proving target permissions match desired state. | Token request success does not prove least privilege. |

Set thresholds based on **sensitivity, environment, privilege scope, AS/RS capabilities, and organizational policy**, rather than one universal client secret lifetime for every application.

## 34. Anti-Patterns to Avoid

| Anti-Pattern | Why Dangerous | Fix |
| --- | --- | --- |
| Putting client secrets in SPA/mobile source. | Cannot remain secret from users/attackers. | Public client + PKCE or BFF. |
| Using client ID as a credential. | Identifiers do not prove possession. | Proper client auth method. |
| Confusing client secret with access token. | Sending secret to APIs or public frontends. | AS token endpoint takes secret; RS takes token. |
| Logging HTTP Authorization Basic. | Base64 trivially decodes back to secret. | Redaction and protected tracing. |
| Sending secrets in URL queries. | Leaks in access logs/history. | Headers/bodies per method over TLS. |
| Committing secrets to Git and only deleting from HEAD. | Secrets remain in history/artifacts. | Revoke/rotate and remediate exposure. |
| Sharing one secret across dev/prod and services. | Poor blast radius, attribution, and rotation. | Separate by trust boundary. |
| Keeping secret V1 active forever for rollback. | Uncontrolled legacy credential path. | Cutover deadline and revoke V1. |
| Checking only API 200 after rotation. | Cached access tokens hide broken client auth. | Test token endpoint with V2 and reject V1. |
| Disabling human owner and assuming service secret revoked. | Workload client stays active. | Separate service lifecycle and human JML. |
| Deleting active client when creator leaves. | Halts legitimate service. | Owner transfer, exposure review, rotation. |
| Believing secret rotation invalidates all JWTs. | Residual access. | Token/session/target policy checks. |
| Granting GlobalAdmin to app-only client because “bots aren't people.” | Overprivilege and SoD bypass. | Least privilege, independent approvals. |
| Letting services self-create secrets or elevate roles unchecked. | Privilege escalation/persistence. | Separate IAM admin authority, audits. |
| Pasting secrets into tickets to debug `invalid_client`. | Leaks credentials across support systems. | Credential references/metadata only. |
| Checking only SCIM groups when retiring clients. | OAuth registrations/grants remain. | AS client + target entitlement inventory. |
| Not checking token audience/tenant at APIs. | Cross-resource/tenant misuse. | Resource-side validation and ABAC. |
| Rotating while attacker controls workload runtime. | Attacker grabs the new secret. | Contain runtime, vault trust, redeploy. |
| Leaving shadow OAuth clients unowned. | Orphaned credentials. | Discovery, recertification, retirement. |
| Avoiding federation because “secrets are simpler.” | Long-lived credential sprawl. | Evaluate lifecycle/risk of managed auth. |

## 35. Implementation and Operations Checklist

### 35.1. When Registering an OAuth Client

- [ ] Determined whether the client is confidential or public via deployment threat model.
- [ ] Public SPA/mobile apps contain no client secrets.
- [ ] Clear client ID, service owner, environment, tenant, and business purpose.
- [ ] Allowed grant types/scopes/audiences approved.
- [ ] Redirect URIs, PKCE, and OIDC state/nonce aligned with flow where applicable.
- [ ] Client authentication method matches AS without arbitrary downgrades.
- [ ] No app-only admin scopes without approval/risk justification.
- [ ] Least-privilege RBAC/ABAC and SoD enforced at targets.
- [ ] Audited client registration, secret creation, and owner authority.

### 35.2. When Storing and Using Secrets

- [ ] Secret generated by AS/crypto-secure source with adequate entropy.
- [ ] No real secrets in Git, images, frontends, logs, URLs, or tickets.
- [ ] Stored in vault/secret store with scoped runtime permissions.
- [ ] Runtime fetches secrets via valid managed identity/credentials.
- [ ] TLS verified when calling token endpoint; never disable cert checks.
- [ ] App uses maintained OAuth client libraries.
- [ ] Token endpoint auth method Basic/Post/asymmetric matches contract.
- [ ] Authorization headers, form bodies, and token responses redacted.
- [ ] Credential ID/version, expiry, rotation owner, and alerts configured.
- [ ] Resource Server checks tokens and audience/scope/resource/tenant policies.

### 35.3. When Rotating, Compromised, or Retiring

- [ ] Inventory of all workloads/instances/jobs using the client exists.
- [ ] Rotation/cutover plan fits whether multiple simultaneous secrets are supported.
- [ ] Tested token acquisition with V2, not just cached API tokens.
- [ ] Old secret rejected by AS after cutover with audit evidence.
- [ ] On leak, evaluated surviving tokens/sessions and related grants.
- [ ] Checked runtime/vault/CI/Git/logs as leak vectors.
- [ ] Human Mover/Leaver lost unauthorized secret read/admin rights.
- [ ] Machine identity assigned a new service owner if former staff left.
- [ ] Client/service retired: registration disabled, secrets/grants/tokens revoked.
- [ ] Read back target effective access and blocked auto-reprovisioning.
- [ ] Marked `VERIFIED_CLOSED` only when all revocable access paths are verified.

## 36. Self-Check Exercises

### 36.1. Exercise A — Client ID vs. Secret

A developer shares `client_id` in a README without sharing the secret. What changes if `client_secret` leaks? Why is `client_id` generally not treated as secret?

### 36.2. Exercise B — SPA and PKCE

An SPA embeds a secret in its bundle and uses `Authorization Code + PKCE`. Does PKCE turn the client into a confidential client? Propose public client registration or BFF, stating where secrets may be stored.

### 36.3. Exercise C — Client Credentials and User Context

Job `billing-etl` uses `grant_type=client_credentials`. Whom does that token represent? Can a human manager ID be inferred from an app-only token? Design separate owner auditing.

### 36.4. Exercise D — `client_secret_basic` vs. `post`

A proxy logs all HTTP headers while a client uses Basic. Why isn't Base64 encryption? How should the log policy change and which secrets may need rotation?

### 36.5. Exercise E — Rotation with Token Caching

After creating V2 and deploying, the API still returns 200. V1 is revoked at the AS, yet the job requests tokens only every 60 minutes. How do you verify V2 truly works and V1 is rejected without causing service downtime?

### 36.6. Exercise F — Owner Mover/Leaver

Lan created `billing-etl-prod`, later changed teams, and then resigned. Distinguish revoking human rights in vault/IdP/CI from the lifecycle of the OAuth client still serving the job. When is rotation needed and who approves new privileges?

### 36.7. Exercise G — Secret Leaked in Git

A production secret appeared in a pull request for 10 minutes before being deleted. Can it be considered safe because HEAD was fixed? Describe containment, Git history scanning, rotation, token/session review, and auditing.

### 36.8. Exercise H — OAuth ID Token vs. Access Token

A backend uses an ID token to call `finance-api`. Why is this semantically wrong? Distinguish client secret, ID token, access token, and client authentication methods.

### 36.9. Exercise I — Dev/Prod Separation

A service uses the same client ID/secret in dev and prod. When a dev runner is compromised, attackers can request production tokens. Outline how to isolate issuer/registration, audience, permissions, and resource policies.

### 36.10. Exercise J — Secret Leaked While Old Tokens Keep Running

The AS revokes a secret at 09:00, yet the old access token expires at 10:00. The API lacks introspection. Explain the residual-access window and appropriate target-side policy/revocation/containment controls.

### 36.11. Exercise K — SoD for Pipelines

An OAuth client can modify code, approve releases, and deploy to production. Why doesn't using a machine identity exempt separation of duties? Design roles/permissions, owners, and independent approvals.

### 36.12. Exercise L — Secret vs. `private_key_jwt`/mTLS

List pros/cons of migrating from client secrets to `private_key_jwt` or mTLS; why must you still protect private keys, rotate keys, and enforce issuer/audience and app-only authorization?

### 36.13. Exercise M — Is SCIM Enough to Retire?

SCIM deactivates the User representing a service account, yet the OAuth client registration and secret remain ACTIVE. List the source-of-authority APIs and target evidence needed for `VERIFIED_CLOSED`.

### 36.14. Exercise N — Governance Dashboard

An organization shows 100% “unexpired” client secrets, yet has many unowned shadow OAuth apps and 20 app-only clients holding GlobalAdmin. Can governance be called healthy? Propose KPIs for inventory, owners, privilege, rotation, and effective-access verification.

**Key takeaway:** A **client secret** is a **credential for authenticating OAuth confidential clients**, not a human identity, access token, refresh token, or ID token. Define **client type, grants, and token-endpoint auth methods**, keep secrets **server-side** in secret stores/vaults, never embed them in public clients, and constrain scopes/resources at both **AS and Resource Servers**. In IAM **Joiner–Mover–Leaver**, app admins may move or depart while the workload keeps its own lifecycle and owner; **rotate/revoke the right secrets, revoke app grants/tokens/sessions where needed, and read back effective privileges** with **audits/reconciliation** to prevent **exposed credentials, orphaned clients, and residual privileges**.
