# Handling Duplicate Claims, Case Variants, and Ambiguous Data

JWTs carry claims as JSON, so how a system parses JSON directly affects security decisions. A payload might contain the same property name multiple times, names differing only in letter casing, or the same value represented with different data types. If a gateway, verification library, and business service interpret the payload differently, they may reach different conclusions about identity and access rights.

This lesson belongs to the **Claims Design** chapter of the **Security – JSON Web Token (JWT)** module. The content applies across all platforms and languages: from JSON/JWT rules and how parsers handle ambiguous data to claims schema design, consistent verification, and testing against parser differentials.

## 1. Why Is Ambiguous Data in Claims a Security Problem?

A JSON object is represented as name–value pairs. If an object admits multiple interpretations, two components can interpret the exact same token differently.

Example:

~~~json
{
  "sub": "user-42",
  "role": "user",
  "role": "admin"
}
~~~

One parser might keep the first occurrence, another might keep the last occurrence, and another might reject duplicate-key JSON. If the gateway sees role as user while the downstream service sees role as admin, two security layers disagree about the subject.

Common ambiguity categories:

1. **Duplicate member names:** a JSON object contains the same property name multiple times.
2. **Case variants:** names differing only in letter casing, e.g., role and Role.
3. **Escaped member names:** the same name written using literal characters or Unicode escapes, e.g., iss and \u0069ss.
4. **Type ambiguity:** the same claim represented as string, number, boolean, array, or null across different tokens.
5. **Conflicting claims:** multiple differently named claims expressing the same security concept, e.g., role, roles, groups, and permissions.
6. **Parser differential:** components processing identical data with different parsing, normalization, or type-coercion rules.

In authentication and authorization, ambiguous data can lead to:

- Bypassed permission checks or privilege escalation.
- Wrong issuer, subject, audience, or token type.
- Conflicting decisions between API gateway and resource server.
- Wrong account or tenant binding.
- Bypassed expiration, required claims, or revoked claims.
- Difficult incident investigations because logs and business services record different values.

## 2. JSON and JWT Rules on Duplicate Property Names

### 2.1. JSON Recommends Object Member Names Be Unique

Per RFC 8259, member names within a JSON object should be unique. When an object has repeated names, parser behavior varies: some keep the last value, some keep the first value, some raise an error, and some return all name/value pairs.

Example of duplicate-key JSON:

~~~json
{
  "iss": "https://identity.example.org",
  "iss": "https://attacker.example.net"
}
~~~

The JSON may be accepted by some libraries, yet components do not necessarily agree on the issuer value.

### 2.2. JWT Requires Claim Names to Be Unique

RFC 7519 specifies that Claim Names within a JWT Claims Set **MUST be unique**. A JWT parser must either:

- Reject JWTs with duplicate Claim Names; or
- Use a JSON parser that returns only the lexically last duplicate member name, as specified in Section 15.12 (Object) of ECMAScript 5.1.

Thus, JWT has a stricter rule than JSON's general recommendation. Even though the standard permits last-member-wins behavior, the safest and most interoperable policy in modern systems is to **reject any object with duplicate names**, especially when tokens pass through multiple parsers or security components.

The uniqueness rule also applies to the JOSE Header. RFC 7515 requires parameter names in the JOSE Header to be unique; recipients must reject duplicate parameters or use a parser returning the last member per the rules stated in the standard.

### 2.3. Do Not Check Duplicates Only at the Top-Level Payload

Payloads may contain nested objects:

~~~json
{
  "iss": "https://identity.example.org",
  "sub": "user-42",
  "profile": {
    "department": "sales",
    "department": "finance"
  }
}
~~~

If the application uses the profile object in permission decisions, nested duplicates still produce conflicting interpretations. Enforce strict JSON policies across every object in the payload, including nested objects and objects inside arrays.

## 3. Distinguishing Duplicate Names from Case Variants

### 3.1. Claim Names Are Case-Sensitive

JWT Claim Names are case-sensitive strings. Therefore:

~~~json
{
  "sub": "user-42",
  "Sub": "admin",
  "SUB": "root"
}
~~~

