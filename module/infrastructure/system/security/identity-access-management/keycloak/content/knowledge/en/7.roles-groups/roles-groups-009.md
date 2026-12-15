# Full Scope Allowed and Limiting Permission Claim Scope

A user may hold permissions across multiple applications, yet a token issued for one application usually needs to carry only a subset of them. Full Scope Allowed in Keycloak relates to restricting which effective roles are allowed into a token within a client's context.

A key point to remember right from the start: disabling Full Scope Allowed does not revoke roles from a user; enabling it does not grant a user roles they do not already have. It is a mechanism for controlling permission-representation scope, working alongside role scope mappings, client scopes, and protocol mappers.

## 1. Lesson Objectives

After this lesson, you will be able to:

- Distinguish permissions assigned to a principal from permissions permitted to appear in a client's tokens.
- Explain the impact of Full Scope Allowed when enabled or disabled.
- Design minimal role scope mappings for each application and API.
- Distinguish OAuth scopes, Keycloak client scopes, role scope mappings, and permission claims.
- Inspect tokens of users and service accounts, including composite role cases.
- Identify limitations of this mechanism regarding audience, custom mappers, group claims, and old token revocation.

This lesson focuses on OIDC and JWT-formatted access tokens commonly used with Keycloak. Other integrations, including SAML or specialized token modes, require separate test plans according to actual mappers and issuance mechanisms.

## 2. The Problem: Tokens Carrying Too Many Unrelated Permissions

Suppose user Linh has permissions on three APIs in realm `company`:

```text
Linh
  -> realm role: employee
  -> orders-api: order-reader
  -> billing-api: invoice-approver
  -> reporting-api: report-exporter
```

Linh logs into `warehouse-web`, which only needs to call `orders-api` to view orders. If `warehouse-web`'s token also contains invoice approval and report export permissions, several consequences follow:

- The application receives extra information about Linh's permissions in other systems.
- Tokens become larger and harder to inspect.
- A misconfigured audience or API policy can combine with an over-privileged token to widen blast radius.
- Operations teams struggle to determine which permissions an application actually needs.

The goal is not to strip Linh's permissions in other applications. The goal is that tokens issued in `warehouse-web`'s context represent only the permissions suited to its duties.

## 3. Four Layers to Separate

```text
1. Permission assignment
   Which roles does the user or service account have?
       |
       v
2. Role scope restriction for client context
   Which roles are allowed into the token?
       |
       v
3. Protocol mappers and output type
   Into which claims and which token types are roles written?
       |
       v
4. Enforcement at the API
   Is the token valid and sufficiently authorized for this resource?
```

| Layer | Typical configuration or data | What it cannot replace |
|---|---|---|
| Permission assignment | Direct roles, groups, composites, service account roles | Does not automatically determine audience or protect endpoints |
| Role restriction | Full Scope Allowed, role scope mappings, effective client scopes | Does not automatically create roles for principals |
| Claim representation | Protocol mappers, flags to include in token types or corresponding outputs | Does not automatically prove profile data is a valid permission |
| Enforcement | Token verification, audience, roles, and resource conditions | Should not trust a token merely because JSON can be decoded |

A proper configuration must coordinate all four layers. Fixing an issue at the wrong layer may make symptoms disappear temporarily while leaving broad permissions or vulnerabilities along another path.

## 4. Full Scope Allowed When Enabled

When Full Scope Allowed is enabled for a client, the principal's effective role set is not restricted by that client's normal role scope mapping allowlist. This enables the user's roles to be placed into tokens when corresponding mappers apply.

This should not be phrased as "all roles of the realm are granted into the token." Only roles the principal actually holds effectively are the source of permissions, and output data still depends on mappers and the token type being issued.

Example:

```text
User has:
  orders-api: order-reader
  billing-api: invoice-approver

User does not have:
  billing-api: invoice-admin
```

Enabling Full Scope Allowed does not turn the user into `invoice-admin`. However, if an appropriate client role mapper applies, the token can carry both `order-reader` and `invoice-approver`, even though the application only needs the orders API.

### Do Not Rely on Default Values

A realm or client can be created via UI, templates, imports, or various provisioning tools. Check the client's actual Full Scope Allowed value rather than assuming it is always on or always off across every version or config template.

Clients cloned from a testing configuration can also retain unintended broad scope settings.

## 5. Full Scope Allowed When Disabled

