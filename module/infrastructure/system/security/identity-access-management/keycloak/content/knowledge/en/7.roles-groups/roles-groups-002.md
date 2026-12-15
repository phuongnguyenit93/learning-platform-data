# Creating Roles and Designing Names by Application Responsibility

In Keycloak, a role is an authorization label that can be assigned to users, inherited via groups, or combined in a permission model. The value of a role lies in the meaning that applications agree to enforce, not in having created a row on an administration screen.

A centralized identity platform typically serves multiple applications, APIs, users, and tenants. If every team creates roles named `admin`, `manager`, or `user` without defining scope, granting permissions and auditing become difficult to understand. A good design must clearly answer: **which application does the role belong to, what responsibility does it represent, what actions does it allow, and where are its boundaries**.

This lesson guides you through choosing realm roles or client roles, establishing naming conventions, and creating roles that can be operated long-term. The examples apply to web apps, mobile apps, APIs, and machine processes; they do not depend on a specific programming language or framework.

## 1. Start from Application Responsibility

Suppose a system has three applications:

- `billing-api`: manages invoices and the invoice approval workflow.
- `inventory-api`: manages goods and stocktaking.
- `support-portal`: supports customer service work.

The responsibility for reading invoices belongs to `billing-api`. The responsibility for adjusting inventory belongs to `inventory-api`. A user being logged into both applications does not mean that user can do everything in both business domains.

A requirement such as "accountants may view and approve invoices" should be decomposed into clear decisions:

| Decision | Example |
|---|---|
| Owning application | `billing-api` |
| Business object | Invoice |
| Actions | Read, approve |
| Data condition | Only invoices belonging to allowed tenants |
| Workflow condition | Cannot approve an invoice created by oneself |
| Permission source | Accounting group or permission approval workflow |

Roles can represent the capability to read or approve. Tenant conditions, invoice state, and the no-self-approval rule typically must be additionally checked by the application. Do not try to cram all business logic into role names.

A simple model is:

```text
allow = valid identity and valid token
        AND holds required role
        AND valid tenant/data scope
        AND satisfies business conditions
```

A role is one input to an allow decision; it does not replace that entire decision.

## 2. Realm Role or Client Role?

### Realm Roles

Realm roles exist within the realm's namespace. They fit concepts that are genuinely governed at the shared realm scope and have consistent meaning across multiple applications.

For example: `employee` can represent a user belonging to the internal workforce, provided the organization has clearly defined how it is used. However, having this role should not implicitly grant permission to approve invoices, manage inventory, or administer identities.

If a role serves only one API yet is placed at the realm scope, other teams may easily mistake it for a shared permission. A growing number of realm roles also makes shared permissions and application-specific permissions hard to distinguish.

### Client Roles

Client roles belong to a specific client in the realm. This is typically the right choice for permissions owned by a single application or API.

Example:

```text
client: billing-api
  invoice.read
  invoice.create
  invoice.approve

client: inventory-api
  stock.read
  stock.adjust
```

The full namespace is **client + role name**. Two different clients can have roles with the same name, but applications must read the right client. `billing-api:invoice.read` and `analytics-api:invoice.read` are two distinct permissions in this model.

### Scope Selection Table

| Question | Selection guidance |
|---|---|
| Does the role only have meaning for one API or application? | Prefer a client role on that application |
| Do multiple applications use the same concept with shared governance? | Can use a realm role, after agreeing on its meaning |
| Is the permission related to Keycloak administration? | Use the corresponding administrative permission model; do not invent names to replace it |
| Same word `admin` but different permissions per application? | Separate scope by client and describe specific capabilities |
| Need to classify users by department? | Consider groups/attributes; do not assume every classification is a role |

There is no rule saying all realm roles are wrong or all client roles are safe. The deciding factor is whether the permission has the right owner, the right scope, and the right meaning.

## 3. Distinguishing Technical Roles, Job Responsibilities, and Groups

A system typically has three conceptual layers:

| Layer | Example | Question it answers |
|---|---|---|
| Application permission | `invoice.read`, `invoice.approve` | Which actions are permitted? |
| Job responsibility | `accounting.reviewer` | What role/duties does this person perform? |
| Organizational group | Accounting Department, Southern Accounting Team | Which collection does this person belong to? |

You can use roles for job responsibilities and aggregate application permissions underneath, or assign roles through groups. The concrete design depends on governance needs, but you must avoid using one concept for multiple inconsistent purposes.

Example:

```text
Group: /finance/reviewers
  -> billing-api:invoice.read
  -> billing-api:invoice.approve
```

The application still checks `invoice.approve` on the approval action. Organizational group names do not need to become a contract that every API must know.

If using composite roles to represent responsibilities, changing component roles can expand permissions for everyone holding that composite. Structural composite changes must be treated as authorization changes, not merely catalog edits.

Do not create per-individual roles such as `minh-can-approve`. Nor should you create roles just because a group of people shares a location or interest if that is not an authorization requirement. Such practices make roles hard to reuse and quick to go stale.

## 4. Resource-and-Action Role Naming Conventions

A simple, auditable convention is:

```text
<resource>.<action>
```

Examples:

```text
invoice.read
invoice.create
invoice.update
invoice.approve
invoice.cancel
invoice.export
```

This is an organizational convention, not a syntax enforced by Keycloak. You can choose another convention provided teams apply it consistently and permission checkers understand the names properly.

### Recommended Rules

- Use lowercase ASCII letters, digits where needed, and one agreed separator.
- Use stable business nouns; do not default to UI screen names or database table names.
- Pick singular or plural consistently: do not mix `invoice.read` with `invoices.approve`.
- Pick one verb per action: do not mix `read`, `view`, and `see` if they mean the same thing.
- Keep names short yet distinguishable; put detailed explanations in the description and permission catalog.
- Treat role names as exact-match strings; do not rely on assumptions that applications automatically normalize casing or separators.

An internal format rule could be validated with an expression such as:

```regex
^[a-z][a-z0-9]*(\.[a-z][a-z0-9]*)+$
```

This expression only checks form, such as `invoice.approve`. It does not prove the role has the right scope or right meaning. Teams with multi-word resources need to decide how to represent them, such as `purchase-order.read` with a corresponding rule; do not adjust naming arbitrarily per creator.

### Why Avoid UI-Based Names?

Names such as `show-blue-button`, `menu-3-access`, or `screen-42` tie permissions to how the UI is built. When the UI changes, the role may remain while nobody understands what behavior it protects.

The name `invoice.approve` still makes sense when a user approves from web, mobile, or an API job. The UI can use that permission to display the feature, while the backend uses the same business meaning to protect the operation.

### Do Not Use Wildcards Without an Enforcement Mechanism

The name `invoice.*` by itself is just a role name. Neither Keycloak nor applications interpret `*` by default as all invoice permissions.

If you need an aggregated role, you can build a composite or an explicit policy with the component permissions. Do not let one team interpret `invoice.*` as a wildcard while another team treats it as an ordinary literal string.

## 5. Avoiding Generic Names and Hidden Permissions

Names like `admin`, `manager`, and `power-user` can be useful if they describe a tightly defined responsibility. However, they easily turn into "all current and future permissions."

| Hard-to-govern name | Problem | How to improve |
|---|---|---|
| `admin` at realm | Unclear whether application admin or identity admin | Separate into proper scope, name, and describe specific duties |
| `invoice.manage` | Unclear whether it includes delete, export, approve | Enumerate capabilities or aggregate explicitly specified permissions |
| `user2` | Does not express responsibility | Use meaningful business names |
| `all-access` | Risk of automatically including new permissions | Define the permission set and change process |
| `report-read-write-export-admin` | Name containing a list quickly goes stale | Use independent permission roles and appropriate aggregation |
| `tenant-a-minh-special` | Mixes tenant, individual, and exception | Separate permissions, tenant scope, and exception workflow |

A seemingly narrow name can still hide broad permissions. For example, `invoice.read` where the endpoint returns sensitive payment details or allows exporting all records. The data and behavior covered must be explicitly defined in the permission contract.

