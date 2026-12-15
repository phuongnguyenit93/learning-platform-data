# ABAC

## 1. Which authorization requirements does ABAC address?

**ABAC — Attribute-Based Access Control** is an approach to access control using policies that evaluate attributes of the subject, resource, action, and context. A decision does not ask only what role a user holds, but also which resource that role applies to, in which tenant, at what time, and under what conditions.

For example, saying “instructors may view assessment records” lacks scope. A more complete specification might be:

> Active instructors may read assessment records only for courses to which they are currently assigned within the same tenant. Restricted records require sufficiently fresh strong authentication. The system must return only permitted fields and deny access if assignment or membership status cannot be confirmed.

This is an **authorization** requirement—deciding what a subject may do with a resource. Authentication provides identity and login evidence; successful login does not automatically grant permission to read all resources.

Within security requirements design, ABAC must be described well enough to:

- Link allow conditions to the risks being controlled.
- Define authoritative sources and trust windows for each attribute.
- Identify where decisions are evaluated and where they are enforced.
- Specify missing data, dependency failures, permission revocation, and concurrent update races.
- Derive acceptance criteria for both allowed and denied cases.

ABAC does not require using a specific product or policy language. An in-app library or a centralized decision service can both implement this model; its value lies in policy semantics and consistent enforcement.

## 2. Decision model and relationships with other approaches

A decision request can be expressed as:

~~~text
decision = evaluate(
    subject,
    action,
    resource,
    environment,
    policyVersion
)
~~~

| Input group | Example | Question to answer |
| --- | --- | --- |
| Subject | ID, membership status, roles, organization, authentication strength | Who is acting and what standing do they have? |
| Action | `assessment.read`, `grade.update`, `grade.publish`, `grade.export` | Exactly which operation is being requested? |
| Resource | Record ID, tenant, owner, course, state, sensitivity level | To which object does the permission apply? |
| Environment / context | Server time, session risk level, approved purpose | Do current conditions satisfy policy? |
| Policy | Rule version, combination mode, accompanying obligations | Which rules decide and what must happen after allow? |

An attribute has security meaning only if it has a defined data type, trusted source, and validity check. A JSON field named “role” or “tenantId” sent by the client does not automatically become a trusted attribute.

ABAC can combine with other models:

| Representation | Focus | How it coordinates with ABAC |
| --- | --- | --- |
| RBAC | Role-based permissions | Role can serve as an attribute alongside tenant, course, and state conditions |
| ACL | Per-object permission lists | Specific grant entries can serve as evidence for a rule |
| Ownership | Relationship between user and resource | Compare subject ID against trusted owner ID |
| Relationship-based access | Relationship graph such as course instructor | Use confirmed relationships as policy facts |

Never claim that more attributes automatically means safer. Adding an easily spoofed attribute or one lacking clear expiration can make decisions harder to verify. If a role already expresses an operation's requirement adequately, do not add purposeless context.

## 3. Sample scenario: assessment records in a learning platform

Consider a platform serving multiple training units. Each tenant has learners, instructors, and result approvers. An assessment record has attributes:

~~~yaml
assessment:
  id: assessment-demo-01
  tenantId: tenant-demo-a
  learnerId: learner-demo-01
  courseId: course-demo-01
  state: REVIEWED
  classification: RESTRICTED
  lastEditorId: instructor-demo-02
  version: 12
~~~

Values are solely for illustrating the data contract. Sensitivity levels in this scenario are INTERNAL and RESTRICTED, defined by enum; do not infer ordering from alphabetical string comparison.

Several risks to translate into requirements:

| Risk ID | Scenario | Impact | Required protection condition |
| --- | --- | --- | --- |
| R-AB-01 | Modifying resource or tenant ID in request | Reading another unit's data | Tenant binding across subject, permissions, and resource |
| R-AB-02 | Self-declaring roles or assignments | Gaining ungranted permissions | Attributes from authoritative sources |
| R-AB-03 | Using stale membership info after revocation | Continuing unauthorized access | Attribute lifetimes and bounded revocation latency |
| R-AB-04 | Using list, export endpoints, or nested fields | Leaking rows or unauthorized fields | Enforcement on result sets and per field |
| R-AB-05 | Changing record state after permission check | Writing to a resource no longer eligible | Bind decision to version and write operation |
| R-AB-06 | Using broad service permissions instead of user permissions | Service becomes unauthorized proxy | Control actor, delegator, and delegation scope |
| R-AB-07 | Decision engine fails yet app allows traffic through | Loss of access control | Never grant permission without a valid allow decision |
| R-AB-08 | Same person edits and self-publishes results | Bypassing business controls | Separation of duties at publication time |