When Full Scope Allowed is disabled, Keycloak uses effective role scope mappings to restrict roles allowed to be represented in the token-issuance context.

Scope can come from the client's own configuration and applicable client scopes, including default client scopes as well as optional client scopes requested and accepted per configuration.

Simple conceptual model:

```text
Effective roles of the principal
  intersected with
Roles allowed in scope of the client and client scopes
  -> eligible roles for mappers to put into the token
```

In this model, composite relationships must be properly expanded. This is a reasoning tool, not a full description of internal algorithms or every custom mapper; the deployed system's actual token output remains what must be verified.

### Per-Client Restriction Example

The user has:

```text
employee
orders-api: order-reader
billing-api: invoice-approver
reporting-api: report-exporter
```

`warehouse-web`'s role scope allows:

```text
employee
orders-api: order-reader
```

With Full Scope Allowed disabled and corresponding mappers, the desired token carries only `employee` and `orders-api:order-reader`. The other two permissions still exist on the user, but lie outside this token's scope.

### Both Conditions Must Hold Together

| Principal has role? | Scope allows role? | Conceptual result before mapper layer |
|---|---|---|
| Yes | Yes | Role eligible to be represented |
| Yes | No | Role excluded from this token's scope |
| No | Yes | Does not receive role merely because scope allows it |
| No | No | No role to represent |

An "eligible" role may still not appear if mappers do not apply or do not emit into the output type being inspected.

## 6. Role Scope Mapping Is Not Role Assignment

Suppose an administrator adds `billing-api:invoice-approver` to `warehouse-web`'s role scope.

That allows this role to be considered for inclusion in tokens of the corresponding context. It does not assign invoice approval permission to every user logging in through `warehouse-web`.

If Linh has that role, Linh's token can carry it. If Nam lacks that role, role scope mapping alone does not create the permission for Nam.

Similarly, removing the role scope mapping from `warehouse-web` does not remove the role from Linh. Linh can still receive tokens containing that role through another properly configured client.

Therefore:

- To revoke business permissions: address role mappings, groups, composites, or the corresponding grant source.
- To reduce permissions represented in one application's tokens: address role scopes and mappers of that client context.

Both tasks may need to be done together, but they do not replace each other.

## 7. How Do OAuth Scopes, Client Scopes, and Role Scopes Differ?

These terms all contain the word "scope" and are easily confused.

| Concept | Example | Meaning |
|---|---|---|
| OAuth/OIDC scope in request | `scope=openid profile orders-read` | Scope string requested by the client per protocol and server configuration |
| Keycloak client scope | Client scope `orders-read` | A configuration grouping mappers and role scope mappings |
| Role scope mapping | Allows `orders-api:order-reader` | Restricts which effective roles may appear in tokens |
| `scope` claim | `"scope": "openid profile orders-read"` | Scope representation in the token per configuration |
| Role claim | `resource_access.orders-api.roles` | List of roles emitted by mappers |

A client scope can contain protocol mappers, role scope mappings, or related settings. It is not merely a role under a different name.

### Default Client Scope

Default client scopes are applied by the client's default linkage without requiring the application to send that scope name in every request.

Whether the client scope's name appears in the `scope` claim also depends on related settings. Therefore, a word missing from the `scope` string is not enough to conclude that the mapper or role scope was not applied.

### Optional Client Scope

Optional client scopes are configured so they can apply when appropriately requested. For example, `orders-read` can permit representing `orders-api:order-reader` and add needed mappers.

An application sending `scope=orders-read` still does not automatically create the `order-reader` permission for someone lacking that role. Accepted scopes and how they apply still depend on client linkage and related policies.

Do not create a client scope named `super-admin` and assume only a few people know its name so others cannot request it. Scope names are not secrets, and sensitive permissions must be protected by proper assignments and policies.

## 8. Configuration Example for a Warehouse Application

Suppose:

```text
Realm: company
Client requesting token: warehouse-web
Target API: orders-api
Optional client scope: orders-read
```

Goals:

- Users with `order-reader` can obtain tokens to read orders.
- Tokens do not carry unrelated billing or reporting permissions.
- Users without `order-reader` cannot grant themselves permission by requesting the scope.

### Step 1: Create the Role on the Permission-Owning API

Create client role `order-reader` under `orders-api`. Assign the role to approved users or groups.

Do not assign that role by default to the entire realm merely to make token checks pass.

### Step 2: Define Scope for `warehouse-web`

