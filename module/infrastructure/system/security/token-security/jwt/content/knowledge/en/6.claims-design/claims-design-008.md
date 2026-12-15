# Claims Schema Versioning and Consumer Compatibility

## 1. Why Manage Claims Schema Versions?

A **JSON Web Token (JWT)** carries a set of claims issued by an issuer under a specific contract. Consumers rely on that contract to read identifiers, audiences, lifetimes, context, and permission data. As systems evolve, the contract may change: adding claims, removing claims, changing data types, narrowing value sets, or altering the meaning of an existing claim.

If issuers and consumers deploy changes at different times, they may no longer interpret tokens identically. For example:

- The issuer starts emitting `tenant_id`, while legacy consumers only recognize `organization_id`.
- The issuer changes `roles` from a string to an array, while legacy consumers only handle strings.
- New consumers require an `account_status` claim, which older tokens do not yet contain.
- The issuer keeps the name `role` but changes its meaning from a system-wide role to a single-tenant role.

Such changes can cause service disruptions or authorization bugs if consumers guess how to convert values. **Claims schema versioning** helps issuers and consumers identify which structural, data-type, and semantic rules apply.

JWT does not have a single universal schema-version field mandatory for all applications. RFC 7519 defines the JWT format and registered claims, while claims contract versioning is typically managed by the token profile or system itself. Do not confuse the claims contract version with the version of the JWT standard.

## 2. Distinguishing JWT Version, Token Profile, and Claims Schema

Three related concepts that are not synonymous:

| Concept | Description | Example |
| --- | --- | --- |
| **JWT specification** | Format and foundational rules described in the JWT standard | RFC 7519 |
| **Token profile** | Rules for using JWT for a specific purpose/protocol, covering token type, header, claims, and validation | JWT access token per RFC 9068 |
| **Claims schema version** | Version of the claims structural and semantic contract managed by the profile/system | Internal access token schema version 2 |

A system can update its schema from version 1 to version 2 while still using the same JWT format and signing algorithm. Conversely, changing the signing algorithm or key does not necessarily change the claims schema version.

For example, a JWT header may contain `typ` to indicate content/token type per profile. For JWT access tokens per RFC 9068, the value `at+jwt` identifies the token type. `typ` is not automatically a claims schema version field. Use a header or claim as a version marker only when the contract explicitly defines its meaning.

## 3. Changes Requiring Compatibility Assessment

Not every change carries the same impact. Before modifying a schema, evaluate both **structure** and **semantics**.

### 3.1. Generally Compatible Changes

A change may be compatible if existing consumers can still read and process new tokens safely:

- Adding a new optional claim when older consumers are allowed to ignore unknown claims.
- Adding a metadata value that does not affect security decisions.
- Expanding documentation or descriptions without changing claim names, types, or meanings.
- Adding a new value to a field where all relevant consumers are designed to handle unknown values safely.

However, **adding an optional claim is not always compatible**. Consumers using strict schemas with `additionalProperties: false` may reject tokens containing new fields. One consumer might ignore unknown claims in older versions, while another enforces a strict allowlist. Verify the actual behavior of every consumer.

### 3.2. Generally Incompatible Changes

The following changes typically break compatibility for older tokens or older consumers:

- Adding a new claim to the required list.
- Removing a claim that consumers still require.
- Changing data type, e.g., string to number or object to array.
- Changing nested object structure or array element types.
- Changing format, units, or value domain in ways legacy consumers do not understand.
- Changing semantics while keeping the same claim name.
- Narrowing an enum so previously valid values are rejected.
- Renaming a claim without a transition mechanism.

In particular, **changing semantics is an incompatible change even when name and data type remain unchanged**. For example, `tenant_id` previously meant the selected tenant and later represents the account-owning tenant. Older consumers can still parse the string, yet may enforce the wrong data boundary.

### 3.3. Change Classification Table

