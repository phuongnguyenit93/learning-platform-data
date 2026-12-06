# Handling Login Changes, Logout, and Session Expiration Mid-Journey

> **Chapter:** Flow Security  
> **Module:** SPRING_WEB_FLOW

In the **SPRING_WEB_FLOW** module, you learn how to model multi-step web journeys using states, events, transitions, and subflows; organize form binding, validation, scopes, and sessions; integrate Spring MVC; and test and recover flows on error. A multi-step journey often spans many requests. During that time, the user may log in, log out, switch accounts, get locked, or let the session expire. Flows must re-verify identity and permissions before critical operations so they never continue with stale credentials.

This lesson focuses on coordinating the flow lifecycle with Spring Security and the HTTP session. You will distinguish login state from flow execution state, design branches for authentication changes, protect temporary data, and recover work after a session ends.

## Objectives

After this lesson, you will be able to:

- Explain why an existing flow does not mean the user is still logged in.
- Re-check current `Authentication` from Spring Security on each request or sensitive transition.
- Distinguish anonymous users, logged-in users, permission-denied users, and invalid accounts.
- Detect when the current account differs from the user who launched the flow.
- Design proper behavior upon logout or session invalidation.
- Recover journeys via safely persisted business drafts instead of relying on lost session data.
- Test login, logout, account switching, session timeouts, and expired flow executions.

## 1. Two Lifecycles to Track Separately

A multi-step flow can outlive a single HTTP request. Spring Web Flow manages flow execution state; Spring Security manages request identity and permissions. The two mechanisms are related but not identical.

| Component | What Does It Manage? | When Can It Change? |
|---|---|---|
| **Flow execution** | Current state, flow data, history, and continuation metadata | When the flow receives an event, finishes, or the execution expires. |
| **HTTP session** | Server-side data tied to the browser session | Upon inactivity timeout, logout, or application session invalidation. |
| **SecurityContext** | `Authentication` identifying the request's user | Upon login, logout, re-authentication, or context storage changes. |
| **Business draft** | Persisted business data for resuming work | Per the app's retention, expiration, and deletion policies. |

A flow execution may still sit in the session while the user just logged out in another tab. Conversely, a user may remain logged in while a specific flow execution has expired or been evicted from the repository.

Therefore, never treat loading a flow execution as proof the user is authenticated. Nor treat a present `Authentication` as proof an old flow remains valid.

~~~mermaid
flowchart TD
    A[Request continues flow] --> B[Read current Authentication]
    B --> C{Authenticated?}
    C -->|No| D[Require login or end flow]
    C -->|Yes| E{Same flow owner?}
    E -->|No| F[Deny and close old path]
    E -->|Yes| G{Has resource permission?}
    G -->|No| H[Access denied]
    G -->|Yes| I[Continue processing state]
~~~

These checks must run on the server. Hiding buttons or routing users to another view is merely UI support, not a security mechanism.

## 2. Where Does Current Authentication Come From?

In Spring Security-integrated apps, authenticated requests typically hold an `Authentication` in `SecurityContext`. The application can read it via `SecurityContextHolder`:

~~~java
Authentication authentication =
    SecurityContextHolder.getContext().getAuthentication();
~~~

Never assume `Authentication` always represents a real user. Depending on configuration, anonymous requests can also carry an `Authentication` representing an anonymous user. Check null, authentication status, and anonymous type according to your app's configuration.

Example provider returning minimal identity info:

~~~java
@Component
public class CurrentUserProvider {

    private final AuthenticationTrustResolver trustResolver =
        new AuthenticationTrustResolverImpl();

    public AppUserPrincipal currentUser() {
        Authentication authentication =
            SecurityContextHolder.getContext().getAuthentication();

        if (authentication == null
                || !authentication.isAuthenticated()
                || trustResolver.isAnonymous(authentication)) {
            return null;
        }

        Object principal = authentication.getPrincipal();

        if (principal instanceof AppUserPrincipal) {
            return (AppUserPrincipal) principal;
        }

        return null;
    }
}
~~~

`AppUserPrincipal` is an application-defined principal type. If your project uses `UserDetails` or another principal, cast to the actual type in use. Never blindly cast every principal to an internal user class.

