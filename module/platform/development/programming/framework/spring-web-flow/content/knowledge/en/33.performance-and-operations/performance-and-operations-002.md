# Reducing Model Size and Serialization Cost

## 1. The Specific Performance Challenge of Spring Web Flow

In **Spring Web Flow (SWF)**, a flow models a multi-step journey using `state`, `event`, and `transition` elements. Users can move from the cart to confirmation, payment, go back to edit information, and then continue on another HTTP request. To make this possible, the engine must preserve the **flow execution** context across interactions.

This capability brings operational costs: retained state can contain form models, objects in `flowScope`, `viewScope`, `conversationScope`, data for subflows, and snapshots for back/restore mechanisms. Depending on the **repository, storage configuration, and HTTP session infrastructure**, preserving state may involve copying object graphs, Java serialization, distributed session storage, or loading/writing data from an external store.

Example: a `checkout` flow puts an entire JPA `Order` along with all `lineItems`, `productImages`, `paymentHistory`, and `auditEvents` into `flowScope.order`. Every time the user moves between steps, the engine may have to retain an object graph vastly larger than what is needed to know which state the flow is in, which shipping option was chosen, and which order needs confirmation.

The **goal** is to keep enough data to resume the journey and ensure correctness, while reducing objects retained across requests. You should not optimize by arbitrarily deleting data that transitions, validation, or subflows still need.

## 2. Identifying What Actually Bloats State

The following data commonly accumulates unintentionally:

- **Large entities/aggregates:** an `Order` object dragging along JPA relationships, collections, and lazy-loading proxies.
- **Display lists:** hundreds of products, search results, or full operation histories put into `flowScope` even though they are only needed to render one screen.
- **Duplicate copies:** the same data existing in the form model, `flowScope`, `viewScope`, and another DTO; serialization may not deduplicate references the way you expect.
- **Files and binary data:** `byte[]`, images, PDFs, multipart uploads, or temporary export contents attached to objects in the flow.
- **Objects unsuitable for storage:** `EntityManager`, `Connection`, `InputStream`, services with heavy dependencies, request/response objects, `MultipartFile`, thread-local state.
- **Stale data from previous steps:** lookup results, option lists, and messages no longer needed after leaving a view-state.

An order ID `String` is usually tiny. But an `Order` linked to customer details, images, notes, and all order lines makes storing and restoring executions consume much more memory; when Java serialization is required, that graph may also contain **non-`Serializable`** objects.

### 2.1. Diagram of Where State Originates

```mermaid
flowchart TD
    B["Browser: request / event"] --> E["FlowExecutor"]
    E --> F["FlowExecution: current state + session stack"]
    F --> S["Scopes with cross-request lifecycles"]
    S --> M["Form model / DTO / lists / object graphs"]
    F --> R["FlowExecutionRepository"]
    R --> Q{"State storage mechanism?"}
    Q --> I["In-memory / snapshot"]
    Q --> H["HTTP session"]
    H --> D["Replication / passivation / distributed store when configured"]
    R --> X["Restore execution for next request"]
    X --> E
```

This diagram is a **conceptual model**. Not every SWF system serializes the entire execution via Java serialization on every request. The extent of copying, snapshot format, and storage behavior depend on the version, repository choice, and session configuration.

## 3. Choosing Scopes According to Actual Data Lifetime

The first strategy is **not retaining data longer than its useful lifecycle**.

| Storage Area | Lifetime by Web Flow Semantics | Appropriate Data | Risk When Holding Large Objects |
|---|---|---|---|
| `requestScope` | Current request turn | Lists fetched for single render, temporary computation results | Mainly uses memory within the request; no need to persist across steps |
| `flashScope` | Short-lived, typically cleared during the view render cycle | Temporary success/error messages | Confusing if misused as a long-term store |
| `viewScope` | While the execution remains in a specific `view-state` | Form model, selections for the current screen | Paused snapshots/views can still carry this data |
| `flowScope` | Within the `FlowSession` of the current flow | Object IDs, multi-step choices, small DTOs | Persists across many states/requests; very easy to accumulate |
| `conversationScope` | Within the flow execution's conversation, shareable across subflows | Minimal metadata truly needed across parent/child flows | Large data lives long and has broad visibility |
| HTTP session | Managed by the Servlet container/session infrastructure | Authentication and truly essential HTTP context | Can outlive the flow, incurring distributed/replication cost |

