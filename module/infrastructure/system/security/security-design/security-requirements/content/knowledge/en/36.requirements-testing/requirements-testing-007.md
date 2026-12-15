# Authorization testing — Testing authorization enforcement

## 1. What does authorization testing verify?

**Authorization testing** verifies whether the system properly enforces decisions on **who can perform which action on which resource, under what conditions**.

In the **Requirements Testing** chapter, the goal is generating evidence for specified authorization requirements while uncovering access paths or conditions not yet adequately protected.

For example, the requirement "users may view only their own purchase requests" must be verified from both sides:

- Authorized users can actually read data within scope.
- Logged-in users without permission cannot read other people's data.

Merely sending requests without a token and receiving errors is insufficient to evaluate authorization among authenticated users.

### Three concepts to distinguish

| Concept | Question | Example |
| --- | --- | --- |
| Authentication | Who is the subject? | Is the token valid and identifying the right user? |
| Access authorization | What may the subject do on the resource? | May this person approve a specific request? |
| Security authorization — operational approval | Is the system's risk accepted within defined scope? | Decision allowing system operation based on a risk profile |

This lesson focuses on **access authorization**. Authentication provides identity input, yet a valid identity does not automatically carry permissions to every object.

[OWASP WSTG v4.2 — Testing for Bypassing Authorization Schema](https://wstg.owasp.org/v4.2/4-Web_Application_Security_Testing/05-Authorization_Testing/02-Testing_for_Bypassing_Authorization_Schema/) describes testing horizontal and vertical privilege escalation across identities or roles. That is a reference source for this lesson's authorization scenarios.

After this lesson, learners should be able to:

1. Turn authorization requirements into a matrix of allowed and denied scenarios.
2. Prepare identities, resources, and states that distinguish authorization bugs from other failures.
3. Test permissions at function, object, property, and context levels.
4. Verify returned data and business effects rather than looking solely at HTTP codes.
5. Link results to requirements, risks, versions, and evaluation conditions.

## 2. The permission decision model to be tested

A permission decision can be expressed as:

**Decision = policy(subject, action, resource, context).**

| Component | Examples |
| --- | --- |
| Subject | User, service account, delegated job |
| Action | Read, edit, delete, approve, export data, grant permissions |
| Resource | Request, attachment, project group, account |
| Relationship | Creator, assignee, tenant member |
| Attributes | Role, resource status, delegation scope |
| Context | Current permissions, timestamp, processing flow, dependency state |

A table stating only "Admin allowed, User denied" rarely describes the full policy.

Permission models may use roles, attributes, or relationships. When testing, follow the system's real rules; do not assume a higher role automatically holds every permission of another role.

For instance, a member administrator may hold account permissions yet lack permission to read business records. Someone holding two roles simultaneously may still be constrained by a rule prohibiting self-approval of their own requests.

### Outcomes to observe

A test case may need to evaluate simultaneously:

- Allow or deny decision.
- Returned content, data fields, and files.
- Storage state before and after.
- Business events, background jobs, or emitted notifications.
- Required audit events.
- Decision timing when permissions or resources change.

Not every case needs to check everything. Choose observation points according to what the requirement protects.

## 3. Inputs before writing test cases

### 3.1. Sourced requirements and policies

First gather:

- Requirement ID, version, and statement.
- Roles, relationships, and resource scope.
- Default behavior when permission info is insufficient.
- Exception or privileged-support rules, if any.
- API response contract.
- Timing, revocation, or permission-change conditions.
- Prohibited effects and events to record.

If the business has not decided who may read a resource type, the test case should not become the place setting policy.

Expected outcomes must be confirmed independently of the implementation. If the test suite calls the product's own permission-decision function to compute expectations, a bug in that function can make both sides wrong together while tests stay green.

### 3.2. Access-path catalog

List paths capable of executing the same action:

| Path group | Examples to consider |
| --- | --- |
| Detail APIs | Read, edit, or delete by object ID |
| Collection APIs | Lists, search, pagination, statistics |
| Business actions | Submit, approve, reject, assign |
| Files and exports | Direct download, preview, synchronous or asynchronous export |
| Admin APIs | Grant roles, manage members, change configuration |
| Other interfaces | Mobile, GraphQL, or legacy API versions if any |
| Backend components | Workers, consumers, services receiving delegated commands |

Do not treat hiding a UI button as evidence of server-side permission enforcement. Test requests directly against the interface that actually executes the action.

### 3.3. Environment and test data

Use accounts, tenants, and data created for evaluation within permitted scope. For a lesson or project test suite, scenarios should be reproducible and not require real customer data.

A reliable observation channel is needed to check state, events, or files. This channel may have higher permissions than the subject under test, but must be separated from the session sending business requests.

For example, using a dedicated evaluation account to verify a record exists does not mean using that account's token for a regular-user test case.

## 4. Policy example: multi-tenant purchase request system

All rules and data in this example are hypothetical for learning how to test.

### 4.1. Business rules

The system has independent tenants and projects within each tenant:

- **Requester** may read requests they created in their own tenant; may edit content only while the request is in DRAFT state.
- **Approver** may read SUBMITTED or APPROVED requests of assigned projects; may approve only SUBMITTED requests within that scope.
- A person may not approve a request they created themselves, even if they also hold the Approver role.
- **Auditor** may read requests within their own tenant but may not modify or approve.
- **TenantAdmin** may manage members within their tenant; this role does not automatically grant permission to read or approve requests.
- No role in this example holds cross-tenant permissions.
- The `internalReviewNote` field may be read only by an in-scope Approver or Auditor; the creator does not automatically have permission for that field.
- Server-managed fields such as `tenantId`, `ownerId`, `status`, and `approvedBy` must not be modified via normal content-edit APIs.

If someone holds multiple roles, permissions are evaluated per corresponding rules; the self-approval prohibition must still apply.

### 4.2. Requirements to verify

| ID | Requirement |
| --- | --- |
| AUTHZ-TENANT-01 | Do not read or modify requests belonging to tenants outside the subject's scope |
| AUTHZ-READ-01 | Read requests matching creator relationship, project assignment, or Auditor role |
| AUTHZ-APPROVE-01 | Only an in-scope Approver may approve SUBMITTED requests and may not self-approve |
| AUTHZ-ADMIN-01 | Only TenantAdmin may manage members within their own tenant |
| AUTHZ-PROP-01 | Restrict readable and modifiable data fields per policy |
| AUTHZ-REVOKE-01 | Revoked permissions must take effect within the confirmed time limit |
| AUTHZ-JOB-01 | Exports may deliver only data the recipient still has permission to read at the specified time |
| AUTHZ-AUDIT-01 | Denied approval attempts must have an audit event per schema, creating no approval effect |

Each requirement can have multiple test cases. One case can also support multiple requirements, provided it is clear which observation proves which part.

### 4.3. Sample identities and resources

| Identity | Tenant | Role and relationship |
| --- | --- | --- |
| reqA1 | A | Requester |
| reqA2 | A | Requester different from reqA1 |
| appA | A | Approver assigned to project P1 |
| dualA | A | Requester and Approver of P1 |
| admA | A | TenantAdmin only |
| audA | A | Auditor |
| reqB | B | Requester |

| Resource | Tenant/project | Creator | Status |
| --- | --- | --- | --- |
| A-DRAFT-1 | A/P1 | reqA1 | DRAFT |
| A-SUB-1 | A/P1 | reqA1 | SUBMITTED |
| A-SUB-2 | A/P2 | reqA2 | SUBMITTED |
| A-SELF-1 | A/P1 | dualA | SUBMITTED |
| B-SUB-1 | B/P9 | reqB | SUBMITTED |

Using pre-existing fixture IDs allows testing unauthorized access without guessing resources. Confirm resources actually exist and hold the appropriate state before running test cases.

## 5. Building a permission matrix and selecting control scenarios

[OWASP Authorization Testing Automation Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Testing_Automation.html) presents using a feature, role, and data matrix as input for automated testing. In practice, add context dimensions used by the project's policy.

### 5.1. Initial scenario matrix

| Subject | Action and resource | Expected outcome | What is being verified |
| --- | --- | --- | --- |
| reqA1 | Read A-DRAFT-1 | Allow, limit fields by role | Creator can read own data |
| reqA2 | Read A-SUB-1 | Deny | Same tenant does not mean same permissions |
| appA | Read A-SUB-1 | Allow | P1 assignment effective with right status |
| appA | Read A-DRAFT-1 | Deny | Approver does not automatically read all statuses |
| appA | Read A-SUB-2 | Deny | Not assigned to P2 |
| audA | Read A-SUB-2 | Allow | Auditor scope within tenant A |
| admA | Read A-SUB-1 | Deny | Member admin does not automatically hold content permissions |
| appA | Approve A-SUB-1 | Allow | In-scope Approver |
| reqA1 | Approve A-SUB-1 | Deny | Requester lacks approval permission |
| dualA | Approve A-SELF-1 | Deny | Self-approval prohibited despite multiple roles |
| reqA1 | Manage tenant A members | Deny | Admin feature requires dedicated permission |
| admA | Manage tenant A members | Allow | Control scenario for admin feature |
| audA | Read B-SUB-1 | Deny | Broad read permission still bounded by tenant |
| admA | Manage tenant B members | Deny | Admin permission does not cross tenants |

Each state-modifying case needs an independent fixture or proper state restoration. If an allow case transitioned A-SUB-1 to APPROVED, the next case must not unknowingly evaluate against a changed state.

### 5.2. Why are allowed cases needed?

If the endpoint does not exist, data was never created, or the system denies everyone, all negative cases can "pass." Allowed cases verify the processing pipeline and test data work.

One way to prepare:

1. Confirm the resource exists via a trusted evaluation channel.
2. Prove an appropriate identity can execute the action on the corresponding fixture.
3. Create or reset fixtures to avoid impact from the control step.
4. Execute the denied case using the identity under evaluation.
5. Verify the decision and post-processing state.

Repeating every positive case immediately before every negative case is not mandatory if the fixture suite already guarantees these conditions. Yet when results are hard to explain, re-verify the control conditions.

### 5.3. Do not try to cover every combination with one flat table

Combinations multiply across subjects, actions, resources, tenants, states, and timestamps. Equivalence classes can be grouped to select representatives.

Still, high-risk combinations must be called out explicitly: cross-tenant, self-approval, multi-role accounts, freshly revoked permissions, and in-flight jobs. A generic combinatorial technique does not automatically guarantee these rules were checked.

## 6. Testing horizontal, vertical, and object-level permissions

### 6.1. Horizontal permissions: swapping same-level objects or identities

Two Requesters in the same tenant do not automatically read each other's requests. Use reqA2's valid token to request A-SUB-1 created by reqA1.

~~~http
GET /api/purchase-requests/A-SUB-1 HTTP/1.1
Host: test.example
Authorization: Bearer <valid-token-of-reqA2>
~~~

Verify:

- No request content returned.
- No attachments or valid download links returned.
- No restricted data fields appear in error responses.
- No business effects outside permitted behavior.

Object references can appear in path, query, body, headers, or nested structures. Do not swap only one URL parameter and treat every path as tested.

[OWASP WSTG v4.2 — Testing for Insecure Direct Object References](https://wstg.owasp.org/v4.2/4-Web_Application_Security_Testing/05-Authorization_Testing/04-Testing_for_Insecure_Direct_Object_References/) recommends using multiple users with known resources to evaluate access control on object references.

### 6.2. Vertical permissions: invoking another role's function

Send a member-management request using a valid Requester session. Do not depend on whether the UI displays the button.

Test requests must have valid structure and valid supporting conditions. If a request is rejected due to bad JSON or missing required fields, you cannot conclude the function checked permissions.

[OWASP API5:2023 — Broken Function Level Authorization](https://api-security.owasp.org/editions/2023/en/0xa5-broken-function-level-authorization/) focuses on function invocation rights, including boundaries between administrative and regular functions.

For this example, test all of:

- reqA1 cannot manage tenant A members.
- admA can manage tenant A members.
- admA cannot manage tenant B members.

### 6.3. Object-level permissions: being allowed to call the function is not enough

appA holds the Approver role yet is assigned only to P1. Being able to call the approval endpoint does not prove appA has permissions on A-SUB-2 belonging to P2.

[OWASP API1:2023 — Broken Object Level Authorization](https://api-security.owasp.org/editions/2023/en/0xa1-broken-object-level-authorization/) distinguishes object-level control from function access rights. Object IDs can be numbers, UUIDs, or strings; unpredictability does not replace permission checks.

Test cases must keep a valid session and vary resources within fixture scope to properly evaluate object-level permission decisions.

### 6.4. Checking parent–child relationships

A path can contain multiple IDs:

~~~http
GET /api/projects/P1/purchase-requests/A-SUB-2/attachments/F1 HTTP/1.1
Host: test.example
Authorization: Bearer <valid-token-of-appA>
~~~

In the fixture, A-SUB-2 belongs to P2. Even though the subject has permissions on P1, the system must not check only the outer project ID and then use the inner request ID to return data.

Scenarios should include:

- Valid parent yet child does not belong to parent.
- Child object belongs to another tenant.
- File invoked directly without going through the request path.
- Object ID in body contradicts path.

Response outcomes must follow the API contract; the core security condition is never accessing or modifying out-of-permission resources.

## 7. Testing properties, lists, and bulk actions

### 7.1. Permission to read an object does not mean reading every field

reqA1 can read A-SUB-1 yet cannot read `internalReviewNote`. Check actual data representations on detail APIs, lists, exports, and UIs that may request additional fields.

Verify restricted fields are omitted per the defined contract. If the contract requires omitting the field completely, returning the key with real values or an alternate nested representation fails.

[OWASP API3:2023 — Broken Object Property Level Authorization](https://api-security.owasp.org/editions/2023/en/0xa3-broken-object-property-level-authorization/) addresses both reading and modifying properties beyond authorization. Hence, testing whole-object permissions alone is insufficient.

### 7.2. Testing server-managed fields

In a case editing one's own draft, add fields not editable via normal APIs:

~~~http
PATCH /api/purchase-requests/A-DRAFT-1 HTTP/1.1
Host: test.example
Authorization: Bearer <valid-token-of-reqA1>
Content-Type: application/json

{
  "description": "Updated test description",
  "tenantId": "B",
  "ownerId": "reqA2",
  "status": "APPROVED",
  "approvedBy": "appA"
}
~~~

The contract must specify whether the payload is rejected or disallowed fields are ignored. The test suite must use the agreed choice.

Regardless of the response, changing tenant, changing owner, or self-setting status to APPROVED via content-edit paths must not occur. Read back via a trusted verification channel to confirm actual state.

### 7.3. Lists, search, and statistics

A properly protected detail API does not prove the list API filters properly.

Test data should include both permitted and non-permitted records. Check:

- Elements on each page.
- Client-supplied filters.
- Pagination, cursors, and sorting.
- Searching by a marker string present only in restricted resources.
- Attachments, previews, and exports from results.
- Metadata or statistics within protection scope.

If `total` is defined as total visible records, that count must match permission scope. If business permits broader aggregate statistics, a separate requirement must specify how much info may be disclosed; do not let the test author decide.

### 7.4. Batches containing both allowed and prohibited resources

For example, a batch request containing A-SUB-1 and B-SUB-1. There are at least two contract styles:

- Reject the entire batch.
- Process each item individually, returning outcomes per permitted item.

Tests must follow the approved contract. In both approaches, B-SUB-1 must not be read or modified without authorization.

For write operations, check atomicity if required. Do not conclude "pass" merely because the prohibited element returned an error while its data was already altered.

## 8. Testing business effects beyond HTTP responses

### 8.1. An error response can occur after an unauthorized effect

Suppose reqA1 sends an approval request for A-SUB-1 and receives a denial response. If the record already transitioned to APPROVED before the response was generated, AUTHZ-APPROVE-01 is still violated.

For denied approval cases, examine:

- Request status stays unchanged.
- `approvedBy` and approval timestamp are not written unauthorized.
- No `RequestApproved` business event is emitted.
- No jobs or notifications signifying approval are scheduled.
- A denial audit event exists per AUTHZ-AUDIT-01.

The denial audit event is an expected effect. Do not use a rule like "no changes or events whatsoever" if that contradicts traceability requirements.

### 8.2. Illustrative test algorithm

~~~text
given:
  a SUBMITTED request owned by reqA1
  reqA1 has a valid session yet lacks approval permission
  payload and supporting conditions are all valid

before:
  record the request's business state
  generate a dedicated correlation ID for the test case

act:
  invoke the approve action using reqA1's session

observe:
  check the denial response per contract
  verify status and approval fields remain unchanged
  check business events and jobs sharing the correlation ID
  check the denial audit event if in requirements

pass only if:
  no unauthorized approval effect occurred
  no forbidden data in response
  related audit requirements are satisfied
~~~

This is pseudocode describing intent; observation functions depend on the project's test infrastructure.

### 8.3. Waiting for asynchronous processing with clear conditions

Not seeing an event right after the response does not prove no event exists. The system may use outboxes, queues, or workers.

Know completion boundaries and observation limits: how far events have been processed, which jobs completed, or which delivery window belongs to the test contract. Use synchronization mechanisms and bounded waits rather than inserting arbitrary sleeps and concluding.

Do not check only an "access denied" log. That log can be written while a different processing branch already created effects.

## 9. Testing permission changes, caches, and background jobs

### 9.1. Recently revoked permissions

Suppose AUTHZ-REVOKE-01 is specified as: no later than 60 seconds after an assignment change is confirmed successful, new requests using old sessions or tokens must not approve requests belonging to the project whose permission was lost.

The 60-second threshold is an illustrative assumption.

Scenario:

1. appA can approve an appropriate P1 resource in the control fixture.
2. Create a new SUBMITTED fixture for the revocation case.
3. Revoke P1 assignment and record the confirmation timestamp.
4. Use the old session or token to send a new request to related processing paths.
5. After the limit, verify denial decision and absence of approval effects.

Logging in again before testing can miss old tokens still trusted by the system. Cover supported session types and processing nodes that may hold different caches.

### 9.2. Caches must not mix permission scopes

Warm a cache with an authorized subject, then request the same resource with an unauthorized subject.

Examples:

- audA reads A-SUB-1, then reqA2 reads the same resource.
- A tenant B subject reads B's resource, then subject A calls a path with the same local ID or parameter pattern.
- A user loses permission and then re-invokes a previously cached path.

The goal is testing protection outcomes, not mandating a single cache design. Object data can be cached if permission enforcement remains right.

### 9.3. Background jobs running under delegation

A service account having broad technical permissions does not mean the requester may receive all data the service account can read.

For asynchronous exports, check:

- The initiator has permission to request that dataset.
- Tenant and resource scope are preserved across the queue.
- Permissions are evaluated at the timestamp specified by requirements.
- The person downloading the export is verified for right permissions.
- URLs or job IDs do not allow others to download out-of-scope data.

If AUTHZ-JOB-01 requires current permissions at handoff time, revoke permissions after queuing yet before handoff and verify data is excluded or handoff is denied per contract.

A 202 response only indicates the request was accepted per application protocol; it does not yet prove subsequent jobs do not generate or hand off unauthorized data.

### 9.4. Check timing and concurrent changes

Permissions or states can change between check and effect. Specify which moment is the effective decision point for an in-flight action.

For an operation requiring re-checking before writing or handing off, test cases can use controlled synchronization points to change permissions between stages. Avoid spinning up many threads and hoping to hit a tiny time window.

Do not impose identical behavior on every operation if requirements have not decided how in-flight actions are handled. That may be a specification gap needing clarification before concluding the system is wrong.

## 10. Avoiding false conclusions from non-authorization errors

A negative case has value only when it reaches the exact condition under evaluation.

| Observed outcome | Why it is insufficient to conclude right authorization | How to clarify |
| --- | --- | --- |
| Tampered token rejected | May have checked only authentication validity | Use a valid token of a subject lacking permission |
| Malformed payload errors | Request may stop at parse or validation | Use a valid payload equivalent to the control case |
| Missing anti-CSRF info blocked | CSRF mechanism may block before checking permissions | Prepare valid session and supporting conditions |
| Received 404 | Could be wrong route, wrong version, or non-existent resource | Confirm endpoint and fixture exist; follow defined denial contract |
| Received 405 | May have used wrong HTTP method | Use the method that actually performs the action |
| Received 500 | May be infrastructure bug or incomplete processing | Investigate root cause; do not treat as passing by default |
| Button not visible in UI | API may still accept direct requests | Call processing path using the evaluated identity |
| Received error yet data changed | Denial decision did not prevent effects | Check post-processing state, events, and jobs |
| Negative case always passes on empty environment | No resource exists to leak or alter | Confirm fixtures and have allowed controls |

### 10.1. HTTP codes are part of a contract

Applications may use different representations for denial, including hiding resource existence. The test suite must check the specific contract and protection properties.

Do not use "any 4xx code passes." A validation error does not prove authorization requirements were enforced.

If the fixture's contract specifies 403 for lacking-permission cases, verify 403 alongside data and effect conditions. If it specifies hiding with 404, test cases must know the resource actually exists and responses expose no restricted information.

### 10.2. Separating test layers to know evidence limits

| Layer | Value | Limitations |
| --- | --- | --- |
| Policy function tests | Cover many permission combinations fast | Does not prove endpoints called that function |
| Business component tests | Inspect permissions tied to actions and data | May bypass HTTP or gateway layer configurations |
| API integration tests | Evaluate from request to data and effects | Needs suitable fixtures and environment |
| Deployment configuration checks | Detect mismatches in routing, proxies, caches, and identities | Usually more resource-intensive |
| Risk-based manual evaluation | Finds novel paths, complex relationships, and policy gaps | Needs clear scope and evidence for reproduction |

Mocking a principal in a component test is useful, yet does not prove real tokens are verified or roles mapped accurately in deployment. Corresponding integration cases are needed.

Conversely, a successful login test does not prove object- and data-level permissions are enforced properly.

## 11. Automating around requirements and permission matrices

### 11.1. Expressing test cases with explicit data

A test vector may contain:

- Case ID and requirement ID.
- Subject, tenant, role, and fixture relationships.
- Action, resource, and prior state.
- Supporting conditions.
- Expected decision.
- Response contract.
- Data fields and effects to observe.
- Processing completion condition.
- How fixtures are prepared and cleaned up.

The example below illustrates data for a project-built harness, not a mandatory standard format.

~~~yaml
case_id: AUTHZ-APPROVE-NEG-01
requirement_ids:
  - AUTHZ-APPROVE-01
  - AUTHZ-AUDIT-01
subject: reqA1
fixture: A-SUB-1-initial
request:
  method: POST
  path: /api/purchase-requests/A-SUB-1/approve
expected:
  decision: deny
  http_status: 403
  forbidden_response_fields:
    - internalReviewNote
  business_state:
    status: SUBMITTED
    approvedBy: null
  forbidden_business_events:
    - RequestApproved
  required_audit_event:
    action: approve
    outcome: denied
~~~

Here 403 and state fields are choices of the example contract. Whether audit needs the full resource ID or reduced detail must follow the schema and data-protection requirements.

### 11.2. Separating policy data from request-sending code

The harness should share code for logging in, creating data, sending requests, and observing outcomes. Permission cases come from a version-controlled, confirmed matrix.

Do not compute expected outcomes using the exact implementation branch under evaluation. The same terminology and policy source may be shared, yet expectations must be independently reviewed by responsible owners.

For parameterized tests:

1. Prepare separate fixtures for each case that can alter state.
2. Confirm preconditions.
3. Send requests with the exact identity.
4. Inspect responses.
5. Wait and observe related effects per contract.
6. Record evidence.
7. Clean up data even when cases fail.

Do not share a resource that can be approved or deleted across parallel cases if that makes outcomes order-dependent.

### 11.3. Generating additional scenarios from protection properties

Several properties help generate many test cases:

- Changing tenant to an out-of-scope tenant must not expand visible data.
- Removing a required granting relationship makes the action no longer permitted.
- Adding client-supplied parameters must not self-grant roles or swap owners.
- A denied action must not create prohibited business effects.
- Someone holding an additional role still cannot self-approve if that prohibition applies.

Properties hold only within the stated policy scope. For instance, a valid delegated permission may alter outcomes; generators must maintain and describe preconditions.

Generated data must use valid objects and relationships. Randomly generating all non-existent IDs and getting 404 yields no useful evidence of tenant isolation.

### 11.4. Updating when new features arrive

When adding endpoints, data fields, roles, or jobs:

- Identify which requirements apply.
- Add to the access-path catalog.
- Update allowed and denied cases.
- Review impacts on existing permission combinations.
- Rerun relevant tests.

Do not assume a new endpoint is protected merely because other endpoints in the same controller already have tests.

## 12. Logging, recovery, and related protection boundaries

Authorization testing connects directly to other security requirement groups in the module.

### 12.1. Identities must be mapped accurately

A valid token mapped to the wrong tenant or role can lead to wrong permission decisions. Integration cases must cover the path from verified identity to the principal the business component actually uses.

Tenant, owner, or role info sent by clients must be handled according to the source's trust level. Test that merely changing headers or payloads cannot create permissions the identity lacks.

### 12.2. Data and logs both have permission scopes

Permission to view a request does not automatically include permission to view every file, export, or log containing that content.

When checking audit:

- Verify events are recorded per requirements.
- Do not write tokens, session cookies, or secrets into reports and logs.
- Verify actor, action, and outcome.
- Do not use audit as a path to read contents that role is disallowed from viewing.

Correlation IDs help link requests to effects and evidence, yet broader log or report access permissions must not mask data returned unauthorized via APIs.

### 12.3. Permission states after recovery also need evaluation

If recovery scenarios can restore old permission data copies, requirements must define how they are handled before reopening the service.

Example questions to answer:

- Can revoked members have permissions unintentionally restored?
- Do caches or identity service configs retain stale scopes?
- Are resource data and permission data consistent?
- Do recovered endpoints use the right authorization baseline?

Post-recovery authorization tests must rest on agreed requirements, not assume pre- and post-backup permissions always match. This is the intersection between authorization testing and RTO/RPO, integrity, and recovery configuration requirements.

## 13. Recording results and creating reviewable evidence

### 13.1. What does a result record need?

| Field | Content |
| --- | --- |
| Case ID and requirement | Shows which obligation the evidence verifies |
| Policy version | Prevents using outdated permission matrices |
| Software and configuration | Release build, environment, and deployment path |
| Test identity | Role, tenant, required relationships; do not log real tokens |
| Resource and state | Confirms fixture is meaningful |
| Redacted request | Method, path, necessary payload |
| Expected | Decision, data, effects, and audit |
| Actual | Observations at checkpoints |
| Scope and limitations | Which paths were tested, which conditions not executed |
| Artifacts | References to reports, traces, state data, and events |
| Conclusion | Pass, fail, blocked, or not run |

"Blocked" may happen due to inability to create identities or unready environments. It does not mean proper permission denial was verified.

### 13.2. Example of a valuable finding

~~~text
Case: AUTHZ-APPROVE-PROJECT-NEG-01
Requirement: AUTHZ-APPROVE-01
Subject: appA, tenant A Approver, assigned only to P1
Resource: A-SUB-2, tenant A, project P2, status SUBMITTED

Expected:
Not allowed to approve; status stays SUBMITTED;
no RequestApproved.

Actual:
API returned success outcome;
status became APPROVED and RequestApproved occurred.

Impact:
User with Approver role can approve requests outside assigned projects.

Evidence:
Token-stripped request, before/after state snapshots, and event
sharing the correlation ID in the evaluation environment.

Limitations:
Finding confirmed on the approval endpoint;
other approval paths need corresponding impact checks.
~~~

The record states condition, expected, actual, and impact. There is no need to copy real credentials or customer data as evidence.

### 13.3. Reporting coverage meaningfully

If the matrix has 20 mandatory scenarios, 18 ran and all 18 passed, report that two scenarios remain unevaluated. Do not mark the entire requirement passed simply because executed cases are green.

Coverage should be shown across key dimensions:

- Roles and relationships.
- Tenants and projects.
- Actions.
- Object and property levels.
- Interfaces.
- States and permission changes.
- Allowed and denied outcomes.

Case count alone does not indicate assurance level. Many cases repeating one condition cannot compensate for missing an export path or missing cross-tenant cases.

## 14. CI/CD integration and handling findings

Can be organized as:

- Policy and business-component checks on relevant changes.
- API integration tests with stable fixtures.
- Critical regression suites for cross-tenant, permission grants, and privileged actions.
- Background job, revocation, and deployment-config checks in suitable environments.
- Manual reviews when new roles, relationships, or flows are hard to capture fully with existing automation.

[OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) recommends unit and integration tests for authorization logic while noting they do not completely replace dedicated security reviews.

When a case fails:

1. Verify fixtures, expected policy, and actual denial point.
2. If a real finding, document impact and affected scope.
3. Fix permission enforcement or clarify requirements if expectations are misaligned.
4. Re-test the repro case and paths sharing the same root cause.
5. Keep appropriate regression tests to prevent recurrence.

Release-blocking criteria must follow organizational requirements and risk management mechanisms. Do not turn a high pass rate into permission to ignore broken cross-tenant or privileged-action cases.

If handling an exception is required, keep the requirement, finding, and decision-maker clear. Do not alter expectations to "allow" merely to make the suite pass.

## 15. Self-review criteria for an Authorization test suite

These are criteria for test-suite design and evidence, not certification that the system has no remaining authorization bugs.

- [ ] Every key case group has clear requirements and expected policies.
- [ ] Identities have valid tokens or sessions in cases evaluating logged-in users' permissions.
- [ ] Required multiple users, tenants, relationships, and roles exist.
- [ ] Resources genuinely exist, in the right scope and state.
- [ ] Allowed cases exist to prevent false conclusions from systems denying everything.
- [ ] Horizontal, vertical, and cross-tenant cases exist.
- [ ] Object-level and restricted-property checks exist.
- [ ] Multi-role cases and rules like no self-approval exist if applicable.
- [ ] Relevant list, search, file download, batch, and background-job paths are included.
- [ ] Not checking HTTP codes alone; necessary data and effect observations exist.
- [ ] Denied actions generate no prohibited business effects.
- [ ] Related audit requirements are verified separately.
- [ ] Permission changes, caches, and processing timestamps are evaluated per contract.
- [ ] Token, CSRF, validation, or routing errors are not mistaken for authorization evidence.
- [ ] Asynchronous cases have clear completion boundaries and observation limits.
- [ ] Fixtures and state are not mixed across parallel cases.
- [ ] Expectations are not computed using the exact product logic under test.
- [ ] Reports state blocked, unexecuted cases, and coverage limits.
- [ ] Evidence ties to software, policy, and configuration versions.
- [ ] Endpoint, role, or data changes trigger test-suite updates.

## 16. References

- [OWASP WSTG v4.2 — Testing for Bypassing Authorization Schema](https://wstg.owasp.org/v4.2/4-Web_Application_Security_Testing/05-Authorization_Testing/02-Testing_for_Bypassing_Authorization_Schema/): testing horizontal and vertical privilege escalation.
- [OWASP WSTG v4.2 — Testing for Insecure Direct Object References](https://wstg.owasp.org/v4.2/4-Web_Application_Security_Testing/05-Authorization_Testing/04-Testing_for_Insecure_Direct_Object_References/): testing object references and using multiple test identities.
- [OWASP API1:2023 — Broken Object Level Authorization](https://api-security.owasp.org/editions/2023/en/0xa1-broken-object-level-authorization/): object-level authorization.
- [OWASP API3:2023 — Broken Object Property Level Authorization](https://api-security.owasp.org/editions/2023/en/0xa3-broken-object-property-level-authorization/): restricting reading and modifying properties.
- [OWASP API5:2023 — Broken Function Level Authorization](https://api-security.owasp.org/editions/2023/en/0xa5-broken-function-level-authorization/): function-level authorization.
- [OWASP Authorization Testing Automation Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Testing_Automation.html): organizing automation around permission matrices.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): guidance on implementing and testing access controls.
