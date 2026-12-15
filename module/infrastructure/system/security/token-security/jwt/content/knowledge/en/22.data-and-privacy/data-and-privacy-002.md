# Principle of Minimizing Personally Identifiable Data in Claims

## 1. Why Minimize Data in JWTs?

JSON Web Token (JWT) is a format for carrying claims between parties. A claim can describe a subject, issuer, audience, validity window, access scope, or an application-specific attribute.

Putting information into a JWT is convenient: a resource server can read claims to handle a request without calling a profile service for every attribute. However, every added claim also increases the amount of data distributed along with the token.

An access token may pass through browsers, mobile apps, API gateways, reverse proxies, resource servers, logging systems, monitoring tools, and many internal services. Tokens can be stored in memory, caches, traces, or diagnostic copies. If the payload contains an email address, phone number, home address, birth date, or sensitive information, every point with read access to the token can potentially access that data.

**Minimizing data in claims** means including in the token only the information necessary for the specific purpose and recipient, at an appropriate level of granularity and lifetime.

The goal is not merely shorter tokens. This design reduces the number of systems exposed to personal data, reduces the blast radius if a token leaks, limits cross-service activity correlation, prevents unnecessary profile dissemination, and reduces stale data.

## 2. A Signed JWT Does Not Mean the Payload Is Kept Secret

### JWS Signs Data, Not Encrypts the Payload

JWTs are commonly represented using JWS Compact Serialization:

~~~text
BASE64URL(header).BASE64URL(payload).signature
~~~

Base64URL is merely a data representation encoding for transport. Any party holding the token can decode the header and payload without the signing key. The signature enables detecting tampered content and verifying the issuer against a trusted key; it does not conceal claims.

For example, the following payload is readable when the token is a JWS:

~~~json
{
  "sub": "user-42",
  "email": "an.nguyen@example.test",
  "phone_number": "+84901234567",
  "birthdate": "1990-04-12",
  "department": "Finance"
}
~~~

Do not assume these values are secret just because the JWT carries a valid signature.

### JWE Provides Encryption, but Does Not Replace Minimization

JWE protects payload confidentiality against parties lacking the decryption key. However, authorized decrypting recipients can still read the claims; tokens can still be stored, copied, or forwarded; data may appear in logs after decryption; and a compromised decryption key can expose the contents of retained tokens.

Encryption is an additional layer of protection when needed, not a reason to pack full profile data into tokens. The sound principle remains not distributing data that the recipient does not need.

## 3. Determine Purpose Before Adding a Claim

Before adding a claim, answer four questions:

1. **Purpose:** Does this claim serve authentication, routing, authorization, or profile display?
2. **Recipient:** Exactly which resource server or client needs this value?
3. **Necessity:** Can the recipient complete its task using a less revealing identifier or an API lookup?
4. **Duration:** Does the value need to persist for the entire token lifetime, or is it needed only at one processing point?

If a claim is only useful to the user interface, it usually does not belong in an access token sent to multiple APIs. If a resource server only needs to know whether the caller is authorized to read invoices, it generally does not need full name, birth date, home address, or phone number.

| Purpose | Typically Needed Data | Typically Unnecessary Data |
| --- | --- | --- |
| Subject authentication | Issuer, subject identifier, audience, timestamps, and token type | Home address, birth date, government ID number |
| API authorization | Scope or permissions needed for the specific resource; subject ID when audit requires | Full personal profile, avatar image, phone number |
| Profile display | UI attributes genuinely required and permitted | Entire profile pre-embedded in every access token |

A token may serve multiple purposes, but in that case the audience and profile must be clearly defined. Do not send an access token containing a full user profile to every resource server merely to avoid a single API call.

## 4. Distinguish Protocol Claims from Profile Data

Some claims serve protocol and token validation roles; others represent personally identifiable data or business attributes.

