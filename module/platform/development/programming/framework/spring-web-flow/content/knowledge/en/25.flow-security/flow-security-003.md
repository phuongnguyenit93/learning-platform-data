# The `secured` Element on Flows, States, and Transitions in Spring Web Flow

A multi-step web process often involves multiple permission levels. An authenticated user might be able to open a record, staff members can view processing details, and only an approver is allowed to click **Approve**. If the UI merely hides the Approve button, a client can still manually send an HTTP request containing the `approve` event. If only the flow URL is protected, the same URL often serves multiple states and transitions, making fine-grained authorization unclear.

Spring Web Flow supports declaring **`<secured>`** directly inside the flow definition to express access requirements at three levels: **entire flow**, **a state**, and **a transition**. When integrated properly with Spring Security, these rules are evaluated during the flow execution lifecycle. This lesson belongs to the **Flow Security** chapter of the `SPRING_WEB_FLOW` module, aiming to apply authorization mechanisms to journeys using states, events, transitions, and subflows while protecting business operations at the service layer.

After this lesson, you will be able to:

- Explain the meaning of `attributes` and `match="all"/"any"` on `<secured>`.
- Place security rules at the flow, state, and transition levels, knowing when each level takes effect.
- Understand the role of `SecurityFlowExecutionListener` and its relationship with Spring Security.
- Analyze effective permissions when multiple `<secured>` layers exist and when a user's roles change mid-execution.
- Distinguish flow role checks from **specific object** access control, CSRF, and form binding restrictions.
- Design access-denied handling paths, test forged-event requests, and protect subflows.

## 1. Why Protecting Only One URL Is Not Enough

Suppose the application has an `orderApproval` flow with these states:

- `review`: view the order summary.
- `editNote`: add processing notes.
- `approve`: perform the approval decision.
- `done`: end the flow.

The path `/orderApproval?orderId=42` starts the flow; subsequent requests typically continue the same execution via a URL containing an execution key. The **View**, **Edit Note**, and **Approve** actions may all go through the same HTTP entry point. Therefore, a rule inspecting only the URL at the security filter layer may not accurately express permissions for the **current state or transition**.

```mermaid
flowchart TD
    A["HTTP to orderApproval URL"] --> B["Spring Security filter chain"]
    B --> C["FlowExecutor launches or resumes execution"]
    C --> D["SecurityFlowExecutionListener"]
    D --> E{"<secured> rule at execution point"}
    E -->|Allowed| F["Enter state / run transition"]
    E -->|Denied| G["Access denied / security error handling"]
    F --> H["Service checks permissions on specific orderId"]
    H --> I["Access or modify data"]
```

The diagram depicts layer responsibilities. Spring Security manages authentication and the security context; Web Flow identifies **which flow/state is being entered or which transition is executing**; the service verifies permissions against the **actual order**, business status, and data at operation time.

**The `<secured>` element does not activate itself merely by being written in XML.** You must configure the appropriate security listener and ensure requests pass through Spring Security authentication components.

## 2. Basic Syntax of `<secured>`

A simple security rule:

```xml
<secured attributes="ROLE_USER" />
```

To accept either of two roles:

```xml
<secured attributes="ROLE_EDITOR,ROLE_ADMIN" match="any" />
```

To require both attributes simultaneously:

```xml
<secured attributes="ROLE_STAFF,ROLE_APPROVER" match="all" />
```

| Attribute | Meaning | Example |
| --- | --- | --- |
| `attributes` | Comma-separated list of security attributes used as access requirements; in default configurations, usually role names | `ROLE_STAFF,ROLE_ADMIN` |
| `match="all"` | Must satisfy **all** attributes in the list | Has both `ROLE_STAFF` and `ROLE_APPROVER` |
| `match="any"` | Needs to satisfy **at least one** attribute in the list | Has either `ROLE_EDITOR` or `ROLE_ADMIN` |

In standard Spring Web Flow 2.x usage, **`match` defaults to `all`**. Explicitly declare `match="any"` when OR semantics are intended; with multiple roles, forgetting this attribute can cause users holding one valid role to still be rejected.

