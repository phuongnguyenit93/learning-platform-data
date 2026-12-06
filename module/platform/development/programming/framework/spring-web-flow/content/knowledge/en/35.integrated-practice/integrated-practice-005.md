# Branching Journeys Based on Data and Access Permissions

An order processing workflow may start the same way for everyone: a user opens an order, inspects its details, and submits it for processing. However, the subsequent path depends on **business data** and **the logged-in user's permissions**. A valid low-value order can proceed straight to automated fulfillment; a high-value order requires manager approval; a locked order must stop. Even when data calls for approval, a user lacking approval rights must not enter that screen.

Spring Web Flow provides states and transitions to model this journey. We use `<decision-state>` to branch on data, `<secured>` alongside `SecurityFlowExecutionListener` to protect flows/states/transitions, and services to enforce authorization on the actual resource. This exercise integrates those building blocks into a testable order-processing flow.

## 1. Practice Objectives

After completing this exercise, you will be able to:

1. Model a multi-step journey with branches driven by data state and properties.
2. Use `<decision-state>` to select the next state conditionally.
3. Combine order data with user authorities to choose the appropriate branch.
4. Protect an entire flow, a single state, and a single transition with `<secured>`.
5. Register `SecurityFlowExecutionListener` on the right `FlowExecutor`.
6. Distinguish navigation decisions from authorization decisions and enforce ownership in the service.
7. Handle awaiting-review, rejected, completed, and cancelled outcomes.
8. Write tests covering the full matrix of data and permissions rather than just a single happy path.

## 2. Problem Statement: Processing Orders by Data and Role

The system defines an `order-processing` flow. A user opens an order and initiates processing. The workflow must evaluate these conditions:

- Is the order valid and still eligible for processing?
- Is the order locked, cancelled, or already completed?
- Does the order total exceed the threshold requiring approval?
- Does the logged-in user hold the `ROLE_REVIEWER` authority?
- Does that user hold the `ROLE_APPROVER` authority to perform the approval action?

We define the expected behavior:

| Order Data | Current Permissions | Journey |
| --- | --- | --- |
| Order is locked/invalid | Anyone who entered the flow | Ends in `blocked` |
| Valid, no approval needed | `ROLE_USER` | Processed automatically |
| Needs approval | Has `ROLE_REVIEWER` | Enters `manualReview` screen |
| Needs approval | Lacks `ROLE_REVIEWER` | Enqueued for review, ends in `awaitingReview` |
| On review screen | Has `ROLE_REVIEWER` but lacks `ROLE_APPROVER` | Can view screen, cannot submit approval events |
| On review screen | Has both appropriate authorities | Can submit decision; service still re-checks |

The flow never reads roles from a request parameter or hidden input. Authorities are resolved from Spring Security's current `Authentication`. Order data is loaded from the service after verifying resource access permissions.

## 3. Designing Branches Before Writing XML

We break the journey into steps:

1. Accept `orderId` when starting the flow.
2. Load the order within the current user's scope.
3. Evaluate order status and processing policy.
4. If the order is ineligible, end on the blocked branch.
5. If approval is required, check whether the current user has permission to enter the review screen.
6. If permitted, enter the review screen; otherwise, place the order in the approval queue.
7. If approval is not required, process automatically.
8. On the review screen, only users with approval authority can execute the corresponding transitions.

Overall diagram:

```mermaid
flowchart TD
    A["Start order-processing<br/>orderId"] --> B["Load and verify ownership"]
    B --> C["Assess order data"]
    C --> D{"Order blocked?"}
    D -->|Yes| X["blocked"]
    D -->|No| E{"Needs approval?"}
    E -->|No| F["Process automatically"]
    F --> G{"Processing result"}
    G -->|Success| H["completed"]
    G -->|Out of stock / changed| X
    E -->|Yes| I{"Current user has ROLE_REVIEWER?"}
    I -->|No| J["Enqueue for review"]
    J --> K["awaitingReview"]
    I -->|Yes| L["manualReview"]
    L --> M{"Action"}
    M -->|"approve: ROLE_APPROVER"| N["Approve service"]
    M -->|"reject: ROLE_APPROVER"| O["Reject service"]
    N --> H
    O --> P["rejected"]
    L -. "cancel" .-> Q["cancelled"]
```

