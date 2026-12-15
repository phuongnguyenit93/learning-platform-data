# Client credential rotation: rotating OAuth client authentication credentials

Suppose `billing-worker` is an automated backend service calling an invoicing API. To request an access token, it authenticates to the **authorization server (AS)** using `client_secret`. One day, the security team discovers the secret appeared in deployment logs. If the old secret is deleted immediately in the AS while dozens of pods still hold the old configuration, token issuance stops and billing tasks fail. If the old secret is kept active too long, anyone who obtained it can still impersonate the client to request new tokens.

**Client credential rotation** is the controlled process of **replacing the credential used to authenticate an OAuth client**: generating or registering a new credential, distributing it and switching clients to the new credential, verifying operation, and invalidating the old credential at the right time. Depending on the authentication method, the credential may be a **client secret**, a **private key used to sign `private_key_jwt`**, or an **mTLS certificate/private key**. The goal is not merely "changing passwords periodically," but **shrinking the window during which a leaked credential remains valid**, maintaining uninterrupted authentication, and keeping an audit trail.

This lesson belongs to the **Client credentials** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module. It focuses on trust models and token lifecycles: distinguishing JWT/opaque tokens, access tokens/refresh tokens, OAuth 2.0/OIDC, issuance, scope, audience, storage, revocation, and preventing stolen or replayed credentials or tokens.

> **Principle:** rotating a client credential is an operation managing **client identity at the AS**. It **does not automatically** change `client_id`, widen scope/audience, or guarantee that all previously issued access tokens immediately become invalid.

## 1. Do not confuse four types of "secrets" in OAuth

| Component | Where is it used? | Can it be rotated? | Impact when compromised |
| --- | --- | --- | --- |
| `client_id` | Identifies the OAuth client in registrations/requests | Usually kept stable; creating a new registration is a separate change | **Not a secret**; knowing the ID does not prove client ownership |
| **Client credential** | Client authenticates to the AS, usually at the token endpoint | **Yes**: secret, signing key, mTLS certificate/key | Attacker can try impersonating the confidential client to request tokens or perform client-permitted actions |
| **Access token** | Presented to a resource server (RS) with matching audience | New tokens are **issued**; old tokens have separate expiry/revocation | A leaked bearer token can be used at the right RS until blocked |
| **Refresh token** | Client presents to AS/token endpoint for new tokens | May be **rotated** on each refresh per policy | Leaking a refresh token can allow obtaining more access tokens; has separate client binding/expiry/revocation |

**Client credential rotation differs from refresh token rotation.** When refresh token `R1` is used, the AS may issue `R2` and mark `R1` consumed to detect replay. When client secret `S1` is replaced by `S2`, multiple client instances may need an **overlap window** where the AS accepts both `S1` and `S2` for zero-downtime deployment.

Specifically, the OAuth 2.0 grant name **`client_credentials`** does not mean "every OAuth client uses a client secret." That grant lets a client receive access tokens **with the permissions of the client/service principal itself** per policy. Meanwhile, **client authentication** is the act of proving client identity, which is also used in the authorization code flow, refresh token grant, and token exchange when required.

### 1.1. Does a public client have a client secret to rotate?

A browser SPA or native mobile app is typically a **public client**: application code and bundled data can be extracted by users/attackers, so **a secret embedded in JavaScript or a binary cannot be treated as confidential**. Putting the same `client_secret` into all mobile builds and "rotating" it on app updates does not turn a mobile app into a confidential client.

For public clients, use authorization code + PKCE and measures appropriate for public clients; never promise security via an embedded secret. If confidential client authentication is needed, move the secret-holding component to a controlled **backend/BFF**. A first-party SPA remains a public client; a third-party backend can be a confidential client.

## 2. How do credentials participate in the OAuth 2.0 flow?

```mermaid
sequenceDiagram
    participant C as billing-worker (confidential client)
    participant SM as Secrets Manager
    participant AS as Authorization Server
    participant RS as invoices-api

    C->>SM: Retrieve active credential via authorized channel
    SM-->>C: Version S2 (do not log)
    C->>AS: POST /token + client authentication S2
    AS->>AS: Verify client, grant, scope, audience, and policy
    AS-->>C: Access token aud=invoices-api, short TTL
    C->>RS: Authorization: Bearer access token
    RS->>RS: Verify token + scope + object policy
    RS-->>C: API result
```

