# Documenting Contracts Between Issuers and Verifiers

> **Module:** SECURITY_TOKEN_SECURITY_JWT — Security - JSON Web Token (JWT)  
> **Chapter:** Token Contracts  
> **Scope:** How to design, write, govern, and validate JWT contracts between an issuer and each recipient/verifier; applies at the protocol and system level, independent of Java, Spring, or any specific framework.

A system may issue JWTs for many APIs, applications, and services. If each side guesses which claims are mandatory, which audiences are accepted, which algorithms are used, or how expired tokens are handled, different parties can interpret the same token in incompatible ways. Such discrepancies cause authentication failures, over-privileged access, outages during key rotation, or difficulties during incident investigation.

A **token contract** is the specification documenting the agreement between the issuer and each verifier. It describes what purpose the token is issued for, who may receive it, its structure and cryptographic protection, mandatory claims, verification procedures, rejection cases, and change management processes. It serves as the shared reference for implementation, testing, operations, and cross-team coordination.

JWT does not define a single business contract template for every organization. RFC 7519 defines the format and registered claims; profiles like RFC 9068 or OpenID Connect add rules for specific use cases. Everything else must be explicitly agreed upon by the parties in a clear contract.

## 1. Goals and Scope of a Contract Document

### 1.1. Why Document It?

A contract should enable every party to answer consistently:

- **What does the issuer issue?** Which token type, profile, format, algorithms, and keys are used?
- **Who is the token for?** What are the exact audiences and valid verifiers?
- **Who is the token about?** What do subject, client, actor, and other identifiers mean?
- **Which claims are mandatory?** Data types, value domains, bounds, and cross-claim relationships?
- **What must the verifier check?** Signature, issuer, audience, token type, expiration, permissions, and state?
- **When must it reject?** Wrong token, missing data, expired, revoked, or misused purpose?
- **How are changes rolled out?** Who approves, deployment ordering, compatibility, and sunsetting legacy versions?

Documentation reduces reliance on word-of-mouth, one party's source code, or library default behaviors. It also provides a baseline to evaluate whether a proposed change widens trust boundaries or breaks compatibility.

### 1.2. A Contract Must Have Clear Boundaries

A contract should bind to **one purpose and one defined set of recipients**. If two APIs differ in audience, permissions, or verification requirements, document them as separate profiles/contracts, even if they share the same issuer and algorithms.

Example:

| Contract ID | Issuer | Recipient | Purpose |
|---|---|---|---|
| orders-access-v1 | Authorization Server A | Orders API | Read/create orders |
| inventory-access-v1 | Authorization Server A | Inventory API | Read inventory |
| storefront-id-v1 | OpenID Provider A | Storefront OIDC client | Verify login outcome |
| account-recovery-v1 | Recovery issuer | Recovery endpoint | Complete recovery request |

Never merge these contracts into a “generic JWT” merely because their headers and payloads look similar. ID tokens, access tokens, and business tokens must not be interchangeable.

### 1.3. Document Scope and Exclusions

A contract document should explicitly state:

- Which systems, environments, and endpoints are in scope.
- Which token profiles are supported.
- Relevant issuance, transport, verification, renewal, and revocation flows.
- Dependencies such as JWKS, discovery metadata, introspection, or state stores.
- Out-of-scope items, e.g., opaque refresh tokens not verified by resource servers as JWTs.

A document showing only sample payloads without naming recipients and verification behavior is insufficient as a contract.

## 2. Participants and Responsibilities

### 2.1. Defining Exact Roles

| Role | Primary responsibilities |
|---|---|
| **Issuer** | Validate token requests, select profile/audience, populate claims, sign or encrypt, publish keys, and manage lifecycle |
| **Verifier / recipient** | Accept only tokens belonging to its contract, verify cryptography and claims, enforce permissions/state, fail closed |
| **Client / caller** | Request tokens under authorized grants, send tokens to proper resources, and protect tokens in transit/storage |
| **Resource owner / subject** | Human user or entity represented in the authorization model |
| **Contract owner** | Coordinate documentation, versioning, changes, and dispute resolution |
| **Security / platform owner** | Approve cryptographic policies, key sources, lifetimes, monitoring, and incident response |

