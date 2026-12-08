# Method authorization matrix: authorization matrix by HTTP method and action

## 1. Lesson objective

In the **HTTP Method Semantics** chapter of the **Business Logic Security** module (service code: SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY), a **method authorization matrix** is a matrix describing who may use which HTTP method on which route to perform which business action.

The matrix is not merely a table saying "GET reads, POST writes." The same POST can create a draft, submit for review, approve, or issue a disbursement command; those actions carry different permissions and conditions.

If the gateway, router, and domain disagree on the method or action, a caller can vary how they invoke the endpoint to bypass controls even though the business content remains the same.

After this lesson, you will be able to:

- Build a matrix by method, route, action, and subject category.
- Distinguish an endpoint supporting a method from a caller having permission to use it.
- Preserve object, tenant, field, and state permissions alongside method controls.
- Handle HEAD, OPTIONS, method overrides, and alternative routes consistently.
- Test method variation, calling downstream steps directly, retries, and state contention.
- Confirm blocked requests create no unintended changes or background work.

## 2. Method is part of the contract, not the full authorization decision

A request can be identified by:

~~~text
effective method
+ actually matched route
+ business action
+ actor
+ resource and tenant
+ parameters, state, and policy
~~~

Example:

~~~text
POST /purchase-requests/{id}
POST /purchase-requests/{id}/approve
POST /purchase-requests/{id}/execute
~~~

All using POST does not mean edit, approve, and execute permissions are equivalent. Route names also do not prove a handler only does what the name suggests.

### 2.1. Three questions to keep separate

| Question | Example | Conclusion not yet permitted |
|---|---|---|
| Does the route support this method? | The approve route supports POST | Everyone may POST to it |
| Does the caller have permission for the action on the object? | Reviewer may approve this record | The record is currently still approvable |
| Are current execution conditions met? | Record is SUBMITTED, revision matches | Post-write invariants can be skipped |

A good matrix describes the permission layer and references mandatory conditions; it does not replace state machines or transactions.

### 2.2. Methods do not fully distinguish business risk

Operations sharing PATCH can be:

~~~text
edit description
edit requested amount
change owner
self-set state to APPROVED
~~~

They carry different privilege levels. If a generic PATCH allows updating any field, a matrix merely stating "editor may PATCH" still leaves an approval-skipping path open.

Similarly, permission to GET one record does not automatically include exporting the entire tenant or reading every sensitive field.

## 3. Method semantics influence control design

| Method | Common role | Requirements to watch |
|---|---|---|
| GET | Retrieve resource representation | Do not design as a command mutating target business state |
| HEAD | Retrieve metadata matching GET without response body | Maintain access controls and produce no write effects |
| OPTIONS | Describe communication capabilities per contract | Do not treat results as permission to execute commands |
| POST | Process per endpoint semantics, create resources or commands | Each action needs matching permissions, preconditions, and retry protection |
| PUT | Create/replace representation state at target resource per contract | Must not alter arbitrary permission or state fields just because it replaces |
| PATCH | Apply partial changes per format/contract | Check operations, fields, target state, and related permissions |
| DELETE | Request deletion/unbinding of resource per contract | Check delete permission, state, obligations, and repeated requests |

The table states general design roles. Specific payloads and effects still must be specified per endpoint.

### 3.1. Safe does not mean public

GET, HEAD, and OPTIONS have safe semantics: the caller is not requesting them to make target business changes like approving, paying, or deleting records.

The server may still write logs or perform appropriate auxiliary activities. This does not permit putting an approve command into GET simply as a "side effect."

Safe methods can still return sensitive data and require authentication, tenant isolation, object scope, projection, or resource limits.

### 3.2. Idempotent does not mean authorization is unnecessary

PUT and DELETE are designed with idempotent semantics: repeating the same request has the same intended effect as executing once. That does not require responses to be identical.

For instance, the first DELETE may succeed while the next reflects that the resource no longer exists per contract.

The caller still must hold permission on every processing attempt per policy. Do not skip checks merely because the request is a retry or the method is considered idempotent.

POST can be protected against replays via application-level idempotency keys. PATCH can have safe repetition behavior under a specific contract, but not every patch should be assumed to behave that way.

### 3.3. GET must not be used as a backdoor for commands

Forms like these need review:

~~~text
GET /purchase-requests/{id}/approve
GET /purchase-requests/{id}?action=delete
HEAD /payments/{id}?confirm=true
~~~

A read URL can be reopened, followed via links, scanned, or invoked in ways where the caller had no intent to confirm a sensitive change.

If the business operation is approve/delete/confirm, use an appropriate command and method while verifying permissions and preconditions server-side.

Switching from GET to POST does not complete security by itself; it only fixes one part of the communication contract.

## 4. Unit of each matrix row

A row should contain at minimum:

~~~text
route template
supported effective method
business action
baseline permission/capability
tenant and object scope conditions
state/revision and business conditions
permitted fields/operations
concurrency, replay, and audit rules
~~~

Do not use an overly broad row like `/api/** + POST = any authenticated user` if approve and execute sit underneath.

### 4.1. Actor category is more than a role name

"Owner" must be a verified relationship with the exact object. "Reviewer" must hold authority for the relevant record, limit, and assignment.

Do not trust `ownerId`, `role`, or `actionLabel` sent in the body to pick a permitted cell.

An actor holding multiple roles may draw from multiple permission sources, yet each source's action, scope, and constraints must travel together. Do not take tenant-wide READ and expand APPROVE from one unit to all objects.

### 4.2. Default: no matching row means no effect

If a route/method/action combination is unsupported, do not fall back to a generic write handler.

If the route is supported yet the actor lacks permission, do not allow it merely because another method row on the same URL was granted.

Error responses and disclosure levels may vary per contract; the general rule is producing no effects from an unpermitted combination.

## 5. Sample matrix for purchase requests

This is an illustrative policy, not a default for every system.

Functional groups:

- **U**: caller without accepted authentication for the business API.
- **V**: reader with defined read scope.
- **E**: requester/editor with permissions on records or corresponding creation scope.
- **R**: reviewer with review authority per object.
- **W**: worker with service identity and operation execution scope.

Notation:

~~~text
C = conditional candidate permitted if all supplementary conditions hold.
— = this functional group does not grant that action.
~~~

An actor with multiple permission sources is evaluated per policy; cell C is not an unconditional permit.

### 5.1. Mapping methods and routes to actions

| Method | Route template | Action |
|---|---|---|
| GET | /purchase-requests | REQUEST_LIST |
| POST | /purchase-requests | REQUEST_CREATE |
| GET | /purchase-requests/{id} | REQUEST_READ |
| HEAD | /purchase-requests/{id} | REQUEST_READ with bodyless response |
| PATCH | /purchase-requests/{id} | REQUEST_EDIT_DRAFT |
| PUT | /purchase-requests/{id}/delivery-address | REQUEST_REPLACE_ADDRESS |
| DELETE | /purchase-requests/{id} | REQUEST_DELETE_DRAFT |
| POST | /purchase-requests/{id}/submit | REQUEST_SUBMIT |
| POST | /purchase-requests/{id}/approve | REQUEST_APPROVE |
| POST | /purchase-requests/{id}/reject | REQUEST_REJECT |
| POST | /purchase-requests/{id}/execute | REQUEST_EXECUTE |

OPTIONS is handled under a separate metadata/CORS contract in a later section. Other methods or route combinations must not automatically map to a default write command.

### 5.2. Functional group matrix

| Action | U | V | E | R | W |
|---|---|---|---|---|---|
| REQUEST_LIST | — | C | C | C | — |
| REQUEST_READ, including HEAD | — | C | C | C | — |
| REQUEST_CREATE | — | — | C | — | — |
| REQUEST_EDIT_DRAFT | — | — | C | — | — |
| REQUEST_REPLACE_ADDRESS | — | — | C | — | — |
| REQUEST_DELETE_DRAFT | — | — | C | — | — |
| REQUEST_SUBMIT | — | — | C | — | — |
| REQUEST_APPROVE | — | — | — | C | — |
| REQUEST_REJECT | — | — | — | C | — |
| REQUEST_EXECUTE | — | — | — | — | C |

For example, R can read assigned content for review, yet cannot thereby edit the content under review or issue disbursement commands.

W only receives granted actions/scopes. Being a service account does not grant permission to call every GET, POST, or act across every tenant.

### 5.3. Mandatory conditions for C cells

