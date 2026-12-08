# Exposed Credentials, Tokens, API Keys, and Sessions

An API can use HTTPS, require login, and still be hijacked if passwords, access tokens, API keys, or session IDs fall into someone else's hands. These values typically act as a ticket representing a user or application. An attacker only needs to obtain a still-valid value to send requests as the legitimate principal, sometimes without needing to know the password or go through the login step.

Therefore, API protection must cover the entire lifecycle of secrets: generation, issuance, storage, transmission, usage, logging, renewal, revocation, and incident response when exposed. After authenticating identity, every endpoint must still check function permissions and access permissions on the exact data object. A valid token does not grant access to every account, order, or tenant.

## 1. Protection Goals and Scope

When assessing credential exposure risk, clearly identify which assets could be affected:

- **Identity:** user accounts, administrators, services, or integrated applications.
- **Access privileges:** roles, scopes, tenants, read/write/delete permissions, and permissions to perform business operations.
- **Data:** personal profiles, financial data, internal information, customer data, and secrets of other systems.
- **Business integrity:** creating transactions, changing payout details, issuing refunds, generating access codes, or changing configurations.
- **Infrastructure:** databases, message brokers, storage repositories, cloud services, and deployment pipelines.

The goal of protective measures is to reduce the probability of secret theft, limit permissions and lifetime if a secret is exposed, detect anomalous usage, and revoke and recover safely.

## 2. Distinguishing Credentials, Tokens, API Keys, and Sessions

These concepts are related but cannot be used interchangeably. You need to know which value verifies identity, which represents a session, and which grants permission to call an API.

| Type | Common Role | Risk When Exposed |
|---|---|---|
| Password | Verifies a user during login | Attacker can log in, try credential stuffing on other services, or change recovery details |
| Client secret / private key | Authenticates an application or workload to another system | Attacker can impersonate the application, obtain tokens, or sign data if authorized |
| Access token | Carries API access permissions for a period of time | Can be replayed to call endpoints within the token's scope |
| Refresh token | Issues new access tokens without requiring re-login | Can maintain long-term access; high risk without rotation and reuse detection |
| ID token | Proves authentication outcome to the client in OpenID Connect | Can expose identity info or be misused if the API accepts ID tokens as access tokens |
| API key | Identifies or authenticates an application/integration to an API | Can be used to call the API under the key's quota and permissions |
| Session ID | References an active login session | Attacker can hijack the session and act with the user's privileges |
| Signing key | Signs tokens or messages | Can allow widespread token/message forgery depending on the key's scope |

**Credential** is a broad term encompassing passwords, keys, secrets, and other authentication proofs. A **token** is an authentication or authorization artifact issued for a specific purpose and lifetime. An **API key** is typically tied to an application or integration. A **session ID** is a reference identifier to server-managed session state.

Some tokens can be used as *bearer tokens*: anyone possessing the token can present it to use its permissions. In this case, protecting the token is similar to protecting cash or a physical key. Never assume the request sender is the legitimate owner merely because the request contains a valid token.

### Access Tokens, Refresh Tokens, and ID Tokens

- **Access tokens** are meant for the resource server/API. The API must verify that the token was issued for that exact API and grant only permissions within its corresponding scope or policy.
- **Refresh tokens** are meant for the authorization server to request new access tokens. Do not send refresh tokens to business APIs and do not place them in JavaScript, URLs, or logs.
- **ID tokens** are meant for the client to understand that the user has authenticated. APIs should not accept ID tokens in place of access tokens; the two token types have different audiences and purposes.

Tokens can be opaque strings looked up/introspected on the server, or JWTs carrying claims. JWTs are typically signed to verify integrity; **signing does not encrypt the contents**. Anyone holding a JWT can read unencrypted claims, so do not put passwords, API keys, or secret data into the payload.

## 3. Threat Model for Secret Exposure

A simple model helps development teams analyze incidents along the following chain:

```mermaid
flowchart TD
    A[Credential generated and issued] --> B[Secret stored or transmitted]
    B --> C{Any leak points?}
    C -->|No| D[Used according to policy]
    C -->|Yes| E[Attacker collects secret]
    E --> F[Replay request or impersonate client]
    F --> G{Token valid and accepted?}
    G -->|No| H[Request denied]
    G -->|Yes| I[Authentication succeeds]
    I --> J[Check endpoint and object permissions]
    J --> K{Authorization correct?}
    K -->|No| L[Deny and log event]
    K -->|Yes| M[Operate on data or business logic]
    M --> N[Monitoring detects anomalous behavior]
    N --> O[Revoke, rotate, and investigate]
```

