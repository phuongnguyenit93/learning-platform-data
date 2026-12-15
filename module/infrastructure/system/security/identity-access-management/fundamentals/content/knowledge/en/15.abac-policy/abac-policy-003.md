# Resource Attributes: Resource Attributes in ABAC

## 1. Why Does the Same User Receive Different Decisions?

Lan is an editor on a learning platform. Lan may edit a course she is responsible for in tenant A while the course is still a draft. With that same account and login session, Lan cannot edit a course in tenant B or unilaterally modify an already published course.

The editor role describes part of Lan's capabilities. To decide a specific request, the system also needs to know:

```text
Which tenant does the course actually belong to?
Who is the owner?
What is the current state?
What classification level does the content have?
Which object is being requested for access?
```

These facts describing the protected object are **resource attributes**. In access-model literature, they may also be called object attributes.

NIST defines ABAC as determining permission to perform operations by evaluating attributes of subjects, objects, operations, and possibly environmental conditions against policies. Resource attributes form one group of facts in that decision. [NIST SP 800-162: Guide to ABAC Definition and Considerations](https://www.nist.gov/publications/guide-attribute-based-access-control-abac-definition-and-considerations-0)

In the IAM fundamentals module, resource attributes connect identities and granted permissions to the real objects the system protects. They complement RBAC, assignment relationships, and authentication conditions; they do not replace authorization enforcement in the backend.

After this lesson, learners can:

- Choose meaningful resource attributes for policies.
- Design schemas, data types, and rules for handling missing attributes.
- Distinguish authoritative facts from client-self-declared values.
- Control attribute edits that can alter permissions.
- Handle freshness, inheritance, copies, and derived data.
- Verify that policies use the right resource and the right data version.

## 2. Where Do Resource Attributes Sit in a Decision?

### 2.1. Distinguishing Four Groups of Facts

| Group | Description | Examples |
|---|---|---|
| Subject attributes | Facts about the requesting principal | Identity, membership, account status |
| Resource attributes | Facts about the protected object | Tenant, owner, classification, course state |
| Action | Operation being performed | `course.read`, `course.edit`, `course.publish` |
| Environment or context | Facts about the request execution | Timestamp, authentication evidence, verified environment info |

A similarly named value can appear in multiple groups with different meanings:

```text
subject.tenantMemberships:
    which tenants the user holds membership in

resource.tenantId:
    which tenant the resource actually belongs to

request.requestedTenantId:
    which tenant the client is asking to operate in
```

These three facts do not substitute for one another. Policies must reconcile them according to the application's tenant model.

### 2.2. Attributes Are Facts; Policies Are Rules

`ownerId=user-lan` is an attribute. It does not by itself mean Lan can delete, share, or publish the resource.

One policy may allow the owner to edit drafts, while requiring a different responsible person to publish. Another policy may treat owner solely as administrative metadata without granting special permissions.

Similarly, `classification=PUBLIC` does not turn every endpoint public. The application may still require the resource to be published, have appropriate visibility, or have a specific access grant.

Avoid turning attribute names into implicit rules scattered across multiple services.

### 2.3. An Attribute Is Not Necessarily a Column

Attributes can be:

- Stored directly on the record.
- Read from the service owning the resource.
- Derived from verified relationships.
- Inherited from a container per policy rules.
- Computed from other data via a controlled mechanism.

What matters is the meaning, source, and freshness of the result. Packaging facts into JSON does not automatically make them trustworthy.

## 3. Commonly Useful Attributes

| Illustrative attribute | Question answered | Possible role in policy |
|---|---|---|
| `resourceId` | Which object is this? | Bind decision to the exact resource |
| `resourceType` | What type of object is it? | Select appropriate actions and schemas |
| `tenantId` | Which organizational domain does it belong to? | Control cross-tenant access |
| `ownerId` | Who is recorded as owner? | Combine with responsibilities and specific actions |
| `classification` | What classification level is the content? | Apply corresponding protection conditions |
| `state` | What stage is the object in? | Restrict editing, reviewing, publishing, or archiving |
| `visibility` | How is the resource intentionally shared? | Distinguish internal, group, or public |
| `parentId` | Which container does the resource belong to? | Verify relationships and inheritance rules |
| `audienceGroupIds` | Which groups are in the intended recipient set? | Combine with verified membership |
| `version` | Which version is the data at? | Coordinate decisions and update operations |

Not every resource needs every attribute. A tenant, a course, and an enrollment may have different schemas.

Do not collect unnecessary data just so a policy "might use it later." The more attributes there are, the higher the cost of managing meaning, sources, freshness, and access permissions.

### 3.1. Resource Identity Must Be Stable and Distinct

If an ID is unique only within one tenant, logical identity may need a combination:

```text
resourceType + tenantId + resourceId
```

If the system uses globally unique IDs, tenant may still be a required policy attribute for that resource type.

Do not rely on mutable display names or slugs in place of identifiers when doing so risks pointing to the wrong object. A permit decision for course A must not apply to course B just because both share the same title.

### 3.2. Business Attributes and Security Attributes Can Intersect

A course title may exist purely for the UI. `tenantId` usually directly affects permission boundaries.

An attribute that seems purely business-oriented, such as `state`, can determine whether a user can edit or publish. Once a policy starts using it, paths that modify that attribute become part of the access control mechanism.

Therefore, maintain an inventory of attributes that policies actually depend on, rather than labeling only a few columns as "security metadata."

## 4. Designing a Clear Schema

### 4.1. Illustrative Resource Snapshot

The example below describes course facts that an application might pass to an evaluator:

```json
{
  "resourceType": "Course",
  "resourceId": "course-a101",
  "tenantId": "tenant-a",
  "ownerId": "user-lan",
  "classification": "INTERNAL",
  "state": "DRAFT",
  "visibility": "TENANT",
  "audienceGroupIds": ["content-team-a"],
  "version": 17
}
```

This is an illustrative data model, not a request that may be accepted verbatim from the client and treated as truth.

Operational metadata such as provisioning source, read timestamp, or schema version can be kept with the snapshot. They help check sources and explain decisions, but do not create freshness guarantees without corresponding update mechanisms.

### 4.2. Every Attribute Needs a Contract

| Attribute | Illustrative type and value domain | Authoritative source |
|---|---|---|
| `resourceType` | A resource type recognized by the system | Application service and internal routing |
| `tenantId` | Valid tenant ID, required for Course | Course ownership data |
| `ownerId` | Owner identifier per lifecycle rules | Ownership assignment or transfer workflow |
| `classification` | PUBLIC, INTERNAL, or CONFIDENTIAL | Authorized classification workflow |
| `state` | Supported state value | Business state machine |
| `visibility` | Defined sharing mode | Controlled sharing workflow |
| `audienceGroupIds` | Set of group identifiers | Verified sharing configuration |
| `version` | Version value per data store contract | Resource storage service |

Values in the table belong to this lesson's example. There is no universal classification or state list for every ABAC system.

The contract must also specify which attributes are required, which may be absent, who can edit them, and normalization rules.

### 4.3. Do Not Compare Classification Levels by String Ordering

A check like the following has no security meaning unless ordering is defined:

```text
subject.clearance >= resource.classification
```

If both fields are strings, alphabetical order of PUBLIC, INTERNAL, and CONFIDENTIAL cannot substitute for permitted access relationships.

Even when numerically encoded, the policy still needs to define what ordering means. Some models include specialized groups or compartments, so a single linear high-low level cannot be used.

In the learning platform example, the application uses an explicit policy function defined for each classification, rather than inferring from names.

### 4.4. Schema Supports Type Correctness, Not Source Trustworthiness

Cedar is an example of a tool allowing entity types with attribute names, types, and optionality declarations to support policy validation. Its documentation also distinguishes handling optional attributes from errors when accessing nonexistent attributes. [Cedar schema overview](https://docs.cedarpolicy.com/schema/schema.html)

A schema can catch using a number where a string is expected or referencing a nonexistent attribute. It does not prove that a `tenantId` supplied by some party is actually the resource's tenant.

Applications still need to verify data received from sources and use the validation mechanisms of the deployed tool properly.

## 5. Data Sources and Trust Boundaries

### 5.1. Request Identifiers Are Only Lookup Inputs

A client may request:

```http
PATCH /tenants/tenant-a/courses/course-a101
Content-Type: application/json

{
  "title": "New content",
  "tenantId": "tenant-b",
  "ownerId": "user-lan",
  "classification": "PUBLIC"
}
```

The route and body express what the client wants to do. They do not prove the course's current attributes.

In this lesson's design, the backend loads authoritative metadata for `course-a101`, verifies it belongs to the requested tenant, and checks permission for the action actually being performed.

A title-editing endpoint must not silently accept fields that change tenant, owner, or classification just because they appear in the JSON.

### 5.2. Do Not Replace Stored Facts with Payload

A common mistake is building the resource for policy evaluation by merging the body onto the entity:

```text
resourceForAuthorization = storedResource + clientPayload
```

If a client puts their own `ownerId` in the payload and the policy checks owner, the request could be permitted based on an attribute that never existed on the resource.

Distinguish:

```text
currentResource:
    current truth used to check permission on the resource

proposedChanges:
    set of changes the subject is proposing

resultingResource:
    resulting state accepted only if all required checks pass
```

Some actions must evaluate both current state and proposed state. That does not mean proposed state is allowed to replace current evidence.

### 5.3. Attribute Management Is an Authoritative Responsibility

NIST SP 800-205 emphasizes that attributes must be established, issued, stored, and managed under an authority, with appropriate update and revocation mechanisms. [Attribute Considerations for Access Control Systems](https://www.nist.gov/publications/attribute-considerations-access-control-systems)

For each sensitive attribute, the implementation team should know which service owns it, who can change it, where changes are audited, and how consumers receive new versions.

A label sent by an internal service still requires a source contract and write-path controls. "Internal" does not automatically mean every fact is right or every caller may edit security attributes.

## 6. Missing, Null, Empty, and Invalid Are Different Cases

### 6.1. Do Not Lose the Cause of Missing Facts

| Case | Example | Meaning to determine |
|---|---|---|
| Attribute absent from data | No `classification` key | Does the schema allow absence, or is data corrupted? |
| Explicit null | `ownerId: null` | Resource unassigned per workflow, or undetermined? |
| Empty string | `tenantId: ""` | Usually not a valid tenant in the example |
| Empty set | `audienceGroupIds: []` | Could mean shared with no groups |
| Unknown value | `classification: "UNKNOWN_NEW"` | Not yet supported by current schema and policies |
| Wrong type | `tenantId: 123` | Does not match identifier contract |
| Data source error | Attribute service timeout | Fact not yet read, unlike an intentional empty set |

If the data source fails and the application substitutes `[]`, a negative condition could misinterpret that the resource has no restricted groups.

Similarly, do not turn every unknown value into PUBLIC. Being "unable to read the classification level" does not prove the content was confirmed public.

### 6.2. Negative Conditions Easily Let Unknown Values Slip Through

Example:

```text
allowRead if resource.classification != "CONFIDENTIAL"
```

This condition might permit a new, misspelled, or unrecognized value, depending on how the engine handles types and missing data.

A clearer rule for the branch supporting only regular content is:

```text
resource.classification must exist
AND have the right type
AND belong to the set {"PUBLIC", "INTERNAL"}
AND satisfy all other read conditions of that branch
```

CONFIDENTIAL content is handled by a separate policy. New values must be intentionally added to the schema and rules, rather than accidentally receiving access via inequality comparisons.

### 6.3. Do Not Assume Every Engine Automatically Denies on Error

An attribute read error can cause a rule to fail, yet engines also have rules for combining multiple policies. Do not assume an erroring rule will always turn the whole decision into deny.

The application needs an explicit contract: for required attributes of this action, invalid data or unverified sources must not become a basis for permit.

Input snapshot validation can be performed before evaluation, separating error results from non-matching rules, and handling results per the specific engine's mechanisms.

### 6.4. Optional Attributes Still Need Meaning

If `ownerId` can be null for a course awaiting assignment, an owner policy must not match an undefined principal or skip the owner condition entirely.

If `audienceGroupIds` is an empty set, the policy must define that as not shared via groups, not shared with everyone.

Absence can be a valid state, but that meaning must live in the contract, not be inferred from convenient defaults in code.

## 7. Decision Example Based on Resource Attributes

### 7.1. Illustrative Edit Policy

In the learning platform example, a user may edit a draft they own only when:

```text
principal is active
AND has valid membership in the course's tenant
AND has a course.edit grant covering this resource
AND resource.resourceType = Course
AND resource.state = DRAFT
AND resource.ownerId = principal.id
AND classification requirements are satisfied
```

The rule intentionally combines roles or grants with resource attributes. Owners cannot automatically edit without a grant; grant holders cannot automatically edit others' drafts under this policy.

An organization might allow an assigned editor to edit on behalf of the owner. In that case, a corresponding relationship basis or policy is needed, rather than silently dropping the owner condition in all cases.

### 7.2. Evaluation Pseudocode

```text
canEditOwnDraft(principal, resource, facts):
    if resource snapshot is invalid:
        return non-permit result with appropriate reason

    if principal is not active:
        return DENY

    if resource.resourceType != Course:
        return DENY

    if authoritative membership does not include resource.tenantId:
        return DENY

    if no valid course.edit grant
       with scope covering this exact resource:
        return DENY

    if resource.state != DRAFT:
        return DENY

    if resource.ownerId is undefined
       or resource.ownerId != principal.id:
        return DENY

    if no basis satisfying classification policy:
        return DENY

    return ALLOW bound to evaluated identity and resource version
```

This is pseudocode for an illustrative rule, not syntax for a product or general engine.

The classification check function needs to use recognized values alongside trustworthy subject facts. It must not use self-declared `clearance` or `classification` from the client to bypass conditions.

### 7.3. Reading, Editing, and Publishing Can Use Different Attributes

| Action | Potentially relevant attributes | What should not be inferred |
|---|---|---|
| `course.read` | Tenant, visibility, classification, audience | Allowed to read means allowed to export all data |
| `course.edit` | Tenant, owner or assignment, state | Being owner means allowed to change tenant |
| `course.publish` | Tenant, state, review outcome, submitter | Valid state means any principal can publish |
| `course.transferOwnership` | Current owner, tenant, target subject | Allowed to edit content means allowed to transfer owner |
| `course.reclassify` | Current and proposed classification | Allowed to read confidential content means allowed to downgrade classification |

It is unnecessary to send every attribute of a resource for every decision. Provide sufficient facts for the action being handled, with clear schemas and rules.

### 7.4. MFA and SSO Do Not Turn into Resource Attributes

Successful MFA is evidence tied to the subject's authentication event or session. It may be an additional condition for changing classification, but it does not change a course's tenant or owner.

An SSO role claim also does not prove the latest attributes of a course. Resource facts typically must be resolved by the application or resource-management service per the defined contract.

## 8. Editing Attributes Can Mean Editing Permissions

### 8.1. Separating Content Editing from Security Metadata Governance

The following changes can directly alter the set of subjects allowed access:

```text
tenantId
ownerId
classification
visibility
audienceGroupIds
parentId
```

If a title-editing endpoint binds the entire payload to the entity, a user could alter owner or visibility beyond the feature's intent.

Designs can use separate commands, field allowlists, or a change analyzer with thorough permission checks. What must be ensured is that actual impact is checked, not just endpoint names.

### 8.2. Transferring Ownership

An ownership transfer operation must evaluate permissions on the current state before updating.

The server may also need to verify that the new owner exists, belongs to the right tenant, is eligible to receive the resource, and meets established business requirements.

Do not check transfer-owner permission by first setting `ownerId` to the caller and then applying the owner policy. That uses an unaccepted outcome as the basis for the very action being controlled.

### 8.3. Moving Tenants

Changing tenants can affect bindings, sharing groups, parent containers, child data, and copies.

Such an operation typically requires an explicit resource-transfer workflow: permission to move the resource out of the source scope, permission to bring it into the target scope, and rules for handling related relationships.

Do not treat changing `tenantId` as a routine string update. If policy dictates tenant immutability for that resource type, normal endpoints must reject changes and administrative workflows must follow a separate model.

### 8.4. Downgrading Classification or Opening Visibility

Suppose only people with special conditions may read CONFIDENTIAL documents. If someone with title-edit permission can also downgrade classification to PUBLIC, that person can alter access boundaries.

Appropriate permissions for the change action and checks on both the current and proposed values are needed. Depending on the specific policy, approval or content verification may be required before publication.

Removing a classification label can also be a sensitive action if lacking a label alters policy behavior. Do not protect setting values while leaving deletion open.

### 8.5. Creating New Resources

When no record exists yet, creation permission is evaluated within the containing scope such as a tenant or folder.

The backend selects the tenant and controlled values from verified context or from an appropriately authorized creation request. Do not accept arbitrary owner, classification, or parent without verification.

Default values must carry clear protective meaning. If a resource requires classification before use, an awaiting-classification state can be designed to remain unshared rather than automatically treated as PUBLIC.

## 9. Hierarchical Resources and Inherited Attributes

### 9.1. Not All Attributes Share the Same Inheritance Rules

Suppose a lesson belongs to a course, and a course belongs to a tenant:

```text
tenant-a
    -> course-a101
        -> lesson-a101-01
```

Questions to answer include:

- Is the lesson's tenant stored directly or derived from the course?
- Does a course's classification place a floor on every lesson?
- Is the course owner automatically the owner of attached materials?
- Can a lesson's visibility be broader than the course's visibility?
- Does moving a lesson to another course change permissions?

Do not apply a single "child overrides parent" rule to all attributes without defining the policy.

### 9.2. Example Effective Classification Rule

In a hypothetical policy with a defined linear hierarchy of classification levels, an application might specify:

```text
If an ancestor mandates CONFIDENTIAL protection,
a child object cannot lower protection with a PUBLIC label.
```

That is a rule of the illustrative system, not a natural property of ABAC.

Classification can be stored directly while effective classification is computed across the container path. When doing so, parent-child relationships, namespaces, lifecycles, and used data versions must be verified.

Do not simply trust `parentId` sent by a client to inherit favorable attributes from another container.

### 9.3. Moving Containers Is a Security Change

Moving a document from an internal folder to a public folder can change who gets access, even if the document's content itself does not change.

Move permission needs to check source and target scopes against policies. Effective attributes, search indexes, and caches must be updated or handled per the designed consistency mechanism.

If child data stores copies of parent attributes, changing parent may require updating many objects. Define which party is authoritative during transition, rather than letting services pick different values.

## 10. Freshness and the Gap Between Check and Use

### 10.1. Decisions Must Be Tied to the Facts Read

Consider this sequence:

```text
T1: resource belongs to tenant-a, owner=user-lan, state=DRAFT, version=17.
T2: a valid operation changes state or owner.
T3: stale request writes content based on snapshot at T1.
```

A policy that was right on an old snapshot can still produce wrong side effects if the system does not control concurrent changes.

For write operations, appropriate locks, version checks, conditional updates, or other coordination protocols can be used. The choice depends on consistency requirements and where facts are managed.

### 10.2. Conditional Update Example

After deciding to allow editing a draft on snapshot version 17, the application can use a conditional update such as:

```sql
UPDATE course
SET content = :new_content,
    version = version + 1
WHERE id = :course_id
  AND tenant_id = :authorized_tenant_id
  AND state = 'DRAFT'
  AND version = :authorized_resource_version;
```

This is illustrative SQL for a data store with a corresponding version mechanism. Parameters must be bound; full authorization conditions must still be evaluated beforehand.

If no record is updated, the application must not drop the version condition and retry writing. Conflicts must be handled per contract, reloading fresh facts and re-evaluating if a new attempt is desired.

Version conditions protect only attributes whose changes are reflected in that version. They do not automatically detect grants revoked in another service or external attributes changing without incrementing the record version.

### 10.3. Attribute Caches Must Identify the Exact Object

A cache key using only `resourceId` can be wrong if IDs are unique only within a tenant. Sufficient distinguishing components per the system's identity model are needed.

Caches also need versions, expirations, or invalidation mechanisms appropriate to the attributes in use. Changing classification, tenant, or parent may require invalidating derived data as well.

Short TTLs only partially limit the window during which stale facts are accepted. They do not guarantee that a revocation or permission downgrade takes effect immediately.

### 10.4. Multiple Attribute Sources

If tenant lives in the course database, classification in a catalog, and sharing relationships in another service, a decision snapshot may hold data read at different times.

Specify acceptable consistency levels, which attributes must carry versions or freshness evidence, and behavior when required sources are unavailable.

For high-risk operations, accepting stale data must be an explicit policy decision. Never silently use the oldest replica just to keep requests succeeding.

## 11. Lists, Copies, and Derived Data

### 11.1. Each Row Can Have Different Attributes

A list API may return many courses with different tenants, owners, or classifications.

Do not check permission on the first course and apply the result to all records. Build the permitted resource set per policy and apply pagination, aggregations, and relationship expansion under a contract that does not leak out-of-scope data.

For example, a user allowed to read only tenant A's courses should not receive the count of confidential courses in tenant B via a `totalCount` field.

Part of the conditions can be translated into data queries or another suitable filtering mechanism. Ensure filters accurately reflect policies, without dropping classification or relationship conditions merely because the query layer lacks those facts.

### 11.2. One Object's Attributes Do Not Cover Every Field

An enrollment record might contain student name, email, grades, support notes, and internal info.

Being permitted to read the record does not necessarily mean permitting every field. Action-based projection or a separate decision for more sensitive data may be needed.

When a portion of data is split into an independent resource, the new resource also needs its own identity, attribute sources, and policies. Moving a field to another endpoint does not automatically change permissions.

### 11.3. Exported Files Are New Resources Needing Governance

A CSV report pulling data from multiple courses may contain more sensitive information than a single course's description.

For the output file, define:

```text
identity and tenant
source data and scope authorized for export
classification or appropriate protection rules
recipients and download permissions
retention period or access capabilities per policy
provenance and versions needed for traceability
```

Do not automatically mark a file PUBLIC simply because a technical job generated it or because it is stored in another bucket.

The report-generation API and the file download endpoint are two access paths that must be protected. If using signed URLs, examine the exact access capabilities the URL grants along with the expiration and revocation capabilities of the mechanism in use.

### 11.4. Derived Data Has No Single Universal Auto-Classification

A file aggregated from multiple sources needs a policy defining how restrictions combine. Not every case simply takes the highest classification value or inherits the first record's label.

Aggregated statistical results can still leak information, especially for small groups. Conversely, a controlled transformation pipeline might produce an artifact with different sharing rules from source data.

Rules permitting protection-level changes must be defined and verified; do not infer them from the fact that data was reformatted, compressed, or encrypted.

### 11.5. Copy and Restore Are Also Attribute Write Paths

Copying a course may require selecting a new owner, target tenant, and new sharing set. Do not mechanically preserve all source attributes, yet do not drop restrictions that must be preserved.

Restoring from backup can revert security metadata to an old state. Restore procedures must define how to reconcile with permission, owner, or classification changes that occurred after the backup point.

Import and sync jobs with metadata write access therefore fall within IAM governance scope, not just auxiliary data operations.

## 12. Observing and Protecting Authorization Metadata Itself

### 12.1. Attributes Can Be Sensitive Data

Owner, shared group sets, classification, and container relationships can reveal organizational structure or the existence of confidential content.

A "view attributes" endpoint needs appropriate separate access permissions. Do not return the entire snapshot used for policy evaluation to callers just to explain why they were denied.

Similarly, attribute-provisioning services must be authenticated and restricted in read/write permissions. Evaluators can be allowed to read minimal metadata for decision-making without granting callers the ability to read entire resource contents.

### 12.2. Recording Enough for Traceability

An illustrative record might look like:

```json
{
  "event": "authorization_decision",
  "requestId": "req-example",
  "action": "course.edit",
  "resourceType": "Course",
  "resourceId": "course-a101",
  "resourceVersion": 17,
  "attributeSchemaVersion": "course-authz-v1",
  "policyVersion": "policy-example",
  "decision": "DENY",
  "reasonCode": "RESOURCE_STATE_NOT_EDITABLE"
}
```

This schema is for illustration only. Principal, tenant, and fact sources may need to be logged at appropriate detail levels.

Do not by default log entire snapshots, audiences, resource contents, or personal information. Tokens, cookies, and credentials are not evidence that should be copied into decision logs.

A source reference ID, version, and timestamp can be more useful than storing every value, provided it fits investigation needs and retrieval capabilities.

### 12.3. Distinguishing Data Errors from Valid Denials

Reasons such as:

```text
OWNER_MISMATCH
RESOURCE_TENANT_MISMATCH
ATTRIBUTE_SOURCE_UNAVAILABLE
UNSUPPORTED_CLASSIFICATION
STALE_RESOURCE_VERSION
```

help operations teams distinguish data-source incidents from actions denied by policy.

Internal diagnostics should not necessarily be exposed to clients. External responses must follow API contracts and avoid revealing resources the caller is not allowed to know exist.

Monitor rates of missing attributes, unknown values, source errors, and rejected metadata updates. These signals help detect a bad-schema import or a write path corrupting authorization facts.

## 13. Schema Changes and Attribute Lifecycle

### 13.1. Changing Schema Can Change Access Decisions

Suppose an old policy understands classification as having three values, while a data service starts emitting a new value.

If a branch uses the condition "not equal to CONFIDENTIAL," the new value might accidentally be allowed. If the policy uses an explicit set of recognized values, it may deny until updated.

Define compatibility behavior across engines, schemas, and data sources before expanding value domains. Do not pick broad defaults just to avoid display errors.

Renaming `tenantId`, changing ID types, or changing the meaning of `ownerId` are also security contract changes, not mere data refactoring.

### 13.2. Introducing a New Attribute

A design workflow might include:

1. Define meaning, value domain, and data owner.
2. Specify write permissions and create, import, copy, and restore paths.
3. Prepare data for existing resources.
4. Check affected schemas, sources, and policies.
5. Test representative decisions, including missing data and source errors.
6. Enable enforcement within the defined scope.
7. Monitor errors, freshness, and decision explainability.

During transition, resources lacking the attribute must be handled by explicit rules. Do not silently let them through just because backfill is incomplete.

### 13.3. Deprecated Attributes Also Need Governance

An attribute no longer appearing in the primary policy may still be used by legacy apps, jobs, or search filters.

Before stopping publication or switching sources, verify consumers and compatibility handling. Letting two sources emit conflicting values without designating an authoritative source can produce differing decisions across services.

## 14. Verification Scenarios During Implementation

The table below is a verification plan for the illustrative model, not a report of tests run against a real application.

| Scenario | Outcome to guarantee |
|---|---|
| Owner with edit grant edits draft in matching tenant | Valid operation is permitted |
| Owner lacks required grant | Does not automatically receive permission just for being owner |
| Has grant, but resource belongs to someone else | Follows owner condition or relationship allowed by policy |
| Client changes tenant in body | Does not alter current truth used for evaluation |
| Client self-claims owner in payload | Does not receive permission on resource from proposed value |
| Client sends PUBLIC classification for confidential data | Does not bypass authoritative classification source |
| Missing required classification or tenant | Does not automatically become public or unrestricted |
| Classification has new unsupported value | Does not slip through negative check branch |
| Empty audience set | Carries exact meaning of no group sharing per policy |
| Attribute source timeouts | Must not be interpreted as a convenient empty value |
| Resource's parent has mismatched tenant | Does not inherit attributes from an invalid container |
| Moving resource to another container | Check permissions and update effective attributes |
| Owner, state, or classification changes between check and write | Version coordination or consistency mechanism applied |
| Permission changes in source outside the record | Do not claim record version detects all changes |
| Duplicate ID between two tenants in cache | Do not use another tenant's snapshot |
| List API and totalCount | Do not leak data outside permitted set |
| Aggregated reports and result download points | Have attributes and protection mechanisms suited to actual data |
| Importing, copying, or restoring metadata | Does not create out-of-policy paths to edit security attributes |
| Client calls attribute diagnostic endpoint | Does not leak metadata beyond authorization |
| Adding attribute or changing value domain | Policies and consumers exhibit defined compatible behavior |

For denied operations, check both post-processing data and external side effects. Do not change owner, emit events, or create public files before returning an authorization error.

For permitted operations, check the exact resource, exact fields, and exact scope. A success response code does not prove the snapshot used by the policy was correct.

## 15. How to Design Attributes for a New Resource Type

When adding a resource such as an "exam," the implementation team can walk through these questions:

| Question | Result to clarify |
|---|---|
| What does the policy need to know about the exam? | Tenant, owner, state, protection level, and required relationships |
| Who attests each fact? | Authoritative service or workflow |
| Who may modify it? | Corresponding administrative or business permissions |
| What happens when missing? | Optional semantics or non-permit behavior |
| How stale can facts be? | Freshness contract per action |
| Are there parents or copies? | Inheritance rules, container moves, and derived data |
| Where are decisions enforced? | APIs, jobs, queries, downloadable files, and related paths |
| How is evidence explained? | Identifiers, versions, and appropriate observation info |

Resource attributes are valuable when they accurately describe real objects, are managed by authoritative sources, and are used with clear semantics in policies. An accurately written ABAC condition still cannot protect a resource if input facts can be substituted by the caller or have lost connection to the object being accessed.