Under JSON/JWT naming rules, sub, Sub, and SUB are three distinct names, not one repeated claim. However, this design easily causes confusion if libraries or business layers apply case-insensitive comparisons.

Example:

- The JWT validator looks up exact sub and gets user-42.
- An automatic mapping layer lowercases property names, causing Sub or SUB to collide with sub.
- A business layer picks a different value depending on mapping order.

As a result, components can associate the request with different subjects.

**Rule:** preserve exact claim names per the standard and defined profile; never automatically lowercase, uppercase, or case-fold claim names prior to verification and use.

### 3.2. Case Variants Are Not Alternate Spellings of Registered Claims

Registered claims have canonical names:

| Canonical Name | Case Variants | Meaning |
| --- | --- | --- |
| iss | ISS, Iss | Issuer |
| sub | SUB, Sub | Subject |
| aud | AUD, Aud | Audience |
| exp | EXP, Exp | Expiration time |
| nbf | NBF, Nbf | Not before |
| iat | IAT, Iat | Issued at |
| jti | JTI, Jti | JWT ID |

Only the exact canonical name carries the corresponding registered claim semantics. EXP does not replace exp; Sub does not replace sub. If an application's profile does not define case-variant claims, never use them as inputs to security decisions.

To prevent confusion, use an allowlist schema for permitted claims and reject names closely resembling known privileged claims if they appear outside the contract.

### 3.3. Do Not Auto-Normalize Claim Names

The following operations can alter how names are identified:

- Converting entire names to lowercase or uppercase.
- Trimming leading/trailing whitespace.
- Unicode normalization.
- Accent-insensitive or homoglyph-insensitive comparison.
- Swapping hyphens, underscores, or dots by custom convention.

JSON compares member names as Unicode strings; JWT Claim Names are case-sensitive. Names with visually similar Unicode characters are not necessarily the same string. For example, a standard Latin character and a visually similar Cyrillic character have different code points.

In claims design, prefer ASCII names per the published profile. For public claim names, use collision-resistant names such as URIs per RFC 7519; for private claim names, align schemas between issuer and resource server. Never normalize names in one layer while keeping them raw in another.

## 4. Unicode Escapes Can Create Duplicate Names After Parsing

JSON permits representing characters via Unicode escapes. Thus, two differently written texts can decode to the exact same member name.

Example:

~~~json
{
  "iss": "https://identity.example.org",
  "\u0069ss": "https://attacker.example.net"
}
~~~

The Unicode escape in the second name decodes to the letter i. After JSON string unescaping, both names become iss. Hence this is a duplicate member name semantically, even though the raw byte sequences in JSON differ.

A naive check scanning raw text for iss before unescaping will miss this case. Duplicate detection must run on **member names after JSON escapes have been decoded**, before the application uses the object for authentication or authorization.

### 4.1. Unicode Normalization and Lookalike Characters

Do not automatically apply Unicode normalization to treat claim names as equivalent unless the profile specifies explicit rules. JSON/JWT do not treat visually similar strings as the same name by default.

The practical risk is that operators struggle to tell names apart visually while parsers compare by code point. To avoid this:

- Prefer ASCII claim names.
- Do not create private claims using visually confusable characters.
- Do not let arbitrary claim names directly influence permissions.
- Display claim names in escaped/code-point form in audit tools when investigating.
- Use explicit schemas to accept only defined names.

## 5. Parser Differential: One Token, Multiple Interpretations

A parser differential occurs when two components interpret the same JSON/JWT differently. This risk is especially critical when tokens traverse gateways, proxies, authorization middleware, business services, or multiple programming languages.

### 5.1. Differences in Duplicate Handling

Consider the payload:

~~~json
{
  "sub": "user-42",
  "role": "user",
  "role": "admin"
}
~~~

Suppose:

| Component | Assumed Handling | Role Value |
| --- | --- | --- |
| Gateway | Keeps first value | user |
| Business service | Keeps last value | admin |

The gateway allows the request seeing role user, yet the executing service applies role admin. If a token signed by a trusted issuer contains duplicates due to an issuance bug or crafted input, parser discrepancies become privilege vulnerabilities.

