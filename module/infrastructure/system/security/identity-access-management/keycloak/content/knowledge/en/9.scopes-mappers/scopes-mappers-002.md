# Default client scopes and optional client scopes

A client scope in Keycloak is a reusable configuration across multiple clients, typically grouping protocol mappers, role scope mappings, and related settings. When associating a client scope with a client, the association type determines whether it is applied by default or only selected when the client appropriately requests it.

Default client scopes help apply a consistent baseline data contract. Optional client scopes help applications request additional allowed data or scopes when needed. These two choices control configuration application; they do not automatically grant business roles to users.

## 1. Lesson objectives

After this lesson, you will be able to:

- Distinguish a client scope object from its default or optional association type.
- Predict which mappers and role scopes may be applied for an OIDC request.
- Read the `scope` claim without confusing it with the entire effective configuration.
- Choose minimal baseline data and data that should only be requested when needed.
- Understand the relationship between scopes, roles, consent, and audience.
- Assess the impact when a scope is shared or when a scope configuration changes.

This lesson focuses on OIDC in Keycloak, independent of application language or framework. For SAML, client scopes and mappers have their own protocol context; do not apply OIDC `scope` request rules directly to reason about SAML.

## 2. A client scope is configuration; scope in a request is a protocol parameter

The two concepts are related but are not the same object.

| Concept | Example | Meaning |
|---|---|---|
| Client scope in Keycloak | `work-contact` | Configuration object containing mappers and role scope mappings |
| Client scope association | `work-contact` linked as optional to `employee-portal` | Indicates how that client applies the scope |
| OIDC `scope` parameter | `scope=openid work-contact` | Scopes requested by the client in a transaction |
| `scope` claim in access token | `"scope": "openid work-contact"` | Scope representation per token issuance rules and configuration |
| User's role | `orders-api:order-reader` | Permission or role granted to the subject |

A client scope can contain only profile mappers, only role scope mappings, or a combination of configurations that belong together.

For example:

```text
Client scope: work-contact
  mapper:
    workPhone attribute -> work_phone claim

Client scope: orders-read
  role scope mapping:
    orders-api: order-reader
  related mappers:
    claims needed for the API call contract, by design
```

Do not create a scope name and assume Keycloak automatically understands it as a permission or knows which claims to emit. Meaning comes from the associated configuration and application policies.

## 3. Default and optional are per-client association types

A client scope does not necessarily have a single usage pattern across the entire realm. The same object can be associated differently with different clients.

```text
Client scope: work-contact

employee-directory
  -> work-contact: default

employee-portal
  -> work-contact: optional

external-support
  -> work-contact not linked
```

The directory application may always need work contact information; the employee portal only needs it when opening the relevant feature; the external support application should not receive that data.

Do not interpret the name "default client scope" as a kind of default role or user attribute. It is how configuration is applied to the client receiving the token.

## 4. Default client scope: applied without explicitly requesting by name

A default client scope is applied per the client's default association when relevant usage conditions are met. The client does not always have to include that scope's name in the `scope` parameter for its mappers to take effect.

Suppose `employee-portal` has:

```text
Default client scopes:
  profile-lite

Optional client scopes:
  work-contact
```

`profile-lite` has a mapper for display name and is configured to emit into the output types used by the application.

A request:

```text
scope=openid
```

can still receive the display name claim from `profile-lite`. Not seeing `profile-lite` in the request does not mean the mapper did not run.

### Default does not guarantee every claim is always present

A claim only appears when the corresponding conditions are met, such as:

- The client scope is allowed to apply to that subject and context.
- The mapper is actually effective.
- The mapper is enabled for the token type or output being inspected.
- The data source has an appropriate value.
- Token issuance policies or mechanisms do not omit that data.

If the user has no phone number, a mapper reading phone numbers does not fabricate valid data. If the mapper only applies to UserInfo, do not look for that claim in the access token and conclude the scope does not work.

### Implications for data minimization

Making a scope default increases the likelihood that every transaction of the client receives the data in that scope. Use it only for data truly needed as a baseline for the client's functionality.