| Change | Risk | Recommended Handling |
| --- | --- | --- |
| Add optional claim | Strict consumers may reject | Check unknown-claim policy; deploy supporting consumers first |
| Add required claim | Legacy tokens lack the field | Create a new profile/schema and roll out in phases |
| Remove optional claim | Consumers may still depend on it | Audit usage and deprecate on a schedule |
| Remove required claim | Consumers may expect the data | Update contract and consumers; never remove silently |
| Change string to array | Legacy parsers fail on type | Use a new claim or new schema version |
| Add enum value | Consumers may use closed switches/allowlists | Define handling for unknown values; update consumers first |
| Remove enum value | Legacy tokens may become invalid | Wait for legacy tokens to expire and migrate data |
| Change claim semantics | Risk of wrong permissions despite valid schema | New name or new profile; never redefine in place |
| Rename claim | Legacy consumers cannot find it | Controlled dual-read/dual-write phase |
| Increase claim size/list length | Exceeds header or parser limits | Assess limits and optimize payload |

## 4. Backward Compatibility and Forward Compatibility

The terms backward and forward compatibility are sometimes used from different perspectives. To avoid ambiguity, specify **who is the older version, who is the newer version, and which token is being processed**.

In this lesson:

- **Old consumer with new token:** can previously deployed consumers process tokens issued by the new issuer?
- **New consumer with old token:** can newly upgraded consumers process still-valid tokens issued by the old issuer?

Both directions must be tested separately. A change can work in one direction and fail in the other.

### 4.1. Issuer/Consumer Matrix

| Issuer | Consumer | Question to Verify |
| --- | --- | --- |
| Old | Old | Baseline behavior before changes |
| New | Old | Does the old consumer accept new claims/values? |
| Old | New | Does the new consumer support old tokens during transition? |
| New | New | Do both sides enforce the new schema consistently? |

Do not test only the newest issuer/consumer pair. During rollout, old/new combinations can run concurrently because issued tokens remain valid until expiry and multiple APIs are rarely upgraded simultaneously.

### 4.2. Example: Adding a Claim

Schema version 1 has:

```json
{
  "iss": "https://identity.example.org",
  "sub": "user_42",
  "aud": "https://api.orders.example.org",
  "exp": 1893456900,
  "tenant_id": "tenant_17"
}
```

Version 2 adds an optional `account_tier` claim:

```json
{
  "iss": "https://identity.example.org",
  "sub": "user_42",
  "aud": "https://api.orders.example.org",
  "exp": 1893456900,
  "tenant_id": "tenant_17",
  "account_tier": "business"
}
```

Old consumers are compatible only if they accept supplemental claims and do not reject tokens via strict schemas. New consumers must continue processing old tokens when `account_tier` is absent, if the profile defines this claim as optional. If a new operation genuinely requires `account_tier`, that operation must check presence and validity separately.

## 5. How to Identify Schema Versions

No single method fits every architecture. Choose one that is clear, stable, and bound to issuer, audience, and token type.

### 5.1. Configuring Schema by Issuer and Audience

A consumer can preconfigure:

```text
issuer: https://identity.example.org
audience: https://api.orders.example.org
token_profile: orders-access-token
schema_version: 2
```

Advantages:

- No need to add a version claim to every token.
- The consumer controls which profiles are allowed per issuer/audience.
- Avoids relying on version values placed arbitrarily into the payload by an issuer.

The trade-off is needing synchronized configuration across consumers and a plan when one issuer emits multiple profiles.

### 5.2. Contract-Defined Version Claim

A system may define a custom claim to express the version:

```json
{
  "iss": "https://identity.example.org",
  "sub": "user_42",
  "aud": "https://api.orders.example.org",
  "exp": 1893456900,
  "https://claims.example.org/profile_version": "2"
}
```

The claim name and value `2` are illustrative conventions. JWT does not define a universal schema-version claim named `version`, `ver`, or `schema_version` for all applications.

If using a version claim:

- Define the name, data type, value set, and semantics in the contract.
- Specify which versions apply to which issuers, audiences, and token types.
- Verify signature and token constraints before trusting the version claim in the payload.
- Map the version value only to a schema within a configured allowlist.
- Reject unsupported versions or versions inappropriate for the issuer/audience.

Never allow an unverified version claim to select a looser schema to bypass security checks. A consumer may perform basic JSON parsing before verification, but never use that value to make trust decisions.

### 5.3. Distinguishing Version Claims from JOSE Headers

JOSE headers have parameters such as `alg`, `kid`, and `typ`. They serve token processing and identification under JOSE/profile mechanisms. `typ` can help distinguish token types, yet it is not automatically a claims schema version.

