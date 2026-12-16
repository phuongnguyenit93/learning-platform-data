# Controlling Test Account Permissions by Environment

Test accounts frequently need access to APIs, databases, message brokers, cloud resources, and supporting systems to execute tests. Sharing a single broad-privilege account across all environments means a bug in a test script can modify out-of-scope data, hide authorization defects, or accidentally access production systems. Conversely, configuring permissions arbitrarily in each environment makes test results difficult to compare and trace.

Environment-based permission control defines which identity is permitted to perform which actions on which resources within each environment. Permissions must match the test's objective, follow the principle of least privilege, be time-bound, and be verifiable. Accounts used for unit tests, integration tests, staging, and production must not implicitly share the same permissions or credentials.

In the **VALIDATION_TESTING_EXECUTION_AND_MAINTENANCE** service, account controls keep test suites within their intended scope, protect data and infrastructure, and provide reliable evidence for authorization testing. This lesson covers designing environment-scoped identities, building permission matrices, issuing and revoking credentials, integrating with CI/CD, testing positive/negative permissions, and monitoring drift.

## 1. Objectives of Environment-Based Permission Control

Each test run needs an identity suited to the resources it tests. Permission controls aim to:

- Restrict test impact to the correct project, namespace, tenant, schema, or dataset.
- Prevent tests from accidentally using production credentials.
- Verify the product's authorization behavior across roles.
- Separate read, write, administrative, and operational permissions.
- Limit blast radius when a test script has a bug or a credential is compromised.
- Support reproducibility by recording policy versions and identity context.
- Enable rapid permission revocation when a test run finishes or an account is no longer needed.

A passing test only proves behavior within the permissions it actually exercised. If a test runs under an admin account, it may bypass defects that regular users encounter. Therefore, correct permissions are part of test validity, not merely environment preparation.

## 2. Distinguishing Environments and Trust Levels

Environments typically differ in purpose and trust level:

| Environment | Purpose | Test Account Permissions |
|---|---|---|
| Local/developer | Development and debugging | Restricted to local data and services |
| CI/unit | Fast, isolated testing | Access only to required processes, fixtures, and mocks |
| Integration/test | Verifying component interactions | Scoped to dedicated test schemas, topics, namespaces, and APIs |
| Staging/pre-production | Production-like verification | Roles mirror production but use staging identities and data |
| Production | Serving real users | No routine automated test accounts |

Lower-trust environments must never have default access paths to data or resources in higher-trust environments. For example, CI credentials must never be accepted by a production database simply because the same username or secret was reused.

Staging mirrors production configuration to validate behavior, yet identities and credentials must remain separate. Do not copy production secrets to staging to achieve parity.

## 3. Distinguishing Users, Test Accounts, and Workload Identities

Not every identity in testing is a username/password pair.

- **Human identity:** developer, QA, or operator account for accessing tools under personal permissions.
- **Test persona:** identity simulating a business user type, such as customer, approver, or tenant administrator.
- **Service account:** technical identity for an application or process.
- **Workload identity:** identity issued to a workload running in CI, containers, or cloud platforms.
- **Database principal:** user/role used for database connections.
- **External integration identity:** credential or client identity used to call vendor sandboxes.

Each type has its own lifecycle and policies. Never use a single service account to replace all test personas, as doing so eliminates role-based authorization coverage and makes it difficult for audit logs to identify the actual actor.

## 4. The Principle of Least Privilege

Least privilege requires an account to hold only the permissions needed for its specific task. When designing permissions, ask:

1. Which resources does the test need to access?
2. Which actions are required: read, create, update, delete, execute, or administer?
3. What data scope is required: a single record, schema, tenant, namespace, or project?
4. How long are the permissions needed?
5. Can broad permissions be replaced with a dedicated API or fixture?
6. Can short-lived credentials be used instead of long-lived secrets?

A test account that only reads reporting data should not have record deletion permissions. A migration test may require DDL permissions on a test schema, but does not need server-wide database administration rights. A CI job deploying a test environment does not need organization-wide billing or IAM administration permissions.

Do not grant broad permissions just to bypass permission errors during test setup. If a test requires a special permission, document the reason and scope it to the specific resource.

## 5. Using RBAC and ABAC Appropriately

RBAC (Role-Based Access Control) assigns permissions via roles—for example: reader, editor, approver, administrator. This works well when user groups have relatively stable responsibilities.