The system chooses these illustrative business rules:

| Subject and action | Required conditions | Result scope |
| --- | --- | --- |
| Learner reads record | Active membership, same tenant, matching learner ID, record PUBLISHED | Only own score and public feedback |
| Instructor reads record | Active membership, same tenant, currently assigned to course | Fields for grading and review per policy |
| Instructor edits grade | Valid assignment conditions, record DRAFT | Only editable fields; cannot change tenant or owner |
| Approver publishes | Course approval permission, record REVIEWED, differs from `lastEditorId` | State transition per publishing flow |
| Report exporter | Dedicated export permission and still-valid scope approval | Only approved tenant, course, rows, and fields |
| Membership admin | Membership management permission | Does not automatically include permission to read assessment contents |

For RESTRICTED records, staff reading in this example requires strong authentication evidence no older than 15 minutes; publishing requires no older than 5 minutes. These are hypothetical thresholds for the scenario, not defaults for every system.

“Strong authentication” must map to methods and claims the system genuinely verifies. Do not check a client-declared boolean `mfa=true`.

## 4. Specifying attributes as a security data contract

### 4.1. Every attribute needs an owner

An attribute catalog should state type, source, who may modify it, scope, and expiration. Example:

| Attribute | Authoritative source | Type and meaning | Trust rules |
| --- | --- | --- | --- |
| `subject.id` | Verified identity system | Stable ID of the subject | Never replace with arbitrary ID in request |
| `subject.membership` | Tenant membership ledger | Tenant, status, version | Tenant permissions checked against active record |
| `subject.courseAssignments` | Course assignment ledger | Time-bounded relationship set | Do not infer merely from role name “instructor” |
| `authentication.strength` | Verified authentication result | Defined level/method | Check issuer, audience, and claim semantics |
| `authentication.authenticatedAt` | Relevant auth event | UTC timestamp | Do not substitute token refresh time or page open time |
| `resource.tenantId` | Resource-owning data store | Tenant ID | Do not take resource tenant from body to decide |
| `resource.state`, `version` | Business record | Enum and version number | Used in both permission checks and write conditions |
| `delegation.scope` | Approval store or valid delegation evidence | Delegator, actor, action, resource, expiry | Must bind to exact purpose and recipient |
| `environment.now` | Controlled server clock | UTC time | Never use client-provided time to extend permissions |

If attributes pass through tokens or signed messages, signatures are only part of verification. Check issuer, audience, expiration, scope, and claim mapping. A cryptographically valid token can still contain stale permissions or be intended for another service.

Resource identifiers in the request can be used to locate the object. Decision-making attributes must come from the real object or trusted evidence bound to that object. Never let clients overwrite them using the same field names.

### 4.2. Missing, mistyped, and unknown attributes

Policies must distinguish:

- Attribute exists and its value fails the condition.
- Attribute is absent.
- Attribute source is unreachable.
- Wrong data type, unknown enum, or invalid timestamp.
- Data is present yet too stale for the requested action.

For example, a missing `classification` must not default to INTERNAL. A failed timestamp parse must not turn into “just authenticated.” An unloadable assignment list must not be interpreted as every course being permitted.

If an attribute is a mandatory condition of the evaluated permission, lacking a trusted value must deny permission. Outcome may be represented as indeterminate or deny per contract; what matters is the enforcement point never interprets errors as allow.

For timestamps, specify boundary rules. In the example, evidence is fresh when age is non-negative and not greater than the chosen threshold. Future timestamps outside allowed clock skew must be treated as invalid data, never producing negative authentication age that gets accepted.

## 5. Writing policies with unambiguous semantics

### 5.1. Never infer permission from a single attribute

