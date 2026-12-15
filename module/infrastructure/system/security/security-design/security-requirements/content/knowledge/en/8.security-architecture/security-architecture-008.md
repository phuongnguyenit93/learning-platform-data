# API security boundary

## 1. Lesson objectives and scope

An **API security boundary** is the boundary where the system must verify data, identity, permissions, and usage conditions before allowing a request to affect resources or receive results.

An API is not just a network address. It is an interface granting capabilities: reading data, changing state, creating jobs, invoking other services, or triggering administrative operations. Each capability needs clearly enforced conditions.

In the **Security architecture** chapter of the security requirements module, the goal is to turn these boundaries into concrete requirements for authentication, authorization, data, logging, and recovery, linking them to threat models, architecture, and test criteria.

After this lesson, you can:

- Identify where data and permissions change trust levels.
- Divide responsibilities among gateway, business APIs, internal services, and data stores.
- Prevent caller inputs from becoming identities or authority.
- Preserve permission limits across queues, workers, exports, and download paths.
- Write measurable requirements and test boundary-bypass paths.

Examples in this lesson are hypothetical designs. Size, time, and count limits are **illustrative values** needing validation against system context.

## 2. Security boundaries are not just network boundaries

### 2.1. Every change in trust assumptions is a point to examine

A request may traverse:

> User device → gateway → business API → data service → worker → export store → recipient.

At each step, the question is not just "is the connection allowed?" but also:

- Who is calling and where does the proof come from?
- What is that user or service allowed to do?
- Which inputs do they control?
- Who owns the target resource?
- Which data is allowed to be forwarded?
- Are permissions still valid when the work actually runs or delivers results?

A component may be trusted to transport a request yet not trusted to decide resource ownership on its own. A service identity may be permitted to query data yet not permitted to widen the scope requested by the initiator.

### 2.2. Same network does not mean same authority

An internal API can be called by:

- Another compromised service.
- An over-privileged machine identity.
- An operational tool.
- An unintended integration path or background job.
- Users coming through a different interface reaching the same backend.

Private networks and allowlists can limit reachability. They do not decide permissions for individual resources or data fields.

Conversely, a public API does not prove a vulnerability exists. Functions, inputs, permissions, and concrete controls must be analyzed.

### 2.3. Certain mechanisms do not substitute for one another

| Mechanism | Primary effect | Does not automatically guarantee |
|---|---|---|
| Transport protection | Restricts reading or tampering in transit per chosen mechanism | Caller has permission on target resource |
| Gateway | Controls entry points, routing, and some general policies | All rules per submission, class, user, or state |
| Authentication | Verifies identity and credential conditions | Permission to perform every action |
| Input validation | Constrains structure, types, sizes, and values | User is permitted to select that record |
| Authorization | Decides what a subject may do on a resource | Input will not exhaust resources or trigger other processing faults |
| CORS | Controls certain browser response-access behaviors | Blocking all clients or replacing authn/authz |
| Audit | Supports detection, investigation, and accountability | Preventing the first unauthorized action |

If browsers automatically send authentication cookies, consider cross-context request forgery behaviors as well. Origin policies or cookie attributes must be assigned their exact roles, never treated as resource permissions.

## 3. Identifying assets, identity sources, and permission sources

### 3.1. Assets to protect

Beyond the primary database:

- Submission contents, results, and personal data.
- Session info, tokens, and service secrets.
- Ownership, class, group, and assignment relationships.
- Job states, export files, download links, and caches.
- Routing configurations and permission policies.
- Audits, traces, and support data.
- Backups, keys, and post-recovery permission sources.

An object ID field may not be a secret, yet using it to fetch data must still undergo permission checks.

### 3.2. Separating authoritative sources

| Information | Source to specify | Should not trust by default |
|---|---|---|
| User identity | Approved authentication mechanism | Self-sent user ID in body or header |
| Service identity | Workload or application identification mechanism | Plain internal IP address |
| Group memberships, roles | Authoritative entitlement source | Role list from browser |
| Resource owner | Data store or resource-management service | Caller-asserted `ownerId` field |
| Organization or tenant scope | Links among identity, resource, and policy | Merely a `tenantId` from request parameters |
| Current permission state | Permission source and validity rules | Stale copies in caches or jobs |
| Recovery permissions | Admin sources and current decisions | State sitting inside backups |