ABAC (Attribute-Based Access Control) determines access based on attributes of the subject, resource, action, or context—for example: users can only read records belonging to their own tenant; CI workloads can only access namespaces labeled with the corresponding test-run tag.

Both can be combined:

- Roles define the baseline set of actions.
- Attributes bound resource scope and conditions.
- Environment determines the policy set and trust boundary.
- Context such as time, workload identity, or approvals can add further constraints.

Avoid creating excessive near-duplicate roles when controlled attributes can handle scoping. Conversely, avoid overloading a single generic role with overly complex conditions. Permissions should remain easy to review, test, and audit.

## 6. Building an Environment Permission Matrix

A permission matrix makes clear which identity is allowed to do what. Illustrative example:

| Identity | Local | CI/Test | Staging | Production |
|---|---|---|---|---|
| developer-personal | Local services | Read logs and view results | Read-only when granted | None by default |
| unit-test-process | In-process fixtures | No external credentials needed | Unused | Unused |
| integration-runner | Local dependencies | Read/write dedicated test schemas and topics | Unused | Unused |
| staging-smoke-runner | Unused | Unused | Call smoke APIs under restricted role | Unused |
| release-operator | Unused | Unused | Deployment rights per approval | Separate production workflow permissions |

The matrix must specify concrete resources and actions. For example, "read/write test schema" should specify which schema, which tables, and whether DDL is included. Never treat a cell labeled "Admin" as sufficient detail.

Store the matrix in source control or a reviewed policy repository. Link the matrix revision to each test run to know which permissions were active when the tests ran.

## 7. Separating Technical Accounts from Test Personas

An integration runner may need credentials to bootstrap a test environment. However, business requests inside tests should use dedicated personas.

For example:

- Runner identity: creates a temporary namespace and retrieves endpoints.
- Customer persona: creates orders and views only their own orders.
- Support persona: views information allowed by policy.
- Administrator persona: updates settings within tenant scope.
- Read-only auditor: views history without modifying data.

If all requests use the runner's admin token, tests fail to verify real authorization. The runner should only hold environment orchestration permissions; personas represent business actors in scenarios.

## 8. Designing Goal-Driven Test Personas

Each persona must map to a role or permission set that the test aims to verify.

A persona record should include:

- Stable persona ID.
- Role or permission set.
- Tenant/project/organization scope.
- Account status.
- Allowed environments.
- Fixture or data namespace.
- Owner and lifecycle.
- Secret reference or token retrieval method, never raw secrets.

Example personas:

| Persona | Core Permissions | Test Objective |
|---|---|---|
| customer-basic | Read and edit own resources | Verify ownership boundaries |
| customer-readonly | Read-only access to shared resources | Verify write operations are denied |
| tenant-admin | Administration within tenant | Verify admin scope |
| auditor | Read audit records | Verify absence of write permissions |
| anonymous | No authenticated identity | Verify public/private endpoints |

A persona must not hold elevated permissions merely to set up fixtures. If data setup is required, the runner or fixture service should perform setup using a separate identity before the test scenario executes with the appropriate persona.

## 9. Testing Both Allowed and Denied Permissions

Authorization tests require both positive and negative cases.

Positive cases verify that an actor can perform authorized actions. Negative cases verify that an actor cannot perform unauthorized actions.

Example with tenant boundaries:

| Actor | Resource | Action | Expected Outcome |
|---|---|---|---|
| Tenant A user | Tenant A record | Read | Allow |
| Tenant A user | Tenant A record | Update | Allow if permitted by role |
| Tenant A user | Tenant B record | Read | Deny |
| Tenant A user | Tenant B record | Delete | Deny |
| Auditor | Audit log | Read | Allow |
| Auditor | Business record | Update | Deny |

Do not check only the status code. For denied operations, verify that data was not modified and no side effects were emitted. An API returning 403 while still writing data is a critical defect.

## 10. Distinguishing Authentication from Authorization

Authentication verifies identity. Authorization determines what that identity is permitted to do.

Tests should separate these cases:

- Missing token or credential.
- Invalid signature or malformed token.
- Expired token.
- Token with wrong issuer/audience.
- Valid identity lacking the required role.
- Correct role but wrong tenant/resource scope.
- Role revoked while an old token remains valid.
- Disabled or locked account.

