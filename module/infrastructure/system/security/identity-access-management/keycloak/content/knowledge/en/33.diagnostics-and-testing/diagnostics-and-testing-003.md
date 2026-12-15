# Missing audience, scope, or role in token

An application signs in successfully, yet the API returns an error because the token lacks the expected audience, is missing a scope, or lacks a role—a common diagnostic scenario. The cause may lie in the token request, the identity actually being represented, role scope mappings, client scopes, protocol mappers, or how the API reads claims.

In the **Diagnostics and Testing** chapter of the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_KEYCLOAK` module, this lesson establishes a workflow to trace the path of a claim. The goal is to fix the exact configuration with least privilege while verifying the outcome at the token-consuming application. The content applies to platforms integrating Keycloak via OAuth 2.0/OIDC, independent of language or framework.

## 1. Identifying exactly what is missing

Three concepts often lumped together as "permissions in the token" play different roles:

| Component | Question answered | Example |
| --- | --- | --- |
| Audience, `aud` claim | Who is the token intended for? | `orders-api` |
| OAuth scope, usually in `scope` claim | What scope names represent the granted scope? | `openid profile orders-access` |
| Role | Which roles of the identity are included in the token? | Client role `order-read` of `orders-api` |
| Authorized party, usually in `azp` in Keycloak tokens | Which client is associated with receiving the token? | `portal-web` |

`aud` can be a string or an array of strings; do not write a validator that only accepts one format. JWT defines audience in [RFC 7519, section 4.1.3](https://www.rfc-editor.org/rfc/rfc7519.html#section-4.1.3). OAuth's `scope` value is a space-delimited list of names, not an array of roles; see [RFC 6749, section 3.3](https://www.rfc-editor.org/rfc/rfc6749.html#section-3.3).

Having the right audience alone is not enough to read data. Having the right role also does not allow sending a token to any arbitrary API. In this lesson's example, the API requires all of a valid token, audience `orders-api`, and client role `order-read`; the scope name `orders-access` selects the token issuance configuration by design.

Before editing, write a short contract:

```text
Realm: workforce
Token-receiving client: portal-web
Target API: orders-api
Identity: user linh
Grant: Authorization Code
Required audience: orders-api
Required role: client role orders-api / order-read
Client scope to apply: orders-access
```

If it is unclear whether a role is a realm role or client role, or which claim the API inspects, clarify the contract from application configuration. Do not add a batch of roles hoping to stumble on a working setup.

## 2. Inspecting the right token before inspecting configuration

### 2.1. Access token vs. ID token

A token response can contain multiple token types. The ID token lets the client confirm login details; the access token is used to call protected resources. An ID token's audience targets the OIDC client, so do not use that audience as the template for an API access token. The ID token's role is described in [OpenID Connect Core](https://openid.net/specs/openid-connect-core-1_0.html#IDToken).

Inspect the `access_token` field in the token response and the token actually sent in the request to the API. A frontend bug could mistakenly send `id_token`, or send an old access token from a previous sign-in.

### 2.2. Checking origin and timing

Record the following facts using suitably redacted data:

- Token realm and issuer.
- Client that requested the token, grant type, and sent scopes.
- Whether the identity is a user or a service account.
- Issuance time, expiration time, and when the configuration was modified.
- Whether the token reached the API directly or went through token exchange or a gateway.
- Expected claim and the path the API is reading.

An already issued JWT does not change on its own when you edit a mapper or assign another role. After making changes, obtain a fresh token via the exact flow under test and confirm its issuance timestamp is newer than the change. If testing adding an optional scope in the Authorization Code flow, initiate a new authorization request containing that scope; do not assume an old refresh token will expand the already granted scope.

### 2.3. Illustrative payload

The following payload is a mock example with many fields omitted, not a usable token:

```json
{
  "iss": "https://login.example.com/realms/workforce",
  "azp": "portal-web",
  "aud": ["orders-api"],
  "scope": "openid profile orders-access",
  "realm_access": {
    "roles": ["employee"]
  },
  "resource_access": {
    "orders-api": {
      "roles": ["order-read"]
    }
  }
}
```

`employee` is a realm role; `order-read` is a client role belonging to `orders-api`. An API reading `resource_access.orders-api.roles` will not find `order-read` if you only created a realm role with the same name.

Decoding the payload only aids observation. The API must still verify signature, issuer, audience, expiration, and other security conditions per the contract. Do not paste real tokens into public decoding tools to take diagnostic screenshots.

## 3. Modeling the path of roles and claims

For standard role mappers, you can use the following model to locate where data gets dropped:

```mermaid
flowchart TD
    A[Effective roles of identity] --> C[Roles permitted for token]
    B[Effective role scope mappings of client] --> C
    D[Applied default and optional client scopes] --> B
    D --> E[Effective protocol mappers]
    C --> E
    E --> F[Access token issued]
    F --> G[API validates and reads right claim]
