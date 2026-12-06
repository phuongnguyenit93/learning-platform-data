# Static Target States and Expression-Resolved Targets

## 1. The Role of the Target State in a Transition

In Spring Web Flow (SWF), a **state** represents a step in a journey; a **transition** determines the next step when the flow receives a matching event. For example, a booking workflow:

```text
enterDetails --submit--> review
review       --confirm-> completed
review       --revise--> enterDetails
review       --cancel--> cancelled
```

Two essential attributes of a transition:

- `on`: the event ID that triggers the transition.
- `to`: the state ID the flow moves to after the transition executes.

Example:

```xml
<view-state id="enterDetails" view="booking/details">
    <transition on="submit" to="review" />
</view-state>
```

The `submit` event moves the execution from `enterDetails` to `review`. Here, `review` is a fixed string declared in the flow definition.

Many workflows have fixed paths, but others must select the next step based on runtime data or processing outcomes. Spring Web Flow supports both **static targets** and **expression-resolved targets**.

## 2. Static Targets: Declaring a State ID Directly

A static target is a state name written directly inside the `to` attribute:

```xml
<view-state id="enterDetails" view="booking/details">
    <transition on="submit" to="review" />
    <transition on="cancel" to="cancelled" />
</view-state>

<view-state id="review" view="booking/review">
    <transition on="confirm" to="completed" />
    <transition on="revise" to="enterDetails" />
</view-state>

<end-state id="completed" />
<end-state id="cancelled" />
```

This flow makes all routes explicit. When the user submits information, the flow moves to `review`; upon confirmation, it finishes at `completed`; when revising, it goes back to `enterDetails`.

### 2.1. When Should You Use a Static Target?

Static targets fit when:

- Routing rules are known upfront and rarely change.
- Each event maps to one clear target state.
- Branches are finite and easy to list in XML.
- Readers need to understand the entire path without tracing expressions or Java code.

For instance, a registration flow always goes through personal details, email verification, and completion. No dynamic expression is needed if step ordering does not depend on runtime data.

### 2.2. The State ID Must Exist in the Flow

The value `to="review"` references a state ID within the **same flow definition**. It is not a JSP filename, controller URL, another flow ID, or a state name created dynamically when a request arrives.

If the flow lacks the matching state, building or execution fails depending on when it is detected. State IDs must be consistent and unique within their containing flow.

### 2.3. Events and Targets Are Two Separate Concepts

A state can declare multiple transitions:

```xml
<view-state id="review" view="booking/review">
    <transition on="confirm" to="completed" />
    <transition on="revise" to="enterDetails" />
    <transition on="cancel" to="cancelled" />
</view-state>
```

`confirm`, `revise`, and `cancel` are event IDs; `completed`, `enterDetails`, and `cancelled` are state IDs. Event names do not have to match target state names.

**Events are sent from the view; the flow definition decides the target state.**

## 3. Dynamic Targets: Expressions Returning a State ID at Runtime

When the target depends on runtime data, the `to` attribute can use a template expression. With default Spring EL, expression blocks are enclosed in `#{...}`:

```xml
<view-state id="confirmRoute" view="routing/confirm">
    <transition on="continue"
                to="#{flowScope.nextStateId}" />
</view-state>
```

When the `continue` event is handled, Web Flow evaluates `flowScope.nextStateId`. The result must be a **valid state ID** in the current flow.

For example:

| Runtime Value of `nextStateId` | Target State |
| --- | --- |
| `manualReview` | `manualReview` |
| `automaticReview` | `automaticReview` |

```mermaid
flowchart TD
    A["confirmRoute"] -->|"continue"| B["Evaluate `to` expression"]
    B --> C{"nextStateId"}
    C -->|"manualReview"| D["manualReview"]
    C -->|"automaticReview"| E["automaticReview"]
```

Unlike static targets, the flow does not need a separate transition in the source state for each target. **The expression selects the target ID when the transition executes.**

### 3.1. Comparing Literals and Expressions

| Declaration | Meaning |
| --- | --- |
| `to="review"` | Uses the literal state ID `review` |
| `to="#{flowScope.nextStateId}"` | Evaluates the expression and uses its result as the state ID |
| `to="flowScope.nextStateId"` | Literal string; does not read the variable automatically |
| `to="#{flowScope.priority ? 'priorityReview' : 'standardReview'}"` | Selects one of two state IDs using a conditional expression |

Do not omit the `#{...}` delimiters and expect Web Flow to guess variable names. Expression syntax also depends on the configured expression parser; Spring EL is the default and is recommended in current documentation.

### 3.2. Common Expression Forms

