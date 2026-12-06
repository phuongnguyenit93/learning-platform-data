# Branching by Data, Business Outcome, or User Permissions

## Learning Objectives

In Spring Web Flow, a multi-step journey does not always follow a single fixed path. From the same screen, a user might be routed to an additional verification step, sent into an approval workflow, or terminated with different outcomes. The **Branching and Termination** chapter helps express these decisions using states, events, and transitions rather than scattering them across multiple Spring MVC controllers.

After this lesson, you will be able to:

- Distinguish between **UI events**, **data-driven conditions**, **service outcomes**, and **authorization decisions**.
- Use `<decision-state>` and `<if test="..." then="..." else="..." />` to branch based on data.
- Use `<action-state>`, `<evaluate>`, and outcome events to branch based on business outcomes.
- Design branches for authorized and unauthorized users while still protecting states/transitions and write operations on the server.
- Combine branches with `view-state`, `subflow-state`, and `end-state` to terminate the flow with the right outcome.
- Thoroughly test success, rejection, pending review, data conflict, and session expiration scenarios.

## 1. Three Different Sources of Decisions

Suppose a website has an equipment purchase request workflow:

1. The user enters information and the estimated amount.
2. Small-value requests can be submitted immediately.
3. Requests exceeding a threshold must go through an approval step.
4. Users with approval permission can view the approval screen; users without it can only submit the request to a queue.
5. When saving, the system can also return `submitted`, `conflict`, or `rejected`.

From a Web Flow perspective, there are three kinds of questions:

| Question | Data Source for the Decision | Commonly Used Component |
| --- | --- | --- |
| "Does the request exceed the approval threshold?" | Form data and business rules | `decision-state` with a Boolean expression |
| "Did the service submit successfully, hit a conflict, or get rejected?" | Business processing result | `action-state` with outcome-based transitions |
| "Is the currently logged-in user allowed to approve this request?" | Identity, permissions, relationship to the resource | Policy service and `decision-state` for UX; Spring Security and server-side service checks for real protection |

These decisions are **fundamentally different**. A branch solely for choosing the UI cannot replace an authorization check; likewise, a branch based on a service outcome does not mean the user may specify that outcome in the request.

Some key components:

```mermaid
flowchart TD
    A["view-state: enter info"] -->|"event next"| B{"decision-state: approval needed?"}
    B -->|"No"| C["action-state: submit request"]
    B -->|"Yes"| D{"User has approval permission?"}
    D -->|"Yes"| E["view-state: approval screen"]
    D -->|"No"| F["action-state: queue for approval"]
    E -->|"event approve"| C
    C -->|"submitted"| G(["end-state: completed"])
    C -->|"conflict"| H["view-state: resolve conflict"]
    C -->|"rejected"| I(["end-state: ineligible"])
    F -->|"queued"| J(["end-state: waitingForApproval"])
```

A `view-state` requires an HTTP request and typically waits for user interaction. In contrast, `decision-state` and `action-state` usually **execute immediately upon entry**, selecting the next transition without displaying a separate waiting screen.

## 2. Branching by Data with `decision-state`

### 2.1. `if / then / else` Syntax

Simple example: home delivery requires filling in an address; in-store pickup goes straight to the review step.

```xml
<decision-state id="chooseDeliveryPath">
    <if test="deliveryRules.needsShippingAddress(orderDraft)"
        then="enterShippingAddress"
        else="reviewOrder" />
</decision-state>
```

Explanation:

- `id="chooseDeliveryPath"` names the state responsible for **making the decision**.
- `test` is an expression that must return a Boolean value.
- When `test` is `true`, the flow goes to state `enterShippingAddress`.
- When `test` is `false`, the flow goes to state `reviewOrder`.
- `then` and `else` reference **state IDs**, not URLs and not template names.

Suppose a preceding `view-state` has bound form fields into `flowScope.orderDraft`:

```xml
<view-state id="chooseDelivery" view="checkout/delivery"
            model="orderDraft">
    <transition on="next" to="chooseDeliveryPath" />
</view-state>
```

When the user sends the `next` event, Web Flow processes `view-state` binding/validation according to its configuration. If the transition executes, it enters `chooseDeliveryPath`; `decision-state` reads the data already present in the flow and picks the appropriate branch.