One organization may fulfill multiple roles, yet responsibilities must remain distinct. A client sending a token has no authority to declare it valid; nor does the issuer replace the verifier in enforcing object-level resource permissions.

### 2.2. Issuer Responsibilities

The issuer must:

1. Issue tokens only under approved profiles and grants.
2. Set **iss**, **aud**, token type, and claims per exact contract.
3. Never grant scopes/permissions beyond verified requests and policies.
4. Use algorithms, keys, and formats within the agreed allowlist.
5. Set appropriate lifetimes, start times, and replay constraints.
6. Publish and rotate keys according to plan; notify verifiers of incidents impacting them.
7. Provide synthetic sample tokens, claim documentation, and conformance tests.
8. Announce breaking or semantic changes prior to emitting tokens with new semantics.

The issuer must never expect verifiers to guess custom claim meanings or fetch keys from arbitrary URLs embedded in tokens.

### 2.3. Verifier Responsibilities

The verifier must:

1. Trust only configured trusted issuers and key sources.
2. Select the exact contract by endpoint/purpose, never relying solely on unverified headers or payloads.
3. Verify algorithm, signature/decryption, issuer, audience, and token profile.
4. Verify mandatory claims, data types, value domains, timestamps, and size bounds.
5. Verify scopes, resource permissions, and state when required by the contract.
6. Reject tokens that are unsupported or cannot be fully verified.
7. Never log bearer tokens, private keys, or secrets.
8. Notify the issuer/contract owner when discrepancies, anomalous tokens, or compatibility failures occur.

Verifiers should never “loosen” policies to work around issuance bugs without formal approval and controlled contract updates.

### 2.4. Change Responsibility Matrix

| Activity | Issuer | Verifier | Contract owner / Security |
|---|---|---|---|
| Propose new claim | Propose | Assess supportability | Coordinate |
| Change audience | Propose and configure issuance | Confirm recipient | Approve trust boundary |
| Change algorithm/key | Implement issuance and publish keys | Update verification | Approve cryptographic policy |
| Change lifetime | Configure issued values | Update checks/cache | Assess risk and operations |
| Change token profile | Define/issue profile | Deploy matching validator | Manage versioning |
| Emergency revocation | Signal/revoke key or token | Update state and reject | Coordinate incident |

## 3. Standard Structure of a Contract Document

A document must be detailed enough for another team to implement a verifier without guesswork. Organize it into the following sections.

### 3.1. Identification and Governance Metadata

| Field | Contents |
|---|---|
| Contract ID | Unique, stable identifier |
| Contract name | Human-readable title |
| Version | Contract version |
| Status | Draft, Review, Active, Deprecated, or Retired |
| Purpose | Intended use of the token |
| Owner | Team accountable for contents |
| Issuer | Issuer name and identifier |
| Verifiers | List of permitted APIs/clients/endpoints |
| Environments | Development, staging, production, or other environments |
| Effective date | Date the contract takes effect |
| Review date | Scheduled review date |
| References | Applicable RFCs, profiles, policies, and related docs |

Never substitute filenames or team names for a Contract ID. The Contract ID must be referenced in configurations, tests, logs, and change requests.

### 3.2. Purpose and Flow Description

Briefly describe:

- What need the token solves.
- Who requests the token and under which grant/profile.
- Where the token is sent.
- What decisions the verifier makes from verification results.
- Scenarios where the token must never be used.

Include an issuer → client → verifier flow diagram highlighting verification points and permission/state checks. The diagram should illustrate trust boundaries, not merely network hops.

### 3.3. Token Profile Definition

Explicitly specify:

- Foundational standard/profile, e.g., RFC 9068 or OpenID Connect Core.
- Object type: JWS, JWE, nested JWT, or other form.
- Allowed serialization: Compact or JSON Serialization.
- **typ**, **cty**, **crit** headers and relevant extensions.
- Whether the token is a bearer token or sender-constrained token.
- Additional profile constraints defined by the application.

If custom claims such as **token_use** or **purpose** exist, state clearly that they are application conventions rather than mandatory RFC 7519 claims.

## 4. Documenting Issuer, Audience, and Verifier Lists

### 4.1. Issuer and Key Sources

Minimum specification:

| Attribute | Required details |
|---|---|
| Issuer identifier | Exact **iss** value |
| Discovery metadata | Trusted configured discovery URI, if used |
| JWKS URI | Authorized public key source |
| Trust establishment | How verifiers establish trust in metadata/JWKS sources |
| Allowed algorithms | List of permitted algorithms |
| Key constraints | Key type, use, key_ops, size/curve |
| Rotation policy | How new keys are published, overlap period, and old key removal |
| Emergency procedure | Handling compromised keys or urgent revocation |

Never include real private keys or secrets in the document. Reference only secure key storage locations and authorized owners/teams.

### 4.2. Audiences and Recipients

Each verifier must have an exact audience identifier:

| Verifier | Required audience | Token profile | Accept other audiences? |
|---|---|---|---|
| Orders API | https://api.orders.example.com | Orders access v1 | Only if explicitly listed in contract |
| Inventory API | https://api.inventory.example.com | Inventory access v1 | Only if explicitly listed in contract |
| Storefront OIDC client | storefront-web | OIDC ID token | Per OIDC client registration |

Values are illustrative. Verifiers must match audiences per contract; avoid prefixes, substrings, or broad wildcards unless a profile defines and explicitly evaluates such rules.

If a token carries multiple audiences, document:

- Why multiple audiences are required.
- Which verifiers are listed.
- Which permissions apply at each verifier.
- Whether separate per-resource tokens are warranted.
- Blast radius if the token leaks at one of the resources.

Never share a single generic audience across all APIs just to reduce configuration count if doing so widens token scope.

### 4.3. Issuer–Verifier Matrix Table

This table prevents both sides from holding conflicting assumptions:

| Contract ID | Trusted issuer | Verifier | Audience | Token type | Status |
|---|---|---|---|---|---|
| orders-access-v1 | https://id.example.com | Orders API | https://api.orders.example.com | RFC 9068 access token | Active |
| inventory-access-v1 | https://id.example.com | Inventory API | https://api.inventory.example.com | RFC 9068 access token | Active |
| storefront-id-v1 | https://id.example.com | Storefront client | storefront-web | OIDC ID token | Active |
| partner-report-v1 | https://partner-id.example.org | Partner Reports API | https://api.partner.example.com/reports | Partner access profile | Review |

A verifier may accept only the contract rows assigned to it. Seeing the same issuer across multiple rows never allows one verifier to automatically trust all audiences or token types from that issuer.

## 5. Documenting Headers, Algorithms, and Keys

### 5.1. Header Policy Table

| Component | Accepted values/rules | Behavior on mismatch |
|---|---|---|
| **alg** | JWS allowlist per contract | Reject |
| **enc** | JWE allowlist if used | Reject if unsupported |
| **typ** | Agreed token type/profile | Reject if wrong profile |
| **kid** | Key identifier within issuer's JWKS | Look up in trusted source; reject if no matching key |
| **crit** | Only extensions fully understood and handled by verifier | Reject if critical extension unsupported |
| **cty** | Profile rules for nested/content type | Reject if semantics unsupported |
| **zip** | Only when permitted by profile with decompression bounds | Reject if unsupported |

If the contract permits only JWS Compact, state explicitly that JWE, JSON Serialization, detached payloads, and nested JWTs are out of scope.

### 5.2. Algorithm and Key Table

Example:

| Item | Specification |
|---|---|
| JWS algorithms | PS256 |
| Key type | RSA |
| Key use | sig |
| Key source | Configured issuer JWKS |
| Minimum key requirements | Per JWA RFC and organizational cryptographic policy |
| HMAC | Not accepted in this contract |
| Unsecured JWT | Reject |

This list is illustrative. Choose algorithms based on applicable profiles and cryptographic policy; never copy sample lists without evaluating interoperability and data lifecycles.

### 5.3. Key Verification Workflow

The document should outline:

1. Verifier identifies the issuer per contract configuration.
2. JWKS source is fetched from trusted metadata/URI.
3. **kid** is used only to select candidates from that issuer's key set.
4. Check **kty**, **alg**, **use**, **key_ops**, and size or curve.
5. Verify signature using the exact configured algorithm.
6. If **kid** is absent, perform a bounded JWKS refresh; never fetch arbitrary URLs from the token.
7. If a key is revoked/compromised, execute emergency procedures.

### 5.4. Key Management and Transition Windows