### Assets, Actors, and Trust Boundaries

When threat modeling, document:

1. **Assets:** secret type, the identity it represents, and the data and operations that identity can access.
2. **Actors:** outsiders, overly privileged employees, malware on devices, compromised vendors, or misconfigured integrated systems.
3. **Traversal points:** browsers, mobile apps, reverse proxies, API gateways, centralized logs, CI/CD, source repositories, support tools, and analytics systems.
4. **Trust boundaries:** client to API, API gateway to service, service to database, workload to cloud control plane, and organization to vendor.
5. **Consequences:** reading data, modifying/deleting data, forging transactions, account takeover, privilege escalation, exhausting quotas, or pivoting to attack other systems.

### Common Attack Scenarios

| Scenario | Attack Path | Potential Consequences |
|---|---|---|
| Secret committed to Git | Attacker scans repositories, forks, clones, or commit history | System access using the secret even after the file is removed from the current branch |
| Token appears in logs | Logs, traces, or support systems store full headers/bodies | People with log access can replay the token |
| API key in frontend | Key packaged into JavaScript, mobile apps, or source maps | Users can extract the key and use it outside the application |
| Token in URL | Query string saved in browser history, proxy logs, or `Referer` | Token spreads across unexpected systems |
| Session hijacked | XSS, malware, shared devices, or poorly protected cookies | Attacker takes over the active logged-in session |
| Refresh token stolen | Long-lived token stored in browser storage, backups, or logs | Attacker repeatedly requests new access tokens |
| Signing key exposed | Private key left in images, build machines, or config files | Attacker can forge tokens if verifiers trust that key |
| Shared credentials | Multiple users/services share one key without individual identity | Hard to trace, revocation causes disruption, and hard to limit blast radius |

What needs checking is not just "are there secrets in source code?". You must trace secrets across the entire flow: where they are created, issued, stored, read, logged, backed up, and received by downstream systems.

## 4. Causes of Credential Exposure

### 4.1. Storing Secrets in Source Code or Artifacts

Common examples include database passwords in `application.yml`, API keys in committed `.env` files, private keys in Docker images, secrets in deployment scripts, or real credentials used in tests. Removing the line containing a secret from a newer version does not remove it from Git history, forks, caches, artifacts, or someone else's copies.

Appropriate measures:

- Store secrets in a secret manager or access-controlled configuration system; inject secrets at runtime rather than packaging them into source code or images.
- Separate secrets by environment, application, and workload. Do not reuse the same key across development, staging, and production.
- Enable secret scanning for pull requests, repositories, and commit history where possible. Pre-commit hooks help catch leaks early but do not replace CI or repository-platform checks.
- Use dummy secrets in tests and documentation. If a real secret is committed, treat it as compromised and rotate it; rewriting Git history alone is not enough.

### 4.2. Writing Secrets to Logs, Traces, and Observability Systems

`Authorization` headers, cookies, API keys, refresh tokens, client secrets, and login payloads must never be logged verbatim. APM systems, reverse proxies, API gateways, crash reporters, and analytics tools can capture requests without developers noticing.

Configure redaction across multiple layers, checking both error logs and traces. When correlating events, log `client_id`, key ID, a controlled subject ID, request ID, or a suitable one-way fingerprint; do not log the secret value. Avoid logging entire request bodies by default, as bodies may contain passwords, recovery codes, or personal data.

### 4.3. Putting Tokens in URLs or Sending via Inappropriate Channels

Never place access tokens, refresh tokens, session IDs, or API keys in URL query strings or fragments. URLs can appear in browser history, access logs, analytics platforms, screenshots, and `Referer` headers. Prefer authentication headers over HTTPS and configure intermediaries not to log sensitive headers.

Do not send secrets in public chat, unrestricted tickets, broad group emails, or publicly shared files. When sharing is needed, use a secret manager's temporary access grants and restrict recipients.

### 4.4. Insecure Token Storage on the Client

JavaScript running in a browser can be affected by XSS. If an access token or refresh token is stored in `localStorage`, malicious code running in the same origin can read and exfiltrate it. Mobile applications can also expose secrets if static keys are embedded in the binary: users can decompile or inspect the app.

For web apps, consider the Backend for Frontend (BFF) pattern, where the browser holds only a protected session cookie and the server holds the OAuth tokens. If the client must hold tokens, shorten their lifetime, narrow their scope, avoid storing refresh tokens where JavaScript can read them, and apply CSP alongside XSS mitigations. For mobile, use the OS secure storage; still assume the binary can be analyzed and never treat secrets embedded in public apps as confidential.