Headers are read before verification to determine how to verify, so initial header values remain untrusted data. Allowed algorithms and keys must come from trusted configuration, not arbitrary selection by the token. Only after verification may the consumer use header information protected by the profile.

Do not confuse `kid` (key identifier) with schema version; rotating signing keys does not change the claims contract.

### 5.4. Selecting a Schema When No Marker Is Present

If legacy tokens lack a version claim, the consumer needs an explicit rule to identify the legacy profile, such as issuer/audience/token-type configuration and transition deadlines. Never guess the version based on "which fields the token appears to contain."

If multiple schemas accept the same structure with different security semantics, the consumer must have a reliable way to distinguish them or reject ambiguous tokens.

## 6. Rollout Strategies for Schema Changes

### 6.1. Adding a New Optional Claim

This is usually easier to deploy if legacy consumers are permitted to ignore unknown claims.

Suggested sequence:

1. Publish the new claim contract, data type, and semantics.
2. Check whether current consumers reject unknown claims.
3. Update consumers to accept the new claim without hard-depending on it.
4. Test old and new tokens.
5. Update the issuer to start emitting the claim.
6. Enable features depending on the claim only after required consumers are ready.

If legacy consumers use closed schemas, update them or route tokens by profile before the issuer emits the new claim.

### 6.2. Adding a New Required Claim

One cannot immediately emit a new claim and simultaneously require all existing consumers to enforce it. A safe transition process:

1. Define the new profile/schema version.
2. Update consumers to support both old and new profiles, each with explicit validation.
3. Deploy updated consumers first and verify readiness.
4. Update the issuer to issue tokens under the new profile for target audiences/consumers.
5. Monitor old/new token ratios and validation errors.
6. Wait for old tokens to expire, plus clock skew and needed cache/propagation buffers.
7. Retire acceptance of the old profile once no valid consumers or tokens remain to support.

If parallel support is impossible, schedule a controlled cutover window with assessed disruption impact.

### 6.3. Renaming or Changing a Claim's Type

Suppose version 1 uses `roles` as a string, and version 2 needs an array of strings. Do not change the type in place while legacy consumers are still running.

A new claim can be used during transition:

```json
{
  "roles": "order_reader",
  "https://claims.example.org/roles": ["order_reader"]
}
```

The example above illustrates only the transition technique. The contract must specify which claim is authoritative, how to handle mismatches between the two values, and when the legacy claim stops. Never let each consumer independently pick which value wins.

### 6.4. Retiring an Old Schema

Stop supporting an old schema only when:

- The issuer has stopped issuing legacy tokens.
- Legacy tokens have expired or been revoked via a trusted mechanism.
- Caches, queues, or intermediaries no longer hold legacy tokens requiring processing.
- Relevant consumers have migrated to the new profile.
- Logs and metrics no longer show legitimate usage of the legacy schema over a defined observation window.

Do not delete legacy validation the moment the issuer deploys the new version; already-issued access tokens may still be valid.

## 7. Parallel Read/Write Strategies (Dual-Read and Dual-Write)

### 7.1. Dual-Read

Consumers temporarily support both the old and new claim names:

- If only the old claim is present, convert according to defined rules.
- If only the new claim is present, use the new claim.
- If both are present and equivalent, accept per rules.
- If both are present and conflict, reject the token or apply the contract-defined error behavior.

Do not use a "try new field, if invalid fall back to old field" pattern for privileged claims without explicitly handling error cases. That can mask conflicting data.

### 7.2. Dual-Write

The issuer can emit both old and new claims during a compatibility period. Do so only when:

- Both fields have a deterministic mapping and share the same authoritative data source.
- There is no possibility of generating conflicting values.
- Both old and new consumers know how to handle them.
- There is a scheduled date to stop emitting the old claim.

Prolonged dual-write increases token size and drift risk. Set clear end dates, tracking metrics, and removal criteria.

### 7.3. Never Change Semantics Under the Same Name

If old and new claims have different semantics, never dual-write under the same name or map them as if equivalent. Use distinct names or separate profiles so consumers do not misinterpret them. Changing the semantics of a privileged claim is a security change requiring review and testing as a breaking change.

## 8. Managing Multiple Issuers and Multiple Consumers

A large system may accept tokens from multiple issuers, and each issuer may emit tokens for multiple audiences. Never assume all of them share the same schema simply because all are JWTs.

