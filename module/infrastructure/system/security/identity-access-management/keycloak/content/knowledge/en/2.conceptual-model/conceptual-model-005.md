# Client Scope, Protocol Mapper, and Claims

A user has many attributes and roles, yet each client should receive only the information needed for its purpose. In Keycloak, **client scopes** organize shared configuration, **protocol mappers** determine how data is mapped into protocol messages, and **claims** are the pieces of information that actually appear in tokens or responses.

For example, `learning-portal` needs to know the user's name and preferred language to render the UI. `course-api` needs the subject identifier, audience, and permissions for accessing courses. Another reporting application may need a department code. You should not assume all three parties should receive the user's entire profile and every role.

## 1. Three concepts at different steps

| Concept | Nature | Example |
|---|---|---|
| Client scope | A realm-level configuration object linkable to clients, containing mappers and role scope mappings | `training_context` |
| Protocol mapper | A rule that produces or transforms data into protocol output | Read user attribute `department` and emit it into claim `department` |
| Claim | A piece of information inside a generated message or token | `"department": "engineering"` |

```mermaid
flowchart LR
    U[User attributes and roles] --> M[Effective protocol mappers]
    C[Client and applied client scopes] --> M
    M --> AT[Claims in access token]
    M --> IT[Claims in ID token]
    M --> UI[Information in UserInfo]
```

This diagram shows possible outputs. A mapper does not by default write to all three targets; the output depends on the mapper type, configuration, and the type of token issued.

