# Contract-Required Claims vs. Supplemental Claims

## 1. Why Distinguish Required Claims from Supplemental Claims?

A **JSON Web Token (JWT)** carries a set of claims provided by the *issuer*. The receiving consumer needs to know which claims must be present to verify and process the token, which claims may be absent, and which claims merely provide extra context or descriptive information.

Without clear agreement between both sides, the issuer might omit a claim the API relies on for authorization; conversely, the API might reject a valid token simply because an unnecessary field is missing. More dangerously, the API might fill in a default value for a missing privileged claim and inadvertently grant access.

In JWT, **there is no universal list of mandatory claims for all applications**. RFC 7519 defines registered claims such as **iss**, **sub**, **aud**, **exp**, **nbf**, **iat**, and **jti**, yet which claims are required belongs to the *token profile*, protocol, and contract between issuer and consumer. An OAuth JWT Access Token profile may mandate its own set of required claims; a token used in a different system may have different requirements.

Therefore, each token type needs a contract specifying:

- Which claims must appear in every token under the profile?
- Which claims are optional and may be omitted?
- Which claims are required only in a specific context or operation?
- If an optional claim is present, how must its type and value be validated?
- How does the consumer handle missing, wrongly typed, invalid, or unknown claims?

**Whether a claim is required or supplemental is a property of the token contract and its usage, not an attribute automatically inferred from the claim name.**

## 2. Claim Requirement Levels

### 2.1. Required Claim

A required claim must be present in every token under the profile being evaluated. If missing, the token fails to meet the contract and the consumer must reject it according to verification rules.

For example, an internal access token profile may specify:

```json
{
  "iss": "https://identity.example.org",
  "sub": "user_42",
  "aud": "https://api.orders.example.org",
  "exp": 1893456900,
  "tenant_id": "tenant_17"
}
```

In this hypothetical profile, **iss**, **sub**, **aud**, **exp**, and **tenant_id** are all required. **tenant_id** is a requirement specific to the multi-tenant API in the example, not a registered claim mandatory for all JWTs.

If the token lacks **tenant_id**, the API must not pull the tenant from a query parameter, a client-sent header, or a default value and treat the claim as valid. It must reject requests requiring tenant context or execute an alternative context-resolution flow explicitly permitted by the contract.

### 2.2. Optional Claim

An optional claim may be present or absent while the token still satisfies the profile. When present, the claim must still have the correct type, valid format, and be processed per the contract.

For example, **display_name** can be used to display a greeting:

```json
{
  "iss": "https://identity.example.org",
  "sub": "user_42",
  "aud": "https://api.orders.example.org",
  "exp": 1893456900,
  "display_name": "An Nguyen"
}
```

If **display_name** is absent, the API can show a fallback name or look up the user profile. However, if this claim appears as a number when the contract requires a string, the consumer must still apply schema-error handling; never assume "optional" means any data type is acceptable.

### 2.3. Conditional Claim

A claim may be required only when the token or request belongs to a specific context. The condition must be clearly documented so individual APIs do not guess.

Examples:

- **tenant_id** is required for access tokens targeting multi-tenant APIs.
- **device_id** is required for device-bound tokens.
- **transaction_id** is required for tokens scoped to a single transaction.
- **delegated_by** is required when the token is issued under a delegation flow.

Conditions may depend on token type, audience, authentication method, grant type, or business operation. Consumers must identify the correct profile and context before applying conditional rules.

### 2.4. Comparison Table

| Level | Can Be Absent? | When Present | When Missing |
| --- | --- | --- | --- |
| Required | No | Must be valid per schema and semantics | Reject token per profile |
| Optional | Yes | Still must validate type and value | Ignore, use another source, or omit claim-dependent feature |
| Conditional | Only when condition does not apply | Must be valid when condition requires | Reject the context/token requiring that claim |

Do not confuse an **optional claim** with an **unknown claim**. Optional means a known claim permitted by the contract but not mandatory. Unknown means a claim for which the consumer has no definition or support. Policies for these two cases may differ.

## 3. Required Is Not Synonymous with Registered

RFC 7519 registers names and definitions for several common claims:

| Claim | Meaning | Mandatory in Every JWT? |
| --- | --- | --- |
| **iss** | Issuer | No |
| **sub** | Subject | No |
| **aud** | Audience | No |
| **exp** | Expiration time | No |
| **nbf** | Not before | No |
| **iat** | Issued at | No |
| **jti** | JWT ID | No |

These names are registered claims, yet **registered does not mean required**. One application may mandate **iss**, **aud**, and **exp** for tokens to be accepted at its API. Another profile may also require **sub**, **client_id**, or custom claims.

