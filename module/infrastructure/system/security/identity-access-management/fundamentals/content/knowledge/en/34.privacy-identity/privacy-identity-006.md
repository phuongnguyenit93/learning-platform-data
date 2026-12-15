# PII in Tokens

## 1. Tokens Can Carry Both Access Permissions and Information About People

In IAM, tokens are commonly used to represent authentication outcomes or access permissions. However, claims inside a token can also disclose information about a user: full name, email, phone number, employee ID, organizational unit, or groups they belong to.

In this lesson, **PII — Personally Identifiable Information** is understood from a technical design perspective: information that can identify an individual or be linked to an individual when combined with other data. Not only explicitly named fields like `email` matter. A stable `sub`, session identifier, or device ID can also help correlate activities back to the same person.

When a token is also a bearer credential, exposing the token has two kinds of impact. An unintended recipient can read the information contained in the token, and while the token remains usable, can use it to call resources. Reducing PII does not make a bearer token safe to disclose publicly.

For example, a report-viewing API only needs to know the subject, access scope, and tenant. If the access token also contains home address and national ID number, every API call carries data that does not serve that access decision. Gateways, tracing, and error-handling systems may continue creating unintended copies.

## 2. Identifying Claims with Privacy Risk

### 2.1. Direct Data and Linkable Data

| Data Category | Examples in Claims | Risks to Consider |
|---|---|---|
| Direct identifiers | Full name, email, phone number, national ID | Identifying and contacting a person |
| Internal identifiers | `sub`, employee ID, customer ID | Linking tokens to profiles or access events |
| Organizational info | Department, job title, unit, manager | Inferring position and relationships in the organization |
| Demographic or profile attributes | Date of birth, address, health info | Disclosing data unrelated to the API receiving the token |
| Groups and permissions | `groups`, `roles`, `entitlements` | Inferring job duties or sensitive affiliations |
| Session and device info | Session ID, device ID, IP address | Correlating behavior or usage context |
| Timing and token metadata | Auth timestamp, issuance timestamp, `jti` | Supporting event correlation and recognizing activity patterns |

Not every value in these categories carries the same sensitivity. Assess what else the recipient knows, which sources the data can be combined with, and who can access the token. An opaque-looking internal code can still identify a user if the receiving system holds the corresponding mapping table.

Group names can also reveal more than operational permissions. For instance, a group named after an unannounced project or an employee assistance program can disclose organizational or personal details. Therefore, do not issue the entire directory membership into every token just so applications can pick what they need.

### 2.2. Data That Should Never Become Convenient Claims

Do not put passwords, OTPs, recovery codes, secret keys, or refresh tokens into claims of another token. If an application needs to perform an action on a user's behalf, use an appropriate delegation mechanism instead of stuffing raw credentials into a payload.

The `email_verified` field only expresses an outcome under the provider's semantics. It does not turn email into an immutable identifier key or prove the user has been identity-proofed at every assurance level. Similarly, a custom claim named `trusted_user` has no security meaning unless who issued it and which conditions produced that value are defined.

## 3. Signing, Encryption, and Obfuscating Structure Are Different Properties

### 3.1. A Signed JWT Usually Still Has a Readable Payload

JWT is a format for representing claims; using JWT does not by itself guarantee confidentiality. For a JWT protected with JWS without encryption, the payload is typically base64url-encoded and anyone holding the token can decode that representation to read the JSON. No signing key is needed to read this payload section.

A signature or MAC supports integrity and issuer verification under the mechanism used. They do not prevent someone who already holds the token from reading claims. The fact that a token string looks long and unreadable to the naked eye is not a PII protection measure.

Decoding the payload representation also does not constitute verifying the token. Readable JSON could be data crafted by someone else. The system may trust claims only after completing cryptographic, issuer, audience, expiration, token type, and corresponding protocol or profile checks.

### 3.2. Comparing Common Forms

| Form | How Can a Token Holder Read Claims? | Limits to Remember |
|---|---|---|
| Signed, unencrypted JWT | Can typically read payload directly after base64url decoding | Signatures do not provide confidentiality |
| Encrypted JWT using JWE | Requires appropriate decryption capability to read plaintext | Authorized decryptors still see data; plaintext may still be logged |
| Opaque or reference token | No public claims payload for client self-decoding in JWT style | Token string is still a credential; backend or introspection may still return excessive data |
| Transport using TLS | Protects data on each protected connection | Does not prevent applications, TLS-terminating proxies, or logs from reading data upon receipt |

JWE is not a reason to put everything into a token. You still have to manage recipients, decryption keys, and how data is protected after decryption. If a system does not need date of birth, encrypting date of birth while still granting that system decryption permission does not solve redundant sharing.

