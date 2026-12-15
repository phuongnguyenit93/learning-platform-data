# Role attribute

## 1. What does role as an identity attribute mean?

A role attribute is an attribute representing the roles assigned to an identity or currently permitted for use within a defined scope. Values can be `BILLING_READER`, `BILLING_APPROVER`, or `COURSE_INSTRUCTOR`, depending on the system's vocabulary.

A role attribute can appear in a user profile, entitlement store, provisioning data, authorization query result, or a token claim. Storage location does not automatically make that value trustworthy or still valid. The system must know who is allowed to assert the role, where the role applies, and when it may be used to make decisions.

For example, Lan has the `BILLING_APPROVER` role at enterprise A. When Lan switches to operating on enterprise B, simply checking the string `BILLING_APPROVER` in an aggregated profile is not enough. A role at A does not automatically create invoice-approval permissions at B.

In this lesson, a billing application serves as a hypothetical scenario to clarify how to manage role attributes in IAM. The role names, schemas, durations, and illustrative policies are choices of the example, not mandatory universal standards.

After this lesson, learners should be able to:

- Distinguish roles from permissions, groups, job titles, and OAuth scopes.
- Represent role sets together with application scope, tenant scope, and validity period.
- Identify authoritative sources, edit permissions, and role mapping rules.
- Distinguish assigned roles, activated roles, and effective permissions of an action.
- Handle missing data, unrecognized roles, stale caches, and permission changes.
- Read a Java example to understand how to derive an effective role set from managed facts.

## 2. How do role attributes and the RBAC model relate?

In RBAC, users are assigned roles and roles are associated with permissions. A role attribute is a user-side representation of that relationship; it is not the entire model yet. You still need to define what operations each role allows and what constraints apply. This distinction among users, roles, and permissions aligns with NIST's foundational description of RBAC. [Source: NIST Role Based Access Control](https://csrc.nist.gov/projects/role-based-access-control).

A simple example:

```text
Identity Lan
    is assigned BILLING_READER at tenant A

BILLING_READER of the billing application
    maps to invoice.read

A specific request
    requires invoice.read
    and the invoice must belong to an authorized resource scope
```

Three data layers must be distinguished:

| Layer | Example | Question it answers |
| --- | --- | --- |
| Role definition | `BILLING_READER` comprises permission `invoice.read` | How is the role defined? |
| Role assignment | Lan receives `BILLING_READER` at tenant A until a given time | Who is assigned the role, and in what scope? |
| Effective role attribute | Valid role set for Lan in billing/tenant A at evaluation time | Which roles can policies currently use? |

If `roles: ["BILLING_READER"]` is placed into a context while losing the assignment's tenant and expiration, scoped information has been turned into seemingly global information.

Roles can also be an input to ABAC. For instance, a policy may permit approval when the user holds the right role, the invoice belongs to the same tenant, the amount is within the limit, and the approver is not the creator. Using role attributes does not force every decision to rely solely on roles.

## 3. Related concepts that must not be swapped

| Concept | Meaning in the example | Mistake if treated as equivalent to role |
| --- | --- | --- |
| Permission | `invoice.approve` is a policy-permitted action | Treating a role name as the entire condition permitting a specific invoice |
| Group | `finance-team-a` is a jointly managed group of people | Automatically giving approval rights to every group containing "finance" |
| Job title | `Finance Manager` is a title in an HR profile | Anyone who can edit job titles automatically gains admin rights |
| Department | `FINANCE` is an organizational unit | Ignoring that some employees only have read access |
| OAuth scope | `invoice:read` is a scope string in an API access contract | Skipping all user and resource checks when the scope is present |
| Entitlement | A system-defined access right or capability | Assuming all entitlements share the structure and semantics of roles |
| Ownership | Lan is the handler of invoice H1 | Assuming Lan can edit all invoices because of an employee role |

A group can be mapped to a role, but that mapping is a policy that must be managed. For instance, only a group with stable ID `group-finance-approvers-a` from a designated directory maps to `BILLING_APPROVER` in tenant A. Do not decide by mutable display names or a string search like `contains("admin")`.