`ROLE_USER` or `ROLE_ADMIN` are only illustrative authorities. Actual authority determination, role prefix conventions, and authentication methods depend on your application's Spring Security configuration. Do not treat `attributes` as arbitrary SpEL expressions unless the corresponding evaluation mechanism is configured in your framework version.

### Distinguishing `match` Across Multiple Protection Levels

`match="any"` only affects **the attributes of that specific `<secured>` element**. It does not mean a state/transition rule overrides a flow-level rule.

For example, suppose the flow requires `ROLE_USER`, a state requires `ROLE_EDITOR`, and a transition requires `ROLE_APPROVER`. To execute a transition passing through those points, the user must satisfy the requirements checked at **each respective level**. A `match="any"` on a transition does not disable the flow-level requirement.

## 3. Protecting the Entire Flow

Place `<secured>` directly inside the flow definition when every access to the journey must meet a common requirement:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="http://www.springframework.org/schema/webflow
                          http://www.springframework.org/schema/webflow/spring-webflow-2.0.xsd">

    <secured attributes="ROLE_EMPLOYEE" />

    <input name="orderId" type="java.lang.Long" required="true" />

    <on-start>
        <evaluate expression="orderService.requireReadableOrder(orderId)"
                  result="flowScope.order" />
    </on-start>

    <view-state id="review" view="orders/review">
        <transition on="cancel" to="cancelled" />
    </view-state>

    <end-state id="cancelled" view="orders/cancelled" />
</flow>
```

In this example, someone **not satisfying `ROLE_EMPLOYEE`** is not allowed to start the flow according to the declared rule enforced by the listener. `orderId` data must still be checked in the service: two employees both holding `ROLE_EMPLOYEE` do not automatically have permission to view every order.

**When suitable:** the entire journey is reserved for users granted a specific role: internal tools, case-processing workflows, staff dashboards, or admin wizards.

**Limitations:** a flow-level rule cannot express per-step permissions if some states are restricted to approvers; `<secured>` must be added at the state/transition level. Moreover, having opened a flow does not guarantee the user retains those permissions forever or that the data remains within authorized scope.

## 4. Protecting a State

A sensitive state can require its own role. For example, staff can view orders, but only supervisors can open the `auditDetails` screen:

```xml
<view-state id="auditDetails" view="orders/audit">
    <secured attributes="ROLE_SUPERVISOR,ROLE_ADMIN" match="any" />

    <on-entry>
        <evaluate expression="auditService.loadVisibleHistory(orderId)"
                  result="viewScope.history" />
    </on-entry>

    <transition on="back" to="review" />
</view-state>
```

When Web Flow prepares to **enter** `auditDetails`, the security listener evaluates the state's rule. Unauthorized users should not enter the state to view sensitive data. `auditService.loadVisibleHistory` must still verify the record and each history item against the caller's permissions.

Distinguish between:

- **State check:** protects entry into a particular step.
- **View check:** hiding or showing buttons/HTML fragments by role only improves UX; clients can craft requests directly.
- **Service check:** protects data and operations regardless of which flow the request originated from.

If a state has multiple incoming paths (from `review`, `search`, or a subflow), placing the rule **directly on the state** expresses the common access requirement for all paths entering that state.

### Can `<secured>` Be Used on Non-`view-state` States?

The goal of state protection is controlling flow entry into that step. Depending on the state type and Web Flow schema/version, check where `<secured>` is permitted in your definition. The typical pattern is protecting `view-state` for sensitive screens and protecting `transition` leading to operations with business effects. For auto-executing `action-state`s, be especially sure to verify permissions in the service so you do not depend solely on how a state hook is wired.

## 5. Protecting Transitions: Blocking Sensitive Events

This is a critical level when a single screen offers multiple actions. A user may **view** an order without necessarily being allowed to **approve** it.

```xml
<view-state id="review" view="orders/review">
    <transition on="back" to="search" />

    <transition on="approve" to="performApproval">
        <secured attributes="ROLE_APPROVER,ROLE_ADMIN" match="any" />
    </transition>

    <transition on="reject" to="performRejection">
        <secured attributes="ROLE_APPROVER,ROLE_ADMIN" match="any" />
    </transition>
