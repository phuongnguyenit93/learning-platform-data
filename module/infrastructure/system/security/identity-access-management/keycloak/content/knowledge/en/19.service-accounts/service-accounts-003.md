# Assigning Least-Privilege Roles to Service Accounts

A service account allows a service, background job, or automation tool to obtain an access token without an interactive user. When using client credentials, the caller acts under the workload's own identity.

A common mistake is granting a broad administrative role to get the job running and then treating successful token retrieval as configuration complete. In practice, permissions must be bounded across the roles assigned to the service account, the roles permitted into the token, and how the API enforces permissions on each resource.

This lesson explains how to design and assign least-privilege roles in Keycloak, verify effective permissions, and manage permission changes operationally. The content applies to services and APIs in general, independent of language or framework.

## 1. Who Does a Service Account Represent?

Suppose a job `stock-report-job-prod` needs to read inventory data every hour. It does not need to log in on behalf of an employee and does not need to modify stock quantities.

In Keycloak, the job can use a client with client authentication and appropriate service account capability enabled. Keycloak manages a service account identity bound to that client.

Conceptual flow:

```mermaid
sequenceDiagram
    participant J as Inventory reporting job
    participant K as Keycloak
    participant A as Warehouse API
    J->>K: Client credentials and client authentication
    K->>K: Resolve service account and effective permissions
    K-->>J: Access token
    J->>A: Bearer access token
    A->>A: Verify token, audience, and read permission
    A-->>J: Data within permitted scope
```

This identity is distinct from:

- An administrative user operating in the Admin Console.
- An LDAP account used for directory lookups.
- The operating system account running the process.
- The client representing the API that receives the token.

The service account's name in the UI may carry a prefix like `service-account-...`, but a display name string should not be used as authorization evidence. The API must rely on verified tokens and defined policies.

## 2. Turning Business Requirements into a Permission List

Before assigning roles, describe the operations the workload actually needs to perform.

| Workload | Needed Operations | Resources | Unneeded Operations |
|---|---|---|---|
| Inventory reporting job | View list and details | Warehouses within reporting scope | Adjust stock, delete products |
| Goods receipt service | Create receiving slips per workflow | Assigned unit or warehouse | Administer Keycloak users |
| Account reconciliation tool | Read approved identity data | Assigned realm or account set | Grant itself administrative roles |

A requirement such as "call Warehouse API" is too broad. You need to know which endpoints, which operations, and which data boundaries apply.

Roles describe business capabilities, whereas restrictions by tenant, owner, or individual warehouse may require additional policies at the API. A `stock.read` role does not by itself determine which warehouses the service account may read.

When two tasks have different requirements, consider separating clients or workload identities. Do not force a read-only job to hold write permissions simply because it is deployed in the same system.

## 3. Choosing Realm Roles vs. Client Roles

Keycloak has two key role groups:

| Role Type | Definition Scope | Suitable Use Case |
|---|---|---|
| Realm role | Belongs to the realm | Shared permission concepts understood and governed uniformly across components |
| Client role | Belongs to a specific client | Permissions specific to an API or application |

For a specific API, client roles often clarify ownership and prevent collisions between identically named roles across different systems.

Example:

```text
Client representing API:
warehouse-api

Client roles of warehouse-api:
stock.read
stock.adjust
product.manage
```

The reporting job's client is `stock-report-job-prod`. This client's service account is assigned the `stock.read` role belonging to **warehouse-api**.

It is not necessary to define roles on the caller's client just because the service account is bound to that client. What matters is that the API and administrators agree on which namespace the roles belong to.

Two roles named `read` under two different clients are not the same permission. An API should not search for a `read` string anywhere in the token and accept it.

### 3.1. Realm Roles Are Not Inherently Dangerous

A realm role can be designed to be very narrow and well-defined. Conversely, a client role can be overly broad if the application interprets it as full access.

Least privilege depends on the actual semantics and the set of operations unlocked, not merely on the role type. Choose the type that makes governance and policy verification clearest.

## 4. Assigned Roles Are Not Necessarily Roles in the Token

For a service account, distinguish at least three sets:

1. Roles assigned to the service account identity, including effective permissions through composites or applied inheritance.
2. Roles permitted by the scope mappings of the client and client scopes for token issuance.
3. Roles that protocol mappers actually render into the token or related payloads.

A conceptual model can be used:

```text
Effective roles eligible for token context
  = service account's roles
    ∩ roles permitted by role scope

Observable roles in token
  = result rendered by applied mappers
```