Example read rule for instructors, written in pseudocode:

~~~text
permit assessment.read when:
    subject.active == true
    and membership.active == true
    and membership.tenantId == resource.tenantId
    and subject.hasRole("INSTRUCTOR", resource.tenantId)
    and assignedToCourse(subject.id, resource.courseId) == true
    and resource.classification is a known value
    and (
        resource.classification == INTERNAL
        or (
            resource.classification == RESTRICTED
            and authentication.strength satisfies STAFF_STRONG
            and 0 <= authentication.ageSeconds <= 900
        )
    )
~~~

This is only one allow rule, not the entire policy. Attributes `active`, `role`, `membership`, and assignments must obey the source catalog above. `if`/`and`/`or` structures must be tested so one branch never drops tenant or state conditions.

For publishing, add conditions:

~~~text
permit grade.publish when:
    commonTenantAndMembershipConditions
    and canApproveCourse(subject.id, resource.courseId)
    and resource.state == REVIEWED
    and subject.id != resource.lastEditorId
    and authentication.strength satisfies PUBLISH_STRONG
    and 0 <= authentication.ageSeconds <= 300
~~~

Comparing against `lastEditorId` must use the person who genuinely edited most recently per business data. When a service edits on a user's behalf, store both actor and accountable business user so separation of duties is not accidentally bypassed.

### 5.2. Specifying how multiple rules combine

A policy engine can produce outcomes:

| Outcome | Meaning |
| --- | --- |
| Permit | Matching allow rule with sufficient facts |
| Deny | Applicable forbid rule |
| NotApplicable | Rule does not apply to this request |
| Indeterminate | Cannot decide due to error, missing facts, or invalid expression |

The sample system selects this combination behavior for applicable policy sets:

1. If any Deny exists, final outcome is Deny.
2. If no Deny exists but Indeterminate exists, do not allow; return Indeterminate to the enforcement point.
3. If neither of the above exists and at least one Permit exists, outcome is Permit.
4. Only NotApplicable or no allow rule leads to final outcome Deny.

If it cannot be determined which policy set applies, the outcome must also not be Permit. Deny-by-default prevents an unconfigured new action from automatically opening permissions.

Other combination modes may be valid in other designs. However, precedence, scope, and error handling must be explicitly described rather than left for each library or team to choose. Never use arbitrary file ordering as an implicit precedence mechanism.

### 5.3. Permit may carry mandatory obligations

A decision may require:

~~~yaml
decision:
  result: Permit
  policyVersion: abac-demo-v3
  obligations:
    - type: FIELD_PROJECTION
      fields:
        - score
        - publicFeedback
    - type: SECURITY_AUDIT
      event: ASSESSMENT_READ
~~~

The enforcement point must understand and fulfill mandatory obligations before releasing data or completing the corresponding action. If it does not support FIELD_PROJECTION, it must not return the full object as a “temporary workaround.”

Receiving Permit does not end security responsibilities. Output data, audit obligations, and update conditions must still obey the decision contract.

## 6. Identifying decision point and enforcement point

Four architectural roles are commonly used when describing ABAC:

| Role | Responsibility |
| --- | --- |
| PAP — Policy Administration Point | Author, approve, version, and publish policies |
| PIP — Policy Information Point | Supply attributes or info needed for evaluation |
| PDP — Policy Decision Point | Evaluate policies over the fact set |
| PEP — Policy Enforcement Point | Block or allow operations and carry out obligations |

These roles do not have to be four separate services. Whether deployed in-process or over the network, requirements must specify who owns each responsibility.

~~~mermaid
flowchart LR
    C["Client"] --> S["API / business logic with PEP"]
    S -->|"Subject, action, resource reference"| D["PDP"]
    D --> I["PIP: membership, assignment, context"]
    D --> P["Published policy from PAP"]
    S --> R["Resource store with tenant and version"]
    D -->|"Decision and obligations"| S
    S --> O["Filtered result / conditional action"]
    S --> A["Data-minimized audit"]
~~~

PEP must sit wherever data is actually returned or side effects occur, including APIs, message handlers, and background tasks. Hiding UI buttons only improves UX; users can still call APIs directly.

