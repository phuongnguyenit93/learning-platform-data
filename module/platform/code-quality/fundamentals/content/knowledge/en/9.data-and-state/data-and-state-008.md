# Limiting Scope and Lifetime of State

In the **Data and State** chapter of the **CODE_QUALITY_FUNDAMENTALS** module, we examine a design decision with major impact on code quality: **where should a piece of state be visible, who owns it, and how long should it live?**

This module focuses on understanding the properties that make source code **reliable, understandable, and easy to change**. State placed in the wrong scope can make an operation's result depend on a previous request, leak data between users, make tests flaky, or cause threads to overwrite each other. Conversely, trying to eliminate all state can cause redundant recomputation, loss of essential information, and difficulty expressing business lifecycles.

A useful starting principle is:

> **Keep state in the smallest scope and for the shortest lifetime that still satisfies the requirements; state explicitly who owns reading, mutating, and ending that state.**

This is a principle to weigh against context, not a demand that every variable be a local variable.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish **data**, **mutable state**, **access scope**, **lifetime**, and **ownership**.
2. Choose appropriate locations for temporary data, per-request state, session state, object state, application state, or durable persisted state.
3. Explain why storing request information in fields of a shared service creates risks under concurrent processing.
4. Write Java code that passes inputs explicitly, limits local variables, and avoids unnecessary implicit state dependencies.
5. Identify when shared state is genuinely necessary and how to protect its invariants.
6. Manage the lifecycles of resources, caches, asynchronous data, and values tied to execution threads.
7. Design tests to detect state leaks, state living too long, state ending too early, or unsafe updates.

## 2. First: State, Scope, and Lifetime Are Not the Same Concept

**Data** consists of the values a program processes: orders, expiration dates, totals, customer IDs. **State** usually refers to data representing the current situation of an object or system, which can change over time: remaining warehouse stock, order progress, currently logged-in customer, total reserved amount.

An unchanging value can also describe a *state snapshot* at a point in time. What we need to analyze is **how that value is created, accessed, shared, modified, and discarded**.

### 2.1. Three Questions to Separate

| Concept | Core question | Example |
| --- | --- | --- |
| **Scope** | Which parts of code can access this variable name or reference? | A `subtotal` variable declared inside a method. |
| **Lifetime** | How long must the value or object continue to exist? | A cart may need to persist across multiple HTTP requests in one shopping session. |
| **Ownership** | Which component is responsible for creating, mutating, sharing, and ending the state? | A repository is responsible for persisting orders; a domain service coordinates order state transitions. |

In Java, the **lexical scope** of a local variable ends upon leaving its declaring block, yet **the object that variable referenced can continue living** if the reference was returned or stored elsewhere.

~~~java
import java.util.ArrayList;
import java.util.List;

static List<String> createSkuList() {
    List<String> result = new ArrayList<>(); // variable name used only inside the method
    result.add("SKU-100");
    return result; // caller continues holding a reference to the List object
}
~~~

Do not equate "local variable" with "object guaranteed to be destroyed right when the method returns." Java's garbage collector decides when to reclaim memory once an object becomes unreachable, and reclamation timing is not guaranteed to be immediate.

### 2.2. State Is Not Always Something to Eliminate

A loop counter, an in-progress transaction, or an order awaiting payment all serve legitimate purposes. Problems arise when scope and lifetime are **broader than needed**, or when **it is unclear who has permission to mutate**.

For example, an order total may be local data needed only for a single calculation. Yet the "paid" status must be durably stored so subsequent requests and processes know which step the order is currently at.

## 3. Matching Scope to Data Lifetime

The table below is a Java design reference framework, not a mandatory template for every application.

