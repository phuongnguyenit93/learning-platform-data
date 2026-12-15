# Client secret protection

## Learning objectives

Within the **Client credentials** chapter of the **Token Security Fundamentals** module, **client secret protection** means safeguarding the credentials that a **confidential OAuth Client** uses to prove its identity to the **Authorization Server (AS)**. If an application's secret leaks, an attacker can attempt to impersonate the app to request access tokens, maintain access, or abuse permissions granted by the AS to that client. Using HTTPS or signing JWT access tokens **does not automatically resolve** a leaked client secret.

After this lesson, you will be able to:

1. Distinguish **`client_id`**, **`client_secret`**, **access tokens**, **refresh tokens**, AS JWT signing keys, and keys used for sender-constrained tokens.
2. Identify which environments **can** hold a client secret (confidential backends) and which **cannot** keep a shared secret confidential (SPAs/native apps).
3. Design the secret lifecycle: **generate with a CSPRNG → distribute securely → store → use → monitor → rotate → revoke/destroy**.
4. Use `client_secret_basic` at the token endpoint over HTTPS and understand the limits of other client authentication methods.
5. Prevent secret leakage through source code, CI/CD, container images, environment variables, config files, URLs, logs, traces, crash dumps, and reverse proxies.
6. Build **zero/low-downtime rotation** strategies, handle suspected secret compromises, and distinguish revoking client credentials from revoking issued access tokens.
7. Apply these principles in **Spring Security, BFFs, and microservice communication**, along with error and multi-tenant permission testing.

## 1. What is a client secret and why must it be protected?

In OAuth 2.0, a Client is an application requesting permission to use protected resources. When a **confidential client** is registered with the AS to use a **client secret**, the secret acts as a **shared authentication credential** between the Client and the AS.

~~~text
Client ID:      billing-worker
Client secret:  <HIGH_ENTROPY_SECRET_FROM_SECURE_STORE>
Grant allowed:  client_credentials
Target API:     billing-api
Scope allowed:  billing:read
~~~

`client_id` is the registered name/identifier of the application, **not a password**. `client_secret` is the credential enabling its holder to prove it is the corresponding confidential client, per the authentication method supported by the AS.

### Client secrets are not access tokens

| Component | Where is it used? | Who issues/manages it? | When compromised |
|---|---|---|---|
| **`client_id`** | Authorization/token requests, metadata, and audits. | Registered by AS. | Typically not a secret; must not be treated as authentication proof. |
| **Client secret** | Client authenticates to the **AS token endpoint** and eligible AS endpoints. | AS/registration, stored on Client and AS per security model. | Attacker can try impersonating the Client to **mint new tokens**. |
| **Access token** | Client presents to **Resource Server (RS)**. | Issued by AS based on grant and policy. | Valid bearer token copies can be replayed within granted bounds. |
| **Refresh token** | Client uses at **AS token endpoint** to obtain new access tokens. | Issued by AS if policy permits. | Can sustain long-term access until expiry/revocation. |
| **AS JWT signing key** | AS signs, RS verifies JWT access tokens per key trust. | Managed by AS, typically asymmetric keys. | Risk of forging tokens if private signing key is compromised. |
| **DPoP/mTLS private key** | Proves authority to use key/certificate at designated checkpoints. | Client manages corresponding key per profile. | Attacker able to use the key may bypass part of sender binding. |

**Never send `client_secret` to the RS as if it were an `Authorization: Bearer` token.** The RS requires an access token with the right audience, scope, issuer, and lifetime; client secrets exist for the AS to authenticate the Client, not for business APIs to identify callers.

### Two distinct severity tiers

- **Leaking a short-lived access token:** the attacker can attempt using that token during its remaining lifetime within its audience/scope and constraints.
- **Leaking an active client secret:** the attacker can attempt **requesting additional new access tokens** under the Client's identity, even after old tokens expire, until the credential is revoked or blocked by policy.

Severity depends on which grants the Client may use. A Client granted only `billing:read` for a single tenant has vastly different impact from a Client holding admin permissions across multiple APIs. **Least privilege and secret protection must go hand in hand.**

## 2. Trust model: who needs to know the secret?

~~~mermaid
sequenceDiagram
    participant C as Billing Worker (confidential client)
    participant Vault as Secret Manager
    participant AS as Authorization Server
    participant RS as Billing API
    C->>Vault: Fetch credential per workload identity/policy
    Vault-->>C: Secret or credential usage capability
    C->>AS: POST /token over TLS + client authentication
    AS->>AS: Verify credential; evaluate grant, resource, scope, tenant
    AS-->>C: Access token for billing-api
    C->>RS: Authorization: Bearer <ACCESS_TOKEN>
    RS->>RS: Verify token, audience, scope, and invoice permissions
    RS-->>C: Authorized data
~~~

In a shared client secret model:

1. **AS** holds verification data for the Client's registered credential.
2. **Client backend** has permission to retrieve/use the credential per policy.
3. **Secret manager or workload runtime** may handle distributing/decrypting the credential within trust boundaries.
4. **RS does not need to know the client secret** to verify access tokens.
5. **Browsers/frontends/public apps must never receive the secret** just for the convenience of calling the AS.

### A simple design rule

> A client secret should exist only in components that **genuinely must use it to authenticate the Client**, and only for **the time required**.

Copying the secret across extra services, containers, logs, or test environments increases the places where an attacker can steal the credential.

## 3. When should you NOT use a client secret?

**A client secret is a credential for confidential clients, not a way to turn a public client into a confidential one.**

### SPA / browser JavaScript

An SPA delivered to a user's browser:

~~~javascript
// ANTI-PATTERN: never put a client secret into the browser bundle.
const clientId = "shop-spa";
const clientSecret = "NOT_A_SECRET_ON_THE_CLIENT";
~~~

Even if code is minified, obfuscated, Base64-encoded, or build-time injected, users/attackers can inspect the bundle, runtime, and outbound requests. A shared secret **is no longer a trustworthy secret**.

For an SPA acting directly as an OAuth Client, use the **public client** model and **Authorization Code + PKCE** when supported by the AS; protect redirects, state/transactions, browser token storage, and XSS. Never use the **Client Credentials flow** directly in a frontend to acquire service permissions.

### Native / mobile apps

A client secret baked into an APK/IPA/desktop binary can be extracted from the installer package or runtime environment. Native apps are typically **public clients** in OAuth as well, requiring system browsers/external user-agents, Authorization Code + PKCE, and platform-appropriate token storage.

