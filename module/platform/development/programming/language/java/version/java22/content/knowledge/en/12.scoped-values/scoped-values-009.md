# Applications for Request IDs, User Information, and Per-Request Configuration

## 1. Lesson Scope and Java Version

An order-reading request often requires multiple classes to know the request ID, the acting user, and the configuration selected for that request. Passing everything through every method forces intermediate layers to accept extra parameters they do not use.

Scoped Values fit when such data is established at the start of a processing flow and read in downstream calls. This lesson focuses on three applications in the Scoped Value chapter: correlating logs with a request ID, providing an authenticated identity, and applying per-request configuration.

In Java 22, `ScopedValue` was still a preview API. The feature had appeared prior to Java 22 and became a final API in Java 25. This article uses the stable API from Java 25, with operations still present in Java 27 documentation; the examples do not require enabling preview just to use Scoped Values. See the [Java 22 API](https://docs.oracle.com/en/java/javase/22/docs/api/java.base/java/lang/ScopedValue.html), the [Java team's announcement on finalizing the feature in Java 25](https://inside.java/2025/10/20/jdk-25-performance-improvements/#enhancements-in-jdk-libraries), and the [Java 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ScopedValue.html).

## 2. Choosing Which Data Belongs in Context

| Data Type | Illustrative Value | Where Set | Where Used |
| --- | --- | --- | --- |
| Request ID | `req-1001` | Request ingress component | Logs, diagnostics, outbound service calls |
| User identity | User ID, tenant ID, resolved permissions | After authentication and valid tenant resolution | Permission checks, data-scope selection, actor auditing |
| Per-request configuration | Locale, display mode, config version | After merging policies and allowed preferences | Output formatting, auxiliary behavior selection, result explanation |

Continue passing direct business inputs explicitly. For example, `orderId` is the subject the order-reading operation acts on, so it belongs in the method signature. The request ID primarily serves observability for that operation, so it can be supplied via context.

This division helps readers see which order a method operates on, while logging layers do not have to accept a request ID from every intermediate layer.

## 3. Lifecycle of a Request Context

Recommended processing flow:

```text
Receive request
    |
    +-- Generate or normalize request ID
    +-- Authenticate identity and tenant
    +-- Compute effective configuration
    |
    +-- Establish bindings via where(...).call(...)
            |
            +-- Orchestration layer
            +-- Business layer: read identity, check permissions
            +-- Data layer: receive tenant/user/order ID explicitly
            +-- Logging: read request ID
            |
        Return result or throw exception
    |
Request bindings end
```

`ScopedValue.where(key, value)` creates a `Carrier` holding the mapping. Creating the carrier does not activate the context; `run(...)` or `call(...)` executes work with those bindings. Use `run` for operations without a return value and `call` for operations returning a value.

When work ends, including via exception, the prior binding is restored; if there was no prior binding, the scoped value returns to the unbound state on the running thread. There is no need to write code clearing bindings at the end of a request. This behavior is specified in the [Java 25 `ScopedValue.Carrier` API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ScopedValue.Carrier.html).

## 4. Complete Example: Reading an Order Within a Request Context

The following example uses three separate keys because configuration may need to be replaced in a child scope while request ID and identity stay the same. The entire class can be placed in `RequestScopeDemo.java`.

This is a standalone demonstration program. The identity in `main` is sample data; in a real application, call `handleVerifiedRequest` only after the ingress layer has authenticated the user, normalized the request ID, and computed valid configuration.

```java
import java.math.BigDecimal;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public final class RequestScopeDemo {

    private static final ScopedValue<String> REQUEST_ID =
            ScopedValue.newInstance();

    private static final ScopedValue<Identity> USER =
            ScopedValue.newInstance();

    private static final ScopedValue<RequestOptions> OPTIONS =
            ScopedValue.newInstance();

    record Identity(
            String userId,
            String tenantId,
            Set<String> permissions) {

        Identity {
            requireText(userId, "userId");
            requireText(tenantId, "tenantId");
            permissions = Set.copyOf(permissions);
        }
    }

    record RequestOptions(Locale locale, String configVersion) {

        RequestOptions {
            Objects.requireNonNull(locale, "locale");
            requireText(configVersion, "configVersion");
        }

        RequestOptions withLocale(Locale nextLocale) {
            return new RequestOptions(nextLocale, configVersion);
        }
    }

    record Order(
            String id,
            String tenantId,
            String ownerId,
            BigDecimal amount) {
    }

    // In-memory data for demonstration purposes only.
    private static final Map<String, Order> ORDERS = Map.of(
            "O-101",
            new Order(
                    "O-101",
                    "shop-a",
                    "u-01",
                    new BigDecimal("1250000.00")),
            "O-202",
            new Order(
                    "O-202",
                    "shop-b",
                    "u-02",
                    new BigDecimal("700000.00"))
    );

    public static void main(String[] args) {
        Identity verifiedUser = new Identity(
                "u-01",
                "shop-a",
                Set.of("orders:read"));

        RequestOptions options = new RequestOptions(
                Locale.forLanguageTag("vi-VN"),
                "cfg-42");

        System.out.println(
                "Before request: " + REQUEST_ID.isBound());

        String result = handleVerifiedRequest(
                "req-1001",
                verifiedUser,
                options,
                "O-101");

        System.out.println(result);

        System.out.println(
                "After request: " + REQUEST_ID.isBound());
    }

    static String handleVerifiedRequest(
            String internalRequestId,
            Identity verifiedUser,
            RequestOptions effectiveOptions,
            String orderId) {

        requireText(internalRequestId, "internalRequestId");
        requireText(orderId, "orderId");
        Objects.requireNonNull(verifiedUser, "verifiedUser");
        Objects.requireNonNull(effectiveOptions, "effectiveOptions");

        return ScopedValue
                .where(REQUEST_ID, internalRequestId)
                .where(USER, verifiedUser)
                .where(OPTIONS, effectiveOptions)
                .call(() -> summarizeOrder(orderId));
    }

    static String summarizeOrder(String orderId) {
        Identity actor = USER.orElseThrow(
                () -> new IllegalStateException(
                        "Missing identity in request context"));

        if (!actor.permissions().contains("orders:read")) {
            throw new SecurityException("Not authorized to read orders");
        }

        Order order = findOwnedOrder(
                actor.tenantId(),
                actor.userId(),
                orderId);

        RequestOptions originalOptions = OPTIONS.get();

        log("Read order " + order.id()
                + "; config=" + originalOptions.configVersion());

        String standard = formatOrder(order);

        // Change locale only for the secondary display.
        String alternate = ScopedValue
                .where(OPTIONS, originalOptions.withLocale(Locale.US))
                .call(() -> {
                    log("Locale in child scope: "
                            + OPTIONS.get().locale().toLanguageTag());
                    return formatOrder(order);
                });

        log("Locale after child scope: "
                + OPTIONS.get().locale().toLanguageTag());

        return standard + System.lineSeparator() + alternate;
    }

    static Order findOwnedOrder(
            String tenantId,
            String userId,
            String orderId) {

        Order order = ORDERS.get(orderId);

        if (order == null
                || !order.tenantId().equals(tenantId)
                || !order.ownerId().equals(userId)) {
            throw new SecurityException(
                    "Order is outside the allowed scope");
        }

        return order;
    }

    static String formatOrder(Order order) {
        Locale locale = OPTIONS.get().locale();

        return String.format(
                locale,
                "Order %s: %,.2f",
                order.id(),
                order.amount());
    }

    static void log(String message) {
        Identity actor = USER.get();

        System.out.printf(
                "[request=%s user=%s tenant=%s] %s%n",
                REQUEST_ID.get(),
                actor.userId(),
                actor.tenantId(),
                message);
    }

    private static void requireText(String value, String name) {
        Objects.requireNonNull(value, name);

        if (value.isBlank()) {
            throw new IllegalArgumentException(name + " must not be blank");
        }
    }
}
```

With JDK 25 or newer, this can be compiled and run with:

```shell
javac -encoding UTF-8 RequestScopeDemo.java
java RequestScopeDemo
```

Behaviors to observe when running:

| Point in Time | Expected Behavior |
| --- | --- |
| Before `handleVerifiedRequest` | `REQUEST_ID.isBound()` is `false` |
| Inside business and logging calls | All read `req-1001`, `u-01`, and `shop-a` |
| When formatting standard output | Uses locale `vi-VN` |
| When formatting secondary output | Uses locale `en-US`; request ID and identity stay unchanged |
| After the child scope | Locale returns to `vi-VN` |
| After processing finishes | `REQUEST_ID.isBound()` is `false` again |

The amount is formatted according to two different locales, but the order's `BigDecimal` value is not modified. The child scope determines only the presentation.

In the example, the data method still takes `tenantId` and `userId` explicitly. When moving to a database, apply the corresponding data-scoping conditions in queries or whatever data access control mechanism is used.

## 5. Request ID Application: Connecting Events of the Same Request

Reading an order once can emit multiple logs: starting processing, checking permissions, reading data, and returning the result. Attaching the same request ID helps trace the event sequence when investigating errors.

Generate an internal ID at the ingress boundary. If the system accepts an external correlation ID, validate its format and length limit before using it; you can also store the external ID in a separate field. A request ID does not prove the sender's identity.

In the example, `log` pulls the request ID from context at the moment of logging. Thus, `formatOrder` or intermediate layers do not have to accept a request ID just to pass it to the logger.

When integrating into a real system, clearly define three boundaries:

- **In-process logging:** the logger or logger wrapper must actively read context and record the request ID field.
- **Outbound calls:** the HTTP client or message producer must actively attach the correlation ID to metadata per system convention.
- **Handling at the receiving service:** that service validates metadata and creates its own local context.

`ScopedValue` does not automatically add fields to MDC, HTTP headers, or tracing systems. If the application already uses MDC or a tracing context, build the integration at the right boundary and check how that library propagates context across thread switches.

Also distinguish an application request ID from an observability system's trace ID/span ID. One ID can be used to look up the other, but putting a request ID into a scoped value does not automatically create a distributed trace.

## 6. User Information Application: Providing an Authenticated Identity

User context should be a small snapshot of information needed for the current operation. For the order-reading example, three fields have direct meaning:

- `userId`: the user performing the operation.
- `tenantId`: the organizational scope the request is permitted to access.
- `permissions`: the permissions determined by the authentication/authorization layer.

Do not take `userId`, `tenantId`, or admin privileges from an arbitrary header and treat them as a trusted identity. The ingress layer must establish these values from the application's authentication mechanism and policies before setting up the binding.

### 6.1. Having an Identity Still Requires Checking Permissions

In the example there are two separate steps:

1. Check the `orders:read` permission.
2. Restrict the order by tenant and owner.

Someone with permission to read orders is not necessarily allowed to read every order of every tenant. Scoped Values deliver the information to where checks are performed; the access-granting decision still belongs to business policy.

Permissions in the example are captured when receiving the request. For operations requiring up-to-the-minute privilege information, such as changing privileges or handling sensitive transactions, the application needs to perform additional checks at the points required by its policy.

### 6.2. Missing Identity Must Be Handled Explicitly

`USER.orElseThrow(...)` clarifies the precondition for calling the method: this operation requires an identity. Do not fabricate a default user with elevated privileges when context is missing.

For endpoints permitting unauthenticated guests, you can design an identity type that explicitly represents guest state and grants only guest capabilities. That decision must be part of the authorization model, rather than inferred from forgetting to create a binding.

### 6.3. Keep Key Access Scope Narrow

The example declares keys as `private static final`. Code needing the information goes through methods provided by the class owning the context.

If the key is exposed everywhere, code holding the key can create a new binding in a child scope. Therefore, the fact that a binding cannot be mutated in place does not mean code cannot replace the identity in a nested scope.

Java documentation describes a `ScopedValue` object as a key for accessing a value; controlling where the key is held is part of the design. See [Scoped Values as capabilities](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ScopedValue.html#scoped-values-as-capabilities).

In layered applications, you can separate a context-management class and expose only appropriate read functions. Entry points authorized to create bindings should live in a clearly defined integration layer.

## 7. Per-Request Configuration Application: Using a Consistent Snapshot

Suppose locale can be determined from system configuration, tenant settings, and user preferences allowed to change. An illustrative policy is:

```text
Default configuration
    -> Apply valid tenant settings
    -> Apply user preferences within allowed list
    -> Validate final values
    -> Construct RequestOptions
    -> Establish binding for the request
```

The precedence order must be defined by the application. Not every parameter sent by a client should be allowed to override server configuration.

Constructing `RequestOptions` once helps all steps of the same request use the same configuration choices. If the configuration store is updated mid-flight, the current request can still continue with its chosen snapshot; the next request can use the new version. This is a design choice about consistency, not an auto-update mechanism provided by Scoped Values.

The `configVersion` field in the example helps explain which configuration produced a given result. In a real system, the version should be issued or determined by the configuration-management component.

### 7.1. Overriding in a Child Scope

The example creates a secondary display via `originalOptions.withLocale(Locale.US)`, then binds only the new object for `OPTIONS`. When the child scope ends, the outer configuration binding remains active. Request ID and identity do not need to be rebound in that synchronous call chain.

This is rebinding: the child scope has a different configuration value. The original configuration object remains intact. The restoration mechanism also applies if the inner formatting logic throws an exception. See the [Java 27 `Carrier` API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ScopedValue.Carrier.html#call(java.lang.ScopedValue.CallableOp)).

Apply this kind of override only to options that the child operation is permitted to change, such as the locale of an export. Changing tenants, elevating privileges, or bypassing access-control checks must obey the corresponding authorization policies.

### 7.2. Immutability Must Cover Data Held Inside

A record having a `Set` or `Map` field does not automatically make that collection immutable. In the example, the `Identity` constructor uses `Set.copyOf` to avoid retaining a permission set that the caller might mutate.

If configuration contains collections, likewise create appropriate copies and ensure inner elements do not hold unintended mutable state. `Map.copyOf` does not turn every object referenced by the map into a deeply immutable object.

Do not place a mutable global configuration object into a scoped value and expect requests to have separate snapshots. Multiple bindings can still reference the same object.

## 8. When Processing Switches Threads

Bindings are used according to the executing thread. A lambda created inside a scope does not automatically carry the binding to wherever that lambda runs later.

| How Work Executes | Can You Expect to See the Current Binding Automatically? |
| --- | --- |
| Synchronous method call in the same scope | Yes |
| `new Thread(...)` or starting a regular virtual thread | No |
| Submitting a task to a regular `ExecutorService` | No |
| `CompletableFuture.supplyAsync(...)` | No |
| Callback stored and run after the scope ends | No |
| Task `fork`ed in a properly structured `StructuredTaskScope` | Has API-specified inheritance mechanism |

Using virtual threads does not automatically solve context propagation. Principles of scope and execution boundaries still must be applied.

With Structured Concurrency, bindings are captured when opening the task scope and inherited by threads created by that scope. The task scope must be managed within an appropriate enclosing lifetime. Java 27 documentation still marks `StructuredTaskScope` as preview, even though `ScopedValue` is a final API. See [`ScopedValue` inheritance](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/ScopedValue.html#inheritance) and [Java 27 `StructuredTaskScope` API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html).

### 8.1. Creating Explicit Bindings for an Executor Task

When integrating with a regular executor, you can capture the needed values before submitting the task and create a new scope inside the task.

The extension below can be placed in the `RequestScopeDemo` class; it uses the fully qualified name of `Callable` so no extra import is needed:

```java
static java.util.concurrent.Callable<String> captureSummaryTask(
        String orderId) {

    // This method must be called while the request context is still active.
    String capturedRequestId = REQUEST_ID.get();
    Identity capturedUser = USER.get();
    RequestOptions capturedOptions = OPTIONS.get();

    return () -> ScopedValue
            .where(REQUEST_ID, capturedRequestId)
            .where(USER, capturedUser)
            .where(OPTIONS, capturedOptions)
            .call(() -> summarizeOrder(orderId));
}
```

The caller creates the task inside the current scope and submits it to the executor. When the executor runs the task, the task establishes its own bindings. This is explicit data passing combined with a new scope.

This approach does not automatically impose deadlines, task cancellation, or force the task to finish alongside the original request. The coordinator must still manage results, errors, and task lifecycles. If a request is cancelled, how child tasks should stop must be designed separately.

### 8.2. Background Work Needs Its Own Context

The task returned above holds references to the captured values. Those values may continue to live after the source binding ends. Exiting a scope does not reclaim references stored elsewhere.

Therefore, for long-running background work, it is usually better to create dedicated job data: job ID, correlation ID, target business entity, and only the necessary initiator information. The background task re-resolves permissions and configuration according to the policy for that kind of job.

Do not retain an entire HTTP request object, session, auth token, or full user context just because the task was originally created during a request.

## 9. Designing Mandatory vs. Optional Values

Context-reading policy should be decided per data category:

| Data | When Binding Is Missing | Recommended Handling |
| --- | --- | --- |
| Identity for operations requiring login | Precondition violation | Fail fast with a clear error |
| Tenant for data-partitioned operations | Access scope cannot be determined | Stop before reading data |
| Request ID in an HTTP handler | Usually a missing initialization step | Fix the ingress boundary or generate an ID before entering business logic |
| Locale in a utility allowed to run standalone | May be a valid case | Use an agreed default value |
| Configuration mandatory for business decisions | Insufficient input | Report missing configuration instead of guessing |

`get()` throws `NoSuchElementException` when unbound; `orElse` and `orElseThrow` allow expressing fallback or error-reporting policies. See [Java 25 `ScopedValue` methods](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ScopedValue.html#method-summary).

For example, a formatting utility designed to work outside requests as well can choose a locale like this:

```java
static Locale optionalLocale() {
    return OPTIONS.isBound()
            ? OPTIONS.get().locale()
            : Locale.ROOT;
}
```

Conversely, `summarizeOrder` in the main example requires full context. Do not add a fallback there just to hide calls made outside the scope.

The API allows binding `null`; having a binding and having a valid object are two different things. The main example proactively rejects `null` context values at the scope-creation boundary, giving downstream methods clear execution preconditions.

## 10. When to Use One Key vs. Multiple Keys?

The three keys in the example represent three roles and allow overriding configuration separately. In applications where multiple fields always travel together, they can be grouped into a `RequestContext` record and bound to one key.

| Approach | Appropriate When | Considerations |
| --- | --- | --- |
| One `ScopedValue<RequestContext>` | Fields share the same lifetime and are typically used together | A layer needing only request ID may be exposed to more info than necessary |
| A few keys by role | Independent access or rebinding is needed | Avoid creating too many small keys |
| Explicit method parameters | Inputs directly determine business meaning | May have to pass through coordination layers |

Java documentation encourages keeping the number of scoped values small and considering grouping related values into a record. This is a design guideline, not a guarantee that one option is always faster in every application. See [Java 26 `ScopedValue` implementation notes](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/ScopedValue.html).

For this article, the primary benefit to evaluate is clarity of context lifetime and ownership of setting the data. If performance comparisons are needed, measure under the application's actual workload.

## 11. Common Design Mistakes

| Mistake | Consequence | Adjustment |
| --- | --- | --- |
| Only creating a carrier and calling business logic outside `run/call` | Business logic lacks expected bindings | Put the entire part needing context inside the operation executed by the carrier |
| Using a plain `static` variable to hold the current user | Requests may read each other's data by mistake | Use per-request scoped bindings |
| Binding a mutable permission set | Authorization decisions change unexpectedly | Snapshot immutable data before creating the scope |
| Trusting a client-supplied tenant ID | May access the wrong data scope | Verify tenant membership before binding |
| Exposing the identity key to code that should not create scopes | Hard to control where rebinding occurs | Restrict key access and provide appropriate readers |
| Assuming executors automatically inherit context | Tasks lack bindings or process wrong preconditions | Pass needed data and create scopes inside tasks |
| Returning a callback or lazy stream to process later | Actual work runs after the binding has ended | Execute the context-dependent part in scope or pass data out explicitly |
| Assuming exiting scope deletes all data | Tasks or caches still retain captured objects | Manage longer-lived references separately |
| Replacing all parameters with implicit context | Hard to understand and reuse methods | Keep business inputs explicit; limit contextual data |

In an HTTP handler with streaming or asynchronous callbacks, when the handler method returns may differ from when the work finishes. When integrating, determine precisely which part runs in scope and which part runs afterward.

## 12. Further Observations from the Example

You can vary the program inputs to observe the execution conditions yourself:

- Keep `u-01/shop-a` but request `O-202`: the operation is rejected because the order is outside the data scope.
- Create an identity without `orders:read`: the operation stops before reading the order.
- Call `summarizeOrder` directly outside `handleVerifiedRequest`: the method reports a missing identity.
- Place a second valid request call after the first: the new request must create its own bindings.
- Have processing inside the scope throw an exception and catch it outside: bindings of the exited scope do not remain the current context.

When bringing this pattern into an application, place binding creation at a boundary with sufficient verified information. Business layers read the needed context, check the corresponding policies, and pass explicit data scopes to the data-access layer.
