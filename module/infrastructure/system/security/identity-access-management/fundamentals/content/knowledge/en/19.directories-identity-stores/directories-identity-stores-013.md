# Identity store access control — Access control for the identity store

## 1. Why does the identity store need dedicated protection?

An API only needs a display name to render a profile page. If that API's connection account can read password verifiers, modify SSO links, and add administrative roles, a bug in that API can escalate into a system-wide account-takeover incident.

The identity store holds both data and the conditions that give rise to permissions: subjects, memberships, groups, roles, statuses, recovery methods, and authenticator links. Editing a single field in the store can alter who is allowed to sign in or what they can do.

**Identity store access control** is defining and enforcing which principal can act on which part of the identity store, using which operations, and under which conditions.

For example:

- The profile service reads display names, but does not read password verification data.
- Users propose edits to their email, yet do not set verified status themselves.
- The HR connector updates departments in its granted tenant, without modifying platform admin roles.
- The authentication service uses verifier data for its function, without exposing it through profile APIs.
- Support staff may suspend a membership per duty, without automatically having permission to relink any account.

The goal is limiting both data leakage and the ability to alter account control.

## 2. Expressing an access decision

A clear policy needs at least four parts:

```text
Calling principal
    + operation
    + target object and attributes
    + conditions or scope
```

Concrete example:

```text
Principal: workload profile-api
Operation: read
Target: user profiles in tenant-a
Attributes: subjectId, displayName
Condition: request is already authorized at the application
```

Two identities must be distinguished: the end user requesting the operation and the workload actually connecting to the database or directory.

If many users pass through the same service account, the data store typically sees the service account. It does not automatically know which end user stands behind each query.

### 2.1. Checking at multiple levels

| Level | Question | Example |
| --- | --- | --- |
| Function | Is the actor allowed to invoke the business operation? | Has permission to suspend membership |
| Record | Which subjects can the actor operate on? | Only members of the managed tenant |
| Attribute | Which fields can be read or edited? | Edit name, but not roles |
| Operation type | Allowed to look up, compare, create, edit, or delete? | Allowed to verify info without exporting raw data |
| Context | Is permission valid under these conditions? | Valid session, provisioning source within scope |
| Administration | Can the actor modify control policies? | Do not let apps grant themselves database privileges |

A broad permission like `identity.manage` easily obscures differences between editing a name, adding an authenticator, and transferring an SSO link. Split them when actions carry different risks or responsibilities.

### 2.2. Identity must come from a trusted context

Do not use `actorId`, `tenantId`, or `isAdmin` from the request body as proof of caller permissions.

Tenant may be a choice from the request, yet the server must verify the actor is permitted to operate in that tenant. The target subject must also be checked separately; knowing a UUID does not grant permission to read the corresponding record.

MFA is an authentication assurance condition when policy requires it. Completing MFA does not replace permission to modify someone else's data.

## 3. Two planes that need control

### 3.1. Data plane

These are operations on identity data:

```text
Read profile
Search users
Edit attributes
Add or remove membership
Change status
Attach or revoke authenticators
Modify external identity links
```

Viewing data also needs boundaries. Lists of emails, phone numbers, privileged groups, or suspended accounts can all be sensitive.

### 3.2. Management plane

These are operations governing who can use the store:

```text
Modify ACLs or database privileges
Modify row-level policies
Change service account permissions
Alter connector mappings
Change schema
Create backups or export data
Change trusted source configurations
```

Someone lacking permission to edit roles via API can still create a privilege escalation path if permitted to arbitrarily edit ACLs or source mappings.

Therefore, store administration permissions must be evaluated as privileges. Application runtime accounts should not simultaneously own and administer the entire control structure.

## 4. Designing a permission matrix by duty

The table below is an illustrative policy for a multi-tenant application:

| Principal | Allowed actions | Key boundaries |
| --- | --- | --- |
| Self-service user | Read own profile, request edits to permitted fields | Cannot edit own roles, verification evidence, or privileged links |
| Profile API | Read and update required profile data | No permission to read secrets or alter store policies |
| HR connector | Update HR-managed attributes | Exact tenant, exact subject set, and fields |
| Authentication service | Use delegated verification data | Does not return verifiers or secrets via public APIs |
| Tenant support staff | Perform delegated support actions | Does not cross tenants or claim platform privileges |
| Access governance service | Record grants per workflow | Preserves grant basis and checks delegation scope |
| Auditor | Read permitted evidence | Gains no write permissions merely because observation is needed |
| Store administrator | Manage configuration via privileged channel | Audited, time-bounded, or approved per policy |

