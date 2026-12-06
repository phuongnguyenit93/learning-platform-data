# Authorization Decisions According to the Spring Security Version

A Spring Web Flow flow might include a record viewing screen, an order confirmation step, and an approval step restricted to managers. A user logging in successfully only confirms **who they are**; the application still has to decide **which flows, states, or transitions they are allowed to access**. If the UI merely hides the Approve button, a user can still try sending the event directly or accessing the flow URL.

Spring Web Flow integrates with Spring Security via the **`<secured>`** element in flow definitions and **`SecurityFlowExecutionListener`** attached to `FlowExecutor`. The decision-making mechanism has changed across Spring Security generations: older examples commonly used `AccessDecisionManager`, whereas Spring Web Flow 3.0.1 and later support `AuthorizationManager` and mark the older APIs for removal. Therefore, when configuring authorization, you must identify the exact versions of both frameworks.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish between authentication and authorization.
2. Protect an entire flow, a state, or a transition using `<secured>`.
3. Register `SecurityFlowExecutionListener` on the right flow executor so rules are actually enforced.
4. Understand the meaning of the `attributes` list and `any`/`all` matching modes.
5. Choose `AuthorizationManager` or the legacy `AccessDecisionManager` mechanism based on the Spring Web Flow/Spring Security version.
6. Use the Spring Security filter chain for HTTP requests and verify permissions in services for business data.
7. Test access allowances, access denials, subflows, and propagation of `AccessDeniedException`.

## 2. Authentication and Authorization Answer Two Different Questions

| Concept | Question | Typical Outcome |
| --- | --- | --- |
| Authentication | Who is sending the request? | Principal, `Authentication`, and `SecurityContext` |
| Authorization | What operations is that person allowed to perform? | Allow or deny decision |

For example, a logged-in employee with authority `ROLE_USER` can view their own orders. However, only someone with `ROLE_MANAGER` can approve orders. Beyond roles, the service must also verify whether the order falls within that person's management scope.

Spring Security provides the authentication foundation, stores current user info, and enforces access policies across layers. Spring Web Flow adds checkpoints aligned with a multi-step navigation model:

```mermaid
flowchart TD
    A["HTTP request"] --> B["Spring Security filter chain"]
    B --> C{"Authenticated / allowed to access URL?"}
    C -->|No| D["401 / login / 403 per config"]
    C -->|Yes| E["Spring Web Flow"]
    E --> F["SecurityFlowExecutionListener"]
    F --> G{"Flow / state / transition allowed?"}
    G -->|No| H["AccessDeniedException"]
    G -->|Yes| I["Flow continues"]
    I --> J["Service / domain authorization"]
    J --> K{"Allowed to access resource?"}
    K -->|No| H
    K -->|Yes| L["Execute business logic"]
```

These layers complement each other. Protecting a URL does not replace state checks; checking a state does not replace checking order ownership in the service.

## 3. Three Steps to Secure a Flow

According to the Spring Web Flow Reference Guide, all three steps must be completed:

1. **Configure Spring Security** to authenticate users and supply their authorities/permissions.
2. **Declare rules in the flow** using `<secured>` on flows, states, or transitions.
3. **Register `SecurityFlowExecutionListener`** to enforce those rules during flow execution.

Omitting any step can prevent the security policy from working as intended. In particular, merely adding `<secured>` to flow XML **is not enough** to secure a flow.

## 4. Declaring Permissions at Three Levels

`<secured>` can be placed in three locations: directly inside `<flow>`, inside a state, or inside a transition.

### 4.1. Protecting the Entire Flow

If everyone starting an order management journey must be logged in with manager privileges, place the rule at the flow level:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="http://www.springframework.org/schema/webflow
                          https://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <secured attributes="ROLE_MANAGER" />

    <view-state id="reviewOrders" />
    <end-state id="completed" />
</flow>
```

The rule is checked when the flow session starts. Users lacking `ROLE_MANAGER` cannot start this flow through an executor wired with the security listener.

### 4.2. Protecting a State

Some flows allow regular users to view information, while only managers may enter the approval step:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow">

    <view-state id="viewOrder" />

    <view-state id="approveOrder">
        <secured attributes="ROLE_MANAGER" />
        <transition on="approve" to="approved" />
    </view-state>

    <end-state id="approved" />
</flow>
```

