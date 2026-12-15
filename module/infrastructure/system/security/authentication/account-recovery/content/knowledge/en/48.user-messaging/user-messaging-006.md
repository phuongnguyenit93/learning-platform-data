# Recovery delay notification

## 1. What is a recovery delay notification?

A **recovery delay notification** is a notification indicating that an account recovery request must wait before being evaluated further or before a security change can take effect. In recovery flows when losing a password, MFA, passkey, or authentication device, a waiting period can create extra time for the account owner to detect and contest a suspicious request.

This notification must explain three things: **what is waiting, what the user needs to do, and what happens next**. It must not turn “waiting” into a promise that the requester has proven their identity or will definitely regain the account.

For example, a user loses the phone containing their MFA app. After receiving the recovery request and assessing risk, the system places the request in a waiting state until a specific milestone. The account owner receives a notification via a pre-registered security channel. Once the wait ends, the system must still check request status, verification conditions, and applicable policy; the passage of time does not itself become proof of identity.

The scope of this lesson is how to communicate delays safely in the **User Messaging** chapter. Choosing the wait duration, verifying identity, and executing security changes belong to recovery policy and services; the messaging layer must accurately reflect those decisions.

## 2. Distinguishing security delays from technical processing delays

Both causes make the user wait, yet require different explanations.

| Situation | Actual meaning | Appropriate phrasing |
|---|---|---|
| Intentional security delay | Policy does not yet permit the next recovery step before a timestamp | “Your request is in a security waiting period. You can check the next step starting at…” |
| Under manual review | Evaluation result is not yet ready or completion milestone cannot be determined | “Your request is under review. We will update you when there is an outcome.” |
| Technical error or backlog | System has not yet processed the job on schedule | “Processing is taking longer than expected. The latest status is shown at…” |
| Notification delivery error | A communication channel failed to send or outcome is unconfirmed | Display contact info on the status page when the viewer has appropriate permission; do not infer the recovery request failed |

Do not use “for security reasons” to mask a technical outage. Also do not promise “your account will be unlocked after 24 hours” if that timestamp is only the earliest time the system is allowed to re-evaluate.

Each milestone needs clear naming:

- **Request received time:** when the system accepts the recovery case.
- **Earliest eligible review time:** before this milestone, the request does not yet meet the time requirement.
- **Next update time:** when an update is expected, not necessarily when recovery finishes.
- **Expiration time:** after this milestone, evidence, links, or the request may no longer be valid, depending on policy.

Do not use a single “time remaining” field to represent all four meanings.

## 3. Who receives notifications and how much is disclosed?

### 3.1. The person who just submitted a request may not be the account owner

If a public form accepts an email or username, the response message must avoid disclosing whether the account exists, has MFA enabled, or which recovery channels exist.

Example public response:

> If the information you provided matches an eligible account, instructions will be sent through your registered recovery channel. Resubmitting the request does not guarantee faster processing.

This response must accompany anti-enumeration design across status codes, response structure, rate limits, and processing behavior. Changing a sentence alone while the API still returns internal per-account states does not solve the problem.

A request ID or status page link does not implicitly grant permission to view sensitive data. If a link contains an access secret, the system must treat that secret like an authentication credential and restrict data and operations accordingly.

### 3.2. Account owner receives alerts via configured channels

Security alerts are typically sent to trusted communication channels established before the request, per system policy. A new address provided by the requester does not automatically become the alert destination for the account owner.

Two message types can be separated:

- **Updates for the requester:** guidance on checking the case, requesting further evidence, and wait times within the scope they are permitted to know.
- **Alerts for the account owner:** stating that a recovery activity could affect the account, when changes could occur, and how to contest safely.

A registered mailbox can still be compromised, shared, or no longer accessible. Thus, successfully sending an email does not prove the account owner read the alert, and cannot replace overall recovery controls.

### 3.3. Each surface has its own display level

| Surface | Appropriate content | Content to restrict |
|---|---|---|
| Lock screen, push title, email subject | “Account security update available” | Full name, verification code, type of lost factor, request details |
| Content sent via registered channel | Waiting status, disclosable milestones, how to open official app | Recovery tokens, ID document scans, detailed risk reasons |
| Access-controlled status page | Current status, next review milestone, actions permitted for viewer | Data of other requests or functions exceeding current session privileges |
| Internal support tools | Information needed per role and access logs | Full authentication secrets or identifying data not serving handling |

Do not assume every logged-in session is trustworthy. Permission to view and contest a request also depends on authentication level, compromise indicators, and session policy.

## 4. What should a delay notification contain?