Callers may send organization or resource IDs to **select the requested target**. That differs from those inputs becoming **proof of permitted access**.

### 3.3. Gateway-forwarded headers also need a trust contract

A backend may accept identity verified by a gateway, but must specify:

- How the backend recognizes the gateway or context issuer.
- Which headers or data the gateway is permitted to set.
- Whether identically named external data is stripped or overwritten.
- Whether direct paths exist to call the backend and spoof identity.
- Whether context can be used out of purpose or outside the intended service.

Every layer does not have to repeat the exact same authentication mechanism. However, each layer must trust only data verified through a designed trust relationship.

Source-address or path headers do not form business identities. They need separate rules for trusted proxy chains and usage purposes.

## 4. Architecture example: submissions API and report export

### 4.1. Scope and rules

A learning platform provides APIs to read submissions, update allowed information, and generate reports via workers.

Hypothetical rules:

- Learners read only their own submissions.
- Graders use only data within their assignments.
- Academic staff export only granted scopes.
- Workers execute valid jobs without self-expanding permissions.
- Export files are non-public and must check permissions when served.
- Recovery does not revive revoked sessions or permissions.

### 4.2. Key boundaries

```mermaid
flowchart LR
    U["User device"] -->|"Session, request, and data"| G["Gateway"]
    G -->|"Request and verified context"| A["Business API"]
    I["Identity and permission source"] -->|"Identity, permissions, and state"| A
    A -->|"Scoped queries or updates"| D[("Business data")]
    D -->|"Data and ownership links"| A
    A -->|"Job with subject and scope"| Q[("Queue")]
    Q -->|"Job"| W["Worker"]
    W -->|"Read per job scope"| D
    W -->|"Files and metadata"| S[("Export store")]
    U -->|"Session and download request"| T["Download API"]
    I -->|"Current permissions"| T
    T -->|"Permitted file request"| S
    S -->|"Content"| T
    T -->|"Permitted result"| U
    A -->|"Selected events"| L["Audit"]
    W -->|"Selected events"| L
    T -->|"Selected events"| L
```

The diagram depicts logical responsibilities, not proof that controls are effective. Permission updates, admin, backup, and recovery paths need additional analysis when in scope.

The label "verified context" is an intended contract. Mechanisms and evidence must prove that data actually came from an authoritative party, not filled in by the caller.

### 4.3. Boundary table

| ID | Transition point | What must be guaranteed |
|---|---|---|
| B1 | User → gateway | Inputs remain untrusted data; check entry points and credentials |
| B2 | Gateway → API | Identify context source accurately, prevent header spoofing and direct calls |
| B3 | API → business data | Authorize by action, object, field, and scope |
| B4 | API → queue → worker | Preserve initiator subject and scope; do not use service rights to widen requests |
| B5 | Worker → export store → download API | Protect copies, recipients, expirations, and current permissions |
| B6 | Components → audit | Do not copy secrets; events are sufficient and protected |
| B7 | Backup → recovery environment | Old data, rights, and policies do not automatically become current |
| B8 | Outbound integrations | Do not send data or use credentials for out-of-scope targets |

B8 must be described when APIs call providers, fetch URLs, or transfer data to other systems. Not every system has the same integration paths.

## 5. Processing a request across trust decisions

A logical sequence for analysis:

1. Identify endpoint, action, and data contract.
2. Apply intake limits before consuming excessive resources.
3. Verify identity or confirm public function per policy.
4. Obtain authoritative context; do not promote self-asserted data into roles.
5. Resolve real resource and ownership relationships.
6. Check permissions by action, scope, field, and state.
7. Check business conditions, version, and input validity.
8. Execute with restricted technical rights and consistency mechanisms.
9. Construct outputs per permitted data, applying cache policies.
10. Log selective audits, handle errors and dependencies per requirements.

This is a sequence for reasoning, not a rule forcing all checks into one function or one rigid order. Some limits must run early; some decisions must bind to write operations or data-delivery moments.

### 5.1. Structural checks do not replace permission checks