**Scope selection rule:** data purely for display should go into short-lived scopes or be rebuilt during rendering; data driving decisions across multiple steps should be kept in **compact summary form** in `flowScope`; data needed only on one screen should use `viewScope` when appropriate.

Avoid placing an entire display list into `conversationScope` just for convenient expression access from multiple places. Wider scopes mean a higher chance of holding objects longer than expected.

### 3.1. Before and After Choosing an Appropriate Scope

An approach prone to state bloat:

```xml
<on-start>
    <evaluate expression="catalogService.findAllProductsWithImages()"
              result="flowScope.products" />
    <evaluate expression="orderService.loadAggregate(orderId)"
              result="flowScope.order" />
</on-start>
```

In this example, the product list and order aggregate are kept in flow scope even though they are only displayed on one or two steps.

A leaner approach:

```xml
<input name="orderId" type="long" required="true" />

<on-start>
    <evaluate expression="checkoutService.createDraft(orderId)"
              result="flowScope.checkoutDraft" />
</on-start>

<view-state id="review" model="checkoutDraft">
    <on-render>
        <evaluate expression="checkoutReadService.loadSummary(checkoutDraft.orderId)"
                  result="requestScope.orderSummary" />
    </on-render>
    <transition on="confirm" to="confirm" />
</view-state>
```

`checkoutDraft` only stores user-editable data or selections that must persist across steps; `orderSummary` is solely for rendering. When the browser returns to the screen, the service re-reads the summary from the authoritative source.

In return, each render may require an extra query. You can mitigate this cost with optimized queries, caching with an appropriate TTL, or a small display DTO kept in `viewScope` if it genuinely needs to persist over the view lifecycle. Only benchmarking reveals the better option for a given application.

## 4. Designing Small Form Models Instead of Retaining JPA Entities

### 4.1. Pattern to Avoid Carrying Across the Whole Flow

```java
// Illustrative example of a heavy data model.
@Entity
public class Order {
    @OneToMany(mappedBy = "order")
    private List<OrderLine> lines;

    @OneToMany(mappedBy = "order")
    private List<PaymentAttempt> paymentAttempts;

    @ManyToOne
    private Customer customer;

    // There may be many more associations.
}
```

If this entity is placed directly into `flowScope`, `viewScope`, or a view-state model, the object graph can become huge, contain Hibernate proxies, depend on a persistence context, or accidentally expose data during binding/rendering. A getter invoked during rendering can also trigger unexpected lazy loading.

### 4.2. DTO Retaining Only What States/Transitions Need

```java
package com.example.checkout.flow;

import java.io.Serializable;

public final class CheckoutDraft implements Serializable {

    private static final long serialVersionUID = 1L;

    private Long orderId;
    private String shippingMethodCode;
    private String voucherCode;
    private Long expectedVersion;

    public CheckoutDraft() {
    }

    public Long getOrderId() {
        return orderId;
    }

    public void setOrderId(Long orderId) {
        this.orderId = orderId;
    }

    public String getShippingMethodCode() {
        return shippingMethodCode;
    }

    public void setShippingMethodCode(String shippingMethodCode) {
        this.shippingMethodCode = shippingMethodCode;
    }

    public String getVoucherCode() {
        return voucherCode;
    }

    public void setVoucherCode(String voucherCode) {
        this.voucherCode = voucherCode;
    }

    public Long getExpectedVersion() {
        return expectedVersion;
    }

    public void setExpectedVersion(Long expectedVersion) {
        this.expectedVersion = expectedVersion;
    }
}
```

This is **a small Java-serializable model** for common checkout fields. It holds no `Order`, images, product lists, `EntityManager`, or services. User-entered strings still require length limits and validation; `Serializable` does not guarantee valid data.

