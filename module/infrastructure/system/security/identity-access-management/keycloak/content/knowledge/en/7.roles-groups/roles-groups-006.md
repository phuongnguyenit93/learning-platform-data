# Default Roles, Default Groups, and the Risk of Broad Default Permissions

Default permissions determine what a new account receives before any separate approval occurs. If this configuration is overly broad, simply creating an account successfully can place someone into groups with business permissions, data export capabilities, or application administration rights.

In Keycloak, default roles and default groups help automate user onboarding. These two mechanisms are related but behave differently in how they take effect, particularly for existing accounts. Using them safely requires analyzing both the initial grant path and the inheritance relationships that persist afterward.

## 1. Lesson Objectives

After this lesson, you will be able to:

- Distinguish default roles, default groups, role scope mappings, and default attribute values.
- Explain why a change to default roles can affect existing users through composites.
- Explain why removing a group from the default list does not necessarily revoke previously granted memberships.
- Design minimal baseline permissions for new users in a realm with multiple applications or tenants.
- Assess impact, migrate configurations, and handle incidents caused by overly broad default permissions.

The examples use Keycloak across multiple application types and protocols. Authorization mechanisms do not depend on the application's implementation language; enforcement points must still verify tokens and appropriate business conditions.

## 2. Four Easily Confused Concepts

| Concept | Question it answers | What it does not do on its own |
|---|---|---|
| Default role | When creating an account via the corresponding mechanism, which baseline roles are granted? | Does not prove the user has received business approval |
| Default group | Which groups are new accounts added to? | Does not guarantee every member belongs to a valid organization or tenant |
| Role scope mapping | Which effective roles are allowed to appear in tokens for a client context? | Does not assign roles to users by itself |
| Default profile value | With what value is a profile field initialized? | Does not automatically become evidence or a granted permission |

For example, `invoice-reader` assigned to an account is a permission grant path. A mapper placing that role into a token is a permission transport path. An API checking `invoice-reader` to allow reading invoices is the permission enforcement point. These three steps should not be conflated into a single operation.

A configuration missing a mapper may temporarily keep a role out of tokens, but it does not make a broad role assignment safe. Adding a scope or mapper later can immediately activate that permission.

## 3. Default Roles in Keycloak

Keycloak manages default roles through the realm's default role mechanism, typically represented by a composite role named something like `default-roles-<realm>`. The exact name and initial component roles must be verified on the actual realm, especially for realms imported or upgraded across multiple versions.

Illustrative model:

```text
Realm: company

Default composite: default-roles-company
  -> baseline role 1
  -> baseline role 2
```

Accounts created via user-creation paths that apply defaults receive the realm's default role. Component roles are received indirectly through that composite.

A configuration can aggregate realm roles and client roles within the same realm. Therefore, adding a business client role to the default composite still adds a default permission, even though that role sits under a specific client.

```text
default-roles-company
  -> company-member
  -> orders-api: order-reader
```

If `order-reader` allows reading order data, you have just put that permission into the baseline permission set of principals receiving the default composite. This is not merely a UI display setting.

### Do Not Treat Built-In Catalogs as Immutable

A realm may come with built-in roles serving account management functions, offline access, or other capabilities. The catalog depends on configuration and deployment history.

Do not bulk-delete built-in roles merely because you do not recognize their names. Identify what function each role serves and check dependent flows before removing them. Conversely, do not assume system-created roles always fit current policy simply because they were present initially.

Baseline permissions should be decided by actual requirements, not by accepting every default setting or deleting everything by name.

## 4. Default Groups in Keycloak

A default group is a group to which new accounts are added by user-creation mechanisms that apply this setting.

Example:

```text
Default groups:
  /accounts/new-users
```

New users are added to `/accounts/new-users`. From that membership, they can receive:

- Roles assigned to the group.
- Roles received through related group inheritance relationships.
- Component roles of composites assigned to the group.
- Effects of application policies that check groups or group attributes.

A default group with no directly assigned roles can still grant permissions if applications authorize based on group membership or if the group sits in a branch with inherited roles.

### Example of Broad Permissions Hidden on a Parent Group

```text
/organization
  role: portal-api: internal-reader
  |
  +-- new-users                 <- selected as default group
```

If current group relationships cause subgroup members to inherit the parent group's roles, selecting `new-users` as a default can give newcomers the `internal-reader` permission. Checking only the subgroup's role tab and concluding "this group has no permissions" is insufficient.