Permissions are checked before entering `approveOrder`. Users lacking the required authority cannot simply send an event or alter the URL to bypass this step.

### 4.3. Protecting a Transition

A state may be accessible to multiple user groups, while only one group is permitted to perform a sensitive action:

```xml
<view-state id="reviewOrder">
    <transition on="back" to="editOrder" />

    <transition on="approve" to="approved">
        <secured attributes="ROLE_MANAGER" />
    </transition>
</view-state>

<end-state id="approved" />
```

In this example, users can enter `reviewOrder` and go back to edit. Only someone with `ROLE_MANAGER` can execute the `approve` transition.

### 4.4. Comparing Placement Locations

| `<secured>` Location | Protection Scope | Example |
| --- | --- | --- |
| `<flow>` level | Flow session startup | Only managers can start the approval flow |
| Inside a state | Before entering the state | Only managers can enter `approveOrder` |
| Inside a transition | Before executing the transition | Only managers can submit the `approve` event |

Place rules close to the behavior being protected so flow readers can spot them easily. If an entire flow is strictly for managers, flow-level protection expresses intent more clearly; if only one step is sensitive, state/transition-level protection is better suited.

## 5. Attributes, Roles, and Matching Types

The `attributes` attribute lists the authorities a user must hold:

```xml
<secured attributes="ROLE_USER" />
```

A multi-value list can be specified:

```xml
<secured attributes="ROLE_USER, ROLE_SUPPORT"
         match="any" />
```

Two matching types are described:

| `match` | Meaning | Condition |
| --- | --- | --- |
| `any` | User holds at least one authority in the list | `ROLE_USER` **or** `ROLE_SUPPORT` |
| `all` | User must hold every authority in the list | `ROLE_USER` **and** `ROLE_SUPPORT` |

If `match` is omitted, the default documented by Web Flow is `any`. Example requiring two permissions simultaneously:

```xml
<secured attributes="ROLE_USER, ROLE_APPROVER"
         match="all" />
```

Authority names must match those granted to `Authentication`. For example, `ROLE_MANAGER` differs from `MANAGER`; do not assume Web Flow automatically prepends `ROLE_` to strings in `attributes`.

### 5.1. Note When Using a Custom AuthorizationManager

The Web Flow 3.0.x documentation states `match` is `any` or `all`, while also noting this attribute is only respected when using the default access decision manager. Meanwhile, starting in Web Flow 3.0.1, the default mechanism moved to `AuthorizationManager`. Therefore, if your application provides a custom `AuthorizationManager`, **do not assume it automatically honors XML `match` semantics**. Read `SecurityRule.getComparisonType()` if needed, implement `any`/`all` logic inside your manager, and write tests for each case.

When using the current version's default manager, verify the behavior of your active dependency with integration tests rather than relying solely on an XML example from older documentation.

## 6. Registering SecurityFlowExecutionListener

This step is mandatory for `<secured>` to take effect. Spring XML example:

```xml
<webflow:flow-executor id="flowExecutor"
                       flow-registry="flowRegistry">
    <webflow:flow-execution-listeners>
        <webflow:listener ref="securityFlowExecutionListener" />
    </webflow:flow-execution-listeners>
</webflow:flow-executor>

<bean id="securityFlowExecutionListener"
      class="org.springframework.webflow.security.SecurityFlowExecutionListener" />
```

The listener is attached to the executor managing the flow. If the application has multiple executors, ensure the executor actually used by `FlowHandlerAdapter` also has the listener attached.

In Java configuration, the default bean can be declared as:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.webflow.security.SecurityFlowExecutionListener;

@Configuration
public class FlowSecurityConfiguration {