A device's hardware-backed keystore can strengthen protection for **device-specific keys**, yet **a shared client secret distributed across all devices** does not become a system-wide secret because of it.

### Backend / BFF

A Backend / Backend for Frontend (BFF) operating inside a controlled environment can be a **confidential client** provided it protects credentials, token endpoint calls, and sessions securely.

~~~text
Browser -> BFF:
    HttpOnly; Secure; SameSite session cookie

BFF -> Authorization Server:
    Authorization Code + PKCE + client authentication

BFF -> Resource Server:
    access token with exact audience/scope
~~~

The browser **never needs to see the client secret**. The BFF must still defend against CSRF, session-hijacking XSS, session theft, and securely store access/refresh tokens server-side.

### When alternatives to shared secrets exist

If supported by the AS and infrastructure, consider **`private_key_jwt`**, **mTLS client authentication**, or **workload identity federation** to avoid placing a long-lived static shared secret in many locations. Switching mechanisms **does not eliminate credential management**: private keys, certificates, workload identities, or token assertions still require protection and access controls.

## 4. Threat model for client secrets

### How secrets can leak

| Leak vector | Scenario | Broken boundary |
|---|---|---|
| **Source/repository** | Secret hardcoded in `application.yml`, test fixtures, old commits, or pull requests. | Anyone reading source/history holds the credential. |
| **CI/CD** | Workflows print environment variables, run debug commands, or archive configs in artifacts. | Build runners/logs capture the secret. |
| **Container image** | Secret placed in `Dockerfile ENV`, `ARG`, layer, or build files. | Anyone pulling the image/inspecting layers can extract it. |
| **Runtime/host** | World-readable secret files, process dumps, backups, shell history. | Attackers with system read access steal the credential. |
| **Kubernetes/Orchestrator** | Overly broad Secret read permissions or secrets in public manifests. | Workloads/staff without need-to-know gain access. |
| **HTTP transport** | Secret placed in query string, plaintext HTTP, proxy logging request bodies/headers. | Credential appears outside the AS and Client. |
| **Observability** | APM/traces capturing `Authorization` or request payloads. | Monitoring systems become a credential store. |
| **SSRF/metadata endpoints** | App tricked into calling internal secret/metadata endpoints unchecked. | Attacker indirectly steals credentials or tokens. |
| **Insider/compromised service** | Principal has overly broad vault read access or machine is breached. | Credential misused beyond intent. |

~~~mermaid
flowchart TD
    A["Attacker wants Client permissions"] --> B{"Can attacker obtain client secret?"}
    B --> C["Source / image / CI artifact"]
    B --> D["Logs / traces / proxy"]
    B --> E["Vault / runtime / host"]
    C --> F["Credential still active"]
    D --> F
    E --> F
    F --> G{"Does AS accept client authentication?"}
    G -- Yes --> H["AS evaluates grant + resource + scope + tenant"]
    H --> I["Can mint tokens within client's permissions"]
    I --> J["RS verifies token, action, object, and tenant"]
    G -- No --> K["Reject client"]
~~~

The goal is not merely "hiding the secret." **Registration/policies at the AS** and **authorization at the RS** must still limit the damage if a secret leaks. An application that only needs to read one API must never hold credentials capable of requesting organization-wide admin scopes.

## 5. Generating strong client secrets

### Entropy matters more than visual length

A secret must be **unpredictable and independent** of user IDs, client IDs, timestamps, system names, or memorable passwords. Generate it using a **cryptographically secure pseudorandom number generator (CSPRNG)** — never `java.util.Random`, `Math.random()`, or sample strings.

Java example generating **32 random bytes** (~256 bits of ideal entropy given a proper random source) and encoding as unpadded Base64URL:

~~~java
import java.security.SecureRandom;
import java.util.Base64;

final class ClientSecretGenerator {
    private static final SecureRandom RANDOM = new SecureRandom();

    static String generate() {
        byte[] bytes = new byte[32];
        RANDOM.nextBytes(bytes);
        return Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(bytes);
    }
}
~~~

This illustrates **generating a random string**, **not** a complete AS implementation. Issuing, storing, one-time displaying, verifying, and revoking secrets requires an audited, access-controlled registration workflow.

### Anti-patterns to avoid

~~~text
client_secret = client_id
client_secret = "password123"
client_secret = "billing-worker-2026"
client_secret = md5(client_id)
client_secret = timestamp + random_small_number
client_secret = same_shared_secret_for_every_service
~~~

A long string with a predictable structure remains weak. **Never issue the same secret to multiple Clients**: if one service is breached, an attacker must not be able to impersonate other services with that credential.

### Secrets are opaque values

Do not embed permissions inside a secret's format like `tenant-a:admin:2026` and parse the string to decide access. **The AS is the authoritative source** for client identity, grant types, audience, and scopes. The secret is merely a credential; permission changes must flow through AS/RS policies.

### Avoid disclosure during initial provisioning

If the AS must display a secret for an admin to copy into a secure store, support **one-time display**, secure channels, and proper admin authentication. Never send secrets in plaintext emails/chats/tickets or attach them to audit reports. After issuance, keep a **version identifier or non-usable fingerprint** for operations instead of displaying the full secret again.

## 6. Client authentication with `client_secret_basic`

In OAuth 2.0 (RFC 6749), a confidential client can authenticate at the token endpoint using HTTP Basic per AS configuration. With `client_credentials`:

~~~http
POST /token HTTP/1.1
Host: auth.example.test
Authorization: Basic <STANDARD_BASE64_OF_FORM_ENCODED_CLIENT_ID_AND_SECRET>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=client_credentials&scope=billing%3Aread
~~~

**Note:** HTTP Basic uses **standard Base64**, not Base64URL, and Base64 **is not security encryption**. Client ID and secret must be **form-encoded per RFC 6749 §2.3.1 before joining with `:` and Base64-encoding**. Prefer OAuth libraries that handle this standard formatting over assembling strings manually.

### Minimum requirements

1. The token endpoint uses **HTTPS** with TLS certificate verification enabled.
2. The client authentication method must **match the client's registration**.
3. Never place secrets in query strings, URL paths, redirect URIs, or browser authorization requests.
4. Never write `Authorization` headers to access logs, traces, error reports, or HTTP debug logs.
5. The AS **rate-limits**, returns proper errors, and does not reveal secret validity details via overly verbose messages.
6. The AS validates grant, scope, resource, and tenant **after authenticating the client**, never granting permissions solely because the secret matched.

