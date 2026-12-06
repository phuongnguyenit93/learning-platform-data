# Distinguishing Isolated flowScope from Shared conversationScope

A Spring Web Flow journey may consist of a parent flow and several child flows. Each flow needs to hold its own data for the work it manages, while occasionally sharing some context across flows in the same journey. Spring Web Flow provides two key scopes for these two needs: **flow scope** and **conversation scope**.

`flowScope` belongs to a single flow execution. Parent and child flows have separate flow scopes, so a child's draft or internal state does not automatically become a variable in the parent. `conversationScope` is shared among flow executions belonging to the same conversation, typically consisting of the root flow and any subflows invoked within it. As a result, parent and child can read a shared context while maintaining separate models and state.

This lesson belongs to the **Subflows and Reuse** chapter of the **SPRING_WEB_FLOW** module. It connects state, event, transition, and subflow organization with form binding, validation, scope management, sessions, Spring MVC, testing, and flow execution recovery. The goal is to choose the right storage location for data, keep boundaries between flows clear, and avoid unintended state sharing.

After this lesson, you will be able to:

1. Explain the lifecycles of `flowScope` and `conversationScope`.
2. Distinguish the parent's flow scope from the child's flow scope.
3. Identify which data belongs exclusively to one flow and which needs to be shared across a conversation.
4. Initialize and access shared context using `conversationScope`.
5. Use subflow inputs/outputs for data crossing the parent/child boundary explicitly.
6. Avoid naming collisions, shared mutable objects, and implicit coupling between flows.
7. Test visibility scope, lifecycle, isolation between two conversations, and behavior when execution/session expires.

## 1. Two Questions for Choosing a Scope

When a value is created in a flow, ask:

- **Who owns this value?** Only the current flow, or multiple flows in the same journey?
- **How long must the value live?** Until the state ends, until the current flow ends, or until the entire conversation ends?

Consider checkout calling three subflows: address selection, shipping method selection, and payment.

| Data | Appropriate Owner | Reason |
| --- | --- | --- |
| `addressDraft` being edited in the address child | Address child's `flowScope` | Only this child manages the address form and validation |
| `paymentDraft` being edited in the payment child | Payment child's `flowScope` | State specific to the payment step |
| `shippingQuote` being calculated in the shipping child | Shipping child's `flowScope` | Only the shipping child needs this model and temporary quote |
| `orderDraft` managed by checkout | Parent's `flowScope` | Parent owns the overall order being assembled |
| `orderId` or `workflowId` shared across multiple subflows | Can be placed in `conversationScope` | Children in the same journey need to reference the same context |
| Locale or currency consistent across checkout | Can be placed in `conversationScope` | Multiple children need the same value |
| Payment result returned to parent | Child output, then parent saves into `flowScope` | Data crossing a specific flow boundary |
| Confirmed order | Database | Must persist independently of flow execution and session |

Do not choose a scope merely because a variable "needs to live long." Start from ownership and the data's usage boundary.

## 2. Lifecycle of `flowScope`

`flowScope` is the data scope of a single flow execution. Within that execution, data can be used across multiple states and requests until that flow terminates.

Registration flow example:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      start-state="enterDetails">

    <var name="registrationDraft"
         class="com.example.registration.RegistrationDraft"/>

    <view-state id="enterDetails"
                view="registration/details"
                model="registrationDraft">
        <transition on="next" to="review"/>
    </view-state>

    <view-state id="review" view="registration/review">
        <transition on="edit" to="enterDetails"/>
        <transition on="confirm" to="completed"/>
    </view-state>

    <end-state id="completed"/>
</flow>
```

Variables declared at the flow level using `<var>` are placed in flow scope. `registrationDraft` persists as the user moves from `enterDetails` to `review`, goes back to edit, and confirms. When the flow execution ends, that execution's flow scope ends with it.

### Parent Flow and Child Flow Have Separate Flow Scopes

Suppose the parent declares:

```xml
<var name="orderDraft"
     class="com.example.checkout.OrderDraft"/>
```

And the child declares:

```xml
<var name="paymentDraft"
     class="com.example.payment.PaymentDraft"/>