Job titles and departments can be facts used to grant roles under approved rules. For example, active finance staff might receive basic read permissions. Turning a job title into approval or admin rights requires separate decisions on accountability, limits, and conflict controls.

## 4. Data model: do not just store a single `role` string

### 4.1. One identity can hold multiple roles

One person can both read invoices and export reports. Using a single field and overwriting it whenever a new right is granted easily loses old roles or creates undefined precedence.

Representing a simple role set within an already-scoped context:

```json
{
  "application": "billing",
  "tenantId": "tenant-a",
  "effectiveRoles": [
    "BILLING_READER",
    "REPORT_EXPORTER"
  ]
}
```

`effectiveRoles` is a custom field for the example. The array does not imply the first role is the strongest. Policies consume the set of values per contract; do not pick the first role to make decisions.

### 4.2. Assignments must retain granting context

When managing lifecycles, an assignment record needs more information than the role name:

```json
{
  "assignmentId": "grant-example-101",
  "subject": {
    "issuer": "https://identity.example.test",
    "subjectId": "user-lan"
  },
  "application": "billing",
  "tenantId": "tenant-a",
  "roleCode": "BILLING_APPROVER",
  "state": "ACTIVE",
  "validFrom": "2026-11-26T02:00:00Z",
  "validUntil": "2026-11-26T10:00:00Z",
  "authority": "billing-access-control",
  "grantReason": "Approved invoice-approval shift coverage",
  "version": 12
}
```

This is a hypothetical internal schema, not a standard SCIM record. Timestamps use UTC for consistent representation. The authority name in JSON is only a source identifier; it is not cryptographic proof that the source actually granted the role.

The fields answer different questions:

- `assignmentId`: distinguishes two grants of the same role for revocation and auditing.
- `subject`: identifies the exact person within the issuer's namespace.
- `application` and `tenantId`: define role scope.
- `roleCode`: stable business key of the role definition.
- `state`: whether the assignment is active, suspended, or revoked.
- `validFrom`, `validUntil`: validity window of this grant.
- `authority`: authoritative source verified by the system when ingesting the data.
- `version`: supports change detection and synchronization if an update mechanism exists.

One person may receive the same role through two different sources or assignments. Revoking one assignment does not necessarily remove the role if another valid assignment remains. The entitlement store must preserve provenance to explain why a role stays effective.

### 4.3. Separating role code and display label

```text
roleCode: BILLING_APPROVER
displayName: Invoice Approver
```

Role codes used in policies must be stable. Display labels can change with language or organizational terminology. Changing a label from "Invoice Approver" to "Approval Specialist" should not accidentally alter permissions.

Do not use prefixes, spaces, or alphabetical order to infer hierarchy. `SUPER_READER` does not automatically inherit `READER`; `ADMIN` is not automatically greater than every other role. If a role hierarchy exists, inheritance relationships must be defined and enforced by the system.

## 5. Scope is part of a role's meaning

### 5.1. Roles with the same name can belong to different namespaces

In a learning application, `INSTRUCTOR` may create lectures. In an internal orchestration system, a similar name may carry different rights. Keeping only a single global role string causes systems to misinterpret one another.

A role definition key can include:

```text
namespace or application + roleCode
```

A specific assignment also needs subject and data scope:

```text
subject + application + tenant/resource scope + roleCode + validity
```

Depending on the system, scope may be an organization, project, course, or individual resource. You do not have to cram every scope type into one role name string. Storing structured scope is usually easier to check than parsing `ADMIN_PROJECT_A_TENANT_B` in multiple places.

### 5.2. Example of one person having different rights in two tenants

| Subject | Application | Tenant | Role | Validity |
| --- | --- | --- | --- | --- |
| Lan | billing | A | `BILLING_APPROVER` | Currently effective |
| Lan | billing | B | `BILLING_READER` | Currently effective |
| Lan | learning | A | `COURSE_INSTRUCTOR` | Currently effective |

When Lan approves an invoice at B, the system must use roles in the `billing/B` context. The approver role at A and the instructor role of the learning application do not satisfy that requirement.