You must examine the full membership path and effective roles, along with how applications use group paths or claims to make authorization decisions.

## 5. Key Differences for Existing Accounts

Default roles and default groups both serve initialization, but you must not assume changing them affects existing accounts retroactively in the same way.

### 5.1. Modifying Components of the Default Composite

Suppose users A and B were assigned the composite `default-roles-company` when their accounts were created. Later an administrator adds:

```text
default-roles-company
  -> reporting-api: report-exporter
```

A and B still retain that composite assignment. Because the composite's components changed, their effective permissions can expand under the new relationship. There is no need to re-assign the parent role to each person.

Consequently, the statement "default roles only affect accounts created later" can lead to serious misjudgment in a composite-based default role model.

Similarly, removing a component role can narrow inherited permissions for principals holding the composite. However, the target role may still remain granted directly or through another group or composite.

Not every account necessarily holds the default composite: accounts may have been imported differently, had assignments edited by administrators, or been created via custom flows. Compare actual state rather than inferring from creation date.

### 5.2. Adding a Group to the Default Groups List

For the standard default group mechanism, adding group G to the default list is intended to automatically add users created afterward. It is not an operation that automatically puts all existing users into G.

If you want to add existing accounts, an approved and clearly scoped membership migration task is required. Do not treat changing the default groups configuration as a bulk group-assignment tool for current users.

### 5.3. Removing a Group from the Default Groups List

Removing G from the default list stops granting G by default for new accounts created via the corresponding paths. It does not automatically remove all previously granted memberships in G.

Existing members may continue receiving G's permissions. To revoke them, address the specific memberships or permission sources, then verify effective permissions.

### Summary Impact Table

| Change | New accounts via default-applying paths | Existing accounts |
|---|---|---|
| Add role to default composite | Can receive new role via composite | Holders of the composite can receive the added role |
| Remove role from default composite | No longer receive role via that path | May lose this inheritance path, but other sources may remain |
| Add group to default groups | Added to group via corresponding mechanism | Not automatically added to group just because this setting changed |
| Remove group from default groups | No longer added by default to that group | Existing memberships do not automatically disappear |
| Change roles of a default group | New members receive permissions per new config | Existing members are also affected because their group's permissions changed |

This table describes standard mechanisms. Import tools, provisioning, federation, or custom flows may handle assignments in their own ways; deployed paths must be checked.

## 6. Inventorying Account Creation Paths

A realm can create users through many sources:

1. User self-registration.
2. Administrators creating accounts in the Admin Console.
3. Provisioning services calling the Admin REST API.
4. First login via an external identity provider.
5. User federation, import, or directory sync.
6. Configuration and user data import.
7. Creating service identities or service accounts per client configuration.

Do not test self-registration once and conclude all other paths share the same initial permission set. Sources can have distinct mappers, externally assigned groups, or different default handling.

For service accounts, inspect effective roles and service tokens separately. Do not assume a rule applying to "new users" is irrelevant to machine identities, or that successful client authentication suffices for business authorization.

An inventory table might look like:

| Creation source | Actual permission set after creation | Additional sources beyond defaults | Responsible party |
|---|---|---|---|
| Self-registration | Verified baseline | Required actions, separate approval | Identity management team |
| HR provisioning | Baseline and permissions per approved profile | Unit-based groups | HR and access governance |
| Partner broker | Baseline per tested flow | Controlled mappers | Partner integration owner |
| Data import | Depends on import bundle and execution method | Pre-existing assignments in data | Data migration team |
| Service account | Depends on service identity config | Separately granted service roles | Integration system owner |

Do not let an external source write privileged attributes or groups directly merely because it is called a "trusted identity source." Trust levels must be defined per data type and granted permission.

## 7. Risks When Default Permissions Are Overly Broad

### 7.1. Self-Registration Becomes Business Permission Granting

Suppose self-registration is open and `/departments/finance` is set as a default group. This group has `billing-api:invoice-reader`.

```text
Register account
  -> joins finance group
  -> receives invoice-reader
  -> token has role per scope and mapper
  -> API allows reading invoices if remaining conditions permit
```

Creating an identity does not prove the registrant is a finance employee. If the API lacks additional restrictive conditions, this is an unintended privilege grant path.

Email verification does not fix this mistake either. A user can prove they control an email address without having been approved to join a department or access that data.

### 7.2. Data Export Permissions Treated as Ordinary Read Permissions

`reader` and `exporter` can differ significantly in impact. Bulk export can take far more data out of the system than reading individual records.