This model helps investigate errors, though it does not replace documentation for a specific version, especially when using composites, custom mappers, or optional client scopes.

### 4.1. Impact of Full Scope Allowed

When `Full Scope Allowed` permits a broad scope, many roles assigned to the service account can enter the token context without being narrowed to a restricted role scope list.

For a workload with a well-defined task, define the needed roles and configure a narrow role scope rather than allowing all existing roles by default.

However, disabling Full Scope Allowed is insufficient if related scope mappings or client scopes still allow broad permissions. Effective results must be verified.

### 4.2. Scopes Do Not Create Roles

A request with parameter:

```text
scope=stock.adjust
```

does not cause the service account to receive stock adjustment permissions. OAuth scopes, Keycloak client scope names, and roles are related concepts, not identical ones.

If an optional client scope exists, it must still be configured and permitted for the client. Its mappers and role scopes must be inspected. Do not let an API treat any string requested by the caller as a granted permission.

### 4.3. Mappers Do Not Replace Authorization Decisions

A mapper can insert values into a claim, but producing a string that looks like a role does not prove that permission was evaluated through the intended authorization model.

Check whether mappers are issuing hardcoded claims, using custom data sources, or expanding permissions outside role mappings. Every claim the API uses for authorization is part of the security design.

## 5. Composite Roles Can Hide Broad Permissions

Suppose there is a composite role:

```text
warehouse.operator
├── stock.read
├── stock.adjust
└── product.manage
```

If `warehouse.operator` is assigned to the reporting job, the job may receive permissions beyond its needs even though the UI shows only one directly assigned role.

Effective roles must be inspected after expanding composites, not just the direct assignment list. Also review default or inherited permissions if present in the design.

Another risk is future changes to composites. When an administrator adds `stock.adjust` to a composite shared by many service accounts, their permissions expand without anyone editing each account directly.

For a single-function workload, assigning specialized roles is usually easier to evaluate than a broad job-title or operational composite.

Do not leave broad administrative roles on a service account and rely solely on scopes to hide them from the current token. If scopes are reopened or another client scope is applied, those dormant permissions can surface. Narrow both the assigned permission set and the issuable permission set.

## 6. Example Read-Only Permission Configuration for a Reporting Job

Target design:

| Component | Illustrative Value |
|---|---|
| Realm | `workforce` |
| Caller client | `stock-report-job-prod` |
| Client representing API | `warehouse-api` |
| Assigned role | Client role `warehouse-api:stock.read` |
| Unassigned roles | `stock.adjust`, `product.manage`, all unrelated Keycloak administrative permissions |
| Token audience | Includes `warehouse-api` per API design |
| Data scope | Warehouses the reporting job is permitted to read |

### Step 1: Confirm Client and Service Account Capability

Create or select the workload's client. Enable client authentication and service account capability according to the active version's UI.

Do not use a public browser application client as a secret-holding identity for a background job. A workload identity needs an appropriate authentication method and a clear operational owner.

### Step 2: Define Roles on the API

In the `warehouse-api` client, create or confirm the `stock.read` role with a specific meaning enforced by the API.

Permission documentation should describe which operations this role unlocks. A good role name is insufficient if backend endpoints still permit arbitrary access.

### Step 3: Assign the Role to the Correct Service Account

Open the service account role mappings section of `stock-report-job-prod` in the actual UI. Select roles belonging to `warehouse-api` and assign only `stock.read`.

Check existing roles, composites, and effective permissions. Do not simply add the required role onto an already broad permission list and call it least privilege.

### Step 4: Narrow the Role Scope

Inspect Full Scope Allowed, scope mappings, and linked client scopes. Permit only the role set needed in the job's token issuance context.

Menu locations may be on the client or a dedicated client scope depending on version. What must be verified is the effective result, not just menu labels.

### Step 5: Configure Appropriate Audience and Mappers

The API needs to know the token is intended for it. Check how the `aud` claim is produced by active mappers; configure explicit audience when needed.

Do not assume `azp` or the caller client name replaces audience. A valid token issued by Keycloak does not mean every API in the organization must accept it.

### Step 6: Issue a New Token and Inspect

Use the client credentials flow with the configured authentication method. Conceptual HTTP example using client secret basic:

```http
POST /realms/workforce/protocol/openid-connect/token HTTP/1.1
Host: sso.example.org
Authorization: Basic <client-credential-encoded>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials
```

Header values are illustrative placeholders, not real credentials. Base64 in Basic authentication is not cryptographic encryption; HTTPS must be used and secrets protected on the workload side.