```

Separate four layers:

1. **Identity holds the role:** directly assigned, inherited via group, or composite.
2. **Client is allowed to include that role in tokens:** via effective role scope mappings.
3. **Mapper emits the role:** places it in the right claim and output type.
4. **API understands the claim:** reads the right client ID, role name, and data structure.

A role present at the first layer does not prove it will appear at the final layer. Conversely, a mapper emitting a hardcoded role can produce results different from the identity's role assignment model; when diagnosing, inventory custom or hardcoded mappers as well.

## 4. Branch for diagnosing a missing role

### 4.1. Does the identity have the right effective role?

In the right realm, select the right user and view role mappings, including inherited roles. Check:

| Checkpoint | Common discrepancy |
| --- | --- |
| Realm role vs. client role | Created `order-read` at realm level, while API expects a role from `orders-api` |
| Client ID | Looking at Display Name or internal UUID instead of the client ID used in claims |
| Group | User is not in the group holding the role or left the group |
| Composite | Parent role does not actually contain the needed child role |
| Federated source | Mapping from external source has not created the expected role in Keycloak |
| Identity | Inspecting a user's permissions while the token represents a service account |

Do not look at role names alone. Two clients can have two roles with the same name but different meanings. Record roles as `(client ID, role name)` pairs or explicitly note them as realm roles.

### 4.2. Do role scope mappings allow that role?

Role scope mappings restrict which of the identity's roles can be placed into tokens for a client. When checking `portal-web` calling `orders-api`, inspect the scope of **the token-receiving client `portal-web`**, not just the target API's configuration.

In the Admin Console, open the client, go to **Client scopes**, choose the client's dedicated scope, and view the **Scope** section. Also inspect role scope mappings inherited from applied client scopes. The dedicated scope is how the Console presents settings attached specifically to the client; do not search for a shared client scope with the same name in the realm list.

Example:

```text
Effective roles of linh:
  employee
  orders-api / order-read
  billing-api / invoice-read

Allowed role scope of portal-web:
  employee
  orders-api / order-read

Eligible roles by intersection model:
  employee
  orders-api / order-read
