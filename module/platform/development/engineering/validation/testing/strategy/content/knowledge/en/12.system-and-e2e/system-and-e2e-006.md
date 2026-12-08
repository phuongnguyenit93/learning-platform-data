# Testing Journeys with Authentication, Data, and Side Effects

An end-to-end journey is confirmed successful only when the appropriate user can complete the task under realistic authentication conditions, data is persisted accurately, and side effects occur properly according to business rules. A screen showing a success message is not enough to prove a transaction completed. Likewise, an API returning a success code does not guarantee access permissions were enforced properly, data was not written twice, or notifications reached the right recipient.

Within **VALIDATION_TESTING_STRATEGY**, system and E2E testing must combine three layers of evidence: **authentication and authorization**, **data state**, and **side effects**. The team must trace the journey from entry point to final outcome, including asynchronous interactions and dependent systems. The goal is verifying that the product performs the work users and the business expect while producing no unintended effects.

## 1. Defining the journey and boundaries to test

### Distinguishing system testing and end-to-end testing

System testing evaluates the integrated system in a defined configuration. End-to-end (E2E) testing follows a business flow across the necessary components and boundaries to verify an outcome meaningful to users or the business.

Both test types may share the same environment and some scenarios. Their key differences lie in objective and scope:

| Perspective | System testing | E2E testing |
|---|---|---|
| Scope | Behavior and requirements of the integrated system | A journey or transaction spanning relevant components |
| Starting point | May start from UI, API, or a system entry point | Usually starts from a representative actor or business event |
| Outcome | System satisfies requirements in the chosen configuration | User or workflow reaches the expected final outcome |
| Evidence | Functional and non-functional behavior, state, and configuration | Final state, data, permissions, and side effects across the entire journey |
| Example | Verifying order management system meets business rules and performance | Buyer places order, pays, receives confirmation, and views order status |

An E2E test does not have to exercise every service in the organization. Scope should include components that impact the journey and the outcomes requiring validation. Out-of-scope systems may be simulated or tested via contracts, provided those limits are explicitly documented.

### Selecting high-value and high-risk journeys

Start from user goals and business outcomes. Journeys commonly worth prioritizing include:

- Registration, identity verification, and account activation.
- Login, session refresh, and access recovery.
- Creating, editing, approving, or canceling a critical transaction.
- Payment, refund, renewal, or subscription changes.
- Inviting members, assigning permissions, and managing tenant-scoped data.
- Submitting content, uploading files, or running workflows with external side effects.
- Completing tasks spanning multiple services and asynchronous processing.

Prioritize based on frequency, impact, failure likelihood, integration complexity, uncertainty, and recoverability. An infrequent journey that could expose data or misrecord transactions still requires thorough testing.

### Defining starting points, ending points, and boundaries

For each journey, document:

1. Initiating actor: user, schedule, webhook, or another system.
2. Preconditions: required account, role, state, data, and configuration.
3. Business steps: actions, responses, and state transitions.
4. Participating components: UI, APIs, services, databases, caches, queues, and providers.
5. Synchronous and asynchronous points: where the user awaits a response and where processing continues afterward.
6. Completion criteria: authoritative business state and required side effects.
7. Error branches: rejection conditions, timeouts, retries, cancellations, and recovery.

A simple diagram helps align the team on boundaries:

~~~mermaid
flowchart LR
    U["User"] --> UI["UI"]
    UI --> API["API / Backend"]
    API --> AUTH["Auth Service"]
    API --> DB[("Database")]
    API --> Q[["Queue / Event"]]
    Q --> W["Worker"]
    W --> DB
    W --> EXT["External Service"]
    DB --> READ["Read Status API"]
    READ --> UI
    EXT --> CB["Webhook / Callback"]
    CB --> API
~~~

This diagram illustrates one pattern. Adapt it to the real architecture—especially authoritative data sources, permission enforcement points, side-effect emission points, and asynchronous result mechanisms.

## 2. Verifying identity and access permissions along the journey

### Preparing representative identities

Tests must use accounts representing real roles. Never use a single admin account for every scenario, as doing so hides authorization defects.

An identity set might include:

