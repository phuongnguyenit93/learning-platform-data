# Checklist for Reviewing an API

## 1. What to Review and What Decisions to Make

An API may authenticate well, use protected transport, and have no obvious access bug, yet still create privacy risk: accepting too much data, returning unnecessary fields, logging personal content, using data outside its purpose, or failing to propagate deletion requests to related copies.

An API privacy review must trace the entire flow:

```text
Application or caller
        ↓
Gateway → API service → Database or downstream dependencies
        ↓                    ↓
Logs, traces, caches     Queues, analytics, data recipients
        ↓                    ↓
Retention, access, sharing, rectification, and deletion across related copies
```

The unit of review is not just a single HTTP handler. You must know who the endpoint serves, for what purpose, where data comes from, where it goes, and how long it persists. If an API has multiple endpoints or versions, state clearly which scope was examined.

This checklist supports an evidence-based decision: within what scope can it ship, what must be fixed before release, and what still requires verification. Technical security checks such as authentication, authorization, or transport protection contribute substantially, yet must link to processing purposes and impact on data subjects.

## 2. Preparing Minimal Review Documentation

Before checking individual items, record:

- API name, endpoints, methods, version, and tested environment.
- Product owner, service owner, and findings remediation owner.
- Caller groups: end users, staff, internal services, or partners.
- Data subject groups and purposes of each processing flow.
- Related sources, data stores, queues, caches, observability tools, and recipients.
- Changes compared to the currently live version.
- Design docs, specifications, and actual test results usable as evidence.

Each item should receive one of four outcomes:

| Outcome | Meaning |
|---|---|
| Pass | Appropriate evidence exists within the stated scope |
| Needs fix | Behavior or design observed that fails requirements |
| Unverified | Insufficient evidence to conclude |
| Not applicable | Clear justification for excluding from scope |

Do not treat missing information as "Pass." Marking "Not applicable" requires a reason, such as the API having no webhooks or generating no exports. If functionality changes, re-evaluate that conclusion.

## 3. Checklist on Purpose, Data, and Processing Scope

### 3.1. Has the Purpose Been Specifically Defined?

- [ ] Each endpoint has a purpose explainable by an actual user or process need.
- [ ] The purpose is specific enough to decide which fields to collect or return.
- [ ] Secondary uses for analytics, scoring, personalization, or other activities have been evaluated separately when needed.
- [ ] Conditions permitting processing, user choices, and applicable requirements are defined in context.
- [ ] Triggers exist to re-review when purpose or audience changes.

**How to verify:** ask the product owner to describe a valid API call scenario and desired outcome. Then check each data category against that scenario.

**Signs needing a fix:** an endpoint returns the entire profile because "we might need it later," or course data is piped into behavioral scoring without proper assessment.

Do not assume every processing activity must rely on consent. If a flow relies on choice or consent per applicable context, check how that choice is recorded and enforced; if relying on another condition, understand its criteria and limits.

### 3.2. Do You Know What Data Passes Through the API?

- [ ] Inventoried data in paths, queries, headers, cookies, and request bodies.
- [ ] Inventoried response fields, metadata, error messages, and generated links.
- [ ] Considered inferred data, such as mastery levels, behavioral segments, or learner predictions.
- [ ] Identified information capable of linking an individual across systems.
- [ ] Identified data in logs, traces, caches, queues, and analytics systems.
- [ ] Optional fields and dynamic extensions are included in test scope.

**How to verify:** cross-check specs against an API call flow in a test environment using synthetic data. Observe what data is actually transmitted and what copies are created. Specs only describe intent; middleware, gateways, or libraries may record extra data outside endpoint code.

IP addresses, device IDs, request IDs, or account IDs can carry identifiability or linkability in context. Data without a person's name is not necessarily non-personal data.

## 4. Checklist for Minimizing Input Data

- [ ] Every accepted field has a necessity rationale for the defined purpose.
- [ ] Required and optional fields are properly distinguished; omitting optional fields does not break the flow without reason.
- [ ] Granularity is bounded to need, such as age brackets instead of full date of birth when suitable.
- [ ] The API handles out-of-catalog fields per a clear policy; it does not silently persist them into open storage.
- [ ] Sensitive or unexpected fields are detected before entering logs and auxiliary systems.
- [ ] Free-text fields, filenames, and attachments are reviewed since they may hold unexpected data.
- [ ] Personal data is not placed in URLs or queries when a suitable design reduces exposure.
- [ ] Already-held, valid data is not re-collected merely because integration is inconvenient.

For example, an API for subscribing to course newsletters should not by default require home address, full date of birth, and relative info if no suitable need exists. Making them optional fields is still collection, requiring purpose and necessity review.