The provider should expose only minimal required fields, such as user ID and display name. Never place passwords, access tokens, refresh tokens, or the entire `Authentication` object into flow scope for reuse in later states.

### Checking at Execution Time

Some flows store the user ID in flow scope at startup:

~~~java
context.getFlowScope().put("flowOwnerId", currentUser.getId());
~~~

This value is useful for binding the flow to whoever launched it. However, it is only a record of the starting owner, not proof that authentication remains valid.

At every sensitive transition, re-read current `Authentication` and compare:

~~~java
String ownerId =
    (String) context.getFlowScope().get("flowOwnerId");

AppUserPrincipal current = currentUserProvider.currentUser();

if (current == null) {
    return result("authenticationRequired");
}

if (!current.getId().equals(ownerId)) {
    return result("differentUser");
}
~~~

This check prevents a flow launched by account A from continuing under account B if both accounts log in sequentially in the same browser. For critical data, services still must check resource ownership directly before reading or writing.

## 3. Building an Identity and Permission Checking Action

Common checks can be grouped into an action so the flow receives clear outcome events. For instance, an action verifying whether the current user may continue viewing a booking:

~~~java
import org.springframework.stereotype.Component;
import org.springframework.webflow.action.AbstractAction;
import org.springframework.webflow.execution.Event;
import org.springframework.webflow.execution.RequestContext;

@Component("checkFlowAccessAction")
public class CheckFlowAccessAction extends AbstractAction {

    private final CurrentUserProvider currentUserProvider;
    private final BookingAccessService bookingAccessService;

    public CheckFlowAccessAction(
            CurrentUserProvider currentUserProvider,
            BookingAccessService bookingAccessService) {
        this.currentUserProvider = currentUserProvider;
        this.bookingAccessService = bookingAccessService;
    }

    @Override
    protected Event doExecute(RequestContext context) throws Exception {
        AppUserPrincipal current = currentUserProvider.currentUser();

        if (current == null) {
            return result("authenticationRequired");
        }

        String ownerId =
            (String) context.getFlowScope().get("flowOwnerId");

        if (!current.getId().equals(ownerId)) {
            return result("differentUser");
        }

        String bookingId =
            (String) context.getFlowScope().get("bookingId");

        if (!bookingAccessService.canContinue(current.getId(), bookingId)) {
            return result("accessDenied");
        }

        return result("allowed");
    }
}
~~~

The flow uses those events to choose the next branch:

~~~xml
<action-state id="checkFlowAccess">
    <evaluate expression="checkFlowAccessAction"/>
    <transition on="allowed" to="continueBooking"/>
    <transition on="authenticationRequired" to="loginRequired"/>
    <transition on="differentUser" to="flowOwnedByAnotherUser"/>
    <transition on="accessDenied" to="accessDenied"/>
</action-state>
~~~

This example illustrates structuring actions and transitions. Bean names, principal types, and services must be replaced with your application's components. Crucially, identity and permission checks happen on the server before subsequent actions read or update resources.

Never rely on a role or user ID variable submitted from a form. Those values are client-controlled. The service must identify the current user from the security context and verify permissions on the target booking or resource.

## 4. When the User Logs In Mid-Journey

Two common scenarios occur:

- The user starts the flow anonymously, then logs in to continue.
- The user opens a flow requiring authentication, their session expires, and then they log back in.

Spring Security may route unauthenticated requests to a login page per its entry point configuration. After successful login, the success handler or saved-request mechanism may send the user back to the prior URL. However, that URL might point to a flow execution that already expired or vanished with the session.

Therefore, define continuation behavior explicitly:

1. If the flow execution still exists and the app verifies owner, business state, and permissions, the flow may continue.
2. If the execution no longer exists, launch a fresh flow from a durably persisted draft.
3. If no valid draft exists, guide the user to start over.
4. If the logged-in user does not own the draft, deny access.

Do not assume Spring Security returning to a saved URL guarantees the flow was restored. Saved requests only aid post-authentication navigation; they do not guarantee flow state or form data survived.