</view-state>
```

If the client sends `_eventId=approve`, Web Flow should execute the sensitive transition only when the corresponding security conditions are satisfied. Hiding the Approve button in the UI does not replace this rule.

### How Does Transition Authorization Differ from State Authorization?

| Level | Controls | Example |
| --- | --- | --- |
| Flow | Who can start/participate in the journey | Only employees can open the order approval flow |
| State | Who can enter a specific screen/step | Only supervisors can view audit history |
| Transition | Who can trigger a specific transition or action | Only approvers can fire the `approve` event |

A transition may contain actions or lead to an `action-state` that runs a service. Checking at the transition blocks forbidden actions along the state machine path, yet checks are still required at the **business execution target**.

Example approval service:

```java
@Service
public class ApprovalService {

    // Depends on the project's Spring Security method security configuration.
    @PreAuthorize("hasAnyAuthority('ROLE_APPROVER', 'ROLE_ADMIN')")
    @Transactional
    public String approve(Long orderId) {
        Order order = requireOrderApproverAccess(orderId);
        requireStillAwaitingApproval(order);
        order.approve();
        return "success";
    }

    private Order requireOrderApproverAccess(Long orderId) {
        // Implementation: load order and check permission on this exact orderId.
        throw new UnsupportedOperationException("Application-specific");
    }

    private void requireStillAwaitingApproval(Order order) {
        // Implementation: check current status, version, and business rules.
        throw new UnsupportedOperationException("Application-specific");
    }
}
```

This is a **sketch**, not a ready-to-run class: `Order` and the private methods must be implemented by the application. For Spring Security generations using `@PreAuthorize`, enable **method security** accordingly (`@EnableMethodSecurity` in newer generations or compatible config in older ones). `@Transactional` requires an appropriate transaction manager and must go through an actual proxy/interceptor mechanism.

In particular, roles are coarse-grained checks; the service must also verify **the exact order**, assignment permissions, pending-approval status, data version, and business limits. A `ROLE_APPROVER` should not automatically approve every order just because the role name matches.

## 6. Combining Protection at All Three Levels in One Flow

The following example combines general rules and per-action rules:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="http://www.springframework.org/schema/webflow
                          http://www.springframework.org/schema/webflow/spring-webflow-2.0.xsd">

    <!-- Who can start the journey -->
    <secured attributes="ROLE_EMPLOYEE" />
    <input name="orderId" type="java.lang.Long" required="true" />

    <on-start>
        <evaluate expression="orderService.loadAccessibleOrder(orderId)"
                  result="flowScope.order" />
    </on-start>

    <view-state id="review" view="orders/review">
        <transition on="showAudit" to="auditDetails" />

        <transition on="approve" to="approveAction">
            <secured attributes="ROLE_APPROVER,ROLE_ADMIN" match="any" />
        </transition>

        <transition on="cancel" to="cancelled" />
    </view-state>

    <view-state id="auditDetails" view="orders/audit">
        <secured attributes="ROLE_SUPERVISOR,ROLE_ADMIN" match="any" />
        <transition on="back" to="review" />
    </view-state>

    <action-state id="approveAction">
        <evaluate expression="approvalService.approve(orderId)" />
        <transition on="success" to="approved" />
    </action-state>

    <end-state id="approved" view="orders/approved" />
    <end-state id="cancelled" view="orders/cancelled" />
</flow>
```

In this example, `orderService` and `approvalService` are application-implemented beans. The `approve` method is written to **illustrate outcomes**: the real service/action needs to return an appropriate value to produce the `success` event and have a proper exception/transaction handling strategy. Views, authentication, and POST/CSRF protection must be configured in the application.

### Illustrative Permission Matrix

Assume the flow requires `ROLE_EMPLOYEE` and users hold the following authorities:

| User Authority | Open `orderApproval` Flow | Enter `auditDetails` | Trigger `approve` |
| --- | --- | --- | --- |
| Unauthenticated | No | No | No |
| `ROLE_EMPLOYEE` | Yes | No | No |
| `ROLE_EMPLOYEE, ROLE_APPROVER` | Yes | No | Yes, if service also permits |
| `ROLE_EMPLOYEE, ROLE_SUPERVISOR` | Yes | Yes | No |
| `ROLE_EMPLOYEE, ROLE_ADMIN` | Yes | Yes | Yes, if service also permits |
| `ROLE_ADMIN` only | No per current flow rule | Cannot reach state from this flow | Cannot execute transition in this flow |