Contracts should state:

- Who is responsible for generating and safeguarding private keys/secrets.
- How new public keys are published before signing begins.
- Overlap interval during which verifiers accept both old and new keys.
- JWKS cache TTL and refresh rate limits.
- Conditions for removing old keys.
- Procedures when a private key is compromised.

Never put real secrets, private keys, or keystore credentials into examples. Use synthetic values and point to controlled secret stores.

## 6. Documenting the Claims Schema

### 6.1. Standard Claims Table

Each claim needs name, type, optionality, meaning, and validation rules:

| Claim | Type | Required? | Meaning and checks |
|---|---|---|---|
| **iss** | String | Yes | Exact issuer match |
| **sub** | String | Per profile | Subject per issuer/grant |
| **aud** | String or string array | Per profile | Contains verifier's audience |
| **exp** | NumericDate | Per profile | Unexpired; lifetime within policy |
| **nbf** | NumericDate | Per profile | Not used before timestamp |
| **iat** | NumericDate | Per profile | Reasonable and fresh enough |
| **jti** | String | Per profile | JWT ID; used for replay/revocation when needed |
| **client_id** | String | Per profile | OAuth client identity |
| **scope** | String per OAuth profile | Per profile | Granted permissions, validated per operation |

Do not present all registered claims as mandatory for every JWT. Name the exact profile, such as RFC 9068 or OIDC, and list that profile's exact requirements.

### 6.2. Custom Claims

For each application-defined private/public claim, document:

| Attribute | Example |
|---|---|
| Claim name | https://claims.example.com/tenant_id |
| Data type | String |
| Required | Yes in Orders access profile |
| Allowed values | Tenant ID issued by the issuer |
| Maximum length | Per organization schema |
| Security meaning | Identifies tenant scope |
| Issuer responsibility | Issue only after verifying tenant membership |
| Verifier responsibility | Verify tenant on resource and request |
| Unknown handling | Reject if contract enforces claim allowlist |

The URI claim name in this example is a namespace, not a URL that must be fetched. Claims involved in security decisions require strict schemas, trusted data sources, and rules for missing/invalid values.

### 6.3. Data Types and Bounds

Specify clearly:

- Exact JSON types; no auto-coercion from string to number/boolean.
- Minimum/maximum string lengths.
- Maximum elements in arrays.
- Maximum claim count and object/array depth.
- Value domains, enums, and matching rules.
- Duplicate member handling in JSON.
- Maximum compact token, header, payload, and ciphertext sizes.

Concrete limits are contract decisions, not RFC 7519 defaults. They must align with gateways, proxies, headers/cookies, and downstream services.

### 6.4. Unrecognized Claims

The document must clarify how verifiers treat unknown claims:

- Ignore if permitted by standard/profile and unused in security decisions.
- Reject if part of a mandatory allowlist, impacting permissions, or needed to interpret the token.
- Never use ununderstood claims to grant permissions.
- Never silently ignore known claims with wrong types or out-of-domain values.

Distinguish unknown claims from JOSE header parameters listed in **crit**. A verifier that does not understand a critical extension must reject the JOSE object.

## 7. Documenting Expiration, State, and Authorization

### 7.1. Time Policy

| Item | Required specification |
|---|---|
| Required time claims | **exp**, **iat**, **nbf** per profile |
| NumericDate | Seconds since Unix epoch |
| Maximum lifetime | Max lifetime per token type |
| Maximum token age | Max age if freshness is required |
| Clock skew | Small, justified tolerance |
| Boundary semantics | Exact behavior at **exp/nbf** equality |
| Clock source | Time synchronization and monitoring mechanism |

Never let issuers and verifiers pick different leeways undocumented. Large tolerances do not replace clock synchronization.

### 7.2. Revocation and State

Contracts must state whether tokens can be invalidated prior to **exp**, how checks work, and acceptable propagation lag:

- Short-lived access tokens with offline validation.
- Denylists keyed by **jti**.
- Token introspection.
- Session/grant versioning.
- Key revocation during incidents.
- Single-use state for recovery, email verification, or transaction tokens.

Document cache TTLs, fail-open/fail-closed behavior when dependencies fail, and maximum time for revocation state to take effect across all verifiers.

### 7.3. Authorization Policy

The document must separate:

- Token authentication: is the token valid under the profile?
- Operation permission: does the token hold the required scope/permission?
- Resource permission: is the subject/client/actor permitted to access that exact object?
- Context constraints: do tenant, environment, transaction state, or sender proof match?

Scope never replaces object-level resource authorization. For delegation, document how both subject and actor are evaluated.

## 8. Complete Contract Example

The example below is a conceptual specification for an Orders API access token. URIs, clients, lifetimes, and algorithms are synthetic data:

~~~yaml
contract:
  id: orders-access-v1
  name: Orders API access token
  version: 1.0.0
  status: active
  purpose: access_orders_resource
  owner: identity-platform
  effective_date: "2026-11-16"

issuer:
  iss: "https://id.example.com"
  jwks_uri: "https://id.example.com/.well-known/jwks.json"
  trusted_algorithms:
    - PS256

verifier:
  name: orders-api
  audience: "https://api.orders.example.com"
  accepted_profile: oauth2-jwt-access-rfc9068
  serialization: jws-compact
  accepted_typ:
    - at+jwt
    - application/at+jwt

claims:
  required:
    iss: string
    sub: string
    aud: string_or_array_of_strings
    exp: numeric_date_seconds
    iat: numeric_date_seconds
    jti: string
    client_id: string
  optional:
    tenant_id: string
    scope: oauth_space_delimited_string
  unknown_claims: ignore_if_non_security_relevant
  duplicate_names: reject

time_policy:
  max_lifetime_seconds: 600
  max_token_age_seconds: 600
  clock_skew_seconds: 30
  reject_at_or_after_exp: true

authorization:
  read_order_scope: orders:read
  create_order_scope: orders:create
  resource_check: caller_may_access_requested_order

state:
  revocation_check: required_by_risk_policy
  cache_never_exceeds_exp: true

failure:
  invalid_token: reject
  insufficient_scope: reject
  unsupported_algorithm: reject
  unknown_critical_header: reject

operations:
  key_rotation: publish_before_use
  emergency_key_compromise: revoke_and_notify_all_verifiers
  contract_change_notice_days: 30
~~~

This illustrates document structure, **not a standard schema from an RFC or library**. Values must be agreed upon by both sides. When using RFC 9068, satisfy all profile requirements in full; the example above does not replace the standard.

### 8.1. Illustrative Payload Example

~~~json
{
  "iss": "https://id.example.com",
  "sub": "user-42",
  "aud": "https://api.orders.example.com",
  "client_id": "storefront-web",
  "iat": 1794800000,
  "exp": 1794800600,
  "jti": "at-example-7f19",
  "scope": "orders:read",
  "tenant_id": "tenant-42"
}
~~~

This payload illustrates claims and data types only; it is not a signed JWT. Never embed real secrets or real user data in sample tokens. Any signed test tokens should use dedicated test keys, never production private keys.

## 9. Multi-Recipient Verification Matrix Example

One issuer can serve multiple verifiers, yet each verifier must enforce its own contract:

| Condition | Orders API | Inventory API | Storefront OIDC client |
|---|---|---|---|
| Issuer | Identity issuer A | Identity issuer A | OIDC provider A |
| Audience | Orders API URI | Inventory API URI | Storefront client ID |
| Token type | Access token profile | Access token profile | ID token |
| Required purpose | Call Orders API | Call Inventory API | Verify login |
| Scope | orders:read / orders:create | inventory:read | Not used as API scope |
| Time policy | Short access lifetime | Short access lifetime | OIDC exp/iat and flow checks |
| State checks | Revocation per policy | Revocation per policy | Nonce/session per OIDC |
| Reject others' tokens | Inventory/ID tokens | Orders/ID tokens | Access tokens / wrong-client ID tokens |

The issuer must not issue a generic-audience token expecting each verifier to infer the intended target. If multiple audiences are necessary, the contract must state so explicitly and each verifier must still validate its own audience.

## 10. Contract Conformance Test Suite

Documentation is incomplete with valid token examples alone. A test suite is needed to prove issuer and verifiers share the same understanding of the contract.

### 10.1. Positive Test Cases

- Token matches issuer, audience, type, algorithm, and key.
- Mandatory claims present with valid types and domains.
- Token valid within time policy and leeway.
- Scopes/permissions valid for the operation.
- Optional extended claims handled properly.
- Key rotation works as planned during overlap window.