The **data-driven** decision and the **permission-driven** decision are separated into two distinct steps. This clarifies that an order requires approval for business reasons, whereas whether the current user has authority to perform that review is a separate question.

## 4. Preparing the Model and Assessment Result

The flow needs only the data required for routing and display. Never store full JPA entities or infrastructure objects in flow scope.

### 4.1. Order DTO

```java
package com.example.orders.flow;

import java.io.Serializable;
import java.math.BigDecimal;

public class OrderSummary implements Serializable {
    private Long id;
    private String reference;
    private BigDecimal total;
    private String status;
    private boolean locked;

    public Long getId() { return id; }
    public String getReference() { return reference; }
    public BigDecimal getTotal() { return total; }
    public String getStatus() { return status; }
    public boolean isLocked() { return locked; }
}
```

This is a read-only DTO for the flow. The service is responsible for loading data and verifying that the user is allowed to view that order. In a real application, constructors or factory methods can produce immutable DTOs.

### 4.2. Routing Assessment Result

```java
package com.example.orders.flow;

import java.io.Serializable;

public class OrderRoutingDecision implements Serializable {
    private final boolean blocked;
    private final boolean requiresManualReview;
    private final String reasonCode;

    public OrderRoutingDecision(
            boolean blocked,
            boolean requiresManualReview,
            String reasonCode) {
        this.blocked = blocked;
        this.requiresManualReview = requiresManualReview;
        this.reasonCode = reasonCode;
    }

    public boolean isBlocked() {
        return blocked;
    }

    public boolean isRequiresManualReview() {
        return requiresManualReview;
    }

    public String getReasonCode() {
        return reasonCode;
    }
}
```

In this example, the service decides based on business rules: status, total amount, order category, and control flags. The flow reads this result for routing. The flow never computes totals from browser input.

## 5. Service Performing Business Checks and Resource Authorization

A flow-level role does not prove a user has access to every order. The service must verify ownership or management scope before returning data:

```java
package com.example.orders;

import com.example.orders.flow.OrderSummary;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

@Service
public class OrderQueryService {

    @PreAuthorize("@orderAuthorization.canRead(authentication, #orderId)")
    public OrderSummary loadForCurrentUser(Long orderId) {
        // Query by orderId, verify tenant/owner and status.
        return loadSummary(orderId);
    }
}
```

`orderAuthorization.canRead` is an application-implemented bean. This snippet illustrates Spring Security method security; enable `@EnableMethodSecurity` in the appropriate configuration. If a user holds `ROLE_USER` but the order belongs to someone else, the service still denies access.

### 5.1. Data Assessment Service

```java
@org.springframework.stereotype.Service
public class OrderRoutingService {

    public OrderRoutingDecision assess(OrderSummary order) {
        if (order.isLocked()
                || !"PENDING".equals(order.getStatus())) {
            return new OrderRoutingDecision(
                    true, false, "ORDER_NOT_PROCESSABLE");
        }

        boolean highValue =
                order.getTotal().compareTo(new java.math.BigDecimal("50000000")) > 0;

        boolean specialCategory =
                order.getReference().startsWith("CORP-");

        boolean requiresReview = highValue || specialCategory;

        return new OrderRoutingDecision(
                false, requiresReview, null);
    }
}
```

The monetary threshold here is purely illustrative. In a real system, rules should come from business configuration or a policy service. `OrderRoutingService` does not decide whether the current user can approve; it only answers **whether the order requires a review step**.

## 6. Checking the Current User's Authority

To pick the reviewer branch, the flow needs to know whether the current user can enter the review screen. You can delegate this check to a small bean reading `SecurityContext`:

```java
package com.example.orders.security;

import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.stereotype.Component;

@Component("orderFlowAccess")
public class OrderFlowAccess {

    public boolean currentUserCanReview() {
        Authentication authentication =
                SecurityContextHolder.getContext().getAuthentication();

        if (authentication == null || !authentication.isAuthenticated()) {
            return false;
        }

        return authentication.getAuthorities().stream()
                .anyMatch(authority ->
                        "ROLE_REVIEWER".equals(authority.getAuthority()));
    }
}
```

This is a **condition for selecting the display branch**. It is not the final line of defense. Even when this method returns `true`, `<secured>` on the state still enforces permissions upon entering the state, and the approval service must re-verify at action time.