### 4.5. Weak Session Management or Weak Account Authentication

Predictable session IDs, not rotating after login, no expiration, failing to revoke on logout, or passing IDs via URLs can enable session fixation and session hijacking. Weak passwords, password reuse, lack of MFA on sensitive accounts, and missing login attempt limits increase the likelihood of credential compromise.

## 5. Protective Measures by Secret Type

### 5.1. Passwords and Login Credentials

- Never store passwords in plaintext or reversible encryption for login verification. Use dedicated password hashing algorithms such as Argon2id, scrypt, or bcrypt with an appropriate work factor and a unique salt per password.
- Do not invent custom password hashing algorithms. Plan to upgrade parameters as hardware evolves.
- Enable MFA for administrative accounts and high-impact actions; prefer phishing-resistant methods where possible.
- Rate-limit login and account recovery; detect credential stuffing, bulk password guessing, and anomalous logins.
- Do not reveal via error messages whether a username exists. Recovery flows must use random, short-lived, single-use tokens and never log those tokens.

### 5.2. Access Tokens and Refresh Tokens

**Limit permissions and lifetime.** An access token should have only the scope, audience, subject, and lifetime needed for the task. A token meant for one API must not be accepted by another API by default. The higher the privileges, the tighter the lifetime and scope should be.

**Validate tokens at the resource server.** For JWTs, the API must verify the signature using trusted keys, allow only configured algorithms, check `iss` (issuer), `aud` (audience), `exp` (expiration), `nbf` (not before), and required claims such as `scope`, `roles`, `sub`, or tenant. Do not blindly trust the algorithm specified in the JWT header. Allow only small clock skew and reject tokens missing required claims. For opaque tokens, use introspection or state lookup from the authorization server as designed.

**Rotate refresh tokens.** Upon each successful refresh, issue a new refresh token and invalidate the old one. If an old token is reused, treat it as a signal of potential theft; revoke the token family or related session and require re-authentication per policy. Do not share refresh tokens across multiple clients.

**Have a revocation plan.** Self-contained JWTs generally cannot be revoked immediately simply by deleting a local record on the resource server. Depending on requirements, use short-lived access tokens, opaque tokens with introspection, time-bounded denylists, token/session versions, or a centralized revocation mechanism. Decide in advance the maximum window the system can tolerate for an exposed token.

**Mitigate replay.** For high-risk flows, consider sender-constrained tokens such as mTLS or DPoP if the ecosystem supports them. These mechanisms bind tokens to client keys, making simply copied tokens harder to use; they do not replace authorization checks or device protection.

### 5.3. API Keys and Client Secrets

API keys are typically suited for identifying integrated applications, enforcing quotas, or authenticating simple workloads. One key should not represent multiple end users if the system requires per-user authorization.

- Generate keys with a cryptographic random number generator and sufficient entropy; do not use predictable strings or concatenate app names.
- Issue separate keys per application, environment, and partner; attach metadata such as owner, purpose, creation date, expiration date, and status.
- Grant least privilege, restricting endpoints, quotas, rates, and source networks where appropriate. A read-only key should not work for writes or administration.
- Transmit keys via HTTPS headers, never in URLs. Do not place keys in frontends, public mobile apps, or example documentation.
- If a key has high entropy, you can store only a hash/HMAC of the key for verification; store a non-secret identifier prefix to look up the record. Compare secrets in a way that minimizes timing side channels and never log raw values.
- Support creating a new key, migrating clients to the new key, verifying operation, and then revoking the old key. You can maintain a short overlap period to avoid disruption, but set a clear end deadline.

Some API keys are merely public identifiers, not credentials. If a key is designed to be public, never rely on it alone as authentication proof or to grant sensitive privileges. Rate limits, allowlists, and data permissions must still be enforced on the server.

### 5.4. Sessions and Cookies

- Generate session IDs using a cryptographic random number generator of sufficient length; do not encode user information into the session ID.
- Rotate the session ID after login, password change, privilege elevation, or authentication-level change to mitigate session fixation.
- Use cookies with appropriate `Secure`, `HttpOnly`, and `SameSite` attributes. `Secure` restricts cookies to HTTPS; `HttpOnly` prevents JavaScript from reading cookies; `SameSite` mitigates certain cross-site requests.
- For cookie-based authentication, implement CSRF tokens and/or `Origin`/`Referer` checks appropriate to the application model. `SameSite` is one layer of defense, not a reason to skip CSRF analysis.
- Set `Domain` and `Path` as narrowly as possible; avoid sharing session cookies across unnecessary subdomains.
- Enforce idle timeouts and absolute timeouts. Revoke sessions on the server upon logout, password change, detected account takeover, or administrator request.
- Do not put session IDs in URLs, do not log cookies, and do not accept client-chosen session IDs prior to login.