Do not lump all scenarios into a single "access denied" test. Expected responses may differ by contract, and audit events must reflect the exact cause.

## 11. Testing Permissions Across Multiple Layers

An application often enforces controls at multiple layers:

- API gateway or ingress.
- Authentication middleware.
- Application authorization policy.
- Service-to-service permissions.
- Database roles and row-level security.
- Object storage policies.
- Message broker ACLs.
- Kubernetes RBAC or cloud IAM.

Testing at the API layer does not prove the database principal holds least privilege. Conversely, database permission tests do not prove the API enforces tenant boundaries properly. Select layers according to the security boundary under verification.

When multiple layers enforce policies, identify which layer acts as the primary enforcement point and how configuration drift between layers is detected.

## 12. Never Reuse Credentials Across Environments

Credentials for local, CI, test, staging, and production must be separated. Reusing the same password or API key widens the blast radius if a credential is compromised.

Practical rules:

- Separate secret paths or secret identifiers per environment.
- Separate identities per workload and task.
- Never use production tokens in tests.
- Never copy production database passwords to staging.
- Never use the same private key to sign tokens across multiple environments.
- Never put credentials in repositories, test fixtures, or artifacts.
- Never log Authorization headers, cookies, or secrets.
- Revoke credentials when the run or environment terminates.

Even when two environments share the same role names, principal IDs and secret material must differ. Role names may be semantically identical, while identities and trust policies remain bound by environment.

## 13. Managing Secrets and Credentials Safely

Test secrets may include passwords, API keys, client secrets, private keys, database connection strings, signing keys, or tokens.

Manage them via a secret manager or platform security mechanisms. Test code should reference secrets by name or obtain credentials through its assigned identity.

Principles:

- Never commit secrets to source control.
- Never bake secrets into Docker images.
- Never pass secrets via command-line arguments where they can appear in process lists or logs.
- Restrict secret read permissions by workload.
- Mask secrets in CI output.
- Use secret files or in-memory injection as supported by the platform.
- Define rotation and revocation procedures.
- Log audit events when secrets are read or modified.

Never share a single `.env` file across environments if it contains real credentials. Configuration files may hold secret references or variable names; actual secret material must be injected from an appropriate source.

## 14. Preferring Short-Lived Credentials

Long-lived credentials expand the window of exploitation if exposed. When supported by the platform, prefer short-lived tokens or credentials.

Examples:

- CI workloads receive an OIDC token to exchange for a temporary cloud role.
- Kubernetes workloads use time-bounded service account tokens.
- Database access tokens are issued per job.
- Sandbox API tokens are created per test environment and revoked at teardown.

Constrain audience, issuer, subject, repository, branch, or environment in trust policies. Never grant access to every pipeline in an organization when only one workflow requires it.

If long-lived secrets must be used because an external system lacks federation support, define clear owners, scopes, rotation schedules, and revocation procedures.

## 15. Granting Permissions to CI/CD Workload Identities

A CI job is a workload and requires its own identity. Never use a developer's personal access token as the default pipeline credential.

A workload identity policy should constrain:

- Trusted CI provider or issuer.
- Allowed repository/project.
- Allowed branch, tag, or workflow.
- Environment or deployment approvals.
- Token audience.
- Role and resource scope.
- Credential lifetime.
- Permitted actions such as creating test namespaces, reading test secrets, or uploading reports.

Example flow:

~~~text
CI job starts
    |
    v
CI provider issues short-lived identity token
    |
    v
Identity provider validates issuer, audience and subject
    |
    v
Role is granted for the test environment
    |
    v
Job accesses only its namespace and required test secrets
    |
    v
Job ends and temporary credentials expire
~~~

Do not store tokens in artifacts or caches. Do not pass tokens from one job to another without clear need and policy. Each job or stage should receive only the permissions it requires.

## 16. Database Permissions for Test Accounts

Database accounts must be constrained by database, schema, table, and action.

Example separation:

- Test runner bootstrap: create/drop temporary schemas in a dedicated test database.
- Application test principal: holds only required runtime permissions on the test schema.
- Read-only verifier: SELECT on tables or views needing verification.
- Migration test principal: DDL permissions on temporary schemas, with no server-wide privileges.
- Cleanup principal: deletes only resources within its own namespace/run.