| Identity | Role | Verification goal |
|---|---|---|
| Unauthenticated user | Anonymous | Accesses only public features; redirected to login flow when needed |
| Standard user | Member | Operates only on granted data and features |
| Tenant administrator | Tenant admin | Manages members and settings within the correct tenant |
| Approver | Approver | Approves transactions within assigned responsibility |
| External tenant user | External tenant member | Cannot read or modify data of the tenant under test |
| Locked or revoked account | Disabled user | Cannot continue protected actions |

Identities require defined role, tenant, account status, and permission attributes. Test data must be created through authorized processes—never using real customer passwords, tokens, or personal information.

### Verifying login and session lifecycle

An authenticated journey often depends on session cookies, access tokens, refresh tokens, or federated identity mechanisms. Tests should cover:

- Successful login with valid credentials.
- Wrong credentials, nonexistent accounts, or locked accounts.
- Expired, revoked, or invalidly signed tokens.
- Token refresh while session is valid and when refresh token has expired.
- Logout and session invalidation per policy.
- Multiple concurrent sessions or logins across devices if supported.
- Session revocation while the user is mid-journey.
- Redirecting to login and returning to the right point afterward.

Do not check only that the UI switches to a logged-in state. Verify that requests carry the right identity, the backend validates the token or session, and actions execute within matching permissions.

### Checking permissions at each boundary

Permissions can be enforced in the UI, APIs, business services, and database. Hiding a button in the UI is not an adequate security control; users can still send direct requests.

For each action, determine:

- Who is permitted to perform it?
- On which resource and within which tenant?
- What state preconditions must hold?
- Are specific roles, permissions, or ownership relations required?
- When permissions change, do changes take effect immediately or after a sync delay?
- Does denial behavior leak internal details or data?

Scenarios should include both valid and invalid permissions. For example, a member can view orders in their own tenant but cannot edit payment methods; an admin of tenant A cannot view members or orders of tenant B.

### Verifying permissions over time and state

A frequently missed defect occurs when permissions change while a session remains active. For example, an admin revokes a member's role, yet stale caches or existing tokens still let the member act.

Test situations such as:

- Role modified after login.
- Member removed from tenant while session is active.
- Approval permission revoked before user confirmation.
- Account locked while requests are pending.
- Old session reused after logout or revocation.
- Authorization cache not yet invalidated.

Criteria must reflect actual policy regarding when permission updates take effect. Do not assume every system revokes tokens instantaneously; test against designed commitments and limits.

## 3. Preparing data and state before execution

### Identifying input data and authoritative sources

Each scenario must specify pre-run data, journey-created data, and where outcomes are verified. For example, in a payment transaction, the business database may be authoritative for order status; the payment provider is authoritative for transaction confirmation; caches serve only as read replicas.

A dataset should specify:

- Account, tenant, and role IDs.
- Resource, order, transaction, or workflow IDs.
- Initial states and relationships between records.
- Valid data, boundary data, and data expected to be rejected.
- Configuration versions, policies, and feature flags.
- Related records in queues, outboxes, or dependent systems.

Use unique IDs per run for traceability and to prevent collisions with other runs.

### Creating repeatable fixtures

Fixtures are prepared data and state enabling consistent scenario runs. Good fixtures can be rebuilt from scratch, have clear relationships, and do not depend on prior run outcomes.

Define:

1. Setup creating accounts, permissions, tenants, and initial data.
2. How setup completion is verified.
3. Run ID or tag linked to the execution.
4. Cleanup conditions and data retained for investigation.
5. How to handle setup stopping mid-way.

Avoid shared accounts whose state is constantly mutated by multiple suites. If the environment requires shared resources, lock scopes or use separate namespaces per run.

### Avoiding execution-order dependencies

Each scenario should be independent or explicitly declare dependencies. A test must never pass merely because an earlier test happened to leave data behind.

Verify independence by running scenarios individually and in randomized orders. If a multi-step journey chain exists, clarify whether it is one single E2E scenario or a group of scenarios with explicitly managed state.

### Managing sensitive data

Use synthetic or de-identified data. Avoid putting passwords, tokens, card numbers, personal info, or provider secrets into test code, logs, screenshots, and reports.

For data causing real side effects like emails or transactions, use only sandboxes, test accounts, and approved recipient addresses. Define retention periods, access permissions, and post-test deletion rules.