In a production project, you can replace this bean with a shared policy service or `AuthorizationManager` aligned with Spring Security. Avoid duplicating conflicting authority interpretations across flows and services.

## 7. Security Configuration in Spring Web Flow

### 7.1. Registering SecurityFlowExecutionListener

In Spring XML, the listener must be attached to the executor that Spring MVC actually invokes:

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

If the application has multiple executors, attach the listener to the right one. Declaring `<secured>` in flow XML without registering the listener will not enforce flow security policies as expected.

### 7.2. Version-Specific Configuration

Spring Web Flow 3.0.1 and later support `AuthorizationManager` via `SecurityFlowExecutionListener.setAuthorizationManagerInitializer(...)`; legacy `AccessDecisionManager` APIs are deprecated for removal. Applications on Spring Security 6/7 must choose compatible dependencies and avoid copying legacy Web Flow 2.x configs without checking Javadocs. With a custom manager, ensure authority evaluation and `match="any/all"` behave as your tests expect.

### 7.3. Protecting HTTP Endpoints

Flow security does not replace the HTTP filter chain. A minimal HTTP configuration in Spring Security 6:

```java
@Bean
SecurityFilterChain applicationSecurity(HttpSecurity http)
        throws Exception {
    return http
        .authorizeHttpRequests(authorize -> authorize
            .requestMatchers("/flows/orders/**").authenticated()
            .anyRequest().permitAll()
        )
        .build();
}
```

The path is an example; use the actual mapping configured on `FlowHandlerMapping`. Keep CSRF protection enabled for state-changing requests and wire tokens into form views per your application setup.

## 8. Complete Flow XML

The following flow coordinates data, authorities, and services. Beans `orderQueryService`, `orderRoutingService`, `orderFlowAccess`, and `orderCommandService` must be registered in the Spring context.

```xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="http://www.springframework.org/schema/webflow
                          https://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <!-- Only users with basic access can start the flow. -->
    <secured attributes="ROLE_USER" />

    <input name="orderId" type="long" required="true" />

    <on-start>
        <!-- Service verifies the user is allowed to read this specific order. -->
        <evaluate expression="orderQueryService.loadForCurrentUser(orderId)"
                  result="flowScope.order" />
        <evaluate expression="orderRoutingService.assess(order)"
                  result="flowScope.routing" />
    </on-start>

    <decision-state id="checkBlocked">
        <if test="routing.blocked"
            then="blocked"
            else="checkManualReview" />
    </decision-state>

    <decision-state id="checkManualReview">
        <if test="routing.requiresManualReview"
            then="checkReviewerAccess"
            else="processAutomatically" />
    </decision-state>

    <decision-state id="checkReviewerAccess">
        <if test="orderFlowAccess.currentUserCanReview()"
            then="manualReview"
            else="queueForReview" />
    </decision-state>

    <action-state id="processAutomatically">
        <evaluate expression="orderCommandService.fulfillAutomatically(order.id)" />
        <transition on="success" to="completed" />
        <transition on="outOfStock" to="blocked" />
        <transition on="notProcessable" to="blocked" />
    </action-state>

    <view-state id="manualReview" view="orders/manualReview">
        <secured attributes="ROLE_REVIEWER" />

        <transition on="approve" to="approveOrder">
            <secured attributes="ROLE_APPROVER" />
        </transition>
        <transition on="reject" to="rejectOrder">
            <secured attributes="ROLE_APPROVER" />
        </transition>
        <transition on="back" to="reviewSummary" />
    </view-state>

    <view-state id="reviewSummary" view="orders/reviewSummary">
        <transition on="returnToReview" to="manualReview" />
    </view-state>

    <action-state id="approveOrder">
        <evaluate expression="orderCommandService.approve(order.id)" />
        <transition on="success" to="completed" />
        <transition on="notAllowed" to="blocked" />
        <transition on="staleOrder" to="blocked" />
    </action-state>

    <action-state id="rejectOrder">
        <evaluate expression="orderCommandService.reject(order.id)" />
        <transition on="success" to="rejected" />
        <transition on="notAllowed" to="blocked" />
        <transition on="staleOrder" to="blocked" />
    </action-state>

    <action-state id="queueForReview">
        <evaluate expression="orderCommandService.enqueueReview(order.id)" />
        <transition on="success" to="awaitingReview" />
        <transition on="notAllowed" to="blocked" />
    </action-state>

    <end-state id="completed">
        <output name="orderId" value="flowScope.order.id" />
    </end-state>

    <end-state id="awaitingReview">
        <output name="orderId" value="flowScope.order.id" />
    </end-state>

    <end-state id="rejected">
        <output name="orderId" value="flowScope.order.id" />
    </end-state>

    <end-state id="blocked">
        <output name="reasonCode" value="flowScope.routing.reasonCode" />
    </end-state>

    <global-transitions>
        <transition on="cancel" to="cancelled" />
    </global-transitions>

    <end-state id="cancelled">
        <output name="orderId" value="flowScope.order.id" />
    </end-state>
</flow>
```