### Illustrative token response

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "<ACCESS_TOKEN_FOR_BILLING_API>",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "billing:read"
}
~~~

The client secret **does not appear in the token response**. The access token may be a JWT or opaque token. Per RFC 6749, for Client Credentials, a refresh token **SHOULD NOT** be issued; normally the Client uses its own credential to request a new access token when needed.

### Why not use the secret at the Resource Server?

~~~http
GET /invoices HTTP/1.1
Host: api.example.test
Authorization: Bearer <ACCESS_TOKEN_FOR_BILLING_API>
~~~

The Billing API must verify tokens and permissions; it **must not** require `billing-worker`'s `client_secret`. Forcing multiple APIs to accept the shared secret directly turns every API into a potential leak point for the root credential and breaks the boundary between **client authentication at the AS** and **access-token authorization at the RS**.

## 7. Comparing client authentication methods

| Method | Actual credential | Advantages | Responsibilities/risks |
|---|---|---|---|
| **`client_secret_basic`** | Shared client secret via HTTP Basic at token endpoint. | Broadly supported in OAuth 2.0. | Requires secret protection, TLS, header/log redaction, and rotation. |
| **`client_secret_post`** | Shared secret in POST form body. | Supported by some ASs/clients. | Bodies can be logged; avoid when a better method exists, requires TLS. |
| **`client_secret_jwt`** | JWT assertion signed via HMAC with shared secret. | Avoids sending raw secret in each assertion. | Still a shared secret; must protect HMAC key and fully validate assertions. |
| **`private_key_jwt`** | JWT assertion signed by Client's private key. | AS verifies via public key; AS needs no raw shared secret. | Key management, `iss`/`sub`/`aud`, expiry, `jti`, and rotation. |
| **mTLS client authentication** | TLS client certificate and ability to use private key. | Transport-layer client auth suited to backend-to-backend. | PKI, certificate lifecycle, proxy termination/trust boundary. |
| **Workload identity federation** (when AS supports) | Short-lived assertion from trusted workload identity system. | Can reduce long-lived static shared secrets. | Must prevent workload identity spoofing, audience/issuer confusion, and over-privileging. |

### `client_secret_jwt` is not a JWT access token

In this method, the Client creates a **client assertion** signed with the shared secret and sends it to the AS. This assertion JWT **authenticates the Client**; it does not represent permission to call Orders/Billing APIs. The AS must verify the audience targeting the token endpoint/AS, client issuer/subject, expiration, allowed HMAC algorithm, nonce/`jti` when required by profile, and related conditions.

**Never reuse a client secret as the AS's access-token signing key**. Trust boundaries and key lifecycles differ. Likewise, never use the secret to self-sign custom JWTs and expect an RS to accept them as AS-issued tokens.

### Choosing a method is not "more complex equals better"

When choosing, weigh AS capabilities, TLS/proxy layers, secret managers/keystores, rotation procedures, latency, and the threat model. `private_key_jwt` or mTLS can avoid sharing symmetric secrets with the AS differently, yet a leaked private key remains severe. **What matters is a vetted and properly operated mechanism.**

## 8. Client-side storage: secret manager instead of source code

Strong rule: **application code references only the credential name/configuration, while the real value is injected through a controlled runtime channel**.

### Comparing storage locations

| Location | Risk | Recommendation |
|---|---|---|
| **Git source**, even private repos | History, forks, artifacts, and repo readers can keep long-lived copies. | **Never commit secrets**; scan commits/history on suspected leaks. |
| **`application.yml` with plaintext secret** | Secret travels with source/packages/config backups. | Use external configuration, vault injection, or secret stores. |
| **Environment variables** | Easy to inject yet exposed in debug output, process inspection, crash dumps, runtime access. | Use only if runtime/injection path is secured; never treat env vars as an absolute vault. |
| **File mount from secret store** | Readable if ACLs are wrong or container volumes/shared paths leak. | Mount read-only, restrict principals/permissions, rotate, never write files into images. |
| **Vault/KMS/secret manager** | Requires managing store access policies, identities, and availability. | Usually suitable when paired with auditing, RBAC, encryption at rest, versioning, and rotation. |
| **Container images/layers** | Secrets can survive in registries/layers even after a later `rm` step. | Never bake secrets via `ARG`/`ENV` or copy secret files into images. |
| **Logs/APM/backups** | Diagnostic systems often capture credentials inadvertently. | Redaction, restricted access, and strict retention policies. |

### A permission principle for secret managers

