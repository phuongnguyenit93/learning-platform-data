# Realm Roles vs. Client Roles

Keycloak supports two places for defining roles: at the realm level and at the client level. The main difference lies in the naming scope and where the meaning of the role is managed. Realm roles are defined within the realm; client roles belong to a specific client within that realm.

Both can represent permissions or business roles, can be assigned to users directly or indirectly, and can be included in tokens based on configuration. Choosing the right role type helps avoid ambiguous permission names, reduces coupling between applications, and clarifies which application is responsible for interpreting the permission.

## 1. Lesson Objectives

After this lesson, you will be able to:

- Explain the scope of realm roles and client roles without equating scope with execution permissions.
- Read common role claims in a Keycloak access token.
- Choose the appropriate role type for shared permissions and application-specific permissions.
- Distinguish between roles assigned to a principal, roles included in a token, and permissions actually allowed by an API.
- Identify pitfalls related to audience, client scopes, service accounts, and multi-tenant systems.

The examples use OIDC to illustrate tokens and APIs, but the division between realm roles and client roles is Keycloak's role model. If integrating with SAML, role data is transmitted via mappers and assertions according to the corresponding configuration, not through the JWT structure illustrated in this lesson.

## 2. Where Do Realms, Clients, and Roles Live?

Suppose an organization has a realm named `company`, which contains three clients:

- `employee-portal`: the employee portal application.
- `orders-api`: the order management API.
- `billing-api`: the invoice management API.

The realm is the management boundary for identities and security configurations of this set of applications. A client represents an application or protocol participant according to the deployment design; for example, a web application requiring login or an API modeled to manage permissions and audience.

Roles can be defined as follows:

```text
realm: company
|
+-- realm roles
|   +-- employee
|   +-- external-contractor
|   +-- finance-supervisor
|
+-- client: employee-portal
|   +-- client roles
|       +-- profile-editor
|       +-- announcement-publisher
|
+-- client: orders-api
|   +-- client roles
|       +-- order-reader
|       +-- order-editor
|
+-- client: billing-api
    +-- client roles
        +-- invoice-reader
        +-- invoice-approver
```

`employee` has an identity belonging to the role scope of the `company` realm. `order-reader` belongs to the scope of the `orders-api` client. Two different clients can both have a role named `reader` and they are still two distinct roles.

If both `orders-api` and `billing-api` have a role named `admin`, storing or checking only the string `admin` loses critical information: administering which application? With client roles, the full identity must include the client that owns the role.

Another realm can also define a realm role named `employee`. Two realm roles with the same name in two different realms are not a single shared role object.

## 3. Direct Comparison Table

| Criterion | Realm role | Client role |
|---|---|---|
| Where defined | Within the realm | Within a client belonging to the realm |
| Naming scope | Distinguished by realm and role name | Distinguished by realm, client, and role name |
| Typical meaning | A role or classification with shared meaning across multiple applications | A permission or role belonging to the business domain of one application/API |
| Can be assigned to users | Yes | Yes |
| Can be assigned via groups | Yes | Yes |
| Can participate in composite roles | Yes, according to configuration | Yes, according to configuration |
| Common claim location in OIDC tokens | `realm_access.roles` | `resource_access.<client-id>.roles` |
| Automatically grants permissions in every application? | No | No |
| Automatically protects API endpoints? | No | No |
| Who must interpret the permission | The application or policy enforcement layer | The application or policy enforcement layer |
| Governance focus | Avoid turning shared roles into an unmanageable collection of application permissions | Avoid creating too many roles with overlapping meanings and integrating the wrong namespace |

These claim locations are common structures when using Keycloak's corresponding role mappers. Mappers, client scopes, and token issuance configurations can cause a token to have a different structure. Do not treat a token example as an immutable default contract for every realm.

## 4. Realm Roles: Shared in Meaning, Not Automatically Shared in Permissions

Realm roles are suitable when a concept has the same meaning across multiple applications and needs to be managed at the realm level.

Examples:

- `employee`: a person with a confirmed employment relationship.
- `external-contractor`: an external collaborator outside the organization.
- `finance-supervisor`: an organizational role used across multiple financial applications.

A user having the realm role `employee` does not automatically gain permission to read orders, approve invoices, or administer the employee portal. Each application must have specific rules about what it accepts this role to do.

A policy example might look like this:

```text
employee-portal:
  employee -> allowed to view announcements for employees

orders-api:
  employee -> not sufficient to view orders
  order-reader of orders-api -> has permission to read orders within data scope

billing-api:
  employee -> not sufficient to approve invoices
  invoice-approver of billing-api -> has permission to approve according to business policy
```

The phrase "realm roles apply to the entire realm" should be understood to mean the role is defined and can be referenced at the realm level. It is neither a realm-wide administrative permission nor does it automatically become a permission in every client.

### When a Realm Role Is a Reasonable Choice

Choose a realm role when:

1. The concept has a unified definition across the participating applications.
2. There is a clear owner for granting and revoking the role.
3. Multiple applications genuinely need to share that concept.
4. Changes to the role's meaning are coordinated among the consuming parties.

Do not create realm roles `orders-read`, `orders-write`, `billing-read`, `billing-approve` merely because selecting the realm role menu is more convenient. That approach can still work, but it puts the entire catalog of application-specific permissions for multiple apps into a single namespace and increases governance dependencies.

### Not Every Shared Attribute Should Be a Role

Data such as employee ID, department name, or country does not naturally become a role just because multiple applications need to read it. If it is data describing a user, a profile attribute may be more suitable; if it is a set of people that needs to be managed together, a group may be useful.

A role should represent a meaningful concept in an authorization decision. Avoid creating a role for each data value just to carry that data in a token.

## 5. Client Roles: Permissions Belonging to an Application or API

Client roles are suitable for permissions that an application has the authority to define and change according to its business needs.

For `orders-api`:

| Client role | Example meaning |
|---|---|
| `order-reader` | Permitted to perform order read operations within the granted scope |
| `order-editor` | Permitted to modify order fields allowed by policy |
| `order-canceller` | Permitted to request order cancellation under business conditions |

For `billing-api`:

| Client role | Example meaning |
|---|---|
| `invoice-reader` | Permitted to read invoices within the granted scope |
| `invoice-approver` | Permitted to perform the invoice approval step |

Separating client roles makes it clear that `order-editor` is part of the authorization contract of `orders-api`. The API development team can change how business checks work without having to redefine a shared realm role for every application.

### Client Roles Are Not Automatically the Client's Own Roles

The name "client role" easily creates a misconception: whichever client owns the role automatically has that permission. In reality, this is simply where the role is defined. The role still must be assigned to the appropriate principal.

The principal can be:

- An interactively logged-in user.
- A user receiving the role through a group or composite role.
- The service account of a client configured to call a service.

Defining `invoice-reader` under `billing-api` does not automatically grant this permission to `employee-portal` or to everyone logging into `billing-api`.

A background application calling via client credentials has a set of permissions attached to its service account according to configuration. A client successfully authenticating proves the client's identity in the protocol; it does not automatically prove it is allowed to read all invoices.

## 6. Assigned Roles, Roles in Tokens, and Actual Permissions

These three concepts are related but not identical.

```text
Effective roles for the principal
    |
    | filtered by client scope configuration and token request
    v
Roles allowed to be included in the token
    |
    | protocol mappers and token type configuration
    v
Claims received by the application
    |
    | token verification + application policy + resource data
    v
Allow or deny decision
```

### 6.1. Effective Roles for the Principal

The set of effective roles can come from:

- Direct assignment to the user.
- Groups the user belongs to and related inheritance relationships.
- Composite roles containing other roles.
- Mapping mechanisms configured when federating identity sources or directories.

If you only look at the direct assignment list, you may miss permissions received through groups or composites.

### 6.2. Roles Included in the Token

A user having a role does not guarantee that role will appear in every token issued for every client. Factors to check include:

- Role scope mappings of the client or effective client scopes.
- The client's Full Scope Allowed configuration.
- Default, optional, and requested client scopes.
- Which claim the protocol mapper places realm roles or client roles into.
- Whether the mapper is enabled for access tokens, ID tokens, or the output type being inspected.

When Full Scope Allowed is enabled, the role scope can be broader than necessary. When disabled, appropriate role scopes must be configured to allow only the roles that need to be included in the token. In either mode, mappers and token types still determine where the actual data appears.

A role scope mapping does not by itself grant a role to a user. It participates in determining which roles are allowed to be represented in the token; the principal still needs to hold the corresponding effective role.

### 6.3. Permissions Enforced at the Application

A token containing `invoice-approver` does not automatically protect any HTTP route. The API must verify the token, read the right claim, and apply the corresponding policy.

Even when the role is valid, approving an invoice may also require:

- The user belongs to the same tenant as the invoice.
- The invoice amount does not exceed the assigned limit.
- The approver is not the invoice creator.
- The invoice is in a state that allows approval.

A role is one input to an authorization decision, not a replacement for all business rules.

## 7. Reading Realm Roles and Client Roles in an Access Token

An illustrative access token payload might look like this:

```json
{
  "iss": "https://sso.example.internal/realms/company",
  "sub": "user-8f42",
  "aud": ["orders-api"],
  "azp": "employee-portal",
  "exp": 1806568200,
  "scope": "openid profile",
  "realm_access": {
    "roles": ["employee"]
  },
  "resource_access": {
    "orders-api": {
      "roles": ["order-reader"]
    }
  }
}
```

This is illustrative data for reading the structure, not a token that can be used to call an API.

### Interpreting Each Part

- `realm_access.roles` contains the realm role `employee` according to the mapper being used.
- `resource_access.orders-api.roles` contains the client role `order-reader` of `orders-api`.
- `aud` describes the intended recipient of the token; here it is `orders-api`.
- `azp` indicates the client associated with requesting the token in the token context; here it is `employee-portal`.
- `scope` is the protocol scope claim per configuration, not the list of all roles of the user.

The application must check the exact namespace. `resource_access.orders-api.roles` and `resource_access.billing-api.roles` have different meanings, even if both arrays contain the same string `reader`.

If an API uses a custom mapper that places roles into a different claim, the application must read according to that contract. Do not try reading every claim in turn and grant access as soon as a seemingly matching string is found.

### Missing Claims Do Not Mean Default Permission

If the token does not contain `resource_access.orders-api`, the API must treat it as lacking the required role under the applicable contract. Do not take roles from another client to compensate or treat a missing claim as a case of "internal user should be allowed."

During an investigation step, a missing claim may be due to an unassigned role, a scope not allowing it, a mapper not emitting the claim into that token type, or using a token issued before a configuration change. These causes need to be checked at the source.

## 8. Audience and Role Are Two Separate Checks

A serious mistake is checking only that a token has a valid signature and the required role, without checking whether the token was issued for this API.

For example, a token intended for `employee-portal` might contain role data due to an overly broad scope configuration. If `orders-api` merely looks for the string `order-reader` and allows access, the API may accept a token not intended for it.

Conversely, having `orders-api` in `aud` does not automatically grant permission to read orders. It identifies the intended recipient; the API still needs to check specific permissions.

A general sequence:

```text
1. Verify the token using the configured trust mechanism.
2. Check the issuer and required time conditions.
3. Check that the audience allows orders-api to accept this token.
4. Read client roles in the orders-api namespace.
5. Require order-reader for order read operations.
6. Check tenant, ownership, and per-resource conditions.
```

Do not use `azp` as a substitute for checking `aud`. Knowing which application requested the token is different information from knowing which API is permitted to accept the token.

In Keycloak, how audiences are added depends on configured mappers and client scopes. Creating or assigning a client role should not be taken as proof that the token definitely has the expected audience. Inspect the actual token for each flow.