```xml
<!-- Read a state ID previously computed and stored in flow scope. -->
<transition on="continue"
            to="#{flowScope.nextStateId}" />

<!-- Choose one of two state IDs via a conditional operator. -->
<transition on="continue"
            to="#{flowScope.priority ? 'priorityReview' : 'standardReview'}" />

<!-- Invoke a method that only computes the target from current context. -->
<transition on="continue"
            to="#{routingPolicy.targetFor(flowScope.caseType)}" />
```

Keep expressions short, readable, and deterministic. If data queries, multi-condition checks, or domain logic are required, prepare the outcome in a service/action beforehand and let `to` read the verified state ID.

## 4. Example: Routing a Case to Manual or Automatic Review

An application intake system has two processing paths:

- Cases requiring document inspection go to `manualReview`.
- Standard cases go to `automaticReview`.

Both target states are declared in the flow. Case type data is passed in at launch; a policy service maps the case type to a valid state ID.

### 4.1. Flow XML

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
          http://www.springframework.org/schema/webflow
          https://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <input name="caseType" required="true" />

    <on-start>
        <evaluate
            expression="routingPolicy.targetFor(caseType)"
            result="flowScope.nextStateId" />
    </on-start>

    <view-state id="confirmRoute"
                view="case/confirm-route">
        <transition on="continue"
                    to="#{flowScope.nextStateId}" />
        <transition on="cancel"
                    to="cancelled" />
    </view-state>

    <view-state id="automaticReview"
                view="case/automatic-review">
        <transition on="complete" to="completed" />
    </view-state>

    <view-state id="manualReview"
                view="case/manual-review">
        <transition on="complete" to="completed" />
    </view-state>

    <end-state id="completed" />
    <end-state id="cancelled" />
</flow>
```

This example assumes the application registers the `routingPolicy` bean, flow registry, view resolver, and required views. `targetFor(caseType)` must return only `automaticReview` or `manualReview` after applying valid policy rules.

### 4.2. Policy Service

```java
public class RoutingPolicy {

    public String targetFor(String caseType) {
        return switch (caseType) {
            case "STANDARD" -> "automaticReview";
            case "HIGH_RISK", "REQUIRES_DOCUMENT_CHECK" ->
                "manualReview";
            default -> throw new IllegalArgumentException(
                "Unsupported case type"
            );
        };
    }
}
```

This is an illustrative example. A production app must decide how to handle invalid inputs via validation or an explicit error branch. The service must never return an arbitrary state ID from a request; it must map input data onto an **allowed set of targets**.

### 4.3. Execution Flow

1. The flow receives the `caseType` input at launch.
2. `on-start` invokes `routingPolicy.targetFor(caseType)`.
3. The result is stored in `flowScope.nextStateId`.
4. The flow displays `confirmRoute`.
5. When the user submits the `continue` event, the expression in `to` is evaluated.
6. The execution moves to `manualReview` or `automaticReview`.

Computing the target in `on-start` means the policy is evaluated once for that run. If business logic requires recalculating when the user clicks Continue, use current data or a pure resolver method. Establish the exact **decision point** to avoid acting on stale values.

### 4.4. Direct Conditional Expressions

If the rule has only a single simple condition, you can write:

```xml
<transition on="continue"
            to="#{flowScope.caseType == 'HIGH_RISK' ? 'manualReview' : 'automaticReview'}" />
```

This expression routes every value other than `HIGH_RISK` to `automaticReview`. If inputs may contain unexpected values, writing it this way can mask data errors by falling into the default branch. For critical workflows, validate explicitly or use an allowlist-based classification service.

## 5. How Do Dynamic Targets Differ from `decision-state`?

Spring Web Flow provides `decision-state` to model `if/else` branching. It is usually the clearest choice when there is a finite number of branches:

```xml
<decision-state id="chooseReview">
    <if test="flowScope.caseType == 'HIGH_RISK'"
        then="manualReview"
        else="automaticReview" />
</decision-state>
```

When the flow enters `chooseReview`, the condition is evaluated; the `then` or `else` branch picks a static target state.

### 5.1. Comparing Three Routing Approaches

| Approach | Mechanism | Best Fit When |
| --- | --- | --- |
| Static-target transition | `<transition on="submit" to="review" />` | Path is known in advance |
| Dynamic-target transition | `to="#{flowScope.nextStateId}"` | Target ID is computed from runtime data |
| Decision-state | `<if test="..." then="..." else="..." />` | Conditional branching across finite targets |

### 5.2. When to Choose `decision-state`

If there are only two cases, a `decision-state` is usually easier to read than storing a state ID string and using an expression in `to`:

```xml
<decision-state id="checkAge">
    <if test="flowScope.age >= 18"
        then="adultReview"
        else="guardianReview" />
