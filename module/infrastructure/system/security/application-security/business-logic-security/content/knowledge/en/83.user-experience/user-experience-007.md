# User visible audit context

## 1. How do users need to understand business history?

A history line like "Updated" is rarely enough to explain what just happened. Users may need to know who approved, what amount changed, whether the action was performed directly or via delegation, and whether the outcome is complete or still pending.

**User visible audit context** is a curated set of audit information presented to an authorized viewer to help them understand the origin and progression of a business action.

In business logic security, this context supports:

- Recognizing price, permission, or state changes the user did not perform.
- Verifying whether an approval came from the appropriate person.
- Distinguishing submitted commands, committed effects, and steps still processing.
- Avoiding resubmitting an action merely because the outcome is not yet visible.
- Providing information to request support or report anomalies.

A user-facing history is not a verbatim copy of internal logs. It is an **access-controlled view** that preserves business truth while stripping details the viewer is not permitted to know.

Displaying history does not replace permission checks, business invariants, transactions, or idempotency. A system must still block invalid actions regardless of whether the user reads the history.

## 2. Walkthrough scenario: history of a refund request

Suppose refund `R-420` belongs to tenant `t-a` for `750,000 VND`. The workflow requires an approver independent of the creator and only pays out after valid approval.

A history could be presented as follows, if the viewer has permission to see the corresponding details:

~~~text
Refund request R-420
Current status: Payment processing

09:00 — Lan created refund request
Amount: 750,000 VND

09:05 — Minh approved request
Approved amount: 750,000 VND

09:05 — System moved request to payment processing step
Payment outcome not yet confirmed
~~~

This history answers basic questions:

- Lan is the creator, Minh is the approver.
- Which amount the approval applied to.
- Approval occurred, but payment is not necessarily completed.
- Automated steps are not misattributed as user actions.

If the payment command is retried due to a timeout, the UI should not append multiple "Refunded" lines as if multiple successful effects occurred. If the partner later confirms the command, the message must reflect the exact confirmation content without promising when funds become available in the recipient's account.

A blocked self-approval attempt might also exist in internal audits. Whether the creator, customer, or other staff can see that attempt is a decision about permissions and display purpose, not a default that everyone sees everything.

## 3. Separate current state, history, and internal evidence

Three information sources are often mixed up:

| Component | Main question | Key requirement |
|---|---|---|
| Current business state | Which step is the object currently in? | Sourced from the authoritative state store |
| User-viewable history | Which activities are permitted to be shown to this viewer? | Filtered by permissions, conveying accurate meaning and origin |
| Internal audit | How did decisions and effects occur? | Detailed evidence, integrity, and appropriate investigative access |

### 3.1. Do not infer current state solely from the last line

History may be built asynchronously. The database has transitioned state, but the projector has not yet updated the new activity line.

If the UI takes the timeline's last line as the sole state, users might see "Pending approval" even though the action already committed. Conversely, a "submitted" line does not prove approval.

There should be a clear contract between current state and history. When the two have differing freshness, the interface needs to reflect the difference rather than guessing.

### 3.2. Do not call a restricted view the full audit

A user may only be permitted to see certain event types, a time range, or partial actor details.

A heading like "Activities you are permitted to view" is more accurate than "All system evidence" when the scope is incomplete.

There is no need to announce that a secret investigative event is hidden. Describe the valid scope without leaking the existence of sensitive data.

### 3.3. History does not by itself prove real human intent

A record indicates the system processed an action under an authenticated identity. It does not by itself prove the account owner was actually at the device or consented if the account was compromised.

Do not add labels like "Non-repudiable" or "Definitely performed by you" merely because a user ID exists. Users need a way to report unrecognized activity.

## 4. What should an activity item contain?

| Information group | Useful content | Limits to consider |
|---|---|---|
| Action | Created request, changed price, approved, cancelled | Business name, not SQL statements or function names |
| Object | Related request or order | Identify and link only within viewable scope |
| Actor | User, delegated staff, or system | Display per permissions, do not misattribute principal |
| Time | When the activity occurred | Distinguish from receipt or page-render time |
| Outcome | Committed, rejected, processing, undetermined | Do not assert success prematurely |
| Change details | Necessary before/after values | Only fields and values permitted for disclosure |
| Context | Executed via delegation, appropriate approval flow | Do not leak grants, tokens, or sensitive signals |
| Reason | Actor-entered reason or public reason code | Distinguish self-reported statements from verified facts |
| Lookup | Activity code or support path | Do not turn codes into access permissions |
| Links | Original activity, corrections, or related outcomes | Re-verify permissions on every open |