## 9. Choosing a Role Type by Asking Who Owns the Meaning

Instead of asking "does this role have many users?", ask "who owns the definition and which applications are affected when it changes?".

| Need | Reasonable starting choice | Reason |
|---|---|---|
| Identify people belonging to the employee workforce across multiple applications | Realm role `employee`, if this is a shared authorization condition | Has consistent meaning across multiple applications |
| Allow editing orders | Client role of `orders-api` | Permission belongs to the order API's business domain |
| Allow approving invoices | Client role of `billing-api` | Rules change per the billing application |
| Group users by accounting department | Group, then attach appropriate roles | This is a membership management and set-based assignment need |
| Store employee ID | Write-protected profile attribute | Business identifier data, not a permission itself |
| Record tenant membership | Explicitly designed membership model | A single shared role is insufficient to represent tenant scope |
| Grant Keycloak administrative permissions | Built-in admin roles and appropriate delegation mechanisms | Distinct from a business role that happens to share the name `admin` |

This is design guidance, not a ban on using realm roles for application permissions. A small system might deliberately manage permissions at the realm level if there is a clear reason. What matters is accepting the consequences regarding naming scope, administrative permissions, and inter-application dependencies.

### Signs You Should Move to Client Roles

- Realm role names constantly need application prefixes to avoid collisions.
- Each application team wants to change its role catalog independently.
- A role with the same name is being interpreted differently by two applications.
- Clients receive too many unrelated roles in their tokens.
- Operators have difficulty knowing who is responsible for approving the grant of a role.

### Signs a Realm Role May Be Appropriate

- Multiple applications have agreed on a single shared concept.
- Granting and revoking authority is owned at the organizational level.
- Role changes need to be applied consistently across multiple applications.
- The shared role catalog is small enough and has documented semantics.

## 10. Combining Both Role Types with Groups and Composites

You do not need to choose a single type for the entire realm. A design often includes realm roles, client roles, and groups, with each component solving a distinct problem.

Example:

```text
Group: /departments/finance
  realm role:
    employee
  client roles:
    billing-api: invoice-reader

Group: /departments/finance/approvers
  client role:
    billing-api: invoice-approver
```

Groups manage who belongs to which set. Roles describe the permissions or responsibilities granted to that set. Group membership management policies must be protected because changing membership can be equivalent to granting permissions.

### Composite Roles

A composite role can bundle roles into a package. For example, the realm role `finance-supervisor` is designed to contain:

```text
finance-supervisor
  -> billing-api: invoice-approver
  -> reporting-api: finance-report-reader
```

When assigned the composite, the principal can receive effective permissions from the component roles. Which roles appear in a token still depends on the scopes and mappers of the token issuance flow.

This composite is convenient for administration, but it creates coupling: adding a component role can expand permissions for everyone holding `finance-supervisor`. Therefore, impact must be reviewed before changing composite membership.

Do not use a composite simply to hide a set of permissions that has no clear owner. Approvers of the composite role need to understand the significant permissions it brings along.

### Be Careful When Revoking

Removing a directly assigned role does not necessarily revoke the permission if the user still receives the same role through a group or composite. When investigating permissions, you must inspect the effective role set and the grant sources of each role.

## 11. UI-Independent Configuration and Verification Steps

Menu names and locations in the Admin Console may change between versions. The workflow below focuses on the configuration outcomes to achieve.

### Step 1: Define the Permission Contract

Create a list:

| Permission or role | Where defined | Owner | Where checked |
|---|---|---|---|
| `employee` | Realm `company` | Organizational identity governance | Employee portal and apps that need it |
| `order-reader` | Client `orders-api` | Order business team | Orders API |
| `invoice-approver` | Client `billing-api` | Billing business team | Billing API |

Documentation should describe the allowed actions and data scope, rather than just listing role names.

### Step 2: Create Roles in the Right Place

In the target realm, create `employee` under the realm roles section. In the `orders-api` client, create `order-reader` under the client's roles section. In `billing-api`, create `invoice-approver` similarly.

