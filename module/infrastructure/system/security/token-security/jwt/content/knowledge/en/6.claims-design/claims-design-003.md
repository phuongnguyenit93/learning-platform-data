# Namespacing and Preventing Claim Name Collisions

## 1. Why Do Claim Names Need Namespacing?

In a **JSON Web Token (JWT)**, claims are represented as members of a JSON object: each claim has a **name** and a **value**. A claim name is a string that the issuer and consumer must interpret consistently. When only a single system issues and consumes tokens, a short name like `tenant_id` may be clear enough. When multiple teams, identity providers, or partners create claims, that short name can be reused with different meanings.

For example, two issuers both emit:

```json
{
  "tenant_id": "tenant_17"
}
```

In the first system, `tenant_id` is the tenant the user currently selected to work in. In the second system, it is the tenant that owns the account. Same name and same string type, yet the two values have different semantics. If an API accepts both token types and interprets them identically, it may access the wrong data scope.

A **namespace** is a convention for identifying the ownership and scope of a name. Instead of just `tenant_id`, a system can use a fully qualified name:

```json
{
  "https://claims.shop.example.org/active_tenant_id": "tenant_17"
}
```

This name indicates that the claim belongs to a namespace managed by the organization. The URI portion in the claim name is a **string identifier**; the consumer does not need to—and should not—automatically fetch that URL to retrieve data. Namespaced names reduce the chance of name collisions, though contract documentation is still required to define the type, semantics, and validation rules.

## 2. Types of Collisions to Prevent

Not every claim-related bug is a name collision in the narrow sense. When designing namespaces, distinguish at least five scenarios:

| Collision Type | Example | Consequence |
| --- | --- | --- |
| **Name collision** | Two parties both use `role` | One party may overwrite or misinterpret the other's claim |
| **Same name, different semantics** | `tenant_id` is login tenant in system A, data-owning tenant in system B | API enforces wrong data boundaries or permissions |
| **Same semantics, different structure** | One issuer sends `roles` as a string, another sends an array of strings | Consumer parses the wrong type or misses permissions |
| **Different names, overlapping meaning** | `store_id`, `shop_id`, `merchant_id` without clear definitions | Components disagree on identity mapping |
| **Right name, untrusted source** | Token from an external issuer includes an `is_admin` claim also used by internal APIs | Privileges are granted based on an unauthorized assertion |

Namespacing primarily addresses **name collision** risk. A claims contract addresses **semantic or structural mismatch** risk. Issuer/audience verification configuration and authorization policies address **trusting the wrong source**. All three layers are necessary.

## 3. Claim Naming Rules in JWT

### 3.1. Claim Names Are Exact Strings

Under RFC 7519, claim names are strings. Name matching must follow the exact name defined in the contract:

- `store_id` and `Store_Id` are two different names.
- `tenant_id` and `tenant-id` are two different names.
- Do not arbitrarily lowercase names, strip underscores, trim whitespace, or swap separators before lookup.
- Do not automatically treat two differently spelled URIs as the same name unless explicitly specified by the contract.

Parties should agree on the exact spelling of claim names, data types, and handling rules. Avoid creating multiple aliases for the same concept unless there is a clearly defined compatibility requirement.

### 3.2. Prefer Registered Names When Appropriate Definitions Exist

JWT has three categories of claim names under RFC 7519:

- **Registered Claim Names**: names registered in the IANA JWT Claims Registry, such as `iss`, `sub`, `aud`, and `exp`.
- **Public Claim Names**: publicly defined names; new names should be registered or use a *collision-resistant name*.
- **Private Claim Names**: names agreed upon between parties, which carry collision risk and must be used carefully.

