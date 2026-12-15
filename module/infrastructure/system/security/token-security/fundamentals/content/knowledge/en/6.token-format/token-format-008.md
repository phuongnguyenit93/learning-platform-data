# Do not place sensitive data in readable tokens

An application receives a JWT access token with a valid signature. Looking at the payload, a developer sees \`email\`, \`phone_number\`, \`address\`, and even \`customer_bank_account\`, and assumes those fields are safe because "the token is signed" and the API communicates only over HTTPS. That conclusion is **wrong at the security boundary**: **a standard signed JWT protects integrity and issuing origin; it does not keep payload contents confidential from anyone holding the token**.

In the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module, the **Token format** topic ties closely to the trust model of OAuth 2.0/OpenID Connect (OIDC): choosing JWT vs. opaque tokens, access tokens vs. refresh tokens; constraining claims, scopes, and audiences; protecting storage, transit, revocation, and stolen-token or replay risks. This lesson focuses on one core design rule: **include in a token only minimal, purpose-fit data that is acceptable for any token holder to read**.

After this lesson, you should be able to explain why Base64url is not encryption, identify data that should not enter readable tokens, distinguish signing from encryption, design minimal claims, and respond safely when sensitive information has already been issued inside tokens.

## 1. A signed JWT does not mean the payload is kept secret

JWT is a format for representing claims. In **JWS compact serialization**, a JWT typically consists of three dot-separated parts:

~~~text
base64url(header).base64url(payload).base64url(signature)
~~~

Example header and payload **prior to Base64url encoding**:

~~~json
{
  "alg": "RS256",
  "typ": "JWT",
  "kid": "key-01"
}
~~~

~~~json
{
  "iss": "https://auth.example.org",
  "sub": "user-42",
  "aud": "orders-api",
  "scope": "orders:read",
  "iat": 1899999000,
  "exp": 1900000800
}
~~~

These values are illustrative only, not a usable token. In JWS compact form, header and payload are **Base64url-encoded** for convenient transport; **anyone holding the token can Base64url-decode them to read the contents**. Neither the private signing key, the public key, nor access to the Authorization Server is needed merely to *read* those two sections.

The digital signature lets the Resource Server verify that the payload has not been altered and matches **a trusted issuer's key**. A token holder can read the payload yet cannot arbitrarily alter \`scope\` or \`sub\` while producing a valid signature without signing authority. **Cannot modify is different from cannot read.**

| Concept | What does it protect? | What does it NOT protect? |
|---|---|---|
| **Base64url encoding** | Represents bytes as transport-friendly character strings | Does not hide content from anyone holding the token |
| **JWS signature** | Integrity and origin verification under trust configuration | Does not encrypt claims; does not stop theft/replay of bearer tokens |
| **TLS/HTTPS** | Protects data in transit over a properly established channel | Does not hide the payload from the client holding the token, legitimate recipients, or logs after TLS termination |
| **JWE encryption** | Keeps payload confidential from parties **lacking the decryption key**, per design and key management | Does not eliminate authorization, claim minimization, token protection, or anti-replay needs |
| **Opaque reference token** | Does not expose claims via a readable structure to the token holder | The token itself remains a credential; the store and introspection still require protection |

**Key point:** If a client holds a standard signed JWT, the client can generally read its claims even when instructed to send the token only to an API over HTTPS. Scopes and audiences constrain **permissions and where the token is accepted**, not who can read the claim text.

## 2. What data should not be placed in readable tokens?

Ask: **If every party permitted to hold this token can read this field, what happens?** Account for logs, monitoring tools, browser extensions, crash reports, process memory, and authorized intermediaries along the request path.

| Data category | Examples | Why avoid in readable JWTs? | Alternative |
|---|---|---|---|
| **Authentication secrets** | Passwords, OTPs, API keys, private keys, client secrets | Exposure enables accessing other systems far beyond the token's scope | Never embed; store in an appropriate secret manager/vault |
| **Reusable credentials** | Refresh tokens, session secrets, access tokens for other services | One leaked token compromises new credentials or additional systems | Keep credentials separate; manage and transmit via their proper channels |
| **Detailed personally identifiable information** | Government ID numbers, full street addresses, birth dates, phone numbers, unnecessary emails | Increases identification, cross-activity correlation, and exposure in logs/devices | Use minimal IDs; fetch profiles through authorized APIs |
| **Financial, health, or HR data** | Bank account numbers, medical histories, salaries | Severe privacy impact and heavy blast radius if tokens are shared/persisted | Keep in dedicated data stores; access under strict authorization |
| **Sensitive internal metadata** | System configs, tokens for other environments, internal keys | Reveals architecture and unneeded access paths | Keep in server configs/secret stores with independent authorization |
| **Full profiles or exhaustive permission lists** | Large JSON profiles, customer lists, full org hierarchies | Token spreads widely; data goes stale quickly; expands leak surface | Issue only strictly needed claims; look up permissions/resources at the API |

Do not assume \`email\` or \`name\` is universally banned in all tokens. An **OIDC ID token** destined for the right client may contain profile claims matching granted scopes/claims and policy. However, the fact that a claim *can* be supported by a spec **does not mean it belongs in every access token**. Prove that the recipient truly needs it and understand the broadcast risk.

Even seemingly benign identifiers warrant care: a stable \`sub\` shared across multiple applications enables tracking the same user's behavior. OIDC profiles can support **pairwise subject identifiers** to reduce cross-client correlation. \`jti\`, tenant IDs, or roles can also reveal operational metadata; include them only when needed and limit granularity.

## 3. Who can read and accidentally leak a token?

An access token appears at many points during its lifecycle:

~~~mermaid
flowchart LR
    AS["Authorization Server"] -->|Issues access token| C["Client / browser"]
    C -->|Bearer token| G["Gateway / proxy"]
    G -->|Bearer token| API["Resource Server"]
    C -.->|DevTools, storage, crash reports| L1["Unintended copies"]
    G -.->|Misconfigured access logs / tracing| L2["Unintended copies"]
    API -.->|Misconfigured exception logs / APM| L3["Unintended copies"]
~~~

**HTTPS protects transit**, yet the token exists in plaintext at both connection endpoints and may traverse multiple systems after TLS termination. Risk scenarios include:

- Developers pasting JWTs into support tickets, screenshots, online token inspectors, or uncontrolled API testing tools.
- Proxies, API gateways, or apps writing raw \`Authorization\` headers into access logs, traces, or error records.
- Browsers suffering XSS, malicious extensions, or third-party JavaScript reading tokens stored in \`localStorage\` or app variables.
- Crash reports, telemetry, traffic buffers, or test-tool request histories capturing full bearer tokens.
- Tokens sent in query strings ending up in browser history, URL logs, referrers, or analytics tools.

With a **signed but unencrypted JWT**, every copy of the token simultaneously exposes the claims inside it. With an **opaque token**, copies typically do not directly reveal metadata, yet **can still be used to call the API if it is a bearer token and remains unrevoked**. Hence both must be handled as secret credentials.

Never treat "signed with a private key" as justification for sending a token verbatim to parties that do not need its contents. Signatures prevent claim tampering; they do not restrict readers.

## 4. Distinguishing JWT/JWS/JWE, opaque, access, refresh, and ID tokens

These terms belong to different classification dimensions:

| Term | What does it describe? | Consequence for sensitive data |
|---|---|---|
| **JWT** | Format representing a set of claims | Check whether the JWT is protected by JWS, JWE, or another config |
| **JWS** | Signature or MAC ensuring integrity and origin under a trusted key | Payloads in standard compact JWS are readable |
| **JWE** | Content encryption for a recipient holding the decryption key | Confidential against non-keyholders, yet data is readable after decryption by permitted parties |
| **Opaque token** | Format with no contract for the holder to self-interpret contents | Avoids exposing claims directly via the token; server must still safeguard stored data |
| **Access token** | Credential for clients to call Resource Servers | Scope to exact audience/scope; can be JWT or opaque |
| **Refresh token** | Credential to obtain new access tokens at the Authorization Server | Never send to Resource Servers; requires special protection and proper revocation/rotation |
| **OIDC ID token** | Proof of identity authentication for the client/Relying Party | May contain identity claims; audience and usage differ from access tokens |

An **ID token** is usually represented as a JWT, yet **must never be placed in a Bearer header to substitute for an access token at business APIs**. In OIDC, if the client needs profile fields, it can call the **UserInfo endpoint** or an appropriately authorized API rather than cramming every profile attribute into access tokens. Recipients must still verify claims and context per standards and system contracts.

A **refresh token**, even as an opaque-looking string, is a high-value secret: if stolen, attackers can mint additional access tokens depending on policy and defenses. Never embed a refresh token as a claim inside an access token or ID token.

## 5. Designing claims around data minimization

When issuing an access token for \`orders-api\`, the question is not "what does the issuer know about the user?", but **"what proof does the API need to verify the token and enforce policy?"**.

### Poor design example

~~~json
{
  "iss": "https://auth.example.org",
  "sub": "user-42",
  "aud": "orders-api",
  "scope": "orders:read",
  "email": "example.user@example.org",
  "phone_number": "+00-000-000-000",
  "home_address": "123 Example Road",
  "national_identifier": "<example-only-sensitive-id>",
  "bank_account": "<example-only-account>",
  "refresh_token": "<example-only-refresh-token>",
  "customer_profile": {
    "date_of_birth": "1990-01-01",
    "salary": "<example-only-salary>"
  }
}
~~~

All values above are **illustrative dummy data**. If this payload sits inside a signed-only JWT, anyone holding the JWT can read every field. An orders-reading API does not need bank account numbers, salary, street addresses, national IDs, or refresh tokens to verify a bearer access token.

### Leaner design

~~~json
{
  "iss": "https://auth.example.org",
  "sub": "user-42",
  "aud": "orders-api",
  "scope": "orders:read",
  "iat": 1899999000,
  "exp": 1900000800,
  "jti": "sample-token-id-123"
}
~~~

This is strictly an **illustrative payload**, not a validly signed token. The Resource Server must verify the signature and trusted issuer, \`aud\`, lifetime, token type, and scope, while checking whether the caller is authorized for **the specific order**. \`jti\` is needed only if tracing/revocation uses it. Other fields depend on the API's profile and policy. This example does not mandate that every JWT contain this exact set of claims.

For profile data needed for display, the client can call a separate endpoint once authorized:

~~~http
GET /me/profile HTTP/1.1
Host: profile.example.org
Authorization: Bearer <access_token-for-profile-api>
~~~

**Profile API** reads from a protected data store, verifies the token matches the right audience, scope, and target user, and returns only the fields the client genuinely needs. A token for \`orders-api\` must not automatically grant access to \`profile-api\`; an access token scoped to the proper audience or an explicit authorization mechanism is required.

### Questions to ask before adding a claim

1. **Who will hold the token?** Browsers, mobile apps, backends, gateways, and which Resource Servers will see it?
2. **What decision does the claim drive?** Token authentication, authorization, routing, or just saving the UI an API call?
3. **Is there a lower-risk data source?** Can the data be fetched from an authorized API or looked up server-side?
4. **Does the data change quickly?** Roles, memberships, or account status can become invalid before the token expires.
5. **If the token is copied, what is the fallout?** Does it leak personal data, secrets, or enable cross-service user correlation?
6. **Can it be omitted, trimmed, anonymized, or audience-scoped?** Restrict data on a need-to-know basis.

A claim belongs in a token only when it has **a concrete purpose, explicit audience, and matching safeguards**. Stuffing a full user profile into a JWT to "save one query" usually incurs greater security and consistency costs than benefits.

## 6. Signing is not encryption: when to consider JWE?

If **a recipient must decrypt a payload containing private data**, consider **JWE (JSON Web Encryption)**. In common JWE compact form, the token has five segments:

~~~text
protected-header.encrypted-key.iv.ciphertext.authentication-tag
~~~

JWE protects content confidentiality and ciphertext integrity under supported algorithms and proper key management. Parties **without the decryption key** cannot read plaintext via Base64url decoding alone. However:

- **Pick the right decryption audience:** if the client holds the decryption key, the client can read all claims; JWE cannot hide data from the party authorized to decrypt it.
- **Claim minimization still applies:** once decrypted, payloads can leak into logs, memory, telemetry, or unintended forwarding.
- **Do not confuse encryption with authorization:** the Resource Server must still check issuer, audience, lifetime, scope, and resource permissions.
- **Key management is more complex:** decryption keys require protection, distribution, revocation, rotation, and ensuring systems handle the JWT/JWE profile properly, including nested JWTs.
- **Does not automatically stop replay:** an encrypted bearer token can still be replayed if an attacker captures the intact token string.

**JWE is not an excuse to put passwords, refresh tokens, private keys, or needless profile fields into access tokens.** When the problem only requires "API verifies caller" and "fetch profile fields", keeping minimal data in tokens is usually easier to govern.

Some systems use **opaque reference access tokens**, hiding internal claims from clients while Resource Servers retrieve metadata via trusted introspection. This option carries its own costs: latency, introspection infrastructure, caching, and revocation handling. Moreover, opaque tokens do not guarantee data stored at the Authorization Server is encrypted or properly access-controlled; those are separate problems.

## 7. A JWT inspection snippet for learning must never be used for verification

To demonstrate why payloads are not secret, you can Base64url-decode using standard Java classes. **The snippet below is strictly for learning or structural inspection in a controlled environment.** It **does not verify signatures**, **does not validate issuer/audience**, **does not check expiration**, and **must never be used to grant access**.

~~~java
import java.nio.charset.StandardCharsets;
import java.util.Base64;

public class JwtPayloadInspectionDemo {
    public static String decodePayloadForDemo(String compactJws) {
        String[] parts = compactJws.split("\\.", -1);
        if (parts.length != 3) {
            throw new IllegalArgumentException("Expected compact JWS format");
        }

        byte[] bytes = Base64.getUrlDecoder().decode(parts[1]);
        return new String(bytes, StandardCharsets.UTF_8);
    }
}
~~~

\`Base64.getUrlDecoder().decode(...)\` **needs no key**. Anyone possessing a standard signed JWT can run the equivalent in any language or tool.

In real applications, the Resource Server must use a maintained JWT/OAuth 2.0 library to **verify signatures against trusted issuer keys, restrict accepted algorithms, verify \`iss\`, \`aud\`, \`exp\`, and other profile claims** before turning data into a principal or authorization decision. **Never extract claims from an unverified payload** and trust \`sub\`, \`roles\`, or \`scope\`.

**Never paste production tokens into public JWT debugger tools** without vetting and authorization, because pasting a token into a third-party site effectively hands them **the entire bearer credential** and its claims. Use dummy tokens or controlled internal tools instead.

## 8. Protecting tokens in storage, in transit, and in logs

Minimizing sensitive claims reduces content-exposure damage, yet **the Bearer token itself remains a secret**: whoever holds it can use it within its scope and lifetime absent additional holder-binding controls.

### 8.1. In transit

- Transmit tokens only over **HTTPS/TLS** to the intended endpoint. For bearer access tokens, use the \`Authorization: Bearer <token>\` header per Resource Server contract.
- Never place bearer tokens in URL queries or fragments for authentication; avoid persisting tokens in history, logs, analytics, or accidental shares.
- The Resource Server must check **audience**: a token meant for \`orders-api\` must not call \`billing-api\`, even with identical scopes.
- Respect token boundaries: clients send **access tokens** to APIs; **refresh tokens** go solely to Authorization Server token endpoints/flows.
- When forwarding requests across multiple services, avoid passing raw tokens to downstream services that do not need them. To act on a user's behalf downstream, use proper delegation/token exchange with audience- and scope-restricted tokens.

### 8.2. In storage

| Environment | Principle |
|---|---|
| **Browser** | Prefer architectures minimizing token exposure to JavaScript when suitable, such as BFF/session cookies configured with \`HttpOnly\`, \`Secure\`, \`SameSite\`; pair with CSRF defenses matching cookie usage. |
| **Single-page app** | Weigh XSS and third-party JavaScript risks. Storing long-lived tokens in \`localStorage\` magnifies impact if malicious script reads them. |
| **Mobile** | Use platform secure storage where appropriate; guard refresh tokens, restrict app permissions, and keep tokens out of logs or insecure backups. |
| **Backend** | Store secrets in proper secret stores with access controls; never hardcode or commit tokens into source control or public configs. |
| **Resource Server** | Retain tokens or metadata only as long as needed; if caching, protect cache, bound TTLs, support revocation, and never use unverified claims. |

An \`HttpOnly\` cookie blocks direct JavaScript reads, yet **does not eliminate XSS**: malicious scripts can still issue requests under the user's session. Cookies auto-sent on requests also necessitate **CSRF** protections. No single storage mechanism fits every client type.

### 8.3. In logs and telemetry

Places requiring **redaction** configuration include API gateways, proxies, access logs, HTTP client tracing, exception reports, APM, customer support tools, and analytics pipelines. Never log:

~~~text
Authorization: Bearer eyJ...
Cookie: session=<credential>
refresh_token=<credential>
id_token=<credential>
~~~

Log information that **cannot be reused as credentials**: request IDs, error codes, verified issuer/audience, appropriate internal identifiers, timestamps, and rejection policies. If logs must correlate occurrences of the same token, use a non-substitutable reference ID or fingerprint computed and protected per policy—still mindful of cross-system user correlation risks.

## 9. Hypothetical real-world incident: issuing JWTs with customer data

Suppose an Authorization Server issues JWT access tokens for \`orders-api\` containing \`sub\`, \`scope\`, \`email\`, \`full_address\`, and \`bank_account\`. A gateway accidentally logs raw Authorization headers and ships logs to an internal analytics service accessible to many staff.

**What happened:**

1. JWT signatures remain completely valid and payloads are untampered.
2. The analytics service and anyone with log read access can **Base64url-decode** tokens to view customer details.
3. Anyone capturing a copy of an unexpired Bearer token can also try **replaying** it against matching APIs if sender-constraining/revocation is absent.
4. Even after the access token expires, **copies of personal data in logs** persist and remain readable unless remediated.

**Layered remediation:**

- **Stop new leakage:** stop issuing unnecessary claims, update claims-mapping configs, disable raw header/token logging across all tiers, and restrict log access.
- **Contain exposed credentials:** assess affected token scope, revoke or curtail validity using available mechanisms; revoke refresh tokens if also exposed; monitor anomalous traffic.
- **Address copied data:** trace affected logs, traces, backups, support tools, and downstream processors; lock down access, enforce retention/deletion, and execute organizational incident response.
- **Verified recovery:** issue new minimal tokens; run positive/negative tests inspecting payloads, redaction configs, and API authorization; add claim review to token-issuance reviews.

**Revoking access tokens or rotating signing keys cannot make already-read data secret again.** Copies may linger. Minimizing data at issuance provides lasting preventive value.

## 10. Relationship to scope, audience, authorization, and revocation

To avoid confusing protection layers, separate them clearly:

| Question | Primary mechanism | Key reminder |
|---|---|---|
| **Who issued the token?** | Verify \`iss\`, signature/JWKS, or trusted introspection | Valid signature does not make payload secret |
| **Where is the token meant to go?** | \`aud\` and Resource Server config | Audience does not prevent token holders from reading claims |
| **Which API actions are allowed?** | \`scope\` and API policy | Scope does not grant access to every resource |
| **Is access allowed on this object?** | Membership, roles, ownership, tenant, business state | Check current state; roles inside JWTs can be stale |
| **Is the token still active?** | \`exp\`, \`nbf\`, introspection, or revocation | Expiration does not erase leaked sensitive data |
| **Can anyone read the payload?** | Minimal claims, JWE when needed, data-flow control | JWS and TLS do not hide claims from parties holding the token |
| **Can a stolen token be reused?** | Short TTL, revocation, sender-constraining when appropriate | Both JWT and opaque bearer tokens carry replay risk |

**Minimal claims** and **Resource Server policies** complement each other. Rather than embedding the list of every order a user may view in the access token, scope the token with \`aud=orders-api\` and \`scope=orders:read\`, and let the Orders API verify current owner/tenant/roles. This shrinks exposed data and avoids stale authorization snapshots.

With opaque access tokens, Resource Servers can use **OAuth 2.0 token introspection** for metadata. Never treat \`active=true\` as an unconditional Allow: still verify audience, scope, resource permissions, and trustworthiness of the introspection endpoint. Metadata returned by introspection should likewise be **scoped to what the Resource Server needs** and kept out of logs.

## 11. Pre-issuance checklist for tokens

Use these questions when designing or reviewing an Authorization Server:

1. **Format:** Is the token signed JWT, JWE, or opaque? Who can decode or interpret the payload?
2. **Purpose:** Is this an access token, refresh token, or OIDC ID token? Who must receive and validate it?
3. **Audience:** Is the token restricted to the exact target API/client? Could it be forwarded across unrelated APIs?
4. **Claims:** Does each claim have a clear purpose, intended reader, and authoritative source? Can PII or secrets be removed?
5. **Timeliness:** Can claims go stale when permissions or accounts change? How long does the token live and how is it revoked?
6. **Storage:** Could the client or Resource Server store the token where XSS, logs, backups, or support tools can reach it?
7. **Transit protection:** Could the token appear in URLs, improper redirects, traces, or unencrypted HTTP?
8. **Verification:** How do APIs verify issuer, key/signature or introspection, audience, scope, expiration, and resource permissions?
9. **Incident readiness:** If a token or its claims leak, can the organization locate copies, revoke credentials, and curb further issuance?
10. **Testing:** Do tests decode JWT payloads to assert no secrets/PII outside an allowlist, verify log redaction, and simulate leaked tokens?

A clear **claims contract** should pair with automated Authorization Server tests. Whenever a new claim is proposed, reviews must ask "who genuinely needs this data?" and "which channels will see the token?". Do not assume an ID claim is less sensitive than actual data; even a stable ID can require protection depending on context.

## 12. Self-assessment questions

**1. Does an RS256-signed JWT hide \`email\` from the client?** No. Compact JWS payloads are Base64url-encoded and normally readable by anyone holding the token; RS256 signs, not encrypts.

**2. If an API uses HTTPS exclusively, can bank account numbers be placed inside a JWT?** HTTPS protects transit only; the token remains readable at clients, gateways, APIs, and storage/logs. Unneeded sensitive data should stay out of readable JWTs.

**3. Does switching from JWT to opaque access tokens finish token security?** No. Opaque tokens usually hide metadata from clients, yet the token itself can still be stolen/replayed; token stores and introspection endpoints must also be secured.

**4. When is JWE useful?** When payload confidentiality must be enforced against parties lacking the decryption key and keys/recipients can be managed properly. Minimal claims and post-decryption authorization are still required.

**5. Can an ID token replace an access token for the Orders API?** No. ID tokens authenticate identity to OIDC clients; Resource Servers require access tokens matching the API's audience and token type.

**6. Does token expiration erase personal data previously embedded in logs?** No. Copied data can remain indefinitely; address distribution channels, retention policies, and claim minimization upfront.

**7. If an API needs a phone number for display, what is usually better?** Call a properly scoped/audienced profile endpoint returning only needed fields, rather than embedding the phone number in every access token issued for other APIs.

**Takeaway:** **Signed does not mean encrypted; Base64url is not content protection.** For readable JWTs, assume every party holding the token can inspect its claims. Keep payloads minimal, exclude secrets and unnecessary personal data, enforce issuer/audience/scope and Resource Server authorization, and protect **the token string itself** across issuance, storage, transit, logging, and revocation.