A service can load a fresh entity by `orderId` whenever a business action is needed:

```java
@Transactional
public CheckoutResult confirm(CheckoutDraft draft, UserPrincipal principal) {
    Order order = orderRepository.findById(draft.getOrderId())
            .orElseThrow(OrderNotFoundException::new);

    authorization.checkCanCheckout(principal, order);

    if (!order.getVersion().equals(draft.getExpectedVersion())) {
        throw new StaleCheckoutException();
    }

    order.selectShippingMethod(draft.getShippingMethodCode());
    order.applyVoucher(draft.getVoucherCode());

    return checkoutProcessor.confirmIdempotently(order, principal);
}
```

The `CheckoutResult`, `UserPrincipal`, repository, and exception types in the example are application abstractions, not built-in SWF APIs. The code shows where to place **authorization, data freshness, and idempotency** checks. This matters because slimming down the model forces the flow to reload the entity at action execution time.

### 4.3. Keeping DTO Structure Stable

- Use IDs, enums/codes, booleans, quantities, and form fields that truly need restoration.
- Avoid keeping entire database records when they can be reloaded by ID.
- Limit collections; when a collection is required, consider storing only selected IDs and capping the element count.
- Do not casually add a large field to a DTO that lives across multiple requests.
- Do not put Spring services, lazy proxies, connections, streams, or large buffers into the model.
- For uploads, store a **temporary file reference** or managed resource ID instead of keeping the whole `byte[]` in the flow. Temporary files need TTL, authorization checks, and cleanup.

**Do not turn the client into a trusted state store:** keeping just an ID in the flow and re-reading the DB is a sound optimization; stuffing the entire draft into HTML hidden fields to "save session memory" allows clients to tamper with data if unprotected. Critical actions must still validate data server-side.

## 5. Why Can Serialization Cause Latency or Errors?

**Serialization** converts an object graph into a form that can be copied/stored. **Deserialization** reconstructs the object graph from storage. When a repository/session infrastructure needs to serialize an execution, a large model increases:

1. **CPU** spent traversing the object graph, reading/writing fields, and producing byte streams.
2. **Temporary memory** for buffers, byte arrays, and intermediate objects; this can increase GC.
3. **Storage size** of snapshots/sessions or network transfer volume when using a shared store.
4. **Latency** when saving an execution after a request and restoring it before the next request.
5. **Error risk** when an object in the graph is not serializable or the class structure has changed.

Common errors include `java.io.NotSerializableException` with Java serialization, Hibernate lazy-loading errors, `ClassCastException`, or `InvalidClassException` after application classes change while old executions still exist. Not all of these occur in every configuration; they appear when code and the storage path actually traverse the affected parts.

**Distinguish three concepts:**

| Concept | Meaning | Notes |
|---|---|---|
| Java `Serializable` | Class allows Java object serialization, provided the whole graph is compatible | A single non-serializable nested field can still cause failure |
| Execution snapshot | Data enabling the repository to preserve/restore state at a point | May use different storage formats and copies depending on SWF configuration |
| HTTP session replication/passivation | Web infrastructure saving or transferring sessions | Does not imply every SWF request serializes the same byte count |

Thus, "the DTO implements `Serializable`" is a defensive step, not enough to claim an execution is safe for production snapshots/repositories. You must **test the actual save/restore path**.

## 6. Estimating Memory and Snapshot Impact

To build intuition, denote:

- `E` = number of concurrently active flow executions.
- `S` = average size of **one storable state copy** (estimate only).
- `N` = number of copies/snapshots concurrently retained per execution in the scenario under study.

If copies are independent and each is roughly size `S`, the estimated total payload size is:

\[
M_{\text{payload}} \approx E \times S \times N
\]

An assumed example of **1,000 executions**, each state copy **300 KiB**, averaging **3 stored copies**, requires roughly **879 MiB** for payloads under this simple model. Reducing state to **30 KiB** while keeping other assumptions drops the figure to around **88 MiB**.

