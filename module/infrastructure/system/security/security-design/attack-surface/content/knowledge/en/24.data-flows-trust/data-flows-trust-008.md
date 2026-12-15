# Credential flow

A credential flow is the complete path of authentication credentials and identity proofs across system components: from credential creation or issuance, storage, transmission, verification, token exchange, resource access, renewal, and revocation through the end of their lifecycle. Credentials can include passwords, API keys, access tokens, refresh tokens, client secrets, certificates, private keys, SSH keys, session cookies, or short-lived credentials issued by a cloud identity provider.

In data flows and trust, a credential flow is an especially sensitive data flow. It traverses many trust boundaries: users, browsers, mobile apps, identity providers (IdPs), authorization servers, secret managers, API gateways, workloads, service meshes, and target resources. If a credential is exposed, used against the wrong audience, granted overly broad permissions, or cannot be revoked promptly, an attacker can impersonate the principal and move across connected systems.

The goal is to map credentials by issuer, subject, holder, transmission path, storage location, verifier, permission scope, lifetime, and revocation path. Every flow must have an owner, trust boundaries, purpose, authentication conditions, authorization policies, telemetry, and incident response procedures. Do not protect only credential storage; protect creation, issuance, exchange, usage, caching, and revocation as well.

## 1. What Is a Credential Flow?

A credential flow describes how credentials or tokens move between actors and systems during an authentication or access operation. It covers both the secret values and the metadata and proofs used to verify identity.

A flow typically answers:

- **Issuer:** who or which system creates/issues the credential?
- **Subject:** which user, workload, service, or client does the credential represent?
- **Holder:** which component stores or uses the credential?
- **Verifier:** which component verifies the signature, secret, certificate, or token?
- **Audience/resource:** which services is the credential permitted to be presented to?
- **Purpose/scope:** which actions does it authorize?
- **Path:** which networks, processes, queues, proxies, or stores does the credential traverse?
- **Lifetime:** what are its expiration, refresh, and renewal rules?
- **Revocation:** who can revoke it, and when do consumers learn of the change?

For example, when a user signs in via the authorization code flow: the browser redirects to the IdP, the user authenticates, the IdP returns an authorization code to the redirect URI, the client exchanges the code for tokens, and then sends the access token to the API. Each step has distinct trust boundaries and protection requirements.

## 2. Credentials, Tokens, Assertions, and Sessions Differ

These terms are related but not synonymous:

| Component | Role | Example |
|---|---|---|
| Credential | Proof used to authenticate or prove possession | Password, API key, private key |
| Access token | Token permitting resource access by scope/audience | OAuth access token |
| Refresh token | Credential used to obtain a new access token | OAuth refresh token |
| ID token | Assertion about an authentication event and user identity for the client | OpenID Connect ID token |
| Assertion | Statement signed or protected by an issuer | SAML assertion |
| Session | Login/authorization state maintained across requests | Server session and cookie |
| Proof of possession | Proof the client possesses a key bound to a token/request | mTLS or DPoP proof |
| Workload identity | Identity issued to a process or service | Managed identity, service account |

An ID token is not inherently an API access token. Refresh tokens should not be sent to resource servers. Session cookies can act as bearer credentials even when not called tokens. Always determine the exact semantics of each type per protocol and implementation.

## 3. Actors in a Credential Flow

A system may involve the following actors:

| Actor | Responsibility | Security Questions |
|---|---|---|
| User/client | Initiates sign-in or requests | How are credentials collected and stored? |
| Browser/mobile app | Holds sessions or tokens | Can they leak via storage, logs, or redirects? |
| IdP | Authenticates users and issues assertions | How are MFA, recovery, and account lifecycle handled? |
| Authorization server | Issues and exchanges tokens | How are clients, redirects, scopes, and audiences controlled? |
| Secret manager | Stores and serves secrets | Which identities can read which secrets? |
| API gateway | Receives and forwards requests | How are tokens validated and forwarded? |
| Resource server | Verifies tokens and enforces permissions | Are issuer, audience, scope, and policies correct? |
| Workload/service | Uses identity to call other services | Are credentials dedicated, short-lived, and revocable? |
| Audit/monitoring | Records activity | Can issuer, subject, client, and resource be correlated? |

In practice one component may perform multiple roles, yet diagrams must still delineate responsibility boundaries. Never assume an API gateway has verified everything if the backend can also be reached directly.

## 4. Data Model and General Flow

A credential flow can be modeled across stages: enrollment or workload bootstrap, issuance, storage, presentation, verification, authorization, renewal, and revocation.

```mermaid
flowchart TD
    S[Subject / workload] --> E[Enrollment or bootstrap]
    E --> I[Identity provider / issuer]
    I --> C[Credential or token issuance]
    C --> H[Protected holder storage]
    H --> P[Credential presentation]
    P --> V[Verifier / resource server]
    V --> A[Authorization policy]
    A --> R[Protected resource]
    I --> X[Refresh / renewal]
    X --> H
    I --> Q[Revocation / expiry]
    Q --> V
    V --> L[Audit and monitoring]
```