In a service architecture, state whether decisions from callers are trusted or re-evaluated. If passing decision evidence, bind it to exact subject, actor, action, resource, version, expiration, and recipient. Never accept an `authorized=true` header sent by the client or an unauthorized service.

PEP must bound how long it waits for PDP. In the sample scenario, timeout or invalid outcome halts the operation and returns an appropriate service error; never fail over to default allow. Specific timeout choices must align with product performance and availability goals.

## 7. Enforcing on rows, fields, and aggregate operations

### 7.1. Permission to read one record differs from reading a list

A list endpoint can return data belonging to many subjects. Requiring “check permissions on the first ID” does not cover remaining rows.

In the sample scenario, learner lists must restrict by tenant, learner ID, and PUBLISHED status, then project only permitted fields. Pagination, record totals, charts, and search results must also be calculated over the permitted scope. Never let counts or facets expose records whose rows were hidden.

Filter conditions can be pushed into queries or evaluated per object in a finite set. Prove that the returned row set is never broader than policy. If a policy translator does not support an expression, deny or use a proven-equivalent path; never silently drop hard-to-translate conditions.

Reading broad data and filtering later can still leak via caches, debug logs, or telemetry. Designs should minimize data crossing unnecessary boundaries and control internal pipelines.

### 7.2. Per-field read and write are distinct permissions

Record read permission does not imply reading `internalReview` or learner contact details. Score editing permission does not include editing `tenantId`, `learnerId`, `courseId`, or publication status.

Writable field lists must be enforced server-side. If clients send extra sensitive fields, reject or handle per published API contract; never bind the whole body onto storage entities hoping object-level policy suffices.

Nested fields, GraphQL resolvers, and linked resources need equal care. Permission on a record does not automatically grant permission on every object referenced from it.

### 7.3. Exports and batch operations need separate contracts

In the example, `grade.export` is a distinct action with scope and purpose approvals from trusted sources. A client-sent `purpose` parameter is merely a request hint; it does not prove approval.

Export requirements must specify:

- Approved tenant, courses, rows, and fields in scope.
- Handling when part of the data is unauthorized.
- Evaluation timing at job creation, job execution, and result download.
- File retention period and mechanisms preventing others from downloading by sharing IDs.
- Behavior when permissions are revoked before the job finishes.

The sample scenario chooses to reject an entire bulk write command if any element is unauthorized; no partial unintended writes. Exports generate data only within permitted scope and must check download permissions at download time.

A presigned link can continue granting download capability until expiration. If it does not support re-checking and revocation within committed bounds, pick another download mechanism or transparently adjust requirements. Never claim permissions are revoked while the file stays public or links remain usable.

## 8. Caching, freshness, and permission revocation

### 8.1. Distinguishing attribute cache from decision cache

Attribute caches store facts like membership or assignments. Decision caches store outcomes for a combination of subject, action, resource, and context. The two can have different lifetimes, yet combined behavior must meet revocation requirements.

The sample system sets the target: after membership or assignment revocation commits at the authoritative source, no new decisions relying on that permission are allowed after at most 60 seconds. The 60-second mark is an illustrative requirement that must be proven architecturally; setting a 60s TTL on one layer alone is insufficient.

If multi-tier caches reset age when copying stale data, effective age can exceed limits. Facts must retain observation time, effective time, or source version; copying from cache must never turn stale data into fresh data.

### 8.2. Cache keys and lifetimes must cover all dependencies

A cache keyed only by subject ID and resource ID can return wrong permissions across read vs. export actions, across tenants, or across different delegated actors.

Cache keys or validation checks must cover decision-affecting facts, such as:

- Subject, realm, and tenant under evaluation.
- Actor and delegation scope if present.
- Specific action, resource, and relevant version.
- Policy version and security attribute versions.
- Authentication level, auth timestamp, and active context.

If a dynamic dependency cannot be represented safely in cache, do not cache that decision. Never choose shorter keys merely to raise cache hit rates.

Result expiration must be no later than the earliest constraint:

~~~text
decision.validUntil <= min(
    lifetime of attributes used in decision,
    delegation evidence expiry,
    authentication freshness expiry,
    environment condition time bounds,
    policy-defined cache lifetime
)
~~~

