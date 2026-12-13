# Impersonation Banner — Notification Bar When Acting Under Another Identity

## 1. The Banner Protects the Operator's Decisions

In the **Impersonation** chapter, a banner is a notification strip that helps users recognize they are operating within the context of another account. For example, a support agent opens a customer's interface to investigate an error.

If the interface only changes the avatar to the customer's, the agent may forget the current mode and perform an action on the wrong account. If the banner says "view-only" while the API still allows data modification, the user receives a false promise about the scope of impact.

The banner must help answer immediately:

- Who is actually performing the action?
- Which account and which tenant is being viewed or acted upon?
- Is the current scope view-only, or does it allow specific changes?
- Until when does this mode remain valid?
- How to end the mode and return to one's own context?
- Is the interface certain about the current context?

The banner is a measure to reduce mistakes and support transparency. Permitted actions must be independently verified by the server on every operation.

## 2. Distinguishing Actor, Effective Account, and Support Scope

| Concept | Meaning in This Lesson |
|---|---|
| Actor | The authenticated employee or principal actually using the system |
| Effective account | The target account whose context the support mode is simulating |
| Effective tenant | The data space permitted by the server for use in that mode |
| Impersonation session | A record with a lifecycle and conditions authorizing the support mode |
| Action scope | The actions and resources permitted within the session |
| Acting context | The combination of actor, target account, tenant, mode, and current revision |

Do not lose the actor by storing only the target account in the security context or audit log.

Nor should you combine all of the employee's administrative privileges with all of the customer's permissions. Support permissions must be defined by policy and tied to permitted objects and purposes.

OWASP recommends checking permissions on every request and denying by default when there is no basis for authorization. Banners and hidden buttons do not replace those checks. [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html)

### 2.1. Do Not Call Every Case "Logged In as Customer"

This phrasing can lead users to believe they have all of the customer's permissions or that actions will be recorded as performed by the customer themselves.

In this lesson, we use "support mode" and display the actor and target account separately. Organizations may use different terminology, but must accurately explain the mode's capabilities.

Do not display a scope label that is broader or narrower than the actual policy.

## 3. Minimum Content of the Banner

### 3.1. Example for a View-Only Session

~~~text
SUPPORT MODE ACTIVE

Operator: Phuong — Support Agent SUP-17
Supported account: Lan — KH-4821
Unit: Minh An Store — TEN-204
Scope: View orders only for this support request
Expires at: 16:30 on 22/11/2026, Vietnam time

[End support mode]
~~~

Names and codes are fictional data. Short codes help distinguish accounts with identical names, while still displaying only data the support agent is permitted to know.

There is no need to include tokens, secret session IDs, full email addresses, or irrelevant personal information in the banner.

### 3.2. Content and Purpose Table

| Component | Purpose |
|---|---|
| Clear mode label | Distinguishes from normal account usage |
| Operator | Maintains awareness of the real actor |
| Target account and identifier | Prevents confusion between customers with the same name |
| Tenant or unit | Prevents acting in the wrong data space |
| Concise scope | Indicates what impact can be made |
| Expiration time | Prevents expecting the mode to exist indefinitely |
| End button | Provides a clear path to return |
| Verifying or ending status | Does not present certainty when confirmation has not arrived |

Do not simply display "You are impersonating a user." That message does not indicate which user or what can be done.

If certain changes are permitted, you can write:

~~~text
Scope: View orders and update support notes.
Excludes refunds, changing payout accounts, or modifying access permissions.
~~~

This list must come from the product's policy contract, not a hardcoded string that remains unchanged when permissions have changed.

### 3.3. Content Must Not Depend on Self-Asserted Data

Do not construct the target identity from a query string like `?impersonateUser=...` and treat it as the current state.

The server must determine whether a real session exists, which actor is permitted to use it, and which target account and tenant are involved. The banner uses the description returned by the server from the authenticated context.

Display names can be edited by users. Use safe rendering and pair with an appropriate stable identifier, rather than letting a name like "Administrator — normal mode" spoof system-provided labels.

## 4. The Banner Must Remain Present Throughout the Acting Context

### 4.1. Persistent Display, Not Just a Transient Notification

A toast that disappears after a few seconds is not enough to remind the user of a mode that lasts several minutes.

Place the banner in a shared layout layer so it is preserved when:

- Switching routes or opening subpages.
- Scrolling a long page.
- Opening a form, detail panel, or another workspace area.
- Using a small screen size or zooming text.
- Navigating back from a previous page or restoring a tab.

Do not provide a dismiss button that merely hides the banner while the support session remains active. The end button must terminate the server-side context according to the contract.