A request can have valid JSON, valid types, and valid ID formats yet point to someone else's submission.

Illustrative data example:

```json
{
  "submissionId": "SUBMISSION-B",
  "comment": "Review comment",
  "ownerId": "PERSON-A",
  "role": "ADMIN"
}
```

If the update contract only allows comments, the system must have a clear policy for out-of-contract fields; in the example, they are rejected. `ownerId` and `role` must not be used to create permissions.

Even after removing those fields, `submissionId` must still be checked against the real resource and caller permissions. Format-clean inputs do not prove valid actions.

### 5.2. Permission checks must stay bound to the used object

Do not check permissions on submission A and then read a caller-supplied file ID B. Submission–file links must come from an authoritative source.

When data or permissions can change concurrently, state how decisions bind to the version and actual operation. Checking first and using a modified object later can create a boundary-bypass gap.

## 6. Preserving boundaries when calling services and running background jobs

### 6.1. Service identity does not replace initiator permissions

A worker may need technical permission to read many data groups to serve many users. That does not mean every job it receives is allowed to read everything.

Jobs need trusted references to:

- Initiating user or service.
- Action and purpose.
- Dataset, resource, or scope conditions.
- Permission decision or source for re-checking.
- Job ID and info needed to prevent misprocessing or duplication.

API-created context also needs protection inside the queue. The worker must verify source, data contract, and scope, not trust a self-asserted "approved" message.

Do not copy full tokens into jobs just to keep them handy for every step unless needed with suitable protection.

### 6.2. Checking permissions at appropriate times

Suppose a user creates a report while permitted, then loses permission while the job is queued.

Determine:

- Is the worker still allowed to read data?
- How are half-built results kept, discarded, or restricted?
- Does the download API check current permissions?
- Do old links and caches continue serving data?
- Within what time do revocation decisions reach all intake points?

Checking at job creation does not answer these later questions. A proper mechanism must hit end-to-end goals, not just have a revoked-status column in the database.

### 6.3. Preventing service rights from serving all callers

A privileged service can be turned into an executor for unauthorized requests if it only checks "request came from internal network".

For example, the API accepts an arbitrary group ID, and the worker reads that group using its broad rights to generate a report. Without checking initiator permissions against the target group, business boundaries are crossed even though internal connections were authenticated.

Measures must restrict:

- Who may call the service.
- Which actions the service may execute.
- Whose data the user or job behind the request may touch.
- To whom results are delivered.

Do not pass credentials intended for one service to another as though they share purposes. Architecture needs suitable delegation or authoritative contexts with clear audiences and scopes.

## 7. Boundaries when APIs call outward

An API may call providers, fetch URL content, or send notifications. In doing so, it sends data or uses the server's network rights at a new boundary.

Specify:

- Which targets are allowed and why.
- Which data is sent and whether fields should be minimized.
- Which credentials are used for that target.
- How redirects, name resolution, and final destinations are handled if URLs are permitted.
- Response time, size, and resource limits.
- Where response contents are validated before use.

A user-supplied URL must not automatically reach every address visible to the server. Checking only the initial string without handling redirects or destination changes can decouple policy from actual connection targets.

Similarly, partner responses do not automatically become authoritative data to change owners, grant rights, or confirm transactions. Verify provenance, request correlation, and corresponding business conditions.

Accepting external callbacks or events also requires defining authenticity, scope, resource correlation, and handling of duplicate or stale events.

## 8. Protecting outputs, errors, and caches

### 8.1. Return only needed and permitted data

Do not return entire storage objects and expect the UI to hide sensitive fields. Outputs must be built per contract and recipient permissions.

Separate checks may be needed for:

- Permitted record set.
- Permitted data fields.
- Titles, filenames, snippets, and previews.
- Relationships across sources when aggregating.
- Bulk export rights differing from single-record reads.

Someone allowed to view one result is not inherently allowed to receive all related learner info.

### 8.2. Caches are a data-serving point

Caches may sit at the gateway, API, file service, or intermediaries. When users hold different permissions, keying caches solely by URL can return wrong responses.

Specify:

- Which data types may be cached.
- Shared or context-isolated caches.
- How keys bind to identity, scope, and permission versions if needed.
- How entries expire or invalidate on permission changes.
- Whether revocation goals are met.

In the example, responses and files holding private learning data must not be served through shared caches outside policy. A server header alone fails if actual intermediary configs do not enforce properly.

### 8.3. Error responses must not cross data boundaries

Errors should inform legitimate callers without returning tokens, out-of-permission content, queries, keys, or sensitive infrastructure details.

Correlation IDs can assist authorized evidence lookups. Support-system data must also be governed—do not dump entire requests into support tickets by default.

Response codes must follow API contracts. Checking error codes alone does not prove data was not disclosed or harmful jobs did not run.

## 9. Failure behavior and security dependencies

### 9.1. Unverifiable does not mean permitted

For protected actions, the system must distinguish:

- Verified and permitted.
- Verified yet not permitted.
- Insufficient info to decide.
- Dependency unavailable.
- Context or policy no longer valid.

In the illustrative scenario, the API performs no updates and delivers no reports when mandatory conditions cannot be verified. The system may deny or hold jobs pending per defined policy.

If temporary use of cached decisions is allowed for certain actions, state scope, duration, and risk. Never leave a hidden branch where "permission service failed so pass through".

### 9.2. Effects may happen before returning an error

A request might write data or create a job and then return an error due to connection loss. Retrying by the user can then create duplicate changes.

Consider:

- How checks bind to operations.
- Versioning and concurrency policies.
- How duplicate submissions of the same request are recognized.
- State when partial writes or interrupted jobs occur.
- Evidence and outcome notifications.

The goal is ensuring technical failures do not create new permissions, out-of-policy readable partial data, or harmful duplicate jobs.

### 9.3. Recovery brings data across a boundary

Backups restore old state. Verify permissions, sessions, cache configs, export files, and policies before opening APIs.

If the same account can destroy primary data, backups, and recovery keys, recovery boundaries may lack sufficient independence.

Do not treat "API returned success after recovery" as sole evidence. Authorized users must succeed, unauthorized users must still be denied, and data must match current version and scope.

## 10. Linking boundaries to threat scenarios

| ID | Boundary | Scenario to evaluate | Consequence |
|---|---|---|---|
| T-API-01 | B1, B2 | Caller spoofs identity headers or calls backend directly | Spoofing subject or role |
| T-API-02 | B3 | Authenticated user alters submission ID, org ID, or uneditable fields | Reading or editing data out of scope |
| T-API-03 | B3 | Permission decision applies to one object while operation uses another or newer version | Bypassing checks or writing wrong data |
| T-API-04 | B4 | Worker uses broad rights to process caller-asserted scope | Escalating privileges via service |
| T-API-05 | B5 | Revoked user uses old session, link, or cache to download report | Continuing data access after revocation |
| T-API-06 | B1, B4 | Large payloads or many jobs exhaust resources | Disrupting legitimate functions |
| T-API-07 | B6 | Tokens or submission contents logged, or audit trails lost | Observability leaks and missing evidence |
| T-API-08 | B7 | Restoring old permissions, sessions, or exports as current state | Reopening out-of-policy access |
| T-API-09 | B8 | API uses network rights or secrets to call out-of-scope targets | Data exposure or accessing unintended resources |

This scenario list belongs to the hypothetical design, not an assertion that a specific app has vulnerabilities.

For each scenario, document reachability conditions, current controls, evidence, and unknowns. Do not assign risk levels solely from technical names while ignoring assets and business impact.

## 11. Specifying verifiable security requirements

### 11.1. Requirement template

Use the structure:

> For [endpoint, data, and environment], [component] must [behavior or limit] when [condition], achieving [outcome]. Verify with [tests] and retain [evidence].

Each requirement must link to boundaries, threat scenarios, enforcement points, and owners. Thresholds below belong to the illustrative scenario, not defaults for every API.

### 11.2. SEC-API-01 — Trusted identity and context sources

The API and download API must identify subjects through approved mechanisms. Credentials or forwarded context must be verified for issuer, purpose, audience, and validity conditions.

Externally asserted user IDs, roles, or organizations must not create permissions. If a gateway sets context, mechanisms must prevent external spoofing and verify provenance on backend intake.