~~~text
Workload identity: billing-worker-prod
Allowed secret:    /prod/oauth/billing-worker/client-secret
Allowed operation: read/use current approved version
Denied:            /prod/oauth/* for every other client
Denied:            list-all-secrets, change-policy, delete-all-secrets
~~~

Secret names/paths above are illustrative. Using workload identity at runtime eliminates hardcoding a **static vault password** to fetch the client secret. However, you must protect the identity/metadata/credentials granting vault access, or you merely shift the weakness to another secret.

### Never pass via command-line arguments

Avoid:

~~~text
java -jar billing.jar --client-secret=<REAL_SECRET>
curl -u billing-worker:<REAL_SECRET> https://auth.example.test/token
~~~

Values can leak into shell history, process command lines, CI logs, or crash diagnostics. Use OAuth libraries and secure secret-loading channels; never enable `-v`/debug traces printing credentials in real environments.

## 9. Provisioning credentials via CI/CD, containers, and Kubernetes

### CI/CD

A pipeline needing a client secret for integration tests or deployment must:

1. Scope permissions only to the **necessary job/environment**, rather than exposing org secrets to all pipelines.
2. Never expose secrets to **untrusted pull requests** or unreviewed code.
3. Never print full environments, HTTP headers, rendered deployment manifests, or stack traces holding secrets.
4. Restrict retention and read permissions for logs/artifacts.
5. Scrub secrets from temporary files/caches and handle compromised runners.
6. When supported, use **short-lived workload federation** instead of static shared CI credentials.

### Container images

Never put client secrets into `Dockerfile ARG`, `ENV`, layers, or build artifacts. Running `RUN rm secret.txt` in a subsequent layer **does not reliably purge data from earlier layers**. Images should be publishable and scannable independently while **containing zero production credentials**.

### Kubernetes Secrets do not guarantee absolute secrecy

Kubernetes has a **Secret** resource, yet data is typically Base64-encoded in manifests/APIs. **Base64 is representational encoding, not security encryption.** You must secure the control plane, etcd/encryption-at-rest if used, RBAC, service accounts, admission policies, and the delivery path into pods.

~~~text
Namespace:      production
Workload:       billing-worker
Secret source:  secret manager / Kubernetes Secret per architecture
Mount:          read-only inside required container
Access:         authorized service account only
Audit:          who read/changed credential versions and when
~~~

Never commit manifests with Base64-encoded secrets into a repo pretending they are encrypted. And never grant `get/list/watch secrets` to all service accounts in a namespace.

### Rotating at runtime

A runtime may load secrets **via environment variables at startup** or **via dynamically updated file mounts**. These behave differently:

- Environment variables in a running process **do not automatically update** when the secret manager rotates a version.
- File mounts may update depending on platform/integration, yet the application may **cache the old value** in memory.
- Never assume updating the vault means every instance immediately switches to the new secret.
- Controlled reload/restart mechanisms and observable credential versions **without printing secret values** are required.

## 10. Protecting credentials in transit

### HTTPS/TLS must not be bypassed

Token endpoints receiving `client_secret_basic` or `client_secret_post` must use HTTPS with full **server certificate validation**. Never skip TLS certificate verification or accept arbitrary certificates when an environment misbehaves:

~~~text
BAD:
  trustAllCertificates = true
  disableHostnameVerification = true
  POST secret to http://auth.internal/token

GOOD:
  use https://auth.example.test/token
  validate TLS chain and hostname
  use a configured trust store and secured proxy paths
~~~

"The AS sits on the internal network" does not turn plaintext HTTP into a secure channel. Service meshes, reverse proxies, ingress, egress, and sidecars must also be analyzed for where TLS begins and ends.

### Reverse proxies and API gateways

If a proxy terminates TLS:

- Check whether the proxy sees the **`Authorization` header containing the client secret**.
- Never log headers, request bodies, or packet captures inadvertently containing credentials.
- Protect the proxy → AS backend connection; authenticate the proxy or use TLS/mTLS between components as needed.
- Strip/overwrite untrusted forwarded headers; prevent Internet clients from injecting fake metadata.
- Restrict which gateways/routes can reach the token endpoint.

### Never put client secrets in URLs

~~~http
GET /token?client_id=billing-worker&client_secret=<SECRET> HTTP/1.1
Host: auth.example.test
~~~

**This is an anti-pattern.** URLs/queries routinely appear in access logs, browser histories, monitoring, proxy caches, or referrers depending on context. OAuth token endpoints expect requests in the appropriate method and format, never GETs containing secrets.

## 11. Logging, telemetry, and managing accidental leaks

### Commonly overlooked places

| Component | Data accidentally recorded | Countermeasure |
|---|---|---|
| **HTTP client debug** | `Authorization: Basic ...`, form `client_secret`. | Disable/sanitize sensitive headers and body logging. |
| **Gateway/reverse proxy** | Token endpoint headers/requests, traces. | Redact prior to shipping telemetry, segregate access logs. |
| **APM/OpenTelemetry exporter** | HTTP headers, exception attributes, URLs. | Allowlist safe fields, filter credentials upstream. |
| **Application exceptions** | Full requests, config objects, and environments. | Never serialize secrets/configs; use categorized error codes. |
| **Support tickets** | Screenshots of secrets, curl commands, or raw logs. | Use fingerprints/versions, delete copies, rotate on suspected leak. |
| **Crash/heap dumps** | Secrets in `String`/memory. | Restrict creation/viewing, encrypt/secure storage, enforce retention. |
| **Test reports/recordings** | HTTP cassettes capturing real requests. | Fake credentials, redaction, restrict environments and access. |

### Audits must still support investigation

Do not record **secret values**, yet record:

~~~json
{
  "event": "oauth.client_authentication",
  "client_id": "billing-worker",
  "environment": "prod",
  "credential_version": "v7",
  "result": "denied",
  "reason": "credential_expired",
  "correlation_id": "audit-987"
}
~~~

`credential_version` is an operational identifier **unusable in place of the secret**. An irreversible fingerprint derived from a high-entropy secret can also aid incident correlation if security policy permits, though hashing secrets on every request is unnecessary.

### Never rely solely on "UI masking"

A UI displaying `******` does not prove the backend, network traces, or logs lack the real secret. Redaction must happen **before sensitive data leaves controlled boundaries**, not merely at UI presentation time.

## 12. How should the Authorization Server store and verify secrets?

The AS maintains **client registrations and credential state**: ID, secret/key type, policies, version, expiration, and revocation status. Never store or return plaintext secrets beyond what the system strictly requires.

### A viable verification design

For **high-entropy random secrets**, the AS can store a **one-way verifier** instead of raw plaintext when protocol and software allow. Controlled hash/MAC functions or vetted credential-verifier backends work well; for low-entropy password-like secrets, use proper password hashing — and ideally **never issue weak secrets in the first place**.

~~~text
Client registration:
    client_id             = billing-worker
    credential_version    = v7
    verifier              = <ONE_WAY_VERIFIER_NOT_USABLE_AS_SECRET>
    state                 = active
    created_at            = <TIMESTAMP>
    expires_at            = <TIMESTAMP_OR_POLICY>
    allowed_grants        = {client_credentials}
    allowed_resources     = {billing-api}
    allowed_scopes        = {billing:read}
~~~

**Note:** if an AS has a specialized requirement to recover raw secrets, evaluate **encrypted secret storage** and decryption access separately, rather than pretending one-way hashing always suffices. **Never invent custom hashing, encryption, or comparison algorithms** to replace vetted AS software.

### What the AS must enforce

1. Accept only the **registered client authentication method** and allowlisted algorithms.
2. Compare credentials/credential verifiers in a way that **avoids obvious timing vulnerabilities**, using trusted libraries.
3. Verify the credential is still **active**, matches the client, matches permitted usage, and is unrevoked.
4. Block brute-forcing, credential stuffing, and anomalous token endpoint probing via rate limiting/monitoring policies.
5. Optionally support **multiple temporarily active credential versions** to enable safe rotation.
6. Never let successful Client authentication automatically grant **out-of-policy scopes/audiences**.
7. Never return raw secrets via registration-read endpoints, introspection, or audit APIs.

### Avoiding credential confusion

A client can have multiple secret versions during rotation. The AS must match against the **specific `client_id` and active records**, never scanning whether a secret "exists anywhere in the system" and misidentifying the client. Never accept requests containing multiple conflicting client auth methods and arbitrarily pick the higher-privilege credential.

## 13. Zero-downtime client secret rotation

**Rotation** replaces an old secret with a new one per policy. Perform it **periodically based on risk** and mandatorily upon signs of exposure. Multi-instance systems need a staged, monitored process — not simply editing a file and restarting one machine.

### Typical zero/low-downtime workflow

~~~mermaid
sequenceDiagram
    participant Op as Operator / Automation
    participant AS as Authorization Server
    participant Vault as Secret Manager
    participant W1 as Worker Instance 1
    participant W2 as Worker Instance 2
    Op->>AS: Create credential v8, keep v7 active boundedly
    AS-->>Op: Secret v8 once via secure channel
    Op->>Vault: Store v8, mark active/deployed version
    Op->>W1: Rolling reload/redeploy to use v8
    Op->>W2: Rolling reload/redeploy to use v8
    W1->>AS: Request token with v8
    AS-->>W1: Success if policy valid
    W2->>AS: Request token with v8
    AS-->>W2: Success if policy valid
    Op->>Op: Confirm all workers switched to v8
    Op->>AS: Revoke v7 (end overlap)
    AS-->>Op: v7 no longer accepted
~~~

### Step-by-step checkpoints

1. **Inventory:** identify client ID, environment, instances/jobs using the secret, copy locations, and owners.
2. **Generate:** AS creates v8 via CSPRNG; activates per policy, optionally allowing v7/v8 overlap **for a short window**.
3. **Distribute:** store v8 in secret manager; never send via tickets/email/chat or commit to CI/CD.
4. **Migrate runtimes:** rolling restart/reload instances and scheduled jobs; observe authentication via **credential version**, never printing secrets.
5. **Verify:** confirm the token endpoint accepts v8 and workloads actually obtain tokens with the right resource/scope.
6. **End overlap:** disable v7 once confirmed unused, enforcing a strict deadline.
7. **Clean up:** purge old copies from runtime stores/docs/backups where feasible; update audits and the next rotation schedule.

### When the AS allows only one active secret

Not all ASs support multiple simultaneous active credentials. If rotating immediately **invalidates v7**, you need an alternative cutover plan: near-synchronized rollout, scheduled maintenance windows, or migrating to a client auth method with smoother rotation. **Never assume zero downtime when the provider does not support overlap**.

### Overlap windows carry risk

Two simultaneously active secrets double the credentials open to abuse. Never keep v7 "just in case" indefinitely. Set deadlines, track version telemetry, and alert if v7 remains in use past the target date.

### Rotating client secrets differs from rotating JWT signing keys

- **Client secret rotation:** replaces the credential the Client uses to authenticate to the **AS**.
- **AS signing key rotation:** replaces the key the AS uses to sign JWTs; RSs must update/trust the corresponding JWKS.
- **Refresh token rotation:** replaces refresh tokens inside grants to limit theft impact.

These three operations have distinct purposes and lifecycles. **Never equate rotating a client secret with revoking all old access tokens.**

## 14. Revoking secrets and responding to suspected exposure

### Scenario: secret committed to a repository

A developer accidentally commits a production secret to source code, then deletes the line in a new commit.

**That is not enough**, because the secret may persist in Git history, clones, artifacts, CI caches, or copies read by others. Priority actions:

1. **Treat the secret as compromised**, identifying affected client/environment/permissions and risk scope.
2. **Revoke/rotate the secret** at the AS per urgency; if risk is high, temporarily disable the Client to halt new token issuance.
3. **Update secret manager/runtimes** with the new credential via appropriate cutover procedures.
4. Inspect already-issued tokens, **scopes/audiences/tenants**, and anomalous token endpoint/client auth activity.
5. Address **issued access/refresh tokens** per AS/RS capabilities and revocation policies.
6. Hunt down and purge copies from logs, history, artifacts, container registries, and backups; scrub public locations **after disabling the credential**.
7. Investigate root cause, update secret scanning/policies, access controls, and alerts.

### When an attacker holds the client secret

~~~mermaid
flowchart TD
    A["Suspected client secret leak"] --> B["Identify client, grant, audience, scope, and tenant"]
    B --> C{"Can attacker request new tokens?"}
    C -- Yes / unclear --> D["Rotate/revoke credential; consider disabling client"]
    C -- Unclear --> D
    D --> E["Deploy new credential to legitimate workloads"]
    E --> F["Investigate AS token issuance and RS access audits"]
    F --> G["Consider revoking tokens/grants, shortening TTL, or checking state"]
    G --> H["Fix leak source and confirm old secret unused"]
~~~

### Do issued access tokens automatically become invalid?

**Not necessarily.** Rotating or revoking a client secret stops **new client authentication**, yet already-issued access tokens may:

- Remain valid if the RS verifies **JWT signatures/`exp` offline** without checking revocation state.
- Be blocked if token introspection/denylist/AS policy/RS state supports corresponding revocation.
- Carry shorter lifetimes or sender-key/certificate bindings, limiting abuse by design.

**Never claim all access is revoked** solely because the AS disabled v7. Assess issued tokens/grants and all involved Resource Servers.

### Incident timeline table

| Phase | Required action | Why? |
|---|---|---|
| **Upon detection** | Restrict usable credentials, preserve evidence, scope impact. | Stop further token minting. |
| **During replacement** | Migrate legitimate workloads to new credential; monitor failed/succeeded auth by version. | Avoid leaving uncontrolled fallback paths open. |
| **After revoking old secret** | Inspect issued tokens and RS accesses, enforce revocation/TTL. | Dead secret does not mean dead tokens. |
| **Post-incident** | Secret scanning, vault RBAC, log redaction, incident postmortem. | Prevent recurrence. |

## 15. Spring Security: configuration without hardcoding client secrets

### Registration for a backend service

Example Spring Boot application using OAuth 2.0 Client Credentials:

~~~yaml
spring:
  security:
    oauth2:
      client:
        registration:
          billing-service:
            provider: company-auth
            client-id: billing-worker
            client-secret: ${BILLING_CLIENT_SECRET}
            client-authentication-method: client_secret_basic
            authorization-grant-type: client_credentials
            scope:
              - billing:read
        provider:
          company-auth:
            token-uri: https://auth.example.test/token
~~~

**`${BILLING_CLIENT_SECRET}` is a Spring config placeholder** pointing to a runtime value, **not** a real secret. Supply it via controlled pipelines/workloads/secret managers. Never use defaults like `${BILLING_CLIENT_SECRET:dev-secret}` in production, which risk silently running with a weak value.

Notes:

- `token-uri` uses HTTPS and must enforce valid TLS certificate checks.
- `client-secret` does not mean Spring automatically protects the credential in source/CI/runtime.
- Client Credentials needs no browser; **never** store secrets in SPAs.
- If the AS requires `resource` (RFC 8707), configure a **custom token request** per supported API/framework; the snippet above does not automatically enforce audience.

### `AuthorizedClientManager` uses tokens instead of hand-rolled code

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClientManager;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClientProvider;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClientProviderBuilder;
import org.springframework.security.oauth2.client.AuthorizedClientServiceOAuth2AuthorizedClientManager;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClientService;
import org.springframework.security.oauth2.client.registration.ClientRegistrationRepository;

@Configuration
class BillingOAuthConfig {
    @Bean
    OAuth2AuthorizedClientManager serviceClientManager(
            ClientRegistrationRepository registrations,
            OAuth2AuthorizedClientService authorizedClients) {
        OAuth2AuthorizedClientProvider provider =
                OAuth2AuthorizedClientProviderBuilder.builder()
                        .clientCredentials()
                        .build();

        var manager = new AuthorizedClientServiceOAuth2AuthorizedClientManager(
                registrations, authorizedClients);
        manager.setAuthorizedClientProvider(provider);
        return manager;
    }
}
~~~

This illustrates a **backend service** independent of end-user HTTP servlet requests. Spring can reuse unexpired access tokens or fetch new ones depending on provider/store, yet you must still configure TLS, token caching, expiry skew, secret sources, retries, and failure handling for your environment.

### Client sends only the access token to the API

~~~java
import org.springframework.security.oauth2.client.OAuth2AuthorizeRequest;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClient;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClientManager;
import org.springframework.web.client.RestClient;

final class BillingApiClient {
    private final OAuth2AuthorizedClientManager manager;
    private final RestClient api = RestClient.create();

    BillingApiClient(OAuth2AuthorizedClientManager manager) {
        this.manager = manager;
    }

    String readInvoices() {
        OAuth2AuthorizeRequest request = OAuth2AuthorizeRequest
                .withClientRegistrationId("billing-service")
                .principal("billing-worker-service")
                .build();
        OAuth2AuthorizedClient authorized = manager.authorize(request);
        if (authorized == null || authorized.getAccessToken() == null) {
            throw new IllegalStateException("Service authorization unavailable");
        }
        String tokenValue = authorized.getAccessToken().getTokenValue();
        return api.get()
                .uri("https://api.example.test/invoices")
                .headers(headers -> headers.setBearerAuth(tokenValue))
                .retrieve()
                .body(String.class);
    }
}
~~~

`principal("billing-worker-service")` in the authorized-client manager API **does not set the token's `sub` claim**; the AS determines the service principal per registration/policy. The example assumes a Bearer token for Billing. If the token is **DPoP-bound** or **certificate-bound**, the HTTP client must send the matching sender proof; never use this Bearer snippet to skip binding requirements.

### When debugging client authentication errors

Never enable logging of full Basic headers or dump environment variables. Check:

~~~text
client_registration_id   = billing-service
client_auth_method       = client_secret_basic
credential_version       = v8       # metadata, not the secret value
token_endpoint           = https://auth.example.test/token
auth_result              = invalid_client
runtime_version          = deployment-42
~~~

Inspect deployed version, vault policies, TLS trust, alignment between client registration and AS, and rotation state. **Never output secrets to UIs or logs for a "quick comparison."**

## 16. Client secret protection in BFFs and multi-service systems

### BFF using Authorization Code

A confidential BFF can authenticate the Client when exchanging an authorization code; keeping the client secret server-side does not replace:

- **PKCE S256** to bind the authorization code to each transaction's verifier.
- `state`, issuer, redirect URI, session binding, and callback validation.
- User consent/AS policies per client, resource, and scope.
- Protecting `HttpOnly; Secure; SameSite` session cookies and CSRF defenses.
- Protecting access/refresh tokens backend-side and revoking on logout/consent changes.

**A client secret authenticates the application**, not proving the user consented to `orders:read` or has permission to read another tenant's orders.

### Microservices

Suppose:

~~~text
Orders Service -> Billing API:
    client_id = orders-to-billing
    scope     = billing:read
    aud       = billing-api

Reports Worker -> Reports API:
    client_id = reports-worker
    scope     = reports:export
    aud       = reports-api
~~~

Maintain **separate client registrations/credentials** wherever permission boundaries differ, instead of handing one shared `platform-admin-secret` to all services. Separating credentials enables targeted revocation, accurate auditing, and smaller blast radii when one service is breached.

### Multi-tenant

A valid client secret for a client holding `billing:read` **does not prove permission to read invoices for every tenant**.

~~~text
Verified service client: billing-worker
Allowed tenant:          tenant-a
Access token audience:   billing-api
Access token scope:      billing:read

Requested invoice:       inv-999
Invoice tenant:          tenant-b

=> DENY unless explicit cross-tenant authorization exists.
~~~

The AS can bind clients to tenants/policies; the RS must still verify the actual invoice and service permissions. Caller-supplied `X-Tenant-Id` headers or `tenant=...` queries **never prove entitlement**. Guard against **confused deputy**: a backend holding strong service credentials must never act for weak callers to return unauthorized data.

## 17. Client secrets and post-issuance token protections

### Secrets protect token acquisition, not every token usage step

~~~mermaid
flowchart LR
    C["Client: holds client secret"] -->|"Authenticates to AS"| A["Authorization Server"]
    A -->|"Issues access token"| T["Access token with right aud/scope/TTL"]
    T -->|"Client presents to RS"| R["Resource Server"]
    R -->|"Verify token + permission"| D["Permitted data"]
~~~

If the access token is **bearer**, an attacker holding an unexpired copy can attempt to use it at the RS **without needing the client secret**, within the token's accepted scope.

| Protection layer | Question answered | Does NOT automatically guarantee |
|---|---|---|
| **Client secret/client auth** | Who is requesting a token at the AS? | Who is presenting a bearer token at the RS? |
| **PKCE in Authorization Code** | Was the code exchanged with the right transaction's verifier? | That tokens copied post-issuance cannot be replayed. |
| **Audience + scope** | Which API/actions is the token for? | That the principal can read every record? |
| **JWT signature/introspection** | Is the token valid and issued by a trusted issuer? | That the current holder owns the Client's private key? |
| **DPoP** | Can the caller sign a proof with the key bound to token and request? | That XSS/malware cannot use keys inside the client? |
| **mTLS certificate-bound token** | Does the token match the TLS connection's client certificate? | That secrets/keys aren't leaked or proxies misconfigured? |
| **RS object authorization** | Is the principal/service permitted on the specific object/tenant? | That tokens/credentials need no protection? |

### Sender-constrained tokens

If the threat model demands limiting abuse of copied tokens, combine:

- **DPoP (RFC 9449):** binds the access token to public JWK thumbprint `cnf.jkt` and requires signed JWS proofs with `htm`, `htu`, `iat`, `jti`, `ath`, and nonce when required.
- **mTLS-bound access tokens (RFC 8705):** binds the token to certificate thumbprint `cnf["x5t#S256"]`; the RS checks the TLS connection's actual certificate.

**Authenticating the client via mTLS at the AS does not guarantee the access token is certificate-bound at the RS.** The AS must issue the binding, and the RS must enforce the matching cert/proof. Even so, an attacker able to use the private key or Client runtime can still abuse permissions; pair with workload controls and authorization.

### Revocation has multiple targets

When a client secret leaks, operations must examine **at least three objects**:

1. **Client credential**: the AS must stop accepting the revoked credential.
2. **Authorization grant/refresh token**: may require revocation per policy if present.
3. **Already-issued access tokens**: the RS needs a way to detect status for early revocation, or accept TTL exposure per risk.

Do not conflate these three states.

## 18. Client secret protection test matrix

Assume `billing-worker` is a confidential client permitted `client_credentials` by the AS, requesting only `aud=billing-api` with `scope=billing:read` for tenant A.

| Case | Expectation | What it proves |
|---|---|---|
| Client authenticates with valid secret, valid grant/resource/scope | **AS issues token**. | Credential and policy both valid. |
| Caller knows only `client_id`, not secret | **AS rejects**, typically `invalid_client`. | ID is not a credential. |
| Caller sends secret off by one character | **AS rejects**. | Secret must match verifier. |
| Client uses revoked secret | **AS rejects** even if runtime still caches old string. | Credential lifecycle. |
| Client uses expired secret | **AS rejects** per policy. | Expiry enforcement. |
| SPA embeds client secret in JavaScript bundle | **Fails architecture review**; not treated as confidential. | Public secrets aren't secret. |
| Secret placed in Git commit/CI logs | **Detected and treated as compromised**, rotated/investigated. | Secret scanning and incident response. |
| Secret resides in Docker image layer | **Fails review**; rebuild cleanly and rotate if exposed. | Supply chain protection. |
| Kubernetes Secret Base64-encoded and committed publicly | **Fails review**; Base64 is not encryption. | Orchestrator hardening. |
| Workload A has permission to read workload B's secret | **Denied by RBAC/secret policy**. | Secret manager least privilege. |
| Client sends secret over plaintext HTTP | **Design rejected**. | TLS protection. |
| Client sends secret in URL query | **Rejected**. | No URL/log exposure. |
| Token endpoint receives conflicting Basic and POST secrets simultaneously | **Rejected or handled strictly per profile**, never chosen arbitrarily. | Avoid credential confusion. |
| Valid secret yet Client requests out-of-policy `payments:refund` | **AS refuses that scope**. | Client auth does not replace authorization. |
| Valid secret, requests `aud=orders-api` outside registration | **AS rejects or denies resource**. | Audience limitation. |
| During rotation, v7 and v8 temporarily permitted | **Both work only during defined overlap window**. | Controlled rotation. |
| Post-overlap, worker still sends v7 | **AS rejects**, alerts on un-updated workload. | No immortal old secrets. |
| v8 updated in vault while process still holds v7 in env | **Detected and safely redeployed/reloaded**. | Runtime secret refresh. |
| Attacker uses leaked credential before revocation | **Risk of minting tokens within client permissions**. | Secret compromise impact. |
| Secret revoked while old JWT access token still valid | **May remain usable** if RS verifies offline only. | Credential revocation vs token revocation. |
| Billing token sent to Orders API | **Orders rejects**. | Audience validation. |
| `billing:read` token attempts refund | **RS rejects**, usually 403. | Scope limitation. |
| Token has right scope yet invoice belongs to tenant B | **RS rejects**. | Tenant/object authorization. |
| Attacker holds bearer token without knowing client secret | **Token replay risk persists**. | Client auth differs from sender proof. |
| DPoP-bound access token missing proof or key mismatch | **RS rejects**. | Token binding enforcement. |
| Token endpoint temporarily fails, app falls back to static admin token | **Forbidden**, must fail closed. | Never bypass for availability. |
| Logs scrubbed yet APM captures Basic Authorization | **Fails**; fix entire telemetry pipeline. | End-to-end redaction. |
| Secret manager unavailable and app lacks valid credential | **Never self-authenticates**. | Fail closed. |

Testing must span the **token endpoint, secret manager/runtime, and Resource Server**; merely verifying Java code calls `setBearerAuth` **proves neither client secret protection nor valid audience/tenant authorization**.

## 19. Reasoning scenarios

**Scenario A — Client secret in an SPA.** A team wants to skip OAuth login and puts `client_secret` in a JavaScript bundle to call `grant_type=client_credentials`. What is wrong?

**Explanation:** JavaScript bundles run in a public environment; users or attackers can extract the secret and mint service tokens. An SPA is a public client in that model; use Authorization Code + PKCE for user permissions or a BFF/backend holding service credentials per proper architecture.

**Scenario B — Base64-encoded secret.** A Docker image contains `CLIENT_SECRET_BASE64` and decodes it at runtime before calling the AS. Is that secret protected?

**Explanation:** No. Base64 is representational encoding, not security. Anyone with the image or config access can recover the secret. Fetch secrets via protected runtime channels instead of baking them into images.

**Scenario C — Right secret, wrong scope.** Billing Worker authenticates to the AS yet requests `payments:refund` despite only being permitted `billing:read`. Should the AS grant it?

**Explanation:** No. Client authentication only proves the credential; it does not allow bypassing grant/scope/tenant policies.

**Scenario D — Secret rotated yet token still works.** Secret v7 is revoked by the AS; a previously issued JWT access token still has 10 minutes left and the RS verifies offline. Is the token still usable?

**Explanation:** Possibly. Rotating credentials stops minting new tokens with v7, without automatically invalidating issued access tokens. TTLs or RS revocation/state checks are required if immediate cutoff is demanded.

**Scenario E — Two-version rotation.** A system runs 20 worker instances; the AS lets v7/v8 coexist briefly. Deployment moved 19 machines to v8, leaving one on v7. Should v7 be revoked immediately?

**Explanation:** Decide based on deadlines, risk, and availability goals; track credential versions to update the last machine or accept it failing safely once revoked. **Never extend overlap indefinitely**, nor enable a client authentication bypass.

**Scenario F — Password in Basic header.** A developer sees `Authorization: Basic ...` is Base64 and assumes it is safe over HTTP. Correct?

**Explanation:** Wrong. Base64 is trivially reversible; credentials must travel over verified HTTPS/TLS and stay out of logs.

**Scenario G — Using secret as Bearer token.** A client calls Billing API with `Authorization: Bearer <CLIENT_SECRET>`. Should the RS accept it?

**Explanation:** No. Client secrets are for client authentication at the AS; the RS must accept only access tokens meant for Billing with valid issuer, audience, scope, and object permissions.

**Scenario H — Secret in vault yet logged by logger.** An app loads its secret properly from a vault, then enables HTTP client debug logging that prints Basic Authorization. Is it safe?

**Explanation:** No. A secret manager protects storage, whereas logging breaks security during use. Redact at app/HTTP client/proxy/APM layers, treat the secret as exposed, and rotate accordingly.

**Scenario I — mTLS replacing shared secrets.** A team migrates from `client_secret_basic` to mTLS client authentication and concludes credential management is no longer needed. True?

**Explanation:** No. Client certificates/private keys still require secure storage, access restrictions, rotation, and compromise handling. Furthermore, mTLS client auth at the AS does not automatically create mTLS-bound access tokens at the RS.

**Scenario J — One secret for all services.** Ten microservices share `platform-client-secret` with `scope=admin` to simplify config. What is the risk?

**Explanation:** Compromising one service exposes shared permissions across many services, hindering auditing and targeted revocation. Separate client registrations, credentials, and scopes/audiences by duty.

**Scenario K — Caller-declared tenant.** A service has `billing:read` for tenant A, yet the caller sends `X-Tenant-Id: tenant-b`. Can it fetch tenant B's invoices?

**Explanation:** No, absent tenant B permissions. Headers are untrusted input; the RS must verify entitlements from trusted sources and actual invoice ownership.

**Scenario L — AS rate limit returns 503.** The token endpoint fails; the worker considers anonymous API calls or temporarily disabling the token validator. What should happen?

**Explanation:** Never bypass. Use valid cached tokens per policy if unexpired, bounded retries/backoff, circuit breakers, and fail when unable to authenticate. Availability is never a reason to drop identity verification.

## Client secret protection implementation checklist

1. **Identify client type:** place shared client secrets only in confidential backends capable of protecting credentials; SPAs/native apps cannot reliably hold shared secrets.
2. **Enforce least privilege:** dedicated client ID/credential per workload; constrain grant types, resources/audiences, scopes, and tenants.
3. **Generate strong secrets:** CSPRNG, high entropy, unique per client; never guessable from IDs/timestamps, never shared across services.
4. **Provision and store securely:** secret manager/vault or equivalent, RBAC, auditing, encryption at rest, restricted read/use permissions.
5. **Keep secrets out of source/artifacts:** Git, container images/layers, CI test reports, public Helm manifests, or runbooks.
6. **Runtime controls:** workload identity, protected mounts/configs, file/process permissions, dump/debug limits, and understanding rotation refresh behavior.
7. **Standards-compliant client auth:** HTTPS token endpoint, `client_secret_basic` or registered method, no secrets in queries/redirects or conflicting methods.
8. **Redact end-to-end:** HTTP client, app, gateway, APM, crash dumps, backups, and support; never print Basic/secrets/tokens.
9. **AS enforces credential lifecycle:** active/expiry/version/revocation, rate limits, anti-credential-confusion, never returning raw secrets when reading registrations.
10. **Planned rotation:** create new version, roll out runtimes, verify all instances, close overlap, and revoke old version; plan ahead if AS allows only one active secret.
11. **Incident playbook:** treat committed/logged secrets as compromised, rotate/revoke, audit issued tokens, assess access/refresh tokens, scrub copies, and fix root cause.
12. **Do not conflate token lifecycles:** revoking a client secret differs from revoking grants, refresh tokens, and access tokens; handle RS state/TTLs as required.
13. **Protect access tokens:** issuer, audience, scope, `exp`/`nbf`, token type, DPoP/mTLS binding if needed; RS still authorizes tenants/objects.
14. **Negative testing:** wrong/old/expired secrets, rate limits, CI/image/log leaks, multi-instance rotation, wrong audience/scope, cross-tenant, AS downtime, and token replay.

## Key takeaways

**Client secret protection means safeguarding the credential a confidential OAuth Client uses to authenticate to the Authorization Server**, not protecting a "token" sent directly to a Resource Server. `client_id` is public; secrets must have **sufficient entropy, stay outside source code, reach only authorized workloads via secret managers/protected channels, and travel only to the token endpoint over HTTPS**. You must manage **least privilege, log redaction, lifecycle/rotation, and incident response**. For public frontends, **never embed client secrets**; where supported, consider private-key JWT, mTLS, or workload federation over static secrets. If a secret leaks, an attacker can attempt to **mint new access tokens**; however, **rotating the secret does not automatically invalidate already-issued access tokens**. The AS must still bound grants/resources/scopes; the RS must still validate tokens, audiences, scopes, and per-object/tenant permissions. Secret protection, token transport, token storage, and anti-replay are complementary layers, not substitutes for one another.

### References

- [RFC 6749 — The OAuth 2.0 Authorization Framework (Client Authentication and Client Credentials)](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7523 — JWT Profile for OAuth 2.0 Client Authentication and Authorization Grants](https://www.rfc-editor.org/rfc/rfc7523)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725)
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
- [OWASP — Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html)
- [OWASP — OAuth 2.0 Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OAuth2_Cheat_Sheet.html)
- [Spring Security Reference — OAuth 2.0 Client](https://docs.spring.io/spring-security/reference/servlet/oauth2/client/index.html)
- [Spring Security Reference — OAuth 2.0 Resource Server](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/index.html)
