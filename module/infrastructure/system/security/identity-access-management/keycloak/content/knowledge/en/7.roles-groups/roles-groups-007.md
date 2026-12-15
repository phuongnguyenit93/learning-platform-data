# Role Scope Mappings and Which Permissions Can Appear in Tokens

A user may hold many roles in Keycloak, yet each application should receive only the permissions needed for its job. **Role scope mappings determine the set of roles that a client or client scope is allowed to include during token issuance.** They are a layer that restricts which permissions are presented to the recipient, not an operation that grants roles to users.

For example, Lan has permissions to read invoices, approve invoices, and adjust inventory. When Lan opens an application that only reads invoice reports, that application's token does not need to carry either approval permissions or inventory adjustment permissions. Achieving this requires understanding effective roles, role scope mappings, Full Scope Allowed, client scopes, and protocol mappers together.

This lesson focuses on OIDC tokens in Keycloak. The principles of scoping and data minimization are still useful for other protocols, but do not apply OIDC claim structures or parameters verbatim to SAML.

## 1. Four Layers to Distinguish

A role appearing in a token normally passes through multiple configuration layers:

| Layer | Question to answer | Example |
|---|---|---|
| Role exists | Which permissions have been defined? | `billing-api:invoice.approve` |
| Effective role of principal | Where does the user or service account get that permission? | Received via approvers group |
| Allowed role within client scope | May the client being logged into present that permission? | Role scope mapping allows only `invoice.read` |
| Claim emission | Where does the mapper place selected roles? | `resource_access.billing-api.roles` |

After the token is issued, there is another layer: **the API verifies the token and decides whether to allow the action**. A token containing a role does not automatically make every endpoint accessible.

### Role Scope Mapping Is Not Role Assignment

These two configurations mean different things:

```text
Assign role to Lan:
  Lan has billing-api:invoice.approve

Role scope mapping of finance-web:
  finance-web is allowed to include billing-api:invoice.approve in tokens
```

If you do only the second, Lan still lacks approval permission. If you do only the first, a token requested by a narrowly scoped client may still omit the approval permission.

This is an important property when a centralized identity platform serves multiple applications: the permissions an identity holds and the permissions an application is allowed to carry must be governed separately.

## 2. The Intersection Model

With standard role mappers and a normal issuance flow, you can use the model:

```text
U = effective role set of the principal, including inherited and composite roles
S = role set permitted by the client's scope and applicable client scopes

Candidate roles for emission ≈ U ∩ S
```

If Full Scope Allowed is enabled for the client, the role scope restriction is widened by that mechanism; all effective roles of the principal can become candidates for mappers. This is still not an action that grants extra roles to the principal.

The model above helps explain role selection, but is not proof that the final token contains only this exact intersection. Mappers also decide location, format, token type, and emitted data. Hardcoded role mappers, renaming mappers, extensions, or custom issuance logic can make results differ from standard role assignments.

```mermaid
flowchart TD
    U[Direct, group, and composite roles of principal] --> I[Select roles matching scope]
    C[Client scope or dedicated scope] --> S[Applicable role scope]
    D[Eligible default client scopes] --> S
    O[Requested and eligible optional client scopes] --> S
    S --> I
    I --> M[Protocol mappers]
    M --> T[Claims in token]
    T --> A[API verifies token and enforces policy]
```

Client scopes can have applicability conditions per configuration, including related role conditions. Do not treat a client scope appearing in a configuration list as proof that it is definitely applied to every user and every request.

## 3. Running Example: The Finance Web Application

Realm `workforce` has clients:

- `finance-web`: UI application the user logs into.
- `billing-api`: invoice API receiving access tokens.
- `inventory-api`: inventory API in another business domain.

Lan has effective roles:

```text
billing-api:invoice.read
billing-api:invoice.approve
billing-api:invoice.export
inventory-api:stock.adjust
```

In the initial phase, `finance-web` only needs read functionality. Expected scope:

```text
client requesting token: finance-web
API receiving token: billing-api
role to present: billing-api:invoice.read
```

The desired result is that Lan retains her business permissions in Keycloak, while tokens for the read flow do not carry unnecessary permissions.

| Lan's effective role | Within read-flow scope? | Can be emitted via standard role mapper? |
|---|---|---|
| `billing-api:invoice.read` | Yes | Yes |
| `billing-api:invoice.approve` | No | No via this standard role-selection path |
| `billing-api:invoice.export` | No | No via this standard role-selection path |
| `inventory-api:stock.adjust` | No | No via this standard role-selection path |

The table describes candidate roles under the restricted configuration above. If another mapper independently adds `invoice.export`, the token could still carry that role. Therefore, inspect both the mapper list and actual tokens, not just the role scope mapping screen.

## 4. How Does Full Scope Allowed Affect This?

Full Scope Allowed is a critical setting to inspect on a client. When enabled, the client is not restricted to a narrow set of role scope mappings in the way administrators might expect.

### When Enabled

If Lan has many roles, those roles may become eligible for mappers to emit, even though the application only needs to read invoices. The final token still depends on mappers, so "Full Scope Allowed enabled" does not mean every token definitely contains every role.

Practical risks include:

- Tokens disclose permissions belonging to unrelated applications.
- A client may receive capabilities broader than business needs.
- Roles granted later may appear without the client-owning team actively requesting them.
- Difficulty explaining why one client carries administrative roles or roles for multiple APIs.

### When Disabled

The client needs appropriate role scope mappings configured at its direct/dedicated scope and applicable client scopes. Do not disable it and assume default mappers automatically know the desired permission set.

A suitable sequence is:

1. Identify the roles needed by the application flow.
2. Configure corresponding role scope mappings.
3. Disable Full Scope Allowed in the right client configuration.
4. Issue a fresh token using the real flow.
5. Compare expected permissions with emitted permissions.

### What Full Scope Allowed Does Not Do

- Does not create new roles in the realm or client.
- Does not assign missing roles to users.
- Does not replace audience validation at the API.
- Does not automatically configure business consent or resource access conditions.
- Does not guarantee a token can be used with every API.

Do not re-enable broad permissions merely to fix a missing-role error without checking grant sources, client scopes, and mappers.

## 5. Where Do Role Scope Mappings Live in the Client Model?

Keycloak supports scopes directly tied to a client and reusable scopes via client scopes. In some UIs, client-specific configuration is shown as a dedicated scope; in other UIs you may see a Scope or Role scope mappings section directly.

What matters is understanding **which client the permissions are selected for**, not a specific tab name.

### Client-Specific Scope

This configuration suits roles needed only for one specific client. For example, `finance-web` always needs `billing-api:invoice.read` when operating.

The advantage is clearly seeing the one-client-to-one-permission-set relationship. The limitation is potential duplication if multiple clients share the same need.

### Reusable Scope via Client Scope

A client scope can contain protocol mappers and role scope mappings serving a shared integration contract.

Example:

```text
client scope: billing-read
role scope mappings:
  billing-api:invoice.read
```

This client scope can be attached to multiple clients permitted to read Billing. However, editing it can simultaneously impact all clients using it. It must be governed as shared configuration with an owner and impact assessment.

### Default Client Scope

Default client scopes are evaluated for application according to client configuration without needing the caller to list their names in requests like optional scopes. They suit contracts the client always needs, provided the principal is allowed to use that scope.

Do not put sensitive permissions into a default client scope shared across multiple applications merely to save configuration clicks.

### Optional Client Scope

Optional client scopes must be attached to the client and properly requested in supported flows, while satisfying applicability conditions. Sending an arbitrary string in the `scope` parameter does not make Keycloak create a scope or grant permissions.

For example, `billing-review` can expand the set of roles permitted for emission with:

```text
billing-api:invoice.approve
```

If the client is permitted to use this optional scope, the OIDC request can ask for:

```text
scope=openid billing-review
```

In an actual URL, spaces must be properly encoded. The example illustrates only the scope value, not a complete authorization request.

If Lan lacks `invoice.approve`, requesting `billing-review` does not automatically grant that role. If the client does not have the corresponding optional scope attached, the request string does not create missing configuration either.

## 6. Do Not Confuse the Meanings of the Word Scope

In an OIDC/Keycloak system, "scope" can refer to different concepts:

| Concept | Meaning |
|---|---|
| OAuth/OIDC scope in request | Scope requested by the client in the protocol flow, such as `openid` or an optional client scope name |
| Client scope in Keycloak | Reusable configuration containing mappers and role scope mappings |
| Role scope mapping | Set of roles a client scope is permitted to use when selecting permissions to emit |
| `scope` claim in token | Scope representation emitted by the system per configuration and flow |
| Role in token | Permission label in the corresponding role claim |

A token with:

```json
{
  "scope": "openid billing-review"
}
```

is not enough to conclude the user has `invoice.approve`. The API must read and verify permission evidence per its contract. Conversely, a role can be emitted via default configuration without a scope string bearing the same name as the role.

Consent is not a role-assignment operation either. A user consenting to a client's request does not make them an administrator or grant them a role that access governance has not assigned.

Do not treat the name `billing-review`, `invoice.approve`, and audience `billing-api` as three ways of writing the same thing. They answer three different questions: which scope configuration the client requested, what permissions the principal holds, and which recipient the token is intended for.

## 7. Protocol Mappers Decide the Token Shape

After the role-selection step, mappers decide whether roles are emitted and where they are emitted.

Factors to check include:

- Mapper for realm roles or client roles.
- Whether the mapper is restricted to a specific client.
- Claim name and claim path.
- List or single-value format.
- Target token type: access token, ID token, or another supported location.
- Renaming, hardcoded role, or extension mappers.
- Mappers inherited from default/optional client scopes.

### Example Access Token for the Read Flow

With appropriate configuration, the payload might look like:

```json
{
  "iss": "https://identity.example.test/realms/workforce",
  "sub": "user-lan",
  "azp": "finance-web",
  "aud": "billing-api",
  "scope": "openid",
  "resource_access": {
    "billing-api": {
      "roles": ["invoice.read"]
    }
  }
}
```

This is an illustrative payload omitting many claims, not a complete token. Actual structure depends on mappers; audience can also be a list.

Realm roles, if emitted by corresponding mappers, typically have their own structure such as:

```json
{
  "realm_access": {
    "roles": ["employee"]
  }
}
```

Do not merge roles across all namespaces and compare names. `resource_access["billing-api"].roles` differs from a same-named role of `inventory-api` and differs from a realm role with the same name.

### Mappers Can Create Exceptions to the Intersection Model

If there is a hardcoded role mapper or an extension writing claims directly, roles in the token may not come from role assignments as administrators expect. A hardcoded role might fit a very specific integration purpose, but must be treated as a separate permission-emission path.

During an audit, find all of:

```text
where is the role granted?
within which scope is the role permitted?
which mapper writes the role into the claim?
which API trusts that claim?
```

Inspecting only role scope mappings is insufficient to prove a token cannot carry unintended permissions.

## 8. Audience Is an Independent Condition

Role scope mappings select the set of permissions that can be presented. Audience identifies the recipient the token is intended for. The API must check both according to the security contract.

In the example:

```text
azp = finance-web
    client that requested/was issued the token in the corresponding flow

aud = billing-api
    API recipient named in the token

role = billing-api:invoice.read
    permission the Billing API can check
```

Do not use `azp` alone as a substitute for audience validation. A token received by `finance-web` is not automatically a valid token for every API.

Keycloak can use audience mappers, including resolving audience from role configuration or explicitly setting audience. Do not assume simply adding a role scope mapping guarantees the API's audience is added properly. Inspect the actual `aud` and corresponding mapper configuration.