| Action group | Illustrative conditions |
|---|---|
| LIST/READ | Tenant, read relationship/grant, row/field scope; no business write effects |
| CREATE | Creation permission in target scope; owner/creator/tenant properly established; valid budget link |
| EDIT_DRAFT | DRAFT, matching revision, permitted fields only; no changing owner/approval/tenant via generic update |
| REPLACE_ADDRESS | Address edit permission; DRAFT; valid new address snapshot; re-run verification per policy |
| DELETE_DRAFT | Delete permission on exact object; DRAFT; no obligations/jobs blocking deletion |
| SUBMIT | Submit permission; DRAFT; complete content; matching revision |
| APPROVE | Reviewer with right scope/limit; SUBMITTED; no conflict of duties; matching content and revision |
| REJECT | Authorized reviewer; SUBMITTED; appropriate reason and decision state |
| EXECUTE | Service authority for exact operation/tenant; valid approval for snapshot; no duplicate execution; business conditions still hold |

Do not collapse these conditions into a single role check.

### 5.4. Permission matrix does not automatically protect fields

In the sample:

~~~text
PATCH item:
  edits only published DRAFT fields.

PUT delivery-address:
  replaces only the address value object per contract.

POST approve:
  creates an approval decision using the server-authenticated identity.
~~~

Do not allow `PATCH status=APPROVED` or `PUT` of an entire entity containing approvals to bypass the `REQUEST_APPROVE` action.

Command payloads and nested properties must be restricted per action.

## 6. HEAD, OPTIONS, and metadata types

### 6.1. HEAD must preserve the access boundary of the corresponding GET

Having no body does not mean no information is leaked. Status codes and headers can disclose existence, version, or resource attributes.

If GET on an object requires tenant/user scope, the corresponding HEAD must not widen beyond that scope simply because the handler returns no body.

If the framework implements HEAD through the GET handling path, ensure the GET path contains no write commands. Stripping the body at the end of the response does not undo a change that already occurred.

### 6.2. OPTIONS has its own contract yet does not unlock command permissions

An application may return method/CORS metadata per policy, sometimes without requiring the same authentication context as a business command.

That does not allow the subsequent actual request to skip authentication, authorization, or the state machine.

If returning static capabilities for a route template, avoid loading sensitive objects just to state which methods the route supports. If metadata depends on the resource, control disclosure appropriately.

Do not mechanically block every OPTIONS request and treat that as complete authorization; nor treat a successful preflight as proof the caller may approve.

### 6.3. Distinguish three types of information

| Information | Meaning | Does not prove |
|---|---|---|
| Allow | Methods supported by the resource/route per response semantics | Caller has permission for every corresponding action |
| Access-Control-Allow-Methods | Method policy for cross-origin browser interactions per CORS | Any arbitrary client may create business effects |
| Application's `allowedActions` | Computed action guidance/results in current context | Permission remains intact when a subsequent command arrives |

CORS does not replace authentication or object-level permissions. A client not constrained like a browser can still send requests directly to the endpoint.

`allowedActions` helps the UI, while the command handler still checks current data and permissions.

### 6.4. Methods unnecessary for the business API

In the example, methods outside the declared set have no default business handler.

If infrastructure has methods serving other purposes, manage them within appropriate scopes. Do not let the router misroute them into a generic GET/POST handler and create effects outside the matrix.

## 7. Method override must be viewed consistently

Some systems let clients send POST while declaring another effective method via a convention field/header. Actual capabilities and syntax depend on stack/configuration.

### 7.1. Divergence between wire method and executed method

~~~text
Gateway sees POST and applies POST permissions.
Middleware switches effective method to DELETE.
Router invokes DELETE handler.
Handler trusts gateway fully authorized it.
~~~

A caller can reach an action that upstream control layers never evaluated.

Do not solve this merely by adding one header name to a blocklist while another override mechanism remains active.

### 7.2. Choose a clear contract

If override is unnecessary:

~~~text
Do not enable method-switching mechanisms.
Override fields/headers must not alter the actual method.
Out-of-contract input is handled explicitly.
~~~

If needed for a subset of clients/routes:

~~~text
Accept only specified sources and values.
Determine effective method once in a trusted pipeline.
Routing and authorization use the same effective method.
Apply proper CSRF controls when required by protocol.
Reject conflicts or unsupported forms.
~~~

The wire method can be retained for audit, yet final permissions must match the action actually performed.

