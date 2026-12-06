# Opaque Tokens and Privacy

## 1. Problem statement: how far does an opaque token protect privacy?

In an OAuth 2.0 system, an **access token** is the credential a Client uses to request a Resource Server (RS) to perform an authorized operation. With an **opaque access token**, a typical RS cannot extract information like `sub`, `scope`, or `aud` by reading the token string itself; instead, the RS calls the **Authorization Server (AS)** through a mechanism such as **token introspection** per RFC 7662 to obtain its status and appropriate metadata.

For example, two access tokens may be issued in these forms:

```text
Opaque token:
  opq_A6mNs9fKq8...         (chuỗi minh họa, không phải token thật)

JWT access token:
  eyJhbGciOi...eyJzdWIiOi...signature
```

In the case of a typical JWT that is a **signed but unencrypted JWS**, anyone holding the JWT string can Base64URL-decode the payload and read the claims even without the signature verification key. With a true opaque token—a value with no meaning to recipients not authorized to interpret it—someone holding the string does not automatically obtain those claims.

This is an **advantage in limiting metadata exposure**, not a guarantee of absolute anonymity.

- **Opaque does not mean encrypted:** The AS still knows which Client, subject, grant, scope, audience, lifetime, and session the token belongs to. An opaque token may be a random string or a format interpreted by the AS itself; "opacity" is assessed by the recipient's inability to interpret it.
- **Opaque does not mean the token is useless if leaked:** If it is a **Bearer token**, anyone possessing the string can attempt to use it at a suitable RS while it remains active.
- **Opaque does not prevent automatic tracking:** The same stable token across multiple requests can act as an **activity-linking identifier** to any party observing it.
- **Opaque does not make introspection responses private by default:** If the AS returns more metadata than needed, the RS, staff, or logging vendors can still read it.
- **Opaque does not prevent centralized observation by the AS:** Every RS introspection call can reveal to the AS which resource verified a token and when, depending on the payload and deployment model.

This lesson belongs to the **Privacy** chapter, topic **Opaque Tokens and Privacy**, in the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module. The module's scope is understanding opaque access tokens in OAuth 2.0, distinguishing them from JWTs, verifying them via introspection, and designing securely around scope, audience, lifetime, revocation, caching, and fault tolerance.

> **Key message:** Opaque tokens **reduce information exposed directly in the token string itself**. Practical privacy further depends on **who can use the token, what metadata the AS discloses, what the RS logs, how long data persists, cross-resource identity linkability, and how effectively revocation takes hold**.

## 2. Learning objectives

After completing this lesson, readers can:

1. Distinguish **confidentiality**, **pseudonymity**, **anonymity**, **unlinkability**, and **authorization** in an OAuth context.
2. State clearly what information an opaque token can hide from someone seeing only the string, and what information the AS/RS can still see.
3. Compare opaque tokens with signed JWTs, encrypted JWTs, and sender-constrained tokens from a privacy perspective.
4. Design introspection responses that **limit metadata to the RS's needs and permissions**, without returning full profiles to every caller.
5. Analyze **stable token fingerprints, `sub`/`client_id`/`aud`, session/device IDs**, IPs, DPoP key thumbprints, and activity linkability.
6. Evaluate boundaries across issuers, tenants, resources, Clients, and logging/analytics providers.
7. Design risk-appropriate token storage, caching, logging, retention, and deletion/erasure workflows.
8. Explain the **privacy – security – availability** trade-offs of introspection caching, revocation, and online observation.
9. Build a threat model, negative tests, and privacy incident runbooks without exposing raw tokens.
10. Avoid false conclusions such as "an opaque token is anonymous" or "`active=true` is enough for authorization."

## 3. Concepts that should not be conflated

| Concept | Meaning in this lesson | Example |
|---|---|---|
| **Confidentiality** | Only authorized parties can read the data. | Access log readers do not see raw tokens, `sub`, or email. |
| **Opacity** | Recipients cannot interpret token contents directly from the string. | A random opaque token has no decodable JWT payload. |
| **Pseudonymity** | Replacing direct identifiers with codes that can still be linked/reversed with authorization. | `sub=tasks-user-9fb2` instead of email. |
| **Anonymity** | The subject cannot be identified from the data and reasonable context within the considered model. | Cannot be inferred merely because username was removed. |
| **Unlinkability** | Two events cannot easily be determined to belong to the same subject. | Tasks and Billing use different per-resource subject IDs. |
| **Data minimization** | Collect/share only fields necessary for the defined purpose. | Tasks RS receives scope and subject pseudonym, not home address. |
| **Purpose limitation** | Do not use token metadata for unrelated purposes without a proper basis. | Introspection metadata is used for authorization, not fed into advertising. |
| **Retention** | Defines how long data is kept and why. | Introspection caches are short-lived; security audits have separate retention. |
| **Token validity** | The token is currently accepted by the AS per policy. | `active=true` does not show the presenter is the legitimate user. |
| **Authorization** | Permitting an operation on a specific resource. | `tasks:read` does not prove permission to view a colleague's task. |

A `sub` code without an email can still be **personal data depending on context** if the system can link it to a person. Privacy does not revolve solely around whether a real name is present.

## 4. Map of what each party can see

Assume the following roles:

- **Resource Owner:** the authorizing user or relevant subject.
- **OAuth Client:** Web BFF, mobile app, or backend service.
- **AS:** issues tokens and manages grants, state, and introspection.
- **RS:** Tasks API, Billing API, Reports API.
- **Gateway, proxy, logs, analytics, SIEM:** operational and observability components.
- **Operator/admin:** personnel with privileged access to data for job duties.

```mermaid
flowchart LR
    U[Người dùng] --> C[OAuth Client]
    C -->|Xin quyền / nhận token| AS[Authorization Server]
    AS --> DB[(Token + Grant Store)]
    C -->|Opaque access token T| GW[API Gateway]
    GW --> RS[Resource Server]
    RS -->|Introspection: T| AS
    AS -->|active, scope, aud và metadata được phép| RS
    GW --> L[(Gateway Logs)]
    RS --> O[(Operational Logs / Metrics)]
    AS --> A[(AS Audit / Monitoring)]
    ADMIN[Privileged Operator] -.->|Quyền được cấp| A
    ADMIN -.->|Quyền được cấp| O
```

### 4.1. Data visibility matrix

| Party | Typically sees | Should not automatically see |
|---|---|---|
| User | Session/permission info in an appropriate UI. | Client secrets or other users' raw tokens. |
| OAuth Client | Tokens issued to it, expiry/scope returned per protocol. | Metadata of other Clients' tokens, all grants of the user. |
| AS | Token/grant state, Client/subject mapping, issuer, policy. | Does not necessarily need all RS business data. |
| RS Tasks | Token T presented to it, introspection metadata needed to verify Tasks. | Full profile, unrelated Billing permissions. |
| RS Billing | Token presented to Billing, metadata needed to verify Billing. | List of all tasks or device sessions beyond need. |
| Gateway | HTTP requests/tokens if it is the termination/verification point. | Raw tokens in long-term access logs. |
| Logging/analytics vendor | Only minimal permitted operational fields. | Raw `Authorization`, refresh tokens, full introspection responses. |
| Security operator | Audit data sufficient for authorized investigations. | Default ability to pull all raw credentials. |

The fact that a party **can technically see** data does not mean that party **is permitted to store or use** it for every purpose.

## 5. Privacy threat model: who can infer what?

### 5.1. Eavesdroppers or URL/log readers

If tokens travel properly over TLS and do not leak via endpoints, passive network observers typically cannot read HTTP payloads. However, a **TLS terminator, reverse proxy, gateway, or log collector** can see raw headers after decryption and record them if misconfigured.

Risks: token theft, activity correlation, identifying which services are being called, exposing access times and patterns.

### 5.2. Curious or compromised Resource Server

An RS is permitted to verify tokens presented to it, but might want to see `sub`, `username`, `client_id`, or audiences of every observed token. If the AS returns excessive metadata, the RS could build user profiles beyond its mandate.

Risks: **oversharing via introspection**, cross-resource correlation, storing PII in logs, and misuse.

### 5.3. OAuth Client or third-party SDKs

The Client holds access/refresh tokens by design. XSS, malicious SDKs, analytics, plugins, or supply-chain compromises can read tokens or metadata and exfiltrate them.

Risks: bearer token leakage, device/session correlation, injecting identity claims into unnecessary telemetry.

### 5.4. Operators, insiders, and logging providers

Someone with read access to SIEM/APM or DB snapshots can inspect years of records. If logs contain raw tokens, `sub`, IP, and client metadata, that actor can correlate many events.

Risks: insider misuse, vendor overcollection, long retention, and inappropriate access.

### 5.5. Centralized Authorization Server

The AS is the **trust anchor**, but can learn which resources a token is introspected at, usage timestamps, Client IDs, and user relationships if the system retains mappings. This is the privacy trade-off of **online token introspection** versus offline verification.

Risks: centralized operational metadata, overly broad admin access, retaining traces too long, off-purpose behavioral profiling.

### 5.6. Possessor of a leaked bearer token

Even when an opaque token carries no visible claims, anyone holding the string can **present the token** to RSs or probe endpoints. If it is Bearer-only, it can be used before revocation/expiry.

Risk: **both access security and business data privacy are compromised**, not merely token metadata.

## 6. At which layer do opaque tokens reduce claim exposure?

Suppose two tokens grant the same permission to read Tasks:

```text
Opaque:
    opq_1pZKj9...     (giá trị chỉ để minh họa)

JWT signed, payload có thể đọc sau Base64URL decoding:
    {
      "iss": "https://auth.example.com",
      "sub": "employee-42",
      "email": "person@example.com",
      "aud": "https://tasks-api.example.com",
      "scope": "tasks:read",
      "exp": 1893456000
    }
```

With a **signed but unencrypted JWT**, anyone holding the string can read the payload as Base64URL-encoded text. **A JWS signature protects integrity/origin authenticity subject to proper verification**, not claim confidentiality. If you want JWT confidentiality, you must consider **JWE/encryption** and key management, not just signing.

With a random-value opaque token, someone reading the string cannot directly extract `email`, `sub`, `scope`, or `aud`. To learn its status, the recipient needs **lookup capability authorized by the AS** (or access to the mapping store).

### 6.1. What opacity does **not** hide

- **The token value:** the recipient sees the exact string if the Client sends it.
- **Repeated presentation of the same token:** a stable token lets observers link requests within its lifetime.
- **HTTP metadata:** IP, timestamp, route, User-Agent, TLS endpoint, and network patterns depending on observation point.
- **Returned business data:** an authorized RS still sees requests and processed objects.
- **Introspection results:** authorized callers can receive claims disclosed by the AS.
- **AS linkage:** the AS typically maintains token → subject/Client/grant mappings.

### 6.2. When opaque tokens may still have internal structure

"Opaque" means **the recipient need not or cannot interpret the token by contract**, not necessarily that the string is pure random bytes. The AS may use a handle, reference, or self-protected format to look up or decrypt for itself.

One should not conclude that "all opaque tokens are 256-bit random" or "opaque tokens always require a database lookup." Nevertheless, for a **bearer handle that does not prove possession on its own**, strong entropy generated by a CSPRNG is an important practical security requirement to resist guessing.

## 7. Comparing opaque, signed JWT, encrypted JWT, and sender-bound tokens

| Property | Opaque bearer access token | Signed unencrypted JWT | Encrypted JWT (JWE) | Sender-constrained access token |
|---|---|---|---|---|
| Claims readable directly from token by holder? | Usually **no**. | **Yes**, when payload is unencrypted. | No without decryption key and proper implementation. | Depends on whether token is opaque/JWT/JWE. |
| Can a holder attempt to use the token? | Yes if Bearer and active. | Yes if Bearer and valid. | Yes if token is accepted as Bearer, even with encrypted claims. | Requires additional proof/key/cert per profile. |
| How does RS check fresh status? | Usually introspection/online source. | Can be offline; early revocation needs extra mechanisms. | Depends on verify/decrypt/introspection design. | Still requires validity + proof-of-possession checks. |
| Claim leakage when token is copied? | Usually significantly reduced. | Yes if claims are in payload. | Reduced if encryption is done properly. | Does not itself determine claim confidentiality. |
| Linkability via stable token value? | Yes. | Yes. | Yes if token remains unchanged. | Still possible; key thumbprint can also act as identifier. |
| Operational data centralization at AS? | Can be higher when RS introspects frequently. | Can be lower when RS verifies offline; issuance/telemetry still exist. | Depends on architecture. | Depends on where tokens/proofs are verified and logged. |
| Revocation before `exp` | Can be reflected in fresh introspection; caching adds lag. | Does not happen automatically in offline verification. | Depends on status architecture. | Requires corresponding revocation policy. |

**Do not choose a token format solely from this table.** Identify the data, linkability risks, API sensitivity, latency, revocation SLO, AS reliability, and operational regulations. Format is **one part** of privacy design.

## 8. A bearer token is an activity-linking identifier

If an RS receives the same opaque token T across 100 requests, it can infer those requests relate to **the same credential**, even without knowing the user's name:

```text
10:00  GET /v1/tasks          Authorization: Bearer T
10:02  GET /v1/projects       Authorization: Bearer T
10:04  GET /v1/tasks/health   Authorization: Bearer T
```

This is **linkability**. With a token used across multiple audiences/resources, if it passes through a shared gateway/log collector, activity correlation can become even broader.

### 8.1. Other sources of linkage

| Field | Can it be used to link? | Limits of the inference |
|---|---|---|
| Token value or stable HMAC fingerprint | Yes, as long as the value stays constant and HMAC namespace is consistent. | Does not directly give a person's name; fingerprint also needs protection. |
| `sub` | Yes; a global stable sub enables long-term linkage. | May be a pseudonym; AS holds mapping to real identity. |
| `client_id` | Can group activity by Client. | Multiple users may share the same Client. |
| `aud` | Reveals intended resources/services. | Does not prove the user actually called every resource in aud. |
| `scope` | Can reveal features or privilege groups. | Does not itself indicate which actions were executed. |
| IP/User-Agent | Conditional linking signals. | NAT, proxies, roaming, spoofing, and shared devices distort signals. |
| Session ID / device ID | Can build long-term profiles. | Should only be used when truly necessary. |
| DPoP key thumbprint / mTLS cert identity | Can link transactions using the same key/cert. | Not a real name, but can be a stable identifier. |

**Hiding email is insufficient** if `sub`, Client/session fingerprints, or key thumbprints are shared uncontrolled across many RSs.

### 8.2. Does token rotation provide unlinkability?

Issuing a new access token can change string T, reducing linkage based on **the token string itself** across time intervals. However, stable `sub`, Client ID, IP, or token family ID can still connect activities. Rotation does not guarantee anonymity or erase history.

With **refresh token rotation**, the primary goal is reducing/detecting reuse of the refresh credential, **not** automatically serving as a comprehensive privacy mechanism.

## 9. Data objects and linkage scope: subject, tenant, audience

A token may relate to:

```text
issuer         = https://auth.example.com
tenant         = tenant-A
subject        = employee-42
client         = tasks-web
audience       = https://tasks-api.example.com
scope          = tasks:read
session        = session-9
grant          = grant-17
```

Each field serves authorization and operations, yet can also create linkage:

- `issuer` indicates the authoritative token-issuing domain.
- `tenant` can reveal the organization or usage environment.
- `subject` can be a direct identifier or a pseudonym.
- `client_id` can reveal which application the user is using.
- `aud` can suggest what kind of services the user accesses.
- `scope` can reveal sensitive privileges or integration purposes.
- `session_id`/`device_id` can link usage across many points in time.
- `grant_id` and `family_id` aid revocation, but should not be broadcast to every RS.

### 9.1. Global subject ID vs. pairwise subject ID

If Tasks and Billing both receive `sub=employee-42`, the two RSs can easily correlate activities if they share data/log channels. In some architectures, the AS can issue **pairwise pseudonymous identifiers** per recipient or recipient group:

```text
AS internal principal: employee-42

Tasks introspection:
    sub = "tasks-pair-8b21"

Billing introspection:
    sub = "billing-pair-93d4"
```

This is a **privacy-preserving design option**, not a built-in mandatory field in RFC 7662. It requires consistent mapping inside the AS and deliberate decisions on which parties need to merge identities.

**Warning:** If two RSs both see `employee_email`, a global `client_user_id`, or a shared token fingerprint, a pairwise `sub` alone is not enough to prevent cross-resource correlation.

### 9.2. Pairwise ID is not authorization

Tasks RS must still know which tasks the subject has rights to; Billing must still know rights on which invoices. Pseudonyms do not replace **object-level authorization** and tenant boundaries. Mapping designs must not cause the RS to confuse users, lose required audits, or route requests to the wrong tenant.

### 9.3. Client Credentials do not necessarily have a user

With `client_credentials`, a token may represent a **service principal/Client**, not an end user. Do not assume every `sub` is a real person. Service metadata can still be sensitive because it reveals infrastructure, integrations, or workflows.

## 10. Introspection is where metadata disclosure is decided

RFC 7662 describes the token introspection endpoint, where an authorized RS asks for token state and metadata. An example full response:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <rs-introspection-credential>
Content-Type: application/x-www-form-urlencoded

token=opq_DEMO_TOKEN&token_type_hint=access_token
```

```json
{
  "active": true,
  "iss": "https://auth.example.com",
  "client_id": "tasks-web",
  "sub": "employee-42",
  "username": "person@example.com",
  "scope": "tasks:read",
  "aud": "https://tasks-api.example.com",
  "exp": 1893456000,
  "iat": 1893455700,
  "nbf": 1893455700,
  "token_type": "Bearer"
}
```

Most fields besides `active` are standard metadata or conditionally appearing extensions; **this does not mean the AS must always return all of them**. Consider the contract, token type, introspection caller permissions, and each RS's policy.

### 10.1. The privacy problem with returning too much

Tasks API only needs to confirm the token is valid, has the right audience, and has scope to read the pseudonymous subject's tasks. It likely **does not need**:

- Email or username.
- Address or phone number.
- List of other audiences.
- Device name or origin IP.
- All role groups and consents.
- Refresh token family ID or grant lineage.
- Billing activity history.

An unnecessarily full introspection response can be logged, cached, captured in tracing, or read by operators, increasing the volume of propagated metadata.

### 10.2. Return only fields needed for the decision

A restricted response for Tasks API:

```json
{
  "active": true,
  "iss": "https://auth.example.com",
  "sub": "tasks-pair-8b21",
  "aud": "https://tasks-api.example.com",
  "scope": "tasks:read",
  "exp": 1893456000,
  "token_type": "Bearer"
}
```

The AS should disclose only fields determined necessary by the contract, yet the RS still needs enough data to **verify validity, issuer, audience, scope, expiration, sender binding if applicable, and business permissions**. Privacy is not a reason to skip authorization checks.

### 10.3. When a token is inactive or the caller is not allowed to inspect it

Standard minimal response for an inactive token:

```json
{
  "active": false
}
```

When a token is invalid or the RS is not permitted to introspect that specific token per policy, the AS can restrict information and return `active=false` under RFC/profile conditions. When **the introspection caller itself is not authenticated/authorized for the endpoint**, the AS must handle caller authentication/authorization errors rather than turning a dependency error into a fake inactive-token conclusion.

**Do not return "this token belongs to user X in tenant B, but the caller is unauthorized"** to an RS belonging only to tenant A. That creates a privacy/token-existence oracle.

## 11. Authenticating and authorizing introspection callers

An `/introspect` URL protected solely by TLS is insufficient: the AS must determine **who is asking** and **what they are permitted to know**.

### 11.1. Caller identity

Implementation options include Client authentication via dedicated credentials, mTLS, or other AS-supported mechanisms. Separate introspection credentials for Tasks and Billing instead of using one shared super-secret for all RSs.

```text
Tasks RS introspection identity:
    rs-client-id = tasks-rs
    allowed audiences = [tasks-api]
    allowed metadata = [active, iss, sub_pairwise_tasks, scope, aud, exp]