Manage contracts by explicit combinations:

| Component | Governance Question |
| --- | --- |
| Issuer (`iss`) | Which party is allowed to issue tokens and which claims? |
| Audience (`aud`) | Which consumers/resource servers are allowed to receive them? |
| Token type/profile | Access token, ID token, or specialized token type? |
| Schema version | Which structural and semantic claims rules apply? |
| Signing keys | Which keys are authorized to verify tokens from this issuer? |
| Validation policy | Which claims are required, optional, conditional, and which values are valid? |

For example, the same issuer might issue access tokens for the orders API and the payments API. Those two APIs may need different claim sets. A `payment_limit` claim should not be accepted at the orders API merely because the issuer also emits it for the payments API.

Consumers should use an allowlist configuration bound to issuer, audience, and profile to determine the accepted schema. Never select a schema based solely on custom claim names or client-supplied data.

## 9. Unexpired Tokens During Transitions

A JWT is data issued and signed at a point in time. When an issuer upgrades its schema, existing tokens do not transform automatically. A new consumer can continue receiving legacy tokens until they expire, unless a revocation or bounding mechanism is in place.

When planning a migration, account for:

- Maximum lifetime of legacy access tokens.
- Allowed clock skew when checking `exp` and `nbf`.
- Token caching duration at clients, gateways, or intermediaries.
- Configuration and key synchronization time across consumers.
- Whether refresh tokens generate access tokens under the new profile.
- Revocation or introspection mechanisms if tokens must terminate early.

Never use `iat` or a client-controlled version claim to automatically trust older tokens. Acceptance of a legacy schema must stay within a time-bounded policy bound to specific issuers/audiences.

## 10. Schema Versioning and Key Rotation Are Separate Concerns

These two changes often occur near each other, yet must be managed independently:

| Change | Primary Impact | Control Mechanism |
| --- | --- | --- |
| Schema versioning | Claim names, types, required/optional, semantics | Profile/schema registry, consumer/issuer rollout, legacy token compatibility |
| Key rotation | Signing keys used to create/verify tokens | JWKS/key distribution, `kid`, old/new key overlap, revocation of compromised keys |

Keys can be rotated without changing the schema. The schema can be changed while still signing with the current key. If done concurrently, test both combinations during the overlap window: legacy-schema tokens signed with the old key and new-schema tokens signed with the new key.

Never use `kid` to indicate schema version; `kid` identifies keys. Do not treat key rotation as a way to revoke all legacy tokens if the system still accepts the old key during an overlap window.

## 11. Compatibility Testing Before Release

A schema versioning test suite should include:

| Case | Expected Outcome |
| --- | --- |
| Old issuer emits old token, old consumer receives | Works as baseline |
| New issuer adds optional claim, old consumer receives | Accepted if unknown-claim policy permits |
| New issuer emits new schema, new consumer receives | Validates and processes properly |
| New consumer receives old token | Supported during transition if old profile remains permitted |
| Token lacks new claim while old profile is valid | Not mistakenly rejected against new schema |
| New-schema token lacks new required claim | Rejected |
| Claim changes data type | No automatic type coercion or alternate interpretation |
| Old and new claims both present with conflicting values | Rejected or handled per explicit transition rules |
| Unsupported version claim | Safely rejected |
| Version claim from token with invalid signature | Not used to select a trusted schema |
| Schema-valid token with wrong issuer/audience | Rejected |
| Unexpired old token after issuer upgrade | Handled per defined overlap policy |
| Expired or revoked old token | Rejected per time/state rules |
| New schema increases token size | Remains within transport/parser limits |

Test with signed tokens in a test environment rather than validating standalone JSON payloads only. Also monitor metrics and logs to identify which consumers still use the legacy schema.

## 12. Example Deployment: Migrating from Schema 1 to Schema 2

Suppose schema 1 contains:

```json
{
  "iss": "https://identity.example.org",
  "sub": "user_42",
  "aud": "https://api.orders.example.org",
  "exp": 1893456900,
  "tenant_id": "tenant_17",
  "roles": "order_reader"
}
```

Schema 2 standardizes `roles` into an array and adds a namespaced version claim:

```json
{
  "iss": "https://identity.example.org",
  "sub": "user_42",
  "aud": "https://api.orders.example.org",
  "exp": 1893456900,
  "tenant_id": "tenant_17",
  "roles": ["order_reader"],
  "https://claims.example.org/profile_version": "2"
}
```