## 6. Valid Tokens Must Still Pass Endpoint and Object Authorization

Exposed credentials typically allow an attacker to act within the principal's permissions. If an API only checks that the token is valid and then returns data by a client-supplied ID, a Broken Object Level Authorization (BOLA/IDOR) flaw can cause damage far beyond intended privileges.

For example, user A with a valid token calls:

```http
GET /api/accounts/8f.../transactions
Authorization: Bearer <access-token>
```

The API must simultaneously verify:

1. The token is valid, has the right issuer and audience, is unexpired, and is allowed to call the API.
2. The principal has the `transaction:read` scope or function permission.
3. The account belongs to a tenant/scope the principal is authorized to access.
4. Business policy permits reading transactions for that account.

Do not trust `userId`, `tenantId`, role, or owner sent by the client in the request body/query. Obtain identity from the authenticated principal and cross-check permissions against server-side data. Enforce authorization in the service/domain layer so other call paths also comply with policy.

Illustrative Java example showing tenant-scoped querying and object authorization:

```java
public List<TransactionDto> listTransactions(
        UUID accountId,
        AuthenticatedPrincipal principal) {

    Account account = accountRepository
            .findByIdAndTenantId(accountId, principal.tenantId())
            .orElseThrow(NotFoundException::new);

    authorizationService.requirePermission(
            principal, "transaction:read", account);

    return transactionRepository.findByAccountId(account.getId())
            .stream()
            .map(TransactionDto::from)
            .toList();
}
```

This is an example of the check flow, not a complete implementation for every framework. `AuthenticatedPrincipal` must be constructed from a trusted authentication mechanism; `authorizationService` must enforce real policies; queries must guarantee tenant isolation. Returning `404` for out-of-scope resources can help avoid disclosing object existence, but must remain consistent with API design and audit requirements.

For sensitive endpoints, consider re-authentication or step-up authentication, account status checks, transaction value/frequency limits, and additional approvals. Do not let a long-lived token freely perform every operation just because it was issued when the user logged in.

## 7. Protecting the Secret Lifecycle in the System

### Issuance and Storage

Prefer workload identities or short-lived credential issuance over static long-lived secrets. If static secrets must be used, store them in a secret manager, restrict read access, audit which human or workload accesses them, and control exports. Do not share one secret across multiple services; separate signing keys, encryption keys, and authentication keys by purpose.

### Transmission and Usage

Transmit credentials only over protected channels such as properly configured TLS. Avoid passing secrets via command lines, URLs, clipboards, or environment variables that may leak in diagnostic dumps when safer alternatives exist. On the server, accept credentials only from defined locations; do not silently accept tokens from multiple fallback sources.

### Rotation and Revocation

Rotation workflows should support key IDs/versions so the server knows which key is being used. Issue the new key, update consumers, verify traffic has migrated, and then revoke the old key. For JWT signing keys, publish and manage public keys using safe rotation mechanisms so verifiers can validate tokens signed by still-valid keys during the transition period.

### Limiting Blast Radius

- Apply least privilege to users, service accounts, API keys, and workload identities.
- Separate read, write, admin, and sensitive-data access permissions.
- Use rate limits, quotas, request size limits, and timeouts per endpoint; limit by principal/client and by IP where appropriate.
- For expensive endpoints, set concurrency limits, pagination, and resource budgets so a compromised credential cannot easily exhaust the service.
- Validate inputs and control user-supplied URLs/destinations. A valid credential must not allow turning the API into a proxy to access internal networks or metadata services; apply allowlists, block internal address ranges, and check DNS/redirects when SSRF risk exists.

## 8. Detecting and Responding to Credential Exposure

Treat any secret that has appeared where unauthorized parties could read it as compromised, even if no signs of abuse are yet visible. Deleting a file or changing repository permissions does not invalidate copies already taken.

### Response Procedure

