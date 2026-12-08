# Putting Time, Randomness, and External Service Dependencies into Explicit Contracts

In the `CODE_QUALITY_FUNDAMENTALS` module, code quality is viewed through the properties that make software **reliable, understandable, and easy to change**. In the **Testability** chapter, a common reason tests become slow, flaky, or hard to reproduce is business code reading the system clock, generating random numbers, and calling external services directly. When that happens, the same visible inputs can yield different results depending on the time of day, generator history, or network state.

For example, a feature picks an offer for a user from a list provided by a partner service, but only during a campaign window. The outcome depends on at least three factors:

1. **Current time:** has the campaign started or ended?
2. **Randomness:** which offer in the list is selected?
3. **External service:** which offers does the partner return today, and are there network errors?

If these three factors sit hidden inside `Instant.now()`, `new Random()`, and an HTTP call in the middle of a method, testers must wait for the right clock time, hope the random branch hits, and rely on a live network. A more sustainable design **turns those uncontrolled sources into dependencies with explicit contracts**, then passes them into the component containing business rules.

After this lesson, you will be able to:

- Identify non-deterministic dependencies and hidden side effects in code.
- Use `java.time.Clock` to control time and test exact boundary values.
- Separate random selection into a contract with bounded inputs and outputs; understand when `SecureRandom` is needed.
- Define external service ports in business language, including results, errors, timeouts, and retry responsibility.
- Design network-independent unit tests and boundary integration tests for adapters.
- Evaluate testability without creating abstractions for every line of code.

## 1. The Problem: Same Inputs, Different Results

Consider a rough Java example:

```java
import java.time.Instant;
import java.util.List;
import java.util.concurrent.ThreadLocalRandom;

final class FlashOfferController {
    private final PartnerOfferHttpClient client = new PartnerOfferHttpClient();

    String chooseOffer(Instant campaignEndsAt) {
        if (!Instant.now().isBefore(campaignEndsAt)) {
            return "CLOSED";
        }
        List<String> offers = client.fetchOffers();
        if (offers.isEmpty()) {
            return "NONE";
        }
        int index = ThreadLocalRandom.current().nextInt(offers.size());
        return offers.get(index);
    }
}
```

Here, `PartnerOfferHttpClient` is an illustrative name for an application client, not a built-in JDK class. Notice that `chooseOffer` decides three external sources of information on its own: clock, randomness, and HTTP.

Risk analysis:

| Hidden Dependency | Failure or Difficulty in Testing | What Must Be Clarified in the Contract |
| --- | --- | --- |
| `Instant.now()` | Test cases near expiration can fail depending on execution time | Which clock is used, inclusive vs. exclusive boundary, does time zone matter? |
| `ThreadLocalRandom.current()` | Cannot proactively pick a branch; bugs may appear only for rare random elements | Value range, desired distribution, thread-safety assumptions |
| `client.fetchOffers()` | Requires network/credentials; changing responses; timeouts slow the suite | What does an empty list mean, which errors occur, who handles timeouts and retries? |
| Instantiating client directly inside class | Hard to replace with a fake and hard to test rules in isolation | Who creates, configures, and manages the client lifecycle? |

Note: **testability** does not mean "every function must be pure" or "every object must have an interface." The core idea is that to verify a rule, the tester can **control inputs and observe outcomes** without depending on factors outside the test's scope.

## 2. Treating Dependencies as Part of the Contract

A useful contract should specify at least:

- **Valid inputs and ranges:** e.g. `nextInt(bound)` requires `bound > 0`; start timestamp must precede end timestamp.
- **Outputs and semantics:** e.g. an empty offer list means no valid offers exist, distinct from being unable to reach the service.
- **Side effects:** which component is allowed to make network calls, persist data, or emit events?
- **Errors:** which cases return normal results versus categorized errors?
- **Timing and lifecycle:** where are timeouts applied, and is the dependency thread-safe across concurrent threads?
- **Retry guarantees:** does repeating the same request create a new transaction?

