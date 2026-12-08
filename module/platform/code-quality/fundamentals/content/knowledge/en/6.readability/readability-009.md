# Avoid Hiding Side Effects Behind Misleading Names or Expressions

A method named `calculateTotal()` looks like it merely computes an amount, yet writes a discount record into the database. A method `isEligible()` looks like a condition check, yet reserves inventory. An expression `stream().peek(...).findFirst()` may execute fewer side effects than the author expected. Such code is hard to read because readers have to guess **what the program actually changes**.

In the **Readability** chapter of **CODE_QUALITY_FUNDAMENTALS**, this lesson focuses on making *side effects* explicit in names, statement structure, and responsibility boundaries. This supports the module's goal: understanding the properties that determine whether source code is **reliable, easy to understand, and easy to change**. Readable code lets maintainers tell which values are purely computed, which data is read, which state may mutate, and in what order mutations occur.

## Learning Objectives

After this lesson, you can:

1. Identify direct and indirect side effects in Java code.
2. Spot mismatches between **method names** and **actual behavior**, especially in query-looking methods.
3. Explain why placing side effects inside conditional operators, complex expressions, Streams, or Optionals makes programs hard to predict.
4. Separate **computation, validation, and decision** from **executing state-changing actions** when appropriate.
5. Design names, statement sequences, and tests that clearly surface observable changes.

## 1. What Are Side Effects and Why Do They Matter for Readability?

A **side effect** is an observable effect beyond the value returned by an expression or method. In Java programming, this can include:

- Mutating object fields, shared variables, collections, or caches.
- Writing to a database, creating/deleting files, or sending state-changing HTTP requests.
- Sending emails, notifications, payments, or publishing messages.
- Writing logs, updating metrics, or incrementing counters.
- Mutating an object passed by reference.

Even a read-only database or file lookup is an **interaction with the external environment**: results can vary across calls, latency can be significant, and I/O exceptions can be thrown. It may not be a *domain state mutation*, yet it is not a pure computation depending solely on parameters.

Contrast example:

```java
// Computes result purely from inputs; mutates no external object state.
static long calculateSubtotal(long unitPrice, int quantity) {
    if (unitPrice < 0 || quantity < 0) {
        throw new IllegalArgumentException("Negative price or quantity");
    }
    return Math.multiplyExact(unitPrice, quantity);
}

// Mutates state outside the method: has a side effect.
void saveOrder(Order order) {
    orderRepository.save(order);
}
```

`calculateSubtotal` is a pure calculation with respect to its inputs (the overflow exception from `Math.multiplyExact` is also determined solely by inputs). `saveOrder` intentionally writes data. Both can be good code when **readers can tell the behavior type from the name and call site**.

Side effects are **not inherently bad**: systems must persist orders, deduct inventory, and send notifications to deliver value. Trouble arises when they are hidden, happen at unexpected moments, or execute more or fewer times than intended.

### Three Questions When Reading a Call

When seeing `service.method(argument)`, ask:

1. Which state does this method **read or mutate**?
2. If it mutates state, **when does the change occur, how many times**, and can it fail mid-way?
3. Do the name, return type, and placement in the flow **reflect that expectation**?

If answers require opening a chain of nested methods, the code may be hiding side effects.

## 2. Names Must Reflect Observable Behavior

Method names make a promise to readers. Verbs like `is`, `has`, `find`, `calculate`, and `format` create expectations of checking, reading, or computing. Verbs like `save`, `update`, `reserve`, `send`, `charge`, `delete`, and `publish` warn of potential side effects.

### Example: `isReadyToShip()` Quietly Reserves Inventory

```java
// Name suggests a check, yet implementation mutates state.
boolean isReadyToShip(Order order) {
    if (!inventory.reserve(order.sku(), order.quantity())) {
        return false;
    }
    notifications.sendReserved(order.customerEmail());
    return true;
}

if (isReadyToShip(order) && fraudService.isApproved(order)) {
    shipmentService.schedule(order);
}
```