Billing RS introspection identity:
    rs-client-id = billing-rs
    allowed audiences = [billing-api]
    allowed metadata = [active, iss, sub_pairwise_billing, scope, aud, exp]
```

This is an **illustrative policy**, not RFC-standard YAML.

### 11.2. Checking the target token against the recipient

The AS can apply a policy disclosing useful results only when the token belongs to the querying RS's audience. If Tasks RS presents a token meant exclusively for Billing:

- The AS should not return detailed Billing profile data to Tasks.
- It can return an inactive status / withhold metadata per policy and RFC.
- Tasks RS **must still verify the expected audience** if it receives a response.

### 11.3. Preventing introspection from acting as an oracle

A stolen RS credential could be used to probe token IDs or link metadata if the AS permits broad lookups. Required controls:

- Unpredictable tokens, rate limiting, and caller authorization.
- Only necessary metadata and audience restrictions.
- Avoid overly granular distinction between unknown/expired/revoked/other-tenant for unauthorized callers.
- Never echo raw tokens back in responses.
- Audit introspection queries as needed without collecting excessive PII.

### 11.4. Do not let the Client choose the introspection URL

The RS must use trusted AS/issuer trust configuration. If a request carries `iss=https://attacker.example` and the RS blindly sends the raw bearer token to that URL, the token can be leaked. Dynamic discovery (if used) requires validation/allowlisting and SSRF protection per contract.

## 12. Data minimization does not mean missing security fields

Metadata minimization must be paired with a **minimum security contract**.

| RS check | Required data or equivalent mechanism | If missing |
|---|---|---|
| Token active | Boolean `active` from trusted AS. | Reject token. |
| Correct issuer/trust domain | `iss` or proven equivalent AS configuration. | Do not guess issuer from token. |
| Correct audience | `aud` or authoritative audience binding mechanism. | Do not assume token works at every API. |
| Correct scope | Corresponding `scope`/policy. | Do not grant access by assumption. |
| Not expired | `exp` or validity-time guarantee per AS/RS contract. | Do not extend validity indefinitely when expiry evidence is missing. |
| Correct subject/tenant for object | Pseudonym/claims or reliable server-side authorization lookup. | Do not allow object access based on Client-declared parameters. |
| Sender-bound token | Proof and key/cert binding verified. | Do not treat token as plain Bearer if profile requires binding. |

**Do not turn response minimization into skipping `aud` or `scope` checks.** If a field is absent from the introspection response, the architecture must define trustworthy alternative evidence or fail closed per resource policy.

### 12.1. Scope is not user-display data

An RS may need `scope=tasks:read` for authorization, yet does not need to display all scopes or store them in analytics. **Data needed for a security decision** does not equal **data needed by every downstream consumer**.

### 12.2. Issuer and recipient must be properly bound to context

One AS can issue tokens for multiple resources. The RS must verify the token was issued **for that specific RS**, not merely `active=true`. Sharing a token across more resources widens correlation and token-leakage risk; audience scoping is both a security control and a privacy boundary.

## 13. Privacy by design in issuing opaque access tokens

### 13.1. Token value and predictability

Bearer opaque tokens should be generated with a sufficiently strong cryptographic random source, avoiding:

```text
KHÔNG NÊN:
    employee-42__tenant-A__tasks:read__2027-01-01

ƯU TIÊN:
    một chuỗi opaque có entropy đủ lớn,
    không suy ra subject, tenant, scope, thời gian hoặc ID tuần tự
```

If a token contains sequential IDs, emails, or plaintext policies, it fails the privacy expectations of an opaque token regardless of being called "opaque."

### 13.2. Separate tokens per audience when appropriate

Suppose a Client needs to call both Tasks and Billing. One option is issuing separate access tokens, each with its own audience and scope:

```text
AT-TASKS:
  audience = https://tasks-api.example.com
  scope    = tasks:read

AT-BILLING:
  audience = https://billing-api.example.com
  scope    = billing:read
```

Benefits:

- An RS does not need to see all the Client's permissions at other APIs.
- A leaked Tasks token does not become usable at Billing.
- Distinct token strings reduce correlation **based solely on token equality** between two RSs.
- Each resource can receive a pairwise subject ID.

This is a **design approach** to weigh against grants/protocols, not a mandate that every app may only have one audience. Multi-resource access rights may require cross-service correlation controls and appropriate token exchange.

### 13.3. Scope both limits privileges and can expose behavior

Scopes like `health:records:read` or `payments:approve` can reveal which sensitive features/resources the user interacts with. Do not pass a broad grant's entire scope list to every RS if an RS needs only a subset. Use minimal scopes, Client/resource registration, and metadata restriction policies.

### 13.4. Do not embed PII in token values

Even if the token value is randomized, having the AS return `username`, email, and the full profile in introspection to every caller still undermines privacy goals. **Token representation** and **metadata disclosure policy** must work together.

## 14. Privacy of subject IDs: pseudonyms can be reverse-mapped

A non-email `sub` can still be mapped back by the AS:

```text
subject_pseudonym "tasks-pair-8b21"
    -> AS mapping
    -> internal principal employee-42
    -> user profile theo quyền
```

### 14.1. Why is it still data that needs protection?

- The RS can correlate multiple requests of the same pseudonym.
- Combined with IP, device, timestamps, and business records, the RS may identify the user.
- The AS or anyone authorized to access the mapping can find the real user.
- A leaked data warehouse containing pseudonyms + activity can build profiles.

Pseudonymization reduces direct exposure; it does not equate to anonymization or remove data-protection obligations.

### 14.2. Pairwise pseudonyms must be stable within the right scope

If Tasks RS needs to reference a user across multiple requests, the pseudonym within Tasks must remain stable per policy. If every request got a random `sub` with no mapping, the RS could not enforce object authorization/auditing correctly.

A design can derive identifiers per **issuer + subject + recipient/sector** using key-protected mechanisms and separate lifecycles, rather than reusing global usernames. This is an AS choice; RSs should not compute it themselves from email using unsalted/unkeyed hashes.

### 14.3. Hashing an email does not make it anonymous

`hash(email)` is vulnerable to dictionary attacks because emails have low entropy and are guessable. Using a keyed HMAC or protected pseudonym mapping lowers risk, yet still requires access controls, retention limits, and restrictions against misuse.

## 15. What can a curious RS learn from introspection?

Suppose Tasks RS only needs to determine whether the user can read `task-88`.

### 15.1. Excessive response

```json
{
  "active": true,
  "sub": "employee-42",
  "username": "person@example.com",
  "email": "person@example.com",
  "department": "Finance",
  "device_name": "Personal iPhone",
  "ip_last_seen": "203.0.113.20",
  "aud": [
    "https://tasks-api.example.com",
    "https://billing-api.example.com"
  ],
  "scope": "tasks:read billing:pay health:read",
  "exp": 1893456000
}
```

Most fields here **are not required RFC 7662 claims**; they are included to illustrate an overly broad custom AS implementation. Tasks could record them in logs/caches or build profiles, even when unnecessary.

### 15.2. Minimized response

```json
{
  "active": true,
  "iss": "https://auth.example.com",
  "sub": "tasks-pair-8b21",
  "aud": "https://tasks-api.example.com",
  "scope": "tasks:read",
  "exp": 1893456000
}
```

Tasks uses the pseudonym and verified permission to proceed with ownership checks for `task-88`. The AS does not need to disclose email/department/device details if policy does not require them.

### 15.3. Missing metadata and a separate profile endpoint

If business logic **genuinely** needs a display name for UI presentation, a **separate endpoint with specific access permissions** can be used instead of stuffing all PII into introspection responses. Do not turn the introspection endpoint—intended for token verification—into an uncontrolled user profile API.

## 16. Centralized introspection: observability trade-offs

With opaque tokens, whenever an RS has a **cache miss**, it may call the AS:

```text
Tasks RS  --> AS: "Token T có hiệu lực không?"
Billing RS --> AS: "Token U có hiệu lực không?"
Reports RS --> AS: "Token V có hiệu lực không?"
```