For example, auth evidence nearing its 5-minute threshold must not yield a publish decision living another 5 minutes from evaluation time. Retain the original timestamp.

### 8.3. Revocation with realistic scope

Revoking permissions can prevent new reads, yet cannot retrieve content already downloaded. For streams, jobs, and export files, define subsequent check points, cancellation methods, and potentially already-released data portions.

Do not rely on cache invalidation notifications as the sole guarantee if notifications can be dropped. Staleness bounds or sufficient sync mechanisms are needed to uphold commitments. When trusted state cannot be confirmed for sensitive actions, stop granting access per chosen failure contract.

## 9. Preventing gaps between check and operation execution

**TOCTOU — time of check to time of use** is the gap between checking conditions and using the result. For example, an instructor is permitted to edit a DRAFT record at version 12; before writing, someone transitions the record to PUBLISHED at version 13.

If the app updates solely by ID without checking version, the evaluated permission no longer binds to the state being used. One way to express the write condition:

~~~sql
UPDATE assessment
SET score = :newScore,
    last_editor_id = :actorId,
    version = version + 1
WHERE id = :resourceId
  AND tenant_id = :authorizedTenant
  AND state = 'DRAFT'
  AND version = :authorizedVersion;
~~~

This is an example data condition, not a replacement for the PDP or full business transaction. If zero rows update, never retry by dropping tenant, state, or version; re-read and re-evaluate or return a conflict per contract.

Conditions tied to the same data store can be guaranteed via transactions, locks, or suitable version checks. For attributes held in other services, define consistency models and acceptable latency; do not assume one local transaction closes every race window.

In the example, external permission revocation latency still respects the published 60-second limit. If an action demands immediate revocation at commit, design matching coordination with evidence rather than merely changing wording to “re-check.”

For publishing results, rules differing from `lastEditorId` and `state == REVIEWED` must be verified against committed state. Swapping accountable persons in requests or using service accounts must not defeat separation of duties.

## 10. Delegation and distinguishing users from services

When a service acts on behalf of a user, at least two identities may exist:

| Identity | Meaning |
| --- | --- |
| Business subject | Person whose access rights are being evaluated |
| Executing actor | Service or person executing the request |
| Delegator, if distinct from subject | Party that granted an act-on-behalf scope |

Clarify when the system uses service permissions, when it uses delegation scope, and when both conditions are required. In exporting on behalf of a learner, the worker's technical permission to read the data store does not automatically allow exporting all records.

A safe contract for on-behalf-of tasks can require the actor to be permitted for that task type, valid delegation evidence, action and resource within granted scope, and applicable business conditions still satisfied. Delegation must not expand scope simply because the worker holds a broad database account.

Background jobs should store references to subject, actor, tenant, scope, and approval source; do not store user passwords or long-lived tokens to “retain permissions.” When running delayed, re-evaluate under policies for runtime.

If emergency access exists, create a dedicated exception policy: authorized activators, verifiable justification, duration, scope, auditing, and post-event review. Never add an unmanaged “if `admin=true` skip all checks” bypass.

## 11. Policy governance, audit, and failure behavior

### 11.1. Policies are lifecycle components

Anyone editing policies can alter permissions for many users. Require dedicated policy admin permissions, change history, risk-proportional approvals, and rollback capability.

Policies need ID, version, action/resource scope, attribute schema version, and effective timestamp. Requests must never accidentally evaluate half old rules and half new rules mid-update.

Before release, verify syntax, attribute types, and key allow/deny vectors. Shadow evaluation of candidate policies can compare outcomes; candidate policies must not grant real permissions while in test mode.

On rollback, address both caches and attribute schemas. Reverting policy files while keeping Permit caches from the rolled-back version does not produce consistent state.

### 11.2. Auditing sufficient to explain without exposing data

A decision event can include:

~~~json
{
  "eventType": "AUTHORIZATION_DECISION",
  "requestId": "server-demo-request",
  "subjectRef": "subject-demo",
  "actorRef": "service-demo",
  "tenantRef": "tenant-demo-a",
  "action": "grade.publish",
  "resourceRef": "assessment-demo-01",
  "resourceVersion": 12,
  "policyVersion": "abac-demo-v3",
  "decision": "Deny",
  "reasonCode": "SEPARATION_OF_DUTIES"
}
~~~

