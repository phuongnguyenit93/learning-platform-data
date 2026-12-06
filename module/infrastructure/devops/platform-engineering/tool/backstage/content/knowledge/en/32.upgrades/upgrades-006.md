# Testing Database Migrations, Auth, and Permission Policies

A Backstage upgrade can simultaneously alter the backend framework, plugins, database schemas, authentication providers, sign-in resolvers, permission policies, and DevOps integrations. A portal that boots cleanly does not prove the upgrade is safe: migrations may lose data or hold prolonged locks; users may log in yet resolve to the wrong identity; permission policies may inadvertently widen access or deny valid actions.

This lesson belongs to the **Upgrades** chapter of the **DEVOPS_BACKSTAGE** module. The module teaches building a developer portal with Software Catalog, ownership metadata, Software Templates, and TechDocs as a self-service experience, practicing plugin development, DevOps tool integration, identity management, and safe portal deployment. This lesson covers testing the three highest-impact areas during an upgrade—database migrations, auth flows, and permission policies—alongside compatibility testing, rollout gates, recovery, and acceptance evidence.

## 1. Objectives and Principles

After completing this lesson, learners will be able to:

1. Inventory plugins, databases, auth providers, resolvers, and permission policies prior to upgrading.
2. Test migrations on a database clone with representative schemas and data.
3. Evaluate schema compatibility, data integrity, locks, migration duration, and rollback feasibility.
4. Test login, callbacks, token validation, sign-in resolvers, sessions, and group mappings post-upgrade.
5. Compare pre- and post-upgrade permission decisions by user, group, action, and resource.
6. Detect security regressions such as unintended admin rights, fail-open policies, or unauthenticated/unprotected endpoints.
7. Establish appropriate release gates, canary/rolling plans, and recovery paths.
8. Preserve sufficient evidence to decide whether to proceed, pause, or roll back/forward-fix.

**Principle:** Test database, auth, and permissions independently first, then test them end-to-end working together. A test checking only whether "the portal opens" verifies only a tiny fraction of an upgrade.

Never run experimental migrations on production, never include real PII or credentials in test reports, and never disable token validation or permission policies to make tests pass. All destructive tests, rejected write tests, or privilege tests must execute on an isolated clone/staging environment or fixtures.

## 2. Defining Scope and Baseline Before Upgrading

Before changing versions, record the current state. This baseline enables accurate comparisons and shows exactly what changed.

### 2.1. Component and Version Inventory

Record:

- Backstage release/version and commit/build identifier.
- Versions of `@backstage/*` packages and third-party plugins.
- Current backend architecture and registered plugins/modules.
- Node.js/runtime, container base image, and package manager versions.
- Database engine/version, database/schema names, extensions, collations, and migration state.
- Catalog providers, locations, entity processors, and refresh configurations.
- TechDocs generator, publisher, and storage backend.
- Scaffolder actions and SCM/CI credentials.
- Auth providers, IdP applications, resolvers, and callback URIs.
- Permission framework, policy implementation, policy config, and custom rules.
- Ingress/base URLs, TLS, secret references, service accounts, and network policies.
- Git, CI/CD, Kubernetes API, object storage, and internal API integrations.

Do not record only direct packages in `package.json`; the lockfile and dependency tree reveal the actual resolved versions. Retain the image digest and lockfile of the currently running release.

### 2.2. Functional Baseline

Select a representative set of operations and record current results:

| Area | Baseline to Record |
|---|---|
| Database/Catalog | Entity counts by kind, processing errors, refresh age, owner/group relationships |
| Database/plugins | Key table sizes, migration state, connection pools, query latency |
| Auth | Login success by provider, callback errors, resolver match/not-found, session behavior |
| Permissions | Allow/deny decisions by action/resource and representative user groups |
| Scaffolder | Task success rates, step failures, created repositories/pipelines |
| TechDocs | Build/publish/read success rates, storage latency, and document coverage |
| Runtime | Request rates, error rates, p50/p95/p99 latency, restarts, CPU/memory |

Baseline figures must be tied to timestamps, environments, and measurement methods. Never use a low-traffic snapshot as the sole benchmark for production peak load.

### 2.3. Defining the Change Matrix

Build a change matrix:

| Component | Before Upgrade | After Upgrade | Risks to Test |
|---|---|---|---|
| Backend framework | Current version | Target version | Plugin registration, APIs/extension points, startup |
| Catalog plugin | Current version | Target version | Schemas, entity processing, provider refreshes |
| Auth plugin/provider | Current config | New config | Callbacks, token claims, resolvers, sessions |
| Permissions | Current policy | New policy | Default decisions, conditions, ownership |
| Database | Current schema | New schema | Migrations, locks, data compatibility |
| Custom plugins | Old APIs | New APIs | Build/runtime compatibility and permissions |
| External integrations | Current contract | New contract | Credential scopes, API versions, timeouts |

