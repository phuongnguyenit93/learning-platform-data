# What a Claim Is and the Relationship Between Claims and Business Logic

## 1. What is a Claim?

In a **JSON Web Token (JWT)**, a *claim* is a **name–value** pair within a JSON object carrying information asserted by the token issuer (*issuer*) about a subject, an access session, or the context in which the token is used. The collection of these pairs is called a **JWT Claims Set**.

Example of a claims set:

```json
{
  "iss": "https://identity.example.net",
  "sub": "user_42",
  "aud": "https://api.orders.example.net",
  "exp": 1767226500,
  "tenant_id": "tenant_17",
  "scope": "orders:read orders:create"
}
```

Here, the issuer asserts that the token is intended for the orders API, has the subject `user_42`, relates to tenant `tenant_17`, and carries the granted access scopes. These are **assertions made by the issuer**; the receiving API must verify the token and decide whether each assertion is sufficiently trustworthy for its intended use.

Three concepts need to be distinguished:

- **Claim**: a specific piece of information, such as `sub = "user_42"`.
- **Claims Set**: the entire JSON object consisting of the claims in the payload.
- **JWT**: the format carrying the Claims Set along with the information necessary to protect, transmit, and validate the token. A JWT can be signed using JWS or encrypted using JWE; the actual format and protection mechanism depend on the protocol in use.

In a typical signed JWT, the payload is **Base64URL-encoded for representation**, not for secrecy. Anyone holding the token can usually read the claims. A valid signature detects payload tampering and authenticates the signing source against a trusted key; the signature **does not by itself prove** that all business information is still current, that the bearer of the token is the legitimate subject, or that the subject is permitted to act on a given resource.

## 2. What Do Claims Represent in a Business System?

Claims establish a **data contract between the token issuer and the token consumer**. That contract specifies what information the API can understand, what that information means, who is responsible for asserting it, and under what conditions it may be used to make decisions.

Common claims can be divided into four groups by purpose:

| Group | Examples | Related Business Questions |
| --- | --- | --- |
| Subject and issuer | `sub`, `iss` | Who or what entity does the token refer to? Who issued this assertion? |
| Token bounds and purpose | `aud`, `exp`, `nbf`, `iat`, `jti` | Who is the token intended for, when can it be accepted, and which token instance needs to be identified? |
| Business context | `tenant_id`, `organization_id`, `region` | Which data space or organization does the request belong to? |
| Granted access capabilities | `scope`, `roles`, `permissions` | Which scopes or roles did the issuer grant, and how will the recipient interpret them? |

Names in the last two groups are typically **custom claims**: JWT does not define a universal interpretation of `tenant_id`, `roles`, or `permissions` across all systems. For example, `roles = ["manager"]` in a sales system does not necessarily have the same meaning as `manager` in an HR system.

**A claim is not synonymous with a business record.** `sub = "user_42"` is typically a stable identifier used to look up a user within an agreed issuer scope; the token does not contain the entire user profile. `tenant_id = "tenant_17"` may identify the tenant context selected at issuance time, but it does not guarantee that the user is still a member of that tenant when an API processes a request.

## 3. From Business Data to Claims: Intentional Mapping

Not every field in a database should be placed into a JWT. When designing claims, work backward from the **needs of the token consumer** to the necessary claims:

1. **Identify who receives the token.** For example, the orders API needs to know the issuer, the token audience, and the subject identifier. A reporting service may need a different set of claims.
2. **Identify the decisions to be made.** Does the API need to check the endpoint invocation scope, the selected tenant, or permission to access a specific order?
3. **Identify the source of truth.** Which data can be asserted by the identity system, and which data is known only to the business service?
4. **Assess volatility.** If permissions or state change within the lifetime of the token, the API needs to look up the latest state or have an appropriate revocation/refresh mechanism.
5. **Define the claims contract.** Specify the name, data type, semantics, identifier scope, issuing source, consumers, mandatory status, and handling rules when missing or invalid.

Selection examples:

| Information | Should it be a claim? | Reason |
| --- | --- | --- |
| Subject identifier `sub` | Usually yes | Helps the API associate actions with a subject; uniqueness scope must be defined per `iss`. |
| Target API `aud` | Should be included and validated | Prevents accidentally accepting tokens issued for another system. |
| Granted scope `scope` | Yes, when appropriate for the protocol | Helps check operation scope; does not replace per-object access control rules. |
| Active selected tenant `tenant_id` | Can be included, per contract | Convenient for data partitioning, but must still be verified against the resource's tenant and membership when required. |
| Wallet balance, order price, account status | Usually no | Easily becomes stale; the system owning the data must provide current values. |
| Passwords, secret keys, sensitive personal data | No | Tokens are easily copied, logged, or read if only signed; creates unnecessary data exposure risk. |

If a claim such as `email` is used for UI display, accept the possibility that the information may be stale. If email is used as an authorization key or primary identifier, changing the email will break the model; generally, a stable, non-reused identifier defined by contract should be used.