Flows are not always linear. Tokens can be exchanged for other tokens; services may make delegated calls; credentials may be fetched dynamically from a vault; sessions may be revoked via back-channels. Document branches, caches, and fallback paths because they often harbor overlooked attack paths.

## 5. Trust Boundaries and Data Flow Mapping

Whenever a credential crosses a boundary, determine who controls the sending and receiving components, whether the channel is protected, and whether the credential changes semantics.

Common boundaries:

- User device to browser/mobile app.
- Client to IdP or authorization server.
- Authorization server to token endpoint.
- Application to secret manager.
- API gateway to resource server.
- Services within the same cluster or across trust domains.
- Cloud workload to metadata/identity endpoint.
- CI runner to package registry or cloud API.
- On-premises identity to cloud federation.
- Production to observability, backup, and support tooling.

Map both data flows and control flows. For example, an approval system might not handle tokens directly yet determines who gets granted a role; that is a control flow impacting the credential flow. Mark where credentials are created, transformed, stored, logged, cached, and deleted.

## 6. Classifying Credentials by Properties

Credentials should be classified by reusability, permission scope, and verification mechanism:

- **Shared secret:** passwords, client secrets, API keys; anyone holding the secret can present it to prove identity.
- **Asymmetric key pair:** private key kept secret, public key used to verify signatures or encrypt.
- **Bearer token:** anyone possessing the token can use it within the token's bounds.
- **Bound token:** token bound to a client key, certificate, or proof of possession.
- **Federated credential:** short-lived token/assertion issued based on cross-system trust.
- **Derived/session credential:** cookie or session identifier issued after authentication.
- **Dynamic credential:** credential generated on demand with a lease/TTL.

Properties dictate protection. Bearer tokens require preventing copying and replay; private keys require protecting signing operations and export rights; shared secrets require secure distribution, rotation, and avoiding reuse; session cookies require cookie flags, CSRF defenses, and session invalidation.

## 7. Credential Enrollment and Identity Proofing

Before issuing a credential, the system must verify who or which workload is enrolling and whether the requester is authorized to receive that identity.

Review:

- Through what process is user identity verified?
- Who approves service accounts or workload identities?
- How is domain, repository, or cluster ownership proven?
- Are duplicate registration, account takeover, and email/phone recycling prevented?
- Is the recovery factor weaker than primary login?
- Over what channel are initial credentials delivered to the subject?
- Are creator, approver, and enrollment timestamp logged?

Never send bootstrap credentials over channels that do not verify the recipient. For workloads, prefer identity federation or managed identities over issuing long-lived API keys upfront.

## 8. Credential Issuance and Issuer Trust

An issuer creates credentials or tokens based on authentication, client registration, policy, and request parameters. The issuer is a critical trust anchor: if an issuer is compromised or its issuance policy is too broad, many resource servers may accept unintended credentials.

Controls:

- Define approved issuer URLs/identities and trust configurations.
- Protect signing keys and client registration.
- Restrict clients, grant types, redirect URIs, and subjects.
- Control scopes, audiences, lifetimes, and claims.
- Separate issuers or signing keys by trust domain when needed.
- Audit token issuance, key rotation, and policy changes.
- Maintain procedures to revoke or stop trusting an issuer.

Resource servers must validate the issuer strictly. Never accept a token merely because its signature is valid if it comes from an untrusted issuer.

## 9. Passwords and Password-Based Authentication

Passwords are shared secrets known by users and presented to a verifier. Servers must never store plaintext passwords or reversible encrypted passwords. Passwords must be stored using dedicated password hashing with unique salts and appropriate cost parameters, such as Argon2id, scrypt, or bcrypt per platform requirements.

Controls:

- Block common or breached passwords using appropriate checks.
- Support password managers and long passphrases.
- Enforce rate limiting and credential-stuffing detection.
- Require MFA or phishing-resistant authentication for sensitive accounts.
- Never log passwords or send them over email/chat.
- Maintain reset/recovery processes resistant to account takeover.
- Do not force periodic password rotation without signs of compromise or a substantiated policy requirement.
- Revoke sessions after resets or suspected compromise per policy.

Password hashing protects against database dumps but does not stop phishing, keylogging, or session theft. The credential flow must cover how passwords are entered, transmitted over TLS, and verified server-side.

## 10. API Keys and Client Secrets

API keys and client secrets are usually bearer/shared secrets. They can identify a client or application, but do not always represent an end user or prove request trustworthiness.

Design:

- Create separate keys per client, environment, and purpose.
- Grant minimal scopes and resources.
- Set expiration, rotation, and ownership.
- Store in a secret manager or secure keystore.
- Never place keys in source code, mobile bundles, URL queries, or public configs.
- Never send keys to logs, analytics, or support tickets.
- Support revoking individual keys without impacting other clients.
- Monitor last-used timestamps, sources, audiences, and anomalous behavior.

Long-lived API keys lack built-in expiration or audience scoping. Where supported by the platform, prefer short-lived tokens or workload identities over static keys.

## 11. OAuth 2.0: Roles and Token Flows

OAuth 2.0 is an authorization framework allowing a client to access resources on behalf of a resource owner or the client itself, depending on the grant. Core roles:

- Resource owner: usually the user or entity owning the data.
- Client: the application requesting access.
- Authorization server: authenticates/authorizes and issues tokens.
- Resource server: the API validating tokens and serving resources.

An OAuth access token carries authority defined by issuer scope, audience, and policy. Clients should not infer permissions from token names or assume every token is a readable JWT. Tokens may be opaque and require introspection.

Choose grants according to client type and use case. Authorization Code with PKCE generally fits public clients such as browser SPAs and mobile apps; Client Credentials fits machine-to-machine calls when the client acts on its own behalf. Do not use the Resource Owner Password Credentials grant in new designs.

## 12. Authorization Code and PKCE

The Authorization Code flow separates user authentication at the authorization server from token delivery to the client. PKCE binds the authorization code to a client-generated verifier, reducing code interception risk.

High-level steps:

1. The client generates a random `code_verifier` and computes `code_challenge`.
2. The client redirects the browser to the authorization endpoint with client ID, redirect URI, scope, `state`, `nonce` (when using OIDC), and `code_challenge`.
3. The authorization server authenticates the user and enforces consent/policy.
4. The server redirects the browser back to the redirect URI with the authorization code.
5. The client sends the code, redirect URI, and `code_verifier` to the token endpoint.
6. The authorization server verifies the code, client context, and PKCE before issuing tokens.
7. The client stores tokens appropriately for its app type and calls the resource server.

Controls:

- Exact-match redirect URIs; avoid broad wildcards.
- Use PKCE with `S256`; never use `plain` without compatibility necessity.
- Validate `state` to prevent CSRF and bind responses to requests.
- For OIDC, validate `nonce` inside the ID token.
- Codes must be short-lived, single-use, and bound to client/redirect.
- Never leak codes or tokens in logs, referrers, or analytics.

`state`, `nonce`, and PKCE solve different problems; they do not replace one another.

## 13. Client Credentials and Machine-to-Machine

The Client Credentials grant lets a confidential client obtain an access token to call resources on its own behalf without direct user involvement.

Review:

- Does client authentication use secrets, private keys, mTLS, or federation?
- Where are secrets/private keys stored and rotated?
- Do tokens carry audience and scopes matching the target API?
- Can the client request scopes beyond its role?
- Does the token TTL fit the workload?
- Are client identities separated by service and environment?

Prefer private-key JWT, mTLS, or workload federation where supported and keys are well managed. Client secrets may still be necessary in legacy systems, but require owners, expiration, secure storage, and rotation.

## 14. OpenID Connect and ID Tokens

OpenID Connect (OIDC) adds an authentication layer atop OAuth 2.0. An ID token is a JWT assertion describing an authentication event and subject for the client. It is not inherently a token for calling APIs.

Clients must verify:

- Exact issuer (`iss`).
- Audience (`aud`) containing the expected client ID.
- Authorized party (`azp`) where applicable.
- Expiration (`exp`), issued-at (`iat`), and validity window.
- Signature using trusted algorithms and keys.
- Matching `nonce` when sent in the request.
- Authentication context (`acr`, `amr`) if required by policy.

Never use an ID token as a bearer token for a resource server unless the API is explicitly designed for that token profile. Resource servers need access tokens carrying the API's own audience and scopes.

## 15. SAML Assertions and Federation

SAML is commonly used to pass authentication/attribute assertions between an Identity Provider and a Service Provider, particularly in enterprise SSO.

Review:

- Are issuer, recipient, audience, and destination accurate?
- Does the assertion carry a valid signature from a trusted certificate?
- Are `NotBefore` and `NotOnOrAfter` checked?
- Does `InResponseTo` match the `AuthnRequest`?
- Are assertion IDs protected against replay?
- Do `NameID`/attribute mappings match the right tenant and user?
- Is `RelayState` validated and protected against open redirects?
- Is clock skew bounded and monitored?

Do not verify only XML signatures. Parsers must resist XML Signature Wrapping and process XML safely; use maintained SAML libraries rather than writing custom parsers.

## 16. Token Validation at Resource Servers

Resource servers must verify tokens before executing actions. Decoding a JWT only reads its claims; it does not prove the token is valid.

Required steps depending on token type:

- Verify signature or introspection response.
- Verify allowed issuer.
- Verify audience matches the resource server.
- Check expiration and `not-before`.
- Check scopes/roles/authorization details.
- Verify client/subject/tenant mappings.
- Check token type and proof-of-possession where applicable.
- Enforce authorization on the specific resource and action.

Do not share a single verification key across all issuers or trust domains without explicit policy. When using JWKS, control issuer, key ID, algorithm, and caching; never fetch keys from arbitrary URLs supplied inside a token.

## 17. Audience, Scope, Issuer, and Subject

These claims and properties identify who issued a token, whom it targets, and whom it represents.

| Property | Question | Common Misconfiguration |
|---|---|---|
| Issuer | Who issued the token? | Accepting untrusted issuers |
| Subject | Which user or workload does it represent? | Subject mapping hitting the wrong tenant |
| Audience | Which resource is it intended for? | One API accepting tokens meant for another API |
| Scope | Which actions is the client allowed? | Overly broad scopes or missing checks |
| Client ID | Which application requested the token? | Another client misusing the token |
| Tenant | Which boundary does the token belong to? | Cross-tenant access |
| Expiry | Until when is the token valid? | Excessively long-lived tokens |