| Claim or Data Group | Common Role | Privacy Consideration |
| --- | --- | --- |
| `iss` | Identifies the issuer | Usually needed for origin verification; may disclose the identity system in use |
| `aud` | Identifies the intended recipient | Scopes the token to specific resources/clients |
| `exp`, `nbf`, `iat` | Time validation | Usually needed for token lifecycle; timestamps can reveal activity timing |
| `sub` | Subject identifier within the issuer scope | Can be pseudonymous personal data if linkable back to a person |
| `jti` | Specific token identifier | Can aid tracing; avoid reusing as a stable user identifier |
| `scope` | Access scope | Can disclose roles, relationships, or business types the user participates in |
| `roles`, `groups` | Permissions or business groups | Can disclose job title, unit, employment ties, or sensitive traits |
| `email`, `phone_number` | Contact details | Direct personal data; include only when truly needed by the recipient |
| `name`, `given_name`, `family_name` | Identifying names | Can directly identify individuals; typically needed only by profile-displaying clients |
| `birthdate`, `address` | Personal information | Can carry high sensitivity in many contexts; avoid broad distribution |
| National ID, employee ID, customer ID | Identifiers in other systems | Can enable cross-system data linking |
| Health, biometric, financial info | Sensitive or high-risk data | Do not embed in standard access tokens |

Not every claim outside the seven core registered claims is personal data; conversely, a claim with a technical name or encoded value can still constitute personal data if it can be linked to an individual.

## 5. Minimizing the `sub` Claim

`sub` is typically the subject identifier. It does not have to be an email address, phone number, username, or externally meaningful employee ID.

### Use Opaque Identifiers Instead of Direct Identifying Info

Example to avoid:

~~~json
{
  "sub": "an.nguyen@example.test"
}
~~~

Less revealing example:

~~~json
{
  "sub": "usr_7f2c91a84d"
}
~~~

An opaque value does not contain directly identifying information in the string itself. Resource servers can use it as a lookup key in an authoritative system if authorized.

However, an opaque identifier may still be pseudonymous personal data if the organization can link it to an individual. Replacing an email with a random ID must not be treated as complete anonymization.

### Uniqueness Scope of `sub`

In JWT, the meaning of subject must be interpreted within the context of the issuer. Never assume a subject value is a globally unique identifier independent of the issuer.

When identifying a subject across multiple issuers, use the verified `(issuer, subject)` pair or a controlled mapping mechanism. Do not use email as a default linking key because emails can change, be reassigned, or differ in normalization across systems.

### Pairwise Subject Identifiers in OpenID Connect

OpenID Connect supports public and pairwise subject identifiers. Pairwise subjects allow an OpenID Provider to issue different subjects for different clients or sectors, reducing the ability of colluding parties to use the subject to correlate a single user's activities.

| Client/Sector | Received Subject |
| --- | --- |
| Store app | `sub = pairwise-a81f...` |
| Support portal | `sub = pairwise-5d20...` |
| HR app | `sub = pairwise-9c73...` |

These values are illustrative only. Using pairwise subjects requires support and configuration at the OpenID Provider; applications cannot unilaterally assume every issuer provides this mechanism.

Pairwise identifiers reduce direct cross-client linkability, but do not guarantee anonymity on their own. The identity provider can still map the values back to the same account, and other attributes in the token may expose the connection.

### Do Not Use Email Hashes as Anonymous Identifiers

Simply hashing an email address does not make data anonymous. Emails have a predictable value space; attackers can compile lists of common emails, hash them, and match them.

If a pseudonymous identifier is required, prefer random IDs or controlled mapping mechanisms. If using HMAC with a secret key, manage key lifecycle, linking scope, and rotation capability. Regardless of method, an identifier remains pseudonymous personal data if it can be re-linked.

## 6. Avoid Putting Full User Profiles into JWTs

A common anti-pattern is embedding a large profile object in an access token:

~~~json
{
  "sub": "user-42",
  "user": {
    "name": "An Nguyen",
    "email": "an.nguyen@example.test",
    "phone": "+84901234567",
    "birthdate": "1990-04-12",
    "address": {
      "street": "12 Example Street",
      "city": "Ho Chi Minh City"
    },
    "employee_id": "EMP-00192",
    "department": "Finance",
    "manager": "user-18"
  },
  "roles": ["analyst"]
}
~~~

Problems with this design:

- Every resource server receiving the token can read the profile, even if only one API needs a single attribute.
- Changes to name, email, phone number, or department do not update already-issued tokens.
- Larger tokens increase transmission, parsing, logging, and storage overhead.
- Multiple copies of the same personal data are created across many systems.
- Deleting or updating data in the source profile does not purge copies in already-issued tokens.
- Profile data might inadvertently be used for authorization decisions beyond its intended purpose.