| Information kind | Usually appropriate scope and lifetime | Risk if kept too long or shared improperly |
| --- | --- | --- |
| Intermediate calculation variable | A single expression, block, or method invocation. | Old values affect the next calculation; hard to reproduce bugs. |
| Single HTTP request data | Passed via parameters, or a request context with controlled lifetime. | Request A's data leaks into Request B. |
| Active shopping cart | User session or durable storage tied to a cart identifier. | Cross-user leaks, lost carts when sessions end, accumulation of abandoned data. |
| Read-only configuration | `final` field or shared config object with an update policy. | Conflicting config versions; unclear when changes take effect. |
| Shared in-process counter/quota | Object with clear owner and synchronization mechanism. | Lost updates, race conditions, inconsistent state reads. |
| Business state needing to survive restarts | Database or durable storage per contract. | State lost on application restart or multi-node scaling. |
| Connections, streams, file handles | From opening until finished using, closed promptly. | Resource leaks, holding locks or connections longer than necessary. |
| Cached data | Bounded duration and size per policy. | Stale data, excessive memory consumption, unclear source of truth. |

The more places allowed to read and write a piece of state, the more clearly you must explain its **invariants**, **synchronization points**, **update timing**, and **recovery strategy** if an operation fails.

## 4. Keeping Temporary State in a Small Scope: Discount Calculation Example

Suppose the rule is: customers get a 10% item discount when using code `SAVE10`; without the valid code, there is no discount. Amounts are non-negative and computed in the smallest currency unit.

### 4.1. Using a Field for Data Needed Only in One Call

~~~java
final class MutableCheckoutService {
    private String lastCouponCode;

    CheckoutResult checkout(CheckoutRequest request) {
        lastCouponCode = request.couponCode();

        long discount = "SAVE10".equals(lastCouponCode)
                ? request.subtotalCents() / 10
                : 0;

        return new CheckoutResult(
                discount, request.subtotalCents() - discount);
    }
}
~~~

If `MutableCheckoutService` is an object shared across requests, the `lastCouponCode` field creates shared state **with no business reason**. It makes one request's outcome potentially depend on another request when two calls execute concurrently.

An example of a possible execution interleaving:

~~~text
Request A                    Request B
---------                    ---------
writes lastCouponCode=SAVE10
                             writes lastCouponCode=null
reads lastCouponCode=null
-> A gets no discount
~~~

In practice there are also cross-thread visibility issues because this field is unsynchronized. Even if the application currently runs single-threaded, unnecessary state complicates architectural changes and testing.

Do not add `synchronized` merely to protect a field that **should not exist in the first place**.

### 4.2. Passing Data Explicitly and Computing with Local Variables

Java 17+ example with `record`:

~~~java
import java.util.Objects;

record CheckoutRequest(long subtotalCents, String couponCode) {
    CheckoutRequest {
        if (subtotalCents < 0) {
            throw new IllegalArgumentException("Subtotal must be non-negative");
        }
    }
}

record CheckoutResult(long discountCents, long payableCents) {}

final class CheckoutService {
    CheckoutResult checkout(CheckoutRequest request) {
        Objects.requireNonNull(request, "request");

        long subtotal = request.subtotalCents();
        long discount = "SAVE10".equals(request.couponCode())
                ? subtotal / 10
                : 0;

        return new CheckoutResult(discount, subtotal - discount);
    }
}
~~~

Given the same input, the calculation yields the same output; no field remembers the prior request. `couponCode` may be `null`: calling `"SAVE10".equals(null)` returns `false`. Non-negative amounts are checked right when constructing `CheckoutRequest`; here we assume request objects are created only through the validated constructor.

The values `subtotal` and `discount` have meaning only within one calculation, making local variables the right choice. Not every method must be "pure," yet calculation logic independent of hidden state is generally **easier to test and easier to change**.

