# Customizing AuthorizationManager on Supported Versions

Spring Web Flow (SWF) lets you protect **flows, states, and transitions** using the `secured` element in flow XML. When an application only uses standard roles, Spring Security's default authority-based manager can suffice. However, many systems need permission checks by **permission**, tenant, resource type, or business policy. In those cases, you customize `AuthorizationManager` to decide whether the current user may enter a flow or state or execute a transition.

This lesson belongs to the **Flow Security** chapter of the `SPRING_WEB_FLOW` module. The focus is on the `SecurityFlowExecutionListener#setAuthorizationManagerInitializer` hook, the `AuthorizationManager` contract, reading `SecurityRule`, choosing a manager per rule, and API differences across Spring Security generations. We will also distinguish flow protection from URL and method protection, since no single layer can replace all others.

Examples build on **Spring Web Flow 3.0.2 + Spring Framework 6.x + Spring Security 6.x**. Version comparisons cover Web Flow 2.5.x, 3.0.0, 3.0.1/3.0.2, and 4.0.x; Spring Security 5.5+, 6.4+, and 7.x. Use your application's dependency management to verify the exact combination before applying.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the role of `AuthorizationManager` and how it differs from `AccessDecisionManager`.
2. Identify which Web Flow versions support the `setAuthorizationManagerInitializer` hook.
3. Understand the difference between `AuthorizationManager#check` and `AuthorizationManager#authorize`.
4. Declare flow, state, and transition protection using the `secured` element.
5. Register `SecurityFlowExecutionListener` on `FlowExecutor`.
6. Write a custom manager based on `SecurityRule`, `Authentication`, and business permissions.
7. Handle `any`/`all` policies, unauthenticated users, and non-existent permissions in a fail-closed manner.
8. Distinguish flow authorization from request authorization, method security, and data-level permission checks.
9. Test allowed access, denied access, invalid events, and swallowed authorization errors.
10. Plan migrations from `AccessDecisionManager` to `AuthorizationManager` by version.

## 2. What Problem Does AuthorizationManager Solve?

In Spring Security, **authentication** answers "who is the user?", whereas **authorization** answers "what is that user allowed to do?". An `Authentication` object present in `SecurityContext` typically holds the principal and `GrantedAuthority` instances.

`AuthorizationManager<T>` receives:

- `Supplier<Authentication>`: source providing the current identity, read when needed.
- `T object`: the object/context being checked.
- Decision result: allow or deny access.

Introduced in Spring Security 5.5 as a new web/filter authorization API, `AuthorizationManager` was extended in Spring Security 5.6 to method security. It was designed to gradually replace the `AccessDecisionManager` and `AccessDecisionVoter` model.

| API | Purpose |
| --- | --- |
| `Authentication` | User identity and authorities |
| `GrantedAuthority` | A granted permission/authority |
| `AuthorizationManager<T>` | Access decision for a context of type `T` |
| `AuthorizationDecision` | Boolean allow/deny result |
| `AuthorizationResult` | General result contract in newer versions |
| `SecurityRule` (Web Flow) | List of security attributes and matching mode |
| `SecurityFlowExecutionListener` | Runs checks when a flow/state/transition is secured |

### 2.1. AuthorizationManager Is Not AuthenticationManager

The names are similar, but their responsibilities differ:

| Component | Responsibility | Example |
| --- | --- | --- |
| `AuthenticationManager` | Validates credentials and produces `Authentication` | Checking username/password |
| `AuthorizationManager` | Decides whether an `Authentication` may access a resource | Does it have `booking:confirm` permission? |

Do not call `AuthenticationManager` to check permissions on a transition. Once Spring Security authenticates the flow request, `SecurityFlowExecutionListener` uses the current `Authentication` to perform authorization.

### 2.2. What Data Can AuthorizationManager Inspect?

A manager can rely on simple authorities:

~~~java
boolean granted = authentication.getAuthorities().stream()
    .anyMatch(authority -> "booking:read".equals(authority.getAuthority()));
~~~

Or it can call a policy service to evaluate tenant, owner, record status, validity window, or rules from a policy engine. For conditions depending on **a specific business record**, the service processing that record must still verify permissions at operation time. Do not assume the `Object` passed by the flow listener to the manager is always a booking entity or form object.

## 3. Which Versions Support Web Flow's Custom Hook?

Check this before writing code. Spring Security introduced `AuthorizationManager` in 5.5, but **that does not mean every Spring Web Flow version has an API integrating this manager**.

