# Identity uniqueness

## Lesson objectives

Two identity providers both have a user with ID `u-42`. Two tenants both have a login account named `admin`. An email address is transferred from a departed employee to a new hire. In all three situations, comparing a single identifier string can cause a system to misidentify the subject.

**Identity uniqueness** is the requirement that enables a system to accurately distinguish subjects within a defined identifier scope. For IAM, this requirement must be examined alongside issuer, lifecycle, account mapping, and how permissions are referenced.

After this lesson, you can:

- Determine the scope within which an identifier is guaranteed unique.
- Distinguish internal identifiers, external identifiers, and login aliases.
- Choose appropriate keys for multi-tenant applications and identity federation.
- Prevent mis-granting permissions due to email reuse, lost scope, or erroneous account merges.
- Understand the role of data constraints and transactions when multiple provisioning requests run concurrently.

## 1. Uniqueness must be paired with scope

An identifier is a value used to point to a subject or record. It only has unique meaning when you know its **namespace**—the identifier space within which the value is issued and interpreted.

```text
identifier = "u-42"
```

With this value alone, you do not yet know which system the subject belongs to. When adding scope:

```text
(namespace = Directory A, identifier = u-42)
(namespace = Directory B, identifier = u-42)
```

we may be talking about two different subjects. There is no collision if each directory guarantees uniqueness only within its own scope. Collisions appear when an application drops the namespace and merges both into the same user.

A complete statement must answer:

1. Which source issued the value?
2. Is it unique within one application, tenant, organization, or multiple systems?
3. Is it unique at one point in time or never reassigned throughout its lifecycle?
4. What are the comparison and normalization rules for the value?

For example, "unique username" lacks detail. "Username after normalization per tenant rules, unique across accounts within that tenant" states a requirement that can be implemented and tested.

## 2. Uniqueness does not mean one person has only one account

One person can have a personal account, an employee account, and a separate administrative account. A workload can have different identities for development and production. Having multiple such identities does not by itself violate uniqueness.

What must be avoided is **two different subjects being interpreted as the same identity** or **a reference failing to clarify which subject is meant**.

Conversely, two different accounts can genuinely belong to the same real-world person. Different UUIDs do not prove they are two different humans. To ensure each person has only one profile in a business workflow, additional reconciliation and proofing mechanisms are needed; you cannot rely solely on the primary key of an accounts table.

| Requirement | Meaning | Commonly involved mechanism |
|---|---|---|
| Unique record identifier | Two records never share the same key within the defined scope | Primary key, unique constraint |
| Unique external identity link | An identity from an external source is not wrongly attached to multiple principals in the chosen model | Namespaced key, mapping constraint |
| One profile per person per business rule | Detect and handle profiles that might duplicate a person | Fact reconciliation, proofing, conflict handling |
| Separate privileged accounts | One person holds multiple accounts for distinct purposes | Account policy, privilege management, auditing |

A **principal** is the representation of a subject that the system uses to manage state and evaluate permissions. A subject can be a human user or a workload. The model must specify what each principal represents, rather than assuming every principal corresponds to a single unique real-world person.

## 3. Properties easily confused with uniqueness

| Property | Question | Relationship to uniqueness |
|---|---|---|
| Stability | Does the value stay the same when profile details change? | An email may be unique today yet change tomorrow |
| Non-reassignment | Can an old value be issued again to another subject? | Point-in-time uniqueness does not protect historical references |
| Unpredictability | Can outsiders easily guess the next value? | Sequential IDs can still be unique; unpredictable UUIDs still need permission checks |
| Secrecy | Is the value used as secret evidence? | Account IDs are usually identifiers, not credentials |
| Readability | Is it easy for humans to remember and type? | Memorable names can still collide or change |

A random ID with a sufficiently large space reduces collision probability, yet the system must still ensure two records never store the same key. On the other hand, choosing unpredictable IDs does not replace object-level access controls.

Do not encode roles or departments into long-lived identity keys. When a user transfers units, attributes and permissions must change while references to the subject must remain stable.

## 4. Separating stable identifiers from login aliases

A model typically has three layers:

```text
Login alias or login identifier
  -> Verified link
  -> Stable internal principal
  -> Membership, roles, permissions, and owned data
```

### 4.1. Internal identifiers

`principal_id` can be a business-meaningless value issued once to a principal. Permissions, sessions, owned data, and audit records reference this value together with needed scope.

Desirable properties include:

- Unique within the storage model and chosen usage scope.
- Unchanged when the user changes name, email, or roles.
- Never reassigned to another subject.
- Has a defined handling process for data imports, migrations, or system merges.

### 4.2. Login aliases

Email or username can be used to locate an account. They require their own comparison, normalization, verification, and lifecycle rules.

For example, a user changes email from `lan.old@example.test` to `lan.new@example.test` while keeping `principal-801`. Permissions and history do not need to move to a new subject merely because the contact address changed.

If one login field accepts multiple alias types, avoid situations where one string simultaneously maps to two accounts under different rules. You can require identifying the identifier type or design alias namespaces so lookups are unambiguous.

### 4.3. External identifiers