In particular, do not assume `read` includes `export`. Viewing individual invoices in a UI and downloading millions of records have very different impact levels. Similarly, `update` should not automatically include `approve` or `change-owner` if those are decisions with separate accountability.

## 6. Documenting a Role as a Contract

Role names should be short; descriptions and the permission catalog should be clear enough for both permission grantors and application developers.

A catalog entry might include:

| Field | Example |
|---|---|
| Owning client | `billing-api` |
| Role name | `invoice.approve` |
| Meaning | Allows submitting an invoice approval decision |
| Data scope | Only permitted tenants; verified by backend |
| Additional conditions | Invoice pending approval; not created by the same actor |
| Excludes | Creating invoices, editing payment info, bulk export |
| Business owner | Finance Department |
| Technical owner | Billing Team |
| Granting method | Via approved approvers group |
| Sensitivity level | High, requires periodic review |

The description in Keycloak can be written concisely as:

```text
Allows approving pending invoices within the permitted tenant scope.
Backend must verify approver differs from creator.
Excludes creating invoices, exporting data, or changing payment details.
```

Governance fields such as owner and review cycle can be stored in a separate governance catalog if needed; do not assume all of them are standard fields on the role creation screen.

Do not put passwords, tokens, sensitive customer names, or personal information into role names and descriptions. Role names frequently appear in tokens, logs, configs, and integration docs and should be treated as information that may be widely distributed within the system scope.

## 7. Creating Roles via the Admin Console

UI item names may vary across Keycloak versions, but the administrative sequence should remain the same in intent.

### Creating Client Roles for an API

For example, to create `invoice.read` for `billing-api`:

1. Select the right target realm.
2. Open the clients list and select `billing-api`.
3. Open the client's Roles section.
4. Create a role named `invoice.read` with a description explaining invoice read permission.
5. Save, then confirm the role resides in the `billing-api` client, not in the realm roles list.
6. Continue creating the remaining approved roles in the catalog, such as `invoice.create` and `invoice.approve`.

Creating a role does not mean users have been granted the role. Nor does it mean tokens will automatically carry that role or endpoints are already protected. Role assignment, inclusion in tokens, and enforcement at the application must be designed separately.

### Creating Realm Roles for Shared Needs

For a role with realm-wide meaning:

1. Select the right realm.
2. Open Realm roles or the corresponding realm role administration section.
3. Create the role with the agreed name and description.
4. Verify the role does not duplicate the meaning of an existing client role or group concept.

Do not grant full realm administration permissions just so someone can create a few application roles. Administrative accounts or processes need permissions matched to task scope; also check permissions inherited through composites and groups.

### Post-Creation Verification

Check at least:

```text
realm: workforce
client: billing-api
name: invoice.approve
description: matches the permission contract
composite: intentional if used
assignees: not expanded beyond plan
```

A common mistake is creating the right role name in the wrong client or wrong realm. Identical names do not make two roles the same permission.

## 8. Creating Roles via the Admin REST API

Automation helps keep the catalog consistent, but you must distinguish two client identifiers:

- `clientId`: the human-readable client identifier administrators usually see, e.g., `billing-api`.
- `id`: the internal identifier of the client used in many Admin REST API paths.

Do not substitute `billing-api` for `{client-uuid}` in the paths below if the API requires the internal identifier.

### Client Role

```http
POST /admin/realms/{realm}/clients/{client-uuid}/roles
Authorization: Bearer <admin-access-token>
Content-Type: application/json

{
  "name": "invoice.read",
  "description": "Read invoices within permitted tenant scope; excludes bulk export."
}
```

### Realm Role

```http
POST /admin/realms/{realm}/roles
Authorization: Bearer <admin-access-token>
Content-Type: application/json

{
  "name": "employee",
  "description": "Identity belonging to internal workforce per HR governance process."
}
```

The examples illustrate administrative operations; they do not contain real tokens and do not describe a complete administrative authorization policy. Management tokens must be protected like sensitive credentials, kept out of logs and source repositories.

