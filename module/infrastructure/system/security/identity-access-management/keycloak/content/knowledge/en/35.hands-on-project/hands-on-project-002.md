# Designing Client Scopes, Mappers, and Audiences by Contract

A system where login succeeds can still issue tokens containing excessive permissions, missing audiences, or claims that the API interprets differently from the identity administration team. In this hands-on lab, you design token contents from a contract agreed upon by the issuer, the calling application, and the receiving API; you then configure Keycloak and verify both valid tokens and cases that must be rejected.

This lesson belongs to the **Hands-On Projects** chapter of the Keycloak identity management platform. The steps focus on OIDC and are independent of application language and framework. You can apply them to frontends, backends, mobile devices, or APIs protected by appropriate protocol libraries.

## 1. Lab Problem Statement and Expected Outcomes

The learning platform has three primary components (plus an out-of-scope billing API):

| Component | Identifier in Lab | Responsibility |
| --- | --- | --- |
| Keycloak realm | `learning-lab` | Authenticate and issue tokens per configuration |
| User application | `portal-web` | Sign in using Authorization Code with PKCE; call the learning API |
| Learning API | `learning-api` | Read courses, update courses, and enforce tenant checks |
| Billing API | `billing-api` | Manage billing operations, outside the token scope of this lab |

`portal-web` needs to request read or write permissions for `learning-api`. Some users also hold roles in `billing-api`, but tokens issued for learning flows must never accidentally expand to the billing API.

Expected outcomes after completing the lab:

1. A token contract specifying claim names, data types, sources, consumers, and handling when missing or malformed.
2. Two optional client scopes for read and write permissions; one default scope for managed context.
3. Role, attribute, and audience mappers producing the exact expected payload.
4. An API that verifies the token, audience, scope, role, and tenant per the contract.
5. Evidence demonstrating that compliant tokens are accepted and out-of-contract tokens are rejected.

Perform this only in a test realm using synthetic data. The steps below are instructions for building the lab, not an indication that changes have been applied to a running system.

## 2. Distinguishing Concepts Before Configuring

| Concept | Question It Answers | Example |
| --- | --- | --- |
| Client | Which application or component is registered in Keycloak? | `portal-web`, `learning-api` |
| Client scope | Which bundle of mappers and role scope mappings applies to a client? | `learning-api.read` |
| OAuth `scope` parameter | Which scope is the client requesting for this transaction? | `openid learning-api.read` |
| Role | Which assigned permissions does an identity hold? | Client role `course-read` |
| Role scope mapping | Which roles are permitted to enter a client's or scope's token? | Allow only read roles when read scope is requested |
| Protocol mapper | Which data or setting is represented as a claim? | Attribute `tenant_id` mapped as a string claim |
| Audience `aud` | Which recipient is this token intended for? | `learning-api` |
| `azp` claim | In this Keycloak token context, which client received the token? | `portal-web` |

A client scope is a configuration object, not an account and not a permission granted directly to a user. The fact that a client sends the string `learning-api.write` must never be treated as proof that the user holds write permission.

Similarly, an audience identifies the intended recipient of a token but does not automatically authorize every operation at that recipient. The API must still verify permissions and resource ownership. A token with `aud=learning-api` that lacks the write role must be rejected when updating a course.

Do not use `azp` as a substitute for checking `aud`. If the API has a policy accepting only specific calling applications, it may additionally check the authorized party per the contract; that check complements the audience check.

## 3. Writing the Contract Before Opening the Admin Console

### 3.1. Access Rules for the Lab

This lab uses explicit rules:

- Reading a course requires audience `learning-api`, scope `learning-api.read`, and client role `course-read`.
- Writing a course requires audience `learning-api`, scope `learning-api.write`, and client role `course-write`.
- Both operations apply only to resources belonging to the identity's tenant under the lab policy.
- Billing roles must not appear in tokens issued for these two scopes.
- The ID token serves `portal-web`'s login session; the API receives the access token.

Separating scopes and roles here is a design decision: scopes constrain the transaction scope requested by the client, while roles represent the identity's permissions within that scope. Not every system requires checking both, but if this model is chosen, both the issuer and the API must enforce it consistently.

### 3.2. Access Token Contract Table