The AS can observe information about **timing**, **calling RS**, **token/grant**, and sometimes resource/operation if the contract sends extra context. Even when the AS is trusted for authorization, centralized access data can become an activity log.

### 16.1. Questions to ask about the AS

- Does the AS store one record for **every introspection**?
- Do logs contain raw tokens, subject IDs, Client IDs, or RS IPs?
- Who can view audits and what is the retention period?
- Can the AS infer that a user accessed sensitive services from audience/caller?
- Does shared analytics join activities across multiple applications?
- Are all fields needed for security handling, or can they be aggregated/reduced?
- Which provider hosts the audit infrastructure and who has access?

### 16.2. Caching can reduce central observation but introduces trade-offs

If an RS caches introspection results for 30 seconds, the AS may receive fewer requests. However:

- The RS holds a copy of metadata for longer.
- Revocation at the AS may not be seen immediately by the RS.
- Cache logs/backups create additional data-exposure surfaces.
- If metadata contains PII, it is replicated across RS nodes.

**Balance privacy – revocation – availability** with finite TTLs, minimized metadata, caching only required fields, and defined revocation SLOs. Never use caching as an excuse to skip per-request authorization checks.

## 17. Privacy of cache keys and cached introspection responses

### 17.1. Never store raw bearer tokens as easily observable key names

Bad example:

```text
Redis key:
    introspection:opq_RAW_ACCESS_TOKEN_HERE
Redis value:
    {"active":true, "sub":"person@example.com", ...}
```

If Redis metadata, monitoring, or dumps are read, raw access tokens can be exposed directly.

A keyed-digest cache key model:

```text
cacheKey = HMAC_SHA256(
    secretKeyForCache,
    "introspection|" + trustedIssuerId + "|" +
    trustedRecipientId + "|" + rawAccessToken
)
```

The HMAC key must be protected, rotated per policy, and kept out of public logs. If the system guarantees correct tenant/context via cache namespaces, add appropriate partitioning to prevent one RS's cached result from being used for another RS.

### 17.2. Never share the same cached view across all RSs

If Tasks and Billing are permitted to receive **different metadata**, caching one full introspection JSON response by token **and serving it to every RS** can violate privacy policy.

Caches should be bound to:

- Trusted issuer / realm.
- Authenticated introspection caller/recipient policy.
- Token identity as a keyed digest.
- Token status/version, expiry, and revocation epoch when supported by the architecture.
- Recipient-appropriate metadata projection.
- Tenant partition if needed and sourced from trusted input.

### 17.3. Positive TTL and `exp`

Do not cache `active=true` beyond the token's safe deadline. Given token expiration `exp` and the revocation SLO, the effective TTL must stay within both limits.

```text
effectivePositiveTTL <= min(
    configuredPrivacyAndPerformanceTTL,
    remainingTokenLifetime,
    revocationStalenessBudget
)
```

This is a **design principle**, not a mandatory RFC formula. Even with invalidation events, race conditions/stale reads must be handled, and instant event delivery should not be assumed guaranteed.

### 17.4. Negative caching and privacy

Caching `active=false` results can reduce token-guessing load, yet attackers can send many fake tokens to inflate cardinality. Do not store raw random guesses indefinitely; bound size, TTL, and log access. Avoid response timing that unnecessarily reveals whether a token ID exists.

## 18. Logging and telemetry: where opaque tokens lose privacy most easily

An opaque token may contain no email, yet system logging often joins the token with:

```text
Authorization: Bearer opq_...
sub=employee-42
client_id=tasks-mobile
ip=203.0.113.20
route=/v1/tasks/sensitive
request_time=2026-12-05T03:00:00Z
```

Such a combination suffices to build a detailed activity history, while the raw token can also be abused if still valid.

### 18.1. Do not log raw credentials

Avoid storing:

- Raw `Authorization` headers.
- Raw access tokens, refresh tokens, token responses, or DPoP proofs containing sensitive data.
- Client secrets, private keys, or mTLS private-key material.
- URL paths/queries containing bearer credentials.
- Unnecessary full introspection responses.
- Raw session cookies and refresh-token family secrets.

### 18.2. Log only operational fields

Example:

```json
{
  "timestamp": "2026-12-05T03:00:00Z",
  "request_id": "req-93",
  "service": "tasks-api",
  "route_template": "/v1/tasks/{taskId}",
  "auth_decision": "DENY_INSUFFICIENT_SCOPE",
  "issuer_partition": "auth-main",
  "client_category": "mobile",
  "token_fingerprint": "hmac-demo-fingerprint",
  "audience_match": true
}
```

Even `token_fingerprint` and `issuer_partition` still require access controls and retention limits; do not place them on public metric labels or mix across environments unnecessarily.

### 18.3. HMAC fingerprints for controlled investigation

```text
fingerprint = HMAC_SHA256(
    forensicKey,
    token_kind + "|" + issuer_partition + "|" + raw_token
)
```

HMAC enables linking events per token within authorized scope without logging raw tokens. However:

- A stable fingerprint **is still a linkable identifier**.
- A leaked key or flawed oracle design weakens protection.
- Do not use fingerprints in place of authentication.
- Do not unify fingerprints across multiple vendors/services if boundaries should remain intact.
- Apply dedicated retention and access policies to forensic datasets.

### 18.4. Metrics should aggregate rather than track per user

Useful metrics:

```text
introspection_requests_total{service, outcome}
introspection_latency_seconds{service}
token_validation_failures_total{reason_class}
refresh_reuse_detected_total{client_category}
revocation_propagation_seconds{region}
```

Do not put raw tokens, emails, subject IDs, full IPs, or session IDs into high-cardinality labels. Pair aggregate metrics with **protected audits** holding the minimum detail required for investigations.

## 19. Front channel, URLs, and browser privacy

Do not place bearer access tokens/refresh tokens in:

```text
?access_token=...
/sessions/<token>
#access_token=...
```

- **Path/query** can enter proxy/CDN/server logs, browser history, Referer depending on policy, analytics, and copied links.
- **Fragments** do not travel in normal HTTP request-targets and are not sent in Referer, yet JavaScript, extensions, history, copy/share, and client analytics can read them.
- HTTPS does not stop endpoints/TLS terminators from seeing request URLs; `Referrer-Policy` reduces only one leak vector.

### 19.1. Authorization Code + PKCE

Prefer Authorization Code + PKCE according to Client profile. Callbacks can carry a **short-lived authorization code** and `state`, rather than returning access tokens directly in URLs. AS and Client must verify `state`, PKCE, redirect URI, and appropriate issuer/session bindings.

Authorization codes still require protection, yet have different properties from Bearer access tokens; do not equate the two credential types.

### 19.2. BFF and browser cookies

A Backend-for-Frontend architecture can keep access/refresh tokens **server-side**, with the browser using a session cookie having `HttpOnly`, `Secure`, `SameSite`, and proper CSRF protection.

BFF reduces token presence in JavaScript/browser URLs, but **does not eliminate XSS or the ability to make requests on the user's session**. Tokens can still leak via BFF logs, storage, and backend compromise if unprotected.

### 19.3. Third-party analytics on callbacks

Do not send `location.href` containing codes/tokens/session state to analytics or error vendors. Callback pages should be minimal and designed to avoid accidentally collecting credentials before cleaning the URL.

## 20. OAuth Clients and refresh token privacy

A refresh token can be tied to an authorization grant, a Client, and a user/session/device. It is a more sensitive credential than an access token in terms of **ability to obtain new tokens**, so it requires careful protection:

- Proper Client type (public/confidential) and Client authentication.
- Refresh rotation or sender constraint per RFC 9700 requirements applicable to public clients.
- Absolute lifetime, idle timeout, and revocation.
- Storage in appropriate protected client/server storage.
- Never sent in URLs, logs, crash reports, or analytics.
- Never passed to an RS like an access token.
- Never use refresh-token family IDs as public tracking identifiers.

### 20.1. Family metadata can also leak privacy

An internal record like:

```yaml
family_id: fam-42
subject_id: employee-42
client_id: tasks-mobile
device_label: personal-phone
last_used_at: 1893455700
revoked_at: null
```

aids rotation/revocation but can also reveal device and user history. Avoid returning full family metadata in introspection or logs. Device label/IP fields should not be collected if not needed by operational policy.

### 20.2. Reuse detection does not automatically mean an attacker

A consumed refresh token being re-presented may be caused by an attacker or by **HTTP retries/lost responses/concurrency bugs**. Investigation events should carry result codes and reliable evidence, rather than automatically writing "user was hacked" into a personal profile solely from a reuse event.

## 21. Sender constraints: increasing token protection while potentially creating identifiers

DPoP (RFC 9449) and mTLS-bound tokens (RFC 8705) help curb abuse when an attacker obtains only the token string without **the corresponding private key/certificate**. However, they also generate metadata requiring privacy governance.

### 21.1. DPoP key thumbprint

DPoP proofs use keys and can bind to tokens via `cnf.jkt`. If a Client uses the same DPoP key long-term across many resources/contexts, the key thumbprint can act as **a linkability signal**.

Design choices:

- Define key scope and lifecycle per Client/instance/session appropriately.
- Do not use a key thumbprint as a universal user ID across all analytics.
- Minimize logging of full proofs/JWKs/`jti`; keep only metadata needed for replay checking.
- Evaluate key rotation's impact on sessions/refresh tokens and UX.

### 21.2. mTLS client certificate