In the `&&` expression above, Java evaluates the left operand first. If `isReadyToShip` returns `true`, stock is reserved and a notification may already be sent **before** fraud checking runs. If `fraudService.isApproved(order)` returns `false`, shipment scheduling skips, yet two prior side effects have already occurred.

The danger is that `isReadyToShip` and its placement inside an `if` make readers assume both sides are pure checks. A maintainer might reorder operands, call the method twice during debugging, or retry the block without seeing the risk.

### Separating Decisions from Actions

```java
void prepareShipment(Order order) {
    if (!fraudService.isApproved(order)) {
        return;
    }

    // Inventory mutation is explicit in the control flow.
    Reservation reservation =
            inventory.reserve(order.sku(), order.quantity());

    // Subsequent side-effecting calls all have active command names.
    shipmentService.schedule(order.id(), reservation.id());
    notifications.queueReservationNotice(order.id());
}
```

This example treats `inventory.reserve` as an **atomic reservation command**: it returns a `Reservation` or throws if insufficient stock exists. Note that clear statement ordering **does not automatically provide cross-system transactions across inventory, shipping, and notifications**. If a later step fails, the application still needs consistency policies, compensation, retries, or an outbox.

The readability gain is that **readers clearly see state-changing steps and their ordering**. Business changes also land in the right spot: if a new check is needed before reserving inventory, maintainers know exactly where to add it.

### Naming Table Matching Behavior Expectations

| Misleading name | Actual behavior | Clearer name or organization |
| --- | --- | --- |
| `getNextOrderId()` | Increments and persists an ID counter. | `allocateOrderId()` or `reserveNextOrderId()`. |
| `calculateDiscount()` | Computes discount **and consumes** voucher. | `calculateDiscount()` to compute, `redeemVoucher()` to consume usage. |
| `isCustomerValid()` | Checks and auto-fixes customer profile. | `validateCustomer()` to check, `normalizeAndSaveCustomer()` to fix/save. |
| `findOrCreateAccount()` | Reads or creates a new record. | Keep `findOrCreate` if contract states creation; never rename to `findAccount()`. |
| `loadReport()` | Reads from disk and uploads data elsewhere. | Split `loadReport()` and `uploadReport()`. |
| `checkAndSend()` | Both checks and sends notification. | Split `canSend()` and `sendNotification()` if domain boundaries allow. |

Naming conventions are not absolute laws. APIs like `getOrCreate`, `computeIfAbsent`, and `saveAndFlush` can be completely valid when callers clearly understand their contracts. What matters is that **names and public documentation never turn side effects into surprises**.

## 3. Separating Queries and Commands: Command–Query Separation

A useful guideline is **Command–Query Separation (CQS)**:

- **Query:** answers a question about data without intentionally mutating business state.
- **Command:** asks the system to perform a state change; its name makes the action explicit.

Example with a ticketing service:

```java
interface SeatStore {
    int remainingSeats(String eventId);              // Reads state.
    boolean reserveSeats(String eventId, int count); // Mutates state.
}

final class TicketService {
    private final SeatStore seats;

    TicketService(SeatStore seats) {
        this.seats = java.util.Objects.requireNonNull(seats);
    }

    boolean canBook(String eventId, int count) {
        return count > 0 && seats.remainingSeats(eventId) >= count;
    }

    boolean book(String eventId, int count) {
        if (count <= 0) {
            throw new IllegalArgumentException("Count must be positive");
        }
        return seats.reserveSeats(eventId, count);
    }
}
```

`canBook` performs a read; `book` executes a command. Having `book` return `boolean` to report success does not turn it into a query: **a command can still return a status code, identifier, or receipt** in a real API. CQS is a design guideline to reduce surprising side effects in method organization, not a demand that every command return `void`.

**Correctness boundary:** `canBook()` reflects seat availability only at **the instant it was read**. Two concurrent requests could both receive `true`; hence `reserveSeats` must atomically check and update remaining seats in the data store. Never treat a pre-check query as a booking guarantee.