Such a decision should be **fast, have a clear output, and cause no side effects**. If you need to query a database, put the logic in a dedicated bean/service; do not hide write operations or payment API calls inside a Boolean expression.

### 2.2. Why Call a Method Instead of Stuffing Every Condition into XML?

You can write simple conditions based on data properties. However, real-world rules often involve customer tiers, limits, restricted products, or policies that change over time.

Instead of a long XML condition:

```text
amount > threshold && accountType == ... && region == ... && ...
```

move the rule into a bean:

```java
import org.springframework.stereotype.Component;
import java.math.BigDecimal;

@Component("purchaseRouting")
public class PurchaseRouting {
    private static final BigDecimal APPROVAL_LIMIT =
            new BigDecimal("10000000");

    public boolean requiresApproval(PurchaseDraft draft) {
        if (draft == null || draft.getAmount() == null) {
            throw new IllegalArgumentException(
                    "Purchase draft must be validated before routing");
        }
        return draft.getAmount().compareTo(APPROVAL_LIMIT) > 0;
    }
}
```

`PurchaseDraft` is an illustrative model/DTO provided by the application, with `getAmount()` returning a `BigDecimal`. If the value equals `10,000,000`, `compareTo(...) > 0` returns `false`; if greater, it returns `true`. Whether the rule is "greater than" or "greater than or equal to" must be clearly defined with the business domain.

The XML becomes easy to read:

```xml
<decision-state id="routeByAmount">
    <if test="purchaseRouting.requiresApproval(purchaseDraft)"
        then="checkApprovalPermission"
        else="submitPurchase" />
</decision-state>
```

The benefit is that you can unit-test `PurchaseRouting` without launching the entire flow. Moreover, rule changes can be made in one place instead of duplicating the same condition across multiple XML files.

### 2.3. A `decision-state` Does Not Replace Validation

Suppose the user manually injects into the request:

```text
amount=-1
deliveryType=UNEXPECTED_VALUE
```

If `routeByAmount` runs before data is verified, it may choose an invalid branch. Therefore:

1. The form model has Bean Validation or an appropriate validator.
2. The binder only accepts properties allowed to be edited.
3. The `next` transition executes only when binding/validation succeeds.
4. Actions with write side effects still re-check business rules at write time.

**Never treat the result of a `decision-state` as permanent proof that data is valid**: between the time the user submits input and the time they confirm, database records or user permissions may have changed.

## 3. Branching by Business Outcome with `action-state`

### 3.1. When Does `action-state` Make More Sense?

If you need to execute an operation and then decide what comes next based on **the result of that operation**, use `action-state`.

```xml
<action-state id="checkAvailability">
    <evaluate expression="inventoryPolicy.checkAvailability(orderDraft)" />
    <transition on="available" to="reviewOrder" />
    <transition on="insufficient" to="outOfStock" />
    <transition on="discontinued" to="chooseAnotherProduct" />
</action-state>
```

In this example, `inventoryPolicy.checkAvailability(...)` is a Java method **returning a string** (`String`) equal to one of three values: `available`, `insufficient`, or `discontinued`. Spring Web Flow converts the return value into an outcome event and matches it against the `on` attribute of the transitions.

How it differs from `decision-state`:

- `decision-state` fits a clear Boolean branch choice.
- `action-state` fits when you must **invoke business logic** and receive outcomes like `approved`, `rejected`, `needsReview`, or `conflict`.
- There is no intermediate render step after an action if it finds a matching transition; the framework continues to the next state.

### 3.2. How Are Java Return Types Converted into Events?

Spring Web Flow converts action results into events by convention:

| Java Return Type | Generated Event |
| --- | --- |
| `String` | That string value, e.g., `"approved"` → `approved` |
| `Boolean` | `true` → `yes`; `false` → `no` |
| `Enum` | Enum name, e.g., `NEEDS_REVIEW` → `NEEDS_REVIEW` |
| Other types | Typically the `success` event |

Boolean example:

```xml
<action-state id="checkMoreDocuments">
    <evaluate expression="documentPolicy.requiresMoreDocuments(application)" />
    <transition on="yes" to="uploadDocuments" />
    <transition on="no" to="reviewApplication" />
</action-state>
```