Every row needs an owner and test evidence. If a component does not change directly yet depends on the API or schema of a changed component, include it in regression scope.

## 3. Designing a Safe Test Environment

Test environments must mirror production in aspects that affect outcomes, while isolating data and credentials.

### 3.1. Database Clone or Snapshot

Create a database clone from a representative backup or snapshot, then:

- Mask/anonymize PII, tokens, and secrets.
- Preserve data distributions and relationships required for testing.
- Preserve schemas, indexes, constraints, extensions, collations, and migration histories.
- Retain representative data scale to measure migration duration and lock behavior.
- Isolate networking and credentials; prevent test workloads from writing to production.
- Record the snapshot ID, snapshot timestamp, and masking operations.

An empty database only tests migrating from a brand-new schema. It will not uncover failures caused by legacy data, duplicates, NULLs, deprecated enum values, large indexes, or violated constraints.

### 3.2. Identity Provider Test Tenant / Application

Prefer a dedicated IdP test tenant or application with:

- Dedicated Client ID and secret.
- Dedicated staging redirect URIs.
- Test users spanning different roles and groups.
- Claims/profiles matching production shapes without real sensitive data.
- Test signing keys/certificates and JWKS.
- Procedures to reset or revoke test credentials.

Do not point staging at the production IdP app just to save setup effort. If testing against a real integration is unavoidable, restrict accounts, scopes, duration, and privileges; never log tokens or secrets into test outputs.

### 3.3. Permission Fixtures

Prepare deliberate test identities:

- A user who owns a component.
- A user belonging to an authorized group.
- A user belonging to a different group.
- An authenticated user with no group memberships.
- A non-existent or disabled/offboarded user.
- A service identity used for automation.
- A guest/anonymous identity if supported and approved on the portal.

Prepare entity fixtures with explicit owners, groups, namespaces, and relationships. Tests must distinguish "no identity," "unresolved identity," and "valid identity lacking permission."

### 3.4. External Integrations in Sandbox Mode

Scaffolder, Git, CI/CD, notifications, and webhooks can produce side effects. Use sandbox repositories/projects, fake providers, or test-prefixed resources. Assign cleanup owners and TTLs. Never retry a task without verifying what resources the previous attempt created.

## 4. Testing Database Migrations

Database migrations can add/drop tables, alter column types, create indexes, change constraints, backfill data, or change structures relied upon by plugins. Test schemas, data, and operational timings.

### 4.1. Migration Types and Key Risks

| Change Type | Examples | Primary Risks |
|---|---|---|
| Additive schema | Add nullable column or table | Locks, storage, defaults, and index builds |
| Constraints | Add NOT NULL, unique, or foreign keys | Existing rows violate constraints |
| Type/semantic change | Change data type, enum, or field meaning | Old and new code read/write differently |
| Rename/drop | Rename or drop column/table | Older application versions break |
| Backfill | Compute new values across millions of rows | DB load, locks, timeouts, and missing data |
| Index migration | Create/drop indexes | Locks and query planner regressions |
| Plugin schema change | Plugin adds tables or alters relations | Plugin versions and migration ordering |
| Data cleanup | Delete stale or duplicate records | Hard to recover; impacts ownership/history |

Never assume all migrations are reversible. Down migrations may not exist, cannot recover dropped data, and cannot undo external side effects.

### 4.2. Checking Migration State

On the clone, record migration history before running the upgrade. Use the migration runner and database tools appropriate for your Backstage/plugin version. Determine:

- Which migrations have already been applied.
- Which migrations will run.
- Migration ordering across plugins/databases.
- Whether migrations are transactional in your database engine.
- Whether any operation locks or rewrites large tables.
- Whether migrations depend on extensions, DDL privileges, or specific owners.
- Whether multiple backend replicas starting simultaneously can trigger concurrent migrations.

Backstage and its plugins may manage migrations per database or per plugin. Never assume one universal CLI command applies across every backend generation; verify the migration mechanism of your exact repository and plugin versions.

### 4.3. Running Migrations on the Clone

Test workflow:

1. Restore the snapshot into an isolated environment.
2. Verify engine/version, extensions, schema, and migration state match the baseline.
3. Run migrations using the exact release artifact and config planned for deployment.
4. Capture per-migration duration, lock waits, query latency, CPU, I/O, and logs.
5. Verify the post-migration schema.
6. Run query/constraint checks and compare data.
7. Boot the new backend and run Catalog/plugin tests.
8. Archive results, logs, and the snapshot identifier.