```

The absence of `billing-api / invoice-read` in this token may be the intended outcome of least-privilege scoping. Do not treat the exclusion of unneeded roles as a bug.

Do not enable `Full Scope Allowed` to avoid identifying required roles. The 26.8.1 documentation marks this option as deprecated; for application clients, use explicit role scope mappings according to need. See [Role scope mappings and token role mappings](https://www.keycloak.org/docs/26.8.1/server_admin/#_role_scope_mappings).

### 4.3. Does the mapper emit the role into the right output?

Inspect the client's effective mappers, including dedicated mappers and mappers inside applied client scopes. Points to check:

- Does the realm role or client role mapper match the role type?
- Does the claim name still match the structure the API expects?
- Is the mapper enabled for the access token?
- Is it moving roles into a custom claim or prefixing role names?
- Are lightweight access tokens used, and are the corresponding output options enabled?

In standard Keycloak setups, realm roles reside in `realm_access.roles` and client roles reside in `resource_access.<client-id>.roles`. If a mapper was edited to emit into `permissions`, the API must have a matching reading contract; it will not automatically search every claim that looks like permissions.

If the realm was customized, check whether the built-in `roles` client scope is still attached and whether its internal mappers remain intact. A scope name existing at the realm level does not prove the current client uses it.

## 5. Branch for diagnosing a missing scope

### 5.1. Distinguishing client scope and role scope mapping

A client scope is a configuration container that can hold protocol mappers and role scope mappings and be linked to a client. A role scope mapping is a role filter, not a name that the application automatically receives in the `scope` string.

Creating role `order-read` does not automatically create OAuth scope `order-read`. Similarly, sending `scope=orders-access` does not automatically grant client role `order-read` to the user. The relationship between scope names and business permissions must be explicitly designed.

### 5.2. Is the client scope attached and requested?

Check client scope `orders-access` on client `portal-web`:

| Attachment status | What to understand |
| --- | --- |
| Default | Applied when issuing tokens per relevant configuration, without needing to be requested like an optional scope |
| Optional | Applied only when the request asks for that scope name and other conditions allow |
| Not attached | Creating a scope at the realm level does not make it a scope of the client |

For the Authorization Code flow, inspect the actual request to the authorization endpoint. Relevant fields might look like:

```text
client_id=portal-web
response_type=code
scope=openid profile orders-access
```

These are only the fields to observe, not a complete authorization request. A real flow still requires redirect URI, state, PKCE, and other parameters per client type and deployment policy.

If frontend config declares a scope string yet the network request lacks `orders-access`, the root cause lies before token issuance. Check library configuration, deployment environment, and where the application overrides login parameters.

### 5.3. Is the user permitted to use the client scope?

A client scope containing role scope mappings may only apply to identities intersecting with that set of roles. Thus, the exact same scope request succeeding for user A and failing for user B can stem from permission to use the client scope.

Compare the client scope's role mappings against the effective roles of that exact identity. If the identity is not allowed to use the scope, mappers inside that scope are not applied either. This is why an optional scope can simultaneously miss the scope name, role, and related audience. See [Client scopes and client scope permissions](https://www.keycloak.org/docs/26.8.1/server_admin/#_client_scopes).

### 5.4. Scope applied, yet name omitted?

Check the **Include in token scope** option. When disabled, the client scope name may not appear in the `scope` string even though its mappers were applied. Some built-in scopes intentionally behave this way.

Therefore, distinguish:

- **Missing scope name:** may only be a representation setting.
- **Missing claims produced by the scope's mappers:** check whether the scope was actually applied and inspect mappers.
- **API requires the scope name:** the contract must allow that name to appear and perform an exact match in the scope list.

Do not change Include in token scope just because the token looks shorter than expected if the API does not require that name. Conversely, if the API uses `orders-access` as an authorization condition, role mappers running does not substitute for contract-required scope validation.

A change in **Realm default client scopes** should also not be assumed to have updated all existing clients. Check attachments on the specific client issuing the token.

## 6. Branch for diagnosing a missing audience

### 6.1. Do not infer audience from `azp`

In the example, `portal-web` is the token-receiving client and `orders-api` is the target API. A token with `azp=portal-web` does not prove the token is intended for `orders-api`. Nor should the API be changed to accept `portal-web` just to bypass an audience error.

An access token's audience should reflect the intended recipient by design. If the API requires `orders-api`, determine which Keycloak mechanism must put that value into `aud`.

### 6.2. Audience Resolve mechanism

Audience Resolve relies on client roles applicable to the token to determine client audiences. If a user only holds a realm role `employee`, do not expect the mapper to infer target API `orders-api` from that realm role name.

When expecting the audience to resolve from client roles, check in sequence:

```text
Does the identity have orders-api / order-read?
  -> is that role within the allowed scope of the token?
  -> is the client scope containing Audience Resolve applied?
  -> does the mapper output to the token type in use?