Certificate subject/serial/thumbprint can link workloads and sometimes organizations. Do not put detailed certificate identities into every application log if only sender-binding verification is needed. RS/AS must still verify certificate binding in the proper trust context.

### 21.3. Proof-of-possession is not anonymity

DPoP/mTLS answers whether **the presenter holds the bound key**, not whether **that presenter can be linked to the same person across multiple accesses**.

## 22. Tenant boundaries and cross-organization data-joining risks

A multi-tenant system may have:

```text
tenant-A:
  user principal 42
  Tasks RS A
  Client A

tenant-B:
  user principal 42
  Billing RS B
  Client B
```

If `user_id=42` values collide, they must **not** be treated as the same principal. Issuer/tenant/recipient namespaces and object-level authorization checks are required.

### 22.1. Per-tenant metadata projection

The AS must verify which tenants an introspection caller is allowed to see tokens for. An RS in tenant A must not receive `username`, grant details, or resource history of tenant B without authorization.

### 22.2. Preventing cache mix-ups

A cache key lacking issuer/tenant/recipient can cause tenant A's metadata to be served for a tenant B token/RS. That is simultaneously a **security bug and a privacy incident**.

### 22.3. Multi-tenant admin queries and reports

An admin in tenant A may be permitted to revoke user A's family, yet not inspect any tenant B metadata. Management APIs require **object-level authorization** on the target and audit scope; session lists must not expose another organization's PII.

## 23. Retention, deletion, and privacy in the token lifecycle

An AS may need token/family state to verify active tokens, detect replay, revoke, and support auditing. **Not all data needs to be kept for the same duration**.

| Data | Purpose | Design retention direction |
|---|---|---|
| Active token state | Introspection/authorization. | Keep while needed for verification, expire then apply cleanup policy. |
| Revoked/consumed token marker | Prevent token resurrection or reuse. | Keep long enough to cover lifetime/recovery window per policy. |
| Refresh family/grant state | Rotation, revocation, sessions. | Per grant lifetime + audit/recovery needs. |
| Positive introspection cache | Reduce latency/network calls. | Short TTL per `exp` and revocation SLO. |
| Negative cache | Protect AS from junk tokens. | Bounded TTL/cardinality; do not store raw tokens. |
| Security audit | Investigation, proving actions. | Retention per risk, contracts, and applicable regulations. |
| Application analytics | Experience operations. | Aggregate/minimize, do not retain token metadata unnecessarily. |
| Raw HTTP traces | Controlled incident debugging. | Avoid raw credentials; short-term and strict RBAC if truly mandatory. |

### 23.1. Why not delete all revoked markers immediately?

Suppose family `F` was revoked, yet a pre-revocation backup is restored. Without a reliable revocation epoch/log, blocked tokens could **become active again**. Keeping some minimal technical state may be necessary to **prevent replay and protect users**.

The solution is **separating minimal data needed for integrity/security** from unnecessary profiles/analytics/PII. Do not use "audit needs" as an excuse to keep all raw tokens and metadata forever.

### 23.2. User data deletion requests

A personal data request requires examining data types, processing bases, audit/log retention obligations, and applicable law. No universal `DELETE token` action alone satisfies every data deletion requirement.

A workflow may include:

1. Identifying the relevant user/tenant/issuer via an authorized system.
2. Revoking active sessions/grants when appropriate.
3. Deleting/anonymizing profiles or metadata no longer needed per policy.
4. Retaining **minimum security tombstones/audits** when validly grounded and time-bounded.
5. Handling replicas, caches, analytics/vendor datasets, and backups per procedure and practical constraints.
6. Recording completed steps and any unverifiable limitations.

This is an **architectural/data-governance recommendation**, not a legal conclusion automatically applicable everywhere. Coordinate with privacy/legal teams per organizational laws and obligations.

### 23.3. Expired tokens do not mean metadata vanishes automatically

`exp` governs only token validity per profile. It **does not** automatically erase access logs, token store backups, APM traces, or archived audits containing subject IDs. Retention must be separately designed, configured, and verified.

## 24. Privacy during token revocation and session monitoring

To handle lost devices or incidents, admins often want to know **which devices/sessions are active**. Session management pages can improve security, yet are also a sensitive source of behavioral data.

### 24.1. What should a session page display?

| Appropriate to display per permissions | Restrict or reconsider |
|---|---|
| App/Client, session status, recent usage at needed granularity. | Raw access/refresh tokens. |
| User-chosen device label or generic description. | Persistent cross-app device identifiers. |
| Tenant scope and "revoke session" action. | Session info from other tenants. |
| Issuance/expiration/revocation times. | Unnecessary precise location history. |
| Authorized administrative session ID. | Token family internals, security secrets, or sensitive telemetry. |

### 24.2. Admin revocation must be access-controlled

Admin APIs require strong authentication, RBAC/ABAC on the **target**, tenant/issuer binding, step-up or approval for broad actions, and audits that do not expose credentials. An admin role does not automatically grant visibility into everyone's service-browsing history.

### 24.3. Revocation and privacy incidents

When an access token leaks, actions can include:

- Revoking the appropriate token or family/grant.
- Verifying authoritative AS commit.
- Measuring when fresh RS introspection returns `active=false`.
- Monitoring RS caches/invalidation to know the window in which the token may still be accepted.
- Investigating accessed data using authorized audits.
- Deleting/restricting leaked metadata in logs/vendors per procedure.

Never guarantee "once revoked, nobody ever read the data"; token theft can have impact prior to revocation.

## 25. Privacy vs. availability: introspection failures must be handled properly

An opaque token system relying on AS introspection can face timeouts, HTTP 5xx, TLS errors, or RS credential authentication failures.

### 25.1. Distinguishing states

| Result | Meaning | What the RS should do |
|---|---|---|
| HTTP 200, `{"active":false}` | AS does not confirm the token is active for the caller. | Reject token; do not disclose detailed reasons. |
| HTTP 200, `active=true` and valid metadata | Evidence the token is active per AS/trust contract. | Check audience/scope/expiry/object policy. |
| HTTP 401 from AS due to bad RS introspection credentials | RS was not properly authenticated by AS. | Do not conclude token is inactive; fail closed unless valid cache exists. |
| AS timeout/5xx/TLS failure | Unable to verify token. | Fail closed, return appropriate service error; do not emit false metadata. |
| Malformed response / `active` as string | Untrusted response. | Fail closed and log internal contract error. |

### 25.2. Do not create privacy leaks in error messages

If an RS returns "Token for email X was revoked by admin due to device Y," the response can leak metadata to any bearer presenter, including attackers. Normally return only an appropriate error (`invalid_token` or equivalent per RFC 6750) and keep detailed reasons in protected audits.

### 25.3. Do not log raw tokens during AS outages

During an outage, developers may enable full request/response debug tracing to investigate. That is when credentials are easiest to leak accidentally. Keep **redaction always on** and controlled sampling free of raw tokens even during high-severity incidents.

## 26. Privacy vs. security: token lifecycle and activity records

A token lifecycle model:

```mermaid
stateDiagram-v2
    [*] --> ISSUED
    ISSUED --> ACTIVE: Token bắt đầu hợp lệ
    ACTIVE --> EXPIRED: Đến thời hạn
    ACTIVE --> REVOKED: Admin / user / policy thu hồi
    ISSUED --> REVOKED: Thu hồi trước khi sử dụng
    EXPIRED --> RETENTION_REVIEW: Xét dọn metadata
    REVOKED --> RETENTION_REVIEW: Giữ tombstone tối thiểu theo policy
    RETENTION_REVIEW --> PURGED: Dọn dữ liệu đủ điều kiện
    PURGED --> [*]
```

This is an **illustrative model**; not every AS has these exact states. Key takeaways:

1. **Token authorization state** (active/revoked/expired) differs from **data retention state**.
2. Tombstones may need to be kept long enough to prevent token resurrection, without keeping all PII.
3. Data viewing/deletion operations require access control and auditing.
4. You must identify which systems hold copies: AS DB, Redis, RS caches, SIEM, analytics, backups, vendor services.

### 26.1. Privacy-preserving revocation logs

A log can contain `family_id`, `revoked_at`, `reason_code`, `operation_id`, and tenant partition instead of raw tokens or usernames. Even then, internal IDs remain linkable identifiers; continue restricting access.

### 26.2. Never use refresh family IDs as advertising identifiers

Family IDs serve rotation/revocation. Sending them to cross-app analytics turns them into long-term tracking codes, defeating metadata minimization. Block off-purpose reuse paths.

## 27. Case study A: Tasks API needs authorization, not email

### 27.1. Context

An enterprise platform has a Tasks API. Clients use opaque tokens:

```text
Client: tasks-web
AS: https://auth.example.com
RS: https://tasks-api.example.com
Scope: tasks:read
Object: task-88
```

Currently, the AS returns `sub=employee-42`, `username=person@example.com`, `department=Finance`, `device_label=Personal Phone` to all RSs.

### 27.2. Privacy issue

Tasks RS only needs a stable principal ID sufficient to check task ownership. Email/department/device can end up in request traces, data warehouses, or read by support; they are unnecessary for deciding access to `task-88`.

### 27.3. Improved design

- AS authenticates introspection caller `tasks-rs`.
- AS confirms the token matches the Tasks audience.
- Response returns only `active`, issuer/trust context, pairwise `sub`, `aud`, `scope`, `exp`.
- Tasks RS checks ownership via pseudonym mapping or a trusted access-control service.
- RS logs `request_id`, route template, and decision, not raw responses/tokens.
- If the UI needs a name, call a separate authorized profile API rather than asking introspection to supply profiles.