Example PostgreSQL queries to inspect version and schema; adjust for your privileges and actual database:

~~~sql
SELECT version();
SELECT current_database(), current_schema();

SELECT table_schema, table_name
FROM information_schema.tables
WHERE table_schema NOT IN ('pg_catalog', 'information_schema')
ORDER BY table_schema, table_name;

SELECT table_schema, table_name, column_name, data_type, is_nullable
FROM information_schema.columns
WHERE table_schema NOT IN ('pg_catalog', 'information_schema')
ORDER BY table_schema, table_name, ordinal_position;
~~~

These queries read metadata only. Never publish outputs containing sensitive data as public evidence; store only necessary schema metadata.

### 4.4. Checking Post-Migration Data Integrity

Verify at minimum:

- Row counts of key tables, explaining any discrepancies.
- Primary keys and unique constraints.
- Foreign keys and orphaned references.
- NULLs and defaults on new fields.
- Enum and value mappings.
- User/Group relationships, ownership, and entity references.
- Catalog entity counts by kind and processing status.
- Plugin records linked to entities remain valid.
- Expected indexes exist and key queries show no unexpected regressions.
- Timestamps, versions, and sequences did not reset unexpectedly.

Example duplicate-key check:

~~~sql
SELECT entity_id, COUNT(*)
FROM catalog_entities
GROUP BY entity_id
HAVING COUNT(*) > 1;
~~~

Table names here are illustrative. Internal Catalog schemas vary by version; take table and column names from your plugin's actual migrations and schema rather than copying sample queries blindly.

### 4.5. Testing Edge-Case Data

Create fixtures for:

- NULL or missing fields.
- Entities without an owner.
- Deleted or renamed owners/groups.
- Entity references in non-default namespaces.
- Unicode, special characters, and long names.
- Legacy records with deprecated formats or enums.
- Duplicates originating from different ingestion sources.
- Large records or deeply nested relationships.
- Data recently written by the previous version.

A migration may succeed on clean records yet fail on legacy values or stale relationships.

### 4.6. Testing Locks and Performance

Measure:

- Migration execution time.
- Lock wait duration and lock modes.
- Before/after p50/p95/p99 query latency.
- Connection pool utilization.
- CPU, memory, IOPS, and replication lag.
- API errors/timeouts occurring during migration.
- Impact on other plugins sharing the database.

For large tables, evaluate online/concurrent index creation or batched backfills according to database capabilities. Never transplant syntax from one database engine to another. If a migration may block live requests, schedule a maintenance window or an appropriate phased transition.

## 5. Schema Compatibility and the Expand–Migrate–Contract Strategy

When breaking schema changes are needed, split them into stages so old and new code run safely during the transition window.

Example migrating `owner_email` to `owner_ref`:

1. **Expand:** add `owner_ref` while keeping `owner_email`.
2. **Compatible release:** code reads `owner_ref` if present, falling back to `owner_email`.
3. **Controlled dual-write:** update both fields in the same transaction where appropriate.
4. **Backfill:** migrate historical data in checkpointed batches.
5. **Verify:** reconcile counts, uniqueness, and relationships.
6. **Switch reads:** new code uses `owner_ref` as the primary source.
7. **Observe:** retain the old field through the rollback window.
8. **Contract:** drop the old field in a separate release once no consumers depend on it.

Never dual-write across two independent systems without consistency/reconciliation mechanisms. If a write succeeds on the new field and fails on the old field, data diverges.

### 5.1. Mixed-Version Testing

During rolling deployments, old Pods and new Pods can access the database simultaneously. Test:

| Application | Schema | Expectation |
|---|---|---|
| Old | Old | Baseline behavior |
| New | Post-expand | Works properly |
| Old | Post-expand | Continues working throughout compatibility window |
| New | Post-backfill | Reads/writes new schema properly |
| Old | Post-contract | No longer permitted to run if still dependent on old field |

If the old version cannot run against the new schema, do not assume rolling updates or image rollbacks are safe. Adjust rollout ordering, use a maintenance window, or prepare a forward-fix plan.

### 5.2. Testing Migration Rollback

On the clone, verify:

- Does a true down/reverse migration exist?
- Was any data dropped or lossily transformed?
- Can data be restored from a snapshot or PITR?
- Can the old application version read the current schema?
- Were events or side effects already emitted outside the database?
- Would restoring discard valid new transactions?

If a migration is destructive or irreversible, flag application-only rollback as insufficient. Prepare a controlled forward-fix or data recovery procedure.

## 6. Testing Auth Post-Upgrade