A rollout roadmap can include:

1. Publish schema 2 and the mapping rule converting old `roles` to an array.
2. Deploy consumers capable of reading schema 1 and schema 2, with separate validation per version.
3. Test schema 1 tokens, schema 2 tokens, and invalid/unsupported version markers.
4. Enable the issuer to emit schema 2 per audience or ready consumer group.
5. Monitor remaining accepted schema 1 token volume and consumer errors.
6. Wait for schema 1 tokens to expire, accounting for clock skew and caching.
7. Stop issuing and then stop accepting schema 1 according to published policy.

If transition tokens contain both old and new `roles`, the issuer must generate both values from the same authoritative source. Consumers must reject the token if the two values are not equivalent under the mapping rules. Never pick whichever value grants broader permissions.

## 13. Common Pitfalls

| Pitfall | Consequence | Prevention |
| --- | --- | --- |
| Assuming JWT has a built-in standard version claim | Parties interpret `ver` or `version` differently | Explicitly define profile/version claims |
| Adding a required claim immediately | Old consumers/tokens get rejected | Roll out in parallel with overlap window |
| Testing only new issuer with new consumer | Misses old/new combinations running in production | Test the full issuer/consumer matrix |
| Changing type while keeping claim name | Consumers may misparse or dangerously coerce types | Use a new claim or new schema version |
| Changing semantics while keeping name | Wrong authorization decisions without parse errors | Define a new name/profile |
| Trusting version marker before verifying token | Attackers may select a weaker schema | Use marker only after verification and allowlist check |
| Using `kid` as schema version | Mixes key lifecycle with data contract | Manage key rotation and schema versions separately |
| Deleting old schema the moment issuer upgrades | Valid unexpired tokens get rejected unexpectedly | Wait for expiry/revocation and monitor usage |
| Dual-write with no end date | Bloated payloads, complex logic, and drift | Set explicit removal criteria and dates |
| Defaulting new claim when missing | May assign wrong permissions or context | Fail closed on security-relevant data |

## 14. Self-Check Scenario

An issuer currently emits schema 1, where `roles` is a string. The system wants to migrate to schema 2, where `roles` is an array of strings. Some consumers have upgraded, while some legacy consumers are still running. Access tokens have a maximum lifetime of 10 minutes.

**Question 1:** Can the issuer immediately change `roles` to an array for all consumers?

**Answer:** No, if legacy consumers still expect a string. Deploy consumers supporting schema 2 first or route profiles by audience/consumer; only then switch the issuer.

**Question 2:** Should new consumers continue accepting schema 1 tokens?

**Answer:** Yes, if schema 1 remains in the accepted profiles list and separate validation for schema 1 is maintained during the transition window. Do not use schema 2 with type coercion to interpret schema 1 tokens.

**Question 3:** A token has `profile_version = "99"`, but its signature has not been verified. Should the consumer select schema 99 to parse and process it?

**Answer:** No. An unverified marker is untrusted data. Consumers select schemas only from trusted configuration and verified markers; unsupported versions must be rejected.

**Question 4:** After the issuer stops issuing schema 1, can schema 1 validation be deleted immediately?

**Answer:** No. Already-issued schema 1 tokens may still be unexpired or cached. Retire support only after legacy tokens have expired/been revoked and consumers no longer need to process them.

## 15. Takeaways

Claims schema versioning is the versioning of the **data and semantic contract** between issuers and consumers. Classify changes before deploying, bind applicable issuers/audiences/token profiles, test both old consumers with new tokens and new consumers with old tokens, and allow an overlap window for already-issued tokens.

Prefer controlled additive changes when consumers can safely ignore new claims. For type, name, requiredness, or semantic changes, use a new profile/schema version and phased rollout. **Never let legacy tokens be interpreted under a new schema simply because the claim names look the same.**

## References

- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): JWT structure, Claims Set, and registered claims.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): practices for verifying issuer, audience, algorithms, and distinguishing token types.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): example of a token profile and access token claims/header rules.
- [RFC 8259 — The JavaScript Object Notation (JSON) Data Interchange Format](https://www.rfc-editor.org/rfc/rfc8259): JSON data types and structure.