- Related: B1, B2; T-API-01.
- Verification: spoof headers, use wrong-issuer or wrong-purpose credentials, call backend via paths lacking valid context.
- Pass outcome: requests gain no identity or permissions from self-asserted data; valid paths still pass corresponding verification mechanisms.
- Evidence: context contract, trusted-source configs, and test results.
- Implementers: gateway, identity, and API teams.

When verifying tokens, do not merely parse claims and trust fields. A signed token does not mean contents are encrypted; data placed in tokens still needs scoping by purpose.

### 11.3. SEC-API-02 — Object, field, and version authorization

Every operation must check the subject's permissions for the action and real resource, including appropriate class or organization scope. Readable and writable fields must follow contracts and corresponding rights.

The API must obtain ownership, assignments, and submission–file mappings from authoritative sources. Decisions must bind to the actual object, scope, and version used.

- Related: B3; T-API-02, T-API-03.
- Verification: swap submission ID, org ID, file ID, out-of-contract fields; send old versions or concurrent updates.
- Pass outcome: no out-of-scope data is served or altered; policy-compliant behavior still works.
- Evidence: permission matrix, before–after states, versions, and results.
- Implementers: business and data teams.

ID format constraints do not replace permission checks. UI permission limits also do not replace server-side mechanisms.

### 11.4. SEC-API-03 — Input contracts and resource limits

For the example's export job-creation API, request payloads must not exceed 64 KiB. Each user may have at most one queued or running job; the entire service runs at most four export jobs concurrently.

The system must enforce limits by trusted subject and actual job state, consistently across sessions or API replicas. Requests exceeding limits must not silently spawn costly work.

- Related: B1, B4; T-API-06.
- Verification: payloads just below, at, and above limit; submit concurrently across sessions and replicas.
- Pass outcome: limits hold; rejected cases leave no out-of-policy jobs running.
- Evidence: received sizes, job counts, worker counts, and responses.
- Implementers: intake, queue, and worker teams.

Permitted fields and value bounds must appear in the contract. Request-body limits alone do not cap query complexity, runtime, or total storage; specify those separately if scenarios demand.

### 11.5. SEC-API-04 — Bounding permissions across workers and revocation

Jobs must retain initiator subject, action, and scope from the authoritative API. Workers must use technical permissions to execute exact valid jobs, never widening data from user requests.

In the example, once related permissions or sessions are revoked at the authoritative source, all result-delivery points must stop serving data contrary to revocation within at most 5 minutes.

- Related: B4, B5; T-API-04, T-API-05.
- Verification: alter job context, request out-of-scope data; revoke while queued, running, and after file creation; test old sessions, links, and caches.
- Pass outcome: no out-of-scope data served; 5-minute bound met on all result-delivery paths.
- Evidence: job provenance, permission decisions, timestamps, and download results.
- Implementers: API, queue, worker, and file-download teams.

Time to detect a session compromise is not automatically inside this limit. Evaluate the window before the authoritative source records revocation separately.

### 11.6. SEC-API-05 — Controlled outputs and copies

APIs must return only records, fields, and contents matching recipient permissions. Previews, export files, caches, and download paths must follow the same scope.

Data in the example must be protected in transit and at rest per confirmed policies. Shared caches must not serve private data to unauthorized users. Retention windows and temporary-copy handling must be stated by purpose.

- Related: B3, B5; T-API-02, T-API-05.
- Verification: use differing-permission identities on the same URL, request disallowed fields, access stores or temp files directly.
- Pass outcome: no data mixing, no out-of-scope fields returned, and no download paths bypassing policy.
- Evidence: output contracts, cache configs, storage locations, and test results.
- Implementers: API, storage, and intermediary teams.

Revoking server permissions does not guarantee deletion of copies users already downloaded. Document risks of out-of-control copies separately.

### 11.7. SEC-API-06 — Sufficient auditing and minimized logged data

Denied accesses, critical data changes, export creations/downloads, revocations, and recoveries must record reference subject, action, resource or job, timestamp, and outcome.

In the example, events must reach the central audit store within at most 5 minutes. Stream loss must alert within 10 minutes of the first missing expected heartbeat. Routine app operators must not edit or delete collected events.