The last row highlights an often-overlooked point: **`ROLE_ADMIN` does not automatically pass every `<secured attributes="ROLE_EMPLOYEE">`**. If the system intends for admins to enter the flow, state it explicitly:

```xml
<secured attributes="ROLE_EMPLOYEE,ROLE_ADMIN" match="any" />
```

Role policies should not depend on readers "implicitly assuming admin has all permissions"; that only holds if your application's authority hierarchy/mapping configuration genuinely grants the corresponding authorities.

## 7. Configuring `SecurityFlowExecutionListener` to Enforce Protection

Declaring `<secured>` in XML is the **policy**. The component that enforces policy checks in Web Flow is `SecurityFlowExecutionListener`, integrating with Spring Security's authentication context. In Spring Web Flow 2.x XML configuration, a common registration pattern is:

```xml
<!-- The webflow namespace is declared in the corresponding Spring config file -->
<webflow:flow-executor id="flowExecutor">
    <webflow:flow-execution-listeners>
        <webflow:listener ref="securityFlowExecutionListener" />
    </webflow:flow-execution-listeners>
</webflow:flow-executor>

<bean id="securityFlowExecutionListener"
      class="org.springframework.webflow.security.SecurityFlowExecutionListener" />
```

The snippet above is an **illustrative configuration excerpt**. A complete configuration also needs `webflow` namespaces/schemas, a flow registry, Spring MVC handler mapping/adapter, and compatible Spring Security components. Class names, XML namespaces, dependency versions, and listener registration syntax must be verified against the exact Spring Web Flow version used by your application.

Conceptual execution flow:

1. The Spring Security filter chain processes the request, authenticates the user when credentials are present, and sets up `SecurityContext` for the current call thread.
2. Spring MVC routes the request to Web Flow via URL/handler mapping.
3. Web Flow launches or resumes the execution; the listener receives lifecycle callbacks related to flows, states, and transitions.
4. The listener compares declared security attributes against the principal's current authorities.
5. If not satisfied, access is denied; the application/Spring Security handles the exception according to the actual security configuration.

**If the listener is not registered or the security context is not properly populated, do not assume `<secured>` is protecting the flow.** You must write tests confirming that users lacking roles are genuinely blocked at all three levels.

### Where Else Should Protection Be Added Beyond `<secured>`?

| Layer | Purpose |
| --- | --- |
| HTTP security filter | Protects incoming requests, authentication, CSRF, session policy |
| Web Flow `<secured>` | Expresses rules by flow/state/transition |
| Spring Security method security | Blocks unauthorized service calls, including outside Web Flow |
| Service resource checks | Permissions on exact `orderId`, tenant, status, and version |
| Binder/validation | Restricts client-accepted fields and validates form data |

These layers work together; role checks are only one part of business safety.

## 8. Access Denial and Flow Recovery

When a user fails a `<secured>` rule, Web Flow may raise a security/access-denied error during its lifecycle. The final HTTP outcome depends on Spring Security, filter ordering, and exception-handling configuration; **do not assume every error automatically becomes HTTP 403 or a login page** across all integration setups.

Common desired behaviors:

| Scenario | Handling Approach |
| --- | --- |
| Unauthenticated user opens staff flow | Redirect to login per app authentication policy or return appropriate error |
| Authenticated but missing flow-level role | Deny launch; create no business data |
| Missing role when entering sensitive state | Do not display sensitive content; inform user of insufficient permissions |
| Missing role for `approve` event | Do not invoke approval service; retain or terminate execution per security policy |
| Role revoked while execution is open | Re-check permissions on next operation and in service; do not trust old UI state |
| Stale execution key or expired session | Handle execution recovery error; provide a restart path |

Do not blindly add `<transition on="error" ...>` assuming `AccessDeniedException` will be converted into an `error` event. Error handling must be designed according to the mechanisms of the Web Flow/Spring MVC/Spring Security versions in use.