The application must keep the issuer alongside the subject identifier. With OIDC, the verified `issuer` and `sub` pair identifies the subject under the protocol:

```text
(verified_issuer, verified_sub) -> principal_id

(Issuer A, u-42) -> principal-801
(Issuer B, u-42) -> principal-916
```

Do not take `sub` from an unverified payload to create a principal. Before using the mapping key, the receiving party must validate the response or token per protocol and trust configuration, including audience context and required validity.

Issuer and subject strings must be compared according to protocol rules. Do not arbitrarily lowercase, strip slashes, or alter URLs to merge two sources into one. Changing issuers or migrating IdPs requires a controlled mapping process.

Some OIDC configurations generate different subjects for different applications or application groups. Do not use that difference to definitively conclude two accounts belong to two different people. For other protocols, choose identifiers with matching scope and stability rather than mechanically applying the OIDC model.

## 5. Uniqueness in multi-tenant applications

A tenant is an organizational or customer scope within an application. There are two common models, each leading to different key structures.

### Model A: shared principal, per-tenant membership

The application has one internal principal for a linked subject, and that principal can participate in multiple tenants:

```text
principal-801
  -> member of tenant-A, role reader
  -> member of tenant-B, role editor
```

`principal_id` is unique at the application level. Membership is identified by the `(tenant_id, principal_id)` pair. Roles and permissions must still be bound to the appropriate tenant or resource scope.

Being an admin of tenant A does not make the subject an admin of tenant B. A shared principal key helps identify the subject; it does not merge permissions across tenants.

### Model B: tenant-local identity

Each tenant manages its own account space. In that case, local account IDs can collide:

```text
(tenant-A, user-42)
(tenant-B, user-42)
```

The full key must include the tenant. APIs, caches, events, queues, and logs must preserve this scope. Using `user-42` alone as a cache key can cause one tenant's data or permissions to be read for another tenant.

There is no single mandatory model for every product. What must be consistent is identifier scope across data, API contracts, sessions, and access decisions.

### Even with the right key, permissions still must be checked

A client can send a `tenantId` and `userId` forming a valid key yet still lack access permission. The server must confirm that the active tenant falls within the scope the principal is permitted to use, then check the action on the resource.

Uniqueness answers "which subject are we talking about"; authentication and authorization answer different questions.

## 6. Example data constraints

The SQL schema below illustrates the shared-principal model with OIDC links. This is a data design example, not an implementation requirement for every platform.

```sql
CREATE TABLE principal (
    principal_id UUID PRIMARY KEY,
    principal_type TEXT NOT NULL,
    status TEXT NOT NULL
);

CREATE TABLE external_identity (
    issuer TEXT NOT NULL,
    subject TEXT NOT NULL,
    principal_id UUID NOT NULL REFERENCES principal(principal_id),
    status TEXT NOT NULL,
    PRIMARY KEY (issuer, subject)
);

CREATE TABLE tenant_membership (
    tenant_id UUID NOT NULL,
    principal_id UUID NOT NULL REFERENCES principal(principal_id),
    status TEXT NOT NULL,
    PRIMARY KEY (tenant_id, principal_id)
);
```

The three constraints serve different purposes:

- The primary key of `principal` prevents two records from using the same internal ID.
- The `(issuer, subject)` key prevents an external identity from being recorded as two separate links in this model.
- The `(tenant_id, principal_id)` key prevents duplicating a membership represented by a single record.

In actual implementation, data types and string collation rules must preserve the value-distinction semantics of the protocol. If the database has an inappropriate comparison configuration, a unique constraint might wrongly merge two distinct values.

Constraints do not by themselves verify that an issuer is trusted, a subject is real, or a caller is allowed to create memberships. The application must still check protocol, provisioning policies, status, and administrative permissions.

## 7. Concurrent provisioning: checking beforehand is not enough

Two first-time login requests can check simultaneously and both see no existing identity link:

```text
Request A: no (Issuer A, u-42) yet
Request B: no (Issuer A, u-42) yet

A creates principal-801
B creates principal-802

Both try to create a link for one external identity.
```

If using only "SELECT then INSERT" logic without unique constraints at the authoritative data store, two principals and inconsistent permission relationships can be created.

One approach is combining transactions, unique constraints, and safe retry rules:

```text
function resolveOrProvision(verifiedExternalIdentity):
    key = (
        verifiedExternalIdentity.issuer,
        verifiedExternalIdentity.subject
    )

    existing = findBinding(key)
    if existing is present:
        requireAllowedBindingAndPrincipalState(existing)
        return existing.principalId

    requireProvisioningAllowed(verifiedExternalIdentity)

    try:
        transaction:
            principal = insertNewPrincipalWithFreshId()
            insertExternalBinding(key, principal.id)
        return principal.id
    catch DuplicateExternalBindingKey:
        rollbackFailedTransaction()
        existing = readCommittedBinding(key)
        requireAllowedBindingAndPrincipalState(existing)
        return existing.principalId
```

The pseudocode assumes creating the principal and the link reside in the same transaction; if linking fails, the new principal must not be left behind as an orphaned record. Post-conflict reads must fit the isolation level and database in use.