Auth can break when upgrading the auth backend, provider plugins, identity APIs, sign-in resolvers, session mechanisms, or config schemas. A single successful IdP login is only a fraction of proper testing.

### 6.1. Provider and Flow Matrix

For each active provider, test:

| Component | Test |
|---|---|
| Provider discovery | Metadata/discovery endpoint reachable and issuer matches |
| Authorization redirect | Client ID, redirect URI, scopes, and response type accurate |
| Callback | Path, host, scheme, state, and code handling accurate |
| Token exchange | Client authentication, PKCE, and token endpoint |
| Token validation | Issuer, audience, signature, JWKS, expiry, nonce |
| Profile/claims | Username/email/subject/group claims present and accurate |
| Sign-in resolver | Maps to the correct User entity |
| Session | Cookies, expiration, refresh, and multi-replica behavior |
| Logout | Session terminates as designed; stale sessions cannot be reused |
| Failure behavior | Missing/disabled/ambiguous users handled safely |

OIDC, OAuth 2.0, and SAML have distinct semantics. Test each deployed flow; never assume one passing provider means all providers pass.

### 6.2. Testing Redirect URIs and Callbacks

Use the IdP test app to verify the actual callback URL matches app registration exactly. Check:

- Public host, scheme, and path.
- Ingress TLS termination and forwarded headers.
- Post-upgrade callback routes.
- CORS and cookie behavior if frontend and backend use different origins.
- State/nonce/PKCE preservation across replicas.
- Single-use authorization codes without improper retries.

Never add wildcard redirect URIs or disable state validation to force tests to pass. Never save authorization codes or callback URLs containing live `state`/`code` parameters into test artifacts.

### 6.3. Testing Token Validation and Key Rotation

Create test cases for:

- Valid tokens.
- Invalid issuer.
- Invalid audience.
- Invalid signature or `kid`.
- Expired tokens or tokens before `nbf`.
- Nonce mismatch.
- Unavailable JWKS endpoint or recently rotated keys.
- Clock skew beyond supported tolerances.
- Wrong token type (access token instead of ID token, or opaque token parsed as JWT).

Tests must prove the backend rejects invalid tokens—not just the happy path.

### 6.4. Testing Sign-In Resolvers and User Entities

Prepare user fixtures and test:

- Users with matching username/subject claims.
- Users with verified email.
- Users missing email.
- Changed emails or aliases.
- Usernames differing in casing or domain.
- Missing User entities.
- Two User entities matching the same attribute.
- Disabled or offboarded users.
- Multiple group memberships or missing group claims.

Resolvers must select the exact entity from an authoritative identity source. Never use display names or unverified emails as sole linking keys unless account takeover risks are mitigated.

### 6.5. Testing Sessions Across Multiple Replicas

If the backend runs multiple replicas:

- Do all replicas share identical provider configs and key/session compatibility?
- Are state, nonce, and PKCE verifiers preserved across callbacks?
- Can a session created on Pod A be verified on Pod B?
- Does key rotation have overlap and a session expiration plan?
- Do cookie `Secure`, `HttpOnly`, `SameSite`, `Domain`, and `Path` attributes match the portal URL?
- Are clocks synchronized across nodes and containers?

Run tests with callbacks routed repeatedly through the load balancer, not hitting a single Pod directly. If the flow requires a shared state store, verify the store and its permissions.

## 7. Testing Permission Policies Post-Upgrade

Permission policies govern which actions a user or service identity can perform on which resources. A minor change in the policy framework, conditions, catalog ownership, or identity mapping can accidentally grant elevated access or block legitimate workflows.

### 7.1. Defining the Policy Contract

Explicitly document:

- Defined permissions and actions.
- Resource types and resource references.
- Policy implementation and default behavior.
- Group, role, and ownership sources.
- Conditional rules and input attributes.
- Which plugins and APIs enforce permission checks.
- Behavior when the policy service or identity data is unavailable.

Never assume an API is protected merely because a UI button is hidden. Test API endpoints directly using an unauthorized user.

### 7.2. Building a Permission Matrix

Illustrative example for an internal portal:

| Principal | View Catalog | Create Component | Read Private TechDocs | Run Production Template |
|---|---:|---:|---:|---:|
| Platform admin | Allow | Allow | Allow | Allow with approval |
| Component owner | Allow | Deny or per policy | Allow for owned resources | Deny |
| Developer | Allow | Allow in permitted namespaces | By ownership/group | Deny |
| Read-only user | Allow | Deny | Per policy | Deny |
| Unauthenticated | Deny or public subset | Deny | Deny | Deny |
| Automation identity | Per scope | Per service policy | Per scope | Authorized workflows only |