| Spring Web Flow | `SecurityFlowExecutionListener` Security Integration | How to Customize |
| --- | --- | --- |
| 2.5.x | Uses `AccessDecisionManager`; no `setAuthorizationManagerInitializer` | Configure `AccessDecisionManager` using legacy APIs |
| 3.0.0 | Reference guide for this release still showed custom `AccessDecisionManager` | Do not assume the new hook exists |
| **3.0.1** | Added `setAuthorizationManagerInitializer(Function<SecurityRule, AuthorizationManager<Object>>)` | Use custom `AuthorizationManager` |
| **3.0.2** | Has initializer hook | Use custom `AuthorizationManager` |
| **4.0.x** | Reference continues supporting custom `AuthorizationManager` | Use initializer and compatible Spring Security APIs |

Web Flow Javadoc clearly notes `setAuthorizationManagerInitializer` appeared in **3.0.1**. Methods `getAccessDecisionManager`, `setAccessDecisionManager`, `getConfigAttributes`, and `createAccessDecisionManager` were marked deprecated for removal at that milestone. Therefore:

- Web Flow 2.5.x projects: do not call `setAuthorizationManagerInitializer`; that method does not exist in that version's API.
- Web Flow 3.0.0 projects: check the exact artifact's Javadoc before following 3.0.1+ examples.
- Web Flow 3.0.1/3.0.2 or 4.0.x projects: use the documented initializer hook.

### 3.1. Spring Security Versions Also Change the API Signature

| Spring Security | `AuthorizationManager` Abstract API | Notes |
| --- | --- | --- |
| 5.5–6.3 | `check(Supplier<Authentication>, T)` returning `AuthorizationDecision` | Older manager API |
| **6.4–6.x** | `check(...)` still exists but deprecated; `authorize(...)` added | Prefer `authorize` when writing explicit new code |
| **7.x** | `check(...)` removed; uses `authorize(...)` returning `AuthorizationResult` | Implementations overriding only `check` will not compile |

`AuthorizationDecision` implements `AuthorizationResult`, so a lambda returning `new AuthorizationDecision(true/false)` works with the functional interface of each API branch. However, if you write an **anonymous class** explicitly overriding a method, you must override the exact signature of your target version:

- Spring Security 5.5–6.3: override `check`.
- Spring Security 6.4–6.x: can override `authorize` to follow the new API, though `check` remains.
- Spring Security 7.x: override `authorize`; `check` no longer exists.

### 3.2. Choosing the Right Version Stack

| Illustrative Combination | Assessment |
| --- | --- |
| Web Flow 2.5.x + Spring 5 + Security 5.x | Use legacy `AccessDecisionManager` listener; no initializer |
| Web Flow 3.0.1/3.0.2 + Spring 6 + Security 6.x | Has initializer; Security 6.4+ recommends `authorize` API |
| Web Flow 4.0.x + Spring 7 + Security 7.x | Has initializer; must use `authorize`, not `check` |

Do not look only at the Spring Framework version number. Check actual dependencies of `spring-security-core`, `spring-security-config`, `spring-security-web`, `spring-webflow`, and starters/BOMs.

## 4. Securing a Flow Requires All Three Components

Web Flow documentation describes a three-step process:

1. Configure Spring Security to authenticate users and enforce HTTP policies.
2. Declare `secured` elements in the flow to specify protected flows/states/transitions.
3. Register `SecurityFlowExecutionListener` on `FlowExecutor` to enforce those rules.

If you only add `<secured>` to XML without registering the listener, **rules inside the flow are not enforced**. If you only register the listener without rules, no specific flow-level policy is declared.

~~~mermaid
flowchart TD
    A["HTTP request to flow"] --> B["Spring Security FilterChain"]
    B --> C["Authentication in SecurityContext"]
    C --> D["Web Flow receives flow execution"]
    D --> E["SecurityFlowExecutionListener"]
    E --> F["Reads SecurityRule from flow/state/transition"]
    F --> G["AuthorizationManagerInitializer selects manager"]
    G --> H{"AuthorizationManager decides"}
    H -->|"Granted"| I["Allow entering state or executing transition"]
    H -->|"Denied"| J["Throw AccessDeniedException"]
    J --> K["Spring Security handles exception per config"]
~~~

### 4.1. Distinguishing Three Protection Layers

| Layer | What Does It Protect? | Example |
| --- | --- | --- |
| HTTP request authorization | URLs/HTTP requests | `/admin/**` only for ADMIN |
| Flow authorization | Flows, states, transitions | Only users with `booking:read` enter review state |
| Method/domain authorization | Services and business data | Only booking owner or staff can confirm booking |