Examples use dummy data. Internal reason codes help investigation, yet need not be returned verbatim to clients. Never log full records, scores, feedback, tokens, or entire attribute sets just to explain one decision.

Specify which data to keep to reproduce decisions: policy version, fact versions, or references to protected snapshots. Keeping only policy version without knowing attribute values then may not explain enough.

If auditing is a mandatory obligation, specify when it counts as complete. The sample scenario requires events to be written durably or placed into an accepted durable outbox before releasing sensitive data or committing related side effects. If the obligation cannot be fulfilled, stop returning data. Do not require waiting for centralized analytics ingestion if the contract permits an outbox.

### 11.3. Categorizing errors while preserving default non-grant

| Situation | Required behavior |
| --- | --- |
| No policy for new action | Deny |
| Mandatory attribute missing, mistyped, or too stale | Do not grant permission; log appropriate internal error code |
| PDP timeout or invalid structure | Halt operation; do not fall back to default Permit |
| Field-filtering obligation unsupported | Do not return full object |
| Resource version changed before write | Re-evaluate or return conflict; do not drop condition |
| Cache cannot confirm valid version/permissions | Do not use stale data outside contract |
| Mandatory audit cannot be persisted durably | Do not complete the obligation-protected operation |

Policy denials and system errors can use different response codes per API contract. Still, public responses must not disclose resource data to explain why callers are barred from viewing. Choosing `403` or hiding existence via `404` for certain resources is acceptable if applied consistently across lists, details, and related routes.

## 12. Writing ABAC requirements and tracing to test criteria

A complete sample requirement:

| Field | Content |
| --- | --- |
| ID | SR-ABAC-02 |
| Goal | Prevent access to records outside granted tenant |
| Risks | R-AB-01, R-AB-02 |
| Scope | Reading, searching, writing, exporting, and downloading assessment records |
| Obligation | Allow only when resource tenant matches subject's active tenant scope; conditions from trusted sources |
| Enforcement point | PEP at APIs and jobs; data conditions at query or update site |
| Failure behavior | Cannot confirm tenant or membership means no permission granted |
| Evidence | Cases modifying IDs, tenants, aliases, background tasks, list queries, and caches |
| Owners | Business team defines scope; IAM team implements; data team ensures query conditions |
| Limits | Does not revoke data copies already validly downloaded by users |
| Exceptions | Have scope, accountable owner, expiry, and approved compensating controls |

A requirements set for the scenario can be organized as:

| ID | Key obligation | Risks and evidence |
| --- | --- | --- |
| SR-ABAC-01 | Decision inputs bind right subject, actor, action, and resource | Anti-spoofing identity/action; test modified requests |
| SR-ABAC-02 | Tenant isolation across all access paths | R-AB-01; cross-tenant and aggregate data tests |
| SR-ABAC-03 | Attribute sources, types, validity, and freshness under contract | R-AB-02, R-AB-03; spoofing, null, unknown enum, stale data |
| SR-ABAC-04 | Combination semantics and deny-by-default locked down | R-AB-07; Permit/Deny/Indeterminate/NotApplicable |
| SR-ABAC-05 | All side-effect paths have PEP and enforce obligations | R-AB-04, R-AB-07; direct APIs, jobs, resolvers |
| SR-ABAC-06 | Scoped permissions across rows, fields, bulk, and exports | R-AB-04; count, projection, mass assignment, file downloads |
| SR-ABAC-07 | Caches and revocation keep the scenario's 60-second limit | R-AB-03; multi-tier caches, dropped events, old tokens |
| SR-ABAC-08 | Write decisions bind to execution state and version | R-AB-05; update races and commit conditions |
| SR-ABAC-09 | Delegation scope not widened by actor | R-AB-06; workers and delayed jobs |
| SR-ABAC-10 | Policy publishing, testing, and rollback governed | R-AB-07; versions, caches, and schemas |
| SR-ABAC-11 | Auditing can explain decisions and minimizes data | Incident investigation; audit failures and logged-field checks |
| SR-ABAC-12 | Separation of duties and auth freshness enforced | R-AB-08; editor self-publishing and expired evidence |