Not every item needs every field. A "System moved to payment processing" item does not need to display internal workload names, hosts, or trace IDs.

### 4.1. Use stable business wording

Display "Minh approved refund request" rather than "UPDATE refund status=2."

Status codes may change across implementations. Historical meaning must be preserved, or translated via appropriately versioned readers.

A `PAYMENT_SUBMITTED` event must not be changed to "Refunded" just to make the UI shorter. Wording must preserve exact completion levels.

### 4.2. Amount changes must include units

Example:

~~~text
Refund amount changed
Before: 700,000 VND
After:  750,000 VND
~~~

The UI must use the currency and unit conventions of the source data. Do not recalculate from formatted strings or omit units, causing currency confusion.

If the viewer lacks permission to see the old amount, do not send it to the browser and merely mask it in the UI.

## 5. Presenting actors and delegation relationships accurately

### 5.1. Direct operations

Example:

~~~text
Minh approved the request.
~~~

This message is only appropriate when the audit identifies Minh as the actor under the system's identity model and the viewer is permitted to see that name.

Do not take names from a client-supplied `actorName` field. Identity must be bound to the server-verified principal.

### 5.2. Operations via support staff

Suppose `support-9` acts on behalf of `customer-42` during a valid support session.

If only "Customer changed request" is shown, the history misattributes the action to the customer.

An appropriate presentation when permitted:

~~~text
Support staff Ha updated information on behalf of customer.
Performed during an authorized support session.
~~~

If staff names are not disclosed to this viewer group:

~~~text
Support staff updated information on behalf of customer.
~~~

Restricting identity must not distort actor nature. Do not turn staff into the customer, nor turn a user into "System" merely to avoid showing a name.

Details such as grant IDs, granular permission scopes, or support session credentials usually do not need to appear on user timelines.

### 5.3. Automated activities

A scheduler or worker should not be attributed to a default admin account.

It can display:

~~~text
System automatically moved request to reconciliation step.
~~~

Component names should serve user comprehension. Do not expose service accounts, host addresses, or deployment topology without a permitted purpose.

If an automated activity stems from a user request, it can link to the original request within permission scope instead of claiming the user directly executed every technical step.

### 5.4. Renamed or no-longer-visible accounts

History should not be resolved solely by current email or name. An email may be recycled for someone else.

Audits must bind to stable identifiers. Views can use the name at action time, current name, or a pseudonymized label per policy. The choice must be consistent and never conflate two individuals.

If an identity is no longer permitted to be displayed, use an appropriate label such as "Identity no longer visible." Do not fabricate names, and do not reattribute an old actor to a new account sharing the same email.

## 6. History view permissions are object- and data-level permissions

Having read permission on an order does not necessarily mean having read permission on all audit information related to it.

For example, customers can see status and amounts, but must not see investigative notes or internal staff assignment details.

Multiple permission layers must be considered:

~~~text
Authenticated viewer
    -> right tenant or access scope
    -> permitted to view object
    -> permitted to view activity type
    -> permitted to view each field group
    -> permitted to open related resources or exports
~~~

### 6.1. Server-side verification

History endpoints must verify permissions on the requested object. Swapping `refund ID` in the URL must not leak another tenant's history.

Using UUIDs, unguessable codes, or separate public IDs does not replace permission checks. Activity codes are also not bearer tokens granting view access.

Do not download the entire audit to the client and filter by role in JavaScript. Data already sent can still be inspected via network tools.

### 6.2. Re-verify on next pages and detail views

Cursors, "Load more" buttons, or links to an activity do not grant permanent permission.

When a user switches tenants, has permissions revoked, or switches delegation mode, subsequent queries must apply the new context under the system's permission model.

Cursors should have integrity protection and be bound to appropriate query scopes. Do not accept a cursor from another object and assume it was pre-authorized.

### 6.3. Filter event existence as well

Hiding the content of an investigative note while still showing "An investigative note was created" can leak sensitive information.

For each event type, decide:

- May the existence of the activity be disclosed?
- If yes, which fields are displayed?
- How detailed may the actor and reason be?
- Which links are provided?

Do not assume stripping a few fields from JSON suffices in every case.

### 6.4. Totals and gaps can also leak information

If a user sees 3 events while the API returns `totalCount` as 10, they can infer additional hidden activities exist.

Similarly, internal sequences or contiguous ID lists can expose unnecessary history structure.

Pagination and totals should be defined over the permitted view, or omit totals if unnecessary. Do not send internal statistics and rely on the UI to ignore them.

## 7. Designing a public view from audit data

An illustrative architecture:

~~~mermaid
flowchart TD
    A["Business change and event in same transaction"] --> B["Outbox or committed event source"]
    B --> C["Internal audit and activity data"]
    C --> D["Candidate view linked to source"]
    D --> E["Verify viewer's current permissions"]
    E --> F["Filter events and fields by object and role"]
    F --> G["Map action name, actor, and safe data"]
    G --> H["User-facing history API"]
    H --> I["Timeline or activity detail page"]
~~~

The diagram focuses on successful events. Rejections or errors may need a separate write path so they are not lost on rollback; they are included in the view only when policy allows.

### 7.1. The view is derived data

A read model may be stored for fast search and pagination. However, it must not become an independent source claiming an effect occurred without linkage to authoritative data.

Maintain internal linkage from activity items to source events or business effects. This linkage aids reconciliation when a projector misbehaves or the view needs rebuilding.

There is no need to send trace identifiers, broker offsets, or log storage locations to users.

### 7.2. Avoid creating multiple items for the same event

Publishers and consumers may deliver duplicates. Re-receiving a committed event must not create an extra successful approval line.

Read models need appropriate identifiers and deduplication constraints, such as on the source event and generated item type. If one effect emits multiple technical events, determine which event creates the business activity.

Do not collapse all events sharing a command into one line if the command truly has distinct steps, such as approval and payment confirmation.

### 7.3. Do not freeze permissions when building the view

If a projector once allowed a role to see data, that does not mean everyone in that role can always view it later.

Data can be pre-processed, but serving results must enforce current permissions and the designed revocation model. A JSON blob built for an administrator must not be reused for a customer.

Caching must also consider viewer scope and relevant permission conditions. Caching solely by `refund ID` is insufficient if different viewer groups see different fields.

## 8. Activity display API contract

An illustrative response for someone permitted to see the approver's name and amount:

~~~json
{
  "resource": {
    "reference": "R-420",
    "currentStatus": "PROCESSING_PAYMENT"
  },
  "view": {
    "titleKey": "refund.activity.visible_history",
    "generatedAt": "2026-11-22T02:10:00Z",
    "historyStatus": "AVAILABLE"
  },
  "items": [
    {
      "activityId": "activity-7d42",
      "type": "REFUND_APPROVED",
      "occurredAt": "2026-11-22T02:05:00Z",
      "actor": {
        "kind": "PERSON",
        "displayName": "Minh",
        "actingMode": "DIRECT"
      },
      "result": "APPLIED",
      "details": {
        "approvedAmountMinor": 750000,
        "currency": "VND"
      }
    },
    {
      "activityId": "activity-8a16",
      "type": "PAYMENT_PROCESSING_STARTED",
      "occurredAt": "2026-11-22T02:05:10Z",
      "actor": {
        "kind": "SYSTEM",
        "displayName": "System",
        "actingMode": "AUTOMATED"
      },
      "result": "PENDING",
      "details": {}
    }
  ],
  "nextCursor": null
}
~~~

Fields and value sets are defined by the application.

### 8.1. `generatedAt` does not prove history is complete

`generatedAt` is when the response was constructed. It does not by itself state that all events prior to that time have been received or processed.

`AVAILABLE` only indicates the view can be served per the defined contract. It should not be interpreted as "all audits reconciled with zero gaps."

If stronger freshness guarantees are required, an appropriate source-progress tracking mechanism is needed. Taking the maximum timestamp of an event does not prove no gaps precede it.

### 8.2. Stable types, localized content

Clients can map `REFUND_APPROVED` to a localized sentence. Do not parse the string "approved" to determine state or enable actions.

Dynamic data like `displayName` must be rendered safely. Do not treat strings from the API as trusted HTML.

### 8.3. Activity ID aids queries, does not grant permission

IDs can help link to detail pages or support requests. The endpoint receiving that ID still needs to resolve scope and verify permissions.

Do not create a "view audit details" route that skips resource checks merely because the link was emitted from the history page.

## 9. Java-layer example for serving history

The code below is Java-style pseudocode. Classes and methods are illustrative contracts, not pre-existing library APIs.

~~~java
ActivityPage listActivities(
        VerifiedViewer viewer,
        String refundId,
        String cursorValue) {

    Refund refund = refunds.findWithinViewerScope(
        refundId, viewer);

    access.requireCanViewActivityHistory(viewer, refund);

    VisibilityPlan visibility =
        activityPolicy.resolveVisibility(viewer, refund);

    PageCursor cursor = cursors.validateForRequest(
        cursorValue,
        refund.id(),
        viewer.accessScope());

    // Contract: select window over permitted view;
    // do not disclose raw audit totals or cursors.
    VisibleWindow window = history.loadVisibleWindow(
        refund.id(), cursor, visibility);

    List<PublicActivity> items = window.entries().stream()
        .map(entry -> activityPresenter.toPublicActivity(
            entry, viewer, visibility))
        .toList();

    return pages.create(
        refund.currentStatus(),
        items,
        window.publicNextCursor(),
        clock.instant());
}
~~~