Do not put the entire profile, groups, and roles into a shared default scope simply because applications can ignore what they do not use.

## 5. Optional client scope: requested when needed

An optional client scope is linked so the client can request its use through the protocol's mechanism. In OIDC, the client usually sends its name in the `scope` parameter alongside other scopes.

For example:

```text
scope=openid work-contact
```

If `work-contact` is linked as optional to `employee-portal` and applicability conditions are met, its mapper can add `work_phone` to the configured outputs.

If the request only contains:

```text
scope=openid
```

you should not expect `work-contact` to be applied merely because it is in the client's optional list.

### Optional does not mean arbitrary for every client

Another client not linked to `work-contact` does not automatically receive the same configuration just by knowing the name and sending it.

Whether an unapproved scope results in an error or is ignored must be checked by context and version. The safe criterion is not emitting data or permissions outside the contract simply because the caller declares a scope string.

### Optional is not a mechanism for keeping permission names secret

Scope names are not secrets. A client permitted to request a scope can send that name without the user clicking a specific button in the application UI.

If data should never be received by a client under any circumstances, do not link the scope simply because the normal application "won't request it." If additional business conditions are needed, enforce appropriate policies rather than relying solely on UI state.

## 6. Direct comparison table

| Criterion | Default client scope | Optional client scope |
|---|---|---|
| How it is applied | Per default association when conditions are met | When requested and accepted per configuration |
| Always need to send name in request | No | Typically yes via corresponding OIDC request |
| Appropriate purpose | Baseline data and configuration the client always needs | Data or scope only needed for certain features |
| Automatically assigns roles to users | No | No |
| Guarantees claim appears in every token | No | No |
| Automatically forces consent screen every time | No | No |
| Can contain mappers and role scope mappings | Yes | Yes |
| Can affect multiple clients when shared object is edited | Yes | Yes |
| Prominent risk | Emitting data broadly across many transactions | Granting ability to request data the client should not receive |

The primary difference is timing and selection conditions, not one side being "safe" and the other "dangerous." Both require sensible boundaries and output verification.

## 7. The scope claim is not a complete snapshot of effective configuration

Keycloak has a setting controlling whether a client scope's name is included in the `scope` claim. Therefore, an effective client scope does not always appear as a word in the `scope` string.

Hypothetical example:

```text
profile-lite:
  linked as default
  display name mapper is effective
  client scope name not included in scope claim
```

The access token can still contain claims generated by the mapper, even though the `scope` string does not contain `profile-lite`.

Conversely, seeing a name in `scope` does not prove a specific claim definitely exists or that the user definitely has a specific role.

When troubleshooting, inspect all of:

```text
Request parameters
Client's default/optional associations
Conditions for using the client scope
Mappers and output types
Role scope mappings
Configuration for including name in scope claim
Actual payload
```

Do not determine configuration solely by searching for a word inside an access token.

## 8. Conditions for using client scopes and role scope mappings

Default or optional does not mean bypassing all usage conditions. In Keycloak's client scope mechanism, role scope mappings can participate in determining whether a subject is allowed to use that client scope.

One important point is that a client scope having role scope mappings should not be interpreted as a requirement to "have all roles in the list." In the standard model, having an appropriate role within the evaluated scope—including relevant composite relationships—can be sufficient for the client scope to be allowed. A client scope without role scope mappings typically does not filter users by role in this way.

Always verify the exact behavior of your version and subject type, especially with composites and service accounts.

### Example to avoid misinterpreting an AND condition

Suppose `billing-access` has role scope mappings:

```text
billing-api: invoice-reader
billing-api: invoice-approver
```

Do not use this configuration as proof that a user holds both roles simultaneously. A user who only has `invoice-reader` may satisfy the condition for the scope to be used, without automatically receiving `invoice-approver`.

An API requiring approval permission must explicitly check the right role or approval policy. If multiple conditions are required simultaneously, express them clearly at the appropriate decision layer.

### Mappers inside the scope also need review

If the same scope has mappers for sensitive data, the scope's applicability conditions could allow that mapper to be used for people meeting the related role scope. Therefore, do not bundle data intended only for approvers into a scope usable by read-only users unless that is the intent.