Conversely, a custom claim can also be required. For example, **tenant_id** is not a registered claim in RFC 7519, yet it can be a mandatory field in every access token for a multi-tenant API.

Therefore, consult the specific specification/profile rather than inferring requirements from whether a claim name is in the registry. For OAuth JWT access tokens, RFC 9068 defines a dedicated profile with specific requirements; do not apply it verbatim to every type of JWT.

## 4. What Types of Information Can Supplemental Claims Carry?

Supplemental claims can help consumers improve UX, select processing flows, or receive context attested by the issuer. Common categories include:

| Category | Examples | Appropriate Usage |
| --- | --- | --- |
| Display info | **display_name**, **locale**, **avatar_url** | UI rendering or language selection; do not use for identity/authorization without a dedicated contract |
| Business context | **preferred_region**, **active_store** | Choosing defaults or context; cross-check with real data when making access decisions |
| Operational metadata | **auth_time**, **session_id**, **correlation_id** | Supporting authentication flows, tracing, or session control per specification |
| Supplemental classification | **customer_tier**, **account_segment** | Personalization or policy selection if issuing source and freshness are suitable |
| Experience preferences | **timezone**, **theme** | Adjusting UI; typically has no security impact |

Names and semantics of custom claims must be defined. Do not assume **locale**, **timezone**, **customer_tier**, or **display_name** are standard JWT claim names.

A claim may be purely informational in one API yet have security impact in another. For example, **customer_tier** might only choose UI styling in a customer portal, yet affect purchase limits in a payment service. If a claim is used in a sensitive decision, bring it into that consumer's security contract: specify the issuer, contextual requirement, source of truth, lifetime, and validation rules.

## 5. Distinguishing Supplemental Claims from Default Data

### 5.1. Absent, Null, Empty, and Default Are Four Distinct States

When a claim is absent, do not automatically treat it as equivalent to **null**, an empty string, an empty array, or a default value.

| State | Example | Semantics to Specify |
| --- | --- | --- |
| Absent | No **display_name** key | Issuer did not provide the claim |
| Null | **display_name** has JSON value null | Claim is present with null value |
| Empty string | **display_name** is empty string | Claim is present with empty string |
| Empty array | **roles** is empty array | Claim is present with empty list |
| Default value | **locale** has value **en** | A specific value emitted per default convention |

If **display_name** is optional but allows only non-empty strings when present, a token with an empty string is still invalid. If **roles** is optional and an empty array means "no roles," the schema must permit it and consumers must clearly understand that meaning.

### 5.2. Never Auto-Fill Default Values for Security Claims

Suppose an API requires **tenant_id**, yet the token lacks this claim. If the API automatically fills in a default tenant like **tenant_public**, a token lacking context could access the wrong data. Likewise, never default **is_admin = true**, **verified = true**, or **roles = ["user"]** when a claim is absent.

Default values are suitable only for non-sensitive data when explicitly specified by contract. For security decisions, missing required information must result in denial or another predefined lookup/authorization flow.

## 6. When an Optional Claim Is Present, It Must Still Be Validated

Optional only means the claim may be omitted. It does not exempt the claim from validation:

1. **Claim name:** must match the defined name; do not auto-map similar-looking names.
2. **JSON type:** strings must be strings, numbers must be numbers, arrays must contain correctly typed elements.
3. **Value constraints:** length, range, enum, format, and item-count limits.
4. **Issuing source:** the issuer must be authorized to assert that information.
5. **Consumption context:** audience and token type must match.
6. **Freshness:** values may become stale before token expiration.
7. **Intended purpose:** do not turn a display claim into proof of authorization unless permitted by contract.

For example, **display_name** is optional and typed as string. The following token has the claim present with the wrong type:

```json
{
  "iss": "https://identity.example.org",
  "sub": "user_42",
  "aud": "https://api.orders.example.org",
  "exp": 1893456900,
  "display_name": 42
}
```

If the schema requires **display_name** to be a string, the token fails the schema. Do not ignore type errors just because a claim is optional. A profile may allow ignoring invalid non-security claims, but that behavior must be explicitly documented; the safe default is to reject tokens that do not conform to the schema.

## 7. Determining Required vs. Optional by Token Type

A system may issue multiple token types for different purposes. Avoid using one overly broad generic schema and letting every consumer guess.

Example:

| Token Type | Required Claims per Illustrative Profile | Supplemental Claims |
| --- | --- | --- |
| Orders API access token | **iss**, **sub**, **aud**, **exp**, **tenant_id** | **scope**, **jti**, **locale**, **display_name** |
| Machine-to-machine access token | **iss**, **sub** representing client, **aud**, **exp**, **client_id** | **scope**, **jti**, system metadata |
| Single-transaction token | **iss**, **sub**, **aud**, **exp**, **transaction_id** | **correlation_id**, transaction description |
| Login identity display token | Per specific identity protocol/profile | **name**, **locale**, avatar if permitted |

These are design examples, not a universal standard list. In particular, OpenID Connect ID tokens and access tokens serve different purposes; consumers must apply the right profile and never arbitrarily accept an ID token as an API access token.

### 7.1. Required by Token vs. Required by Operation

Distinguish two levels:

- **Required in the token profile:** the claim must exist in every token of that profile.
- **Required for the operation:** the claim must be present when performing a specific action.

For example, **department_id** may be optional in an access token because not every API needs it. However, an endpoint reading HR data may require **department_id** or look up current department membership. If the claim is absent, the endpoint must not infer access; it can query an authoritative source or deny the request.

### 7.2. Optional Claims Are Not an Unbounded Extension Mechanism

A schema may allow extra claims to support evolution. Still, consumers should only use names they understand and are authorized to trust. Unknown claims may be ignored per compatibility policy, but must never be fed automatically into authorization decisions.

If an extension claim becomes essential to an API or a security decision, update the contract, schema, and compatibility version. Never let an optional field silently become mandatory in code without a contract update.

## 8. Example: Designing a Contract for a Multi-Tenant API

Suppose the orders API accepts access tokens. The contract defines:

| Claim | Requirement Level | Type | Purpose |
| --- | --- | --- | --- |
| **iss** | Required | String | Identify trusted issuer |
| **sub** | Required | String | Subject identifier within issuer scope |
| **aud** | Required | String or array of strings | Restrict target API receiving the token |
| **exp** | Required | NumericDate | Limit acceptance window |
| **tenant_id** | Required | Non-empty string | Token's tenant context |
| **scope** | Optional in profile; needed for scope-protected endpoints | String per contract | Granted operation scope |
| **jti** | Optional in profile; required if per-token controls apply | String | Identify JWT for tracking/revocation |
| **display_name** | Optional | Non-empty string when present | Display user name |
| **locale** | Optional | String from supported locale set | Select display language |

A minimal token could be:

```json
{
  "iss": "https://identity.example.org",
  "sub": "user_42",
  "aud": "https://api.orders.example.org",
  "exp": 1893456900,
  "tenant_id": "tenant_17"
}
```

An extended token could add supplemental claims:

```json
{
  "iss": "https://identity.example.org",
  "sub": "user_42",
  "aud": "https://api.orders.example.org",
  "exp": 1893456900,
  "tenant_id": "tenant_17",
  "scope": "orders:read orders:create",
  "jti": "jwt_7b21",
  "display_name": "An Nguyen",
  "locale": "vi-VN"
}
```

If **display_name** is absent, the API can still process order business logic. If **tenant_id** is absent, the token fails the profile. If **scope** is absent, an endpoint requiring scope must reject the request or apply an alternative authorization evaluation specified by the contract. Never treat a missing scope as "unrestricted."

If **jti** is optional in the profile yet an endpoint requires per-token revocation checks, that endpoint needs **jti** or another session identifier mechanism. This requirement must be specified upfront so the issuer knows what to emit.

## 9. Handling Missing or Invalid Claims

A clear handling flow prevents APIs from interpreting missing data differently:

| Claim State | Handling per Contract |
| --- | --- |
| Required is missing | Reject token |
| Conditional is missing when condition applies | Reject context or request |
| Optional is missing | Proceed if independent; if supplemental feature needs it, look up or omit feature |
| Optional is present with wrong type | Reject per schema or handle per published error policy |
| Claim value is outside allowed domain | Reject or do not use claim per explicit rules |
| Unknown claim not understood by consumer | Ignore if profile permits; never use to grant access |
| Necessary claim contains stale data | Query authoritative source or reject per policy |

### 9.1. Fail Closed for Security-Relevant Information

If a decision requires **tenant_id**, **scope**, or a specific permission assertion that the consumer cannot verify, never allow by default. Depending on the situation, the API can:

- Reject because the token is invalid or does not conform to the profile.
- Deny access because the subject failed to prove authorization.
- Return a service dependency error if a mandatory lookup source is temporarily unavailable.
- Require another defined authentication/authorization flow.

Distinguishing token errors, authentication errors, authorization errors, and service errors helps clients respond properly. Not every case should return the same error code.

