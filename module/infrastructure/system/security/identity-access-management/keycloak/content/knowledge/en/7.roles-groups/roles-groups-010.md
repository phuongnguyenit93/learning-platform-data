# Inspecting a User's Effective Permissions

A user may have no directly assigned roles yet still receive permissions through groups, parent groups, and composite roles. Conversely, a user may hold a role in Keycloak while tokens for a specific client do not contain that role. Even when a token contains the role, an application can still deny access because the resource belongs to another tenant or does not satisfy business conditions.

Therefore, inspecting effective permissions must trace from **permission grant sources**, through **issued authentication evidence**, to **access decisions on a specific resource**. Looking only at one role-mapping screen or decoding a single token is insufficient to conclude what a user can do.

This lesson belongs to the **Roles and groups** chapter, guiding an explainable and verifiable inspection workflow in systems using Keycloak as a centralized identity platform. The content applies to OIDC, SAML, and applications across platforms, independent of the application's language or security framework.

## 1. Effective Permissions Must Be Placed in Context

The question `Does An have edit permission?` lacks information. A more complete question is:

> At the time of inspection, which client is An using, with which token or session, to edit which course, in which tenant, and in which business state?

At least three layers must be distinguished:

| Inspection layer | Question | Appropriate evidence |
|---|---|---|
| Effective roles in Keycloak | Which roles does the identity receive from grant relationships? | Direct role mappings, groups, inheritance, composites, provider data |
| Permissions represented for client | Which roles, scopes, or permissions does the current token or assertion carry? | Verified token, client scopes, mappers, audience, issuance timestamp |
| Decision at the resource | Given this request context, is the action allowed? | Decision policies and logs, resource data, actual request outcome |

All three layers must connect cleanly. Otherwise, an inspection might conclude permissions were revoked while the API still trusts an old token, or conclude permissions are missing while the application grants permissions from its own database.

## 2. Identify the Exact Identity Before Querying

### 2.1. Lock Down Environment, Realm, and Account Identifier

Before inspecting, record:

- Environment: production, staging, or lab.
- Realm and tenant relationship if any.
- User ID in the Admin API.
- Client initiating login or requesting tokens.
- Target API or Service Provider.
- Action and resource to inspect.
- Observation timestamp and request ID for log correlation.

Do not search solely by display name. Email or username can change, appear across multiple realms, or be reused after an old account is deleted.

### 2.2. Administrative Identifier and Subject Can Differ

In OIDC, applications typically link identities via the `(iss, sub)` pair. Do not assume `sub` always equals `user-id` in the Admin API: mapper or subject settings can produce a different representation for a client.

With SAML, inspect issuer, `NameID`, format, and mapping policy used by the Service Provider. Do not match accounts merely because an email attribute looks identical.

Example inspection record:

```text
Environment: staging
Realm: learning
Admin user-id: <confirmed-user-id>
OIDC issuer: https://sso.example.com/realms/learning
OIDC subject: <subject-observed-for-this-client>
Login client: editor-web
Target API: course-api
Action: edit course course-417
Resource tenant: company-a
```

Inspection must keep the same target subject from start to finish. Do not grab another person's token who happens to share the same permission group and treat it as evidence for the user under investigation.

## 3. Map All Role Sources

### 3.1. Direct Roles

These are roles assigned directly to the user. Preserve full namespaces:

```text
Realm role: employee
Client role: course-api:course.read
```

Two clients both having a role named `admin` does not mean the two roles are equivalent. Bare role names are insufficient for auditing.

### 3.2. Roles via Groups and Parent Groups

A user can belong to multiple groups. Roles granted by those groups and related parent groups can become effective roles for that user.

```text
/company
│   role: employee
└── /content-team
        role: course-api:course.edit
```

If An belongs to `/company/content-team`, inspect roles on both the subgroup and the parent group. Looking only at mappings on the user's profile can miss both sources.

### 3.3. Composite Roles

Composites expand one role into component roles:

```text
course-api:course.author
├── course-api:course.read
└── course-api:course.edit
```

If An receives `course.author`, include both `course.read` and `course.edit`. Multi-level nested composites must be expanded until no new roles appear.

When building analysis tooling, use a visited set to avoid repeated traversal and distinguish roles by scoped identifiers, not merely by name.

### 3.4. Defaults, Federation, and Sync

Default roles, default groups, and provisioning sources can create or maintain permission relationships. Trace them back to concrete existing mappings.

For federated accounts or IdP mappers, also check:

- Which source is authoritative for this relationship?
- When does sync or login update mappings again?
- Will a manual change be overwritten?
- Does a custom provider participate in permission computation?

A role that was just removed and then reappears may be caused by source synchronization, not by the delete operation failing to save.

## 4. Compute the Role Set While Retaining Provenance

For standard role-mapping models, you can reason as:

```text
D = direct roles of the user
G = roles from the user's groups and parent groups
R = expand_composites(D ∪ G)
```

`R` is the effective role set under that model. The formula does not describe all business permissions or every custom provider, but helps prevent missing common grant sources.

Computing only the final set is insufficient when revoking permissions. Also record provenance paths:

| Effective role | First grant path | Other grant paths |
|---|---|---|
| `employee` | Parent group `/company` | Possibly other mappings |
| `course.read` | Direct role | Composite from group `course-authors` |
| `course.edit` | Composite from group `course-authors` | None in example |
| `course.publish` | Group `course-publishers` | None in example |

If the direct role `course.read` is removed, the role remains through the composite. A report stating only `mapping deleted successfully` will fail to explain why An continues reading courses.

Conceptual logic for a provenance-tracing tool:

```text
roots = directUserRoles
      + rolesOfUserGroupsAndAncestors

queue = roots with provenance
visited = empty set

while queue is not empty:
    role, sourcePath = take(queue)
    recordProvenance(role, sourcePath)
    if role.id has not been expanded:
        mark role.id as expanded
        add composite children to queue with extended sourcePath
```

Tools should record multiple grant sources of the same role even when expanding a role's definition only once. A deduplicated result set helps count roles, whereas a provenance map enables explanation and revocation.

## 5. Inspecting via the Admin Console

Reference workflow:

1. Select the right realm and confirm the user by identifier.
2. Open the role mapping area to view assigned roles.
3. Use the inherited or effective roles view provided by your version.
4. Inspect group memberships and parent groups.
5. Open definitions of relevant composites when needed to explain sources.
6. Check realm roles and roles of each client.

Menu names, filters, and display layouts may differ across versions. Distinguish the direct role list from the expanded list; a role appearing in the effective list does not mean it was directly assigned.

Do not change configurations just to see what happens while investigating production. First collect current state and reproduce in a controlled environment if needed.

## 6. Inspecting via the Admin REST API

The following examples use placeholders and perform read-only queries. Real addresses must match actual hostname, context path, and realm. The calling identity must have read permissions suitable for the active administrative model.

### 6.1. Read User and Role Mappings

```http
GET /admin/realms/{realm}/users/{user-id} HTTP/1.1
Host: sso.example.com
Authorization: Bearer <management-access-token>
Accept: application/json
```

```http
GET /admin/realms/{realm}/users/{user-id}/role-mappings HTTP/1.1
Host: sso.example.com
Authorization: Bearer <management-access-token>
Accept: application/json
```

The mappings endpoint helps inspect the role assignments it returns. Do not treat a direct-mappings list as a complete enumeration of all roles received via groups and composites.

### 6.2. Read Effective Realm Roles

```http
GET /admin/realms/{realm}/users/{user-id}/role-mappings/realm/composite HTTP/1.1
Host: sso.example.com
Authorization: Bearer <management-access-token>
Accept: application/json
```

`composite`-style endpoints serve to inspect the effective role set considering composite expansion. When explaining why a role appears, you still must cross-reference direct assignments and groups, because the resulting set does not replace a provenance diagram.