Enum example:

```java
public enum RiskDecision {
    APPROVED,
    NEEDS_REVIEW,
    DECLINED
}
```

```xml
<action-state id="assessRisk">
    <evaluate expression="riskService.assess(application)" />
    <transition on="APPROVED" to="confirmApplication" />
    <transition on="NEEDS_REVIEW" to="manualReview" />
    <transition on="DECLINED" to="showDecline" />
</action-state>
```

**Consistent outcome naming** is mandatory. If Java returns `NEEDS_REVIEW` while the XML declares `on="needsReview"`, the transition will not match. When using String events, define valid values as constants or an enum in the business layer rather than scattering literals across multiple places.

### 3.3. Distinguishing Business Outcomes from Technical Exceptions

Examples:

- `outOfStock`: an expected business outcome; let the user choose another product.
- `rejected`: policy disallows the transaction; show an explanation screen or end appropriately.
- `conflict`: someone else just updated the data; show the latest version.
- `databaseUnavailable`: infrastructure error; may require controlled retry or returning a system error.

Do not catch every `Exception` and return `"approved"` or `"success"` to let the flow blindly continue. An action may catch **defined business exceptions** and translate them into meaningful outcomes, whereas unexpected errors must follow the application's error-handling policy.

Example action wrapper:

```java
import org.springframework.stereotype.Component;

@Component("requestFlowAction")
public class RequestFlowAction {
    private final RequestCommandService commandService;

    public RequestFlowAction(RequestCommandService commandService) {
        this.commandService = commandService;
    }

    public String submit(PurchaseDraft draft) {
        try {
            commandService.submit(draft); // @Transactional service
            return "submitted";
        } catch (StaleDraftException ex) {
            return "conflict";
        } catch (BusinessRejectedException ex) {
            return "rejected";
        }
    }
}
```

`RequestCommandService`, `StaleDraftException`, and `BusinessRejectedException` are illustrative application-defined components. `RequestFlowAction` sits **outside** the service's transaction so that when the service call finishes, commit/rollback has already been handled by the transaction interceptor before the action returns an outcome. Never swallow an exception inside a transaction and accidentally commit partial data.

Corresponding XML:

```xml
<action-state id="submitPurchase">
    <evaluate expression="requestFlowAction.submit(purchaseDraft)" />
    <transition on="submitted" to="completed" />
    <transition on="conflict" to="resolveConflict" />
    <transition on="rejected" to="ineligible" />
</action-state>
```

When an outcome carries multiple business meanings, this approach is usually clearer than a chain of `if/else` statements in a controller or inside XML expressions.

## 4. Branching by User Permissions: Navigation and Security Are Two Layers

### 4.1. Choosing the UI Based on Permissions

Suppose a request requires a user with the **approver** role. Authorized users see the review screen; regular users see an option to submit the request for approval:

```xml
<decision-state id="chooseApprovalRoute">
    <if test="approvalAccess.canCurrentUserApprove(purchaseDraft)"
        then="managerReview"
        else="requestApproval" />
</decision-state>
```

`approvalAccess` is a server-side bean: it reads the **authenticated** user from the security context and checks permissions against the **specific request**. Never read `role=ADMIN`, `canApprove=true`, or `userId` from a form field and treat it as verified authority.

The branch above improves UX but does not establish a full security boundary. A user could submit a forged event, use an old execution key, or have their permissions revoked after the flow started. Therefore, privileged operations must be protected **on the state/transition itself and in the data-processing service**.

### 4.2. Protecting States with `<secured>`

Spring Web Flow integrates with Spring Security via `SecurityFlowExecutionListener`. Example:

```xml
<view-state id="managerReview" view="purchases/manager-review">
    <secured attributes="ROLE_APPROVER" />
    <transition on="approve" to="submitPurchase">
        <secured attributes="ROLE_APPROVER" />
    </transition>
    <transition on="back" to="enterPurchase" />
</view-state>
```

`<secured attributes="ROLE_APPROVER" />` declares the permission requirement for the state; the one placed inside the transition declares extra protection on the `approve` action. This protection takes effect when the security listener is registered and Spring Security is properly configured for authentication and authorization.

Example **application** configuration XML, outside the flow definition file:

```xml
<webflow:flow-executor id="flowExecutor" flow-registry="flowRegistry">
    <webflow:flow-execution-listeners>
        <webflow:listener ref="securityFlowExecutionListener" />
    </webflow:flow-execution-listeners>
</webflow:flow-executor>

<bean id="securityFlowExecutionListener"
      class="org.springframework.webflow.security.SecurityFlowExecutionListener" />
```

The snippet above assumes the application context declares the `webflow` namespace along with Spring beans. **Merely adding `<secured>` to the flow without attaching `SecurityFlowExecutionListener` will not fully enforce the security rules**. When access is denied, Spring Security can handle `AccessDeniedException`; do not catch it and silently let the flow proceed to a success branch.

### 4.3. Roles Differ from Object-Level Permissions

`ROLE_APPROVER` may be a necessary condition to open the screen, but **not necessarily sufficient** to approve a specific request. For example:

- An approver may only approve requests from their own department.
- A request creator may not approve their own request.
- A cancelled request cannot be approved even if the user holds the right role.
- Limit policies differ across groups.

Therefore, the service executing `approve`/`submit` must **reload the data from a trusted source** and verify permissions, status, and version inside the write transaction:

```java
@Transactional
public void approvePurchase(long requestId) {
    PurchaseRequest managed = repository.findById(requestId)
            .orElseThrow(RequestNotFoundException::new);

    approvalPolicy.requireCanApprove(
            currentUserProvider.requireAuthenticatedUser(),
            managed
    );
    managed.approve();
}
```

`PurchaseRequest`, `repository`, `approvalPolicy`, and `currentUserProvider` are illustrative components; the application must implement and wire the corresponding beans. Do not rely on a `wasApproved=true` flag stored in `flowScope` from a previous request as the sole basis for writing to the database.

### 4.4. When to Branch vs. When to Deny?

| Scenario | Reasonable Choice |
| --- | --- |
| User lacks approval permission but is allowed to **submit for approval** | Route to the `requestApproval` branch |
| User is not allowed to view the request's data | Deny access on the server, not just switch to another view |
| User is a valid approver for the specific request | Allow into `managerReview`, but re-verify before writing |
| Permission is revoked while the flow is open | Reject the action at submit/approve time |
| Client manually sends the `approve` event | Do not allow by default; protect state, transition, and service |

A UX branch can inform the user "needs manager approval"; a **security check** must decide whether the user is actually allowed to perform the sensitive operation.

## 5. Complete Example: Branching a Purchase Request

The example below combines all three decision sources. Workflow:

1. The user enters the amount and purpose.
2. A policy determines whether the request requires approval.
3. If approval is required, the system branches by the currently logged-in user's permissions.
4. If the user lacks approval permission, a service queues it for review.
5. If direct submission is allowed, an action handles outcomes `submitted`, `conflict`, or `rejected`.
6. The flow terminates at `completed`, `waitingForApproval`, `ineligible`, or `cancelled`.

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="http://www.springframework.org/schema/webflow
                          https://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <on-start>
        <evaluate expression="purchaseFlowService.newDraft()"
                  result="flowScope.purchaseDraft" />
    </on-start>

    <!-- Initial step for the user to enter data. -->
    <view-state id="enterPurchase"
                view="purchases/edit"
                model="purchaseDraft">
        <binder>
            <binding property="amount" required="true" />
            <binding property="purpose" required="true" />
        </binder>
        <transition on="next" to="routeByAmount" />
        <transition on="cancel" to="cancelled" bind="false" />
    </view-state>

    <!-- Branch by data and business rules. -->
    <decision-state id="routeByAmount">
        <if test="purchaseRouting.requiresApproval(purchaseDraft)"
            then="checkApprovalPermission"
            else="submitPurchase" />
    </decision-state>

    <!-- Route by the currently logged-in user's permissions. -->
    <decision-state id="checkApprovalPermission">
        <if test="approvalAccess.canCurrentUserApprove(purchaseDraft)"
            then="managerReview"
            else="queueApproval" />
    </decision-state>

    <!-- Protect the state and privileged action. -->
    <view-state id="managerReview"
                view="purchases/manager-review">
        <secured attributes="ROLE_APPROVER" />
        <transition on="approve" to="submitPurchase">
            <secured attributes="ROLE_APPROVER" />
        </transition>
        <transition on="back" to="enterPurchase" />
    </view-state>

    <!-- Action to queue when the user cannot approve directly. -->
    <action-state id="queueApproval">
        <evaluate expression="purchaseFlowAction.queue(purchaseDraft)" />
        <transition on="queued" to="waitingForApproval" />
        <transition on="conflict" to="resolveConflict" />
        <transition on="rejected" to="ineligible" />
    </action-state>

    <!-- Action to submit the request; outcome decided by server-side service. -->
    <action-state id="submitPurchase">
        <evaluate expression="purchaseFlowAction.submit(purchaseDraft)" />
        <transition on="submitted" to="completed" />
        <transition on="conflict" to="resolveConflict" />
        <transition on="rejected" to="ineligible" />
    </action-state>

    <view-state id="resolveConflict"
                view="purchases/conflict">
        <transition on="startOver" to="cancelled" />
    </view-state>

    <end-state id="completed" />
    <end-state id="waitingForApproval" />
    <end-state id="ineligible" />
    <end-state id="cancelled" />