A complete notification typically has the following components:

1. **Clear status:** the request is in a waiting period, under review, or updated.
2. **Scope of impact:** for example, an authentication method recovery request is pending; do not describe an unexecuted change as completed.
3. **Meaningful timestamp:** clearly state whether it is “earliest next review” or “expected update”, with timezone.
4. **What the user needs to do:** wait, check status, or perform an authorized verification step.
5. **Handling path if unrecognized:** access the official app or website and use account protection features.
6. **Limits of the promise:** additional verification may still be needed after the wait ends.
7. **Trusted support path:** point to official configured channels, not taken from requester-supplied data.

A brief explanation can note that the waiting period helps protect the account and creates time to detect unusual requests. Do not publish risk scores, anti-fraud thresholds, flagged device attributes, or conditions that help bypass the waiting period.

### Sample alert when a waiting period begins

> **Recovery request is in a security waiting period**
>
> We received a request to recover an authentication method for your account. The authentication method change step for this request has not been executed.
>
> Earliest time the request will be reviewed next: **14:30 on 12/12/2026, Vietnam time (UTC+07:00)**. After this time, the system may still require additional verification.
>
> If you created this request, open the official app or website to check status. You do not need to resubmit the request just to ask for progress.
>
> If you do not recognize this activity, go to **Security → Account Recovery** in the official app or website to report it and view account protection steps.
>
> Never send passwords, verification codes, or recovery codes to anyone claiming to be support staff.

This is a template for a specific event where the authentication method change truly has not happened. Other measures, such as restricting a suspected session, may already have been applied. Do not replace the sentence above with a broad claim that “no changes at all have occurred on your account” if the system does not guarantee that.

### Sample schedule change notification

> **Next review time for recovery request updated**
>
> Your request is still under review. The earliest next review time is now **09:00 on 13/12/2026, Vietnam time (UTC+07:00)**.
>
> The timestamp in the previous notification no longer applies. Open the official app or website to view the current status. Ending the waiting period does not mean the request has been approved.

This template is used only after the recovery service has recorded the new schedule. Email delivery errors or resending a notification must not alter the schedule.

### Sample when no timestamp is determined yet

> Your recovery request is under review and currently has no confirmed completion time. You can view status in the official app or website. We will send an update when there is a change you need to know about or act on.

If the system has a commitment for the next update, that update milestone can be added. Do not invent a completion deadline just to make the message look more concrete.

## 5. Displaying time so users understand accurately

### 5.1. Use absolute timestamps as reference milestones

Saying “about 24 hours left” easily becomes false when emails arrive late or are re-read. Notifications should include date, time, and timezone; a countdown on the status page is only supporting information.

Example:

```text
Earliest next review: 14:30 on 12/12/2026
Timezone: Asia/Ho_Chi_Minh (UTC+07:00)
Status updated at: 10:05 on 11/12/2026, same timezone
```

The milestones above are illustrative data, not a recommended wait duration for every service. When serving users across multiple timezones, ensure display formats avoid date confusion and do not use a fixed UTC offset for regions with seasonal time changes.

### 5.2. The server determines time conditions

The recovery service stores timestamps in a uniform standard, such as `Instant`, and converts to the appropriate timezone on display. The user's device clock does not determine whether the request has finished waiting.

When a timer reaches 0, the UI fetches fresh status from the server. It can show “Checking latest status” instead of automatically enabling a complete-recovery button.

### 5.3. Links and requests have separate lifecycles

Status viewing links, verification tokens, and recovery requests may expire at different times. If a token is valid for only 15 minutes while the waiting period lasts many hours, the notification should not instruct the user to keep that token until the end of the wait.

Resending a notification must not silently extend tokens, reset the start time, or create a new recovery request. Each of these behaviors must be a separate business operation with corresponding controls.

## 6. Mapping notifications to recovery states

The messaging layer reads states recorded by the recovery service. It does not itself decide whether a request is eligible or approved.

```mermaid
flowchart TD
    A[Request accepted] --> B[Evaluate and verify per policy]
    B --> C[In waiting period]
    C --> D[Send wait-started notification]
    C --> E{Business state change?}
    E -->|Schedule changed| F[Update state and send new schedule]
    F --> C
    E -->|Valid contestation| G[Hold or cancel per policy]
    E -->|Next review milestone reached| H[Re-check conditions]
    H --> I{Outcome}
    I -->|Evidence needed| J[Request additional verification]
    I -->|Permitted to continue| K[Allow next step]
    I -->|Ineligible or expired| L[Reject or close request]
```