### 27.4. Trade-offs

Pseudonym mappings must be maintained, and authorized support/audit tracing must be ensured. Data minimization must not cause incorrect task ownership checks or prevent security incident investigations.

## 28. Case study B: a multi-audience token lets two RSs link users

### 28.1. Context

A Client holds an opaque token T usable at both Tasks and Billing:

```json
{
  "active": true,
  "sub": "global-user-42",
  "aud": [
    "https://tasks-api.example.com",
    "https://billing-api.example.com"
  ],
  "scope": "tasks:read billing:read",
  "exp": 1893456000
}
```

Both RSs write `sub` and token fingerprints into a shared data warehouse.

### 28.2. Risks

- Two processing teams can join activity histories via global `sub`.
- If logging captures raw tokens, there is bearer-theft risk.
- If token T leaks, an attacker can use it at **both audiences** within scope.
- Billing can see the user holds Tasks privileges unnecessarily.

### 28.3. Improvement options

- Consider separate per-resource/audience access tokens using `resource` indicators (RFC 8707) or an equivalent architecture.
- AS returns metadata only to truly authorized RSs.
- Use per-resource pairwise `sub` if business logic permits.
- Do not merge token fingerprints across RSs purely for analytics.
- Minimal scopes and RBAC/ABAC on every object.
- Audits still retain controlled correlation inside the AS/security domain when needed for incident response.

### 28.4. Avoid absolutism

An organization may genuinely need identity linkage between Tasks and Billing for invoicing or regulatory reporting. In that case, ensure **explicit purpose, narrow access permissions, and data governance**, rather than assuming cross-resource linkage is always forbidden.

## 29. Case study C: introspection logs become service-usage histories

### 29.1. Context

The AS logs every introspection request:

```json
{
  "time": "2026-12-05T03:00:00Z",
  "subject": "employee-42",
  "resource_server": "health-records-api",
  "token_id": "tok-1234",
  "caller_ip": "203.0.113.10",
  "result": "active"
}
```

The AS **kept email out of the token**, yet logs reveal who checked a token at a sensitive service and when.

### 29.2. Risks

Insiders with SIEM access can infer habits or visits to sensitive services; vendor logs may retain data long-term. `active` is authorization metadata, not permission to profile personal habits.

### 29.3. Improvements

- Use aggregate metrics for routine operations rather than per-subject histories.
- Record detailed security audits only when needed, for valid purposes, with RBAC and retention.
- Pseudonymize identifiers in logs and keep mappings inside a restricted security domain.
- Separate operational log viewing permissions from approval-gated forensic access.
- Avoid raw access tokens and full introspection payloads.
- Evaluate retention periods against risk, contracts, regulations, and incident-response needs.

### 29.4. Conclusion

**Not seeing claims inside a token does not mean no user metadata is generated outside the token.** Introspection and observability systems can become personal-data concentrators without policy controls.

## 30. Case study D: RS cache leak exposes multi-tenant PII

### 30.1. Context

An RS uses a Redis cache:

```text
key = sha256(raw_token)
value = full_introspection_response
```

The response includes `email`, `tenant`, `scope`, `device_name`. Redis is shared across multiple applications and keys do not include authenticated RS identity.

### 30.2. Hazards

- Out-of-scope applications can read another RS's metadata.
- Dumped cache keys/values can form a database linking token fingerprints ↔ PII.
- The same token introspected by different callers receives a shared response, causing **oversharing**.
- If cache TTL is too long or invalidation fails, the RS may accept revoked tokens.

### 30.3. Improvements

- Keyed HMAC digests with proper issuer/recipient/policy namespaces.
- Minimal metadata projection for the exact RS.
- Access control/network isolation for Redis, proper encryption/transport.
- TTL bounded by token `exp`, revocation SLO, and privacy retention.
- Never write Redis keys/values in debug logs.
- Test cross-tenant/cross-RS cache isolation and stale revocation races.

### 30.4. Limitations

An HMAC key does not replace Redis read permissions. An operator with full Redis access can still read cached metadata; **least privilege, encryption/storage policy, and value minimization** remain necessary.

## 31. STRIDE/LINDDUN modeling for privacy issues

STRIDE helps examine security threats, while LINDDUN is a framework commonly used to analyze privacy threats. Do not treat framework names as proof a system is safe; the goal is asking the right questions.

| Issue | Example in OAuth opaque tokens | Boundary/control |
|---|---|---|
| **Linkability** | Same `sub` or token fingerprint connects Tasks and Billing. | Pairwise IDs, per-audience token separation, log aggregation policies. |
| **Identifiability** | Introspection returns unnecessary email, device, IP. | Selective disclosure, pseudonymization, caller ACL. |
| **Non-repudiation / over-retention** | Detailed audits permanently retain personal activities. | Purpose/retention rules, access controls; balance accountability. |
| **Detectability** | Unauthorized RS probes token existence via timing/metadata. | Caller authentication, rate limits, reduce token-existence oracles. |
| **Information disclosure** | Raw tokens/PII appear in logs or analytics. | Redaction, encrypted storage, least privilege. |
| **Unawareness** | Users do not know token metadata is retained for behavioral analytics. | Appropriate transparency and data governance. |
| **Non-compliance risk** | Long data retention, uncontrolled vendor sharing. | Review laws/contracts, data inventory, and privacy reviews. |
| **Spoofing/token theft** | Attacker uses leaked Bearer token. | Sender constraint, TLS, scope/audience, revocation. |
| **Tampering** | Modifying introspection cache to alter `sub`/`aud`. | Trusted AS, integrity, CAS/version, cache isolation. |
| **Denial of service** | Introspection overload forcing fail-open. | Rate limits, HA, fail closed with bounded valid cache. |

A privacy risk register should record **actor, asset, data recipient, legal/business purpose, control, owner, and residual risk** rather than listing "opaque token" as a complete control.

## 32. Designing systems on privacy-by-default principles

### 32.1. Token issuance

- Unpredictable opaque values, no embedded email/PII.
- Scope/audience restricted per Client/resource.
- Short risk-appropriate access token lifetimes; refresh tokens protected by rotation/sender constraint, absolute/idle expiry.
- Do not allow Clients to request privileges beyond grant or unregistered audiences.
- Avoid global `sub` if pairwise IDs are feasible without breaking business needs.

### 32.2. Introspection

- AS authenticates/authorizes **each RS caller**.
- Configure metadata projection per recipient/resource.
- Do not return full profiles, device lists, or cross-audience grants if unnecessary.
- For inactive tokens or unauthorized callers, avoid leaking token-existence/user details.
- Responses are treated by the RS as security-sensitive data, never automatically exported to analytics.

### 32.3. Resource Server

- Check active, trusted issuer, audience, scope, expiration, token type, and object/tenant rights.
- Limit cache duration and visibility.
- Do not allow Clients to spoof `X-Verified-Subject` or introspection results.
- Do not log raw tokens, headers, full URL queries, or excessive metadata.
- Do not treat `active=true` as proof the bearer presenter is the legitimate user.

### 32.4. Operations

- Role-based access for logs, token store, forensic search, and admin UI.
- Separate retention for logs, tombstones, active state, analytics, and backups.
- Secret/key management, auditing of data viewing rights.
- Aggregate metrics dashboards; forensic datasets gated by incident/need.
- Vendor due diligence, transferred data, corresponding contracts and processing policies.

### 32.5. Incident response

- Revoke appropriately scoped tokens/families/grants.
- Check RS/AS cache lag and end-to-end revocation SLO.
- Restrict access to records containing leaked tokens/PII.
- Delete/sanitize data where possible; handle notifications/obligations per applicable law.
- Verify real API impact; never assert "no data was read" without basis.

## 33. Pseudocode: introspection and per-caller metadata projection

An illustrative architecture may use:

```text
function introspect(token, authenticatedCaller):
    if not authenticatedCaller.canUseIntrospectionEndpoint:
        return HTTP_401_OR_403

    record = authoritativeLookupSecureDigest(token)

    if record unavailable due infrastructure failure:
        return DEPENDENCY_ERROR  // Không tự coi active=false

    if record missing or inactive or expired or revoked:
        return { "active": false }

    if not authorizedForTokenAudience(
        authenticatedCaller,
        record.issuer,
        record.audiences,
        record.tenant
    ):
        return { "active": false }  // hoặc policy hạn chế disclosure

    view = projectMinimalMetadata(
        record,
        authenticatedCaller.recipientPolicy
    )

    return {
        "active": true,
        "iss": view.issuerIfRequired,
        "sub": view.pairwiseSubjectIfRequired,
        "aud": view.allowedAudience,
        "scope": view.allowedScope,
        "exp": view.expiry
    }
```

This is **pseudocode**, not a ready-made standard endpoint or response builder. Which fields must be included in the response must match RFC 7662, the contract, token type, and RS validation requirements. Do not actually emit keys with `undefined` values; the pseudocode simply represents projection choices.

### 33.1. Do not disclose metadata based solely on caller-supplied audience

If an RS self-declares `aud=billing-api`, the AS must still authenticate the RS's identity and cross-check audience against registration/actual rights. Self-declared input creates no authorization.

### 33.2. Do not hide required fields just to achieve "less data" at any cost

