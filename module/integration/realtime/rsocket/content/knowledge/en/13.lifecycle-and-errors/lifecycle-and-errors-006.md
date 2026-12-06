# Distinguishing Empty Results from Non-Existent Resources

In an RSocket application, a query can complete without emitting a value. That does not automatically mean the requested resource does not exist. `Mono.empty()` expresses a publisher that emits no items and completes; `NOT_FOUND` is a business conclusion that the identified resource does not exist or cannot be found within the query scope. These two meanings may overlap in a simple contract, but you should not assume they are always the same.

This distinction matters when designing realtime APIs with Java and Spring Boot. The client needs to know whether it is receiving a valid result with no data, an empty list, a non-existent resource, or a technical error leaving the outcome indeterminate. If the server uses a single empty signal for all situations, the client struggles to decide whether to display a "no data" state, report "not found", retry, or ask the user to check their input.

## 1. What Does `Mono.empty()` Represent?

In Project Reactor, `Mono<T>` can emit at most one item. A `Mono` has three common terminal outcomes:

- **With value:** emits one item via `onNext(value)`, then completes via `onComplete()`.
- **Empty:** emits no `onNext`, only `onComplete()`.
- **Error:** emits `onError(error)` and terminates.

`Mono.empty()` belongs to the second case. It states that the publisher completed without a value to pass downstream. It does not explain why there is no value. The source might not have found a record, a filter might not have matched, optional data might not have been configured yet, or a processing branch deliberately emitted no result.

```java
Mono<Device> device = repository.findById(deviceId);

device.subscribe(
    value -> display(value),
    error -> showFailure(error),
    () -> finishWithoutValue()
);
```

In the example, the empty completion callback only indicates that the `Mono` ended empty. The calling client or service cannot infer the business reason if the contract does not define it clearly.

Another point to remember: Reactor does not allow `null` as an emitted item. APIs like `Mono.justOrEmpty(nullableValue)` turn a `null` value into `Mono.empty()`. Thus, a programming bug such as unintentionally returning `null` could be interpreted as an empty result. Clearly define which sources are allowed to be empty and test this case.

## 2. Empty at the Reactive Streams and RSocket Layers

At the Reactive Streams layer, an empty publisher completes without emitting `onNext`. RSocket can represent completing a stream without a payload using a `PAYLOAD` frame with only the `COMPLETE` flag set and without the `NEXT` flag set.

With request-response, the responder terminates the interaction with a `PAYLOAD` frame carrying the `COMPLETE` flag. If the response has a value, the frame carries both `NEXT` and `COMPLETE`. If the response completes empty, the frame carries only `COMPLETE`, with no `onNext` event at the application layer. The Spring/RSocket adapter maps these signals to the reactive types used by the client.

Do not confuse the following cases:

| Case | Meaning at Reactive Streams layer | Interpretation in application |
|---|---|---|
| Empty completion | `onComplete()` with no `onNext` | No result value |
| Empty data payload | `onNext(payload)` occurs but data bytes have length 0; may complete on the same frame | A valid payload exists, but the data part is empty |
| Business value "not found" | A response item or an error per contract | Server confirms the resource does not exist in the query scope |

RSocket distinguishes the `NEXT` flag from data length. Therefore, a payload with empty data can still be a valid item. Empty completion, by contrast, emits no item at all. This is a protocol-level difference, not merely a Java naming convention.

## 3. A Non-Existent Resource Is a Business Outcome

`NOT_FOUND` answers a specific question: the identified resource does not exist or cannot be found within the scope the server is authorized to query. This is a business conclusion that may need to be displayed, recorded, or handled differently from having no results.

Examples:

- `device.status` queries the status of device ID `device-42`; the server confirms that ID does not exist.
- `orders.search` searches orders by filter; no orders match the filter.
- `profile.preferences` reads a preference that may never have been set.
- `cache.lookup` finds no copy in cache, while the data may still exist in the database.

These examples do not share the same semantics. A non-existent device is different from a valid search query with zero results. A cache miss also does not mean the resource does not exist. The contract needs to state clearly what the server confirmed.