### 6.3. Read Effective Client Roles

First determine the client's internal identifier:

```http
GET /admin/realms/{realm}/clients?clientId=course-api HTTP/1.1
Host: sso.example.com
Authorization: Bearer <management-access-token>
Accept: application/json
```

After confirming the result, use the client's internal `id` at `{client-uuid}`:

```http
GET /admin/realms/{realm}/users/{user-id}/role-mappings/clients/{client-uuid}/composite HTTP/1.1
Host: sso.example.com
Authorization: Bearer <management-access-token>
Accept: application/json
```

Do not substitute the string `course-api` for `{client-uuid}` if the endpoint requires the internal identifier. Nor should you use a client ID taken from another realm or environment.

### 6.4. Read Group Memberships

```http
GET /admin/realms/{realm}/users/{user-id}/groups HTTP/1.1
Host: sso.example.com
Authorization: Bearer <management-access-token>
Accept: application/json
```

When the system has many results, inspection tooling must handle pagination per the running version's API. Then trace parent groups and related role mappings via the UI or appropriate endpoints.

### 6.5. Interpret Errors Properly

- `401` indicates the request was not validly authenticated.
- `403` indicates the administrative identity is not permitted to perform the corresponding operation.
- `404` must be checked against realm, identifiers, and path, not assumed to mean the user lacks permissions.
- An empty list from an endpoint only answers the specific scope that endpoint represents.

Do not elevate inspection tooling to full administrator merely because one read permission is missing. Identify the right observation scope needed and assign permissions according to the deployment's governance model.

## 7. Inspecting Permissions Actually Appearing in Tokens

### 7.1. Use the Right Client, User, and Timestamp

After confirming effective roles in Keycloak, issue a token using the real flow of the client experiencing the issue. Record the issuance timestamp to distinguish tokens before and after a change.

A signed token is not automatically updated when role mappings or client scopes change. Using an old token to test a new configuration can produce false conclusions in both directions.

### 7.2. Decoding Is Not Verification

Reading a JWT payload only tells you what the token string contains. Before trusting data, the consumer must verify the signature and appropriate conditions such as:

- Does the issuer match the trusted system?
- Does the audience include the target API?
- Is the token within its validity window?
- Is the token type appropriate for calling the resource?
- Do algorithms and verification keys follow trusted configuration?

Do not use an ID token instead of an access token to call an API merely because the ID token has readable user info. Do not send real tokens to public decoding tools during diagnosis.

### 7.3. Read the Right Role Namespace

A common OIDC structure, when mappers are configured accordingly:

```json
{
  "iss": "https://sso.example.com/realms/learning",
  "sub": "opaque-user-subject",
  "azp": "editor-web",
  "aud": "course-api",
  "realm_access": {
    "roles": ["employee"]
  },
  "resource_access": {
    "course-api": {
      "roles": ["course.read", "course.edit"]
    }
  }
}
```

This is an illustrative claim snippet, not a complete JWT or mandatory structure for every realm. Under this contract, `course.edit` must be looked up in `resource_access.course-api.roles`, not searched arbitrarily anywhere as a string.

Initiating client `editor-web`, audience `course-api`, and role namespace `course-api` have distinct meanings. The same role on a user can be emitted for one client yet excluded from another client's token.

### 7.4. Inspect Scope and Mappers

If a role is effective yet absent from the token, check:

1. `Full Scope Allowed` and role scope mappings of the client.
2. Dedicated scope and shared client scopes.
3. Default scopes and optional scopes actually applied in the request.
4. Role conditions for a scope to be used, if any.
5. Protocol mappers and which token type the mapper emits data into.
6. Custom or hardcoded mappers affecting claims.

A client being permitted to receive a role does not automatically grant that role to users. Conversely, a user holding a role does not force every client to receive it.

### 7.5. With SAML

Verify the assertion is issued for the right Service Provider, right user, and right timestamp. Verify signature, issuer, audience, timestamps, and conditions per the system's SAML configuration.