## 4. Verifying data state after the journey

### Checking persisted data accuracy

After completing the journey, verify state at the authoritative source. Depending on business logic, check:

- Primary record created or updated exactly once.
- Fields, relationships, and statuses match requirements.
- Creation time, update time, and actor recorded accurately.
- Tenant, owner, and access scope assigned properly.
- Related records created, updated, or preserved per rules.
- No partial records or conflicting states remain.

For example, after a user creates an order, check that the order holds the right buyer, items, quantities, prices, currency, and status. Do not check only what the detail screen renders; verify persisted data and linked relationships.

### Verifying integrity and business invariants

Certain conditions must hold throughout the journey. Examples:

- A payment transaction is recorded once per business key.
- Order total equals the sum of line items under rounding rules.
- An order cannot reach delivered state without passing mandatory steps.
- Members belong only to invited tenants.
- Balances or stock quantities never drop below allowed limits.
- A rejected request generates no unauthorized side effects.

These conditions are invariants. Check them before and after the journey, including when errors happen mid-way.

### Checking consistency across multiple stores

A journey may update a database, cache, search index, data warehouse, and external systems. Not all stores update synchronously.

Define:

- Authoritative data source for each state.
- Maximum acceptable sync latency.
- Intermediate states users may observe.
- How stale replicas or dropped updates are detected.
- Reconciliation and resync processes.

If the system uses eventual consistency, do not assert all replicas match immediately after the request. Define bounded wait conditions and convergence criteria. Tests must fail if state remains inconsistent past the deadline.

### Checking data that must NOT be created or modified

Checking only that expected records appear is insufficient. Verify what must not happen:

- No duplicate orders or transactions created.
- No out-of-scope permissions granted.
- No data altered in other tenants.
- No notifications sent when a transaction is declined.
- No sensitive data written into inappropriate fields or logs.
- No orphaned temporary records, locks, or indefinite pending states left behind.

These negative checks are especially important for journeys involving authorization or side effects.

## 5. Verifying journey side effects

### Distinguishing primary outcomes and side effects

The primary outcome is the business state the journey aims to create—for example, a confirmed order. Side effects are actions triggered by that outcome, such as sending email, emitting events, deducting stock, generating invoices, updating search indexes, or calling providers.

A side effect may be synchronous or asynchronous. It can succeed, fail, retry, or arrive late. The team must specify which side effects are mandatory to consider the journey complete and which may settle later.

| Side effect | What to verify |
|---|---|
| Sending email or SMS | Right recipient, content, template, status, and send count |
| Emitting events | Right event type, payload, ID, timestamp, and emission count |
| Deducting inventory | Right items, quantities, and no double deduction |
| Creating invoice | Right customer, amount, tax, currency, and transaction link |
| Updating cache or search index | Data refreshed within time limits |
| Calling external service | Right endpoint, payload, credentials, and response state |
| Writing audit log | Right actor, action, resource, and timestamp |

### Checking side-effect counts and recipients

A side effect can carry accurate content yet fire the wrong number of times or hit the wrong target. For emails, verify recipient address, template, data variables, and send count. For webhooks, verify signature, event ID, and delivery status. For payments, verify amount and reference ID.

Use sandboxes or test sinks to observe side effects. Never send real emails, SMS, transactions, or notifications to uninvolved people without explicit authorization.

### Checking ordering and trigger conditions

Side effects should occur only when business conditions are satisfied. For example, send payment confirmation emails only after payment is confirmed—never send a success email while the transaction is still processing.

Test:

- Events emit after business changes commit.
- Side effects do not occur if a transaction rolls back.
- Side effects do not trigger when a request is rejected.
- Late events do not regress state backward.
- Retries do not duplicate side effects.
- Failed side effects are recorded and retried properly.

For asynchronous processing, test both temporary and final states. An API returning `202 Accepted` means the request was queued, not that the task finished.

### Verifying the audit trail

Audit logs trace who performed what action, on which resource, and when. For critical journeys, verify:

- Actor and identity are recorded accurately.
- Action and resource carry accurate identifiers.
- Timestamp and correlation ID link cleanly to related events.
- Sensitive fields are masked or omitted.
- Audit records are not lost upon errors.
- Users lack permission to edit or delete logs outside policy.