### Alternative Design

The access token carries only the minimal identifier and permissions needed:

~~~json
{
  "iss": "https://identity.example.com/",
  "sub": "usr_7f2c91a84d",
  "aud": "https://api.example.com/invoices",
  "scope": "invoices.read",
  "iat": 1893452400,
  "exp": 1893452700
}
~~~

When the UI needs a display name or avatar, the client calls the appropriate profile/UserInfo endpoint with the granted permissions. The invoices resource server receives only the claims required to verify and process invoice operations.

## 7. Distinguish ID Token and Access Token

OpenID Connect ID Tokens and OAuth access tokens serve different purposes:

- **ID Token** conveys authentication information about the user to the OpenID Connect client.
- **Access token** enables the client to access resource servers within the granted scope.

Do not use an ID Token as an access token, nor send a profile-rich access token to every API.

### ID Token

An ID Token includes core claims such as `iss`, `sub`, `aud`, `exp`, and `iat`. Profile claims like `name`, `email`, `picture`, `phone_number`, and `address` are optional data based on request and granted permissions.

Request and issue only the claims the client needs. If the client only needs to confirm that the user is signed in, there is no need to include email, phone number, and address in the ID Token.

### UserInfo Endpoint

OpenID Connect provides the UserInfo endpoint so clients can retrieve user claims using an access token and corresponding scopes. This keeps profile details separated from tokens used to invoke multiple resource servers.

Example:

1. The client receives an ID Token with the subject and necessary authentication claims.
2. The client needs to display the user's name and avatar.
3. The client calls the UserInfo endpoint with the appropriate scope.
4. The OpenID Provider returns only the requested and permitted claims.

UserInfo does not automatically make all data safe; the client must still protect responses, caches, and logs. However, it helps restrict recipients and the timing of profile data access.

## 8. Minimizing Claims in Access Tokens

Access tokens are typically sent to resource servers, so claims should be tied to the right resource and action.

### Audience Restriction

Set `aud` to the resource server or resource group intended to receive the token. Avoid an overly broad audience on an access token merely for reuse convenience.

If a token is intended for the invoices API, the reporting API must not accept it simply because the same issuer signed it. Audience restriction limits where tokens can be used and reduces claim propagation to unrelated services.

### Narrow Scopes

Grant only the scopes needed for the task:

~~~json
{
  "scope": "invoices.read"
}
~~~

Avoid issuing broad scope strings such as `admin`, `all`, or the user's full permission set if the client only needs to read one resource type.

Scopes can also disclose information about the subject's job or relationships. Include only scopes that the resource server needs to evaluate; avoid embedding a full detailed permission list if current policy can be queried.

### Resource-Scoped Claims

An API may need `tenant_id` or `client_id` to bound scope. Include them in the token only when needed for resource server decisions, with clearly defined semantics, issuing source, data type, and audience.

Do not include the full list of tenants, projects, customers, or resources a user can access in the token if the API processes only a single tenant/resource in the current request.

## 9. Data That Should Not Be Embedded in Standard Access Tokens

The following data categories are generally unnecessary in bearer access tokens:

| Data Category | Examples | Why to Avoid |
| --- | --- | --- |
| Authentication secrets | Passwords, password hashes, OTP seeds, recovery codes | Tokens are not secret vaults; token leaks can expose credentials or enable account takeover |
| Keys and secrets | Private keys, API keys, client secrets, other refresh tokens | These are privileged credentials; never embed in claims |
| Contact details | Personal email, phone number, home address | Usually unnecessary for API authorization |
| Government IDs | National ID numbers, passports, personal tax IDs | Can cause severe harm if leaked or linked |
| Health data | Diagnoses, treatment records, health insurance info | Often sensitive data requiring strict access controls |
| Biometrics | Raw facial images, fingerprint templates, voiceprints | Should not be distributed in tokens; high risk because unchangeable if compromised |
| Financial data | Account numbers, card numbers, balances, transaction history | Unnecessary for most auth decisions and creates financial risk |
| HR records | Salary, evaluations, contract status, reporting lines | Easily discloses employment data outside intended scope |
| Granular location | Continuous coordinates, movement history, residential address | Can reveal personal habits and whereabouts |
| Full profiles | Complete profile, relationship lists, activity history | Excessive distribution and difficult to update/revoke copies |