Each ID must connect to actual design and evidence. These IDs illustrate specification structure, not a mandatory default set for every module or product.

## 13. Acceptance plan: proving permissions hold even under failure

The cases below are the scenario's test plan, not executed results.

| Case | Operation | Expected outcome |
| --- | --- | --- |
| AT-AB-01 | Learner reads own PUBLISHED record | Receives only permitted fields |
| AT-AB-02 | Swap learner ID or resource ID to another person | Receives no unauthorized records, fields, or counts |
| AT-AB-03 | Keep valid role yet modify tenant in URL/body/header | Does not bypass tenant isolation |
| AT-AB-04 | Instructor in same tenant lacking course assignment | Denied despite INSTRUCTOR role |
| AT-AB-05 | Self-send role, membership, classification, or mfa in body | Attributes not used instead of authoritative sources |
| AT-AB-06 | Missing classification, unknown enum, or failed assignment load | Does not default to lower sensitivity or broad assignment |
| AT-AB-07 | One Permit competes with Deny or Indeterminate | Outcome matches chosen combination semantics |
| AT-AB-08 | Call action lacking policy declaration | Denied by default |
| AT-AB-09 | Call direct APIs, nested resolvers, and job routes | Enforcement points still protect data and side effects |
| AT-AB-10 | Try writing extra `tenantId` or `learnerId` alongside `score` | Cannot alter out-of-permission fields |
| AT-AB-11 | Search, paginate, and fetch totals | Reflects only permitted dataset |
| AT-AB-12 | Filter translator does not support a policy condition | Does not return broader dataset by dropping the condition |
| AT-AB-13 | Reuse cache for different action, tenant, or actor | Does not reuse Permit out of scope |
| AT-AB-14 | Revoke membership while caches are warm and drop invalidation events | After at most 60s, no new decisions use stale permissions |
| AT-AB-15 | Auth evidence right at 300s mark and just past it during publish | Matches defined time boundary; not extended via refresh token |
| AT-AB-16 | Transition record from DRAFT to another state between check and write | Does not write under old decision; version/state conditions hold |
| AT-AB-17 | Recent editor self-publishes, including via worker | Cannot bypass separation of duties via service actor |
| AT-AB-18 | Revoke permissions after creating export yet before running or downloading | Handled per checkpoint and flow's revocation commitment |
| AT-AB-19 | PDP timeout, lost attribute source, or projection obligation failure | Returns no data or creates no contract-violating side effects |
| AT-AB-20 | Mandatory audit lacks durable write location | Does not complete obligation-protected operation |
| AT-AB-21 | Publish new policy amid active requests and old caches | Each decision uses one valid version without mixing semantics |
| AT-AB-22 | Roll back policy while tokens/attribute schemas differ in version | Does not use old Permit or incompatible facts |

Positive cases are also needed to prove policies do not accidentally block all users. For partial reads, verify exact absent fields and non-occurring side effects; checking HTTP codes alone is insufficient.

For revocation tests, measure from source commit timestamp to the last new decision still using old permissions across all relevant access points. For TOCTOU, control ordering of two transactions to prove race windows are handled rather than running only sequentially.

## 14. Maintaining ABAC across the development lifecycle

During analysis, business owners identify who may do what with which resources and the impact of mis-grants. During design, teams translate conditions into sourced attributes, clear policy semantics, and explicit enforcement points.

During implementation, attribute schemas, actions, and obligations need versioning. During acceptance, link each risk to test cases and observed data. In operations, monitor PDP/PIP error rates, indeterminate outcomes, revocation latency, anomalous denials, and impacts on legitimate users.

Changes requiring re-evaluation include adding tenants, adding actions, moving membership storage, opening export paths, changing token versions, adding caches, or letting services act on behalf of users. A new attribute keeping an old name with different meaning is also a security contract change.

ABAC is useful when policies express contextual permissions while remaining explainable and verifiable. Complete requirements connect protection goals to trusted attributes, unambiguous rules, enforcement points, revocation latency, and evidence proving data stays within granted boundaries.