A user might be allowed to hit URL `/booking` yet lack permission to enter the `review` state. Conversely, the flow listener allowing a transition does not automatically protect another REST endpoint calling the same service. Place domain checks in services/methods whenever rules depend on specific resources.

## 5. Declaring `secured` in Flow XML

Web Flow allows placing `secured` at three levels:

- **Flow:** protects starting the flow.
- **State:** protects entering a state.
- **Transition:** protects executing a transition.

Booking flow example:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow">

    <secured attributes="booking:read"/>

    <view-state id="details" view="booking/details">
        <transition on="next" to="review"/>
    </view-state>

    <view-state id="review" view="booking/review">
        <secured attributes="booking:read"/>

        <transition on="back" to="details"/>
        <transition on="confirm" to="completed">
            <secured attributes="booking:confirm"/>
        </transition>
    </view-state>

    <end-state id="completed" view="booking/completed"/>
</flow>
~~~

In this example:

- To start the flow, the user needs the flow-level `booking:read` rule.
- The `review` state also requires `booking:read`.
- The `confirm` event additionally requires `booking:confirm`.

These are illustrative string permissions, not default roles. A custom manager decides how to interpret these strings. If the flow is blocked at the flow level, downstream state or transition rules cannot reopen access.

### 5.1. The `attributes` and `match` Attributes

`attributes` is a comma-separated list of strings:

~~~xml
<secured attributes="booking:read, booking:export"/>
~~~

`match` has two values:

| Value | Meaning |
| --- | --- |
| `any` | Only one attribute needs to be accepted |
| `all` | All attributes must be accepted |

The default is `any`. **Web Flow documentation notes that `match` is only applied by the default manager.** When replacing it with a custom `AuthorizationManager`, read `SecurityRule#getComparisonType()` and implement `any`/`all` semantics yourself if your policy needs to preserve that behavior.

## 6. Registering SecurityFlowExecutionListener

A flow rule only takes effect when the listener is attached to the executor.

### 6.1. Java Configuration

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.webflow.config.AbstractFlowConfiguration;
import org.springframework.webflow.definition.registry.FlowDefinitionRegistry;
import org.springframework.webflow.executor.FlowExecutor;
import org.springframework.webflow.security.SecurityFlowExecutionListener;

@Configuration
public class WebFlowSecurityConfiguration extends AbstractFlowConfiguration {
    @Bean
    FlowExecutor flowExecutor(
            FlowDefinitionRegistry flowRegistry,
            SecurityFlowExecutionListener securityFlowExecutionListener) {
        return getFlowExecutorBuilder(flowRegistry)
            .addFlowExecutionListener(securityFlowExecutionListener)
            .build();
    }
}
~~~

This is skeleton configuration. When adding the custom initializer in Section 7, the listener bean uses a policy service to choose managers.

### 6.2. XML Configuration

~~~xml
<webflow:flow-executor id="flowExecutor"
                       flow-registry="flowRegistry">
    <webflow:flow-execution-listeners>
        <webflow:listener ref="securityFlowExecutionListener"/>
    </webflow:flow-execution-listeners>
</webflow:flow-executor>

<bean id="securityFlowExecutionListener"
      class="org.springframework.webflow.security.SecurityFlowExecutionListener"/>
~~~

Both Java Config and XML must ensure **the right listener is attached to the executor running the flow**. If the application has multiple `FlowExecutor`s, check that the listener is registered on the executor handling the protected flows.

## 7. Customizing AuthorizationManager with an Initializer

The primary hook in Web Flow 3.0.1+ is:

~~~java
SecurityFlowExecutionListener#setAuthorizationManagerInitializer(
    Function<SecurityRule, AuthorizationManager<Object>> initializer
)
~~~

The initializer receives a `SecurityRule` and returns an `AuthorizationManager<Object>` suited for that rule. By default, `SecurityRule#getAuthorizationManager()` constructs a manager based on `AuthorityAuthorizationManager`. You can replace the default with your own permission policy.

### 7.1. Declaring a Policy Service

Suppose the system uses permissions `booking:read` and `booking:confirm` instead of roles:

~~~java
package com.example.security;

import org.springframework.security.core.Authentication;

public interface BookingPermissionPolicy {
    boolean hasPermission(Authentication authentication, String permission);
}
~~~

Implementations can inspect authorities in `Authentication`, query a permission store, or call a policy service. This interface decouples business logic from the listener and is easy to mock in unit tests.

### 7.2. Creating a Listener Using the Custom Manager

