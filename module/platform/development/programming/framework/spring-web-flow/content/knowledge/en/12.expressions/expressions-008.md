# currentEvent, currentUser, and User Information

> **Chapter:** Expressions  
> **Module:** SPRING_WEB_FLOW

In the **SPRING_WEB_FLOW** module, you learn how to model multi-step web journeys using states, events, transitions, and subflows; organize form binding, validation, scopes, and sessions; integrate Spring Web Flow with Spring MVC; and test and recover flows when errors occur. In the **Expressions** chapter, contextual values help flows read the current state and coordinate with application data. Two concepts to distinguish clearly are **currentEvent**, the event currently being processed by the flow, and **currentUser**, the authenticated user or user information provided by the application.

This lesson explains how to read the current event, expose user identity into Spring Web Flow expressions, retrieve needed profile information, and use that data safely in navigation. The focus is knowing where data comes from, how trustworthy it is, and which scope should hold it.

## Objectives

After this lesson, you will be able to:

- Explain that `currentEvent` is a flow event, not a user identity or a form parameter.
- Read the current event's ID in Java or in flow expressions where supported by the context.
- Distinguish `currentUser` from user data submitted by the browser.
- Expose the current user through a controlled bean or expression variable.
- Fetch profile details from a service based on the authenticated identity.
- Choose appropriate data to place in flow scope or view scope.
- Enforce server-side authorization and write tests for logged-in users, anonymous users, and unauthorized users.

## 1. Two Distinct Types of Context

A flow processes events to move from one state to another. At the same time, the application may need to know who is performing that journey. These are two separate sources of information:

| Value | Answers Question | Typical Source |
|---|---|---|
| **currentEvent** | Which event did the flow just receive? | Event in the current flow execution. |
| **currentUser** | Who is authenticated in the current request? | Security context or the application's user-identity service. |
| **user profile** | What makes up that user's business profile? | User service or business data store. |

For example, a user in the **review** state clicks the confirm button. The flow receives the **confirm** event; that is `currentEvent`. The request is also sent by a logged-in account with user ID **U-204**; that is the `currentUser` identity. A user service can look up the profile for their display name, account status, or organization.

Never use an event ID to infer identity. Nor use a user ID submitted from a form to replace the authenticated identity. Events describe flow-control intent; identity comes from the application's authentication mechanism.

## 2. Reading currentEvent

An **Event** is a signal received by the flow to execute a transition or handle processing in the current state. An event has an ID, such as **next**, **back**, **confirm**, **cancel**, or an application-defined name.

In Java, an action receives **RequestContext** and can read the current event through the context API:

~~~java
import org.springframework.webflow.execution.Event;
import org.springframework.webflow.execution.RequestContext;

public Event inspectCurrentEvent(RequestContext context) {
    Event event = context.getCurrentEvent();

    if (event == null) {
        return null;
    }

    String eventId = event.getId();
    // Use eventId for logic matching the current state.
    return event;
}
~~~

`getCurrentEvent()` can return `null` when an action runs in a context that does not yet have a current event. Therefore, check for `null` before reading the ID. Do not assume every flow launch starts with a button-triggered event from the user.

In flow expressions, **currentEvent** is the context variable representing the current event. You can read the event ID directly via its property:

~~~xml
<transition on="confirm" to="completed">
    <evaluate expression="@auditService.record(currentEvent.id)"/>
</transition>
~~~

This example records the **confirm** event before the flow moves to the **completed** state. This variable reflects the current flow execution's event; it is not an HTML button name or an arbitrary request parameter. In a Java action, you can read the same context via **RequestContext.getCurrentEvent()**. If the action runs when no event is present, check for `null` before reading the ID.

Another option is moving event reading into a Java action. This suits cases requiring null checks, structured logging, or handling multiple event types:

~~~java
public Event doExecute(RequestContext context) throws Exception {
    Event current = context.getCurrentEvent();

    if (current == null) {
        return result("noCurrentEvent");
    }

    String eventId = current.getId();
    auditService.record(eventId);

    return success();
}
~~~

The action can return **noCurrentEvent** if that case is explicitly modeled in the flow. If no transition exists for that outcome, choose handling aligned with the action's contract rather than emitting an arbitrary event.

### Using currentEvent for Its Intended Purpose

`currentEvent` is useful when you need to:

- Record the navigation signal the flow just received.
- Distinguish events within a shared action or transition.
- Diagnose why a flow chose a particular branch.
- Trigger business logic matching a flow-defined event.

Never use `currentEvent` to make access-control decisions. A **confirm** event only tells you the user submitted a confirmation request; it does not prove the user is authorized to confirm the open object.

## 3. Where Does currentUser Come From?