One design approach is to return a response with an explicit status:

```java
public enum LookupStatus {
    FOUND,
    NOT_FOUND
}

public record DeviceLookupResult(
    LookupStatus status,
    String deviceId,
    Device device
) {
    public static DeviceLookupResult found(Device device) {
        return new DeviceLookupResult(
            LookupStatus.FOUND, device.id(), device);
    }

    public static DeviceLookupResult notFound(String deviceId) {
        return new DeviceLookupResult(
            LookupStatus.NOT_FOUND, deviceId, null);
    }
}
```

This response always has a value. The client distinguishes a found resource from the case where the server confirms it does not exist. In production code, a more explicit branching type can avoid a `null` `device` field on `NOT_FOUND`, such as a sealed interface with two records `Found` and `NotFound`.

## 4. When to Return Empty Results vs. NOT_FOUND?

Choose based on the semantics the API commits to:

| Scenario | Appropriate representation | Reason |
|---|---|---|
| Optional query: skip if no config exists | `Mono.empty()` | Having no value is a defined normal result |
| Find a resource by ID and need explicit reporting | `FOUND` / `NOT_FOUND` response or application error per contract | Client needs to know the resource does not exist |
| Search list with no matching items | `Mono.just(List.of())` or `Flux.empty()` | Result is an empty set, not a missing response |
| Cache miss, can fall back to another source | Dedicated cache miss result or internal `Mono.empty()` | Cache is not the authoritative data source |
| Dependency error or timeout | `onError` | Cannot conclude the resource does not exist |
| Client lacks permission | Authorization error or rejection result per policy | Do not disclose resource existence if policy requires hiding it |

For list queries, return an empty collection if the contract says the request succeeded and simply matched no items. For example, `Mono<List<Order>>` can emit `List.of()`; `Flux<Order>` can complete without emitting items. Both differ from a request with no response due to a transport failure.

For a single-item query, `Mono.empty()` can be reasonable if the contract explicitly states "no value is a normal outcome." If the client must distinguish "does not exist", "hidden due to permissions", and "not yet created", use a response DTO or business error with dedicated codes.

## 5. Implementing Single Queries with Spring RSocket

Suppose the application has a `devices.get` route to fetch a device by ID. The repository service returns `Mono<Device>` and completes empty when no record exists:

```java
public interface DeviceRepository {
    Mono<Device> findById(String deviceId);
}
```

If the contract allows empty completion to mean "no result", the handler can forward that `Mono`:

```java
@Controller
public class DeviceController {
    private final DeviceRepository repository;

    public DeviceController(DeviceRepository repository) {
        this.repository = repository;
    }

    @MessageMapping("devices.get")
    public Mono<Device> get(@Payload DeviceQuery query) {
        return repository.findById(query.deviceId());
    }
}
```

The client must handle the case where the publisher completes without a value:

```java
Mono<Device> device = requester
    .route("devices.get")
    .data(new DeviceQuery("device-42"))
    .retrieveMono(Device.class)
    .switchIfEmpty(Mono.error(
        new DeviceMissingResultException("No device result")));
```

In this example, the client chooses to treat empty completion as abnormal for the route's contract and converts it into a client-side application error. If the contract specifies that empty completion means "not found", the client can handle it with `switchIfEmpty` to produce the corresponding UI state. The key is that both sides agree on the meaning.

If `NOT_FOUND` needs to be returned explicitly, the handler can transform the repository result into a response DTO:

```java
@MessageMapping("devices.lookup")
public Mono<DeviceLookupResult> lookup(@Payload DeviceQuery query) {
    return repository.findById(query.deviceId())
        .map(DeviceLookupResult::found)
        .defaultIfEmpty(DeviceLookupResult.notFound(query.deviceId()));
}
```

The client now always receives a `DeviceLookupResult` when processing succeeds. There is no need to infer status from whether `Mono` emitted an item or not.

## 6. `switchIfEmpty`, `defaultIfEmpty`, and `onErrorResume`

These three operators handle three different situations:

- `switchIfEmpty(alternative)` subscribes to an alternative publisher if the source completes without emitting an item.
- `defaultIfEmpty(value)` emits a default value if the source completes empty.
- `onErrorResume(error -> fallback)` handles when the source emits an error.

Combined example:

```java
Mono<DeviceLookupResult> result = repository.findById(deviceId)
    .map(DeviceLookupResult::found)
    .defaultIfEmpty(DeviceLookupResult.notFound(deviceId))
    .onErrorResume(DatabaseUnavailableException.class, error ->
        Mono.error(new DeviceQueryUnavailableException(error))
    );
```

Here `defaultIfEmpty` converts the missing-record case into a `NOT_FOUND` business result. `onErrorResume` handles the database error separately and still emits a mapped error. Do not use `onErrorResume` to convert all errors into `NOT_FOUND`, because a timeout or database outage does not prove the resource does not exist.

If a repository can return `null` instead of a `Mono`, fix that boundary. `Mono.just(null)` is invalid; `Mono.justOrEmpty(value)` converts `null` to empty completion and can hide data bugs. Do not use `null`-to-empty conversion to bypass contract checks.

## 7. Empty List Differs from a Missing Single Item

List queries and single-resource queries have different semantics.

```java
Mono<List<Device>> devices = deviceRepository.findAllByGroup(groupId)
    .collectList();
```

If there are no devices in the group, `collectList()` emits an empty `List`. `Mono<List<Device>>` still emits one item, which is an empty collection. Conversely, a `findById(id)` query can complete empty if there is no matching device.

| API | No records | Reactive result |
|---|---|---|
| `Mono<Device> findById(id)` | Resource absent | May be `Mono.empty()` if contract permits |
| `Mono<List<Device>> findAll(group)` | No items in group | `Mono.just(List.of())` via `collectList()` |
| `Flux<Device> findAll(group)` | No items | `Flux.empty()` |
| `Mono<LookupResult> lookup(id)` | Resource does not exist | `Mono.just(LookupResult.notFound(id))` |

Do not return `Mono.empty()` for a list-search endpoint if the client expects a response DTO containing total count, cursor, or pagination metadata. Return a structured empty page instead.

## 8. NOT_FOUND as an Application Error

Another option is to convert a non-existent resource into an exception and emit `onError`. For example:

```java
@MessageMapping("devices.get-required")
public Mono<Device> getRequired(@Payload DeviceQuery query) {
    return repository.findById(query.deviceId())
        .switchIfEmpty(Mono.error(
            new DeviceNotFoundException(query.deviceId())));
}
```

On the RSocket side, a request error can be sent via an `ERROR` frame with an application error code. Spring can map the exception through an error handler, such as `@MessageExceptionHandler`, to produce appropriate error information. The client receives the error in its reactive pipeline and handles it with `onErrorResume` or corresponding error mechanisms.

Choose this approach when non-existence is considered a failure condition for the operation. For example, a `devices.configure` command requires a registered device; not finding the device prevents the command from executing. For optional queries or searches where zero results is normal, a response DTO or empty completion is usually easier to use.

Do not let exception messages contain internal information such as SQL queries, table names, tokens, or infrastructure details. Error codes should be stable; user-facing messages can be localized by the client.

## 9. Distinguishing NOT_FOUND from Technical Errors

A query should only return empty or `NOT_FOUND` when the server has sufficient basis to conclude so under the contract. Infrastructure errors must retain their true nature:

| Scenario | Can conclude NOT_FOUND? | Handling |
|---|---|---|
| Database query succeeds, no row found | Yes, if database is the authoritative source and contract defines this | Empty or `NOT_FOUND` |
| Cache does not have key | No | Cache miss; read primary source or return internal cache miss status |
| Database timeout | No | Timeout / dependency unavailable |
| RSocket connection drops | No | Transport error; outcome may be indeterminate |
| Client sends malformed ID | No | Validation error |
| User lacks permission to view resource | Not necessarily | Authorization error or conceal resource per policy |
| Record is soft-deleted | Depends on contract | May be `NOT_FOUND`, `DELETED`, or dedicated status |