If a business workflow genuinely requires data from these categories, design a dedicated access flow with appropriate authentication, authorization, auditing, retention, and recipient controls. Do not use JWT embedding as a shortcut.

## 10. Custom Claims Need Clear Schemas and Boundaries

Custom claims such as `tenant_id`, `department`, `customer_tier`, or `risk_level` can be useful, but require defining purpose, recipient, data source, data type, sensitivity level, validity duration, and behavior when missing, mistyped, or stale.

For example, `department: "Finance"` can reveal a person's organizational unit. If the API only needs to decide whether the user can read invoices, a specific scope may suffice and disclose less.

### Do Not Put Sensitive Inferred Data into Claims

Avoid embedding inferred attributes such as health predispositions, viewpoints, personal risk scores, financial status, or sensitive traits merely because the system can compute them.

If an attribute is used for automated decisions, evaluate its purpose, basis for processing, accuracy, explainability, access rights, and impact on individuals. JWT is merely a transport container; it does not legitimize collecting or using that attribute.

## 11. Claims Can Become Stale and Increase Privacy Risk

Claims in a JWT are a snapshot at issuance time. If profile details change, old tokens retain old values until they expire or are rejected.

Examples:

- A user changes their email, yet old tokens still contain the previous email.
- A user changes their phone number, yet multiple APIs continue seeing the old number.
- A user transfers departments, yet old tokens still contain the prior unit.
- A user withdraws consent for processing data for a given purpose, yet old tokens still carry related claims.

This can cause displaying inaccurate information, sending communications to wrong contacts, making business decisions based on outdated attributes, or continuing data processing after purpose changes.

For frequently changing data, consider placing only a stable identifier in the token and querying current data from an authoritative source. If snapshot claims remain necessary, align token lifetime and invalidation mechanisms with required data freshness.

## 12. Minimize Metadata and Linkability as Well

Not only claims like email or phone number affect privacy.

### Stable Identifiers

A stable `sub` sent to multiple resource servers enables services to link requests from the same user. This may be necessary for auditing or authorization, but must have an explicit justification and scope.

### `jti` and Telemetry Data

`jti` identifies a specific token and supports denylists or auditing. Do not reuse the same `jti` across multiple tokens or use `jti` as a user identifier. Avoid logging raw tokens; if event correlation is needed, use a dedicated event identifier or controlled fingerprint.

### Timestamps

`iat`, `auth_time`, or other time claims can reveal login or activity times. Issue them only when required by the profile or recipient. Do not add granular timestamps solely for analytics if that can be handled in a separately controlled analytics system.

### Scopes and Roles

Permission lists can expose roles, work relationships, or types of services a user uses. Restrict tokens by audience and carry only permissions needed by the resource server.

## 13. Data Minimization Across the Entire Token Lifecycle

Reducing claims at issuance is insufficient if downstream systems subsequently store and log the entire token.

| Stage | Risk | Mitigation |
| --- | --- | --- |
| Data collection | Collecting more attributes than needed for the purpose | Define purpose and fields before designing claims |
| Token issuance | Embedding full profiles or sensitive data | Allowlist claims per token profile and audience |
| Token transmission | Token traverses many systems | Use HTTPS, narrow audiences, and restrict recipients |
| Token verification | Multiple services can read the payload | Issue tokens only to resource servers needing those claims |
| Logging/tracing | Full token or payload written verbatim | Redact Authorization headers, cookies, and tokens; never log raw JWTs |
| Caching | Copies of tokens/claims persist long | Limit cache, retention, and access controls |
| Support/investigation | Tokens appear in tickets, screenshots, or dumps | Use masked data or reference IDs instead of real tokens |
| Expiration/revocation | Issued copies still persist | Appropriately short TTLs, revocation when needed, and storage deletion policies |

Do not log full payloads for debugging. When diagnostics are needed, log non-sensitive fields such as token type, configured issuer, audience, validation outcome, and correlation ID. Even those fields require linkability and retention review.

## 14. Data Minimization Does Not Mean Skipping Authorization Checks