Conditions to preserve:

- `VerifiedViewer` is constructed from verified authentication and tenant/delegation context.
- History viewing permission is checked separately per application model.
- `VisibilityPlan` determines both viewable events and outputtable fields.
- Presenter does not serialize raw audit entities or internal exceptions.
- Cursor is validated for the requested scope, not substituting for permission.
- Current status is not arbitrarily inferred from the last item in the window.
- Query errors are not turned into empty lists called "no activity."

In actual implementations, filtering and pagination must coordinate. Fetching one page of raw audits and dropping hidden items can produce empty pages, leak totals, or miss data across cursor pages.

Stable ordering, window boundaries, and behavior when permissions or data change between pages must be defined. A query snapshot can support consistency but still must not be used to bypass permission revocation models.

## 10. Time, ordering, and display latency

### 10.1. Distinguish occurrence time from display time

A worker may process a command at 09:05 while the projector receives the event at 09:07.

If reliable data exists, the timeline should use when the activity occurred and indicate lag when needed. Do not change action time to projector receipt time merely to look instantly updated.

Conversely, if only ingestion time is known, do not fabricate a more precise `occurredAt`. Field meanings and appropriate labels must be defined.

### 10.2. Timestamps are not always sufficient for ordering

Clocks across services can drift. Two events with the same timestamp can also have a clear business order.

Object versions, per-object event sequences, or causal links may be needed at the processing layer. There is no need to show all those technical details to users, but ordering must have a sound basis.

Do not merge events from multiple sources into a guaranteed sequence solely because their displayed timestamps are close.

### 10.3. Timezones must be clear

If the interface shows local time, it must be clear which timezone is used. When a user changes timezone, the same activity must still point to the same instant.

Ambiguous date formats or merely writing "yesterday" can hinder reconciliation. Relative labels can help quick reading while full date-time details are provided when needed.

### 10.4. State is new while history is still updating

If the system knows history is lagging, it can show:

~~~text
Current status: Approved

Activity history is updating.
You do not need to resend the approval command.
~~~

The last sentence is only appropriate when the system already knows the command was approved. If the outcome is unknown, state the exact degree of uncertainty and guide the user to look up status.

An empty list caused by error or lag must not be presented as proof that no activity ever occurred.

## 11. Reasons, data changes, and corrections

### 11.1. Actor-entered reasons are assertions

Example:

~~~text
Reason provided by operator:
"Adjusted per customer's request."
~~~

This is content declared by a principal. It does not by itself prove the customer agreed or the stated facts are true.

Do not turn it into a system assertion like "Customer confirmed adjustment" without separate evidence.

Notes may contain personal data, inappropriate content, or special characters. Bound length, sanitize display safely, and enforce view permissions.

### 11.2. Before/after must be filtered field by field

Do not send entire old and new objects for the frontend to compute diffs. An object may contain data the viewer is not allowed to see.

Determine:

- Is the viewer permitted to know that field changed?
- Can they see both before and after values?
- Should granularity be reduced or partially masked?
- Could combining multiple fields leak other data?

If the existence of a change is sensitive, even showing "A secret field changed" can exceed scope.

### 11.3. Corrections must not silently rewrite history

If a displayed item was wrong because source data needs correction, there should be a mechanism to record authoritative edits and link to prior information per policy.

Example:

~~~text
Previous activity information has been corrected.
Updated content: approved amount is 750,000 VND.
~~~

Who sees the prior version and correction reason depends on permissions and data policies. However, an old approval must never be edited to someone else's name without an internal trail.

Distinguish presentation bugs rebuildable from accurate sources from changes to the business facts themselves. Do not use view-editing operations to legitimize a decision that never happened.

### 11.4. Retention and display scope

User history may only display a limited time window. When appropriate, clearly state the display window or search scope.

Finding no items does not by itself prove an action never happened: data may lie outside the window, not yet be projected, or lie outside the viewer's permissions.

Internal audit retention does not automatically grant everyone view permission. Conversely, absence on the UI does not mean data has been destroyed.

## 12. Details, exports, and anomaly reporting flows

### 12.1. Drill-down links still require permission checks

An activity item may link to the original request, invoice, or approval decision. Each target resource may have its own permissions.

Being able to read "Request approved" does not entitle someone to download all internal documents in the workflow.

### 12.2. Export is a separate data access flow