This is an integrated learning example for organizing flows; views and beans must be supplied by the application. In a real implementation, align all service outcomes, handle business exceptions, and verify states/transitions are secured properly for your Web Flow version.

### 8.1. Why Are There Three Decision States?

Each decision-state answers a single question:

1. `checkBlocked`: does the data allow proceeding?
2. `checkManualReview`: does the order require a human approver?
3. `checkReviewerAccess`: is the current user allowed to enter the review branch?

Splitting them makes the decision order easy to read and test. Combining all conditions into one long expression makes it hard to tell which branch caused a wrong outcome.

### 8.2. Why Check Roles Twice?

`checkReviewerAccess` merely chooses the right branch and presents an appropriate UX. `<secured attributes="ROLE_REVIEWER"/>` on `manualReview` remains the mandatory gate when entering the state. `ROLE_APPROVER` on the transitions protects the approve/reject actions. Finally, the service must re-verify permissions against the specific order and its current state.

The three layers have distinct responsibilities:

| Layer | Question |
| --- | --- |
| Decision-state | Which branch should the user be routed to? |
| `<secured>` | Is the user permitted to enter this state / execute this transition? |
| Service authorization | Does the user have permission to mutate this exact resource right now? |

## 9. Separating View Permissions from Action Permissions

In the example, a user with `ROLE_REVIEWER` can view the review screen, yet also needs `ROLE_APPROVER` to submit `approve` or `reject` events. This lets one group inspect dossiers while another group holds final decision authority.

If a single person needs both authorities, they must hold `ROLE_REVIEWER` for the state and `ROLE_APPROVER` for the transition. If policy requires only one of two roles, use `match="any"` or an explicit manager with clear logic and matching tests.

Never hide the Approve button and treat that as security. A user can send a direct HTTP request with `_eventId_approve`. The security listener must guard the transition and the service must re-check.

## 10. Handling Data Changes While a Flow Is Active

A flow may remain open for several minutes. Meanwhile, another manager might approve the order, the order might be cancelled, or inventory might change. The `routing` decision computed at `on-start` can be stale by the time the user clicks Approve.

Therefore, the command service must load and check the latest state inside a transaction:

```java
@org.springframework.stereotype.Service
public class OrderCommandService {

    @org.springframework.security.access.prepost.PreAuthorize("hasAuthority('ROLE_APPROVER')")
    @org.springframework.transaction.annotation.Transactional
    public String approve(Long orderId) {
        Order order = orderRepository.findByIdForUpdate(orderId)
                .orElseThrow(OrderNotFoundException::new);

        if (!authorization.canApprove(
                org.springframework.security.core.context.SecurityContextHolder
                        .getContext().getAuthentication(), order)) {
            return "notAllowed";
        }

        if (!order.isPendingReview()) {
            return "staleOrder";
        }

        order.approve();
        return "success";
    }
}
```

This code is an illustrative skeleton; how authentication, locking, and exception mapping work depends on your application. The core principle is **never trusting a precomputed decision**. Data and permissions must be re-verified at command execution time.

If an action is resubmitted due to a browser refresh or network timeout, the service needs idempotency or state checks so it does not approve twice. Navigation flows alone do not guarantee transactional safety or deduplication.

## 11. Handling Insufficient-Permission Branches

In the sample flow, a user with basic permissions but lacking `ROLE_REVIEWER` is routed to `queueForReview`. There are two design options:

**Option A — Enqueue for review:** the service records a review request and the flow ends in `awaitingReview`. This fits when the user is allowed to submit requests but not self-approve.

**Option B — Deny access:** if viewing or initiating the review journey itself is forbidden, do not route toward review. Let the security listener reject the state/transition per rule. Never turn every access denial into a "request submitted" business outcome.

