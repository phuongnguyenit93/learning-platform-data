# Linking client scopes to clients

A client scope in Keycloak is a reusable configuration unit, typically containing protocol mappers and role scope mappings. Creating a new client scope does not make every application use it. **Linking a client scope to a client determines which applications apply that configuration and whether it is applied as default or optional.**

For example, a platform may have a `profile-minimal` scope to issue minimal display information and a `tenant-context` scope to issue tenant context under a governed contract. Which applications receive what information must be decided at each application's own association.

This lesson walks through choosing association types, performing links via the Admin Console or Admin REST API, verifying issued data, and managing changes. The main examples use OIDC; when integrating SAML, keep the corresponding protocol and mapper mechanisms intact.

## 1. Three objects to identify

| Object | Example | Role |
|---|---|---|
| Realm | `workforce` | Identity and configuration management boundary |
| Client | `finance-web` | Application participating in the protocol |
| Client scope | `tenant-context` | Configuration package linked to the client |

A client scope can be used by multiple clients. The same scope can also be attached as default for one client and optional for another.

```mermaid
flowchart LR
    S[Client scope: tenant-context] -->|default| A[Client: tenant-console]
    S -->|optional| B[Client: finance-web]
    P[Client scope: profile-minimal] -->|default| B
```

In the diagram, editing mappers inside `tenant-context` can affect both clients. However, changing the association type on `finance-web` does not automatically change the association type on `tenant-console`.

### Names and IDs serve different purposes

In OIDC, the optional client scope's name is used in the `scope` parameter when appropriately requested. The Admin REST API typically requires the internal IDs of the client and the client scope.

```text
clientId: finance-web
client internal ID: administrative identifier of the client object

client scope name: tenant-context
client scope ID: administrative identifier of the scope object
```

Do not use the scope name in place of the ID in linking endpoints if the endpoint requires an ID. Do not use the internal ID as an OIDC scope string simply because you retrieved it from the API.

## 2. Default client scope

A default client scope is evaluated for application according to the client's link configuration without requiring its name to be requested separately like an optional scope. It fits data or rules the client always needs in the corresponding flows.

For example:

```text
finance-web
  default client scopes:
    profile-minimal
```

If `profile-minimal` has a display name mapper, that mapper can participate in issuance when conditions are met. The result still depends on mapper configuration, token type, source data, and scope usage conditions.

**Default does not mean granting the user a new permission.** A role scope mapping inside a default scope only affects the scope of roles permitted to be presented via that mechanism; it does not replace role assignments.

### Choose default contents deliberately

Information applied routinely must serve a clear need. Do not place the entire profile, group tree, or internal metadata into a default scope just so teams won't have to ask for it later.

If a client only needs a stable identifier and a few attributes, the default scope should reflect that need. Sensitive data or data needed only in one feature may require an optional scope or a different retrieval design.

Default also does not mean bypassing consent when the realm/client requires consent. Consent and association type are two related configurations with distinct responsibilities.

## 3. Optional client scope

An optional client scope is linked so the client can request it in supported flows. In OIDC, the client typically requests it by scope name in the `scope` parameter.

For example:

```text
finance-web
  optional client scopes:
    tenant-context
```

The request can ask for:

```text
scope=openid tenant-context
```

In URLs, spaces are encoded appropriately. This is only one part of the request; the actual flow still requires parameters such as redirect URI, state, and PKCE per the application's profile.

### Three conditions must be met

An optional scope is not applied merely because its name appears in the URL. Check:

1. The scope exists in the right realm and right protocol.
2. The scope is linked as optional to the right client.
3. The request and subject meet configured scope usage conditions.

If the scope has role scope mappings or related conditions, whether the subject is allowed to use it must be evaluated under the actual mechanism. Do not assume all users receive the same data merely because they send the same scope name.

### Optional does not automatically create a boundary against an already-permitted client

Switching a scope from default to optional can reduce data in requests that do not ask for it. However, the client can still request that scope as long as the optional link and conditions permit it.

If the goal is for the client to no longer use the scope, remove the appropriate link or adjust policies, then assess existing tokens/sessions. Changing association type alone is not full revocation.

## 4. Dedicated scopes are not arbitrary reusable scopes

In some UI versions, a client has a dedicated scope representing mappers and scope configuration specific to that client. You may see a display name related to the Client ID.

Distinguish:

| Configuration type | Purpose |
|---|---|
| Reusable client scope | Share a mapper/role scope contract across multiple clients |
| Dedicated scope/client-specific config | Store settings specific to one client per the corresponding UI model |

Do not treat a dedicated scope as an independent client scope to be attached to every other client. Do not assume a dedicated scope's name can be requested in the `scope` parameter like a normal optional scope.

When only one application needs a specific claim, client-specific configuration may fit. When multiple applications share a stable contract, a reusable scope can reduce duplication. The choice should account for blast radius and data ownership.

## 5. Distinguishing realm-level defaults from client-level associations

Keycloak can configure default client scopes at the realm level, used to assign scopes to newly created clients as default or optional.

This is not the same concept as the links currently present on a specific client.

```text
Realm-level default:
  rule/configuration used when creating a client via supported paths

Links at finance-web:
  actual set of default and optional scopes of finance-web
```

When editing the realm-level default list, do not assume every existing client has been retroactively synchronized as desired. Check version/client-creation behavior and read back the associations of existing clients.

A common mistake is changing a scope's type in the realm administration list and then looking only at the client scope name to conclude old apps applied it. Evidence must be the actual client link and tokens/requests of that specific client.

If an organization wants all clients to meet a new baseline, an update and verification plan for existing clients is needed, not just changing defaults for new creations.

## 6. Prepare the contract before linking

For each scope, know clearly:

| Question | Example answer |
|---|---|
| What is the scope for? | Issuing tenant context for Billing |
| Who owns it? | Identity platform team together with tenant data owner |
| What do mappers emit? | `tenant_ids` as a list |
| What is the data source? | Governed membership/attribute source |
| Where is it emitted? | Access token or chosen locations as needed |
| Does it affect roles? | Yes/no, list role scope mappings |
| Does it affect audience? | Identify related mappers |
| Which clients may use it? | Approved list/group of clients |
| Which association type? | Default or optional per client |

A name like `tenant-context` does not prove a claim is trustworthy. If the source data can be self-edited by users, linking the scope may emit data unsuitable for authorization.

For attributes with multiple sources or multiple values, define conflict-resolution rules. Do not emit a single-valued `tenant_id` by arbitrarily picking the first value from multiple groups.

Do not place secrets, private keys, tokens from other systems, or unnecessary internal data in mappers. Client scopes are not a mechanism for distributing secrets to browsers.

## 7. Linking via Admin Console

Tab names and layout may vary by Keycloak version. The following sequence describes the target state.

### Step 1: Select the realm and client

Select the right realm, open Clients, and select `finance-web`. Confirm this is the client for the target environment, not a client with the same name in another realm.

### Step 2: Inspect current associations

Open the client's Client scopes area. Note currently attached scopes, default/optional types, and dedicated configurations if any.

Do not look only at the scopes about to be added. An existing default scope may already emit the same claim or expand roles/audience unexpectedly.

### Step 3: Select a scope matching the protocol

Select a scope in the right realm and protocol. An OIDC scope with JSON mappers cannot be treated as the same contract as a SAML scope merely because the names match.

In realms with several similarly named scopes, inspect descriptions, mappers, role mappings, and owners rather than picking the most plausible-looking name.

### Step 4: Attach with the desired type

For example:

```text
profile-minimal -> default
tenant-context  -> optional
```

If changing the type of an existing link, explicitly verify the final state. Do not let automation or UI actions leave an unintended state due to misunderstanding type transitions.

### Step 5: Read back and verify

Confirm the client's attachment list after saving. Use client scope evaluation features if available in your version to view expected configuration, then issue a token through the real application flow.

Evaluation tools assist troubleshooting; they do not replace API verification with real tokens.

## 8. Linking via Admin REST API

Examples only illustrate administrative resources. Management tokens require appropriate permissions and must never be written to logs or source code.

### Find client and scope

Look up the client by Client ID to obtain its internal ID:

```http
GET /admin/realms/{realm}/clients?clientId=finance-web
Authorization: Bearer <admin-access-token>
```

Read the scope list and identify the exact object by name and protocol:

```http
GET /admin/realms/{realm}/client-scopes
Authorization: Bearer <admin-access-token>
```

Do not pick an item just because it appears first. Verify `id`, `name`, `protocol`, and required configuration contents against the actual API response/contract.

### Attach a default scope

```http
PUT /admin/realms/{realm}/clients/{client-internal-id}/default-client-scopes/{client-scope-id}
Authorization: Bearer <admin-access-token>
```

