# Composite Roles and Aggregated Permissions

When a job position requires multiple permissions, assigning each granular role to every user is both tedious and error-prone. Composite roles in Keycloak allow one role to contain other roles, forming a permission bundle that can be granted and revoked under a single shared governance concept.

This convenience comes with an important consequence: editing the members of a composite can change permissions for every principal receiving that composite, even without modifying any direct user role assignments. Therefore, understanding composites requires understanding permission sources, inheritance paths, and blast radius.

## 1. Lesson Objectives

After this lesson, you will be able to:

- Describe a composite role as a directed role aggregation relationship.
- Distinguish directly assigned roles, effective roles, and roles appearing in tokens.
- Design permission bundles using realm roles and client roles within the same realm.
- Analyze why removing a single assignment does not necessarily revoke a permission.
- Control composite changes and test their impact on users, service accounts, and applications.

The examples focus on Keycloak as a centralized identity management platform across multiple technologies. Applications remain responsible for enforcing authorization decisions according to their role contracts and data conditions.

## 2. What Is a Composite Role?

A regular role can be configured to aggregate other roles. When it has component roles, it acts as a composite.

Example in realm `company`:

```text
Realm role: finance-reviewer
  -> billing-api: invoice-reader
  -> billing-api: invoice-approver
  -> reporting-api: finance-report-reader
```

A user assigned `finance-reviewer` can receive the component roles through the composite relationship. The parent role is a role object with its own name and meaning; the component roles continue to exist as independent objects.

A composite can contain realm roles or client roles within the same realm, and can contain roles that are themselves composites. Thus, aggregated permission sets can span multiple levels.

A composite is not a snapshot copy of role contents at assignment time. If an administrator changes the composite's components later, effective permission relationships also change for principals holding the parent role. Whether applications observe the change also depends on token issuance timing, sessions, and how permissions are checked.

### Assignment Example

Instead of granting three roles to every finance team member:

```text
user-a -> billing-api: invoice-reader
user-a -> billing-api: invoice-approver
user-a -> reporting-api: finance-report-reader
```

you can grant:

```text
user-a -> finance-reviewer
```

This reduces assignment operations, but does not remove the responsibility to govern the three component permissions. The name `finance-reviewer` needs clear enough documentation so approvers understand what it actually permits.

## 3. Direction of Aggregation: Parent Role Includes Child Roles

Notation in this lesson:

```text
A -> B
```

means composite A contains role B. Someone with A can receive B through the composite; someone with B does not automatically receive A.

Example:

```text
finance-reviewer
  -> invoice-reader
  -> invoice-approver
```

Relationships to distinguish:

| Assignment | Effective role permissions under this relationship |
|---|---|
| Assign `finance-reviewer` | Has `finance-reviewer` and aggregated component roles |
| Assign only `invoice-reader` | Has `invoice-reader`; does not automatically have `finance-reviewer` |
| Separately assign both `invoice-reader` and `invoice-approver` | Has those two roles; does not thereby automatically receive `finance-reviewer` |

There is no reverse inference rule saying "holding all child roles grants the parent role." This is an important point when an application checks the parent role while provisioning only assigns the granular roles.

### Composites Are Additive Aggregations

If A contains B and C, A aggregates both B and C. A composite does not mean "choose only one of two," is not a conditional check, and does not by itself represent a deny rule.

The following example does not create an exception:

```text
invoice-operator
  -> invoice-reader
  -> no-invoice-delete
```

The name `no-invoice-delete` by itself does not subtract delete permission granted from another source. A role is input data; only when an application has an explicit deny policy does such a role have effect under that policy.

Do not use the order of component roles to express precedence. A role list is not a chain of rules evaluated top to bottom.

## 4. Multi-Level Aggregation and Effective Role Sets

Consider the model:

```text
finance-supervisor
  -> finance-reviewer
  |   -> billing-api: invoice-reader
  |   -> billing-api: invoice-approver
  |
  -> reporting-api: finance-report-exporter
```

Someone assigned `finance-supervisor` can receive roles from both the direct level and deeper levels.

The idea can be expressed as an expansion operation:

```text
expand(role) = role
               + all direct component roles
               + all indirect component roles
```

For a user, the conceptual model is:

```text
source roles
  = directly assigned roles
    + roles received from groups and related assignment relationships

effective roles
  = union of expand(role) for all source roles
```

This is a way of thinking to analyze permissions, not a full description of Keycloak's internal algorithm. Which roles get included in each token is still affected by client scope, client scopes, and protocol mappers.

### A Role Can Appear Through Multiple Paths