Reducing claims does not mean a resource server may guess permissions. If a token lacks sufficient information to decide, the resource server must fetch data from an authoritative source or reject the request.

Examples:

- If a token carries only `sub`, the API must not infer that the user is an admin.
- If an API must check current approval rights, query current policy or use a suitably short-lived permission claim.
- If a token carries `tenant_id`, still verify that the tenant matches the resource being accessed.
- If a token omits an optional claim, never assign a privileged default value.

Minimization must pair with an explicit authorization model: which claims are authoritative, which are informational, and which data must be re-verified.

## 15. Before-and-After Design Example

### Before: Token Carrying Excessive Data

~~~json
{
  "iss": "https://identity.example.com/",
  "sub": "an.nguyen@example.test",
  "aud": ["https://api.example.com/orders", "https://api.example.com/hr"],
  "email": "an.nguyen@example.test",
  "phone_number": "+84901234567",
  "birthdate": "1990-04-12",
  "address": "12 Example Street, Ho Chi Minh City",
  "employee_id": "EMP-00192",
  "department": "Finance",
  "roles": ["employee", "approver", "report-admin"],
  "permissions": ["orders.read", "orders.write", "hr.read", "payroll.read"],
  "iat": 1893452400,
  "exp": 1893456000
}
~~~

Issues:

- Email is used as an identifier and appears in multiple places.
- The token contains contact info and birth date unnecessary for the orders API.
- The audience spans multiple APIs with distinct purposes.
- Role/permission lists expose excessive details and can go stale.
- The token can be copied to components that do not need HR profiles.

### After: Token Scoped for the Orders API

~~~json
{
  "iss": "https://identity.example.com/",
  "sub": "usr_7f2c91a84d",
  "aud": "https://api.example.com/orders",
  "scope": "orders.read",
  "iat": 1893452400,
  "exp": 1893452700
}
~~~

The orders API receives a pseudonymous identifier, specific audience, and necessary scope. If it needs a recipient name, shipping address, or profile data, the API retrieves it from the business system with appropriate authorization for that order.

The revised token does not automatically suit every system. If an API requires additional claims such as tenant or client, add them only with clear justification, schema, and validation checks.

## 16. Pre-Issuance Claim Assessment Process

For each claim planned for inclusion in a token:

1. Document the intended use and recipient.
2. Determine whether the claim is required by a protocol standard or merely added for convenience.
3. Classify the data: direct identifier, pseudonymous identifier, contact info, sensitive data, permissions, or metadata.
4. Assess the claim's linkability with other data.
5. Determine whether the recipient can use an opaque ID or lookup instead.
6. Restrict audience and scope so the claim is not distributed more broadly.
7. Set a lifetime matching data freshness needs.
8. Identify how the claim will appear in logs, caches, traces, and support tools.
9. Check whether the claim is needed on every request or only a rare flow.
10. Record the decision, approver, and scheduled review date.

| Question | If the Answer Is "No" |
| --- | --- |
| Does the recipient truly need this claim? | Remove the claim |
| Is the purpose clearly defined and valid? | Do not issue until clarified |
| Can a less revealing identifier be used? | Replace with an appropriate opaque/pairwise identifier |
| Is the claim scoped to the right audience? | Split tokens/profiles or narrow the audience |
| Can the claim remain accurate throughout token lifetime? | Shorten TTL or fetch current data from an API |
| Is the claim safe from exposure in logs/traces? | Add redaction and testing |
| Does the recipient have a clear schema and handling rules? | Do not issue custom claims until a contract exists |

## 17. Testing JWT Privacy

Testing should verify not only valid signatures and claims, but also that tokens do not contain data exceeding their purpose.