</flow>
```

### 5.1. What the Example Expresses

| Condition / Result | Path | Outcome |
| --- | --- | --- |
| Amount within threshold, service allows submission | `enterPurchase` → `routeByAmount` → `submitPurchase` | `completed` |
| Amount above threshold and current user has approval permission | `routeByAmount` → `checkApprovalPermission` → `managerReview` → `submitPurchase` | `completed` if saving succeeds |
| Amount above threshold and current user lacks approval permission | `checkApprovalPermission` → `queueApproval` | `waitingForApproval` if queuing succeeds |
| Service detects data has changed | An `action-state` → `resolveConflict` | Waits for user to resolve conflict |
| Service determines request is invalid | An `action-state` → `ineligible` | Ends with rejected outcome |
| User clicks `cancel` | `enterPurchase` → `cancelled` | Ends due to cancellation |

At `enterPurchase`, `purchaseDraft` lives in `flowScope`, so it remains available when the flow moves to `managerReview`. The `end-state` elements terminate the execution and return an outcome. **The `view`, bean, and DTO names are illustrative**: running this requires configuring Web Flow with Spring MVC, a `ViewResolver`, Spring Security, validators, services, and actual templates.

### 5.2. Contract Between the Flow and the Service

For the flow above to stay consistent, the two methods of `purchaseFlowAction` must return the following outcomes:

```text
purchaseFlowAction.queue(PurchaseDraft):
  "queued" | "conflict" | "rejected"

purchaseFlowAction.submit(PurchaseDraft):
  "submitted" | "conflict" | "rejected"
```

When the method returns `"submitted"`, the write operation must have succeeded per the service contract. When it returns `"conflict"`, the service must avoid overwriting newer data; when it returns `"rejected"`, the cause must be a clearly defined business rule.

For the `submit` operation, the server must re-verify **the amount and permissions at write time**. For instance, a request exceeding the threshold may only be submitted directly if the actor genuinely has approval permission; previously routing to `managerReview` does not guarantee the permission still exists when the `approve` event arrives. For `queue`, the server must verify the user is allowed to create an approval request and the request has not been queued twice.

### 5.3. Three Places Owning Three Decisions

```mermaid
flowchart LR
    V["View / form"] -->|"event next"| D["Decision: amount/policy"]
    D --> A["Decision: permission"]
    A --> X["Business service: commit"]
    X -->|"submitted/queued"| OK(["Success outcome"])
    X -->|"rejected/conflict"| ERR(["Other outcome"])