In a request using the `client_credentials` grant, the call to the token endpoint might look like:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <base64-encoded-registered-client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=invoices%3Awrite
```

This is an illustrative request. **Never** hardcode, print to terminal history, or place real secrets in examples. With HTTP Basic in OAuth, encoding `client_id` and `client_secret` must follow OAuth 2.0/RFC 6749 rules; use a standards-compliant OAuth client library instead of ad-hoc string concatenation.

Illustrative success response:

```json
{
  "access_token": "<new-access-token>",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "invoices:write"
}
```

`expires_in=600` is the **access token's lifetime** per this response, not the expiration of the client secret. Similarly, `client_secret_expires_at` (if a system supports corresponding metadata) refers specifically to the **client's secret**, not the `exp` inside the access token.

### 2.1. The client secret is verified by the AS, not the RS

In the flow above:

1. **AS** verifies `billing-worker`'s credential, permission for the `client_credentials` grant, `invoices:write` scope, and `invoices-api` resource.
2. **AS** issues an access token intended for the RS per policy. The token may be JWT or opaque.
3. **RS** verifies the access token via signature/JWKS or introspection, checking `iss`, `aud`, `exp`, scope, and object permissions.

**Never send `client_secret` in an `Authorization` header to the RS.** It is a credential for the client to authenticate to the AS. Any service accidentally receiving raw client secrets can become a leakage point with higher privilege than short-lived access tokens.

### 2.2. Other flows are also affected when credentials change

A confidential client may also use its credential in:

- **Authorization code flow:** backend exchanges an authorization code for tokens with client authentication and PKCE per profile.
- **Refresh token grant:** backend authenticates to the AS when using a refresh token, if client authentication is required.
- **Token exchange (RFC 8693):** service permitted by the AS exchanges tokens for another audience while authenticating as an OAuth client.
- **OIDC RP:** confidential Relying Party may use its credential at the token endpoint and other endpoints/profiles requiring client authentication.

Therefore, a rotation plan must check **every flow sharing the same client registration**, not just one `client_credentials` job. Changing a secret can break user login or token refresh flows if some backends still hold the old secret.

## 3. When is rotation needed?

RFC 6749 mandates no fixed "30/60/90-day" cycle for every OAuth client. Policy depends on the authentication method, threat model, credential lifetime, and compliance requirements.

| Trigger | Example | Priority |
| --- | --- | --- |
| **Scheduled rotation** | Internal policy limits client secret age | Scheduled, sufficient visibility to migrate all consumers |
| **Signs of exposure** | Secret printed in CI log, repository, or incident report | **Emergency**: block the old credential as soon as possible |
| **Access changes in people/systems** | Partner staff/operators rotate off duty | Evaluate secret access scope; rotate if exposure is uncontrolled |
| **Infrastructure migration** | Moving Secrets Manager, AS, or cloud environment | Shift trust boundaries; never copy credentials haphazardly |
| **Key/certificate nearing expiration** | `private_key_jwt` signing key/cert or mTLS cert approaching `NotAfter` | Must overlap to avoid breaking authentication |
| **Algorithm/deprecation prep** | Retiring legacy signing algorithms, updating PKI | Migrate per policy, not merely changing a secret string |
| **Client disabled or suspected compromised** | Partner workload compromised | May need to disable client/revoke grants alongside rotation |

**Choose cadence based on risk:** a service permitted to mint tokens for multiple sensitive APIs requires tighter controls than a narrow-scoped worker. Rotation does not replace secret minimization, storage controls, AS scoping, monitoring, or revoking issued tokens.

## 4. Three client authentication mechanisms and how their rotation differs

### 4.1. Client secret: `client_secret_basic` / `client_secret_post`

An AS may support `client_secret_basic` or `client_secret_post` per registration. `client_secret_basic` puts credentials in HTTP Basic at the token endpoint; `client_secret_post` puts them in the form body and is generally disfavored when a safer option exists because secrets easily appear in logs/body processing.

In a safe rotation:

1. AS **generates/registers `S2`** for `billing-worker`, keeping `S1` unrevoked.
2. Secret manager stores `S2` as the **new version**, restricting read access; never sent via chat/email/logs.
3. Instances begin using `S2` for new token requests, optionally rolled out gradually.
4. AS tracks the **credential ID/version** used (without logging secret values); confirms zero successful requests remain with `S1`.
5. Revoke `S1` and run a negative test attempting to use the old secret.

**Technical prerequisite:** the AS must support at least two active credentials during the overlap window, or a planned cutover/minimal-downtime rollout strategy is needed. Never assume every AS lets you create a "second secret"; some providers only allow one active secret, or rotating immediately replaces the old one.

### 4.2. `private_key_jwt`: rotating signing keys and JWKS

With `private_key_jwt` (RFC 7523 and related client-auth metadata profiles), the client signs a JWT assertion with a private key. The AS verifies the signature using the public key registered for **that exact client**.

Illustrative **assertion payload example**:

```json
{
  "iss": "billing-worker",
  "sub": "billing-worker",
  "aud": "https://auth.example.test/oauth2/token",
  "iat": 1893456000,
  "exp": 1893456060,
  "jti": "c00f48c4-417f-4351-bde0-3f1b89d9a3c4"
}
```

`iss`/`sub` are usually `client_id` in client assertions; `aud` targets the AS/token endpoint per **contract and profile**; `jti` can prevent **assertion replay** using short-lived stateful storage. This is **not an access token**, and the assertion's `aud` is **not** the output access token's `aud=invoices-api`.

Key rotation procedure:

- Generate a **new key pair** (`K2`) in HSM/KMS/keystore; private key **must never be exported** to client code, logs, or source.
- Register the **new public key** in the JWKS/registry trusted by the AS for `billing-worker`, while keeping `K1`'s public key during overlap.
- Wait for the AS/replicas/AS caches to **pick up the new key**, then switch the client to sign assertions using `K2` with a defined `kid`.
- Confirm all instances use `K2` and no valid assertions arrive with `K1` before removing the old public key.
- On key compromise, **remove/deny the old key urgently** per AS capabilities; do not wait for normal cache TTL expiration.

**`kid` is a key selection hint** among the registered trusted set, not an order to download arbitrary keys. The AS must never trust client-supplied `jku`/`x5u` to fetch keys from unknown URLs. The `alg` algorithm must also be allowlisted; never let clients downgrade to `none` or inappropriate algorithms.

### 4.3. OAuth mTLS: rotating certificates and private keys

With OAuth mutual TLS client authentication (RFC 8705), the client presents a **certificate and proof of private key possession during the TLS handshake**; the AS matches the certificate/identity per client configuration.

To rotate:

1. Issue a new compliant key/certificate (identity, EKU, chain/trust anchor, and PKI policy).
2. Update trust/registration or certificate/key pinning rules on the AS if pinning is used.
3. Allow both old and new certificates **within limits** during the transition window.
4. Roll out the new certificate/key to the client TLS stack and verify an **actual handshake**, not just file presence.
5. Revoke/remove the old certificate/key and update CRL/OCSP or pinning per architecture.

**Key insight:** if the AS issues **certificate-bound access tokens**, tokens may embed a `cnf`/thumbprint tied to the certificate used at issuance. When the client rotates certificates, **old access tokens bound to the old certificate cannot automatically be used with the new certificate**. A transition strategy is needed: keep using the old cert in a controlled manner for old tokens within the allowed window, or acquire new tokens bound to the new cert and replace the cache; never disable sender-binding verification at the RS.

Whether the AS accepts the new cert at the token endpoint and whether the RS accepts cert-bound access tokens at the API are **two separate steps**, both affected by TLS termination at gateways/service meshes. A self-asserted `X-Client-Cert` header does not prove an mTLS handshake occurred.

### 4.4. Comparison across methods

| Method | Credential to protect | Must be distributed before cutover | Common failure points |
| --- | --- | --- | --- |
| Client secret | Random confidential client secret string | New secret to AS and all consumers | AS lacks overlap; stale env/config, secret logging |
| `private_key_jwt` | Private signing key | New public key/JWKS to AS; new private key to signer | JWKS cache, wrong `kid`/`alg`, `jti` replay store |
| mTLS | Private key + certificate identity | Cert/key and AS/RS trust configuration | Cert chain/SAN, handshake, stale bound tokens, proxy termination |

**Do not switch from secret to `private_key_jwt` or mTLS simply by changing a header.** You must register the right `token_endpoint_auth_method`, publish keys/certificates per contract, configure the AS, and confirm client library support.

## 5. Zero-downtime rotation via controlled overlap windows

A clean mental model is a **credential state machine**, rather than an operation overwriting an environment variable:

```mermaid
stateDiagram-v2
    [*] --> Prepared: Generate S2 in secret store
    Prepared --> Registered: AS registers S2, keeps S1
    Registered --> Canary: Subset of clients uses S2
    Canary --> Cutover: All clients use S2
    Cutover --> Retired: AS disables S1
    Retired --> [*]
    Canary --> Rollback: S2 fails while S1 still permitted
    Rollback --> Registered: Fix and retry
    Registered --> EmergencyRevoke: S1 compromise detected
    Canary --> EmergencyRevoke: S1 compromise detected
    EmergencyRevoke --> Cutover: Evaluate fail-closed and recover safely