Audience restriction prevents tokens from being replayed at other services. Scope is only one layer of authorization; APIs still must check object/tenant permissions and business conditions. Never trust `sub` or tenant claims unless the issuer and mapping are verified.

## 18. Refresh Tokens, Rotation, and Reuse Detection

Refresh tokens typically outlive access tokens and allow minting new access tokens. Consequently, refresh tokens must be protected as high-value credentials.

Controls:

- Store refresh tokens in secure storage suited to the client type.
- Enable refresh token rotation when supported by the authorization server.
- Detect reuse of rotated tokens and revoke the token family/session per policy.
- Bind refresh tokens to client, subject, and grant.
- Enforce idle timeouts and absolute lifetimes.
- Revoke on logout, password reset, account compromise, or consent revocation per policy.
- Never send refresh tokens to resource servers.
- Never log tokens or store them in browser `localStorage` when safer options exist.

Rotation is ineffective if the server accepts old tokens indefinitely. Understand token family semantics, concurrent refreshes, and race handling across multiple tabs/devices.

## 19. Token Exchange and Delegation

A service may exchange a received token for another token tailored to a downstream service. Token exchange restricts audience and scope, though it also introduces additional issuers, trust links, and delegation paths.

Review:

- Which services are permitted to exchange tokens?
- How do input and output tokens differ in issuer/audience?
- Are subject and actor kept distinct?
- Can scopes expand during exchange?
- Are delegation chains and depth bounded?
- Do downstream services check actor/subject and audience?
- Are exchange events audited?

Distinguish **on-behalf-of** (a service calling on behalf of a user) from **client credentials** (a service calling on its own behalf). Avoid passing user tokens to every downstream service when only workload identity is needed.

## 20. Workload Identity and Secretless Authentication

Workload identity lets services prove identity based on their runtime environment—such as managed identities, Kubernetes service account federation, cloud instance identities, or OIDC federation from CI. Secretless authentication reduces reliance on static long-lived API keys or client secrets.

Controls:

- Trust policies restrict issuer, subject, audience, and workload attributes.
- Separate identities per application, environment, and trust boundary.
- Tokens have short TTLs and minimal permissions.
- Metadata endpoints or identity sockets are accessible only to authorized workloads.
- Do not let untrusted containers share a broad node identity.
- Audit token issuance, exchanges, and role assumptions.
- Maintain procedures to disable workloads and revoke trust.

Secretless does not mean credential-free; private keys, short-lived tokens, or metadata assertions still require protection. Risk shifts from managing static secrets to protecting identity bootstrapping and federation policies.

## 21. Credential Storage on Clients, Servers, and Workloads

Storage location determines who can read, copy, or reuse a credential.

| Storage Location | Risks | Controls |
|---|---|---|
| Browser cookie | XSS, CSRF, theft | `HttpOnly`, `Secure`, `SameSite`, CSRF controls |
| Browser storage | Readable by same-origin scripts | Avoid storing long-lived bearer tokens; mitigate XSS |
| Mobile secure storage | Backups, debugging, rooted devices | Keychain/Keystore, device binding where appropriate |
| Server memory | Memory dumps or debug access | Minimize lifetime, restrict dumps |
| Environment variable | Process inspection, child processes, crash dumps | Scope to process, redact, avoid dumping |
| File/config | Commits, backups, bad permissions | Secret manager, file permissions, encryption |
| CI variable | Workflow logs, fork exposure | Protected secrets, approvals, isolated runners |
| Container image | Credentials baked into image layers | Never bake secrets into images |
| Cache/queue | Retention and consumer access | TTLs, access controls, encryption |

Do not apply the same storage pattern to every credential. Browsers, mobile apps, servers, and workloads have distinct threat models.

## 22. Credential Transmission and Channel Protection

Credentials should travel only over authenticated channels protected by TLS with proper certificate/hostname validation. However, TLS does not protect credentials after endpoint termination or from application logging.

Principles:

- Never transmit passwords, API keys, or tokens in URL query strings.
- Never send credentials over plaintext HTTP.
- Never place secrets in redirect URIs or referrers.
- Never include credentials in analytics/telemetry bodies.
- Use standard headers such as `Authorization` per protocol.
- Restrict forwarding tokens through proxies or services that do not need them.
- Verify TLS peers on both client and backend hops.
- Redact sensitive headers/bodies at gateways, APMs, and error reporting.

Across multi-hop paths, decide whether tokens are forwarded intact or exchanged for new credentials. Every hop must enforce an appropriate audience.

## 23. Browser Sessions and Cookies

After authentication, web applications typically maintain sessions via cookies or tokens. A session cookie is a credential if anyone holding it can impersonate the user.

Cookie controls:

- `Secure` so it is sent only over HTTPS.
- `HttpOnly` so JavaScript cannot read the cookie directly.
- `SameSite` aligned with cross-site flows and CSRF defenses.
- Narrow `Path`/`Domain` scoping.
- Random session IDs with sufficient entropy, rotated on login and privilege changes.
- Idle timeouts and absolute timeouts.
- Server-side session revocation on logout, account recovery, or compromise.
- Never log or place cookie/session IDs in URLs.

Cookie flags do not replace CSRF tokens or origin validation in all flows. If an application stores bearer tokens in JavaScript storage, evaluate XSS and token-theft risks thoroughly.

## 24. Mobile, Desktop, and Public Clients

Public clients cannot reliably keep client secrets confidential by embedding them in binaries. APKs, IPAs, desktop packages, and JavaScript bundles can be reverse-engineered and extracted.

Design:

- Use Authorization Code + PKCE for native/public clients where appropriate.
- Use system browsers and verified redirect URIs/app links.
- Store tokens in platform secure storage.
- Never hardcode shared client secrets or private keys in apps.
- Limit token audience/scope and lifetime.
- Use app attestation/device signals as supplemental signals, not sole proof.
- Support remote logout/revocation and lost-device handling.
- Protect deep links and custom URL schemes from interception.

Do not treat obfuscation or certificate pinning as ways to keep a client secret confidential. If a secret is distributed to every installation, assume attackers can extract it.

## 25. Credential Forwarding and Service-to-Service Calls

In multi-service architectures, credentials may be forwarded via API gateways, BFFs, message consumers, or backend services. Broadly forwarding tokens can grant downstream services more authority than needed.

Principles:

- Each service receives only credentials with the appropriate audience.
- Use token exchange to downscope or swap audiences.
- Distinguish user delegation from workload identity.
- Never forward refresh tokens downstream.
- Avoid forwarding browser cookies to internal services unnecessarily.
- Bind service identities using mTLS or workload identity.
- Restrict reverse calls or lateral movement.
- Audit chains containing initiating subject, actor service, and downstream target.

Even if a gateway authenticates the user, backends must verify evidence they trust. Never trust client-supplied identity headers; accept only headers stripped and overwritten by a trusted gateway.

## 26. Credentials in Message Queues and Asynchronous Flows

Message queues complicate credential flows because messages may persist, retry, replay, or be processed by different consumers.

Review:

- Do messages embed credentials/tokens directly?
- How is consumer identity authenticated to the broker?
- Do producers and consumers have separate roles?
- Is tenant/subject/audience context inside messages signed or verified?
- How long do retry/dead-letter queues retain data?
- Are payloads logged or copied to analytics?
- Could a token expire before the message is processed?

Prefer avoiding embedding long-lived bearer credentials in messages. Pass references or necessary business context, and let consumers use workload identities for authorization. Where delegation is required, use tokens with audience and expiration aligned to asynchronous execution.

## 27. Credentials in CI/CD and the Software Supply Chain

Pipelines may hold registry tokens, cloud credentials, signing keys, and deployment tokens. An untrusted pull request or dependency script can execute on a secret-bearing runner if workflows do not separate trust boundaries.

Controls:

- Separate untrusted build/test jobs from trusted publish/sign/deploy jobs.
- Use workload federation/OIDC instead of long-lived cloud keys.
- Expose secrets only to protected branches/environments and approved jobs.
- Separate registry read, package publish, artifact signing, and deploy permissions.
- Scope tokens by repository, branch, workflow, audience, and TTL.
- Keep secrets out of artifacts, caches, and build logs.
- Rotate/revoke credentials if a runner or repository is compromised.
- Audit token issuance and role assumption by workflow identity.

Never grant fork pull requests access to production secrets. Evaluate every action or plugin that can execute prior to credential use.

## 28. Credential Rotation, Expiry, and Revocation

Rotation replaces a credential with a new one; expiry invalidates it after a set time; revocation invalidates it early. These three mechanisms address different scenarios.

A sound plan defines:

- Credential owners and consumers.
- Credential type, issuer, and storage location.
- Lifetime, rotation interval, or event triggers.
- Overlap windows between old and new credentials.
- How new credentials are distributed to consumers.
- How to verify all consumers have switched.
- How old credentials and related caches/sessions are revoked.
- Rollback procedures on failed rollouts without restoring compromised credentials.

For self-contained tokens, revocation may require denylists, introspection, key rotation, or short lifetimes. For API keys, revocation relies on issuer-side state. For certificates, CA revocation/deny policies and updated trust stores are required. Never assume clicking "revoke" instantly invalidates all cached copies.

## 29. Clock Skew, TTL, and Refresh Races

Short-lived credentials depend on clocks and refresh logic. Clock skew can cause tokens to be rejected prematurely or accepted longer than intended if validators misbehave.

Review:

- Are nodes time-synchronized?
- Do validators apply bounded leeway for `nbf`, `iat`, and `exp`?
- Do clients refresh sufficiently ahead of expiration?
- Can multiple replicas refresh simultaneously and trigger a token storm?
- Does refresh token rotation handle concurrency/races across tabs/devices?
- Do caches store actual expiration rather than a hardcoded default TTL?
- Are clock rollbacks or time drift detected?