Disable Full Scope Allowed on `warehouse-web`. Configure needed role scopes directly via the client's mechanism or via linked client scopes.

In the example design, client scope `orders-read` allows the role:

```text
orders-api: order-reader
```

Link `orders-read` to `warehouse-web` as optional if the application only needs this permission when actually calling the orders API. If every application session needs the same context, a default client scope may be more suitable.

### Step 3: Configure Mappers and Audience

Ensure client role mappers emit permitted roles into claims per the API's contract. Configure audience for `orders-api` using a mechanism appropriate for your architecture and deployed version.

Do not assume audience is guaranteed to be right merely because a role scope mapping exists. A mapper computing audience from client roles and a mapper adding a fixed audience behave differently; inspect actual tokens.

### Step 4: Request Tokens via the Appropriate Flow

The application sends the appropriate scope request in the chosen OIDC flow. For applications with users, use flows and protections suited to that client type, rather than changing grant types just to make grabbing test tokens easier.

Once complete, an illustrative token might contain:

```json
{
  "iss": "https://sso.example.internal/realms/company",
  "aud": ["orders-api"],
  "azp": "warehouse-web",
  "scope": "openid profile orders-read",
  "resource_access": {
    "orders-api": {
      "roles": ["order-reader"]
    }
  }
}
```

This is an illustrative structure. Other roles or claims may exist if configured and needed. The criterion is that the token meets the agreed minimal contract, not matching every byte of the example.

### Step 5: Test the Case Without the Role

A user lacking `order-reader` requests the same scope. The API must still deny order read operations when the required role and conditions are absent.

If that person can still read, check actual role sources, custom mappers, and API policies. Do not jump to concluding the scope "granted the permission" before analyzing other assignment paths.

## 9. Composite Roles and Scope Restriction

Suppose a user receives the composite:

```text
operations-staff
  -> orders-api: order-reader
  -> orders-api: order-editor
  -> reporting-api: report-reader
```

A client only needs to read orders. A minimally designed role scope can explicitly allow only `orders-api:order-reader`, even though the user receives that role via composite `operations-staff`.

This decouples the administrative bundle from the permission needed in the token:

```text
Permission bundle assigned to user:
  operations-staff

Token scope of application:
  orders-api: order-reader
```

### Be Careful When Allowing Overly Broad Parent Roles

If a role scope allows a large composite, aggregation relationships can pull in a broader role scope than expected. Later, when components are added to the composite, impact can also propagate to clients using it in their scope configuration.

Therefore, inspect composites in two places:

1. Composites creating effective permissions for principals.
2. Composites used inside role scope mappings.

A change in the role graph can affect both who holds permissions and which permissions are represented in tokens. Do not review only user assignments.

### Do Not Infer Upward from Child Roles

A principal holding child roles does not automatically hold the parent role. If an API checks the parent role while scope only includes child roles in the token, requests may be denied even though the granular permissions appear present.

Agree on whether the API checks specific capabilities or broad business roles, then configure mappers and scopes accordingly.

## 10. Service Accounts and Client Credentials

For a background service, the token principal is typically the service account configured for the client. The service account's permission set and the client's role scope remain two separate layers.

Example:

```text
Client: stock-sync-service
Service account has:
  orders-api: order-reader
  reporting-api: report-reader

Client scope allows only:
  orders-api: order-reader
```

With Full Scope Allowed disabled and corresponding mappers, the goal is for tokens to represent only `order-reader` of `orders-api`.

If you only add `order-reader` to role scope without granting the role to the service account, tokens do not automatically get that permission. If the service account has the role while scope disallows it, the role may not appear in tokens.

When investigating a denied service, check:

- Whether the token was issued for the right client and service account.
- Which effective roles the service account holds.
- The client's Full Scope Allowed and role scope mappings.
- Whether client scopes apply in the actual flow.
- Whether mappers and audience match the right API.

Do not solve it by enabling Full Scope Allowed on every client or granting broad admin roles to service accounts. Identify the exact permissions and scope the service needs.

## 11. Full Scope Allowed Does Not Filter All Sensitive Claims

Full Scope Allowed and role scope mappings belong to the role scoping mechanism. They are not a general-purpose filter for all data in a token.

A token can still contain:

- Group claims generated by group mappers.
- Profile attributes included by mappers.
- Fixed values emitted by hardcoded mappers.
- Custom claims provided by extensions or other sources.