```

Secret state and **client registration** state are two different concepts. A client can remain `enabled` while `S1` is `retired`. Do not disable the entire client just to stop one credential if the AS supports revoking the exposed credential specifically while keeping the legitimate client alive.

### 5.1. Six-phase zero-downtime runbook

**Phase A – Inventory and preparation**

- Identify the exact `client_id`, AS/tenant/environment, grant types, token endpoint, and current authentication method.
- List all **consumers**: deployments/pods, cron jobs, batches, BFFs, integration partners, regions, DR environments, and login/refresh flows sharing the credential.
- Identify active scopes/audiences, token lifetimes, secret stores, owners, and authorized rotators.
- Verify whether the AS supports overlapping credentials, how updates propagate to replicas, and how to observe which credential version is used.

**Phase B – Generate the new secret/key**

- Generate at the AS or key-management system using supported methods, with adequate entropy/algorithms.
- Register on the exact OAuth client and **exact environment**; isolate dev/staging/prod.
- Never transmit secrets via issue trackers, email, chat, stdout, or CI logs; use Secrets Manager/KMS/HSM and least privilege.
- Use benign version names or IDs for auditing, e.g., `cred-v2`; this ID is not the secret value.

**Phase C – Ensure the AS accepts the new credential**

- Verify `S2` works at the token endpoint with a test request matching the **permitted client, grant, and scope/resource**.
- For `private_key_jwt`, confirm the AS fetched/loaded the new public key and matches `kid`/`alg`; for mTLS, confirm the handshake and registered identity.
- Do not distribute `S2` to all nodes before the AS can accept it, or the system will suffer an `invalid_client` storm.

**Phase D – Canary, rollout, and verification**

- Switch one small instance/region to `S2`, monitoring token issuance and RS calls.
- Roll out simultaneously or via controlled rolling deployment; load the new secret via a mechanism ensuring **the running process actually uses the new version**.
- Track `client_id + credential_version` on the AS side (internal metadata), **never logging raw secrets**.
- Keep the old credential active only for a **time-bounded overlap** when risk permits.

**Phase E – Revoke the old credential**

- Confirm every consumer has migrated, including infrequent jobs, DR nodes, standby regions, and older app versions.
- Mark `S1 revoked/disabled` on the AS and confirm propagation to all token endpoint replicas/caches.
- Test a request with `S1`: it **must be rejected**, while `S2` keeps working.
- Delete/disable the old secret in Secret Manager/client configs while retaining audit metadata per retention policy.

**Phase F – Post-cutover monitoring**

- Alert if requests still authenticate with `S1` or `invalid_client` spikes.
- Verify the token endpoint does not hit retry storms or rate limits.
- Verify downstream RSs continue accepting valid tokens per `aud`/`scope`/`exp`.
- Update playbooks, ownership, and the next scheduled check.

### 5.2. Example overlap timeline

```text
09:00  AS accepts S1; clients use S1
09:05  AS registers S2 and verifies test request with S2
09:10  Canary 5% instances switch to S2
09:20  100% main pods migrated; infrequent jobs still on S1
10:00  Jobs and DR region migrated to S2; zero S1 usage remains
10:15  AS revokes S1; requests with S1 -> invalid_client
10:20  Audit: all valid requests use S2
```

This is an **illustrative** schedule, not a standard duration. A monthly job might send zero token requests during a 60-minute observation window, so **inventory and verify configurations**, rather than glancing at a dashboard showing "no S1 traffic for 15 minutes" and prematurely declaring completion.

### 5.3. Rollback does not mean keeping old secrets forever

During a **normal** rotation, if `S2` fails to work, you can temporarily roll clients back to `S1` **only when `S1` remains safe and unrevoked**, then fix the issue. However, when `S1` **is compromised**, never re-enable it just to avoid downtime. You must **contain/fail closed**, roll out a usable new credential, or pause operations that cannot authenticate securely.

## 6. Emergency rotation after credential exposure is detected

When a secret is committed to a public repository or a private key shows evidence of exfiltration, the **threat model has changed**:

1. **Assess and contain:** identify affected credential ID/client, client permissions, where it leaked, and the potential exploitation window.
2. **Block the leaked credential:** revoke the old credential as quickly as response capabilities allow; if no new secret is ready, temporarily disabling the client may be required.
3. **Create a new credential from a clean trust boundary:** check admin access, CI/CD, secret managers, and build artifacts; never reuse the same secret string.
4. **Investigate issued tokens:** rotating the secret **does not automatically invalidate** already-issued access/refresh tokens; assess revoking grants/refresh tokens, token denylists/introspection, and access token TTLs.
5. **Review permissions and activity:** inspect anomalous `client_credentials` issuances, audiences/scopes, IPs/networks, token usage, API calls, and redacted logs.
6. **Recover & report:** deploy the new credential, verify operation per policy, determine root cause, and put recurrence controls in place.

**Do not wait for the normal rotation schedule** once a credential is compromised. In an incident, cutting off an attacker's ability to mint new tokens usually outweighs preserving a long overlap for a "smooth" deployment.

### 6.1. Does rotation revoke old access tokens?

**Not by default.** Example:

```text
08:00  Attacker uses S1 to obtain JWT A, aud=payments-api, exp=08:15
08:05  AS revokes S1, registers S2
08:06  Attacker tries S1 to get a new token -> rejected
08:07  Attacker presents JWT A to payments-api
```

If `payments-api` verifies JWTs **offline** without revocation/denylists or other stateful policies, JWT A **may still be accepted until `exp`** even after `S1` is revoked. With opaque tokens/introspection, the AS can mark the token/grant inactive and the RS rejects it per freshness/cache policy. Incident response must therefore address **two separate layers**: stopping new token issuance and blocking use of already-issued tokens.

### 6.2. Does `client_id` need to change?

Usually **no**: `client_id` is an identifier, not a secret. Creating a new client registration may be necessary if registration/bindings were tampered with or policy demands it, but that is a **larger migration** affecting redirect URIs, grants, consents, refresh tokens, scope/audience policies, and integrations tied to `client_id`.

Do not randomly rename `client_id` hoping it "hides" a leaked credential. Check AS policies and token/grant states on the old registration.

## 7. Designing secure credential storage and versioning

### 7.1. AS-side metadata

A reference credential governance model:

```text
OAuthClient {
  client_id,
  enabled,
  allowed_grant_types,
  token_endpoint_auth_method,
  allowed_scopes,
  allowed_resources,
  policy_version
}

