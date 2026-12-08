# Managing Accounts, Roles, Tenants, and Inter-Entity Relationships

## Lesson Objectives

Test data determines whether a test can accurately verify product behavior. For multi-customer or multi-organization systems, creating just a few sample accounts is not enough. The team must model users, accounts, roles, permissions, tenants, and inter-entity relationships so they accurately reflect business rules, while enabling verification of access controls, data boundaries, and integrity.

In the VALIDATION_TESTING_STRATEGY, test data should be designed as part of the test scope. Every fixture must answer: who is performing the action, which tenant do they belong to, what role do they hold, which data are they permitted to operate on, and are relationships between records valid. A well-designed dataset produces both allowed and denied cases, normal and exceptional cases, and can be reproduced across multiple runs.

After this lesson, learners can:

- Distinguish accounts, user identities, roles, permissions, and tenants.
- Model relationships among users, tenants, roles, and business entities.
- Design data to verify access control and cross-tenant data isolation.
- Create fixtures representing one-to-one, one-to-many, and many-to-many relationships.
- Test valid, invalid, boundary, and missing reference data cases.
- Manage synthetic data, sensitive data, lifecycle, and reproducibility.
- Build scalable, independent, and easily diagnosable datasets for automated testing.

## 1. Why Manage Account Data and Entity Relationships?

A customer management system, SaaS platform, or enterprise application typically has many interconnected object types. A user may belong to multiple organizations; each organization has its own permission policies; a role may grant multiple permissions; a profile or order belongs to a tenant; a user may be assigned to handle multiple profiles.

If test data contains only one admin account and one simple record, the test suite struggles to catch defects such as:

- A user in tenant A reading profiles belonging to tenant B.
- A user with a staff role performing an admin-only operation.
- A user assigned two conflicting roles where the system handles the conflict incorrectly.
- A disabled account still accessing data via an old session.
- A child record attached to a different tenant than its parent record.
- Deleting a user destroying transaction history that should be retained.
- A many-to-many relationship being duplicated or improperly revoked.
- A query filtering only by ID while omitting the tenant condition.
- Inconsistent seed data causing tests to depend on execution order.

These defects typically lie at the boundaries between identity, permissions, and data relationships. Therefore, test datasets must describe multiple tenants, multiple users, multiple roles, and meaningful relationships rather than creating isolated records.

## 2. Distinguishing Core Data Concepts

The following concepts are related but should not be conflated:

| Concept | Meaning | Example |
|---|---|---|
| User / Person | Human subject or identity recognized by the system. | Employee Nguyen A, customer B. |
| Account | Login credentials and access state of an identity in the system. | Active, locked, or pending-activation account. |
| Tenant | Data and configuration space of a customer, organization, or unit sharing the platform. | Company Alpha, Company Beta. |
| Role | Responsibility group or set of permissions assigned to a user within a scope. | Tenant Admin, Manager, Staff, Viewer. |
| Permission | Specific action permitted on a resource type or data scope. | order.read, order.approve, user.manage. |
| Membership | Relationship indicating which tenant a user belongs to and in what state. | User 12 is a Manager at tenant Alpha. |
| Resource | Business object that a user can view or act upon. | Order, invoice, customer profile. |
| Relationship | Link between entities, potentially carrying its own attributes and rules. | User assigned to profile; order belonging to customer. |

One person can have a single identity yet multiple memberships. Their role may differ in each tenant. For example, the same person is an administrator in organization Alpha yet only a viewer in organization Beta. Therefore, roles usually need to be tied to a membership or resource scope rather than always stored as a global account attribute.

### 2.1. Identity, Authentication, and Authorization

These three concepts must be clearly separated:

- **Identity:** identifies who is using the system.
- **Authentication:** verifies whether the user can prove their identity.
- **Authorization:** determines whether the authenticated identity is allowed to perform an action on a specific resource.

Testing successful login does not prove authorization works correctly. A valid account may still be forbidden from viewing another tenant's data. Datasets should allow testing authentication, account state, membership, role, permission, and resource scope separately.

### 2.2. Tenant as a Data Boundary

In multi-tenant architectures, a tenant typically represents a customer or organization sharing application infrastructure. Each tenant can have its own users, configurations, data, and policies.

Common storage models:

- **Separate database per tenant:** high isolation, but more complex operational management.
- **Separate schema per tenant:** separation at schema level while sharing one database.
- **Shared tables with `tenant_id`:** records carry a tenant identifier and queries must filter to the proper scope.

