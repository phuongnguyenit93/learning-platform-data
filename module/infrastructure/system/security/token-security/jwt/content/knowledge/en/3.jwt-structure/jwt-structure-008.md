# JSON Data Types, Null Values, and Missing Properties

## 1. Why Do JSON Data Types and Values Matter in JWT?

JWT carries information called *claims*. For a typical JWT, claims are represented as a **JSON object**. JSON does not merely have names and values; each value also has a specific data type. A claim can be a string, number, boolean, null, object, or array.

When a system receives a token, successfully parsing JSON is not enough. The application needs to check:

- Whether the claim exists.
- Whether the claim has the exact data type specified by the specification or application contract.
- Whether the value falls within the permitted domain.
- Whether null, empty, or default values are acceptable in that context.

For example, the following payloads are not equivalent:

~~~json
{"active": true}
~~~

~~~json
{"active": "true"}
~~~

~~~json
{"active": 1}
~~~

~~~json
{"active": null}
~~~

They contain a boolean, string, number, and null respectively. If an application checks values using loose type coercion, systems may interpret tokens differently and introduce authentication or authorization bugs.

**Principle:** validate data types before using claims. Do not automatically convert a string to a number, a number to a boolean, or null to a default value unless the application contract explicitly specifies it.

## 2. The Six Value Types in JSON

JSON defines the following value types:

| JSON type | Example | Meaning |
| --- | --- | --- |
| **String** | `"customer-42"` | Character string |
| **Number** | `1893456300`, `19.5` | Numeric value |
| **Boolean** | `true`, `false` | True/false value |
| **Null** | `null` | Explicitly represented null value |
| **Object** | `{"region":"apac"}` | Collection of name/value pairs |
| **Array** | `["reader","auditor"]` | Ordered list of values |

Example of a JWT Claims Set combining multiple types:

~~~json
{
  "iss": "https://identity.example",
  "sub": "customer-42",
  "active": true,
  "login_count": 12,
  "profile": {
    "region": "apac",
    "verified": false
  },
  "roles": ["reader", "auditor"],
  "middle_name": null
}
~~~

In the example:

- `iss` and `sub` are strings.
- `active` and `profile.verified` are booleans.
- `login_count` is a number.
- `profile` is a nested object.
- `roles` is an array of strings.
- `middle_name` is present, with a value of `null`.

JSON has no dedicated types for date, timestamp, UUID, or binary. Those data items must be represented according to protocol conventions, usually as a string or number. For instance, JWT time claims use NumericDate rather than arbitrary date/time strings.

## 3. Distinguishing Missing Properties, Null, and Empty Values

This is one of the most error-prone areas when handling claims. A property can be in several distinct states:

~~~json
{}
~~~

~~~json
{"middle_name": null}
~~~

~~~json
{"middle_name": ""}
~~~

~~~json
{"middle_name": "An"}
~~~

These cases carry different meanings:

| State | Example | Interpretation |
| --- | --- | --- |
| **Missing property** | Object lacks `middle_name` | That claim is absent from the object |
| **Property present with null** | `middle_name` has value `null` | Claim exists and its value is explicitly set to `null` |
| **Empty string present** | `middle_name` is `""` | Claim is a string of length 0 |
| **Non-empty string present** | `middle_name` is `"An"` | Claim is a string with specific content |

Some business systems may define a missing property as "not provided," `null` as "known to have no value," and an empty string as a specific string value. Other systems may disallow `null` or empty strings. **JSON and JWT do not dictate the business semantics of these states**; the claim contract must define them.

### Do Not Use Truthy/Falsy Checks in Place of Presence Checks

Some languages offer truthy/falsy value checks. This style of check can conflate several distinct values:

- boolean `false`.
- number `0`.
- empty string `""`.
- `null`.
- non-existent property.

Those values are not equivalent. For example, `false` can be a valid answer; `login_count` of `0` can be a valid login count; an empty `scope` can denote zero scopes under an application contract. Do not treat them as missing properties if the specification does not state so.

The proper check consists of two conceptual steps:

1. Check whether the object contains the claim name.
2. If present, check whether the type and value satisfy the contract.

## 4. `null` Is Not `false`, `0`, or an Empty String

The following values have different meanings and types:

~~~json
{
  "enabled": false,
  "retry_count": 0,
  "label": "",
  "comment": null
}
~~~

| Value | Type | Can represent |
| --- | --- | --- |
| `false` | Boolean | Disabled or off state |
| `0` | Number | Quantity equal to zero |
| `""` | String | Empty string |
| `null` | Null | Explicit null value |

Do not collapse all of the above values into a single "absent" state. If a claim serves a security role, ambiguity can change decision outcomes:

- `enabled` as `false` may require denying a feature.
- `enabled` missing may mean the token violates the contract.
- `enabled` as `null` may be invalid data.
- `enabled` as the string `"false"` is not the boolean `false`.

An application must explicitly define whether each claim allows `null`, whether it allows empty values, and what default value applies. For claims affecting identity, expiration, or permissions, enforce explicit rules and reject mistyped data instead of guessing.

## 5. Data Types of Registered Claims

RFC 7519 defines several standard claim names and their corresponding data types. These claims **are not required to appear in every JWT**; the specific application or profile dictates which claims are needed.

| Claim | Data type per JWT | Meaning and validation |
| --- | --- | --- |
| **iss** | String | Issuer; compare against trusted configured issuers |
| **sub** | String | Subject; interpret per issuer convention |
| **aud** | String or array of Strings | Audience; token must be intended for the processing service |
| **exp** | Number (NumericDate) | Expiration; reject when current time is at or after expiration |
| **nbf** | Number (NumericDate) | Not valid before this time; reject if current time is still prior to threshold |
| **iat** | Number (NumericDate) | Issued at time; used to evaluate token age per policy |
| **jti** | String | Token identifier; can support revocation or anti-replay when stateful mechanisms exist |

Points to remember:

- `iss`, `sub`, and `jti` are strings; a number or object cannot substitute.
- `aud` accepts a single string or an array of strings. If an array, the receiving service must appear in the audience set per applicable rules.
- `exp`, `nbf`, and `iat` use NumericDate, meaning seconds since the Unix epoch. The specification permits fractional numeric values; applications must handle them according to their timing rules.
- `exp` is an optional claim in the base JWT definition. A security profile may require every access token to include `exp`; if missing, reject per that profile.
- If a time claim is present as `null` or a string, it no longer conforms to the NumericDate type and must be rejected.

### Correctly Typed and Mistyped Examples

Correctly typed JWT Claims Set:

~~~json
{
  "iss": "https://identity.example",
  "sub": "customer-42",
  "aud": ["orders-api"],
  "iat": 1893456000,
  "exp": 1893456300
}
~~~

Mistyped claims for the corresponding fields:

~~~json
{
  "iss": 123,
  "sub": null,
  "aud": 42,
  "iat": "1893456000",
  "exp": null
}
~~~

The second JSON object may be syntactically valid JSON, but it does not satisfy the required data types for these registered claims. **Successful JSON parsing does not equate to valid JWT claims.**

## 6. `aud`: Strings and Arrays Must Not Be Confused

The `aud` claim can be a string or an array of strings:

~~~json
{"aud":"orders-api"}
~~~

~~~json
{"aud":["orders-api","profile-api"]}
~~~

Both forms can be valid. A JWT validator must handle both per specification and then check its own audience.

The following forms are invalid in type:

~~~json
{"aud": 7}
~~~

~~~json
{"aud": ["orders-api", 7]}
~~~

~~~json
{"aud": null}
~~~

Do not coerce numbers into strings or silently ignore mistyped elements. If an element in the array is not a string, the data violates the `aud` claim's type and must be rejected under strict policy.

Also do not assume every JWT uses the same single audience. A token can target multiple recipients; each service must only accept the token if its own identifier appears in the audience per applicable rules.

## 7. Data Types of Application-Defined Claims

Beyond registered claims, applications can define custom claims. Example:

~~~json
{
  "tenant_id": "tenant-17",
  "roles": ["reader", "auditor"],
  "permissions": ["orders:read", "profile:view"],
  "mfa_verified": true,
  "risk_score": 0.12
}
~~~

JWT does not automatically enforce universal data types for all custom claims. The application contract must specify:

| Application claim | Type chosen in example | Rules that may be needed |
| --- | --- | --- |
| `tenant_id` | String | Non-empty; belongs to a valid tenant |
| `roles` | Array of Strings | Each role belongs to an allowlist |
| `permissions` | Array of Strings | Each permission has a defined name and scope |
| `mfa_verified` | Boolean | Only `true` when multi-factor verification conditions are met |
| `risk_score` | Number | Within allowed range, e.g., from 0 to 1 |

This is an example application-defined contract, not a default JWT rule. Another system may choose different types, but issuer and recipient must agree.

### Do Not Infer Types From Claim Names

The name `roles` does not automatically prove the value must be an array; the name `active` also does not automatically prove a boolean type. A schema or contract document is needed to define types and value domains.

For claims impacting authorization, specify:

- Exact data type.
- Whether it is required or optional.
- Whether `null` is allowed.
- Whether empty arrays or empty strings are allowed.
- Value range, string length, and maximum element count.
- Meaning of values per issuer, audience, and token type.

