# Group directory

## 1. What problem does a group directory solve in IAM?

A group directory is the service component or identity store that manages groups and group membership relationships. Instead of maintaining separate lists of authorized users in every application, an organization can manage sets of people or principals with a shared purpose, and then let applications consume that membership according to defined policy.

For example, Lan belongs to enterprise A's finance team. The directory records Lan as a member of the invoice-reading group. The billing application receives group facts from a trusted source and maps that group to read permission in tenant A. When Lan changes duties, membership must be updated and that change must reach the permission enforcement points.

A group directory does not have to be a separate product. It can be part of an enterprise directory, an identity provider, a cloud identity management service, or an internal store. What must be understood is where group data is managed, who has permission to change it, and how applications interpret that data.

After this lesson, learners should be able to:

- Distinguish group, user, role, and organizational unit.
- Choose stable group identifiers instead of display names.
- Distinguish direct, transitive, and conditionally derived membership.
- Read basic group representations in LDAP and SCIM.
- Design group-to-permission mappings bounded by source, tenant, and application.
- Recognize authorization bugs caused by incomplete data, sync lag, or nested groups.
- Understand a Java example resolving membership from a managed snapshot without implicitly treating groups as permission over every resource.

The group names, internal schemas, durations, and application policies below are hypothetical examples. Sections describing specific protocols or platforms include separate references.

## 2. A group is not a user, role, or organizational unit

| Concept | Primary role | Example | What must not be inferred automatically |
| --- | --- | --- | --- |
| User or principal | Represents an entity using the system | Lan, report-export workload | Having permissions simply because the account exists |
| Group | Set of principals or other groups per supported model | `Billing Readers A` | Every member can do everything in billing |
| Role | Set of responsibilities or permissions in an authorization model | `BILLING_READER` | Roles with the same name mean the same thing in every application |
| Permission | Action described in policy | `invoice.read` | Permission on all invoices regardless of tenant |
| Organizational unit | Way to organize or administer objects in a directory model | OU Finance | Everyone in the OU is a member of a specific group |
| Distribution list | Set of addresses or objects for mail delivery | Finance notification mailing list | That list is used to grant application permissions |

A group can be used as an input to grant roles, but requires an owned mapping. If someone merely creates a group named `Admin`, applications should not automatically treat it as platform administrative privileges.