This is an **illustrative estimate**, not a prediction of heap or Redis capacity for a specific system. Heap contains object references, overhead, metadata, GC, and temporary buffers; snapshots may share references, compress data, or not exist at the exact factor `N`. Some deployments store state directly in memory; others load/write sessions to a distributed store. Measure your actual configuration.

Do not optimize solely based on a DTO's JSON length: JSON payload, Java heap size, and repository byte stream are **three different measurements**.

## 7. Techniques to Reduce Payload Step by Step

### 7.1. Keep Source Data in the Business Store

Instead of:

```xml
<evaluate expression="orderService.loadOrderWithEverything(orderId)"
          result="flowScope.order" />
```

Prefer:

```xml
<evaluate expression="checkoutService.createDraft(orderId)"
          result="flowScope.checkoutDraft" />
```

When rendering, query only the information needed for the screen. When confirming, use the ID and version in the draft to reload the object and perform the transactional operation. This shrinks the serialized graph and clarifies which data belongs to flow scope versus the database.

### 7.2. Do Not Keep Entire Lists for Client Filtering/Selection

A pickup-location selection flow might present 5,000 service points. Do not store the entire list in `flowScope` and copy it to the view-state. Use server-side pagination or search:

```text
flowScope.deliveryChoice = "STORE_135"   # single selected code

GET /delivery-locations?q=...&page=2
→ returns a small page of results, with authorization and page size limits
```

Save the selected value and criteria needed for restoration, such as the current keyword or page if UX requires it. Looking up the list is an independent read operation; it does not need to be attached in full to the flow execution.

### 7.3. Manage Lifecycle of Obsolete Variables

Once the user leaves the "choose shipping method" step, a temporary quote result or old carrier list may no longer be useful. Place it in `requestScope`/`viewScope` when appropriate, or remove the variable from scope on an intentional transition.

For example, when you truly want to discard a value no longer needed in later steps:

```xml
<transition on="continue" to="review">
    <evaluate expression="flowScope.remove('temporaryQuotes')" />
</transition>
```

Remove it only after confirming subsequent transitions and views no longer need the variable. For forms where users go back to edit entries, you may need to keep a small draft or re-query rather than deleting user-entered data.

### 7.4. Optimize Data Crossing Subflows

A parent `checkout` flow does not need to pass the entire `Order` to `payment`. Pass minimal fields:

```xml
<subflow-state id="paymentStep" subflow="payment">
    <input name="orderId" value="flowScope.checkoutDraft.orderId" />
    <input name="expectedVersion" value="flowScope.checkoutDraft.expectedVersion" />

    <transition on="paid" to="success" />
    <transition on="cancelled" to="review" />
</subflow-state>
```

The subflow declares `<input name="orderId" type="long" required="true" />` and `<input name="expectedVersion" type="long" required="true" />`, then reloads what it needs. Upon completion, outputs should contain only the result ID or verified status. **A subflow has its own `FlowSession`**, so keeping the same heavy object graph in both parent and child makes live data harder to control.

### 7.5. Avoid Duplicating the Same Object Across Scopes

A misleading pattern:

```xml
<evaluate expression="checkoutService.loadSummary(orderId)"
          result="flowScope.summary" />
<evaluate expression="flowScope.summary"
          result="viewScope.summary" />
```

These may be two references to the same object within a single runtime, but when snapshot/session serialization occurs, cost depends on how the graph is serialized and object lifecycles. Another issue is that `flowScope.summary` persists after leaving the state.

If the summary is only for rendering, put it in request scope, or keep a single small copy in view scope. Avoid creating duplicate large DTOs merely for "convenient access".

### 7.6. Bound Strings, Collections, and File Uploads

Enforce size limits on form notes, selected item counts, free-text fields, and uploaded file counts. For uploads, after receiving the data, create a controlled storage handle such as `attachmentId` or `temporaryObjectKey`, and keep only the handle in the draft. The workflow must clean up temporary files when expired, cancelled, or completed.

## 8. Measure Actual Size Instead of Guessing