### Do Not Store Credentials in the Flow While Waiting for Login

Never store passwords, verification codes, tokens, or `Authentication` objects in flow scope to resume after login. Let Spring Security manage authentication. When the next request arrives, the provider re-reads the current `SecurityContext`.

If work must be resumed, store only a random draft ID or reference code carrying no standalone access grant. The server must verify that the draft ID belongs to the authenticated user ID, remains valid, and is eligible to resume.

## 5. When the User Logs Out Mid-Flow

Logout typically clears `SecurityContext` and may invalidate the HTTP session. Under standard Spring Security defaults, the logout endpoint is handled via POST when CSRF protection is active; actual configs can customize URLs and methods.

Example logout form with Thymeleaf:

~~~html
<form th:action="@{/logout}" method="post">
    <input type="hidden"
           th:name="${_csrf.parameterName}"
           th:value="${_csrf.token}"/>
    <button type="submit">Log out</button>
</form>
~~~

If the application uses a different CSRF or logout endpoint configuration, the form must match it. Avoid creating arbitrary GET links for logout when the app expects POST and a CSRF token.

After logout, requests continuing the flow must be treated as unauthenticated. Never allow another tab to continue operations merely because it still holds an old execution URL or displays cached content.

Design explicit behaviors:

- Block reads or writes requiring authentication.
- Display a message that the session has ended.
- Allow the user to log back in if supported by the business workflow.
- Re-verify user ID after login.
- Discard or ignore drafts that have expired or no longer belong to the current user.

If logout invalidated the session, session-stored flow executions may no longer be accessible. Never rely on flow scope to undo logout or self-restore `Authentication`.

## 6. When the Session Expires

An HTTP session typically expires after an inactivity period or is invalidated by the application. The container does not necessarily notify open browser pages the instant expiration occurs. The user may still see the old screen, yet the next request no longer has the original session.

If the flow execution repository stores executions in the HTTP session, session destruction can render that execution unresumable. Exact behavior depends on repository configuration, session strategy, and framework version. Never promise users they will always resume at the exact old state after a session timeout.

A sound recovery flow:

~~~mermaid
flowchart TD
    A[Request continues flow] --> B{Session and execution still valid?}
    B -->|Yes| C[Check Authentication and permissions]
    B -->|No| D[Show session expired]
    D --> E{Valid business draft exists?}
    E -->|No| F[Start new journey]
    E -->|Yes| G[Log in again]
    G --> H{Correct draft owner?}
    H -->|No| I[Deny access]
    H -->|Yes| J[Load draft and launch new flow]
    C --> K[Continue state]
~~~

Expiration notices should help users understand what happened and what they can do next. If unsaved data lived only in flow scope, it may be unrecoverable once the session is destroyed. For long or high-value workflows, consider periodically saving drafts to durable storage.

### Distinguishing Three Types of Expiration

| Expiration Type | What Can Be Lost? | Handling Approach |
|---|---|---|
| HTTP session timeout | Session and session-bound data; session-backed executions may vanish | Re-authenticate and recover from a durable draft if available. |
| Flow execution timeout or cleanup | A specific execution is gone from the repository | Report execution expired and launch a new flow when eligible. |
| Business draft expiration | Business draft exceeded its continuation window | Require creating a new request or follow business renewal rules. |

These three timeouts can be configured independently. Never infer that a flow execution still exists just because the HTTP session hasn't expired, or that a draft remains valid just because the user is still logged in.

## 7. Switching Accounts in the Same Browser

A distinct risk arises when user A logs out and user B logs in on the same browser. A's old tab may still hold a flow execution URL or display a cached page.

On the next request, `SecurityContext` reflects user B. If the action only checks that an `Authentication` exists without comparing against the flow owner, B could continue a journey started by A.

Bind the flow to the user ID at launch:

~~~java
context.getFlowScope().put("flowOwnerId", currentUser.getId());
~~~

Before every sensitive operation, compare the current user ID with `flowOwnerId` and verify resource permissions via the service. On mismatch, return a dedicated event such as `differentUser` and direct the user to an explanatory page or close the flow per policy.