A token with the right role but wrong audience must be rejected by the API under verification policy. A token with the right audience but lacking approval permission must also be rejected at the approval action.

The ID token serves the client in confirming login results; do not use it in place of an access token to call APIs merely because it happens to contain role claims. Enabling a mapper for the ID token does not turn it into a proper API authorization token.

## 9. Steps to Configure a Minimal Read Scope

Item names in the Admin Console may change across versions. The following sequence focuses on the target configuration state to achieve.

### Step 1: Define Target Permissions

Record clearly:

```text
realm: workforce
client requesting token: finance-web
receiving API: billing-api
required role: billing-api:invoice.read
unneeded roles: invoice.approve, invoice.export, stock.adjust
```

Also verify `invoice.read` is a client role of `billing-api`, not a realm role or a same-named role belonging to another client.

### Step 2: Check Effective Roles of Test Accounts

Use one user with read permission and one user without read permission. For accounts holding many permissions, identify direct, group, and composite sources.

Both a high-privilege account (to prove scope actually restricts tokens) and a low-privilege account (to prove scope does not grant permissions) are needed.

### Step 3: Configure Role Scope Mappings

In the dedicated scope/appropriate scope area or a client scope attached to `finance-web`, allow exactly the required roles. Inspect all default and optional client scopes that could widen scope.

Disable Full Scope Allowed when the design requires explicit restriction. Do not let another broad configuration accidentally neutralize a narrow role scope mapping.

### Step 4: Configure Mappers and Audience

Ensure role mappers emit into the access token per the API contract. Ensure Billing's audience is handled properly. Remove or control mappers that hardcode unnecessary permissions.

### Step 5: Issue a Fresh Token Using the Real Flow

Perform login or request a token via the flow the application actually uses. Client scope evaluation tools, if provided by your version, help preview expected configuration, but do not replace verifying actual issued tokens.

Do not merely decode the payload and treat it as a verified token. When testing API behavior, the API must verify signature, issuer, audience, expiration, and related conditions.

### Step 6: Verify API Behavior

The read-flow token must be able to read permitted data, and must not be able to approve or export data. Tenant rules, resource ownership, and business states continue to apply.

Do not stop testing at the conclusion "the claims look right." Authorization outcomes must be proven where actions are executed.

## 10. Composite Roles Can Expand Scope Unexpectedly

Suppose there is a composite:

```text
billing.reviewer
  -> billing-api:invoice.read
  -> billing-api:invoice.approve
```

If this composite is used in role scope mappings, inspect the component roles it can open up. Later, if someone adds `invoice.export` to the composite, the candidate scope of clients using the composite can also change for principals holding corresponding permissions.

Evaluate both sides simultaneously:

- Composites on the user side determine the effective permissions they own.
- Composites on the role scope mapping side determine the set of permissions a client can present.

Do not merely compare top-level role names and skip expansion. A composite named `basic-access` can still hold very broad permissions if its structure changes.

For shared scopes, document which clients depend on that composite or client scope. Changing one central configuration can impact multiple applications without any source-code changes in those applications.

## 11. Service Accounts Also Have Two Sides of Permissions

For machine-to-machine flows using service accounts, avoid thinking that enabling a service account on a client turns all role scope mappings into its permissions.

Distinguish:

```text
Machine identity side:
  which roles are assigned to the service account?

Client/issuance side:
  which roles do role scope mappings and client scopes allow into tokens?
```

Results through standard mappers are governed by both sides. A service account holding `invoice.read` whose scope disallows it may receive a token missing the role. A scope allowing `invoice.approve` while the service account has not been assigned that role is also not a way to grant approval permission.

For the client credentials flow, optional scopes and applicability conditions must be tested against actual requests and supported configurations. Do not copy results from a user login flow and assume machine-to-machine tokens behave identically.