This table is illustrative only. Your actual permission matrix must derive from organizational business/security requirements and installed actions.

### 7.3. Testing Allow and Deny Cases

Every permission requires at least:

- Authorized principal targeting an allowed resource.
- Principal outside the authorized group.
- Principal who is not the owner.
- Authenticated principal with no roles.
- Unauthenticated/guest principal if supported.
- Non-existent resource or missing metadata.
- Unavailable group/ownership source.
- Missing or malformed condition attributes.

Test both positive and negative cases. Testing only with an admin account is inadequate because admins often bypass policies and mask bugs.

### 7.4. Fail-Closed vs. Fail-Open Behavior

For sensitive actions, if the policy engine or identity data cannot be evaluated, the system must deny safely by design. Explicitly test:

- Policy service timeouts.
- Unresolvable groups.
- Unloaded Catalog ownership data.
- Condition evaluator errors.
- Permission endpoint failures.
- Invalid policy configurations.

Never turn policy errors into allow-all just to keep the portal running. If a policy-dependent feature fails, degrade that feature while keeping independent capabilities available.

### 7.5. Conditions and Ownership

If policies rely on ownership conditions, verify:

- Entities have accurate owners and owner refs exist.
- Namespace and casing of entity refs are consistent.
- Group memberships are ingested.
- Conditions apply to the right resource types.
- Backend plugins—not just the frontend—enforce conditions.
- Resources missing owners follow default-deny or documented rules.

A Catalog migration that alters entity refs or group relationships can alter permission outcomes even if policy code did not change. Therefore, test database/catalog and permissions together.

### 7.6. Comparing Pre- and Post-Upgrade Decisions

Build a corpus of `(principal, action, resource)` tuples and record baseline decisions. Execute the same corpus on the new release and diff the outcomes:

| Before | After | Handling |
|---|---|---|
| Allow | Allow | Stable outcome; still verify response and audit logs |
| Deny | Deny | Stable outcome |
| Allow | Deny | Functional regression or intentional policy tightening; review required |
| Deny | Allow | Security-sensitive; requires approval and requirement evidence |
| Error | Allow | Possible fail-open; investigate immediately |
| Error | Deny | Possible fail-closed; check impact and alerts |

Every `Deny → Allow` transition must be justified by requirements, code review, and tests. Never treat "more users can access it" as proof of a better policy.

## 8. Integrated Testing Across Migrations, Auth, and Permissions

These three surfaces are interconnected. A migration modifying User/Group entities can change resolver or permission condition results. An auth upgrade can alter identity references; permission policies still compile yet fail to match principals.

### 8.1. End-to-End Matrix

| Database/Catalog | Auth | Permissions | Outcome to Verify |
|---|---|---|---|
| Migration succeeds | Login passes | Baseline policy | User entities and permissions remain intact |
| Migration succeeds | Resolver not found | Cannot evaluate | Halt release; inspect user/group data |
| Group mapping changes | Login passes | Owner condition | Owner/group permissions match new mapping |
| Catalog entity lacks owner | Login passes | Ownership policy | Safe default behavior |
| Database slow | Login/callback slow | Permission timeout | Distinguish dependency saturation from auth regression |
| Invalid policy config | Login passes | Policy error | Fail-safe behavior and alerts |
| Mixed-version backend | Login callback across replicas | Uniform policy | No session/state or decision skew across replicas |

### 8.2. Cross-Cutting Scenario

Suppose a User entity changes namespaces after a migration. Users still log in via OIDC, yet the resolver constructs identity references with the old namespace. Catalog owner relationships no longer match, causing component owners to be treated as unauthorized. Tests must verify:

1. Did the migration change entity refs as intended?
2. Does the resolver return the new User entity ref?
3. Were group memberships and ownership relationships updated?
4. Do permission conditions evaluate against the new ref?
5. Do direct API calls allow/deny accurately?
6. Do audit logs record the right principal, resource, and decision?

Do not simply patch the policy to let the user through; determine whether identity and ownership data itself is accurate.

## 9. Test Suites and Automation

Structure tests in layers to provide fast feedback while covering real-world workflows.

### 9.1. Unit Tests

- Pure migration helpers and data transformations, if any.
- Resolver logic with claim fixtures.
- Permission policy decisions for actions/resources.
- Condition evaluators and default behaviors.
- Custom plugin compatibility and config validation.

Unit tests do not replace running migrations on a real database engine or end-to-end logins against an IdP.

### 9.2. Integration Tests