A view of dependency direction:

```mermaid
flowchart TD
    A["FlashOfferService<br/>Offer selection rules"]
    B["Clock<br/>Current instant"]
    C["RandomIndex<br/>Position in list"]
    D["OfferCatalog<br/>Offer list source"]
    E["JDK Clock.systemUTC"]
    F["ThreadLocalRandom"]
    G["Partner HTTP adapter"]
    A --> B
    A --> C
    A --> D
    E -. "supplies time" .-> B
    F -. "implements" .-> C
    G -. "implements" .-> D
```

The business class receives its dependencies via its constructor. Application startup code (*composition root*) chooses real implementations; tests choose a fixed clock, a predictable number source, and a fake catalog.

**Contracts should carry business meaning.** For instance, `OfferCatalog.loadOffers()` expresses the need to load offers; do not force offer-selection logic to know about URLs, HTTP status codes, headers, or vendor JSON. Conversely, for time, the JDK already provides a suitable `Clock` contract, so there is rarely a need to invent a custom `TimeProvider`.

## 3. Time Dependency: Using `Clock`

### 3.1. Avoid Reading Current Time at Multiple Points

Scattered calls to `Instant.now()` can return different instants within a single operation. If a function checks the start with one call and checks the end with another, time may cross the boundary between reads. Depending on business rules, that can yield hard-to-explain decisions.

Instead, inject `Clock` and read **a single `Instant now = clock.instant()`** for every decision that must be consistent at one timestamp:

```java
import java.time.Clock;
import java.time.Instant;
import java.util.Objects;

final class CampaignWindow {
    private final Clock clock;
    private final Instant startsAt;
    private final Instant endsAt;

    CampaignWindow(Clock clock, Instant startsAt, Instant endsAt) {
        this.clock = Objects.requireNonNull(clock);
        this.startsAt = Objects.requireNonNull(startsAt);
        this.endsAt = Objects.requireNonNull(endsAt);
        if (!startsAt.isBefore(endsAt)) {
            throw new IllegalArgumentException("startsAt must precede endsAt");
        }
    }

    boolean isActive() {
        Instant now = clock.instant();
        return !now.isBefore(startsAt) && now.isBefore(endsAt);
    }
}
```

This example chooses the interval **[startsAt, endsAt)**: **inclusive** start, **exclusive** end. These two bounds are part of the contract; changing `now.isBefore(endsAt)` to `!now.isAfter(endsAt)` would keep the campaign active at the **exact** end timestamp.

### 3.2. Testing Time with `Clock.fixed`

Instead of adding `Thread.sleep()` or waiting for a real timestamp, use a fixed clock:

```java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

class CampaignWindowTest {
    private static final Instant START = Instant.parse("2027-01-01T10:00:00Z");
    private static final Instant END   = Instant.parse("2027-01-01T11:00:00Z");

    @Test
    void campaignStartsInclusively() {
        Clock clock = Clock.fixed(START, ZoneOffset.UTC);
        assertTrue(new CampaignWindow(clock, START, END).isActive());
    }

    @Test
    void campaignEndsExclusively() {
        Clock clock = Clock.fixed(END, ZoneOffset.UTC);
        assertFalse(new CampaignWindow(clock, START, END).isActive());
    }

    @Test
    void campaignNotStartedYet() {
        Clock clock = Clock.fixed(START.minusNanos(1), ZoneOffset.UTC);
        assertFalse(new CampaignWindow(clock, START, END).isActive());
    }
}
```

Boundary cases run instantaneously, independent of machine speed. A `Clock.fixed` also helps reproduce bugs that previously occurred only at a specific moment.

### 3.3. Time Zones, Clocks, and Timeouts Are Three Separate Concerns