### 7.3. Do not trust an action label differing from the handler

For instance, the body declares `action=READ` while another field causes a dispatcher to call approve.

Policies must use the server-mapped metadata/action for the real handler, not a caller-chosen label to land in an easier cell.

Similarly, if one `POST /commands` serves multiple command types, the matrix needs an additional command-type/action dimension. A single row `POST /commands = authenticated` is far too broad.

## 8. Turning the matrix into enforced controls

### 8.1. Use the matched route, do not guess from URL strings

A policy resolver can take metadata from the router and the method resolved per contract:

~~~java
EndpointPolicy resolvePolicy(
        MatchedRoute route, ResolvedMethod method) {
    return endpointPolicies.requireExact(
            route.id(), method.effectiveMethod());
}
~~~

`EndpointPolicy` is server-side configuration, not data in the body. It can specify the action, authentication requirements, decoder, and corresponding endpoint conditions.

Do not use heuristics such as:

~~~text
URL contains "read" so only view permission is needed.
Method starts with P so it is generic write permission.
Policy not found so fall back to GET policy.
~~~

If the framework has route aliases or special middleware, the metadata used for checks must match the actual handler that will execute.

### 8.2. Processing order constraints

A logical pipeline can be:

~~~text
Handle proxy/override info per contract.
Determine effective method and actual route.
Look up exact endpoint policy.
Authenticate and apply necessary protocol controls.
Build verified actor/tenant context.
Decode command per strict schema.
Load object within exact scope.
Check action and business conditions.
Write transaction/work intent.
Return outcome accurate to completion level.
~~~

Frameworks may organize middleware differently. What is mandatory is producing no effects before checks and having no mismatch between the authorized method/action and the executed handler.

Background lookups serving authentication/resolution may occur before the domain; they are not unrestricted access to business data.

### 8.3. Do not make the gateway the sole final permission layer

The gateway can verify tokens, routes, or coarse capabilities. The command handler holds data on objects, states, revisions, and business history.

If only the gateway checks, internal paths, batches, or reused handlers can skip object-level conditions.

There should be a shared action-control layer where business logic executes. Different routes pointing to the same action must all pass through that layer.

A worker calling the application service directly still needs authority for the corresponding action; it is not "trusted" simply because it does not use HTTP.

## 9. Java illustration of the approve action

This example uses hypothetical repositories and policies. Actor/tenant are already verified, and the command contains only target and expected version; it does not accept `approvedBy`, `isApproved`, or `role`.

~~~java
ApprovalResult approve(
        Actor actor, ApproveRequestCommand command) {
    return transactions.required(() -> {
        var request = requests.lockForUpdate(
                actor.tenantId(), command.requestId());

        var facts = policyFacts.requireFor(
                actor, REQUEST_APPROVE, request);

        authorization.requirePermit(
                actor, REQUEST_APPROVE, request, facts);

        requireVersion(request, command.expectedVersion());
        requireState(request, SUBMITTED);
        approvalRules.requireDecisionContext(
                actor, request, facts);

        var decision = ApprovalDecision.approved(
                decisionIds.next(),
                request.id(),
                request.contentRevision(),
                actor.personId(),
                facts.policyVersion(),
                clock.instant());

        decisions.insert(decision);
        request.approveAndAdvanceVersion(decision.id());
        requests.save(request);
        audit.insertApproval(actor, request, decision);
        outbox.insertApprovalGranted(request, decision);

        return ApprovalResult.from(request, decision);
    });
}
~~~

The code is an outline, not a standalone program. Repositories participate in the same transaction; exceptions must roll back and success outcomes leave only after commit.

### 9.1. Which check protects what?

| Check layer | What is protected |
|---|---|
| Method/route policy | Only published handler/action is invoked on that HTTP path |
| REQUEST_APPROVE authorization | Actor holds authority for that exact action and object |
| Tenant/object lookup | No loading/writing records out of bounds |
| State/version | No approving wrong state or stale data |
| Approval rules | Limits, assignment, separation of duties, and decision content |
| Transaction/audit/outbox | Consistent local outcome and evidence |

`require` functions must be mandatory validations; do not use Java `assert` as security controls.

### 9.2. An approved event is not the caller's permission to execute

The outbox can notify that the record was approved for a downstream step to process.