## 8. Missing, Null, and Optional Claims in Security Policy

Base JWT permits many registered claims to be optional. However, "optional in the specification" does not mean "every application should skip checking it."

For example, an access token profile might require:

| Claim | Example profile requirement | When missing | When null / wrong type |
| --- | --- | --- | --- |
| `iss` | Required | Reject | Reject |
| `sub` | Required | Reject | Reject |
| `aud` | Required | Reject | Reject |
| `exp` | Required by profile | Reject | Reject |
| `iat` | Optional | Per policy | Reject if present with wrong type |
| `jti` | Optional | Per policy | Reject if present with wrong type |

This is only an example of an application-defined profile, not a mandatory requirement for all JWTs. When defining a profile, clearly distinguish:

- **Optional:** claim may be absent.
- **Required:** claim must be present.
- **Nullable:** claim may be present with value `null`.
- **Non-null:** if present, must not be `null`.
- **Empty allowed:** empty string or array may be accepted.
- **Non-empty:** requires value to have content or elements.

A claim can be optional yet non-null when present. For instance, `iat` may not be required in a profile, yet if present it must be a valid NumericDate. Do not confuse optional with nullable.

### Fallback Policies Must Be Explicitly Defined

If a claim is missing, the system can reject or use a default value per profile. For security-sensitive claims like permissions, issuer, audience, or expiration, automatically assigning broad defaults can open unintended access.

For example, if `roles` is missing, never automatically assign a privileged default role. If `mfa_verified` is missing, never interpret it as `true`. Safe behavior must be pre-defined and consistent across all token-receiving services.

## 9. Numbers, NumericDate, and Representation Limits

JSON Number can represent integers or decimals. JWT uses Number for NumericDate:

~~~json
{
  "iat": 1893456000,
  "nbf": 1893456000,
  "exp": 1893456300
}
~~~

NumericDate is measured in seconds since `1970-01-01T00:00:00Z`. Never confuse seconds with milliseconds. For instance, a timestamp in milliseconds will be roughly one thousand times larger than the expected NumericDate.

The following forms differ in type or value:

~~~json
{"exp": 1893456300}
~~~

~~~json
{"exp": "1893456300"}
~~~

~~~json
{"exp": 1893456300000}
~~~

- The first form is a Number representing seconds as in the example.
- The second form is a String, violating the NumericDate type.
- The third form is a Number, likely milliseconds used by mistake, causing massive skew in the expiration time.

Some numeric processing environments use finite precision. If an application claim contains very large integers, assess rounding risks and choose an appropriate representation. For standard NumericDate, check bounds and precision per library and timing policy.

## 10. Nested Arrays and Objects

JSON permits nested arrays and objects in claims. Example:

~~~json
{
  "profile": {
    "region": "apac",
    "verified": true
  },
  "permissions": [
    "orders:read",
    "profile:view"
  ]
}
~~~

Successful parsing does not mean every nested structure is acceptable to the application. Specify:

- Whether deeply nested objects or arrays are permitted.
- Maximum depth and maximum size.
- Element types within arrays.
- Valid property names within objects.
- Whether `null` is allowed inside elements.
- Whether duplicate elements are accepted.

For example, if `permissions` is defined as an array of strings, the following data must be rejected:

~~~json
{
  "permissions": ["orders:read", null, 12]
}
~~~

Do not discard mistyped elements and continue authorization. Silent filtering can cause different components to interpret the same token differently.

## 11. Duplicate Claim Names and Parser Interpretation

A JSON object can be crafted with two properties sharing the same name:

~~~json
{
  "role": "reader",
  "role": "admin"
}
~~~

Parsers can handle duplicate names differently: keeping the first value, keeping the last value, or rejecting. RFC 7519 specifies that claim names in a JWT Claims Set must be unique; the parser must either reject duplicate names or use the lexically last member in the JSON text. For security systems, rejecting duplicate names is the clearest and easiest-to-control choice.

Similarly, JOSE header parameters must follow the unique-name rules of their corresponding specification. Avoid situations where a verification component uses the first `role` value while an authorization component uses the last value.

## 12. Claim Type and Value Validation Flow

~~~mermaid
flowchart TD
    A["Signature verification or JWE decryption succeeded"] --> B["Parse JWT Claims Set"]
    B --> C{"Valid JSON object?"}
    C -- "No" --> X["Reject"]
    C -- "Yes" --> D["Check claim names and duplicate names"]
    D --> E{"Required claims present?"}
    E -- "No" --> X
    E -- "Yes" --> F["Validate data types"]
    F --> G{"Types right and null policy valid?"}
    G -- "No" --> X
    G -- "Yes" --> H["Check value ranges, time, and audience"]
    H --> I{"Values satisfy profile?"}
    I -- "No" --> X
    I -- "Yes" --> J["Apply authorization"]
