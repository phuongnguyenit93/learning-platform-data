# Data types, claim names, and emission targets

A mapper can fetch the right attribute yet still produce a broken integration contract: employee codes lose leading zeros, the string `"false"` is evaluated as true by an application, a list of tenants turns into a comma-separated string, or a claim appears only in the ID token while the API reads the access token.

In Keycloak, mapper design must specify three aspects simultaneously: **what the claim is named, what data type it has, and where it is emitted**. The recipient must also know the data source, how missing values are handled, and when the data can change.

This lesson uses OIDC/JWT as its primary example. Data contract principles also apply to SAML, though representations, attribute names, and emission locations must be designed according to that protocol.

## 1. A claim is a contract between issuer and recipient

A claim is an assertion emitted about a subject or token context. It is not merely an extra field added to JSON for application convenience.

A claim contract should answer:

| Component | Question |
|---|---|
| Name and path | Which field does the recipient read, and is it case-sensitive? |
| Data type | String, boolean, number, array, or object? |
| Multiplicity | Zero, one, or many values? |
| Source | User attribute, group, role, session, or another governed source? |
| Authority | Who is allowed to edit the source data? |
| Target | Access token, ID token, UserInfo, or another supported location? |
| Recipients | Which clients/APIs truly need the information? |
| Missing/invalid values | Omit claim, reject, or apply which default? |
| Freshness | Snapshot at issuance or needs live lookup? |
| Constraints | What are size limits, element counts, and valid value sets? |

Example brief specification:

```text
claim: platform.tenant_ids
type: array<string>
source: list of tenants granted via a trusted governance workflow
target: access token for APIs needing tenant checks
when missing: must not infer access to all tenants
data changes: may not yet be reflected in already issued tokens
```

Having the right name and a valid signature is insufficient to prove data is business-valid. If users can edit the attribute backing `tenant_ids`, the mapper can sign and emit data that cannot be trusted for that purpose.

## 2. Distinguishing data sources from emitted data types

Many user/group attributes in Keycloak's administrative model are represented as keys mapped to lists of string values. Mappers can convert those strings into other JSON types if supported by the mapper type and configuration.

Example administrative source:

```json
{
  "attributes": {
    "user_code": ["001245"],
    "support_enabled": ["false"],
    "max_active_jobs": ["5"],
    "tenant_ids": ["tenant-a", "tenant-b"]
  }
}
```

Target payload per contract might be:

```json
{
  "platform": {
    "user_code": "001245",
    "support_enabled": false,
    "max_active_jobs": 5,
    "tenant_ids": ["tenant-a", "tenant-b"]
  }
}
```

This example describes the intended outcome when mappers are configured properly, not behavior that happens automatically just because attribute names match claim names.

Distinguish:

```text
stored type at source
    -> how the mapper converts it
    -> emitted JSON type
    -> type verified and consumed by the application
```

Do not use the data type in one system as proof that all remaining steps interpret it identically.

## 3. Choosing string, boolean, or number

### Strings for identifiers and codes

Values such as employee codes, internal account numbers, tenant codes, or region codes are identifiers, not numbers for arithmetic.

```json
{
  "user_code": "001245"
}
```

If converted to a number:

```json
{
  "user_code": 1245
}
```

leading zeros are lost. Large identifiers can also be rounded in consumers that cannot represent all large integers accurately.

Do not use a numeric type merely because current data consists only of digits. Ask whether arithmetic operations will be performed on the value and whether leading zeros are meaningful.

### Booleans must be booleans per contract

These two values differ:

```json
{
  "support_enabled": false
}
```

```json
{
  "support_enabled": "false"
}
```

In some languages, non-empty strings evaluate as true in conditionals. For example, in JavaScript:

```javascript
Boolean("false") // true
```

If `support_enabled` is an input to an impactful decision, the consumer must not rely on truthiness. It must require boolean type and perform explicit comparisons per contract.

Check how the mapper handles invalid source strings like `"yes"`, `"0"`, or empty strings. Do not assume all mapper types convert identically.

### Numbers for quantities with clear bounds

A value like maximum active jobs can use an integer:

```json
{
  "max_active_jobs": 5
}
```

The contract must still specify:

- Are negative numbers or zero accepted?
- What is the upper limit?
- Is an integer strictly required?
- Does a missing value deny permission or apply a defined baseline?

Keycloak offers JSON type choices on supported mappers, such as string, boolean, and certain integer forms. The exact options depend on the mapper/version. Do not infer every type in a programming language has a corresponding UI dropdown option.

For large integers, check precision across all consumers. JavaScript `Number`, for instance, cannot accurately represent all integers beyond its safe range. Long identifiers should remain strings.

## 4. Single-valued vs. multivalued is an independent decision