Never run an entire integration suite as a database superuser. If tests verify application permissions, connect using the same role the application uses in that corresponding environment.

When using row-level security, fixtures must populate records across multiple tenants and verify actors cannot read out-of-scope data. Test both direct queries and APIs if both are within the threat model.

## 17. Permissions for Kubernetes and Cloud Resources

Integration tests may need to create namespaces, pods, services, buckets, or queues. Grant permissions scoped by resource and namespace:

- Use a RoleBinding within the test namespace rather than a cluster-wide ClusterRoleBinding when unnecessary.
- Use dedicated service accounts per workload.
- Grant only required verbs such as get, list, create, or delete.
- Restrict `resourceNames` where appropriate.
- Disable automatic mounting of service account tokens when pods do not need API access.
- Use cloud roles scoped to the test project/account/resource.
- Never grant organization-level IAM administration rights when a test only needs a single bucket.

A cleanup job must not hold permission to delete every namespace. It should only delete namespaces bearing matching ownership labels or run IDs, and policies must prevent out-of-scope deletions.

## 18. Separating Setup, Execution, and Cleanup Permissions

Different test phases may require distinct permissions:

| Phase | Responsibility | Recommended Permissions |
|---|---|---|
| Setup | Create fixtures, schemas, namespaces | Create within test scope |
| Execute | Call APIs, read/write data per scenario | Minimum runtime permissions |
| Verify | Read outcomes and audit events | Read-only |
| Cleanup | Delete run-owned temporary resources | Delete within namespace/owner scope |

Separate principals if risk and platform capabilities permit. When sharing a single workload identity, still separate role bindings or permission grant windows. This reduces the risk of runtime test code accidentally exercising broad bootstrap privileges.

Do not let test code invoke admin-level cleanup if cleanup runs inside the same process as business tests. Cleanup must verify ownership and run identifiers prior to deletion.

## 19. Reproducible Account and Fixture Provisioning

Test accounts must be provisioned from versioned configurations rather than unrepeatable manual steps.

Provisioning scripts should:

- Be idempotent across repeated runs without creating unintended duplicates.
- Create principals in the proper environment.
- Assign roles and resource scopes according to a manifest.
- Generate or link test personas.
- Attach owner, run ID, or expiration metadata.
- Verify permissions after granting.
- Never print credentials to output.
- Include corresponding revoke/cleanup actions.

For persistent suite accounts, use stable IDs and versioned seed scripts. For ephemeral per-run accounts, add unique namespaces and TTLs to prevent collisions under parallel execution.

## 20. Lifecycle Control: Creation, Renewal, and Revocation

A test account requires a clear lifecycle:

1. Request or policy defines the requirement.
2. Owner and environment are identified.
3. Identity is provisioned with least privilege.
4. Credentials are issued via secret manager or federation.
5. Test run uses the identity and logs the principal ID.
6. Access is reviewed periodically or prior to renewal.
7. Credentials are rotated or revoked upon expiration.
8. Resources and personas are cleaned up per policy.
9. Audit evidence is retained per retention schedules.

Single-use accounts should have short TTLs. Long-lived accounts must have an owner and review schedule. Never leave orphaned test accounts active after a suite or environment is decommissioned.

## 21. Managing Parallel Test Accounts

When multiple test runs execute concurrently, shared accounts and data can cause conflicts.

Risks include:

- Two runs modifying the same account's password or state concurrently.
- One test disabling an account while another test is using it.
- One run's cleanup deleting another run's persona.
- Shared quotas or rate limits being exhausted.
- Audit logs unable to distinguish which run initiated an action.

Mitigation approaches:

- Namespace identities per run.
- Dedicated personas per shard or test.
- Shared read-only accounts when there is no mutable state and policy permits.
- Resource owner tags to keep cleanup strictly scoped.
- Time-bounded locks or leases for non-replicable resources.

Do not share accounts with mutable state across parallel tests without isolation. Account names and data must trace back to the run ID.

## 22. Verifying Environment Permissions with Automated Tests

Permission tests should run as part of the regression suite. Test groups include:

- Roles can perform allowed actions.
- Roles are denied disallowed actions.
- Tenant/resource boundaries are enforced.
- Credentials from environment A are rejected in environment B.
- Expired or revoked tokens are no longer accepted.
- Disabled accounts cannot sign in.
- Service identities cannot perform out-of-scope administrative operations.
- Database principals lack extraneous DDL/DML privileges.
- CI workloads can access only their assigned namespaces and secrets.