One way to reduce confusion is to separate scopes by clear data or permission contracts rather than using one large scope for multiple groups with different requirements.

## 9. Client scopes do not grant business roles

Suppose user Nam does not have `orders-api:order-reader`, while Linh has this role via an approved group.

The `orders-read` client scope allows representing `order-reader` via role scope mapping and has appropriate mappers.

| Subject | Requesting `orders-read` | What must not be inferred |
|---|---|---|
| Linh has the role | Role can be included in the token if scope and mappers apply | Not automatically allowed to read all orders across all tenants |
| Nam lacks the role | Does not automatically receive `order-reader` just by sending the scope name | Scope is not a role-granting operation |

Distinguish two changes:

- Assigning roles to a user or group: changes the subject's effective permissions.
- Linking or requesting a client scope: changes configurations that can apply to tokens in the client context.

If a token lacks permissions, identify which layer is missing them. Setting every client scope to default or enabling Full Scope Allowed to "make sure it's there" can produce a token far broader than needed.

## 10. Relationship with Full Scope Allowed and composites

Full Scope Allowed affects how effective roles allowed for representation to a client are bounded. When disabled, role scope mappings of the client and effective client scopes become a key part of the allowed range.

For example:

```text
User has:
  operations-staff
    -> orders-api: order-reader
    -> orders-api: order-editor
    -> reporting-api: report-reader

Client requests:
  scope=openid orders-read

orders-read allows:
  orders-api: order-reader
```

The goal is to represent only order-reading permission in this token, even though the user holds additional permissions in other contexts.

If a client scope includes a large composite in its role scope mappings, expand the graph to evaluate effective permissions. Adding a member role to a composite can change token scope without modifying the client's default/optional links.

If Full Scope Allowed is enabled, do not treat an optional scope with a small role list as proof that the entire token is restricted to that list. Check the full configuration and actual payload.

## 11. Consent is a separate layer

Optional client scopes are often associated with requesting additional data, but "optional" does not mean Keycloak automatically displays a separate consent dialog every time.

Consent depends on client configuration, display and consent text settings of the client scope, existing consent state, and related deployment conditions.

Separate three questions:

1. Is the client linked to and requesting this scope?
2. Are the subject and context allowed to use the scope?
3. What user consent is required, and does the system enforce it?

### Consent does not replace data authorization

A user consenting to an application reading a piece of information does not mean they are authorized to disclose others' data or self-approve business permissions.

Similarly, in client credentials there is no interactive user clicking approve like in a browser flow. A service identity needs approved permissions and its own appropriate scope configuration.

For sensitive data, inspect the consent screen, token output, and behavior when prior consent already exists. Do not capture one first-time screenshot and conclude the policy is correct across all sessions.

## 12. Example scope contract for an employee portal

Suppose `employee-portal` has three requirements:

- Always needs the display name to render the account UI.
- Only needs the work phone number when the user opens the contacts screen.
- Only needs an order-reading token when opening the order-tracking feature.

Illustrative design:

| Client scope | Association type | Primary configuration |
|---|---|---|
| `profile-lite` | Default | Minimal display name mapper |
| `work-contact` | Optional | Managed work contact attribute mapper |
| `orders-read` | Optional | Role scope, mappers, and audience matching the orders API per design |

### Basic login transaction

```text
scope=openid
```

When conditions are met, the client still receives baseline output from `profile-lite`. No extra contact data or order scope is requested unnecessarily.

### Transaction needing contact details

```text
scope=openid work-contact
```

The application executes the transaction using the supported flow and consent policy if applicable. Do not assume an existing application session automatically satisfies any additional consent requirements.

### Transaction needing to call the orders API

```text
scope=openid orders-read
```

If the user has the appropriate role and configurations apply, the access token may look like:

```json
{
  "iss": "https://sso.example.internal/realms/company",
  "aud": ["orders-api"],
  "scope": "openid orders-read",
  "resource_access": {
    "orders-api": {
      "roles": ["order-reader"]
    }
  }
}
```