Element type and element count are two separate dimensions.

```text
string                 -> one string
array<string>          -> list of strings
integer                -> one integer
array<integer>         -> list of integers
object                 -> one structure
array<object>          -> list of structures
```

A mapper's multivalued option usually controls array representation. Do not toggle it solely based on how many values happen to exist on one test account.

### Keep representation stable when only one value exists

If the contract is a list of tenants, keep:

```json
{
  "tenant_ids": ["tenant-a"]
}
```

rather than emitting a string when there is one value and an array when there are many:

```json
{
  "tenant_ids": "tenant-a"
}
```

Shape-shifting based on element count forces consumers to guess types and easily introduces authorization bugs.

### Delimited strings are not arrays

These two values are not equivalent:

```json
{
  "tenant_ids": ["tenant-a", "tenant-b"]
}
```

```json
{
  "tenant_ids": "tenant-a,tenant-b"
}
```

If the source stores an entire list as one comma-separated string, enabling multivalued will not necessarily split it as desired. Either implement a well-defined transformation or fix how source data is managed.

### Do not pick the first element as policy

If the source holds multiple values but the mapper is configured as single-valued, selection behavior must be verified. Do not rely on arbitrary or unguaranteed ordering to determine primary tenant, active region, or permission level.

If business logic permits only one value, enforce that constraint at the source and define conflict behavior. If business logic permits multiple values, use a multivalued structure and have the application verify the current selection belongs to the permitted set.

## 5. Objects and structured JSON data

Some mappers/configurations support JSON types or nested object creation. Structuring can be helpful when multiple claims belong to one application domain:

```json
{
  "platform": {
    "schema_version": 1,
    "tenant_ids": ["tenant-a"],
    "support_regions": ["apac", "emea"]
  }
}
```

Do not treat a string containing braces as an object:

```json
{
  "platform": "{\"tenant_ids\":[\"tenant-a\"]}"
}
```

In the second example, `platform` is still a JSON string in the outer contract. The consumer must parse an extra layer to get an object, increasing complexity and the risk of inconsistent handling.

If using JSON data from a source attribute, verify:

- Is the JSON valid?
- Which fields are allowed and which are required?
- Data types and depth/size limits.
- Whether anyone editing the source can inject fields carrying authorization semantics.
- Whether invalid values fail issuance, are skipped, or are handled in a defined way.

Do not put a free-form object entered by a user into a token and trust every nested field as an organization-granted permission. Signatures protect data after issuance; they do not replace verifying source validity.

## 6. Designing claim names and namespaces

Claim names are part of the contract, matched strictly per JSON/JWT and consumer rules. `tenant_id`, `tenantId`, and `TenantId` must not be treated as the same key.

An organizational convention might pick:

```text
user_code
tenant_ids
support_enabled
```

or group under a namespace:

```text
platform.user_code
platform.tenant_ids
platform.support_enabled
```

Conventions must align with how the mapper interprets names.

### Dots can represent nested paths

With Keycloak mappers supporting claim paths, configuring:

```text
Token Claim Name = platform.tenant_ids
```

can produce:

```json
{
  "platform": {
    "tenant_ids": ["tenant-a"]
  }
}
```

This differs from a literal key containing a dot:

```json
{
  "platform.tenant_ids": ["tenant-a"]
}
```

How dots are escaped or how special names are handled depends on the mapper. If you need a literal key—including URI-style names with dots in hostnames—check naming/escaping rules and inspect the actual payload. Do not look only at the string in the config screen to deduce JSON structure.

### Avoid conflicts between objects and scalars

If one mapper writes `platform` as a string while another writes `platform.tenant_ids`, the two configurations are competing over structure.

Similarly, two mappers writing the same claim can cause overriding or merging behavior depending on implementation. Do not treat UI display order as a priority guarantee.

Each claim or object branch should have one clear owner. If merging is needed, design and verify the merge behavior rather than leaving it to accidental interactions of multiple mappers.

## 7. Do not arbitrarily overwrite protocol claims

Claims such as `iss`, `sub`, `aud`, `exp`, `iat`, `nbf`, `azp`, `nonce`, `auth_time`, `acr`, `amr`, or `cnf` carry meaning in their respective protocols or security profiles.

Do not take a user attribute with the same name and emit it to replace values managed by protocol mechanisms. For example:

- `aud` must reflect properly configured recipients, not a user-selected string.
- `sub` identifies the subject per the issuer contract, not a display name.
- `exp` is the token expiration timestamp, not an employment contract end date.
- `amr`/`acr` must not be arbitrarily asserted to create the impression a user completed MFA.
- `cnf` provides no token binding if recipients do not verify the corresponding proof.