The executing worker still needs `REQUEST_EXECUTE`, matching operation/snapshot, and pre-effect conditions. Caller R does not gain permission to call the execute endpoint merely by having approved.

If a workflow auto-executes after approval, that belongs to the granted service component and designed protocol, not a branch open to every authenticated POST.

### 9.3. Do not keep a parallel status setter

A secure approve handler is ineffective if generic PATCH or PUT still allows:

~~~json
{
  "state": "APPROVED",
  "approvedBy": "another-person"
}
~~~

Close off out-of-action field update paths, including nested properties, imports, and legacy APIs.

Similarly, DELETE must not be used to hide an already-incurred payment obligation; use an appropriate cancel/recovery state machine rather than simply deleting the record.

## 10. Method errors, permission errors, and business errors

A contract can distinguish:

| Case | Typical expression |
|---|---|
| Route does not exist | 404 |
| Method unsupported by resource/route | 405 per contract and routing rules |
| Endpoint requires authentication, not yet accepted | 401 per API auth mechanism |
| Authenticated but lacks action/object permission | 403 or policy hiding existence with 404 |
| Authorized yet state/version conflicts | May use 409 |
| Command accepted for async processing | May use 202 with appropriate lookup status |

If the server generates a 405 response, the `Allow` header must represent methods supported under the resource's contract. This is not the caller's list of business permissions.

Details of check ordering and disclosure levels must be designed consistently. Not every system is required to expose the difference between "does not exist" and "not permitted to know."

### 10.1. Do not use status codes instead of data checks

A request returning 405/403 that previously changed state or enqueued a job is still a vulnerability.

2xx responses also must accurately reflect completion level. `202 Accepted` does not prove payment succeeded; a successful approve command does not prove the worker executed.

### 10.2. Authorization and CSRF are two orthogonal axes

For protocols using credentials automatically sent by browsers, state-changing commands require appropriate anti-CSRF mechanisms.

Do not protect only POST and forget PUT/PATCH/DELETE or effective methods via override. Nor move commands to GET to avoid handling a protocol control.

A valid CSRF token does not grant reviewer permission, widen tenant scope, or prove content was approved. CORS does not replace those layers.

## 11. State machines, idempotency, and concurrency sit behind matrix cells

### 11.1. Cell C is not a permanent permission grant

A reviewer allowed to approve a record today may lose permission or the record may change revision before the next request.

Each execution must use policies/facts matching current validity commitments. The matrix only describes rules; it does not cache evaluation results.

### 11.2. Scope idempotency by business action

All using POST, yet submit, approve, and execute must not share a single receipt as if they were the same command.

Keys/fingerprints must bind to tenant, caller/designed scope, action, target, and meaningful content.

If two valid routes truly alias the same action, clearly decide how to recognize identical intent. Do not let aliases cause duplicate effects or let another action's receipt act as a license.

Before returning a receipt, still apply current result-access checks. Unsupported methods must not shortcut through a receipt to bypass route policies.

### 11.3. Method idempotency does not guarantee the whole workflow is sound

A repeated DELETE may not delete an additional record, yet if the handler always emits a new refund event, the business effect still repeats.

A PUT with identical data may maintain the resource's final state, yet the application must manage history writes, versions, and related effects per contract.

For POST with an idempotency key, persist receipts and local changes consistently. External system effects still need stable identifiers, deduplication, and appropriate reconciliation.

### 11.4. Two valid commands can still contend

Approve and reject, or approve and edit, may read the same snapshot concurrently.

Handlers must protect state/version and shared invariants. Do not allow each endpoint to pass its own permission cell while both commit conflicting decisions.

If edit wins, approve must review the new revision or be blocked for stale version. If approve wins, the DRAFT edit path must not overwrite approved content.

## 12. Audit both sent method and actual action

Useful information can include:

~~~text
requestId / commandId
wire method and effective method
actually matched route template/routeId
business action
actor and tenant
object/revision/version
policy or grant used
override source if present and accepted
permission outcome, commit outcome, and related operation
~~~

Client-supplied action labels, if logged, must be kept distinct from the server-authoritative action.

Do not log full tokens, raw forms, or sensitive data merely to record the method. Support information requires appropriate view permissions.

An overly broad log like "POST allowed" is usually insufficient to explain why a disbursement or approval decision was created.

## 13. Testing the matrix across multiple dimensions