### 4.3. Testing How Two Requests Stay Isolated

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class CheckoutServiceTest {
    @Test
    void oneRequestDoesNotAffectTheNext() {
        CheckoutService service = new CheckoutService();

        CheckoutResult withCoupon = service.checkout(
                new CheckoutRequest(100_000, "SAVE10"));

        CheckoutResult withoutCoupon = service.checkout(
                new CheckoutRequest(100_000, null));

        assertEquals(10_000, withCoupon.discountCents());
        assertEquals(90_000, withCoupon.payableCents());
        assertEquals(0, withoutCoupon.discountCents());
        assertEquals(100_000, withoutCoupon.payableCents());
    }

    @Test
    void rejectsNegativeSubtotalAtConstruction() {
        assertThrows(IllegalArgumentException.class,
                () -> new CheckoutRequest(-1, "SAVE10"));
    }
}
~~~

The test shows that the revised service **does not retain information from a previous call**. However, this sequential test is not enough to prove that an implementation with shared fields is thread-safe. Concurrency risks need further analysis and appropriate testing.

## 5. Distinguishing Local Variables, Object Fields, and Shared State

In Java, these three ways of holding data carry different meanings.

### 5.1. Local Variables and Parameters

~~~java
static long finalPrice(long subtotal, long shippingFee) {
    long total = Math.addExact(subtotal, shippingFee);
    return total;
}
~~~

`subtotal`, `shippingFee`, and `total` belong to one invocation. If a method uses only local variables and touches no shared state, separate calls do not directly overwrite each other's variables.

Yet **a local reference can still point to a shared mutable object**. For example, a method taking a `List` and calling `list.add(...)` still mutates external data despite having no fields.

### 5.2. Object Fields

~~~java
final class OrderDraft {
    private long subtotalCents;

    void addItem(long priceCents) {
        if (priceCents < 0) {
            throw new IllegalArgumentException("Negative price");
        }
        subtotalCents = Math.addExact(subtotalCents, priceCents);
    }

    long subtotalCents() {
        return subtotalCents;
    }
}
~~~

Here the `subtotalCents` field is **purposeful state**: an order draft must remember its accumulated value across `addItem` calls. If the object is used by only one thread and not shared externally, this design can fit well.

If the same `OrderDraft` is shared and mutated across multiple threads, the code does not ensure concurrency safety. Having a field is not automatically wrong; you must define **who can hold a reference and when methods may be called**.

### 5.3. Static Fields

~~~java
final class PricingDefaults {
    static final long STANDARD_SHIPPING_CENTS = 30_000;
}
~~~

A primitive `static final` constant is **immutable** shared information in this example, reasonable when many places need to read the same policy value.

Conversely:

~~~java
final class RequestState {
    static String currentCustomerId; // Not tied to a specific request
}
~~~

A mutable `static` field like `currentCustomerId` lets multiple calls in the same class-loader scope race to read and write different customers' information. It also causes tests to interfere with one another unless state is cleaned up.

**Do not assume `static final` always creates an immutable object.** With `static final List<String>`, only the reference cannot be reassigned; list elements can still be added or removed if the object is a mutable list.

### 5.4. Quick Decision Table

| Data | Usually preferred location | Reason |
| --- | --- | --- |
| Intermediate result of one calculation | Local variable | Needs no sharing and has a short lifetime. |
| Current date used for rule evaluation | Parameter or injected clock object | Easy to test and avoids hidden time dependencies. |
| State of a specific draft | Field belonging to the draft object | State lives with the exact object responsible for it. |
| Stable, read-only configuration value | Shared immutable config object | Avoids unnecessary recreation and unifies usage. |
| Per-request state | Parameter / dedicated request object | Prevents mixing one request with another. |
| Shared counter needing updates | Component with clear owner and synchronization | Protects invariants when multiple callers mutate. |

## 6. When Shared State Is Necessary: Protecting Invariants

There are cases where state must span multiple operations, such as limiting reserved seats within a process. Then the goal is not deleting the field, but **restricting who can modify it and ensuring updates are consistent**.

Suppose we manage an in-memory quota on **one object**, with these conditions:

- `limit` is non-negative and set at creation.
- Each reservation has a positive quantity.
- Total `reserved` stays between 0 and `limit`.
- A reservation is accepted only if adding it does not exceed the limit.

### 6.1. Non-Atomic Two-Step Read-Then-Write Bug

~~~java
final class UnsafeQuota {
    private long reserved;
    private final long limit;

    UnsafeQuota(long limit) {
        this.limit = limit;
    }

    boolean tryReserve(long quantity) {
        if (reserved + quantity > limit) {
            return false;
        }
        reserved += quantity;
        return true;
    }
}
~~~

Besides lacking input validation and risking numeric overflow, this method has a concurrency bug: two threads both read `reserved` before writing, and both return true. For example, `limit = 10`, `reserved = 0`; each thread wants to reserve 7. Both see enough room.

If one thread overwrites the other's result, the field may show 7 yet **both reservations were accepted**; the system promised 14 seats when only 10 existed.

### 6.2. Encapsulating Updates and Synchronizing the Right Scope

~~~java
final class ReservationQuota {
    private final long limit;
    private long reserved;

    ReservationQuota(long limit) {
        if (limit < 0) {
            throw new IllegalArgumentException("Negative limit");
        }
        this.limit = limit;
    }

    public synchronized boolean tryReserve(long quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }

        // Invariant: 0 <= reserved <= limit.
        // Subtraction runs only on two non-negative values,
        // and reserved never exceeds limit.
        if (quantity > limit - reserved) {
            return false;
        }

        reserved += quantity;
        return true;
    }

    public synchronized long reserved() {
        return reserved;
    }
}
~~~

`synchronized` protects the entire **check-and-update** operation on the same object, not just individual reads or writes. Given the stated preconditions and invariants, `limit - reserved` is non-negative and cannot overflow `long`; the post-check addition also cannot exceed `limit`.

Usage:

~~~java
var quota = new ReservationQuota(10);
boolean first = quota.tryReserve(7);   // true
boolean second = quota.tryReserve(7);  // false
long used = quota.reserved();          // 7
~~~

**Limitations of this example:** this is only an in-memory quota inside one Java instance. It does not handle process restarts, multiple application instances, database updates, or reservation rollbacks. In multi-node systems or when data must endure, consistency mechanisms belong **where the true state is stored**, such as database transactions or atomic conditional updates.

### 6.3. Why `AtomicLong` Alone Is Not Always Enough

Replacing `reserved` with `AtomicLong` makes a single addition atomic, yet "**read state -> check threshold -> add**" remains a compound operation. Splitting it into `get()` followed by `addAndGet()` without coordination still allows two threads to pass the check simultaneously.

You can use a compare-and-set loop with proper conditions, or `synchronized` as above. The choice depends on performance needs, contention, sharing scope, and maintainability. **Protect the full invariant, not just individual assignments.**

## 7. Data Immutability: Reducing Synchronization Needs Where Possible

Not all data must be mutated in place. When consumers need a result from a specific instant, an **immutable snapshot** is usually easier to reason about than sharing a mutable collection.

### 7.1. Do Not Return an Internal Mutable Collection Directly

~~~java
final class Cart {
    private final java.util.List<String> skuIds =
            new java.util.ArrayList<>();

    java.util.List<String> skuIds() {
        return skuIds; // Callers can add/remove without Cart's control
    }
}
~~~

Returning the internal mutable list directly lets callers alter state without going through `Cart`'s rules. Then it becomes very hard to know **who owns the changes**.

### 7.2. Creating a Snapshot with a Clear Contract

~~~java
import java.util.List;
import java.util.Objects;

record CartSnapshot(List<String> skuIds) {
    CartSnapshot {
        skuIds = List.copyOf(Objects.requireNonNull(skuIds, "skuIds"));
    }
}
~~~

~~~java
var original = new java.util.ArrayList<String>();
original.add("SKU-100");

var snapshot = new CartSnapshot(original);
original.add("SKU-200");