```

These two variables belong to two distinct flow executions. The child cannot automatically access the parent's `flowScope.orderDraft`, and the parent cannot automatically read the child's `flowScope.paymentDraft`.

Even if both flows declare a variable named `draft`, each flow scope still belongs to its own execution. Having the same name does not make them the same object.

### Parent Retains Its Flow Scope While Child Runs

When the parent enters a `subflow-state`, the parent waits for the child's result. The parent's flow scope still belongs to the parent execution; the child has its own flow scope while active. When the child ends, the parent resumes to handle the outcome. Any data the child needs to return must be published via outputs or an explicitly designed sharing mechanism.

## 3. Lifecycle of `conversationScope`

`conversationScope` is the scope shared among flow executions belonging to the same conversation.

A conversation typically begins when a root flow is launched. When the root flow invokes a subflow, the child participates in the same conversation and can read/write that conversation scope. When the child finishes, the conversation continues because the parent is still running. Conversation scope ends when the root conversation terminates per Web Flow's lifecycle.

```mermaid
flowchart TD
    A["Launch root flow checkout"] --> B["Create conversation"]
    B --> C["Parent has its own flowScope"]
    C --> D["Invoke subflow address"]
    D --> E["Child address has its own flowScope"]
    E --> F["Parent and child both see conversationScope"]
    F --> G["Child finishes, returns outcome/output"]
    G --> H["Parent resumes with parent's flowScope"]
    H --> I["Invoke subflow payment"]
    I --> J["Child payment has its own flowScope"]
    J --> K["ConversationScope remains shared"]
    K --> L["Root flow ends"]
    L --> M["Conversation ends"]
```

Key takeaways:

- Each flow execution has its own flow scope.
- Flow executions within the same conversation share conversation scope.
- Ending a child does not end the conversation.
- Ending the root flow terminates the conversation according to its lifecycle.
- Conversation scope is not persistent storage for business data.

Conversation scope is not automatically shared across all flows of the same user. Independently launched root flows typically create separate conversations, even when they live inside the same HTTP session.

## 4. Comparing Data Scopes

| Scope | Visibility Scope | Typical Lifecycle | Suitable Data |
| --- | --- | --- | --- |
| `requestScope` | Current request | Single request processing | Temporary values during event handling |
| `flashScope` | Next request/transition per Web Flow mechanism | Short-lived | Messages or transitional data |
| `viewScope` | Single view-state | From entering to leaving the view-state | Filters, screen-specific state |
| `flowScope` | Single flow execution | Until that flow terminates | Flow's model and internal data |
| `conversationScope` | Flow executions in the same conversation | Until the conversation terminates | Context shared between parent and subflows |
| HTTP session | Requests in the same HTTP session | Until session expires/invalidated | Session-level state per application design |
| Database | Multiple sessions and executions | Per retention policy | Orders, recoverable drafts, committed data |

### Conversation Scope Is Not the HTTP Session

An HTTP session can hold multiple Web Flow conversations and multiple flow executions. A conversation is narrower than the session: it groups related flow executions within a single journey.

Putting data in `conversationScope` does not mean it stays around until the user logs out. Conversely, an attribute in the HTTP session can outlive an ended conversation. The two scopes serve different lifecycles and purposes.

### Conversation Scope Is Not a Database

Conversation scope serves the orchestration of an active journey. If the session expires, the execution repository evicts the conversation, or the user needs to resume work days later, data in conversation scope is not a reliable business record. Persist recoverable data in a database and use IDs to reload it.

## 5. When Should You Use `flowScope`?

Use flow scope when data is owned by one flow and other flows do not need to manipulate it directly.

Common cases:

- Form model of a wizard.
- Temporary action results inside a flow.
- Validation state or selections meaningful only within the current flow.
- Intermediate data passed between states.
- Data a child needs throughout entry/verification without exposing it to the parent until completion.

Payment child example:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      start-state="enterPayment">

    <input name="orderId" type="java.lang.String"/>

    <var name="paymentDraft"
         class="com.example.payment.PaymentDraft"/>

    <on-start>
        <evaluate expression="paymentService.prepare(orderId)"
                  result="flowScope.paymentDraft"/>
    </on-start>

    <view-state id="enterPayment"
                view="payment/details"
                model="paymentDraft">
        <transition on="review" to="reviewPayment"
                    bind="true" validate="true"/>
    </view-state>

    <view-state id="reviewPayment" view="payment/review">
        <transition on="edit" to="enterPayment"/>
        <transition on="authorize" to="authorizePayment"/>
    </view-state>

    ...
</flow>
```

