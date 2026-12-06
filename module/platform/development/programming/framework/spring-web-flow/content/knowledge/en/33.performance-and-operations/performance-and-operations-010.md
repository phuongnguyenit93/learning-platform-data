# Deploying New Versions While Flows Are Active

A user is at the order review step on version A. While they are reading the details, the operations team deploys version B, renaming a state, adding a required field, and changing a DTO in `flowScope`. A few minutes later, the user clicks confirm on the old page. Which code will that request execute, which state will it read, and will it still understand the event from the old page?

That is a critical deployment question for Spring Web Flow. In the **Performance and Operations** chapter of the **SPRING_WEB_FLOW** module, this lesson covers how to maintain or gracefully conclude multi-step web journeys across states, events, transitions, and subflows during application version changes. Binding, validation, scopes, sessions, Spring MVC integration, and error recovery are all part of the deployment contract.

## 1. Distinguishing Three Timeframes

| Timeframe | Example | Deployment Implication |
| --- | --- | --- |
| In-flight request | Confirmation request currently calling a service | Must be allowed to finish or have indeterminate results handled |
| Active flow | User sitting on the review screen, not yet sending the next request | Still needs an endpoint capable of accepting future requests |
| Long-lived business data | Saved draft or order | Must remain readable across deployments per data contract |

A server with zero in-flight requests may still be holding thousands of flows waiting on users. Conversely, an ended flow does not mean all external business jobs have stopped.