// snapshot.skuIds() contains only "SKU-100".
// snapshot.skuIds().add("SKU-300") throws UnsupportedOperationException.
~~~

`List.copyOf` produces a list that cannot be modified via the list API and does not depend on later edits to `original`. In this example, the `String` elements are also immutable.

**Scope of guarantee:** if the list holds **mutable** objects, `List.copyOf` does not automatically deep-copy each object. A `record` also does not automatically make the entire object graph immutable. When a fully independent snapshot is required, decide how elements are copied or encapsulated too.

### 7.3. Distinguishing `final` and Immutable

`final` on a reference variable only prevents reassigning that variable, not mutating the referenced object:

~~~java
final java.util.List<String> items = new java.util.ArrayList<>();
items.add("SKU-100"); // Valid: final reference, List is still mutable.
~~~

Immutability helps when sharing data, yet carries the cost of copying and retaining multiple versions in memory. For large, frequently changing data, weigh ownership models, data structures, or suitable synchronization mechanisms.

## 8. Resource Lifetime: Short and with Clear Endpoints

A stream, database connection, lock, or file handle is unlike ordinary data objects. Dropping references to a variable **does not mean external resources outside the JVM are freed immediately**.

### 8.1. Reading Files and Closing Resources Promptly

~~~java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

static String firstLine(Path file) throws IOException {
    try (var reader =
                 Files.newBufferedReader(file, StandardCharsets.UTF_8)) {
        return reader.readLine();
    }
}
~~~

`try-with-resources` guarantees calling `close()` upon exiting the block, including on `return` or when an exception occurs. That aligns resource lifetime with usage scope. In practice, closing can still throw exceptions; Java provides *suppressed exceptions* when diagnosing such failures.

### 8.2. Do Not Store Short-Lived Resources in Long-Lived Fields

If a shared service opens a connection in its constructor and holds it indefinitely without lifecycle management, it risks expired connections, connection pool exhaustion, or hard recovery after outages. In applications using a connection pool, a borrowed `Connection` normally must be closed/returned to the pool per contract immediately after use.

**Never rely on the garbage collector to close connections, streams, or business resources.** Resources need explicit completion points tied to a specific transaction, read, or unit of work.

### 8.3. Too Short a Lifetime Also Causes Bugs

If you close a stream right before returning an object that still needs to read from that stream, consumers may fail because the resource is already closed. Likewise, ending a transaction before all updates requiring atomicity finish can break behavior.

Therefore, "as short as possible" must mean **the shortest lifetime that still suffices for the committed behavior**.

## 9. Caches: State Outliving Computation in Exchange for Performance

A cache stores prior results to reduce repeated queries or computations. Unlike local variables, a cache is deliberately kept across calls and may be shared.

A sound cache must answer at least five questions:

1. **What is the source of truth?** When the cache diverges from underlying data, which wins?
2. **What is the cache key?** Does it sufficiently distinguish user, currency, region, policy version, or other factors affecting the result?
3. **When does it become invalid?** Does data expire via TTL, update events, or explicit eviction?
4. **Where is the size bound?** Is there a max item count, memory cap, or eviction policy?
5. **Who may update it?** Is concurrent access protected, and are newer entries protected from being overwritten by stale ones?

For example, caching shipping fees solely by `productId` will fail if fees also depend on province and policy version. The same SKU for two users in two regions may require two different results.

### 9.1. TTL Does Not Solve Everything by Itself

TTL (*time to live*) defines how long before a cached item is considered expired. TTL shrinks the staleness window, yet within the valid window stale results can still be served. Practical TTL values must follow business consistency requirements.

For inventory or payment limits, many decisions must re-verify **at a source capable of atomic updates**, rather than relying solely on a potentially stale cache.

### 9.2. Shared Caches Need User Boundaries

If cached data holds per-account information, cache keys and access policies must prevent serving another user's data. An unbounded `static Map<String, Object>` cache with no expiration rules can both leak information and retain memory indefinitely.