Do not add export roles to the baseline merely so new users avoid hitting an error on a utility screen. Design an appropriate onboarding experience instead of granting broad privileges to everyone.

### 7.3. Nested Composites Obscuring Permissions

```text
default-roles-company
  -> employee-baseline
      -> reporting-api: report-reader
      -> operations-suite
          -> admin-api: configuration-editor
```

The name `employee-baseline` sounds restrictive, yet the resulting permissions can be broad. When reviewing default roles, expand composite layers and preserve exact role identities per client.

### 7.4. Group Paths Interpreted Too Broadly by Applications

An application might check "user belongs to branch `/staff`" to grant permissions. A default group `/staff/pending` could accidentally satisfy that condition even though the group itself has no business roles assigned.

Inspect the application's actual policy. Renaming a group to `pending` does not automatically make the application understand pending-approval status.

### 7.5. Retroactive Privilege Expansion via a Small Change

Adding a role to the default composite or changing a default group's roles can affect many existing accounts. This is a bulk permission change, even if the admin UI requires only a few clicks.

Assessment scope must include users, service accounts, and higher-level composites or related permission sources.

## 8. Designing a Minimal Baseline

A reasonable baseline should contain only permissions that every principal within the default-receiving scope genuinely needs before separate business confirmation.

For realms with public registration, the baseline may include necessary personal account management capabilities and access to the onboarding completion flow, per system configuration. It should generally not include permissions to read private business data merely because a user created an account.

### Questions to Evaluate Each Default Permission

1. Should a person outside the organization who just registered be allowed to hold this permission?
2. Should a user with an unverified email be allowed to hold this permission?
3. Should an account created from a new partner receive this permission?
4. If new accounts are created in bulk, what is the impact of this permission?
5. Can the permission be granted after a specific approval instead of by default?
6. Are any administrative permissions or data export rights pulled in indirectly?
7. Which applications consume that permission and who has authority to change its meaning?

Not every baseline permission necessarily becomes usable before verification. Required actions and authentication flows can block users from proceeding, but you should not rely on assumptions about a single flow to justify a broad baseline. The realm may have other flows or clients.

### Separating Pending Status from Business Permissions

Example:

```text
On account creation:
  -> minimal baseline
  -> group /onboarding/pending, if needed for operations
  -> appropriate required actions

After approval:
  -> remove pending membership if workflow requires
  -> add groups per confirmed job function
  -> grant needed business permissions
```

Pending groups should not contain business roles. If an application uses a pending group to guide UI routing, ensure API allow decisions do not rely on an overly broad parent group path.

## 9. Realm-Level Defaults Are Not Per-Tenant Permissions

In a realm shared by multiple tenants, default groups are a realm-wide setting, not a rule that automatically determines which tenant each person has been approved for.

Incorrect example:

```text
Realm: customers
Default group: /tenants/tenant-a/members
```

Someone registering for tenant B could be placed into tenant A's group if the user-creation flow applies this default without appropriate handling.

A better design must verify the tenant relationship through an authoritative source, such as a valid invitation, tenant admin approval, or verified provisioning data. Only then should scoped membership be granted.

At the API, decisions must still check the resource's tenant. A shared `project-reader` role does not by itself express which tenant's projects a user may read.

If using separate realms per tenant, you must still inspect each realm's baseline and how configurations are cloned. A realm template containing broad default permissions can replicate the flaw across many tenants.

## 10. Default Roles vs. Full Scope Allowed

These two settings can combine to produce broad impact, yet they operate at two different layers.

```text
Default role or group
    -> principal receives permissions

Role scope and Full Scope Allowed
    -> which effective roles are allowed to appear in tokens

Protocol mapper
    -> specific claims in the token

API
    -> verifies token, roles, and data scope
```

Disabling Full Scope Allowed can help keep tokens from carrying unrelated permissions. It does not revoke roles granted by default to users.

Similarly, enabling Full Scope Allowed does not create roles a principal lacks, but can allow many existing permissions to enter tokens when corresponding mappers apply.

Fix issues at the right layer:

- Permission should not be granted to every account: fix default grant sources and related assignments.
- Token should not carry another API's roles: fix role scope and mappers.
- API accepts tokens for the wrong target: fix audience checks.
- User with a role reads another tenant's data: fix resource scope policy.

## 11. Workflow for Reviewing a Realm's Default Permissions

### Step 1: Identify the Active Baseline