- `Instant` represents a point on the timeline; suited for comparing precisely defined deadlines.
- `LocalDate`, `LocalTime`, and `ZonedDateTime` involve calendars and local time; a rule like "ends at 23:59 in Vietnam" must be interpreted in the chosen `ZoneId` before converting to `Instant`.
- During Daylight Saving Time transitions in DST time zones, a local hour may be skipped or occur twice; never assume every day is always 24 hours long.
- `Clock` is for **wall-clock time**; system time can be adjusted. When measuring elapsed duration or enforcing internal deadlines requiring a monotonic clock, use an elapsed-time source such as `System.nanoTime()` or a corresponding abstraction—do not assume `Clock.instant()` is strictly monotonic.

Passing `Clock` solves testability of time-based rules; **network timeouts** still must be configured on the HTTP client or adapter and do not appear automatically when adding `Clock`.

## 4. Randomness Dependency: Define Value Domain and Purpose

Randomness serves two distinct needs:

1. **Randomness for ordinary business behavior:** picking recommendations, sampling, adding *jitter* to retries. Tests typically need fixed values to reach each branch.
2. **Randomness for security:** generating login tokens, OTPs, recovery codes, nonces, or keys. The requirement is not merely "hard to guess in one run" but a cryptographically appropriate generator, usually `SecureRandom`. Never use a predictable seed in production just for testing convenience.

For picking an index in a list, this small contract fits well:

```java
@FunctionalInterface
interface RandomIndex {
    // bound > 0; result lies in [0, bound).
    int nextInt(int bound);
}
```

In production code, calls can delegate to an appropriate random source:

```java
import java.util.concurrent.ThreadLocalRandom;

RandomIndex productionRandom =
        bound -> ThreadLocalRandom.current().nextInt(bound);
```

In tests:

```java
RandomIndex alwaysFirst = bound -> 0;
RandomIndex alwaysLast = bound -> bound - 1;
```

Thus, a test case can target the first or last element branch deterministically instead of looping thousands of times hoping to hit the desired value. Using `Random` or `RandomGenerator` with a fixed seed is also useful to replay a sequence in appropriate tests; however, when testing **one specific branch**, a fake returning a designated outcome expresses intent more clearly. Do not tie testability to the specific algorithm or output sequence of a generator the lesson is not testing.

### 4.1. Do Not Confuse Random Input with Uniqueness

Picking a random index to choose an offer does not guarantee **each user receives only one offer** or **transaction codes never collide**. If business rules require uniqueness, you need an identifier and a persistence/deduplication mechanism at the appropriate data store.

Conversely, in random selection for user experience, if the requirement states "all choices have equal probability," the production implementation must distribute fairly; a fake that always picks `0` is strictly for branch testing and cannot prove the distribution of the real algorithm.

### 4.2. Isolate Security Randomness with Its Own Contract

For security tokens, define a `TokenGenerator` expressing length, encoding, unpredictability, and token lifecycle requirements. The real adapter uses `SecureRandom` with generation logic that preserves entropy; tests of logic calling the token generator can inject a fake returning a known value. Testing **security token generation quality** itself must be performed separately on the real implementation; never swap `SecureRandom` for a predictable source in production.

## 5. External Services: Push Technical Protocols to the Boundary

An out-of-process call can fail in many ways: timeouts, dropped connections, authentication errors, rate limits, malformed payloads, or business errors from the service. If business methods handle every HTTP status directly, they become coupled to provider details.

A **port** should describe what the application needs, for example:

```java
import java.util.List;

record Offer(String code, String title) {}

@FunctionalInterface
interface OfferCatalog {
    // Returns a non-null list with non-null elements.
    // An empty list means no offers are available.
    // Infrastructure errors are mapped to CatalogUnavailableException.
    List<Offer> loadOffers();
}

final class CatalogUnavailableException extends RuntimeException {
    CatalogUnavailableException(String message, Throwable cause) {
        super(message, cause);
    }
}
```

The contract distinguishes two different outcomes:

- `List.of()` is a **valid** outcome: the service responded successfully, and there are no offers to choose from.
- `CatalogUnavailableException` is a **technical failure**: a reliable list cannot be obtained at call time.

Never silently turn all network errors into an empty list, because doing so makes the software interpret a vendor outage as "no offers available." If business rules **explicitly allow a fallback**, define the fallback clearly, make it monitorable, and test it as a policy.

### 5.1. Adapter Translates Errors and Data

The adapter handles URLs, protocols, authentication, timeout configuration, and converting responses to application types. In the minimal example below, `ExternalOfferClient` is an illustrative contract for an actual transport client library:

```java
import java.io.IOException;
import java.util.List;
import java.util.Objects;

interface ExternalOfferClient {
    List<Offer> fetch() throws IOException;
}

final class RemoteOfferCatalog implements OfferCatalog {
    private final ExternalOfferClient client;

    RemoteOfferCatalog(ExternalOfferClient client) {
        this.client = Objects.requireNonNull(client);
    }

    @Override
    public List<Offer> loadOffers() {
        try {
            return List.copyOf(client.fetch());
        } catch (IOException e) {
            throw new CatalogUnavailableException(
                    "Offer catalog request failed", e);
        }
    }
}
```

Under this contract, the adapter translates declared I/O errors into an application exception; `List.copyOf` returns an unmodifiable list copy so callers cannot mutate it (assuming `Offer` elements are immutable like the example record). A partner returning `null` or `null` elements is a **data-contract violation** that must have a defined handling and monitoring strategy rather than defaulting to empty.

In a real HTTP implementation, add handling by status code category, response size limits, connect and read timeouts, cancellation/interruption, authentication, retryable error classification, and sensitive-data scrubbing in logs. The adapter example above illustrates **where responsibilities live**, not a complete production HTTP client.

### 5.2. Error Contracts, Retries, and Deadlines

| Scenario | Clear Boundary Representation | Questions to Decide |
| --- | --- | --- |
| No data | Empty list or business `NOT_FOUND` result | Is this a normal outcome or an error? |
| Timeout / network unavailable | Technical exception or categorized error result | Should it be retried, and what is the maximum total wait time? |
| Auth / config error | Error that should not be blindly retried | Who operates and receives alerts? |
| Rate limited | Specific error or backoff metadata per contract | Does the provider specify a wait duration? |
| Malformed response | Data-contract error with safe diagnostics | Is there a valid fallback or must processing stop? |
| Lost response after side effect succeeded | Uncertain state | Is there an idempotency key or status lookup to retry safely? |

A **read-only** operation without side effects is generally easier to retry than a write operation. For actions like charging a payment or issuing a voucher, a timeout does not prove the previous attempt failed; retrying without deduplication can produce duplicate effects.

Retry placement must be explicit: one bounded retry layer with an overall deadline is much easier to observe than multiple nested retry loops multiplying actual call counts unexpectedly. If retries involve waiting, placing the wait behind a separate interface lets tests avoid real-time `sleep`. You must still test max attempts, error classification, cancellation, and retry risks on side effects.

## 6. Combined Java Example: Selecting an Offer Within a Campaign Window

Business requirements for the example:

- Campaign is active during **[startsAt, endsAt)**.
- Outside that window: do not fetch offers from the external service and do not generate random numbers.
- During the active window: load the offer list once; if empty, no offer is returned; if non-empty, select one element via a valid index.
- When the catalog is unavailable: raise a clear infrastructure error so the caller handles it per policy.
- A call to choose an offer only **suggests** one item. It does not reserve inventory, grant entitlement, or guarantee an offer is issued only once per user.

This last rule bounds the contract: if later you must issue unique vouchers and persist records, you need synchronized storage/idempotency; changing the random generator alone is insufficient.

### 6.1. Business Class Depending on Contracts

Example using JDK 17 or newer, with `Offer`, `OfferCatalog`, and `RandomIndex` introduced above:

```java
import java.time.Clock;
import java.time.Instant;
import java.util.List;
import java.util.Objects;
import java.util.Optional;

final class FlashOfferService {
    private final Clock clock;
    private final RandomIndex randomIndex;
    private final OfferCatalog catalog;
    private final Instant startsAt;
    private final Instant endsAt;

    FlashOfferService(
            Clock clock,
            RandomIndex randomIndex,
            OfferCatalog catalog,
            Instant startsAt,
            Instant endsAt) {
        this.clock = Objects.requireNonNull(clock);
        this.randomIndex = Objects.requireNonNull(randomIndex);
        this.catalog = Objects.requireNonNull(catalog);
        this.startsAt = Objects.requireNonNull(startsAt);
        this.endsAt = Objects.requireNonNull(endsAt);
        if (!startsAt.isBefore(endsAt)) {
            throw new IllegalArgumentException("Invalid campaign window");
        }
    }

    Optional<Offer> chooseOffer() {
        Instant now = clock.instant();
        if (now.isBefore(startsAt) || !now.isBefore(endsAt)) {
            return Optional.empty();
        }

        List<Offer> offers = List.copyOf(catalog.loadOffers());
        if (offers.isEmpty()) {
            return Optional.empty();
        }

        int index = randomIndex.nextInt(offers.size());
        return Optional.of(offers.get(index));
    }
}
```

Key design points to notice:

1. **No direct system clock or network calls in logic:** the class knows only `Clock`, `RandomIndex`, and `OfferCatalog`. Startup wiring chooses the implementations.
2. **Time read once:** eligibility is evaluated against a single timestamp for one offer-selection decision.
3. **No unnecessary calls:** outside the active window, catalog is never accessed; when catalog is empty, random is never called.
4. **No swallowed errors:** catalog exceptions are not turned into `Optional.empty()`.
5. **Clear yet intentionally minimal result:** `Optional.empty()` currently covers both "campaign inactive" and "no offers available." If callers must distinguish them for UI or monitoring, switching to an explicit result type with named states is better.

**When eligibility is checked is also a business decision.** This code checks before loading the catalog. If the external call runs past the end timestamp, a result may still be returned after the campaign ends. If "offers may only be issued before expiration" is mandatory, define a **final decision timestamp** and re-check/enforce it in the actual issuance operation. That guarantee cannot be inferred from a single `Clock` read before a network call.

### 6.2. Wiring in Production

Application startup code can wire:

```java
import java.time.Clock;
import java.time.Instant;
import java.util.concurrent.ThreadLocalRandom;

Clock realClock = Clock.systemUTC();
RandomIndex realRandom =
        bound -> ThreadLocalRandom.current().nextInt(bound);
OfferCatalog realCatalog = new RemoteOfferCatalog(realExternalClient);

FlashOfferService service = new FlashOfferService(
        realClock,
        realRandom,
        realCatalog,
        Instant.parse("2027-01-01T10:00:00Z"),
        Instant.parse("2027-01-01T11:00:00Z"));
```

In this wiring illustration, `realExternalClient` is an `ExternalOfferClient` supplied by infrastructure configuration. Creating the HTTP client, setting credentials, timeouts, and closing resources belong in application configuration; this snippet only depicts **how dependencies connect**, not a standalone compilable Java file without declaring the client.

A dependency injection framework is not mandatory. Manual constructor injection suffices to make dependencies explicit and swappable in tests. Frameworks simply help organize wiring as component counts grow.

### 6.3. Unit Testing with Fixed Clock, Predictable Random, and Fake Catalog

The following JUnit 5 tests combine the types from sections 5–6. They verify both **outcomes** and **not calling** dependencies when unnecessary:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.io.IOException;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.List;
import java.util.Optional;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

class FlashOfferServiceTest {
    private static final Instant START =
            Instant.parse("2027-01-01T10:00:00Z");
    private static final Instant END =
            Instant.parse("2027-01-01T11:00:00Z");

