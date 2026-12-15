# Putting Passwords or Secrets into Access Tokens

> **Chapter:** Common Errors  
> **Scope:** Protecting access tokens in OAuth 2.0/OIDC; avoiding putting passwords, client secrets, API keys, private keys, or credentials of other systems into tokens.

## Learning Objectives

After this lesson, you will be able to:

1. Explain why an access token is a credential for accessing an API, not a place to store passwords or secrets.
2. Identify sensitive data embedded in a JWT payload, header, custom claim, or opaque token metadata.
3. Distinguish authorization claims such as scope/role from credentials capable of logging in or signing/authenticating.
4. Replace passing secrets with scopes, audiences, workload identity, a Secret Manager, token exchange, or an appropriate authentication mechanism.
5. Establish remediation steps when a secret has already been issued in a token: revocation, rotation, blast radius containment, log/cache review, and recurrence prevention.

## 1. An Access Token Is a Credential, Not a Credential Container

An access token is authentication/authorization information that a client presents to a resource server to access authorized resources. For a bearer token, whoever possesses the token can typically use it within its granted permissions and lifetime. Therefore, the access token itself is already a sensitive credential.

**Do not put passwords or secrets capable of authenticating/signing into an access token.** A token should only contain the minimum attributes a resource server needs to verify the issuer, determine the audience, check expiration, and enforce granted permissions.

The following values are credentials or secrets that must be protected:

- User passwords, service account passwords, and administrative passwords.
- OAuth client secrets, API keys, and cloud provider access keys/secret keys.
- Private signing keys, private TLS keys, SSH private keys, and seeds used to generate keys.
- Database passwords, message broker credentials, and webhook signing secrets.
- Refresh tokens or long-lived credentials of other systems.
- Session secrets, recovery codes, OTP seeds, and values that can be used for account takeover.

An access token does not become safe just because it is signed. A signature protects integrity and authenticates the issuer under a trusted key; a signature does not hide the contents and does not prevent someone who holds the token from using the bearer credential.

### A Token Can Travel Through Many Places

~~~mermaid
flowchart LR
    A["Authorization Server"] -->|"Access token"| C["Client / Browser"]
    C -->|"Authorization: Bearer"| G["API Gateway"]
    G --> S["Resource Server"]
    S --> L["Logs / Traces / APM"]
    C --> B["Browser storage / crash report"]
    G --> P["Proxy / diagnostic capture"]
    S --> K["Cache / queue / audit"]
~~~

If a token contains a password, every place that can observe or store the token becomes a password leakage point. Even if downstream systems do not intentionally read the claim, the token can appear in debug logs, traces, crash dumps, reverse proxies, support bundles, or analytics tools.

## 2. Why Is Embedding Secrets into a JWT Dangerous?

JWTs are commonly used in JWS form consisting of a header, payload, and signature. The header and payload are Base64URL-encoded; encoding is not encryption. Any party holding the token can decode the payload to read claims without needing the signing key.

Example of a flawed token:

~~~json
{
  "iss": "https://identity.example.com",
  "sub": "user-42",
  "aud": "orders-api",
  "scope": "orders.read",
  "password": "<user-password>",
  "client_secret": "<oauth-client-secret>",
  "database_password": "<database-password>",
  "exp": 1900000900
}
~~~

This is a flawed design even if the token has a valid signature. Clients, browser extensions, proxies, log collectors, or operators can read these claims if they obtain the token. An attacker can extract the secret and use it directly against another service, even after the access token has expired if the underlying secret remains valid.

### Key Risks

1. **Credential exposure outside the intended audience:** an access token intended for the Orders API may pass through a gateway, telemetry, or client; passwords/API keys in the payload are exposed to components that have no need to know them.
2. **Increased blast radius:** a stolen token can grant API access according to its scope while simultaneously exposing credentials for databases, cloud, or other systems.
3. **Mismatched lifecycle:** access tokens are typically short-lived, whereas passwords or API keys may persist much longer. Token expiration does not automatically invalidate a secret that has already been copied.
4. **Difficult complete revocation:** revoking a JWT or session does not delete copies of the password that have already appeared in logs, caches, traces, backups, or support tickets.
5. **Violation of the least privilege principle:** an API that only needs to know whether the caller has permission to read orders instead receives credentials capable of accessing another system.
6. **Creation of replay paths:** a token holder can extract the secret and use it outside the intended OAuth flow; rotating the token will not necessarily block the extracted credential.
7. **Compliance and storage risks:** passwords/secrets may be copied into telemetry or backup systems with inappropriate access permissions, retention periods, and storage locations.