Inspect the realm's default role, its composite members, and the default groups list. Do not assume from a name that a role definitely holds no privileges.

Record full role identities:

```text
realm: company
default parent role: default-roles-company

component roles:
  realm-role: baseline-member
  client: account / role: <required-account-management-role>

default groups:
  /onboarding/pending
```

This example only illustrates how to record findings. The role catalog of the account management client must be checked against the actual deployment.

### Step 2: Expand All Permission Grant Paths

For the default composite and each default group:

- Expand nested composites.
- Check roles received through related parent-child group relationships.
- Check which groups or attributes applications consume directly.
- Look for administrative roles, sensitive write permissions, and data export permissions.
- Distinguish same-named roles across different clients.

### Step 3: Verify Actual Principals

Create test accounts from every deployed creation path. For existing accounts, check which default roles and memberships they retain from earlier configurations.

Do not modify the baseline directly on the sole administrative account for testing. Ensure valid administrative access remains available in the test environment and change plan.

### Step 4: Inspect Tokens and Application Behavior

Obtain a fresh token for the right client and flow. Check issuer, audience, role claims, group claims, and scopes against the contract.

Then call actual APIs to verify both allowed and denied cases. The UI hiding a button does not prove the API blocks the permission.

### Step 5: Record Findings by Permission Source

A useful finding should identify:

```text
Permission: billing-api:invoice-reader
Source: default-roles-company -> employee-baseline -> invoice-reader
Who is affected: principals holding the composite and corresponding new accounts
Recommendation: remove from baseline, grant via approved group
Further checks: old tokens, direct assignments, and permissions from other sources
```

Do not merely write "default permissions are too broad" without specifying the concrete grant path.

## 12. Migrating from a Broad Baseline to a Minimal Baseline

Suppose previously every user received `orders-api:order-reader`, but now only approved operations department members may read orders.

A plan might include:

1. Identify the list of eligible people from the authoritative business source.
2. Create or standardize a separate group granting `order-reader`.
3. Assign memberships for eligible, approved individuals.
4. Test tokens and behavior for both eligible and ineligible groups.
5. Remove the role from the default composite or remove the corresponding default grant path.
6. For permissions originating from a default group, clean up old memberships that need revocation via a separate task.
7. Find and address direct assignments or other composites still granting unintended permissions.
8. Apply the handling plan for tokens, sessions, and revocation timing.
9. Reconcile new and existing accounts after the change.

Exact ordering depends on minimizing disruption versus urgency. When active privilege exposure is severe, prioritize blocking access paths rather than leaving broad permissions open while waiting for the entire migration to finish.

### Do Not Equate Configuration Changes with Data Cleanup

Two tasks usually must be performed together:

| Task | Purpose |
|---|---|
| Edit default roles or default groups list | Prevent configuration from continuing to create erroneous grant paths |
| Edit existing role mappings or memberships | Remove invalid permissions on already-affected accounts |

Doing only one of the two can leave a gap: either existing users keep the permission, or new users continue receiving broad permissions.

## 13. Old Tokens and Revocation Timing

An already-issued access token may still contain roles granted by the old baseline. Changing default roles or memberships does not directly edit that JWT's contents.

If the API validates tokens locally by signature and expiration without an appropriate revocation mechanism, old tokens may continue to be accepted until expiration.

Therefore, after default permission changes, verify:

- Whether effective roles in Keycloak are now right.
- Whether new tokens still contain unwanted permissions.
- Until what time old tokens are accepted by APIs.
- How refresh, Keycloak sessions, and application sessions are handled.
- Whether offline access or API keys outside Keycloak require separate handling.

Logging users out may be a necessary step, but do not assume a single logout call immediately invalidates every access token or self-managed session across all applications. Inspect the actual integration and the system's revocation timing requirements.

## 14. Recommended Test Matrix

Use a test realm and independent accounts to isolate effects.

| Case | Action | What to verify |
|---|---|---|
| New user | Create after minimal baseline is set | Has only expected baseline permissions |
| Existing user holding default composite | Add a low-impact test role to composite | Understand impact via composite relationship, no re-assignment needed |
| Existing user not holding composite | Observe same change | Do not assume all existing accounts behave identically |
| New default group | Add group to list then create user | New user receives membership via corresponding mechanism |
| Pre-existing user | Change only default groups list | Not automatically given membership by this setting |
| Remove group from default list | Create more users and check existing ones | New users no longer receive default membership; old users may remain in group |
| Change group roles | Add or remove a test role | Current members are affected via the group |
| Broker and provisioning | Create via each actual flow | Discover additional mappers or assignments |
| Different tenant | Try accessing resource outside membership | API denies despite shared action role |
| Pre-change token | Call API with old and new tokens | Measure window during which old permission remains accepted |