In the diagram, “allow next step” still differs from “password changed”, “MFA removed”, or “passkey added”. Send a completion notification only after the corresponding exact change has been recorded.

| Recorded event | Notification goal | What to avoid |
|---|---|---|
| Wait started | Confirm status and monitoring guidance | Claiming the requester has been fully verified |
| Schedule changed | Provide new milestone and invalidate expectations of old milestone | Letting users keep relying on stale notifications |
| Approaching next review milestone | Remind if policy finds helpful | Flooding or advertising ways to shorten the wait |
| Additional verification needed | Direct to next step in official channel | Asking to reply to email with password, OTP, or recovery code |
| Permitted to continue | Guide access to granted step | Saying “recovery succeeded” when nothing has changed yet |
| Held, canceled, or expired | Explain current status and continuation options | Still sending old notices that the request is about to execute |
| Change completed | Confirm exact change that occurred and next actions | Merging completion status with wait-ended notification |

## 7. Designing the “I did not make this request” button

This is the entry point to account protection features. Distinguish opening the page, sending a contestation signal, and executing a change that affects the account.

One design might require the user to open the official app, authenticate with a still-trusted factor, and confirm the contestation. If the user has lost all factors, the system needs a policy-appropriate handling branch; notification text must not promise that simply clicking a link stops every change.

Important principles:

- **GET does not change state.** Email scanning software can automatically open links. Accessing a URL alone must not cancel a request, change a password, or sign out the account.
- **State-changing operations must be access-controlled.** For cookie-based sessions, CSRF protection and authorization checks on the exact request are needed. If using an email action token, the token must have narrow scope, expiration, request binding, and appropriate anti-replay mechanisms.
- **A contestation report does not implicitly grant account admin privileges.** A signal can put the request into a review-needed state; permission to remove MFA, change email, or revoke sessions is a separate decision.
- **Links must not become arbitrary account-locking tools.** Someone knowing only an email or request ID should not be able to repeatedly cancel another person's legitimate flow.
- **Display real results.** If the request already completed before the contestation was processed, the system needs to switch to appropriate incident handling rather than falsely reporting “canceled successfully” for a change that already occurred.

The messaging layer only sets labels and paths to pre-designed features. It does not itself revoke sessions or disable authentication factors when sending alerts.

## 8. Avoiding turning notifications into abuse tools

### 8.1. Preventing flooding and harassment

Attackers can send repeated requests or click resend to fatigue the account owner, cause them to ignore real alerts, or trick them into approving an action.

Controls that typically need to work together include rate limiting by account and source, coalescing duplicate requests, limiting resends, and sending only upon significant changes. Counting by single IP alone is insufficient against multiple sources and can also impact users sharing a network.

Do not send a new “wait started” email for every retry of the same request. When coalescing notifications, still preserve important security updates, especially schedule or status changes.

### 8.2. Do not craft messages that facilitate phishing

A phrase like “Call the phone number in this email immediately for fast unlock” is easily spoofed and builds dangerous habits. Guide users to open the app or independently visit a known official website.

If links are included, destinations must come from trusted configuration; do not construct them from an unverified `Host` header or a requester-entered URL. Do not place recovery tokens in analytics tools, access logs, tracking codes, or third-party resources.

Notifications should not advertise “pay a fee to skip waiting”, ask to provide OTPs to support, or disclose a trick of creating a new request for an earlier schedule.

### 8.3. Preserving privacy on shared devices

Do not stuff temporary passwords, tokens, or ID document scans into notifications. Device info, IP addresses, and locations should be displayed only when they help users recognize activity and when policy permits. IP-inferred location is only an estimate and should not be written as a verified physical location.

Notification subjects should be neutral. More details can live inside the app after appropriate access checks. Partially masking an email also does not automatically make data harmless if displayed on a public form.

## 9. Consistency between state and the delivery system

Delay notifications easily break when request status and sending are updated independently.

For example: the service schedules next review at 14:30, yet the sending worker fails after updating the database. Or an email with the old schedule sits in a queue after the request was canceled. The design must allow retrying notifications without altering business state.

One way to organize this is using a **transactional outbox**: the same transaction writes the recovery state and the event record to send. A sending worker processes the outbox later, with its own retry policy.

```text
Business transaction:
  1. Write WAITING state and eligibleAt.
  2. Write new state version.
  3. Write RecoveryDelayStarted event to outbox.
  4. Commit.

Notification worker:
  1. Receive event and check for duplicates.
  2. Reconcile state, version, and destination permissions.
  3. Discard stale notifications or select an appropriate updated notification.
  4. Render content then send via provider.
  5. Record send outcome; retry under control if needed.
```