In-memory caches are not inherently durable: on process restart, data may be lost. Using only a cache to hold state that must never be lost will cause bugs.

## 10. Request, Session, and Persisted State

These three lifetimes are frequently confused in web applications.

### 10.1. Single-Request Data

Data such as search filters, a submitted coupon code, or query parameters usually need to live only for one request. A simple approach is passing them via DTOs, parameters, or a lifecycle-managed context object.

A service shared across multiple requests **must not stash `currentUserId` in a mutable field**, because requests can run concurrently or interleave.

### 10.2. Session Data

An active shopping cart or temporary choices may need to span multiple requests. You must define **when the session ends**, expiration rules, storage limits, and behavior when a session becomes invalid.

In particular, never assume "one session = one Java thread": servers normally use thread pools, and consecutive requests from the same user can be served by different threads.

### 10.3. Data That Must Endure Long-Term

Order status, financial transactions, and payment history typically must be saved in durable storage. For this kind of data, lifetime exceeds that of a Java object or server process.

An important update decision usually needs a **transaction boundary** and conflict rules. A `synchronized` field in a JVM cannot replace database transactions when an application runs across multiple instances or restarts.

## 11. Execution Threads and Async Work: Do Not Let Hidden State Stray

### 11.1. `ThreadLocal` Is Bound to a Thread, Not Automatically to a Request

`ThreadLocal<T>` gives each thread its own value, yet knows nothing about request lifecycles. In servers using thread pools, one thread can be reused across many requests.

If used to carry short-lived metadata, cleanup must be managed explicitly:

~~~java
final class TraceContext {
    private static final ThreadLocal<String> TRACE_ID = new ThreadLocal<>();

    static void withTrace(String traceId, Runnable action) {
        TRACE_ID.set(traceId);
        try {
            action.run();
        } finally {
            TRACE_ID.remove();
        }
    }

    static String currentTraceId() {
        return TRACE_ID.get();
    }
}
~~~

`remove()` inside `finally` prevents values from old work from lingering on a reused thread. This example illustrates lifecycle management, not a recommendation to put all business data in `ThreadLocal`.

**Note:** plain `ThreadLocal` **does not automatically propagate values** to other threads used by `CompletableFuture` or executors. When tasks need metadata, prefer passing data explicitly via parameters, or use framework context-propagation mechanisms with clear rules.

### 11.2. Async Work Can Outlive the Request

~~~java
// Idea: create an immutable data packet dedicated to background work.
record EmailJob(String recipient, String orderId) {}

static java.util.concurrent.CompletableFuture<Void> sendLater(
        EmailJob job,
        java.util.concurrent.Executor executor) {
    return java.util.concurrent.CompletableFuture.runAsync(
            () -> sendEmail(job), executor);
}
~~~

In this example, `sendEmail(job)` is a placeholder method. The key point is that background work should receive **the exact data it needs**, with appropriate ownership and lifetime. Do not hold a direct reference to a request object containing resources or data valid only during the HTTP thread.

You must decide who monitors completion, timeouts, cancellation, retries, and recovery if the process dies before the work finishes. An in-memory `CompletableFuture` does not guarantee execution after an application restart; critical work may need a durable queue or other persistence mechanism.

## 12. State Transition Timing and Business Invariants

Scope and lifetime become especially critical when a system manages **business-meaningful states**.

Suppose an order has statuses `CREATED`, `PAID`, and `CANCELLED`. The specification may allow only:

~~~mermaid
stateDiagram-v2
    [*] --> CREATED
    CREATED --> PAID: payment succeeded
    CREATED --> CANCELLED: valid cancellation
    PAID --> [*]
    CANCELLED --> [*]
~~~

If business rules allow refunds after payment, add corresponding states and transitions; the diagram above illustrates only a simple spec, not a complete model for every commerce system.