Spring Web Flow provides flow context, while the application still defines user identification and authentication. In an application integrated with Spring Security, authentication info usually resides in **SecurityContextHolder**. The principal may be a **UserDetails** object, a custom application principal class, or a principal type returned by an OpenID Connect provider.

Do not assume **currentUser** is automatically present in every expression context. If you want to use this name in flow expressions, expose a bean or register an expression variable with an explicit contract. The example below uses the **currentUserProvider** bean.

A simple provider can read `Authentication` and map the principal to a minimal info object:

~~~java
import org.springframework.security.authentication.AuthenticationTrustResolver;
import org.springframework.security.authentication.AuthenticationTrustResolverImpl;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.stereotype.Component;

@Component("currentUserProvider")
public class CurrentUserProvider {

    private final AuthenticationTrustResolver trustResolver =
        new AuthenticationTrustResolverImpl();

    public UserSummary getCurrentUser() {
        Authentication authentication =
            SecurityContextHolder.getContext().getAuthentication();

        if (authentication == null
                || !authentication.isAuthenticated()
                || trustResolver.isAnonymous(authentication)) {
            return null;
        }

        Object principal = authentication.getPrincipal();

        if (principal instanceof AppUserPrincipal) {
            AppUserPrincipal user = (AppUserPrincipal) principal;
            return new UserSummary(user.getId(), user.getDisplayName());
        }

        return null;
    }
}
~~~

**AppUserPrincipal** and **UserSummary** are application-defined types. The provider must know the actual principal produced by the project's authentication mechanism. If the application uses another principal type, convert that type explicitly. Never cast every principal blindly to a single system `User` class.

**AuthenticationTrustResolver** helps distinguish anonymous accounts from authenticated users. Checking `isAuthenticated()` alone is insufficient in some setups, because an anonymous authentication token can still be marked authenticated.

### Exposing currentUser in Flow Expressions

When the bean is registered and the expression context permits bean access using Spring EL syntax, you can retrieve user info as follows:

~~~xml
<evaluate expression="@currentUserProvider.currentUser"
          result="flowScope.currentUser"/>
~~~

The expression **@currentUserProvider.currentUser** reads the `currentUser` property from the `currentUserProvider` bean, corresponding to `getCurrentUser()`. The result is saved into **flowScope.currentUser** so subsequent states can use it.

Afterward, expressions can safely access properties on that object:

~~~xml
<evaluate expression="@welcomeService.prepare(flowScope.currentUser.id)"
          result="flowScope.welcomeData"/>
~~~

Only use this expression after verifying the user exists. If the flow permits unauthenticated guests, include a null-handling branch or a state requiring login before accessing `id`.

Data stored in flow scope can then be used to display the name:

~~~html
<p>Hello, <span th:text="*{currentUser.displayName}"></span></p>
~~~

This is merely an illustrative example for a view engine with matching syntax; actual model access depends on the view technology and how the application exposes flow scope to the model. Avoid assuming all view engines share identical syntax.

## 4. Fetching User Information by Need

The authenticated identity typically provides only an identifier and necessary authentication metadata. Business data such as address, department, profile status, or personal preferences should be loaded via a dedicated service.

Service example:

~~~java
public interface UserProfileService {
    UserProfile findProfile(String userId);
}
~~~

An action or flow-supporting bean can combine `currentUserProvider` with `UserProfileService`:

~~~java
UserSummary user = currentUserProvider.getCurrentUser();

if (user == null) {
    return result("authenticationRequired");
}

UserProfile profile = userProfileService.findProfile(user.getId());

if (profile == null) {
    return result("profileMissing");
}

context.getFlowScope().put("userProfile", profile);
return success();
~~~

The code shows three information layers serving distinct purposes:

- **Authentication:** authentication proof and principal supplied by the security system.
- **UserSummary:** minimal identifying info the flow needs for navigation or display.
- **UserProfile:** business data queried from a service using the authenticated user ID.

There is no need to load the entire user profile at flow startup if later states do not use it. Fetching just enough data reduces queries and limits personal data retained in the session.

### Choosing Which Data May Enter the Flow

| Data | Can It Be Placed in Flow Scope? | Notes |
|---|---|---|
| Authenticated user ID | Yes, when the flow needs it across multiple states | Still enforce authorization on every resource. |
| Display name | Yes, if needed for display during the journey | May become stale if the profile is updated while the flow runs. |
| Roles or permissions | Only when explicitly needed | Do not rely on a stale copy for long-lived authorization. |
| Email, phone number, address | Only when the flow genuinely needs it | Minimize scope and retention duration. |
| Passwords, access tokens, refresh tokens | Never put in flow scope for display or passing across states | Let the security mechanism manage credentials and tokens. |
| Entire `Authentication` object | Not recommended | May contain sensitive credentials or implementation-specific state. |