Do not log requests containing credentials or access tokens. Read roles from the access token intended for the API, not from another token type just because it is easier to decode.

## 7. Reading the Token to Verify Effective Permissions

An abbreviated and redacted JWT payload may look like:

```json
{
  "iss": "https://sso.example.org/realms/workforce",
  "sub": "opaque-service-account-subject",
  "aud": "warehouse-api",
  "azp": "stock-report-job-prod",
  "exp": 1796011500,
  "resource_access": {
    "warehouse-api": {
      "roles": ["stock.read"]
    }
  }
}
```

This is a structural illustration, not a usable token. `aud` may also be represented as an array depending on content and configuration.

Check:

- Does the issuer match the correct realm and environment?
- Does the audience include the correct API?
- Is the caller the expected client, if policy uses this field?
- Is the role located in the API's `resource_access` entry?
- Are unneeded roles appearing under other clients or `realm_access`?
- Is the token lifetime aligned with risk and operations?

`sub` and other identity claims should be understood per actual configuration. Do not assume every subject value always equals a service account name shown in the UI.

### 7.1. Decoding a JWT Is Not Verifying a JWT

Reading the payload is only for observation. The API must verify the signature, trusted keys, issuer, audience, validity timestamps, and other requirements per design.

A self-crafted payload containing `stock.read` must not pass validation merely because the role string looks right. Likewise, an ID token or a token from another realm does not become a valid access token for this API.

If the deployment uses another token handling method, such as introspection, check the contract and data freshness for that mechanism. Do not assume all token types share the same JWT structure or revocation behavior.

## 8. The API Must Still Enforce Operation and Data Permissions

Keycloak issues permission data as configured. The API is where decisions must be made on whether a specific request is allowed to execute.

Example permission contract:

| API Operation | Required Role | Additional Restriction |
|---|---|---|
| View inventory | `warehouse-api:stock.read` | Permitted warehouses and tenants only |
| Adjust inventory | `warehouse-api:stock.adjust` | Business rules and write scope |
| Manage catalog | `warehouse-api:product.manage` | Product administration scope |

The API should not:

- Unintentionally accept an identically named role from another client.
- Simply verify the token is valid and then allow every endpoint.
- Let the caller choose a tenant via a header not bound to permissions.
- Treat a service account name as an exemption bypassing all checks.
- Return all data and expect the job to filter out unauthorized records.

If roles only address operation types, object scope must still be controlled via appropriate policies or authorization data. A read-only identity can still cause a major leak if allowed to read all tenants.

## 9. When a Service Account Calls the Keycloak Admin REST API

Some jobs need identity administration, such as reading users for reconciliation. These permissions differ from Warehouse API business roles.

Within a realm, administrative roles typically relate to the management client such as `realm-management`. Roles like viewing, querying, or managing users have distinct privilege levels and behaviors; check the documentation and test against the running version.

Do not assign `realm-admin` just to run a read operation. Do not treat a role named "manage" as permission to edit only one specific attribute.

The proper workflow is:

1. List the exact Admin REST endpoints and methods required.
2. Identify the roles or fine-grained administrative permission mechanisms supported by the version.
3. Assign permissions sufficient for the approved operations.
4. Test both successful reads and denied out-of-scope operations.
5. Review abilities to self-escalate, manage clients, or modify privileged accounts.

If the requirement is "only update email for a subset of users", a broad user management role may not satisfy least privilege. Inspect fine-grained admin permission capabilities, applicable scopes, and supported execution paths, or design a controlled business wrapper layer.

Separating identity-administration service accounts from regular business service accounts reduces blast radius and clarifies audit accountability.

## 10. Least-Privilege Test Suite

Testing should prove required permissions work and out-of-scope permissions are blocked. Run write tests in an authorized test environment with test data, never using a real inventory adjustment request in production to "test permissions".

| Scenario | Expected Result for Read-Only Job |
|---|---|
| Obtain token with valid credentials | Succeeds per client configuration |
| Obtain token with wrong credentials | Fails |
| Call in-scope read endpoint | Succeeds |
| Call write endpoint | Rejected for insufficient permission |
| Read out-of-scope tenant resource | Rejected per policy |
| Token without API audience | Rejected |
| Expired token | Rejected |
| Token with `read` role on an unrelated client | Not treated as Warehouse API read permission |
| Request unpermitted scope | No new permission appears |
| Change related composite | Does not silently open permissions beyond approved design |

