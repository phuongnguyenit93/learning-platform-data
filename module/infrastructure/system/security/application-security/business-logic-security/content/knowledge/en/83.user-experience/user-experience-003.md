# Safe retry guidance

In the **User Experience** chapter, safe retry guidance helps users continue an operation after a connection drop, timeout, or business rejection without accidentally creating additional effects. For payments, refunds, request approvals, or promo redemptions, a "Retry" button lacking semantics can cause users to send multiple distinct commands when they only want to know the outcome of an earlier one.

This is a business logic security concern. The interface must accurately reflect the state known by the system, while the server must protect object-level permissions, invariants, the state machine, transactions, and idempotency. Disabling buttons on screen only assists UX; it does not replace those controls.

This lesson focuses on how to determine when retrying is allowed, what to retry, what wording to guide with, and when to switch to checking status or re-confirming intent.

## 1. Users want to continue one intent, not create another command

Suppose a user confirms a payment of 250,000 VND. The server executes it, but the response is lost. The interface displays "Error, try again" while generating a new idempotency key on every click. The user may be charged again even though they only wanted to finish the original transaction.

A safe design must distinguish:

| Concept | Example | Lifecycle |
|---|---|---|
| Business intent | Paying for an order with the confirmed amount | Remains unchanged when merely seeking the outcome or resending the same command |
| Submitted command | Immutable payload, idempotency key, and defined scope | Not silently modified between attempts |
| Submission attempt | Initial request or a retry attempt | There may be multiple attempts for the same command |
| Server-side operation | Tracking record for execution and outcome | Serves as the lookup source per system contract |

Clicking again after a timeout usually still belongs to the same intent. Conversely, changing the recipient, modifying the amount, or accepting a new quote may represent a different intent, requiring review and proper identification.

Do not automatically conclude two requests share the same intent merely because they have the same amount. Also do not treat every click as a new intent. The linkage must be designed into the workflow and verified by the server.

## 2. Timeout does not mean the operation failed

Failing to receive a response can occur at multiple points:

```mermaid
sequenceDiagram
    participant U as User
    participant UI as Interface
    participant API as Business Service
    participant DB as State Store
    U->>UI: Confirm an intent
    UI->>API: Send command with key K1
    API->>DB: Commit effect and receipt
    API--xUI: Response fails to reach client
    UI->>UI: Outcome unknown
    U->>UI: Check status
    UI->>API: Look up or resend K1 per contract
    API-->>UI: Outcome of the same operation
    UI-->>U: Completed, no new command created
```

The client must not infer that not receiving a response means the server did nothing. Similarly, the user closing the page or the client aborting the request wait does not mean the server cancelled the command.

At least the following states need to be distinguished:

| Known state | Meaning | Next step |
|---|---|---|
| Confirmed success | Reliable completion outcome exists for the command | Display outcome, create no further effects |
| Accepted, processing | Operation exists without a final outcome yet | Track status |
| Outcome undetermined | May or may not have executed | Reconcile or retry same command if contract supports it |
| Rejected, confirmed not applied | Business conditions do not allow it | Fix valid conditions and review intent |
| Technical error, confirmed not applied | No effect within defined scope | Retry according to command conditions |
| Insufficient access permission | Caller is not allowed to continue or view outcome | Enforce permission boundaries, do not guess old command outcome |

A permission-denied response does not prove the operation never succeeded. The user may have just lost permission while the old command already completed. The interface should not turn this case into an invitation to re-execute under another account.

## 3. Contract between interface and server

The interface cannot deduce safe retries solely from HTTP statuses or error wording. The server should provide stable codes, execution state if known, and recovery guidance within permitted scope.

Example of a running operation:

```json
{
  "code": "OPERATION_RESULT_PENDING",
  "operationId": "op-832",
  "operationState": "PROCESSING",
  "statusVersion": 2,
  "recovery": {
    "action": "CHECK_STATUS",
    "retryMode": "STATUS_ONLY",
    "nextCheckAfterMs": 2000
  },
  "correlationId": "srv-corr-27a"
}
```

This is an illustrative contract. `nextCheckAfterMs` is guidance for status checks, not permission to execute another command. If the server lacks a durable operation or does not know the outcome, it should not fabricate an operation ID or a processing state.

Finite recovery modes can be defined:

| Mode | Meaning |
|---|---|
| `STATUS_ONLY` | Only look up existing operation; send no additional write commands |
| `SAME_COMMAND` | Permitted to resend same key and payload per API guarantees |
| `REVIEW_REQUIRED` | Must reload information and review intent before continuing |
| `NO_AUTOMATIC_RETRY` | No automatic retry is supported for this scenario |

The names above are design choices, not mandatory standards. Publish clear meanings and behavior when the client encounters an unrecognized code. For sensitive operations, do not default unknown codes to resending.

`retryMode` also does not replace server-side guards. Every retry attempt must still be authenticated, checked for object-level permissions, and uphold invariants. A tampered client can ignore any on-screen guidance.

## 4. Decision table: when to retry, when to check status?

| Scenario | Appropriate UI behavior | What to avoid |
|---|---|---|
| Truly read-only query hits transient error | May retry boundedly after auth and per contract | Do not assume every GET endpoint has no side effects |
| Timeout after sending write command | Check status; or resend same command if API guarantees safety | Generating a new key because no response arrived |
| Background job accepted | Track operation | Showing completed when only queued |
| Idempotency key conflicts with payload | Stop automatic sending; check key-intent binding | Rotating keys automatically to bypass conflict |
| Object version is stale | Reload and require reviewing relevant details | Auto-incrementing expected version and resending sensitive action |
| Quote changed | Fetch new quote and let user confirm if needed | Silently accepting a price different from initial intent |
| Not yet approved | Guide toward approval flow if permitted | Trying another endpoint or adding an approved flag |
| Login session expired | Re-authenticate, verify same account and tenant, then recover by status | Sending old command into a different identity context |
| Rate limit exceeded | Wait as guided then continue within retry budget | Sending from multiple tabs or generating new keys to evade limits |
| Permission revoked | Show appropriate message and halt unauthorized access path | Using stale receipt or URL to bypass permissions |
| Successful receipt already exists | Display outcome of old operation | Treating replay as failure and sending a new intent |

HTTP 5xx, 429, or network errors do not by themselves prove an operation was not applied. Even if one attempt is blocked early, the corresponding command might already have been executed by a previous attempt. Decisions must rely on operation state and the API contract.

For same-command retries, an undetermined outcome does not always require waiting for the user. If the server provides appropriate idempotency guarantees and allows it, the client can automatically resend the same key and payload within explicit bounds. What is unsafe is assuming that guarantee when the API does not provide it.

## 5. Evidence-based UI state design

An illustrative model:

```mermaid
stateDiagram-v2
    [*] --> REVIEW
    REVIEW --> SUBMITTING: Confirm and send one command
    SUBMITTING --> SUCCEEDED: Success outcome received
    SUBMITTING --> PENDING: Accepted, not yet finished
    SUBMITTING --> UNKNOWN: Response lost or outcome unclear
    SUBMITTING --> NOT_APPLIED: Rejected or error confirmed not applied
    PENDING --> CHECKING: Check status
    UNKNOWN --> CHECKING: Reconcile
    CHECKING --> SUCCEEDED: Completion outcome
    CHECKING --> PENDING: Still processing
    CHECKING --> UNKNOWN: No conclusion yet
    CHECKING --> NOT_APPLIED: Confirmed not applied
    NOT_APPLIED --> REVIEW: Review conditions and intent
```

The diagram omits permission branches for readability. If viewing the operation is not permitted, the interface needs a dedicated access-blocked state; do not classify it as `NOT_APPLIED`.

Important principles:

- `SUBMITTING` means waiting for submission result, not succeeded.
- `PENDING` requires evidence of acceptance; `UNKNOWN` reflects lack of conclusion.
- `SUCCEEDED` for a completed command must not be downgraded to failure by a late-arriving network error.
- Leaving the page does not automatically trigger a cancellation transition on the server.
- Progress percentages should only appear when backed by real data; a spinner should not be misrepresented as a fake completion percentage.

### 5.1. Out-of-order responses

Suppose the first attempt succeeds, but its response is slow. A subsequent status check times out and is processed by the UI first. When the success response from the first attempt arrives, it can still be valid evidence of the operation's outcome.

Do not rely solely on client-side request sequence numbers to decide which response reflects the newer business state. Match against operation ID, context, state, and server-issued state version if available.

If the server provides a `statusVersion` that increments with operation changes, the client can use it per contract to avoid applying stale snapshots. Without such ordering guarantees, at minimum do not downgrade a confirmed final outcome to "unknown" solely due to an older or less informative network observation.