URLs often traverse many layers such as proxies, analytics tools, and access logs. Moving data to the body does not automatically solve the issue: bodies can also be logged. Inspect both transit paths and observability.

**Useful evidence:** approved field catalog, necessity rationale, synthetic request samples, and cross-checks against actually stored data.

## 5. Checklist for Responses and Properly Scoped Access

### 5.1. Checking Object- and Field-Level Permissions

- [ ] Server resolves caller identity and access scope from a trusted source.
- [ ] Does not blindly trust caller-supplied `userId`, `tenantId`, roles, or declared purpose.
- [ ] Checks relationship between caller and requested object, not merely authenticated status.
- [ ] Enforces boundaries across relevant organizations, classes, customers, or management groups.
- [ ] Service accounts and background jobs have dedicated scopes suited to their tasks.
- [ ] Field-level permissions in responses align with authorized roles and purposes.
- [ ] Relationship changes or permission revocations take effect within timeframes suited to design and risk.

An instructor may view progress of learners in assigned classes, but that does not grant access to all learners or internal notes unrelated to that work. Endpoint-level authorization is insufficient if the same endpoint can return another object's data or out-of-scope fields.

### 5.2. Restricting Responses Server-Side

- [ ] The API returns only fields required for the defined usage scenario.
- [ ] Uses an explicit response field allowlist instead of serializing the whole data object.
- [ ] Does not rely on the UI to hide fields already sent by the API.
- [ ] Metadata such as total counts, account status, or object relationships does not leak out-of-scope info.
- [ ] List, search, batch, and export endpoints enforce the same appropriate limits.
- [ ] When supporting field selection or relation expansion, the server still checks every field and relation.
- [ ] Values removed from newer UIs are no longer unintentionally returned via still-active legacy API versions.

Example overly broad response:

```json
{
  "learnerId": "demo-learner-12",
  "displayName": "Demo Learner",
  "progressPercent": 60,
  "email": "demo@example.test",
  "internalSupportNotes": "Illustrative content only",
  "familyContact": "Not needed for progress screen"
}
```

If the purpose is only showing a learner's own progress, the response may need only an appropriate reference ID and necessary progress details. Contact fields or notes do not become necessary simply because they sit in the same database table.

**How to verify:** test with users in the same class, different classes, different organizations, revoked permissions, and scoped service accounts. Test both allow and deny behaviors, not just one happy path.

## 6. Checklist for Lists, Search, and Information Inference

- [ ] Permission filters apply before counting totals, paginating, or aggregating within protected scope.
- [ ] Search does not allow looking up identities or relationships outside permitted purposes.
- [ ] Account-existence check endpoints are assessed for disclosure risk.
- [ ] Error messages contain no unnecessary profile data, queries, or personal content.
- [ ] Error behavior, status codes, and response bodies are intentionally designed for disclosure risk.
- [ ] Appropriate volume and rate limits help reduce bulk harvesting.
- [ ] Query combinations or small result groups are reviewed for single-individual inference.
- [ ] Aggregated data is not automatically treated as non-identifiable.

For example, an API may withhold out-of-scope profiles yet reveal via counters whether someone exists, which class they belong to, or their grade tier. That can still be a disclosure requiring review.

Rate limiting only curbs one exploitation pattern. It does not replace authorization, field minimization, or output redesign. Similarly, returning the same status code across error scenarios is only one design choice; verify whether response bodies or other behaviors still leak information.

## 7. Checklist on Transparency and User Choices

- [ ] UI flows or integration docs appropriately explain data and purposes served by the API.
- [ ] Applicable notice versions or terms can be identified when reconciliation is needed.
- [ ] Where processing choices exist, state is stored in an authoritative source and propagated to enforcement points.
- [ ] Choices do not merely change the UI while the API continues the declined processing flow.
- [ ] Choice updates or withdrawals are handled across corresponding flows, including background jobs and queues when needed.
- [ ] A choice for one purpose is not over-extended to cover other purposes.
- [ ] Behavior when choice state is unreadable is explicitly decided by context, avoiding defaulting to allowing all processing.
- [ ] Downstream services receive exact choice scopes instead of a single unexplainable global flag.

For example, a user declines optional analytics yet the API still forwards all learning events to the analytics tool. A screen showing "preference saved" does not prove downstream data flows actually changed.

**How to verify:** toggle choices using a test account and observe behavior across endpoints, background jobs, and relevant recipients. Record when the state takes effect and which parts remain untested.

## 8. Checklist for Logs, Traces, Errors, and Development Environments