A useful measurement process has three layers: **single model**, **execution/snapshot**, and **operational level**.

### 8.1. Measuring Java Serialization Bytes of a DTO in Tests

The following utility uses only the Java standard library:

```java
package com.example.checkout.testutil;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.ObjectOutputStream;
import java.io.Serializable;

public final class SerializationSize {

    private SerializationSize() {
    }

    public static int bytes(Serializable value) throws IOException {
        ByteArrayOutputStream buffer = new ByteArrayOutputStream();
        try (ObjectOutputStream out = new ObjectOutputStream(buffer)) {
            out.writeObject(value);
        }
        return buffer.size();
    }
}
```

It can be used with a realistic `CheckoutDraft` fixture:

```java
CheckoutDraft draft = new CheckoutDraft();
draft.setOrderId(42L);
draft.setShippingMethodCode("STANDARD");
draft.setVoucherCode("WELCOME");
draft.setExpectedVersion(3L);

System.out.println("Draft serialized bytes = "
        + SerializationSize.bytes(draft));
```

The output is the **object stream size of that exact DTO**, not the size of the entire `FlowExecution`, Java heap size, or the bytes a production repository will write. This test helps compare before/after removing fields and catches `NotSerializableException` from nested objects early. Do not construct an overly simplistic "fake DTO" and treat it as production data.

### 8.2. Measuring on a Real Flow Execution

Create a scenario stepping through key states (start, form input, back/forward, entering a subflow, finish), then monitor at checkpoints:

| Metric | Why It Is Useful | How to Read |
|---|---|---|
| Execution/snapshot/session size on save | Determines actual payload | Based on the repository/session backend in use |
| Execution save and restore time | Reflects cost of creating/restoring state | Check p50, p95, p99, and errors, not just averages |
| Heap usage, allocation rate, and GC pauses | Detects pressure from graphs and byte buffers | Combine JFR, profiler, or JVM metrics |
| Active executions/session | Multiplier variable for total memory | Must observe peak and lifetime |
| Snapshots/execution and expiration rate | Shows cost of history/back support | Based on repository configuration |
| Query time to rehydrate DTO | Evaluates storage-for-I/O trade-off | Monitor DB latency, cache hits, query count |
| Continuation/stale execution error rate | Ensures optimization does not break UX | Test back, two tabs, expiration, retry |

When collecting metrics, record only necessary metadata such as flow ID, state ID, error type, and duration. Do not log entire forms or object graphs to measure size: doing so adds overhead and can leak personal data.

### 8.3. Measuring Under Realistic Load

A benchmark should have at least two groups:

- **Pre-optimization group:** current form models/entities, common user journeys, increasing concurrency.
- **Post-optimization group:** small draft, queries per view/action, same interaction mix, same repository config, and same DB.

Shape load around user behavior: some executions pause for a long time while others rapidly transition states. Firing continuous requests with no user "think time" between steps easily misses how many executions coexist in memory. Compare total latency, CPU/GC, storage bytes, and DB query counts to see where cost shifted.

## 9. Tuning Repository and Execution Storage

Shrinking the model usually yields greater impact than changing repositories, though storage settings still warrant review.

### 9.1. Snapshot History and Back Button Support

Some `FlowExecutionRepository` implementations store multiple snapshots so users can navigate back in a journey or handle postbacks. Keeping more snapshots usually costs more resources, whereas cutting too aggressively can prevent URLs with older execution keys from working as expected.

In Spring Web Flow 2.x configurations, options exist for **executions** and **execution snapshots** on the repository (e.g., `max-executions`, `max-execution-snapshots` in the appropriate config). Specific option names and declaration syntax must be verified against the XSD/documentation of the exact running version.

**Do not assume reducing snapshots is a free optimization.** Test: browser Back, refresh, double submit, two tabs in the same flow, expired forms, concurrent request handling, and designed recovery flows.

### 9.2. Running Across Multiple Nodes

If sessions/executions are stored on one node and the next request hits another node, the journey can lose state without proper session affinity or a shared store. When using session replication or Redis/shared sessions, large models increase network traffic and encode/decode time.