### Signatures Are Not Encryption

| Mechanism | What does it protect? | Does it hide secrets in the payload? |
| --- | --- | --- |
| Base64URL | Data representation | No |
| JWS signature | Integrity and signing origin under a trusted key | No |
| JWE encryption | Encrypts content for the intended recipient | Can hide the payload from parties without the decryption key, but does not make embedding passwords a good design |
| Opaque token | Does not expose token structure to the client | Does not guarantee secrets are safe at the authorization server, introspection, logs, or token storage |

Even when using JWE, the credential is still replicated across a token system that has a different lifecycle, audience, access control, and storage mechanism than a secret management system. Encryption can reduce unauthorized reading at certain hops, but it does not fix the wrong purpose, wrong lifecycle, or blast radius.

## 3. Distinguishing Secrets from Authorization Claims

Not every claim is a secret. Access tokens often need to carry information that helps a resource server make decisions. You must distinguish data describing permissions from credentials that can be used to authenticate or sign.

| Data | Purpose | Should it be put in an access token? |
| --- | --- | --- |
| `iss` | Identifies the issuer | Yes, for the resource server to verify |
| `sub` | Identifies the subject within the issuer's scope | When the API needs to identify the subject; use an appropriate identifier |
| `aud` | Identifies the resource server receiving the token | Yes |
| `exp`, `nbf`, `iat` | Restricts token time validity | Yes, according to the token profile |
| `scope` | Granted operation permissions | Yes, scoped strictly to the API and purpose |
| Role/permission | Authorization attributes | May be included if needed, avoiding overly broad permissions |
| `tenant_id` | Verified tenant context | May be included if the API needs it and the issuer issues it based on trusted membership |
| Email/name/phone number | Personal information | Only when the audience genuinely needs it; prefer minimization |
| Password/client secret/API key | Credentials capable of authenticating | No |
| Private key or signing seed | Secrets used for signing/authentication | No |
| Refresh token of another system | Long-lived credential granting permissions | No |
| Database password/cloud secret | Infrastructure credentials | No |

The scope `orders.read` represents permission to read orders; it is not a password. The resource server checks the scope and then enforces authorization on the resource and tenant. Do not replace scopes by sending a password to every API so each API can log in on the user's behalf.

A claim like `role=admin` is also not a secret in the cryptographic sense, but it can be sensitive permission information. Only issue roles when the API needs them, restrict the audience and token lifetime, and check tenant/resource boundaries. Do not turn a token into a user profile or an internal information store.

### A Good Access Token Should Be Minimal

Illustrative payload example for the Orders API:

~~~json
{
  "iss": "https://identity.example.com",
  "sub": "pairwise-user-42",
  "aud": "orders-api",
  "scope": "orders.read orders.write",
  "tenant_id": "tenant-7",
  "iat": 1900000000,
  "exp": 1900000900
}
~~~

The claims above should only be issued after the authorization server verifies the subject, client, membership, and permissions. Do not directly copy a tenant ID or role sent by the client into the token.

The resource server must still verify the signature, issuer, audience, timestamps, and required claims. Then it checks the scope, resource permissions, and tenant boundary. A valid token does not mean the caller has permission on every object.

## 4. Scenarios That Commonly Lead to This Error

### 4.1. Putting a User Password into an Access Token

Common reason: a microservice needs to call a legacy service that only supports username/password login, so the development team adds the password to the JWT for the downstream service to extract.

Consequence: every component holding the token can read or forward the password; downstream services may log or store the credential; the password can be used outside the original API scope.