| Field | Type or Value | Trusted Source | Rule at `learning-api` |
| --- | --- | --- | --- |
| `iss` | Exact issuer URL of `learning-lab` | Realm and hostname configuration | Must match the issuer configured at the API |
| `sub` | Subject identifier string | Issuer | Required; used with issuer for identity |
| `aud` | String or array of strings containing `learning-api` | Audience mapper | Reject if missing or does not contain the API |
| `azp` | `portal-web` in the tested flow | Keycloak | May additionally check against an allowed client list |
| `scope` | Space-delimited string of values | Actually granted scopes | Check exact token elements, never substring matching |
| `resource_access.learning-api.roles` | Array of strings | Roles permitted in token | Must contain the role matching the operation |
| `tenant_id` | Normalized single tenant string | Admin-managed attribute | Reject if missing, wrong type, or mismatched with resource |
| `token_contract` | String `learning-v1` | Hardcoded claim mapper | Used for compatibility verification, not as a permission |
| `exp`, `iat`, and `nbf` if present | Timestamps per token profile | Issuer | Verification library enforces time rules and allowed clock skew |

The API never chooses keys, issuers, or allowed algorithms solely from untrusted data inside the token. Key sources and verification rules are configured on the API side. Being able to decode a payload does not mean the signature and token are valid.

The ID token has a different contract: it serves client authentication of the user and carries that client's audience. Never send an ID token to an API in place of an access token. The distinction for ID tokens is described in [OpenID Connect Core](https://openid.net/specs/openid-connect-core-1_0.html#IDToken).

### 3.3. Expressing Policy as Data

The following YAML is a **design specification**, not a Keycloak realm import format:

```yaml
contract: learning-v1
issuer: https://sso.example.test/realms/learning-lab
requesting_client: portal-web
resource_server: learning-api

operations:
  read-course:
    required_scope: learning-api.read
    required_role: course-read
  write-course:
    required_scope: learning-api.write
    required_role: course-write

constraints:
  required_audience: learning-api
  tenant_must_match_resource: true
  billing_roles_allowed_in_token: false
  id_token_accepted_by_api: false
```

Scope, role, and claim names are part of the integration interface. Changing them should be reviewed like an API change rather than treated as an Admin Console detail.

## 4. Preparing the Environment and Test Data

Record the Keycloak version, hostname configuration, client OIDC library version, and API token verifier version. Screen names or certain options may differ across versions; the goal is to achieve the effective configuration shown in the lab tables.

Create a dedicated realm `learning-lab`. Do not modify shared client scopes in a real realm for convenience during testing.

### 4.1. Creating Clients and Roles

Create OIDC client `portal-web` according to your application type. For browser-based applications, this is a public client: enable Authorization Code, require PKCE S256, and do not embed a client secret in browser code. Register exact callback URLs and web origins used in the test environment. For applications with a backend capable of keeping secrets, configure client authentication according to the backend design.