## 4. Example: Claims in a Multi-Tenant Order Management API

Suppose a platform has multiple stores (**tenants**). A user selects store `tenant_17` to work with orders. The identity service issues an **access token** with an illustrative Claims Set:

```json
{
  "iss": "https://identity.example.net",
  "sub": "user_42",
  "aud": "https://api.orders.example.net",
  "iat": 1767225600,
  "nbf": 1767225600,
  "exp": 1767226500,
  "jti": "token_a81f",
  "tenant_id": "tenant_17",
  "scope": "orders:read orders:create"
}
```

The two timestamps `iat` and `exp` in the example are **900 seconds (15 minutes)** apart, represented in seconds since the Unix epoch. The values are only to illustrate the data contract, not a usable token. `tenant_id` and the naming of scopes `orders:read`, `orders:create` are conventions specific to this example system.

Upon receiving `GET /orders/order_123`, the order service needs to combine **token validation** and **business checks**:

```text
Request: GET /orders/order_123
  |
  +-- 1. Verify signature / cryptographic protection against trusted configuration
  +-- 2. Validate iss, aud, exp, nbf (if present), token type, and required constraints
  +-- 3. Extract sub, tenant_id, scope from verified claims
  +-- 4. Require scope "orders:read"
  +-- 5. Load order_123 and verify order.tenant_id == tenant_id in context
  +-- 6. Check current policies: owner, membership, roles,
  |      order status, and other access rules if applicable
  +-- 7. Return data only when all mandatory conditions pass
```

For example, having `orders:read` in `scope` **does not automatically** permit reading every order. If `order_123` belongs to `tenant_99`, or the user does not have permission to view that specific order, the request must still be rejected. Do not rely solely on a `tenant_id` sent by the client in a URL/header to determine partitioning; bind the tenant in the request to the verified token context and check permissions on the actual resource.

Conversely, a token lacking `orders:read` must not be automatically elevated in privilege just because the order record has `owner_id = "user_42"`. The exact rules are a business choice, but they must be enforced consistently at the access control point.

### One Claim, Many Misinterpretations

Suppose a token contains `"roles": ["admin"]`. Without clearly defining **admin of which system, which tenant, and for which actions**, an API might mistake this for global administrative privilege. When roles need to be scoped to an organization, the contract can express this through a verified tenant context or a dedicated authorization structure. The recipient must still apply its own policies; never treat a role name issued by an arbitrary issuer as absolute authority.

## 5. How Claims, Authentication, and Authorization Relate

The three steps are related but do not replace one another:

| Step | Question | Primary Data |
| --- | --- | --- |
| **Token validation** | Is the token from a trusted issuer, for the right recipient, within its validity period, of the right type, and validly protected? | `iss`, `aud`, `exp`, `nbf`, algorithm, keys, and acceptance configuration |
| **Subject context resolution** | Who is the token about, and which tenant/session is the request operating in? | `sub`, `tenant_id`, and accepted context data |
| **Business authorization** | Is the subject allowed to perform this action on this resource *right now*? | `scope` or related claims **combined with** policies, ownership relationships, state, and current data |

JWT is a mechanism for **transferring a set of verifiable assertions between components**. It does not independently decide all permissions in business logic. For example, a payment system may accept a valid token for the `payments:create` operation, yet must still deny the request if the account is locked, the limit is insufficient, or the transaction violates permitted state transitions.

In a machine-to-machine model, `sub` may represent a service or a technical principal, not necessarily a human. Likewise, the same person can hold multiple roles across multiple organizations; claims should not be assumed to carry global meaning by default.

## 6. Trust Boundaries to Document in the Contract

**Who is authorized to assert what?** An identity issuer may be trusted to assert `sub`, yet lack the data needed to assert the latest credit limit. If multiple issuers are accepted, the consumer must configure separate issuers, audiences, algorithms, trusted keys, and meaningful claim sets for each; never merge values that share a name but differ in semantics.

**Claims can become stale.** When a user is disabled, leaves an organization, has a role revoked, or when an order changes ownership, an already-issued token may remain valid until `exp`. For volatile permission data, consider short token lifetimes, authorization checks against current data, revocation mechanisms, or referencing state at an authoritative source. Choose measures based on the business's revocation latency requirements.

**Tokens can be stolen or replayed.** Having a valid signature does not prove the request sender is the original subject. Protect transport channels and token storage, and reduce token lifetimes; for high replay-protection requirements, consider sender-constrained tokens bound to key possession, `jti` combined with an appropriate tracking mechanism, or dedicated anti-replay controls. `jti` alone does not prevent replay without enforcement logic.

**Claims can expose data.** A signed JWT does not encrypt its contents by default. Avoid placing secrets, overly large permission lists, unnecessary personal information, or sensitive business data into the payload. If token-level confidentiality is needed, evaluate JWE alongside transport and key management requirements; encrypting a token also does not replace access control checks.