```text
user-a
  -> finance-reviewer
  |   -> billing-api: invoice-reader
  |
  -> audit-observer
      -> billing-api: invoice-reader
```

`invoice-reader` is received via two paths. In the role set, this is still one effective permission; however, to revoke it completely, every path still granting that permission must be addressed.

Looking at only one composite or one direct assignment is not enough to conclude that a user has lost a role.

## 5. Realm Roles and Client Roles Within One Composite

A composite is a way of organizing relationships between roles, not a third role scope separate from realm roles and client roles.

- A realm role can be used as a composite.
- A client role can also be used as a composite.
- Component roles can belong to the realm scope or to a client within the same realm, according to Keycloak's configuration capabilities.

Example of a shared business bundle:

```text
Realm role: finance-reviewer
  -> billing-api: invoice-reader
  -> billing-api: invoice-approver
  -> reporting-api: finance-report-reader
```

Example of a bundle meaningful only within one API:

```text
Client role of orders-api: order-manager
  -> orders-api: order-reader
  -> orders-api: order-editor
  -> orders-api: order-canceller
```

Choosing where to place the parent role should be based on who owns the meaning:

| Situation | Potentially suitable placement for parent role |
|---|---|
| A business position needs permissions across multiple applications | Composite realm role, with an organization-level owner |
| A permission tier belongs only to the orders application | Composite client role of `orders-api` |
| A group of staff needs shared membership management | A group receiving appropriate roles or composites |

A realm role containing client roles does not turn client roles into realm roles. It only creates another path for users to receive those client roles.

Similarly, composites do not create automatic bridges between realms. Two realms with identically named roles remain two separate management spaces; an explicit integration mechanism is required if you want to synchronize permission concepts between them.

## 6. Composite Roles vs. Groups

Groups and composites often appear together and are easily confused or used interchangeably.

| Question | Group | Composite role |
|---|---|---|
| Managing who belongs to a set of people | Primary purpose | Not a membership model |
| Bundling multiple roles into a named package | Can attach multiple roles to a group | Direct purpose of a composite |
| Has attributes for organizing users | Yes, per group model | Roles do not fully replace organizational data |
| Can change permissions of many people at once | Yes, when changing a group's roles | Yes, when changing the parent role's components |
| Typical owner | Organization or membership manager | Owner of permission catalog and business bundles |

Combined example:

```text
Group: /departments/finance/reviewers
  -> realm role: finance-reviewer
      -> billing-api: invoice-reader
      -> billing-api: invoice-approver
      -> reporting-api: finance-report-reader
```

The group answers "who belongs to the finance reviewers group." The composite answers "which roles are included in the finance reviewer role."

The two changes have different impacts:

- Adding someone to the group increases the set of people receiving the permission bundle.
- Adding a role to the composite increases the set of permissions for people already receiving that bundle.

Therefore, both membership editing permissions and composite editing permissions must be controlled. Restricting only direct user role assignments can still leave an important privilege-granting path unguarded.

## 7. Composites Do Not Guarantee Every Component Role Appears in Every Token

Suppose a user receives:

```text
finance-reviewer
  -> billing-api: invoice-reader
  -> billing-api: invoice-approver
  -> reporting-api: finance-report-reader
```

When the user logs into the reporting application, it is not necessary to put invoice approval permissions into the token intended for the reporting API. Effective roles in Keycloak and claims in a specific token are two layers that must be distinguished.

Influencing factors include:

- Role scope mappings of the client and applicable client scopes.
- Full Scope Allowed configuration.
- Default, optional, and requested client scopes.
- Protocol mappers for realm roles and client roles.
- Whether the mapper is used for access tokens, ID tokens, or another output.

A conceptual way to model this:

```text
Effective roles of the principal
    |
    | role scope allowed in token
    v
Roles matching token issuance context
    |
    | mappers and token type
    v
Claims received by the application
```

Do not use this simplified formula to deduce exact behavior for every scope case involving nested composites. You must inspect actual token issuance results of the deployed configuration, especially when the parent role and component roles are placed in different scopes.

### Illustrative Payload Example

With corresponding role mappers and permissive scopes, an access token might have:

```json
{
  "iss": "https://sso.example.internal/realms/company",
  "aud": ["billing-api"],
  "realm_access": {
    "roles": ["finance-reviewer"]
  },
  "resource_access": {
    "billing-api": {
      "roles": ["invoice-reader", "invoice-approver"]
    }
  }
}
```

The parent role appears in `realm_access` because it is a realm role. Client-owned component roles appear in the corresponding namespace of `resource_access`. A different mapper configuration may produce different claims; the API must follow the established contract.

The API must also check audience. A token containing `billing-api` roles does not replace verifying that the token is authorized for use with that API.