Fix: authenticate the user at the Authorization Server/Identity Provider. APIs receive the access token and verify scope/audience. If a legacy system must be called, use a backend integration with its own credentials stored in a Secret Manager, or design an appropriate delegation/token exchange mechanism. Do not pass user passwords between microservices.

### 4.2. Putting an OAuth Client Secret into a Token

Common reason: wanting the resource server to know the client secret to verify the client calling the API.

Consequence: the client secret is distributed to the resource server and everywhere the access token travels. A client secret can allow an attacker to impersonate the client at the token endpoint or access resources under the client's permissions.

Fix: the client authenticates with the Authorization Server at the token endpoint using a supported, securely configured method. The resource server verifies the access token, audience, scope, and required claims; it does not need to know the client secret. For suitable clients, consider stronger authentication methods such as `private_key_jwt` or mTLS depending on architecture and support.

### 4.3. Putting a Third-Party API Key into a Token

Common reason: a service needs to call a payment, email, storage, or partner API and wants the token to carry the API key.

Consequence: provider credentials are shared with clients or services that do not need them; a single token leak can expose permissions on external systems.

Fix: keep the API key in a Secret Manager/Vault at the service performing the integration. The resource server verifies user or service permissions; the backend calls the provider using its own credential. If authorization for a specific action is needed, pass a controlled permission or reference, not a secret.

### 4.4. Putting a Database Password or Cloud Secret into a Token

This is a sign of mixing authentication/authorization with infrastructure configuration management. An API does not need to know a database password to decide whether a user is allowed to read orders. Database connections must use workload identity/credentials and be managed outside access tokens.

### 4.5. Putting a Refresh Token into an Access Token or Custom Claim

A refresh token can obtain new access tokens and typically has a longer lifecycle. If a refresh token from the issuer or another system is embedded into an access token, a single access token leak can extend access after the access token expires. Refresh tokens must be kept in the appropriate client/authorization server and protected under rotation, reuse detection, revocation, and storage policies.

### 4.6. Encrypting the Token and Assuming the Problem Is Solved

JWE can restrict which parties can read the payload, but any resource server/client with decryption rights still receives the secret. If the secret is unnecessary for the API, encryption only hides the problem from intermediaries and adds key management complexity. Remove the secret from the token first, and only then choose signing/encryption mechanisms matching the remaining security requirements.

## 5. Replacing with the Right Design

Choose the solution based on the actual purpose. No single token type or secret store replaces every use case.

| Need | Appropriate Design |
| --- | --- |
| User authentication | Authorization Server/IdP authenticates the password; API receives an access token |
| API permission checks | Minimal scope, audience, role/permission, and resource-level authorization |
| Service-to-service calls | Workload identity, client credentials, or an appropriate delegation mechanism; token with dedicated audience and scope |
| Calling third-party APIs with an API key | Backend keeps the key in Secret Manager/Vault; client never receives the key |
| Database connections | Workload identity or separately managed credentials with least privilege and rotation |
| Calling an API on behalf of a user | Token exchange/on-behalf-of as supported by the authorization server; restrict audience and scope |
| Checking token status | Introspection or policy/revocation mechanism; do not embed other credentials |
| Delivering a secret to a specific recipient | Dedicated secret delivery channel, recipient authentication, time/use limits, and auditing |

### 5.1. Where Should Passwords Be Handled?

User passwords should only be sent to an authentication endpoint designed to receive passwords over TLS, following allowed flows and security policies. The Authorization Server verifies the password against a stored verifier; the system does not need to replay the password to resource servers.

Stored passwords must be protected with dedicated password hashing, a unique salt, and appropriate parameters (e.g., Argon2id per current guidance). Do not store passwords in plaintext or reversible encryption for other services to retrieve. If a legacy system requires the raw password on every request, plan a migration to eliminate that dependency rather than replicating the password through tokens.

### 5.2. OAuth Client Secrets

A client secret is used by a client to authenticate with the Authorization Server at the token endpoint. It must reside in the confidential client backend's configuration/secret store, have minimal read permissions, and be rotated according to policy. Do not place client secrets in:

- Access tokens or ID tokens.
- JavaScript bundles, mobile app packages, or public source code.
- URLs/query strings, logs, telemetry, or error messages.
- Config files committed to a repository or widely shared artifacts.