For negative cases, verify both the response and post-action state. If DELETE is denied, the record must remain intact. If event publishing is denied, the broker must not receive the message.

## 23. Verifying No Cross-Environment Access

A key verification is confirming credentials cannot cross environment boundaries.

Examples:

- CI/Test tokens are rejected by production issuers.
- Test database users cannot connect to production databases.
- Staging service accounts cannot read production secrets.
- Test namespaces cannot list or delete production namespaces.
- Test runners lack permission to modify organization-level IAM policies.
- Test buckets cannot access production buckets.

Run these checks in controlled environments against explicit policies and endpoints. Never probe production endpoints with test credentials if actions could cause side effects or violate compliance rules. Validate trust policies, run permission simulations, or test staging boundaries using safe platform-supported mechanisms.

## 24. Audit Logs and Traceability

Every sensitive action requires an audit event identifying the actor, resource, action, and outcome.

A useful audit record includes:

- Timestamp and correlation/request ID.
- Principal ID and identity type.
- Environment and workload/run ID.
- Action and resource.
- Policy/role version if supported by the platform.
- Allow/deny decision.
- Reason or matched policy.
- Source IP/workload identity context per policy.
- Delegation/assumed role details if applicable.

Never write access tokens, passwords, private keys, or full secrets into audit logs. Logs need enough metadata for investigation without leaking credentials.

Correlating audit events with test cases and run IDs distinguishes an expected negative-test denial from an unexpected misconfiguration.

## 25. Detecting Permission Drift

Permission drift occurs when actual permissions diverge from reviewed policies—for instance, manually adding a role to an account as a "quick fix" for a test without recording it in the manifest.

Detect drift by:

- Exporting effective role assignments periodically.
- Comparing active policies against permission manifests.
- Auditing principals without known owners.
- Identifying overdue secrets or credentials.
- Alerting on new overly broad role grants.
- Comparing cloud/IAM/RBAC bindings across environments.
- Reviewing active account and service account inventories.
- Checking whether deleted roles still have valid cached tokens or active sessions.

Do not compare role names alone. Compare effective permission sets and resource scopes. Two identically named roles in different environments may have different policies.

## 26. Handling Permission Errors During Test Runs

When a test hits a 401, 403, or database permission error, do not immediately broaden permissions. Investigate in order:

1. Verify the actual identity sent with the request.
2. Check token issuer, audience, expiry, and subject.
3. Verify the target environment endpoint and tenant/resource.
4. Inspect policy decision logs or audit events.
5. Check role bindings and attributes at execution time.
6. Compare expected permissions with effective permissions.
7. Determine whether the fault lies in test setup, policy, credentials, or the application.
8. Update tests or policies through code review if needed.

401 usually relates to authentication, though exact semantics vary by API. 403 typically indicates the identity lacks authorization; some systems deliberately return 404 to avoid disclosing resource existence. Tests must follow the product contract rather than imposing a universal status code across systems.

If permissions are verified correct yet tests remain denied, check token caches, role propagation delays, clock skew, and environment mismatches before changing policies.

## 27. Managing External Sandbox Accounts

Some integration tests call external vendor sandboxes for payments, email, identity, or shipping. Sandbox credentials still must be managed as secrets.

Practices:

- Use separate sandbox accounts per integration/environment.
- Identify quotas, rate limits, and data reset schedules.
- Restrict API scopes if supported by the provider.
- Never use production keys in tests.
- Track expiration dates and rotation procedures.
- Mask tokens and sensitive payloads in logs.
- Store provider account identifiers and credential versions, never secrets.
- Maintain mock/contract test fallbacks when sandboxes are unavailable, clearly recording the test mode.

If a sandbox relies on a shared account, control data and concurrency so parallel runs do not corrupt each other's state. Never treat sandbox credentials as harmless merely because they do not access production.

## 28. Handling Tests Requiring Administrative Permissions

Some tests genuinely need to verify administrative operations such as user creation, role changes, or access revocation. Isolate these tests:

- Use a dedicated environment or temporary tenant.
- Grant admin permissions at the smallest possible scope.
- Use short-lived credentials.
- Restrict test selection and concurrency.
- Record comprehensive audit events.
- Verify cleanup and revocation post-run.
- Never use organization-wide admin rights if actions only apply to a test tenant.