Only the collision branch for the exact verified binding key should be handled this way. Do not catch all unique errors and automatically merge accounts. Email collisions, disabled old links, or malformed inputs may need separate handling.

Resolving a principal also must not automatically re-grant revoked permissions. JIT provisioning needs clear policies; memberships and roles are created per authorized business rules, not as a side effect of every login.

## 8. Uniqueness over time: do not transfer an old identity to a new person

Suppose Lan had email `support@example.test`, principal `principal-801`, and previously held data-export permissions. After Lan leaves, the email is assigned to Minh.

If the system treats email as a long-term unique key and automatically attaches Minh's sign-in to `principal-801`, Minh can receive Lan's permissions and history.

A sound model must preserve the distinction between:

- An email address reused under organizational processes.
- A principal representing a prior account or subject.
- New permissions to be granted to the person taking over the role.

Minh must not become `principal-801` merely because of having the same email. If transferring permissions or work resources is needed, that is a separate business operation with checks and audit trails.

### When deactivating or deleting an account

Never reassign an old account's `principal_id` to another subject. Historical references, events, or old caches must never accidentally point to a new person.

How deactivated records, used identifier trails, or anonymized data are stored must follow the system's retention and privacy policies. The goal is not retaining all personal data indefinitely, but preserving referential correctness and preventing reassignment from causing identity confusion.

If the same person returns to work, whether to restore the old principal or create a new principal is a matter of account policy. Either way, do not automatically restore all previous permissions merely because email or name matches.

## 9. Merging, splitting, and migrating identities

During operations, you may discover two principals belong to the same person, or a mapping was created erroneously. This is not merely editing a foreign key.

Before merging, verify the relationship between identities and examine:

- Should permissions of the two principals be combined, and who has authority to decide?
- Do tenants allow linking those identities?
- Which sessions, tokens, MFA factors, and recovery methods are attached to which principal?
- How are resource ownership and audit history preserved?
- Is there an erroneous link that needs splitting rather than merging?

Never automatically merge merely because names, emails, or phone numbers match. A merge operation can inadvertently bring administrative privileges onto a login path with a lower assurance level.

When migrating IdPs, issuers or subjects may change. Mapping must use authoritative facts and a controlled process, resolving conflicts before transferring permissions. Do not assume identical subjects at the new source belong to the same subjects as at the old source.

Auditing should record the linking or migration operation, operator, basis, timestamp, and before–after relationships. Do not rewrite all old logs to make it appear as if the new identity existed from the beginning.

## 10. Applying to workloads, sessions, and permissions

### Workloads have their own identifier scope

The name `report-exporter` may appear across multiple clusters or environments. The design must identify the service's logical identity, issuance source, and environment scope; do not let a staging workload receive production permissions due to name collision.

One logical service can also run multiple instances with separate credentials or instance identifiers. Rotating credentials does not necessarily create a new logical principal. Conversely, two workloads with different functions should not share a principal merely for secret-management convenience if separate authorization and auditing are needed.

### Sessions and tokens must preserve the right subject

Sessions should reference a stable principal rather than re-looking up the subject solely by email on every request. Tokens or authentication contexts must be verified before mapping; current account status and permissions are enforced per design.

Uniqueness does not guarantee instantaneous revocation. Deactivating an account or changing links must evaluate impacts on sessions, tokens, and caches. Stale data in these components may remain valid if revocation mechanisms do not handle them.

### RBAC and ABAC need consistent subject keys

RBAC assigns roles to the right principal and scope. ABAC uses attributes attached to the right principal, resource, and authoritative source. Both can make wrong decisions if the identity layer wrongly merged users or lost tenant scope.

SSO and federation also require unique mapping before establishing a local session. MFA increases authentication assurance yet cannot fix an incorrect account mapping.

## 11. Scenarios for self-analysis

| Scenario | Issue to recognize | Handling direction |
|---|---|---|
| Two IdPs both return `sub=u-42` | Lost namespace if storing subject alone | Keep verified issuer together with subject |
| Two tenants both have user ID `42` | Local key used as global key | Pass and validate full tenant scope |
| Email change causes owned data to lose link | Alias used as stable identity key | Reference stable principal and manage aliases separately |
| New hire receives former employee's email and old permissions | Alias reassignment interpreted as identity reuse | Do not auto-link by email; grant permissions per business workflow |
| Two JIT logins create two principals | Missing constraint or concurrency handling | Use constraints and transactions, handle exact collision type |
| Signing in again causes revoked permissions to reappear | Provisioning confused with default permission grant on every login | Separate JIT policy, membership, and permission lifecycle |
| Two accounts with the same name are merged | Display name used as proof of same subject | Verify relationship before linking or merging |
| Valid UUID is used to read someone else's data | Confusing uniqueness with access permission | Check principal, tenant, action, and resource |

When choosing an identity key, write down its uniqueness scope, comparison rules, stability, and non-reassignment policy. Then keep those conditions consistent from the identity store through APIs, sessions, caches, queues, and logs. Only then does the IAM system have an accurate foundation to authenticate, enforce least privilege, and account for who performed each action.