    @Bean
    public SecurityFlowExecutionListener securityFlowExecutionListener() {
        return new SecurityFlowExecutionListener();
    }
}
```

Then configure the flow executor to add that listener bean to its listener list. Creating the bean without attaching it to the executor is not enough.

## 7. Choosing the Authorization Mechanism by Spring Security Version

This deserves special attention when reading older articles online. Spring Security modernized its authorization APIs; Spring Web Flow updated its listener to keep pace.

### 7.1. Compatibility Landscape

| Version Line | Common Mechanism in Examples | Recommended Approach |
| --- | --- | --- |
| Spring Web Flow 2.x and legacy docs | `AccessDecisionManager`, `AccessDecisionVoter` | Suitable for version-locked legacy systems; do not use as a template for new apps |
| Spring Web Flow 3.0.0 | Integrates with Spring Framework 6; early docs still showed access decision manager examples | Check the exact API of the artifact in use |
| Spring Web Flow 3.0.1 and later | Supports `AuthorizationManager`; `AccessDecisionManager` APIs on security listener deprecated for removal | Prefer `AuthorizationManager` |
| Spring Security 6.x | `AccessDecisionManager` deprecated in Spring Security | Use `AuthorizationManager` for new designs |
| Spring Security 7.x | Legacy Access APIs moved to optional compatibility module `spring-security-access` | Use new APIs; only add legacy module when genuinely maintaining legacy code with matching compatibility |

Spring Web Flow 3.0.1 added `AuthorizationManager` support; project release notes also record upgrades for Spring Framework 6.x and Spring Security 6.x compatibility. Spring Web Flow 4.0.0 was released alongside Spring Framework 7 and Spring Security 7. When selecting versions, align your entire dependency set rather than upgrading a single JAR in isolation.

### 7.2. Why Prefer AuthorizationManager?

`AccessDecisionManager` belongs to Spring Security's legacy authorization APIs. Those APIs were deprecated in favor of the `AuthorizationManager` model, where allow/deny decisions are expressed directly through a manager for the protected object.

In Spring Web Flow 3.0.1, the following methods on `SecurityFlowExecutionListener` were marked deprecated for removal:

- `setAccessDecisionManager(...)`
- `getAccessDecisionManager()`
- `createAccessDecisionManager(...)`
- `getConfigAttributes(...)`

The replacement API is `setAuthorizationManagerInitializer(...)`. Do not copy old `AffirmativeBased` or voter configuration snippets from a Spring Web Flow 2.x article into a 3.x/4.x application without checking dependencies and deprecation warnings.

### 7.3. Maintaining Legacy Code When Unable to Upgrade Yet

An application running Web Flow 2.x and an older Spring Security version may still use `AccessDecisionManager`. In that case:

1. Keep your tested dependency versions pinned.
2. Follow the exact reference docs/Javadoc for the Web Flow line you are running.
3. Do not upgrade Spring Security alone to a new major version expecting legacy classes to remain in the same artifact.
4. Plan migrating rules to `AuthorizationManager` with equivalent tests before upgrading.

Starting in Spring Security 7, some legacy Access APIs moved to the optional `spring-security-access` module. Adding this module is solely for legacy compatibility; it is not the recommended direction for new development.

## 8. Customizing AuthorizationManager in Spring Web Flow 3.0.1+

According to the Javadoc, `SecurityFlowExecutionListener.setAuthorizationManagerInitializer` accepts a function:

```java
Function<SecurityRule, AuthorizationManager<Object>>
```

The function receives a `<secured>` element's `SecurityRule` and returns the manager deciding access for that rule. By default, `SecurityRule.getAuthorizationManager()` creates an authority-based manager.

Example configuring a custom factory:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.authorization.AuthorizationManager;
import org.springframework.webflow.security.SecurityFlowExecutionListener;
import org.springframework.webflow.security.SecurityRule;

@Configuration
public class FlowAuthorizationConfiguration {

    @Bean
    public SecurityFlowExecutionListener securityFlowExecutionListener(
            FlowAuthorizationManagerFactory managerFactory) {

        SecurityFlowExecutionListener listener =
                new SecurityFlowExecutionListener();

        listener.setAuthorizationManagerInitializer(
                (SecurityRule rule) -> managerFactory.forRule(rule));

        return listener;
    }
}

public interface FlowAuthorizationManagerFactory {
    AuthorizationManager<Object> forRule(SecurityRule rule);
}
```

`FlowAuthorizationManagerFactory` is an application-implemented component. It can inspect `rule.getAttributes()` and `rule.getComparisonType()` to construct a manager matching your system's authority or permission model. The example above only replaces manager creation; it is not a complete authorization policy by itself.

### 8.1. When Authorities Are Not Just Roles

A system might use permissions such as:

- `ORDER_READ` — view orders.
- `ORDER_APPROVE` — approve orders.
- `CUSTOMER_EXPORT` — export customer data.