Method-level CQS is also not **CQRS** (Command Query Responsibility Segregation), an architectural pattern separating read and write paths at the system level. You do not need CQRS to name queries and commands clearly in a small Java application.

### When Splitting Is Unnecessary

An operation with unified business meaning can both mutate state and return a result. For example, `inventory.reserve(...)` reserves stock and returns a reservation ID in one transaction. Splitting it into `hasStock()` followed by `decreaseStock()` can introduce race conditions and force callers to coordinate multiple steps.

The aim is making **effect boundaries** clear, not breaking an atomic operation into multiple functions just to make methods look smaller.

## 4. Side Effects Hidden in Conditional Expressions

Operators `&&`, `||`, and `?:` allow concise logic. Yet when one operand writes state, **condition evaluation** simultaneously determines **whether the side effect runs**.

Example:

```java
if (isValid(order) && repository.save(order) != null) {
    audit.logCreated(order.id());
}
```

`repository.save` writes data while embedded inside a check-like condition. Readers must trace both the return value and the hidden write to see why some records are persisted and others are not.

Linear code is easier to follow:

```java
if (!isValid(order)) {
    return;
}

Order savedOrder = repository.save(order);
audit.logCreated(savedOrder.id());
```

The second snippet clarifies when order persistence and audit logging happen. If `repository.save` can return `null` under its real contract, handle missing results explicitly rather than assuming it always succeeds. When `save` can throw or must share a transaction with auditing, design consistency explicitly.

### Evaluation Order and Short-Circuiting

In Java, `&&` and `||` are **short-circuit** operators: the right operand is skipped once the left operand determines the result.

```java
if (isInStock(item) && sendPromotionEmail(customer)) {
    // ...
}
```

If `isInStock(item)` returns `false`, the email is not sent. If someone reorders operands to “optimize” without realizing `sendPromotionEmail` has side effects, the program may start emailing customers for out-of-stock items.

Calling side-effecting functions inside conditions also makes logging or debugging unsafe: evaluating the same call again to inspect its value can trigger the action a second time.

### Assigning or Incrementing Inside Conditions

```java
int index = 0;
while (index++ < records.size()) {
    process(records.get(index - 1));
}
```

This may work for a stable `records` list, yet readers must mentally track that `index++` yields the **previous value** before incrementing. For indexed iteration, a standard `for` loop states intent much more clearly:

```java
for (int index = 0; index < records.size(); index++) {
    process(records.get(index));
}
```

Not every `++` or assignment in a condition is wrong. For example, `while ((line = reader.readLine()) != null)` is a familiar stream-reading idiom. Still, it mutates `line` and performs I/O together; make sure readers recognize the idiom and choose it deliberately, especially in branched code.

## 5. Streams: Avoid Using `peek` to Drive Business Side Effects

Java Streams are a prime example because intermediate operations like `map`, `filter`, and `peek` use **lazy evaluation**. A pipeline typically does not run until a *terminal operation* is invoked, and terminal operations can **short-circuit**.

Dangerous example:

```java
boolean hasOverdue = invoices.stream()
        .peek(invoice -> repository.markReviewed(invoice.id()))
        .anyMatch(Invoice::isOverdue);
```

Readers might think all invoices are marked “reviewed” before checking for overdue ones. In fact, `anyMatch` can stop at the very first overdue invoice, so only a subset of invoices may pass through `peek`. Using side effects inside `peek` can also behave unexpectedly when pipelines change, data sources vary, or parallel streams are used.

If the requirement is **marking all invoices as reviewed**, express it as an independent business step:

```java
for (Invoice invoice : invoices) {
    repository.markReviewed(invoice.id());
}

boolean hasOverdue = invoices.stream()
        .anyMatch(Invoice::isOverdue);
```

Now readers clearly see the state-writing step and the query step. If `markReviewed` fails mid-loop, a partial set of invoices may already be marked; that is a transactional problem to solve per contract, not something Stream syntax or `for` loops resolve automatically.

### What Roles Do `map`, `filter`, and `peek` Have?