Flow scope lives for the duration of a flow execution. It is neither a profile store nor a replacement for a security session. If the user logs out, permissions are revoked, or the account is locked while a flow still exists, the application must re-verify authentication status and permissions before sensitive operations.

## 5. Using User Information in Navigation

Suppose an application has a profile view-and-edit flow. Logged-in users can view their own profile; certain users with administrative permissions can view profiles within their assigned scope.

The branches can be modeled as:

~~~mermaid
flowchart TD
    A[Start flow] --> B{Has currentUser?}
    B -->|No| C[Require login]
    B -->|Yes| D[Load profile by user id]
    D --> E{Has access permission?}
    E -->|No| F[Show access denied]
    E -->|Yes| G[Show profile]
    G --> H{What does user choose?}
    H -->|View| I[View profile]
    H -->|Edit| J[Check edit permission and update]
~~~

Flow XML can represent the action's outcomes:

~~~xml
<action-state id="loadProfile">
    <evaluate expression="loadProfileAction"/>
    <transition on="success" to="showProfile"/>
    <transition on="authenticationRequired" to="loginRequired"/>
    <transition on="profileMissing" to="profileNotFound"/>
    <transition on="accessDenied" to="accessDenied"/>
</action-state>
~~~

Inside `loadProfileAction`, the application needs to:

1. Obtain the authenticated identity from the provider.
2. Verify that the identity exists and the account remains active.
3. Identify the profile or resource being accessed.
4. Call a service to verify ownership or administrative authorization.
5. Put only permitted data into scope.
6. Return an event matching the outcome.

Do not check a broad role alone and grant access to every profile. Permissions typically depend on the specific resource: a user may view their own profile without being allowed to view someone else's. Business services must verify permission against the exact target object before reading or writing data.

## 6. currentUser Does Not Replace Authorization Checks

Having an identity does not mean having permission. An authenticated user may still lack permission to view or update a specific resource.

Rules to follow:

- Never trust user ID, role, or owner ID sent via query strings or forms.
- Retrieve identity from `SecurityContext` or an application-trusted configured provider.
- Check permissions in the service or server-side security layer before reading, updating, or deleting resources.
- For critical operations, re-check permissions at execution time to avoid acting on revoked rights.
- Use route protection, method security, or Spring Security integration suited to your application; flow expressions only help coordinate UI branches.
- When the user is unauthenticated, route to a login branch or terminate the flow per application policy.

For example, an expression calling a service:

~~~xml
<evaluate expression="@profileService.updateForCurrentUser(
    flowScope.currentUser.id,
    flowScope.profileForm)"/>
~~~

`updateForCurrentUser` must verify on its own that the current user is permitted to modify the corresponding profile. Do not assume the request is valid solely because the flow passed through `editProfile`. A user can craft direct requests or try to resume an old flow execution; every sensitive operation must still be validated server-side.

## 7. Avoid Confusing User Data with Request Data

Several values look similar yet carry different levels of trust:

| Value | Example | Usage |
|---|---|---|
| Authenticated principal | `AppUserPrincipal` | Authoritative user identity source from security mechanism. |
| `currentUser` in flow | `UserSummary` | Minimal info provided by the application for expressions. |
| User ID from form | `targetUserId` | Untrusted input; must verify permissions and resource ownership. |
| User profile | `UserProfile` | Business data queried by a service. |
| `currentEvent` id | `confirm` | Flow-control signal, not a user ID or permission. |

An unsafe example is taking `userId` from a form and loading a profile directly:

~~~java
String userId = context.getRequestParameters().get("userId");
UserProfile profile = userProfileService.findProfile(userId);
~~~

Without an authorization check, a user could alter the parameter to try reading another user's profile. Instead, get the authenticated identity from the provider and check permission for the target resource:

~~~java
UserSummary current = currentUserProvider.getCurrentUser();

if (current == null) {
    return result("authenticationRequired");
}

String requestedProfileId =
    context.getRequestParameters().get("profileId");

if (!profileService.canView(current.getId(), requestedProfileId)) {
    return result("accessDenied");
}

UserProfile profile = profileService.findById(requestedProfileId);
context.getFlowScope().put("userProfile", profile);

return success();
~~~

Even when `profileId` is a valid business input, it remains client-supplied data. Authorization checks must happen before placing the profile into flow scope or rendering data to a view.

## 8. Lifecycle, Scopes, and Login Session Changes

User information can be re-fetched on every request or captured as a summary when the flow starts. Choose based on purpose:

- If you only need to display a name across a few states, fetching `UserSummary` into flow scope may suffice.
- If you need current account status or live permissions, query again via the provider/service at execution time.
- If a flow is long-lived, do not treat `currentUser` saved at startup as proof of continuing authentication.
- If the user logs out, switches accounts, or their session expires, the flow must re-evaluate authentication state rather than continuing with stale data.

Never put credentials or credential-bearing objects into view scope, flow scope, or conversation scope. Never expose access tokens, refresh tokens, passwords, or session IDs in display expressions. Such data must be managed by the appropriate security layer.

If the application permits long-running flows, define clear behavior when the login session changes: require re-authentication, end the old flow, or reload user info. Never allow a flow started under account A to keep executing actions under account B simply because stale data sits in scope.

## 9. Common Errors and How to Investigate Them

| Symptom | Possible Cause | How to Check |
|---|---|---|
| `currentEvent` is null | Action ran before an event occurred or outside a transition context | Inspect action placement and handle null. |
| Cannot read `currentEvent` | Expression runs outside an event context or expression context lacks this variable | Check evaluation point and Spring Web Flow version; read event via `RequestContext` in a Java action if appropriate. |
| `currentUser` expression unrecognized | Application has not registered the corresponding variable or bean | Expose provider and use properly configured bean reference. |
| `currentUser` returns null | Not logged in, session expired, anonymous, or provider does not recognize principal | Check `Authentication` and actual runtime principal type. |
| Principal cast exception | Application uses a different principal type than assumed by code | Check runtime type and convert explicitly. |
| Displayed username is stale | Flow scope holds an earlier snapshot | Reload profile when fresh data is needed. |
| User can view another user's profile | Using user ID from request without authorization check | Get identity from security context and check resource permission. |
| Flow still operates after logout | Stale user data remains in scope | Re-check authentication on sensitive actions and invalidate old flows. |
| Event is right but routes to wrong state | Event ID mismatches transition or current state differs from expected | Log state, event ID, and selected transition. |

When debugging, log only the minimal needed event ID, flow ID, and internal user code. Never log full principals, credentials, tokens, cookies, or unnecessary personal details. Logs should suffice for tracing without becoming a store of sensitive data.

## 10. Testing currentEvent and currentUser

Testing should separate the provider, actions, and the flow:

### Testing the User Provider

Cover these cases:

- `SecurityContext` has no `Authentication`.
- `Authentication` is anonymous.
- Principal is of an application-supported type.
- Principal is of an unsupported type and the provider handles it safely.
- Account is locked or invalid under application policy.

Verify the provider returns `UserSummary` with expected fields and excludes credentials from the result.

### Testing Actions Reading currentEvent

Construct a `RequestContext` with an appropriate event using the test fixtures for your Spring Web Flow version. Verify the action reads the event ID properly, handles a missing event cleanly, and returns the expected outcome. Do not test events merely by comparing hard-coded strings in a test without verifying the real event source.

### Testing Flow Expressions and Transitions

Use flow integration tests to verify:

- The **confirm** event is accepted in the right state.
- The audit expression reads `currentEvent.id`.
- The provider is invoked inside the expression context.
- Anonymous users route to the login-required branch.
- Authenticated users lacking permission route to the access-denied branch.
- Authorized users advance to the appropriate view or edit profile state.
- Profile data in scope holds only necessary fields.

### Testing Access Security

Try altering the user ID or profile ID in requests. Outcomes must still obey the authenticated principal's permissions. Also test logging out or expiring the session while a flow remains active to ensure sensitive operations cannot continue with stale info.

## 11. Checklist for Using currentEvent and currentUser

- [ ] `currentEvent` is read from the right flow context with null checking.
- [ ] Event IDs drive routing or auditing, never authentication.
- [ ] `currentUser` is exposed via an explicitly configured provider or expression variable.
- [ ] The provider distinguishes authenticated users from anonymous ones.
- [ ] Principals are converted safely into controlled application types.
- [ ] User profiles are loaded via a service using the authenticated identity.
- [ ] Client-submitted user IDs or roles are never trusted.
- [ ] Services enforce resource-level authorization on the server side.
- [ ] Flow scope keeps only required fields with an appropriate lifetime.
- [ ] Logout, session timeout, and permission changes are handled.
- [ ] Logs and views do not leak credentials or unnecessary personal data.
- [ ] Tests cover events, principals, anonymous users, access denied, and transition branches.

## Conclusion

`currentEvent` indicates which signal the flow is currently processing; `currentUser` represents the user identity authenticated by the application and exposed to the expression context. Read events from `RequestContext` or flow request context, supply user identity through an explicit provider, load profiles via services, and verify resource-level permissions server-side. By separating events, identity, profiles, and request parameters, expressions in Spring Web Flow become clearer, easier to test, and far more secure.