During implementation, distinguish:

- **Local state:** the result of checking "eligible for payment?" inside a single call.
- **Persisted state:** whether the order is currently `PAID` or `CANCELLED`.
- **Event:** "payment succeeded" is information about a transition that occurred.
- **Invariant:** an order already `CANCELLED` must not accidentally transition to `PAID` if the spec forbids it.

If multiple requests modify the same order concurrently, checking state then updating must be synchronized **where final state is stored**. Each request constructing a valid local object is not enough to uphold invariants when both read the same stale version.

## 13. Common Bugs When Scope and Lifetime Mismatch

| Symptom | Possible cause | How to investigate and fix |
| --- | --- | --- |
| User B receives results containing User A's data. | Shared service stores request data in a field, or cache uses the wrong key. | Trace where state is held, convert request data into parameters, inspect cache keys and access checks. |
| Tests pass alone but fail when run as a suite. | Mutable `static` variables, singleton test fixtures, or unreset caches. | Isolate data, clarify fixture lifecycle, limit shared state. |
| Two operations both report success while exceeding a quota. | Non-atomic check-then-update. | Identify invariants, synchronize at the right scope, or use transactions/atomic updates. |
| Config changed, yet app still uses old values. | Cache lacks invalidation or snapshot lives too long. | Define effective timing, versioning, and refresh mechanisms. |
| Memory grows steadily over long uptime. | Unbounded shared collections, uncleaned listeners/`ThreadLocal`. | Inspect retained references, apply bounds, and clean up per lifecycle. |
| File read or query fails because resource is closed. | Resource closed before consumer finishes processing. | Redesign resource ownership; keep scope open long enough for the operation. |
| A background task lacks required data. | Data lived only in the ended thread or request. | Pass an input snapshot and define task lifetime. |
| Data disappears after restart. | Critical state stored only in instance memory or cache. | Move state needing durability into a suitable persistent store. |

**One symptom can have multiple causes.** Before restructuring code, trace the real data flow and where mutations actually originate.

## 14. When to Narrow vs. When to Keep State Longer?

Do not treat "short lifetime" as an absolute optimization.

| Choice | Benefits | Costs or risks |
| --- | --- | --- |
| Local variables / low-side-effect functions | Clear input–output, minimal cross-call interference. | May require recomputation; cannot preserve progress across operations. |
| Immutable snapshots | Easy to share and compare versions. | Memory and copy overhead; can become stale. |
| Per-object state | Clearly models an entity's or task's lifecycle. | Must control who holds references and who may mutate. |
| In-process shared state | Fast updates, avoids multiple copies. | Synchronization, contention, order dependence, lost on restart. |
| Cache | Cuts recomputation or external service calls. | Needs invalidation, bounds, security, and consistency rules. |
| Durable persistence | Survives restarts, accessible across processes. | Transactions, latency, schema, conflicts, and operational complexity. |

For rarely changing config, keeping a shared immutable object cuts allocations while staying easy to reason about. For temporary variables in a simple calculation, turning them into fields just to "reuse memory" rarely yields meaningful benefits compared to maintenance and concurrency costs.

The goal is **the right lifetime and the right ownership**, not minimizing field counts at all costs.

## 15. Process for Designing and Reviewing State

When encountering a new mutable field, cache, or global variable in a pull request, ask in sequence:

**Step 1 — Identify meaning.** What does the value represent? Is it temporary data, business state, or a resource? What invariants must hold?

**Step 2 — Determine required lifetime.** Is the data needed only until the end of the calculation, end of request, end of session, end of background work, or across application restarts?

**Step 3 — Identify the owner.** Who creates it? Who reads it? Who mutates it? Who cleans it up? If multiple parties mutate, is there one authoritative place enforcing update conditions?

**Step 4 — Determine access scope.** Can a `static`/field be turned into a parameter or local variable? Should a snapshot or result value be returned instead of letting callers mutate an internal collection?