ClientCredential {
  credential_id,
  client_id,
  method,
  public_key_or_secret_verifier,
  not_before,
  expires_at,
  revoked_at,
  lifecycle_state,
  created_by,
  created_at
}
```

**Not a mandatory OAuth standard schema.** For high-entropy random client secrets, the AS can store a one-way verifier/digest by design; avoid storing plaintext secrets when unnecessary for comparison. For `private_key_jwt`, the AS stores **trusted public key/JWK metadata**; for mTLS, certificate/key/CA/identity rules per profile. Never store a client's private key on the AS absent a special architectural requirement.

### 7.2. Client side: use Secret Manager instead of hardcoding

Use:

- A secret manager/KMS/HSM with **service-identity IAM**, auditing, and version lifecycles.
- Workload identity/managed identity to bootstrap access to the secret store; never embed vault credentials in the app.
- Secrets separated by **client_id, environment, region/tenant, and authentication method**.
- **Read** permission for consumers, **rotate/revoke** permissions restricted to admin roles; avoid letting business services self-generate high-privilege secrets.
- Encryption at rest/in transit, governed backups/restores, and telemetry redaction.

A hypothetical versioned path:

```text
secret://prod/oauth-clients/billing-worker/client-secret
  version=17   # S1
  version=18   # S2
```

This is a **logical diagram**, not a URI supported by any specific Secret Manager. Real values must never appear in source config files or documentation.

### 7.3. Do environment variables always "hot reload"?

**No.** On many deployment platforms, environment variables are loaded at process startup; updating a value in Secret Manager **does not cause running processes to automatically pick up the new secret**. If the app caches credentials in an OAuth client object initialized at startup, a restart/rollout or tested reload mechanism is required.

Similarly, a pod may mount a secret as a file yet the library reads that file **only once**, so updating the file does not guarantee subsequent OAuth requests use the new credential.

During cutover verification, confirm **which credential version is actually authenticating to the AS**, rather than merely confirming Secret Manager holds the new version.

## 8. Java pseudocode: client fetching active secret and requesting token

This is **Java-like pseudocode** illustrating a confidential client's responsibilities. `SecretManager`, `OAuthTokenClient`, and `CredentialVersion` are abstractions, not standard Java/Spring Security APIs. In production, prefer vetted OAuth client libraries and platform-native secrets manager integrations.

```java
final class MachineTokenProvider {
    private final SecretManager secrets;
    private final OAuthTokenClient tokenClient;
    private final Clock clock;

    AccessToken issueForInvoices() {
        CredentialVersion current = secrets.resolveActive(
            "prod/oauth-clients/billing-worker/client-secret"
        );

        // current.secret() must never be logged, serialized to traces,
        // placed in URLs, or included in error messages.
        TokenResponse response = tokenClient.clientCredentials(
            "https://auth.example.test/oauth2/token",
            "billing-worker",
            current.secret(),
            "invoices:write",
            "invoices-api"
        );

        if (!response.tokenType().equalsIgnoreCase("Bearer")) {
            throw new SecurityException("Unexpected token type");
        }
        if (!response.expiresAt().isAfter(clock.instant())) {
            throw new SecurityException("Token already expired");
        }
        return response.accessToken();
    }
}
```

Here `tokenClient.clientCredentials` must:

1. Send requests **over HTTPS** to a **trusted configured** AS endpoint, never accepting URLs from user requests.
2. Encode client authentication matching the registration's `token_endpoint_auth_method`.
3. Send policy-compliant scope/resource without adding extra permissions.
4. Never log bodies/`Authorization` headers, credentials, or response tokens.
5. Handle `invalid_client`, timeouts, rate limits, and retries at the right layer; never attempt sending the secret to another host.

If the token is JWT, the RS still verifies signature/issuer/audience/expiry independently; if opaque, the RS uses introspection or an equivalent mechanism. The client **cannot infer a token is valid for another API** from a successful `client_credentials` response.

### 8.1. Switching credentials in a running application

A model supporting safe reload:

```java
final class ReloadableClientCredential {
    // Illustrative abstractions, not production-ready code.
    private final AtomicReference<CredentialVersion> active =
        new AtomicReference<>();

    void reloadFromTrustedSecretManager(SecretManager manager) {
        CredentialVersion candidate = manager.resolveActive(
            "prod/oauth-clients/billing-worker/client-secret"
        );
        credentialPolicy.requireKnownVersionAndNotRevoked(candidate);
        active.set(candidate);
    }

    CredentialVersion snapshotForOneTokenRequest() {
        CredentialVersion snapshot = active.get();
        if (snapshot == null) {
            throw new SecurityException("Client credential unavailable");
        }
        return snapshot;
    }
}
```

**Important:** use **one consistent snapshot** per request. Never take `client_id` from one config version and secret from another. If reload fails, apply a policy to fail closed or continue using the old version **only while it remains valid and uncompromised**; never prolong use of a revoked credential.

### 8.2. Retrying after `invalid_client`

Logical handling example:

```text
Token endpoint returns invalid_client
    |
    v
Check cause: credential expired/revoked/wrong method? AS replication?
    |
    +-- If a trusted new secret version exists:
    |      reload once, retry bounded per policy
    |
    +-- If still failing or version unclear:
           stop, alert; DO NOT fail-open; DO NOT sweep all old secrets