Place the bean method below in the same configuration class holding `flowExecutor` from Section 6. This is an additional method in that class; do not create a second class with the same name.

~~~java
import java.util.Collection;

import org.springframework.security.authorization.AuthorizationDecision;
import org.springframework.security.core.Authentication;
import org.springframework.webflow.security.SecurityRule;

import com.example.security.BookingPermissionPolicy;

@Bean
SecurityFlowExecutionListener securityFlowExecutionListener(
            BookingPermissionPolicy permissionPolicy) {

        SecurityFlowExecutionListener listener =
            new SecurityFlowExecutionListener();

        listener.setAuthorizationManagerInitializer(rule -> {
            Collection<String> required = rule.getAttributes();

            return (authenticationSupplier, secureObject) -> {
                Authentication authentication = authenticationSupplier.get();

                if (authentication == null || !authentication.isAuthenticated()
                        || required == null || required.isEmpty()) {
                    return new AuthorizationDecision(false);
                }

                boolean granted;
                if (rule.getComparisonType() == SecurityRule.COMPARISON_ALL) {
                    granted = required.stream().allMatch(
                        permission -> permissionPolicy.hasPermission(
                            authentication, permission));
                } else if (rule.getComparisonType()
                        == SecurityRule.COMPARISON_ANY) {
                    granted = required.stream().anyMatch(
                        permission -> permissionPolicy.hasPermission(
                            authentication, permission));
                } else {
                    granted = false;
                }

                return new AuthorizationDecision(granted);
            };
        });

    return listener;
}
~~~

This is a lambda-based Java example compatible with the abstract method change in `AuthorizationManager`: on older branches the lambda implements `check`; on Spring Security 7 it implements `authorize`. `AuthorizationDecision` is also an `AuthorizationResult`, so the same lambda body returns valid results for both API styles. When writing an anonymous class with `@Override`, you must pick the exact method of your target version.

### 7.3. Why Does the Example Read SecurityRule?

`SecurityRule` provides:

- `getAttributes()`: the permission strings declared in `secured`.
- `getComparisonType()`: `COMPARISON_ANY` or `COMPARISON_ALL` mode.
- `getAuthorizationManager()`: the default authority-based manager.

Managers are chosen per rule. Consequently, a flow can use many kinds of permissions while the listener reuses a single policy service.

### 7.4. Handling Anonymous Authentication

In Spring Security, an anonymous token can still have `isAuthenticated() == true`. If a policy allows only logged-in users, do not rely solely on `isAuthenticated()`. Use `AuthenticationTrustResolver` or check for anonymous tokens appropriately for your configuration:

~~~java
import org.springframework.security.authentication.AuthenticationTrustResolver;
import org.springframework.security.authentication.AuthenticationTrustResolverImpl;

AuthenticationTrustResolver trustResolver =
    new AuthenticationTrustResolverImpl();

if (authentication == null
        || !authentication.isAuthenticated()
        || trustResolver.isAnonymous(authentication)) {
    return new AuthorizationDecision(false);
}
~~~

If anonymous users have specific permissions, express them explicitly via dedicated permissions/rules and test them separately. Never allow access by default when `Authentication` is null or unknown.

## 8. Keeping the Default Manager for Roles, Using a Custom Manager for Permissions

You do not have to replace the default manager for every rule. If your application uses both traditional roles and business permissions, the initializer can pick managers by convention:

~~~java
listener.setAuthorizationManagerInitializer(rule -> {
    boolean roleRule = rule.getAttributes().stream()
        .allMatch(attribute -> attribute.startsWith("ROLE_"));

    if (roleRule) {
        return rule.getAuthorizationManager();
    }

    return customPermissionManager(rule, permissionPolicy);
});
~~~

`customPermissionManager` is an application-written factory returning `AuthorizationManager<Object>`. This preserves default behavior for role-based rules and routes only permission rules to your custom policy.

If a rule mixes `ROLE_ADMIN` and `booking:confirm`, the custom manager must clearly define `any`/`all` semantics across **the entire list**, or reject mixed configurations. Do not silently split the list into two groups and grant access in an undocumented way.

## 9. Using AuthorizationManager Across Version APIs

### 9.1. Spring Security 5.5–6.3: `check`

In these versions, the abstract method is:

~~~java
AuthorizationDecision check(
    Supplier<Authentication> authentication,
    Object object
);
~~~

Explicit class example:

~~~java
public final class BookingAuthorizationManager
        implements AuthorizationManager<Object> {

    @Override
    public AuthorizationDecision check(
            Supplier<Authentication> authentication,
            Object secureObject) {
        Authentication current = authentication.get();
        boolean granted = current != null
            && permissionPolicy.hasPermission(current, "booking:read");
        return new AuthorizationDecision(granted);
    }
}
~~~

`verify` is a default method that invokes the manager to check and throw `AccessDeniedException` on denial. For flow listeners, let the listener handle decision processing according to the Web Flow lifecycle.

### 9.2. Spring Security 6.4–6.x: Prefer `authorize`

Spring Security 6.4 adds:

~~~java
AuthorizationResult authorize(
    Supplier<Authentication> authentication,
    Object object
);
~~~

In 6.4, `check` still exists and remains the abstract method, though deprecated; `authorize` was added as a default method. Thus, an explicit class overriding only `authorize` will not satisfy the 6.4 interface without implementing `check`. On 6.4, you can keep implementing `check` to work with the default method, or implement both if calling the new API directly. The lambda in Section 7 adapts to the abstract method of whichever version is compiled and returns `AuthorizationDecision`, making it suitable for testing across dependency sets.

### 9.3. Spring Security 7.x: `check` Removed

Spring Security 7 removes `AuthorizationManager#check` and uses `authorize`. An implementation overriding only `check` will not compile against 7.x APIs. `AuthorizationDecision` implements `AuthorizationResult`, so it can be returned from `authorize`.

~~~java
public final class BookingAuthorizationManager
        implements AuthorizationManager<Object> {

    @Override
    public AuthorizationResult authorize(
            Supplier<? extends Authentication> authentication,
            Object secureObject) {
        Authentication current = authentication.get();
        boolean granted = current != null
            && permissionPolicy.hasPermission(current, "booking:read");
        return new AuthorizationDecision(granted);
    }
}
~~~

The generic signature of `Supplier` in your source must match the exact Javadoc of the version being compiled. If an implementation needs to share across branches, lambdas are often simpler than anonymous classes with `@Override`.

## 10. Protecting Flows, States, and Transitions Using Least Privilege

Declare rules close to the step being protected:

~~~xml
<flow xmlns="http://www.springframework.org/schema/webflow">
    <secured attributes="booking:read"/>

    <view-state id="search" view="booking/search">
        <transition on="select" to="review"/>
    </view-state>

    <view-state id="review" view="booking/review">
        <secured attributes="booking:read"/>
        <transition on="back" to="search"/>
        <transition on="confirm" to="commitBooking">
            <secured attributes="booking:confirm"/>
        </transition>
    </view-state>

    <action-state id="commitBooking">
        <evaluate expression="bookingActions.confirm(draft)"/>
        <transition on="success" to="completed"/>
    </action-state>

    <end-state id="completed" view="booking/completed"/>
</flow>
~~~

Here:

- The flow requires `booking:read`.
- `review` also requires `booking:read`.
- The `confirm` transition requires `booking:confirm`.

If the `review` state is unprotected, a user might try jumping directly to that state via a valid flow URL. If you only hide the Confirm button in HTML without securing the transition, a user can send the event directly. Placing `secured` on the transition checks permissions right before the transition executes.

### 10.1. Flow-Level and State-Level Rules Can Overlap

Repeating rules at both the flow and state levels is not always necessary. Flow-level rules fit when every step requires a baseline permission. State-level rules fit when certain steps hold more sensitive data. Pick a structure that makes the policy clear to readers without excessive duplication.

### 10.2. Do Not Use Flow Security Merely to Hide UI Elements

Authorization decides whether a request is allowed to execute. Hiding buttons or menus by role is purely a UX improvement. The server must re-verify at the listener/service because clients can send events or URLs directly.

## 11. Boundary with Spring Security HTTP and Method Security

A basic HTTP configuration might require users to log in before accessing flow URLs:

~~~java
@Bean
SecurityFilterChain applicationSecurity(HttpSecurity http) throws Exception {
    http.authorizeHttpRequests(authorize -> authorize
        .requestMatchers("/login", "/assets/**").permitAll()
        .anyRequest().authenticated()
    );
    return http.build();
}
~~~

This snippet only illustrates request protection. It does not replace `SecurityFlowExecutionListener` and does not govern per-state/transition permissions.

For business services, enable method security:

~~~java
@Configuration
@EnableMethodSecurity
class MethodSecurityConfiguration {
}

@Service
class BookingService {
    @PreAuthorize("hasAuthority('booking:confirm')")
    public Confirmation confirm(BookingCommand command) {
        // Check owner, state, data, and commit.
        return doConfirm(command);
    }
}
~~~