**A token should have a single, clear purpose.** Do not arbitrarily use a login ID token as an API access token. The consumer must verify the exact token type, audience, and claims profile according to the applicable protocol, avoiding acceptance of a cryptographically valid token used for the wrong purpose.

## 7. Conventions for Maintainable Claims Design

### Distinguishing Standard Claims and Custom Claims

RFC 7519 defines registered claim names such as:

- `iss` (*issuer*): the party that issued the token.
- `sub` (*subject*): the subject referred to; the identifier must be interpreted within the issuer/contract scope.
- `aud` (*audience*): intended recipients; can be a string or an array of strings.
- `exp` (*expiration time*): the time after which the token is no longer accepted.
- `nbf` (*not before*): the earliest time at which the token is accepted.
- `iat` (*issued at*): the time at which the token was issued.
- `jti` (*JWT ID*): unique identifier for the JWT; useful for tracking or anti-replay policies if supported.

Standard claims are not automatically mandatory in **every** JWT; the application or protocol profile must specify which fields are required and validate accordingly. The timestamps `exp`, `nbf`, and `iat` use the **NumericDate** format; do not compare them as date strings.

Fields such as `tenant_id`, `roles`, and `permissions` are custom conventions or defined by another protocol profile. Avoid naming custom claims identically to registered claims while giving them different meanings. When sharing across multiple organizations or issuers, URI-formatted claim names can be used to reduce collisions, while clearly documenting their semantics.

### Contract Template for a Business Claim

| Attribute | Example for `tenant_id` |
| --- | --- |
| Name and data type | `tenant_id`: non-empty string |
| Semantics | The tenant for which the access token was issued in the current session/context |
| Authoritative source | The issuing service verifies permission to select the tenant before including it in the token |
| Uniqueness scope | Tenant ID following platform conventions, not inferred from display names |
| Valid recipients | Orders API listed in `aud` |
| Required or optional | Mandatory for the multi-tenant API in the example |
| Validation at use | Match against the resource's tenant; verify current membership if policy requires |
| Error handling | Missing, wrong type, mismatch, or insufficient permissions: deny according to API rules |
| Lifecycle / volatility | Session tenant may change; issue a new token when switching context |

For `scope`, define the permission names, applicable context, representation (such as a space-delimited string per the OAuth profile in use), and relationship to business authorization rules. Do not assume `scope`, `scp`, `roles`, and `permissions` are synonymous across all issuers.

### Consumer Implementation Principles

1. Extract authorization data only from a **fully validated token**, not directly from a freshly decoded payload.
2. Bind the issuer, audience, token type, and accepted algorithms via configuration; do not select trusted algorithms based solely on suggestions inside the token.
3. Validate the data type and presence of every required claim. Missing values, wrong types, or invalid semantics must be handled explicitly, typically by denying access.
4. Separate **token scope checks** from **resource-level permission checks**. Every access point for sensitive data must enforce the necessary policies.
5. Keep payloads small, minimize personal data, and document contract changes so issuers and consumers do not misinterpret them.

## 8. Common Misconceptions

| Misconception | Correct Understanding |
| --- | --- |
| "Claims in a JWT are guaranteed to be true because it is signed." | A signature protects integrity and verifies the signing source; data must still be accepted from the right issuer for the right purpose and may already be stale. |
| "Having `role=admin` means allowed to do everything." | Must determine the scope of the role, the API policy, and permissions on the specific resource. |
| "Having `tenant_id` means no need to check the data's tenant." | Cross-tenant access must be prevented by matching the tenant, subject permissions, and resource. |
| "Stuffing all user data into the token eliminates all queries." | Bloats payload, leaks data, and goes stale easily; include only information genuinely needed at time of use. |
| "As long as the token is unexpired, permissions remain valid." | Permissions, account status, and resources can change before `exp`; choose corresponding refresh/revocation strategies. |
| "A JWT is required to contain `roles` and `scope`." | They depend on the token profile and inter-system contract; not every JWT contains them. |

## 9. Self-Check Scenario

A verified access token has `sub = "user_42"`, `tenant_id = "tenant_17"`, `scope = "orders:read"`, and is not expired. The user requests to read order `order_777`. Actual data shows the order belongs to `tenant_17`, but the new policy only permits the order owner or customer support staff to read it; `user_42` belongs to neither group.

**Question:** Should the order data be returned?

**Answer:** **No.** The claims indicate the issued context and scope, but do not satisfy the authorization condition on the specific order. If the API only checks that the JWT is valid and has `orders:read`, it has bypassed business policy.

When designing claims for another system, ask yourself: *What does the consumer truly need to know from the issuer, who is the source of truth for that information, how long does the information remain valid, and what business conditions must the API still check?* Answering these four questions forms the foundation for putting claims in their proper role within a security architecture.

## References

- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): defines JWT Claims Set, claim name categories, and registered claim names.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): JWT security best practices, especially regarding validation of algorithms, audience, issuer, and avoiding confusion between token types.