Public clients such as SPAs/mobile apps cannot keep a static secret safe. Use Authorization Code Flow with PKCE per current OAuth/OIDC guidance; do not embed a client secret into the application or token to simulate a confidential client.

### 5.3. API Keys and Infrastructure Credentials

The backend calls external providers using an API key retrieved from a Secret Manager. Only the service requiring the integration should be granted read access to the secret. Prefer workload identity/short-lived credentials when supported by the provider, restrict the key's scope/permissions, and set expiration and rotation. Do not send API keys over queues or access tokens for other workers to pick up.

### 5.4. Token Exchange and Downstream Delegation

When service A receives an access token intended for A but needs to call service B, do not forward a token with the wrong audience or put system B's credentials into claims. You can use token exchange/on-behalf-of if supported by the Authorization Server:

~~~text
Client -> Orders API:
  access token (aud=orders-api, scope=orders.read)

Orders API -> Authorization Server:
  token exchange request for downstream audience=billing-api

Authorization Server -> Orders API:
  short-lived token (aud=billing-api, scope=billing.charge)

Orders API -> Billing API:
  downstream access token
~~~

This illustrative flow requires configuring trust, client authentication, subject/actor semantics, audience, and scope properly according to the supported profile. Token exchange produces a token with restricted permissions for downstream; it is not a way to pass passwords or client secrets.

### 5.5. Using a Secret Manager/Vault

An appropriate secret store should:

- Encrypt at rest and in transit, with secure encryption key management.
- Enforce permissions per workload/service and specific secret.
- Audit reads, changes, and rotations.
- Support versioning/rotation and revocation workflows.
- Issue short-lived credentials or dynamic secrets where possible.
- Never write secrets into logs, metrics, traces, crash dumps, or image/container layers.
- Have backup/restore procedures and access controls commensurate with sensitivity.

An access token may carry a scope or a non-sensitive reference identifier to a policy/secret configuration if the architecture truly requires it. A reference must not act as a substitute bearer secret; the server must check permissions and prevent clients from swapping references to read arbitrary secrets.

## 6. Code Example: Issuing a Token Without Secrets

A Java/Spring example illustrating how to build the required permission claims. Assumes subject, audience, scope, and tenant information have been verified from a trusted source:

~~~java
JwtClaimsSet claims = JwtClaimsSet.builder()
        .issuer("https://identity.example.com")
        .subject(pairwiseSubject)
        .audience(List.of("orders-api"))
        .issuedAt(now)
        .expiresAt(now.plusSeconds(600))
        .claim("scope", "orders.read")
        .claim("tenant_id", verifiedTenantId.toString())
        .build();

JwsHeader header = JwsHeader.with(SignatureAlgorithm.RS256).build();

String accessToken = jwtEncoder.encode(
        JwtEncoderParameters.from(header, claims)
).getTokenValue();
~~~

The example intentionally omits `password`, `client_secret`, `api_key`, `private_key`, or database credentials. The variables `pairwiseSubject` and `verifiedTenantId` must come from a verified authentication/membership process; never copy client-supplied data directly.

The resource server only needs the configured issuer's public key/JWKS to verify the signature, along with validators for issuer, audience, timestamps, and token profile. It does not need the issuer's private signing key and does not need a client secret to read the token.

### Example Test Checking That Claims Do Not Contain Forbidden Fields

You can write a test on the decoded token payload in a test environment:

~~~java
@Test
void accessTokenDoesNotContainCredentialClaims() {
    Jwt jwt = jwtDecoder.decode(issueTestAccessToken());

    assertThat(jwt.getClaims())
            .doesNotContainKeys(
                    "password",
                    "client_secret",
                    "api_key",
                    "private_key",
                    "database_password",
                    "refresh_token"
            );
}
~~~

This is an additional regression test, not a replacement for reviewing all token issuance paths. If the system has multiple token types or multiple issuers, test each profile/audience. The forbidden field list should match your internal schema and be expandable according to actual credentials.

## 7. Preventing Secret Exposure Across the Entire Token Lifecycle