### 10.2. Negative Test Cases

| ID | Input | Outcome |
|---|---|---|
| C01 | Invalid signature or key not belonging to issuer | Reject |
| C02 | Issuer outside allowlist | Reject |
| C03 | Audience belonging to another verifier | Reject |
| C04 | ID token sent to resource API | Reject |
| C05 | Algorithm outside allowlist or `none` | Reject |
| C06 | Missing mandatory claim | Reject |
| C07 | Claim with wrong type or out of bounds | Reject |
| C08 | Expired token or before `nbf` | Reject per time policy |
| C09 | Lifetime exceeds cap | Reject |
| C10 | Unsupported critical header extension | Reject |
| C11 | Serialization unsupported by contract | Reject |
| C12 | Revoked token or already-used `jti` | Reject when contract requires state |
| C13 | Valid scope but unauthorized on target resource | Reject authorization |
| C14 | New key appears before JWKS updates | Handle per rotation procedure; never fall back to untrusted key source |
| C15 | Unknown non-security claim permitted by profile | Continue after remaining checks |

### 10.3. Test Vectors and Test Data

Each test vector should record:

- Contract ID and version.
- Test objective.
- Synthetic header/payload or test token.
- Test public key and how it is obtained.
- Expected outcome.
- Expected error code.
- Tested issuer/verifier versions.

Never commit private keys, production secrets, live bearer tokens, or real personal data to repositories/docs. When tests require signatures, use dedicated test key pairs with clear lifecycle management.

### 10.4. Conformance Between Issuer and Verifier

Both sides should run the same test suite:

1. Issuer mints tokens for each test case.
2. Verifier validates and returns outcomes.
3. Both sides compare outcomes against the contract.
4. Record discrepancies and root causes.
5. Certify compatibility only when all mandatory cases pass.

An automated suite or independent conformance tool may be maintained, with results tied to specific contract and implementation versions.

## 11. Versioning and Change Management

### 11.1. When Is a New Version Needed?

Changes fall into three categories:

| Change type | Example | Impact |
|---|---|---|
| Backward-compatible, unchanged semantics | Adding an optional display claim that legacy verifiers may ignore | May bump minor/revision version per convention |
| Conditional change | Adding a new audience/verifier, optional scope, or cache policy change | Requires assessing trust scope and updating affected verifiers |
| Breaking change | Changing issuer/audience, changing claim type, requiring a new claim, incompatible token type or algorithm | Requires new contract version and coordinated rollout |

There is no single mandatory semver rule for all token contracts. Organizations should establish clear conventions, for example:

- **Major:** changes semantics or mandatory constraints such that legacy verifiers are no longer compatible.
- **Minor:** adds optional features that legacy verifiers can safely ignore.
- **Patch/revision:** fixes descriptions, examples, or typos without changing semantics.

If a change alters trust boundaries, create a new contract/profile even if internal versioning uses different rules.

### 11.2. Change Workflow

~~~mermaid
flowchart TD
    A[Propose contract change] --> B[Analyze purpose and impact]
    B --> C[Classify compatibility]
    C --> D[Issuer and verifier review]
    D --> E{Approved?}
    E -->|No| R[Revise or reject]
    E -->|Yes| F[Update docs and test vectors]
    F --> G[Deploy supporting verifiers first if needed]
    G --> H[Issuer emits under new version]
    H --> I[Monitor results and compatibility errors]
    I --> J[Retire old version on schedule]
~~~

Every change requires:

1. Rationale and requesting owner.
2. Affected contracts/profiles and verifiers.
3. Risk, compatibility, and rollback analysis.
4. Document version, test vectors, and effective date.
5. Adequate advance notice for teams to implement.
6. Deprecation plan for legacy versions and handling of unexpired tokens.

### 11.3. Deployment Order

For changes requiring verifiers to understand new claims/extensions, deploy verifier support first before the issuer begins emitting tokens requiring that feature. If the issuer emits first, legacy verifiers may reject en masse—or worse, skip security conditions if misconfigured.

For routine signing key rotation, publish new public keys before signing with the new key; maintain a bounded overlap; retire old keys after the transition window closes. Key compromise incidents follow a separate emergency revocation procedure, not normal rotation schedules.