Never rely on the current parser keeping the first value or services always taking the last value. Library versions change and runtimes differ. The consistent policy should be rejecting duplicate-key JSON.

### 5.2. Differences in Case Sensitivity

A gateway may look up role by exact name, while a service's mapping layer lowercases all property names. A token with both role and Role can then collide at the service even though the gateway saw no duplicate.

The fix is preserving exact names, enforcing uniform schemas, and avoiding implicit auto-binding mechanisms for security-relevant claims.

### 5.3. Differences in Data Types

One component may require numeric exp, while another coerces strings to numbers. One component may require boolean admin: true, while another treats "true" as a truthy string. This causes divergent security decisions.

Example:

~~~json
{
  "exp": "2000000000",
  "admin": "false",
  "aud": ["https://billing-api.example.org"]
}
~~~

If one parser coerces exp from string to number while another rejects it, or if one language evaluates the string false as truthy, layers can disagree on token validity and privileges.

**Never coerce security claims.** Data types must match the published schema.

## 6. Defining Explicit Data Types for Each Claim

A JWT Claims Set is a JSON object, yet each claim has its own data type and semantics. Never leave issuers and resource servers to guess types.

### 6.1. Key Registered Claims

| Claim | Type per JWT | Verification Notes |
| --- | --- | --- |
| iss | String | Match issuer against configured identifiers |
| sub | String | Subject identifier within issuer context |
| aud | String or array of strings | Resource server must appear in audience |
| exp | NumericDate (number) | Do not accept date strings or numeric strings |
| nbf | NumericDate (number) | Verify validity start time |
| iat | NumericDate (number) | Enforce token age policy |
| jti | String | JWT identifier; does not create revocation state by itself |

These types must be validated per RFC 7519 and the token profile accepted by the API. Do not substitute null, empty strings, or other types for required claims.

### 6.2. NumericDate and Numeric Bounds

exp, nbf, and iat use NumericDate: seconds since the Unix epoch per RFC 7519. NumericDate may be an integer or contain a fractional part; do not assume all libraries handle very large numbers identically.

Risks to consider:

- A runtime may use floating-point numbers with finite precision.
- An overly large value may overflow, round, or become infinity at the application layer.
- One parser may accept string 2000000000 and coerce it, while another rejects it.
- Non-standard JSON tokens like NaN and Infinity are invalid JSON values under RFC 8259.

Choose NumericDate bounds appropriate to the system's realistic timeframe, reject out-of-range values, and apply clock skew per policy. Do not coerce strings to numbers or arbitrarily truncate decimals.

### 6.3. Audience Is String or Array, Not Any Arbitrary Type

RFC 7519 permits aud to be a single string or an array of strings. Valid examples:

~~~json
{
  "aud": "https://billing-api.example.org"
}
~~~

or:

~~~json
{
  "aud": [
    "https://billing-api.example.org",
    "https://reporting-api.example.org"
  ]
}
~~~

The following forms must not be converted automatically:

~~~json
{
  "aud": 42
}
~~~

~~~json
{
  "aud": ["https://billing-api.example.org", 42]
}
~~~

If the system's profile permits only a single audience, it can tighten general JWT rules and reject arrays. If both are accepted, normalize them into a single internal structure **after parsing and type validation**, without implicit type coercion.

### 6.4. Custom Claims Also Need a Schema

Example internal profile definition:

~~~json
{
  "tenant_id": "company-7",
  "roles": ["billing-reader"],
  "is_verified": true,
  "risk_level": 2
}
~~~

The schema must clearly state:

| Claim | Expected Type | Rules |
| --- | --- | --- |
| tenant_id | String | Non-empty; must belong to a tenant the subject is allowed to access |
| roles | Array of strings | Contains only registered roles; reject object/string substitutes |
| is_verified | Boolean | Do not convert string true/false into booleans |
| risk_level | Integer in defined range | Reject decimals, strings, or out-of-range values |

This example illustrates a schema, not registered JWT claims. Issuer and resource server must agree on schema versions and handling when new claims are added.

## 7. Missing, Null, Empty, and Default Values

The following states are not equivalent:

~~~json
{}
~~~

~~~json
{
  "tenant_id": null
}
~~~

~~~json
{
  "tenant_id": ""
}
~~~

~~~json
{
  "tenant_id": "company-7"
}
~~~

They represent respectively: absent claim, claim with null value, claim as empty string, and claim with an identifier string. If an application maps all of them to a default value, it may inadvertently grant access when data is missing.

Principles:

- Required claims must be present; reject if missing.
- If null is not permitted by the schema, reject rather than treating as absent.
- An empty string is not a valid identifier if the schema requires non-empty strings.
- Never fill in privileged default roles or tenants.
- Never use truthiness to check booleans or permissions.
- Clearly define unknown-claim handling; undefined claims must never automatically grant privileges.

## 8. Multiple Claims Expressing the Same Meaning

Not every ambiguity is a duplicate key. Two differently named claims can describe overlapping permissions:

~~~json
{
  "role": "user",
  "roles": ["admin"],
  "groups": ["superuser"],
  "permissions": ["invoice:write"]
}
~~~

JSON does not treat these as duplicate names. Yet if the gateway reads role, one service reads roles, and another infers privileges from groups, the system has multiple conflicting sources of truth.

### 8.1. Designate One Authoritative Permission Source

For every security decision, specify which claim or policy is authoritative:

- Are roles defined by the issuer or by the resource server?
- Is scope an API-call permission or merely a descriptive label?
- Is the tenant claim allowed to determine data scope?
- If role and permission conflict, which component decides?
- Must permissions be re-checked against current data sources?

Never merge privileges by picking whichever claim looks most permissive. For instance, do not take the highest privilege across role, groups, or permissions without defined precedence rules.

### 8.2. Avoid Collision-Prone Claim Names

RFC 7519 distinguishes:

- **Registered Claim Names:** names registered in the standard.
- **Public Claim Names:** names chosen in a collision-resistant manner, such as URIs.
- **Private Claim Names:** names agreed upon by parties, carrying cross-party collision risks.

In architectures integrating multiple issuers or partners, use clearly namespaced public claim names for extensions. For private claims, document schemas, owners, data types, and versions; avoid generic names like role, type, or status without uniform conventions.

## 9. JOSE Headers Must Also Be Strictly Handled

Duplication and ambiguity are not limited to payloads. JOSE Headers carry security parameters such as alg, kid, typ, cty, crit, enc, and zip.

Example of a header with duplicate alg:

~~~json
{
  "alg": "RS256",
  "kid": "trusted-key",
  "alg": "none"
}
~~~

Parsers may interpret this differently. Because alg dictates the verification algorithm, discrepancies directly impact token security.

Rules to enforce:

1. JOSE Header Parameter names must be unique.
2. Reject headers containing duplicate parameter names per safe policy.
3. Accept only algorithms in an allowlist configured outside the token.
4. Use kid only to select keys from trusted sources; never let tokens point to arbitrary key sources.
5. Check typ and token profile to distinguish token types when needed.
6. Handle crit according to supported extensions; reject unrecognized critical parameters.
7. Never reinterpret headers using different rules across gateway and resource server.

Headers may need to be parsed prior to signature verification to locate candidate keys, yet all header values remain untrusted data at that point. Use them solely within configured key/algorithm selection bounds; never grant permissions or trust issuers based on unverified headers.

## 10. Safe Claims Processing Pipeline

A secure pipeline ensures every component interprets data consistently:

~~~mermaid
flowchart TD
    A["Receive compact JWT"] --> B["Check size and structure"]
    B --> C["Parse header with strict JSON parser"]
    C --> D{"Header has duplicate/invalid members?"}
    D -- "Yes" --> X["Reject"]
    D -- "No" --> E["Select key and algorithm from trusted config"]
    E --> F["Verify signature/MAC"]
    F --> G{"Cryptography valid?"}
    G -- "No" --> X
    G -- "Yes" --> H["Parse payload with duplicate detection"]
    H --> I{"Valid JSON and unique names?"}
    I -- "No" --> X
    I -- "Yes" --> J["Validate claims schema and types"]
    J --> K{"Schema valid?"}
    K -- "No" --> X
    K -- "Yes" --> L["Check iss, aud, lifetime, and profile"]
    L --> M["Evaluate scope and resource permissions"]
    M --> N["Build security context from verified claims"]
