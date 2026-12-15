# Role mining

## 1. From existing permission data to candidate roles

An organization operating for years typically has permission data built up from many sources: directory groups, ACLs, per-application roles, direct grants, and temporary exceptions. When standardizing onto RBAC or simplifying a complex RBAC system, the first question is: which permission sets repeat and can be organized into roles?

**Role mining** is the process of analyzing existing permission data to discover usable role structures. Inputs usually show which identities hold which permissions; outputs can include candidate roles, permission sets per role, associated identities, and evaluation metrics.

```text
Permission data with clear provenance
  → find repeating permission sets
  → build candidate roles
  → reconcile against duties and policies
  → approved RBAC design
```

A candidate role is only a data-driven proposal. It does not prove every permission inside it is needed, that everyone currently holding those permissions was granted them rightly, or that newcomers with the same job title should receive the full permission bundle.

Research on role mining treats existing entitlement assignments as a basis for discovering RBAC structure and optimizing the system. Optimization goals may differ, such as minimizing role count or the number of relations to manage. [Reference: Purdue CERIAS — Role Mining for Engineering and Optimizing Role Based Access Control Systems](https://www.cerias.purdue.edu/apps/reports_and_papers/view/3329).

## 2. Where does role mining sit in role engineering?

Role engineering is the work of designing roles aligned with organizational responsibilities and policies. Role mining is one way to supply data for that work.

| Approach | Starting point | What must be verified |
|---|---|---|
| Top-down from business to permissions | Jobs, workflows, responsibilities | Which permissions each duty actually requires |
| Bottom-up from permission data to roles | Current grants, system configurations | Whether observed permission sets make sense and remain valid |
| Hybrid approach | Existing data combined with business requirements | Roles have necessary permissions while removing outdated excess |

For instance, data shows many employees sharing three permissions: read requests, create drafts, and edit drafts. Business owners can confirm these match the "request preparer" duty. If the same dataset also contains admin permissions from an old incident response, those rights should not go into the daily role merely because they appeared historically.

A report prepared by RTI for NIST distinguishes business-driven and data-driven role engineering. The report also notes that mining flawed permission configurations can preserve a broken policy in role form. [Reference: Economic Analysis of Role-Based Access Control, Section 3.6](https://www.nist.gov/system/files/documents/2018/06/27/no_10_role-based_access_control_2010.pdf).

## 3. Preparing data before mining roles

### 3.1. Identify identities and permissions with consistent semantics

A data row saying "Lan has read permission" is insufficient for analysis. You need to know which identity Lan is, which resource type is read, and in which scope.

An input record might include:

```text
principalId       = u-27
principalType     = HUMAN
application       = payment-service
permissionKey     = draft.update
scopeType         = ORGANIZATION
scopeId           = org-a
source            = group:payment-preparers
validUntil        = no end date
snapshotId        = snapshot-42
```

Two permissions both named `read` in two applications are not automatically equivalent. Likewise, `draft.update` in `org-a` is not permission to edit drafts in `org-b`.

Before grouping, normalize identifiers, permission names, scope types, and action meanings. Collapsing similar-looking names into one generic label can erase security boundaries.

### 3.2. Distinguish direct grants from effective permissions

One person can receive the same permission through several sources:

```text
direct permission
  + group mapping
  + assigned role
  + inherited role
  + baseline permission inferred from membership
```

When analyzing actual access capability, resolve effective permissions per the system's mechanics. However, preserve source provenance rather than storing only a final boolean bit. Provenance explains why the permission exists and what must change during migration.

Taking only direct roles while ignoring hierarchy can miss permissions. Conversely, computing inherited permissions while dropping binding scope can fabricate an invalid global permission set.

### 3.3. Use snapshots with explicit timestamps and rules

If the user list is captured in the morning while permissions are fetched after an afternoon revocation wave, the data may not describe a single system state.

Snapshots need an ID, timestamp, related configuration versions, and handling rules for changes occurring during collection. For multiple systems lacking a shared atomic snapshot, document that limitation so reviewers understand what the data represents.

Locked accounts, expired grants, temporary roles, or emergency privileges should be categorized. They do not necessarily have to be excluded from all analysis, yet they must not be mixed with daily permissions and treated as steady-state needs.

### 3.4. Usage logs are only one source of evidence

Granted permissions and used permissions are two different datasets. Not seeing a permission used during an observation window does not prove it is unnecessary; the work might happen quarterly or only during incidents.

Conversely, a successful call only tells you the system allowed the operation. It does not prove the operation matched intended policy. Logs help assess need, but must be combined with business duties and grant provenance.

## 4. User–permission matrix: a small example

Suppose we analyze a request management application within **the same organization `org-a`**, with five uniformly defined permissions:

```text
p1 = payment.read
p2 = draft.create
p3 = draft.update
p4 = payment.approve
p5 = audit.export
```

The snapshot contains six active users. Value `1` represents an effective permission in `org-a`, without claiming that permission was properly approved:

| User | p1 | p2 | p3 | p4 | p5 |
|---|---:|---:|---:|---:|---:|
| Lan | 1 | 1 | 1 | 0 | 0 |
| Minh | 1 | 1 | 1 | 0 | 0 |
| Ha | 1 | 0 | 0 | 1 | 0 |
| Long | 1 | 0 | 0 | 1 | 0 |
| An | 1 | 0 | 0 | 0 | 1 |
| Binh | 1 | 1 | 1 | 1 | 0 |

Initial observations:

- Lan and Minh share `{p1, p2, p3}`.
- Ha and Long share `{p1, p4}`.
- An has a distinct set `{p1, p5}`.
- Binh holds both preparation and approval rights; the cause needs checking.

We can propose two roles from the first repeating patterns. An's permission set should not be discarded merely because only one person uses it. Binh's row also should not automatically become a new "preparer-and-approver" role without checking separation-of-duties rules.

### Viewing via the two RBAC relations

Let `M[u,p]` be observed permissions, `UA[u,r]` user-to-role assignment, and `PA[r,p]` role-to-permission assignment. In a union-based model without hierarchy or separate deny rules:

```text
M_role[u,p] = OR over all roles r of:
              UA[u,r] AND PA[r,p]
```

This expression helps check the permissions reconstructed by a role model. It does not fully express membership status, environmental conditions, or per-object rules. Where those conditions exist, migration assessment must preserve their meaning too.

## 5. Ways to discover candidate roles

### 5.1. Grouping identical permission sets

This is the easiest starting point: find people sharing identical normalized permission sets, and use each set as a candidate.

In the example, Lan–Minh form one group and Ha–Long form another. The advantage is that candidate roles do not yet need to widen permissions to cover observed users. The limitation is that someone with one extra exception falls into a separate bucket even when most of their job is identical.

### 5.2. Finding intersections or frequent permission sets

Three people—Lan, Minh, and Binh—all hold `{p1, p2, p3}` even though Binh also has `p4`. A frequent itemset approach can spot this shared core and propose a preparer role.

Parameters such as minimum users holding a permission set help reduce the candidates to review. However, frequency is a discovery heuristic, not proof a permission is right or sufficient grounds to grant it to newcomers.

`p1` appears for everyone in the snapshot. That does not justify turning `payment.read` into a default permission for every account on the platform. The snapshot only covers six users of one application in one organization.

### 5.3. Clustering similar profiles

You can use a similarity measure between permission sets, such as Jaccard:

```text
similarity(A, B) = size of intersection(A, B)
                   / size of union(A, B)
```

For `{read, create, update}` and `{read, create}`, similarity is `2/3`. Though the two sets are close, taking the union as a role and assigning it to both people would grant `update` to the person who lacked it.

Therefore, clustering only produces a structure for analysis. You must examine how permissions are chosen for a role and how differences are handled; similarity must never be turned directly into new grants.

### 5.4. Incorporating business attributes

Department, job family, identity type, and duty lifecycle can help explain candidates. For instance, a workload account sharing permissions with an auditor should not necessarily share the same role-granting workflow.

Attributes can also mislead if org data is stale or treated as a rigid template. Two people in the same department may do different jobs; two different departments may share one technical role with different binding scopes.

## 6. There is no single metric for a good role

Optimizing for "fewest roles" can produce overly broad roles if over-provisioning is allowed. Optimizing for "exact snapshot match" can create too many exception roles or preserve stale permissions that are no longer valid.

Factors commonly weighed include:

| Factor | Evaluation question |
|---|---|
| Number of roles | Can the catalog be understood and managed? |
| Number of user–role assignments | Do granting and revoking take too many operations? |
| Number of role–permission relations | How are permissions duplicated or factored? |
| Over-provisioned permissions | Does anyone receive unapproved permissions? |
| Missing permissions | Which legitimate tasks lose ability to run? |
| Explainability | Do business owners understand what each role is for? |
| Constraints | Does it violate scope, separation of duties, or privilege rules? |

An illustrative structural cost function could be:

```text
cost = a × role_count
       + b × user_role_assignment_count
       + c × role_permission_relation_count
```

This is a simplified expression to understand trade-off goals, not a mandatory evaluation standard. Purdue CERIAS research proposes weighting RBAC structural components to serve different optimization objectives. [Reference: weighted structural complexity research](https://www.cerias.purdue.edu/apps/reports_and_papers/view/3329).

Mandatory constraints must be checked separately. Never let a change cross organizational boundaries simply because it lowers a total structural score. One over-provisioned admin permission still needs fixing even if thousands of other relations are reconstructed accurately.

## 7. Java illustration: generating candidates from identical profiles

The code uses Java 17 and performs one simple step: grouping principals with identical permission sets. It only generates proposals for review; it does not assign official role names, grant roles, or call IAM admin APIs.

```java
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.TreeMap;

public final class RoleMiningCandidates {
    public record Entitlement(String permissionKey, String scopeKey) {
        public Entitlement {
            Objects.requireNonNull(permissionKey);
            Objects.requireNonNull(scopeKey);
            if (permissionKey.isBlank() || scopeKey.isBlank()) {
                throw new IllegalArgumentException("Empty entitlement key");
            }
        }
    }

    public record Candidate(
            Set<Entitlement> permissions,
            List<String> observedSubjects) {
        public Candidate {
            permissions = Set.copyOf(permissions);
            observedSubjects = List.copyOf(observedSubjects);
        }
    }

    public static List<Candidate> groupIdenticalProfiles(
            Map<String, Set<Entitlement>> snapshot,
            int minObservedSubjects) {
        Objects.requireNonNull(snapshot);
        if (minObservedSubjects < 1) {
            throw new IllegalArgumentException("Invalid support threshold");
        }

        Map<Set<Entitlement>, List<String>> groups = new LinkedHashMap<>();

        new TreeMap<>(snapshot).forEach((subjectId, entitlements) -> {
            Objects.requireNonNull(subjectId);
            Set<Entitlement> normalized = Set.copyOf(entitlements);
            if (!normalized.isEmpty()) {
                groups.computeIfAbsent(normalized, key -> new ArrayList<>())
                        .add(subjectId);
            }
        });

        return groups.entrySet().stream()
                .filter(entry -> entry.getValue().size()
                        >= minObservedSubjects)
                .map(entry -> new Candidate(
                        entry.getKey(), entry.getValue()))
                .toList();
    }
}
```

`permissionKey` needs to be normalized and distinct enough to separate application, resource, and action. `scopeKey` can take a form like `organization:org-a`; avoid bare ID strings that can collide across scope types. Principals in the map also need consistent identification from data preparation.

With the example matrix and `minObservedSubjects=2`, the function produces two candidates corresponding to Lan–Minh and Ha–Long. The individual profiles of An and Binh do not meet the threshold and are omitted from this candidate output. They must still stay in the dataset and review queue; filtering output is not a decision to revoke permissions.

The code does not compute intersections across profiles, optimize hierarchies, or detect business constraints. Therefore, it can miss the shared role across Lan, Minh, and Binh. That is a limit of this candidate-generation method, not proof that Binh does not perform request preparation.

The code also does not strip expired permissions or separate human accounts from workloads. Data partitioning and semantic evaluation must occur before or after grouping in a clear workflow.

## 8. Reviewing the meaning of candidate roles

### 8.1. A permission pattern needs a business explanation

For candidate `{p1, p2, p3}`, confirm:

```text
Responsibility: request preparation.
Permissions: read requests, create drafts, edit drafts.
Scope: org-a or organization specified in binding.
Conditions: active account and membership.
Role owner: unit accountable for the request-preparation workflow.
```

Role names should be finalized only after meaning is confirmed. Naming something `ROLE_17` may help during discovery, yet is insufficient for administrators to know when to grant and revoke it.

### 8.2. Same permission set does not guarantee same lifecycle

Two functions might use the same permissions today yet differ in approver, expiration, or audit requirements. In that case, you can share one technical role with separately governed bindings, or keep separate business roles if that makes policy clearer to explain.

There is no rule forcing a merge solely because permission sets match. Conversely, do not create hundreds of duplicate roles just because every department wants its own label when binding scopes already handle the difference.

### 8.3. Exceptions must be classified

A rarely appearing permission could be a valid right for a specialized duty, a temporary permission, a provisioning mistake, or incomplete data. Low frequency alone cannot tell which case applies.

For An, `audit.export` must be confirmed by the data owner and audit lead. If valid, keep a specialized role even with just one assignee. Never fold this permission into a common role merely to reduce catalog role count.

### 8.4. Separation of duties and privileged permissions

Suppose organizational policy forbids one person from holding both request creation and approval rights in the same organization. Then Binh's profile is a conflict to resolve, not a pattern to standardize.

If policy only forbids self-approving one's own requests, the condition differs: identity must be checked on each request. One cannot conclude everyone holding both permissions violates policy from the summary matrix alone.

Permissions to assign roles, edit policies, use secrets, or execute privileged operations must also be assessed under separate requirements. Do not place them into general roles just because several long-tenured employees currently hold them.

## 9. Measuring coverage and permission diffs

### 9.1. Comparing relation sets

Let `E_before` be the set of `(principal, scoped permission)` pairs prior to change, and `E_after` the effective permissions produced by the proposed model. Compute:

```text
added   = E_after  minus E_before
removed = E_before minus E_after
```

If the goal is purely re-expressing existing permissions identically, both sets must be empty within the analysis domain. If the goal includes cleaning up permissions, differences must match approved change decisions.

When a snapshot contains erroneous permissions, preserving 100% of `E_before` is not a security success. Maintain `E_approved`, representing the confirmed target permission set, and compare the model against that set.

### 9.2. Example of 16 prior relations and 15 target relations

The initial matrix had 16 cells with value `1`. Suppose review confirms Binh only needs to act as preparer and `payment.approve` remained from an old position. An's audit export permission is confirmed necessary.

The approved model can be:

| Role | Permissions | Assignees after review |
|---|---|---|
| `PAYMENT_PREPARER` | `{p1, p2, p3}` | Lan, Minh, Binh |
| `PAYMENT_APPROVER` | `{p1, p4}` | Ha, Long |
| `AUDIT_EXPORTER` | `{p1, p5}` | An |

Putting Binh into the preparer role is an outcome of duty verification, not an automatic output of the identical-profile grouping function above.

The model yields 15 effective permission relations: `3 × 3 + 2 × 2 + 1 × 2 = 15`. Compared to the snapshot, it adds no permissions and removes one confirmed-unnecessary relation.

Measuring against the raw snapshot gives `15/16 = 93.75%` coverage. Measuring against the approved target set gives `15/15 = 100%` coverage. The two ratios answer different questions; the gap in the first ratio must not be called a bug.

### 9.3. Aggregate percentages do not replace change lists

A model can cover nearly all permissions while granting one very sensitive permission to the wrong person. Reports must therefore expose individual added or removed permissions, affected principals, scopes, and reasons.

Permissions requiring dynamic conditions also need access-scenario verification. A summary permission matrix cannot prove the application still blocks locked documents, out-of-project objects, or transactions violating separation of duties.

## 10. From mining results to migration

### 10.1. Keep proposed results separate from live enforcement

A proposal should carry candidate ID, source snapshot, normalized permissions, observed principals, evaluation metrics, and review decisions. Never execute observed principal lists straight into bulk role-grant commands.

A rollout flow may include:

```mermaid
flowchart TD
    S[Snapshot and source data] --> C[Candidates from role mining]
    C --> B[Verify duties and scope]
    B --> D[Reconcile effective permissions and constraints]
    D --> P[Approved migration plan]
    P --> T[Pilot on limited scope]
    T --> R[Reconcile and expand under control]
```

### 10.2. Computing effective permissions when old grants and new roles coexist

During transition, permissions can exist via both direct grants and new roles. Deleting old direct grants is only safe once the replacement permission source is accurate and related conditions remain intact.

Conversely, keeping old grants can keep a permission that should have been revoked alive. For Binh, omitting `p4` from the proposed role is insufficient if an old group still grants `payment.approve`.

Even when permission sets do not grow, adding new roles can trigger constraints on role assignments themselves. Check both effective permissions and system constraints in every transitional state.

### 10.3. Handling data changed after the snapshot

A plan built from an old snapshot can go stale if users switched groups or lost permissions before cutover. Verify current live state or relevant versions before executing.

If discrepancies appear, reconcile the delta and re-evaluate affected candidates. Never restore a revoked grant just to make live data match an old snapshot.

### 10.4. Assess rollback impact ahead of time

Saving pre-change configuration aids recovery if migration fails. However, restoring all old permissions can re-grant permissions intentionally revoked.

Recovery plans must distinguish structural migration bugs from intentional policy changes, preserving newly issued revocations. Do not treat permission rollback as a blind data copy ignoring current state.

## 11. Role mining in the IAM lifecycle

One mining pass does not keep a catalog accurate forever. Workflows, permissions, and memberships all change.

Useful triggers to re-examine include rising direct grants, near-duplicate roles, unbounded exceptions, or users retaining permissions from prior positions. Detecting signals should lead to analysis and review, not auto-granting permissions to make profiles look more uniform.

When using data from SSO, groups, or federated identities, preserve issuing domains and mapping rules. Identically named groups from two sources do not automatically share meaning. For workloads, tie roles to duties, environments, and technical identity lifecycles.

A frequently mined role also does not automatically become a default role. Onboarding grant criteria must derive from job duties and onboarding policy; permission patterns of tenured users are not sufficient to set initial access.

Mining datasets and candidate reports contain sensitive privilege details. Restrict access, collect only needed attributes, and retain provenance so results are verifiable without exposing the entire IAM configuration.

## 12. Common analysis mistakes

| Practice | Potential consequence | Better evaluation approach |
|---|---|---|
| Grouping permissions by name alone | Mixes different applications or scopes | Normalize permissions with scope and semantics |
| Unioning all permissions in a cluster | Grants extra permissions to some users | Compute per-principal diffs |
| Dropping all low-frequency permissions | Breaks legitimate specialized duties | Examine need and provenance of exceptions |
| Keeping all permissions for 100% coverage | Codifies historical mistakes | Compare against approved target permission set |
| Reading only logged permissions | Misses rare business operations | Combine configurations and job requirements |
| Deriving new roles from most-privileged user | Turns accumulated access into broad roles | Check grant sources and actual duties |
| Applying results from stale snapshots | Re-grants revoked permissions | Verify live state during migration |
| Optimizing only role count | Small catalog yet overly broad or opaque | Evaluate structure together with permissions, scope, and constraints |

## 13. Applied exercise

Using the six-person matrix from the example, perform the following:

1. Generate two candidate roles from identical profiles with a minimum support threshold of two people.
2. Identify which profiles did not appear in the output and explain why they still require review.
3. Propose a shared role for Lan, Minh, and Binh by taking the permission intersection, then list what must be confirmed before assigning it.
4. Calculate how many extra permission grants are created if you union all six users' permissions into one role and assign it to everyone.
5. Design the migration when Binh's approval permission came from an old group and must be revoked.

For question four, the union role contains all five permissions and creates `6 × 5 = 30` relations, whereas the snapshot has 16. That option over-provisions 14 permission relations despite needing only one role. This concrete example shows why fewer roles alone never proves a good design.

When presenting findings, separate what was observed in data, what was confirmed by business owners, and what permission-change decisions were made. That separation makes a role proposal reviewable and traceable to the right duty, identity, and scope.