If using the Admin REST API, do not confuse the displayed client ID with the client's internal identifier. Some management endpoints take the client's internal UUID; in the `resource_access` claim, the key is typically the client ID according to mapper configuration. Use the right identifier type in each place.

### Step 3: Assign Permissions to a Test Principal

Create a test user and assign:

```text
realm role: employee
client role of orders-api: order-reader
```

Do not assign `invoice-approver` so you can test a denied case. If using groups, note clearly which group each role comes from.

### Step 4: Configure Token Scope

For the client requesting tokens:

- Select the required client scopes.
- Configure appropriate role scope mappings.
- Configure mappers to place realm roles and client roles into the agreed claims.
- Configure the audience for the target API using the appropriate mechanism.
- Check the token type configuration that the API will receive.

The goal is for the token to carry just the data needed for the receiving API. There is no need to put every role of every application into the token merely for testing convenience.

### Step 5: Obtain a New Token and Inspect It

Use the appropriate authentication flow for the client and inspect the payload of the new access token in a test environment. Do not share real tokens through public decoding tools.

Verify at least:

```text
issuer matches the realm?
audience includes the target API?
realm_access contains allowed shared roles?
resource_access contains roles of the right client?
ungranted roles are absent?
token was issued after the configuration change?
```

Decoding the payload only helps observe its contents. The application must still verify the token with the trust mechanism before using claims to make decisions.

### Step 6: Test the Actual API

Have the user call:

- An order read endpoint: allowed when data conditions are satisfied.
- An order edit endpoint: denied if holding only `order-reader`.
- An invoice approval endpoint: denied without the appropriate role and audience.

Specific responses follow the API contract; unauthenticated cases and authenticated-but-unauthorized cases must be clearly distinguished in the design.

## 12. Example API Check Policy

The pseudocode below expresses requirements and is not tied to any programming language or library:

```text
function mayReadOrder(request, order):
    token = verifyAccessToken(
        request.bearerToken,
        trustedIssuer = COMPANY_ISSUER,
        expectedAudience = "orders-api"
    )

    if token is invalid:
        return DENY

    roles = token.resource_access["orders-api"].roles or emptySet

    if "order-reader" not in roles:
        return DENY

    if not membershipService.isMember(token.subject, order.tenantId):
        return DENY

    return ALLOW
```

The `verifyAccessToken` function here represents all checks required by the system's configuration and protocol, not just JSON decoding.

Do not replace checking `orders-api` by scanning all of `resource_access` for `order-reader`. One client must not be able to dictate policy for another API simply by having a role with the same name.

If an endpoint accepts both realm roles and client roles along different authorization paths, express the condition explicitly and deliberately. Do not use vague rules such as "if the user has any role, grant access."

## 13. Realm Roles and Client Roles in Multi-Tenant Systems

Suppose one realm serves tenant A and tenant B. A user has the client role `invoice-approver` of `billing-api` and is only an approver for tenant A.

That role indicates the type of action allowed, but by itself does not indicate which tenant. If the API only checks the role and allows approving any invoice, the user could perform cross-tenant access.

A complete decision needs at least:

```text
has permission to perform the action
AND has an approved relationship with the resource's tenant
AND satisfies business conditions of the resource
```

You can design tenants using separate realms, supported organization models, groups, claims, or a membership service, depending on architecture. In all cases, you must determine the authoritative source and write permissions for membership.

Do not allow users to edit their own `tenantId` attribute and then use it directly to confirm access. Changing the role type from realm to client does not by itself fix this data-scope vulnerability.

## 14. Revocation, Renaming, and Role Type Migration

### Role Revocation Has Latency in Already-Issued Tokens

When a role is removed from a user, new tokens can reflect the new permission set according to configuration. Old access tokens still carry the claims that were issued and may continue to be accepted by APIs until they expire or a revocation mechanism takes effect.