A compact display on small devices must still preserve mode identification, distinguishable account/tenant information, and the exit path. Do not truncate the target name leaving only a background color.

### 4.2. Modals and Critical Operations Must Maintain Context Awareness

The banner may be obscured by a modal or lie outside the region a screen reader is interacting with. For critical dialogs, repeat the target account, tenant, and relevant scope in the confirmation text.

For example:

~~~text
You are supporting KH-4821 at TEN-204.
This action updates the order notes for that account.
~~~

The reminder does not grant additional permissions. If policy only permits viewing, the notes endpoint must reject the request even if called directly.

Do not force users to re-confirm every data read. The reminder level should match the impact and avoid notification fatigue from constant interruptions.

### 4.3. Color Is Not the Sole Indicator

Use clear text labels, layout structure, and icons when appropriate. Do not rely solely on a yellow/red background to convey the mode.

WCAG explains that color must not be used as the only visual means of conveying information or distinguishing an action. [W3C — Use of Color](https://www.w3.org/WAI/WCAG22/Understanding/use-of-color.html)

Verify contrast, text wrapping, and keyboard focus in the actual interface. Merely applying a warning color does not prove the component is usable.

## 5. Context Contract from the Server

### 5.1. Sample Response for Rendering the Banner

~~~json
{
  "mode": "IMPERSONATING",
  "contextRef": "acting-context-example",
  "revision": 18,
  "actor": {
    "reference": "SUP-17",
    "displayName": "Phuong"
  },
  "effectiveUser": {
    "reference": "KH-4821",
    "displayName": "Lan"
  },
  "tenant": {
    "reference": "TEN-204",
    "displayName": "Minh An Store"
  },
  "accessLabel": "View orders only for this support request",
  "expiresAt": "2026-11-22T09:30:00Z",
  "policyVersion": "support-read-orders-v3"
}
~~~

This is an illustrative contract, not a mandatory schema of an impersonation standard.

`contextRef` is a non-secret reference identifying the context the interface is displaying. It is not an access token and does not grant permissions on its own.

`revision` changes according to server-side rules when the context or conditions requiring synchronization change. The reference and revision must be bound to the authenticated session.

Session-specific responses need appropriate caching policies; for example, using `Cache-Control: no-store` and verifying proxies/CDNs do not share data across sessions.

### 5.2. Unverified State Must Not Display as Normal Mode

When the application initializes or reloads:

~~~text
Verifying context
    -> server confirms NORMAL: open normal workspace
    -> server confirms IMPERSONATING: render banner and corresponding workspace
    -> unable to verify: keep unverified state and lock context-dependent operations
~~~

Do not treat a fetch error or missing field as a reason to default to `mode=NORMAL`. The server might still have an active session operating under the target account.

While unverified, you can display:

~~~text
Unable to verify the currently active account.
Data operations are paused. Please try reloading the status.
~~~

Do not continue loading sensitive data based on a stale assumption. Keep reload, end-mode, or re-authentication paths appropriate to the actual authentication state.

### 5.3. UI Labels and Server Permissions Must Share the Same Source of Truth

If the banner says "view-only", server policy must block the corresponding mutating actions. Do not merely disable buttons or mechanically block every HTTP POST: GraphQL may use POST for read queries, while a poorly designed GET endpoint can still cause side effects.

Classify by business action. Check secondary APIs, batch endpoints, imports, WebSockets, and other invocation paths as well.

If a policy cannot be mapped to an accurate label, do not display a default "view-only" label while allowing mutations to proceed.

## 6. Multiple Tabs and Account Switching

### 6.1. A Misoperation Scenario

~~~text
Tab A is viewing account KH-4821.
Tab B switches the support session to KH-9072.
A shared cookie causes the server to switch the session-wide context.
Tab A still displays the KH-4821 banner.
The user submits a form from Tab A.
~~~

If the server silently applies that request to KH-9072, the interface and the decision have diverged.

A clear context management model must be chosen:

| Model | Key Requirement |
|---|---|
| Browser-session-wide shared context | Every tab must detect changes; requests carry an indicator of the displayed context |
| Per-workspace or per-tab isolated context | Server binds the reference to the right session and actor; do not trust arbitrary tab IDs |
| Isolated read-only context | Still requires authentication, resource limits, and expiration/revocation handling |

Do not default to using `localStorage` to store shared tokens or mode flags and assume tabs are safely synchronized.

### 6.2. Requests Must Bind to the Context the User Saw

One way to protect consistency is to send:

~~~http
X-Expected-Acting-Context: acting-context-example
X-Expected-Context-Revision: 18
~~~

The server retrieves the authoritative context from the authenticated session and compares it against the expected values. If they do not match, it rejects the request before causing side effects and prompts to reload the context.

The two headers above are an illustrative application contract. They do not replace authentication, authorization checks, CSRF protection, or object-level checks.

This comparison is useful for read requests as well: a stale tab should not receive the new account's data just because a cookie changed.

Do not silently skip the check when the headers are missing on routes requiring context binding. Nor should clients be allowed to use these headers to self-select an account not authorized by the server.

### 6.3. Do Not Auto-Resend Operations to the New Account

When a mismatch is detected:

1. Halt the pending operation.
2. Reload the authoritative context.
3. Clear stale data/forms from areas where they could be accidentally submitted.
4. Clearly display the current account and tenant.
5. Ask the user to re-initiate their intent if the content is still appropriate.

Do not swap the header with the new revision and automatically retry a mutating command. The user entered that command for the old context.

Idempotency keys also need a clear business scope. Do not let the same key from account A mistakenly return account B's result, or allow a target switch to create an additional side effect for the same committed intent.

## 7. Java Illustration: Blocking Requests with a Stale Context

The Java 17+ snippet below only illustrates checking context match. `VerifiedContext` must be constructed from authentication mechanisms and server data, never bound from the request body.

~~~java
import java.time.Instant;

final class ActingContextGuard {
    enum Mode { NORMAL, IMPERSONATING }

    record VerifiedContext(
            String contextRef,
            long revision,
            Mode mode,
            String actorId,
            String effectiveUserId,
            String tenantId,
            Instant impersonationExpiresAt) {}

    record ExpectedContext(String contextRef, long revision) {}

    static void requireExpectedContext(
            VerifiedContext actual,
            ExpectedContext expected,
            Instant decisionAt) {

        if (expected == null
                || !actual.contextRef().equals(expected.contextRef())
                || actual.revision() != expected.revision()) {
            throw new IllegalStateException("ACTING_CONTEXT_CHANGED");
        }

        if (actual.mode() == Mode.IMPERSONATING
                && !decisionAt.isBefore(
                        actual.impersonationExpiresAt())) {
            throw new IllegalStateException("IMPERSONATION_EXPIRED");
        }
    }
}
~~~

Limitations of this example:

- Required fields and validity of the record must be validated along the internal construction path.
- The method does not yet check whether the actor is authorized to impersonate whom, revocation status, or object-level permissions.
- A matching context does not prove the action is permitted.
- Validation and business writes must share a consistent boundary when the context can change concurrently.
- Errors must be mapped to an appropriate HTTP contract; for example, a context conflict may use 409 in this API.
- Expiration does not cause the request to fall back to the actor's own account and continue the same command.

A reference pipeline:

~~~text
Authenticate session
-> retrieve active context
-> match expected context
-> verify impersonation session and permitted action
-> verify object belongs to target/tenant
-> verify state and business invariants
-> commit change, idempotency, and audit
~~~

For sensitive operations, the server must establish a protected acceptance boundary against context switches, termination, or revocation. Reading the context once at the start of a request and then running a long process does not automatically protect the final decision.

## 8. HTML Illustration and Accessible Announcements

### 8.1. Banner Structure

~~~html
<aside id="impersonation-banner"
       aria-labelledby="impersonation-heading"
       hidden>
  <h2 id="impersonation-heading">Support mode active</h2>

  <p>Operator: <bdi id="acting-employee"></bdi></p>
  <p>Supported account: <bdi id="acting-customer"></bdi></p>
  <p>Unit: <bdi id="acting-tenant"></bdi></p>
  <p>Scope: <span id="acting-scope"></span></p>

  <p>Expires at:
    <time id="acting-expiry"></time>
  </p>

  <button id="end-impersonation" type="button">
    End support mode
  </button>
</aside>

<p id="acting-context-announcement"
   role="status"
   aria-live="polite"
   aria-atomic="true"></p>
~~~

The HTML snippet starts with the banner hidden, but the workspace must not be enabled until the context is verified. A hidden banner at initialization does not conclude the user is in normal mode.

The display bar needs a layout that does not disappear during navigation. If using sticky or fixed positioning, verify that content and focus are not obscured, especially when zoomed in or on small screens.

### 8.2. Rendering Data as Text

~~~javascript
function renderConfirmedImpersonation(view, formattedExpiry) {
  if (view.mode !== "IMPERSONATING") {
    throw new Error("Unexpected acting context");
  }

  document.getElementById("acting-employee").textContent =
    view.actor.displayName + " (" + view.actor.reference + ")";

  document.getElementById("acting-customer").textContent =
    view.effectiveUser.displayName +
    " (" + view.effectiveUser.reference + ")";

  document.getElementById("acting-tenant").textContent =
    view.tenant.displayName + " (" + view.tenant.reference + ")";

  document.getElementById("acting-scope").textContent =
    view.accessLabel;

  const expiry = document.getElementById("acting-expiry");
  expiry.dateTime = view.expiresAt;
  expiry.textContent = formattedExpiry;

  document.getElementById("impersonation-banner").hidden = false;

  document.getElementById("acting-context-announcement").textContent =
    "Support mode enabled for account " +
    view.effectiveUser.reference + ". " + view.accessLabel;
}
~~~

`view` is data from the context endpoint, structurally validated against the application contract. `formattedExpiry` must clearly indicate the date, time, and time zone.

Use `textContent` rather than inserting account names into `innerHTML`. Display names must never become executable HTML or overwrite mode labels.

This snippet only illustrates rendering. It does not handle fetching, revision synchronization, session termination, error handling, or request binding.

### 8.3. Announce Changes, Do Not Read Continuously

When enabling, switching targets, expiring, or ending the mode, the application should announce changes in a way assistive technologies can perceive.

WCAG on status messages explains representing status with appropriate roles or attributes so users are notified without always moving focus. [W3C — Status Messages](https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html)

Do not place the entire banner inside a live region and update a countdown every second. That can cause screen readers to re-read continuously.

If a countdown timer is shown, announce meaningful milestones by design while the server enforces expiration. Do not use device time to auto-extend the session.

The end button must be keyboard-accessible, clearly labeled, and communicate a processing state. Do not create a focus trap just to keep the user looking at the banner.

## 9. Ending the Mode Is a Server-Side Change

### 9.1. Do Not Just Remove the Banner or a Frontend Flag

Reference flow:

~~~text
User selects end
-> pause operations under the current context
-> send authenticated end request with appropriate protections
-> server terminates impersonation context per policy
-> server confirms or client reloads current context
-> purge stale data/forms/cache
-> rebuild actor workspace if actor session is still valid
~~~

A state-changing endpoint must use appropriate HTTP methods and anti-forgery protections. Do not use a GET link that inadvertently ends or switches identities.

If the actor session has expired, re-authentication may be required. Do not store the original token in JavaScript and self-restore privileges by reassigning that token.

OWASP describes session lifecycle management, rotating session identifiers upon privilege changes, and server-side invalidation. Impersonation mechanisms must integrate with the session model rather than only toggling UI state. [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html)

### 9.2. When the End Request Times Out

The server may have terminated the session while the response was lost, or it may not have received the request. The interface does not know the outcome yet.

Display a status similar to:

~~~text
Unable to confirm end of support mode.
Operations are paused. Rechecking status.
~~~

Do not hide the banner and show the actor account as if termination succeeded. Reload the context or retry the end operation under a safe contract before reopening the workspace.

Do not keep an assertion that "mode is still active" when unknown. Uncertainty must be accurately represented.

### 9.3. Closing Tabs, Back Navigation, and Stale Data

Closing a tab does not guarantee the server session has ended. The back button or browser page restoration cache (bfcache) may bring back the old interface.

When restored or when a tab becomes active again, verify the context before continuing operations. Cross-tab messaging can help update early, but does not replace server checks.

Do not persist permission conclusions in a long-lived frontend flag. Cached data must be partitioned by the appropriate context and cleared upon target switch; a URL-only cache key can mistakenly serve the previous customer's data.

## 10. In-Flight Requests and Asynchronous Work

### 10.1. Do Not Let Stale Responses Overwrite the New Interface

Example:

~~~text
Start loading orders for KH-4821.
User ends mode or switches to KH-9072.
Stale response arrives late.
~~~

Before binding data to the screen, verify the response still belongs to the current context and load generation. If not, discard that response.

Frontend requests can be aborted to reduce wasted work. Aborting does not prove the server did not process or rolled back the operation.

For sensitive data, also design subscription teardown, WebSocket context switching, and filtering of late-arriving events. Do not handle HTTP fetch alone.

### 10.2. Ending a Session Does Not Automatically Cancel Committed Commands

If a command was validly accepted before ending, it may already be enqueued. Policy must define:

- Should committed commands continue or be canceled?
- Does the worker check permissions at acceptance, before execution, or both?
- Up to what point can cancellation happen?
- How are unknown outcomes looked up or reconciled?

The banner disappearing is not proof that no background work remains. If related commands remain, the interface can provide appropriate status and management paths.

The worker must preserve the initiating actor, target, tenant, impersonation source, and committed content. Do not use system privileges to widen scope just because the user no longer sees the banner.

### 10.3. Invariants Are Still Independently Enforced

A support mode with a clear banner still must not:

- Bypass mandatory approvals.
- Change prices or payees outside authorized scope.
- Refund more than the total eligible amount.
- Create duplicate transactions on retry.
- Access objects belonging to another tenant.

If an action is permitted during impersonation, that action still goes through the corresponding domain, transaction, limit, and idempotency checks.

## 11. UI Lifecycle and Audit

### 11.1. Reference State Model

~~~mermaid
stateDiagram-v2
    [*] --> Verifying
    Verifying --> Normal: server confirms normal context
    Verifying --> Active: server confirms impersonation
    Verifying --> Unverified: unable to verify
    Normal --> Starting: request to enable support
    Starting --> Active: server issues context
    Starting --> Unverified: outcome unknown
    Active --> Ending: request to end
    Active --> Verifying: context changed or needs recheck
    Ending --> Normal: termination confirmed and actor valid
    Ending --> Unverified: outcome unknown
    Unverified --> Verifying: reload status
~~~

If authentication is no longer valid, the application also needs a re-login branch. Never transition automatically from `Unverified` to `Normal` simply because enough time has passed.

Verification or mode-transition states must enforce locks on object operations, rather than merely changing a text label.

### 11.2. Keeping Audit Meaningful

Appropriate audit trails should exist for:

- Start requests and successful context issuance.
- Target, tenant, actor, scope, reason, or support ticket per policy.
- Termination, expiration, and revocation.
- Requests blocked due to context mismatch.
- Business operations committed within the mode.
- Background commands and related outcomes.

Distinguish "user chose to end" from "server terminated context."

If logging a "banner rendered" event, it only reflects client-side information; it does not prove the user saw, understood, or consented. Do not use that event as a substitute for authorization and commit evidence.

Avoid logging events on every countdown tick or every component re-render. Audit logs must stay meaningful and not be buried in noise.

## 12. Testing Context Confusion and Logic Abuse

This table lists scenarios to test for an implementation, not results already executed on a specific system.

| Scenario | What to Verify |
|---|---|
| Impersonation enabled successfully | Banner displays actor, target, tenant, scope, and exit path |
| Context fetch fails at startup | Does not display as normal mode or allow actions by assumption |
| Navigation, scrolling, modals, small screens | User remains aware of context at the point of action |
| Mode indicated by color alone | Clear text information exists and works without color perception |
| Keyboard and screen reader | Can locate content, perceive changes, and operate the end button |
| Countdown updates | Does not cause live region to re-read continuously |
| Account name contains HTML or misleading labels | HTML does not execute; system labels and identifiers remain clear |
| Banner states view-only | All corresponding mutating actions are blocked on the server |
| Direct API, GraphQL, batch, or WebSocket calls | Policy cannot be bypassed by skipping the UI |
| Tab B switches target while Tab A holds stale form | Tab A cannot successfully submit to the new target |
| Modifying expected context or omitting header | Does not self-grant permissions or bypass required checks |
| Context changes between check and write | Decision follows the designed consistency boundary |
| Returning to tab or restoring cached page | Re-verifies context before continuing |
| KH-4821 response arrives after switching to KH-9072 | Stale data does not overwrite the new context |
| Cache holds data from previous target | Not reused for the new target |
| End button receives error or timeout | Displays unverified state, does not fake success |
| Actor session expires after ending | Cannot self-restore privileges from client-stored token |
| Exact moment support session expires | Server rejects per policy, independent of UI clock |
| Background command committed before ending | Handled per contract, not assumed canceled when banner disappears |
| Retrying same intent after context switch | Does not return wrong result or cause extra side effects |
| Support agent edits DOM to remove banner | Does not expand backend permissions |

Testing must observe the final UI, outgoing requests, server data, and committed side effects. A screenshot of a proper banner alone does not prove the context is safe.

For accessibility testing, perform actual interactions across relevant screen sizes and assistive technologies. Having an ARIA attribute does not automatically guarantee a proper experience.

## 13. Invariants to Maintain

An impersonation banner is effective when:

- Users are always aware of the real actor, target account, and relevant tenant.
- Content is built from server context, not self-asserted flags or display names.
- Displayed scope matches enforced permissions.
- Unverified contexts are never presented as ended or normal.
- Multiple tabs, caches, delayed responses, and retries cannot route requests to the wrong target.
- Ending the mode takes effect server-side and is confirmed before switching workspaces.
- All actions continue to enforce object-level authorization, state machines, transactions, and idempotency.

The banner helps humans choose the right action in the right context. The server must ensure that even if the UI is altered, stale, or absent, actions still cannot exceed the granted support scope.