- [ ] Clearly identified which fields are logged at gateways, applications, middleware, and observability tools.
- [ ] Full requests or responses are not logged by default when containing unnecessary personal data.
- [ ] Tokens, passwords, secrets, and sensitive identifiers are stripped or masked appropriately.
- [ ] Masking works for error paths, retries, attachments, and nested structures.
- [ ] Data in error messages and exception reports does not accidentally flow to out-of-scope vendors.
- [ ] Correlation IDs are used properly, with linkability to individuals governed.
- [ ] Log access permissions and retention limits are defined by operational purpose.
- [ ] Production data is not arbitrarily copied to developer machines, sample docs, or test environments.
- [ ] Enabling verbose diagnostics has scope, duration, and an accountable owner.

Hashing a stable identifier does not automatically make logs non-identifiable. If multiple activities of the same person can be linked or matched against other sources, evaluate and manage the corresponding risk.

**How to verify:** send a synthetic dataset containing recognizable markers, trigger expected errors, and inspect accessible log sources within review scope. If markers appear where unnecessary, identify the layer creating the copy and fix at the source. Do not use real sensitive data to prove the system over-logs.

## 9. Checklist for Caching, Retention, Rectification, and Deletion

### 9.1. Caches and Temporary Data

- [ ] Responses with personal data have cache policies suited to the user and service design.
- [ ] Cache keys properly distinguish organization, user, permissions, and content-varying conditions.
- [ ] One person's response is never served to another due to an under-scoped shared cache.
- [ ] Expiration or invalidation mechanisms exist when data or permissions change.
- [ ] Exports, temp files, queue contents, and dead-letter queues have retention limits.
- [ ] Download links have appropriate access scope and expiration; tokens in links are protected.

Correct HTTP cache headers are insufficient if the application caches responses at another layer. Inspect everywhere data is actually stored, including gateways, CDNs if present, application caches, and managed calling apps.

### 9.2. Retention and Exercising Rights

- [ ] Data created by the API has clear retention categories, start triggers, and post-expiration actions.
- [ ] Rectifications propagate to copies needing updates to avoid continued use of inaccurate data.
- [ ] Data related to a data subject can be identified within scope needed to fulfill requests.
- [ ] Deletion, restriction of processing, or decision-based retention behaviors are clearly designed.
- [ ] Disabling an account or hiding records is not treated as proof all data was deleted.
- [ ] Asynchronous tasks have status tracking, retries, and error-handling paths.
- [ ] Recovery or event-replay mechanisms do not accidentally restore data required to be removed from live systems.
- [ ] Responses to requesters align with verified results and remaining limitations.

If an API returns `202 Accepted` for a deletion request, that usually indicates the request was accepted for processing; a design must exist to track the final outcome. Do not use acceptance responses to prove all data processing has finished.

Evidence should show covered stores, partial results, and open errors. For backups, define usage restrictions, retention periods, and restore behavior; do not inspect only the primary database.

## 10. Checklist for Sharing, Integrations, and Webhooks

- [ ] Direct and indirect data recipients within API scope are known.
- [ ] Each recipient has a defined purpose, dataset, and access scope.
- [ ] Usage, retention, and onward processing conditions are reviewed relative to party roles and applicable rules.
- [ ] Webhooks or events carry only fields needed by the corresponding recipient.
- [ ] Recipients and destination URLs are controlled, preventing callers from arbitrarily forwarding others' data to unauthorized destinations.
- [ ] When permissions, relationships, or integrations are revoked, new transfers and related queues are handled properly.
- [ ] Retries do not resend personal data for too long or to recipients that lost authorization.
- [ ] Error messages and integration debugging tools do not create unexpected payload copies.
- [ ] Coordination paths exist with recipients for rectification, deletion, or restriction requests when needed.

Webhook delivery success only indicates a transmission stage completed per protocol or design. It does not itself prove the recipient uses data properly or deletes on time. Combine technical design, relationship governance, and appropriate checks.

For partner APIs, access permissions often shift over time. An API key validly issued a year ago does not prove all current flows remain within agreed purposes and scope.

## 11. Checklist for Change Review and Release Readiness

- [ ] New endpoint or change has been reconciled against the current data map.
- [ ] Changes in purpose, data types, scale, user groups, or recipients are identified.
- [ ] Screened for privacy impact assessment needs per applicable process.
- [ ] Unmitigated risks have a decision-maker and documented rationale.
- [ ] Test criteria cover proper allow, proper deny, and avoiding unintended copies.
- [ ] Post-release drift detection and remediation owners are in place.
- [ ] Options to stop, narrow, or roll back data flows are considered per risk level.
- [ ] Legacy versions, sample docs, and integration code are addressed when behavior changes.
- [ ] Unverified items have clear scope and remediation plans, not turned into Pass conclusions.

Whether an API serves children, processes sensitive data, combines multiple sources, or expands tracking can heighten the need for deeper assessment in context. Checklists aid discovery, yet do not replace an impact assessment when processes and applicable rules require one.

## 12. Example Review of a Learning Progress API