</decision-state>
```

### 5.3. When to Choose `action-state`

If classification logic lives in a Java service and returns a business outcome, you can use an `action-state` and map outcomes to static transitions:

```xml
<action-state id="classifyCase">
    <evaluate expression="caseClassifier.classify(flowScope.caseData)" />
    <transition on="manual" to="manualReview" />
    <transition on="automatic" to="automaticReview" />
    <transition on="invalid" to="invalidCase" />
</action-state>
```

When an action returns a string, Web Flow can map that value to an event ID. The `action-state`'s transitions then map the event to a static target. This works well when the flow should explicitly display every possible outcome.

### 5.4. When Are Dynamic Targets Truly Useful?

Dynamic targets shine when:

- Multiple runtime contexts need to choose a target using the same policy.
- The target ID is determined by configuration or validated data.
- An orchestration step needs to return a state ID from a valid set of states.
- Target calculation varies by context, while all target states remain declared in the flow.

Do not use dynamic targets merely to save a few lines of XML. When branches are fixed and meaningful, static transitions or `decision-state`s are easier to read and verify.

## 6. Expressions in the `to` Attribute and Expression Language

Spring Web Flow uses an Expression Language (EL) to access flow data and invoke methods.

### 6.1. Standard Expressions

Standard expressions are evaluated directly:

```xml
<evaluate expression="searchCriteria.nextPage()" />
```

They do not need `#{...}` delimiters inside the `expression` attribute. Do not add delimiters to a standard expression when the context does not expect them.

### 6.2. Template Expressions

Template expressions combine literal text with one or more standard expressions. Each expression block is enclosed in `#{...}`:

```xml
<view-state id="error"
            view="error-#{externalContext.locale}.xhtml" />
```

For dynamic targets, the `to` attribute can use an expression returning a state ID:

```xml
<transition on="continue"
            to="#{flowScope.nextStateId}" />
```

Spring EL is the default parser and is recommended in current Web Flow documentation. Applications may configure Unified EL; syntax and expression parsing differ when migrating between parsers. Check the project's `flow-builder-services` and expression parser before changing delimiters.

### 6.3. What Data Can Be Used in Expressions?

Expressions can reference variables and beans permitted by the flow expression context, such as:

- `flowScope.nextStateId`: target ID saved in flow scope.
- `flowScope.caseType`: the flow's case type.
- `routingPolicy.targetFor(...)`: bean method used to compute the target.
- `currentEvent.id`: the current event if routing policy needs to inspect the event.

Keep expressions concise and easy to test. If multiple data sources must be queried or domain logic executed, invoke a service/action at the appropriate point and store the result.

## 7. Dynamic Targets Do Not Create New States

**An expression only selects an existing state in the flow definition.** It does not create new states, load arbitrary flow XML files, or jump directly to a different flow definition.

Example:

```xml
<view-state id="manualReview" view="case/manual-review" />
<view-state id="automaticReview" view="case/automatic-review" />
```

An expression returning `manualReview` or `automaticReview` resolves to those two states. If it returns `paymentFlow` when the current flow has no state with ID `paymentFlow`, target resolution will fail.

### 7.1. State IDs Are Locally Scoped

A state ID is an identifier within its containing flow. Another flow having a state named `review` does not cause a target expression to switch into that other flow automatically.

If you need to call another flow definition, declare a `<subflow-state>` and pass input/output per the subflow contract:

```xml
<subflow-state id="payment" subflow="paymentFlow">
    <input name="orderId" value="flowScope.orderId" />
    <transition on="paid" to="completed" />
    <transition on="cancelled" to="review" />
</subflow-state>
```

Never use dynamic targets as a substitute for calling subflows.

### 7.2. Null, Empty, or Non-Existent Targets

A target expression must return a valid state ID. Edge cases that must be handled:

- Null or empty string values.
- Values outside the allowed target set.
- Case mismatches or typos.
- A renamed state where a service still returns the old name.
- Runtime data insufficient to determine a path.

Depending on the implementation, errors may surface during build/resolution or when the transition runs. Do not rely on a fixed HTTP status code; handle exceptions per configuration and show an appropriate message.

## 8. Security When Using Dynamic Targets

Target expressions are part of flow routing. If the target ID comes directly from a request, a user could try sending a value other than what the UI offered.

Risky example:

```xml
<!-- Never use client-supplied data directly as a state ID. -->
<transition on="continue"
            to="#{requestParameters.nextState}" />
```