    @Test
    void exactlyAtStartCanSelectTheLastOffer() {
        Clock clock = Clock.fixed(START, ZoneOffset.UTC);
        AtomicInteger calls = new AtomicInteger();

        OfferCatalog catalog = () -> {
            calls.incrementAndGet();
            return List.of(
                    new Offer("A", "10% off"),
                    new Offer("B", "Free shipping"));
        };
        RandomIndex last = bound -> bound - 1;
        FlashOfferService service =
                new FlashOfferService(clock, last, catalog, START, END);

        assertEquals(
                Optional.of(new Offer("B", "Free shipping")),
                service.chooseOffer());
        assertEquals(1, calls.get());
    }

    @Test
    void exactlyAtEndSkipsCatalogAndRandom() {
        Clock clock = Clock.fixed(END, ZoneOffset.UTC);
        AtomicInteger catalogCalls = new AtomicInteger();

        OfferCatalog catalog = () -> {
            catalogCalls.incrementAndGet();
            return List.of(new Offer("A", "10% off"));
        };
        RandomIndex failIfUsed = bound -> {
            throw new AssertionError("Random should not be called");
        };
        FlashOfferService service =
                new FlashOfferService(clock, failIfUsed, catalog, START, END);

        assertTrue(service.chooseOffer().isEmpty());
        assertEquals(0, catalogCalls.get());
    }

    @Test
    void emptyCatalogDoesNotConsumeRandom() {
        Clock clock = Clock.fixed(START, ZoneOffset.UTC);
        OfferCatalog catalog = List::of;
        RandomIndex failIfUsed = bound -> {
            throw new AssertionError("Random should not be called");
        };
        FlashOfferService service =
                new FlashOfferService(clock, failIfUsed, catalog, START, END);

        assertTrue(service.chooseOffer().isEmpty());
    }

