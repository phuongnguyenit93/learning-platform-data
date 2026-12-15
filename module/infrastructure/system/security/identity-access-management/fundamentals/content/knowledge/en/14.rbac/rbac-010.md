# Role explosion: when the number of roles grows beyond manageability

## 1. From a few roles to thousands of variants

A learning platform initially has four roles: viewer, editor, reviewer, and publisher. As more organizations adopt it, the development team adds tenant, course, and document state into role names:

```text
TENANT_A_COURSE_01_EDITOR_DRAFT
TENANT_A_COURSE_02_EDITOR_DRAFT
TENANT_A_COURSE_02_EDITOR_REVIEW
TENANT_B_COURSE_01_EDITOR_DRAFT
TENANT_B_COURSE_01_PUBLISHER_REVIEW
```

Later come variants for confidential content, temporary staff, on-call shifts, and individual exceptions. Administrators can no longer easily answer: which roles actually differ in responsibility, which differ only in resource, and what is a given person permitted to do?

**Role explosion** is a condition where the role catalog grows into too many variants, typically caused by using roles to encode multiple dimensions of access decisions simultaneously. As a result, granting, reviewing, revoking, and explaining permissions become hard to control.

There is no single role count applicable to every organization to declare that role explosion has occurred. A large system may legitimately need many business roles. The issue is whether growth reflects real responsibilities or merely duplicates combinations of data and exceptions.