1. **Confirm and triage:** identify the secret type, principal, environment, permissions, timestamp, and exposure location. Do not copy the secret into tickets or new investigation channels.
2. **Contain:** identify services, endpoints, tenants, data, and downstream systems the credential can access. Search for copies in Git history, artifacts, logs, backups, and observability platforms.
3. **Block usage:** revoke the API key/client secret; invalidate sessions; revoke refresh tokens or token families; lock the account or workload if needed. If a signing key is suspected compromised, rotate to a new key and evaluate all tokens signed with the old key.
4. **Rotate dependencies:** replace downstream credentials accessible via the exposed secret, such as database passwords, cloud keys, or webhook secrets. Update consumers and verify services run with the new credentials.
5. **Investigate abuse indicators:** look for anomalous requests, new IPs/ASNs, unfamiliar user agents, unusual geolocation, login times, sensitive endpoints, privilege changes, and data operations. Preserve logs and evidence according to organizational policy.
6. **Recover and monitor:** verify permissions, sessions, tokens, webhooks, and integrations after rotation; monitor for attempted use of old secrets and anomalous behavior.
7. **Remediate root cause:** eliminate the leak path, add secret scanning/redaction, adjust permissions, add tests, and record post-incident lessons learned.

Do not simply delete the token from logs and close the incident. Determine who may have read the logs, where logs were replicated, which resources the credential could access, and whether any data was read or altered.

### What to Monitor

- Failed authentication rates, abnormal refreshes, and reuse of old refresh tokens.
- A key/client suddenly calling new endpoints, spiking in traffic, exceeding quotas, or accessing outside normal hours/networks.
- A principal accessing many objects/tenants, probing sequential IDs, or showing unusual `403`/`404` rates.
- Role changes, new credential creation, redirect URI changes, public key additions, or MFA disabling.
- Secret scanning findings in repositories, artifacts, logs, or deployment configurations.

Investigative logs should include timestamps, request IDs, client/key IDs, controlled subject IDs, endpoints, authorization outcomes, and relevant network metadata. Never log raw tokens, cookies, passwords, private keys, or API keys. Restrict who can read logs and set retention limits according to operational/legal requirements.

## 9. Security Testing

Testing must cover both valid credentials and exposed, expired, revoked, or miscontextualized credentials. An API test suite should include at least the following groups:

| Test Group | Cases to Verify | Expected Result |
|---|---|---|
| Missing/invalid credentials | Missing token, bad signature, non-existent API key | Authentication rejected; no sensitive data returned |
| Expired/not-yet-valid tokens | Past `exp` or future `nbf` | Rejected according to time policy |
| Wrong issuer/audience | Token from another system or API sent to endpoint | Token rejected |
| Revoked tokens | Invalidated session, refresh token, or opaque token | Revoked privileges cannot continue to be used within design bounds |
| Wrong scope/role | Valid token lacking function permission | Appropriate authorization error returned |
| Cross-object/tenant access | User changes account, order, or tenant ID in request | Unable to read or modify out-of-scope data |
| Sessions | Pre-login, post-logout, or post-timeout session IDs | Old session can no longer be used |
| Cookies/CSRF | Missing cookie flags or forged cross-site requests | Cookies and actions protected per policy |
| Log leakage | Send request with synthetic token then inspect logs/traces | No raw credential value appears |
| Resource abuse | Burst calls, large requests, or expensive operations with one key | Rate limits/quotas/timeouts enforced |

In CI, use clearly patterned dummy secrets to test redaction and secret scanning. Never put production credentials in automated tests. Check gateway, reverse proxy, and APM configurations as well, since the application may redact properly while an intermediary layer still logs headers.

## 10. Design Checklist for Every Endpoint

Before releasing an endpoint, the development team should be able to answer:

- Which credential types does the endpoint accept, and strictly from which locations?
- Which component verifies the credential? Are signature, issuer, audience, expiration, revocation status, and intended purpose checked?
- Which identity and function permissions are required? Are scopes/roles sufficiently narrow?
- Where is the data object resolved from? Does the server verify owner, tenant, and business relationships?
- If the credential is copied, what can an attacker do, for how long, and under what resource limits?
- Can the secret appear in URLs, logs, traces, error messages, analytics, source maps, images, or artifacts?
- Can the credential be revoked or rotated without prolonged disruption?
- Are there alerts when a key is used anomalously, an old token is replayed, or one principal accesses many objects?
- Are there tests for wrong-context tokens, missing permissions, cross-tenant access, expired sessions, and log redaction?

A secure API requires coordinated control layers: credentials that are hard to steal and have clear lifecycles; tokens verified for their proper purpose; permissions restricted at both the endpoint and object levels; logs that do not leak secrets; traffic limits; and organizational capability to detect, revoke, and rotate when incidents occur. HTTPS and login are necessary foundations, but they cannot replace these protective layers.