Test roles must have controlled impact in a test environment. Do not add administrative permissions to the baseline of a realm serving real users just to observe behavior.

## 15. Handling a Broad Default Permissions Incident

For example, discovering that default group `/all-users` unexpectedly grants `reporting-api:report-exporter`.

### Stop Ongoing Misprovisioning

Identify and fix the configuration source, including the default groups list, group roles, related composites, and provisioning sources that could overwrite settings. If you only edit one place manually while a sync tool keeps the old configuration, the permission may be re-granted.

### Scope Affected Accounts and Access

Identify users or services that received the permission from that source, the relevant timeframe, and remaining permission paths. Check export-feature usage events if the system collects sufficient evidence.

Do not conclude "no leakage occurred" merely because Keycloak logs do not record report-export operations. That business activity typically requires evidence from the corresponding application.

### Revoke with Proper Scope

Remove invalid grant paths, address old memberships or role mappings, and handle tokens and sessions according to urgency. Eligible individuals can be re-granted permissions through a separate approved workflow.

There is no need to delete entire accounts just to revoke one role. Nor should you keep permissions for everyone merely because identifying who needs them is hard; use business sources and data owners to decide.

### Prevent Recurrence

Add pre-deployment configuration checks, document baseline owners, and include default permissions in periodic reviews. A change to the default composite or default groups must be reviewed as an authorization change, not merely an onboarding tweak.

## 16. Configuration Governance and Evidence

A baseline should have specific owners. For each default role or group, know:

- Why every principal in the default-receiving scope needs it.
- Which effective permissions are pulled in.
- Which applications consume the related role, group, or claim.
- Who has authority to approve changes.
- How new accounts and existing accounts are verified.
- Conditions and timelines for revocation handling.

If managing realms via configuration-as-code or automation tools, review default-permission changes in the same deployment workflow. Do not treat a one-line addition of a role to a composite as low-risk simply because the diff is small.

Record admin events and retain evidence per operational needs. Evidence should show before and after configuration, actor, impact scope, and verification results. Do not put tokens, passwords, or unnecessary personal profiles into change records.

## 17. Common Mistakes

| Mistake | Consequence | Correction |
|---|---|---|
| Adding business permissions to default roles for convenience | Every account receiving the baseline may gain access | Grant via approved groups or targeted approval |
| Assuming default roles only affect new users | Misses privilege expansion for existing composite holders | Assess all principals holding the composite |
| Removing default group and trusting old memberships are gone | Existing users retain permissions | Clean up memberships and verify effective permissions separately |
| Inspecting only direct roles on a group | Misses permissions via parent groups or composites | Expand all inheritance paths |
| Treating verified email as proof of job function | Outsiders can receive internal permissions | Separate contact-identity verification from business approval |
| Making one tenant's group a global default | Accounts can enter the wrong tenant | Confirm membership via an authoritative source |
| Adjusting scope instead of revoking roles | Permission still exists and can leak via other clients | Fix grant source and token scope at the right layer |
| Testing with an admin account holding many privileges | Results do not prove the baseline | Use a fresh independent account and test deny cases |
| Changing config only without reconciling old data | Previously granted permissions remain | Perform both preventing new grants and revoking backlog |
| Believing old tokens update automatically | Revocation is slower than required | Verify tokens, sessions, and blocking at the API |

## 18. Self-Assessment Questions

1. Why do default roles and default groups not affect existing accounts in the same way?
2. If you remove a group from the default list, do existing members immediately lose the group?
3. If `invoice-approver` is added to the default composite, which principals must be assessed for impact?
4. Why can a default group with no direct roles still create business permissions?
5. Does disabling Full Scope Allowed revoke roles assigned by default?
6. In a multi-tenant realm, what data proves a person is permitted to join a tenant instead of merely self-declaring the tenant?
7. When narrowing a baseline, why must you check both old tokens and new tokens?
8. What steps are needed beyond editing configuration if permissions were broadly granted for months?

Default permissions are an authorization decision at scale. Keep the baseline small enough to be safe for an account lacking business approval, understand inheritance paths, and separately test impact on new users, existing users, and service identities. When business permissions are granted through targeted workflows, onboarding remains smooth while access scope stays controllable.