Graceful shutdown typically gives current requests a window to finish while refusing new requests. It does not keep the server alive until every user finishes all open screens. This request-handling scope is described in [Spring Boot Graceful Shutdown](https://docs.spring.io/spring-boot/reference/web/graceful-shutdown.html).

Therefore, separate two actions:

- **Drain the old version from receiving new flows**, while continuing to serve existing executions.
- **Stop the old process**, after existing executions finish or an appropriate recovery path is active.

Stopping the process immediately after current requests drain can cause users to lose their continuation point even when shutdown succeeded cleanly at the HTTP layer.

## 2. Flow Executions Depend on Both State and Definitions

A request resuming a flow needs more than an authentication cookie:

1. The session or conversation mechanism remains valid.
2. The execution key still points to a locatable state.
3. Execution data can be read or deserialized.
4. The corresponding flow definition and state still exist.
5. Events, actions, models, views, and subflows still satisfy the contract of the open page.
6. Business data and backend services still accept the operation.

Web Flow's repository is responsible for saving, restoring, and removing executions by key; see the [FlowExecutionRepository API](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/execution/repository/FlowExecutionRepository.html).

### Snapshots Are Not a Self-Contained Application Bundle

In the standard serializing implementation, a flow session holds the flow ID, state ID, and scopes; references to definitions/states are reattached upon restoration. You can verify this in [FlowSessionImpl](https://github.com/spring-projects/spring-webflow/blob/main/spring-webflow/src/main/java/org/springframework/webflow/engine/impl/FlowSessionImpl.java).

During restoration, the factory rebinds the flow definition and looks up the state by ID; for subflows, it also resolves child session definitions. This mechanism is implemented in [FlowExecutionImplFactory.restoreFlowExecution](https://github.com/spring-projects/spring-webflow/blob/main/spring-webflow/src/main/java/org/springframework/webflow/engine/impl/FlowExecutionImplFactory.java).

Operational consequence: preserving snapshot bytes does not guarantee a flow can resume. If the new version removes the `review` state, alters subflow inputs, or removes the old DTO class, the execution may still fail to restore or process properly.

Never assume a familiar-looking execution key automatically pins itself to a specific build. Routing executions to the right application/definition version must be designed and tested.

## 3. Classifying Changes by Risk to Active Flows

| Change | Primary Risk | Condition to Verify |
| --- | --- | --- |
| Text or UI styling tweaks | Usually low impact on state | Open pages still submit valid events and fields |
| Adding an optional DTO field | Old data may lack/null the value | Read legacy data and apply semantically valid defaults |
| Adding a required field | Old forms do not submit the new field | Provide a backfill step or keep the old contract |
| Renaming a state or flow ID | Restoration point cannot be found | Keep the old definition or provide a dedicated recovery strategy |
| Changing event `confirm` to `submitOrder` | Open pages still send the old event | Temporarily accept the old event contract if semantics still match |
| Changing DTO type or package | State read failure | Test serializers and classpaths across both builds |
| Changing subflow output | Parent flow receives unexpected data | Maintain parent/child contract per version |
| Changing services/transactions | Side effects differ from expectations | Verify idempotency and business outcomes |
| Breaking database schema migration | Old instances fail to read/write | Expand schema first, contract only after old code is gone |
| Major framework or serializer upgrade | Internal data may be incompatible | Never assume framework execution compatibility across major versions |

Keeping the same state ID and DTO name is not enough to prove compatibility. A validation rule change can reject a user sitting at confirmation because data wasn't required earlier.

## 4. Choosing a Strategy Before Rollout Begins

There are four common options; you can combine them based on change type.

| Strategy | When Appropriate | Costs or Limitations |
| --- | --- | --- |
| New version resumes old executions | Small changes, compatibility verified | Must preserve contract to read and process legacy data |
| Keep old instance pool for old flows | Major changes, want to avoid cross-version reads | Requires routing and holding resources during transition |
| Host two flow definitions in the same app | Codebase and runtime can serve both contracts concurrently | Must retain all needed actions, DTOs, subflows, and views |
| Controlled stop, reopen from draft | Cannot resume old executions or maintenance window applies | Requires durable storage and clear user messaging |

"Rolling deployment" describes how instances are replaced, not which compatibility contract you chose. If the next request can land on either version, both sides must meet the required compatibility or routing must prevent cross-version reads.

## 5. Compatibility Strategy: Test Both Directions When Rollback Is Needed

If version B resumes executions created by A, test at least the **A writes → B reads and processes** direction. When A and B share a session store, or when a rollback sends users from B back to A, also verify **B writes → A reads and processes**.

The two directions are not symmetric. B may understand A's data while writing an enum value or data shape that A cannot recognize.

### Serialization Compatibility Differs from Business Compatibility

Example DTO stored with Java serialization:

```java
import java.io.Serial;
import java.io.Serializable;

public final class CheckoutDraft implements Serializable {
    @Serial
    private static final long serialVersionUID = 1L;

    private String draftId;
    private int quantity;

    // Optional field added in B; absent in A.
    private String displayNote;

    public String getDraftId() {
        return draftId;
    }

    public int getQuantity() {
        return quantity;
    }

    public String getDisplayNote() {
        return displayNote == null ? "" : displayNote;
    }
}
```

An explicit `serialVersionUID` helps control serialization identity, yet cannot fix every incompatible change. Changing field types, removing needed classes, or changing serialization protocols can still break reads. See [Java SE Serializable](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/io/Serializable.html).

When reading legacy data, new fields receive serialization defaults. Do not expect field initializers or constructors of a `Serializable` class to run as they do for new allocations. The getter above merely illustrates normalizing an optional display note; never apply silent defaults to payment or legally binding fields.

If using Spring Session Redis, the serializer is part of the session contract. The documentation notes Java serialization as default while allowing custom serializers; changing serializers does not migrate already stored sessions to the new format. See [Spring Session Redis Configurations](https://docs.spring.io/spring-session/reference/configuration/redis.html).

Switching to JSON does not automatically solve everything either: class names/type metadata, object structures, custom serializers, framework internals, and unknown-property policies still apply. Test the actual state graph stored by your system.

## 6. Retaining Old Flows Under Versioned Identifiers

One option is registering versioned definitions under distinct IDs in existing configuration:

```xml
<webflow:flow-registry id="flowRegistry"
                       flow-builder-services="flowBuilderServices">
    <webflow:flow-location
            id="checkout-v1"
            path="/WEB-INF/flows/checkout/v1/checkout-flow.xml" />
    <webflow:flow-location
            id="checkout-v2"
            path="/WEB-INF/flows/checkout/v2/checkout-flow.xml" />
</webflow:flow-registry>
```

This configuration snippet fits inside an application context declaring the `webflow` namespace and appropriate builder services. Spring Web Flow permits registering custom flow IDs; see flow registry configuration in the [Spring Web Flow Reference Guide](https://docs.spring.io/spring-webflow/docs/current/reference/index.html).

An operational convention might look like:

```text
Start new journey             → checkout-v2
Resume checkout-v1 execution  → preserve v1 definition and contract
Reopen saved draft            → launch new execution per current policy
```

`FlowDefinitionRegistry` holds and looks up definitions—it is not an automatic execution migration engine; see the [FlowDefinitionRegistry API](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/definition/registry/FlowDefinitionRegistry.html).

### Pieces That Must Stay Alongside the Old Definition

- State IDs and events that open pages can still submit.
- Models, bindings, and validations needed for legacy data.
- Action beans, method signatures, and their semantics.
- Views and UI assets needed to re-render or show errors.
- Subflow IDs, inputs, and outputs per the legacy contract.
- DTO classes required by old snapshots to read stored data.

Keeping two XML files that both point to an action whose contract changed is not enough. If subflow v1 shares an ID overwritten with v2 logic, the old parent flow can still break; retain or version that boundary too.

Separate IDs also do not prove internal Web Flow data survives a major framework upgrade. When the new runtime cannot read legacy state, keep the old runtime running or use durable drafts as the transition boundary.

## 7. Draining Old Versions from New Flows While Serving Active Ones

Suppose there are two instance pools A and B. A transition procedure might follow:

1. Deploy B and verify readiness against matching config, database, and services.
2. Route new journeys to B.
3. Stop A from accepting new top-level flows, while continuing to serve requests for executions owned by A.
4. Monitor remaining active executions, resume error rates, and execution ages.
5. At the defined cutoff condition, handle remaining executions via draft/recovery policies.
6. Only then stop A and reclaim resources.

Admission gating for new flows and routing of legacy executions require application/infrastructure logic; Web Flow does not provide a single built-in flag automating the entire workflow.

### Routing Must Happen Before Reading Incompatible State

If A and B share a session store yet cannot deserialize each other's data, reading a routing cookie after session deserialization is already too late. Version-pool selection must happen at an upstream boundary before risking an incompatible read.

You can design separate session pools and routing, use isolated store namespaces, or maintain serializer compatibility. When splitting sessions, handle authentication, cookie paths, and transitions into new flows; never assume copying sessions across two runtimes is safe.

Routing metadata never replaces authentication or authorization. Never let user-supplied parameters pick a draft or execution they do not own.

### Sticky Sessions Solve Only Part of the Problem

Sticky sessions can help route requests back to the same pool/instance per configuration, yet:

- A stopped or crashed node still loses state stored solely in node memory.
- Failover can send a request to an incompatible application build.
- External session storage only shares/persists state; it does not supply old classes and flow definitions.
- Two tabs in the same session may launch flows at different times, so routing rules must handle that real-world scenario.

If affinity is session-wide, decide clearly whether a user with an active session on A opens new flows on A, migrates their entire session via a tested mechanism, or uses a narrower routing scope. Never promise "new flows always go to B" when infrastructure pins the whole session to A with no finer-grained coordination.

### Do Not Accidentally Block Subflows

An old execution may need to start a subflow after the cutoff for new journeys. If admission control blocks every flow session creation, in-flight journeys break mid-way. Policies must distinguish new top-level flows from child sessions belonging to permitted active executions.

## 8. Setting a Cutoff Deadline for the Transition Window

Flows can linger because users abandon tabs or scripts keep sessions alive. Do not wait indefinitely for a single idle execution generating no real business progress.

Set policies grounded in real needs, for example:

```text
New traffic cutover: T0
Legacy version resume deadline: T0 + 45 minutes
After deadline: show guidance page, load saved draft, and start new execution
```

45 minutes is an example illustrating an operational decision, not a Web Flow default. Choose based on journey duration, business needs, and draft persistence capability.

Distinguish idle timeouts, absolute execution age, and deployment service deadlines. If timeouts refresh on every request, polling can keep a session alive past the operator's intended deadline. Absolute deadlines, when needed, must be explicitly enforced by the application or infrastructure.

Never slash session timeouts abruptly just to force "old flows out" without checking impacts on authentication, drafts, and in-flight requests.

## 9. Preparing Durable Drafts as the Recovery Path

A flow execution holds UI state and orchestration pointers; a durable draft should hold enough business data to reopen the journey under the new contract.

Example draft payload:

```json
{
  "draftId": "draft-7842",
  "schemaVersion": 2,
  "ownerId": "customer-51",
  "quantity": 2,
  "deliveryChoice": "STANDARD",
  "requestKey": "request-unique-for-this-intent",
  "submissionStatus": "NOT_SUBMITTED"
}
```

These fields are application conventions, not Spring Web Flow's snapshot format. In real persistence, enforce data versioning, concurrency control, and ownership checks.

The recovery path should:

1. Re-authenticate if required, then verify draft ownership.
2. Read and transform draft data using application schema rules.
3. Re-validate prices, inventory, and validation rules under current conditions.
4. Reconcile prior submission outcomes if side effects might already have occurred.
5. Launch a new execution at a valid step, prompting the user to review required details.

Never copy an old execution key onto a new URL and treat that as migration. Never mutate state IDs directly inside snapshots to "skip ahead" to a new step; doing so can bypass required data, `on-entry` actions, or business invariants.

If a pre-deployment request might already have created an order, check status by request key and enforce service-level idempotency. Restoring a screen or rolling back a build cannot undo an already created order, payment, or sent email.

### Messages Must Accurately Reflect Recoverable Data

An appropriate notice might be:

> The system was recently updated. Please reopen your draft and review your information before continuing.

Only say "your data has been saved" if you have confirmation of durable persistence. If data lived solely in an unreadable session, state that limitation honestly instead of promising continuation from the old step.

The handler page for unreadable executions usually belongs outside the flow itself, at the MVC/Web Flow integration boundary. An unrecoverable flow cannot execute transitions inside itself. Verify actual handler/adapter behavior; see [FlowHandlerAdapter](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/mvc/servlet/FlowHandlerAdapter.html).

## 10. Database Changes and Rollbacks Must Be Designed Together

While A and B run side by side, shared schemas must allow both to read and write during the transition window.

An expand-and-contract sequence might look like:

```text
Add compatible schema structures
        ↓
Deploy code understanding both old and new data
        ↓
Gradually migrate new journeys while honoring legacy contracts
        ↓
Confirm no code/flows still depend on old structures
        ↓
Contract schema in a subsequent deployment
```

For example, adding an optional column and backfilling is safer than renaming or dropping a column actively used by A in the same rollout. Specific rules depend on schemas, transactions, and business needs.

Rollbacks require dedicated answers:

- Can A read session state just written by B?
- Does A still understand schemas and records created by B?
- Can B's active executions keep running on B while stopping new B flows?
- If not, which recovery path will B's users take?

Shifting traffic back to A is insufficient if A cannot read new cookies/sessions or records. One option is halting new launches on B while keeping B up for existing executions instead of killing B immediately—valid only when B's defect still permits safe completion under product policy.

## 11. Testing Version A and Version B as an Execution Chain

Unit-testing actions or calling `setCurrentState()` in B does not prove B can read executions created by A. Persist real state across two artifacts and send subsequent requests through the deployment-like session/repository stack.

| Scenario | Test Action | What Must Be Proven |
| --- | --- | --- |
| Page A open, B receives request | Pause at a view on A, send event after switching to B | Legacy event/fields are handled or recovered cleanly |
| Snapshot A read by B | Save execution on A, restore on B | Serializers, classes, flow IDs, and states are valid |
| Inside subflow A | Create child session, switch builds, then complete | Parent flow receives expected outputs and resumes properly |
| Binding error pre-deploy | Keep page with rejected raw input | Post-update behavior loses no promised data |
| Back/refresh post-deploy | Use historical URL/snapshot | No unexpected errors or duplicate side effects |
| B writes then rolls back to A | Advance and save state on B before rollback | Backward compatibility or isolated routing holds |
| Node A crashes unexpectedly | Stop node while flow waits | Failover or draft recovery works as promised |
| Confirm request interrupted | Drop connection when outcome is ambiguous | Reconcile status before retrying |
| Service window for A expires | Cross configured cutoff deadline | Notice, draft reload, and fresh flow work properly |

With Java serialization, run A and B on separate classpaths to avoid accidentally sharing classes in tests and falsely claiming compatibility. Also test the real session and repository serializers—not merely serializing a tiny standalone DTO.

Test cases also need data isolation and proper cleanup; keeping artifact A around for compatibility tests must not reuse sessions across unrelated test cases.

## 12. Monitoring the Transition with Meaningful Metrics

Useful metrics include:

- Active top-level executions grouped by flow version/deployment build.
- Launch rate and completion rate per version.
- Execution lifetime distribution and age of oldest active execution.
- Error rates for execution lookup, deserialization, state resolution, and event processing.
- Rate of users reopening drafts, completing, or abandoning journeys.
- Blocked duplicate submissions, ambiguous submit outcomes, and reconciliation times.
- Session/snapshot sizes, session store latency, and memory usage on legacy instances.

You can observe lifecycles via `FlowExecutionListener`, yet incrementing on start and decrementing on end-state does not guarantee an accurate active count: expired, evicted, or crashed-node executions may skip application termination paths. Reconcile with store lifecycles and expiration policies. See the [FlowExecutionListener API](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/execution/FlowExecutionListener.html).

Also distinguish top-level executions from subflow sessions so one journey isn't counted multiple times. Never put raw session IDs, execution keys, or draft IDs into unbounded metric labels; use correlated logs when investigating individual cases.

### Do Not Tune Repository Limits as a Migration Substitute

Web Flow allows capping executions per session and history snapshots. Exceeding the execution cap can evict older executions; snapshot caps affect browser history navigation. These limits are documented in [Tuning Flow Execution Persistence](https://docs.spring.io/spring-webflow/docs/current/reference/index.html).

Lowering limits mid-rollout increases users hitting invalidated URLs. Raising limits to infinity to preserve every flow drives up storage/memory costs. Choose limits based on operational capacity and tested UX, never to mask an unresolved versioning contract.

## 13. Example Concrete Deployment Plan

Suppose flow v2 adds a mandatory delivery option while v1 still has users at `review`. The team decides to keep v1 during the transition window and save drafts for stragglers.

| Phase | Action | Gate Criteria |
| --- | --- | --- |
| Preparation | Add compatible schema; keep v1; test v2 and draft path | Both contracts operate within defined scope |
| Start B | Verify routing, sessions, serializers, and dependencies | Canary requests route to intended version |
| Shift new launches | Route new journeys to v2; block unauthorized v1 launches | Zero unexpected new v1 launches |
| Serve remaining | Let v1 finish; monitor errors and execution ages | Sufficient observability to decide cutoff |
| Cutoff | Route remaining v1 runs through draft reopen page | Never auto-replay ambiguous transactions |
| Stop A / retire v1 | Drain in-flight requests; cleanly remove legacy routes/assets | Zero permitted traffic still depends on v1 |
| Contract | Remove legacy contracts/schemas in a later deploy | No remaining rollback/legacy-read need per policy |

These columns represent an application and operations plan, not a rigid command checklist applicable verbatim to every infrastructure.

## 14. Guiding Principles

Deploying a Spring Web Flow application changes both executable code and the runtime context required to resume a journey. A reliable rollout clearly defines **who serves legacy executions, which data remains readable, what the transition deadline is, and how users recover if continuation fails**.

Keeping a shared session store does not replace version compatibility. Graceful shutdown does not replace serving paused flows. Durable drafts do not replace reconciling already executed side effects. Only when every boundary is explicitly designed and tested can new versions ship without turning in-flight journeys into unrecoverable errors.