```

- The view sends **intent** such as `next`, `approve`, `cancel`.
- `decision-state` invokes server-side policies to determine the path.
- The transactional service verifies conditions at write time and returns the **actual outcome**.

A `decision-state` does not execute a write transaction automatically. An `action-state` can call a write service; keep transactions short and inside the service layer. Forms do not decide the `submitted` outcome via a hidden input.

## 6. Branching and Ending a Flow

### 6.1. `end-state` Represents the Final Outcome

In the example:

```xml
<end-state id="completed" />
<end-state id="waitingForApproval" />
<end-state id="ineligible" />
<end-state id="cancelled" />
```

Each end-state represents **a distinct outcome** of the flow. Upon reaching an end-state, the flow execution terminates; this is not merely "switching to another view." The repository managing the execution lifecycle removes or invalidates the execution according to its configured mechanism.

Name outcomes semantically:

- `completed`: the request was submitted/saved per contract.
- `waitingForApproval`: the request was placed in the approval queue.
- `ineligible`: the request was rejected by policy.
- `cancelled`: the user actively cancelled.

If the flow is a **subflow**, the subflow's end-state ID becomes an outcome event so the parent flow can select the next transition:

```xml
<subflow-state id="collectDocuments" subflow="documentFlow">
    <transition on="documentsCompleted" to="reviewApplication" />
    <transition on="documentsCancelled" to="cancelled" />
</subflow-state>
```

The example assumes `documentFlow` has end-states `documentsCompleted` and `documentsCancelled`. The parent flow can handle the outcome instead of inspecting URLs or view details of the subflow. If additional data must be returned, the subflow can declare `<output>` inside its end-state for the parent flow to read in the transition.

### 6.2. Do Not Terminate Before Required Business Tasks Complete

This declaration looks concise:

```xml
<view-state id="reviewPurchase">
    <transition on="confirm" to="completed" />
</view-state>
```

However, it **only navigates**—it does not automatically create an order or write to the database. If the business process requires saving before finishing, you need an `action-state` or transition action that calls the service, and only transition to `completed` when the service returns a success outcome.

For sensitive operations, account for double submit/retry. Having an `end-state` terminate the flow **is not an exactly-once guarantee** for payment or order creation; design idempotency keys, unique constraints, and transactions in the business layer.

## 7. When to Use `decision-state`, `action-state`, or Transition?

| Goal | Component to Consider | Example |
| --- | --- | --- |
| Wait for user to pick an action | `view-state` + `<transition on="...">` | `next`, `back`, `cancel` |
| Quickly pick one of two branches by Boolean condition | `decision-state` + `<if>` | Is a shipping step needed? |
| Call a service and branch on its outcome | `action-state` + `<evaluate>` + `<transition>` | `approved`, `rejected`, `conflict` |
| Invoke a sub-process with its own outcomes | `subflow-state` | Identity verification, entering supplemental info |
| Close the workflow with a clear outcome | `end-state` | `completed`, `cancelled`, `ineligible` |
| Block an operation due to permissions or policy | Spring Security + service checks | Deny users without approval permission |

If you only need to switch screens after an event, do not add a pointless `decision-state`. If a rule has many complex conditions, move it into a Java policy and let XML express the **path**. If an action has side effects, place it in a service responsible for transactions, validation, and idempotency.

### Comparing Two Ways to Express the Same Boolean Decision

With `decision-state`:

```xml
<decision-state id="moreQuestions">
    <if test="interview.moreAnswersNeeded()"
        then="answerQuestions"
        else="finishInterview" />
</decision-state>
```

With `action-state`:

```xml
<action-state id="moreQuestions">
    <evaluate expression="interview.moreAnswersNeeded()" />
    <transition on="yes" to="answerQuestions" />
    <transition on="no" to="finishInterview" />
</action-state>
```

If `moreAnswersNeeded()` returns a Boolean, both approaches can navigate according to the exact same rule. `decision-state` expresses the `if/else` condition more explicitly; `action-state` is useful when you need to read the outcome of an action call. Pick only one approach for a state; do not declare the same ID on two states.

## 8. Common Mistakes When Branching

### 8.1. Branching Before Data Is Validated

If the flow transitions from a form to a `decision-state` when data is negative, blank, or malformed, the policy may pick the wrong branch or throw an exception. Configure the binder/validator properly on `view-state`, and keep invariants and critical business rules on the server.

### 8.2. Java Outcome Has No Matching Transition

For example, the action returns `"needsManualReview"`, but the XML only declares `approved` and `rejected`. The flow cannot find a transition matching that outcome. Document the list of valid outcomes clearly, cross-check exact names, and write tests for every value.

```xml
<action-state id="assessPurchase">
    <evaluate expression="purchaseAssessment.assess(purchaseDraft)" />
    <transition on="approved" to="submitPurchase" />
    <transition on="needsManualReview" to="managerReview" />
    <transition on="rejected" to="ineligible" />