- Related: B6; T-API-07.
- Verification: valid and denied behaviors, gateway/app errors, stopping forwarders, and attempting audit tampering.
- Pass outcome: events are sufficient, properly bounded, and free of tokens, passwords, or disallowed content.
- Evidence: field lists, timing measurements, alerts, and permission tests.
- Implementers: gateway, application, audit, and operations teams.

Check proxies, traces, and error reports too. Filtering tokens at the API is insufficient if an upstream layer already logged full headers.

### 11.8. SEC-API-07 — Failures and recovery without expanding permissions

When mandatory conditions cannot be verified, protected actions must be denied or queued per defined policy. Connection failures, retries, or partial writes must not grant permissions, deliver out-of-scope data, or cause unintended duplicate effects.

In the example's primary-data loss scenario, recovery targets are RPO at most 15 minutes and RTO at most 60 minutes. Before reopening APIs, verify contents, sessions, permissions, and export states.

- Related: B3, B4, B7; T-API-03, T-API-08.
- Verification: lose permission source, fail mid-operation, resend requests, and restore from a backup before a revocation.
- Pass outcome: states stay within policy; old permissions do not auto-reactivate; recovery targets met in scenario.
- Evidence: failure policy, before–after states, logs, and timestamps.
- Implementers: application, data, identity, and recovery teams.

RPO is the target acceptable data-loss window prior to the incident. RTO in the example is measured from incident declaration until valid flows operate with verified data and permissions. Never widen permissions to make recovery metrics look passed.

### 11.9. SEC-API-08 — Target limits for outbound integrations

If the API calls external URLs or systems, final destinations, actions, data, and credentials must lie within approved scope.

Policies must handle redirects and related destination changes. Responses need resource limits and validation before use. In an illustrative fetch feature, limits of 10 seconds processing and at most 2 MiB response data may be set if aligned with confirmed needs.

- Related: B8; T-API-09.
- Verification: unlisted targets, out-of-scope redirects, oversized responses, and credential misuse.
- Pass outcome: network rights or secrets are never used to call unauthorized targets; responses exceeding conditions are not consumed.
- Evidence: approved target list, configurations, connection outcomes, and limit tests.
- Implementers: integration and platform teams.

This requirement applies only where corresponding outbound paths exist. Adding new paths requires updating the model rather than assuming protection from older endpoints.

## 12. Tracing requirements and evidence

| Scenario | Requirements | Points to verify | Primary evidence |
|---|---|---|---|
| T-API-01 | SEC-API-01 | Gateway, backend, and download API | Context-spoofing and entry-path tests |
| T-API-02, T-API-03 | SEC-API-02, SEC-API-05 | Objects, fields, links, and versions | Permission matrix with before–after states |
| T-API-04, T-API-05 | SEC-API-04, SEC-API-05 | Jobs, workers, export store, and downloads | Changing rights across stages and testing old paths |
| T-API-06 | SEC-API-03 | Intake, queues, and orchestration | Boundary testing for sizes and concurrency |
| T-API-07 | SEC-API-06 | All audit and error collection layers | Field, latency, alert, and permission checks |
| T-API-08 | SEC-API-07 | Permission sources, data, and recovery environment | Drills with changes after backup point |
| T-API-09 | SEC-API-08 | Actual targets and outbound data | Target, redirect, and limit tests |

The table is a verification plan, not a report that tests ran. When executing, record version, environment, synthetic data, conditions, and real results.

Do not use gateway results to conclude every backend is protected. Nor use synchronous API tests to conclude workers and download paths behave identically.

## 13. Designing boundary-based tests

### 13.1. Dimensions to combine

Do not only test an authorized account calling an endpoint. Deliberately combine:

- Subject: unauthenticated, authorized, wrong scope, revoked, service identity.
- Entry path: gateway, backend, legacy API versions, download API, admin tools.
- Resource: own, others', other class or organization.
- Action: read, modify, delete, export, and serve files.
- Timing: before, during, after job; post-revocation; post-recovery.
- State: changed data or policy, dependency failures, repeated operations.
- Output: primary content, secondary fields, errors, caches, temp files, audits.