Each model carries different risks. With shared tables, omitting the tenant condition in a query can leak data. With separate databases or schemas, connection routing or tenant configuration errors can send requests to the wrong place. Testing must reflect the product's actual model.

## 3. Modeling Relationships Between Entities

Test data should follow the same relationships and constraints as the system. Invalid relationships can cause tests to fail due to bad fixtures or mask product bugs.

### 3.1. One-to-One, One-to-Many, and Many-to-Many Relationships

| Relationship type | Meaning | Example | Risks to test |
|---|---|---|---|
| One-to-one (1:1) | One entity links to at most one other entity within the specified scope. | User and personal profile. | Duplicate creation, missing profile, or wrong link. |
| One-to-many (1:N) | One parent entity has multiple child entities. | Tenant has many memberships; customer has many orders. | Orphaned child records, bad foreign keys, missing tenant filter. |
| Many-to-many (N:M) | Multiple entities on both sides can link via a join table. | Users join multiple tenants; roles assigned to multiple memberships. | Duplicate relationships, improper revocation, or out-of-scope permissions. |

### 3.2. Relationships with Their Own Attributes

A relationship is not always just two foreign keys. A Membership may contain:

- Membership status: invited, active, suspended, removed.
- Start date and end date.
- Inviter or approver.
- Role within the tenant.
- Group or department.
- Invitation acceptance flag.
- Permission grant source or reason for change.

When a relationship carries attributes, model it as a distinct entity rather than storing a simple list inside User. This enables clear testing of the relationship's state and history.

### 3.3. Illustrative Relationship Diagram