Roles can be mapped into attributes with custom names and formats. Do not apply OIDC claim paths such as `resource_access` to a SAML assertion if the actual contract does not use that representation.

## 8. Inspecting Decisions at the Resource

Having the `course.edit` role does not fully answer which courses An is allowed to edit.

Example policy:

```text
Allow editing course if:
- token is valid for course-api;
- user has course.edit;
- user belongs to the tenant owning the course;
- resource is in a state allowing edits;
- additional authentication conditions are met if this is a sensitive operation.
```

If the course belongs to tenant B while An only participates in tenant A, the API must deny even though the functional role matches.

### 8.1. Permission Sources May Lie Outside Keycloak Roles

Applications may also use:

- Ownership relationships in a database.
- Project or organization membership lists.
- Policies based on transaction state.
- Authentication level or authentication recency.
- A dedicated policy decision service.

Inventory these sources. If an application grants permissions from a separate table, removing a role in Keycloak is not necessarily sufficient to revoke all access capabilities.

### 8.2. When Using Keycloak Authorization Services

If a resource server is configured to use Authorization Services, decisions can combine resources, scopes, and configured policies. The policy evaluation tool provided by your version can help explain a scenario.

However, simulated evaluation must use the exact user, resource, scope, and context. Simulation results do not prove every real request uses the same inputs or the same enforcement mechanism.

If a token contains permissions, such as in an `authorization.permissions` structure under a deployed flow, verify those permissions against the right resource and scope. Do not flatten every permission into a generic role, and do not assume every Keycloak token is a token with permissions of this kind.

### 8.3. Introspection Is Not a Complete Answer About Permissions

An `active: true` result from introspection does not mean permission to edit every resource. It is data about token state according to the corresponding endpoint and configuration; the application still must check audience, permissions, and required context.

If introspection caches or permission-decision caches exist, cache TTLs also affect the freshness of check results.

## 9. Investigation Workflow When a User Is Denied

Example: An should be able to edit a course yet receives `403`.

### Step 1: Reproduce the Exact Request

Use the exact client, user, and resource. Record the correlation ID to match logs. Do not call an arbitrary endpoint and extrapolate to the entire application.

### Step 2: Identify the Denial Point

Check whether the request was denied at the gateway, API, token validator, or business policy. HTTP status codes are useful signals but insufficient to determine cause; some systems intentionally return different status codes to limit resource information disclosure.

### Step 3: Check Effective Roles

If `course.edit` is missing, trace mappings, groups, composites, and provisioning sources. Determine whether the missing permission is a misconfiguration or the user genuinely has not been approved.

### Step 4: Inspect the Token

If the effective role exists, check scopes and mappers. Inspect a fresh token and claim locations. Check issuer, audience, expiration, and token type.

### Step 5: Check Resource Conditions

If the token is right, check tenant, owner, course state, and additional policies. Do not broaden roles to bypass a resource condition that is working as designed.

### Step 6: Fix the Right Layer and Retest

After changing, test an allowed operation and an operation that must remain blocked. If you test only the success case, you may have fixed the error by granting overly broad permissions.

## 10. Investigation Workflow When a User Is Unexpectedly Allowed

Example: the direct role `course.publish` was removed, yet An can still publish.

Check along the branches:

```text
Does An still have the effective role?
├── Yes → trace remaining grant paths: groups, parents, composites, defaults, sync
└── No
    ├── Does an old token still have the role?
    ├── Is the application using cached or stale permission sessions?
    ├── Does another permission source still allow it?
    ├── Is the API checking the wrong claim or wrong audience?
    └── Is there a code path bypassing permission checks?
```

Adding a role named `deny-publish` does not automatically negate `course.publish` in a standard additive role-mapping model. If conditional denial is needed, there must be a policy actually enforced.

If revocation is urgent, handle active access per system design, including sessions, refresh tokens, old access tokens, and application caches. Do not wait for a complete mapping audit before taking access-blocking steps authorized by incident response procedures.