### Attach an optional scope

```http
PUT /admin/realms/{realm}/clients/{client-internal-id}/optional-client-scopes/{client-scope-id}
Authorization: Bearer <admin-access-token>
```

The endpoints above use internal IDs of both objects. In OIDC requests, applications still use the Client ID and scope name, not these administrative IDs.

### Read back associations

```http
GET /admin/realms/{realm}/clients/{client-internal-id}/default-client-scopes
Authorization: Bearer <admin-access-token>
```

```http
GET /admin/realms/{realm}/clients/{client-internal-id}/optional-client-scopes
Authorization: Bearer <admin-access-token>
```

Compare the post-write state against the desired configuration. An update request returning no error is insufficient to prove the right client and scope were chosen.

### Unlink

```http
DELETE /admin/realms/{realm}/clients/{client-internal-id}/optional-client-scopes/{client-scope-id}
Authorization: Bearer <admin-access-token>
```

Similarly, default links have a corresponding resource for that type. Unlinking from a client does not mean deleting the shared client scope object in the realm.

Do not delete a global scope just to stop one application from using it. Other clients may still depend on its mappers and role scope mappings.

## 9. Automating toward desired state

A pipeline can manage associations following this model:

```text
read current default/optional state
read approved desired configuration
resolve exact internal client ID and scope ID
determine links to add, switch type, or remove
apply changes per API contract
read back and compare
verify representative tokens/requests
```

Determine whether the pipeline owns the entire set of links or only a subset. If it owns only a few scopes, it must not delete other scopes simply because they do not appear in that pipeline's file.

When switching from default to optional or vice versa, check how your version's API handles the relationship and read back both lists. Do not rely on assuming a PUT always cleans up the previous association type automatically.

Retain evidence of the client, scope, before-and-after association type, actor/component, and change request. Storing full tokens is unnecessary to prove an administrative action succeeded.

## 10. What does linking affect in a token?

A client scope can impact more than one visible claim:

- Add or modify profile information mappers.
- Allow a set of roles to participate in token issuance.
- Affect audience through corresponding mappers.
- Emit groups or multivalued attributes.
- Change data on access token, ID token, or UserInfo per mapper selections.
- Affect consent UI per configuration.

### Example of a requested optional scope

Suppose `tenant-context` is linked as optional, a valid request asks for it, and the mapper pulls from a trusted source. The access token may have an abbreviated payload:

```json
{
  "sub": "user-lan",
  "azp": "finance-web",
  "aud": "billing-api",
  "scope": "openid tenant-context",
  "tenant_ids": ["tenant-a"]
}
```

This is a contract example, not the default result of creating a scope with the same name. The claim, audience, and inclusion of the scope name in `scope` all require appropriate configuration.

### The `scope` claim is not a complete list of applied configurations

A client scope can be configured to exclude its name from the token scope string while its mappers still apply. Therefore:

```text
not seeing the name in the scope claim
  does not automatically prove the client scope's mappers did not run
```

Conversely, seeing a scope string is insufficient to conclude a business role was granted. Role assignments, role scope mappings, Full Scope Allowed, and role mappers must be inspected separately.

### Role scope mapping does not assign permissions

If a scope allows `billing-api:invoice.approve` but Lan lacks that role from permission sources, linking the scope does not automatically make Lan an approver in the standard role-issuance path.

If Full Scope Allowed is enabled or another scope broadens the role set, the result may be wider than expected from the newly added scope. Inspect the entire client's effective configuration rather than evaluating one scope in isolation.

## 11. Avoiding conflicts and shared-configuration propagation

### Two mappers writing the same claim

Suppose a client-specific mapper and a mapper in a shared scope both write `tenant_ids`. Do not rely on ordering and hope the desired mapper always overrides the other.

Designate a single owner for the claim or separate namespaces/contracts. Aggregation and precedence behavior must be tested by mapper type and version, not by UI display order.

### Editing a shared scope affects multiple clients

Before editing mappers or role mappings of a reusable client scope, find all linked clients and their association types. Optional scopes still have real consumers if applications are requesting them.

Changing from string to array, adding sensitive data, or adding an audience can break contracts or widen where tokens are accepted.

If two groups of applications need different contracts, separate scopes or dedicated configuration may be needed rather than editing a shared scope to serve one exception.

### Deleting a scope is a realm-wide change