In particular, never turn every exception into `Mono.empty()`. That practice causes database errors, deserialization failures, or service bugs to be reported as "not found", skewing observability metrics and leading clients to make wrong decisions.

## 10. Timeout, Cancellation, and Indeterminate Outcomes

A client-side timeout only indicates that the client did not receive a result within the configured deadline. It does not prove the server checked the resource and confirmed it does not exist. Similarly, cancellation only stops the desire to receive results or requests the server to stop work if possible; it does not automatically roll back transactions.

For read queries, the client can retry if the error is transient and policy permits. For write commands, consider the possibility that the server committed before the connection dropped. Use an idempotency key or reference ID so the client can query status rather than assuming the operation failed.

Example of a client applying a timeout and distinguishing errors:

```java
Mono<DeviceLookupResult> lookup = requester
    .route("devices.lookup")
    .data(new DeviceQuery(deviceId))
    .retrieveMono(DeviceLookupResult.class)
    .timeout(Duration.ofSeconds(2))
    .onErrorResume(TimeoutException.class, error ->
        Mono.error(new DeviceLookupUnavailableException(error))
    );
```

Timeout is mapped to "unable to determine result within deadline", not `NOT_FOUND`. This is a critical distinction for realtime systems with unstable connections.

## 11. Designing Clear Response Contracts

Before choosing empty completion or `NOT_FOUND`, answer these questions:

1. Is having no value an expected successful result?
2. Does the client need to distinguish "does not exist", "not yet created", "hidden", and "no matching items"?
3. Is the resource checked against an authoritative data source or only a cache?
4. Could empty completion be misinterpreted by clients or middleware as the server failing to return a response?
5. Do we need to return additional ID, status, cursor, version, or check timestamp?
6. Which situations must emit an application error, authorization error, or infrastructure error?

For public routes or routes used by multiple clients, a response DTO with a status enum is usually easier to evolve than relying on empty completion. If the contract is very simple and empty completion has an unambiguous meaning, `Mono.empty()` can be used, but document it clearly and test both sides.

## 12. Testing and Observability

Tests should cover the following branches:

- **With result:** `Mono` emits exactly one response and completes.
- **Empty completion:** emits no value, completes successfully; client handles according to contract.
- **Empty data payload:** a payload with 0 data bytes is still received as an item if allowed by the application.
- **NOT_FOUND:** response DTO or application error has the right code and is not confused with empty completion.
- **Empty list:** client receives an empty collection/page, not a missing response.
- **Technical error:** timeout or database outage is not turned into `NOT_FOUND`.
- **Authorization:** denied resource access is handled per policy without leaking data.
- **Compatibility:** older clients handle new statuses or added response fields according to compatibility rules.

`StepVerifier` can verify publisher semantics:

```java
StepVerifier.create(Mono.<Device>empty())
    .expectComplete()
    .verify();

StepVerifier.create(Mono.error(new DeviceNotFoundException("device-42")))
    .expectError(DeviceNotFoundException.class)
    .verify();
```

RSocket integration tests should verify how the framework maps empty completion, empty payloads, and errors over the transport. Track separate metrics for empty responses, `NOT_FOUND`, authorization failures, timeouts, transport errors, and dependency unavailable. If all are counted together as "no data", operations teams will struggle to diagnose incidents.

## 13. Design Rules

1. Use `Mono.empty()` when the contract defines emitting no value as a normal outcome.
2. Use `NOT_FOUND` when the server needs to confirm explicitly that the resource does not exist in the query scope.
3. Use an empty collection/page for list queries with zero items.
4. Use an application error for operations that cannot proceed because a required resource does not exist.
5. Do not convert timeouts, database errors, or transport errors into empty completion or `NOT_FOUND`.
6. Distinguish empty completion from a payload with 0 data bytes.
7. Handle `null` at data boundaries; avoid letting `justOrEmpty` mask unintended bugs.
8. Document semantics explicitly in the route contract and test both server and client.

An empty result is a state of a reactive stream: no item was emitted before completion. `NOT_FOUND` is a business conclusion about a specific resource. When the API states this difference clearly, clients can render accurate states, choose appropriate retries, and avoid confusing infrastructure failures with missing data.
