# Authorization denial

## 1. What is authorization denial?

**Authorization denial** is the decision not to permit a subject to perform an action on a resource within the evaluated context. In IAM logging and auditing, a denial record must help answer: who requested, what they tried to do, on which resource, in what scope, why it was denied, and how the system enforced the block.

For example, Lan logs in validly to tenant An Phu and has permission to read documents. When Lan calls the document deletion API, the application confirms Lan lacks `document.delete` permission and blocks the operation. This is an authorization denial scenario, even though Lan's authentication step succeeded.

OWASP lists access control failures among security events that must be logged. Keeping only access logs with URLs and HTTP status codes may not supply enough context to understand IAM decisions. [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html).

Event names and schemas in this article are design examples. Each system may use a different taxonomy, yet must keep consistent semantics across decisions, enforcement outcomes, and responses.

## 2. Do not collapse every blocked request into one event type

An unexecuted request can stem from many different causes.

| Situation | Internal semantics | Useful classification |
|---|---|---|
| Invalid token or expired session | No accepted authentication context for that flow | Authentication failure or session failure |
| Verified subject lacking permission | Policy determines action is disallowed | Authorization denial |
| Additional authentication needed before sensitive action | A supplementable condition is not yet met | Authorization challenge or step-up requirement per system model |
| Policy service times out, system fails closed | Cannot evaluate permissions; action blocked | Authorization evaluation error with blocked state |
| Route or resource not found per API contract | Not necessarily an IAM decision yet | Corresponding routing or resource lookup event |
| Allowed yet data update errors | Business execution unsuccessful | Operation failure, do not convert into missing permission |

States such as `DENY`, `ERROR`, and `CHALLENGE` should not be collapsed into a single `failed=true` flag. If a broken policy service causes all requests to be blocked, reporting that as thousands of users lacking permissions will obscure the operational outage.

A system may permit evaluating permissions of an anonymous subject on public resources. In that case, the actor can be explicitly logged as `ANONYMOUS`. Do not assign an authenticated user merely by reading a name or claim from an unverified credential.

A denial also does not mean an attack has been confirmed. A user might click an old link, permissions might have just changed, or the client app might still display a feature that is no longer allowed.

## 3. Recording the right decision in the right scope

An authorization decision must bind at least four elements: **subject**, **action**, **resource**, and **context**.

### 3.1. Subject and call authority

The actor can be a user, workload, or a subject represented via a delegation mechanism. Know which attributes were verified and which source is responsible for them.

In service-to-service flows acting on behalf of a user, distinguish the calling workload from the represented subject if the policy uses both. Logging only the workload may hide who originated the request; logging only the user may lose track of which service executed it.

For federated identities, a `subjectId` string usually needs accompanying issuer or directory context. Do not merge two subjects from two different sources merely because they share a display name.

### 3.2. Business-meaningful action

`DELETE /documents/71` describes an HTTP call, whereas `document.delete` describes the evaluated business permission. Have a way to link these two meanings without relying wholly on URL strings.

One endpoint may perform multiple operations; one operation may also have multiple endpoints or be invoked via background jobs. Stable action names aid tracing decisions across those paths.

### 3.3. Resource and resolution level

Distinguish a resource resolved within a valid scope from an ID merely presented by the client. If a request is blocked before looking up the resource, logs should not assert the resource exists or know who owns it.

States like `RESOLVED_IN_SCOPE`, `NOT_RESOLVED`, or `LOOKUP_NOT_PERFORMED` can be used per application schema. Do not perform an extra privileged cross-tenant query just to nicely fill out a denial record.

### 3.4. Tenant and policy conditions

Lan's role in An Phu must not be used as permission in Binh Minh. Logs must reflect the verified tenant context, along with relevant resource scope or environment.

If the caller proposes an unpermitted tenant, separate the proposed value from the trusted tenant of the session or credential. Client data must not dictate into which tenant's audit space a log is routed.

Denial reasons can be missing permission, inactive membership, unsatisfied ownership relation, or violated resource conditions. A general reason code like `OUTSIDE_ALLOWED_SCOPE` may be more appropriate than always describing via a specific role name.

## 4. Three layers of information: decision, enforcement, and response

A record from a policy evaluation component should not be treated as complete proof that the action was blocked at the resource.

```text
Access request
        ↓
Policy evaluation: DENY
        ↓
Enforcement point blocks action
        ↓
Response to client per API contract
        ↓
Record and link corresponding evidence
```

Three layers of information can be represented separately:

| Layer | Example | Question answered |
|---|---|---|
| Decision | `decision.outcome = DENY` | What did the policy conclude? |
| Enforcement | `enforcement.result = BLOCKED` | Did the protection point stop the action within its managed scope? |
| Response | `response.status = 403` | Which public response did the client receive? |

If only an event from the policy engine exists, enforcement state may be unknown. Do not auto-fill `BLOCKED` without evidence from an appropriate enforcement point.

Conversely, an enforcement point may block because the policy engine is unavailable. Then log `decision.outcome = ERROR` alongside `enforcement.result = BLOCKED`, rather than fabricating a missing-permission denial decision.

If policy returns `DENY` yet the action still mutates data, that is an enforcement bug needing investigation. A log line saying "denied" does not render an unauthorized mutation harmless.

## 5. Structured record example

The following example depicts Lan being identified and the document resolved in a valid tenant, yet Lan lacks deletion rights.

```json
{
  "schemaVersion": 1,
  "eventId": "event-authz-903",
  "eventType": "AUTHORIZATION_DENIED",
  "occurredAt": "2026-06-01T10:20:30Z",
  "receivedAt": "2026-06-01T10:20:31Z",
  "source": {
    "service": "document-api",
    "environment": "production"
  },
  "verifiedTenantId": "tenant-an-phu",
  "actor": {
    "kind": "USER",
    "subjectSource": "internal-iam",
    "subjectId": "user-lan"
  },
  "action": "document.delete",
  "resource": {
    "type": "DOCUMENT",
    "reference": "document-71",
    "resolutionState": "RESOLVED_IN_SCOPE"
  },
  "decision": {
    "id": "decision-612",
    "outcome": "DENY",
    "reasonCode": "MISSING_PERMISSION",
    "policyId": "document-access",
    "policyVersion": 17,
    "evaluationSource": "LOCAL"
  },
  "enforcement": {
    "point": "document-command-handler",
    "result": "BLOCKED"
  },
  "response": {
    "status": 403
  },
  "requestId": "request-846",
  "routeTemplate": "/documents/{documentId}"
}
```

IDs and timestamps are illustrative data. Resource references should only be logged to the extent necessary and permitted by the audit system.

Some internal reason codes that can be used:

- `MISSING_PERMISSION`: lacks permission corresponding to the action.
- `MEMBERSHIP_INACTIVE`: access relationship in the tenant is no longer active.
- `OUTSIDE_ALLOWED_SCOPE`: request lies outside granted scope.
- `RESOURCE_POLICY_DENY`: resource policy denied it.
- `NO_APPLICABLE_ALLOW`: no matching allow rule under default-deny model.

Policy loading errors need a separate reason for evaluation error events. Additional authentication requirements also need separate semantics if the system distinguishes challenges from hard denials.

Not every denial necessarily has every field populated. If resource or actor has not been identified, use a meaningful unknown state instead of guessing values.

## 6. HTTP status codes do not replace authorization events

In HTTP, `401` represents missing valid authentication credentials and this response needs an appropriate `WWW-Authenticate` challenge. `403` represents that the server understood the request but refuses to authorize it. [RFC 9110, Sections 15.5.2 and 15.5.4](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.5.2).

A server may use `404` instead of `403` to avoid disclosing the current existence of a forbidden resource. Therefore, one cannot count all authorization denials solely by filtering access logs for `403`. [RFC 9110, Section 15.5.4](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.5.4).

The converse matters too: a `404` might genuinely be a missing route or unfound resource, not necessarily a denial. Conclusions must rest on semantic events from the application or control point.

With batch processing, an overall response can contain individual results per operation. Do not use an outer HTTP status code to assert every element was allowed or every element was denied.

### Internal vs. public information

The client may only need a safe message and a support reference code. Illustrative example for an API choosing to return `403`:

```http
HTTP/1.1 403 Forbidden
Cache-Control: no-store
Content-Type: application/json

{
  "error": "ACCESS_DENIED",
  "requestId": "request-846"
}
```

Do not return all missing roles, resource ACLs, owning tenant, or policy expressions to callers not authorized to know that information.

When a product chooses to hide resource existence, review consistency of bodies, processing times, and other signals. Changing only the status code while the message still names an out-of-scope resource fails that goal.

Public Request IDs should serve as support references, not permission to read logs or credentials usable to continue operations.

## 7. Logging at the right permission check points