When needing to modify audience or a protocol value, use dedicated supported mechanisms and test all recipients. Keep business data under unambiguous names, such as `platform.contract_end_date`.

Standard time claims such as `exp` and `iat` use NumericDate conventions, typically seconds rather than milliseconds. Do not overwrite them using units from another system.

## 8. Choosing the right emission target

A mapper may have options to include claims in different token/response types. The actual set of flags depends on the mapper and version.

| Target | Recipient and purpose | What to avoid |
|---|---|---|
| ID token | OIDC client confirming login result and receiving needed info | Using instead of access token to call APIs |
| Access token | API/resource server per audience | Stuffing full profile just for convenient access |
| UserInfo | Client calling endpoint per valid flow and scope | Treating as an API returning all user attributes |
| Introspection when corresponding config is supported | Authorized recipient querying token state and metadata | Assuming response mirrors JWT payload identically |
| Reduced-claim token variants when used by deployment | Per system's own contract | Assuming every access token flag affects all variants equally |

### ID token

The ID token serves the client confirming login details. A display name claim may belong here if the client needs it and policy permits.

An API must not accept an ID token merely because it contains roles or tenants. The token's audience and purpose must fit the API.

### Access token

The access token is intended for recipients identified by audience and configuration. Claims used for authorization must come from trustworthy sources, have stable types, and be verified by the API alongside the token.

Do not ask a backend to rely on a claim present only in the ID token and then patch around it by sending the ID token instead of proper access credentials. Fix the issuance contract or data retrieval design.

### UserInfo

UserInfo can return claims per scope and mapper. Recipients must handle responses from the trusted endpoint per OIDC flow, including checking that subject matches the login identity as required by protocol.

Do not treat calling UserInfo as automatically fetching live data from every source system. Freshness still depends on synchronization, storage, and deployment architecture.

### Introspection

Introspection has its own access control. If a token is not active, do not use auxiliary fields as valid permission evidence.

A claim enabled for access tokens is not automatically returned in introspection or vice versa. Inspect mapper options and actual responses for your version.

## 9. Minimizing data per recipient

A signed JWT does not mean encrypted content. Any party holding the token can usually read the payload. Tokens can also appear in clients, gateways, APIs, or observability tools if misoperated.

Before enabling a claim across multiple targets, ask:

```text
which recipient needs it?
is it needed for display or for authorization decisions?
can an identifier be used instead of personal details?
does it need to ride in every request?
which client scope distributes it?
```

For example, a cost center code may be needed by one internal app but not by every API. A full group list can reveal unrelated projects, departments, or tenants.

A shared scope containing a new mapper can expose data to many linked clients. Changing an emission target is therefore a change in information distribution rights, not just toggling another checkbox.

Do not add secrets, private keys, cookies, or other system credentials into claims for application convenience. Tokens are not secure secret vaults distributed to every consumer.

## 10. Missing, empty, and null values must be distinguished

These cases differ:

```json
{}
```

```json
{"tenant_ids": null}
```

```json
{"tenant_ids": []}
```

```json
{"tenant_ids": ""}
```

Do not assume a mapper emits `null` when source data is absent; it may omit the claim or behave differently depending on mapper type. The contract must specify handling that both sides can verify.

For authorization data, a sound principle is that missing or mistyped values must never widen permissions. For example, a missing tenant list does not mean "all tenants."

If using defaults, prove they cannot grant unintended permissions. A fallback like `role = admin` when a claim is missing is obviously dangerous; even a baseline quota must be defined by business owners, not guessed in code.

Faulty source data can cause issuance to fail, omit the claim, or yield unexpected values depending on the mapper. Establish ways to detect and fix source data rather than piling fallbacks into consumers.

## 11. Consumers must validate schema after verifying the token

Decoding payload is not token verification. APIs must check signature, issuer, audience, expiration, and profile-required conditions before using claims.

Even then, types and values must be validated. Pseudocode:

```text
claims = verifyAccessToken(request.token)
context = requireObject(claims["platform"])
tenants = requireArrayOfNonEmptyStrings(context["tenant_ids"])

if request.tenantId not in tenants:
    deny

if action requires support mode:
    require context["support_enabled"] is exactly boolean true

apply resource and business rules
```

This pseudocode is not a specific library API. It illustrates two independent steps: verifying cryptographic evidence and validating the data contract.

Do not cast everything to string and compare prefixes. Do not split an array from a string if the contract specifies an array. If legacy schemas must be supported during a migration, normalization rules must be explicit and time-bounded.

APIs should also not rely solely on claim presence. Empty arrays, empty strings, or out-of-range values need deterministic handling.

## 12. Verifiable mapper configuration workflow

### Step 1: Write a brief contract

For example:

| Field | Value |
|---|---|
| Source | `tenant_ids` attribute from governance workflow |
| Claim | `platform.tenant_ids` as nested object |
| Type | List of strings |
| Target | Access token for APIs requiring it |
| Missing/conflict | Grant no tenant scope beyond valid evidence |
| Consumer | Billing API |

### Step 2: Choose the right home for the mapper

Use a dedicated scope/client-specific config if only one client needs it. Use a shared client scope if multiple clients share the same contract with change governance.

Inspect existing mappers to avoid duplicate writes to the same claim. Confirm the client scope is linked properly as default/optional and actually applies in real requests.

### Step 3: Configure type and multiplicity

Select a mapper-supported JSON type, configure multivalued if needed, and set the claim name per path rules. If pulling from groups/ancestors or multiple sources, verify actual aggregation and precedence behavior.

### Step 4: Select minimal emission targets

Enable only the needed access token, ID token, UserInfo, or supported locations. Do not enable everything to avoid deciding.

### Step 5: Issue and inspect real output

Use an account with representative data and a fresh token. Inspect the actual JSON shape rather than looking only at config screens or user attribute storage formats.

If the environment offers mapper/token evaluation tools, use them to assist troubleshooting, then re-verify with real application flows.

### Step 6: Verify at the recipient

Prove the consumer reads the right key, validates the right type, and handles missing/invalid cases per contract. For security-relevant claims, also test requests that must be denied.

Do not use public token decoders to expose production tokens externally. Inspect payloads with appropriate internal tools and avoid storing credentials in evidence.

## 13. Evolving schemas without accidentally widening permissions

The following changes can break consumers:

- Changing `tenant_id` from a string to an array `tenant_ids`.
- Changing a boolean to a string.
- Moving a claim from top-level into a nested object.
- Changing numeric units or time units.
- Emitting only in the ID token instead of the access token.
- Adding another mapper writing to the same key.

A contract version such as `platform.schema_version` can be used if both sides actively manage and check it. A version number inside a token alone does not guarantee compatibility.

A migration plan needs to:

1. Inventory client scopes, mappers, and consumers using the old schema.
2. Prepare consumers to understand the new schema under clear rules.
3. Define a parallel-issuance window if needed, avoiding unintended union of old and new permissions.
4. Account for old tokens, sessions, and caches during transition.
5. Retire the old schema after the deadline and verify no remaining dependencies.

Do not modify a shared claim to satisfy one application without evaluating all other clients. Do not rely on "JSON makes adding fields easy" to assume changes are non-breaking.

Signed tokens still carry data as of issuance time. Changing attributes or mappers does not alter old token payloads. For rapidly changing and sensitive conditions, evaluate whether a claim is an appropriate decision source or whether live state lookup is needed.

## 14. Boundaries with SAML

SAML transmits information through assertions and attributes, not via the same JSON structures as JWT.

| Requirement | OIDC/JWT | SAML |
|---|---|---|
| Data name | Claim name/JSON path per mapper | Attribute Name and related config |
| Multiple values | JSON array | Multiple AttributeValues per contract |
| Data type | JSON string/boolean/number/object | Representation and type per assertion/parser |
| Target | ID token, access token, UserInfo... | Assertion/attribute per flow |

Do not assume a dot in a SAML attribute name automatically creates a nested object like a JSON mapper. Also do not assume the string `"false"` in an assertion will be returned as a boolean by every library.

Each integration requires a contract and real parser testing. Subject, audience, signature, and assertion validity window must still be verified before using attributes.

## 15. Verification matrix for types, names, and targets

| Case | What to confirm |
|---|---|
| Code `001245` | Preserved as string without dropping leading zeros |
| Source value `false` | Output is boolean if contract requires |
| Boolean emitted as string | Consumer does not treat non-empty string as enabled permission |
| One and multiple tenants | Consistent, stable array shape |
| Multivalued source with single-valued config | Does not pick a value outside policy |
| JSON object vs. string containing JSON | Not confused as the same type |
| Claim using dots | Nested/literal payload matches contract |
| Mappers competing for same key | One intentional outcome, no ambiguous order dependency |
| Missing, null, empty, or wrong-type data | Does not widen permissions beyond evidence |
| Claim enabled only for ID token | API does not expect claim in access token |
| UserInfo/introspection | Responses checked separately, not inferred from JWT payload |
| Shared scope edited | Other consumers do not receive unexpected data or schema |
| Security attribute self-edited by user | Not trusted to grant permissions if source lacks authority |
| Tokens before and after change | Freshness and validity understood |
| SAML consumers | Types and element counts match assertion/parser |

A mapper meets requirements when issuer and recipient agree on one structure, one meaning, and one usage scope. Data types, claim names, and emission targets must be designed as security contracts with a lifecycle, rather than options toggled just to put extra info in a token.