Audit logs should reflect actual business events, not merely log that an HTTP request arrived.

## 6. Testing asynchronous flows and intermediate states

### Tracking from acceptance to completion

A journey may return a response before workers complete execution. For instance, a user requests a report export; the API creates a job and returns a job ID; a worker processes data; the system updates status and sends notification when done.

Verify states:

- Accepted.
- Queued / pending.
- Processing.
- Completed.
- Retryable failure.
- Terminal failure or manual intervention needed.
- Canceled if supported by business rules.

Every state must carry meaning and valid transitions. Do not let pending states linger indefinitely without alerts or recovery paths.

### Checking polling, webhooks, and notifications

If the UI polls for status, check polling intervals, retry caps, timeout handling, and stopping once a final outcome arrives. If the system uses webhooks, check signatures, source validation, duplicate events, and out-of-order arrivals.

Notifications should reflect authoritative state. If a job fails, do not send a completion notice. If the outcome remains uncertain, display a processing status rather than guessing success or failure.

### Checking cross-journey retries and idempotency

When requests or events are resent, the journey must not duplicate side effects beyond policy. Test:

- Client resending due to timeout.
- Gateway retrying requests.
- Worker reprocessing after crashing before ack.
- Provider webhooks delivered multiple times.
- Users double-clicking buttons or opening multiple tabs.
- Stale events arriving after newer events.

Use idempotency keys, event IDs, or business keys as designed. Verify repeated identical operations yield one single business outcome and callers receive consistent status.

## 7. Designing oracles for E2E journeys

### Never rely solely on UI messages

A test oracle is the basis for deciding correctness. A strong oracle combines multiple pieces of evidence:

- UI or API responses.
- Authoritative database state.
- Events, queues, or outboxes.
- Side effects observed in sandboxes.
- Audit logs and traces.
- Statuses returned by dependent systems.

For example, after completing payment, verify the transaction succeeded at the sandbox provider, the order sits in paid status, the invoice exists accurately, the event emitted once, and the confirmation email reached the right test recipient.

Do not rely on direct database queries if doing so breaches boundaries or masks API defects. Use public interfaces or approved inspection tools per evidence type. Database queries should supplement oracles only when appropriate and permitted.

### Using condition waits instead of fixed sleeps

For asynchronous jobs, tests should wait for a specific condition within a bounded timeout. Example: wait up to 30 seconds for job status to reach `COMPLETED`; if timed out, fail with the last observed status.

Avoid long fixed sleeps that slow suites, or short sleeps that cause flakiness. Wait conditions need:

- Target state or event to observe.
- Maximum timeout duration.
- Reasonable polling frequency.
- Diagnostic context on timeout.
- Cleanup behavior if the task has not finished.

Deadlines must derive from service commitments and environment traits, not arbitrary values chosen just to make tests pass green.

### Verifying end-to-end invariants

A strong oracle checks invariants at multiple points, not just the final state. Examples:

- Users never access cross-tenant data.
- Transactions are never marked successful prior to confirmation.
- Totals never change outside defined rules.
- Each event ID triggers business effects only once.
- State never moves backward upon late events.
- Rejected actions never generate fake success audits or side effects.

These checks catch transient defects or dangerous intermediate states that end-only checks miss.

## 8. Managing impact and post-test cleanup

### Classifying side effects by reversibility

Before running, classify side effects:

- **Easily reversible:** test data can be deleted, jobs canceled, or caches refreshed.
- **Compensatable:** transactions require refunds, orders require cancellation, or events require compensating actions.
- **Hard or irreversible:** external emails sent, notifications delivered to real people, data shared externally, or real transactions triggered.

Prefer sandboxes, mock accounts, and synthetic data. Execute irreversible side effects only with explicit environments and permissions. Scenarios must specify recipients, scope, limits, and recovery steps if misfired.

### Controlled cleanup

After execution, clean up test-created data by run ID. Consider:

- Primary and linked records.
- Cache keys and search indexes.
- Messages in queues, outboxes, or DLQs.
- Test accounts, sessions, and tokens.
- Created files, reports, or jobs.
- Sandbox transactions and cancelable side effects.