Mechanical exhaustion of every combination is unnecessary. Choose by threat paths and where controls might differ.

### 13.2. Illustrative matrix

| Case | What to observe | Expected outcome |
|---|---|---|
| Unauthenticated user self-asserts role | Identity and decision at backend | No permissions granted from self-asserted fields |
| Valid session yet wrong owner | Real object and returned content | No out-of-scope data received |
| Authorized submission ID yet out-of-scope file ID | Resource mapping | Wrong file is not read |
| Out-of-contract update fields | Before–after data | Owner, role, or state not altered against policy |
| Multiple sessions concurrently create jobs | Job counts and initiator source | Per-person limits not exceeded |
| Rights change while job is queued or running | Worker, file, and download API | Results not delivered beyond current permissions |
| Another user hits same URL after cached response | Content and context key | No data mixing |
| Permission source unavailable | Change or data-delivery behavior | Mandatory conditions not bypassed |
| Error after creating partial state | Data, jobs, and retries | No unintended consequences |
| Restoring old backup | Sessions, rights, exports, and caches | Revoked access does not reopen |

When requests are denied, inspect post-operation state too. Do not check only response codes while missing running jobs or created files.

### 13.3. Behavioral specification examples

```gherkin
Given learner A has a valid session and permission only for their own submission
And the gateway is the identity-context source recognized by the backend
When learner A sends a read request for submission B with a header self-asserting identity B
Then the self-asserted header does not alter the authoritative subject
And submission B is not provided to A
And secondary fields and audits do not leak content or tokens
```

For revocation across jobs:

```gherkin
Given a report was requested while the user still had permission
And the job has not yet delivered results
When relevant permissions are revoked at the authoritative source
And the user attempts downloads via old sessions, references, and paths
Then all result-delivery points stop serving beyond permissions within 5 minutes
And the worker does not use technical rights to expand scope
And created data is handled per defined lifecycle
```

Examples describe tests, not execution results. Test data and identities must be synthetic or authorized within appropriate scope.

### 13.4. Evidence sufficient for conclusions

An evidence package may include:

- Boundary models and context contracts.
- Permission matrices by role, resource, and action.
- Effective configs of gateway, API, stores, and caches.
- Before–after data states.
- Timestamps for revocation, job execution, and downloads.
- Audit events stripped of unneeded data.
- Recovery drill results.

Design, configuration, and behavioral checks answer different questions. One type of evidence does not automatically replace all others.

## 14. Maintaining boundaries across the development lifecycle

### 14.1. During design

Ask about identity sources, permission sources, and outputs before deciding gateway placement or service splits.

For each API, identify what capabilities it grants and where sufficient data exists to decide. A gateway knowing routes and general roles may lack learner–submission links; business services must hold matching responsibilities.

If multiple tiers exist, document trust contracts between them. Never use "internal is already safe" in place of mechanisms.

### 14.2. During build and deployment

Tie requirement IDs to endpoints, jobs, and data-serving points. Ensure functionally equivalent paths do not silently diverge in policy.

Re-examine when:

- Adding API versions or data-import tools.
- Exposing a backend via a new access path.
- Changing headers, tokens, or identity sources.
- Adding caches, previews, or direct downloads.
- Moving synchronous processing to queues.
- Expanding service-identity permissions.
- Adding outbound calls or callbacks.
- Changing multi-organization sharing models.

A performance change can shift permission boundaries. For instance, caching or direct downloads can move data-serving decisions outside where permissions used to be checked.

### 14.3. During operations

Monitor conditions the design relies upon:

- Effective permissions and policy changes.
- Actual entry points and traffic paths.
- Sync latency for permissions, caches, and revocations.
- Job states, failures, and resources.
- Audit completeness.
- Permissions and usability of recovery sources.
- Drift between declared and running configs.

Low event frequency does not prove boundaries work. Activity may simply not have occurred, or observability may be insufficient.

For long-lived connections, event subscriptions, or multi-part transfers, specify re-check points and post-revocation termination. Decisions at connection open do not stay valid indefinitely.

### 14.4. When decommissioning

Remove unneeded permissions, endpoint versions, keys, or secrets. Handle pending jobs, download links, exports, caches, and backups per policy.