| Operation | Readable intent | Risk when hiding side effects |
| --- | --- | --- |
| `map` | Transform each element into another value. | Writing DB/sending notices during mapping may be skipped if elements are unconsumed. |
| `filter` | Select elements matching a condition. | Mutating state inside a predicate makes filtering depend on call order. |
| `peek` | Inspect elements flowing through, mainly for debugging. | Should not be relied upon for mandatory effects across all elements. |
| `forEach` | Perform an action on traversed elements. | Actions are explicit, though parallel streams introduce ordering and thread-safety issues. |
| `findFirst`, `anyMatch`, `limit` | May process only part of the source. | Side effects in intermediate steps are not guaranteed to run on every item. |

For “send a notification to each customer”, a loop calling `notificationService.send(...)` can make exception handling and per-item success/failure tracking much clearer than a nested transformation pipeline. For “convert a list into display data”, pure Streams are usually very readable.

## 6. `Optional` and Fallback Expressions with Effects

`Optional` models presence or absence cleanly, yet can be misused to conceal state-mutating operations.

### `orElse` Evaluates Its Argument Eagerly

```java
User user = optionalUser.orElse(userRepository.createGuest());
```

In Java, the argument to `orElse(...)` is evaluated **before `orElse` is called**. Consequently, `createGuest()` can execute and persist a guest record **even when** `optionalUser` already holds a valid `User`. This side effect is easy to miss when skimming the line.

If guest creation should run **only when no user is present**:

```java
User user = optionalUser.orElseGet(userRepository::createGuest);
```

`orElseGet` accepts a `Supplier` and invokes it only when the Optional is empty. Yet if creating a guest is a major business step requiring logging, transaction control, and custom error handling, explicit branching can be even clearer:

```java
User user;
if (optionalUser.isPresent()) {
    user = optionalUser.get();
} else {
    user = userRepository.createGuest();
}
```

Here `isPresent()` and `get()` are used after checking presence, so the Optional usage is safe. You do not always have to turn `orElseGet` into `if`; pick the phrasing that keeps side-effecting actions appropriately visible in the business flow.

### `map` Is Not a Default Place for Writing Data

```java
Optional<String> email = optionalUser.map(user -> {
    auditRepository.recordViewed(user.id());
    return user.email();
});
```

Even though `Optional.map` executes the mapper when present, this expression mixes two jobs: retrieving an email and recording a view event. Someone intending only to fetch an email may not expect a database write.

Split them:

```java
Optional<String> email = optionalUser.map(User::email);
optionalUser.ifPresent(user -> auditRepository.recordViewed(user.id()));
```

In the second version, `ifPresent` signals a conditional action, though whether auditing must occur before or after reading email must follow business rules. If auditing is mandatory, put it in an active step like `recordProfileView` rather than attaching it implicitly to profile reads.

## 7. Getters, `toString`, `equals`, and Collections Also Need Clear Contracts

### Getters with Hidden Side Effects

```java
public int getRewardPoints() {
    rewardRepository.recalculateAndSave(customerId);
    return rewardRepository.currentPoints(customerId);
}
```

`getRewardPoints` implies reading a value, yet recalculates and saves data. Invoking this getter in a UI template, logger, or debugger can unexpectedly mutate points. If recalculation is a business operation, separate it:

```java
rewardService.recalculateAndSavePoints(customerId);
int points = rewardRepository.currentPoints(customerId);
```

An internally cached getter is a different case: it may mutate memory for optimization. Caching does not necessarily change business results, yet raises questions about concurrency, staleness, and cost. When caching affects behavior callers care about, state it in the contract.

### `toString`, `equals`, and `hashCode`

Frameworks, debuggers, loggers, and collections call these methods implicitly. Avoid designing them to send network requests, write business state, or rely on side effects.

For instance, an object used as a `HashMap` key needs consistent `equals` and `hashCode`. If they mutate hash-determining attributes or trigger external effects, lookups become unpredictable and can violate data structure invariants.

### Mutating Inputs Through References