## 11. Comparing Before and After Changes

Keep a minimal snapshot to support inspection requirements:

```text
Target identifier and client context
Effective roles before change
Sources of relevant roles
Change performed
Effective roles after change
Claims from token issued after change
Results of allowed and denied requests
Timestamp and correlation ID
```

There is no need to store full tokens or full personal profiles in records to prove a role changed. You can record selective data, timestamps, and log references in a protected system.

For parent-group or composite changes, a single-user snapshot may not suffice. Assess affected members and clients, test representative accounts, and have a way to detect unintended drift.

## 12. Sessions, Caches, and Multi-Node Environments

In distributed systems, multiple states update on different timelines:

- Role and group data in the identity store.
- Data from federated providers or external sync.
- Caches within IAM components.
- Tokens held on clients.
- Cookies and permissions cached inside applications.
- Decision caches at gateways or authorization services.

When testing behind a load balancer, use the access path real users use. If results vary across requests under identical conditions, investigate handling nodes, caches, token timestamps, and configuration versions before blaming roles.

Re-reading permissions in Keycloak does not rewrite old tokens. Logging out also does not guarantee every API performing local JWT verification will reject unexpired access tokens. Required revocation strength must be designed and verified per resource requirements.

Do not edit the Keycloak database directly to make test results match expectations. Doing so can bypass provider logic, caches, and supported governance mechanisms.

## 13. Inspecting Service Accounts

In machine-to-machine flows, the active principal may be a client's service account rather than an end user.

Confirm:

1. Whether the token was actually issued via client credentials or another flow.
2. Which service account corresponds to that client.
3. Effective roles assigned to the service account.
4. Role scope mappings and mappers of the client.
5. Audience and access conditions at the API.

A human admin account having permission to call an API does not prove the service account also has that permission. Conversely, a machine token having permission to act is not proof that an end user was granted or approved the same action.

## 14. Practical Test Matrix

A test suite should include both allow and deny cases, while covering multiple grant paths.

| Case | What to prove |
|---|---|
| User has only direct role | Grant source and claims match design |
| No direct role yet received via group | Effective permission is still recognized |
| Received role from parent group | Impact of group structure is not missed |
| Received role via nested composite | Role set is fully expanded |
| Same role granted via two paths | Removing one path does not remove the role |
| User has role yet client restricts scope | Token is intentionally narrower than full role set |
| Client allows receiving role yet user lacks it | Does not automatically create permissions |
| Token has role yet wrong audience | API rejects |
| New token lacks role, old token keeps role | Access behavior matches lifetime and revocation policy |
| Functional role matches yet wrong tenant | API protects data scope properly |
| External source sync runs again | Permission does not reappear outside approved decisions |
| Service account has different role set than user | Inspect the exact principal of the request |
| Account restricted while issued tokens remain | Verify actual effect per revocation design |
| Policy evaluation differs from real request | Detect input or enforcement-point differences |

An exercise can use one test realm, two login clients, and one API client. Create three users: one receiving roles directly, one via group/composite, and one without roles. Issue tokens for each client, compare results, and try the same action on both allowed resources and resources belonging to another tenant.

Then remove one grant path, issue a fresh token, and retry the old token in a controlled environment. The goal is observing the difference between current identity data, issued token contents, and application decisions.

## 15. Output of a Good Inspection

An effective-permissions inspection should be able to explain:

- Which principal and context were inspected.
- Where relevant roles or permissions came from.
- Which permissions are carried in the current token and why.
- Based on which conditions the resource allowed or denied access.
- Which stale states or caches still exert influence.
- Which changes must be made if results fail to meet requirements.

Do not conclude `user is editor` and treat all actions as verified. An operationally valuable conclusion must be anchored to scoped roles, client, token, resource, and timestamp. Only when those pieces of evidence align can IAM and application teams confirm permissions were properly granted or properly revoked.