## 8. Should Applications Check the Parent Role or Component Roles?

There is no single right choice for every system. Choose based on the authorization contract.

### Checking Component Roles by Action

Example:

```text
GET /invoices/{id}
  requires billing-api: invoice-reader

POST /invoices/{id}/approve
  requires billing-api: invoice-approver
```

This approach lets users receive permissions via composites, groups, or direct assignment without the API needing to know which administrative bundle created the permission.

If a new position is added that is also allowed to approve invoices, you just grant the appropriate `invoice-approver` role. The API does not have to add every business title to its check code.

### Checking the Parent Role as an Intentional Business Role

An application might deliberately require `finance-reviewer` if policy genuinely states that only that business position may perform the action, rather than anyone who happens to hold several granular roles.

In that case, understand the consequences:

- Someone holding all component roles through other paths does not necessarily hold the parent role.
- Renaming or replacing the parent role is a contract change with the application.
- Token configuration must emit the parent role into the claim the application reads.

Do not let an application arbitrarily check both the parent role and a few child roles just to avoid missing-claim errors. Allow conditions must be explicitly documented and tested for deny cases as well.

## 9. Example Permission Bundle Design for Invoice Processing

Suppose the billing application has base permissions:

| Client role of `billing-api` | Meaning |
|---|---|
| `invoice-reader` | Read invoices within allowed scope |
| `invoice-preparer` | Draft and submit invoices for review |
| `invoice-approver` | Perform the approval step per policy |
| `invoice-exporter` | Export invoice data within allowed scope |

Two bundles can be created:

```text
billing-preparation-staff
  -> billing-api: invoice-reader
  -> billing-api: invoice-preparer

billing-review-staff
  -> billing-api: invoice-reader
  -> billing-api: invoice-approver
```

Do not put `invoice-exporter` into both bundles merely because "it might be needed." Data export permission has its own impact and needs justification to be granted.

### Separation of Duties Requires Additional Policy

Separating the preparation and review bundles makes governance clearer, but does not by itself enforce the rule "cannot approve an invoice created by oneself."

One person can still receive both bundles via different groups. The API must also check resource conditions:

```text
Has invoice-approver
AND belongs to the invoice's tenant scope
AND approver differs from creator
AND invoice is in pending approval status
AND satisfies transaction limits and related business rules
```

Composites express permission inclusion; they do not automatically check duty conflicts, transaction value limits, or relationships between principal and resource.

## 10. Workflow for Configuring and Testing a Composite

### Step 1: Define Base Roles

Create the required client roles under the right client, such as `invoice-reader` and `invoice-approver` under `billing-api`.

Each role needs an action description and data scope. Names like `manager` or `power-user` are not clear enough without an accompanying contract.

### Step 2: Create the Parent Role

Create the realm role `billing-review-staff` or a composite client role matching the bundle's owner. Then configure the component roles of the parent role.

UI names and locations in the Admin Console may change across versions. What must be verified is that the parent role actually has the expected associated roles, not merely that it has a composite-like name.

### Step 3: Inspect the Graph Before Broad Assignment

Document:

```text
billing-review-staff
  -> billing-api: invoice-reader
  -> billing-api: invoice-approver
```

If adding nested composites, expand all levels to know the final permissions. Do not look only at the immediate level.

### Step 4: Assign to a Test User

Use a user with no other business roles to avoid noisy results. Assign the parent role, then observe assigned roles and effective roles.

If assigning via groups, clearly record the group and related memberships. Do not use an admin account that already holds many permissions to verify a new permission bundle.

### Step 5: Check Token Scope

Obtain a new token using the flow the application actually uses. Check:

- Right realm, right user or service account.
- Right requesting client and API audience.
- Parent role and component roles appear according to mapper contract.
- Out-of-scope roles are not unnecessarily included.

If using SAML, perform the equivalent step with the integration's assertions and role mappers.

### Step 6: Test Actual Actions

Someone with `billing-review-staff` should be able to read and approve valid invoices per business conditions, but must not be able to export data without `invoice-exporter`.

Also test cases where the invoice belongs to another tenant, the user is out of scope, or the invoice is in a state that disallows approval. Composites do not make these checks unnecessary.

## 11. Revoking Permissions When Multiple Grant Sources Exist

Here is a typical scenario:

```text
user-a
  -> direct assignment billing-api: invoice-approver
  -> group /finance/reviewers
  |   -> billing-review-staff
  |       -> billing-api: invoice-approver
  -> temporary-auditor
      -> reporting-api: finance-report-reader
```