Therefore, sensitive role changes require considering token lifetimes, sessions, how APIs validate tokens, and requirements to terminate or refresh sessions. Do not assess revocation solely by looking at the current role list in the Admin Console.

### Renaming a Role Is a Contract Change

If an API checks `order-reader`, renaming it to `orders.read` without coordination can cause legitimate users to be denied. Conversely, allowing too many equivalent names simultaneously for a long period makes policies hard to manage.

A rename or migration from a realm role to a client role needs a plan:

1. Inventory applications, groups, composites, mappers, and provisioning workflows referencing the role.
2. Create the target role and required token configuration.
3. Roll out a time-bound transition policy if needed.
4. Migrate role assignments and test both allow and deny cases.
5. Wait for old tokens to expire or be handled according to plan.
6. Remove the transition path and old role after confirming no dependencies remain.

Do not treat two roles with the same name in different scopes as an automatic migration. Applications and provisioning tools must be updated to understand the new role identity correctly.

## 15. Misconceptions to Avoid

| Misconception | Reality |
|---|---|
| Realm roles are always stronger than client roles | Permission level depends on application policy and role meaning |
| Client roles are only for client credentials | Interactively logged-in users can also be assigned client roles |
| A role named `admin` automatically grants Keycloak administration | Only administrative roles and mechanisms enforced by Keycloak have corresponding administrative effect |
| Having an API's role guarantees the token has that API's audience | Audience depends on configuration; it must be checked separately |
| Role scope mapping grants a role to a user | It restricts which roles can be represented in a token; granting the role is a separate step |
| OAuth `scope` always contains every role | Scopes and roles are different concepts, related according to configuration |
| Creating a role means the endpoint is already protected | The API or policy enforcement layer must still check permissions |
| Removing a direct role guarantees permission is lost | The role may still be inherited via groups or composites |
| A validly signed token can be used with any API | You must also verify issuer, audience, and applicable usage conditions |
| A role is enough to isolate tenants | Tenant scope and resource conditions must also be checked |

## 16. Self-Check Exercises

### Exercise 1: Choosing Where to Define Roles

A system has three requirements:

1. All employees may view the general announcements page.
2. Only warehouse staff may change order packing status.
3. Certain accountants may approve invoices, but only within their tenant.

Propose the necessary realm roles, client roles, groups, and data conditions. Explain which party is allowed to assign each permission.

One approach is to use a shared realm role for the employee relationship, a client role on the orders API for the packing action, a client role on the billing API for the approval action, and then use groups or membership workflows to manage recipients. Tenant scope must be checked separately at the API.

### Exercise 2: Two Roles with the Same Name

A token contains:

```json
{
  "resource_access": {
    "orders-api": { "roles": ["reader"] },
    "billing-api": { "roles": ["admin"] }
  }
}
```

Should `orders-api` treat the user as an administrator?

Not from these roles alone. The `admin` role belongs to the `billing-api` namespace; it is not an orders administration permission by itself. The orders API must use its own role contract and verify the remaining token conditions.

### Exercise 3: Role Does Not Appear

The Admin Console shows that the user has `orders-api:order-reader`, but a new access token does not contain that role. Establish an inspection order.

A reasonable order is to confirm the right user and realm, inspect a fresh token for the right client and right flow, check effective roles, role scope mappings and Full Scope Allowed, client scopes, mappers, and the token type being inspected.

### Exercise 4: Role Revoked but API Still Allows Access

Distinguish three possibilities: an old token is still valid, the user still receives the role through another inheritance source, or the API is checking the wrong claim. Each possibility requires different evidence; do not fix it by arbitrarily adding a new role.

## 17. Principles to Remember

Realm roles place a concept at the realm level; client roles place a concept within the scope of one client. Both need to be granted to the right principal, emitted into tokens per configuration, and interpreted explicitly by the application.

Use realm roles when meaning is shared; use client roles when permissions belong to a single application or API. Then separately check audience, tenant scope, resource conditions, and revocation effectiveness. Clarity about ownership and where permissions are enforced matters more than trying to force a single role type to serve every need.