`paymentDraft` belongs to the child's flow scope. The parent only needs to pass `orderId` and wait for the outcome/output. The parent does not need to know how the child stores attempt counts, form choices, or internal validation state.

## 6. When Should You Use `conversationScope`?

Use conversation scope when multiple flows in the same conversation genuinely need to read or update a shared context.

For example, checkout might share:

- The ID of the order being processed.
- A unified locale or currency.
- A correlation ID for the entire journey.
- A small coordination context so subflows know the active workflow.
- Shared selections read by multiple children and managed by the parent.

Parent initializing the context:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      start-state="selectItems">

    <var name="orderDraft"
         class="com.example.checkout.OrderDraft"/>

    <on-start>
        <evaluate expression="checkoutContextFactory.create(orderDraft.id)"
                  result="conversationScope.checkoutContext"/>
    </on-start>

    ...
</flow>
```

Once initialized, flows in the same conversation can read `conversationScope.checkoutContext`. For example, a shipping child needing the shared currency/locale:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      start-state="chooseMethod">

    <input name="orderId" type="java.lang.String"/>

    <on-start>
        <evaluate expression="shippingService.loadOptions(
                    orderId,
                    conversationScope.checkoutContext.currency,
                    conversationScope.checkoutContext.locale)"
                  result="flowScope.shippingOptions"/>
    </on-start>

    ...
</flow>
```

In real design, if `currency` and `locale` are simply inputs to the child, passing them via `<input>` usually produces a clearer, more reusable contract. Direct access to conversation scope shown above is appropriate only when that context is intentionally shared across multiple flows in the same conversation.

### Data in Conversation Scope Should Be Small and Stable

Prefer IDs, locale codes, currency, correlation IDs, and coordination contexts. Avoid placing entire order object graphs, large result lists, or multiple children's form models into conversation scope.

If multiple children need business data, consider keeping the canonical record in a service/database and sharing only the ID in conversation scope. Each child loads the slice of data it needs under its own authorization checks.

## 7. Use Inputs/Outputs When Data Crosses the Parent/Child Boundary

Conversation scope is not the only way to share data. When data only needs to flow from parent to child or child back to parent, an input/output contract is usually clearer.

Parent passing inputs:

```xml
<subflow-state id="payment" subflow="payment">
    <input name="orderId" value="flowScope.orderDraft.id"/>
    <input name="currency"
           value="conversationScope.checkoutContext.currency"/>

    <transition on="authorized" to="reviewOrder">
        <set name="flowScope.paymentReference"
             value="currentEvent.attributes.paymentReference"/>
    </transition>
</subflow-state>
```

Child publishing inputs and outputs:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      start-state="enterPayment">

    <input name="orderId" type="java.lang.String"/>
    <input name="currency" type="java.lang.String"/>

    <var name="paymentDraft"
         class="com.example.payment.PaymentDraft"/>

    <end-state id="authorized">
        <output name="paymentReference"
                value="flowScope.paymentDraft.reference"/>
    </end-state>
</flow>
```

This approach lets the child be invoked from another parent that does not have the same conversation context. The child only needs to receive its declared inputs and return outputs per contract.

**Quick selection rule:**

- Data belonging to a single flow: `flowScope`.
- Data crossing the parent/child boundary once: `<input>` and `<output>`.
- Data genuinely shared across multiple flows in the same conversation: `conversationScope`.
- Data that must outlive the flow/conversation: database or persistent storage.

## 8. Complete Example: Parent Keeps Its Model, Child Keeps Its Model

Suppose checkout has `orderDraft` in the parent and `paymentDraft` in the child. The parent passes `orderId`; the child prepares the payment draft, handles confirmation, and returns `paymentReference`.

Parent:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      start-state="reviewOrder">

    <var name="orderDraft"
         class="com.example.checkout.OrderDraft"/>

    <on-start>
        <evaluate expression="checkoutContextFactory.create(orderDraft.id)"
                  result="conversationScope.checkoutContext"/>
    </on-start>

    <view-state id="reviewOrder" view="checkout/review">
        <transition on="pay" to="capturePayment"/>
    </view-state>

    <subflow-state id="capturePayment" subflow="payment">
        <input name="orderId" value="flowScope.orderDraft.id"/>

        <transition on="authorized" to="completeCheckout">
            <set name="flowScope.orderDraft.paymentReference"
                 value="currentEvent.attributes.paymentReference"/>
        </transition>

        <transition on="cancelled" to="reviewOrder"/>
    </subflow-state>

    <action-state id="completeCheckout">
        <evaluate expression="orderService.complete(orderDraft)"/>
        <transition on="success" to="completed"/>
    </action-state>

    <end-state id="completed"/>
</flow>
```