Selecting a tenant in the UI is only a request to switch context. The server must confirm corresponding membership, roles, and resources. Do not let a client send `activeTenant=A` while querying invoice B and checking only role A.

### 5.3. Tenant administration vs. platform administration

A tenant admin can manage members of their own enterprise. A platform admin can perform certain platform-wide operational actions. These are two different permission scopes, even though both have "admin" in their display names.

Role-granting policies must specify which roles a tenant admin may grant, to whom, and within which tenant. Do not assume anyone permitted to manage users is allowed to grant every role the system has ever defined.

Special cross-tenant access, if required by business needs, must have an explicit permission type and approval path. Do not treat a missing `tenantId` as an implicit signal that a role has global scope.

## 6. Assigned roles, activated roles, and effective roles

A role may already exist in the entitlement store yet not be usable for the current request.

```mermaid
flowchart TD
    A[Granted assignments] --> B[Filter matching subject, application, and scope]
    B --> C[Filter state and validity interval]
    C --> D[Apply trusted sources and defined inheritance]
    D --> E[Apply activation conditions if system has them]
    E --> F[Effective role set for current context]
    F --> G[Action, resource, and additional constraint policy]
```

In the hypothetical design:

- **Assigned roles:** roles recorded via assignments.
- **Eligible roles:** roles a user is eligible to activate via a privileged workflow, if any.
- **Activated roles:** roles activated for a specific session or time window.
- **Effective roles:** the set of roles accepted by policy for the evaluated context after necessary filtering steps.

State names can vary across products. Not every system has full eligible and activated steps. What matters is not using the existence of an assignment as a substitute for all remaining conditions.

For example, Lan is allowed to request activation of `BILLING_APPROVER` during a shift, but still needs approval and additional authentication. Putting that role into a token as already active simply upon eligibility can bypass the activation workflow.

If using role hierarchy, effective roles may include inherited roles. For instance, `BILLING_APPROVER` inherits read rights if policy specifies so. This is a managed relationship; do not infer it from names. Activation may also select only from roles the system allows to be used, never accepting arbitrary roles sent by a client.

## 7. Authoritative sources and attribute edit permissions

### 7.1. Trusted login does not mean every role is trusted

An external IdP may be accepted to authenticate users of tenant A, yet lack authority to grant platform administration roles. Trust scope must be defined by attribute type and the objects that source is authorized to manage.

An example source allocation:

| Source | Facts managed | Limit |
| --- | --- | --- |
| HR system | Employee status, department, job title | Does not grant platform admin |
| Enterprise directory | Organization-managed group memberships | Only mapped group IDs affect app roles |
| Billing entitlement unit | Billing role assignments per tenant | Does not create roles for other apps |
| Tenant admin | A permitted subset of roles within their tenant | Cannot extend to other tenants or platform roles |
| User self-service profile | Display name, UI preferences per design | Cannot edit role attributes used for authorization |

A self-declared value can be stored to support registration, but it should not become an active permission without passing appropriate verification and granting workflows.

### 7.2. Profile update APIs are a common privilege-escalation point

A valid request to edit a profile might only need:

```json
{
  "displayName": "Lan Nguyen",
  "preferredLanguage": "vi"
}
```

If the server binds JSON directly onto a user entity that also contains `roles`, a client can append:

```json
{
  "displayName": "Lan Nguyen",
  "roles": ["PLATFORM_ADMIN"]
}
```

The design countermeasure is using DTOs with an allowlist of updatable fields and separating role-management flows from profile self-editing flows. Permission to call a role-granting API must be checked independently of permission to update personal details.

Even someone permitted to call a role-granting API must be constrained by delegated authority: grantable roles, target tenant, target identity, maximum duration, and approval requirements. Also inspect possibilities for self-granting roles or escalating privileges across multiple steps.

### 7.3. Roles derived from other attributes

A hypothetical rule:

```text
If employee is active
AND department is FINANCE confirmed by HR
AND tenant A membership is active
then BILLING_READER may be granted in tenant A.
```

This rule needs an owner, version, and a mechanism to remove permissions when inputs change. If a department changes while the derived role stays forever, the system accumulates stale permissions.