Do not widen leeway excessively to "fix" clock bugs. Fix clock synchronization and keep tolerances small per protocol and operational needs.

## 30. Credential Leakage via Logs, Traces, and Error Handling

Credentials can be accidentally recorded by application logs, reverse proxies, APMs, tracing, crash dumps, debug output, support bundles, or command history.

Controls:

- Redact `Authorization`, cookies, passwords, client secrets, and token fields.
- Never log raw request/response bodies by default when authentication data is present.
- Never put tokens into trace baggage or metric labels.
- Mask or hash identifiers if correlation is required.
- Protect log access, retention, and exports.
- Test redaction using canary credentials.
- Never return raw token validation errors or internal key details to clients.
- Treat crash dumps and diagnostic artifacts as sensitive data.

Logs need enough metadata to investigate—issuer, client, pseudonymized subject, audience, scope, request ID, decision, and timestamp—without storing raw credential values.

## 31. Credential Theft, Replay, and Credential Stuffing

Credentials can be stolen via phishing, malware, malicious browser extensions, source leaks, log leaks, misconfigured storage, supply chain attacks, or compromised endpoints.

Common scenarios:

- Password reuse leading to credential stuffing.
- Bearer tokens extracted from browser storage or logs.
- Refresh tokens copied and reused.
- API keys committed to repositories.
- Private keys exported from build runners.
- Session cookies stolen via XSS or compromised devices.
- Workload tokens retrieved via metadata endpoints or misconfigured container boundaries.
- Attackers replaying credentials from other networks or clients.

Mitigate risk using phishing-resistant MFA, short-lived tokens, audience restrictions, proof-of-possession where appropriate, device/workload identities, rate limits, secret scanning, secure storage, and rapid revocation. MFA does not protect tokens or sessions stolen after authentication.

## 32. Credential Flows and Privilege Escalation

Credential flows can create privilege escalation paths when new credentials are minted from existing ones, or when services exchange/delegate tokens into broader scopes.

Paths to examine:

- User tokens exchanged for service tokens with overly broad audiences.
- Workloads able to read secrets containing another workload's credentials.
- CI identities able to assume deployment/admin roles.
- Token endpoints allowing clients to request unapproved scopes.
- API gateways authenticating callers while backends accept spoofed headers.
- Refresh tokens remaining unrevoked after account disablement.
- Service accounts able to mint credentials for other principals.
- Certificate trust mapping client identities into admin roles.

Trace attack paths from initial credential compromise to critical resources. Inspect the identity, policy, and approval requirements at each step; look for places where tokens switch subject, actor, audience, or privilege.

## 33. Credential Inventory and Flow Register

The inventory must track both credential objects and the flows using them. One credential may serve many consumers; one consumer may receive credentials from many issuers.

| Field Group | Suggested Fields | Purpose |
|---|---|---|
| Identification | Credential ID, type, fingerprint/reference | Identify without storing secret values |
| Issuer | IdP, authorization server, CA, vault | Establish trust origin |
| Subject/client | User, workload, app, service account | Identify principal |
| Holder | Browser, process, pod, runner, device | Identify where stored/used |
| Verifier | API, gateway, broker, resource server | Identify enforcement point |
| Audience/scope | API/resource/action | Bound permissions |
| Path | Source, hops, destination, trust boundary | Map the flow |
| Storage | Vault, secure storage, cookie, memory | Assess exposure |
| Lifetime | Issued, expires, refresh, idle timeout | Manage lifecycle |
| Delegation | Exchange, actor, downstream | Trace privilege chains |
| Revocation | Method, owner, propagation time | Assess revocation readiness |
| Monitoring | Issuance, usage, failures, anomalies | Enable detection |
| Governance | Owner, purpose, approval, review date | Assign accountability |
| Evidence | Last verified, tests, audit reference | Verify controls |

Example record:

```yaml
credential_flow_id: orders-api-to-inventory
credential:
  type: workload_access_token
  value_storage: process_memory
issuer:
  type: workload_identity_provider
  trust_domain: production-workloads
subject:
  workload: orders-api
  environment: production
holder:
  runtime: orders-api-pod
verifier:
  resource_server: inventory-api
  expected_issuer: approved-workload-issuer
  expected_audience: inventory-api
authorization:
  scopes:
    - inventory.read
  resource_boundary: orders-tenant
lifecycle:
  lifetime: short-lived
  refresh: workload_identity_exchange
  revocation: disable-workload-and-revoke-trust
governance:
  owner: orders-platform
  purpose: read-inventory-for-order-processing
  review_date: recorded-in-evidence
monitoring:
  issuance_audit: enabled
  resource_access_audit: enabled
```

Values are illustrative only. Never store tokens, passwords, private keys, or secret values in the inventory. Use secret references, fingerprints, and metadata needed to link systems.

## 34. Scoped Testing of Credential Flows

Testing must define the credential type, issuer, client, subject, audience, resource server, and permitted operations. Use test accounts/tenants, canary tokens, and non-production keys.

The test plan should record:

- Issuers, clients, subjects, and resources in scope.
- Credential types and grants/flows under test.
- Expected audience, scope, lifetime, and trust boundaries.
- Storage/transport/logging locations permitted for inspection.
- Whether tests are read-only or exercise sandbox issuance/revocation.
- Prohibition on harvesting or replaying production credentials.
- Request rate, duration, and token exchange limits.
- Stop conditions, owner, rollback, and contact.
- Evidence logging metadata only, never raw credential values.

Verification steps:

1. Map source, issuer, holder, verifier, resource, and every hop.
2. Verify credentials are issued to the right subject/client and trust domain.
3. Verify issuer, signature/introspection, audience, scope, and expiration.
4. Check redirect URIs, PKCE/state/nonce, or federation claims per flow.
5. Verify credentials do not appear in URLs, logs, traces, artifacts, or unprotected caches.
6. Confirm downstream services receive only tokens with needed audiences and scopes.
7. Test refresh rotation, reuse detection, and revocation in a sandbox.
8. Test tokens with wrong issuer/audience, expired tokens, or insufficient scopes to confirm rejection.
9. Verify service/workload identities and delegation chains.
10. Verify logout, account disablement, and revocation affect sessions/tokens per policy.
11. Verify alerts and audits correlate issuance with resource access.
12. After remediation, re-test and update the flow register.

Never test real credentials against out-of-scope resources or replay real user tokens. Never record full canary tokens in evidence; store masked identifiers or fingerprints only.

## 35. Responding to a Compromised Credential Flow

When a token, key, password, or session is exposed, determine which credential, issuer, consumers, and resources accepted it.

Procedure:

1. Identify credential type, issuer, subject/client, audience, scope, and timeframe.
2. Preserve issuance logs, token exchange events, resource access logs, and config history.
3. Identify where the credential may have been copied: browser, process, runner, logs, caches, queues, or artifacts.
4. Revoke tokens/sessions/keys or disable clients/workloads per runbook.
5. Rotate potentially exposed shared secrets, private keys, or certificates.
6. Revoke related refresh token families, session cookies, and downstream credentials.
7. Trace token exchange/delegation chains and accessed resources.
8. Check for persistence mechanisms such as new API keys, service accounts, OAuth clients, or trust policy changes.
9. Restore issuer/authorization policies and deploy fresh credentials.
10. Confirm consumers have adopted new credentials and reject old ones.
11. Update inventories, detections, rotation policies, and access reviews.

Never merely reset a password if the attacker still holds session cookies or refresh tokens. Revoke all derived credentials and related sessions, and inspect mint/exchange paths to prevent re-issuance.

## 36. Risk Prioritization and Governance Metrics

Prioritize based on credential power, replayability, privilege, audience breadth, lifetime, consumer count, and revocability.

| Factor | Assessment Question |
|---|---|
| Credential power | Does it grant routine data reads or identity/platform administration? |
| Exposure | Does it appear in browsers, logs, artifacts, caches, or runners? |
| Issuer trust | Are the issuer and signing keys protected? |
| Audience | Can the token be used across more resources than necessary? |
| Scope | Do permissions exceed client/subject needs? |
| Lifetime | How long does the credential live, and does it refresh? |
| Binding | Is it bearer or bound to a key/device/workload? |
| Delegation | Where downstream can it be exchanged or forwarded? |
| Revocation | Can it be revoked and propagated within target SLAs? |
| Monitoring | Can issuance, holder, and resource use be correlated? |

Typically high-priority cases:

- Long-lived refresh tokens or API keys without rotation.
- Tokens with broad audiences accepted by multiple APIs.
- Production credentials stored in client bundles, logs, or build artifacts.
- Workload identities able to read secrets or assume roles outside scope.
- Overly broad issuer signing key or client registration permissions.
- Backends forwarding bearer tokens without restriction.
- Logout or account disablement failing to revoke critical sessions/tokens.
- Missing logs preventing identification of where a token was used.

Trackable metrics:

| Metric | Meaning |
|---|---|
| Percentage of credentials with owner and purpose | Measures inventory coverage |
| Percentage of workloads using short-lived/federated credentials | Measures reduction in static secrets |
| Percentage of tokens with audience restrictions | Measures scope containment |
| Percentage of clients using PKCE/strong client auth where appropriate | Measures flow hardening |
| Count of credentials leaked via source/logs/artifacts | Tracks exposure |
| Percentage of refresh tokens with rotation/reuse detection | Measures refresh controls |
| Revocation and verifier propagation time | Measures containment speed |
| Count of out-of-policy token exchanges/delegations | Detects anomalous trust paths |
| Percentage of flows with issuer/holder/verifier/resource mapping | Measures flow visibility |
| Percentage of consumers identified during rotation | Measures lifecycle readiness |

Each metric needs defined scope, denominator, data source, and cadence. Never treat the count of secrets in a vault as the sole metric; evaluate where credentials are presented, validated, forwarded, and revoked.

## 37. Practical Example: Credential Flow from Browser to Two APIs

A web application lets employees view orders and check inventory. The browser redirects users to the IdP via OIDC Authorization Code + PKCE. After login, a BFF holds the session cookie and keeps access/refresh tokens server-side. The BFF calls the Orders API; the Orders API needs data from the Inventory API.