## 12. Operating and Monitoring Contracts

### 12.1. Metrics to Track

- Tokens issued per Contract ID/profile.
- Verification success and rejection rates by reason.
- Mismatched issuer, audience, token type, algorithm, or claims.
- JWKS fetch errors, unknown kid counts, cache durations, and rotation events.
- Expired, not-yet-valid, max-lifetime-exceeded, or stale tokens.
- Introspection, denylist, replay, or transaction-state errors.
- Verifiers still running legacy contract versions.

### 12.2. Logging and Data Protection

Logs should capture contract ID, profile version, verifier, reason code, and necessary timestamps. Verified subject/client identifiers may be logged if privacy policies allow and a clear purpose exists.

Never log:

- Full bearer tokens or refresh tokens.
- Private keys, HMAC secrets, or keystore contents.
- Payloads containing unnecessary personal/sensitive data.
- Unverified URLs/claims as though they were trusted sources.

### 12.3. Incident Response

Contracts should specify:

- Points of contact for issuer, verifiers, and security owner.
- How issuer/key compromise is announced.
- How keys/tokens are revoked or profiles disabled.
- How JWKS/caches and state are refreshed across all verifiers.
- How tokens issued during the exposure window are assessed.
- How services recover and confirm the contract is healthy again.

If a verifier cannot perform a mandatory check, handle it fail-closed or via an approved fallback mechanism. Never bypass signature, audience, token type, or critical extension validation to preserve availability.

## 13. Contract Acceptance Checklist

**Definition and Governance**

- [ ] Contract ID, version, owner, status, and effective date documented.
- [ ] Purpose, endpoints, and scope clearly described.
- [ ] Issuer, verifiers, clients, and related roles separated.
- [ ] Applicable RFCs/profiles referenced.

**Issuer and Verifier**

- [ ] Issuer, JWKS/discovery, and trust establishment defined.
- [ ] Each verifier has an exact audience and dedicated profile.
- [ ] Issuer–verifier matrix contains no unintended trust combinations.
- [ ] Responsibilities for issuance, verification, revocation, and changes assigned.

**Tokens and Claims**

- [ ] JWS/JWE, serialization, `typ`, algorithms, and keys explicitly documented.
- [ ] Mandatory claims, optional claims, data types, and value domains have schemas.
- [ ] Custom claims define semantics, owner, and unknown handling.
- [ ] Time policy, lifetime, freshness, and clock skew agreed upon.
- [ ] Authorization, revocation, and replay policies documented.

**Testing and Operations**

- [ ] Positive test cases, negative test cases, and safe test vectors exist.
- [ ] Issuer and all relevant verifiers passed conformance tests.
- [ ] Key rotation and emergency revocation procedures documented.
- [ ] Versioning, notification, rollout, rollback, and sunset processes exist.
- [ ] Logging/monitoring avoids leaking tokens or secrets.
- [ ] Contacts and incident response procedures defined.

**Key takeaway:** A good JWT contract is an implementable and verifiable agreement between the issuer and each verifier. It must make clear **who issues, who receives, what the token is for, which structures and keys are accepted, which claims are mandatory, how verification/rejection works, and how changes are controlled**. If any party still has to guess, the contract is not clear enough.

## References

- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): JWT format, Claims Set, and registered claims.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): JWT verification practices, issuer/audience/algorithm binding, and preventing cross-JWT confusion.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): Access token profile for resource servers.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): ID tokens and relying party verification rules.
- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515): JWS structure and signatures/MACs.
- [RFC 7516 — JSON Web Encryption (JWE)](https://www.rfc-editor.org/rfc/rfc7516): JWE structure and encryption.
- [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517): JWK/JWKS and key parameters.
- [RFC 7518 — JSON Web Algorithms (JWA)](https://www.rfc-editor.org/rfc/rfc7518): JOSE algorithms.
- [RFC 2119 — Key words for use in RFCs to Indicate Requirement Levels](https://www.rfc-editor.org/rfc/rfc2119) and [RFC 8174](https://www.rfc-editor.org/rfc/rfc8174): Meaning of requirement keywords such as MUST, SHOULD, and MAY when writing specifications.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): Token revocation.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): Checking token state.