**Data preservation and security on denial:** avoid exposing stack traces, unauthorized order details, or sensitive data in error messages. A request that fails authorization must not perform write operations. If transactions are active, services must adhere to rollback/exception strategies for business and authorization errors.

### What If the User Has Permission at Launch but Loses It Mid-Flow?

A flow execution can span multiple HTTP requests. A user may open the `review` page, and then an administrator revokes `ROLE_APPROVER` before the user clicks `approve`. The client still renders the old button, yet the next request must be checked against the authorities supplied by the application at processing time. Session/security context configuration can affect authority freshness; the service should never rely on a previously rendered UI to make authorization decisions.

For strict security requirements, implement an authority refresh strategy and re-check assignments/rules from the data source and permissions at the commit step, especially for approving, canceling orders, or altering monetary values.

## 9. How Do Subflows, Inputs, and Form Data Relate?

A large flow can invoke a subflow for verification, method selection, or approval. When a parent flow calls a subflow, the subflow has its own definition and states:

```xml
<!-- Placed in parent flow -->
<subflow-state id="extraCheck" subflow="additionalReview">
    <input name="orderId" value="flowScope.orderId" />
    <transition on="checked" to="review" />
</subflow-state>
```

```xml
<!-- Placed in additionalReview flow -->
<secured attributes="ROLE_REVIEWER" />
<input name="orderId" type="java.lang.Long" required="true" />
```

These are **excerpts from two different flows**; do not merge them into a single XML file. When the subflow starts, the subflow's security rules must be evaluated within its lifecycle; having previously opened the parent flow does not automatically grant access to all subflows. Similarly, receiving `orderId` only identifies the object context; it **does not prove** the user is permitted to view/edit that object.

In a multi-step form, `<secured>` protects **access paths**, while `<binder>` in `view-state` decides which fields get bound. A user with `ROLE_EDITOR` is not thereby allowed to submit `approved=true`, `ownerId=...`, or `totalPrice=...` if those fields are outside their edit rights. Use form DTOs, binder allowlists, validation, and service-level authorization.

## 10. Common Mistakes

| Mistake | Why It Is Dangerous | Fix |
| --- | --- | --- |
| Only hiding the **Approve** button in HTML | Client can manually fire `_eventId=approve` | Protect both transition and service |
| Writing `<secured>` but forgetting the listener | Rules may never be enforced | Register `SecurityFlowExecutionListener`, test denial |
| Writing `attributes="ROLE_A,ROLE_B"` thinking it means OR | `match` defaults to `all` | Use `match="any"` if either role suffices |
| Assuming admin always bypasses rules at all levels | Role rules do not infer hierarchy automatically | Explicitly state desired roles/hierarchy |
| Assuming flow-level security permits every action | States and transitions can have different permissions | Add rules at the right levels plus service checks |
| Relying only on roles when updating resources | Users with the same role may not own the order | Check object-level authorization in service |
| Using `orderId` from request without verification | IDOR: accessing objects not owned by the user | Load object with authorization and use trusted context |
| No CSRF protection on POST | Requests can be forged from external sites | Enable CSRF per Spring Security/config |
| Binding rich entities directly from forms | Over-posting/mass assignment | DTO + `<binder>` allowlist + service updating allowed fields |
| Treating execution key as proof of permission | Key may be stale, shared, or invalid | Check authentication/authorization on the server |
| Not re-checking permissions after idle time | Roles or assignments may have changed | Re-check on subsequent requests and before commit |

## 11. Testing Flow, State, and Transition Protection

Tests must prove that **denial actually happens** on the server. Checking that a button is hidden in the UI is insufficient.