RFC 7519 notes the issue of sensitive information in JWTs and describes safeguards; omitting unnecessary sensitive information from JWTs is a direct way to reduce privacy risk. [RFC 7519, Section 12 — Privacy Considerations](https://www.rfc-editor.org/rfc/rfc7519.html#section-12).

## 4. Distinguishing the Purpose of Each Token Type

### 4.1. ID Token

In OIDC, the ID token helps the client verify the authentication result and receive claims under its contract with the OpenID Provider. It is not a user profile meant to be forwarded to every API. An application may need a display name to personalize its UI, while downstream business APIs do not need that field.

Claims received from an ID token must also be used within proper scope. When linking identities, treat the subject within the scope of the verified issuer. Do not merge accounts from different issuers merely because they share the same `sub` string or the same email.

### 4.2. Access Token

Access tokens serve resource access. The issuer must decide what information the resource server needs to validate the token and evaluate permissions. Profile information should only be included when there is a specific purpose at that resource server.

Clients should not arbitrarily rely on decoding access tokens to extract names or emails for the UI. Tokens may be opaque, encrypted, or change contracts per target system. If a feature needs profile information, use a source and mechanism designed for that purpose with appropriate permissions.

Scopes express authorization scope per contract, but do not completely define the list of claims allowed to be issued. Claim release configuration still needs independent control. APIs must also check permissions on the specific resource and tenant, not merely check that the token carries a generic scope.

### 4.3. Refresh Token

Refresh tokens are sent by the client to the authorization server in the corresponding flow to request new tokens. Do not send them to business APIs or record them in analytics events. Whether a refresh token has a self-readable structure or not, protect it as a credential per the system model.

A design should not decode refresh tokens to construct a user profile. If a provider has an internal structure for this token type, clients should not treat that structure as a supported data API.

## 5. Designing Claims by Recipient and Decision to Be Made

### 5.1. Questioning Each Claim

Before adding a claim, determine:

1. Which specific recipient needs the claim and to make which decision?
2. Can a less granular attribute or an on-demand lookup be used?
3. Who besides the primary recipient can see the token in transit and during operations?
4. How fresh must the value be, and what happens when it changes?
5. Is the claim required by the protocol or profile, or is it only optional configuration?

Reducing optional data does not mean removing security fields required by the profile. For example, do not drop audience or expiration checks just to shorten a token. A subject identifier may be required for access control even though it still has behavioral correlation value and must be protected.

### 5.2. Example of an Overly Broad Payload

The JSON below is mock data for design analysis, not a usable token. Fields like `home_address` are merely examples of custom system-defined claims.

```json
{
  "iss": "https://auth.example.test",
  "sub": "employee-1042",
  "aud": "https://reports-api.example.test",
  "name": "Demo User",
  "email": "demo-user@example.test",
  "phone_number": "+000-DEMO-ONLY",
  "birthdate": "1990-01-01",
  "home_address": "Simulated address",
  "department": "internal-project-team",
  "groups": ["reports-readers", "private-project-members"],
  "scope": "reports:read",
  "iat": 1800000000,
  "exp": 1800000300
}
```

Suppose the reports API only needs to identify the subject and check permission to read reports within the permitted scope. In that case, date of birth, home address, and phone number do not support this decision. Listing every group also reveals information unrelated to the report resource.

A narrowed payload for that scenario could look like:

```json
{
  "iss": "https://auth.example.test",
  "sub": "subject-for-reports-82",
  "aud": "https://reports-api.example.test",
  "client_id": "report-portal",
  "scope": "reports:read",
  "iat": 1800000000,
  "exp": 1800000300,
  "jti": "token-demo-719"
}
```

This illustrates only the payload, excluding headers, signatures, or full token handling. Placeholder timestamps are for example only. Using a specific profile must comply fully with that profile's requirements.

`sub` in the example can still correlate activity to the same subject. Changing an employee ID to an opaque code does not make the data anonymous. If using recipient-scoped identifiers, there must be a clearly designed issuance and mapping mechanism; do not let individual services arbitrarily alter keys and break account linking.

`jti` is a token identifier, not proof that the caller holds a private key or automatic replay prevention. Similarly, audience restriction helps a resource server reject tokens not meant for it, but does not encrypt claims or prevent every component receiving the token from reading the payload.

### 5.3. On-Demand Lookups Also Need Minimization

If an API occasionally needs an additional attribute, consider querying an authoritative source through a protected mechanism. This can reduce placing that attribute in every token, but introduces requirements around query authorization, availability, latency, and caching.

Do not replace a PII-heavy token with an endpoint allowing every service to read the entire profile. With opaque tokens, introspection responses must also restrict data per the resource server's permissions and needs. If that response is logged verbatim, data is still duplicated even though the client cannot decode the token itself.

RFC 9068 describes options for protecting sensitive data in JWT access tokens, including encryption, omitting sensitive claims, or using opaque access tokens instead of the JWT profile. The choice must fit the system's trust boundaries. [RFC 9068, Section 6 — Privacy Considerations](https://www.rfc-editor.org/rfc/rfc9068.html#section-6).

## 6. Frequently Overlooked Leak Paths

### 6.1. URLs, Logs, and Support Tools

Putting bearer tokens in URLs can expose tokens in browser history, access logs, or URL-processing tools. In API call flows using bearer tokens, use a protocol-supported transmission method, typically the `Authorization` header over TLS, rather than placing tokens in query strings. Headers must also be excluded from logs and error reports; changing transmission placement is insufficient if middleware logs all headers.

RFC 6750 highlights the risk of bearer tokens appearing in URLs and recommends avoiding placing bearer tokens in page URLs. [RFC 6750, Section 5.3 — Summary of Recommendations](https://www.rfc-editor.org/rfc/rfc6750.html#section-5.3).

Do not paste real tokens into public decoding websites, tickets, team chats, screenshots, or documentation examples. If you need to inspect structure, use mock data or appropriate internal tools. A tool that claims only to display the payload can still become a collection point for full credentials if users submit real tokens to it.

### 6.2. Gateways and Downstream Services

A flow may traverse browsers, backends, gateways, APIs, and dependent services. Determine which components receive the original token, which terminate TLS, which may log, and which token is actually intended for downstream services.

Do not blindly forward the same token across every hop. If a downstream API needs a different token with a different audience or scope, use a system-supported mechanism to obtain appropriate credentials. Arbitrarily copying claims from a token into internal headers does not preserve the authenticity of those claims on its own.

Do not send entire tokens to analytics systems just to correlate requests. Use a dedicated correlation ID and selected event fields. If using token references or pseudonymous identifiers for investigation, evaluate linkability and protect that data per its usage purpose.

### 6.3. Browsers and Caches

Tokens sent to the browser lie within the observation scope of the client and components with appropriate access there. Choosing where to store them must consider the application's threat model, including scripts, extensions, XSS, sessions, and CSRF under the architecture in use. No single storage location solves all PII risks on its own.

If a backend model holds tokens server-side, protect the browser-to-backend session and restrict returned data. Moving tokens out of JavaScript does not reduce sharing if the backend still exposes all claims through a client-accessible profile API.

## 7. Token Expiration Is Not the Lifetime of Every PII Copy

### 7.1. Expiration Does Not Erase the Payload

`exp` limits how long a token is accepted under validation rules. It does not delete tokens from log files, caches, backups, or snapshots already created. An expired unencrypted signed JWT can still be read to reveal emails or personal data in the payload.

Therefore, short lifetimes reduce the credential misuse window but do not replace minimizing claims and controlling retention. Do not keep entire tokens in logs and rely on `exp` to assume the information inside has lost all privacy risk.

### 7.2. Claims Can Become Stale

Emails, job titles, groups, and permissions can change after a token is issued. Self-contained tokens typically represent a snapshot at issuance time unless the system adds a current-state check.

When revoking permissions or updating profiles, understand how long old tokens remain accepted and what information recipients have cached. Mechanisms may include appropriate lifetimes, online state checks, platform-supported revocation, or re-verifying permission decisions. Do not assume updating a profile in the directory immediately changes all tokens in circulation.

When removing a claim from issuance configuration, new tokens may no longer carry that field, while legacy tokens and stored copies still need handling under their respective lifecycles. Key rotation also does not delete plaintext copies read or recorded previously.

## 8. Control and Remediation Process When Over-Sharing Is Detected

A design process can begin by inventorying each token type, issuer, recipient, and transmission flow. Then list claims by purpose, keep protocol security requirements, and drop optional fields unneeded by the recipient.

Check actual configuration too: sample tokens using synthetic data, gateway logs, tracing, error reporters, introspection responses, and profile APIs. Looking only at authorization server configuration can miss another component storing raw tokens.

When real tokens are found exposed, assess both credential usability and disclosed data simultaneously. Depending on platform capabilities, you may need to invalidate or restrict affected tokens, handle related sessions, fix the leak source, and inspect copies in operational systems. Evidence handling must preserve investigation capability without continuing to spread raw tokens.

If the issue is overly broad claim sharing without evidence of credential leakage, still adjust the contract and determine what recipients have stored. Avoid uncoordinated claim changes that break account linking or authorization decisions. Transition in phases with clear mapping and verify recipients no longer depend on removed fields.

## 9. Self-Check

**Does a signed token hide the email inside its payload?**

No, if the token is only signed and not encrypted. Signing protects integrity per the mechanism used, while anyone holding the token can still read the standard payload of a signed JWT.

**Does a token without name or email still pose a privacy risk?**

Yes. `sub`, group info, device info, or session identifiers can correlate activity to a person when combined with other data. A token can also be a credential that must be protected from unauthorized use.

**Can expired JWTs be kept publicly for debugging?**

They should not be. Expiration does not erase information in the payload or guarantee the token has no value under any misconfiguration. Use synthetic data and debug events stripped of unnecessary information.

**Does an opaque token automatically guarantee the system is not over-sharing PII?**

No. It restricts reading claims directly from the token string, but introspection, profile APIs, backends, and logs can still disclose redundant data. Control the entire data flow and recipients.

**What should a privacy-aligned token design achieve?**

Tokens provide sufficient information for a defined authentication or access purpose, have clear recipients and lifecycles, and reduce unnecessary claims. Every component receiving tokens must still protect credentials, validate the protocol properly, and restrict data stored or forwarded.