This lab does not need Direct Access Grants, Implicit Flow, or a service account on `portal-web`; leave unused capabilities disabled. Guidance on protecting redirect flows and constraining access token privileges is covered in [OAuth 2.0 Security BCP](https://www.rfc-editor.org/rfc/rfc9700.html#section-2).

Create client `learning-api` representing the resource server and two client roles:

- `course-read`.
- `course-write`.

Create client `billing-api` with role `invoice-read` to verify exclusion of out-of-scope privileges. These two API clients do not need interactive login flows enabled merely to serve as audience IDs and hold client roles. If an API also needs to call other services using a machine identity, design that client or capability separately.

### 4.2. Creating Test Accounts

| User | `tenant_id` | Roles in `learning-api` | Roles in `billing-api` |
| --- | --- | --- | --- |
| `learner-a` | `tenant-a` | `course-read` | None |
| `editor-a` | `tenant-a` | `course-read`, `course-write` | `invoice-read` |
| `viewer-b` | `tenant-b` | `course-read` | None |
| `no-learning-role` | `tenant-a` | None | `invoice-read` |

In this lab, assign roles directly for straightforward verification. When substituting groups or composite roles, check effective permissions after expanding inheritance rather than inspecting direct assignments alone.

Configure `tenant_id` as an administrator-managed attribute in User Profile or a controlled identity source. End users must not be able to edit attributes used for tenant isolation via registration, profile updates, or other API paths. If you cannot guarantee the integrity of that source data, do not use that claim as an authorization basis yet.

## 5. Planning Client Scopes and Mappers

The lab chooses an explicit audience so the contract does not depend on inferring audience from roles. At the same time, the lab restricts the role mapper strictly to `learning-api`.

| Client Scope or Location | Assignment Type on `portal-web` | Contents |
| --- | --- | --- |
| `learning-context` | Default | `tenant_id` and `token_contract` in access token |
| `learning-api.read` | Optional | Audience `learning-api`; role scope mapping `course-read` |
| `learning-api.write` | Optional | Audience `learning-api`; role scope mapping `course-write` |
| Dedicated scope of `portal-web` | Bound directly to client | Client role mapper only for `learning-api`; restrict effective roles |

Default scopes apply per configuration even if the client omits them in the `scope` parameter. Optional scopes must be explicitly requested. The **Include in token scope** option controls whether the scope name appears in the `scope` claim; turning it off does not disable its mappers. Assignment rules are described in the [Keycloak client scopes documentation](https://raw.githubusercontent.com/keycloak/keycloak/main/docs/documentation/server_admin/topics/clients/con-client-scopes.adoc).

Because `learning-context` is strictly a context claim bundle, the lab leaves Include in token scope off. For `learning-api.read` and `learning-api.write`, enable this option so the API can verify scope names in the access token.

Note: optional means applied only when requested and eligible, not that applications or users can self-grant permissions. In Keycloak, when a scope has role scope mappings, applying it also depends on the intersection between user roles and scope roles. In this lab, a user without learning roles must not receive the corresponding learning scope.

## 6. Configuring the Context Scope

Under **Client scopes**, create OIDC scope `learning-context` and add two mappers.

### 6.1. Tenant Mapper

| Option | Lab Value |
| --- | --- |
| Mapper Type | User Attribute |
| User Attribute | `tenant_id` |
| Token Claim Name | `tenant_id` |
| Claim JSON Type | String |
| Multivalued | Off |
| Add to access token | On |
| Add to ID token | Off |
| Add to UserInfo | Off if the screen shows this option |

Use only a single tenant value per the lab contract. If a product allows a user to belong to multiple tenants, a different contract is needed for the tenant list, active tenant selection, and validation of that selection; never turn a single string into an array without updating consumers.

Do not enable a default fallback value like `tenant-a` when the attribute is missing. The API must deny operations requiring a tenant if the claim fails the contract.

### 6.2. Contract Version Mapper

Add a **Hardcoded claim** mapper, claim name `token_contract`, value `learning-v1`, type String. Add only to the access token; do not include in the ID token or UserInfo in this lab.

This claim helps observe the applied configuration and test compatibility. It is not a permission; any API must still verify the token and full access conditions.

Protocol mappers determine how data is mapped into claims and which token targets receive them. Configure targets explicitly rather than relying on screen defaults. Refer to the [Keycloak protocol mappers documentation](https://raw.githubusercontent.com/keycloak/keycloak/main/docs/documentation/server_admin/topics/clients/con-protocol-mappers.adoc).

Assign `learning-context` to `portal-web` as **Default**. Do not add learning or billing roles to this scope's role scope mappings, as it is a shared context bundle rather than a business permission scope.

## 7. Configuring Read, Write, and Audience Scopes

### 7.1. Read Scope

Create OIDC scope `learning-api.read`:

1. Enable Include in token scope.
2. Under Scope or role scope mappings, add the **client role** `learning-api / course-read`.
3. Under Mappers, create an **Audience** mapper.
4. Set Included Client Audience to `learning-api`.
5. Enable Add to access token; disable Add to ID token in the lab configuration.
6. Assign the scope to `portal-web` as Optional.

### 7.2. Write Scope

Repeat for scope `learning-api.write`, but set the role scope mapping to `learning-api / course-write`. Audience remains `learning-api`; Include in token scope enabled; assignment Optional.

When both scopes are requested, the result must contain both scope names and the roles the user actually holds within the allowed scope. Do not infer write permission from read permission or vice versa unless the contract defines such a relationship.

### 7.3. Why Explicit Audience?

Keycloak supports the Audience mapper to add a specific audience and Audience Resolve to infer audiences from applied client roles. The lab chooses the explicit method to make the intended recipient clear within each configuration bundle. If a system uses Audience Resolve, you must test how adding or expanding client roles affects `aud`. Details on both approaches are in the [Keycloak audience guide](https://www.keycloak.org/docs/latest/server_admin/index.html#_audience).

Do not add `billing-api` to the audience "just in case." Multi-API tokens increase blast radius if leaked and make contracts harder to enforce. If real business workflows require multiple APIs, design corresponding scopes, audiences, and token issuance flows and verify them separately.

## 8. Restricting Roles and Avoiding Unintended Inherited Mappers

### 8.1. Disallowing All Roles in Tokens

Open `portal-web` → Client scopes → dedicated scope → Scope tab. In versions showing **Full Scope Allowed**, set it to Off. The goal is to allow only role scope mappings declared on the client and actually applied scopes.

Do not add `course-read`, `course-write`, or `invoice-read` directly to the dedicated role scope mapping in this lab. The two learning roles are permitted through the read and write scopes; thus a read-only request cannot accidentally carry write permissions.

### 8.2. Emitting Only Learning API Roles

Inspect inherited default scopes. The built-in `roles` scope typically includes role mappers and Audience Resolve. To give the lab a single clear source of role configuration, **unlink the `roles` scope from `portal-web` only**, then create a mapper in the client's dedicated scope:

| Option | Lab Value |
| --- | --- |
| Mapper Type | User Client Role |
| Client ID | `learning-api` |
| Token Claim Name | `resource_access.learning-api.roles` |
| Claim JSON Type | String |
| Multivalued | On |
| Add to access token | On |
| Add to ID token | Off |
| Add to UserInfo | Off if present |

Do not edit the realm's shared `roles` scope. Also do not create a hardcoded mapper that always adds `course-write`; such a hardcoded mapper turns token content configuration into a backdoor privilege grant outside the designed role model.

With standard role mappers, emitted roles result from the intersection of the identity's permissions and permitted role scope, including effects of groups and composite roles. This mechanism is described in the [Keycloak token role mappings documentation](https://raw.githubusercontent.com/keycloak/keycloak/main/docs/documentation/server_admin/topics/clients/oidc/con-token-role-mappings.adoc).

### 8.3. Auditing Remaining Mappers

Keep foundational mappers required for valid tokens in your running version. Do not arbitrarily remove base scopes such as `basic` when that version relies on them to emit standard claims.

For scopes like `profile` or `email`, keep them only when required by the contract. If they remain assigned as Default, a client requesting only `openid learning-api.read` will not automatically strip claims produced by those default scopes.

In this lab, there is no need to place email, phone number, address, full group trees, or admin roles into the access token. Configure mappers so no secondary mapper overwrites `tenant_id`, `token_contract`, or role claims. Duplicate claim names usually indicate a need to consolidate configuration ownership.

## 9. Evaluating Configuration Before Issuing Real Tokens

Use the **Evaluate** feature under client scopes if supported by your Admin Console version. Select `portal-web`, a user, and an intended set of scopes, then inspect:

- Which client scopes are actually applied.
- Which mappers are effective.
- Role scope mappings and effective roles.
- Sample access token and sample ID token.

Test at least four combinations:

| User | Requested Scopes | Expected Content |
| --- | --- | --- |
| `learner-a` | `openid learning-api.read` | Learning audience and read role |
| `editor-a` | `openid learning-api.read` | Only read role within learning scope; no billing permissions |
| `editor-a` | `openid learning-api.read learning-api.write` | Read and write roles; learning audience |
| `no-learning-role` | `openid learning-api.write` | Neither write scope nor write role granted |

Evaluate validates the configuration model, but it does not replace a real transaction through the application, proxy, and API. Nor does it prove that PKCE, callbacks, or API authorization decisions are correct.

If evaluating `editor-a` with only the read scope still produces `course-write`, inspect role scope mappings in the dedicated scope, default scopes, actually requested optional scopes, and composite roles. Never work around this by having the frontend strip roles from the payload; the frontend cannot alter a signed token into a newly valid token.

## 10. Obtaining an Access Token via a Real Login Transaction

Use the application's OIDC library to initiate Authorization Code with PKCE. The example below illustrates fields to observe, with bracketed values generated per transaction:

```http
GET /realms/learning-lab/protocol/openid-connect/auth?
    client_id=portal-web&
    response_type=code&
    redirect_uri={REGISTERED_CALLBACK_URL}&
    scope=openid%20learning-api.read&
    state={RANDOM_VALUE}&
    nonce={ANOTHER_RANDOM_VALUE}&
    code_challenge={PKCE_CHALLENGE}&
    code_challenge_method=S256
Host: sso.example.test
```

This layout is formatted for readability; the actual request uses a single properly library-encoded URL. The library must verify the response, transaction bindings, and exchange the code with the corresponding `code_verifier`.

Do not use Password Grant as a stand-in for the real flow just because it is easier to script. Doing so bypasses browser behavior, MFA, federated IdPs, and the very flow the application will actually use.

After login, an abbreviated access token payload for `learner-a` may look like:

```json
{
  "iss": "https://sso.example.test/realms/learning-lab",
  "sub": "synthetic-user-a",
  "aud": "learning-api",
  "azp": "portal-web",
  "scope": "openid learning-api.read",
  "tenant_id": "tenant-a",
  "token_contract": "learning-v1",
  "resource_access": {
    "learning-api": {
      "roles": ["course-read"]
    }
  }
}
```

This is synthetic data illustrating part of the contract, not a complete token usable against an API. A real token also has a header, signature, and required timestamp fields. Certain fields or audience representations may vary by configuration; the API must support audience as either a string or an array according to the chosen token profile.

Never paste real tokens into public decoding tools. Use local tooling or development environment inspectors, redact sensitive fields when saving evidence, and do not write bearer tokens into shared logs.

## 11. Implementing API Rules per Contract

Mappers do not replace the token verifier, nor do they replace resource access decisions. Processing flow at `learning-api` can be described as:

```text
claims = verifier.verifyAccessToken(
    token,
    trustedIssuer,
    trustedKeySource,
    allowedAlgorithms,
    expectedAudience = "learning-api",
    acceptedClockSkew
)

require claims.token_contract == "learning-v1"
require claims.tenant_id is a non-empty string

if operation == readCourse:
    require "learning-api.read" in parseScopeSet(claims.scope)
    require "course-read" in claims.resource_access["learning-api"].roles

if operation == writeCourse:
    require "learning-api.write" in parseScopeSet(claims.scope)
    require "course-write" in claims.resource_access["learning-api"].roles

resource = loadResourceById(request.resourceId)
require resource.tenantId == claims.tenant_id

performOperation(resource)
```

This is pseudocode, not an instruction to implement JWT algorithms manually. The verifier must validate the signature, issuer, audience, and token validity using a proper library. Guidelines on verifying JWT access tokens appear in [RFC 9068, Section 4](https://www.rfc-editor.org/rfc/rfc9068.html#section-4); apply RFC 9068 profile-specific requirements only when the system actually adopts that profile, and do not assume every Keycloak token shares the exact same headers and claims.

For `scope`, split by whitespace into a set of values and match exact elements. `learning-api.read-all` is not `learning-api.read`. For roles, check the exact `learning-api` client namespace rather than searching for a matching role name anywhere in the token.

If the API includes an operation to create new resources, the resource's tenant must be derived from verified context or validated against policy; never trust a tenant sent in the request body when the token carries a different `tenant_id`.

Do not leak security configuration details or other tenants' data in error messages. The API contract should specify authentication errors, authorization errors, and how to avoid disclosing resource existence per product design.

## 12. Acceptance Test Matrix

Use synthetic resources for `tenant-a` and `tenant-b`. Obtain a fresh token for each parameter set; never reuse an old token after changing configuration and conclude the change had no effect.

| ID | Subject and Scope | Operation | Required Result |
| --- | --- | --- | --- |
| C01 | `learner-a`, read scope | Read course A | Allow |
| C02 | `learner-a`, read scope | Write course A | Deny |
| C03 | `learner-a`, requests write scope | Write course A | No write permission; API denies |
| C04 | `editor-a`, read scope only | Write course A | Deny even though user has write role in Keycloak |
| C05 | `editor-a`, read and write scopes | Write course A | Allow |
| C06 | `editor-a`, read scope | Inspect access token | No `billing-api` roles or audience present |
| C07 | `learner-a`, read scope | Read course B | Deny due to tenant |
| C08 | `viewer-b`, read scope | Read course A | Deny due to tenant |
| C09 | `no-learning-role`, read scope | Read course A | Denied access to learning API |
| C10 | Valid token for another audience | Call `learning-api` | Rejected at token authentication layer |
| C11 | `portal-web` ID token | Call `learning-api` | Reject |
| C12 | Token missing `tenant_id` | Access tenant-scoped resource | Reject |
| C13 | Expired token or invalid signature | Call `learning-api` | Reject |
| C14 | `portal-web`, `openid` only | Call read operation | Deny due to missing required scope and role |

C03 must not be interpreted as requiring Keycloak to return a specific error code for the scope request. What must be proven is that the identity is not granted effective write scope/role and cannot execute the operation. Document the actual token issuance behavior of your running version.

For C10 or C12, establish controlled test conditions in the test realm or test client to obtain a validly signed token that violates the contract. Do not merely edit the payload of an existing token to test audience or missing claims: an invalid signature will cause the request to be blocked earlier, leaving the rule under test unproven.

When testing signature integrity in C13, tampering with a token is an appropriate case because the primary objective is verifying tamper resistance. Each test case must trigger failure at the exact layer being verified.

Beyond API responses, verify that tokens contain no out-of-contract data and that denied operations cause no business state mutations. For asynchronous jobs, test job creation, status inspection, and result downloads.

## 13. Diagnosing Unexpected Results

| Observation | Where to Check |
| --- | --- |
| Missing `learning-api.read` in `scope` | Scope name, Optional assignment, request parameters, Include in token scope, scope role condition |
| Scope name present but missing audience | Is the audience mapper effective, added to access token, and referencing the right client audience? |
| Audience present but missing role | Does the user have the role, which role scope mappings apply, and do client role mapper Client ID and claim name match? |
| `course-write` present when only read requested | Full Scope Allowed, dedicated/default mappings, composite roles, and scopes actually applied |
| `billing-api` appears in `aud` | Audience Resolve or another inherited audience mapper |
| Roles appear in ID token | Mapper target flags and duplicate mappers |
| `tenant_id` has wrong type | Claim JSON Type, Multivalued setting, source data, and colliding mappers |
| New token looks right but API still rejects | Issuer configured at API, audience, timestamps, verification keys, scope/role rules, and tenant data |
| Evaluate passes but real transaction fails | Real Client ID, real scope set, environment, flow used, and stale cached token on client |

Never fix an audience error by disabling audience verification on the API. Never fix a missing role by enabling full roles. Those changes destroy the constraints the contract is designed to enforce.

## 14. Managing Contract Changes as the System Evolves

When adding new endpoints or APIs, review five questions:

1. Which API is truly the intended recipient of the token?
2. Which scope expresses the transaction scope and which role expresses the identity's permission?
3. Does any new claim have a trusted source, clear data type, and explicit missing-value handling?
4. Should the claim appear in the access token, ID token, or UserInfo?
5. Which test suite proves the change does not broaden tokens for other clients?

Adding an audience, adding a role to a composite, or modifying a shared mapper can alter access boundaries without touching application code. Therefore, treat scope and mapper configuration as security changes: version them, diff effective configuration, and gate them with contract tests.

Do not change `tenant_id` from a String to an array or rename a role namespace in a single deployment before older APIs support it. Use a time-boxed transition where consumers accept both old and new contracts under explicit rules, then remove the legacy path after verification.

Changing a mapper only affects tokens issued afterward under the effective configuration; it does not rewrite existing JWT payloads. Test the overlap period when both old and new tokens remain in use if a change impacts compatibility or permissions.

## 15. Lab Deliverables

Your submission should be thorough enough for others to reproduce and evaluate:

- The access token contract table, clearly distinguished from the ID token.
- List of clients, roles, client scopes, and mappers, including Default/Optional assignments.
- Keycloak version and relevant effective configuration, excluding secrets.
- Synthetic or redacted sample payloads for a reader, writer, and unprivileged identity.
- Test matrix results, explicitly noting which scopes ran end-to-end and which were only evaluated in configuration preview.
- An explanation of why a user holding billing roles receives no billing permissions in a learning token.

This lab meets its objective when you can trace every permission and every claim from the contract back to its data source, mapper, applied scope, and API enforcement decision. At that point, client scopes, mappers, and audiences form an inspectable, maintainable integration structure rather than a set of toggles clicked until login worked.