Even after removing secrets from the payload, an access token remains a bearer credential and can be leaked. Protect tokens and secrets at every stage:

| Location | Control |
| --- | --- |
| Authorization Server | Only issue necessary claims; do not log passwords/client secrets; protect signing keys |
| Client/browser | Store tokens according to the appropriate model; mitigate XSS; do not put tokens in URLs or analytics |
| API gateway/proxy | Redact the Authorization header; do not log full request headers |
| Resource server | Do not log sensitive tokens/claims; verify issuer, audience, expiry, and scope |
| Queue/event | Do not embed tokens/secrets in messages; use workload identity or controlled references |
| Cache | Do not cache secrets/tokens in unprotected keys or values; use appropriate TTL and access control |
| APM/trace | Mask Authorization, cookies, and sensitive payloads; avoid span attributes containing credentials |
| Secret Manager | Access control, auditing, rotation, and versioning |
| CI/CD | Use secure secret injection; do not print environment variables or secrets in build logs |
| Backup/support bundle | Encryption, restricted access, retention, and deletion procedures |

Access tokens should have a TTL appropriate to the risk level and be restricted in audience/scope. DPoP or mTLS sender-constrained access tokens can reduce the risk of token replay by another party in some architectures, but they do not allow putting passwords or API keys into tokens. Sender constraint protects token usage; it does not turn a token into a secret vault.

Refresh tokens require rotation/reuse detection per policy, storage appropriate to the client type, and revocation when compromise is suspected. Do not copy refresh tokens into access tokens, logs, or message buses.

## 8. If a Password or Secret Has Already Been Issued in a Token

Treat this as a credential exposure incident, not merely a JWT schema bug. Removing the claim from new token versions does not revoke old copies that have already been stored.

### Incident Response Process

1. **Stop new issuance:** fix the issuer/token builder to remove the claim containing the secret; deploy after checking affected clients/resource servers.
2. **Identify the secret type:** user password, client secret, API key, private key, database credential, or refresh token. Each type has different owners and rotation procedures.
3. **Assess exposure scope:** issuer, audience, client, resource server, logs, proxies, traces, caches, queues, crash reports, support bundles, and backups.
4. **Rotate or revoke the secret:** change compromised passwords/credentials, revoke old client secrets/API keys, replace signing keys if private keys were exposed; coordinate with relevant system owners.
5. **Revoke tokens/sessions:** revoke refresh tokens/sessions and apply appropriate access token revocation mechanisms. Note that issued JWTs may remain valid until expiration if resource servers do not check revocation state.
6. **Delete/restrict copies:** handle logs, caches, events, tickets, exports, and backups per retention/incident policy; do not delete in a way that destroys evidence that must be preserved.
7. **Monitor for abuse:** review unusual access to systems that the exposed secret could unlock, within permitted audit scope.
8. **Prevent recurrence:** add claim denylists, schema validation, automated tests, code review rules, and log redaction controls.

If a private signing key is exposed, replace the signing key and update JWKS per the key compromise procedure. If only a user password is exposed, change the password and assess credential reuse across related services per policy; do not revoke the signing key by default if it was not affected.

### Response Table by Credential Type

| Exposed Data Type | Primary Action |
| --- | --- |
| User password | Reset/change password via a secure flow; check for reuse/risk; revoke sessions per policy |
| OAuth client secret | Revoke/rotate client secret; review client authentication and issued tokens |
| Provider API key | Revoke old key, create least-privilege key, check provider-side audit logs |
| Database password | Rotate credential, review DB connections and permissions, use a secret store |
| Cloud access key | Disable/rotate key, review IAM activity and accessed resources |
| Private signing key | Stop signing with the compromised key, replace key, update JWKS/trust, assess issued tokens |
| Refresh token | Revoke token family/session, handle reuse, and re-issue via login flow |
| Webhook signing secret | Rotate secret, verify requests, review replay and received webhooks |

Do not send the exposed secret over tickets/chat to "confirm." Communicate using an incident ID and a reference to a secret record with controlled access.

## 9. Test Suite and Preventive Controls

