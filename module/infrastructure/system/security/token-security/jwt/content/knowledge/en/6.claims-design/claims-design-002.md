# Registered Claims, Public Claims, and Private Claims

## 1. Why Does JWT Categorize Claim Names?

A **JSON Web Token (JWT)** contains a set of *claims*: name–value pairs inside a JSON object used to convey assertions from the token issuer (*issuer*) to the token consumer. For example, the `sub` claim can identify the subject, while `tenant_id` can identify the organizational context defined by a system's convention.

Within a single system, parties can agree on claim name meanings relatively easily. When JWTs are exchanged across multiple APIs, identity providers, or organizations, using the same name with different meanings can cause integration bugs or even authorization flaws. For instance, two systems might both issue `role: "admin"`, where one refers to administering **a single store** and the other refers to administering **the entire platform**.

To distinguish naming conventions and levels of standardization, [RFC 7519, Section 4](https://www.rfc-editor.org/rfc/rfc7519#section-4) describes three categories:

| Category | Identification Criteria | Typical Usage Scope | Examples |
| --- | --- | --- | --- |
| **Registered Claim Names** | Names registered in the **IANA JSON Web Token Claims Registry** | Concepts with common definitions used across many parties | `iss`, `sub`, `aud`, `exp` |
| **Public Claim Names** | Publicly defined names; new names should be registered or use **collision-resistant names** | Communication across multiple teams, products, or organizations sharing a contract | `https://claims.example.org/tenant_id` |
| **Private Claim Names** | Names agreed upon privately between participating parties; no global uniqueness guarantee | A single application, internal service group, or bilateral integration | `tenant_id`, `store_role` |

**Core takeaway:** This classification concerns **names, name governance, and interoperability**. It does **not** determine whether a claim is secret, whether it is trustworthy, or what permissions the token holder has.

- *Registered* does not mean every JWT must contain that claim.
- *Public* does not mean the payload is meant to be public or that every API automatically understands the claim's meaning.
- *Private* does not mean the claim is encrypted or readable only by the token owner.

A JWT signed with standard JWS still exposes its payload to anyone holding the token; keeping content confidential requires an appropriate encryption design, such as JWE. Regardless of category, a claim should only be used after the recipient verifies the token according to its trust policy.

## 2. Registered Claims: Registered Names with Shared Definitions

### 2.1. Registration Source and Standard Scope

A **Registered Claim Name** is a name listed in the [IANA JSON Web Token Claims Registry](https://www.iana.org/assignments/jwt/jwt.xhtml). A registry entry provides the name and a reference to its defining specification. RFC 7519 introduces seven common registered claims below; the registry may contain additional names registered by other specifications.

| Claim | Full Name | Meaning | Key Handling Considerations |
| --- | --- | --- | --- |
| `iss` | Issuer | The party that issued the JWT | Must be matched against configured trusted issuers, not merely checked for a non-empty string |
| `sub` | Subject | The subject that the claim refers to | Identifies the entity only within the issuer/contract scope; do not assume it is always a human |
| `aud` | Audience | One or more intended recipients of the JWT | Recipient must verify the token is actually intended for it; valid form may be a string or an array of strings |
| `exp` | Expiration Time | Time after which the JWT expires | Do not accept from this time onward; small clock skew may be applied per policy |
| `nbf` | Not Before | Earliest time at which the JWT is accepted | Tokens presented before this time must be rejected |
| `iat` | Issued At | Time at which the token was issued | Helps enforce token age policies; `iat` alone does not define expiration |
| `jti` | JWT ID | Unique identifier for the JWT | Can support tracking, revocation, or anti-replay, but requires accompanying enforcement logic |

The `exp`, `nbf`, and `iat` claims take **NumericDate** values: the number of seconds since the Unix epoch as defined by the RFC, not ISO 8601 strings or milliseconds. A NumericDate value is not required to be an integer; an application profile may impose additional conventions.

Example of a Claims Set with registered names:

```json
{
  "iss": "https://id.example.org",
  "sub": "user_42",
  "aud": "https://orders.example.org",
  "iat": 1893456000,
  "nbf": 1893456000,
  "exp": 1893456900,
  "jti": "jwt_b8a7"
}
```

This is illustrative data, not a signed token. Based on the values above, `exp` is **900 seconds (15 minutes)** after `iat`. The order service only accepts the token if cryptographic verification, issuer, audience, timestamps, and all token profile constraints pass.

### 2.2. "Registered" Does Not Mean "Required"

RFC 7519 defines common claims to improve interoperability, but **does not require every JWT to include all seven fields**. The required set of claims belongs to the **system's protocol profile and contract**. For example, an API may require `iss`, `aud`, `sub`, and `exp` in its access tokens and reject any token missing one of them, even though not every JWT in the world follows that rule.

Do not rely on registered names to skip content validation. A token with `aud` pointing to a different service must still be rejected. Identical `sub` strings from two different issuers do not guarantee the same subject. The presence of `jti` does not automatically make a token single-use.

**Note on the registry:** Do not assume only the seven names above are registered claims. When determining whether a name is registered, consult the registry and its referenced specifications; names can be added over time.

## 3. Public Claims: Interoperable Naming and Collision Reduction

### 3.1. When Are Public Claims Used?

When a team needs to convey additional information that existing registered claims cannot express, they can define a **Public Claim Name**. According to RFC 7519, to limit collisions with names created by other parties, a new name should **be registered in the registry** or **contain a collision-resistant name**.

A common approach is to use a name under a controlled identifier namespace, such as a URI owned by the organization:

```json
{
  "iss": "https://id.example.org",
  "sub": "user_42",
  "aud": "https://orders.example.org",
  "exp": 1893456900,
  "https://claims.example.org/tenant_id": "tenant_17",
  "https://claims.example.org/account_tier": "business"
}
```

In the example, the two URI-formatted JSON keys are **claim names**, not URLs that the API must call automatically. The `example.org` domain is for illustration only. In a real design, the organization must control the corresponding namespace and maintain stable naming conventions.

Advantage of collision-resistant names: if two parties both want to express the concept of a tenant, `https://id.alpha.example/claims/tenant` and `https://id.beta.example/claims/tenant` remain **two distinct names**. They will not accidentally be treated as the same field merely because they share the trailing `tenant` segment.

### 3.2. Public Does Not Guarantee Automatic Semantics

A long, unique name prevents **name collisions**, but does not automatically ensure both parties agree on **data type, authoritative source, freshness, and scope of applicability**. For instance:

- Is `https://claims.example.org/tenant_id` a string or a number?
- Is the tenant ID unique across the entire platform or only within one organization?
- Is the tenant the one the user logged into, the one selected at token issuance, or the tenant of the target resource?
- When a member leaves a tenant, can already-issued access tokens still be trusted for authorization?

These questions must be specified in the **claim contract** and validated by the consumer. A URI only provides a namespace; it does not act as an authorization policy.

### 3.3. How Public Claims and Registered Claims Relate

Both serve claim-name sharing across parties. **IANA registration** creates an official reference to a published definition; **collision-resistant names** allow organizations to define new names independently with low risk of overlap. Therefore, do not assume every published claim name is IANA-registered, nor assume every URI name must be registered with IANA before it can be used.

When a concept already has a registered claim with the right semantics and data type, **prefer using the registered name**. Creating another public name for the same semantics typically increases mapping effort and causes confusion.

## 4. Private Claims: Conventions Between Participating Parties

A **Private Claim Name** is created by private agreement between the issuer and consumers. Names are typically short, readable, and suitable when the integration boundary is controlled:

```json
{
  "iss": "https://id.example.org",
  "sub": "employee_18",
  "aud": "https://inventory.example.org",
  "exp": 1893456900,
  "store_id": "store_27",
  "store_role": "stock_editor",
  "inventory_region": "north"
}
```

In the inventory API contract, `store_id` might mean the store the user is operating in, and `store_role` the role at that store. These names **have no universal default meaning in JWT**. An HR API or another token provider could easily use `store_role` with a completely different definition.

### When Are Private Claims Appropriate?

- The issuer and receiving APIs operate within the same scope of control and share a contract version.
- The name has semantics specific to one business domain and does not need to be published for broad reuse.
- Participating parties have processes for changing, testing, and rejecting claims with incorrect types or unclear issuing sources.

### Key Risks: Name Collisions and Semantic Collisions

Suppose System A issues `"level": 3` meaning **customer tier**, while System B interprets `level = 3` as **transaction approval level**. If B accepts tokens from A and uses `level` directly to grant permissions, the bug crosses from a naming issue into a **trust boundary failure**.

Therefore, never interpret a private claim by key name alone. It must be bound to an **authorized issuer, audience, token type, contract version, and agreed semantics**. When a system expands to partners or multiple issuers, consider collision-resistant names or an explicit per-issuer contract rather than merging similarly named private claims.

**Private does not mean private/confidential data.** Values like `store_role` or `store_id` in a signed JWT can still be read by anyone holding the token. Do not put passwords, secret keys, or unnecessary sensitive data into any claim category.

## 5. Comparing the Three Categories Through a Business Requirement

Consider the requirement: the orders API must know **who** sent the request, **which API the token is for**, **expiration time**, and **which store is being operated on**.

| Requirement | Claim Name | Category | Explanation |
| --- | --- | --- | --- |
| Subject | `sub` | Registered | Standard name for subject, interpreted within issuer scope |
| Target API | `aud` | Registered | Used to verify intended recipient |
| Token expiration | `exp` | Registered | Standardized time format and semantics |
| Store per internal contract | `store_id` | Private | Concise in a closed system, but prone to collision with external parties |
| Store shared with partners | `https://claims.example.org/store_id` | Public (collision-resistant name) | Reduces name collision risk across organizations; still requires published definition |

There is no need to include both `store_id` and `https://claims.example.org/store_id` in the same token if they represent the exact same value and there is no specific migration need. When migration support is required, clearly specify which claim is authoritative, how to compare them if both are present, and when the old name will be retired.

A single token can legitimately contain registered claims and private/public claims **simultaneously**. The three categories classify **claim names**, not three separate types of JWTs.

## 6. Principles for Choosing and Naming Claims

### Step 1 — Identify the Data to Transmit

Start from business questions, not database tables: does the API need to identify the subject, route to a tenant, or check an operation scope? Does the data change rapidly and need to be looked up at request time? Avoid stuffing an entire user profile or transaction state into a token just to save a service call.

### Step 2 — Check Existing Registered Claims

Consult the [IANA JWT Claims Registry](https://www.iana.org/assignments/jwt/jwt.xhtml) and relevant specifications to avoid inventing a new name where a standard one already exists. Matching names alone is not enough; verify **semantics, value type, and protocol context**. For example, `sub` is not a place for the user's display name, but for the subject identifier per contract.

### Step 3 — Evaluate Integration Boundaries

If multiple organizations or independent issuers will share the contract, prefer a public name with a clear definition, either registered or using a collision-resistant namespace. If all participants are jointly managed, private claims may suffice, provided issuing authority and usage rules are documented.

### Step 4 — Write a Contract for Each Claim

A minimal contract should specify:

| Attribute | Example for `store_id` |
| --- | --- |
| Exact name | `store_id` (case-sensitive) |
| Category and scope | Private claim of the store management system |
| Type and valid values | Non-empty string, store code matching documented format |
| Semantics | The store the token was issued to operate on |
| Authorized issuer | Issuer that has verified permission to select the store |
| Consumers | Orders API listed in `aud` |
| Where required | Mandatory on store-scoped endpoints |
| Data freshness and source | Store membership must be verified against current policy |
| Behavior if missing or invalid | Reject requests requiring that claim; do not assign default permissions |
| Change policy | Name/type changes require a compatibility plan or a new contract version |

### Step 5 — Validate Thoroughly at the Consumer

The consumer must verify the signature or appropriate cryptographic protection, allowed algorithms, trusted keys, `iss`, `aud`, timestamps, token type, and profile constraints before using claims to determine identity or permissions. Only then should it check **data types, valid values, and business policies**.

For example, `store_role: "stock_editor"` does not automatically allow editing every order in the store. The API still needs to verify permissions on the **specific resource**, order status, and current rules. JWT validity does not replace business authorization.

## 7. Common Design Pitfalls

### 7.1. Creating Names Identical or Similar to Registered Claims

Do not use `exp` to represent a "contract expiration date" as a string, because `exp` already has a specific meaning and data type in JWT. If a contract expiration is needed, use a clearly defined separate name such as `contract_expires_at` internally or an appropriate public name.

Similarly, do not use `aud` to store "department", `sub` for "display name", or `iss` for "branch code". Repurposing standard names breaks token validation and interoperability.

### 7.2. Assuming `roles`, `scope`, and `permissions` Are Always Equivalent

Different protocol profiles and identity providers have their own conventions for `scope`, `roles`, `permissions`, and their data types. Do not treat these names as synonymous, or assume any given name is a private claim in every context. Read the corresponding specification/contract and build explicit mappings if supporting multiple issuers.

### 7.3. Trusting Claims from a Merely Decoded Token

A JWT payload is just a JSON object until the token has been verified according to policy. An attacker can craft a payload containing `"role": "admin"`. Never grant permissions based on successful Base64URL decoding or on claim names that look standard.

### 7.4. Failing to Handle JSON Field Collisions

A JSON object should not have two members with the same name. RFC 7519 requires claim names within a JWT Claims Set to be unique; parsers must **reject duplicate names** or use a parser that returns only the last-occurring duplicate member per RFC rules. In security implementations, prefer **rejecting payloads with duplicate claim names** to prevent components from interpreting them differently.

Example payload that should not be accepted:

```json
{
  "sub": "user_42",
  "store_role": "viewer",
  "store_role": "admin"
}
```

Two different JSON parsers may produce different results without a uniform rule. Furthermore, claim names are case-sensitive: `store_id` and `Store_Id` are two different names and should not be arbitrarily normalized during authorization.

### 7.5. Changing Claim Semantics in a New Deployment

Originally `tenant_id` meant the tenant the user **currently selected**, but later it is changed to the tenant **that owns the account** while keeping the same name. Legacy APIs may continue trusting the value under the old semantics and access the wrong data. Semantic changes require a new name or an explicit contract version, a migration plan, and compatibility testing between issuer and consumers.

### 7.6. Confusing a Public Name with Trustworthy Information

A claim such as `https://claims.example.org/is_admin` may reduce name collisions, but **does not prove administrative privilege**. The recipient must still trust the right issuer, understand the contract, and apply authorization policies at the time of use. Controlling a URI namespace does not automatically confer authority to grant privileges across every API.

## 8. Real-World Scenario: Opening an API to Partners

Initially, a retail system used JWTs only internally:

```json
{
  "iss": "https://id.shop.example.org",
  "sub": "user_42",
  "aud": "https://orders.shop.example.org",
  "exp": 1893456900,
  "tenant_id": "shop_17",
  "role": "admin"
}
```

At this stage, `tenant_id` and `role` were private claims; `admin` was defined as manager within store `shop_17`.

When opening the API to partners, the partner also sends a `role: "admin"` claim, meaning partner account manager. If the API merges both values into the same permission model without distinguishing issuers, it can easily grant incorrect privileges.

A redesign approach:

1. Keep registered claims `iss`, `sub`, `aud`, and `exp` with their standard meanings; have the API accept configured issuers individually and validate the audience.
2. Publicly define shared assertions, such as `https://claims.shop.example.org/store_id` for the store and `https://claims.shop.example.org/store_role` for the store role, along with types and allowed values.
3. Accept those two claims only when the issuer is authorized to issue them and the token belongs to the matching profile; do not infer global roles from the word `admin`.
4. Have the order service continue checking current permissions on the actual order, including store partitioning and ownership rules.
5. If migrating from `tenant_id`/`role` to new names, publish the transition window, handling rules when both fields appear, and the deprecation date for old names.

Not every system is required to switch to URI claims. What matters is that the trust contract **preserves consistent meaning across parties**, prevents collisions, and controls issuance authority.

## 9. Self-Check Questions

**Question 1.** Does a token missing `jti` automatically violate RFC 7519?

**Answer:** No. `jti` is a registered claim, but it is not required in every JWT. An application profile may require `jti` to enforce its own policies.

**Question 2.** Does naming a claim `https://claims.example.org/tenant_id` automatically encrypt the JWT or make the tenant permission valid?

**Answer:** No. That is a collision-resistant naming convention. Confidentiality comes from the token protection mechanism; trustworthiness comes from the issuer and verification process; permissions also depend on business rules.

**Question 3.** Two issuers both send `"role": "admin"`. Can they simply be merged into a common admin privilege?

**Answer:** No. This is a private claim (unless defined otherwise by a specific contract/specification); its meaning can differ by issuer and audience. It must be mapped according to the contract and permission context.

**Question 4.** When needing to add an `order_id` claim for dozens of partners, what should be considered?

**Answer:** Check first whether registered claims fit. If a new name is needed across multiple parties, choose a public name that is collision-resistant or registered through an appropriate process, publish its type/semantics and trust rules. Do not just issue a short private name and expect every partner to interpret it identically.

## 10. Takeaways for Designing JWT Claims

**Registered claims** enable reuse of registered names and semantics. **Public claims** support broader interoperability through collision-controlled definitions. **Private claims** offer flexibility for parties with direct agreements, provided collision and semantic-drift risks are managed.

When designing tokens for a business domain, choose claim names based on usage scope, establish clear contracts for both issuers and consumers, and keep authorization checks at the resource owner. Proper naming helps systems understand one another; **token verification and policy enforcement** determine whether a request is ultimately allowed.

## References

- [RFC 7519 — JSON Web Token (JWT), Section 4: JWT Claims](https://www.rfc-editor.org/rfc/rfc7519#section-4): defines the three claim name categories, registered claims, and uniqueness requirements.
- [RFC 7519 — Section 10: IANA Considerations](https://www.rfc-editor.org/rfc/rfc7519#section-10): registry mechanism for JWT claim names.
- [IANA — JSON Web Token Claims Registry](https://www.iana.org/assignments/jwt/jwt.xhtml): catalog of registered claim names and defining documents.
- [RFC 8725 — JWT Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): security practices for validating tokens, issuers, audiences, and avoiding confusion between JWT types.