Suppose an endpoint exists:

```http
GET /v1/learners/{learnerId}/progress
```

The purpose is enabling learners to view their own progress and instructors to monitor learners in assigned classes. Review scope covers the API service, progress store, response cache, and application logs.

### 12.1. Field Inventory

| Field | Needed for learner? | Needed for instructor? | Illustrative decision |
|---|---|---|---|
| Learner reference ID | Yes, if needed for UI linkage | Yes, within class scope | Use purpose-bound ID; still protect linkability |
| Per-course progress | Yes | Yes, for assigned courses | Filter by relationship and course scope |
| Contact email | Not needed for progress screen | Necessity unproven on this endpoint | Exclude from this response |
| Internal support notes | No | Outside stated purpose | Keep out of serializer |
| Inferred assessment score | Not in current purpose | Not defined | Do not include merely because data exists |

### 12.2. Testing Key Scenarios

| Scenario | Expected outcome in example | Verification evidence |
|---|---|---|
| Learner calls for self | Receives only progress within permitted scope | Synthetic request/response; field cross-check |
| Learner swaps ID to someone else | Cannot access another's progress | Cross-object call results |
| Instructor calls for learner in another class | Receives no data outside assigned relationship | Class-scoped permission test |
| Assigned permission is revoked | Behavior reflects revocation per design | Post-change permission and cache check |
| API hits data source error | Returns no profile details in error | Error response and error log check |
| Batch call for multiple users | Does not exceed per-object boundaries | Per-object and aggregate result checks |

### 12.3. Pseudocode for Data Restriction

```text
caller = authenticate(request)
context = loadTrustedContext(caller)
subject = resolveLearner(request.path.learnerId)

relationship = determineRelationship(context, subject)
authorizeProgressAccess(context, relationship, subject)

allowedCourses = resolveAllowedCourses(context, relationship)
progress = readProgress(subject, allowedCourses)

response = selectApprovedProgressFields(progress)
recordMinimalOperationalEvent(context, outcome="allowed")
return responseWithReviewedCachePolicy(response)
```

This is logical description, not production-ready code. Permissions are derived from server context and verified relationships. A parameter like `purpose=teaching` sent by the caller does not itself grant read access. Returned fields are explicitly selected rather than relying on the frontend to ignore excess fields.

If the review finds the cache keys only on `learnerId`, check whether response content varies by caller and course scope. If so, two callers with different permissions could receive the same cached response. Fixes must address content design, cache keys, authorization checks, and invalidation—not merely add a comment in docs.

## 13. Recording Findings to Enable Fixes and Re-verification

Every finding should describe:

1. Observed behavior and affected endpoint or component.
2. Affected data, people groups, and purposes.
3. Grounded impact scenario, alongside remaining unknowns.
4. Unmet requirement or commitment.
5. Fix action, owner, and timeline.
6. Re-test criteria and evidence to retain.

Example:

> **Finding:** the progress response includes email and internal support notes even though the screen only needs course progress. Both fields appeared in test responses and diagnostic logs. **Impact:** callers authorized to view progress receive info outside the purpose; staff with log read access can also access that data. **Action:** restrict serializer to the defined field allowlist, adjust logging, and assess scope of created copies. **Re-test:** confirm success responses, error responses, and related logs no longer contain out-of-scope fields.

Distinguish confirmed defects from hypotheses. If logs have not yet been inspected, record "logging unverified" rather than asserting data is definitely unlogged or definitely exposed.

Fix priority should rest on impact, scope, ongoing recurrence likelihood, and uncertainty. Findings such as cross-tenant access, sending data to the wrong party, or continuing processing against effective decisions may require blocking or narrowing release within that scope. Decision procedures and authority must be defined in organizational processes.

## 14. Completion Criteria and Post-Release Maintenance

A review can be considered complete within defined scope when:

- Scope, version, purposes, and data flows are clearly documented.
- Priority items have evidence; N/A and unverified items are explained.
- Pre-release findings requiring fixes have been resolved and re-tested.
- Residual risks and conclusion limits are properly presented to authorized decision-makers.
- Post-release owners and monitoring mechanisms are assigned.
- Data maps, integration docs, and operational requirements are updated.

Review records must also be data-minimized, access-controlled, and properly retained. Prefer synthetic data and test outcomes over pasting full personal profiles into work tickets.

Re-review when adding fields, adding purposes, changing caller scope, opening batch or export endpoints, integrating new vendors, changing caching, or discovering related incidents. An API reviewed once does not automatically remain compliant across future changes.

Before concluding, try answering four questions with evidence: **what data does the API need, who receives which parts, where else does the data appear, and how does the organization verify rectification or deletion?** If any question lacks an answer, that is a clear action item in the API's privacy implementation roadmap.