If an application uses `groups` or an attribute such as `permissions` to grant access, control the corresponding mappers and data sources separately. Disabling Full Scope Allowed does not prove those claims are restricted.

### Custom Mappers Can Defeat Expectations

A mapper can produce a claim with a role-claim-like name without relying on the filtered role set in the way you assume. For example, a hardcoded configuration emitting `admin` into a permission claim is not safe merely because Full Scope Allowed is disabled.

Review data sources, write permissions on that data, and how mappers construct claims. The API contract must specify which claims are trusted and their meaning.

Do not let users edit their own profile attributes and then map those attributes into special permissions without an authoritative verification mechanism.

## 12. Role Restrictions Do Not Replace Audience and Resource Checks

A token with fewer roles can still be misused if the API fails to verify the intended recipient properly.

An API must check at minimum per protocol design:

```text
Token valid per trust source
AND issuer matches
AND token satisfies time and applicable policy conditions
AND audience matches the API
AND has permission to perform the action
AND is authorized to access the specific resource
```

`azp` identifies the client associated with requesting the token; do not use it as a substitute for checking `aud`.

In multi-tenant systems, `orders-api:order-reader` may only indicate the type of action permitted. The API still must check that the user or service has membership and data scope matching the order's tenant.

Full Scope Allowed does not turn a shared role into a tenant-scoped permission. Token configuration and resource policy must be designed together.

## 13. Inspecting Access Tokens, ID Tokens, and Other Outputs

A common mistake is inspecting an ID token and concluding the API will receive the same roles. Mappers can be configured differently for each output type.

- Access tokens are typically the object APIs use to make access decisions.
- ID tokens serve the OIDC client's authentication result per the protocol contract.
- UserInfo or other outputs have separate mapper configurations and uses.

Do not use an ID token as an access token merely because it contains roles. Nor should you put all business permissions into an ID token if the client does not need that data.

When verifying claim scope, note clearly:

```text
Token or output type: access token
Requesting client: warehouse-web
Principal: specific user or service account
Grant/flow: actual active flow
Client scopes: effective default and optional scopes
Role mappers: active mappers
```

Inspecting the right object prevents fixing role scopes for one token while observing a different token type.

## 14. Minimum Verification Matrix

Use two test accounts: A has `order-reader` plus permissions in other APIs; B lacks `order-reader`.

| Case | Configuration or request | Result to verify |
|---|---|---|
| Full Scope Allowed enabled | Corresponding standard role mappers apply | Observe effective roles represented, including unrelated permissions if config allows |
| Full Scope Allowed disabled | Scope allows only `order-reader` | Token carries only matching roles per mapper contract |
| A has role, scope disallows | Remove permission path for role from effective scopes | Role is no longer represented via that mechanism |
| B lacks role, scope allows | B requests `orders-read` | Does not automatically receive `order-reader` |
| Optional scope not requested | Only optional linkage exists | Do not assume it applies like a default scope |
| Role via composite | A receives `order-reader` indirectly | Check that scopes and mappers still reflect permissions as designed |
| Service account | Grant separate service role | Distinguish assigned roles from roles permitted in tokens |
| Group mapper enabled | Full Scope Allowed disabled | Group claim may still exist; check separate limits |
| Pre-change token | Use already-issued token | Do not assume old tokens change automatically |
| Token has role yet wrong audience | Call target API | API denies per verification contract |

Besides payloads, always verify API behavior. A token that looks right while the API reads the wrong namespace or skips tenant checks can still create authorization vulnerabilities.

## 15. Diagnostic Workflow When Roles Are Missing or Too Broad

### Missing Roles

Reasonable inspection order:

1. Right realm, user, or service account?
2. Is the role truly effective, including group and composite sources?
3. Are you using a fresh token or an old token?
4. Was the token issued for the right client and flow?
5. What state is Full Scope Allowed in?
6. Do direct role scope mappings and client scopes allow the role?
7. Was the optional client scope requested and applied?
8. Does the mapper emit the right role type into the right claim and output type?
9. Does the API read the right client role namespace?

Do not enable Full Scope Allowed immediately at the first step to "try making it work." That action can mask the cause of the missing role and make tokens broader than necessary.

### Overly Broad Roles

Check:

- Whether Full Scope Allowed is unexpectedly enabled.
- Whether a shared default client scope allows a composite or many unrelated roles.
- Which optional scopes were actually requested.
- Whether a scope composite recently had component roles added.
- Whether mappers emit permissions from sources outside the role mechanism being analyzed.
- Whether the token under observation was genuinely issued after the change.