If Tasks RS needs a subject pseudonym to check ownership, reliable data/mapping must be provided. Privacy-safe design must never turn `if no sub then allow` into a fail-open bug.

## 34. Opaque token privacy test matrix

| # | Scenario | Expectation |
|---|---|---|
| 1 | Someone sees only opaque token T without AS privileges. | Cannot extract email, subject, or scope directly from token string. |
| 2 | Opaque token contains embedded plain email/tenant ID. | Security/privacy review fails; token value design must be fixed. |
| 3 | Token has low entropy or sequential ID. | Tests flag guessing and correlation risks. |
| 4 | JWS JWT has `email` in payload. | Review recognizes readable claims; does not treat signature as encryption. |
| 5 | JWE without decryption key. | Payload unreadable when encryption/key management are sound. |
| 6 | Bearer opaque token leaked. | Still an abusable credential; incident policy applies. |
| 7 | Tasks RS introspects token with aud=Tasks. | Receives only permitted Tasks metadata. |
| 8 | Tasks RS introspects token with aud=Billing. | Does not receive Billing profile; token existence metadata restricted. |
| 9 | Unauthenticated RS calls introspection. | AS denies endpoint access. |
| 10 | Valid RS credential lacking tenant permission. | AS does not disclose another tenant's metadata. |
| 11 | Introspection request contains non-existent token. | Minimal `active=false` per policy, no user disclosure. |
| 12 | Expired/revoked token. | Does not return detailed profile of inactive token. |
| 13 | AS introspection timeout. | RS fails closed; does not assume verified `active=false`. |
| 14 | Introspection returns `active="true"` as a string. | RS rejects malformed schema. |
| 15 | RS sees `active=true` with wrong aud. | RS rejects; privacy does not replace audience validation. |
| 16 | RS sees right aud but missing scope. | Rejects unauthorized operation. |
| 17 | RS has right scope but subject does not own object. | Object/tenant authorization rejects. |
| 18 | Introspection response contains unnecessary `username`. | Metadata minimization check detects and removes it. |
| 19 | Tasks and Billing receive shared global `sub` unnecessarily. | Review assesses linkability and applies pairwise when reasonable. |
| 20 | Pairwise subject IDs for same user across two recipients. | Different IDs per policy yet stable AS mapping. |
| 21 | Pairwise `sub` fails to map to right ownership. | Access control never admits wrong user; tests catch design bug. |
| 22 | Multi-aud token used at two RSs. | Does not accidentally share full metadata views/forensic fingerprints. |
| 23 | Access token value reused within one RS. | System recognizes linkability risk despite token opacity. |
| 24 | DPoP key thumbprint appears across many apps. | Review evaluates cross-app linkability/retention. |
| 25 | mTLS identity logged in full in APM. | Redact/limit per purpose and permissions. |
| 26 | API Gateway logs `Authorization` header. | Redaction test fails if raw token remains in logs. |
| 27 | Client puts access token in URL query. | Security tests block/alert without storing raw token. |
| 28 | Callback analytics sends `code`/`state`/access token. | Sensitive data must not be sent to vendors without need. |
| 29 | RS cache key is raw token. | Tests/review catch and switch to protected digest. |
| 30 | Tasks cached response returned to Billing. | Recipient/issuer/tenant isolation prevents metadata mix-up. |
| 31 | Cache positive TTL exceeds `exp`. | Rejects tokens past expiration. |
| 32 | AS revokes, RS cache still active. | Measures propagation, stays within revocation SLO. |
| 33 | Stale cache write overwrites revoked tombstone. | Versioning/CAS/invalidation prevents resurrection of old state. |
| 34 | Redis dump accessed unauthorizedly. | No raw bearer token in keys; minimal metadata projection. |
| 35 | Negative cache holds 1 million random tokens. | Bounded cardinality/TTL avoids DoS and over-retention. |
| 36 | SIEM logs retain subject/email and sensitive routes for years. | Retention/access minimization review flags risk. |
| 37 | Metric labels contain raw token or per-user `sub`. | Linter/telemetry policy tests reject. |
| 38 | HMAC fingerprint used across all tenants. | Review evaluates linkage; partition by domain when appropriate. |
| 39 | Unkeyed email hash used as anonymous ID. | Privacy analysis tests flag dictionary/linkability risk. |
| 40 | User requests revoking all sessions. | AS commits revocation; RS rejects within SLO, no token resurrection. |
| 41 | Tenant A admin views tenant B session metadata. | Object-level authorization denies. |
| 42 | Admin uses endpoint checking only role, not target. | BOLA test fails; target binding mandated. |
| 43 | Refresh family state contains sensitive device label. | Do not expose via introspection or logs unnecessarily. |
| 44 | Client Credentials token has service identity. | Do not confuse service principal with user subject. |
| 45 | Pre-revocation backup restored. | Revocation log/epoch prevents token resurrection. |
| 46 | Token expired yet APM still retains raw header. | Retention/redaction remediation; do not assume exp deleted logs. |
| 47 | Analytics vendor receives full introspection JSON. | Data minimization/privacy review blocks. |
| 48 | AS introspection audit logs every user/resource detail. | Review purpose, RBAC, retention, aggregate metrics. |
| 49 | Compromised introspection caller probes token metadata. | Authorization/rate limits, restricted disclosure. |
| 50 | DPoP token leaked without sender key. | Token use blocked by proper proof binding. |
| 51 | Attacker has both token and private key. | Do not treat sender constraint as sufficient; revocation/monitoring still needed. |
| 52 | Security incident requires tracing user from pseudonym. | De-pseudonymization workflow requires approval/least privilege, no public mapping. |
| 53 | User deletion request reaches AS/RS/vendor stores. | Data inventory, retention exceptions, and completion audit per policy. |
| 54 | RS introspection outage, staff enables full debug. | Redaction remains active, no raw credential logging. |
| 55 | API responses reveal "user X was revoked." | Public errors do not expose excessive identity/reasons. |
| 56 | Multi-region cache invalidation lags. | Revocation SLO measured; metadata not used stale beyond bounds. |
| 57 | Shared gateway reads token then forwards verified header. | Strip client headers, enforce backend trust boundary, minimal logs. |
| 58 | Tasks token sent to Billing. | Billing rejects out-of-audience token; no Tasks metadata leak. |
| 59 | Synthetic canary in tracing pipeline. | No raw tokens or secrets remain in collectors/exports. |
| 60 | End-to-end synthetic lifecycle issue → introspect → revoke → purge. | Security state accurate, minimal audit, retention enforced. |

### 34.1. Testing real metadata projection

```text
Given:
    Token T active=true
    issuer=AS-1
    subject=internal-user-42
    aud=[tasks-api]
    scope=tasks:read

When:
    Authenticated Tasks RS introspects T

Then:
    active=true
    aud includes tasks-api
    scope sufficient for requested operation
    sub is Tasks pseudonym (if contract uses it)
    no username/email/device/history outside approved fields

When:
    Authenticated Billing RS introspects T

Then:
    no Tasks-only personal metadata is disclosed
    Billing RS cannot authorize T for billing-api
```

### 34.2. Testing log leakage

Create a **synthetic token** with no real privileges and send it through APIs, gateways, error paths, and introspection; scan authorized observation points:

```text
CANARY_OPAQUE_TOKEN_PRIVACY_TEST_ONLY_01
```

Tests must distinguish **raw tokens not being stored** from **permitted internal fingerprints**. Never use production tokens for canaries or push raw credentials into CI artifacts.

## 35. Pre-deployment privacy review checklist

1. Is the token value genuinely opaque to recipients and free of predictable embedded info?
2. If JWT, are claims readable from the JWS payload; are there unnecessary sensitive fields?
3. Which actors can read **raw access/refresh tokens** across Client, gateway, proxy, RS, AS, and logs?
4. Is the token usable at multiple resources/audiences? Does that increase linkability/blast radius?
5. Which RSs need `sub`, `client_id`, `scope`, `aud`, `exp` for authorization?
6. Are **username/email/device/location** being over-returned by AS in introspection?
7. Does AS authenticate/authorize introspection callers on the right issuer/tenant/audience?
8. Do inactive/unknown/cross-tenant tokens leak user metadata via responses or timing?
9. Can properly scoped pairwise subject IDs be used without breaking business authorization?
10. Is a global identifier being shared across multiple RSs or vendor analytics unnecessarily?
11. Do HMAC fingerprints have managed namespaces/keys and separate retention?
12. Do RS caches enforce per-recipient metadata projection and complete key context?
13. Do cache TTLs respect `exp`, revocation SLOs, and data minimization?
14. Are caches, backups, and logs access-controlled and free of raw bearer tokens?
15. Does AS store full per-user introspection history? Why, who views it, and for how long?
16. Do Clients put tokens in URLs, fragments, deep links, or third-party analytics?
17. Do browser SPA/BFF/native apps protect tokens appropriately for their Client profile?
18. Do refresh rotation/reuse detection/sender binding preserve session/device metadata privacy?
19. Do DPoP/mTLS key identifiers live long-term and enable cross-app linkage?
20. Do multi-tenant caches/audits/admin APIs prevent one tenant's metadata from leaking to another?
21. Is there a token/family/grant revocation procedure and measurement of actual RS rejection?
22. During introspection outages, does the system fail closed without logging credentials under debug mode?
23. Do retention/deletion workflows distinguish security tombstones from optional analytics data?
24. Has there been a privacy/legal review covering personal data and third-party processors under applicable law?
25. Are there tests for cross-RS selective disclosure, synthetic log canaries, and replay/revocation/cache races?