```

Do not write a loop trying a list of old secrets when the AS returns `invalid_client`: that prolongs exposure of leaked secrets, overloads the AS, and can look like brute-forcing. Distinguish **401/`invalid_client`**, **400/`invalid_scope`**, **5xx**, timeouts, and TLS connection errors; each requires different handling.

## 9. AS pseudocode: verifying multiple versions during overlap

An AS-side verifier might enforce this policy:

```java
VerifiedClient verifyClientSecret(
    String clientId,
    SecretPresented presented,
    Instant now
) {
    RegisteredClient client = clients.requireEnabled(clientId);
    if (!client.authMethod().equals("client_secret_basic")) {
        throw invalidClient();
    }

    List<CredentialVerifier> candidates =
        credentialStore.findEligibleVerifiers(clientId, now);

    // Verifier must be designed not to leak secrets via timing,
    // cache keys, audits, or error messages.
    CredentialVerifier matched = secureVerifier.match(
        presented, candidates
    );
    if (matched == null) {
        audit.invalidClientAttempt(clientId);
        throw invalidClient();
    }

    if (matched.revokedAt() != null
            || now.isBefore(matched.notBefore())
            || !now.isBefore(matched.expiresAt())) {
        throw invalidClient();
    }

    audit.clientAuthenticated(clientId, matched.credentialId());
    return new VerifiedClient(client, matched.credentialId());
}
```

Do not treat this example as a complete hashing or constant-time comparison algorithm: the AS must bound the number of eligible versions, normalize encoding per method, manage secret verifiers securely, resist DoS, and implement proper matching. For high-entropy client secrets, use appropriate verifier/hashing or HMAC solutions; never store raw secrets in logs or analytics.

### 9.1. Only one new credential should be "primary"

On the client side, there should be **one selected version** for initiating new token requests, even when the AS accepts two versions during overlap. Randomly alternating between `S1` and `S2` obscures cutover progress and prolongs keeping the old credential alive.

On the AS side, distinguish:

- `not_before`: not accepted prior to this timestamp if policy uses it.
- `expires_at`: not accepted after this timestamp.
- `revoked_at`: stopped prematurely due to an event.
- `credential_id`: used for version auditing, **not a secret**.
- `client_id`: client identity, which may have multiple valid credentials during rotation.

Never allow `revoked_at` to be "reset" by unapproved rollback automation, especially when a credential has been compromised.

## 10. Private-key JWT: easy-to-miss details during rotation

### 10.1. Header and assertion must match registration

Example JOSE header:

```json
{
  "alg": "PS256",
  "typ": "JWT",
  "kid": "billing-worker-2026-k2"
}
```

Examples are illustrative; the actual algorithm must conform to the **AS-supported allowlist and registration**. When rotating from `K1` to `K2`:

- `kid` must select **`billing-worker`'s public key K2**, not an arbitrary key of another client.
- The AS must prevent using a just-revoked key even if JWK caches still hold the stale copy.
- `aud` in the assertion must target the AS/token endpoint per profile; if AS configuration supports a different issuer identifier, follow the registered contract.
- `iss`/`sub` must match the client per the authentication method.
- `exp`/`iat`/`nbf` when applicable must align with clocks and assertion age limits.
- `jti` prevents replay per policy; never reuse a signed assertion JWT across multiple token requests.

### 10.2. JWKS cache and overlap

The AS may cache a client's public JWKS, so registering a new public key does not mean every AS node sees it immediately. Publish K2 before cutover, actively refresh caches if supported, or wait for propagation per committed TTL. For unknown `kid` values, the AS needs throttling so attackers cannot trigger a **JWKS refresh flood**.

**Do not remove K1 too early while clients still sign with K1**, nor keep K1 after evidence of compromise. Crucially, the AS must genuinely **stop accepting K1** across all nodes, not merely display "revoked" in an admin table.

### 10.3. Avoid "key confusion"

A key in a JWKS may be meant for **client assertions**; it is not the **AS's access-token signing key**. Never mistakenly use the AS's issuer/JWKS to verify client signatures or let a client sign self-issued access tokens. Token types/profiles must have separate validators, trust anchors, and audiences.

## 11. mTLS rotation: pay attention to certificate-bound access tokens

Systems may use mTLS for two purposes:

1. **Client authentication at the AS/token endpoint**.
2. **Sender-constrained access tokens**: the RS requires the connection to prove possession of the cert matching the token's `cnf`.

Example during cutover:

```text
08:00  AS accepts Cert C1; issues Access Token A1 bound to C1
08:10  AS permits Cert C2; client starts using C2
08:11  AS issues Access Token A2 bound to C2
08:12  Client calls RS with A1 + Cert C2 -> sender mismatch; rejected
08:12  Client calls RS with A2 + Cert C2 -> valid if policies pass
```

Never "fix" this by disabling certificate thumbprint checks at the RS. Coordinate the **token cache with certificate versions**: do not reuse A1 over a C2 connection, or retain C1 connections/credentials in a controlled way during the permitted window, or fetch a new token bound to C2 and replace the cache. On C1 theft, prioritize revoking/replacing over keeping A1 alive.

If TLS terminates at an ingress gateway, clearly design where client key possession is proven and how the RS trusts that result. A header containing a PEM certificate string is not TLS proof.

## 12. How does secret rotation affect the token lifecycle?

### 12.1. Already-issued access tokens

- **JWT access tokens** may remain valid until `exp` on offline RSs even after the client secret used to obtain them has been rotated/revoked.
- **Opaque access tokens** can be marked inactive by the AS; the RS only learns via introspection/cache according to freshness.
- **Scope and audience do not change** when a client rotates secrets. New tokens must still stay within allowed grants/scopes/resources.
- An AS may have a policy revoking tokens when a client is disabled; read the **AS contract**, rather than assuming secret rotation revokes all tokens.

### 12.2. Refresh tokens of a confidential client

When a confidential client uses a refresh token, the AS may require client credential authentication. After `S1` is revoked, the client can continue refreshing using `S2` if the **registration/grant and refresh token remain valid**, depending on AS policy. Revoking `S1` **does not by default** eliminate active refresh tokens.

Conversely, if there is evidence an attacker used `S1` to obtain access/refresh tokens, assess **revoking the affected grants/token families**, not just rotating the secret. Refresh token rotation/reuse detection and absolute/idle expiry are still managed independently at the AS.

### 12.3. OIDC ID tokens and API access tokens

A confidential OIDC client can use `S2` to exchange a code at the token endpoint and receive an ID token. An **ID token** has the client/RP as its audience per OIDC, not an arbitrary API. **Access tokens** used at an RS must have the appropriate issuer/audience/scope/type. Successful client auth does not turn `client_id` into an API's `aud`, and a new secret does not grant user/admin roles to the client.

### 12.4. DPoP and anti-replay mechanisms

DPoP (RFC 9449) can bind an access token to a sender key and per-request proofs. A **DPoP key** is not identical to a `private_key_jwt` private key used for OAuth client authentication, even though a system might share key management infrastructure per policy. Rotating one key **does not automatically alter the key binding of another token**.

With `client_credentials` bearer tokens, an attacker who steals a token can replay it at the valid audience until expiration/revocation. Client credential rotation limits **minting additional tokens with a leaked credential**, without immediately erasing the risk of **already-stolen tokens**. Short TTLs, narrow audiences, sender constraints, replay defenses, and resource authorization remain necessary.

## 13. Multi-instance, multi-region, and partner integrations

### 13.1. "All pods deployed" is not enough

An organization typically has:

- Pods in region A running daily.
- Batch jobs in region B running only at month-end.
- A DR cluster powered off yet holding secrets in snapshots.
- A partner integration client with its own deployment and release schedule.
- An older backend version handling refresh tokens or OIDC callbacks.

All of these might share the **same client registration**. If the AS revokes `S1` after region A pods finish migrating while batch B has not updated, the batch fails at the token endpoint even though region A dashboards are green.

Solution: **accurate inventory**, separate client registrations per application/partner/permission boundary where sensible, inspect secret stores, and test **each consumer** prior to retirement.

### 13.2. Least privilege for third parties

If a third-party backend holds a client secret, the API owner does not fully control how the partner stores it. Require:

- Separate registrations for partners; never share first-party service secrets.
- Narrow scopes, audiences, grants, and token lifetimes.
- Strong client authentication (e.g., mTLS/`private_key_jwt` where feasible), key rotation plans, and incident contacts.
- Coordinated timeline: AS registers new credential → partner canary → verification → retire old credential.
- Ability to **individually disable a client or credential** if a partner is compromised.

A "trusted partner" badge/label does not replace cryptographic validation or authorization at the RS.

### 13.3. Distributed rotation: atomicity and propagation

Multi-node AS deployments can have replication lag. A request with `S2` may succeed on node 1 yet fail with `invalid_client` on node 2 if it has not received the new registration. Ensure:

1. Measured propagation/consistency mechanisms or regional readiness checks.
2. Do not switch clients to `S2` until routed AS endpoints can authenticate it.
3. Do not retire `S1` until actual token issuers and consumers are confirmed migrated.
4. Rate limiting/backoff to prevent retry storms on failed rollouts.
5. For incidents, prioritize urgent revocation and fail-closed policies; propagation lag must stay within stated risk bounds.

## 14. Observability: measure versions instead of logging secrets

Record safely:

| Safe metric/log | Goal |
| --- | --- |
| `oauth_client_auth_success{client_id,credential_version}` | Confirm S2/K2/C2 adoption |
| `oauth_client_auth_failure{client_id,error_class}` | Detect `invalid_client` and method errors |
| `credential_last_used_at` by version | Find unmigrated consumers |
| `credential_expires_in_days` | Alert on expiring certs/keys/secrets |
| `jwks_key_refresh_age` / `unknown_kid_rate` | Detect public key propagation failures |
| `tls_handshake_failure` by client/service | Detect mTLS cert/PKI issues |
| `token_endpoint_latency` / `5xx_rate` | Distinguish AS outages from bad secrets |
| `access_token_issued_by_client` and aggregated audience/scope | Detect client compromise, abnormal grants |
| `retired_credential_use_attempt` | Alert on stale configs or reuse attempts of leaked secrets |

Never log:

- Raw `client_secret`, HTTP Basic `Authorization`, raw `client_assertion`.
- Private keys, client TLS keys, access tokens, refresh tokens, or ID tokens.
- Full token endpoint POST bodies, queries containing credentials, or unredacted crash dumps.

Metrics can use **non-secret** `credential_id` or version IDs. Limit high-cardinality labels; audits need access controls, retention, and tamper resistance. On auth failures, **never disclose publicly** whether a credential ID partially matched, expired, or is active; avoid helping attackers enumerate secrets.

## 15. Classifying rotation errors

| Symptom | Possible cause | Investigation |
| --- | --- | --- |
| Token endpoint returns `invalid_client` | Wrong/revoked secret, disabled client, wrong auth method, bad JWT assertion, wrong cert | Check registration, version, time, client auth method; never print credentials |
| `invalid_scope` | Valid client requesting out-of-policy scope | Check scope/consent/resource config; never rotate secret to "fix" it |
| `unauthorized_client` | Client disallowed from requested grant | Check allowed grant types; rotation does not grant new grant types |
| `invalid_grant` in refresh/code flow | Invalid/consumed/expired code/refresh token or binding mismatch | Check token grant/PKCE/redirect/refresh rotation; do not assume wrong secret |
| TLS handshake error | Wrong/expired mTLS certificate/key/chain/trust | Check cert metadata, paths, SAN/CA, and right TLS endpoint |
| JWT client assertion rejected | Missing `kid`, wrong signature/`alg`/`aud`/`exp`/`jti` | Check JWKS registration, clocks, replay policy, and JOSE allowlist |
| AS returns `5xx`/timeout | AS/mesh/network infrastructure failure | Bounded retries; never send credentials to another host |
| Token issued yet RS returns 401 | Wrong access token issuer/aud/type/exp or sender binding | Check RS validation; client auth success does not guarantee API authorization |
| RS returns 403 | Token valid yet missing scope/role/object permission | Check least privilege and resource policy; never escalate by default |
| Old secret traffic persists after rotation | Stale job/pod/config or attacker | Identify consumer, check compromise, revoke per deadline |

### 15.1. Why not retry infinitely?

If the token endpoint returns `invalid_client` right after cutover, hundreds of instances retrying every second can overload the AS. Safe designs need:

- Bounded retries and jitter/backoff for transient infrastructure errors.
- On `invalid_client`, controlled version/reload checks without spamming old secrets.
- Circuit breakers or client rate limits when unable to authenticate, **never fail-open**.
- If jobs must pause, preserve queue/transaction integrity and avoid duplicate invoicing/payments upon recovery.

Token issuance errors must be separated from still-valid access token caches: an API call holding a valid access token may continue per policy, yet must never continue **indefinitely past `exp`** simply because the client cannot obtain a new token.

## 16. Case study: rotating client secrets for an invoicing system

### 16.1. Context

System components:

```text
AS: auth.example.test
Client: billing-worker (confidential)
Grant: client_credentials
Allowed resource: invoices-api
Allowed scope: invoices:write
Existing secret: S1
New secret: S2