### 13.1. Prepare fixtures capable of distinguishing scope

Create distinct subjects:

~~~text
V: read-only permission within one scope.
E: permission to edit/submit valid records, no approve/execute permission.
R: eligible reviewer on assigned records.
W: service principal permitted to execute exact operations.
U: not validly authenticated for the business API.
~~~

Create same-tenant out-of-scope records, other-tenant records, and DRAFT, SUBMITTED, and APPROVED versions. The reviewer used for positive approve tests must not be a creator/editor barred by policy.

Do not rely solely on one admin account and one fully owned object; such fixtures rarely catch permission-cell or scope bugs.

### 13.2. Abuse scenario matrix

| Scenario | What must be verified |
|---|---|
| V GET/HEAD permitted object | Exact read scope; HEAD has no body; no business write effects |
| U GET and HEAD private resource | No HEAD path more open than GET |
| V sends POST approve | Creates no decision and does not alter state |
| E sends PATCH state APPROVED | Does not turn edit permission into approve |
| E calls POST execute | Creates no execution operation/job merely from request permission |
| R calls PATCH content without edit permission | Must not modify content under review |
| W executes wrong tenant/operation | Does not execute despite holding service credentials |
| Switch GET to POST on unsupported route | Does not fall back to write handler |
| Switch POST approve to PUT/PATCH/DELETE | Does not enter another action to bypass permissions |
| GET/HEAD with `action=approve` or `delete` | Creates no write command |
| Body declares `action=READ` while target is approve handler | Policy uses actual action |
| OPTIONS/preflight carrying command data | Does not change state or enqueue work |
| Preflight succeeds yet caller lacks approve permission | Actual request is still blocked |
| Unsupported method override | Does not alter effective method per caller's wish |
| Override supported, effective DELETE yet caller lacks DELETE | Evaluates actual DELETE permission, not just wire POST permission |
| Two conflicting override sources | Handled per contract; no dual interpretations across layers |
| Framework auto-supports HEAD from GET | Retains read policy and inherits no write commands |
| Alias/legacy route pointing to same action | Same permissions, state, and invariants enforced |
| Path/query/body specify different targets | Does not authorize one object and execute on another |
| PUT replace containing owner/approval/tenant | Does not write out-of-action fields |
| PATCH containing forbidden path/nested field | Does not skip workflow or alter permission relationships |
| Repeat DELETE | Does not recreate financial effects/events contrary to contract |
| Retry POST same command | Adds no decision/operation after lost response |
| Same key yet different action or target | Does not share receipt as same intent |
| Concurrent approve and reject | Only valid ordering or conflict |
| Failure after mutation but before commit | Does not return error while mandatory effects committed separately |

Truly unsupported routes/methods must be verified to produce no effects, yet a single status code should not become the sole criterion of security.

### 13.3. Testing method variation on the same object

Given a SUBMITTED record and actor E lacking `REQUEST_APPROVE`:

~~~text
POST /purchase-requests/{id}/approve
PUT /purchase-requests/{id}/approve
PATCH /purchase-requests/{id}/approve
DELETE /purchase-requests/{id}/approve
GET /purchase-requests/{id}/approve
HEAD /purchase-requests/{id}/approve
~~~

No combination may approve the record for E.

Then use authorized R with standard POST to confirm the valid path still works. A system rejecting every request is not a correct implementation of the business matrix.

Run critical cases with out-of-scope objects and other tenants to avoid checking only coarse action permissions.

### 13.4. Observe committed state

After a blocked request, re-read in a fresh transaction:

~~~text
state/version matches state before attempt
no new approval/rejection decision from blocked attempt
no unauthorized reservations or operations
no outbox/jobs executing blocked action
no protected fields altered via PUT/PATCH
no unauthorized data in response/sensitive headers
~~~

A security event about the attempt may be logged. It differs from a success audit of the action.

A bodyless HEAD still must be checked for what metadata may be disclosed. A 405/403 is insufficient if a message was emitted beforehand.

### 13.5. Test overrides through the real pipeline

Unit-testing the policy with the right effective method does not catch downstream middleware changing the method a second time.

Send requests through the actual layers involved and compare:

~~~text
wire method
whether override was accepted or rejected
effective method used to match route
method/action evaluated by policy
handler/action that actually ran
~~~