### 9.2. Do Not Log Full Tokens

When a required claim is missing or wrongly typed, logs should record token type, verified issuer if available, failing claim name, correlation ID, and outcome. Avoid logging the full JWT or claims containing personal data, secrets, or sensitive information.

## 10. Managing Contract Changes

### 10.1. Adding an Optional Claim

Adding an optional claim is usually more compatible than adding a required claim, but only if older consumers have an appropriate unknown-claims policy. If a consumer uses a strict schema with **additionalProperties: false**, new tokens may be rejected even though the new claim is optional.

Before releasing, confirm:

1. Do older consumers reject unknown claims?
2. Could the new claim inadvertently affect security decisions?
3. Are the data type and semantics documented?
4. Could the claim expose data or make tokens too large?
5. Do issuer and consumers need synchronized deployment?

### 10.2. Promoting Optional to Required

This change can invalidate older tokens. Steps needed:

1. Define the new profile/schema version.
2. Update the issuer to always emit the new claim.
3. Update consumers and test old/new tokens.
4. Wait for older tokens to expire or execute a revocation/transition plan.
5. Enforce the required rule only after the published compatibility date.

Never silently change a contract actively used by multiple consumers.

### 10.3. Removing an Optional Claim

Consumers may already rely on an optional claim for display or optimization. Before retiring it, verify whether any consumer depends on the claim. If the claim has become a business condition, move the dependency to an explicit contract or an authoritative data source.

### 10.4. Schema Versions Must Be Selected from Trusted Context

If multiple schemas coexist, the consumer must know which profile applies based on issuer, audience, token type, or registered configuration. Never let an unverified version field pick a looser schema. Even after token verification, the version claim must still belong to the accepted set for that issuer and audience.

## 11. Common Misconceptions

| Misconception | Correct Understanding |
| --- | --- |
| Registered claims are always required | Registered only means the name is registered; required is defined by the profile |
| Custom claims are always optional | Custom claims can be required if the application contract mandates them |
| Optional claims may have any type | Optional only allows absence; when present, schema rules still apply |
| Missing claim equals null | Absent, null, empty, and default are distinct states |
| Missing scope means full access | Missing permission info must never become unrestricted access |
| Display claims never affect security | Another consumer may use the same claim for sensitive decisions; evaluate per contract |
| Unknown claims must always reject the token | Unknown-claim policy depends on profile; never use unknown claims to grant access |
| Having all required claims makes a token trustworthy | Still must verify signature, issuer, audience, timestamps, and semantics |

## 12. Self-Check Scenario

An access token for a multi-tenant API requires **iss**, **sub**, **aud**, **exp**, and **tenant_id**. **display_name** and **locale** are optional. **scope** is not mandatory across the whole profile, but the order-reading endpoint requires **orders:read**.

A received token has all required claims and **locale = "vi-VN"**, but lacks **display_name** and lacks **scope**.

**Question 1:** Does the token satisfy the profile?

**Answer:** Possibly yes, if all required claims are valid and the profile allows **scope** to be absent. **display_name** and **locale** are optional; omitting **display_name** does not invalidate the token.

**Question 2:** Can the order-reading endpoint be allowed?

**Answer:** No, per the stated endpoint contract. The endpoint requires **orders:read**, while the token provides neither that scope nor an alternative contract-defined authorization mechanism. A token valid at the profile level does not mean every operation is permitted.

**Question 3:** If **display_name** appears with value null, should the API treat it as absent?

**Answer:** Only if the schema/contract permits null or explicitly defines a conversion rule. If the schema requires a non-empty string when present, null is a type error and must be handled as a schema violation.

## 13. Takeaways

Define required, optional, and conditional rules per token type, issuer, and audience. Required claims must be present and valid; optional claims may be absent yet still must be validated when present; conditional claims must follow published conditions. Keep token-profile requirements separate from operation-specific requirements.

Supplemental claims can enhance user experience or provide context, but they do not automatically constitute proof of authorization. When a decision needs information absent from the token, the consumer must query an authoritative source or deny per policy. **Never turn the absence of a claim into a default privilege.**

## References

- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): JWT Claims Set, registered claim names, and application-defined claim rules.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): best practices for validating tokens, issuers, audiences, and avoiding token-type confusion.
- [RFC 9068 — JSON Web Token (JWT) Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access token profile with specific claim requirements.
- [RFC 8259 — The JavaScript Object Notation (JSON) Data Interchange Format](https://www.rfc-editor.org/rfc/rfc8259): JSON data types and object/array representation.