Kuhn, Coyne, and Weil describe using separate roles for dynamic conditions as a cause of role explosion, while examining how to supplement RBAC with attributes. [Adding Attributes to Role-Based Access Control](https://csrc.nist.gov/pubs/journal/2010/06/adding-attributes-to-rolebased-access-control/final)

In an IAM platform, addressing this problem keeps permissions governable and aligned with least privilege. The goal is not minimizing role count at any cost or replacing access control with a single catch-all admin role.

After this lesson, learners will be able to:

- Identify data dimensions being crammed into role names.
- Distinguish role counts, permission counts, bindings, and policy rules.
- Choose appropriately among scoped roles, hierarchy, attributes, or relationships.
- Assess whether merging roles widens permissions or breaks separation of duties.
- Plan a migration grounded in access decisions and concrete evidence.

## 2. Why can the number of roles grow multiplicatively?

### 2.1. Each dimension creates another multiplier of variants

Suppose a design creates a separate role for every combination of these dimensions:

| Dimension encoded in role | Assumed number of values |
|---|---:|
| Business responsibility | 4 |
| Tenant | 20 |
| Courses per tenant | 30 |
| Course state | 3 |
| Content classification level | 2 |

If the system truly creates every combination, the number of candidate roles is:

```text
4 × 20 × 30 × 3 × 2 = 14,400 roles
```

This is an illustrative calculation for the design under discussion. In practice only a subset of combinations might exist, or some combinations may have no business meaning. Do not use this formula to claim every system with those dimensions needs 14,400 roles.

What matters is that adding one tenant or one state can force creating an entire batch of new roles even though user responsibilities have not changed.

### 2.2. Dynamic state turns into permission-provisioning work

If a role contains state such as `EDITOR_DRAFT`, when a course moves to review, the system must choose one of two options:

- Migrate assignments to a new state-specific role variant.
- Keep the old assignment while adding logic elsewhere to check actual state.

The first turns business data transitions into permission-update chains prone to lag or desynchronization. The second shows the role name alone does not express the final decision.

A role whose name contains `DRAFT` does not prove the course is still a draft at the moment an edit is requested.

### 2.3. Personalized permission combinations accelerate growth

Another design creates a new role for each permission set an individual requests:

```text
EDITOR_WITH_EXPORT
EDITOR_WITHOUT_EXPORT
EDITOR_WITH_EXPORT_AND_ARCHIVE
EDITOR_WITH_EXPORT_BUT_ONLY_TEMP
```

With n permissions toggleable independently, there are mathematically up to 2^n subsets. Not every subset should exist as a role.

When the role catalog becomes a mirror of every preference combination or personal exception, the role layer gradually loses its meaning as business responsibility.

## 3. Do not confuse roles with other components

### 3.1. Things that can have different cardinalities

| Component | Meaning in illustrative design | Example |
|---|---|---|
| Permission | Capability or statement permitting an action | `course.edit` |
| Role | Set of capabilities matching a responsibility | `COURSE_EDITOR` |
| Binding | Assigning a role to a subject within a scope and window | Lan is editor of course A1 |
| Attribute | Fact participating in a decision | Course is in DRAFT state |
| Relationship | Authorization-relevant link | Lan is assigned to review course A3 |
| Policy | Rules combining grounds and constraints | Cannot publish an article you submitted for review |

A system with only four roles can still have tens of thousands of valid bindings. If each person is assigned different courses, those assignment relationships must still be stored and managed somewhere.

Reducing the number of roles does not eliminate the volume of business facts about "who is in charge of which resource." The benefit is sharing one responsibility definition rather than duplicating permission definitions per resource.

### 3.2. Renaming is not a solution

If you turn 14,400 roles into 14,400 groups where each group still has its own separate policy set, the complexity may only have moved.

Similarly, dumping all old role strings into a list-valued attribute and writing string-matching rules does not automatically produce a more governable model.

Evaluate permission definitions, bindings, groups, policies, attribute data, and decision explainability as a whole. A dashboard displaying fewer roles does not prove the system became simpler.

### 3.3. Many roles are not necessarily redundant

A privileged role used by just one person can still be valid if it has a distinct duty, owner, expiration, and appropriate controls.

Two roles with identical current permissions may also need separation because they differ in approval workflow, delegation rights, activation rules, or audit obligations.

Therefore, never delete a role solely based on user count or by comparing permission names.

## 4. Identifying root causes

### 4.1. Classifying dimensions inside a role name

Consider:

```text
TENANT_A_COURSE_42_EDITOR_CONFIDENTIAL_TEMP
```

Its meaning can be factored into:

| Part | Question answered | Where it may fit better |
|---|---|---|
| EDITOR | What job is performed? | Business role |
| TENANT_A | In which organization? | Binding scope and tenant boundary |
| COURSE_42 | On which resource? | Scope or assignment relationship |
| CONFIDENTIAL | What characteristic does the resource have? | Resource attribute and policy |
| TEMP | Until when is access valid? | Binding or delegation time limit |

This table is a design analysis aid, not a mandatory rule that every part must move to a different technology. A product with specific constraints may require certain scoped roles.

What must be determined is which dimensions genuinely alter the set of responsibilities, and which merely bound where or when those responsibilities apply.

### 4.2. Common symptoms

Signs worth investigating include:

- Every new tenant is onboarded by cloning the entire role catalog.
- Every new resource auto-generates a nearly identical cluster of roles.
- Every exception spawns another role bearing a user's name.
- Roles encode timestamps, workflow states, or temporary authentication outcomes.
- Multiple applications define the same responsibility under different names.
- Roles are copied without an owner or retirement criteria.
- Deep hierarchies push effective permissions far away from a role's direct description.

An organization can suffer from multiple causes simultaneously. Address the underlying model and permission lifecycle rather than merely pruning the list periodically.

## 5. Separating duty from scope via bindings

### 5.1. Shared role catalog

In the learning platform example, you can start with:

| Role | Illustrative capabilities |
|---|---|
| `COURSE_VIEWER` | Read permitted content |
| `COURSE_EDITOR` | Read and modify content in permitted workflows |
| `COURSE_REVIEWER` | Read and record review outcomes |
| `COURSE_PUBLISHER` | Read and publish eligible content |

In this policy, publisher does not automatically inherit editor or reviewer. This choice keeps separated duties distinct, rather than being a fixed relation across all systems.

A binding can be represented conceptually as:

```yaml
principal: user-lan
role: COURSE_EDITOR
scope:
  tenantId: tenant-a
  courseIds:
    - course-a1
    - course-a2
validUntil: null
```

The YAML example sits inside lesson prose to explain the model; it is not a module metadata schema.

### 5.2. One role can be used across multiple scopes

Lan can be editor of A1 and A2 while simultaneously being reviewer of A3:

```text
binding 1:
    user-lan + COURSE_EDITOR + tenant-a/{course-a1, course-a2}

binding 2:
    user-lan + COURSE_REVIEWER + tenant-a/{course-a3}
```

When A4 is added, administrators update the assignment or add the needed binding. There is no need to create a `COURSE_A4_EDITOR` role definition.

Using shared role templates cuts down role definitions. It does not allow an editor of one course to edit all courses.

### 5.3. Do not create a Cartesian product between roles and scopes

If Lan holds editor in tenant A and viewer in tenant B, the evaluator must keep two separate bindings:

```text
EDITOR -> tenant-a
VIEWER -> tenant-b
```

Do not split them into a role set and a tenant set and allow every combination. Doing so accidentally grants editor in tenant B.

When expanding roles via hierarchy or groups, the system continues preserving binding provenance, scope, and conditions. This is essential so reducing roles does not turn into cross-tenant privilege expansion.

## 6. Putting dynamic conditions in the right place

### 6.1. Conditions do not have to be roles

In the design under consideration, the following constraints can be evaluated at request time:

```text
course.edit:
    course is in DRAFT or CHANGES_REQUESTED

course.review:
    course is in REVIEW_PENDING

course.publish:
    course is in REVIEW_APPROVED
    and publisher is not the submitter
```

These names and states are illustrative for the example. Actual state must come from the resource's authoritative source and coordinate with write operations to avoid relying on stale facts.

As a result, no extra roles are needed for each state. Users keep their editor responsibility, yet cannot edit every version of a course at all times.

### 6.2. Add attributes and relationships when justified

ABAC evaluates attributes of subject, object, action, and potentially environment under policy. This is a natural way to express conditions less stable than a job responsibility. [NIST SP 800-162, ABAC definition](https://nvlpubs.nist.gov/nistpubs/specialpublications/NIST.sp.800-162.pdf)

An illustrative combination is:

```text
role:
    what kind of responsibility the subject holds

binding or relationship:
    which resources that responsibility applies to

attributes and constraints:
    under what conditions it may be performed

enforcement point:
    block or permit before side effects occur
```

Some relationships should be stored directly, such as who is assigned to review a course. There is no need to encode every such relationship into a new role name.

However, moving to attribute conditions introduces responsibilities for managing attribute data, provider availability, freshness, explainability, and policy testing. ABAC does not eliminate business complexity on its own.

### 6.3. Attributes must come from authoritative sources

Facts such as tenant, content classification, account state, or MFA proof must never be trusted merely because the client sent them:

```json
{
  "tenantId": "tenant-b",
  "classification": "PUBLIC",
  "mfaSatisfied": true
}
```

The server obtains truth from verified identity, resource data, and policy-recognized sources. If a client is permitted to alter an attribute that affects access, that alteration operation itself must be authorized.

NIST SP 800-205 emphasizes that attributes need to be established, issued, and managed under an authority, including update and revocation mechanisms. [Attribute Considerations for Access Control Systems](https://www.nist.gov/publications/attribute-considerations-access-control-systems)

For example, if users can change a course's classification from confidential to public without corresponding permission, policies relying on classification no longer protect the data.

### 6.4. Distinguish a single grant's condition from global constraints

One binding might allow editors to edit drafts only. Another binding might allow an operator to edit content inside a special workflow.

Specify clearly whether a condition constrains only that grant or acts as a prohibition across the whole decision. If only one grant branch checks for locked accounts while another skips it, requests can still pass through the remaining branch.

Limits such as tenant boundaries or no-self-approval rules must be placed under proper policy semantics. Do not expect reducing role count to preserve these conditions automatically.

## 7. How far do hierarchy and permission groups help?

### 7.1. Reusing stable permission sets

If editors genuinely always need viewer permissions in the same scope, you can use:

```text
COURSE_EDITOR -> inherits COURSE_VIEWER
```

When a needed read permission is added to viewer, editor can receive it via hierarchy.

This reduces permission duplication, but does not handle tenant, course, or time dimensions on its own. If every combination still gets its own role, hierarchy merely connects an ever-growing catalog.

### 7.2. Do not turn every combination into a composite role

Some systems support composite roles or reusable permission sets. This mechanism helps when a combination reflects a stable responsibility with an owner.

If composite roles are created for every pair or subset of roles a user might hold simultaneously, variants still multiply fast:

```text
EDITOR_AND_REVIEWER
EDITOR_AND_PUBLISHER
REVIEWER_AND_PUBLISHER
EDITOR_AND_REVIEWER_AND_PUBLISHER
```

Many cases can use multiple controlled bindings instead of defining extra composite roles. However, combinations violating separation of duties must remain blocked whether granted via a composite role or separate assignments.

### 7.3. Do not reduce roles by widening permissions

Merging editor and publisher into `CONTENT_ADMIN` makes the catalog shorter, while giving editors publishing rights.

That is an access policy change, not merely standardizing naming.

Unioning permission sets produces a role broader than any source role. Migrating all users of the source roles to the merged role gives each user capabilities they were never granted.

Evaluate access decisions and responsibilities of each group rather than looking only at reduced role counts.

## 8. Authorization flow after separating dimensions

### 8.1. Questions resolved independently

```mermaid
flowchart TD
    A[Request to edit course] --> B[Verify subject and session]
    B --> C[Load course and authoritative facts]
    C --> D[Find active bindings in matching scope]
    D --> E[Does binding role have course.edit?]
    E --> F[Check state and supplemental conditions]
    F --> G{Sufficient grounds to allow?}
    G -->|Yes| H[Apply change within allowed scope]
    G -->|No| I[Stop before business side effect]
```

This model keeps roles at the responsibility level. Other dimensions are represented explicitly via data and policies.

### 8.2. Illustrative pseudocode for the edit operation

```text
authorizeCourseEdit(trustedPrincipal, courseId, requestedChanges):
    principal = verify identity context
    course = load authoritative metadata of course
    facts = load authoritative permission facts

    if required account or membership is inactive:
        deny

    if requestedChanges contains effects outside content edit command:
        require permission for that effect or deny per API contract

    if course state does not permit editing per workflow:
        deny

    if content classification requirement is not met:
        deny

    for each active binding of principal:
        if binding.scope does not cover course:
            continue

        if role of this specific binding does not grant course.edit:
            continue

        if specific condition of binding or permission fails:
            continue

        allow with determined scope and limits

    if no matching binding found:
        deny
```

This is pseudocode for the lesson's specific policy, not a general engine for every allow/deny model.

Loading facts and checking must coordinate with writes per consistency requirements. If the course changes tenant or state during processing, do not continue on stale assumptions without appropriate guards.

### 8.3. Do not accept client-declared actions to reduce roles

A content-editing API must not let the client send `requiredAction=course.read` and use that value as the check condition.

Actions must derive from server-determined business behavior. Separating permissions from specific role names only helps if operations map accurately to actions and are enforced on the backend.

### 8.4. SSO and tokens are not the place to stuff all permission combinations

SSO can carry group info or identity claims. Applications must still determine meaning, scope, and freshness of used facts.

Embedding thousands of per-resource roles inside a token inflates size, exposes authorization details, and complicates revocation. Conversely, moving everything to server queries carries availability and latency costs.

Choose token and server-side data contracts according to specific needs. Do not consider shrinking a token down to one generic role an improvement if the backend lost its resource bounds.

## 9. Before-and-after example for the same requirement

### 9.1. Requirements to preserve

Lan's responsibilities:

```text
Edit course-a1 and course-a2 in tenant-a.
Review course-a3 in tenant-a.
Do not publish courses.
No permissions in tenant-b.
```

The old design might assign:

```text
TENANT_A_COURSE_A1_EDITOR_DRAFT
TENANT_A_COURSE_A2_EDITOR_DRAFT
TENANT_A_COURSE_A3_REVIEWER_PENDING
```

The new design uses the two bindings from earlier along with policy checking actual state.

### 9.2. Comparing expected decisions

| Request | Expected outcome | Basis |
| --- | --- | --- |
| Edit A1 while DRAFT | Allow | Editor with matching resource and state |
| Edit A2 while PUBLISHED | Deny in illustrative workflow | State does not permit editing |
| Review A3 while REVIEW_PENDING | Allow if related constraints pass | Reviewer in right scope |
| Edit A3 | Deny | Reviewer binding does not grant edit |
| Publish A1 | Deny | No publish grant |
| Edit tenant B resource | Deny | No binding for tenant B |
| Edit A1 after binding expires | Deny | Grant has expired |

The new design can have far fewer roles, yet the safety criterion is that every decision still matches target policy.

If the old system was allowing things erroneously, do not treat reproducing that exact error as a preservation requirement. Intentional permission corrections must be identified and approved as explicit policy changes.

## 10. Measuring the problem with multiple metrics

### 10.1. Metrics for investigation

| Metric | Signal it can provide | Limitation when interpreting |
|---|---|---|
| Role count over time | Catalog growing rapidly | May reflect product adding valid business features |
| New roles per new tenant or resource | Whether definitions are cloned per data item | Some isolation models require per-tenant config |
| Share of roles with few users | Many personal or narrow-scope variants | Low-population privileged roles can be completely valid |
| Roles lacking owner or review date | Missing lifecycle governance | Does not prove the role's permissions are wrong |
| Roles with similar effective permissions | Potential reuse or duplication | Must still compare scope, conditions, and responsibility |
| Exception grant rate | Existing roles may misfit business needs | Controlled exceptions do not always call for new roles |
| Time to explain or revoke access | Rising operational complexity | Also depends on tooling and data quality |
| Sensitive permissions across multiple inheritance paths | Blast radius hard to see | Requires tracing provenance, not just counting edges |

These are suggested indicators for the illustrative design, not industry-wide benchmarks.

### 10.2. Evaluate quality instead of optimizing count alone

An improved outcome might look like:

```text
Role definition count decreases.
Bindings remain sufficient to express real assignments.
Cross-tenant attempts continue to be blocked.
No users receive unintended extra permissions.
Time to review and explain permissions decreases.
Exceptions have clearer owners and expirations.
```

Do not set a single target like "reduce roles by 80%" and treat every merge as success.

Also monitor policy count, exception count, and attribute data quality. Reducing roles while creating an unexplainable web of conditions leaves governance problems intact.

## 11. Migrating without losing permission boundaries

### 11.1. Inventory both direct and derived permissions

Before merging or replacing roles, inventory at minimum:

- Permission definitions and actions the application actually checks.
- Direct roles, composite roles, and inheritance paths.
- Bindings for users, groups, and workload identities.
- Scopes, expirations, activation conditions, and delegation rights.
- Direct non-RBAC grants if supported by the system.
- Applications consuming role claims from SSO or tokens.
- Exceptions, separation-of-duties requirements, and privileged roles.

A list of role names exported from an identity system may not reflect all permissions enforced across applications.

### 11.2. Combine business-driven design with analysis of existing data

Two complementary angles exist:

| Approach | Core question | Risk if used alone |
|---|---|---|
| Top-down from business duties | Which capabilities does a job need? | Can miss real system nuances |
| Bottom-up from existing grant data | Which permission sets repeat across subjects? | Can legitimize accumulated excess permissions |

Role mining or permission clustering can uncover patterns to investigate. It does not prove existing permissions are needed or match current duties.

Business owners must confirm the target model, especially when legacy data contains accounts that changed jobs without having old permissions revoked.

### 11.3. Mappings must preserve full semantics

A mapping should not just be:

```text
all OLD_*_EDITOR -> COURSE_EDITOR
```

Mappings must carry over all relevant components:

```text
old role
    -> new business role
    + resource and tenant scope
    + expiration
    + remaining necessary conditions
    + constraints and approval provenance
```

Do not infer scope solely by splitting role-name strings if legacy data lacks a reliable convention. Verify against permission configurations and actual resource data.

If an old role name uses `COURSE_01` yet the resource changed IDs or moved tenants, naive name parsing can create wrong bindings.

### 11.4. Compare decisions, not just permission sets

Let q be a request comprising subject, action, resource, and context. For each verification scenario, compare:

```text
oldDecision(q)
newDecision(q)
targetDecision(q)
```

`targetDecision` is the outcome under the defined target policy. It distinguishes preserving valid permissions from intentional remediation.

| Old system | New system | What to investigate |
|---|---|---|
| Allow | Allow | Are scope, data fields, and side effects identical? |
| Deny | Deny | Do both actually deny before side effects occur? |
| Allow | Deny | Lost valid access or intentional revocation? |
| Deny | Allow | Approved valid expansion or new-model bug? |

Both returning allow is not enough if the new system returns extra sensitive fields or permits the same action over a broader scope.

Technical error or missing-fact outcomes must also be distinguished from true denies; do not lump every non-allow result into one bucket and ignore the cause.

### 11.5. Use controlled shadow evaluation

You can have the new engine evaluate requests in parallel while the old engine remains authoritative. The shadow engine only computes decisions and evidence without executing business operations.

Observing only live production traffic misses many privilege-bypass paths, especially cross-tenant calls, tampered IDs, and expiration edge cases. Add deliberate synthetic scenarios.

Never use a temporary rule "allow if either engine allows" to keep things running during migration. That OR logic widens access whenever either model has a bug.

If choosing another cutover mechanism, clearly document which side is authoritative, applicability by resource group, and how disagreements are handled.

### 11.6. Retire old permission sources

After cutover, still handle:

```text
old assignments
group mappings from identity providers
issued claims and tokens
decision caches and attribute caches
APIs or jobs still checking old role names
applications depending on retired roles
```

Have an invalidation plan, effective timelines, and matching observability evidence. Deleting a role name in an admin UI does not prove old permissions vanished everywhere.

Rolling back configurations on failure must also respect revocations approved during migration. Do not restore a permission removed for policy violation simply by reverting to an old snapshot.

## 12. Governance so the catalog does not bloat again

### 12.1. When should a new role be created?

A new role proposal should explain:

| Item | Question to answer |
|---|---|
| Responsibility | Is there a genuinely distinct job or obligation? |
| Permissions | How does the capability set differ from existing roles? |
| Scope | Can bindings be used instead of cloning roles? |
| Conditions | Is the difference durable or merely a temporary state? |
| Owner | Who certifies and reviews the role? |
| Permission combinations | Does it introduce conflicts or indirect escalation paths? |
| Lifecycle | When will the role or bindings no longer be needed? |
| Enforcement | Which applications must understand and apply this role? |

A new role remains the right choice when there is a stable responsibility, distinct delegation rights, or isolation requirements not clearly expressed by the existing model. Do not force every distinction into unreadable conditions solely to keep role count low.

### 12.2. Separate role lifecycle from binding lifecycle

An editor role can exist long-term, while a contractor's editor binding is valid only until engagement ends.

When users change positions, review and revoke bindings that no longer fit. If new roles are only added while all old roles remain, permissions keep accumulating even with a tiny role catalog.

Departing accounts, live sessions, and workload credentials also need separate lifecycles. A well-designed role does not compensate for missed offboarding processes.

### 12.3. Control administrative rights over the new model

Whoever can modify scopes, resource classifications, assignment relations, or group mappings can alter effective permissions.

After moving a dimension out of roles, move administrative governance and auditing of that dimension as well. Do not guard role assignment tightly while letting anyone add themselves to a reviewer relationship.

Workload identities should likewise receive appropriate duties, scopes, and expirations. Do not create a new permanent role for every job run if real requirements fit controlled bindings or temporary credentials.

## 13. Fixes that easily make the problem worse

| Approach | Potential consequence | Better direction to consider |
|---|---|---|
| Merging all roles into admin | Shrinks role count while vastly widening access | Keep separated duties, use scoped bindings |
| Using wildcards across all resources | Loses course or tenant bounds | Express granted scope explicitly |
| Turning roles into groups while keeping all cloned policies | Complexity merely changes place | Reuse definitions and govern mappings |
| Creating roles per session or resource state | Provisioning chases dynamic data | Use conditions and expirations from trusted sources |
| Parsing role names to infer permissions across services | Prone to convention drift and bad mappings | Use identifiers and contracted policy models |
| Auto-deleting low-usage roles | Can break valid privileged roles | Check owner, purpose, and effective permissions |
| Trusting attributes in requests to avoid granular roles | Clients pick favorable conditions | Fetch facts from authoritative sources |
| Testing only UI after changing roles | APIs or jobs still bypass authorization | Verify server-side enforcement points |
| Allowing if old or new engine agrees | Unions unintended permissions | Define clear authority during migration |

A single role paired with thousands of unowned conditional branches can also be hard to operate. Optimize comprehensibility and control over permissions, not just list brevity.

## 14. Verification scenarios for the streamlined model

The scenarios below are a test plan for implementers. The lesson does not claim to have run them against a live system.

| Scenario | Outcome to guarantee |
|---|---|
| Editor of A1 edits A1 in valid state | Legitimate task executes |
| Editor of A1 changes ID to out-of-scope A2 | No permission via A1 binding |
| Tenant A editor, tenant B viewer requests edit in B | No cross-product between role and scope |
| Reviewer requests publish | Reviewer role does not escalate to publisher |
| Subject holds right role but binding expired | Expired grant is not used |
| Course changes state before write | Decision and effect follow designed consistency mechanism |
| Client declares confidential content public | Self-asserted fact does not replace authoritative classification |
| Granting composite role or conflicting bindings | Separation-of-duties constraints remain effective |
| Old role deleted while permissions remain via another group | Explainability identifies remaining grant source |
| New tenant or course created | Does not grant broad default access due to unscoped template |
| New engine allows a request old engine denied | Has explanation and approval matching target policy |
| New engine denies a previously valid task | Lost access detected prior to broad rollout |
| Old job or API still checks old roles | Does not become a bypass path |
| Attribute source unavailable | Missing facts do not turn into broad grants |
| Binding revoked while tokens or caches persist | Revocation timing meets defined contract |
| User changes jobs | Old bindings handled per access lifecycle |

For denial cases, check data and post-processing side effects, not only status codes. Never emit business messages, publish files, or modify records before returning an authorization error.

For allow cases, verify exact data fields and result scopes. Returning a tenant-wide report when a user was only assigned one course is still privilege expansion even if the checked action name stayed the same.

## 15. Applying to design decisions

When encountering a long role name packed with multiple dimensions, start by asking: which part describes the responsibility, which part describes where it applies, and which part is dynamic data or time-varying conditions?

Reserve roles for meaningful responsibilities; use bindings and relationships to express assignments; use policies to handle appropriate conditions; manage fact sources and enforce limits on the backend.

A design that handles role explosion well may still have many bindings and many authorization scenarios. The improvement is that every component has clear meaning, changes are traceable, administrators can explain effective permissions, and shrinking the catalog does not unintentionally widen access.
