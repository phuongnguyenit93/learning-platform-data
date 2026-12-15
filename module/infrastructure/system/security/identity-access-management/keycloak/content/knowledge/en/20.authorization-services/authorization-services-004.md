# User-, Role-, Group-, Client-, and Time-Based Policies

## Objectives and Running Scenario

In Keycloak Authorization Services, a policy represents a condition for considering whether to grant permission. Common conditions check whether the caller is in a user list, holds a role, is a group member, uses a permitted client, or accesses within a valid time range.

This lesson uses the scenario of exporting financial reports for tenant A. The business requirement is:

> Users who belong to tenant A's finance group, hold report-export responsibility, go through an approved reporting client, and act within the operational window may export data. Certain designated audit specialists may be granted permission through a separately approved exception branch.

After this lesson, learners can choose the right policy type, predict its scope of impact, and combine conditions without accidentally broadening permissions. The content applies to APIs and services in general, independent of language or framework.

## 1. Policies Are Conditions; Permissions Bind Conditions to What Is Protected

Three questions must be kept separate:

- **What is protected?** For example, resource `tenant-a-financial-report`.
- **Which action is protected?** For example, authorization scope `export`.
- **When is it permitted?** For example, the caller holds the appropriate role and belongs to tenant A's finance group.

A policy named `has-report-export-role` does not protect any endpoint on its own. The policy must be attached to a permission with an appropriate resource/scope; the API owning the data must enforce the permission result before returning data.

```text
Resource: tenant-a-financial-report
Scope: export
Permission: export-tenant-a-financial-report
Policies: conditions combined per business requirements
```

These names are design examples, not Keycloak configuration import syntax. Do not assume that once a policy is created, every endpoint is automatically protected.

Initial selection table:

| Policy type | Primary question | Suitable when |
|---|---|---|
| User | Is this a designated user? | Small list, exceptions requiring direct administration |
| Role | Does the subject hold the required responsibility or capability group? | Permissions go with job duties |
| Group | Does the subject belong to an accepted organizational group? | Permissions follow departments, working groups, or org trees |
| Client | Is the client within the permitted set? | Action should only go through specific applications |
| Time | Does the evaluation timestamp satisfy time conditions? | Operational windows or time-limited permissions |

None of the types in this table automatically checks full row-level permissions. Tenant boundaries, actual resources, and business conditions still have to be modeled or verified in the service.

## 2. User-Based Policy: Granting Conditions by Designated Users