Child:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      start-state="enterPayment">

    <input name="orderId" type="java.lang.String"/>

    <var name="paymentDraft"
         class="com.example.payment.PaymentDraft"/>

    <on-start>
        <evaluate expression="paymentService.prepare(orderId)"
                  result="flowScope.paymentDraft"/>
    </on-start>

    <view-state id="enterPayment"
                view="payment/details"
                model="paymentDraft">
        <transition on="review" to="reviewPayment"
                    bind="true" validate="true"/>
        <transition on="cancel" to="cancelled"
                    bind="false" validate="false"/>
    </view-state>

    <view-state id="reviewPayment" view="payment/review">
        <transition on="edit" to="enterPayment"/>
        <transition on="confirm" to="authorize"/>
        <transition on="cancel" to="cancelled"/>
    </view-state>

    <action-state id="authorize">
        <evaluate expression="paymentService.authorize(paymentDraft)"
                  result="flowScope.authorization"/>
        <transition on="success" to="authorized"/>
        <transition on="declined" to="declined"/>
    </action-state>

    <end-state id="authorized">
        <output name="paymentReference"
                value="flowScope.authorization.reference"/>
    </end-state>

    <end-state id="declined"/>
    <end-state id="cancelled"/>
</flow>
```

Both flow scopes hold their own models:

- Parent owns `orderDraft`.
- Child owns `paymentDraft` and `authorization`.
- Child does not directly mutate the parent's `orderDraft` object.
- Parent receives `paymentReference` via output and decides to update the order draft.
- Both can read `conversationScope.checkoutContext` if an initialized shared context is needed.

This organization lets the payment form evolve without forcing the checkout flow to depend on the child's internal structure.

## 9. Accessing `conversationScope` in Parent and Child Flows

Because conversation scope is shared within the same conversation, the parent can initialize the context and the child can read it.

Parent:

```xml
<on-start>
    <evaluate expression="checkoutContextFactory.create(orderDraft.id)"
              result="conversationScope.checkoutContext"/>
</on-start>
```

Child:

```xml
<on-start>
    <evaluate expression="shippingService.loadOptions(
                orderId,
                conversationScope.checkoutContext.locale)"
              result="flowScope.shippingOptions"/>
</on-start>
```

After the child ends, the parent can still read the shared context:

```xml
<transition on="optionsSelected" to="reviewOrder">
    <set name="flowScope.selectedShippingMethod"
         value="currentEvent.attributes.methodId"/>
    <set name="flowScope.lastShippingLocale"
         value="conversationScope.checkoutContext.locale"/>
</transition>
```

Do not use conversation scope as a place for the child to write every result instead of outputs. If a result is part of the child's contract, publish it via `<output>` so the parent knows clearly which outcome carries which data.

## 10. Watch Out When Sharing Mutable Objects

Conversation scope holds objects accessible by multiple flows. If an object is mutable, changes from a child can be seen by the parent or another child because the flows share the same object in the common context.

Example:

```xml
<set name="conversationScope.checkoutContext.currentStep"
     value="'payment'"/>