| ID | Scenario | Expected Result |
| --- | --- | --- |
| SEC-AT-01 | Access token has `password` claim | Token issuance test fails |
| SEC-AT-02 | Access token has `client_secret` or `api_key` | Token issuance test fails |
| SEC-AT-03 | Token has private key/database password | Schema/policy blocks issuance |
| SEC-AT-04 | Token payload decoded in test | No credentials or unnecessary PII |
| SEC-AT-05 | Token has correct scope and audience | Resource server processes per granted permissions |
| SEC-AT-06 | Client attempts to send password in custom header for downstream to read | API does not forward or log the credential |
| SEC-AT-07 | Authorization header passes through gateway/APM | Logs/traces redact the token |
| SEC-AT-08 | Client secret used at token endpoint | Does not appear in the access token |
| SEC-AT-09 | Third-party API key retrieved by backend from secret store | Client and token do not receive the API key |
| SEC-AT-10 | Secret is rotated | Service uses new version; old credential invalidated per plan |
| SEC-AT-11 | Old token with secret was already issued | Incident process revokes/rotates and reviews copies |
| SEC-AT-12 | Token exchange for downstream API | New token has restricted audience/scope, does not carry original secret |

Add static scanning or policy tests on claim schemas, verify log redaction, and review all token profiles. Testing should not only search for the exact name `password`; also search for aliases like `pwd`, `secret`, `apiKey`, `privateKey`, `credential`, `connectionString`, and internal field names that could hold secrets. Do not rely solely on field names because a secret can be hidden in an arbitrary claim.

## 10. Practice Exercise

**Scenario:** A development team adds a custom claim `legacy_password` to an access token so the Orders API can call a legacy system. The token is signed with RS256, expires in 10 minutes, and only has audience `orders-api`. The team believes the signature and short TTL are already secure enough.

1. State at least four reasons why this design is still dangerous.
2. If the legacy system requires password authentication, propose an alternative architecture.
3. If the claim were actually the `client_secret` of a confidential client, where must that credential be used?
4. If the team switches to JWE, what risks still remain?
5. The secret has already been issued in production tokens for one week; outline the response actions in priority order.

**Suggested Answers:**

1. JWS does not encrypt the payload; clients/gateways/logs can read the token; the password outlives the access token; a token leak exposes both API credentials and the password; secrets copied into backups/logs are not deleted when the token expires.
2. Authenticate users at the IdP; Orders API uses an access token with scope/audience; a backend integration calls the legacy system using workload identity or a separate credential in a Secret Manager. Better yet, upgrade the legacy system to support tokens/delegation.
3. The client secret is only used for the confidential client to authenticate with the Authorization Server at the token endpoint using the configured method; the resource server does not need to receive it.
4. Parties with the decryption key can still read the secret; the secret is still replicated, with mismatched lifecycle and audience/purpose, may appear in logs after decryption, and requires separate rotation.
5. Stop issuing the new claim, identify the secret type and scope, rotate/revoke the secret, revoke affected sessions/tokens, review logs/caches/queues/backups and credential usage activity, then add tests/policies to prevent recurrence.

## Key Takeaways

- An access token is itself a credential; do not use it as a vault for passwords or secrets.
- JWS signs the payload but does not encrypt it; Base64URL is not a content confidentiality mechanism.
- Opaque tokens also do not make secrets safe if secrets are stored in introspection, logs, or token management stores.
- Scope, audience, role, and tenant context describe permissions; passwords, client secrets, API keys, and private keys are credentials that must be kept separate.
- Use an Authorization Server for authentication, a Secret Manager/Vault for managing secrets, and token exchange/workload identity for appropriate downstream calls.
- Once a secret has appeared in a token, you must rotate/revoke the credential, handle tokens/sessions, and review distributed copies.
- Enforce claim schemas, log redaction, telemetry hygiene, CI/CD checks, and regression tests to prevent the error from returning.

### References

- [RFC 6750 — The OAuth 2.0 Authorization Framework: Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515)
- [RFC 7516 — JSON Web Encryption (JWE)](https://www.rfc-editor.org/rfc/rfc7516)
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html)
- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html)