</action-state>
```

Do not write an unconditional default branch leading to **success** when an unexpected outcome occurs; an unrecognized outcome must be detected and handled explicitly.

### 8.3. Using Permission Conditions Only to Hide Buttons

Hiding the "Approve" button in HTML does not stop forged HTTP requests. Checks must exist on the state/transition and in the service. `currentUser` must come from the server-side authentication context; never read it from a hidden field as an authority source.

### 8.4. Confusing "Lacks Approval Permission" with "Cannot Participate in Flow"

In many workflows, regular users **are allowed to submit a request for review**. Routing them to `waitingForApproval` is valid business behavior. However, if they are not allowed to read the request itself or try to access a privileged state, the server must genuinely deny access.

### 8.5. Using Snapshots/Back as a Business Rollback Mechanism

Browser Back may return to an older flow snapshot when supported by the repository, but it **does not undo** committed operations. If an action has already submitted a request, queued it, or deducted inventory, going back to a previous view does not mean those operations were rolled back.

### 8.6. Relying on Stale Policy Results Minutes Later

A user opens the review screen, and then their permission is revoked or the request status changes. When they click Approve, the service must re-verify permissions, version, and status. The decision in `decision-state` helps navigate at that moment; it does not grant permanent permission.

### 8.7. Catching System Errors and Turning Them into Success Outcomes

`DataAccessException`, timeouts, or transaction failures must not be turned into `"submitted"` just to let the flow reach `completed`. Keep business outcomes distinct from infrastructure errors. If retries are needed, protect the operation against duplicate creation.

## 9. How to Test Branches

For the purchase flow in section 5, define a test matrix rather than testing only a single happy path:

| Data / Permission / Result | Expected State or Path |
| --- | --- |
| Amount at or below threshold; service returns `submitted` | `routeByAmount` → `submitPurchase` → `completed` |
| Amount above threshold; user has approval permission for the request | `checkApprovalPermission` → `managerReview` |
| Amount above threshold; user lacks approval permission but may submit for approval | `checkApprovalPermission` → `queueApproval` → `waitingForApproval` |
| User without `ROLE_APPROVER` attempts to enter `managerReview` | Spring Security denies access |
| Client forges `approve` event or submits role data | Service and security rules still reject |
| Service returns `conflict` | `resolveConflict`, does not report success |
| Service returns `rejected` | `ineligible` |
| Amount malformed or negative | Validation prevents save branch; form displays errors |
| Infrastructure error on save | Exception/rollback handling, does not take success branch |
| User clicks `cancel` on form | `cancelled`, does not call submit service |
| Double submit or retry after lost response | Service layer prevents duplicate records via idempotency/transaction |
| Permission revoked between opening form and clicking Approve | Write operation rejected upon server re-verification |

### 9.1. Testing Flow Logic

Use flow tests to verify:

1. The initial state is `enterPurchase`.
2. The `next` event enters `routeByAmount` when data is valid.
3. Policy `requiresApproval(...)` returning `true`/`false` produces the right branches.
4. Action outcomes map accurately to `on` attributes on transitions.
5. Branches terminate at the intended end-states.

Conceptual Java test example:

```java
// Pseudocode: exact API depends on your test framework / Spring Web Flow setup.
given(purchaseRouting.requiresApproval(draft)).willReturn(true);
given(approvalAccess.canCurrentUserApprove(draft)).willReturn(false);
given(purchaseFlowAction.queue(draft)).willReturn("queued");

// startFlow -> submit event next -> assert flow outcome waitingForApproval.
```

Do not rely solely on mocks returning favorable outcomes. Also test `rejected`, `conflict`, and outcomes without matching transitions to catch missing configurations.

### 9.2. Integration Testing Security and Transactions

Beyond flow unit tests, test that `SecurityFlowExecutionListener` is genuinely registered, `ROLE_APPROVER` is enforced, and object-level rules run inside the service. Use two users with different roles, a request belonging to another department, and a scenario where permission is revoked before sending the event.

Transaction tests must observe **the database after commit/rollback**. If an operation risks retries, verify that an idempotency key does not create two records. A test that only asserts the state reaches `completed` does not prove data was saved safely.

## 10. Debugging by Tracing the Exact Decision

When a user reports "wrong screen," trace along:

```text
flow ID
  → current state
  → incoming event
  → binding/validation result
  → decision-state: did test return true/false?
  → user permissions: where were they checked?
  → action-state: what was the actual outcome?
  → which transition was chosen?
  → next state or end-state