~~~

### 10.1. Specific Verification Steps

1. **Input limits:** bound token size, JSON depth, member count, name/value length, and parse time to mitigate DoS.
2. **Strict header parsing:** reject malformed JSON, duplicate parameter names, invalid encodings, and unsupported structures.
3. **Config-driven algorithm/key selection:** unverified headers are only hints; allowlists and issuer trust reside in trusted configuration.
4. **Verify JWS/JWE:** perform cryptographic verification per token type and profile.
5. **Strict payload parsing:** detect duplicate member names after JSON escape decoding; never silently keep first/last.
6. **Schema validation:** verify required claims, exact names, types, value domains, lengths, and cross-claim relationships.
7. **Standard claim validation:** issuer, audience, expiration, not-before, issued-at, and token type per contract.
8. **Permission checks:** never use unverified claims; evaluate scope, tenant, subject, actor, and resource permissions.
9. **Normalize internally once:** only after token validity and schema are confirmed, convert claims into a strongly typed internal structure.
10. **Pass uniform verified context:** downstream services and gateways should not re-parse using different schemas or rules if a trusted security context can be passed across a protected boundary.

### 10.2. Language-Neutral Pseudocode

~~~text
function validate_access_token(compact_token, trusted_profile):
    enforce_size_and_resource_limits(compact_token)

    header = parse_json_strict(
        decode_protected_header(compact_token),
        reject_duplicate_names = true
    )

    require(header.alg in trusted_profile.allowed_algorithms)
    key = select_key_from_trusted_issuer_jwks(
        trusted_profile.issuer,
        header.kid
    )
    require(verify_jws(compact_token, key, trusted_profile.allowed_algorithms))

    payload_bytes = get_verified_payload_bytes(compact_token)
    claims = parse_json_strict(
        payload_bytes,
        reject_duplicate_names = true
    )

    validate_claim_schema(claims, trusted_profile.schema)
    require(claims.iss == trusted_profile.issuer)
    require(audience_contains(claims.aud, trusted_profile.resource_id))
    require(valid_time_claims(claims))
    require(valid_token_profile(claims, header, trusted_profile))

    context = build_typed_security_context(claims)
    return authorize_request(context)
~~~

This pseudocode illustrates principles, not a complete JWT library. Actual parse, verify, and validate functions must match the production profile, handle JWS/JWE properly, and never use unverified data for authorization.

## 11. Designing a Unified Claims Schema

A good claims schema should specify at minimum:

| Schema Attribute | Question to Answer |
| --- | --- |
| Claim name | What is the exact name? Is it case-sensitive? Is it namespaced? |
| Data type | String, number, boolean, array, or object? |
| Required/optional | May the claim be absent? Is null permitted? |
| Value domain | What are valid lengths, ranges, enums, or patterns? |
| Authoritative source | Is issuer, client, or resource server allowed to decide the value? |
| Security meaning | Is the claim used for authentication, authorization, routing, or display only? |
| Version | When the schema changes, how are legacy tokens handled? |
| Unknown handling | Are unknown claims ignored, logged, or rejected? Can they affect permissions? |

### 11.1. Illustrative Schema Profile Example

~~~yaml
token_profile: billing_access_v1
claims:
  iss:
    type: string
    required: true
  sub:
    type: string
    required: true
  aud:
    type: string_or_array_of_strings
    required: true
  exp:
    type: numeric_date
    required: true
  scope:
    type: space_delimited_string
    required: true
  tenant_id:
    type: non_empty_string
    required: true
  roles:
    type: array_of_strings
    required: false
json_policy:
  duplicate_member_names: reject
  claim_names: exact_case_sensitive
  implicit_type_coercion: reject
~~~

This is an internal profile example illustrating schema documentation; it is not a mandatory schema for all JWTs. A profile may be stricter than general JWT RFCs as long as both issuer and resource servers comply.

### 11.2. Managing Schema Changes

When adding or changing claims:

- Do not change the type of an active claim without a compatibility plan.
- Do not reuse an old claim name with a different meaning.
- Increment the profile version or use a well-defined version claim.
- Define how tokens issued before the change are handled.
- Check every resource server, gateway, analytics pipeline, and consumer that parses tokens.
- Never allow a newly introduced, unrecognized claim to alter default permissions.

## 12. Testing Ambiguous Cases

Testing must do more than confirm valid tokens pass. Craft test tokens with malformed structure, duplicate keys, case variants, and wrong data types to ensure every component enforces the same policy.

| Case | Expected Outcome |
| --- | --- |
| Duplicate iss in payload | Reject |
| Duplicate role with two different values | Reject |
| iss and \u0069ss both present | Reject after decoding JSON escapes |
| Duplicate alg in JOSE header | Reject |
| sub and Sub both present | Do not treat as same claim; reject if Sub is outside schema/allowlist |
| exp is string instead of NumericDate | Reject |
| aud is number or array mixing strings and numbers | Reject |
| admin is string false when schema requires boolean | Reject |
| Required claim is missing | Reject |
| Required claim has null or empty string value | Reject per schema |
| JSON contains NaN, Infinity, or syntax errors | Reject |
| Nested object has duplicate members | Reject |
| Gateway and resource server parse same token | Outcomes must match; ambiguous tokens rejected everywhere |
| Unknown claim attempts privilege escalation | Never used to grant privileges |

### 12.1. Parser Differential Testing

In architectures with gateways and multiple services:

1. Prepare a token corpus containing duplicate keys, escaped names, case variants, and type mismatches.
2. Run the same corpus through every component that parses or verifies tokens.
3. Compare accept/reject decisions and resulting security contexts.
4. If one component accepts a token that another rejects or interprets differently, treat it as a bug to resolve.
5. Pin parser and JWT library versions; re-run the test suite upon upgrades.
6. Test nested JSON claims, JOSE headers, and all serializations supported by the system.

The goal is a single unambiguous interpretation. In distributed systems, the simplest path is rejecting ambiguous data at the earliest verification boundary and passing an authenticated security context downstream.

## 13. Real-World Scenarios

### Scenario A — Gateway and Service Pick Different Roles

The issuer emits a payload containing two role claims. The gateway keeps the first value, user; the downstream service keeps the last value, admin. The gateway lets the request through, and the service executes with admin privileges.

**Lesson:** duplicate claim names must be detected and rejected; never rely on parser defaults.

### Scenario B — Capitalized Claim Mapped onto Standard Claim

A token contains sub and Sub. The validator uses case-sensitive comparison, while a mapping layer lowercases all names. The two values can collide and misidentify the subject.

**Lesson:** claim names are case-sensitive; never case-fold or normalize names before schema validation.

### Scenario C — Duplicate Claim Name via Unicode Escape

A payload contains iss and \u0069ss. A raw-text filter checks only for iss and misses the second name. The JSON parser decodes both into the same name.

**Lesson:** duplicate detection must operate after JSON string escape decoding.

### Scenario D — String false Interpreted as True

The issuer sends admin: "false" due to a schema bug. One layer checks exact strings and rejects, while another service uses truthiness and treats the non-empty string as true.

**Lesson:** booleans must be JSON booleans; never coerce types or use truthiness for access decisions.

### Scenario E — exp Automatically Converted from String to Number

A token has exp: "2000000000". One library coerces it to a number and accepts it; another rejects it under NumericDate typing. Systems may disagree on expiration decisions.

**Lesson:** define a NumericDate schema and reject wrong types; never rely on coercion.

### Scenario F — Multiple Conflicting Permission Claims

A token carries role: "user", roles: ["admin"], and permissions: ["invoice:write"]. Different services pick different claims to authorize requests.

**Lesson:** establish one authoritative permission source, document relationships across claims, and enforce resource-level checks.

## 14. Checklist for Handling Ambiguous Claims

### JSON and JOSE Parsing