If authorities do not follow the default role convention, you can configure a custom `AuthorizationManager` via the initializer. XML example:

```xml
<view-state id="exportCustomers">
    <secured attributes="CUSTOMER_EXPORT" />
</view-state>
```

The application-provided manager decides how `CUSTOMER_EXPORT` maps to permissions in the system. Do not merely rename an authority string and assume Spring Security automatically understands business permissions.

## 9. Configuring Spring Security at the HTTP Layer

Flow security protects stages inside a flow. The application still needs a Spring Security filter chain configured to control requests entering endpoints.

Java configuration example in Spring Security 6 style:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class HttpSecurityConfiguration {

    @Bean
    SecurityFilterChain applicationSecurity(HttpSecurity http)
            throws Exception {

        return http
            .authorizeHttpRequests(authorize -> authorize
                .requestMatchers("/flows/admin/**").hasRole("ADMIN")
                .requestMatchers("/flows/**").authenticated()
                .anyRequest().permitAll()
            )
            .build();
    }
}
```

URLs in this example are illustrative mappings; replace them with the actual paths used by `FlowHandlerMapping` and your MVC app. The config above requires authentication for all URLs under `/flows/**` and `ADMIN` role for the admin URL group.

Do not carelessly disable CSRF just to get Web Flow forms to submit. For data-modifying requests over POST, keep Spring Security's CSRF protection enabled and configure view/form tokens appropriately for your integration.

### 9.1. The HTTP Layer Does Not Replace State Checks

If `/flows/**` only requires `authenticated`, any logged-in user can hit the endpoint. A flow still needs `<secured>` to restrict approval states or admin transitions. Conversely, protecting states while leaving the flow launch endpoint completely public can create an unintended attack surface.

## 10. Checking Business Permissions in Services

Roles answer "which group does the user belong to?". Many domains must also answer "does the user have permission on **this specific resource**?".

For example, two users both hold `ROLE_USER`, yet only the owner may view order ID 42. That cannot be fully expressed with:

```xml
<secured attributes="ROLE_USER" />
```

Check ownership in the service. With Spring Security method security:

```java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

@Service
public class OrderService {

    @PreAuthorize("@orderAuthorization.canRead(authentication, #orderId)")
    public Order findForCurrentUser(Long orderId) {
        // Query order and return data per verified permission.
        return loadOrder(orderId);
    }
}
```

Enable method security in configuration:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;

@Configuration
@EnableMethodSecurity
public class MethodSecurityConfiguration {
}
```

`orderAuthorization.canRead(...)` is an application-implemented bean checking whether the current principal is allowed to read that exact order. If unauthorized, the service rejects the operation even if the caller already passed flow-level security.

### 10.1. Why Re-Check When Saving?

A flow can remain open for minutes or longer. While the user holds the flow open:

- The order may be reassigned to another owner.
- The user's roles may be revoked.
- The order status may transition from `PENDING` to `CANCELLED`.
- A manager may no longer belong to the team responsible for that region.

Hence, the service must re-verify permissions and status at the moment sensitive operations execute. Do not treat having entered the `approveOrder` state as a permanent license for all future saves.

## 11. Protecting Subflows and Independently Launchable Flows

A parent flow can call a subflow:

```xml
<subflow-state id="reviewPayment" subflow="payment-review">
    <input name="orderId" value="flowScope.orderId" />
    <transition on="approved" to="complete" />
    <transition on="cancelled" to="reviewOrder" />
</subflow-state>
```

If `payment-review` can also be launched independently via URL/flow mapping, declare permissions on the subflow itself:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow">
    <secured attributes="ROLE_PAYMENT_REVIEWER" />
    <!-- States and transitions for the payment review step. -->
</flow>
```

Do not assume parent flow permissions automatically replace every check needed in a subflow. Each flow definition must carry a policy suited to all supported launch paths. The payment processing service must still check permissions on the specific order.

## 12. Access Denial and `AccessDeniedException`

When a user fails a `<secured>` requirement, `SecurityFlowExecutionListener` throws `AccessDeniedException`. Per Web Flow documentation, this exception should be allowed to propagate up the execution stack so Spring Security can handle it, such as prompting for authentication or returning an access-denied page.

**Do not catch and swallow `AccessDeniedException` in a generic exception handler.** If a handler converts it into a normal event or renders a success view, Spring Security may never receive the signal to respond properly.

A sound sequence:

1. The listener evaluates the flow/state/transition rule.
2. If permissions are insufficient, `AccessDeniedException` is thrown.
3. The exception propagates up to the Spring Security integration layer.
4. The filter chain applies the configured response: login challenge, access denied response, or error page.

Do not expose stack traces or internal permission details to end users. Log in a controlled manner with a correlation ID and non-sensitive flow/state context for investigation.

## 13. Testing Authorization Decisions

Authorization must be tested as part of flow behavior, not just by inspecting XML for `<secured>` tags.

### 13.1. Permission Matrix for an Order Management Flow

Suppose a flow defines:

- `ROLE_USER` may view orders.
- `ROLE_MANAGER` may enter the approval state.
- `ROLE_APPROVER` may execute the `approve` transition.

| User | Enter Flow | Enter `approveOrder` | `approve` Transition |
| --- | --- | --- | --- |
| Unauthenticated | Blocked by HTTP security if endpoint requires authenticated | Unreachable | Unreachable |
| `ROLE_USER` | Allowed if flow permits | Denied | Denied |
| `ROLE_MANAGER` | Allowed | Allowed | Not necessarily allowed; requires `ROLE_APPROVER` |
| `ROLE_MANAGER` + `ROLE_APPROVER` | Allowed | Allowed | Allowed |
| Has roles but does not own order | May enter general steps | May pass role check | Service must deny acting on unowned order |

### 13.2. Required Tests

1. Unauthenticated access to flow URL is handled by the filter chain.
2. Regular users cannot start a manager-only flow if that flow enforces the rule.
3. Unauthorized users cannot enter protected states even by manually crafting URLs/events.
4. Users authorized to enter a state but lacking transition permissions cannot perform the action.
5. `match="any"` and `match="all"` rules are tested with one, all, or no matching authorities.
6. Custom `AuthorizationManager` enforces rules accurately and does not ignore security attributes.
7. Independently launchable subflows also enforce appropriate policies.
8. `AccessDeniedException` propagates to Spring Security rather than being swallowed by a generic exception handler.
9. Service denies access to orders not owned by the user even with a valid role.
10. Permissions revoked mid-flow are re-checked at sensitive save operations.

### 13.3. Testing with Mock Users

With Spring Security Test, you can use `@WithMockUser` in MVC/service tests:

```java
@Test
@WithMockUser(authorities = "ROLE_USER")
void ordinaryUserCannotApproveOrder() throws Exception {
    // Send request/event to approval step and verify denial.
}

@Test
@WithMockUser(authorities = {
        "ROLE_USER", "ROLE_MANAGER", "ROLE_APPROVER"
})
void approverCanReachApprovalAction() throws Exception {
    // Launch flow and verify transition is permitted.
}
```

This is an illustrative skeleton; complete tests must wire the flow registry/executor, security filter chain, and order fixtures. In direct flow execution tests, ensure `SecurityContext` is populated on the same execution thread.

## 14. Common Configuration Pitfalls

| Symptom | Cause | How to Inspect |
| --- | --- | --- |
| Unauthorized user still enters flow | `<secured>` declared without registering listener | Inspect `flow-execution-listeners` on the right executor |
| Listener never invoked | `FlowHandlerAdapter` uses a different executor | Check Spring MVC wiring |
| Everyone is denied | Actual authorities do not match `attributes` | Inspect `Authentication.getAuthorities()` |
| Has `ROLE_USER` but fails `ROLE_ADMIN` | Rule requires a different permission or `match="all"` | Read exact rule and matching type |
| XML `match="all"` behaves unexpectedly | Custom manager ignores comparison type or version-specific behavior | Check `SecurityRule.getComparisonType()` and test manager |
| `AccessDeniedException` turns into success page | Exception handler catches and converts exception | Let exception propagate to Spring Security |
| User with role reads another user's order | Only role checked, missing ownership check | Add method/domain authorization in service |
| Subflow protected via parent but open directly | Only parent state was protected | Protect subflow and service |
| Legacy code fails to compile after Spring Security upgrade | Uses deprecated/split `AccessDecisionManager` APIs | Check dependency tree and version matrix |
| Button hidden but request still succeeds | UI-only protection | Enforce checks at flow and service |

## 15. Hands-On Exercise

Design a `refund-request` flow for an e-commerce system:

1. Users with `ROLE_USER` can start a refund request and view its status.
2. Only `ROLE_SUPPORT` can enter the `reviewRefund` state.
3. Only `ROLE_FINANCE` can execute the `issueRefund` transition.
4. The service must verify the order belongs to the current customer and is in a refundable status.
5. The flow executor must attach `SecurityFlowExecutionListener`.
6. Configure HTTP security so `/flows/refund/**` endpoints require authentication.
7. Use `AuthorizationManager` if on Spring Web Flow 3.0.1+; note how to handle legacy setups still using `AccessDecisionManager`.
8. Write tests for regular user, support, finance, and a finance-role user lacking permission on the target order.

**Self-check questions:**

- What happens if you only add `<secured attributes="ROLE_FINANCE"/>` to a transition without attaching the listener?
- Why does `ROLE_FINANCE` not prove a user can refund every order?
- If a custom `AuthorizationManager` is configured, who is responsible for interpreting `match="all"`?
- Why should you avoid catching `AccessDeniedException` in a generic error handler and transitioning to a success state?
- When upgrading Spring Security 6 to 7, why must you re-check dependencies and legacy Access APIs?

## 16. Pre-Production Checklist

- [ ] Spring Web Flow and Spring Security are on compatible versions.
- [ ] Authentication is configured; principals and authorities are populated properly.
- [ ] Flow URLs are protected by the filter chain per HTTP policy.
- [ ] Sensitive flows/states/transitions have `<secured>` in the right places.
- [ ] `SecurityFlowExecutionListener` is attached to the executor MVC actually uses.
- [ ] `attributes` match authorities exactly; `any`/`all` tested.
- [ ] If using a custom `AuthorizationManager`, rule reading and matching logic are explicitly implemented.
- [ ] No deprecated `AccessDecisionManager` APIs in new code.
- [ ] Services check resource-specific permissions at operation time.
- [ ] Independently launchable subflows are protected accordingly.
- [ ] `AccessDeniedException` propagates to Spring Security.
- [ ] Tests cover both allowed and denied scenarios, including direct access.

## 17. Key Takeaways

- Authentication identifies the user; authorization decides what that user may do.
- `<secured>` protects flows, states, or transitions; it requires `SecurityFlowExecutionListener` attached to the right `FlowExecutor` to be enforced.
- `attributes` lists authorities; `match="any"` requires at least one permission, `match="all"` requires all of them.
- Spring Web Flow 3.0.1+ supports `AuthorizationManager` via `setAuthorizationManagerInitializer`; `AccessDecisionManager` APIs on the listener are deprecated for removal.
- Spring Security 6 deprecated many legacy Access APIs; Spring Security 7 moved certain legacy parts to an optional module. Align dependencies with your Web Flow version.
- The filter chain protects HTTP requests; the flow listener protects navigation; services check permissions on business data. All three layers have distinct roles.
- Never catch and swallow `AccessDeniedException`; let Spring Security handle it per configuration.
- Test permissions with valid roles, missing roles, unowned resources, and mid-flow permission changes.

### References

- [Spring Web Flow 3.0.x Reference Guide — Securing Flows](https://docs.spring.io/spring-webflow/docs/3.0.x/reference/#_securing_flows)
- [Spring Web Flow 3.0.1 Javadoc — SecurityFlowExecutionListener](https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/webflow/security/SecurityFlowExecutionListener.html)
- [Spring Web Flow 3.0.1 Javadoc — SecurityRule](https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/webflow/security/SecurityRule.html)
- [Spring Security Reference — Authorization](https://docs.spring.io/spring-security/reference/servlet/authorization/index.html)
- [Spring Security 6.5 API — AccessDecisionManager (deprecated)](https://docs.spring.io/spring-security/site/docs/6.5.x/api/org/springframework/security/access/AccessDecisionManager.html)
- [Spring Security 7 — Access API moves to spring-security-access](https://spring.io/blog/2025/09/09/access-api-moves-to-spring-security-access/)
- [Spring Web Flow Releases — dependency upgrades and AuthorizationManager support](https://github.com/spring-projects/spring-webflow/releases)