The current snapshot of an order and the outcome of a command are also two different kinds of data. A previously successful payment command does not mean every field on the current order remains identical to the time of payment.

## 6. Keeping the command unchanged on retry

When a user confirms an intent, the client can construct an immutable command record:

```text
SubmittedIntent:
    clientIntentReference
    boundAccountContext
    boundTenantContext
    action
    idempotencyKey
    immutableCommand
    localCommandFingerprint
    operationId if known
    latestKnownOperationState
    retryBudgetState
```

This is a client-side data model. `localCommandFingerprint` only helps catch accidental client-side modifications; the server must compute a trusted fingerprint independently and enforce its own constraints.

### 6.1. One intent, one key within supported scope

Each attempt of the same command reuses the key and payload. A per-request correlation ID can be new for investigation, without turning it into a new business command.

If modifying the amount, recipient, object, or meaningful expected version, do not continue sending under the bound key. First determine the outcome of the old intent and verify whether the change constitutes a valid new intent.

While the old operation's outcome is unclear, the user may be allowed to edit a separate draft if the product supports it. The draft must not silently replace the immutable payload being retried. Submitting the draft as a new command must follow rules regarding the old operation and confirm the new intent.

### 6.2. Reloading or closing the app must not lose reconciliation capability

Minimal references such as operation reference, key, or necessary linkage data may be stored to resume after reload, aligned with sensitivity and storage policies. Do not default to storing full payment bodies, personal data, or login tokens in client storage.

If only the operation ID is stored, re-authentication and reading status from the server may be required before restoring the screen. If the payload must be retried, there must be a way to restore the exact submitted content; do not assemble a command from modified current form fields.

Local data can be tampered with or lost. It assists UX, not as an authority source or sole proof that a command has not executed.

### 6.3. Switching accounts or tenants must switch UI context

A pending operation of account A must not automatically appear with full details when the user logs into account B. Poll or retry tasks must stop or be detached from the display context upon switching accounts, tenants, or logging out.

Do not resend account A's command under account B's identity. Idempotency namespaces may differ, causing the same key to no longer protect the same operation. The server still needs business invariants, but the UI must avoid creating this wrong path from the start.

When restoring the right context, re-verify current permissions before displaying details or continuing. Do not treat cached data as permanent read authority.

## 7. Guiding with concrete wording and actions

Messages should state what is known and offer an appropriate next step. Do not blame the user or assert failure when the outcome remains ambiguous.

| Scenario | Illustrative wording | Primary action |
|---|---|---|
| Payment outcome unclear | "Payment outcome could not be determined. Please check status before sending a new command." | Check status |
| Operation accepted | "Request has been received and is being processed." | View progress |
| Retry received prior success | "Payment completed. This is the result of your previous request." | View details |
| Object version changed | "Information has changed. Please review before confirming." | Load new info |
| Quote no longer valid | "Quote has changed. Please check the new price before continuing." | View quote |
| Confirmed not executed, retry permitted | "Action was not executed. You can retry the same request." | Retry request |
| Lacks permission to continue | "You cannot continue this action right now." | Permitted support guidance |

The sentences above are only appropriate when the server provides the corresponding basis. Do not show "action was not executed" merely because JavaScript caught a connection error.

### 7.1. Buttons must accurately describe what they will do

"Check status" must not silently call an endpoint that creates a new payment. "Retry request" must preserve the exact key and payload when required by contract. "Create new request" must make clear that a distinct intent is being created.

On the review screen, display enough object, amount, recipient, or scope details for the user to confirm. Do not parse a translated error message back into an amount for the next request; command data must retain typed, deterministic sources.

There is no need to force users to re-confirm every retransmission of the same idempotency-protected command. Re-confirmation is valuable when business conditions or intent have changed, rather than adding friction to a technical retry with unchanged content.

### 7.2. Avoid dead ends when self-reconciliation is impossible

If status cannot be retrieved, the UI should preserve the undetermined notice, allow checking later, and provide a safe support reference code. Do not turn exhausting the automatic retry budget into a business failure conclusion.

Support guidance should not ask users to send tokens, cookies, or authentication credentials. Correlation IDs or operation IDs are references; support staff must still be authorized to read the related info.

## 8. Automatic retry limits and system load

Even when retries do not create duplicate effects, sending too many can still overload authorization services, databases, and receipt stores. Budgets are needed for attempt count, total duration, and concurrent in-flight requests.

An illustrative backoff formula:

```text
cap(k) = min(maxDelay, baseDelay * 2^k)
jitterDelay = random(0, cap(k))
actualDelay = max(serverMinimumWait, jitterDelay)
```

`k` is the number of scheduled retries per client convention. Jitter prevents many clients from resending simultaneously. If the server-supplied minimum wait exceeds the remaining automatic budget, stop automatic retries and show the next step; do not use the client cap to send earlier than the server's required wait.

Limits should include:

- Maximum retry attempts for a command per client policy.
- Total automatic recovery duration.
- At most one in-flight submission of the same command per client controller.
- Status polling cadence independent of write command retries.
- Stopping or pausing when offline, switching context, or losing permission.
- Recovery policy when coming back online, avoiding bursting all stale commands at once.

Client-side limits serve UX and load reduction. The server still needs rate limits, quotas, and anti-abuse controls because clients can be modified or multiple devices can send concurrently.

### 8.1. Avoid multiplying retries across layers

If the UI, SDK, and gateway each attempt up to three sends per incoming call, the worst case can generate 27 attempts downstream. Even if idempotency blocks duplicate effects, processing costs multiply.

It must be clear which layer owns retries, which layers only forward errors, and what the overall budget is. Internal retries within one handling pass should not be presented as multiple new user intents.

### 8.2. Multiple tabs or multiple devices

Clients can coordinate across tabs to avoid duplicate sends, but this mechanism is only assistive. Tabs can crash, local locks can expire, or another device can send at the same time.

Do not rely on an `isSubmitting` variable in the browser to prove an operation executes only once. Key bindings, business intent, object versions, and server-side transactions must hold true when multiple requests genuinely run concurrently.

## 9. An illustrative retry controller

The pseudocode below describes only client decisions; it is not complete Java or JavaScript code:

```text
onRetryRequested(intent, activeContext):
    require intent.belongsTo(activeContext)

    if intent.latestKnownState == SUCCEEDED:
        showExistingResult(intent)
        return

    if intent.requiresReview:
        openReviewUsingFreshAuthorizedData(intent)
        return

    if intent.hasRequestInFlight:
        showCurrentProgress(intent)
        return

    if intent.recoveryMode == STATUS_ONLY:
        scheduleBoundedStatusCheck(intent)
        return

    if intent.recoveryMode != SAME_COMMAND:
        showReconciliationOrSupport(intent)
        return

    if not withinSupportedRetryWindow(intent):
        showReconciliationOrSupport(intent)
        return

    require immutableCommandStillMatches(intent)
    require retryBudgetAllowsAnotherAttempt(intent)

    send(
        payload = intent.immutableCommand,
        idempotencyKey = intent.originalKey,
        requestCorrelation = newAttemptCorrelation()
    )
```

`immutableCommandStillMatches` only prevents client bugs. It does not make the data trusted by the server. Incoming requests must still be authenticated and fully re-verified.

Retry window expiration must rely on server-supported contracts and appropriate tracking data. If it is unknown whether the guarantee still holds, do not treat the key as fresh to re-execute. Switch to reconciliation or appropriate support guidance.

When receiving a response, the controller must verify it belongs to the right context and operation, then update state based on evidence. Do not apply an old account's response to a new account's screen. Also do not discard a valid success outcome just because it arrived from an attempt with a smaller sequence number.

## 10. Cancellation is a separate business operation

Users may want to stop waiting, leave the page, or cancel the operation. These three actions differ:

| Action | What is actually requested |
|---|---|
| Stop waiting on client | Do not continue waiting for response on current screen |
| Leave page | Close or switch interface |
| Submit cancel command | Request server to transition operation per cancellation rules |

Only the third action can lead to system cancellation, if the operation is still in an allowed state. The server may have passed the commit point or an external party may already have accepted the effect.

Do not display "Cancelled" immediately when the user closes a submitting dialog. If a cancel command has been sent without conclusion yet, a "Cancellation requested" state and continued lookup may be needed.

Cancel commands also need object-level permissions, anti-duplication, and appropriate version control. In a race between completion and cancellation, the response must reflect whichever transition actually won. Do not retry the original command just because the cancel command was rejected; determine the operation's state first.

If compensation occurs after an effect has already happened, the UI needs to describe that process separately. Undergoing compensation does not mean never executed.

## 11. Accessibility, sensitive info, and observability

### 11.1. Status must be understandable without relying solely on color

Display status in clear text, with specific action labels and keyboard support. During polling updates, avoid repeatedly stealing focus or repeating announcements that disrupt usability.