- [ ] Reject JSON objects containing duplicate member names.
- [ ] Run duplicate detection after decoding JSON escapes.
- [ ] Reject duplicate parameters in JOSE Headers.
- [ ] Parse JSON strictly; reject extended syntax or invalid values.
- [ ] Bound size, depth, and member count to mitigate DoS.
- [ ] Never parse the same token with differing rules between gateway and services.

### Claim Names

- [ ] Preserve case sensitivity of claim names.
- [ ] Never automatically lowercase, trim, or Unicode-normalize claim names.
- [ ] Prefer ASCII names and collision-resistant namespaces for public claims.
- [ ] Reject claims resembling privileged claims if outside the schema.
- [ ] Document private claims and avoid multiple claims expressing the same privilege.

### Data Types and Semantics

- [ ] Specify the type for every claim.
- [ ] Never coerce string/number/boolean/array/object types.
- [ ] Validate NumericDate within supported numeric bounds.
- [ ] Handle aud strictly as string or array of strings.
- [ ] Distinguish missing, null, empty, and default.
- [ ] Never use unknown claims to escalate privileges.
- [ ] Designate an authoritative source when multiple permission claims conflict.

### Verification and Testing

- [ ] Verify signature/MAC before using claims.
- [ ] Validate issuer, audience, lifetime, token profile, and schema.
- [ ] Build security contexts solely from verified claims.
- [ ] Maintain a test suite for duplicates, escaped names, case variants, and type confusion.
- [ ] Compare parser behavior across all token-processing components.
- [ ] Re-run tests when changing JSON/JWT libraries or runtimes.

## 15. Self-Check

| Question | Answer |
| --- | --- |
| Does JWT allow duplicate Claim Names? | **No.** RFC 7519 requires claim names to be unique; parsers must reject them or apply the last-member rule per standard. |
| Are role and Role duplicate claims? | **No.** Claim names are case-sensitive, yet case variants must not be treated as equivalent valid claims. |
| Can iss and \u0069ss become duplicates after parsing? | **Yes.** Both decode to the same string iss. |
| Is scanning raw JSON text enough to detect duplicates? | **No.** Member names must be checked after JSON escape decoding. |
| Is string exp equivalent to numeric exp? | **No.** NumericDate must be a JSON number; never coerce strings to numbers. |
| Does jti or any other claim inherently prevent duplicates? | **No.** Member uniqueness must be enforced during JSON parsing. |
| If the gateway keeps the first value and the service keeps the last, is it safe because both parse cleanly? | **No.** That is a parser differential; ambiguous tokens must be rejected. |
| Can aud be an array? | **Yes.** JWT allows string or array of strings; profiles may tighten this rule. |
| Should services interchangeably pick among roles, groups, and permissions? | **No.** Establish a unified schema and authoritative permission source. |

## 16. Takeaways

- A JWT Claims Set is a JSON object; claim names must be unique. Rejecting duplicate names is the safest and most interoperable policy.
- Duplicate detection must examine names after JSON escape decoding, not just raw text matching.
- Claim names are case-sensitive. sub differs from Sub; never case-fold or normalize names automatically.
- Data types have security meaning. NumericDate is a number; aud is a string or array of strings; never perform implicit type coercion.
- Missing, null, empty, and default are distinct states; define them explicitly in the schema.
- Avoid having multiple conflicting permission claims without an authoritative source.
- JOSE Headers also require unique parameter names, algorithm allowlists, and trusted key sources.
- Gateways, validators, and resource servers must share a single interpretation; ambiguous data must be rejected before granting privileges.

### Standards and References

- [RFC 7519 – JSON Web Token (JWT), Section 4](https://www.rfc-editor.org/rfc/rfc7519#section-4)
- [RFC 7515 – JSON Web Signature (JWS), Section 4](https://www.rfc-editor.org/rfc/rfc7515#section-4)
- [RFC 8259 – The JavaScript Object Notation (JSON) Data Interchange Format, Section 4](https://www.rfc-editor.org/rfc/rfc8259#section-4)
- [RFC 8259 – String Comparison, Section 8.3](https://www.rfc-editor.org/rfc/rfc8259#section-8.3)
- [RFC 8725 – JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725)
- [RFC 9068 – JSON Web Token (JWT) Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068)