A JWT claim is a name/value pair. Names such as `iss`, `sub`, `aud`, and `exp` have standardized meanings; custom claims require a clear contract between issuer and consumer. [RFC 7519 §4 — JWT Claims](https://www.rfc-editor.org/rfc/rfc7519.html#section-4).

## 2. A client scope differs from a request's scope parameter

In Keycloak, a client scope is an administrative object that can be shared across multiple clients. In OAuth/OIDC, the `scope` parameter is the string of values sent by a client in a protocol request. The two concepts are related but not identical.

Example of the parameter portion of an OIDC login request:

```text
scope=openid profile training_context
```

When passed in a URL, spaces must be properly encoded by the protocol library. `openid` marks an OIDC request; `profile` is a standard scope requesting a set of profile information. It does not mean "put every custom user attribute into every token." [OpenID Connect Core — Requesting Claims using Scope Values](https://openid.net/specs/openid-connect-core-1_0.html#ScopeClaims).

`training_context` in the example is a custom client scope designed by the system. For it to take effect, you must create the corresponding configuration, link it to the right client, and satisfy applicable conditions. Merely appending a string to a URL does not create mappers, read a database, or grant business permissions.

## 3. Default, optional, and dedicated client configuration

### Default client scope

A default client scope is applied when issuing corresponding messages for a client it is linked to, subject to applicable conditions. For OIDC, applying a default scope's mappers does not depend on whether the client lists that scope name in the request.

### Optional client scope

An optional client scope is for OIDC and is applied when the client requests it via the `scope` parameter and eligibility conditions are satisfied. "Optional" describes how the configuration is triggered, not that every client or every user is allowed to use that scope.

### Dedicated client scope

The Keycloak UI also presents a dedicated scope section for mappers and role scope mappings attached directly to a single client. This is a client-specific configuration, distinct from a shared client scope linked by multiple clients. These differences and linking mechanisms are described in [Keycloak — Client scopes](https://www.keycloak.org/docs/latest/server_admin/#_client_scopes).

Example configuration assumed by this lesson:

| Configuration on `learning-portal` | Link type | Design intent |
|---|---|---|
| `profile` | Default | Provide an agreed set of profile information |
| `training_context` | Optional | Include training context only when requested by the client |
| Client-specific mapper | Dedicated | Provide information needed only by this client |

If a request omits `training_context`, mappers residing solely in that optional scope are not applied by that request. If the same claim still appears, check other mappers in dedicated or default scopes before concluding that optional scopes are broken.

Setting a scope as a realm default for new clients is also different from already having it attached to every existing client. When inspecting a specific client, verify the actual links on that client itself.

## 4. A protocol mapper is an intentional data-transformation rule

A mapper should answer at least the following questions:

| Question | Example in the training system |
|---|---|
| What is the data source? | User attribute `department` managed by the HR system |
| What is the output name? | Claim `department` |
| What data type? | Single string, not an array |
| Where is it emitted? | Access token for APIs that need this data |
| Who needs and is allowed to receive it? | Clients linked to the appropriate scope |
| What if the data is missing? | The claim may be omitted; the API handles it per the chosen contract |

Mapper types can read user attributes, roles, or emit static/audience values according to supported mapper types. Do not use a static mapper to represent a business condition that varies by user if every token receives the same value.

### Claim name and data type are a contract

These two payloads are different:

```json
{"department": "engineering"}
```

```json
{"department": ["engineering"]}
```

If an API expects an array and receives a string, it may reject or misinterpret the data. Similarly, `employeeCode`, `employee_code`, and `employee.code` may be interpreted according to different structures. Do not alter shared claim names or data types without checking all consumers.

### Outputs are not interchangeable

An ID token serves the OIDC client handling authentication results. An access token serves access to protected resources. UserInfo is the response from the corresponding endpoint. Seeing a claim in an ID token does not prove an API will receive it in an access token.

For instance, a mapper may be configured to send the display name to the client but omit it from the access token. That may be an intentional choice rather than missing profile data.

## 5. Role scope mapping does not grant new roles to a user

User role mappings represent which roles a user has. Role scope mappings constrain which roles are included in tokens within the corresponding client/scope context. They never grant a user a role that the user does not already hold.

To visualize, suppose:

```text
An's effective roles:                  learner, instructor, billing-admin
Roles training client is allowed:      learner, instructor
Desired result in token:               learner, instructor
```

This is a simplified model. Actual output also depends on composite roles, effective scopes, role mappers, and client restriction settings. Evaluate the real configuration; do not inspect only a single role list in isolation. [Keycloak — Role scope mappings](https://www.keycloak.org/docs/latest/server_admin/#_role_scope_mappings).

An easily missed detail is the eligibility condition for using a client scope: if a scope has role scope mappings, permission to apply that scope can depend on the intersection of those roles with the user's roles, taking composites into account. Thus, two users using the same client and the same `scope` string can still receive different outputs depending on configuration.

Settings that enable broad role scoping, such as `Full Scope Allowed` in versions that provide it, must be read accurately against the deployed version's documentation. A token containing all of a user's roles should not be treated as the default desired output for every client.

## 6. Complete example with an optional scope

Suppose the system agrees on the following:

1. An has user attribute `department=engineering` from a managed source.
2. `training_context` contains a mapper reading that attribute.
3. The mapper outputs `department` as a string into the access token.
4. The scope is linked as optional to `learning-portal`, and An is permitted to use it.
5. The audience for `course-api` and role mappers are configured separately as required.

When the client requests `openid profile training_context`, an **illustrative** partial access token payload might look like:

```json
{
  "iss": "https://sso.example.com/realms/learning",
  "sub": "user-7f3a",
  "aud": ["course-api"],
  "scope": "openid profile training_context",
  "department": "engineering",
  "resource_access": {
    "course-api": {
      "roles": ["course-editor"]
    }
  }
}
```

This is a hypothetical partial payload with other fields omitted, not a signed token or a complete template for calling an API. Nested role claims depend on the actual mappers; the `course-editor` role is not generated automatically from `department`.

If `training_context` is not requested and no other mapper emits `department`, this claim will not appear from that optional scope. If the mapper emits only to the ID token, the access token will likewise not contain the claim shown in the example.

Whether the scope name appears in the `scope` claim also depends on the **Include in token scope** setting. Therefore, "the scope name is missing from the payload" and "the scope's mapper did not run" are not equivalent conclusions. [Keycloak — Include in token scope](https://www.keycloak.org/docs/26.5.7/server_admin/index.html#_client_scopes).

## 7. Claims are point-in-time information with a trust scope

A claim with a valid signature tells you that the issuer placed that value into the token. The recipient must still verify the issuer, audience, expiration, and applicable validation conditions before using it.

The trustworthiness of a value also depends on its source. If An can edit the `department` attribute themselves, an application should not rely on it as the sole basis for granting department-management privileges. Having a mapper copy data into a token does not automatically turn self-asserted data into verified data.

An issued token is also a snapshot at a point in time. Updating roles or attributes afterward does not rewrite the payload of older tokens. Applications must understand the acceptable staleness of data used for authorization and the refresh/revocation mechanisms the system actually enforces.

Never place passwords, OTP secrets, or data unnecessary for the recipient into claims. Tokens typically pass through multiple components, so every new claim increases the number of places where that data must be protected.

## 8. How to troubleshoot when a claim is missing or wrong

Keycloak provides an Evaluate feature under client scope configuration to inspect effective mappers and role scope mappings, as well as simulate outputs for a selected user/context. Simulated results should be cross-checked against actual application requests and tokens. [Keycloak — Evaluating Client Scopes](https://www.keycloak.org/docs/latest/server_admin/#_client_scopes).

A useful investigation order:

| Step | Question |
|---|---|
| Identify the output | Are you looking at the ID token, access token, or UserInfo? |
| Identify client/realm | Are you inspecting the actual issuer and client? |
| Check the link | Is the scope default, optional, or dedicated? |
| Check the request | Was the optional scope sent properly in the login request? |
| Check the data | Does the selected user have the required attribute/role and permission to use the scope? |
| Check the mapper | Are the source, claim name, data type, and output target correct? |
| Check precedence/timing | Is another mapper writing the same claim, or is this an old token from before the config change? |

With SAML, client scopes and mappers can also organize shared configuration for SAML messages, but you must not apply OIDC request optional-scope mechanics to SAML as though the two protocols were identical.

When designing a claim, work backward from the recipient's needs to the data source: who needs the information, who manages the data, which mapper produces the output, and which client scope makes that configuration active. Doing so keeps token contracts clear and avoids confusing requesting a scope with being granted permission to perform a business action.