| Test Case | Input/Permissions | Expected Result |
| --- | --- | --- |
| Unauthenticated | Open `orderApproval` flow | Blocked per login/denied policy; order not read |
| Missing flow-level role | User lacks `ROLE_EMPLOYEE` | Cannot enter flow validly |
| Valid flow-level role | Has `ROLE_EMPLOYEE` | Can enter `review` if `orderId` is permitted |
| Insufficient state role | Only `ROLE_EMPLOYEE`, fires `showAudit` | `auditDetails` is not displayed |
| State role with `any` | Has `ROLE_EMPLOYEE,ROLE_ADMIN` | Can view audit if service validates order |
| Missing transition role | User with only `ROLE_EMPLOYEE` sends `_eventId=approve` | Approval action does not run; database unchanged |
| Transition role with `any` | Has `ROLE_EMPLOYEE,ROLE_APPROVER` | Passes transition check; service decides order permission |
| Missing general role despite action role | Only `ROLE_APPROVER`, no `ROLE_EMPLOYEE` | Cannot bypass flow-level rule |
| Has role but does not own order | Valid role, `orderId` in another scope | Service denies access/update |
| Role revoked mid-flow | Authorized at launch, then role revoked | Next sensitive request cannot execute unauthorized action |
| Injecting unauthorized fields | POST `approved=true` or `role=ADMIN` | Binder/service does not modify disallowed properties |
| Sending invalid CSRF token | POST from forged client | Rejected by Spring Security |
| Same execution in two tabs | Submit event from tab with stale state/role | Re-checks permissions, handles snapshot safely |
| Protected subflow | Parent flow calls `additionalReview` | Subflow-level rules are also enforced |

### How to Test Across Layers

1. **Flow tests:** launch the flow, fire events, verify states and transition paths are designed properly.
2. **Spring Security + Web Flow integration tests:** run with principals having/lacking authorities; prove the listener enforces rules on flows/states/transitions and returns security errors matching real config.
3. **Service tests:** call methods directly with unauthorized callers, even bypassing Web Flow; ensure data is not modified.
4. **HTTP tests:** manually submit `_eventId=approve`, swap `orderId`, try old keys and invalid CSRF; verify status/redirect and that responses leak no data.
5. **Database verification:** verify a denied event does not produce a successful write transaction or alter order status.

If tests only mock the listener or only assert `<secured>` attributes exist in XML, that **does not prove** the policy is integrated at runtime. In particular, mocking out the entire service is insufficient to verify object-level authorization.

## 12. Hands-On Exercise: Leave Request Approval Process

Build a `leaveApproval` flow with states `requestSummary`, `managerNotes`, `auditHistory`, `approveAction`, `rejected`, and `approved`:

1. Place flow-level `<secured>` so only authenticated employees with an allowed role can open the journey.
2. Allow `requestSummary` to display for `ROLE_EMPLOYEE`, while `auditHistory` requires `ROLE_HR` or `ROLE_ADMIN` using `match="any"`.
3. Only `ROLE_MANAGER` or `ROLE_ADMIN` can trigger the `approve`/`reject` transitions.
4. Configure `SecurityFlowExecutionListener` in the flow executor and verify the security filter chain is active.
5. The notes form binds only `comment` and `reason`, rejecting `ownerId`, `approved`, or `status` from the client.
6. In the service, verify the approver has authority over the exact leave request, its status is still pending, and self-approval is blocked if forbidden by business rules.
7. Manually send an HTTP request with `_eventId=approve` while lacking the role; prove no record is approved.
8. Test revoking the role after the user opened the form, using two tabs on the same execution, and checking a subflow with its own role.

**Self-assessment questions:**

- Does `<secured attributes="ROLE_MANAGER,ROLE_ADMIN" />` mean OR or AND under the default `match` value?
- Why does `match="any"` on a transition not automatically bypass a `<secured>` at the flow level?
- Without registering `SecurityFlowExecutionListener`, is having `<secured>` in XML enough to guarantee access blocking?
- What is the difference between protecting the `auditHistory` state and protecting the `approve` transition?
- Can someone with `ROLE_APPROVER` approve **any** order if the service does not check `orderId`?
- Why do hiding the Approve button, using execution keys, and enabling CSRF still not replace business checks in the service?

## Takeaway

`<secured>` expresses access requirements **at the flow, state, and transition levels** in Spring Web Flow. The `attributes` attribute declares security attributes; `match="all"` requires all of them and `match="any"` requires at least one. For rules to be enforced, the application must integrate `SecurityFlowExecutionListener` with Spring Security and verify it with real tests. Rules across multiple levels work together to guard the journey; neither holding a role nor holding an execution key is sufficient permission for specific data. The service layer must still verify object ownership, access rights, status, and transactions, while forms need binder/validation restrictions and POST requests need CSRF protection.