Token exchange, impersonation, or token-issuance extension flows may have their own rules. This lesson does not treat them as ways around role scope mappings; if used, inspect each flow's contract and policy.

## 12. Scope Changes Do Not Modify Already-Issued Tokens

Access tokens are typically evidence signed at issuance time. Editing a role scope mapping does not alter the payload of old tokens automatically.

Example:

1. At 09:00, a token containing `invoice.approve` is issued.
2. At 09:05, an administrator removes this permission from the client's scope.
3. Old tokens may continue to contain and be accepted with that role until they expire under the system's verification/revocation mechanisms.

New tokens must be verified under the new configuration. Refresh can issue new tokens under the current context, but must not be treated as a mechanism to arbitrarily expand scope beyond permissions granted to the flow. When changing optional scopes, use the appropriate flow and verify actual scope.

A privilege-narrowing plan must consider:

- Circulating tokens and their lifetimes.
- SSO sessions and application-specific sessions.
- Authorization caches at APIs or gateways.
- Revocation mechanisms and their actual effectiveness.
- Configuration consistency across a high-availability Keycloak cluster.

Do not claim permissions are revoked instantaneously merely because the scope screen was updated. Urgent revocation requirements need a concrete design for tokens, sessions, and recipients.

## 13. Diagnosing Tokens Missing or Carrying Extra Roles

### Token Missing Expected Role

Check in order:

1. Does the role exist in the right realm and right client?
2. Does the principal have the effective role, including groups and composites?
3. Is the client requesting the token the exact client being configured?
4. What is the state of Full Scope Allowed?
5. Is the role in the direct/dedicated scope or applicable client scopes?
6. Is the optional scope attached, properly requested, and eligible for use?
7. Does the mapper emit the role into the access token and the right namespace?
8. Is the token truly fresh, or are you inspecting an old token?

Do not assign extra roles directly to the user as an uncontrolled trial-and-error fix. If the permission already exists but is blocked by scope, reassigning may not fix the root cause and obscures permission sources.

### Token Has Extra Roles

Look for causes:

- Full Scope Allowed is still enabled.
- A shared default client scope expands the role set.
- An optional scope was unexpectedly requested.
- A composite role contains more permissions than its name suggests.
- The role comes from an uninventoried group or parent group.
- A hardcoded mapper or extension adds claims directly.
- The application is reading another client's token or an old token.

If the token has the right role name yet belongs to another client, it may also be a namespace-reading bug at the application. Modifying the token does not replace fixing verification logic at the API.

### Right Role Yet API Still Denies

Check audience, issuer, expiration, signature, and claim contract first. Then check tenant, resource, business state, and additional policies. Do not treat every denial as a role scope mapping error.

## 14. Minimum Verification Matrix

Suppose the default scope allows only `invoice.read`; optional scope `billing-review` allows `invoice.approve`; no mappers hardcode permissions.

| Principal and request | Expected roles in candidate token |
|---|---|
| Has read, lacks approve; default flow only | Read |
| Has read and approve; default flow only | Read |
| Has read and approve; valid optional scope requested | Read and approve |
| Has read, lacks approve; optional scope requested | Does not automatically receive approve |
| Has inventory permission; scope only for Billing | Does not carry inventory permission via standard role-selection path |
| Has many permissions; Full Scope Allowed enabled | Check potential exposure of extra permissions via mappers |
| Scope contains newly expanded composite | Assess newly added component permissions |
| Token has right role yet wrong audience | API denies |
| Same-named role belonging to another client | API denies permission in wrong namespace |
| Scope narrowed while old token remains | Behavior matches designed lifetime/revocation |

Besides inspecting tokens, test read, approve, data export endpoints, and wrong-tenant cases. Also check which token type the application actually sends, avoiding situations where test tools send an access token while the frontend sends an ID token.

Role scope mappings allow an identity holding many permissions to interact with each application using an appropriate permission subset. A design meets requirements when you can explain the role source, client scope, emitting mapper, and API decision for every permission appearing in a token.