If a test verifies that regular users cannot grant themselves admin roles, execute the test as a regular user and verify denial. Only dedicated setup/verification steps should use an identity authorized to manage fixtures.

## 29. Common Mistakes

**Sharing credentials across all environments:** a single secret leak compromises multiple environments. Separate identities and secrets per environment.

**Using admin tokens for all tests:** tests miss authorization defects. Use scoped, role-specific personas.

**Using personal tokens in CI:** lifecycles are tied to individuals and permissions are often excessive. Use workload identities.

**Broadening permissions to fix failing tests:** masks misconfigurations or authorization bugs. Inspect policy decisions and audit events first.

**Testing only allow cases:** misses privilege escalation and unauthorized access. Add negative tests.

**Checking only 403 status:** overlooks unintended side effects. Verify data state and emitted events.

**Using production data/secrets in staging:** increases data exposure risk. Use isolated identities and fixtures.

**Accounts without owners or expiry:** orphaned principals accumulate privileges. Attach owners, TTLs, and review schedules.

**Global cleanup permissions:** a single script bug can wipe out-of-run resources. Scope cleanup by namespace and owner tags.

**Missing audit context:** makes it hard to tell expected negative denials from misconfigurations. Attach principal, environment, and run ID.

**Sharing mutable test accounts:** parallel tests overwrite each other's state. Isolate personas by run or shard.

**Secrets appearing in logs/artifacts:** credentials can be captured and reused. Mask, redact, and revoke on exposure.

## 30. Test Account Permission Control Checklist

**Identity and Permission Design**

- [ ] Environments and trust boundaries are defined.
- [ ] Human identities, runner identities, and test personas are separated.
- [ ] A matrix of roles, actions, and resource scopes exists.
- [ ] Least privilege and default deny are enforced.
- [ ] Setup, execute, verify, and cleanup permissions are separated where appropriate.
- [ ] Every principal has a designated owner and lifecycle.

**Credentials and Secrets**

- [ ] Dedicated credentials exist per environment.
- [ ] No production secrets are used in tests.
- [ ] Secrets are stored in a secret manager.
- [ ] CI uses workload identity or short-lived credentials whenever possible.
- [ ] Tokens have constrained audience, scope, and expiry.
- [ ] Secrets do not appear in source code, logs, or artifacts.
- [ ] Rotation and revocation processes are established.

**Testing and Auditing**

- [ ] Both positive and negative authorization tests exist.
- [ ] Tenant/resource boundaries are verified.
- [ ] Denied actions are confirmed to produce no side effects.
- [ ] Credentials are verified not to cross environment boundaries.
- [ ] Audit events include principal, environment, and run ID.
- [ ] Effective permissions are reconciled against policy.
- [ ] Test personas and fixtures are isolated under parallel execution.

**Lifecycle and Operations**

- [ ] Provisioning is reproducible and idempotent.
- [ ] Temporary accounts have TTLs.
- [ ] Long-lived accounts have owners and review schedules.
- [ ] Cleanup deletes only run-owned resources.
- [ ] External sandboxes have quotas and secret policies.
- [ ] Permission drift and orphaned principals are detected.

## 31. Operational Principles

Controlling test account permissions by environment requires upholding these principles:

1. **Separate trust boundaries:** each environment has distinct identities and credentials.
2. **Least privilege:** grant only the actions and resource scopes tests require.
3. **Separate runners and personas:** test orchestration permissions must not substitute for business roles.
4. **Test both allow and deny:** verify valid behavior and confirm unauthorized actions are blocked.
5. **Use short-lived credentials:** prefer workload identities and secret managers.
6. **Isolate data and accounts:** avoid shared mutable state across runs.
7. **Owned lifecycles:** enforce explicit provisioning, review, rotation, expiration, and revocation.
8. **Contextual auditing:** correlate principal, environment, action, and run ID.
9. **Detect drift:** compare effective permissions against reviewed policies.
10. **Protect production boundaries:** automated tests must never implicitly hold production access.

A properly configured test account must accurately reflect the role under test and operate strictly within its designated environment. When identities, permissions, secrets, and lifecycles are systematically managed, tests can reliably verify authorization while bounding risk to data and infrastructure.