Before creating a new name, check the [IANA JSON Web Token Claims Registry](https://www.iana.org/assignments/jwt/jwt.xhtml) and relevant specifications. If a registered claim already accurately describes the information to be conveyed, use the standardized name and semantics. Do not repurpose a standard name with custom semantics.

For example, do not use `exp` to store a contract expiration date as a string. `exp` already means the JWT expiration time as a NumericDate. Use a separate name such as `contract_expires_at`, with its data type and rules documented in the contract.

### 3.3. Use Collision-Resistant Names for Shared Claims

When defining a new public claim, RFC 7519 recommends registering the name or using a **collision-resistant name**. A common approach is constructing names based on a URI under a namespace controlled by the organization:

```text
https://claims.example.org/tenant/active-id
https://claims.example.org/store/role
https://identity.example.org/claims/customer-segment
urn:example:claims:account-class
```

These are examples of name formats; `example.org` and `example.net` are documentation domains, not namespaces to deploy in production systems.

A URI namespace offers several benefits:

1. Names can be tied to the organization or team responsible for their definition.
2. Other organizations can define their own names under their own namespaces with minimal risk of collision.
3. Consumers can configure an allowlist of claim names they understand.
4. Specification documentation can be published at the associated address, even though fetching that address is not part of reading a JWT.

Not every public claim is required to use an HTTP-accessible URL. The goal is a collision-resistant name with a clear definition; URIs are simply a common way to achieve that.

## 4. Designing Stable Namespaces

### 4.1. Choose a Namespace Portion Controlled by the Organization

An organization should use a domain or identifier over which it retains long-term control. A structure like the following can be used:

```text
https://claims.<organization-domain>/<domain>/<claim-name>
```

Illustrative examples:

```text
https://claims.acme.example/commerce/active-store
https://claims.acme.example/commerce/store-role
https://claims.acme.example/customer/segment
```

These names express specific business domains and concepts. The organization must maintain processes for managing the domain, documentation, and issuance authority for the corresponding claims.

Avoid:

- Using a third-party namespace that the organization does not control.
- Using personal domains or free services that could change ownership.
- Using overly generic names like `https://claims.example.org/admin` without stating which system or scope it administers.
- Using deployment-environment names like `/dev/` or `/prod/` when claim semantics do not differ across environments.
- Using a temporary endpoint URL as a claim name, causing infrastructure changes to inadvertently alter the identifier.

Namespaces should remain durable across server, product, or organizational changes. If a domain changes, maintain recognition of legacy names during a transition period and specify which issuers remain authorized to issue them.

### 4.2. Decouple Namespaces from Overly Broad or Internal Naming

A good namespace is specific enough to distinguish responsibilities without exposing every internal detail. For example:

| Name | Assessment |
| --- | --- |
| `https://claims.acme.example/admin` | Too generic; unclear which product or scope it applies to |
| `https://claims.acme.example/commerce/store-role` | Tied to the commerce domain and store role |
| `https://claims.acme.example/internal/team-a/role-v3` | Exposes internal structure; hard to maintain when teams or versions change |

Claim names are part of the interface contract between issuer and consumer. Name them after stable business concepts, not class names, database table names, or an application's folder layout.

### 4.3. Do Not Confuse Name Namespace with Value Uniqueness Scope

A namespaced claim name does not mean its value is inherently globally unique. For example:

```json
{
  "https://claims.acme.example/commerce/active-store": "store_17"
}
```

The contract must still specify whether `store_17` is unique platform-wide, within a country, or only within a single issuer. If the ID is only unique per issuer, the consumer must combine it with the issuer identity or another qualified identifier when storing and matching it.

Similarly, `sub` is usually only unique within an issuer's scope. When a stable identifier key across multiple issuers is needed, the system must not rely solely on the `sub` value while ignoring `iss`.

## 5. Design Example: Multiple Systems Issuing JWTs

Suppose the Acme platform has two systems:

- **Commerce Identity** issues tokens for store employees. Its store claim represents the store the employee has currently selected in the session.
- **Partner Identity** issues tokens for partner staff. Its store claim represents a store owned or managed by the partner.

If both use `store_id`, the API might confuse the two contexts. Define two distinct claims instead:

```json
{
  "iss": "https://identity.acme.example",
  "sub": "employee_42",
  "aud": "https://api.acme.example",
  "exp": 1893456900,
  "https://claims.acme.example/commerce/active-store": "store_17"
}
```

Tokens from Partner Identity can use:

```json
{
  "iss": "https://identity.partner.example",
  "sub": "partner_user_9",
  "aud": "https://api.acme.example",
  "exp": 1893456900,
  "https://claims.partner.example/partner/managed-store": "store_17"
}
```

The API clearly distinguishes which claim expresses which context. If the API needs to map both into an internal model, that mapping must be configured by **issuer, audience, and contract**, not merely by string value.

| Component | Commerce Identity | Partner Identity |
| --- | --- | --- |
| `iss` | `https://identity.acme.example` | `https://identity.partner.example` |
| Store claim name | `https://claims.acme.example/commerce/active-store` | `https://claims.partner.example/partner/managed-store` |
| Semantics | Currently selected store in the session | Store managed by the partner |
| Authoritative source | Employee relationship and permission to select store | Partner relationship and list of managed stores |
| API check | Check current permissions on the resource | Check current permissions on the resource |

Distinct names reduce the likelihood of misinterpretation. However, the API must still validate `iss`, `aud`, signature, timestamps, token type, and business policies. **Namespacing is neither an authentication nor an authorization mechanism.**

## 6. Collision Handling Rules in a JSON Claims Set

### 6.1. JSON Member Names Must Be Unique

RFC 7519 specifies that claim names in a JWT Claims Set must be unique. When receiving a JSON object with duplicate claim names, the parser must reject the JWT or return only the last-occurring duplicate member as permitted by the RFC.

Example that should not be accepted:

```json
{
  "sub": "user_42",
  "https://claims.acme.example/commerce/store-role": "viewer",
  "https://claims.acme.example/commerce/store-role": "admin"
}
```

If one component reads the first value and another reads the last value, the same token can produce two different authorization decisions. For security systems, the clearer and safer choice is to **reject payloads with duplicate claim names** at parsing time.

Do not check for duplicates only after parsing JSON into a map/dictionary if the parsing library silently overwrites earlier members. Ensure the parser or input validation layer can detect duplicate keys before data is lost.

### 6.2. Do Not Automatically Normalize Names

Do not convert all claim names to lowercase or rewrite URIs before matching. Arbitrary normalization can merge two distinct names or cause the consumer to accept a name the contract does not allow.

Example:

```json
{
  "https://claims.acme.example/commerce/store-role": "viewer",
  "https://claims.acme.example/Commerce/store-role": "admin"
}
```

The two names above are different. The consumer should accept only the exact name declared in the contract; if it receives a similar-looking unknown name, handle it per the unknown-claim policy rather than guessing it is a valid alias.

### 6.3. Unknown Claims and Allowlists

A JWT may contain claims unknown to the API. Whether to reject a token upon encountering an unknown claim depends on the protocol profile and application policy:

- If the unknown claim is unrelated to access decisions and the profile permits extensibility, the API may ignore it.
- If an endpoint requires a specific claim to identify the tenant, subject, or permission, a missing or wrongly typed claim must result in rejection.
- If an unknown claim resembles a privileged claim, never automatically map it or grant permissions.
- For systems with strict trust boundaries, use an allowlist of accepted claim names and data types per issuer/audience.

Do not treat "token has extra fields" as an error in every case, yet never allow an undefined claim to participate in a security decision.

## 7. Namespaces Must Be Accompanied by a Claim Contract

A unique name is still insufficient. Every claim used in business decisions should have a contract specifying:

| Attribute | Example: `active-store` |
| --- | --- |
| Full name | `https://claims.acme.example/commerce/active-store` |
| Namespace owner | Acme organization |
| Data type | Non-empty string |
| Semantics | Store selected in the access token context |
| Authoritative source | Issuer verifies user membership and permission to select the store |
| Authorized issuers | Commerce Identity |
| Allowed audiences | Registered commerce APIs |
| Value uniqueness scope | Store code unique across the Acme platform |
| Mandatory status | Required on store-scoped endpoints |
| Data freshness | Re-check membership when business rules require immediate revocation |
| Missing/invalid-type handling | Reject requests requiring store context |
| Change policy | Do not alter semantics in place; incompatible changes require a new name or contract |

In particular, document **who is authorized to issue the claim**. A consumer must not trust a privileged claim simply because its name resides in a familiar namespace. Signing keys and issuers must be bound to the authority to assert the corresponding claims.

## 8. Managing Namespace Changes and Compatibility

### 8.1. Changing Domain Names or Owning Organization

If an organization changes its domain name, legacy claim URIs still exist in issued tokens and contracts. One cannot simply swap the string in issuer configuration and expect all existing tokens to rename themselves. Steps required:

1. Identify which issuers remain authorized to issue the legacy name.
2. Publish the new namespace and transition schedule.
3. If emitting both legacy and new names concurrently, define one canonical source and verify they do not conflict.
4. Update consumers per audience and test both old and new tokens.
5. Stop accepting legacy names according to the schedule and maximum token lifetime.

Do not reuse an old namespace for a different meaning after migration.

### 8.2. When Is a New Version Needed?

If only documentation wording is clarified without changing semantics or data type, keep the same name and update the docs. If a change causes older consumers to interpret the claim differently—such as changing `active-store` from the selected store to the account-owning store—that is an incompatible change.

A new name can be used:

```text
https://claims.acme.example/commerce/active-store
https://claims.acme.example/commerce/account-owner-store
```

Or define a separate contract version if multiple claims must change together. Avoid appending version suffixes to every name out of habit; do so only when versioning is genuinely needed to distinguish semantics. Either way, issuers and consumers must have a clear migration plan.

### 8.3. Avoiding Conflicting Dual Claims

During a transition period, if a token carries both the old and new names, specify:

- Which claim is the authoritative source?
- If both are present with different values, reject the token or apply which conversion rule?
- Will legacy consumers ignore the new name?
- When will the issuer stop emitting the old name?

Do not leave each API to decide on its own which field takes precedence. Compatibility rules must be agreed upon in the contract and tested.

## 9. Process for Designing a Namespace for a New Claim

The following workflow can be applied before adding a claim to a token:

1. **Identify the need:** which decision the claim serves, which components need to read it, and whether the data can be fetched from a current source instead.
2. **Check standard names:** consult the IANA JWT Claims Registry and active specifications; do not redefine existing names.
3. **Determine sharing scope:** single application, multiple internal services, or multiple organizations/partners.
4. **Choose the name:** use a private claim for closed agreements; for new public claims, register the name or use a collision-resistant name in a controlled namespace.
5. **Define semantics:** data type, units, uniqueness scope, authoritative source, freshness, and missing-value behavior.
6. **Bind issuer and audience:** specify who may issue the claim and who may consume it.
7. **Define parser rules:** how duplicate names, unknown claims, wrong types, similar names, and invalid values are handled.
8. **Test compatibility:** test tokens from each issuer, old/new tokens, missing claims, duplicate names, and mismatched values.
9. **Manage lifecycle:** assign documentation ownership, change process, compatibility window, and retirement plan for legacy names.

Condensed decision flow:

```text
New claim need
       |
       v
Suitable registered claim exists?
       | Yes                   | No
       v                       v
Use standard name       Determine usage scope
                               |
                 +-------------+-------------+
                 |                           |
           Closed internal             Multi-party / partners
                 |                           |
                 v                           v
           Private claim          Public: register or use
                                  collision-resistant name
                 |                           |
                 +-------------+-------------+
                               |
                               v
                 Define contract and issuer
                               |
                               v
                 Test parser and authorization
```

## 10. Recommended Test Scenarios

| Scenario | Expected Outcome |
| --- | --- |
| Correct claim name, valid issuer and audience, matching value type | May proceed to evaluate business policies |
| Same name, but token comes from an unauthorized issuer | Reject token or ignore/reject claim per policy |
| Claim name differs in letter casing | Do not automatically treat as a valid name |
| Required claim is missing | Reject the operation requiring that claim |
| Claim has a data type violating the contract | Reject; do not perform arbitrary type coercion |
| JSON contains duplicate claim names | Reject payload per safe parser policy |
| Token contains unrelated unknown claim | Handle per the profile's unknown-claim policy |
| Old and new names both present with conflicting values | Reject or handle per defined transition rules; do not guess |
| Valid namespaced claim, but resource belongs to another tenant | Deny per resource authorization policy |

## 11. Self-Check

**Question 1.** Is renaming `tenant_id` to `https://claims.acme.example/tenant_id` enough to prevent all security bugs?

**Answer:** No. A namespaced name reduces name collision risk. The system still needs to validate issuer, audience, signature, data type, semantics, and resource permissions.

**Question 2.** An API receives tokens from two issuers, both containing `role = "admin"`. Can the API treat these two values as equivalent?

**Answer:** No, unless explicitly specified by contract and the API has verified that each issuer is authorized to issue that assertion. The same name does not guarantee the same meaning.

**Question 3.** Why should JSON with two duplicate claim member names be rejected?

**Answer:** Different parsers may handle duplicate members differently. If one component reads the first value and another reads the last value, a token can lead to inconsistent decisions. Early rejection eliminates ambiguity.

**Question 4.** Must a URI in a claim name be reachable over HTTP?

**Answer:** No. It can be used purely as a string identifier. Documentation may be published at that address, but reading a JWT does not require network access to the URI.

**Question 5.** If a claim changes its semantics while keeping the same name, do consumers need to be updated?

**Answer:** Yes. That is an incompatible contract change. Use a new name or contract version, plan a migration, and prevent legacy consumers from misinterpreting the data.

## 12. Takeaways

Namespacing enables parties to name claims independently while reducing collision risks. For safe design, use standard names when appropriate, use collision-resistant names for new public claims, and limit private claims to managed agreements. Claim names must be stable, have clear ownership, define types and semantics, and be bound to valid issuers and audiences.

**A unique name does not create trust on its own.** Only after verifying the token and applying the contract along with business policies can an API decide whether to use that claim for the current request.

## References

- [RFC 7519 — JSON Web Token (JWT), Section 4: JWT Claims](https://www.rfc-editor.org/rfc/rfc7519#section-4): defines claim names, public/private claims, and unique name requirements.
- [RFC 7519 — Section 10.1: JSON Web Token Claims Registry](https://www.rfc-editor.org/rfc/rfc7519#section-10.1): registration process for claim names.
- [IANA — JSON Web Token Claims Registry](https://www.iana.org/assignments/jwt/jwt.xhtml): lookup for registered claim names.
- [RFC 8259 — The JavaScript Object Notation (JSON) Data Interchange Format, Section 4](https://www.rfc-editor.org/rfc/rfc8259#section-4): rules and considerations regarding member names in JSON objects.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): practices for verifying issuer, audience, and not trusting received claims without validation.