If permission depends on the specific booking, check owner/tenant in the service or a dedicated domain policy. For instance, `hasAuthority('booking:confirm')` only verifies a general authority; it does not prove the caller may modify every booking.

## 12. Fail-Closed Rules and Exception Handling

A custom manager needs explicit behavior when information is missing:

| Situation | Recommended Decision |
| --- | --- |
| `Authentication` is null | Deny |
| Anonymous user when rule requires login | Deny |
| `SecurityRule` has no attributes | Deny or fail configuration early |
| Permission does not exist | Deny |
| Policy service does not respond | Never auto-allow |
| Manager cannot decide | Do not return ambiguous results if listener does not support abstain per policy |
| Exception while querying policy | Propagate or turn into deny per defined policy; never allow |

`AccessDeniedException` thrown by the listener must be allowed to propagate up the stack so Spring Security handles it, such as redirecting to login or the access-denied handler. Never catch the exception, merely log it, and continue the transition.

Avoid:

- Catching every `RuntimeException` and returning `new AuthorizationDecision(true)`.
- Returning `null` to signify "unknown" without explicit abstain handling rules.
- Reading the principal from request parameters or hidden fields.
- Caching permissions indefinitely so revoked permissions remain usable.
- Calling user/request-dependent services from the initializer and storing results in a singleton.

## 13. Testing AuthorizationManager and Flow Security

Tests must prove both **allowed** and **denied** directions, not merely confirm a manager returns true.

### 13.1. Unit Tests for the Policy Manager

For the policy manager in Section 7, verify:

~~~java
@Test
void deniesWhenAuthenticationIsMissing() {
    AuthorizationManager<Object> manager =
        createManagerFor(Set.of("booking:read"), SecurityRule.COMPARISON_ANY);

    AuthorizationDecision decision = (AuthorizationDecision) manager.check(
        () -> null, new Object());

    assertFalse(decision.isGranted());
}
~~~

This test illustrates the `check` API in Spring Security 6.x prior to 7.0. When testing on Spring Security 7, call `authorize` and receive `AuthorizationResult`; do not keep calls to `check`.

Tests to include:

- User with matching permission → granted.
- User missing permission → denied.
- Anonymous user → denied if rule requires login.
- Two permissions with `COMPARISON_ANY` → one permission suffices.
- Two permissions with `COMPARISON_ALL` → both required.
- Empty permission list or invalid comparison type → fail-closed.
- Policy service error → no unintended grant.

### 13.2. Integration Tests for SecurityFlowExecutionListener

Register the listener on `FlowExecutor`, create flow XML with `<secured>` on flow/state/transition, and verify:

| ID | Context | Expected Result |
| --- | --- | --- |
| S01 | User with `booking:read`, opens flow | Flow starts successfully |
| S02 | User missing `booking:read`, opens flow | Denied before entering flow |
| S03 | Has `booking:read`, enters `review` state | State is permitted to render |
| S04 | Missing `booking:confirm`, sends `confirm` event | Transition is denied |
| S05 | Has both read and confirm | `confirm` transition permitted |
| S06 | `match="all"` rule with only one permission | Denied |
| S07 | `match="any"` rule with one permission | Allowed if manager implements `any` |
| S08 | Anonymous authentication | Denied per policy |
| S09 | Policy service throws exception | No default allow path |
| S10 | `AccessDeniedException` exits listener | Spring Security handles properly |
| S11 | Request URL protected but no flow rule | HTTP layer still blocks/allows per its config |
| S12 | Service called from another controller | Method/domain authorization still applies |

### 13.3. Checking All Three Protection Layers

A test calling only `AuthorizationManager` does not prove HTTP filters and services are configured. Use `MockMvc` or HTTP integration tests for requests; use flow tests for the listener; use method/security tests for services. If policies depend on a database, include integration tests with real repositories or policy adapters.

## 14. Migrating from AccessDecisionManager to AuthorizationManager

With Web Flow 2.5.x, legacy configuration often looked like:

~~~xml
<bean id="securityFlowExecutionListener"
      class="org.springframework.webflow.security.SecurityFlowExecutionListener">
    <property name="accessDecisionManager" ref="myAccessDecisionManager"/>
</bean>
~~~

In Web Flow 3.0.1+, `setAccessDecisionManager` is deprecated for removal and replaced by `setAuthorizationManagerInitializer`. Migrate step by step:

1. Inventory all `ConfigAttribute`s/roles currently used in flows.
2. Map each rule to clear semantic permissions or authorities.
3. Implement a policy service and custom manager; do not mechanically port voter logic verbatim.
4. Explicitly define `any`/`all`, abstain, and policy error semantics.
5. Register the listener and confirm the flow executor uses it.
6. Test allow/deny across flows, states, transitions, and services.
7. Once verified, remove legacy configs and compatibility dependencies if no longer needed.

Spring Security 7 moved legacy APIs such as `AccessDecisionManager`/`AccessDecisionVoter` to the optional `spring-security-access` module. For new projects on Spring Security 7, prefer `AuthorizationManager`; retain the legacy module only when legacy code genuinely requires it.

### 14.1. What If You Are Still on Web Flow 2.5.x?

You cannot call a setter that does not exist. Two options:

- Keep a custom `AccessDecisionManager` per Web Flow 2.5.x APIs and plan an upgrade.
- If a new policy is needed before upgrading, build a controlled custom integration listener or protect services/methods in the current Spring Security layer; do not pretend Web Flow 2.5's `SecurityFlowExecutionListener` supports the initializer.

Do not copy Web Flow 3.0.1 code into a 2.5 project and patch compilation errors via reflection. Reflection does not create a framework-supported integration contract.

## 15. Common Errors and Diagnostics

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `setAuthorizationManagerInitializer` not found | Web Flow 2.5.x or 3.0.0 | Check version; hook exists since 3.0.1 |
| `AuthorizationManager` not found | Spring Security too old or missing core dependency | Inspect dependency tree |
| `check` missing from API | Spring Security 7 | Override `authorize` |
| `authorize` not an abstract method | Spring Security prior to 6.4 | Use `check` or lambda per version |
| `<secured>` has no effect | Listener not registered on `FlowExecutor` | Check flow execution listeners |
| User with permission gets denied | Custom manager misreads attributes or `any`/`all` | Safely log rule attributes and comparison type |
| User lacking permission enters anyway | Manager returns true on null/exception/empty rule | Fail-closed and write denial tests |
| `match="all"` stops working | Custom manager replaces default without checking comparison type | Read `SecurityRule.getComparisonType()` |
| Spring Security fails to redirect on denial | Exception caught/swallowed in listener/action | Let `AccessDeniedException` propagate up the stack |
| Flow protected but REST endpoint exposed | Only flow states protected | Add HTTP/method/domain authorization |
| One user edits another user's booking | Only general authority checked | Check owner/tenant in service |
| Security 7 reports missing `AccessDecisionManager` | Still using legacy API moved to separate module | Migrate to `AuthorizationManager` or intentionally add legacy module |

## 16. Hands-On Exercises

### Exercise A — Permissions Instead of Roles

Declare `booking:read` and `booking:confirm` in the flow. Write `BookingPermissionPolicy` checking the corresponding authorities. Register the initializer and listener. Verify a user with read but lacking confirm can view `review` but cannot confirm.

### Exercise B — Supporting `any` and `all`

Create two rules: one `match="any"` for `booking:read, booking:preview`; one `match="all"` for `booking:read, booking:confirm`. Write tests verifying your custom manager correctly implements `SecurityRule.COMPARISON_ANY` and `SecurityRule.COMPARISON_ALL`.

### Exercise C — Default Manager for Roles, Custom Manager for Permissions

In the initializer, if all attributes start with `ROLE_`, return `rule.getAuthorizationManager()`. If a rule contains business permissions, return your custom manager. Test a rule mixing roles and permissions and explicitly decide whether to permit or reject such configs.

### Exercise D — Upgrading from Spring Security 6.3 to 6.4

Create an explicit manager class overriding `check`. Migrate to `authorize`, update return type to `AuthorizationResult`, and run tests across both dependency sets or create two source sets if parallel support is needed.

### Exercise E — Upgrading to Spring Security 7

Remove any implementations overriding only `check`. Verify `AuthorizationDecision` is returned from `authorize`, ensure `spring-security-access` is not pulled in unintentionally, and re-test the Web Flow 4.x listener.

### Exercise F — Owner-Based Authorization

Protect the `review` state with general permission `booking:read`, then add a method security/service check verifying the user has permission to read the opened booking ID. Try swapping the ID in the request and confirm the service rejects it.

## 17. Deployment Checklist