If `billing-review-staff` is removed from the group, the user still has `invoice-approver` from the direct assignment. If the direct assignment is removed while remaining in the group, the permission also remains.

### Source-Investigation Workflow

1. Identify the exact role to revoke, including realm and client if it is a client role.
2. Check direct assignments on the principal.
3. Check groups and roles received through related group relationships.
4. Expand composites across all sources granting that role.
5. Check mappers or sync mechanisms that might reassign the role.
6. Remove or adjust grant sources that are no longer valid.
7. Verify effective roles after the change.
8. Handle tokens, sessions, and API verification according to revocation timing requirements.

A good report does not merely state "removed parent role," but notes whether the target role remains or is gone from the effective permission set and which grant paths were addressed.

### Do Not Use Negation-Named Roles for Revocation

Adding `blocked-approver` does not automatically cancel `invoice-approver`. If the organization designs a separate deny policy, it must define where that policy is enforced and how precedence works. Do not assume Keycloak infers negation from role names.

## 12. Changing a Composite Is a Bulk Permission Change

Suppose 600 people receive `billing-review-staff`. An administrator adds:

```text
billing-review-staff
  -> billing-api: invoice-exporter
```

The change can expand effective permissions for that entire set of people, including those receiving it indirectly via groups or higher-level composites.

```text
regional-finance-lead
  -> billing-review-staff
      -> newly added invoice-exporter
```

People holding `regional-finance-lead` are also within the scope that needs assessment. Do not count only people directly assigned `billing-review-staff`.

### Questions Before Making Changes

| Question | Why it must be answered |
|---|---|
| Which roles are newly added or removed? | Identify the specific permission change |
| Which composites contain the parent role? | Find cascading impact across levels |
| Which groups and principals receive that role? | Identify affected user and service scope |
| Are service accounts involved? | The change may affect machine-to-machine integrations |
| Do applications check the parent role or component roles? | Predict behavior when roles change |
| How long can old tokens remain valid? | Determine the window where old and new states coexist |
| Will sync sources overwrite configuration? | Avoid changes being reverted or re-applied |
| What is the rollback plan? | Reduce recovery time if unintended impact occurs |

Rolling back to the previous configuration does not automatically make tokens issued while broader permissions existed disappear. For privilege changes, the rollback plan must also account for access already granted.

## 13. Controlling Role Graph Quality

A composite model easily becomes incomprehensible if every new requirement is solved by adding another layer.

### Keep the Structure Explainable

A manageable structure typically has:

- Base roles corresponding to capabilities checked by APIs.
- Composite bundles corresponding to business duties with owners.
- Groups or provisioning workflows determining who receives each bundle.

There is no maximum layer depth suitable for every system. However, if approvers cannot explain which critical permissions a bundle grants, the model already needs simplification or supporting analysis tooling.

### Avoid Circular References

Design composite relationships as a directed acyclic graph. Do not create structures like:

```text
role-a -> role-b -> role-c -> role-a
```

Even if administrative tools check or prevent some invalid configurations, you should not rely on cycle-handling behavior to determine business meaning. Pre-change checks should detect relationships pointing back to the role being expanded.

An external analysis algorithm can use a `visited` set to avoid repeated processing and a current-path set to detect cycles. There is no need to include a role in the result list multiple times just because multiple paths reach it.

### Distinguish Full Role Identities

In graph reports, record:

```text
realm:company / realm-role:billing-review-staff
realm:company / client:billing-api / role:invoice-reader
realm:company / client:billing-api / role:invoice-approver
```

Do not record only `reader`, `approver`, `admin` if multiple clients can define the same names. Simple name matching can lead to false conclusions about granting or revoking permissions.

## 14. Tokens and Sessions After Editing Composites

Changing composite configuration does not edit the contents of already-issued JWTs. Tokens sitting in a browser or application still hold the claims signed at issuance time.

Example:

```text
09:00  Token T1 is issued, containing invoice-approver.
09:05  invoice-approver is removed from the user's composite.
09:06  API receives T1, verifies signature and expiration locally.
```

If the API lacks an appropriate revocation check, T1 may continue to be accepted for its remaining lifetime. That result does not necessarily prove the composite edit failed.

You must check separately:

1. Effective roles in Keycloak after the change.
2. Contents of new tokens issued via the active flow.
3. API behavior toward old tokens.
4. Refresh behavior and application sessions per configuration.
5. Emergency access handling when rapid revocation is needed.

Do not treat asking the user to reload the page as a reliable permission revocation mechanism. An API must continue checking requests directly, even when the UI has hidden action buttons.

## 15. Governance, Provisioning, and Change Evidence

Composites reduce role assignment effort while increasing the importance of anyone permitted to edit role structures.