Choose according to real policy. Lacking an approver role does not necessarily mean a user cannot submit a request; however, lacking read permission on a resource must never expose order details.

## 12. Organizing Messages per Branch

Different branches may require different messages:

| Outcome/State | Suggested Message |
| --- | --- |
| `completed` | The order has been processed |
| `awaitingReview` | The request is awaiting review by an authorized approver |
| `rejected` | The order was rejected per policy |
| `blocked` | The order cannot proceed right now; please contact support |
| `cancelled` | The workflow was cancelled |

Displayed messages should use message codes and `MessageSource` for localization. Never expose internal details such as role names, fraud criteria, or exception stack traces to ordinary users.

For example, the service can return a standardized `reasonCode`, and the view maps that code to a user-facing message. Never render raw database or payment-gateway exception messages in the UI.

## 13. Integration Testing Against the Data and Permission Matrix

Testing only a low-value order with a basic user role misses nearly every branch. Test combinations of **data state**, **business thresholds**, **authorities**, and **ownership**.

### 13.1. Path Matrix

| Data | Authorities | Expected Result |
| --- | --- | --- |
| Pending, low value, unlocked | `ROLE_USER` | `completed` via automatic processing |
| Pending, high value | `ROLE_USER` | `awaitingReview` |
| Pending, high value | `ROLE_USER` + `ROLE_REVIEWER` | `manualReview` |
| Pending, high value | `ROLE_USER` + `ROLE_REVIEWER` + `ROLE_APPROVER` | Can enter review and approve |
| Pending, high value | `ROLE_USER` + `ROLE_REVIEWER` (no approver) | Enters review; approve transition denied |
| Locked | `ROLE_USER` | `blocked` |
| Already completed | `ROLE_USER` | `blocked` or corresponding status branch |
| Pending, low value | `ROLE_REVIEWER` without `ROLE_USER` | Blocked by flow-level security |
| Pending, high value, someone else's order | `ROLE_USER` + reviewer | Service refuses to load resource |
| Pending at flow start, already processed before approve | Reviewer + approver | Service rejects stale action |

### 13.2. Testing Flows with AbstractXmlFlowExecutionTests

Spring Web Flow provides test support such as `AbstractXmlFlowExecutionTests` and `MockExternalContext`. You can launch a flow with an input map, send events, and assert states/outcomes. Skeleton example:

```java
public class OrderProcessingFlowTests
        extends AbstractXmlFlowExecutionTests {

    @Override
    protected String getResourceLocation() {
        return "classpath:flows/order-processing.xml";
    }

    public void testHighValueOrderWithoutReviewerIsQueued() {
        // Fixture: orderRoutingService returns requiresManualReview=true.
        // SecurityContext has ROLE_USER but not ROLE_REVIEWER.
        MutableAttributeMap input = new LocalAttributeMap();
        input.put("orderId", 42L);

        startFlow(input, new MockExternalContext());

        assertFlowExecutionEnded();
        assertFlowExecutionOutcomeEquals("awaitingReview");
    }
}
```

This is an illustrative skeleton; a complete test needs mocked services, `SecurityContext` setup, and the listener registered on the executor. Even when testing a flow directly without booting the Spring Security filter chain, you must populate authentication properly for `SecurityFlowExecutionListener` and access-policy beans.

### 13.3. HTTP and Method Security Tests

At the MVC/integration layer:

- Use Spring Security Test to supply different principals/authorities.
- Send requests to the flow URL with a valid execution key.
- Verify unauthorized users receive denial responses per filter/flow security.
- Submit `_eventId_approve` directly instead of relying on hidden buttons.
- Verify services never return data or mutate orders outside the user's scope.

Do not assert only HTTP status codes; a flow may return redirects or error pages depending on configuration. Assert state/outcome, service responses, and database side effects.

## 14. Common Pitfalls When Combining Data and Permissions