- Run migrations on an ephemeral/cloned DB.
- Boot the new backend with real plugins.
- Verify Catalog queries, entity refreshes, and ownership.
- Verify auth provider callbacks and token validation against a test tenant or contract-accurate mock.
- Verify the permission backend with the real policy implementation.
- Verify Scaffolder actions against an SCM sandbox.
- Verify TechDocs publisher/storage against a test bucket.

### 9.3. End-to-End Tests

Minimum workflows:

1. Developer logs in and resolves to the right user.
2. Developer views a component with accurate owner/group metadata.
3. Authorized user creates a component via a sandbox template.
4. Unauthorized user is denied when calling APIs directly.
5. Owner can read authorized documentation.
6. Out-of-scope user cannot read private documentation.
7. Service identity performs only authorized automation.
8. Logout and expiration invalidate stale sessions per policy.

### 9.4. Migration Test Pipeline

Illustrative pipeline:

~~~text
Resolve dependency lockfile
        |
        v
Build backend and plugins
        |
        v
Validate config and deprecations
        |
        v
Restore masked database snapshot
        |
        v
Run database migrations
        |
        v
Check schema + data integrity
        |
        v
Start upgraded backend
        |
        v
Run auth provider/resolver tests
        |
        v
Run permission allow/deny corpus
        |
        v
Run plugin end-to-end smoke tests
        |
        v
Publish evidence and release decision
~~~

Do not let the pipeline pass merely because a job exited `0` if test reports are missing, tests were unexpectedly skipped, or representative input data was absent.

### 9.5. Example Decision-Table Permission Test

Pseudocode:

~~~typescript
type PermissionCase = {
  principal: string;
  permission: string;
  resourceRef: string;
  expected: "ALLOW" | "DENY";
};

const cases: PermissionCase[] = [
  {
    principal: "user:default/platform-admin",
    permission: "catalog.entity.read",
    resourceRef: "component:default/orders-api",
    expected: "ALLOW"
  },
  {
    principal: "user:default/guest-developer",
    permission: "scaffolder.task.create",
    resourceRef: "template:default/production-service",
    expected: "DENY"
  },
  {
    principal: "user:default/other-team",
    permission: "catalog.entity.read",
    resourceRef: "component:payments/private-api",
    expected: "DENY"
  }
];

for (const testCase of cases) {
  const decision = await evaluatePermission(testCase);
  assert.equal(decision.result, testCase.expected);
}
~~~

This pseudocode illustrates a contract test. Exact permission framework APIs vary by Backstage version and custom policy. Replace `evaluatePermission` with your portal's real test harness; do not assume this snippet runs unmodified.

## 10. Rollout Gates and Deployment Strategies

Never push an upgrade across the entire portal solely on a green build. Segment gates by risk:

### Gate A — Artifacts and Configuration

- Lockfile reviewed.
- Plugin packages compatible.
- Backend/frontend builds succeed.
- Config schemas and deprecations checked.
- Secret references and permissions valid.
- Image digest pinned and recorded.

### Gate B — Database

- Backup/snapshot verified as restorable.
- Migrations succeed on clone.
- Schema and data integrity pass.
- Locks and duration within budget.
- Compatibility between app versions and schema verified.
- Recovery path documented.

### Gate C — Auth

- Provider redirects and callbacks pass.
- Token validation passes both happy and negative cases.
- Resolver maps to accurate User entities.
- Session and multi-replica tests pass.
- Logout and expiration work as required.

### Gate D — Permissions

- Allow/deny corpus passes.
- Zero unexpected `Deny → Allow` shifts.
- Policy errors do not fail open.
- Direct API tests pass.
- Ownership and group conditions remain accurate post-migration.

### Gate E — End-to-End and Operations

- Catalog, TechDocs, Scaffolder, and representative plugins operational.
- External sandbox integrations pass.
- Dashboards, alerts, and runbooks ready.
- On-call owner and rollback/forward-fix decision maker assigned.

### 10.1. Choosing the Right Rollout Strategy

| Strategy | When Appropriate | What Must Be Guaranteed |
|---|---|---|
| Recreate/maintenance | Maintenance window available and downtime acceptable | Backups, migration duration, notifications, and smoke tests |
| Rolling Update | App and schema compatible under mixed versions | Expand migrations, readiness probes, version skew, and capacity |
| Blue-Green | Two backend pools can run and candidate tested independently | Shared DB compatibility, auth/session keys, and cutover |
| Canary | Version-tagged metrics and user/cohort scoping available | Auth/permission correctness, data writes, rollback compatibility |

Database migrations are typically shared in scope and do not automatically roll back when traffic shifts back to the old backend. With Blue-Green or Canary, test both versions accessing the schema simultaneously during the overlap window. Never assume routing traffic back reverts the database schema.