~~~mermaid
erDiagram
    USER ||--o{ MEMBERSHIP : joins
    TENANT ||--o{ MEMBERSHIP : contains
    MEMBERSHIP ||--o{ MEMBERSHIP_ROLE : has
    ROLE ||--o{ MEMBERSHIP_ROLE : assigned
    ROLE ||--o{ ROLE_PERMISSION : grants
    PERMISSION ||--o{ ROLE_PERMISSION : included
    TENANT ||--o{ CUSTOMER : owns
    CUSTOMER ||--o{ ORDER : places
    USER ||--o{ RESOURCE_ASSIGNMENT : assigned
    ORDER ||--o{ RESOURCE_ASSIGNMENT : linked
~~~

The diagram illustrates an example model: users can join multiple tenants; each membership can hold one or more roles; roles link to permissions; business data belongs to a tenant. A specific system may use a different structure, but boundaries and invariants must be equivalently defined.

## 4. Designing Test Data for Multiple Tenants

To test tenant isolation, at least two independent tenants and distinguishable resources are required. With only one tenant, it is impossible to prove the system prevents cross-tenant access.

A baseline dataset may include:

| Code | Tenant | User | Membership | Role | Resource |
|---|---|---|---|---|---|
| A1 | Alpha | Alice | Active | Tenant Admin | Customer A, order A |
| A2 | Alpha | An | Active | Staff | Customer A2, order A2 |
| A3 | Alpha | Anh | Suspended | Manager | Cannot act while suspended |
| B1 | Beta | Binh | Active | Tenant Admin | Customer B, order B |
| B2 | Beta | Bao | Active | Viewer | Read-only on Beta resources |
| C1 | Gamma | Chi | Invited | Staff | Membership not yet activated |

This data enables testing:

- Alice can administer tenant Alpha but cannot access Beta.
- An can perform Staff actions inside Alpha.
- Anh holds the Manager role, but membership is Suspended and therefore cannot act.
- Binh has administrative rights in Beta but none in Alpha.
- Bao can only view Beta resources, not edit them.
- Chi has not activated membership and therefore cannot access tenant Gamma.

### 4.1. Testing Same-Tenant and Cross-Tenant Access

For each resource type, include both valid and invalid cases:

| Subject | Resource | Expected result |
|---|---|---|
| Alice (Alpha Admin) | Alpha order | Allowed per admin permissions. |
| An (Alpha Staff) | Alpha order permitted for viewing | Allowed. |
| An (Alpha Staff) | Alpha user management action | Denied if lacking permission. |
| Alice (Alpha Admin) | Beta order | Denied or not found per API policy. |
| Binh (Beta Admin) | Alpha order | Denied. |
| Bao (Beta Viewer) | Read Beta order | Allowed. |
| Bao (Beta Viewer) | Edit Beta order | Denied. |
| Anh (Alpha Manager, Suspended) | Alpha order | Denied due to inactive membership. |

Check direct ID access, list queries, search, data export, attachment downloads, and auxiliary APIs. Filtering by tenant on the list screen is insufficient if detail or export endpoints can still access out-of-scope data.

### 4.2. Do Not Check Only the HTTP Response

When cross-tenant access is denied, verify data is not leaked through:

- Response body content.
- Error messages containing the resource's name or details.
- Metadata, record counts, or search suggestions.
- Export files or download URLs.
- Logs or events dispatched to unauthorized consumers.
- Caches shared across tenants.

Depending on product policy, the API may return 403 or 404. What matters is consistent behavior and no unauthorized information disclosure. Tests should check both status codes and relevant side effects.

## 5. Designing Role and Permission Matrices

Roles group permissions by responsibility. However, role names alone do not prove permissions are right. The team needs a permission matrix specifying which actions are allowed on which resources and within which scopes.

### 5.1. Basic Permission Matrix

Example for an order management application:

| Action | Viewer | Staff | Manager | Tenant Admin |
|---|---:|---:|---:|---:|
| View orders in tenant | Yes | Yes | Yes | Yes |
| Create order | No | Yes | Yes | Yes |
| Edit another user's order | No | By rule | Yes | Yes |
| Approve order | No | No | Yes | Yes |
| Refund | No | By delegation | Yes | Yes |
| Manage members | No | No | By scope | Yes |
| Change tenant settings | No | No | No | Yes |

This matrix is an example. Actual permissions must come from product policy. If permissions depend on resource ownership, department, monetary limits, or transaction status, add those conditions.

### 5.2. Testing Permissions by Action and Scope

A user may have `order.update` permission, yet only on orders they manage or within a specific group. Therefore, testing must distinguish:

- Function-level permission.
- Resource-type permission.
- Tenant-level permission.
- Specific-resource permission.
- Permission in the current business state.
- Permission within time or monetary limits.

For instance, a Manager can approve orders belonging to their tenant, but cannot approve cancelled orders or orders belonging to another tenant.

### 5.3. Inherited and Conflicting Permissions

If the product supports multiple roles, the team must determine how permissions merge:

- Are permissions additive or governed by precedence rules?
- Can an explicit deny override a permission granted by another role?
- Does a tenant-level role apply to every resource in the tenant?
- When do temporary permissions expire?
- Does revoking a role take effect immediately or after session refresh?

Do not assume multiple roles are always purely additive. Test according to agreed policy, especially when deny rules, temporary permissions, or inherited permissions exist.

## 6. Testing Account and Membership Lifecycles

Accounts and memberships have independent lifecycles. An account may be active while its membership in one tenant is suspended. Conversely, a user may have a tenant invitation without an activated account yet.

### 6.1. Account States

Common states:

- Pending activation: awaiting activation.
- Active: currently active.
- Locked: locked due to security policy.
- Disabled: deactivated.
- Password reset required: requires password change.
- Deleted or anonymized: deleted or anonymized per policy.

### 6.2. Membership States

- Invited: invited but not yet accepted.
- Active: currently a member.
- Suspended: temporarily suspended.
- Removed: removed from the tenant.
- Expired: membership access has expired.

Test combinations of account and membership states. Examples:

| Account | Membership | Expected result |
|---|---|---|
| Active | Active | Can access if permissions match. |
| Active | Suspended | Cannot access that tenant. |
| Disabled | Active | Cannot log in or perform actions. |
| Pending | Invited | Can only execute invitation acceptance flow if policy permits. |
| Active | Removed | No longer has permissions in the tenant. |
| Locked | Active | Cannot use the account during the lock period. |

### 6.3. Login Sessions and Permission Revocation

Changes to account or membership state may require invalidating active sessions or tokens. Testing should verify:

- Locked accounts cannot establish new sessions.
- Suspended membership revokes access to the corresponding tenant.
- Role revocation takes effect within the specified timeframe.
- Old tokens do not continue granting out-of-policy permissions.
- Users can still access other tenants if their account and memberships in those tenants remain valid.

The last case is especially important for multi-tenant users: suspension in one organization does not necessarily mean disabling the entire identity.

## 7. Designing Fixtures for Entity Relationships

A fixture is a dataset and state created to serve one or more tests. Fixtures must be small enough to understand, realistic enough to test, and reproducible.

### 7.1. Building in Business Clusters

Rather than creating isolated records, create a cluster comprising:

1. Tenant.
2. User and account.
3. Membership.
4. Roles and permissions.
5. Customer or business object.
6. Tenant-owned resources.
7. Assignment or ownership relationships.

Data clusters help readers see context clearly. However, avoid creating the entire system for each test when a test only needs a small portion. Build fixtures by objective and include only relevant entities.

### 7.2. Using Factories or Builders

Illustrative example in Java:

~~~java
Tenant alpha = tenantFactory.create("tenant-alpha");
User alice = userFactory.createActive("alice@example.test");
Membership membership = membershipFactory.create(
    alice,
    alpha,
    MembershipStatus.ACTIVE
);
membershipRoleRepository.assign(membership, Role.TENANT_ADMIN);

Customer customer = customerFactory.createInTenant(alpha);
Order order = orderFactory.createFor(customer);
~~~

Factories must keep foreign keys, tenants, and states consistent. Tests should visibly show critical attributes such as tenant, role, and membership status rather than letting helpers implicitly set values that affect outcomes.

### 7.3. Safe Default Data

A builder can provide valid defaults to reduce boilerplate, but defaults should not grant the highest privileges or attach every entity to one shared tenant. Overly permissive defaults can cause tests to pass accidentally because accounts have unnecessary rights.

Follow these principles:

- Default role is the least privilege needed.
- Tenant must be explicitly specified for tenant-owned data.
- Account and membership states must be visible when relevant.
- Test IDs and emails must be unique or namespaced.
- Relationships are created explicitly without relying on leftover data.
- Each test creates only the data needed for its objective.

## 8. Testing Integrity and Abnormal Relationships

Beyond access control, test data rules that ensure valid relationships.

### 8.1. Foreign Keys and Orphaned Records

Cases to test:

- Membership must not reference a non-existent user or tenant.
- Order must not reference a deleted customer in a way that violates policy.
- Assignment relationship must not attach to a non-existent resource.
- Assigned role must exist and be permitted within the tenant.
- Deleting a tenant must handle child records per retention or deletion policy.

### 8.2. Duplicate Relationships

If a user may only have one active membership per tenant, verify the uniqueness constraint. If a membership cannot be assigned the same role twice, the system must reject or handle it idempotently per design.

Example cases:

- Creating a duplicate membership for the same user and tenant.
- Assigning the same role multiple times.
- Adding a user to the same group twice.
- Creating two conflicting ownership links for a single-owner resource.
- Assigning one resource to two different tenants.

### 8.3. Relationships Changing Over Time

Some relationships require history instead of overwriting. For example, an order changes assignee or an employee transfers departments. Testing should verify:

- Historical records are retained per policy.
- Current relationship is updated accurately.
- Historical reports reflect effective dates.
- Revoking a relationship does not accidentally delete the resource.
- Start/end times do not leave illegal gaps or overlaps.

### 8.4. Soft Deletion and Anonymization

Deleting a user or tenant may not mean deleting all related data. The system may need to retain transaction history, audit logs, or profiles under retention obligations. Tests must distinguish:

- Disabling an account.
- Removing a membership.
- Soft-deleting an entity.
- Anonymizing personal data.
- Hard deletion when permitted.
- Retaining necessary business data.

Do not write fixture cleanup that deletes all related records if that does not reflect product policy. Test data must be cleaned up safely, while product deletion logic must be tested against its own rules.

## 9. Testing Queries and Tenant Boundaries

In a shared-table model, every query accessing resources must apply tenant scoping per policy. Testing should cover both read queries and write operations.

### 9.1. Reads and Search

- Lists return only resources within the current tenant.
- Detail lookups by ID do not cross tenant boundaries.
- Filters, search, pagination, and sorting do not mix data.
- Aggregated counts and dashboards do not include other tenants' data.
- Exports and reports include only the permitted scope.

### 9.2. Writes and Updates

- Creating a resource must attach it to a valid tenant.
- Clients cannot supply an arbitrary `tenant_id` to write into another tenant.
- Updates cannot change a resource's tenant if policy forbids it.
- Parent-child record relationships must remain in the same tenant scope when required.
- Bulk operations must not affect IDs outside the tenant.

### 9.3. Background Jobs and Caches

Tenant boundaries do not apply only to synchronous requests. Verify:

- Background jobs carry the correct tenant context when executing.
- Events or messages include tenant identifiers and are verified by consumers.
- Cache keys distinguish tenants when data is tenant-dependent.
- File or object storage uses tenant-appropriate paths and access controls.
- Search indexes and reports partition data properly.
- Retries or dead-letter processing do not lose tenant context.

An API test passing does not prove all background jobs and caches isolate correctly. Select tests at high-risk boundaries.

## 10. Synthetic Data and Protecting Sensitive Information

Test data must be realistic without creating exposure risks. Prefer synthetic data generated specifically for testing.

### 10.1. Principles for Generating Synthetic Data

- Use simulated names, emails, phone numbers, and addresses with test-reserved domains or ranges.
- Do not use production passwords or real secrets.
- Generate validly formatted data to test flows without colliding with real personal data.
- Intentionally generate boundary values and invalid data.
- Use IDs easily identifiable in logs without containing personal info.
- Control seeds to reproduce the same dataset.
- Label or namespace test data to avoid confusion with real data.

### 10.2. When Near-Real Data Is Needed

If testing volume, distribution, or production-like structures is required, use statistically generated synthetic data or properly anonymized data. Assess re-identification risk and policy compliance before use.

Do not treat renaming fields as full anonymization if other fields can still identify an individual. Likewise, do not place sensitive data into logs, screenshots, reports, or CI artifacts.

## 11. Test Data Lifecycle

Test data requires a process from creation to cleanup:

1. **Design:** identify entities, relationships, states, and constraints to test.
2. **Create:** use factories, builders, seeds, or versioned fixtures.
3. **Scope:** assign namespaces, tenants, or run IDs for isolation.
4. **Verify:** validate fixtures before running the main test.
5. **Use:** allow only owning tests or designated test groups to operate on them.
6. **Collect evidence:** save necessary reference IDs, states, and logs.
7. **Clean up:** delete or reset only test-created resources.
8. **Review:** check for leftover data, outdated fixtures, and schema changes.

### 11.1. Reproducibility and Independence

A test should not depend on data created by another test. Each test must create its own required tenant, users, memberships, and resources, or use clearly managed read-only shared fixtures.

If tests run in parallel, namespaces should include the run ID or worker ID. Cleanup must delete only the current test's namespace. Avoid broad deletion commands across shared tenants that can break other running tests.

### 11.2. Versioned Seed Data

Seeds or factories may change as schemas and business rules evolve. Version fixtures, ensure seed data matches the schema under test, and maintain a controlled update process.

Avoid one giant seed file containing many unrelated entities and states. Split fixtures by purpose—such as `tenant-isolation`, `role-permission`, `membership-lifecycle`, or `relationship-integrity`—for clarity and maintainability.

## 12. Example Dataset for a SaaS System

Suppose a SaaS system serves three organizations: Alpha, Beta, and Gamma. Each organization has its own users and customer data. Some users belong to multiple tenants.

### 12.1. Baseline Data

| Entity | Identifier | Belongs to tenant | State / relationship |
|---|---|---|---|
| Tenant | T-ALPHA | — | Active |
| Tenant | T-BETA | — | Active |
| Tenant | T-GAMMA | — | Suspended |
| User | U-ALICE | — | Account Active |
| User | U-AN | — | Account Active |
| User | U-BAO | — | Account Active |
| Membership | M-1 | T-ALPHA | Alice, Admin, Active |
| Membership | M-2 | T-BETA | Alice, Viewer, Active |
| Membership | M-3 | T-ALPHA | An, Staff, Active |
| Membership | M-4 | T-BETA | Bao, Manager, Active |
| Membership | M-5 | T-GAMMA | An, Staff, Suspended |

Alice has two memberships and two different roles. This allows verifying current-tenant selection and ensuring permissions do not leak from Alpha to Beta. An has a suspended membership in Gamma while remaining active in Alpha.

### 12.2. Representative Test Cases

| Test case | Condition | Expected result |
|---|---|---|
| Create resource in active tenant | Alice selects Alpha and creates a new customer. | Resource belongs to Alpha. |
| Switch tenant | Alice switches from Alpha to Beta. | Permissions recalculate per Beta membership as Viewer. |
| Cross-tenant access | Alice in Beta requests a resource ID belonging to Alpha. | Alpha data cannot be retrieved. |
| Suspended membership | An selects Gamma. | Denied even though global account is Active. |
| Viewer role writes data | Alice in Beta attempts to edit a profile. | Denied per permission matrix. |
| Duplicate role assignment | Assign Manager twice to the same membership. | No duplicate relation created; handled per contract. |
| Cross-tenant parent-child link | Create Beta order attached to Alpha customer. | Rejected or constraint violation. |
| Remove membership | Remove Alice from Alpha. | Alpha permissions revoked; Beta membership remains. |
| Disabled account | Disable Alice. | Cannot log in; memberships do not grant access through disabled account. |

### 12.3. Verifying Data Invariants

Beyond individual cases, the team can verify invariants:

- Every membership references an existing user and tenant.
- No two active memberships exist for the same user-tenant pair if policy requires uniqueness.
- Every role assignment belongs to a valid membership.
- Every resource has a clear tenant owner.
- Relationships between resources and parent entities do not cross tenants if rules require same-tenant.
- Users without an active membership cannot access a tenant.
- Changing membership in one tenant does not alter permissions in another tenant.
- Deletion or deactivation does not destroy history that must be retained.

## 13. Measuring Test Data Quality

Do not measure only the count of accounts or records. Evaluate whether the dataset covers the necessary relationships and risks.

| Metric | Meaning | How to use |
|---|---|---|
| Account state coverage | Are critical account states represented in data? | Detect missing active, locked, disabled, or pending cases. |
| Membership coverage | Is there data for invited, active, suspended, and removed states? | Verify tenant member lifecycles. |
| Role/permission coverage | Do key roles and actions have allow/deny pairs? | Evaluate the permission matrix. |
| Tenant coverage | Are there at least two independent tenants with separate data? | Safeguard tenant isolation. |
| Relationship coverage | Have 1:1, 1:N, N:M, and key relationship states been tested? | Catch linking bugs and orphaned data. |
| Consistency | Do fixtures obey foreign keys, tenants, and business invariants? | Avoid test failures caused by bad self-created data. |
| Reproducibility | Does the same fixture/seed produce the same state? | Support investigation and reruns. |
| Leftover data | Are resources left behind after tests? | Prevent conflicts and rising environment costs. |

A dataset with many records but only one tenant or one role provides no evidence of isolation or authorization. Measure by states, relationships, actions, and boundaries needing protection.

## 14. Common Mistakes

- **Using a single tenant:** makes cross-tenant access testing impossible.
- **Assigning global roles to users:** ignores that a person can hold different permissions in each tenant.
- **Testing only roles without testing resources:** misses ownership, group, or business-state permissions.
- **Using admin accounts for every test:** hides authorization bugs and grants excessive privileges.
- **Creating inconsistent relationships:** fixtures have invalid foreign keys or tenants yet tests still attempt to run.
- **Testing only list APIs:** misses detail endpoints, exports, caches, jobs, and events.
- **Not checking membership state:** an Active account can be mistakenly treated as able to access every tenant.
- **Using production data without controls:** creates privacy and security risks.
- **Using hardcoded IDs in parallel tests:** causes collisions and data conflicts.
- **Overly broad cleanup:** deletes data created by other tests or teams.
- **Not testing permission revocation:** users continue accessing via old sessions or tokens.
- **Counting only fixture quantity:** ignores relationship quality and representativeness.

## 15. Checklist Before Finalizing Test Datasets

- [ ] Entities, keys, and relationships within the test scope have been identified.
- [ ] User, account, tenant, membership, role, and permission are clearly distinguished.
- [ ] At least two independent tenants exist for data isolation testing.
- [ ] Users belonging to multiple tenants with different roles are included if supported by the product.
- [ ] Normal, boundary, and exceptional account and membership states are covered.
- [ ] Permission matrix covers both permitted and denied actions.
- [ ] Data exists to test cross-tenant access across multiple endpoint types.
- [ ] Parent-child, one-to-one, one-to-many, and many-to-many relationships are validly constructed.
- [ ] Duplicate, missing, expired, revoked, or deleted relationship cases exist.
- [ ] Fixtures obey foreign keys, uniqueness constraints, and business invariants.
- [ ] Synthetic data contains no unnecessary sensitive information.
- [ ] IDs, namespaces, and cleanup are safe for parallel execution.
- [ ] Fixtures can be reproduced via controlled seeds or factories.
- [ ] Tests check permissions, returned data, and side effects.
- [ ] Data and fixtures are reviewed when schemas or permission policies change.

## Conclusion

Managing test data for accounts, roles, tenants, and entity relationships must accurately reflect identity, permission, and data ownership boundaries. Create multiple independent tenants, model memberships and roles by scope, test both allowed and denied actions, and protect relationship integrity. Fixtures must be safe, consistent, reproducible, and independent under parallel execution. A purposefully designed dataset helps catch authorization bugs, cross-tenant leaks, invalid relationships, and account lifecycle issues early before they impact real users.