```

After the child updates `currentStep`, the parent reading the context sees the new value. This is expected behavior when the field is designed to be shared.

However, if the child mutates a large object such as `conversationScope.orderDraft`, the parent may see changes even when the child terminates with `cancelled`. The `cancelled` outcome does not automatically roll back modifications made to shared objects.

To avoid that:

- Keep data in isolated flow scope while the child is editing.
- Update shared context only once changes are accepted.
- Use small, immutable DTOs or IDs instead of sharing large object graphs.
- When shared updates are needed, perform them via a service with clear business rules and transactions.
- Define who owns each field inside the context.

An assignment via `<set>` is not a deep-copy operation. If you place a mutable object into conversation scope, assume every reader holding the same reference can see each other's changes unless the application explicitly makes copies.

## 11. Avoiding Naming Collisions in Conversation Scope

Because multiple flows see conversation scope, generic variable names like `draft`, `result`, and `status` are easily overwritten or misunderstood.

Namespacing should reflect the context:

```text
conversationScope.checkoutContext
conversationScope.checkoutContext.orderId
conversationScope.checkoutContext.locale
conversationScope.checkoutContext.currency
conversationScope.checkoutContext.correlationId
```

Avoid creating many unprefixed generic keys:

```text
conversationScope.draft
conversationScope.result
conversationScope.status
```

If the payment child writes `conversationScope.status = "done"` and the shipping child also writes to that key, the parent cannot tell which step the status belongs to. Use a context object with clear properties or namespaced keys such as `paymentStatus` and `shippingStatus`.

Better yet, if a status only needs to be known by the parent after the child finishes, return it as an output rather than writing into shared context.

## 12. Conversation Scope Does Not Create Transactions or Business Synchronization

Sharing an object via conversation scope does not merge edits into a single database transaction.

For instance, suppose the payment child updates `conversationScope.checkoutContext.paymentStatus = "AUTHORIZED"`, and then the order-saving service fails. The conversation context may show authorized status while the database has not finalized the order. The application must establish a canonical source of truth and a compensation/reconciliation workflow.

Never use conversation scope as the sole record of whether payment was captured, whether an order committed, whether a reservation was confirmed, official inventory counts, or state needed for auditing/recovery after session timeout.

Conversation scope is suitable for coordinating a running workflow. Services and databases remain responsible for business correctness, transactions, idempotency, and compensation.

## 13. Conversation Scope and Multiple Browser Tabs

Do not equate a conversation with a user or an HTTP session.

One session can hold multiple conversations. For example, a user opens two independent checkouts in two tabs, each launching a new root flow. Both conversations have separate contexts despite sharing the same session cookie.

If the user duplicates an active tab while keeping the current execution/conversation URL, both tabs may continue the same conversation or related snapshots depending on the execution repository and how requests are sent. In that case, do not assume the two tabs have independent contexts.

If business rules allow two tabs to edit the same order, you need draft IDs, version/concurrency control, and an explicit update policy. Never rely on conversation scope to resolve concurrent write conflicts.

### Not Shared Across Independent Conversations

If an address management screen opens its own root flow, it does not automatically see `conversationScope.checkoutContext` from a checkout open in another tab. Pass IDs via controlled URLs/requests or load context from a service/database under the user's authorization.

## 14. Conversation Scope, Session Timeout, and Persistence

Conversation scope lives for the duration of the Web Flow conversation, yet conversations still depend on the application's flow execution storage and session mechanism.

Cases to watch out for:

- HTTP session expiration can prevent the user from resuming an active execution.
- The flow execution repository may expire or evict snapshots/conversations.
- Server restarts or session replication depend on repository configuration and object serializability.
- Conversation scope is not a standalone backup.
- Ending the root flow terminates the conversation per Web Flow's lifecycle.

If objects in scope must be serialized by the repository or session replication, ensure their types satisfy that configuration. Never assume every Java object can be persisted across every repository.

When users need to resume checkout hours or days later, save the draft in the database with an ID and version. When reopening the flow, authorize the user and load the draft into a fresh flow scope. A new conversation context can then be initialized from the saved draft.

## 15. Data Security Across Scopes

Scopes are lifecycle management mechanisms, not security boundaries or authorization checks.

Do not store passwords, access tokens, session secrets, CVVs, or sensitive payment data in conversation scope where any child can read them arbitrarily. Use short-lived tokens or service-managed references, and pass only the minimum data needed.

When a child receives `orderId` via input or reads an ID from conversation context, services must still verify:

- Does the current user have permission to access that order?
- Does the order belong to the current tenant/account?
- Does the order's state permit this operation?
- Does the payment/authorization reference belong to the right order?

Never trust conversation scope merely because data was created in the parent. A flow can resume across later requests, data can go stale, and permissions can change. Authorization must be checked in services or the appropriate security layer.

## 16. Diagnosing When the Child Cannot See Parent Data

| Symptom | Common Cause | How to Investigate |
| --- | --- | --- |
| Child cannot read `flowScope.orderDraft` | Child has its own flow scope | Pass an input or use intentional shared context |
| Parent cannot read `flowScope.paymentDraft` after child | Child scope is not parent scope | Publish outputs on the end-state |
| Child cannot see `conversationScope.checkoutContext` | Context not initialized yet or different conversation | Check root flow, initialization order, and launch method |
| Standalone flow cannot see checkout context | Two flows belong to different conversations | Load context from service or pass a valid ID |
| Shared value overwritten by another child | Un-namespaced key or shared mutable object | Separate properties, use outputs, and clarify owners |
| Data disappears after child ends | Child flow scope ended | Save outputs into parent scope before continuing |
| Context exists but business data is wrong | Shared object mutated or stale data | Check owner, version, and canonical data source |
| Data lost after timeout | Conversation/execution expired | Recover from database if persistent draft exists |

Diagnostic procedure:

1. Record the flow ID, execution, and current state.
2. Identify whether the variable sits in the parent's flow scope, child's flow scope, or conversation scope.
3. Verify parent and child belong to the same conversation.
4. Check whether the context was initialized before the child read it.
5. Check input mappings if data crosses via contract.
6. Check end-state outputs and `currentEvent.attributes` if data flows from child to parent.
7. Search for any `<set>` or action that might overwrite shared context.
8. Check session/execution expiration and repository persistence.
9. Check services/databases if data must outlive the conversation.
10. Verify authorization and version before using shared data.

## 17. Testing `flowScope` and `conversationScope` Boundaries

Tests should prove that two flow scopes remain isolated while conversation scope is shared within the same conversation.

| ID | Scenario | Expected Result |
| --- | --- | --- |
| T1 | Launch root flow | Parent has its own flow scope |
| T2 | Parent initializes conversation context | `conversationScope.checkoutContext` exists |
| T3 | Parent calls child | Child gets a fresh flow scope |
| T4 | Child declares variable with same name as parent | Both flow scope variables stay independent |
| T5 | Child reads conversation context | Sees context initialized by parent in same conversation |
| T6 | Child updates an allowed shared context field | Parent sees new value after child returns control |
| T7 | Child ends | Child flow scope ends; parent flow scope remains |
| T8 | Child returns output | Parent reads it via `currentEvent.attributes` |
| T9 | Parent calls second child | Second child sees the same conversation context |
| T10 | Launch a second root flow | Independent conversation context |
| T11 | One child is cancelled | Does not automatically roll back changes made to shared objects |
| T12 | Parent ends | Conversation ends per lifecycle |
| T13 | Session expires | Does not assume context remains to resume |
| T14 | Repository requires serialization | Objects meet serialization requirements of configuration |
| T15 | Two tabs use different executions | Verifies actual conversation/execution rather than assuming by session |
| T16 | User loses permission on order | Service rejects even if context still holds order ID |

### Testing Pseudocode

```text
startFlow("checkout")
  -> assertFlowScope("orderDraft", exists)
  -> assertConversationScope("checkoutContext", exists)