If a client sends `nextState=adminApproval` and the flow has a state with that name, the request can attempt to route to it. The mere existence of a state does not prove the user is authorized to enter it.

### 8.1. Mapping Through an Allowlist

Instead of using raw request values:

```java
public String targetFor(String requestedType) {
    return switch (requestedType) {
        case "STANDARD" -> "automaticReview";
        case "HIGH_RISK" -> "manualReview";
        default -> throw new IllegalArgumentException(
            "Unsupported case type"
        );
    };
}
```

The service returns only predefined target IDs. For workflows with differing access levels, enforce authorization independently in services or flow security rules.

### 8.2. Target States Are Not an Authorization Mechanism

Routing a user to `manualReview` or `automaticReview` only describes navigation. It does not replace:

- User identity authentication.
- Role/permission checks for performing the action.
- Ownership checks on the case or order.
- Business precondition checks prior to database updates.

Events can be submitted directly via raw HTTP requests; users do not have to click UI buttons. Every sensitive action must verify permissions on the server side.

### 8.3. Avoid Side Effects in Target Expressions

Never call methods that create orders, submit payments, send emails, or update records inside a target expression. Routing logic should be deterministic and side-effect-free.

Use expressions to **read or compute the target**. Execute side effects inside actions/services placed on intentional states or transitions, with proper transactions and idempotency.

## 9. Common Errors with Dynamic Target States

| Symptom | Possible Cause | How to Fix |
| --- | --- | --- |
| Flow does not recognize variable in `to` | Written like a literal without delimiters | Use template expression syntax matching the parser |
| Target not found | Expression returns an ID not present in the flow | Check state IDs and runtime values |
| Takes default branch by mistake | Condition does not cover invalid input | Validate input; do not let unknown values fall into default |
| Errors after changing expression parser | Syntax differences between Spring EL and Unified EL | Inspect parser and delimiters |
| Target holds an outdated value | Target computed too early or not refreshed on context change | Clarify decision point and recompute when needed |
| Step-skipping navigation | Client can control the target ID | Map through an allowlist and enforce authorization |
| Hard-to-read expression | Too many conditions/method calls stuffed into `to` | Move logic to a service/action or `decision-state` |
| Attempting to call another flow via `to` | Confusing state ID with flow ID | Use `subflow-state` |
| Service called multiple times | Target expression has side effects | Keep expressions pure; move side effects to actions |
| Fails only at runtime | Target value is only known at runtime | Write tests for every branch and invalid targets |

### 9.1. Debugging Workflow

When a transition does not reach the expected state:

1. Confirm the request sends the right event ID.
2. Confirm the transition is declared on the current state.
3. Check whether `to` is a literal or an expression.
4. Observe the evaluated expression value without logging sensitive data.
5. Compare the target ID against states in the current flow.
6. Check the expression parser and delimiter syntax.
7. If the target comes from a service, verify the allowlist and invalid-input handling.
8. Confirm domain actions run only on the intended state/transition.

Distinguish among **unmatched event**, **failed expression evaluation**, **non-existent target**, and **service business rejection**. Each has different causes and remedies.

## 10. Testing Static and Dynamic Targets

Flow tests should verify **the current state after an event**, not just that an HTTP request returned status 200.

### 10.1. Test Matrix

| Test Case | Configuration / Input | Expected Result |
| --- | --- | --- |
| Static target | `on="submit" to="review"` | `submit` event moves to `review` |
| Dynamic target manual branch | `nextStateId=manualReview` | `continue` event moves to `manualReview` |
| Dynamic target automatic branch | `nextStateId=automaticReview` | `continue` event moves to `automaticReview` |
| Conditional target expression | `caseType` is `HIGH_RISK` | Selects `manualReview` |
| Unsupported input | `caseType` outside allowlist | Rejected or enters explicit error branch |
| Empty target | `nextStateId` null/empty | Does not navigate to wrong state; error handled |
| Non-existent target | `nextStateId` is an undeclared ID | Catches target resolution failure |
| Wrong event | Send an undeclared event | Does not traverse unintended transitions |
| Insufficient permissions | User lacks permission for the case | Blocked even if target ID is valid |
| Service failure | Classification service throws exception | Handled per exception policy |
| Another flow has same-named state | Target ID exists in another flow but not the current one | Does not jump to that other flow |

### 10.2. Test Pseudocode

```text
startFlow("caseRouting", input = { caseType: "HIGH_RISK" })
assertCurrentState("confirmRoute")

signalEvent("continue")
assertCurrentState("manualReview")

startFlow("caseRouting", input = { caseType: "STANDARD" })
signalEvent("continue")
assertCurrentState("automaticReview")
```