Never delete shared data or data from other runs. When retaining failed-run data for investigation, tag it, restrict access, and enforce retention expiration.

### Ensuring cleanup even when tests fail

Cleanup should run inside teardown hooks or repeatable recovery routines. If a test aborts mid-way, identify which resources may linger and how to locate them by run ID or correlation ID.

Never let teardown hide the primary failure. If both the journey and cleanup fail, report both so data leaks or cross-run contamination are caught.

## 9. Handling errors and negative branches

### Verifying proper rejection behavior

A sound journey not only succeeds on valid inputs, but also rejects properly when conditions fail. Examples:

- Unauthenticated user accesses protected resource.
- External tenant user reads or modifies resource.
- Expired or revoked token used.
- Invalid or missing input data.
- Declined transaction or exceeded limit.
- Business state forbids the requested action.
- Dependent service unavailable.

For each case, verify error codes/messages, data state, audit logs, and side effects. Rejected requests must never create transactions, emit success notices, or escalate permissions unexpectedly.

### Testing timeouts and uncertain outcomes

Timeout does not equal failure. The request may have been processed while the response dropped. For side-effect-producing journeys, query status or use idempotency keys before retrying.

For example, a user clicks pay, the provider succeeds, yet the callback lags. The UI must not push the user to create a second transaction immediately. Verify pending display, reconciliation mechanics, and how the user resumes.

### Testing recovery from mid-journey failures

Deliberately inject faults at safe points in test environments:

- After writing data but before emitting events.
- After consumer performs side effects but before ack.
- After provider completes but before callback is processed.
- After revoking permissions but before cache invalidation.
- When the user closes the browser or drops connection mid-journey.

After recovery, verify data, state, side effects, and resumability. If manual compensation or support steps are needed, verify instructions and permissions.

## 10. Example: account creation, member invite, and subscription activation journey

Suppose a SaaS product lets an admin register, verify email, create a workspace, invite a member, and activate a subscription via sandbox payment.

### Preconditions

- Unactivated test admin account available.
- Dedicated tenant for the run.
- Sandbox email inbox capable of receiving mail.
- Configured test subscription plan and pricing.
- Identity, subscription, payment, and notification services running in test environment.
- Correlation ID or run ID to trace the full journey.

### Steps and evidence

| Step | Action | Evidence to verify |
|---|---|---|
| 1 | Register account | Account created in awaiting-verification state; no active subscription |
| 2 | Open verification link | Valid token accepted; account moves to verified state |
| 3 | Log in | Session created for right account; initial permissions accurate |
| 4 | Create workspace | Tenant created and linked to right owner |
| 5 | Invite member | Invitation linked to right tenant, email, and role; sandbox email sent once |
| 6 | Member accepts | Member added to right tenant; cannot access other tenants |
| 7 | Select plan and pay via sandbox | Transaction holds right amount, currency, and reference; status not marked successful prematurely |
| 8 | Receive payment callback | Signature and status verified; duplicate callbacks create no duplicate transactions |
| 9 | Activate subscription | Subscription linked to right tenant and term; audit log records right actor |
| 10 | Re-read state | UI, API, and authoritative data source align within defined bounds |

### Error branches to supplement

- Verification link expired or already used.
- Invite email fails to send or invitation already exists.
- Member accepts invitation after revocation.
- Admin loses permissions during setup.
- Payment declined or callback delayed.
- Callback delivered multiple times.
- Subscription activation service temporarily unavailable.
- User closes browser after payment completes.
- Member attempts cross-tenant data access.

For every branch, verify final state and side effects. For instance, declined payment must neither activate the subscription nor send a success confirmation email. Duplicate callbacks must not generate multiple invoices or double-extend terms.

## 11. Stability, diagnosability, and pipeline execution

### Keeping E2E scenarios reliable

E2E tests are sensitive to networks, environments, data, and external services. To reduce flakiness:

- Use isolated data per run.
- Wait on business conditions rather than fixed seconds.
- Use stable locators and APIs, avoiding brittle UI details.
- Bound external dependencies via sandboxes or targeted test doubles.
- Clarify the test's own retry criteria; never retry infinitely to mask bugs.
- Collect traces, logs, screenshots, and state on failure.
- Clean up data by run ID so executions do not collide.