## 36. Common misconceptions

| Misconception | Correct understanding |
|---|---|
| "An opaque token is an encrypted token." | Opaque only means recipients cannot interpret it themselves; internal representation depends on AS. |
| "Opaque tokens are always anonymous data." | Tokens, `sub`, IPs, and metadata can link to users. |
| "No email in the token means no PII remains." | Pseudonyms, logs, and metadata can still be personal data depending on context. |
| "A leaked opaque token is unusable because claims cannot be read." | A leaked Bearer credential can still be presented at an RS. |
| "A signed JWT is a confidential JWT." | JWS signatures do not encrypt payloads; claims are usually readable. |
| "Just return all introspection metadata to the RS." | Caller authorization and per-recipient data minimization are needed. |
| "`active=true` is enough for every API." | RS must check issuer, aud, scope, exp, sender proof, and object/tenant authorization. |
| "AS has no data about user behavior since it sees only opaque tokens." | AS holds token mappings and can observe introspection traffic by caller/time. |
| "Using pairwise `sub` makes activity completely unlinkable." | IP, client ID, token fingerprint, key thumbprint, and business data can still correlate. |
| "Rotating tokens frequently makes users completely anonymous." | Rotation narrows the token-equality window; it does not erase other identifiers. |
| "Hashing an email is anonymization." | Plain hashes can be guessed/reversed and remain linkable. |
| "Not logging raw tokens while logging HMAC fingerprints forever is private." | Fingerprints remain identifiers; retention, access rights, and purpose are needed. |
| "Longer caching protects privacy better because of fewer introspections." | RS retains metadata longer and learns revocations slower; balance SLOs. |
| "Once a token reaches `exp`, logs delete themselves." | Expiration does not govern log/backup retention. |
| "Sender constraints prevent all tracking." | Key/cert identities can be stable identifiers; proof-of-possession is not anonymity. |
| "RS failing open during an AS outage improves UX without affecting privacy." | Attackers holding tokens can access data; must fail closed. |
| "Deleting all revoked state immediately is best for privacy." | Can resurrect/replay tokens after restore; retain minimal tombstones per policy. |
| "OAuth scope means the user consented to every form of data processing." | Scope is a grant/authorization signal; legal basis, purpose, and transparency require separate review. |

## 37. Self-check questions

**1.** Why do opaque access tokens reduce disclosure compared to typical signed JWT access tokens?  
**Answer:** Parties viewing an opaque string usually cannot read claims directly. JWS JWTs typically have readable Base64URL payloads even though signatures protect integrity; unnecessary PII should not be embedded.

**2.** Someone reads an opaque Bearer access token and cannot understand its content. Can the token be abused?  
**Answer:** Yes. If the token is still active, matches the audience/scope, and lacks sender binding requiring an extra key, the holder can try calling the RS.

**3.** There is `sub=user-42` without an email. Can the data be called completely anonymous?  
**Answer:** No. A stable `sub` can correlate activity and the AS holds the user mapping; there are also IP, Client ID, and business records.

**4.** Why should Tasks RS not receive `username` and device metadata from introspection if unnecessary?  
**Answer:** Because it causes oversharing and increases PII being cached/logged/exposed. RS only needs metadata for security/authorization decisions and defined business logic.

**5.** If `aud` is omitted to shorten the response, is the RS safe?  
**Answer:** Not automatically. The RS must verify audience via an authoritative source/equivalent contract; lacking evidence, fail closed rather than guessing the token works everywhere.

**6.** What does a pairwise subject ID help with, and what does it not help with?  
**Answer:** Reduces correlation based on the same `sub` across recipients; does not eliminate linkability via tokens, IPs, Client IDs, key thumbprints, or business records.

**7.** The same opaque token T is presented 20 times to Tasks RS. Can the RS link those requests?  
**Answer:** Yes. Token equality is an identifier within its lifetime, even when RS does not read claims directly.

**8.** What privacy risk can AS introspection increase?  
**Answer:** Centralizing data about timestamps, calling RS, and token/grant, which can create access histories if logged in too much detail or kept too long.

**9.** Why must introspection callers be authenticated and authorized?  
**Answer:** So unauthorized RSs/Clients cannot query metadata of other places' tokens; reduces token-existence oracles and cross-resource information disclosure.

**10.** Does an RS caching introspection metadata for 1 hour necessarily protect privacy better than 10 seconds?  
**Answer:** No. Fewer queries reach the AS, yet metadata stays at the RS longer, revocation lag grows, and retention/exposure increase. Policies must rest on `exp`, SLOs, and data minimization.

**11.** An HMAC token fingerprint is not a raw token. Does it need protection?  
**Answer:** Yes. It can link requests/sessions and is considered a security-sensitive identifier depending on context; key management, access control, and retention are required.

**12.** Should refresh token family IDs be included in every RS introspection response for easy lookup?  
**Answer:** Usually no. Family IDs serve AS rotation/revocation; RSs only need them with a specific purpose/contract and proper permissions.

**13.** Can a DPoP key thumbprint cause correlation?  
**Answer:** Yes if a stable key is reused across many resources; sender binding improves security but does not automatically bring unlinkability.

**14.** A tenant A admin queries introspection/management to view tenant B user metadata. What rules are required?  
**Answer:** Caller/object-level authorization by issuer/tenant/target and disclosing only authorized metadata; never check just a generic admin role.

**15.** Once token `exp` has passed, is all data about the token automatically deleted from SIEM/backups?  
**Answer:** No. Expiration affects only token validity; logs/backups/analytics need separate retention/deletion lifecycles.

**16.** Why not delete all revoked/consumed token markers immediately when a user requests data cleanup?  
**Answer:** Minimal markers may be needed to prevent replay/token resurrection, especially upon backup restore, under valid retention periods and grounds; accompanying PII can be reduced.

**17.** The AS stops responding to introspection due to a timeout. How should the RS handle this?  
**Answer:** Do not conclude the token is inactive or active; use a valid unexpired cache if permitted by policy, or fail closed with an appropriate service error.

**18.** Does `scope=tasks:read` allow a user to read every task in another tenant?  
**Answer:** No. Scope does not replace object/tenant authorization.

**19.** Should `email` be stored in JWTs so RSs can build UIs conveniently?  
**Answer:** Weigh purpose and privacy cost. With JWS, email is easily read by token holders; switch to pseudonyms and an authorized profile endpoint when truly needed.

**20.** How can issuing separate access tokens per audience help privacy?  
**Answer:** Restricts other RSs from seeing/using the same token, reduces token-equality correlation, and limits blast radius upon leakage; `sub`/logs/Client context must still be managed.

**21.** An RS still accepts a token revoked by the AS for several seconds; where does that relate to privacy?  
**Answer:** An attacker holding a leaked Bearer token can keep accessing data until caches/invalidation reflect the revocation per the SLO.

**22.** What is the core of privacy-by-design for opaque tokens?  
**Answer:** Not merely hiding claims from the token string, but limiting disclosure and retention across **AS → RS → cache → logs → vendors**, protecting subject identifiers, audience/scope, lifecycle, and data access rights at every boundary.

## 38. References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): Client/AS/RS roles, grants, access/refresh tokens, scopes, and Client authentication.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): bearer-token security, Authorization headers, and notes on tokens in URIs/queries.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active`, metadata, introspection endpoint authentication/authorization, and privacy considerations when disclosing token information.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token revocation mechanisms, lifetimes, and impact on related access/refresh tokens.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): scoping access tokens per resource/audience, reducing token substitution and exposure scope.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): modern OAuth protection, refresh rotation/sender constraints, and reducing token theft.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): DPoP proofs/key binding and `cnf.jkt`, also considering linkability of key identifiers.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): certificate-based client authentication/sender constraints.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): access JWT claims and verification at RS; considering claim minimization.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): JWT structure and claims, distinguishing signed tokens from encrypted tokens.
- [RFC 7516 — JSON Web Encryption (JWE)](https://www.rfc-editor.org/rfc/rfc7516): encrypting information in JWE when confidentiality is needed.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): secure JWT practices, avoiding validation/token confusion.
- [RFC 7636 — Proof Key for Code Exchange](https://www.rfc-editor.org/rfc/rfc7636): protecting the code flow when exchanging tokens.
- [RFC 8252 — OAuth 2.0 for Native Apps](https://www.rfc-editor.org/rfc/rfc8252): redirect/code flows for native Clients, avoiding token leakage via deep links.
- [RFC 9207 — OAuth 2.0 Authorization Server Issuer Identification](https://www.rfc-editor.org/rfc/rfc9207): reducing issuer mix-up in authorization responses when multiple ASs exist.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): issuing downstream tokens per resource/delegation with appropriate scope/audience.

**Conclusion:** **Opaque tokens can enhance privacy by not exposing claims directly within the token value**, especially compared to signed-but-unencrypted JWTs containing identifying information. However, opaque tokens **are not automatically anonymous, do not stop stolen Bearer tokens from being used or linked across requests**, and **do not prevent AS/RS/logging systems from collecting metadata**. Sound design must govern **token issuance, scope/audience, pairwise identifiers, introspection caller authorization and selective disclosure, RS object-level authorization, cache isolation/TTL, privacy-safe logging, retention, and revocation SLOs**. Privacy is upheld through **verifiable information-disclosure boundaries across the entire lifecycle**, not merely by the label "opaque."