This is pseudocode illustrating the test idea, not runnable API code. Use the test support for your project's Spring Web Flow version, register dependent beans, and verify the actual state after each event.

### 10.3. Testing Static Targets

For static flows, tests should verify:

- The event matches the intended transition.
- The destination state matches what is declared.
- Other events do not accidentally trigger the same transition.
- Actions inside the transition run only when that event is sent.

### 10.4. Testing Dynamic Targets

For target expressions, additionally verify:

- Each valid runtime value returns the right state ID.
- Invalid values cannot select states outside the allowlist.
- Null/empty/unknown targets are handled cleanly.
- Data changes prior to the transition take effect according to policy.
- No side effects are triggered merely by evaluating the expression.

If a flow has many target states, test each branch independently to catch typos in one branch while another passes.

## 11. Hands-On Exercises

### Exercise 1 — Reading a Static Transition

Given:

```xml
<view-state id="enterDetails">
    <transition on="submit" to="review" />
</view-state>
```

**Question:** Which is the event, and which is the target?

**Answer:** `submit` is the event ID; `review` is the static target state ID.

### Exercise 2 — Switching to a Dynamic Target

A flow has two states: `manualReview` and `automaticReview`. The variable `flowScope.nextStateId` holds one of those two IDs. Declare the transition:

```xml
<transition on="continue"
            to="#{flowScope.nextStateId}" />
```

**Explanation:** The expression is evaluated when the transition runs, and its result is used as the target state ID.

### Exercise 3 — Choosing `decision-state` vs. Target Expression

A flow has only two branches based on `age >= 18`.

**Suggestion:** Use a `decision-state` to make the two static targets explicit:

```xml
<decision-state id="checkAge">
    <if test="flowScope.age >= 18"
        then="adultReview"
        else="guardianReview" />
</decision-state>
```

This is easier to read when there is one condition and two known destinations.

### Exercise 4 — Spotting a Routing Vulnerability

A flow uses:

```xml
<transition on="continue"
            to="#{requestParameters.nextState}" />
```

**Question:** Why is this design risky?

**Answer:** Clients can supply arbitrary target values. If the flow contains sensitive states, navigation can bypass intended checks. Validate inputs and map through an allowlist in a service; enforce permissions in actions/services before allowing operations.

### Exercise 5 — Handling an Invalid Target

A service can return `manualReview`, `automaticReview`, or null. Propose how to handle null.

**Suggestion:** Never let null become a target. Check the result in the service/action prior to the transition, route to an explicit error state, or throw a business exception handled per policy. Add a test for the null case.

### Exercise 6 — Choosing `action-state` vs. Dynamic Target

A classification method returns `manual`, `automatic`, or `rejected`. The flow has three corresponding target states.

**Suggestion:** An `action-state` with three static transitions is usually clearest:

```xml
<action-state id="classify">
    <evaluate expression="caseClassifier.classify(flowScope.caseData)" />
    <transition on="manual" to="manualReview" />
    <transition on="automatic" to="automaticReview" />
    <transition on="rejected" to="rejected" />
</action-state>
```

## 12. Key Takeaways

- `on` chooses the **triggering event**; `to` chooses the **target state**.
- A static target is a literal state ID, such as `to="review"`.
- A dynamic target uses an expression to return a state ID at runtime, such as `to="#{flowScope.nextStateId}"` with default Spring EL.
- Expressions only select states declared in the **current flow**; they do not create new states or replace `subflow-state`.
- For finite branching, `decision-state` or `action-state` with static-target transitions is usually easier to read and test.
- Target expressions should be concise, deterministic, and side-effect-free. Complex business logic belongs in services/actions.
- Never take raw target IDs from requests. Map via an allowlist, verify the target exists, and enforce authorization independently.
- Test valid targets, null/unknown targets, wrong events, service failures, and access permissions.

## References

- Spring Web Flow 3.0 Reference Guide — Expression Language, Standard Expressions, and Template Expressions: https://docs.spring.io/spring-webflow/docs/3.0.x/reference/
- Spring Web Flow 3.0.1 API — TransitionDefinition.getTargetStateId(): https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/webflow/definition/TransitionDefinition.html
- Spring Web Flow 3.0.1 API — DefaultTargetStateResolver: https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/webflow/engine/support/DefaultTargetStateResolver.html
- Spring Web Flow 3.0.1 API — TargetStateResolver: https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/webflow/engine/TargetStateResolver.html