A deduplication key can be based on `requestId + eventType + stateVersion + recipientId + channel`. Do not use only `requestId`, as the same request can have multiple valid updates. Conversely, retrying the same event must not create a new business notification.

Checking versions before sending reduces stale notifications, yet does not eliminate all races: state can still change after an email leaves the system. Therefore, notifications need an update timestamp and clearly indicate the current status page as the place to re-check. Never promise an email already sent can be recalled.

If a provider receives a send request but the response is lost, a retry may create a duplicate. Provider deduplication mechanisms can be used when available, yet the design must still tolerate duplicate notifications. Do not assume every channel guarantees exactly-once delivery.

### Tracking delivery outcomes accurately

`QUEUED`, `PROVIDER_ACCEPTED`, `DELIVERED`, and “user read” are different concepts. Delivery success or email open signals, if present, are not identity verification evidence.

If policy requires an alert to reach a delivery condition before recovery can be evaluated further, that condition must be explicitly defined and enforced in the recovery service. The sending worker must not skip the waiting period because sending failed, or treat one send attempt as proof the user had an opportunity to contest.

## 10. Java example: rendering a notification from an established state

The following example illustrates a presentation layer in Java supporting `record`. Input is data supplied by the recovery service after checking view permissions; this class does not verify identity, choose wait durations, or execute recovery.

```java
import java.time.Instant;
import java.time.ZoneId;
import java.time.format.DateTimeFormatter;
import java.util.Locale;
import java.util.Objects;

public final class RecoveryDelayMessageRenderer {
    private static final DateTimeFormatter DISPLAY_TIME =
            DateTimeFormatter.ofPattern(
                    "HH:mm 'ngày' dd/MM/uuuu '('XXX')'",
                    Locale.forLanguageTag("vi"));

    public enum RecoveryState {
        WAITING,
        REVIEW_REQUIRED,
        READY_FOR_NEXT_STEP,
        CANCELED,
        EXPIRED,
        COMPLETED
    }

    public record DelayView(
            RecoveryState state,
            Instant eligibleAt,
            Instant updatedAt,
            long version) {
        public DelayView {
            Objects.requireNonNull(state);
            Objects.requireNonNull(eligibleAt);
            Objects.requireNonNull(updatedAt);
            if (version < 1) {
                throw new IllegalArgumentException("Invalid state version");
            }
        }
    }

    public record Message(String subject, String plainTextBody) {}

    public Message renderWaiting(DelayView view, ZoneId displayZone) {
        Objects.requireNonNull(view);
        Objects.requireNonNull(displayZone);

        if (view.state() != RecoveryState.WAITING) {
            throw new IllegalStateException(
                    "Waiting message requires WAITING state");
        }

        String eligible = format(view.eligibleAt(), displayZone);
        String updated = format(view.updatedAt(), displayZone);

        String body = """
                Yêu cầu khôi phục đang trong khoảng chờ bảo mật.
                Thời điểm sớm nhất được xét tiếp: %s.
                Múi giờ hiển thị: %s.
                Thông tin được cập nhật lúc: %s.

                Hết khoảng chờ, yêu cầu vẫn có thể cần xác minh bổ sung.
                Hãy mở ứng dụng hoặc website chính thức để xem trạng thái.
                Nếu bạn không nhận ra yêu cầu, hãy vào mục Bảo mật để báo cáo.
                Không gửi mật khẩu hoặc mã xác minh cho người khác.
                """.formatted(eligible, displayZone.getId(), updated);

        return new Message("Có cập nhật về bảo mật tài khoản", body);
    }

    private String format(Instant instant, ZoneId zone) {
        return DISPLAY_TIME.withZone(zone).format(instant);
    }
}
```

Key points to understand in the example:

- `eligibleAt` is the earliest next review milestone computed elsewhere. The renderer does not add time to the email send timestamp.
- Only the `WAITING` state is used for the waiting template. Other states need separate notifications; errors here must be handled by the caller instead of retrying the same stale event indefinitely.
- `version` serves for reconciliation in the event-handling layer. The renderer cannot check whether the snapshot is still fresh; carrying a version should not be taken as having solved concurrency races.
- Timezone is passed explicitly. The same `Instant` can be displayed differently without altering the business schedule.
- The example returns plain text. If converting to HTML, dynamic data must be contextually escaped and an appropriate templating system used.

This class does not accept passwords, OTPs, or recovery tokens because rendering delay notifications does not need that data. Destinations, deduplication policy, frequency controls, and delivery decisions belong to other components.