This example is abbreviated and assumes corresponding scope-name display settings and audience mappers. It does not assert that every realm automatically produces this payload merely by naming a scope `orders-read`.

Audience must be configured and verified separately. A role scope mapping is not proof that the token definitely has the right recipient.

## 13. Realm-level default client scopes vs. current client associations

Keycloak can configure client scopes assigned by default when creating a new client, with the corresponding association type per administrative capabilities.

Distinguish:

```text
Template applied to clients to be created

and

List of scopes currently linked to an existing client
```

Changing the configuration used for new clients should not be assumed to have automatically migrated all existing clients. To change an entire fleet of clients, an explicit operation or rollout process is needed, followed by reading back the actual links.

Conversely, editing the contents of a shared client scope object can affect multiple clients currently linked to that object. This is a content change, distinct from changing the template for new clients.

### Three types of changes with different blast radii

| Change | Scope to evaluate |
|---|---|
| Changing a scope's association from optional to default on client A | Transactions of A may automatically receive additional configuration |
| Editing a mapper inside a shared scope | Clients using that scope when it takes effect |
| Changing the realm list assigned to new clients | Clients created under that setting; old clients require separate inspection |

Import or provisioning tools may actively reapply configurations to existing clients. Know the authoritative source and tool behavior rather than looking only at the Admin Console at one point in time.

## 14. Mappers, token types, and actual data

A client scope can have mappers for different outputs. When checking, identify clearly whether you are inspecting:

- Access token.
- ID token.
- UserInfo or corresponding configured output.

An effective scope does not guarantee all data appears in all three places. A mapper may place a claim in only one token type, and the data source may not have a value yet.

Do not use an ID token to call an API just because it contains a role claim. APIs require an access token and the appropriate verification contract.

### Signed data is not necessarily business-authoritative data

If a mapper reads `department` from a user-editable attribute, the token signature only protects the issued content; it does not turn that field into proof that the user was verified by HR.

For permission-affecting claims, control write sources and verification workflows. Default or optional only controls when configuration applies; it cannot fix an untrustworthy data source.

## 15. Scopes with special protocol semantics

Do not treat every word in the `scope` parameter as an arbitrary mapper package with identical behavior.

For example:

- `openid` identifies an OpenID Connect request.
- Standard scopes like `profile` or `email` carry protocol-defined data semantics implemented by corresponding configurations.
- `offline_access` relates to requesting offline access subject to support and policy conditions.

Requesting `offline_access` does not automatically guarantee a long-lived token in all cases. Nor is it merely adding a profile claim. Check subject, client, session, and applied policy conditions.

Do not link broad offline access to every application just because one background job needs to run for a long time. First determine whether it is a delegated user identity or a service that should use client credentials.

## 16. Sessions, refresh, and scope changes

Changing scope configuration does not rewrite already issued tokens. A JWT held by a client retains the payload signed at issuance time.

After removing a mapper or changing a scope from default to optional, old tokens may still carry prior data until expiration or handling by the system's revocation mechanisms.

### Do not use refresh to arbitrarily expand scope beyond the granted transaction

Applications should not treat refresh tokens as a way to arbitrarily request any additional optional scope later. Refreshing must adhere to granted scope, policies, and server support.

If a new feature needs an ungranted scope, use the designed and supported incremental request flow, including consent if applicable. Test new token issuance across existing sessions, refreshes, and new transactions, because behavior can be influenced by current configuration and session state.

### Removing a claim does not erase already received data

An application that received a phone number may have stored a copy. Removing `work-contact` only changes subsequent data issuance; it does not automatically delete data in the application's database or logs.

Data policy needs its own lifecycle for retention, updates, and deletion alongside scope configuration.

## 17. Verification suite for default and optional scopes

Prepare a test client with `profile-lite` as default, `work-contact` as optional, and one unlinked scope. Use accounts with differing data and roles.