| Test Case | Expectation | Objective |
| --- | --- | --- |
| Access token for orders API | Contains only claims needed for order verification and processing | Claim allowlist |
| Token not requiring email | Does not issue `email` claim | Remove redundant profile data |
| Token not requiring phone/birthdate/address | Those claims are absent | PII minimization |
| Subject identifier sent to multiple clients | Uses pairwise subject if supported by issuer/profile and privacy requires | Reduce linkability |
| Using email as `sub` | Flagged in review/schema policy | Avoid direct identifiers |
| Email hash labeled as anonymous ID | Review rejects anonymity assumption | Prevent re-identification |
| Access token with overly broad audience | Issuance rejected or test fails | Audience restriction |
| Token with unnecessary scopes | Rejected or excess scopes stripped | Least privilege |
| Logs at CDN/proxy | No tokens or PII present; sensitive fields redacted | Log privacy |
| Analytics/error reporting | Does not collect URLs or payloads containing credentials/PII | Telemetry privacy |
| Profile information changes | API reads fresh data from current source or old token expires per TTL | Claim freshness |
| User withdraws data processing consent | Relevant tokens/claims and caches handled per policy | Consent/state change |
| JWE is used | Recipients and inner data remain minimized | Do not rely on encryption to overshare |
| Token expires | Cached/logged copies handled per retention policy | Data lifecycle |
| Custom claim mistyped or outside schema | Verifier rejects or handles per profile without guessing | Schema validation |

## 18. Common Misconceptions

| Misconception | Reality |
| --- | --- |
| Signed JWTs have secret payloads | JWS payloads are generally readable via Base64URL decode |
| Only emails and phone numbers are personal data | Pseudonymous IDs, subjects, timestamps, roles, and metadata combinations can also link to individuals |
| Hashing an email makes it anonymous | Emails are predictable; unkeyed hashes can be brute-forced and matched |
| JWE allows embedding the full profile | Decrypting recipients can still read it; data can still be stored or logged |
| Every API should receive the same JWT | Audiences and claims should be scoped by resource/purpose |
| Embedding profiles reduces API calls so it is always better | The trade-off is over-distribution, stale data, oversized tokens, and multiple copies |
| `sub` is just a technical code so it is not personal data | If it can be linked back to a user, it can still be pseudonymous personal data |
| Issued claims update automatically when profiles change | JWTs retain signed content until expiration or rejection |
| Fewer claims mean fewer checks | Resource servers must still verify the token and enforce full authorization |

## 19. Key Principles to Remember

1. Include in JWTs only the claims needed for a specific purpose and recipient.
2. JWS provides integrity, not payload encryption; Base64URL is not secret encryption.
3. JWE protects content from parties lacking the decryption key, but does not replace data minimization.
4. Use opaque or pairwise `sub` when appropriate; do not use email/phone as default subjects.
5. Pseudonymization is not anonymization; pseudonymous IDs can still be personal data.
6. Do not embed full user profiles, health, biometric, financial data, authentication secrets, or private keys in standard access tokens.
7. Distinguish ID Tokens, Access Tokens, and UserInfo; each has its own recipients and purpose.
8. Restrict audience, scope, and custom claims per resource/purpose.
9. Frequently changing data should be fetched from current sources rather than stored as long-lived JWT snapshots.
10. Redact raw JWTs and sensitive claims from logs, traces, analytics, and support tickets.
11. Consider linkability from `sub`, `jti`, timestamps, scopes, and metadata combinations.
12. Evaluate claims across their lifecycle: collection, issuance, transmission, use, storage, expiration, and deletion.

### Standard References

- [RFC 7519 — JSON Web Token](https://www.rfc-editor.org/rfc/rfc7519): JWT structure and registered claims.
- [RFC 7516 — JSON Web Encryption](https://www.rfc-editor.org/rfc/rfc7516): JWE content confidentiality protection.
- [OpenID Connect Core 1.0, Sections 5 and 8](https://openid.net/specs/openid-connect-core-1_0.html): standard claims, scopes, UserInfo, and subject identifiers.
- [RFC 7643 — SCIM Core Schema](https://www.rfc-editor.org/rfc/rfc7643): examples of user attribute schemas and data classification.
- [GDPR, Article 5(1)(c)](https://eur-lex.europa.eu/eli/reg/2016/679/oj): data minimization principle where applicable.
- [GDPR, Article 25](https://eur-lex.europa.eu/eli/reg/2016/679/oj): data protection by design and by default where applicable.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): restricting logging of sensitive data and credentials.

**Conclusion:** A JWT should carry the minimum amount of information needed for the right recipient to fulfill the right purpose. Prefer pseudonymous identifiers, narrow audiences, and minimal scopes; retrieve profile data from controlled endpoints when truly required. Signatures and encryption protect tokens in different ways, but neither replaces the responsibility to minimize personal data distributed across the entire token lifecycle.