### Idempotent Automation

A role creation workflow can apply logic like:

```text
read approved catalog
for each role:
    find the right realm and right client
    if role does not exist:
        create role
    if role already exists:
        compare metadata and expected meaning
        update only approved changes
    record result and administrative errors
```

Do not treat every "already exists" error as success if the existing role carries a different meaning. Nor should you automatically delete and recreate just to make a script run. Deleting and recreating can generate a different identifier, lose mappings, or break administrative links.

If using a role name in a URL for read or update operations, URL-encode it properly according to the actual name. Simple naming conventions reduce errors, but do not replace proper URL encoding and API response handling.

## 9. From Created Role to Role in a Token

Four distinct states must be distinguished:

```mermaid
flowchart LR
    A[Role exists in Keycloak] --> B[User or service account has effective role]
    B --> C[Token issuance flow allows role into claim]
    C --> D[API verifies token and checks right role]
```

The arrows show steps that must be satisfied, not a guarantee that every step happens automatically after creating a role.

### Role Assignment and Effective Permissions

Users can receive roles directly or via groups/composites. When investigating an unexpected permission, check inheritance sources rather than looking only at direct assignments.

For processes using a service account, effective permissions and issued roles also depend on the service account configuration and the client's role scope. Do not use a human account to replace a machine identity merely because assigning roles feels easier.

### Role Scope and Mappers

Which roles appear in a token is influenced by scope configuration, role scope mappings, client scopes, and protocol mappers. Settings like Full Scope Allowed can affect the scope of roles permitted in the token. Do not enable broad scopes to fix every "token missing role" error without finding the root cause.

An OIDC client scope in Keycloak configuration and a role named `invoice.read` are two different concepts. The `scope` field in a token or request does not by default equate to all application roles.

### Common Token Structure Example

With appropriate mappers, an OIDC access token might carry roles in a structure similar to:

```json
{
  "iss": "https://identity.example.test/realms/workforce",
  "sub": "user-42",
  "aud": "billing-api",
  "realm_access": {
    "roles": ["employee"]
  },
  "resource_access": {
    "billing-api": {
      "roles": ["invoice.read", "invoice.approve"]
    }
  }
}
```

This is an illustrative payload, not a complete token, and there is no guarantee every deployment has the same claims. `aud` may take different forms depending on configuration and number of audiences. The API must verify signature, issuer, audience, expiration, and appropriate security requirements before trusting roles.

For this example, the Billing API reads permissions from:

```text
resource_access["billing-api"].roles
```

If you simply merge all roles from every client into a single list and compare names, a same-named role from another client could be mistaken for a Billing permission. Preserving namespaces during checks is part of authorization design.

With SAML, roles can be placed into assertions via mappers per configuration. Do not apply OIDC claim paths directly to SAML. The role naming contract still needs consistency, but transport and verification must match the protocol.

## 10. Enforcing by Responsibility in the Application

Example policy for the invoice approval API:

```text
function approveInvoice(identity, invoice):
    require identity.hasClientRole("billing-api", "invoice.approve")
    require invoice.tenantId is in identity.authorizedTenantIds
    require invoice.status == "PENDING_APPROVAL"
    require invoice.createdBy != identity.subjectId
    perform approval
    write audit record
```

This is pseudocode expressing policy, not the API of a specific library. `authorizedTenantIds` must come from a trusted source per application design; do not take a raw tenant value sent by the browser and treat it as a permission.

Some practical conclusions:

- Someone with `invoice.read` cannot approve merely because they can see the invoice.
- Someone with `invoice.approve` can still be denied because of a different tenant or because they created the invoice.
- The UI hiding the approve button does not protect the endpoint; the backend must still check.
- A role of `billing-api` does not automatically allow adjusting inventory in `inventory-api`.
- If the backend calls another service, you must determine the identity and permissions used on that call hop; do not blindly forward all user permissions to every system.

Accurate authorization is not merely checking a role string. It is checking that string in the right namespace combined with data, business, and identity conditions.

## 11. Designing for Environments, Tenants, and Lifecycle