APIs typically distinguish authentication failures from insufficient permissions with statuses like 401 and 403 per their contract. What matters is that unauthorized requests do not execute; resource-hiding policies or protocols may cause exact status codes to vary.

After changing roles or scopes, obtain a new access token to test. An old token does not automatically reflect the newly edited role list.

## 11. Troubleshooting Missing Roles or Excess Roles

### 11.1. Role Assigned but Missing in Token

Check in order:

1. Are tokens being issued for the right realm and right client?
2. Is the role assigned to that client's service account?
3. Does the role belong to the realm or which client?
4. Are composites or inheritance scopes understood accurately?
5. Do Full Scope Allowed and role scope mappings allow that role?
6. Is the relevant client scope applied?
7. Does the protocol mapper place the role in the claim the API reads?
8. Are you inspecting a newly issued access token?

Do not escalate to broad admin roles to mask a misconfigured mapper or scope.

### 11.2. Token Has Unneeded Roles

Check:

- Leftover direct roles from a testing phase.
- Overly broad composite role expansion.
- Unexpectedly applied default or inherited roles.
- Overly broad Full Scope Allowed.
- Shared scope mappings and client scopes carrying excess permissions.
- Mappers issuing hardcoded or custom claims beyond the design.

Remove excess permissions at the proper source and obtain a new token to confirm. Merely removing a claim from the token does not revoke the role the identity still holds for other contexts.

## 12. Operational Permission Changes and Revocation

Each service account should have:

- A business and technical owner.
- Purpose, environment, and target APIs.
- List of required roles and justification.
- Client authentication method and credential management.
- Review period or decommissioning criteria.
- Emergency procedure if credentials are exposed.

Do not share one client across development, testing, and production. Nor should one full-privilege identity be shared across unrelated tasks merely to reduce the number of clients to manage.

Replicas of the same workload may share an identity if design-appropriate. Split identities along responsibility and risk boundaries, without mechanically creating a client per process if it adds no governance value.

### 12.1. Removing a Role Does Not Edit Issued Tokens

For self-contained access tokens verified locally by the API, old claims may continue to be accepted until token expiration per API policy.

Therefore, revocation procedures must consider:

- Roles and scopes of new tokens.
- Lifetimes of existing tokens.
- How the API checks status or supplemental policies, if any.
- Related sessions, caches, or other credentials.
- Ability to prevent the caller from continuing to obtain new tokens.

Do not assume every API queries Keycloak on every request or that every introspection mode updates role semantics in the same way. Check the actual deployment mechanism.

### 12.2. Protecting Credentials Does Not Replace Least Privilege

Secret stores, private keys, and strong client authentication reduce the likelihood of identity compromise. However, if credentials are exposed, the service account's permissions still dictate the blast radius.

Do both: authenticate workloads properly and assign narrow permissions. Rotating credentials does not shrink overly broad roles.

## 13. Permission Record Template for Auditing

A brief record might state:

```text
Workload: stock-report-job-prod
Purpose: generate hourly inventory reports
Owner: operations reporting team
Target API: warehouse-api
Permitted role: warehouse-api:stock.read
Data scope: warehouses of approved business units
Disallowed permissions: inventory adjustment, product management, realm administration
Role scope: restricted to approved read permission only
Audience: warehouse-api
Evidence: new token has right claims; reads succeed; writes and out-of-scope reads rejected
Review trigger: changes to mission, API, composites, or related client scopes
```

This is a governance record template, not a Keycloak import structure. Never put secrets or access tokens into the record.

Managing configuration with automated tools can help detect drift, but audited configuration files must cover all affecting roles, scopes, mappers, and audiences. Tracking only directly assigned roles can miss other permission-expansion paths.

## 14. Design Exercise

A report aggregation job currently uses a service account with the composite `warehouse.operator`. The composite contains `stock.read`, `stock.adjust`, and `product.manage`. Full Scope Allowed is enabled. The job only needs to read data for two warehouses, yet the API currently checks only whether any role named `read` exists in the token and then returns all warehouses.

Propose changes covering:

1. Which roles to keep and which to remove from the service account.
2. How to narrow role scopes and inspect composites.
3. The role claim location the API should verify.
4. The required audience and how to prove the token is meant for the API.
5. How to restrict data to the exact two warehouses.
6. Read, write, and out-of-scope access tests.
7. Impact on tokens issued prior to the change.
8. Owner and triggers requiring permission re-review.

A satisfactory design must clarify granted permissions, issued permissions, and API-enforced permissions. A service account should only be able to perform its assigned work, with verifiable data scope and permission lifecycle.