Do not use an email domain or a self-declared string like `department=FINANCE` as the sole condition for granting sensitive rights. Evaluate the source and whether the requester can edit that fact.

## 8. Exchanging roles via SCIM and tokens

### 8.1. Roles in SCIM

RFC 7643 describes `roles` as a multi-valued User attribute. Its schema uses complex values with fields such as `value`, `display`, `type`, `primary`; the standard does not prescribe a universal role vocabulary. Senders and receivers therefore still need to agree on value semantics. [Source: RFC 7643, Section 4.1.2 and User schema](https://www.rfc-editor.org/rfc/rfc7643.html#section-4.1.2).

An illustrative data snippet using that representation:

```json
{
  "roles": [
    {
      "value": "billing-reader",
      "display": "Invoice Reader",
      "type": "application",
      "primary": true
    }
  ]
}
```

The snippet above is only an attribute fragment, not a complete SCIM User resource. The word `application` and value `billing-reader` are conventions of the example. `primary` indicates the primary or preferred value in a multi-valued attribute; it does not automatically mean the highest privilege or administrative rights. Tenant, expiration, and granting rules still require proper contracts and must not be inferred from display labels.

SCIM serves identity data exchange and management. Provisioning receivers must authenticate the source, verify update authority, and apply approved mappings. A schema-valid payload does not automatically become an access-granting decision.

### 8.2. Roles in JWT access tokens

RFC 9068 mentions `roles`, `groups`, and `entitlements` claims for carrying authorization attributes and points to SCIM representation; it does not define a universal set of role names. Resource servers still combine received facts with context to decide permissions. [Source: RFC 9068, Sections 2.2.3.1 and 4](https://www.rfc-editor.org/rfc/rfc9068.html#section-2.2.3.1).

A custom deployment may agree on custom claims like:

```json
{
  "iss": "https://identity.example.test",
  "sub": "user-lan",
  "aud": "billing-api",
  "app_tenant": "tenant-a",
  "app_roles": ["billing-reader", "billing-approver"]
}
```

This is only an illustrative claim snippet under a custom contract; it is not a complete access token or a mandatory RFC 9068 `roles` claim schema. `app_tenant` and `app_roles` are custom names used within a private system with agreed semantics.

The processing flow must distinguish:

1. Validate the token per applicable profile: signature, issuer, audience, expiration, token type, and mandatory conditions.
2. Check whether that issuer has authority to assert roles for this application and tenant.
3. Validate claim structure and map external names to internal role codes.
4. Determine whether token facts are fresh enough for the action or require extra lookup.
5. Apply policy on action and resource.

Profile checks for JWT access tokens are described in [RFC 9068, Section 4](https://www.rfc-editor.org/rfc/rfc9068.html#section-4). Do not use an ID token simply because it contains a role-named field in place of the access token an API requires.

Signatures protect payloads from tampering after issuance. They do not prove a role has not been revoked since issuance, nor do they give an issuer authority outside the scope configured by the resource server.

### 8.3. Mappings must bind source and scope

Example mapping contract:

| Accepted source and scope | External value | Internal role |
| --- | --- | --- |
| Enterprise A IdP, billing, tenant A | `billing-reader` | `BILLING_READER` at A |
| Enterprise A IdP, billing, tenant A | `billing-approver` | `BILLING_APPROVER` at A |
| Enterprise A IdP, billing, tenant B | `billing-approver` | Not granted via this source |
| Enterprise A IdP, platform | `platform-admin` | Not granted via this source |

For the custom claim `app_roles`, the example chooses a contract of a closed-list string array. If receiving a string instead of an array, elements of another type, or unrecognized values, the adapter must error per contract and create no permissions from that data. This is a choice of the example; another integration might ignore unknown roles if compatibility policy permits, but must never turn them into a default privileged role.

Do not automatically uppercase all values, strip spaces, and accept any name matching an internal enum. Normalization rules must follow each source's contract and avoid collisions. Keeping stable codes, explicit mappings, and mapping versions helps investigate permission changes.

## 9. Java example: deriving a properly scoped effective role set

### 9.1. Example contract

The Java 17+ snippet below processes an internal entitlement snapshot after the integration layer has authenticated the source and mapped the data. It does not validate JWTs, handle SCIM, or allow binding a request body as trusted facts.

The example chooses these rules:

- The snapshot describes only one subject and one tenant.
- Roles are filtered by the billing application.
- Each role code has its own set of accepted authorities.
- Account and membership must be active.
- The assignment must be enabled and within the validity window `[validFrom, validUntil)`.
- The snapshot must be fresher than 30 seconds; this value is illustrative only.
- Role hierarchy and privileged activation workflows are not implemented in this snippet.

### 9.2. Data types

```java
import java.time.Duration;
import java.time.Instant;
import java.util.EnumSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.UUID;

enum RoleCode {
    BILLING_READER,
    BILLING_APPROVER
}

record SubjectKey(String issuer, String subjectId) {
    SubjectKey {
        Objects.requireNonNull(issuer);
        Objects.requireNonNull(subjectId);
        if (issuer.isBlank() || subjectId.isBlank()) {
            throw new IllegalArgumentException("Missing subject identity");
        }
    }
}

record RoleGrant(
        UUID assignmentId,
        String authority,
        String application,
        UUID tenantId,
        RoleCode role,
        boolean enabled,
        Instant validFrom,
        Instant validUntil) {
    RoleGrant {
        Objects.requireNonNull(assignmentId);
        Objects.requireNonNull(authority);
        Objects.requireNonNull(application);
        Objects.requireNonNull(tenantId);
        Objects.requireNonNull(role);
        Objects.requireNonNull(validFrom);
        if (validUntil != null && !validUntil.isAfter(validFrom)) {
            throw new IllegalArgumentException("Invalid validity interval");
        }
    }
}

record RoleSnapshot(
        SubjectKey subject,
        UUID tenantId,
        boolean accountActive,
        boolean membershipActive,
        Instant observedAt,
        long version,
        List<RoleGrant> grants) {
    RoleSnapshot {
        Objects.requireNonNull(subject);
        Objects.requireNonNull(tenantId);
        Objects.requireNonNull(observedAt);
        grants = List.copyOf(grants);
    }
}
```

`validUntil = null` in this internal schema means no expiration timestamp is set, not that the assignment can never be revoked. `version` is for change tracking; self-declaring a version inside a payload does not make the payload trustworthy.

`SubjectKey` holds both issuer and subject ID to avoid mixing two people from different sources just because their subject strings match. The issuer string must be matched against the contract by the authentication layer, not taken arbitrarily from a request and treated as trusted.

### 9.3. Resolver that does not escalate privileges when data is missing or stale

```java
final class RoleResolver {
    private static final String APPLICATION = "billing";
    private static final Duration MAX_AGE = Duration.ofSeconds(30);

    private static final Map<RoleCode, Set<String>> AUTHORITIES = Map.of(
            RoleCode.BILLING_READER,
            Set.of("billing-access-control", "hr-role-bridge"),
            RoleCode.BILLING_APPROVER,
            Set.of("billing-access-control"));

    Set<RoleCode> resolve(
            SubjectKey requestedSubject,
            UUID requestedTenant,
            RoleSnapshot snapshot,
            Instant now) {
        Objects.requireNonNull(requestedSubject);
        Objects.requireNonNull(requestedTenant);
        Objects.requireNonNull(snapshot);
        Objects.requireNonNull(now);

        if (!requestedSubject.equals(snapshot.subject())
                || !requestedTenant.equals(snapshot.tenantId())) {
            throw new IllegalArgumentException("Snapshot context mismatch");
        }

        Instant observedAt = snapshot.observedAt();
        if (observedAt.isAfter(now)
                || !now.isBefore(observedAt.plus(MAX_AGE))) {
            throw new IllegalStateException("Role snapshot is not fresh");
        }

        if (!snapshot.accountActive() || !snapshot.membershipActive()) {
            return Set.of();
        }

        EnumSet<RoleCode> effective = EnumSet.noneOf(RoleCode.class);
        for (RoleGrant grant : snapshot.grants()) {
            if (!requestedTenant.equals(grant.tenantId())) {
                throw new IllegalArgumentException("Grant tenant mismatch");
            }
            if (!APPLICATION.equals(grant.application())) {
                continue;
            }

            Set<String> allowedAuthorities = AUTHORITIES.get(grant.role());
            if (allowedAuthorities == null
                    || !allowedAuthorities.contains(grant.authority())) {
                throw new IllegalArgumentException("Role authority mismatch");
            }

            boolean started = !now.isBefore(grant.validFrom());
            boolean notExpired = grant.validUntil() == null
                    || now.isBefore(grant.validUntil());

            if (grant.enabled() && started && notExpired) {
                effective.add(grant.role());
            }
        }
        return Set.copyOf(effective);
    }
}
```

The authority strings in code are internal configuration keys. The resolver is only meaningful when data arrives from a verified store or adapter; letting clients send `authority="billing-access-control"` breaks input assumptions.

In the example, source `hr-role-bridge` is authorized to create reader roles but not approver roles. This is why you should not maintain a single trusted-source list for all roles.

`observedAt` must reflect a meaningful fact-confirmation timestamp per contract. Reading a stale cache entry and replacing `observedAt` with current time does not make permissions fresher. A 30-second freshness snapshot also provides only that corresponding guarantee, not instant revocation.

If a snapshot has an invalid assignment or an over-scoped source, the example chooses to fail the entire resolution. Another data-isolation mechanism can be designed, but a privileged role set must never be returned based on a snapshot whose trustworthiness the system has not established. The API layer must map errors into appropriate responses and audits without exposing internal details directly externally.

### 9.4. Role set is not yet the final outcome for a resource

After the resolver returns `BILLING_APPROVER`, the invoice-approval policy must still check business conditions:

```text
Allow invoice.approve when:
    effectiveRoles contains BILLING_APPROVER
    AND resource belongs to the evaluated application and tenant
    AND invoice is pending approval
    AND approver is not the creator
    AND amount is within the approver's limit
    AND additional authentication conditions are met if any
```

Policies must also use facts fresh enough for the action type and handle changes between check and update. The resolver in this lesson only illustrates role attributes; it does not replace object access control, transaction consistency, or enforcement-point permission checks.

## 10. Lifecycle of a role attribute

### 10.1. Granting, adjusting, and revoking

A lifecycle can include:

1. **Request:** specify identity, role, scope, justification, and needed duration.
2. **Approval:** verify granter authority and that assignment violates no constraints.
3. **Recording:** create assignment with ID and provenance trail.
4. **Distribution:** update directory, cache, tokens, or authorization store per architecture.
5. **Usage:** compute effective role set for each action's context.
6. **Review:** confirm permissions remain needed when organization or duties change.
7. **Revocation/expiration:** disable assignment and handle related fact copies.

Changing a person's role and changing a role's permissions are two different types of change. Adding `invoice.export` to `BILLING_READER` can escalate permissions for everyone holding that role without any new assignment. Therefore role definitions and mappings also need versioning, approvers, and impact analysis.

### 10.2. Permissions can exist in multiple copies

When revoking a role, places to check can include:

- Original assignment record.
- Group memberships generating derived assignments.
- Effective-roles caches at services.
- Tokens carrying already-issued roles.
- Sessions with activated roles.
- Queued jobs or grants issued for long-running tasks.

Deleting a role from a directory does not automatically modify already-issued tokens. Designs must define server-side fact usage, lifetime bounds, or appropriate invalidation mechanisms. Do not declare revocation complete before all access paths within scope meet the revocation latency target.

### 10.3. Example revocation timeline

```text
09:00: Lan receives BILLING_APPROVER at tenant A for a shift.
09:30: A token is issued, carrying role facts at issuance time.
09:35: The assignment is revoked in the entitlement store.
09:36: Lan sends an approval request with the still-unexpired token.
```

If the API only inspects roles inside the token, it may still permit at 09:36. If the contract requires revocation within 30 seconds, a check or fact-refresh mechanism meeting that bound is needed. Simply reducing cache time while still treating tokens as a standalone role source may miss the goal.

When measuring revocation time, account for source-change detection, event delivery, cache updates, in-flight tasks, and disconnected periods. A single TTL number does not describe total system lag.

## 11. Multiple roles, conflicts, and separation of duties

### 11.1. No default strength ordering

One person may receive both `BILLING_READER` and `REPORT_EXPORTER`. Policy may union the allowed permissions of both roles, yet specific actions remain subject to extra constraints. Never pick the "highest" role by name, ordinal number, or array position.

If explicit deny exists, the policy engine must define how allow and deny combine. Role attributes themselves do not decide whether deny takes precedence; that belongs to policy semantics.

### 11.2. Static and dynamic separation of duties

In one design, two roles may be forbidden from simultaneous assignment to avoid conflicting responsibilities. For instance, an admin role granting permissions cannot simultaneously hold an independent audit role per organizational rules. This is an assignment-time constraint.

Another design may allow one person to both create and approve invoices, but forbid self-approving an invoice they created. This is a per-transaction constraint requiring knowledge of the resource and creator, not checkable from a general role set alone.

| Constraint | Facts needed | Primary enforcement point in example |
| --- | --- | --- |
| Cannot hold two conflicting roles simultaneously | Assignment set and conflict rules | Granting workflow |
| Cannot activate two roles in the same session | Eligible roles and session activation | Activation workflow |
| Cannot approve an invoice created by oneself | Approver identity and invoice `createdBy` | Business execution policy |
| Cannot exceed approval limit | Role, limit, and monetary amount | Specific action policy |

Rejecting only in the granting UI is insufficient if APIs, provisioning, or import jobs can still create violating assignments. Constraints must be placed where all relevant write paths are controlled, with proper concurrency handling.

## 12. Missing, malformed, or stale data

| Situation | Interpretation to uphold | Contract-chosen behavior |
| --- | --- | --- |
| No roles granted | User has no roles in evaluated scope | Return empty set and deny role-requiring action |
| Role claim not issued | Cannot confirm grant state | Query designated source or deny role-requiring condition |
| Claim has wrong type | Data violates contract | Report fact error; do not coerce into a privileged role |
| Unknown role | No approved mapping exists | Error or ignore per integration contract |
| Source not authorized to manage that role | Lacks assertion authority | Create no permissions from this value |
| Stale snapshot | Does not meet freshness requirement | Refresh or block operation requiring fresh facts |
| Missing or conflicting tenant | Cannot determine role scope | Reject or require valid context per API |
| Directory error | Failed to read facts, distinct from truly empty role set | Never fall back to a high-privilege role |

"Having no roles" must be distinguished from "unable to read roles." Both situations may lead to blocking the operation, yet require different reason codes and remediation. Mixing them in logs makes it hard for operations to tell whether the user truly lacks permissions or the entitlement system is disrupted.

Public access or baseline post-signup rights must be documented explicitly. Never use an absent `roles` field to automatically grant `ADMIN`, nor assume authenticated users always hold baseline business rights outside the contract.

## 13. Verifying role attributes

The following checks verify attribute representation and usage, rather than just looking at visible UI buttons.

| Test case | Outcome to observe |
| --- | --- |
| Lan has approver role at A, reader at B | Cannot approve invoice B using role A |
| Two issuers emit the same subject ID | Assignments for the two identities are not mixed |
| User edits profile and adds `roles` | Does not alter the entitlement store |
| HR bridge sends approver role while only allowed reader | Adapter or resolver rejects over-scoped authority |
| Role has `validFrom` in the future | Does not appear in effective set yet |
| Evaluation timestamp equals `validUntil` | Role is expired per the example's half-open interval |
| Assignment is disabled | No role produced from that assignment |
| One of two assignments for the same role is revoked | Role is lost only if no other valid grant path remains |
| Snapshot exceeds allowed age | Not continued as fresh facts |
| Role `displayName` changed | Permissions unchanged if role definition unchanged |
| Unmapped external role received | No default privileged role appears |
| User creates and tries to approve same invoice | Transaction policy enforces separation-of-duties constraint |
| Permission added to role definition | Subjects receiving escalated privileges can be assessed |

For caches, verify keys cover subject, issuer, application, and tenant, along with version or validity facts used by the design. A cache keyed only by `userId` can reuse tenant A roles when the person switches to B.

For provisioning, test both removal and update paths. A sync path that only adds roles without removing old ones when a user changes groups causes permission accumulation.

For concurrent updates, test whether two individually valid role-grant requests can create a forbidden combination when written together. Simply reading the current list and writing without a consistency mechanism may fail to uphold that constraint.

## 14. Auditing and explaining permissions

When a user asks "Why do I have this role?", the system should trace the grant path rather than only returning an array of strings.

An illustrative role-grant event may record:

```json
{
  "event": "role_assignment_granted",
  "assignmentId": "grant-example-101",
  "subjectId": "user-lan",
  "application": "billing",
  "tenantId": "tenant-a",
  "roleCode": "BILLING_APPROVER",
  "actorId": "admin-example-07",
  "approvalRef": "approval-example-42",
  "mappingVersion": "billing-role-mapping-v2",
  "assignmentVersion": 12
}
```

Values are mock data. In production, identifier details, grant reasons, and permission histories must restrict read access for audit purposes. Do not log tokens or authentication secrets to prove roles.

A complete permission explanation might be:

```text
Lan has BILLING_READER in tenant A
because Lan belongs to group ID X managed by directory A;
mapping version M maps group X to that role;
assignment Y is active at time T.
```

Explanations are also needed for denials: right role but wrong tenant, expired assignment, unauthorized source, unactivated role, or unmet resource conditions. These internal details need not be exposed verbatim in public responses.

Access reviews should cover assignments, role definitions, and mappings. A review that only checks the list of people holding a role misses whether the permissions inside that role itself expanded.

## 15. Practice exercises

### Scenario 1: Single `role = ADMIN` field

An application lets users join multiple enterprises but has only one role field on the user table. A's admin invites Lan as admin of A; afterward Lan also sees B's admin page. Where must the model be fixed?

**Hint:** role assignments need to be attached to membership or tenant scope, and enforcement points must use the right context. Merely renaming `ADMIN` to `TENANT_ADMIN` while still storing it globally does not solve the issue.

### Scenario 2: Signed therefore trust all roles

A customer's IdP issues a claim containing `platform-admin`. The resource server verified the signature. Should that role be accepted?

**Hint:** authenticating the issuer does not replace restricting the issuer's authority. Check mappings by issuer, application, tenant, and grantable role types. Customers can manage their own tenant members without managing platform rights.

### Scenario 3: Revoked in database yet user keeps operating

The entitlement store disabled the approver role, yet an old access token has two hours left. The API only reads roles from the token. Point out the gap in the revocation promise.

**Hint:** identify every place decisions rely on role copies and refresh mechanisms. To commit to a revocation window, the execution path needs an enforcing design, not just source updates.

### Scenario 4: `primary = true` in role data

An adapter treats the role with `primary = true` as an admin role and ignores remaining roles. Where is the bug?

**Hint:** a priority flag in a multi-valued attribute does not define permission sets or grant privileges. Roles must be interpreted by code and mapping, never by display flags or ordering.

### Scenario 5: Role disappears then reappears

An admin revokes a `BILLING_READER` assignment, yet the next sync from the group directory recreates read permission. What must be analyzed?

**Hint:** check which grant paths exist for the role and which source is the owner. If group membership remains a granting input, address that path or define a controlled exception. Do not delete copies individually and treat the still-present source rule as a random bug.

## 16. Questions to answer before using roles in policy

A role attribute clear enough for IAM must answer:

1. Is this value a stable code or a display label?
2. Which namespace, application, and tenant does it belong to?
3. Who is allowed to grant, edit, confirm, and revoke it?
4. Is it an assigned role, eligible for activation, or already effective?
5. Which validity window and state make the assignment usable?
6. How are mappings from external sources managed and verified?
7. When permissions change, how soon do tokens, caches, sessions, and running tasks reflect the change?
8. What resource, limit, and separation-of-duties conditions must policy still check?

A role string only provides protection when the system preserves its meaning, scope, and provenance all the way to the decision point. Managing that attribute well makes granting, auditing, and revocation explainable while preventing a role valid in one place from turning into improper permissions in another.