Never use the session ID as a business owner identifier. Session IDs can rotate upon login due to session fixation protection; user IDs and resource ownership must come from the identity system and business records.

### Session Fixation and Session ID Rotation

Spring Security typically enforces session fixation protection upon successful authentication. Depending on servlet container and configuration, the session ID may change while session attributes migrate, or a brand-new session may be created. Therefore:

- Never assume the session ID stays unchanged after login.
- Never use the session ID to bind flow ownership.
- Never manually store session IDs in flow scope or the database.
- Test whether flow executions continue working across login under your deployment configuration.
- Even if an execution survives, still verify `Authentication` and owner ID before continuing.

## 8. Saving Drafts for Safe Recovery

If data resides only in flow scope, session timeout can wipe it out. For important journeys, create a business draft in the service layer and persist it to a data store.

A draft should contain at least:

| Field | Purpose |
|---|---|
| `draftId` | Random draft identifier, not a credential. |
| `ownerId` | User owning the draft. |
| `status` | Status such as `DRAFT`, `SUBMITTED`, `EXPIRED`, or `CANCELLED`. |
| `payload` | Validated business data needed to resume. |
| `createdAt` / `updatedAt` | Track creation and modification timestamps. |
| `expiresAt` | Window limit during which resuming is allowed. |
| `version` | Supports detecting concurrent updates if needed. |

Example service creating and loading drafts:

~~~java
public Draft createDraft(String ownerId, BookingForm form) {
    return draftRepository.save(
        Draft.newDraft(ownerId, form, clock.instant())
    );
}

public Draft loadDraftForUser(String draftId, String currentUserId) {
    Draft draft = draftRepository.findById(draftId)
        .orElseThrow(DraftNotFoundException::new);

    if (!draft.getOwnerId().equals(currentUserId)) {
        throw new AccessDeniedException("Draft access denied");
    }

    if (draft.isExpired(clock.instant())
            || !draft.isResumable()) {
        throw new DraftNotResumableException();
    }

    return draft;
}
~~~

Exception types and methods in this example illustrate an application service. The essential point is checking owner, expiration, and status before returning data. Never load a draft solely from a client-supplied `draftId`.

When recovering, start a fresh flow execution from the verified draft. This avoids relying on stale snapshots and lets the application re-apply current rules. Before continuing, the service should re-check pricing, inventory, resource status, and permissions, as these may have changed since the draft was saved.

Never store credentials, session cookies, CSRF tokens, or access tokens inside a draft's payload.

## 9. Handling Account Status and Permission Changes

A user might remain logged in while their account is locked, a role is revoked, or resource access is removed mid-journey. Checking only that `Authentication` exists is insufficient.

At critical operations, verify:

1. Is the current principal valid per account policy?
2. Is the account active and unlocked?
3. Does the user have permission for the current operation?
4. Does the user have permission on the specific referenced resource?
5. Does business state still permit advancing?

For example, a user opens an order confirmation form while authorized, yet an administrator revokes their permission before they click Confirm. The confirmation action must check fresh permissions via the service. Never use a role list copied into flow scope at startup as a substitute for live checks.

You can distinguish events:

- **authenticationRequired:** no authenticated user present.
- **accountDisabled:** current account is no longer active.
- **differentUser:** logged-in user is not the flow owner.
- **accessDenied:** authenticated user lacks permission.
- **draftExpired:** draft can no longer be resumed.
- **allowed:** current step may proceed after checks pass.

Event names must match transitions in the flow definition. Never expose sensitive lock reasons or another owner's data in displayed messages.

## 10. Testing Login Changes and Session Expiration

Test across actions/services, flow execution, and the browser. Scenarios should include:

| Scenario | How to Execute | Expected Result |
|---|---|---|
| Logged in, continuing flow | Launch flow as account A and send next event | Action reads current `Authentication` and checks permissions before processing. |
| Anonymous accesses login-required flow | Open flow URL without logging in | Routed to login or `authenticationRequired` branch. |
| Login mid-journey | Start anonymously then log in | Resumes execution only if valid and owner verified; otherwise recovers from draft or starts fresh. |
| Logout in another tab | Open flow in tab A, log out in tab B, submit from tab A | Tab A's request prompts re-authentication or is blocked. |
| Account switch | Account A starts flow, logs out, account B logs in and opens old tab | B cannot continue A's flow. |
| Session timeout | Let session expire then send next request | Displays session-expired message and recovers per policy. |
| Flow execution expired | Keep session alive but use expired execution | Reports execution invalid; does not assume flow scope remains intact. |
| Another user's draft | Log in as B and submit A's `draftId` | Service denies access. |
| Expired draft | Resume draft past `expiresAt` | Refuses recovery; requires starting a new journey. |
| Revoked permission | Revoke permission after opening form, then send `confirm` | Service denies operation at execution time. |
| Duplicate submit after login | Resubmit request after redirect or refresh | Business action does not execute twice. |

### Testing Actions

Mock `CurrentUserProvider` or populate `SecurityContext` in tests to check:

- Missing `Authentication`.
- Anonymous `Authentication`.
- Valid principal.
- Principal of unsupported type.
- Current user ID differs from `flowOwnerId`.
- Service confirms user no longer has permission.

Verify the action returns the expected event ID and does not invoke write services when checks fail.

### Testing Flows and Browsers

Write flow integration tests confirming each event leads to the expected state. Run end-to-end browser tests verifying login redirects, logout, session cookies, multiple tabs, Back navigation, and old execution URLs.

Do not stop at verifying the login page appears. Confirm that after logging in, a user cannot resume another account's execution and every write operation re-checks permissions.

## 11. Common Pitfalls

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Flow continues after user logs out | Action only checks flow execution exists | Re-read `Authentication` on every request or sensitive transition. |
| User B sees User A's flow data | Owner ID not bound to flow or draft | Compare current principal against owner and check resource permissions. |
| Login succeeds but old URL errors out | Execution lived in lost session or left repository | Recover from verified draft or launch a fresh flow. |
| Sent back to start page after login | Saved request or old execution invalid | Handle return URL and business state explicitly; never promise old snapshot restoration. |
| Form data lost after timeout | Data lived only in flow scope/session | Persist durable drafts per policy if recovery is required. |
| Session ID rotation after login breaks flow | Assuming fixed session ID or rigid execution binding | Verify session fixation strategy and repository behavior for your version. |
| Locked account still confirms flow | Permissions or account status checked only at launch | Re-check at sensitive operations inside services. |
| `draftId` used to read another user's data | Service failed to verify owner ID | Bind draft to current principal on the server. |
| Logout fails or is rejected | Wrong endpoint, method, or CSRF token | Check Spring Security logout config and form submission. |
| Request from stale tab triggers execution error | Tab holds expired URL or snapshot | Show restart guidance or recover from draft. |

## 12. Flow Protection Checklist

- [ ] Flow owner recorded using user ID from authenticated principal.
- [ ] `Authentication` re-read from `SecurityContext` on current request.
- [ ] Anonymous users distinguished from authenticated users.
- [ ] Every sensitive operation checks permissions on the target resource.
- [ ] Flows never store passwords, tokens, cookies, or full `Authentication` in scope.
- [ ] Other users cannot resume a previous owner's flow or draft.
- [ ] Logout adheres to endpoint, method, and CSRF policies.
- [ ] Session timeout and flow execution timeout handled separately.
- [ ] Clear feedback shown when session or execution has expired.
- [ ] Recoverable drafts persisted durably with owner and `expiresAt`.
- [ ] Recovery launches a fresh flow after verifying draft and permissions.
- [ ] Account status, permissions, and business data re-checked before writes.
- [ ] Tested across multiple tabs, account switching, logout, timeouts, Back navigation, and duplicate submits.

## Conclusion

Spring Web Flow manages journey progress and execution snapshots; Spring Security identifies the request's user; the HTTP session has its own lifecycle. When login state changes, logout occurs, accounts switch, or sessions expire mid-journey, re-read `Authentication`, compare against the flow owner, check resource permissions, and handle old executions according to an explicit recovery policy. For workflows that must survive timeouts, persist a business draft with clear ownership and expiration, then start a new flow from the verified draft.