Announcements for assistive technologies should reflect meaningful changes, such as from processing to completed, rather than re-reading the same sentence on every poll. Do not rely solely on red or green to distinguish failure and success.

Message wording may change, but status codes and client logic must remain stable per contract. Do not branch by searching for the word "retry" inside a localized string.

### 11.2. Display only information within current permissions

Recovery screens must not become a backdoor to read data after permission is lost. Recent operations lists, push notifications, previews, and cached data all need to be evaluated under the appropriate account context.

An operation ID is a reference, not an authorization secret. Do not embed login tokens into shareable links so users can conveniently resume an operation.

### 11.3. Observe UX without turning metrics into an identity store

Events such as starting reconciliation, completing via replay, exhausting retry budget, or users leaving the screen while pending can be tracked. However, "left screen" must not be counted as a cancelled or failed operation.

Metrics should use bounded dimensions like action and status group. Do not put operation IDs, user IDs, or idempotency keys into labels of every time series. When investigating a specific attempt, use access-controlled logs or traces with minimal data.

Distinguish retry requests from successful business effects. One operation with five submission attempts but only one commit is not five transactions. Conversely, low request counts do not prove absence of duplicate effects if the server handles them improperly.

## 12. Testing retry guidance alongside abuse scenarios

| Scenario | UI expectation | Server and data expectation |
|---|---|---|
| Double-click on same intent | Does not create two unintended intents | Same command does not create effect twice |
| Commit succeeds but response lost | Shows undetermined then reconciles or replays safely | Receipt links to single effect |
| Timeout before knowing outcome | Does not declare definite failure | Does not guess unfounded rollback |
| Operation running | Primary button checks status, creates no new command | Retry does not multiply jobs |
| User edits form while old command unclear | Separates draft from submitted command | Retry payload still matches fingerprint |
| Quote changed | Requires viewing and confirming new price if needed | Does not accept arbitrary client price |
| Expected version is stale | Reloads and reviews intent | Does not silently overwrite newer version |
| Insufficient approval | Guides toward valid flow within current permissions | Does not bypass state machine |
| Old key with different payload | Stops automatic retry, explains conflict | Does not execute new payload under bound key |
| Logout or tenant switch while polling | Stops or detaches task from current context | Does not read or send cross-scope commands |
| Re-login to same account after losing permission | Displays appropriate access state | Receipt does not restore old permission |
| Reload while operation pending | Restores reference and reads permitted status | Does not create new key merely due to lost in-memory state |
| Stale success response arrives after new timeout | Does not downgrade confirmed outcome to failure | Matches right operation and state version |
| Multiple tabs or devices submit concurrently | UI discourages creating extra commands | Invariants and unique constraints hold true |
| Client offline then online | Does not burst stale retries unboundedly | Quotas, permissions, and deadlines still checked |
| Server requires waiting longer than auto budget | Stops automatic retry and shows next guidance | Does not send before minimum wait threshold |
| User closes page or aborts waiting | Does not claim business cancellation | Operation may proceed per actual state |
| Cancel and completion run concurrently | Displays confirmed winning transition | No two conflicting conclusions for same version |
| Receipt past supported replay window | Switches to reconciliation, does not treat as new command | Does not re-execute without basis |

Network tests should inject interruptions at different boundaries: before server receipt, after acceptance, after commit, and before client receives response. The same timeout symptom in the UI can correspond to different business outcomes.

Directly verify effect counts, receipts, versions, and business events. Only checking that a button was disabled or a message appeared does not prove retry safety.

For UI race conditions, control response ordering to prove no cross-context updates or downgrades of final state occur. For server concurrency, make requests genuinely contend on the same initial condition and verify invariants afterward.

## 13. Design completion criteria

Safe retry guidance must clearly answer:

- Is the user continuing the same intent or creating a new one?
- Does the system already know the operation succeeded, was not applied, is running, or has an undetermined outcome?
- Will the displayed button check status, resend the same command, or start a different command?
- Are key, payload, and account context kept consistent across reloads, multiple tabs, and re-authentication?
- When price, permissions, approvals, or versions change, does it return to a valid review step?
- Are automatic retries bounded and coordinated with other layers?
- Does the UI guidance match actual server guarantees for idempotency, transactions, and invariants?

A good retry experience helps users understand what is known, continue the right operation, and avoid being forced to guess. Safety comes from combining clear guidance with business constraints enforced consistently on the server.