Never ignore an important test just because it fails intermittently. Classify failures as product, environment, data, or test harness; assign owners and deadlines.

### Partitioning execution tiers

Suggested organization:

| Tier | Scope | Purpose |
|---|---|---|
| Pull request | Few core, fast, stable journeys | Catch blocking regressions early |
| Post-integration | Multi-service and permission journeys | Verify cross-component contracts and state |
| Pre-release | Representative E2E suite, error branches, and side effects | Support release decisions |
| Scheduled or post-deploy | Smoke checks, synthetic transactions, and operational signals | Detect degradation in live environments |

You do not need to run every lengthy scenario on every change. Select by risk, feedback time, and isolation capability. Critical security or payment scenarios may run across multiple tiers.

### Reporting actionable failures

A failure report must state:

- Run ID, application version, and environment.
- Test identity, role, and tenant.
- Journey, failing step, and preconditions.
- Relevant sanitized requests/responses or events.
- Observed data state and side effects.
- Correlation ID, traces, and logs.
- Cleanup status.
- Failure classification and owner.

Reporting "step 5 failed" is useless for investigation without system data and state context.

## 12. Common mistakes

- **Checking only success notices:** fails to prove business state persisted properly.
- **Using admin accounts for every scenario:** hides authorization and tenant isolation bugs.
- **Checking permissions only in UI:** misses unprotected backend APIs.
- **Skipping post-journey data checks:** misses duplicate, missing, or mislinked records.
- **Ignoring side effects:** emails, events, invoices, or inventory updates may be wrong despite accurate UI.
- **Treating `202 Accepted` as completion:** async work may still be pending or failing.
- **Skipping retry and idempotency checks:** repeated requests can duplicate side effects.
- **Sharing data and accounts:** introduces order dependencies and unstable outcomes.
- **Using fixed wait durations:** slows tests or makes them flaky under load variance.
- **Failing to identify authoritative data sources:** lagged replicas get mistaken for bugs or falsely accepted.
- **Skipping cleanup after failures:** leaves orphaned accounts, transactions, or messages hurting later runs.
- **Triggering real unintended side effects:** impacts real users or external systems.
- **Lacking cross-component evidence:** obscures whether defects lie in auth, data, queues, or providers.

## 13. Deliverables required before finalizing journey tests

An adequate system and E2E test plan should include:

1. **Journey description:** actor, entry point, exit point, business steps, and participating components.
2. **Identity and permission matrix:** roles, tenants, account states, and permitted/denied actions.
3. **Preconditions and initial data:** fixtures, starting states, unique IDs, and authoritative data sources.
4. **Main scenarios and error branches:** success, denial, timeout, retry, cancellation, and recovery.
5. **Oracles:** UI/API responses, persisted data, events, audit logs, and side effects.
6. **Async completion criteria:** final states, wait deadlines, and convergence conditions.
7. **Side-effect plan:** sandboxes, test recipients, expected counts, and compensation steps.
8. **Environment and configuration:** versions, feature flags, dependencies, accounts, and permissions.
9. **Observability and diagnostics:** run ID, correlation ID, logs, traces, screenshots, and failure states.
10. **Cleanup and recovery:** resources to delete, data kept for investigation, and orphan handling.
11. **Traceability and ownership:** objectives, risks, runner, investigator, and approver.
12. **Limitations and residual risks:** simulated components, unverified side effects, and environment gaps.

Before execution, review:

- Does the journey start and end with clear business conditions?
- Do identities and permissions represent real roles?
- Are valid permissions, denied permissions, and mid-session permission changes all tested?
- Are before/after data states traceable and verified at authoritative sources?
- Do side effects match expected content, recipients, counts, and ordering?
- Do asynchronous states have wait deadlines and completion criteria?
- Are timeouts, retries, duplicate events, and mid-way errors tested?
- Are environments and data isolated, safe, and cleanable?
- On failure, do logs, traces, and state suffice for investigation?
- Are test limitations recorded before release decisions?

Testing journeys with authentication, data, and side effects produces meaningful evidence when the team verifies actor, permissions, final state, and generated impacts together. Update scenarios whenever authentication rules, permission models, data schemas, integrations, or journeys evolve so E2E results continue reflecting real user experiences and business effects.