Conclusions should trace the role's path from grant source through scope to claim, rather than merely noting "token contains too many permissions."

## 16. Deploying Changes Safely and Handling Old Tokens

Disabling Full Scope Allowed on a live client can cause needed roles to go missing if scope mappings are not yet configured. Prepare the minimal configuration before rolling out broadly.

A change plan might include:

1. Inventory which APIs the client actually calls and which roles each API needs.
2. Identify active mappers along with default and optional client scopes.
3. Build target role scope mappings in a test environment.
4. Test representative user roles and service accounts.
5. Verify unrelated permissions are excluded while needed permissions remain usable.
6. Apply configuration via operational workflow.
7. Monitor missing-permission errors, inspect fresh tokens, and call actual APIs.
8. Remove temporary settings once stability is confirmed.

### Already-Issued Tokens Are Not Rewritten

Changing Full Scope Allowed, role scopes, or mappers does not directly modify JWTs already sitting on clients. Old tokens can continue carrying broad permission claims until they expire or the system's revocation mechanism takes effect.

If handling a privilege exposure incident, the plan must consider sessions, refresh tokens, offline access if any, access token lifetimes, and how APIs validate tokens. Do not treat smaller new tokens as proof that all old tokens have been invalidated.

At the same time, restricting claims in one client does not revoke the principal's permissions in other clients. If the role assignment itself is wrong, fix the permission grant source as well.

## 17. Configuration Governance and Data Minimization

A client configuration should have concise documentation:

| Component | What to record |
|---|---|
| Full Scope Allowed | Target value and rationale |
| Called APIs | Permitted audiences |
| Role scope mappings | Base roles and composites if any |
| Client scopes | Default, optional, and who may modify them |
| Mappers | Data source, target claim, and output types |
| Verification | Allow cases, deny cases, users, and services |
| Revocation | Handling of old tokens on sensitive changes |

A shared client scope can be linked by many clients. Editing its role scopes or mappers can have broader impact than a single application. Inventory using clients before making changes.

Apply data minimization to both permissions and profiles. Tokens should not become complete replicas of every attribute and every permission of a person. Applications should receive only the data needed to perform authorized functions.

Do not commit real tokens to repositories or send them through public decoding tools. During testing, use appropriate test environments and test accounts, redacting sensitive data when storing evidence.

## 18. Common Mistakes

| Mistake | Reality and correction |
|---|---|
| Enabling Full Scope Allowed gives users every role | It opens the scope of effective roles allowed to be represented; it does not assign new roles |
| Disabling Full Scope Allowed revokes permissions | Roles may remain on the principal and be used via other clients |
| Adding a role to scope grants the permission | The principal must still hold the corresponding role |
| Scope in request is an arbitrary list of roles | Scopes are interpreted per configuration and protocol; they do not automatically become assignments |
| Only mappers are needed, not role scopes | When scope is restricted, roles must be within permitted scope to be represented via corresponding mechanisms |
| Full Scope Allowed filters every permission claim | Group claims, attributes, or custom mappers must be controlled separately |
| Having an API's role guarantees audience is right | Audience is an independent condition that must be checked |
| ID token has roles so APIs can use it | APIs require the appropriate token type and verification contract |
| Removing a role from scope strips claims from old tokens | Already-issued tokens keep their old payloads |
| Narrow role scope solves tenant isolation | APIs still must check membership and resources |

## 19. Self-Assessment Questions

1. Does Full Scope Allowed operate at the permission-assignment layer or the token role-restriction layer?
2. Does someone lacking `order-reader` receive the role merely by requesting a client scope that permits that role?
3. Why is removing a role from one client's scope not yet revoking the role from the user?
4. How do default client scopes and optional client scopes differ in how configuration is applied?
5. Why can a composite make role scope broader than expected after a component change?
6. Does disabling Full Scope Allowed guarantee the `groups` claim contains no sensitive data?
7. At which configuration layers must a service account be checked when its token lacks a role?
8. Why must an API check audience even if a token carries only one seemingly valid client role?
9. When changing configuration to reduce permission claims, what must be handled for already-issued tokens?

Full Scope Allowed is part of minimal token design. Identify the principal's effective permissions, limit scope appropriately for each client, configure mappers explicitly, and verify actual outputs. Thereafter, APIs still must verify tokens and enforce permissions by tenant, resource, and business rules.