In Active Directory, Microsoft distinguishes security groups used for granting permissions from distribution groups serving mailing lists; distribution groups are not security-enabled groups for placement in a DACL. This is a characteristic of AD, not a naming rule for every group system on the market. [Source: Microsoft Learn — Active Directory security groups](https://learn.microsoft.com/en-us/windows-server/identity/ad-ds/manage/understand-security-groups).

A group used for receiving mail can still be mapped to permissions by a custom application if the organization intentionally designs it that way. In that case, protecting permission to edit the mailing list becomes part of protecting application permissions. This connection should not appear implicitly outside governance workflows.

## 3. Group identifiers and metadata to retain

### 3.1. Display names are not security keys

Two tenants can both have a group named `Finance`. A group can also be renamed while remaining the same object. If permissions are mapped by name, renaming can break permissions, or recreating a group with the same name can inadvertently receive the old group's permissions.

An internal group key can be:

```text
GroupKey = directoryId + groupId
```

`directoryId` indicates the managed identity source; `groupId` is the stable identifier within that source. If the source has an identifier scope smaller than the entire directory, the internal key must add the necessary namespace. Do not use email, display labels, or DN strings as if they were always immutable.

SCIM specifies that `id` is assigned by the service provider, stable, and never reassigned. When integrating multiple providers, the application still needs to retain each provider's namespace to avoid mixing sources. [Source: RFC 7643, Section 3.1](https://www.rfc-editor.org/rfc/rfc7643.html#section-3.1).

### 3.2. Groups and memberships are two different record types

A group may have metadata:

```json
{
  "directoryId": "corp-directory-a",
  "groupId": "group-billing-readers-01",
  "tenantId": "tenant-a",
  "displayName": "Billing Readers",
  "purpose": "Read invoices in tenant A",
  "membershipMode": "ASSIGNED",
  "ownerTeam": "finance-access-owners",
  "version": 18
}
```

This is an internal schema of the example, not a complete SCIM resource. Fields like owner or purpose support governance; permission to modify membership still needs to be enforced by policy, not just a line of description.

Membership relationships need separate information:

```json
{
  "groupId": "group-billing-readers-01",
  "memberType": "USER",
  "memberId": "user-lan",
  "source": "approved-membership-request",
  "validFrom": "2026-11-26T02:00:00Z",
  "validUntil": null,
  "version": 7
}
```

Not every directory supports expiration times on individual memberships. If an example uses time-bounded memberships while the source lacks that capability, the management layer needs a corresponding mechanism rather than storing `validUntil` somewhere without enforcing it when resolving permissions.

### 3.3. Member identifiers also need namespaces

A group can contain users, workloads, devices, or other groups depending on product and schema. Records must distinguish member type and corresponding identifier. Do not use the same string `42` for a user and a group without knowing the namespace.

When a user logs in through an IdP, the application needs to link the login identity to the exact directory object. Matching by changeable display name or email is insufficient to prove it is the same principal. Linking must rely on an identity contract and a managed workflow.

## 4. Direct, transitive, and dynamic membership

### 4.1. Direct membership

Lan appears directly in group A's member list. Then Lan has direct membership in A.

```text
Lan --is a direct member of--> Group A
```

A direct membership query returns A, but does not necessarily return all parent groups of A. An endpoint name or field name containing `groups` is insufficient to know whether it returns direct or transitive membership.

### 4.2. Transitive membership through nested groups

Suppose A is a member of B, and B is a member of C:

```mermaid
flowchart LR
    U[Lan] -->|member of| A[Finance Team A]
    A -->|member of| B[Billing Readers A]
    B -->|member of| C[Reporting Users A]
```

If the integration policy allows expanding transitive membership, Lan can be considered an effective member of B and C. If the application accepts only direct membership, the resulting set used for permission mapping will differ.

In AD, group scopes such as Global, Universal, and Domain Local have specific rules regarding members and permission-granting scope. One must not bring an arbitrary group-nesting algorithm to AD and assume it equals OS permission semantics. [Source: Microsoft Learn — Group scope](https://learn.microsoft.com/en-us/windows-server/identity/ad-ds/manage/understand-security-groups#group-scope).

For an application resolving membership itself, it is necessary to clearly define:

- Are nested groups allowed to create indirect permissions?
- Is traversal across different sources or tenants permitted?
- Are there limits on graph depth and size?
- Are cycles rejected or handled with a visited set?
- When part of the group data is missing, may partial results be used?

### 4.3. Dynamic groups

Dynamic groups are computed from a condition, such as active employees belonging to the finance department. Membership is the result of evaluating a rule, not just a list manually populated by an administrator.

Dynamic rules become a permission-granting path if the group is mapped to a role. Consequently, anyone able to modify the group condition or input attributes can affect permissions for many people.

For example, if users can edit `department=FINANCE` themselves and the rule relies solely on this attribute, they can place themselves into a permission-granting group. The source of the attribute and permission to modify rules must be managed at the same level of criticality as manual membership.

Dynamic group results may also lag due to calculation and synchronization schedules. Do not promise that permissions vanish immediately after personnel change departments if the system only re-evaluates periodically.

## 5. Group representation in LDAP and SCIM

### 5.1. LDAP group entry

RFC 4519 defines `groupOfNames` with required attributes `cn` and `member`; `member` values use DNs. The LDIF example below illustrates that model. [Source: RFC 4519, Sections 2.17 and 3.5](https://www.rfc-editor.org/rfc/rfc4519.html#section-3.5).

```ldif
dn: cn=billing-readers,ou=groups,dc=example,dc=test
objectClass: top
objectClass: groupOfNames
cn: billing-readers
member: uid=lan,ou=people,dc=example,dc=test
```

The DN represents the entry's location and name in the directory tree. When renaming or moving an entry, the DN may change; the integration needs an identification and reference-updating mechanism compatible with the source.

Because the schema above requires `member`, one cannot assume every server allows creating an empty `groupOfNames` under that exact schema. How empty groups are represented must follow actual schema and capabilities, without adding a dummy user to satisfy a required field.

Some systems provide `memberOf` on the user side as a backlink or computed value. One should not assume that field name always exists or always returns transitive membership on every LDAP server. Adapters must verify the schema and semantics of the source in use.

### 5.2. SCIM Group resource

SCIM defines Group with `displayName` and `members`; members can reference User or Group when supported. The standard does not define a universal authorization model for membership: permission meaning belongs to the service provider and application policy. [Source: RFC 7643, Section 4.2](https://www.rfc-editor.org/rfc/rfc7643.html#section-4.2).

```json
{
  "schemas": ["urn:ietf:params:scim:schemas:core:2.0:Group"],
  "id": "group-billing-readers-01",
  "displayName": "Billing Readers",
  "members": [
    {
      "value": "user-lan",
      "type": "User"
    }
  ]
}
```

The IDs in the example are dummy data issued by a hypothetical provider. Do not infer tenant or role solely from the ID string and display label. Those facts need managed mapping and context.

### 5.3. Access protocol does not decide the authoritative source

LDAP and SCIM are ways to read or manage data; seeing a group through an API does not by itself tell whether that API is the origin or a replica.

For example, a group may originate from the enterprise directory, synchronize to the IdP, and then provision to the application. If the application edits membership in the copy while the source retains the old fact, the next sync may restore the previous state.

For each group or membership type, the authoritative source must be determined. Choosing one place as the authoritative source does not necessarily mean every field is managed by the same place; however, field-level division must be clear to prevent bidirectional overwriting.

## 6. From membership to application permissions

### 6.1. Using explicit mappings

In the billing example, the application uses a mapping table:

| Directory | Group ID | Target tenant | Application role | Membership usage |
| --- | --- | --- | --- | --- |
| `corp-directory-a` | `group-billing-readers-01` | A | `BILLING_READER` | Direct or transitive per contract |
| `corp-directory-a` | `group-billing-approvers-02` | A | `BILLING_APPROVER` | Direct per privileged group contract |
| `partner-directory-b` | `group-billing-readers-01` | B | `BILLING_READER` | Separate mapping for source B |

Identical group ID strings from two sources must not be merged into one. A valid group for A also does not automatically create permissions in B.

Mappings should not use `displayName.contains("admin")`, email prefixes, or group name guessing. A self-created group named `Platform Admins` must not receive platform privileges without an approved mapping.

### 6.2. Membership alone is not enough to decide resource access

Suppose Lan is mapped to `BILLING_READER` in tenant A. When Lan requests to read an invoice, the policy may still require:

```text
principal is active
AND authentication context is appropriate
AND membership is confirmed from the right source and sufficiently fresh
AND mapping for billing app and tenant A is still valid
AND invoice belongs to tenant A
AND object-level or field-level conditions are satisfied
```

Knowing an invoice ID does not mean being permitted to read that invoice merely because of belonging to a group with functional read permission. The group directory provides part of the facts; the authorization enforcement point still needs to enforce scope boundaries.

### 6.3. A group owner is not automatically entitled to grant any privilege

If a group is used to grant invoice approval rights, permission to add members to the group also affects approval rights. One must define whether group owners can add themselves, whether approval is required, and whether nested subgroups can be added.

Adding a subgroup to a privileged group can grant permissions to hundreds of people in one operation. Approval workflows should evaluate the scope of affected members, not just the count of membership edges written.

## 7. Managing adding, removing, and replacing membership

### 7.1. Distinguishing modifying one member from replacing the entire set

A client wanting to add Lan that instead uses an operation replacing the entire list with `[Lan]` can wipe out all remaining members. Conversely, a client that only handles adds without processing removes will retain permissions of people who left the group.

SCIM PATCH has `add`, `remove`, and `replace` operations; RFC 7644 also describes using `If-Match` when the provider supports versioning to avoid updating against a changed version. Correct operation semantics and provider capabilities must be used. [Source: RFC 7644, Sections 3.5.2 and 3.14](https://www.rfc-editor.org/rfc/rfc7644.html#section-3.5.2).

An illustrative payload to add a member:

```json
{
  "schemas": ["urn:ietf:params:scim:api:messages:2.0:PatchOp"],
  "Operations": [
    {
      "op": "add",
      "path": "members",
      "value": [{"value": "user-lan"}]
    }
  ]
}
```

The payload only expresses a data change. It does not prove the caller has permission to grant membership; the endpoint must verify the writer's identity and authority.

### 7.2. Idempotency and concurrent updates

A sync request may be resent due to a timeout. The system must define the outcome when a member is already present or already removed, per protocol and corresponding contract. Do not create multiple independent grant records just because the same message was received twice.

With read-all-then-replace operations, lost updates can occur:

```text
T0: Clients X and Y both read list {Lan} at version 10.
T1: X adds Minh, writes {Lan, Minh}.
T2: Y adds An from stale snapshot, writes {Lan, An}.
Result: Minh is unintentionally removed if conflict is not detected.
```

Solutions may be version-conditional updates, appropriate delta operations, or transaction mechanisms supported by the source. On conflict, reread and recompute intent rather than dropping version checks and overwriting.

### 7.3. Group definition changes can also change permissions

Adding or removing users is not the only thing that alters access. The following changes also need management:

- Adding a subgroup to a group already mapped to a role.
- Modifying dynamic membership conditions.
- Changing owners or administrative permissions of a privileged group.
- Adding a new group-to-role mapping.
- Changing permissions of an already mapped role.
- Deleting a group and recreating a group with the same name but a different ID.

Review processes that only read direct user lists may miss the impact of these changes.

## 8. Synchronization, completeness, and data freshness

### 8.1. A returned list is not necessarily the complete membership

APIs may paginate, omit fields due to read permissions, cap result counts, or fail between pages. A response not containing Lan is insufficient to prove Lan does not belong to the group if the client has not completed the query per contract.

An internal design may retain:

```text
subject + tenant + directory
direct memberships
graph or transitive result if used
observedAt
sourceVersion/checkpoint if available
complete
```

`complete` must be established by the adapter based on actual checks: all required parts were read, no unhandled errors or limits occurred, and data belongs to the proper scope. This is not a field arbitrarily sent by a client to be trusted.

Reading all pages also does not guarantee a point-in-time snapshot if data changes during pagination. If the business requires a consistent snapshot, a source mechanism or contract meeting that requirement is needed; do not merely count pages.

### 8.2. Do not treat an incomplete set as complete truth

An incomplete set can cause two types of errors:

- **Under-provisioning:** omitting an allowing group, causing a rightful user to be denied.
- **Over-provisioning:** omitting a group or fact used to restrict permissions, causing a user to be wrongly allowed.

Therefore, one cannot argue that missing data is always safe because it only reduces permissions. When policies have exclusion groups or conflict constraints, missing data can flip the conclusion in the opposite direction.

This lesson's example chooses not to produce an effective membership set if the snapshot is incomplete or too stale. Another architecture might permit concluding from positive evidence in an allow-only policy, but must prove that condition and manage freshness; do not turn a partial result into a complete set for every policy.

### 8.3. Removing membership at the source does not mean revocation across all apps

```text
09:00: Directory removes Lan from the approvers group.
09:01: IdP has not finished syncing.
09:02: Application still holds old membership cache.
09:03: An access token containing groups at issuance time is still valid.
```

To commit to a revocation timeframe, one must consider source lag, provisioning, replicas, caches, and tokens. Reducing TTL in just one layer is insufficient if another layer independently continues using old groups.

Long-lived sessions or jobs may also retain old contexts. For sensitive operations, re-check milestones must be defined rather than fetching groups only at login and using them indefinitely.

### 8.4. Reconciliation must know authoritative source scope

Incremental sync must handle deletions and missed events; a full reconciliation pass helps detect drift. However, do not delete all memberships at the target just because a source read timed out or returned incomplete data.

If multiple sources grant permissions, provenance must be preserved. Removing membership managed by source X must not delete valid permissions granted by source Y. Conversely, deleting a copy does not resolve permissions if the authoritative source continues recreating it.

## 9. Java example: resolving direct and transitive groups

### 9.1. Snapshot contract

The Java 17+ example receives an internal snapshot already verified by an adapter. It does not call LDAP or SCIM directly and is not AD's native permission-computation algorithm.

Conventions:

- Each group key has `directoryId` and `groupId`.
- The snapshot belongs to exactly one subject and one tenant.
- `directGroups` are groups of which the subject is directly a member.
- For each group G, `parents` are the groups containing G: traversing from member group up to containing group.
- The map must contain a node for every visited group, even nodes without parents.
- The example does not allow expanding into another directory or tenant.
- Nested group expansion mode is decided by server configuration.
- Limits on snapshot age, node count, edge count, and depth are illustrative choices.

### 9.2. Data types

```java
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayDeque;
import java.util.HashSet;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.UUID;

record GroupKey(String directoryId, String groupId) {
    GroupKey {
        Objects.requireNonNull(directoryId);
        Objects.requireNonNull(groupId);
        if (directoryId.isBlank() || groupId.isBlank()) {
            throw new IllegalArgumentException("Missing group identity");
        }
    }
}

record DirectorySubject(String directoryId, String subjectId) {
    DirectorySubject {
        Objects.requireNonNull(directoryId);
        Objects.requireNonNull(subjectId);
        if (directoryId.isBlank() || subjectId.isBlank()) {
            throw new IllegalArgumentException("Missing subject identity");
        }
    }
}

record GroupNode(UUID tenantId, Set<GroupKey> parents) {
    GroupNode {
        Objects.requireNonNull(tenantId);
        parents = Set.copyOf(parents);
    }
}

record MembershipSnapshot(
        DirectorySubject subject,
        UUID tenantId,
        Set<GroupKey> directGroups,
        Map<GroupKey, GroupNode> groups,
        Instant observedAt,
        boolean complete,
        long version) {
    MembershipSnapshot {
        Objects.requireNonNull(subject);
        Objects.requireNonNull(tenantId);
        Objects.requireNonNull(observedAt);
        directGroups = Set.copyOf(directGroups);
        groups = Map.copyOf(groups);
    }
}
```

Collections are copied into unmodifiable forms via these references; `GroupNode` also copies the parents set. That helps prevent the graph from being unintentionally mutated during resolution. It does not authenticate the data source and does not guarantee the snapshot is fresh simply because the object was constructed successfully.

### 9.3. Bounded traversal without returning incomplete sets

```java
final class GroupMembershipResolver {
    private static final Duration MAX_AGE = Duration.ofSeconds(30);
    private static final int MAX_GROUPS = 1_000;
    private static final int MAX_EDGES = 10_000;
    private static final int MAX_DEPTH = 8;

    private record Visit(GroupKey key, int depth) {
    }

    Set<GroupKey> resolve(
            DirectorySubject expectedSubject,
            UUID expectedTenant,
            MembershipSnapshot snapshot,
            Instant now,
            boolean expandNested) {
        Objects.requireNonNull(expectedSubject);
        Objects.requireNonNull(expectedTenant);
        Objects.requireNonNull(snapshot);
        Objects.requireNonNull(now);

        if (!expectedSubject.equals(snapshot.subject())
                || !expectedTenant.equals(snapshot.tenantId())) {
            throw new IllegalArgumentException("Membership context mismatch");
        }
        if (!snapshot.complete()
                || snapshot.observedAt().isAfter(now)
                || !now.isBefore(snapshot.observedAt().plus(MAX_AGE))) {
            throw new IllegalStateException("Membership snapshot is not usable");
        }
        if (snapshot.directGroups().size() > MAX_GROUPS) {
            throw new IllegalStateException("Too many direct groups");
        }

        ArrayDeque<Visit> queue = new ArrayDeque<>();
        for (GroupKey key : snapshot.directGroups()) {
            queue.addLast(new Visit(key, 0));
        }

        Set<GroupKey> resolved = new HashSet<>();
        int scannedEdges = 0;
        while (!queue.isEmpty()) {
            Visit visit = queue.removeFirst();
            GroupKey key = visit.key();
            if (resolved.contains(key)) {
                continue;
            }
            if (visit.depth() > MAX_DEPTH || resolved.size() >= MAX_GROUPS) {
                throw new IllegalStateException("Group traversal limit exceeded");
            }
            if (!expectedSubject.directoryId().equals(key.directoryId())) {
                throw new IllegalArgumentException("Cross-directory group");
            }

            GroupNode node = snapshot.groups().get(key);
            if (node == null) {
                throw new IllegalStateException("Incomplete group graph");
            }
            if (!expectedTenant.equals(node.tenantId())) {
                throw new IllegalArgumentException("Cross-tenant group");
            }

            resolved.add(key);
            if (expandNested) {
                for (GroupKey parent : node.parents()) {
                    scannedEdges++;
                    if (scannedEdges > MAX_EDGES) {
                        throw new IllegalStateException("Too many group edges");
                    }
                    queue.addLast(new Visit(parent, visit.depth() + 1));
                }
            }
        }
        return Set.copyOf(resolved);
    }
}
```

The visited set prevents infinite loops when cycles exist such as A containing B and B containing A. In the example, cycles do not spontaneously create new groups outside valid nodes; real systems may choose to reject cycle creation right at the source if governance policy requires it.

This is breadth-first traversal: the depth on first processing is the shortest distance from a direct group in the snapshot. Depth limits are interpreted under that convention. When exceeding limits or missing nodes, the method throws an error rather than returning an incomplete set as if resolution finished.

These limits do not replace limits in the adapter. The adapter still needs pagination, response size, and resource limits when loading snapshots; one should not wait until a massive graph is read into memory before checking.

`version` is retained to track the source and integrate update mechanisms, though the snippet does not yet use it to compare against a known minimum version. If there is a revocation event stream, the integration layer must apply corresponding version and freshness rules; simply adding a version field is not enough to prevent using stale data.

### 9.4. Using results for mapping, not granting unconditional permissions

After resolving groups, the application matches each `GroupKey` against mappings for the exact tenant and application. Groups without a mapping do not create application roles.

For privileged groups accepting only direct membership, the application must use the corresponding direct facts or a resolver configured for that policy. Do not take the combined transitive set and lose track of the fact that the role requires direct membership.

The example does not yet return per-path provenance. When an indirect permission needs to be explained, the system should retain paths such as `Lan -> Finance Team A -> Billing Readers A` along with source and mapping versions. A final set of groups may suffice for simple comparisons, but does not automatically satisfy every audit requirement.

## 10. Protecting the group directory and administrative paths

### 10.1. Write permission on membership is a permission-granting path

An application with a service account meant only to read groups does not need permission to add members or alter dynamic rules. A provisioning account with write permissions needs its own scope, restricted to tenants and groups managed per duty.

Sensitive operations may need to check:

- Is the caller allowed to manage this group?
- Is adding that member type allowed, including subgroups?
- Are the member and group within the same permitted scope?
- Does the change create separation-of-duties conflicts or a self-elevation path?
- Is approval or a time bound required for privileged groups?

Do not allow a user self-service profile endpoint to accept a `groups` array and write it directly to the directory. Membership data used for permissions must go through an authoritative flow.

### 10.2. Protecting queries and connection channels

Connection channels need server authentication and data protection appropriate for the protocol. Do not disable certificate verification just to get a test connection working and then leave that configuration in production.

With LDAP or filter APIs, do not concatenate arbitrary user input into search expressions. Query-building APIs or escaping for the exact syntax in use are required; DN escaping and LDAP filter escaping are two different problems.

Do not automatically follow every returned referral URL or source URL without a trust policy. The adapter must restrict sources and connection scopes, avoiding turning membership lookup into an unintended data-reading path.

### 10.3. Group data also needs privacy

Group names or memberships can reveal job positions, special privileges, internal projects, or organizational relationships. Do not publish the entire group directory to every application just so the application can pick one group.

An application needing only to know whether a user belongs to a required group can receive a restricted set of groups or a verified result per contract. Even if it is just a boolean, the result still needs source, context, and freshness; do not let clients self-declare `isApprover=true`.

Audits should not dump every user's full group list into routine debug logs. Sufficient facts are needed to explain permission changes while restricting viewers, content, and retention periods per operational purpose.

## 11. Common implementation mistakes

| Practice | Error that can occur | Better design approach |
| --- | --- | --- |
| Mapping by name `Admin` | Duplicate or renamed groups skew permissions | Namespaced and scoped ID mapping |
| Reading only the first result page | Missing membership conclusions or overlooked constraints | Follow pagination contracts and check completeness |
| Treating every group as a security group | Mailing lists or user-created groups become permission paths | Map only approved groups |
| Expanding nested groups everywhere automatically | Unintended indirect permission grants | Direct/transitive policy by permission type |
| Not keeping a visited set | Cycles cause loops or resource exhaustion | Controlled and bounded traversal |
| Handling only adds | People who left groups retain permissions | Sync removes, deprovisioning, and reconciliation |
| Directory error returns empty set as complete data | Wrong decisions or masked infrastructure outages | Distinguish no groups from inability to fetch facts |
| Caching by global user ID | Crosses sources or tenants | Cache keys retaining full context |
| Users able to edit dynamic group attributes | Self-created privileged membership | Control sources and edit rights on input attributes |
| Removing user directly while subgroup path remains | User still receives transitive permissions | Analyze all valid membership paths |

A notable mistake is treating a group's disappearance from a read-restricted response as a deletion event. Lack of observability differs from the source confirming the object was deleted. Reconciliation needs sufficient evidence before executing high-impact changes.

## 12. Auditing and explaining permissions from groups

A hypothetical membership change record:

```json
{
  "event": "group_membership_removed",
  "directoryId": "corp-directory-a",
  "groupId": "group-billing-approvers-02",
  "memberType": "USER",
  "memberId": "user-lan",
  "tenantId": "tenant-a",
  "actorId": "access-admin-example-04",
  "reasonCode": "RESPONSIBILITY_CHANGED",
  "sourceVersion": 19,
  "correlationId": "access-request-example-87"
}
```

The IDs are dummy data. The source event indicates membership changed at the directory; proving permissions are blocked in the application also requires synchronization and enforcement-point trails.

An explanation of an indirect permission may include:

```text
Subject: Lan in directory A.
Direct membership: Finance Team A.
Indirect membership: Billing Readers A via permitted group edge.
Mapping: Billing Readers A -> BILLING_READER in billing/tenant A.
Source version and observation time: used to evaluate freshness.
Resource policy: invoice belongs to tenant A and other conditions pass.
```

Upon revocation, check whether other paths remain. Lan may be both a direct member of Billing Readers A and part of a subgroup leading to that group. Deleting one edge does not guarantee effective membership disappears if another valid path remains.

Group administration permissions and mapping changes must also be audited. If only user operations are logged while attaching a large group to a privileged group goes unlogged, the system may miss a broad permission change.

## 13. Verifying group directory in IAM flows

| Test case | Expected observable outcome |
| --- | --- |
| Two directories have groups with the same name or ID string | Sources are not mixed when mapping |
| Group changes display name | ID mapping continues properly per policy |
| Old group deleted, new group created with same name | New group does not automatically inherit old ID's mapping |
| Lan belongs to A, A belongs to B | Outcome matches selected direct/transitive contract |
| Privileged group accepts only direct membership | Indirect paths do not grant that permission |
| Graph has a cycle | No infinite loop and no incomplete result returned as complete |
| Group graph exceeds limits | Fails clearly; does not silently truncate and use partial set |
| A page or node fails to load | Snapshot is not marked complete |
| Group or parent in a different tenant | Does not cross the example's tenant boundary |
| Lan removed directly while indirect path remains | Can explain why permission remains or is lost |
| Old-version event arrives after new version | Does not unintentionally restore old membership |
| Source disconnects during reconciliation | Does not bulk-delete permissions from a partial read |
| Two clients update membership concurrently | Does not silently drop valid changes |
| Role mapping changes | Affected set of subjects can be evaluated |

Verify both directory data and application API behavior. A user showing the right groups on an admin page does not prove services use the right tenant, freshness, or resource policy.

For time-bounded revocation requirements, test when caches are warm, the IdP holds an old context, and jobs are queued. Measure from observation at the source to enforcement points within commitment scope, rather than measuring only the write speed to the primary database.

## 14. Practice exercises

### Scenario 1: Renaming a group causes loss of permissions

The group `Finance Readers` is renamed to `Billing Readers`. The application stops allowing all members to read invoices even though group ID and memberships did not change. Which design aspect should be checked?

**Hint:** check whether the mapping uses display labels as keys. Human-facing names differ from stable object identifiers.

### Scenario 2: User removed, yet permissions remain

Lan is removed directly from Billing Approvers, yet still belongs to Finance Team; Finance Team is a member of Billing Approvers. Can we conclude synchronization failed?

**Hint:** transitive membership and the privileged group's policy must be analyzed. Permissions may remain via another valid path, not necessarily due to stale data.

### Scenario 3: Source list suddenly has only ten people

Previous syncs saw thousands of members; this time the API returned ten people and timed out on the next page. The worker intends to replace the entire target group with those ten people. What conditions must block this operation?

**Hint:** completeness, snapshot scope, and authoritative source status must be confirmed before using a dataset as a full replacement. A successful response on the first page is not enough.

### Scenario 4: Dynamic group relies on a self-declared field

The invoice-approval group uses the condition `department=FINANCE`, while users can edit department themselves on their profile page. Why does editing an attribute become a privilege escalation path?

**Hint:** the group rule links that attribute to membership, and the mapping links membership to a role. The permission-granting chain from input to enforcement point must be examined, not just permission to call the add-member API.

### Scenario 5: Valid group in A used for B

The application checks only group ID `group-billing-readers-01` while ignoring directory and tenant. Another customer also has an ID with the same string. What is missing from the mapping key?

**Hint:** source namespace, tenant/application scope, and corresponding principal link. There is no guarantee an ID string has global meaning across independent providers.

### Scenario 6: Adding a subgroup to a privileged group

An administrative request modifies only one edge in the directory yet gives three hundred people data-export permissions. At what level should impact be assessed?

**Hint:** examine the effective set of principals and related mappings, not just the number of changed rows. Group nesting paths allowed by policy and separation-of-duties constraints must also be accounted for.

## 15. Questions to answer before using groups as permission inputs

1. Does the group have a stable ID and clear source namespace?
2. Who manages group definitions, dynamic rules, and membership?
3. Is the group for collaboration, mailing lists, or approved for granting permissions?
4. Does the application use direct membership or transitive membership?
5. Are the facts complete and sufficiently fresh for the action under consideration?
6. How is group-to-role mapping scoped by application and tenant?
7. When removing a member, which caches, tokens, sessions, and jobs still hold old context?
8. Can an indirect permission be explained by membership path and policy version?

A group directory simplifies managing sets of identities when identifiers, membership relationships, and authoritative sources are kept clear. Its value in IAM lies in turning group facts into scoped, verifiable, and revocable permissions; a group name or a membership array by itself is not a complete authorization decision.