### Stable Names Across Environments

If the same application runs in development, staging, and production, keep role names and meanings consistent when the business model is the same. Separate environments by realm, deployment, and corresponding configuration rather than creating names like `invoice.read-prod` in a single unclear catalog.

Naming consistency does not mean synchronizing who holds permissions across all environments. Production permissions still require separate granting and control processes.

### Do Not Let Role Names Replace Tenant Boundaries

A model may need per-tenant permissions, but creating `tenant-a.invoice.read`, `tenant-b.invoice.read` for thousands of tenants easily causes role explosion and bloats token sizes.

Design options may include separate realms, tenant groups/attributes combined with application policy, or a dedicated resource authorization model. Choose according to isolation and operational requirements. Whichever option you choose, verify that someone with an application role cannot access another tenant's data.

Do not rely solely on a role name or group name as complete proof of data boundaries.

### Renaming Is an Integration Contract Change

Although Keycloak has internal identifiers for roles, applications typically check role names in tokens or configurations. Renaming `invoice.review` to `invoice.approve` can cause endpoints to reject users even though internal mappings remain intact.

When changing a meaning or a name already in use:

1. Inventory places reading the role name: APIs, frontends, mappers, policies, tests, and operational tools.
2. Decide whether this is an equivalent rename or a permission with a new meaning.
3. Prepare applications and mappings according to a time-bound transition plan.
4. If temporarily allowing both old and new names, evaluate the expanded permissions during that period.
5. Confirm old tokens and sessions expire according to deployment mechanisms.
6. Revoke old mappings and retire the old role after verification.

Do not treat editing a name in Keycloak as a mere display change.

### Deleting Roles and Token Validity

Revoking a role in Keycloak does not necessarily make all already-issued access tokens change immediately. APIs verifying JWTs locally can continue to see the old role in unexpired tokens. Applications may also maintain sessions or cache permissions separately.

For sensitive permissions, define the acceptable window for old permissions, expiration/revocation mechanisms, and application policies. Do not promise "instant revocation" simply because a mapping was deleted on the admin screen.

## 12. Sample Permission Matrix for Billing

A small matrix helps discuss meanings before creating roles:

| Responsibility | `invoice.read` | `invoice.create` | `invoice.approve` | `invoice.export` |
|---|---|---|---|---|
| Invoice preparer | Yes | Yes | No | No |
| Approver | Yes | No | Yes | No |
| Analyst approved for export | Yes | No | No | Yes |
| Read-only support staff | Yes within support scope | No | No | No |

This matrix is an illustrative business decision, not a Keycloak default. One person may receive multiple responsibilities, so you must evaluate total effective permissions when combining assignment sources.

If the organization requires separating preparers and approvers, two layers must be considered:

- Whether granting policy allows the same person to receive both responsibilities.
- Whether the backend blocks a user from approving an invoice they themselves created.

Merely naming two different roles does not automatically enforce separation of duties.

## 13. Reviewing the Design Before Use

A role catalog is ready when it can answer the following questions:

- Is the role in the right realm or client?
- Does the name share the same meaning as existing roles, or is it creating a confusing synonym?
- Does each permission have clear business and technical owners?
- Does the description indicate sensitive actions excluded from the permission?
- Does receiving roles directly, via groups, and via composites create unintended permissions?
- Do actual tokens carry the right roles in the right required namespace?
- Does the API reject someone holding only a same-named role from another client?
- Are tenant, resource, and business conditions checked at the backend?
- Does the revocation plan account for existing tokens, sessions, and caches?

Valuable verification cases include: a user without the role is denied; a user with `invoice.read` cannot approve; a user with `invoice.approve` in another client cannot approve; an approver with the right role but wrong tenant is denied; and a user whose permission was just revoked behaves in line with the published validity window.

Creating a role is a short configuration step. Designing names and meanings is the work of building a contract between administrators, application owners, and authorization enforcers. When that contract is clear, Keycloak becomes an understandable central place to manage permissions, while applications retain responsibility for protecting their own actions and data.