Exports can gather more data than one page, persist longer, and be generated asynchronously. Controls are needed for:

- Object, time, and data field scope.
- Permissions at request time and at export delivery time per revocation model.
- Permissions of the file-generating worker.
- Access expiration, storage location, and file lifecycle.
- Downloads and related access events.

Do not grant an export worker permission to pull all audits merely because the job runs in the background. Do not cache an administrator's export and serve it to a customer.

Unguessable or signed links do not solve all revocation requirements on their own. Once a file has been downloaded, the system cannot promise to revoke external copies solely by deleting the link.

### 12.3. Helping users report unrecognized activity

A flow like "I do not recognize this activity" or "Request review" can be provided if the product supports it.

The flow should use the existing activity ID and context, without forcing users to copy tokens, headers, or authentication credentials to prove the issue.

Submitting a report does not automatically reverse the transaction. Clearly explain that the system received the report, whether a case was created, and where the user can track it.

Do not automatically conclude an account is compromised just because a user does not recognize one history line. It is a signal requiring verification per workflow.

## 13. Test scenarios during implementation

The scenarios below are for designing tests for a real system; the illustrative code in this lesson has not been executed as an implementation.

| Scenario | What to verify |
|---|---|
| Swap `resource ID` to another tenant | Leaks no unauthorized activities, actors, totals, or links |
| Has permission to view resource but not internal notes | Filters both events and individual fields accurately |
| Reuse cursor for another object | Blocked or handled per safe contract |
| Permission revoked between two pages | Next page enforces current permission model |
| Use cache after switching tenant or delegation mode | Does not serve view from stale context |
| Staff acts on behalf of customer | Does not misattribute action to customer |
| Actor renamed, deleted, or email recycled | Does not attribute history to new person |
| Same event redelivered | Does not create extra fake approvals or displayed effects |
| Transaction rollback | No item claiming committed success effect |
| State changed but projector delayed | Does not advise resending merely because timeline not yet updated |
| History query fails | Does not return empty list as conclusion of zero activity |
| Note contains HTML or sensitive data | Displayed safely and filtered per permissions |
| Before/after has unauthorized fields | Does not send unauthorized values or sensitive hints |
| Hidden internal events exist | Totals, cursors, and UI do not leak outside contract |
| Clock skew or out-of-order events | Display order has sound basis, no fabricated causal chain |
| Data requires correction | Preserves links and trail appropriately, does not silently swap actor |
| Export runs after permission changes | Does not use stale permissions to distribute unauthorized data |
| Activity outside retention or display window | Does not interpret absence as never occurred |
| Customer opens someone else's `activity ID` | Reference code does not bypass object-level permissions |
| User submits anomaly report | Accurately states receipt status, does not promise transaction reversal |

Compare displayed content against source audits and business state. Checking only "timeline has a new line" misses wrong actors, wrong amounts, or success shown before commit.

### 13.1. Testing comprehensibility

Users can be asked to answer from the screen:

- Who performed the activity and were they acting on behalf of anyone?
- What amount was approved?
- Is payment confirmed or still pending?
- Do they need to resend the command?
- If they do not recognize an activity, what is the next step?

If many people interpret "processing" as "funds received," fix the wording and layout rather than just adding an icon.

### 13.2. Monitoring view quality

Projection lag, event-type mapping errors, deduplicated redelivery counts, and permission check errors can be monitored.

Metrics use bounded activity types or error groups. User IDs, resource IDs, and activity IDs belong in access-controlled investigative events, not unbounded metric labels.

A view that stops updating needs an operational signal. Having no new lines is insufficient to conclude the system has no activity.

## 14. Checklist for designing user-visible history

Before adding audit context to price modification, approval, payment, or permission change flows, determine:

1. Which actions, actors, objects, and outcomes do viewers need to understand?
2. Which source proves an effect is committed, pending, or undetermined?
3. How are differences in freshness between current state and history presented?
4. Are direct actors, delegates, and automated activities distinguished accurately?
5. Are view permissions enforced for objects, events, individual fields, next pages, and exports?
6. Are before/after diffs, notes, and identity data filtered before sending to the client?
7. Do retries and duplicate deliveries create fake success lines or wrong origins?
8. Are time, currency units, and activity ordering explained consistently?
9. How are corrections, lost permissions, display time limits, and no-longer-public identities handled?
10. Do users have a valid path to question or report an activity without providing authentication secrets?

A useful audit view helps users understand what happened without granting extra permissions or distorting evidence. It must preserve accurate actor origin, actual outcomes, and viewer-permitted scope while coordinating with server-side state machines, transactions, and idempotency.