**Step 5 — Analyze concurrency and failures.** Can two operations touch the state at once? Are atomicity, rollback, idempotency, retries, or crash recovery needed?

**Step 6 — Choose appropriate evidence.** Request-isolation tests, invariant checks, concurrency tests, and storage integration tests. Where relevant, monitor cache size and open resource counts.

**Step 7 — Assess cost of change.** Are state-maintenance rules clear enough for others to edit safely? Was a complex abstraction or synchronization layer added just to solve a temporary variable?

### 15.1. Example Reasoning in a Code Review

> "`couponCode` belongs to each request and is used only when calculating the discount. Storing it in a `CheckoutService` field lets requests interfere with one another. I passed `CheckoutRequest` into the method, computed `discount` locally, and returned the result. Testing two consecutive requests with different codes protects independence; the calculation flow no longer holds hidden state requiring synchronization."

That argument states **the exact data scope, the root cause of the potential bug, and verification evidence**. It is far more useful than a generic "don't use fields."

## 16. Case Study Exercise

A ticket booking system deploys three application instances. Each instance has a `static int remainingSeats = 100` variable. On a purchase request, the service reads `remainingSeats`; if seats remain, it subtracts and returns success. The application occasionally restarts to deploy new versions.

**Questions:**

1. What problem occurs if two requests hit the same instance concurrently?
2. What problem occurs if two requests are handled by two different instances?
3. What happens to `remainingSeats` after an instance restarts?
4. Where should ticket inventory state live and what update properties are needed?
5. Which data should stay in local variables of a single request?

**Analysis hints:**

- On the same instance, two threads can read the same value and update non-atomically. `static` does not make "check then subtract" safe.
- Instances hold separate copies, so there is no unified seat count. `synchronized` per JVM does not solve the cross-instance problem across three instances.
- After a restart, the field resets, losing sold-count state; relying on it can oversell seats.
- True inventory state should reside in durable storage offering **atomic conditional updates** or proper transactions/locks. Design duplicate-request prevention and recovery when payment fails.
- Requested ticket IDs, requested quantity, and temporary check results for a single request can live locally, while the decision to record a ticket sale must be confirmed at the authoritative data source.

## 17. Daily Application Checklist

- [ ] I know which rule each piece of state serves and which invariants it must uphold.
- [ ] Access scope and lifetime of state are determined separately, not inferred from variable syntax.
- [ ] Values used in a single calculation stay local or are passed as parameters where suitable.
- [ ] Request data is not stored in mutable fields of shared services.
- [ ] Shared objects have clear contracts on mutability and ownership.
- [ ] Returned collections or objects do not accidentally permit mutating internal state.
- [ ] When mutable state must be shared, check-and-update operations protect **full invariants**.
- [ ] Single-process, multi-process, and survival-across-restart requirements have been considered.
- [ ] Caches have proper keys, expiration/invalidation policies, and size bounds.
- [ ] `ThreadLocal` or temporary contexts are cleaned up promptly, especially with thread pools.
- [ ] Async jobs receive sufficient data and have completion, retry, or recovery policies.
- [ ] Streams, connections, and off-JVM resources have explicit closing points.
- [ ] Tests verify no cross-call state leaks as well as risky concurrency/data constraints.

## 18. Conclusion

**Limiting scope** reduces how many places can affect state. **Limiting lifetime** prevents stale data, resources, and user info from lingering beyond need. **Clear ownership** defines who may change state, who protects invariants, and who ends the state.

In **CODE_QUALITY_FUNDAMENTALS**, these are crucial design decisions for making code **reliable, understandable, and easy to change**. Prefer local variables and explicit parameters for short-term computations; use object state, caches, or durable persistence when business rules genuinely require them; and when sharing mutable state, protect invariants right at the boundary where data is owned. Good design does not eliminate state—it makes **state's lifetime and responsibilities visible, testable, and maintainable**.