### 10.2. Promotion Criteria

Pre-define thresholds:

- Login success and resolver match rates.
- Callback and token validation failure rates.
- Permission denies/errors and newly granted Allow counts.
- Catalog entity processing errors.
- Database query latency, pool usage, locks, and replication lag.
- Scaffolder task success/failure rates and side effects.
- TechDocs publish/read success rates.
- API error rates and latency by release.
- Business workflow completion rates.

Specific thresholds derive from portal baselines and SLOs. Any sign of privilege escalation, token validation bypass, or data corruption triggers an immediate hard stop without waiting out the observation window.

## 11. Recovery: Rollback, Forward-Fix, and Data Restore

Do not collapse these three actions into a single "rollback" button.

### 11.1. Application Rollback

Use when failures are tied to the binary/plugin release and the previous version remains compatible with the current schema, config, auth provider, and policies. Changing an image does not reverse database migrations or IdP app changes.

### 11.2. Forward-Fix

Use when migrations have already advanced state, new data has been written, or the old version cannot read the current schema. A compatible hotfix is often safer than downgrading binaries.

### 11.3. Data Restore

Use only after confirming recovery points, RPO/RTO, which data will be lost, and how to replay valid transactions. Isolate writers, verify snapshot consistency, handle queues/outboxes/side effects, and reconcile post-restore.

### 11.4. Auth and Permission Recovery

If auth config is broken, deploy a recovery revision compatible with the current provider; never restore revoked secrets or disable signature validation. If a policy is broken, restore a tested policy revision and verify the allow/deny corpus. If identity mapping broke due to a Catalog migration, fix data/ingestion from the authoritative source before loosening permissions.

## 12. Pre-Release Testing Runbook

### Phase 1 — Preparation

1. Record baseline versions, image digest, lockfile, and config revision.
2. Identify migration, plugin, auth, and policy changes.
3. Provision a masked DB clone.
4. Prepare the IdP test app and user/group fixtures.
5. Prepare the permission corpus and integration sandboxes.
6. Confirm the latest backup restore drill and owner.

### Phase 2 — Database

1. Run migrations on the clone.
2. Record duration, locks, errors, and migration state.
3. Verify schemas, indexes, constraints, and data integrity.
4. Run compatibility tests with old and new app versions if required.
5. Practice snapshot restoration if migrations carry irreversibility risks.

### Phase 3 — Auth

1. Execute login flows for every provider.
2. Verify callbacks, token validation, and sessions.
3. Test the resolver for existing, missing, duplicate, and disabled users.
4. Test group claims and multi-replica behavior.
5. Test negative token cases.

### Phase 4 — Permissions

1. Run the allow/deny corpus on the old release to save a baseline.
2. Re-run on the new release.
3. Diff every changed decision.
4. Closely review `Deny → Allow`, `Error → Allow`, and policy timeouts.
5. Test APIs directly, not just through the UI.

### Phase 5 — End-to-End and Decision

1. Run Catalog, TechDocs, Scaffolder, and integration smoke tests.
2. Verify audits, metrics, and logs contain zero secrets.
3. Confirm side effects target sandboxes only.
4. Review residual risks, capacity, and recovery plans.
5. Record an owned `Go`, `Hold`, or `No-Go` decision.

## 13. Practical Scenarios

### Scenario A — Migration Adds a New Owner Field

**Context:** The upgrade adds `owner_ref` to replace `owner_email`. The Catalog holds hundreds of thousands of entities, some missing emails or sharing duplicate emails.

**Tasks:**

1. Create a clone with representative data.
2. Execute the expand migration.
3. Write checks for backfills, duplicates, and orphaned owner references.
4. Verify old code still runs post-expand.
5. Verify new code reads `owner_ref`.
6. Recommend when to contract/drop the old field.

**Expected outcome:** Migration preserves ownership, edge-case records are handled, and a rollback window is established.

### Scenario B — OIDC Resolver Changes Claim

**Context:** The new version switches the resolver from email to an immutable subject ID. One group of users has not yet been provisioned with User entity mappings.

**Tasks:**

1. Prepare an IdP test tenant and user fixtures.
2. Test tokens with and without the subject claim.
3. Test the resolver with mapped and unmapped User entities.
4. Test duplicate mappings and disabled users.
5. Verify sessions and user identities post-login.
6. Define safe behavior when a mapping is absent.

**Expected outcome:** Users map accurately per the authoritative identity source; ineligible users are denied in a controlled manner.

### Scenario C — Permission Policy Accidentally Widens Access

**Context:** A new policy relies on group membership following a Catalog provider upgrade. Users outside the `Platform` group unexpectedly gain permission to execute production templates.