- [ ] Confirmed Web Flow supports `setAuthorizationManagerInitializer` (3.0.1+).
- [ ] Spring Framework and Spring Security are on compatible generations with Web Flow.
- [ ] No calls to `check` in implementations targeting Spring Security 7.
- [ ] `SecurityFlowExecutionListener` is registered on the right `FlowExecutor`.
- [ ] Sensitive flows/states/transitions have matching `<secured>` elements.
- [ ] Custom initializer receives and handles `SecurityRule`.
- [ ] Manager handles null/anonymous `Authentication` according to policy.
- [ ] Empty rules or unknown permissions are denied.
- [ ] `any`/`all` semantics are handled explicitly in custom managers.
- [ ] Never returns allow when the policy service fails or cannot decide.
- [ ] `AccessDeniedException` propagates to Spring Security.
- [ ] HTTP request authorization is still configured separately.
- [ ] Services/methods check permissions on specific resources.
- [ ] Tests cover allow, deny, anonymous, `any`/`all`, and flow/state/transition.
- [ ] Tested on the exact target Spring Security version.
- [ ] Legacy APIs retained only with clear justification and explicit dependencies.

## 18. Self-Check Questions

**1. How does `AuthorizationManager` differ from `AuthenticationManager`?** `AuthenticationManager` verifies identity; `AuthorizationManager` makes access decisions.

**2. Since which version does Spring Web Flow support the initializer?** `SecurityFlowExecutionListener#setAuthorizationManagerInitializer` exists since Web Flow 3.0.1.

**3. Can Web Flow 2.5.x call this setter?** No; that version's listener API uses `AccessDecisionManager`.

**4. Why is declaring `<secured>` alone insufficient?** `FlowExecutor` must attach `SecurityFlowExecutionListener` to enforce rules.

**5. What information does `SecurityRule` provide?** The list of attributes and comparison type, plus the default manager.

**6. Does a custom manager automatically honor `match="all"`?** Do not assume so; when replacing the default manager, read comparison type and implement semantics explicitly.

**7. Why is `Authentication.isAuthenticated()` insufficient to exclude anonymous users?** `AnonymousAuthenticationToken` can be marked authenticated; use a trust resolver or explicit policy.

**8. How did `check` change in Spring Security?** `check` is the older API; `authorize` appeared in 6.4, `check` was deprecated in 6.4 and removed in 7.0.

**9. Does a flow listener replace method security?** No. Services may be called from controllers, batch jobs, or other APIs; domain checks belong in the service.

**10. On denial, should `AccessDeniedException` be swallowed?** No. Let Spring Security handle the exception via its authentication entry point/access-denied handler.

## 19. References

1. [Spring Web Flow 3.0.2 Reference — Securing Flows](https://docs.spring.io/spring-webflow/docs/3.0.2/reference/) — section 16, `secured` element, `SecurityFlowExecutionListener`, and custom `AuthorizationManager`.
2. [SecurityFlowExecutionListener Javadoc 3.0.1](https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/webflow/security/SecurityFlowExecutionListener.html) — `setAuthorizationManagerInitializer`, legacy APIs, and `Since 3.0.1`.
3. [SecurityRule Javadoc](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/security/SecurityRule.html) — attributes, comparison type, and default manager.
4. [Spring Web Flow 2.5.1 Reference](https://docs.spring.io/spring-webflow/docs/2.5.1.RELEASE/reference/htmlsingle/) — listener integration and custom `AccessDecisionManager` in legacy lines.
5. [Spring Security 6.4 AuthorizationManager Javadoc](https://docs.spring.io/spring-security/site/docs/6.4.10/api/org/springframework/security/authorization/AuthorizationManager.html) — `check` deprecated and `authorize` added in 6.4.
6. [Spring Security 7.0 What’s New](https://docs.spring.io/spring-security/reference/7.0/whats-new.html) — removal of `AuthorizationManager#check` and move to `authorize`.
7. [Spring Security Authorization Architecture](https://docs.spring.io/spring-security/reference/servlet/authorization/architecture.html) — `Authentication`, `GrantedAuthority`, `AuthorizationManager`, and custom policies.
8. [Spring Security — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html) — custom managers and method protection.
9. [Spring Blog — Access API Moves to Spring Security Access](https://spring.io/blog/2025/09/09/access-api-moves-to-spring-security-access/) — location of legacy Access API module in Spring Security 7.

**Key takeaway:** With Web Flow 3.0.1 and later, `SecurityFlowExecutionListener#setAuthorizationManagerInitializer` lets you choose an `AuthorizationManager` per `SecurityRule`. Check both Web Flow version and Spring Security signatures: `check` belongs to the older API, while `authorize` is the modern direction and required in Spring Security 7. Flow listeners protect flows/states/transitions; request filters and services still need permission checks at their respective boundaries.