Initially, the BFF forwarded the same access token to both APIs even though the token carried only the Orders API audience. The Inventory API verified the signature but skipped audience checking. Refresh tokens were also written to debug logs during certain timeout errors.

| Observation | Risk | Remediation |
|---|---|---|
| Orders-audience token sent to Inventory | Token confusion / cross-resource use | Use token exchange to mint an Inventory-audience token |
| Inventory skips audience validation | Accepts tokens meant for other APIs | Enforce issuer, audience, scope, and expiry |
| Refresh token appears in debug logs | Long-lived credential can be replayed | Redact logs, revoke/rotate token family |
| BFF and API share client identity | Hard to distinguish actor and scope | Separate workload identities per service |
| Missing consumer inventory | Hard to assess impact during revocation | Maintain flow register and ownership |

The team kept refresh tokens in protected server-side storage, used `HttpOnly`/`Secure`/`SameSite` session cookies, disabled token logging, configured the Orders API to accept only its own audience, and used token exchange for the Inventory API. The Inventory API enforced issuer, audience, scope, and tenant checks. Sandbox tests confirmed Orders tokens were rejected by Inventory, wrong-scope tokens were denied, and rotated refresh tokens could not be reused.

This example demonstrates that a token with a valid signature can still be misused at the wrong service if audience is unchecked. Control the entire chain of issuance, holder, exchange, validation, and downstream authorization.

## 38. Common Mistakes

- **Calling every credential a token:** ignores differences among passwords, keys, assertions, and sessions.
- **Protecting only the secret manager:** overlooks browsers, runners, logs, caches, and downstream copies.
- **Treating JWT decoding as validation:** skips signature, issuer, audience, and expiry checks.
- **Using ID tokens to call APIs:** confuses authentication assertions with access tokens.
- **Sharing one token across multiple APIs:** broad audiences enable replay and cross-resource abuse.
- **Forwarding bearer tokens across every service:** creates uncontrolled delegation chains.
- **Embedding client secrets in public clients:** secrets can be extracted from app bundles.
- **Misusing PKCE/state/nonce roles:** leaves gaps for code interception, CSRF, or token substitution.
- **Not rotating refresh tokens:** stolen tokens remain valid too long.
- **Logging out only in the UI:** server-side sessions or refresh tokens remain active.
- **Sharing workload identities:** compromising one service impacts many others.
- **Logging Authorization headers:** turns telemetry into a credential store.
- **Ignoring message queues:** tokens linger inside retry and dead-letter queues.
- **Granting CI forks access to production secrets:** untrusted code can exfiltrate credentials.
- **Revoking only the root credential:** forgets derived tokens, sessions, and downstream credentials.
- **Ignoring clock skew and refresh races:** rejects valid tokens or causes refresh storms.

## 39. Credential Flow Management Checklist

- [ ] Issuer, subject, holder, verifier, audience, and resource are mapped.
- [ ] Every credential has a type, owner, purpose, scope, lifetime, and revocation method.
- [ ] Trust boundaries and all credential transmission/storage/cache hops are documented.
- [ ] Passwords are hashed with a dedicated algorithm; plaintext is never stored.
- [ ] API keys and client secrets have narrow scope, expiration, owner, and rotation.
- [ ] OAuth grants match client types; password grant is not used in new designs.
- [ ] Public clients using Authorization Code enforce PKCE and strict redirect URIs.
- [ ] OIDC ID tokens are distinguished from access tokens and fully validated.
- [ ] Resource servers verify signatures/introspection, issuer, audience, expiry, and scope.
- [ ] Refresh tokens are protected, rotated, and monitored for reuse where supported.
- [ ] Token exchange/delegation keeps subject, actor, audience, and scope explicit.
- [ ] Workloads use identity federation/managed identities where appropriate.
- [ ] Credential storage fits browsers, mobile apps, servers, CI, and workloads.
- [ ] TLS peers are verified; credentials never travel in URLs or plaintext channels.
- [ ] Session cookies use `Secure`, `HttpOnly`, `SameSite`, and appropriate timeouts.
- [ ] Service-to-service calls forward only needed credentials with matching audiences.
- [ ] Queues, caches, artifacts, traces, and logs do not store credentials outside policy.
- [ ] CI/CD isolates untrusted workflows from publish/sign/deploy credentials.
- [ ] Rotation, expiration, revocation, and propagation are tested.
- [ ] Clock sync, TTLs, refresh races, and cache invalidation are managed.
- [ ] Detections exist for credential stuffing, replay, token reuse, and anomalies.
- [ ] Incident response revokes root credentials, sessions, and derived credentials.
- [ ] Testing uses canary accounts/tokens/keys in scope without replaying production credentials.
- [ ] Inventory tracks owners, consumers, trust boundaries, evidence, and review dates.

A credential flow is the path of identity proofs and access authority through a system. When an organization controls issuer, subject, holder, verifier, audience, scope, storage, delegation, expiration, and revocation across every trust boundary, credentials are usable only by the intended principal, on the intended resource, for the intended window—and incidents can be contained and revoked without overlooking derived tokens or sessions.