**Tasks:**

1. Build before/after permission corpora.
2. Identify all `Deny → Allow` cases.
3. Inspect group entities, memberships, and owner relationships.
4. Test direct API calls as a non-group user.
5. Fix the mapping/policy and re-run the entire corpus.
6. Verify policy failures do not fail open.

**Expected outcome:** Only authorized users/roles can run production templates; audit logs capture principal, resource, and decision.

### Scenario D — Database Migration Succeeds, but Image Rollback Fails

**Context:** A migration altered data types and wrote new values. The previous backend version cannot parse the new values.

**Tasks:**

1. Demonstrate why application rollback is incompatible.
2. Check whether a true down/reverse migration exists.
3. Propose a forward-fix/adapter or data recovery.
4. Determine RPO/RTO and side effects if restoring.
5. Define gates before routing traffic back.

**Expected outcome:** The recovery plan never assumes swapping an image reverses database state.

## 14. Upgrade Test Report Template

~~~text
Upgrade ID:
Environment / database clone:
Backstage old version / target version:
Image digest / lockfile revision:
Plugin and custom extension changes:
Database engine / schema baseline:
Migration IDs and execution time:
Schema/data integrity results:
Lock / latency / replication observations:
Auth providers and test accounts:
Callback/token validation results:
Resolver match / not-found / ambiguous results:
Session / multi-replica results:
Permission corpus version:
Allow/Deny diff:
Unexpected privilege changes:
Catalog / TechDocs / Scaffolder smoke results:
External sandbox side effects:
Recovery path and owner:
Residual risks:
Decision: GO / HOLD / NO-GO
Approvers / timestamp:
~~~

Never record raw tokens, secrets, passwords, SAML assertions, or personal data in reports. Use approved test principal IDs, entity refs, and request correlation IDs.

## 15. Acceptance Checklist

### Database Migrations

- [ ] Backup/snapshot identified with restore evidence.
- [ ] Clone representative in engine, schema, migration state, and data scale.
- [ ] Migrations run with exact release artifact and config.
- [ ] Migration order and ownership verified.
- [ ] Schemas, indexes, constraints, and data integrity pass.
- [ ] NULL, duplicate, orphan, and legacy values handled.
- [ ] Locks, duration, pool, and query latency within budget.
- [ ] Mixed-version compatibility verified.
- [ ] Down-migration, forward-fix, or restore path documented.

### Authentication

- [ ] Every provider has login and callback tests.
- [ ] Redirect URI, state, nonce, and PKCE verified.
- [ ] Issuer, audience, signature, JWKS, and expiry verified.
- [ ] Resolver maps to accurate User entities.
- [ ] Missing, duplicate, and disabled users handled safely.
- [ ] Session/cookie and multi-replica tests pass.
- [ ] Logout and expiration verified.
- [ ] Zero tokens or secrets in logs or artifacts.

### Permission Policies

- [ ] Permission matrix reviewed.
- [ ] Allow and deny tests run across representative users, groups, and resources.
- [ ] Direct API tests confirm backend enforcement.
- [ ] Ownership and group conditions accurate post-migration.
- [ ] Any `Deny → Allow` changes explained and approved.
- [ ] Policy timeouts/errors do not fail open.
- [ ] Guest/unauthenticated behavior matches policy.
- [ ] Audit trails for principal/action/resource/decision contain full metadata.

### End-to-End and Release

- [ ] Catalog, TechDocs, Scaffolder, and representative plugins pass.
- [ ] External integrations use sandboxes or fixtures.
- [ ] Side effects and cleanup reconciled.
- [ ] Dashboards, alerts, and runbooks ready.
- [ ] Rollout gates and stop conditions defined.
- [ ] Owners assigned for migrations, auth, permissions, and recovery.
- [ ] `Go`/`Hold`/`No-Go` backed by evidence and approver sign-off.

## 16. Key Takeaways

A Backstage upgrade is only safe when database state, identity, and authorization remain compatible together. Migrations must be tested on a representative clone for schema, data, locks, performance, and mixed-version behavior. Auth must be tested end-to-end from redirect/callback through token validation, resolvers, sessions, and group mapping. Permissions must compare before-and-after allow/deny outcomes, especially any shift that widens access.

Keep tests isolated for fast root-cause narrowing, then run end-to-end tests to catch interactions across Catalog ownership, sign-in resolvers, and permission conditions. Define hard gates, recovery paths, and owners prior to rollout. If schemas have advanced or credentials/policies changed, never assume an image rollback restores the entire system; choose a controlled forward-fix or data recovery and proceed only with acceptance evidence.