```java
List<Order> eligible = filterEligible(orders);
```

If `filterEligible` runs `orders.removeIf(...)` and returns the original list, the name `filterEligible` can hide that it **mutates the caller's collection**. A pure-data version returns a new list:

```java
List<Order> eligible = orders.stream()
        .filter(Order::isEligible)
        .toList(); // Java 16+: resulting list does not support structural mutation.
```

If in-place modification is truly required, a name like `removeIneligibleOrdersInPlace(orders)` announces the side effect clearly. Note that `Stream.toList()` does not make `Order` elements immutable; if `Order` itself is mutable, elements in both lists still point to the same objects.

### Library APIs with Unignorable Write Behavior

`Map.computeIfAbsent(key, mappingFunction)` can **insert a new entry into the map** if the key has no non-null mapping. Thus it fits intentional cache population, yet must not be mistaken for a pure calculation just because its name contains `compute`.

```java
Map<String, List<String>> groups = new HashMap<>();
groups.computeIfAbsent("java", key -> new ArrayList<>()).add("readability");
```

This line may both insert a new list into `groups` and append an item to that list. It is a common Java idiom and clear to readers familiar with the API; if it manages important business state, wrap it in a method whose name states the operation, such as `addTopicToGroup`.

## 8. Exposing Side Effects Through Code Structure

Readable code is not just good naming. **Statement ordering, abstraction levels, and error-handling locations** also decide whether maintainers predict behavior accurately.

### Before: Short Expression Hiding Multiple Actions

```java
boolean accepted = cart.isValid()
        && couponService.consumeIfAvailable(cart.coupon())
        && paymentService.charge(cart.total())
        && emailService.sendReceipt(cart.customer());
```

The expression returns a boolean, yet behind it sit **coupon redemption, payment charging, and email sending**. If emailing fails, `accepted` becomes `false` even though the coupon and payment charge may already have completed. If the caller retries the expression, earlier side effects may repeat. Brevity makes these flaws harder to catch in review.

### After: Making Intent and Per-Step Outcomes Explicit

```java
if (!cart.isValid()) {
    return CheckoutResult.rejected("Invalid cart");
}

CouponRedemption redemption =
        couponService.redeem(cart.coupon(), cart.id());
PaymentReceipt payment =
        paymentService.charge(cart.total(), cart.id());
receiptService.queueReceipt(cart.customer(), payment.id());

return CheckoutResult.accepted(payment.id(), redemption.id());
```

`CheckoutResult`, `CouponRedemption`, and `PaymentReceipt` are illustrative domain API types. Each call has an active name and its own outcome, making error-handling points visible. `cart.id()` can serve as part of a safe idempotency key **only if** the business contract confirms one cart maps to one checkout attempt; never assume that from the ID name alone.

This is a **readability** improvement, not yet a complete transactional design. Coupons and payments may reside in separate systems; if a later step fails, compensation, idempotency, and reconciliation workflows are needed. Separating actions into distinct statements surfaces those problems so they can be designed for, rather than hiding them behind `&&`.

### Clarifying Which Actions Are Safe to Repeat

A method `calculateTotal(cart)` should normally be safe to invoke repeatedly without charging cards or redeeming coupons. A method `chargePayment(...)` must clearly state repeat-call rules, such as requiring an idempotency key. If one function both calculates and charges, callers cannot tell how safely it can be cached, retried, or called for a checkout preview.

That is the link between **readability** and **reliability**: naming alone does not guarantee idempotency, yet helps authors and reviewers pinpoint exactly where side-effect safeguards belong.

## 9. Evaluating Side Effects by Severity and Context

Not every side effect requires extracting a new method. Weigh **predictability, blast radius, failure likelihood, and reading cost**:

| Situation | Need for explicitness | Approach |
| --- | --- | --- |
| Incrementing a loop index in a familiar `for` loop. | Low. | Keep standard structure; no helper needed. |
| Calling `metrics.incrementCounter()` inside a command. | Usually low to medium. | Acceptable if it does not corrupt domain logic; prevent metrics from failing the main flow. |
| Getter auto-syncing and persisting data. | High. | Separate sync command from query or document contract explicitly. |
| `Stream.peek` sending emails. | High. | Use an explicit send step with concrete error/retry rules. |
| `computeIfAbsent` populating a cache. | Context-dependent. | Fine if team knows the API; consider wrapping in a clearly named API. |
| `isReady()` also reserving resources. | High. | Rename to a command or split check and execution per contract. |
| `reserve()` writing DB and returning a receipt. | Side effect is advertised. | Keep a single atomic command when the domain requires it. |

A practical test: **can readers immediately mark the lines that mutate important state without tracing nested branches?** If not, the code may need restructuring.

## 10. Testing Behavior and Readability

Tests do not measure directly whether “code is readable yet”, yet they protect the **side-effect contract** promised by names and structure.

For `TicketService` above, a simple fake demonstrates that `canBook` only reads while `book` invokes reservation:

```java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;

class TicketServiceTest {
    static final class FakeSeatStore implements SeatStore {
        int remaining = 5;
        int reserveCalls = 0;

        @Override
        public int remainingSeats(String eventId) {
            return remaining;
        }

        @Override
        public boolean reserveSeats(String eventId, int count) {
            reserveCalls++;
            if (count > remaining) {
                return false;
            }
            remaining -= count;
            return true;
        }
    }

    @Test
    void canBookOnlyReadsSeatAvailability() {
        FakeSeatStore fake = new FakeSeatStore();
        TicketService service = new TicketService(fake);

        assertTrue(service.canBook("EVENT-1", 2));
        assertEquals(5, fake.remaining);
        assertEquals(0, fake.reserveCalls);
    }

    @Test
    void bookMakesItsStateChangeExplicit() {
        FakeSeatStore fake = new FakeSeatStore();
        TicketService service = new TicketService(fake);

        assertTrue(service.book("EVENT-1", 2));
        assertEquals(3, fake.remaining);
        assertEquals(1, fake.reserveCalls);
    }

    @Test
    void invalidCountIsRejectedBeforeReservation() {
        FakeSeatStore fake = new FakeSeatStore();
        TicketService service = new TicketService(fake);

        assertThrows(IllegalArgumentException.class,
                () -> service.book("EVENT-1", 0));
        assertEquals(0, fake.reserveCalls);
    }
}
```

This test illustrates **method-level read/write contracts**. It does not prove concurrent booking correctness against a real database; integration testing and atomic updates are separate responsibilities.

### Questions for Code Review

When reviewing a change with business logic, read calls in execution order:

1. **Do names tell the truth about actions?** Do `is`, `get`, `find`, or `calculate` methods write to the DB or send requests?
2. **Are side effects tucked inside predicates, conditional operators, ternaries, or lambdas?** Do they execute the expected number of times and in the right order?
3. **Are inputs mutated unexpectedly?** Is a list altered with `removeIf` or a DTO mutated without making it clear?
4. **Does the return value accurately describe post-execution state?** If the last step fails, have earlier steps already affected the system?
5. **Can logging, caching, or retries be added without unintentionally repeating business actions?** If not, does the contract show where safeguards are needed?
6. **Is action order presented linearly with clear reasons?** If two lines swap order, what effects change?

There is no need to turn these questions into demands for new classes on every line. They help spot places where a tiny edit can cause big consequences because a maintainer misunderstood what a method actually does.

## 11. Common Mistakes and How to Correct Them

**“Short names are good names.”** `check()` or `process()` fails to indicate which action occurs. Pick names stating **purpose and primary effect**: `validateInvoice()`, `postInvoice()`, `sendInvoiceEmail()`.

**“Side effects in a lambda are obvious because the lambda is short.”** A three-line lambda can send email or mutate a collection. Length does not determine effect scope; inspect where the lambda runs and whether lazy evaluation, short-circuiting, or parallelism applies.

**“A boolean return is enough to tell success from failure.”** If an expression runs three writes and the last returns `false`, a boolean hides that the first two writes already happened. Use named steps and clearer outcomes/error states.