submitEvent("capturePayment")
  -> assertParentState("capturePayment")
  -> assertChildFlowScope("paymentDraft", exists)
  -> assertChildCannotReadParentFlowScope("orderDraft")
  -> assertConversationScopeVisibleToChild("checkoutContext")

submitChildEvent("authorize")
  -> childEndsAt("authorized")
  -> assertParentFlowScope("orderDraft", stillExists)
  -> assertConversationScope("checkoutContext", stillExists)
  -> assertOutput("paymentReference", expectedReference)

startFlow("checkout")
  -> assertConversationScope("checkoutContext", independentFromFirst)
```

This is pseudocode describing assertions, not a verbatim runnable test API. Use the test support of your Spring Web Flow version to launch flows and submit events; inspect scopes through the test context or appropriate instrumentation. If the test harness does not expose conversation scope directly, you can use a test bean/action that simply reads the values to verify. Do not treat pseudocode as claims about method names of a specific library version.

### Test to Catch Shared Mutable Objects

Create a shared context, let a child mutate a property, and assert the parent observes the change. Then try cancelling the child and verify that ending with `cancelled` does not automatically roll back the property. This test clarifies why shared business drafts should not be mutated directly before acceptance.

### Test for Conversation Isolation

Launch two root flows with two different order IDs. Record two distinct contexts and invoke children in each conversation. Assert that conversation A's child cannot see conversation B's context. This is an essential test for catching data accidentally stored in a shared HTTP session attribute instead of conversation scope.

## 18. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Thinking parent and child share `flowScope` | Child cannot see parent variables or vice versa | Use inputs/outputs or intentional conversation context |
| Using `conversationScope` for all form models | Children overwrite each other's data | Keep separate models in flow scope |
| Thinking conversation scope is the HTTP session | Data lives for wrong lifecycle or mixes across flows | Distinguish conversation from session |
| Thinking conversation scope is a database | Data lost on execution/session expiry | Save durable business drafts in database |
| Returning every result by writing to shared context | Caller implicitly couples to child | Use end-state outputs for boundary results |
| Putting large mutable objects in conversation scope | Mutations in one child bleed into other flows | Share small IDs/contexts; keep drafts separate |
| Using generic keys like `status` | Child overwrites another child's status | Namespaced keys or context object with clear properties |
| Expecting cancel to roll back conversation scope | Shared object retains written edits | Use isolated drafts and commit after confirmation |
| Launching a standalone flow expecting old context | Flow belongs to a different conversation | Pass IDs or load data from service |
| Ignoring repository/serialization | Execution may fail to restore as planned | Verify repository storage requirements |
| Trusting an order ID in context without authorization | Risk of accessing wrong tenant/user data | Authorize in service on every operation |

## 19. Practice Exercise: Checkout Sharing Context Across Three Subflows

Design a root flow `checkout` calling three children: `addressCapture`, `shippingMethod`, and `payment`.

Requirements:

1. Parent owns `orderDraft` in flow scope.
2. On start, parent creates `conversationScope.checkoutContext` containing `orderId`, `currency`, `locale`, and `correlationId`.
3. `addressCapture` keeps its own `addressDraft` in flow scope.
4. `shippingMethod` keeps its own `shippingSelection` and `shippingQuote` in flow scope.
5. `payment` keeps its own `paymentDraft` and `authorization` in flow scope.
6. Each child takes explicit inputs for required data such as `orderId`; read conversation context directly only where sharing is intentional.
7. Each child returns results via end-state outputs: verified address, quote ID/fee, payment reference.
8. Parent reads outputs via `currentEvent.attributes` and updates the parent's own `orderDraft`.
9. Conversation context holds only small coordination data, never entire form models or sensitive payment details.
10. Write tests proving isolated flow scopes, shared conversation scope within one conversation, and isolation between two independent checkouts.
11. Test cancelling a child after editing its draft; verify parent does not receive the draft when the child emits no output and does not mutate shared objects.
12. Test session timeout; describe how to reload the order draft from the database to start a new conversation.

Expected deliverables: parent/child diagram, condensed XML for the root flow and three children, scope allocation table, test matrix, and explanation of recovery policy.

## 20. Scope Selection Checklist

- [ ] Identify the owner of each variable before choosing a scope.
- [ ] Data belonging to only one flow execution goes in `flowScope`.
- [ ] Parent and child are treated as two separate flow scopes.
- [ ] Data crossing a flow boundary is passed via inputs/outputs when appropriate.
- [ ] `conversationScope` holds only context genuinely shared within the same conversation.
- [ ] Parent initializes shared context before children use it.
- [ ] Keys in conversation scope have clear namespaces and owners.
- [ ] Do not put form models or large object graphs into shared context unnecessarily.
- [ ] Understand that shared mutable objects allow mutations to propagate across flows.
- [ ] Do not treat conversation scope as an HTTP session or a database.
- [ ] Have a policy for session timeout, execution expiry, and draft recovery.
- [ ] Check serialization per actual repository/deployment if required.
- [ ] Services still validate authorization and business state.
- [ ] Tests cover conversation isolation and shared state between parent/child.

**Conclusion:** `flowScope` holds data belonging to a single flow execution; `conversationScope` shares context across flow executions within the same conversation. Parent and child should keep separate models, use inputs/outputs to exchange results across boundaries, and reserve conversation scope for intentionally shared context. Organizing scopes this way keeps subflows reusable, prevents data collisions, and aligns each value's lifecycle with the business journey.