| Case | What to verify |
|---|---|
| Requesting only `openid` | Default scope applies per conditions; optional is not automatically selected |
| Requesting `work-contact` as well | Mapper appears in the right output types when allowed |
| Unlinked `work-contact` still sent by name | No out-of-contract data received |
| Disabling scope name inclusion in `scope` claim | Mapper can still run; do not diagnose from the scope string alone |
| User lacks source data | No placeholder value generated as valid |
| Client scope has role mappings | Test applicability for a user with a matching role and one without |
| User without role requests a permission scope | Missing role is not automatically granted |
| Full Scope Allowed off | Role scopes of effective scopes restrict roles as designed |
| Consent required | Test first time, previously consented, and when extra data is needed |
| Service account | Do not assume interactive user consent or the same role set |
| Editing a shared scope | Check other affected linked clients |
| Tokens before and after change | Distinguish old contents from new configuration |

After payload inspection, call the API or application feature to confirm permissions and data are used properly. Claim presence does not mean every resource is permitted.

## 18. Diagnosing missing or unexpected claims

### Missing claim

Check in order:

1. Are you using the right client, realm, and subject?
2. How is the scope linked to the client?
3. If optional, did the request send the scope name in a supported manner?
4. Does the subject meet the conditions to use the client scope?
5. Is the mapper inside the scope and enabled for the output being inspected?
6. Does source data exist with appropriate read permissions?
7. If it is a role, does the subject hold an effective role and does the scope allow it?
8. Was the token issued after the change?

### Unexpected claim

Check whether the claim comes from:

- A default scope whose name the application did not need to specify in the request.
- Client-specific configuration or its corresponding dedicated scope.
- An optional scope automatically sent by a library in the request.
- Another mapper emitting the same claim.
- A recently edited shared scope.
- An old token or application data cached from an earlier run.

Do not randomly delete a shared mapper before knowing which other clients depend on it.

## 19. Governing scope contracts

Each client scope should have concise documentation for review:

```text
Name: work-contact
Owner: employee data governance team
Purpose: work contact info for approved applications
Mappers: defined sources and target claims
Outputs: allowed token types or endpoints
Subject conditions: related roles or policies if any
Consent: requirement and display text per design
Consuming clients: list with default/optional association types
Excluded data: fields unnecessary for the contract
```

When modifying mappers or role scope mappings, inspect all linked clients. When switching optional to default, evaluate the increase in emitted data across transactions that previously did not request that scope.

For automatically managed realms or clients, update configuration sources so links are not reverted after deployment. Record change evidence without storing real tokens or unnecessary profile data in repositories.

## 20. Common mistakes

| Mistake | Correction |
|---|---|
| Default client scope means default role | Separate token configuration from user permission assignment |
| Linked optional scope always applies | Check request parameters and scope selection conditions |
| Missing name in `scope` claim means mapper did not run | Check scope-name display settings and actual payload |
| Scope with two roles means both are mandatory | Check scope applicability conditions and enforce AND rules separately if needed |
| Requesting a scope grants roles | Verify effective roles before the token representation layer |
| Optional always triggers a new consent screen every time | Configure and test consent as a separate layer |
| Adding a scope in the realm makes it usable by all clients | Inspect individual client links |
| Changing the template for new clients fixes all old clients | Execute and verify link migration separately |
| Editing a shared scope only affects the app being viewed | Inventory all linked clients |
| Removing a scope makes previously sent data vanish | Handle old tokens and stored app data separately |

## 21. Self-assessment questions

1. Can the same client scope be default for client A and optional for client B?
2. Why can a request with only `openid` still receive claims from a default client scope?
3. What conditions can cause a scope to be effective yet its claim to be absent from the access token?
4. Why is the `scope` string in a token not a complete list of every applied mapper?
5. Does a scope with role mappings containing reader and approver prove the user has both?
6. How does an optional scope differ from a role assignment?
7. What question does consent answer that default/optional linking does not?
8. When modifying a shared client scope, which dependents must be identified?
9. Why can switching optional to default increase the data issued?
10. When removing a scope containing sensitive data, what must be considered besides new tokens?

Default client scopes establish the baseline contract for a client; optional client scopes allow requesting additional configuration when appropriate. Choose based on data and permissions truly needed, understand applicability conditions, and verify each output type. Combined with authoritative data sources, role scopes, audience, and application policies, the two association types provide clear control over what each client receives.