Permitted cells still require conditions. Support staff permitted to lock accounts do not automatically have permission to reset MFA, change recovery emails, or link a new IdP.

Least privilege, default deny, and consistent permission checking across requests are presented in [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html).

### 4.1. Separating read permission from evidence-use permission

A verifier may need to check password hashes; end users or support staff do not need to download those hashes to their machines.

A service handling authenticators may need specialized security data. Interfaces should be restricted by business function instead of letting every service read the entire credential table.

For retrievable secrets, storage encryption does not restrict services already granted decryption rights. Key usage permissions and data read permissions must be designed together.

### 4.2. Do not block values only in the response

If reading a field is disallowed yet arbitrary searching or comparing on it remains allowed, callers can infer information from results.

For example, withholding a sensitive attribute from responses while allowing unrestricted filtering by that attribute can leak who satisfies the condition. Query, count, export, and error-return paths must all be examined per platform capabilities.

Rate limiting and pagination help control abuse, yet do not replace deciding whether the caller is permitted to query that dataset.

## 5. Authorization in the application and in the data store

An architecture may be organized as follows:

```mermaid
flowchart TD
    A["User or workload calls API"] --> B["Verify identity and context"]
    B --> C["Check function, subject, tenant, and field"]
    C --> D["Execute using scoped workload account"]
    D --> E["Database privileges or directory ACLs"]
    E --> F["Permitted identity data"]
    C --> G["Record important decisions"]
    E --> G
```

The application layer knows business intent and the end user. The store layer can limit tables, columns, entries, attributes, or rows per configured capabilities.

If an API has a bug, a narrowly scoped store account limits the blast radius. If the store sees only one shared service account, the application still must check the end user rather than assuming the database knows every business relationship.

### 5.1. Check before side effects

An email-change operation needs permission checks and verification workflows before activating the new address as a recovery channel.

A suspension operation must ensure the actor has permission over the exact subject and scope before flipping status or emitting revocation events.

Returning an error after data has already mutated is not a successful control.

### 5.2. Accept only allowed fields

A profile-editing API should not write an entire entity from the request:

```json
{
  "displayName": "Linh",
  "status": "ACTIVE",
  "roles": ["platform-admin"],
  "emailVerified": true
}
```

If the function only allows editing display name, the DTO and update statement should contain only that field. Fields relating to status, permissions, or evidence require separate business logic and separate checks.

Convenient ORM objects are not authorization contracts. Two fields sitting in the same table does not mean they belong to the same permission level.

## 6. PostgreSQL example: column privileges and row scope

The following example is for study in an isolated environment. It creates a role that reads only basic profile columns for tenant A. This role is not a table owner, superuser, or a role bypassing RLS.

```sql
CREATE SCHEMA identity;

CREATE TABLE identity.member_profile (
    tenant_id UUID NOT NULL,
    subject_id UUID NOT NULL,
    display_name TEXT NOT NULL,
    status TEXT NOT NULL,
    private_contact TEXT,
    PRIMARY KEY (tenant_id, subject_id)
);

CREATE ROLE iam_tenant_a_reader
    NOLOGIN
    NOSUPERUSER
    NOBYPASSRLS;

REVOKE ALL ON SCHEMA identity FROM PUBLIC;
REVOKE ALL ON TABLE identity.member_profile FROM PUBLIC;

GRANT USAGE ON SCHEMA identity
    TO iam_tenant_a_reader;

GRANT SELECT (tenant_id, subject_id, display_name, status)
    ON identity.member_profile
    TO iam_tenant_a_reader;

ALTER TABLE identity.member_profile
    ENABLE ROW LEVEL SECURITY;

CREATE POLICY tenant_a_profile_read
    ON identity.member_profile
    FOR SELECT
    TO iam_tenant_a_reader
    USING (
        tenant_id = '11111111-1111-4111-8111-111111111111'::UUID
    );
```