Using a shared store does not automatically fix `Serializable` errors or incompatibilities across class versions during rolling deployments. When model structures change while old executions still exist, test compatibility, expiration, and recovery policies.

### 9.3. Changing the Number of Concurrent Executions Retained

TTLs or execution limits can free resources faster, but must align with UX. A 40-minute multi-step application form has different needs than a few-second confirmation popup. Clearly communicate timeouts, provide intentional restart/draft recovery, and avoid unnecessary loss of user data.

## 10. Trade-Offs to Handle When Shrinking Models

| Technique | Primary Benefit | Trade-Off to Manage |
|---|---|---|
| Keep IDs, selection state, and version | Small object graph, fewer JPA dependencies | Re-querying on render/commit |
| Compact, `Serializable` form DTO | Smaller payload, easier state testing | Needs clear mapping and validation |
| `requestScope` for display data | Not carried across multiple steps | May require recomputation/reloading |
| Server-side pagination/search | Avoids holding thousands of items | Costs requests/queries during search |
| Cap snapshots as needed | Can reduce total state storage cost | Affects Back/refresh/history |
| Cache read-only data | Reduces queries during rehydration | TTL, invalidation, consistency |
| Store uploads outside flow, keep token | Avoids large binaries in session | Must manage lifetime and access control |
| Remove variables when no longer needed | Shrinks long-lived object graphs | Risk of data loss if user navigates back |

Do not apply every technique at once. For a small flow holding just a few strings and IDs, complex optimizations add code and queries for negligible benefit. Conversely, flows holding large entities, binary files, or thousands of records are strong candidates to measure and slim down first.

### 10.1. Latest Data or Data the User Viewed?

When reloading an entity from the DB at the final step, data may have been modified by someone else. Optimizing state can make concurrency issues more visible:

1. User A opens the flow at order version `v3`.
2. User B updates the order to `v4`.
3. User A confirms with a draft carrying `expectedVersion=3`.
4. The service detects the stale version and routes to a refresh/review branch instead of overwriting.

This is why small DTOs should retain a version or anti-stale token aligned with business policy, rather than keeping only `orderId` and silently accepting any change. If the flow requires an immutable business snapshot at confirmation time, store that snapshot in a dedicated business store rather than accidentally embedding the entire aggregate in `flowScope`.

### 10.2. Idempotency When Users Resubmit Requests

Sometimes a refresh or retry causes an action to run again. When stripping heavy state, do not lose the `idempotencyKey`, request ID, or business flag needed to prevent duplicate payments/orders. Keep only a small key in the flow, while commit state and idempotency guarantees belong in the DB/service.

## 11. Common Pitfalls and How to Diagnose Them

**Case A — SerializationException after adding a field to a form model.** Check whether the new field contains an `InputStream`, Hibernate proxy, service, or object missing `Serializable`. A `transient` field can exclude it from Java serialization, but use this only when the data can be safely recreated; do not mark fields `transient` indiscriminately to hide bugs.

**Case B — Heap grows with users paused on a view.** Check whether `flowScope` and `viewScope` are holding render lists, request caches, images, or files. Measure execution counts and snapshot age, then replace the data with small DTOs or paged queries.

**Case C — After optimization, DB queries spike.** The system may be reloading the same summary on every render. Inspect execution traces to see if render is called repeatedly due to validation failures or UI bugs; consider read-only caching, batch queries, or a small DTO living just long enough in `viewScope`.

**Case D — Flow breaks when the user hits the Back button.** Check repository snapshots, execution expiration, valid states, and variables cleared on transitions. Cutting snapshots or removing variables too early can break backward navigation.

**Case E — Errors occur only in a multi-server environment.** Compare session store settings, serializers, class versions, dependencies, and node routing. Local machines may keep objects in RAM and never exercise the production serialize/replicate path.

**Case F — Subflows get heavier as they run.** Check whether the parent flow passes a large graph to every child flow or keeps duplicate copies in `conversationScope`. Pass only IDs or small DTOs and restrict outputs when returning to the parent.