## 11. Handling confusing edge cases

### User lost the alert-receiving channel too

Do not instruct “simply open your old email to continue” if the situation itself is losing access to that email. The system may need another verification branch per policy. The public page must still not disclose remaining security channels to under-privileged viewers.

### User resends multiple times

Show that the current request is still processing when the viewer is permitted to know. Whether to create a new request, replace the old request, or keep the schedule must be dictated by business rules. The messaging layer does not pick a “more favorable” schedule among existing requests.

### User already recovered using a backup factor

If the account completed another recovery flow, handle the pending request per policy and emit the corresponding notification. Do not let old waiting emails keep instructing to perform a change that is no longer needed.

### Next review milestone passed but evaluation is unfinished

Display the current status and reason at the disclosable level. Do not keep a negative countdown or assert “approved” just because the clock passed the milestone.

### Schedule extended

Notifications must clearly state the new milestone replaces the old milestone. Extending must have business grounds, a decision trail, and appropriate support paths. Do not turn every notification retry into starting a new waiting period or extending indefinitely without users understanding what is happening.

### Alert arrives after the request was canceled

The status page returns the canceled state and suitable instructions. Do not recreate a request from an old link. If sending a correction notice, base it on the current state event and duplicate-send controls.

## 12. Accessibility and language

People who have lost access are often under stress. Notifications should use short sentences, concrete verbs, and describe what to do in exact order.

- Name button labels after actions, such as “View request status” or “Report unrecognized request”.
- Do not rely solely on red color, clock icons, or animations to convey status.
- Provide a plain-text version and structure readable by assistive technologies.
- Display dates and times in the user's language while always specifying timezone.
- Consistently distinguish “reviewed next”, “approved”, and “completed”; these three phrases describe three different meanings.
- Do not cause panic with threats of immediate account lock if the business logic does not actually behave that way.

Customer support also needs to use the same terminology as the app. If support says “approved” while the status page only says “waiting period ended”, users may act wrongly or trust a spoofed message.

## 13. Scenarios to use for verifying the design

The table below gives educational scenarios for recognizing expected behavior of notifications and related systems.

| Scenario | Expected behavior |
|---|---|
| Non-existent account entered in public form | Response does not confirm existence, authentication methods, or internal schedule |
| Valid request begins waiting | Alert reaches the right authorized channel, clearly stating next review milestone and appropriate actions |
| Email arrives many hours late | Absolute milestone remains readable; instructions guide checking current status |
| Clock changed on phone | Does not end the request's wait or grant permission to take the next step |
| User resends the same request | Does not reset schedule, extend tokens, or generate a flood of alerts |
| Request canceled while email is in queue | Sending worker handles stale event; status page disallows continuing canceled request |
| Email scanner auto-opens link | No request cancellation, credential change, or session revocation occurs |
| Viewer has request ID without sufficient permissions | Cannot view status or act beyond granted scope |
| Provider returns error response with unclear outcome | Controlled retry, duplicate-tolerant, does not alter business schedule |
| Wait ends yet evidence is still missing | Shows next verification step or review status, does not auto-announce success |
| Request completes before user contests | Does not falsely report cancel success; guides incident handling per actual state |
| Old token expires | Cannot be reused; official page guides valid steps without silently reviving the token |

## 14. Design mistakes to recognize

**“After 24 hours your account will be unlocked.”** This sentence promises an outcome the recovery flow might not yet qualify to execute. Clearly state whether it is a next-review milestone or an actual completion commitment.

**“Click here to cancel immediately” and GET performs cancellation.** Link scanners can trigger it unintentionally. Pages opened via GET must be separated from access-controlled state changes.

**Sending account owner alerts to the newly entered email.** The requester may control that address. A new channel is used only within the scope policy allows, never automatically replacing established security channels.

**Email says 14:30 while status page says 09:00 next day.** Explain that the schedule changed, clearly state the old notification no longer applies, and treat server state as the basis for action.

**Successfully sending an email treated as completed verification.** Delivery status describes the communication system, not the reader's identity, and does not grant permission to change authentication factors.

**Putting all risk reasons into the alert.** Users need to understand what to do, yet do not need to know thresholds and signals that could be used to tune an attack.

**Creating a full session as soon as the timer finishes.** Ending a waiting period satisfies only a time condition. Access privileges and session controls are still decided by the recovery flow after mandatory checks.

A quality delay notification helps users know exactly where their request stands and react properly when signs of account takeover appear. Content, timestamps, view permissions, and action paths must all reflect the true state of the recovery request.