Removing a link affects only that application on flows after the change. Deleting the scope object can cause multiple applications to lose issued data or permissions.

Do not use delete-and-recreate with the same name as a routine update operation. IDs may change, and existing links or management tools may no longer point to the old object.

## 12. Tokens, consent, and sessions after changes

Already issued tokens do not rewrite their payloads when scope links change. Applications may continue holding access tokens, ID tokens, or their own sessions carrying old data for their lifetime.

When verifying, distinguish:

```text
old tokens before the change
refreshes of a previously granted flow
a new authorization request asking for the new scope set
```

Do not use refresh as an arbitrary way to ask for additional optional scopes outside the previously granted scope. Flows needing new permissions/data must use the appropriate mechanism and be verified per application design.

If consent is required, changing scope contents can affect what users agreed to or whether they should be re-prompted per supported mechanisms. A consent description line is not itself an access control; roles and API policies remain independent.

When emergency revocation of issued permissions or data is required, unlinking a scope is only one part. Evaluate in-flight tokens, Keycloak sessions, application sessions, and caches per actual revocation requirements.

## 13. Diagnosing when scopes do not produce expected results

### Scope created, but token lacks claim

Check:

1. Was the scope created in the right realm?
2. Is the scope the right protocol and attached to the right client?
3. Is the association type default or optional?
4. If optional, is the application requesting the exact scope name?
5. Is the subject eligible to use the scope?
6. Can the mapper retrieve the source data?
7. Is the mapper enabled for the token/response type being inspected?
8. Are you reading a newly issued token from the right client?

Do not duplicate the same mapper across multiple places as a quick fix. That can create duplicate claims or emit data to applications that do not need it.

### Scope string is visible, but role is missing

Check effective roles, role scope mappings, composites, Full Scope Allowed, and role mappers. A scope name does not replace role assignment.

### Claim appears in ID token, but API does not see it

Check which token the application is sending and where the mapper is enabled. APIs typically require an access token with the right audience; do not switch to sending the ID token just because the ID token contains the desired claim.

### One client works, another does not

Coexisting in one realm does not mean having identical links. Compare default/optional links, requested scopes, dedicated mappers, audience, role scopes, and subject data.

### Unlinked, yet application still sees the claim

It may be using an old token, old application session/cache, or another mapper still emitting the same claim. Trace the source rather than deleting additional unrelated settings.

## 14. Linking in multi-app and multi-tenant platforms

A shared scope must be governed like a shared contract. It should have an owner and consumer list for evaluating changes.

For tenants:

- Do not allow tenants to self-link a scope containing realm-wide data if they are not permitted to receive that data.
- Administrative permissions for linking and editing mappers must be bounded appropriately.
- A `tenant_ids` claim must be backed by a trustworthy data source.
- APIs must verify the resource's tenant against granted scope, not merely trust a tenant chosen by the browser.

Linking `tenant-context` does not automatically create tenant isolation. Scope names and a client's catalog placement do not replace data policies at the API.

For SAML, inspect client scopes and mappers with the matching protocol, attribute formats, and assertion conditions. Do not send OIDC `scope=...` parameters and expect a SAML application to process them identically.

## 15. Link verification matrix

| Scenario | Result to confirm |
|---|---|
| Eligible default scope, name not explicitly requested | Configuration applied per contract |
| Linked optional scope not requested | Does not apply automatically like a default scope |
| Optional scope validly requested | Corresponding mappers/role scopes are evaluated for application |
| Sending an unlinked scope name | Does not grant permission to use the scope |
| Subject lacks required role | Scope does not automatically grant the missing role |
| Mapper enabled only for ID token | Does not appear in access token by default |
| Scope name hidden from `scope` claim | Do not infer the mapper did not run |
| Two mappers write the same claim | No out-of-contract output or ambiguous order dependency |
| Changing realm-level defaults | Inspect existing and new clients' associations separately |
| Switching default to optional | Client can still request if permitted; not treated as full revocation |
| Unlinking one client | Shared scope continues serving other clients as expected |
| Modifying shared scope | Consumers evaluated for schema, data, and audience |
| Old tokens after change | Validity handled per token/session lifecycle |
| API receives tenant claim | Still checks signature, issuer, audience, and resource scope |

Linking a client scope is a decision about the data and permission contract presented to each application. When default, optional, dedicated settings, and realm-level defaults are clearly distinguished, operations teams can adjust which applications receive data without losing control of the entire realm.