    @Test
    void unavailableCatalogIsNotTreatedAsEmpty() {
        Clock clock = Clock.fixed(START, ZoneOffset.UTC);
        OfferCatalog catalog = () -> {
            throw new CatalogUnavailableException(
                    "Catalog unavailable", new IOException("timeout"));
        };
        RandomIndex first = bound -> 0;
        FlashOfferService service =
                new FlashOfferService(clock, first, catalog, START, END);

        assertThrows(
                CatalogUnavailableException.class,
                service::chooseOffer);
    }
}
```

These cases do not wait for real time and do not touch the network. A fixed clock tests exact start/end boundaries; a fake random forces selecting the last element; a fake catalog actively yields an empty list or an error. External dependency errors propagate so caller-layer policy decides how to respond.

Additional cases that may be needed depending on the real contract:

- Timestamps **immediately before** start and **immediately before** end.
- Single-element lists, large lists, or invalid data from the adapter.
- Index generator returning outside the valid range: this is a **RandomIndex contract violation**; decide whether defensive checks belong at the business boundary or are guarded by testing the implementation.
- Repeated identical requests: random selection each time can yield different results. If the same `requestId` must return the same offer, you must **persist the confirmed choice** and define an idempotency policy.
- Concurrent calls: are the catalog and random implementations safe to share? If a fake holds mutable state, each test must avoid leaking state into other tests.

### 6.4. Testing the Adapter at the Boundary

`FlashOfferService` is not responsible for JSON or HTTP status codes. Yet `RemoteOfferCatalog` still must be verified separately:

| Adapter Test Case | Evidence to Gather |
| --- | --- |
| Success response with two offers | Data maps accurately to `Offer` and the list is not unexpectedly mutated. |
| Success response, empty | Adapter returns `List.of()`, throws no error. |
| Timeout or connection failure | Adapter maps to contracted infrastructure error, preserving useful cause. |
| 401/403, 429, 5xx | Errors are classified accurately; retries happen only when policy permits. |
| Malformed JSON, missing fields, null values | Never silently accepts bad data as valid results. |
| Cancelled/interrupted connection and slow requests | Does not hang indefinitely; cancellation and timeouts are enforced properly. |

You can use an HTTP stub server, contract environment, or partner sandbox depending on verification needs. **Mocking the adapter interface does not test** URLs, serialization/deserialization, real timeouts, headers, or HTTP handling rules. Hence unit tests and integration tests answer different questions; both contribute to reliability.

## 7. When to Add a Contract, and When Not To?

The general principle is **where variability sits at a boundary, place substitutability at that boundary**:

| Situation | Usually Reasonable Choice | What to Avoid |
| --- | --- | --- |
| Need to test deadlines in Java | Inject standard JDK `Clock` | Writing a custom time interface wrapping one method without reason |
| Need to pick a random branch in unit tests | Inject `RandomIndex` or suitable generator | Using sleep/loops to "wait" for the desired branch |
| Need to generate codes for security | Dedicated token-generation contract, adapter using `SecureRandom` | Using a predictable seed or ordinary generator in production |
| Business logic reads data from a partner | Inject port like `OfferCatalog` | Letting business code know HTTP responses, URLs, or SDK exceptions |
| Pure function with no external dependencies | Call the function directly with data | Creating interfaces for every function just to mock |
| Need to test retry/backoff | Inject retry policy and appropriate wait/time source | Using `Thread.sleep()` in unit tests to wait real time |
| Multiple external calls forming a stateful workflow | Define transaction/reconciliation, idempotency, and error-state contracts | Assuming mocking an API client guarantees business safety |

**Separating dependencies does not mean replacing every real tool with a mock.** The goal is for each test to focus on one layer of responsibility: logic uses fakes, adapters use integration/contract tests, and user journeys use selective end-to-end tests.

## 8. Common Mistakes and How to Spot Them

### 8.1. Non-Deterministic Sources Still Hidden Deeper Down

Accepting `Clock` in a constructor while a deep helper still calls `LocalDate.now()`, or accepting `RandomIndex` while one branch still calls `Math.random()`, leaves some execution paths hard to control. When refactoring, trace every actual point reading time, generating randomness, or making network calls across **the entire business flow under consideration**.

### 8.2. Over-Mocking Implementation Details

If a test forces a service to call three internal methods in an exact order when the contract only requires "pick one valid offer," a behavior-preserving refactor can break the test. Verify **outcomes and business-meaningful interactions**; only assert call order, call count, or non-invocation when that is a genuine requirement, such as not querying the partner when the campaign is closed.

### 8.3. Fake Having a Different Contract from Real Implementation

A fake `OfferCatalog` always returning valid data can make business logic look right while the real adapter occasionally returns `null`, duplicates, or format errors. Define the contract and test the adapter independently so fakes never "permit" behavior production forbids, or vice versa.

With randomness, a fake returning values outside `[0, bound)` no longer models a valid implementation. If you use such a fake to test defensive handling, document clearly that it tests a **contract violation**, not a valid random outcome.

### 8.4. Using Real Time to Test Boundaries

`Thread.sleep(1000)` does not guarantee a test hits the exact boundary and easily causes slow or flaky CI runs. A fixed or controllable clock verifies boundary reasoning directly. For real scheduled jobs, integration tests are still needed for scheduling, wakeups, cancellations, and delays, because `Clock` does not replace the scheduler itself.

### 8.5. Retrying Side-Effecting Operations Like Reads

If a write succeeds yet the response is lost, blind retries can create two charges, two orders, or two vouchers. Design must specify the **source of truth**, request identifier, state lookup, and deduplication mechanism, rather than merely testing that the right exception type is thrown.

### 8.6. Overlooking Sharing and Lifecycle

A call-counting fake stored in a `static` variable and reused across parallel tests can make results depend on execution order. A stateful generator that is not thread-safe can fail in production even when all single-threaded unit tests are green. Dependency contracts should specify sharing scope, thread safety, resource initialization/closing, and data publication.

## 9. Process for Improving Testability in Existing Code

An incremental path is usually more effective than rewriting the entire architecture:

1. **Describe existing behavior:** inputs, expected outcomes, edge cases, external errors, and side effects. Identify where outcomes currently depend on environment.
2. **Identify uncontrolled sources:** clocks, randomness, HTTP clients, SDKs, environment variables, global state, and runtime-mutable configuration.
3. **Define necessary contracts:** use `Clock` where suitable; create concise business interfaces for random sources or external services; specify values, errors, timeouts, and retries.
4. **Inject dependencies at boundaries:** via constructors or method parameters; keep real implementation wiring at startup/infrastructure layers. Do not let inner helpers recreate hidden dependencies.
5. **Guard behavior with tests:** fix time, dictate random outputs, return success/empty/error proactively from fakes; cover critical business branches.
6. **Verify adapters separately:** HTTP contracts, serialization, network failures, timeouts, cancellation/retry scenarios; use appropriate test environments.
7. **Re-evaluate costs:** are rules clearer, and are tests more stable, fast, and diagnosable? Did unnecessary pass-through layers emerge?

High test coverage alone does not prove good testability. A more useful outcome is that developers can recreate scenarios to test, observe results clearly, diagnose failures by cause, and swap external implementations without modifying business logic.

## 10. Practice Exercises

**Exercise 1 — Tight Time Boundaries.** An offer is valid from 10:00 until before 11:00 UTC. Write tests at 09:59:59.999999999, 10:00:00, 10:59:59.999999999, and 11:00:00 using `Clock.fixed`. State the difference between UTC time and a requirement starting at 10:00 local time.

**Exercise 2 — Controlled Random Outcomes.** Given a list of three offers, use a fake `RandomIndex` choosing positions 0 and 2 in two separate test cases. Explain why this test does not prove uniform randomness in the production implementation.

**Exercise 3 — Extracting an Adapter.** Refactor code making direct HTTP calls for offers to use `OfferCatalog`. Define how to distinguish empty data, 429, 503, and malformed JSON. Specify timeout placement and maximum retry policy.

**Exercise 4 — Avoiding Unnecessary Dependency Calls.** Write a fake catalog counting calls and a fake random throwing `AssertionError` if invoked. Verify that outside the campaign window, `chooseOffer()` calls neither dependency.

**Exercise 5 — Detecting Non-Deterministic Results.** Two calls to `chooseOffer()` for the same user can pick two different offers. If the business rule changes to "each `requestId` receives one unique offer that can be read back," propose the state to store, conditional recording mechanism, and handling for two concurrent arrivals. Point out what falls outside the `RandomIndex` contract.

**Exercise 6 — Handling Timeouts on Write Operations.** An external service issued a voucher, yet the application lost the response. Describe why the client cannot conclude the operation failed, how to use an idempotency key, and how to look up status before retrying.

**Exercise 7 — Code Review.** A class accepts `Clock` in its constructor yet calls `Instant.now()` inside a helper, calls `Math.random()` in a promotional branch, and creates `new HttpClient` on every use. Identify which dependencies remain hidden, propose the minimal refactor, and list tests proving the improvement.

**Self-assessment criteria:** the solution can recreate testable scenarios without relying on real time, randomness, or network; input/output/error contracts are explicit; retry and side-effect responsibilities are defined; and the real adapter is still verified at an appropriate test layer.

## Takeaways

**Good testability starts with dependencies that are visible and controllable.** For time, prefer `Clock` and define exact validity boundaries. For randomness, place generation behind a purpose-fit contract and keep security randomness on safe implementations. For external services, use business-aligned ports and adapters to handle protocols, timeouts, payloads, and errors. Then use fakes to test logic decisions, integration tests to verify adapters, and establish deduplication for side-effecting operations. The ultimate goal is code that is **easy to understand, safe to change, and verifiable with trustworthy evidence**, not a high count of mocks or interfaces.