A user-based policy lets you select one or more users in the `Users` configuration. This is a condition based on specific identity rather than requiring the user to hold a role or belong to a group. See the [User policy specification in Keycloak source docs](https://github.com/keycloak/keycloak/blob/main/docs/documentation/authorization_services/topics/policy-user-policy.adoc).

For example, the audit team has two specialists permitted to view a private investigation report. A User policy can list those exact two people and attach to the `view-investigation-report` permission.

This approach is convenient when exceptions are small and have a clear review period. However, if hundreds of people receive the same permission by duty, listing individuals makes permission administration harder to control than roles or groups.

A governance template for the example:

```text
Policy: named-auditors-2026
Type: User
Users: auditor An, auditor Binh
Logic: Positive
Purpose: identity condition for viewing the 2026 audit report set
```

Points that need decisions:

- Who is responsible for adding and removing people from the list?
- When does the exception expire?
- Are users who transfer departments or leave collaboration removed on time?
- Do permissions already granted by other permissions make the exception broader than intended?

Do not use an email or display name self-submitted in the request to identify users in the policy. The API must have an authenticated identity context; display data only helps administrators select and verify the right accounts.

A User policy also cannot express "owner of the currently requested document". A pre-selected list of users differs from a dynamic relationship between a subject and each resource.

## 3. Role-Based Policy: Based on Duties, but Must Understand Role Sources

A role-based policy uses realm roles or client roles to evaluate conditions. For client roles, you must identify the client owning the role, because the name `exporter` on two different clients can represent two different permission domains.

According to the configuration described in [Keycloak's Role policy documentation](https://github.com/keycloak/keycloak/blob/main/docs/documentation/authorization_services/topics/policy-role-policy.adoc), added roles are not `Required` by default; matching one role can satisfy that condition. You can mark roles as required. `Fetch Roles` switches the evaluation source from roles in the token to roles assigned to the user.

### 3.1. Do Not Assume Adding Two Roles Means Both Are Required

Suppose an administrator selects:

```text
report-viewer
report-exporter
```

If the goal is that viewers **or** exporters can view reports, a policy accepting any role may fit. However, if exporting data requires both `finance-member` and `report-exporter` simultaneously, the two mandatory conditions must be expressed explicitly.

A readable approach is creating two Role policies, each checking one role, and then combining both with AND via an aggregated policy using the appropriate strategy. Another approach is using the `Required` setting accurately for the requirement and testing cases with only one role.

When mixing Required and non-Required roles in one policy, do not infer semantics solely from the UI. Verify against the deployed version and test combinations missing the required role, having only optional roles, and having all roles. A simple, explicit expression is usually easier to review than a configuration mixing multiple exceptions.

### 3.2. Fetch Roles Changes the Permission Source

If an API or authorization request uses a token whose roles were filtered by client scopes, enabling `Fetch Roles` can cause the policy to see roles assigned to the user that the token does not carry. Therefore, this is a design decision about permission sources, not an unconditional quick fix for missing roles.

When encountering an unexpected denial, check:

1. Is the role assigned directly, through a group, or via a composite role?
2. Which realm or client does the role belong to?
3. Does the token used for evaluation have the right issuer, subject, and client context?
4. Do role scope mappings and mappers put the expected role into the token?
5. Does the policy intentionally use permissions in the token or permissions fetched from the administrative source?

Do not enable a data-source option just to flip a denied case to permitted without confirming the intended permission boundaries.

## 4. Group-Based Policy: Based on Organization and Group Tree Scope

A group-based policy evaluates against membership in selected groups. The `Extend to Children` option extends the condition to subgroups; if not enabled, subgroup members must not be assumed to fall within the granted scope. `Groups Claim` specifies the group claim source when used; claim precedence and fallbacks must be checked against the deployed version. See [Keycloak's Group policy documentation](https://github.com/keycloak/keycloak/blob/main/docs/documentation/authorization_services/topics/policy-group-policy.adoc).

Example group tree:

```text
/tenants
  /tenant-a
    /finance
      /accounting
      /treasury
    /operations
  /tenant-b
    /finance
```

The requirement "all members of tenant A's finance division, including accounting and treasury" differs from "only members assigned directly to the finance group". The extend-to-children option must reflect that exact distinction.

Notable governance impact: when opening permission to an entire subtree, adding a new subgroup can bring more people into the permission scope without editing the policy. Administrators of group structure can thus indirectly affect access rights.

### 4.1. Identical Names in Two Tenants Do Not Mean the Same Group

In the example, `/tenants/tenant-a/finance` and `/tenants/tenant-b/finance` both end in `finance`. If an integration only looks at the short name, tenant boundaries are easily lost.

A safer design is using group identifiers or full paths per the data contract, configuring mappers, and checking the full path in the token if evaluating from claims. Full paths still require governance when renaming or moving group trees.

Illustrative payload example, not the default claim set of every deployment:

```json
{
  "sub": "user-minh",
  "groups": [
    "/tenants/tenant-a/finance/accounting"
  ]
}
```

Do not assume the `groups` claim always exists or that group hierarchy is automatically emitted as desired. The actual data source must be configured and verified.

### 4.2. Groups and Roles Have Different Meanings

"Belongs to the finance department" is an organizational relationship. "Permitted to export reports" is a capability to perform an action. Someone may belong to finance without yet being granted responsibility to export data.

In the lesson scenario, combining a Group policy and a Role policy is useful if the business requires both membership and duty. If the organization has defined a role accurately encompassing all conditions and governs it as such, there is no need to add redundant conditions just to make the policy look more detailed.

## 5. Client-Based Policy: Controlling Applications in the Evaluation Context

A client-based policy lets you specify an accepted set of clients. Basic configuration consists of the `Clients` list and `Logic`. See [Keycloak's Client policy documentation](https://github.com/keycloak/keycloak/blob/main/docs/documentation/authorization_services/topics/policy-client-policy.adoc).

For example, financial reports may only be exported via the `finance-portal` application, whereas a client used for experimental software is not permitted to request the same action.

Such a policy does not mean:

- Every user going through `finance-portal` is allowed to export data.
- A `client_id=finance-portal` string self-declared in the request body is sufficient proof.
- A token meant for another API becomes valid just because the client was added to the policy.
- A public client with a known client ID is an environment capable of keeping a secret confidential.

The evaluated client must come from the authenticated context and designed authorization flow. In flows involving intermediate backends, token exchange, or service accounts, test which client the policy actually sees; do not mechanically map an arbitrary header or claim into a conclusion about the client.

In particular, `client` and `audience` answer two different questions. The identity of the application participating in the call does not replace the API checking whether the token was issued for that API itself.

A combined pattern for the portal:

```text
MayExport = appropriate client
            AND user has export responsibility
            AND within tenant A scope
            AND requested resource belongs to tenant A
```

The branch "requested resource belongs to tenant A" cannot be inferred just because the caller logged in through the finance portal. Target data must still be verified.

## 6. Time-Based Policy: Allowed Windows Are Not Token Lifetimes

A time-based policy supports conditions such as start time, expiration, and components of day, month, year, hour, and minute. Conditions configured within the same Time policy must be satisfied together. See [Keycloak's Time policy documentation](https://github.com/keycloak/keycloak/blob/main/docs/documentation/authorization_services/topics/policy-time-policy.adoc).

Two requirements must be separated:

- Permission usable from a specific point in time to a specific point in time.
- Permission usable only within a recurring time window.

An unexpired token does not prove the current time still lies inside the data-export window. Conversely, being within allowed hours does not make an expired token valid.

### 6.1. Write Requirements with Time Zones and Exact Bounds

"Business hours" is an insufficient requirement for configuration. Specify clearly, for example:

```text
Business time zone: Asia/Ho_Chi_Minh
Allowed range: from 09:00:00 until before 17:00:00
Applicable days: per approved operational calendar
```

Then check how the running version's provider interprets time and environment settings. Do not infer that the admin browser's time zone or user location automatically determines evaluation time.

In multi-node environments, clocks and time zone configurations must be consistent. A node with clock drift can yield a different decision from another node right at window boundaries.

### 6.2. Be Careful with Time-Component Conditions

If Hour is configured as range 9 to 17 using inclusive bounds on the hour value, 17:30 still has an hour component of 17. That does not express "before 17:00". Under that same comparison, hours 9 to 16 with unrestricted minutes correspond to 09:00 through 16:59 at minute resolution.

This is a logic analysis example for checking configuration, not a guarantee about every UI format. Test tightly around boundaries, including seconds if required by the business.

`Day of Month` is the calendar day of the month, not the day of the week. Do not assume selecting a range of days of the month creates a Monday-to-Friday schedule or automatically excludes public holidays. If requirements involve complex business calendars, check provider capabilities and select an appropriate integration or business-level control.

### 6.3. Previously Granted Permissions Can Outlive the Window

If permission is evaluated at 16:59 and the API reuses a permission token or cached decision for 15 minutes, a request at 17:05 may still use the old result unless there is a freshness limit mechanism.

Therefore, the design must mandate one of the appropriate options: re-evaluate at operation time, cap decision reuse duration to the window boundary, or enforce a cutoff check in the API. Simply adding a Time policy without examining granted-permission lifecycles will not guarantee enforcement at closing time.

## 7. Combining Policies: Business Expressions Must Appear Explicitly

Returning to tenant A's report, the standard design can be:

```text
RegularExport = FinanceGroup
                AND ReportExporterRole
                AND ApprovedClient
                AND ExportWindow
```

The exception branch for auditors needs to be written separately:

```text
AuditorExport = NamedAuditors
                AND ApprovedAuditorClient
                AND AuditWindow

FinalDecision = RegularExport OR AuditorExport
```

The exception remains bounded by the permission's resource and scope. Someone on the audit list does not automatically gain permission to export every report of every tenant.

```mermaid
flowchart TD
    F[Member of tenant A Finance group] --> R[Regular export branch: AND]
    E[Has Report Exporter role] --> R
    C[Approved client] --> R
    T[Within export window] --> R
    U[Designated auditor] --> A[Audit branch: AND]
    AC[Approved auditor client] --> A
    AT[Within audit window] --> A
    R --> O[Combine two branches: OR]
    A --> O
    O --> P[Export permission on exact tenant A resource]
    P --> API[API checks and enforces]
```

### 7.1. Decision Strategy and Logic Are Two Different Settings

An aggregated policy can combine multiple policies. `Unanimous` requires all component policies to return a positive result; `Affirmative` requires at least one positive result; `Consensus` requires positive results to exceed negative ones and denies on a tie. See [aggregated policy documentation](https://github.com/keycloak/keycloak/blob/main/docs/documentation/authorization_services/topics/policy-aggregated-policy.adoc).

`Logic: Negative` inverts the policy's result, whereas `Positive` preserves it. This is not a mechanism guaranteeing "deny always beats every other permission". See [Positive and negative logic](https://github.com/keycloak/keycloak/blob/main/docs/documentation/authorization_services/topics/policy-logic.adoc).

For example, combining the four mandatory conditions of the regular branch with `Affirmative` will grant permission when just one condition passes. Someone in the Finance group could be permitted even with the wrong client or outside hours. That is an error of expressing AND as OR.

Similarly, a negated policy for a "restricted" group can be one condition in an AND branch; do not infer that placing it somewhere automatically blocks every other grant path. You must check the final decision across all relevant permissions.

## 8. Configuration and Verification Workflow per Requirements

UI labels may vary across versions. A conceptual workflow for a resource server with Authorization Services enabled includes:

1. Identify the resource and `export` scope to protect.
2. Write the business conditions as AND/OR expressions, including tenant scope.
3. In the resource server's policy management section, create each policy according to its corresponding type.
4. Document the name, description, data source, and owner responsible for each policy.
5. Create aggregated policies if combining is needed; set explicit strategy and logic.
6. Attach the policies to a permission with the right resource/scope.
7. Use the running version's evaluation tool to test data combinations.
8. Verify integration at the real API: token, client, resource, and action must match the decision used.

Do not test only one permitted account. A minimum matrix for the regular branch:

| Membership | Export role | Client | Time | Expected result |
|---|---|---|---|---|
| Finance tenant A | Yes | Right | Within window | Permit if resource and general conditions are valid |
| Finance tenant A | No | Right | Within window | Deny |
| Finance tenant B | Yes | Right | Within window | Deny |
| Finance tenant A | Yes | Wrong | Within window | Deny |
| Finance tenant A | Yes | Right | Outside window | Deny |
| Finance A subgroup | Yes | Right | Within window | Depends on intent of Extend to Children |
| Only listed in audit User policy | No | Regular client | Regular window | Must not bypass conditions of the audit branch |

The scenarios in this table are implementation criteria, not test run results from a live system in this lesson.

Add test cases where permissions change after a token or cache has been created: removing roles, moving groups, passing the window end, and changing the client participating in the flow. A successful policy evaluation tool run does not replace verifying that the API actually rejects unauthorized requests.

## 9. Policy Lifecycle Governance to Avoid Permission Drift

Each policy should have a description answering: which rule this condition serves, which scope it protects, where its data comes from, and who is responsible for modifying it. For exceptions, there should be a review date and corresponding approval record in the governance process.

Changes that appear to belong to identity management can still affect authorization:

- Adding users to groups or adding subgroups.
- Adding composite roles or changing role scope mappings.
- Enabling Fetch Roles.
- Changing the group claim mapper.
- Adding clients to the allowed list.
- Changing time zones or decision caching mechanisms.
- Attaching the same policy to a broader permission than intended.

Auditing should link subject, client in a trusted context, resource, scope, tenant, decision, and timestamp. When feasible, also record policy version or change metadata helping explain why a call was permitted at that time. Do not log client secrets or full bearer tokens.

Choosing the right policy begins by asking the right questions: which user, which duty, which organizational relationship, which application, and at what time. The result only becomes a security control when conditions are combined properly, attached to the right resources, and enforced by the API with trustworthy data.