| Symptom | Cause | Fix |
| --- | --- | --- |
| High-value order processed automatically | Wrong decision condition or service reads total from client | Evaluate using server data and test thresholds |
| Non-reviewer sees the review screen | Missing permission check in decision or unregistered listener | Check access policy and executor configuration |
| Approve button hidden, yet request still approves | Protected only in UI, not on transition/service | Add `<secured>` and method/domain authorization |
| User has `ROLE_REVIEWER` but cannot access flow | Missing `ROLE_USER` at flow level or authority mismatch | Check all rules and authority names |
| Correct roles, yet action still denied | Order does not belong to user or state changed | Check service authorization and latest data |
| Order approved twice | Not idempotent or missing state check in transaction | Add idempotency / optimistic locking |
| Manual review queue has no processor | Queue designed without operational workflow | Define owners, SLAs, and queue states |
| Role branch disagrees with `<secured>` state | Access policy and security manager interpret roles inconsistently | Share one policy and add integration tests |
| XML `<secured>` has no effect | Forgot `SecurityFlowExecutionListener` | Verify attachment to the active `FlowExecutor` |
| Flow tests pass, yet HTTP allows unauthorized access | Tested execution only, not filter chain/HTTP | Add MVC integration tests |

## 15. Extended Practice

Extend `order-processing` to support two additional order types:

1. International orders requiring compliance review.
2. Flagged high-risk orders routed to the fraud review team.

Requirements:

- Add an assessment result containing `requiresComplianceReview` and `requiresFraudReview`.
- Define clear precedence among blocked, fraud, compliance, and manual approval.
- Only `ROLE_COMPLIANCE_REVIEWER` may enter the compliance state.
- Only `ROLE_FRAUD_ANALYST` may enter the fraud state.
- Final decision transitions require a dedicated `ROLE_FINAL_APPROVER` authority.
- If the user lacks the specialized role, route the request to the appropriate queue and end the flow with a matching outcome.
- The service verifies resource permissions and latest status before every decision.
- Write tests for orders carrying multiple review flags simultaneously to verify consistent precedence.

**Self-check questions:**

- If an order has both a fraud flag and a compliance requirement, which branch runs first and who decides?
- Why isn't having the reviewer role enough to prove a user can view every order?
- If a user loses `ROLE_APPROVER` while the screen is open, what protects the `approve` transition?
- If the service rejects because the order was already processed, which business outcome should be returned instead of retrying the command?

## 16. Practice Completion Checklist

- [ ] Flow input takes only the required ID; the service loads the resource scoped by user permissions.
- [ ] Decision-states break down business questions instead of packing overly long expressions.
- [ ] Branch precedence is explicitly defined: blocked first, then manual review, then automatic.
- [ ] Reviewer permissions are read from server-side `SecurityContext`/policy, never from request parameters.
- [ ] `SecurityFlowExecutionListener` is registered on the active `FlowExecutor`.
- [ ] Flow-level, state-level, and transition-level security are applied at the proper boundaries.
- [ ] Services re-check ownership, status, and permissions when executing side effects.
- [ ] Approve/reject/retry actions use transactions and duplicate-execution protection.
- [ ] An awaiting-review branch exists for users permitted to submit requests without self-approval rights.
- [ ] Tests cover combinations of data, authorities, ownership, and concurrent state changes.

## 17. Key Takeaways

- Data determines **which process should run**; permissions determine **who may enter or perform that step**.
- `<decision-state>` fits clear branching conditions; splitting multiple checks across states improves readability and testability.
- `<secured>` on flows, states, and transitions requires `SecurityFlowExecutionListener` registered on the right executor.
- Flow-level security is only part of the defense. Services must still verify user access to the specific resource and its current state.
- Role-based UI branching does not replace authorization; sensitive transitions must remain protected even against crafted direct events.
- Never trust client-supplied totals, statuses, or roles. Compute and decide from server data.
- Flows can span minutes, so checks at flow start are insufficient at commit time; re-verify inside services and transactions.
- Test the full data/permission matrix, including users lacking roles, resources owned by others, and modified data.

### References

- [Spring Web Flow 3.0.x Reference Guide — Decision States](https://docs.spring.io/spring-webflow/docs/3.0.x/reference/#_decision_states)
- [Spring Web Flow 3.0.x Reference Guide — Securing Flows](https://docs.spring.io/spring-webflow/docs/3.0.x/reference/#_securing_flows)
- [Spring Web Flow 3.0.1 Javadoc — SecurityFlowExecutionListener](https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/webflow/security/SecurityFlowExecutionListener.html)
- [Spring Web Flow 3.0.1 Javadoc — SecurityRule](https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/webflow/security/SecurityRule.html)
- [Spring Security Reference — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html)
- [Spring Security Reference — Authorize HTTP Requests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html)