A service that only needs to add employees to a group does not necessarily need permission to change every composite in the realm. Separate operational scope by actual duties while also examining indirect administrative permissions that can expand privileges.

### Information to Record When Changing Composites

- Parent role and component roles before and after the change.
- Person or service performing the change.
- Request source and business justification.
- Affected groups, users, and service accounts at the needed level of detail.
- Test results for allowed and denied cases.
- Handling of tokens, sessions, or emergency requirements if applicable.

Admin event logging configuration and evidence retention must be prepared to fit the deployment. Do not assume all change history is always recorded or retained long enough for retrieval.

Do not include tokens, credentials, or unnecessary profile data in change records. Permission reports need enough detail for auditing, while still restricting who may read catalogs of sensitive permissions.

### Synchronization and Configuration Management

If provisioning tools or automated configuration exist, identify which place is the authoritative source for composites. Manual edits without updating the configuration source may be overwritten on the next sync.

Conversely, a change in configuration code can grant permissions in bulk without anyone opening the Admin Console. Review processes must treat diffs in role relationships as genuine authorization changes.

## 16. Controlled Practice Scenario

Use a test realm, client `billing-api`, two base roles `invoice-reader`, `invoice-approver`, and parent role `billing-review-staff`.

| Step | Action | Result to verify |
|---|---|---|
| 1 | Make the parent role contain the two base roles | Direct graph matches the design |
| 2 | Assign the parent role to user A | A receives effective permissions from the composite |
| 3 | Assign only `invoice-reader` to B | B does not automatically get the parent role or approval permission |
| 4 | Assign both base roles individually to C | C has the base permissions but does not automatically get the parent role |
| 5 | Obtain new tokens for A, B, C | Claims match configured scopes and mappers |
| 6 | Call read and approve APIs | Each user's permissions are distinguished |
| 7 | Directly assign `invoice-approver` to A as well | A has two sources granting the same permission |
| 8 | Remove `invoice-approver` from the composite | A still has the permission from the direct assignment |
| 9 | Remove A's remaining direct assignment | Target effective role is gone |
| 10 | Compare old tokens, new tokens, and API behavior | Understand revocation latency and session impact |

Afterwards, place `billing-review-staff` inside a higher-level composite and repeat the impact assessment step. If the deployment uses service accounts, perform a similar case for a service calling the API with a machine identity.

The goal of the exercise is to prove each permission path, not merely prove that an account can log in.

## 17. Common Mistakes and Corrections

| Mistake | Consequence | Correction |
|---|---|---|
| Using overly broad parent role names like `super-user` | Grantors have difficulty understanding impact | Name after duties and document component roles |
| Assuming child roles imply the parent role | Applications reject users holding base permissions | Explicitly define which role the API checks |
| Removing one assignment and concluding revocation is complete | Permission remains via another group or composite | Analyze all effective role grant paths |
| Adding permissions to a composite without assessing recipients | Unintended bulk privilege expansion | Calculate blast radius before changing |
| Using negation roles to subtract permissions | No effect without an enforcement policy | Design an explicit deny mechanism or fix grant sources |
| Combining preparation and approval into one bundle for convenience | Hard to meet separation-of-duties requirements | Split bundles and check relationships with resources |
| Assuming every component role is in every token | Misdiagnosing authorization errors | Check actual scopes, mappers, and token types |
| Checking only claims without checking audience | API may accept tokens intended for a different target | Verify audience and token conditions |
| Creating too many layers with no owners | Hard to review, revoke, and troubleshoot | Keep the model explainable and check the graph |
| Editing a composite and believing old tokens changed | Revocation misses required timing | Check tokens, sessions, and enforcement at the API |

## 18. Self-Assessment Questions

1. If role A contains B and B contains C, which roles does someone assigned A receive via the aggregation relationship?
2. Does someone assigned B and C separately automatically receive A? Why?
3. From which sources can a role originate besides direct user assignment?
4. Why does removing a role from a composite not necessarily revoke a specific person's permission?
5. What is the difference between changing a group's membership and changing the components of a composite that the group receives?
6. Why does having an effective role in Keycloak not guarantee the role appears in every client's access token?
7. How can adding export permission to a composite affect service accounts and higher-level composites?
8. What else should an API check besides `invoice-approver` to prevent cross-tenant or self-created invoice approvals?
9. Why must a configuration rollback plan account for tokens issued while permissions were expanded?

Composite roles are a tool for packaging permissions along directed relationships. A good design keeps base permissions clear, gives business bundles clear owners, and ensures every permission path is explainable. When changing or revoking, inspect both the permission graph and how tokens and applications reflect that graph.