```

Do not fix audience before understanding why the client role is also missing. Both symptoms can stem from a single unapplied optional client scope.

### 6.3. Explicit audience mechanism

If the design does not derive audiences from client roles, an **Audience** mapper can be used in the appropriate client or client scope. Check:

- **Included Client Audience:** referenced client ID in Keycloak.
- **Included Custom Audience:** custom audience string per contract.
- Enabled output types, specifically access token or lightweight access token.
- Whether the client scope holding the mapper is attached as default or optional.

Adding an explicit audience does not grant roles to the identity and does not automatically authorize API reads. It only changes the recipient represented in the token per mapper configuration.

In 26.8.1 documentation, a disabled or deleted client is not added to the audience via the corresponding client reference; that client's roles are also excluded from the token. If both roles and audience for an API suddenly disappear, check the target client's status instead of creating a custom audience to mask a config issue. See [Audience support](https://www.keycloak.org/docs/26.8.1/server_admin/#_audience).

### 6.4. Request parameters are not a universal solution

Do not assume adding `audience=orders-api` to every authorization request will fix the `aud` claim. Parameter support depends on grant type and version. In the Evaluate screen of 26.8.1 documentation, the audience parameter is meant for simulating token exchange; for other grants, leave it empty to avoid simulating the wrong scenario.

## 7. Service accounts: checking separate identity and scope

With `grant_type=client_credentials`, the token represents the client's service account, not the user logged into the Admin Console or the user to whom you just assigned roles for testing.

Check both sides:

1. **Service account roles:** which roles are actually assigned to the service account?
2. **Client role scope mappings:** which roles is the client allowed to include in tokens, including settings inherited from client scopes?

For example, batch client `order-exporter` needs to read orders:

```text
Token-receiving client: order-exporter
Grant: client_credentials
Required service account role: orders-api / order-read
Required role scope mapping allowance: orders-api / order-read
Required audience: orders-api
```

Assigning a role to user `linh` does not change this service account. Assigning the role to the service account without bringing it into `order-exporter`'s token scope is also insufficient.

When fixing a service account, prioritize the exact business roles required. Do not assign `realm-admin` or unrelated administrative privileges just to get some set of roles into the token.

## 8. Lightweight tokens, introspection, and token exchange

### 8.1. A claim omitted from the JWT may be a design choice

If a client uses lightweight access tokens, check mapper options for lightweight and introspection outputs. A claim might be kept in the introspection response rather than placed directly in the JWT. Agree on which data source the API will use for authorization.

Do not enable every claim in lightweight tokens just to make them look like legacy tokens. Output only the data the API actually needs under the chosen validation model. With opaque or encrypted tokens, being unable to read the payload with a standard JWT decoder also does not prove claims were lost.

Introspection is a separate endpoint requiring proper client authentication; do not embed a client secret into public applications to call it. See [Keycloak OIDC endpoints](https://www.keycloak.org/securing-apps/oidc-layers#_endpoints).

### 8.2. A post-exchange token is a distinct output

If a gateway receives token A and exchanges it for token B, inspect B sent to the API. Record the requester client, subject token, scope, and audience in the exchange request along with relevant policies.

The post-exchange token may be designed with narrower scope and audience. Do not use the presence of a role or scope in the input as proof that the output must retain it. Diagnose according to the configuration and permissions of that exact exchange flow; see [token exchange guide](https://www.keycloak.org/securing-apps/token-exchange).

## 9. Using Evaluate to narrow down causes

In the Admin Console, open **Clients → token-receiving client → Client scopes → Evaluate**. Select the right user, optional scopes, and supported grant scenario to view effective mappers, effective role scope mappings, and sample tokens.

Results can lead to three branches:

| Result | Next investigation direction |
| --- | --- |
| Evaluate also lacks the claim | Check assignments, scope mappings, scope attachments, and mappers |
| Evaluate is right, real token is wrong | Compare real request, user/service account, client, grant, issuance time, and env config |
| Real token is right, API still rejects | Check token actually reaching the API, audience/issuer validation, and permission parsing |

Evaluate is a simulation tool, not a substitute for obtaining a real token and calling the API. In particular, simulating a regular user does not prove a service account's client credentials yield the same outcome.

If tokens must be collected for comparison, save only necessary claims into the incident record. Do not attach complete active bearer tokens.

## 10. Checking how the application reads claims

The following JavaScript snippet uses Node.js to summarize a three-part JWT obtained through a controlled diagnostic channel. The function only decodes the payload and does not verify the signature or validity of the token:

```javascript
function summarizeToken(jwt, apiClientId) {
  const parts = jwt.split('.');
  if (parts.length !== 3) {
    throw new Error('This example only supports three-part JWTs');
  }

  const claims = JSON.parse(
    Buffer.from(parts[1], 'base64url').toString('utf8')
  );

  const audiences = Array.isArray(claims.aud)
    ? claims.aud
    : typeof claims.aud === 'string' ? [claims.aud] : [];

  const scopes = typeof claims.scope === 'string'
    ? claims.scope.trim().split(/\s+/).filter(Boolean)
    : [];

  return {
    issuer: claims.iss,
    authorizedParty: claims.azp,
    issuedAt: claims.iat,
    expiresAt: claims.exp,
    audiences,
    scopes,
    realmRoles: claims.realm_access?.roles ?? [],
    apiRoles: claims.resource_access?.[apiClientId]?.roles ?? []
  };
}
```

In real authorization code, consume claims from a completed token validator. Parser bugs to inspect include:

- Comparing `aud` as a string while the token returns an array.
- Looking for roles in `realm_access` even though it is a client role in `resource_access`.
- Using Display Name instead of client ID as the key.
- Adding a prefix or changing role casing when the token config does not do so.
- Using substring search for scopes; e.g., `orders` accidentally matches `orders-admin`.
- Reading the ID token or a token cached in the app session instead of the current request's bearer token.

Role names and scope names must be matched strictly per the contract. Structurally valid claims belonging to another user or tenant still do not authorize access to the resource under request.

## 11. Complete diagnostic case: missing both role and audience

Symptom:

```text
linh has been assigned orders-api / order-read.
portal-web's token lacks resource_access.orders-api.
aud lacks orders-api.
scope only has openid profile email.
```

Suppose `orders-access` is an optional client scope containing the role scope mapping for `orders-api / order-read`, and the necessary role and audience mappers are properly configured. Structured workflow:

1. Verify the inspected token is a fresh access token for `portal-web` in realm `workforce`.
2. Confirm `linh` has the right client role, including effective roles from groups/composites if relevant.
3. Confirm `orders-access` is attached as Optional to `portal-web`.
4. Open Evaluate, select `linh`, and add optional scope `orders-access`.
5. If the simulation contains the role and audience, inspect the actual authorization request.
6. If the request lacks the scope, fix the application's scope request configuration and re-run the Authorization Code flow.
7. Obtain the fresh access token, check role/audience, and call the API.
8. Repeat with a user lacking `order-read` to ensure that user does not receive unintended access.

In this situation, adding a hardcoded audience would only fix half the symptom. Enabling Full Scope Allowed could make the token broader than needed. Tracing the claim path avoids both changes when the cause is a missing optional scope in the request.

## 12. Criteria to confirm a proper fix

A fix must satisfy all three layers of evidence:

| Layer | What to confirm |
| --- | --- |
| Configuration | Roles, client scopes, scope mappings, and mappers match the contract |
| Fresh token | Right issuer, identity, client, issuance time, and required claims |
| API | Permits valid cases, rejects tokens with wrong audience or insufficient permissions |

Run relevant rejection cases as well: user without the role, client disallowed from the scope, token for a different API, and user belonging to another tenant. The HTTP status code is a signal; conclusions must rest on the rejection reason and business outcome, as usage of 401/403 can vary across applications.

Record the root cause specifically, such as "the application did not send optional scope `orders-access` in the authorization request," rather than "Keycloak role bug." A useful report notes the fixed configuration or request, changed claims on the new token, and evidence that privileges were not widened for unintended subjects.

When encountering a token missing claims, trace the identity, allowed scope, mappers, token type, and consumer. A successful login is the starting point of verification; the required outcome is the API receiving the right token and enforcing the right permissions on the right resource.