```

Incident examples:

**Symptom:** user entered a small amount yet still landed on `managerReview`.

**Checkpoints:** Does `purchaseDraft.amount` hold the right number after binding? Is the `purchaseRouting` bean reading the right threshold? Does `requiresApproval(...)` factor in extra fees or special conditions? Did the flow actually enter `routeByAmount` or restore an old snapshot?

**Symptom:** unauthorized account still succeeded in sending Approve.

**Checkpoints:** Are Spring Security and `SecurityFlowExecutionListener` configured? Is `<secured>` placed on the sensitive state/transition? Is `approvalPolicy.requireCanApprove(...)` invoked inside the transactional service? Did the service accidentally trust a `canApprove` flag from the form?

**Symptom:** service returned `conflict`, yet the page reported success.

**Checkpoints:** Did the action wrapper actually return `"conflict"`? Did the transaction roll back? Is `on` or `to` mixed up in the XML? Is an overly broad transition or global rule routing to `completed`?

When logging, log only enough information to diagnose (flow/state/event, outcome category, masked business ID if needed). Do not unnecessarily log authentication tokens, full flow execution keys, or sensitive form data.

## 11. Hands-on Exercise

Design a leave-request submission flow with these requirements:

1. The user enters the number of leave days and selects the leave type; once valid, if the number of days exceeds 3, approval is required.
2. Users with `ROLE_MANAGER` who are assigned to approve the request can enter the approval screen; others can only submit the request to the queue.
3. The submission service returns one of the outcomes `submitted`, `conflict`, or `rejected`.
4. The flow has end-states `completed`, `waitingApproval`, `cancelled`, and `ineligible`.
5. If permission is revoked after the approval screen is shown, the Approve button must not succeed in saving.

Write the minimal XML for `view-state`, `decision-state`, `action-state`, and `end-state`; define the Java contracts of the policy and service; then build a test matrix for four baseline data/permission combinations.

**Structural hint:**

```text
enterLeaveRequest
    └─ next → routeByDays
                 ├─ no approval needed → submitLeave
                 └─ approval needed → checkManagerPermission
                                        ├─ permitted → managerReview
                                        └─ not permitted → queueLeave
```

Remember that a role is only part of approval authority. The service must still verify that the currently logged-in user has permission for **the specific leave request**, and check status and version before writing.

## 12. Key Takeaways

In Spring Web Flow, branching decisions should be expressed with dedicated states and explicit outcomes:

- **By data:** `decision-state` uses `if / then / else` to query a Boolean policy.
- **By business outcome:** `action-state` invokes a service/action and selects a transition via outcome events.
- **By user permissions:** use policy conditions to pick the appropriate experience, combined with Spring Security and service checks to protect real operations.
- **Termination:** `end-state` declares the flow's outcome; for a subflow, that outcome can become an event for the parent flow.

Clear branches make it easy to test each path, handle errors in the right place, and prevent a rejected request from accidentally slipping onto a success branch.

### References

- [Spring Web Flow Reference Guide 3.0.2 — Executing Actions](https://docs.spring.io/spring-webflow/docs/3.0.2/reference/#executing-actions): `action-state`, `decision-state`, mapping return types to events.
- [Spring Web Flow Reference Guide 3.0.2 — Securing Flows](https://docs.spring.io/spring-webflow/docs/3.0.2/reference/#securing-flows): `secured`, `SecurityFlowExecutionListener`, Spring Security.
- [Spring Web Flow Reference Guide 3.0.2 — Essential Language Elements](https://docs.spring.io/spring-webflow/docs/3.0.2/reference/#essential-language-elements): `view-state`, `transition`, `end-state`.
- [Spring Security Reference — Authorization Architecture](https://docs.spring.io/spring-security/reference/servlet/authorization/architecture.html): authorization checks in Spring applications.