Values must match per contract. Never have a log "POST allowed" followed by a DELETE handler producing effects without a matching permission decision.

If the application is only reachable via a gateway, also test that callers cannot forge trusted context by taking another path.

### 13.6. Test competing approve and reject

Use two independent transactions/connections on the same SUBMITTED request and initial version.

Have one valid reviewer approve in transaction A and another valid reviewer reject in transaction B. Coordinate them to contend at the check/write point.

Re-read and confirm:

- Only outcomes consistent with the state machine are accepted.
- The losing command records no state-violating success decision.
- Version, state, audit, and outbox are consistent.
- No worker branch begins execution from a rolled-back result.

Do not merely mock `state=SUBMITTED` for both or send sequentially and conclude concurrency is safe.

## 14. Practical scenario: gateway matrix sees only POST

A system has a gateway rule:

~~~text
GET: authenticated accounts may read.
POST: business staff may write.
~~~

Meanwhile the application has:

~~~text
POST create draft.
POST submit.
POST approve.
POST execute.
A POST override mechanism into DELETE.
~~~

Staff who should only create drafts may be deemed by the gateway to have permission for all POSTs. If handlers trust a generic "authorized" flag, they can reach approve/execute or the DELETE handler after override.

Issues include:

1. Matrix is too coarse, lacking route/action.
2. Fails to preserve scope and object-level conditions.
3. Gateway and application may view methods differently.
4. Domain lacks a final action checkpoint.
5. Fields/state may still be updatable via generic endpoints.

Proper design:

~~~text
Route + effective method → server-determined action.
Action + actor + resource + facts → permission decision.
Permission + state/version/invariants → controlled effects.
~~~

The gateway remains useful, yet draft-creation permission does not become disbursement permission. Overrides or aliases also do not alter the permission semantics of the actual action.

### 14.1. A valid token cannot fix an overly broad matrix

A properly authenticated token only supplies identity/claims per contract. It does not make a row "POST may write" granular enough for every workflow.

Roles in tokens still must be bound to exact tenant, action, scope, and validity. Role or action fields in the body must not self-select a more favorable policy.

## 15. Keeping the matrix and implementation aligned

Endpoint metadata can be used to generate documentation or check coverage. Detect routes that:

- Lack a policy.
- Have automatic methods without matching controls.
- Use overly broad wildcards.
- Are aliases/legacy routes not routed through the shared business permission layer.
- Accept broader fields/commands than the matrix row describes.
- Have overrides or dispatchers not reflected in documentation.

Tests generated from configuration help verify consistency, yet do not prove the configuration is business-correct. If expected results simply read back the same flawed policy, tests can still pass.

Keep independent cases such as "editor cannot approve", "reviewer cannot execute", "HEAD does not disclose out-of-scope resources", and "no mutating GET" to protect business intent.

When adding a new endpoint or method, define its action, inputs, and conditions before exposing it to callers. Do not fall back to permissions from a similar method/route.

## 16. Specification template for a method authorization matrix row

~~~text
Route template and routeId:
Accepted wire methods:
How effective method is determined:
Business action and corresponding handler:

Related authentication/CSRF/CORS contract:
Evaluated subject/capability:
Tenant and object/field scope:
Required state, version, and facts:
Permitted payload/patch operations:
Produced effects and forbidden effects:

Replay/idempotency rules:
Concurrency and transaction boundaries:
Related aliases/legacy routes/dispatchers/overrides:
Response, metadata, and disclosure level:
Audit and positive/negative test cases:
~~~

## 17. Self-check questions

1. Why is a row "POST = write" insufficient for a workflow with submit, approve, and execute?
2. How does a route supporting a method differ from a caller having permission to perform the action?
3. What data can HEAD leak even without a response body?
4. How do `Allow`, CORS allow-methods, and `allowedActions` differ?
5. Which layer determines the effective method, and does the policy use the same value as the router?
6. Do PATCH/PUT have any fields that could substitute for an approve command or privilege transfer?
7. If the application service is called outside HTTP, where is the action still checked?
8. Which events/effects can retries still duplicate even while keeping resource state unchanged?
9. Which test proves a rejected request created no job or mutation before returning an error?

An enforceable matrix must preserve the relationship between **effective method, actual route, business action, and permissions on current data**. Aliases, metadata requests, overrides, and retries must all respect that same boundary.