Instances:
  billing-worker-prod-a (5 pods)
  billing-worker-prod-b (3 pods)
  billing-worker-dr     (standby)
  billing-monthly-job   (scheduled)
```

New tokens have `aud=invoices-api`, 10-minute lifetime; RS uses JWT validation. The AS supports **two parallel secrets** with a deadline. Ops wants to rotate S1 without interrupting service.

### 16.2. Proper procedure

1. Verify registration, scope, and inventory of all consumers of the secret, including monthly jobs and DR.
2. AS generates S2, secret manager stores S2; configure an S1/S2 overlap policy with a hard deadline.
3. Canary one pod using S2, calling the token endpoint and API with a valid `aud`/`scope` token; measure successes and errors.
4. Roll out across all pods, update jobs/DR, and verify versions in AS audit logs; do not rely solely on deployment status.
5. Once confirmed, revoke S1 at the AS and run one positive test with S2 + one negative test with S1.
6. Monitor `invalid_client` after revocation. If the monthly job still uses S1, it must be rejected; fix the job's config, **never re-enable S1** if leakage is suspected.
7. Recognize JWTs issued prior to rotation continue until `exp` as designed; if S1 leaked, execute a separate revocation/denylist plan.

### 16.3. Difficult decisions

**If no overlap is supported:** the AS allows only one active secret. Coordinate a switchover that may incur brief disruption, or create a new client registration and migrate gradually with equivalent scopes/audiences/grants per policy; changing registrations can impact grants/consents and is not a trivial rotation.

**If S1 leaked:** do not keep S1 alive for two more days waiting for a monthly job. Revoke the exposed credential quickly, pause un-updated jobs, and handle issued tokens per incident response.

**If token A is cached on workers:** rotating the secret does not force access token A to expire immediately; workers may only use A as accepted by the RS per `exp`/revocation. Once cached A expires, the new token request must use S2. With mTLS-bound tokens, verify certificate binding as well.

## 17. Client credential rotation test matrix

| Test case | Condition/input | Expected result |
| --- | --- | --- |
| Client auth with S1 pre-rotation | S1 active | AS accepts per policy |
| S2 created but unregistered at AS | Client tries S2 | AS rejects; never silently treat S2 as valid |
| S1 and S2 both active during overlap | Valid request per version | AS accepts both within configured window |
| Canary with S2 | One pod uses S2 | Issues token and calls RS with valid `aud`/`scope` |
| Credential with future `not_before` | S2 used early | Rejected until valid timestamp |
| Revoke S1 | S1 revoked, S2 active | S1 rejected, S2 keeps working |
| Exact expiration timestamp | `now >= S1.expires_at` | Reject S1 |
| Request with S1 post-revoke on another AS node | Multi-region replication | All AS nodes reject within revocation SLA |
| Different Client ID uses S2 | Secret S2 belongs to billing-worker, different client requests | Rejected |
| Secret with wrong auth method | Registration is `private_key_jwt` yet sends Basic | Rejected |
| Disabled client | Valid new credential but client locked | Rejected |
| Disallowed grant | Requests authorization code/client_credentials against policy | `unauthorized_client` or matching error |
| Out-of-bounds scope | `billing-worker` requests `payments:refund` | `invalid_scope`/rejected, no privilege escalation |
| Valid issuer but wrong audience | Access token `aud=invoices-api` sent to `payments-api` | RS rejects |
| JWT issued before secret revoke | A still within `exp`, offline RS | Check behavior per policy; not revoked automatically |
| Expired JWT | `now >= exp(A)` | RS rejects even if client rotation succeeded |
| Opaque access token revoked by AS | Introspection returns `active=false` | RS rejects per freshness policy |
| Valid refresh token while client uses S2 | Registration/grant still valid | AS handles per client binding/refresh policy |
| Consumed/replayed refresh token | Old token post-rotation | AS rejects per refresh token lifecycle |
| `private_key_jwt` key K2 not yet propagated | AS cache misses K2 | Canary detects and halts full client cutover |
| JWT assertion with unregistered `kid` | Attacker's fake key only | AS rejects, does not fetch untrusted JWK URLs |
| JWT assertion wrong `aud` | Target is not accepted AS/token endpoint | AS rejects |
| Expired JWT assertion | `now >= exp(assertion)` | AS rejects |
| Replayed JWT assertion | Reused `jti`/assertion per anti-replay policy | AS rejects replay per contract |
| Weak/unsupported algorithm in JWT assertion | `alg=none` or outside allowlist | AS rejects |
| Revoked K1 lingering in JWKS cache | AS still sees old key | Does not bypass revocation policy |
| mTLS cert C2 lacks trusted chain | TLS client authentication | AS rejects |
| Expired mTLS cert | `now >= NotAfter` | Cannot continue authenticating per PKI policy |
| mTLS-bound token A1 used with Cert C2 | `cnf` mismatches cert | RS rejects sender mismatch |
| Pod fails to reload secret | Secret Manager at S2, pod still uses S1 | Metrics identify it; migration not marked complete |
| DR/batch job un-updated | Main pods S2, DR job S1 | Inventory/tests catch prior to revoke or job fails closed |
| Rotation fails mid-rollout | Partial pods S1, partial S2 | Works during overlap; roll back only if S1 remains safe |
| S1 compromised | Runbook considers long overlap | Never re-enable/keep S1 against incident policy |
| Token endpoint 5xx | AS infrastructure failure | Backoff, never fail-open or send secret to unknown host |
| Token endpoint `invalid_client` | S1 revoked, stale requests persist | No infinite retries; alert owner |
| Gateway forwards client secret to RS | Authorization Basic copied to wrong route | Blocked; secret never leaked downstream |
| Logs/traces contain secret or `client_assertion` | Debug telemetry enabled | Secret/token redaction, test fails |
| Public mobile app has embedded secret | Secret copied from binary | App not treated as confidential; change architecture |
| Third-party partner rotates out of sync | Partner uses K2 before AS trusts key | Coordinated plan and pre-cutover verification |

**Do not test only that "S2 works."** A complete rotation must prove **S1 no longer works**, scope/audience/client remain accurate, no credentials leak into telemetry, and every required consumer has updated.

## 18. Anti-patterns: mistakes causing downtime or credential leaks

| Anti-pattern | Risk | Right approach |
| --- | --- | --- |
| Overwriting S1 with S2 on clients before AS registration | `invalid_client` across all nodes | Register/verify S2 on AS first |
| Revoking S1 as soon as one pod moves to S2 | Remaining jobs/regions fail to get tokens | Inventory/canary/rollout verification before retiring in normal rotation |
| Keeping S1 forever out of fear of downtime | Old leaked credential stays valid indefinitely | Time-bounded overlap with owner |
| Keeping S1 after compromise | Attacker keeps minting tokens | Emergency revoke, accept fail-closed if necessary |
| Updating only Secrets Manager | Processes keep using env/cached S1 | Verified reload/restart via AS usage |
| Sharing one secret across multiple clients/partners | Broad blast radius, hard to revoke individually | Dedicated credentials and client registrations |
| Embedding secrets in SPA/mobile | Secret gets extracted | Public client + PKCE, backend/BFF when needed |
| Sending client secrets in query strings | Leaks in logs/history/referrers | Proper OAuth client authentication over HTTPS |
| Logging raw HTTP Basic/`client_assertion` | Credential exposure | Redact and restrict diagnostics access |
| Treating `client_id` as a secret | Skips client authentication | Client ID is purely an identifier |
| Thinking secret rotation revokes access tokens | Old JWTs work until `exp` | Handle token/grant revocation separately |
| Issuing tokens to right client without scope/aud checks | Service requests excessive permissions | AS limits grant/scope/resource; RS validates audience |
| Sweeping all old secrets on `invalid_client` | Retry storm and reopening revoked secrets | Controlled reload and fail closed |
| Changing `kid` without changing key material | Private key not actually rotated | Generate new key pair, update trust and signer |
| Removing old public key before AS refreshes caches | Valid assertions fail during rollout | Controlled overlap propagation |
| Disabling DPoP/mTLS binding when rotating certs | Weakens sender assurance, enables replay | Issue new tokens bound to new cert/key |
| Trusting self-asserted `X-Client-Cert` header | Spoofs mTLS client through gateway | Proof at TLS boundary and trusted attestation |
| Same private key for client auth and AS token signing | Key confusion, blast radius | Separate trust domains and key purposes |
| Selecting grant/access policy from secret version | New secret carries unintended permissions | Client registration permissions independent of credential |
| Checking only online pods, ignoring DR/batch | Delayed outage when job runs | Inventory and verify infrequent consumers |

## 19. Pre-production checklist

1. **Proper classification:** Is the app public or confidential? Is the auth method secret, `private_key_jwt`, or mTLS? No hardcoded secrets in SPAs/mobile?
2. **Inventory:** Full list of `client_id`, AS/tenant, region, grant types, consumers, cron jobs/DR, active scopes, and audiences?
3. **Rotation support:** Does the AS support multiple active/overlapping credentials or require controlled cutover? Have replication/JWKS cache delays been measured?
4. **Secure generation:** Does the new credential have proper entropy/algorithms, with private keys generated/stored in protected systems without unsafe copying?
5. **Storage/access:** Secret Manager/KMS/HSM, IAM least privilege, auditing; never logged/copied or baked into container images or source code?
6. **Registration:** Is the new credential linked to the right client/environment/method on the AS, with verifiers/keys/certificates and `kid`/`alg` allowlisted?
7. **Deployment:** Canary shows successful token issuance and API calls, and all pods/jobs/DR run the new version rather than just checking the config store?
8. **Overlap deadline:** Is there an S1 retirement deadline and accountable owner, avoiding infinite old secrets?
9. **Retirement validation:** S1 is rejected by all AS nodes while S2 works; metrics show zero authenticated S1 requests remaining?
10. **Incident handling:** If the old credential leaks, can you emergency revoke/fail closed and investigate issued access/refresh tokens?
11. **Token lifecycle:** Rotation is not mistaken for token revocation; AS/RS handle JWT/opaque expiry, introspection, refresh token families, and scope/audience independently?
12. **mTLS/DPoP:** Are cert/key-bound tokens handled properly on sender changes without disabling proof validation to fix rollout issues?
13. **Error/rollback:** Are `invalid_client`/TLS failures reported properly with bounded retries, never re-enabling compromised secrets?
14. **Third-party:** Do partners have dedicated registrations/keys, coordinated schedules, independent revocation, and credential-protection contracts?
15. **Testing:** Tested multi-region propagation, key rotation, invalid old credentials, wrong clients, wrong audiences, bound token mismatches, log redaction, and post-cutover failures?

## Summary

**Client credential rotation** replaces the credentials an OAuth confidential client uses to prove its identity to the authorization server. With **client secrets**, a two-secret overlap window and phased rollout are typically needed; with **`private_key_jwt`**, new public keys must be registered and JWKS/`kid`/assertion replay managed; with **mTLS**, certificates, TLS handshakes, and certificate-bound access tokens must be coordinated.

A safe workflow follows **inventory → generate/register new credential → test → canary/rollout → verify all consumers → revoke old credential → audit**, with an **emergency rotation** branch on compromise. **`client_id` is not a secret**, rotation does not expand grants/scopes/audiences, does not automatically revoke issued JWT/opaque access tokens, and does not replace refresh-token protection or anti-replay defenses. At every token issuance, the AS still authenticates the client and constrains permissions; at every access token use, the RS must still validate audience, expiration, and resource permissions.

**References:** RFC 6749 (OAuth 2.0 Authorization Framework, client authentication and `client_credentials` grant); RFC 7523 (JWT Profile for OAuth 2.0 Client Authentication and Authorization Grants); RFC 8705 (OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens); RFC 7591 (OAuth 2.0 Dynamic Client Registration); RFC 7592 (OAuth 2.0 Dynamic Client Registration Management); RFC 8414 (OAuth 2.0 Authorization Server Metadata); RFC 9700 (Best Current Practice for OAuth 2.0 Security); RFC 6750 (Bearer Token Usage); RFC 7517 (JSON Web Key); RFC 7519 (JSON Web Token); RFC 7662 (Token Introspection); RFC 7009 (Token Revocation); RFC 9068 (JWT Access Token Profile); RFC 9449 (DPoP); OpenID Connect Core 1.0 (client authentication and ID tokens).