~~~

Processing order matters:

1. Complete JWS verification or JWE authenticated decryption before trusting the payload.
2. Parse payload into a JSON object using a parser with deterministic behavior.
3. Reject invalid structures, duplicate claim names, or out-of-bounds data.
4. Verify the presence of every required claim.
5. Verify exact data types, including `null` and empty-value rules.
6. Verify value ranges, time claims, issuer, audience, and profile-specific rules.
7. Only then use claims as input for authorization.

If a JWT library automatically converts types or exposes claims through convenience APIs, verify the library's actual behavior. Never assume an API returning a string proves the original token contained a JSON string; conversion may occur in the library layer.

## 13. Example: A Permission Claim Missing or Mistyped

An orders API expects a payload matching this contract:

~~~json
{
  "iss": "https://identity.example",
  "sub": "customer-42",
  "aud": "orders-api",
  "exp": 1893456300,
  "permissions": ["orders:read"]
}
~~~

The following cases must be handled differently:

| Abbreviated payload | Status | Handling per example contract |
| --- | --- | --- |
| `permissions` absent | Required claim missing | Reject |
| `permissions` is `null` | Wrong type / non-nullable | Reject |
| `permissions` is string `"orders:read"` | String instead of array | Reject |
| `permissions` is `[]` | Right array type but empty | Zero permissions; deny action requiring permission |
| `permissions` is `["orders:read"]` | Right type and has permission | May proceed after other checks |
| `permissions` is `["orders:read", 7]` | Contains mistyped element | Reject entire claims under strict policy |

An API should not automatically convert strings into arrays, skip mistyped elements, or treat `null` as an empty array if the contract does not allow it. Consistent handling reduces authorization bugs and discrepancies across components.

## 14. Common Mistakes

| Mistake | Consequence | Remediation |
| --- | --- | --- |
| Treating missing property and `null` as the same | Loses distinction between data states | Check presence and value separately |
| Using truthy/falsy to validate claims | Conflates `false`, `0`, empty string, and `null` | Validate types and presence explicitly |
| Coercing string to number | Accepts schema-violating data | Reject mistyped data |
| Treating `"false"` as boolean `false` | Validation logic can misfire | Only accept JSON booleans |
| Treating string `exp` as NumericDate | Incorrect expiration validation | Require JSON Number per JWT |
| Confusing seconds and milliseconds | Token may expire at the wrong time | Enforce NumericDate in seconds |
| Ignoring mistyped elements in arrays | Components may interpret permissions differently | Reject claims failing schema |
| Assigning default privileges when claim is missing | Can grant unintended permissions | Define safe fallbacks; default to deny when needed |
| Not handling duplicate claim names | Parsers may select different values | Reject duplicate names |
| Assuming all standard claims are mandatory | Rejects tokens valid under other profiles | Distinguish JWT base spec from application profiles |
| Assuming optional claims are always nullable | Unintentionally loosens schema | Specify optional and nullable separately |

## 15. Checklist for Building a Claims Contract

For each claim, define:

- Claim name and meaning.
- Whether the claim is registered or application-defined.
- Exact JSON type.
- Whether the claim is required or optional.
- Whether `null` is allowed when present.
- Whether empty strings, empty arrays, or empty objects are allowed.
- Value range, length, and maximum element count.
- Handling when missing or mistyped.
- Whether the claim is used for authentication, context, or authorization.
- Which profile, issuer, and audience enforce that contract.

**Key takeaway:** Missing property, `null`, `false`, `0`, empty string, and empty array are distinct states. JWT registered claims have specified data types; custom claims require an explicit contract. A payload can parse cleanly yet still be invalid under a security profile. Verify the cryptographic protection first, then validate presence, type, null policy, and value range of every claim before using it.

### Standard References for Further Reading

- **RFC 7519 — JSON Web Token (JWT):** JWT Claims Set, registered claims, data types, and unique claim names.
- **RFC 8259 — The JavaScript Object Notation (JSON) Data Interchange Format:** JSON data types, object, array, number, string, boolean, and null.
- **RFC 8725 — JSON Web Token Best Current Practices:** JWT verification, claim validation, and safe handling.
- **RFC 7515 — JSON Web Signature (JWS):** verifying signatures before trusting payload.
- **RFC 7516 — JSON Web Encryption (JWE):** authenticated decryption before using plaintext.