**“Renaming alone is enough.”** Changing `isReady` to `reserveIfReady` warns of the side effect, yet atomicity, ordering, and failure handling when resource reservation fails must still be addressed.

**“CQS requires commands to be `void`.”** In practice, commands can return results to callers. The core idea is separating read calls from state-mutating calls.

**“Streams are always more readable than loops.”** Streams excel for pure data transforms; notification or DB-update workflows are often clearer and safer as explicit imperative statements.

**“Getters are invoked by frameworks, so we can piggyback writes there.”** Getters get called in many unexpected contexts. For business actions, use dedicated command methods invoked intentionally.

**“Pulling side effects out of expressions automatically makes the system reliable.”** Linear structure exposes failure boundaries, yet transactions, concurrency control, retries/idempotency, and reconciliation are still required when contracts demand them.

## 12. Practical Workflow When Writing or Modifying Code

1. **List what the code reads and mutates.** Include input objects, DB, emails, message queues, files, and shared state.
2. **Align behavior with names.** Rename or split methods when readers cannot easily predict side effects.
3. **Move side-effecting calls out of hard-to-trace expressions.** Avoid putting them in predicates, conditional operators, or Stream stages just to save lines.
4. **Keep pure calculations separate where possible.** Methods like `calculate`, `format`, and `validate` should be easy to repeat, test, and reuse.
5. **Arrange commands in business order.** Name intermediate results and expose where errors can arise.
6. **Protect correctness at write boundaries.** Do not replace an atomic operation with check-then-write steps if concurrent races are possible.
7. **Write tests for both outcomes and side effects.** Verify presence or absence of writes per contract; for DBs and external integrations, test at appropriate levels.
8. **Review from the perspective of someone unfamiliar with the implementation.** Looking only at method names and statement flow, would they predict all major effects accurately?

## 13. Self-Check Questions

**Question 1.** `getDiscount()` returns the right discount amount while also consuming one voucher use. Why is that name hard to read?

*Hint:* `get` leads callers to expect a read. Callers retrying or rendering a preview can accidentally consume extra voucher uses. Separate the calculation step or rename it to a command with an explicit contract.

**Question 2.** In `stream().peek(sendEmail).findFirst()`, is an email guaranteed to be sent for every element?

*Hint:* No. Streams evaluate lazily and `findFirst` can short-circuit; `peek` is not suitable for enforcing email delivery across an entire source.

**Question 3.** Can `optionalUser.orElse(repository.createGuest())` create a guest even when the Optional already contains a user?

*Hint:* Yes, it can. The argument to `orElse` is evaluated before calling `orElse`. Use `orElseGet` for lazy fallback, or branch explicitly if creating a guest is a significant business action.

**Question 4.** `reserveSeats` both deducts seats and returns a `boolean`. Does that violate the goal of making side effects clear?

*Hint:* Not necessarily. `reserve` announces the write action, and the boolean reports the outcome. The reservation operation still needs atomic protection in the database.

**Question 5.** If a complex payment expression is rewritten into separate statements, is the system automatically safe against double-charging on retries?

*Hint:* No. The code is easier to read and review, yet business guarantees still require idempotency, transactions, or compensation/reconciliation across system boundaries.

## Key Takeaways

- **Names are part of the comprehension contract.** Methods suggesting checks or pure computation must not quietly execute major business actions.
- **Side effects should appear where readers expect them.** Place commands in explicit statements with clear names and appropriate results/errors.
- **Conditional expressions, Streams, Optionals, and getters** can obscure when, in what order, or how many times side effects execute.
- **Separate queries and commands by business meaning**, while keeping operations that require atomicity together at the right write boundary.
- **Readable code helps surface risk**, yet testing, transactions, concurrency control, and retry protection are still required for correctness and reliability.

**Practical rule:** When reading a statement, ask “Does this line only answer a question, or does it change the outside world?” If it changes anything, its name and placement should make the next reader notice immediately.