Permissions must be checked on relevant requests server-side, not merely by hiding buttons in the UI. OWASP emphasizes checking permissions on every request, regardless of where the request originated. [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html#validate-the-permissions-on-every-request).

An application can have multiple denial points: gateway, middleware, resource checks in services, and background job workers. Identify the event source to know which layer actually made the decision.

For example, if the gateway blocks a request before the backend receives it, the backend will not emit a denial event for that request. Collecting only backend logs can miss part of denied activity.

Conversely, the gateway might only know route-level permissions. The backend still needs to check permissions on the specific tenant, document, and state. A request passing the gateway is not guaranteed to be allowed all downstream operations.

### Illustrative processing flow

```text
function handleProtectedAction(request):
    context = resolveValidatedIdentityOrAllowedAnonymousContext(request)
    resourceContext = resolveResourceWithinAllowedLookupScope(request, context)
    evaluation = evaluateAuthorization(context, request.action, resourceContext)

    if evaluation.outcome == ERROR:
        blockAction()
        recordEvaluationErrorWithBlockedEnforcement(evaluation, context)
        return safeUnavailableOrPolicyDefinedError()

    if evaluation.outcome == CHALLENGE:
        doNotExecuteProtectedAction()
        recordAdditionalEvidenceRequired(evaluation, context)
        return allowedChallengeResponse()

    if evaluation.outcome == DENY:
        blockAction()
        recordDenialWithoutSecrets(evaluation, context, resourceContext)
        return safePublicDenialResponse()

    require evaluation.outcome == ALLOW
    return executeWithinAuthorizedScopeWithRequiredRechecks(request, evaluation)
```

This is pseudocode showing responsibilities, not a complete library. `blockAction` means the execution path stops before performing the protected action, not merely setting a flag and still calling business logic.

Do not log a denial after already deleting or updating the resource and consider that access control. For sensitive operations, re-checking conditions at the write boundary may be necessary to handle cases where permissions changed after the initial decision.

Logging errors must also never cause a `DENY` branch to fall through into the allowed execution branch. Handling for audit errors must be defined while preserving the existing block decision.

## 8. Linking events across layers and attempts

`eventId`, `decisionId`, and `requestId` serve different purposes:

- `eventId` identifies one event emission.
- `decisionId` links evaluation and enforcement evidence of the same decision.
- `requestId` links events of one technical request.
- Operation or job references link parts of a broader business flow.

One request can generate multiple authorization decisions. For instance, a batch containing multiple resources may be evaluated per item. Do not deduplicate all events sharing a request ID into one event and lose distinct decisions.

Conversely, a consumer may receive the same event again due to retries. Identify duplicates by source and event ID so one denial is not counted as multiple unauthorized attempts.

If both the policy engine and enforcement point emit events, dashboards need to know whether they describe two pieces of evidence for one decision or two independent decisions. Event count does not automatically equal denied request count.

### Policies and caches

When using cached decisions, know the evaluation source and relevant version. Lan having just been granted permission yet still being denied by a stale cache is a different investigative situation than current policy genuinely forbidding Lan.

Conversely, a denial log on one node does not prove all nodes applied a revocation. Cross-reference policy versions, effective permissions, and outcomes at relevant enforcement points.

Occurrence time and ingestion time must also be separated when asynchronous pipelines exist. A late-arriving denial did not necessarily happen after a permission grant merely because it appeared later in the centralized system.

## 9. Do not turn denial logs into a leakage source

### Do not log credentials and arbitrary payloads

Do not log full access tokens, refresh tokens, session cookies, passwords, or authorization headers. Only the verified subject identifier and appropriate investigative reference are needed; storing credentials is unnecessary to prove that subject.

Raw URLs can contain tokens, personal information, or sensitive IDs. Route templates alongside permitted fields are usually easier to control than dumping raw URLs and query strings.

Do not default to logging the entire body of a forbidden request. Blocked payloads can still contain sensitive data entered by users or sent by clients.

### Do not copy entire policies and attributes

A reason code and policy version reference are usually more useful than putting the entire set of roles, claims, groups, and ACLs into every event. If deeper explanation is needed, keep evidence in a separate access-controlled area per investigative need.

Unverified attributes must be marked as input, not presented as truth about the actor. Length, characters, and structure of log data must also be checked to prevent log injection or resource exhaustion.

### Protecting audit reading permissions themselves

A tenant administrator should not be able to view another tenant's denial logs via shared search, exports, or dashboards. Logs about a cross-tenant request can contain sensitive info in both the actor context and targeted resource, requiring appropriate display rules.

People permitted to edit policies should not arbitrarily delete denial trails and their own policy changes. Audit administration permissions must be separated and monitored commensurately.

Accessing the audit store is itself a protected operation. When logging a denied attempt to read audits, avoid logger designs that loop back repeatedly into the very endpoint just denied, creating an infinite log loop.

## 10. Using denials to detect issues

Denial events can reflect out-of-scope access, client bugs, misconfigurations, or revocations working properly.

| Observed pattern | Investigation direction | Limits of conclusion |
|---|---|---|
| One actor tries many out-of-scope resource references | Object enumeration or resource selection bug? | Does not prove data was read |
| Many requests to admin APIs from normal roles | Client UI bug or privilege escalation attempt? | Need to cross-reference context and calling source |
| Denials spike right after a new policy version | Misdeployed permissions or scope? | More denials does not always mean more attackers |
| Denials appear after role revocation | Which enforcement points did revocation reach? | One point blocking successfully does not prove all updated |
| Success after a series of denials | Legitimate grant, config change, or action change? | Do not lump all successes as control bypass proof |
| Evaluation errors rise across multiple services simultaneously | Policy service or attribute source disrupted? | Do not misreport as users simultaneously lacking permission |

Thresholds and alert severity should reflect action, resource sensitivity, target count, and behavior patterns. A viewer clicking a delete button once due to a UI bug differs from repeated calls to privilege-granting functions outside job duties.

Do not use `403` counts or raw event counts as the sole measure of IAM effectiveness. Know decision counts, request counts, data sources, and actual coverage.

Denial logs also do not replace testing permitted access paths. A control flaw can let requests pass completely without emitting any denial event. Absence of denials does not prove the system has no unauthorized access.

## 11. Pipeline reliability and illustrative scenario

### Shipping and storing evidence

Events should be ingested from authenticated sources over appropriately protected channels with schemas and delivery tracking. Letting clients submit events with arbitrary names into the same trusted audit source can falsify investigative results.

Pipelines must handle retries, duplicate events, full queues, normalization errors, and ingestion timestamps. If logs must be aggregated or rate-capped, know which evidence is retained and measure losses. Do not arbitrarily sample privileged events needed for investigation.

Denial volume can grow very large when an endpoint is abused. Bounded buffers and clear failure modes are needed so shipping logs does not hold processing resources indefinitely. Meanwhile, a temporarily broken log store is no reason to allow an action denied by policy.

The audit store reflects evidence; it should not be the sole source of effective permissions or security counters requiring immediacy. Enforcement decisions must rely on state and mechanisms designed for that purpose.

### Lan requests to delete a document

Lan has a viewer role in An Phu. An old client still displays the delete button. Lan sends a request to delete document 71 and is denied by policy version 17 due to missing `document.delete`.

The enforcement point stops before the delete action, logs the denial with request ID and decision ID, and returns a public response. No corresponding deletion occurs in data state.

Later, Lan is granted appropriate permissions through a separate workflow. A new decision is evaluated against effective permissions and allows a new request. This sequence is not by itself evidence of bypassing controls; cross-reference the permission grant record and decision version.

Variants that must be recognized:

| Variant | Correct interpretation |
|---|---|
| Credential expired before reaching authorization layer | Classify under authentication; do not fabricate missing-permission reason |
| Gateway blocked so backend has no event | Obtain evidence from gateway to assess coverage |
| Policy timeout and application blocks | Log evaluation error alongside block outcome |
| Client alters tenant in URL | Do not treat self-declared tenant as trusted audit tenant |
| API returns response hiding resource existence | Use internal event to understand denial, not just HTTP code |
| Two copies of same denial event reach collector | Do not count as two independent attempts |
| Log records denial yet document data still changed | Investigate enforcement bug; denial record does not prove operation was safe |

## 12. Verification and self-check questions

Tests should confirm not only that the event appeared, but also that the forbidden action produced no unauthorized side effects. For a blocked deletion, reconcile resource state, background tasks, and relevant target systems within the architectural scope.

Useful scenarios include actor lacking permission, mismatched tenant, unresolved resource, step-up requirement, policy service error, stale cache, batch processing, background jobs, and denials occurring before the backend is called.

For data quality, check required fields, semantically accurate outcomes, duplicates not inflating attempt counts, actors not inferred from unverified credentials, and secrets absent from logs, traces, or dead-letter queues.

Self-check questions:

1. Why is a `DENY` from a policy engine insufficient to conclude the resource was properly protected?
2. Why must a block resulting from policy timeout be distinguished from a missing-permission decision?
3. When does a denial not appear under HTTP `403`, and why is a `404` not necessarily a denial?
4. How do request ID, decision ID, and event ID differ in a batch request or a pipeline with retries?
5. What additional evidence is needed when an actor succeeds after a series of denials?

Authorization denials are useful when they accurately describe the decision, scope, and enforcement outcome without exposing protected data. Combining structured events with actual state and policy evidence helps distinguish out-of-bounds access, misconfigurations, and system outages.