PostgreSQL supports granting column-level privileges; received privileges can come directly, via role membership, or from `PUBLIC`. Thus total effective privileges must be evaluated. See [PostgreSQL — GRANT](https://www.postgresql.org/docs/current/sql-grant.html).

In the example:

- The role has schema usage permission, not permission to create objects in the schema.
- The role reads listed columns, without permission to read `private_contact`.
- No INSERT, UPDATE, or DELETE privileges are granted.
- The policy limits read rows to tenant A as specified in the condition.

`NOLOGIN` makes this role a privilege-grouping role, not an immediately usable login account. Assigning the role to a login and authenticating the workload must be configured separately, preserving the designed scope.

### 6.1. RLS does not replace ordinary privileges

Roles still require privileges for operations. RLS adds row-level conditions. When RLS is enabled with no permitting policy, ordinary row access via this mechanism is denied by default. See [PostgreSQL — Row Security Policies](https://www.postgresql.org/docs/current/ddl-rowsecurity.html).

When testing the example, use an identity that actually holds the restricted role. Do not take an administrative account's test results as proof that the application role is properly restricted.

Superusers and `BYPASSRLS` roles bypass RLS; table owners also bypass it unless an appropriate mechanism like `FORCE ROW LEVEL SECURITY` is applied. Multiple permissive policies can widen the row set via logical OR. These behaviors are documented in [the RLS documentation](https://www.postgresql.org/docs/current/ddl-rowsecurity.html).

Hence, inspect table ownership, role memberships, and all related policies, not just the policy just added.

### 6.2. Scope of the example

The illustrative role can read basic profiles across all of tenant A. It does not distinguish individual end users inside the tenant. If business logic allows each person to read only their own profile, corresponding enforcement mechanisms must be added.

A dedicated role per tenant is also not a mandatory choice. Other architectures are possible, yet the tenant context used by policies must be established from a trusted boundary.

Do not treat a session variable like `app.tenant_id` as proof of membership if the caller can set it arbitrarily. An RLS condition based on self-declared data can still yield unintended results.

### 6.3. Both columns and rows must be tested

A test suite can verify:

```text
Read display_name of tenant A:
    permitted per example

Read same column of tenant B:
    returns no out-of-scope rows

Read private_contact:
    lacks column privilege

Update display_name:
    lacks update privilege

Modify policy or grant additional permissions:
    lacks corresponding administrative permissions
```

Do not use `SELECT *` as the standard query for a column-restricted role and conclude all read access is broken. Queries must request only the columns the function is permitted to use.

If the role later receives a broader membership, effective permissions can change. Access reviews must cover indirect grant paths.

## 7. Controlling entries and attributes in a directory

With a directory, policies can evaluate subtree, entry, attribute, connection identity, and access type.

OpenLDAP distinguishes levels such as auth, compare, search, read, and write; permissions on entries and parent branches also relate to creating, deleting, or renaming. Rule structure and enforcement mechanisms must follow the specific product. See [OpenLDAP — Access Control](https://www.openldap.org/doc/admin26/access-control.html).

A policy intent description:

| Connecting principal | Target | Permission intent |
| --- | --- | --- |
| Profile API | Profiles in tenant A subtree | Read required profile attributes |
| Authenticated self-service | Entry mapped to exact caller | Edit permitted self-service fields |
| Tenant A HR connector | HR-managed entries and attributes | Write fields within source scope |
| Group management service | Delegated groups | Edit membership per workflow |
| Anonymous user | General profile data | Not permitted to list or export profiles |
| Privileged admin | Delegated configuration | Operate via separate audited workflow |

This is not an ACL file ready to load directly. Intent must be translated into syntactically valid configuration and tested with real identities on the running platform.

### 7.1. Auth does not mean reading secrets

Authentication steps may require a separate access level per directory mechanism. Do not open verifier read permissions to every client just to enable login.

Similarly, search, compare, and read must be examined per data type. Do not assume blocking responses for an attribute blocks all ways to exploit that attribute.

Access levels may be inclusive within a product. Read actual semantics rather than assuming "write" only permits modification without granting any read capability.

### 7.2. Rule ordering and privileged accounts

ACLs can be governed by evaluation order and stop conditions per platform. A valid rule overridden by a broader rule can fail to produce the intended effect.

In OpenLDAP, `rootdn` holds special privileges bypassing ordinary ACLs. Do not bind under this identity to prove a service account is restricted. See [OpenLDAP — Access Control](https://www.openldap.org/doc/admin26/access-control.html).

The general rule is verifying effective permissions using the exact identity, connection method, and configuration the application uses.

### 7.3. Schema and ACLs do not replace each other

Schema answers which fields are valid and required. ACLs answer who can read or edit. Both together still do not determine which source has authority to assert data.

For instance, an attribute storing a subject code is allowed by schema. If users can edit it themselves to someone else's code, the application may link the wrong account.

Fields like link codes, verification evidence, privileged groups, and statuses must be protected by update permissions and corresponding business logic.

## 8. Restricting connectors and attribute sources

An authenticated connector is not automatically allowed to write all identity data.

Connector permissions should be described by:

```text
Connected source
    + subject set
    + tenant
    + managed attributes
    + allowed operations
    + withdrawal or deletion rules
```

For example, the HR connector may update `department` and `employmentStatus` for tenant A employees. It must not set `platformAdmin=true`, alter login links, or move subjects to tenant B.

### 8.1. Server assigns source from the verified connection

Do not trust `sourceId` or `trusted=true` fields in a request just because they are named like internal metadata.

The server must bind the request to connector configuration and enforce field allowlists. Out-of-contract data must be handled explicitly rather than entering the set of attributes used for authorization.

### 8.2. Memberships containing references also need checks

Allowing edits to a group in tenant A is insufficient if a connector can arbitrarily add DNs or subjects from tenant B as members.

Both the object holding the relationship and referenced principals must be checked. Syntax checks or foreign keys only prove references are well-formed or exist, not that the actor is permitted to create that relationship.

### 8.3. Deletions or revocations must keep accurate grounds

A connector should not delete all subjects simply because records are missing from a pagination-errored response.

Deletion reconciliation operations must know whether the source sent a full snapshot or only partial updates. Deletion or disabling permissions must also have corresponding scope, authoritative source, and operational evidence.

## 9. Protecting account-control operations

The following operations usually need separate permissions or conditions:

```text
Change recovery email
Add login method
Reset MFA
Link or unlink IdP
Modify privileged roles
Reactivate account
Transfer workload ownership
Change delegated administrators
```

They should not be bundled into ordinary profile-editing permissions.

For instance, support staff may send recovery instructions without being allowed to directly set their own email as a customer's recovery channel.

For IdP linking, control over the existing identity and external identity must be verified per workflow. A matching email pair does not suffice to transfer a subject's link.

Conditions such as re-authentication, MFA, approvals, or time-bounded privileges must be checked before committing. Do not merely write them into documentation while letting APIs edit fields directly.

## 10. Permission revocation and live copies

### 10.1. Multiple permission types require revocation

When an employee leaves the support team, items needing attention can include:

- Employee's application roles.
- Access to administrative tools.
- Existing login sessions.
- Temporary privileged grants.
- Ability to retrieve store connection credentials.
- Permissions granted through groups or federated sources.

Deleting a role in one table while the admin tool keeps using an old session holding copied permissions means actual effect may not occur at the desired time.

Similarly, rotating a service account secret does not prove all connections already opened with the old secret have closed. Inspect connecting systems' behavior and revoke sessions.

### 10.2. Permission caches need a lifecycle

A cache may store:

```text
(actorId, tenantId, action, targetScope)
    -> decision or permission data
```

A cache key with only `actorId` can misapply permissions across tenants or functions. If decisions depend on specific targets, permission sets, or policy versions, caches must reflect those inputs by design.

Freshness bounds, invalidation methods, and behavior when current permissions cannot be determined are required. Do not let an allow decision persist indefinitely just because it was once true.

### 10.3. Set verifiable commitments

Example operational requirement:

```text
After revoking support role:
    do not allow creating new support operations beyond published window
    handle active sessions and in-flight requests per separate policy
```

This is a goal description. Knowing whether it is met requires checking at enforcement points, including APIs, admin tools, databases or directories, and supported secondary paths.

A UI screen no longer showing an admin button does not prove direct call paths are blocked.

## 11. Authorized updates and preventing overwrites

A valid permission check at the start of a request can still lead to wrong outcomes if the update uses stale data or writes too many fields.

Suppose a support agent reads a profile at version 7. Meanwhile, a security workflow disables the subject to version 8. An old form resubmits the entire profile setting `status=ACTIVE`.

Even when support staff can edit names, they should not reactivate accounts via full-entity overwrites.

Pseudocode for editing a name:

```text
Receive displayName and expectedVersion
Obtain actor from authenticated context

Check permission to invoke name-edit function
Check actor can act on targetSubject in current tenant
Allow only field displayName

Execute conditional update:
    exact tenant
    exact targetSubject
    exact expectedVersion
    satisfies business status conditions

If update failed:
    determine appropriate error or conflict
    do not strip conditions to retry write

Record change per designed transaction and audit mechanisms
```

### 11.1. Preserve scope in the final statement

If permissions are checked on subject A yet the final statement updates subject B due to another ID in the request, the check failed to protect the actual side effect.

Keep the exact identifier and scope constraints from decision time through write time. When permissions or statuses can change concurrently and risk requires tight control, use transactions or appropriate version-checking mechanisms.

A query with `WHERE tenant_id = ...` helps keep data scope, yet the tenant value still must come from a verified context.

### 11.2. Audits and data must avoid diverging

If sensitive changes commit yet the process stops before writing logs, evidence can be lost. Conversely, logging "success" before committing can fabricate false evidence.

An audit or outbox record in the same store transaction can be used, followed by event emission per design. Across multiple independent systems, define how to detect and reconcile gaps.

An `ALLOW` decision and a `SUCCESS` update result are two events with different meanings. A permitted request can still fail due to data conflicts.

## 12. Indirect access paths are also within protection scope

### 12.1. Views, functions, exports, and operational tools

A service lacking read access to a base table can still see data through a view, function, report, or export endpoint configured with broader privileges.

Inventory all interfaces capable of accessing the store, rather than examining only one API or one database account.

Internal support tools must also enforce permissions per user. The label "internal" does not prove every employee is allowed to read every identity.

### 12.2. Backups and export files

Backups can contain data masked by main APIs. Permission to download backups or generate broad exports can equate to direct read access over vast numbers of profiles.

Control who can export, purpose, data scope, storage locations, and retention periods. Exported files are no longer governed intact by source API policies, requiring separate protections.

Do not use improperly sanitized production identity data to populate test environments just because those environments have few users.

### 12.3. Logs and observability systems

Debug logs containing raw recovery requests can leak tokens. Query logs containing full profile fields can create another sensitive data copy.

Select telemetry sufficient for investigation and restrict viewing permissions. Someone allowed to inspect system errors does not necessarily need to see all user data.

### 12.4. Deployment accounts

Migration accounts may need to modify schemas or policies, yet should not be fixed credentials used by the application for all queries.

Deployment permissions need proper scope and usage workflows. If a pipeline can be altered to grant broader roles, runtime privilege separation is only valuable when the deployment path is also controlled.

## 13. When the store or decision engine is unavailable

Separate three situations:

```text
DENY:
    determined actor lacks appropriate permissions

NOT_FOUND:
    read the store yet no object exists within scope

UNAVAILABLE:
    undetermined due to system or mandatory source failure
```

APIs can limit outward error details, yet the server side still needs the true cause to handle properly.

A connection error should not trigger a fallback using an admin account. A policy failure also should not default to letting all write operations continue.

For functions permitted to use caches during outages, policies must specify data age, operations, and exact scope. An exception for reading display names must not silently expand to resetting MFA or swapping SSO links.

### 13.1. Emergency access paths

Organizations may need incident-handling mechanisms when normal admin paths break. That mechanism should have separate identities, scope, usage evidence, and post-incident revocation workflows.

Do not leave a shared admin credential inside every service's configuration under the name "backup."

After using emergency privileges, reconcile changes and terminate temporary rights. Time bounds written in a ticket take effect only if tools or workflows actually enforce them.

## 14. Auditing store access permissions

An illustrative event for a sensitive change:

```json
{
  "actorId": "support-42",
  "workloadId": "support-console",
  "tenantId": "tenant-a",
  "operation": "identity.membership.suspend",
  "targetSubjectId": "usr-1042",
  "changedFields": ["membershipStatus"],
  "authorizationDecision": "ALLOW",
  "operationResult": "SUCCESS",
  "targetVersion": 12,
  "policyVersion": "identity-access-9",
  "correlationId": "request-83d1"
}
```

This is an illustrative application schema. Which fields to log depends on traceability needs and data sensitivity.

For permission, link, or authenticator changes, retain sufficient grounds to answer:

```text
Who requested?
Which workload executed?
Which object and scope were affected?
Which permission or approval authorized it?
Did the operation actually succeed?
Which data and policy versions can it be traced back to?
```

Raw secrets, verifiers, or tokens do not need to be placed in logs to answer these questions.

### 14.1. Signals worth monitoring

| Signal | What may need checking |
| --- | --- |
| Many denied identity listing requests | Integration error or data enumeration behavior |
| Profile API attempting to edit roles or status | Overly broad binding or unauthorized requests |
| Connector writing to a different tenant | Misconfigured scope or abused credentials |
| Service unexpectedly gaining extra permissions | Indirect grant paths or deployment changes |
| Sensitive actions using shared identities | Lack of individual accountability |
| Role revoked yet access still succeeds | Caches, sessions, or check-bypassing paths |
| Bulk profile reads or exports | Unneeded functions or out-of-scope access |
| Policies modified outside workflow | Risks on the management plane |

Alerts must be evaluated in context. Not every denial is an attack, and not every successful access aligns with real need.

## 15. Testing with real identities and real outcomes

| Scenario | Outcome to verify |
| --- | --- |
| User reads own profile | Receives only permitted data |
| User changes ID to someone else | Cannot read or edit without permission |
| Same username in two tenants | Scopes are not mixed |
| Name-edit API receives extra role field | Protected field is not updated |
| Service has SELECT on only certain columns | Cannot fetch extra sensitive data via broad queries |
| Role with tenant A RLS | Sees no tenant B rows per design |
| Role granted broader membership | Effective permission change detected |
| Tests run as owner or admin | Never use those results as proof regular roles are bounded |
| Self-service directory account | Edits only assigned fields and entries |
| Privileged-identity binds | Distinguished from normal application paths |
| Connector sends fake source or tenant | Does not become trusted context |
| Group edit containing out-of-scope references | Unauthorized relationship blocked |
| Role revoked while session remains active | Effectiveness per commitments verified |
| Store timeouts or policy errors | Does not fall back to privileged operations |
| Update using stale version | Does not resurrect old statuses or permissions |
| Views, exports, or logs | Do not create unintended data-reading paths |
| Sensitive change fails on commit | Audit does not falsely log success |
| Emergency privileges expire | Cannot continue using past limits |

Testing should go through real API paths and also test store connections under appropriate workload credentials. Unit tests of a decision engine do not prove server ACLs or privileges are applied.

For denied operations, check that data stays unchanged with no unintended side effects, such as issuing tokens, sending recovery messages, or creating grants.

If the goal is preventing reads, inspect responses, secondary queries, and related export channels; if the goal is preventing writes, inspect final store state.

## 16. Application scenario: tenant support team

A tenant A support agent needs to read names, view membership status, and temporarily suspend members per duty.

The design can separate:

```text
identity.profile.read
identity.membership.read
identity.membership.suspend
```

These permissions do not include:

```text
identity.authenticator.reset
identity.external-link.replace
identity.role.grant-platform-admin
identity.store-policy.modify
```

At the API, the actor must belong to tenant A's support scope and operate on valid memberships of tenant A. At the store, the support workload holds only privileges needed for designed operations, without using full-database owner credentials.

If the support agent sends an extra `emailVerified=true`, swaps target to tenant B, or calls the MFA reset endpoint, those requests must be rejected under corresponding policies.

When the support shift ends, temporary permissions are revoked and effectiveness checked against active sessions. Audits capture which agent requested, which workload executed, and which records changed.

The scenario illustrates that support permissions are a concrete set of operations in a concrete scope, not a renamed store-wide administrative role.

## 17. Practical takeaways

An identity store does not hold merely information to read; it holds relationships and evidence capable of altering account control. Both data access and store policy modification permissions must be managed.

Designs should keep end users, connecting workloads, operations, targets, tenants, and fields clear. Application-layer mechanisms coordinate with database privileges, RLS, or directory ACLs to bound effective permissions.

A complete control must be verifiable: the right person performs the right actions, unauthorized requests produce no side effects, revoked permissions do not persist via side channels, and evidence suffices to explain significant changes.