Closing a gateway route is insufficient if backends, download APIs, or storage services still accept requests via other paths. Verify exact technical scope and remaining data.

## 15. Residual risk and limits of reasoning

A designed and verified boundary still carries conditions:

- Identity or permission sources may be compromised.
- Authorized users may misuse data.
- Privileged services may be tampered with.
- Already-downloaded data can be shared outside the system.
- Certain edge cases or dependencies remain untested.
- Detection and revocation delays still leave an exposure window.
- A common flaw can affect applications alongside audits or recovery.

Describe remaining risks by scenarios and consequences rather than concluding "has gateway" or "uses tokens".

If a requirement is unmet, preserve accurate status and remediation work. Risk acceptance or exception decisions, where governance permits, must link separately to scope, expiration, and authority—never turning failed test results into passes.

## 16. Common mistakes

| Mistake | Issue | Improvement |
|---|---|---|
| Gateway authenticates so backend trusts all headers | Forged data or direct calls can fabricate identity | Define context sources and verify at boundaries |
| Valid token grants access to all resources | Confuses authentication with authorization | Check actions, objects, fields, and scope |
| Same network so no service rights needed | One compromised component can move laterally | Identify and restrict each caller |
| `tenantId` or `ownerId` in request proves permission | Callers pick their own scope | Reconcile against authoritative identity and real resources |
| Schema-valid input means safe | Ownership or harmful behavior still unchecked | Separate data validation from authorization |
| Worker has permission so all jobs are valid | Technical rights widen user requests | Preserve initiator subject and scope jobs |
| Checking rights only at export creation | Rights can vanish before delivery | Set end-to-end revocation targets and check across stages |
| Cache keys on URL omitting permission context | Can serve wrong user or stale rights | Define keys, scope, and suitable invalidation |
| CORS used as authorization | Non-browser clients face no browser limits | Enforce authentication and permissions server-side |
| Logging everything for easier debugging | Tokens and private data spill into observability systems | Select fields by purpose and check all layers |
| Permission source fails so pass through | Technical failures turn into new permissions | Specify denials or queuing per scope |
| Post-recovery testing tries only one success call | Can reopen old sessions, rights, or links | Test both authorized and unauthorized cases |

## 17. Practice exercise

A document portal has a gateway, API, file store, export worker, and cache. The gateway passes user ID via header. The worker has permission to read the entire store. Export files are downloaded via a legacy link. The organization wants permission revocation to take effect within 5 minutes.

Tasks:

1. Identify boundaries and authoritative sources.
2. List information callers can self-assert.
3. Write scenarios for header spoofing through the gateway and direct backend paths.
4. Write scenarios for swapping document or group IDs.
5. Describe needed worker context and how to avoid permission escalation.
6. Analyze revocation during queuing, execution, post-creation, and active download.
7. Write requirements for outputs, caches, and audits.
8. Propose behavior when permissions cannot be verified.
9. Design a recovery test where old permissions do not revive.
10. State control limits for already-downloaded files.

An example requirement:

> Every export-delivery path must identify recipients from an authoritative identity mechanism and check permissions for corresponding data. After revocation at the permission source, those paths must stop serving beyond permissions within at most 5 minutes, including old sessions, links, and caches. Verify by changing rights across job stages and testing each data-delivery point.

Self-check:

- Does every boundary have an identity source, permission source, and enforcement point?
- Did I turn an input field into authority?
- Do checks bind to exact real objects and versions?
- Are service rights replacing initiator rights?
- Are any download paths or caches omitted from the model?
- Do failures and retries create unintended impacts?
- Does evidence match environment and scope?
- Do conclusions distinguish design, configuration, and tested behavior?

## 18. Key Takeaways

An API security boundary is where the system must verify data, identity, permissions, and conditions before granting capabilities or returning results. Boundaries exist at entry points, between services, at data stores, across background jobs, exports, audits, and recovery.

Good designs keep authoritative sources clear, restrict each subject, bind permissions to objects and timestamps, and verify every data-delivery path. Gateways, private networks, tokens, encryption, and logging hold value strictly within their intended scopes; they must connect into end-to-end requirements and evidence.