## 12. Hands-On Exercise: Optimizing a Checkout Flow

Suppose the current flow has:

```text
flowScope.order
  ├── customer (addressBook, preferences, ...)
  ├── lines[150] (product, images, categories, ...)
  ├── payments[30]
  └── history[500]

flowScope.shippingQuotes[500]
viewScope.orderCopy (copy for rendering)
```

Proceed in order:

1. **Measure baseline.** Run the flow through `cart → shipping → review → payment` with representative data. Record stored payload (if measurable from the repository), heap/GC, latency, and DB queries.
2. **Identify essential fields.** The flow must remember `orderId`, `shippingMethodCode`, `voucherCode`, `expectedVersion`, and whichever form inputs the user actually edits.
3. **Create a compact `CheckoutDraft`.** Make it `Serializable`, holding no entities or `List<OrderLine>`.
4. **Move display-only data.** Re-read the summary in `on-render` into `requestScope`, and paginate location or history lists if needed.
5. **Update subflow inputs.** `payment` receives ID + version and verifies authorization and status in the service.
6. **Test return paths.** Back, refresh, cancel, validation failure, concurrent update, two tabs, expired execution, and retry.
7. **Re-measure under the same load.** Compare bytes/state, save/restore time, heap, GC, p95/p99, and query count. Keep the optimization only when both performance and business behavior meet requirements.

An acceptable outcome might be: execution save/restore time drops and bytes/session drop, while transitions and confirmation results remain unchanged; the service detects stale data and prevents double submits. Not every metric has to decrease simultaneously, since part of the cost may shift to the DB.

## 13. Pre-Production Checklist

- [ ] Flows retain only IDs, selections, and models genuinely needed across requests; large lists have dedicated query mechanisms.
- [ ] `flowScope` and `conversationScope` contain no entity graphs, files, streams, services, or connections.
- [ ] Objects subject to serialization have been tested through the real repository/session path.
- [ ] `requestScope`, `viewScope`, and `flashScope` match their lifecycles; obsolete variables are cleaned up appropriately.
- [ ] Subflows accept only minimal inputs and return necessary outputs.
- [ ] Data reloaded from the DB still passes authorization, version, validation, and idempotency checks.
- [ ] Actual payload size, serialize/restore duration, GC, p95/p99, and concurrent executions have been measured.
- [ ] Browser Back, refresh, two tabs, validation errors, expired executions, and recovery have been verified.
- [ ] Snapshot/session store limits fit the journey and provide clear handling when a flow expires.
- [ ] Personal IDs, tokens, or sensitive form data are excluded from metric labels and serialized graph logs.

## 14. Takeaways

Reducing model size in Spring Web Flow starts with **designing data boundaries**: what is navigation state that must persist, what is business data that can be re-queried, and what is strictly for single-turn rendering. Small DTOs, appropriate scope selection, and passing IDs across subflows keep the object graph inside executions under control. Decisions on repositories, snapshots, and distributed sessions should be tuned strictly based on measurements and the Back/refresh requirements of real journeys.

Most importantly: **smaller payloads must never compromise correctness**. Every solution must preserve validation, authorization, stale-version checks, recoverability, and idempotency as users move through states, events, and transitions.

### References

- [Spring Web Flow Reference Manual – Flow Execution / Repository](https://docs.spring.io/spring-webflow/docs/2.5.x/reference/html/) – execution, conversation, snapshot, scope concepts, and system configuration.
- [Spring Web Flow API – FlowExecutionRepository](https://docs.spring.io/spring-webflow/docs/2.5.x/api/org/springframework/webflow/execution/repository/FlowExecutionRepository.html) – contract for saving/restoring flow executions.
- [Java Object Serialization Specification](https://docs.oracle.com/en/java/javase/17/docs/specs/serialization/) – object graphs, `Serializable`, and serialization requirements.
- [Java Flight Recorder Documentation](https://docs.oracle.com/en/java/javase/17/jfapi/) – runtime profiling tool for investigating allocations and GC.
