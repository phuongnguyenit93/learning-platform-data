# Providing Time, Identifiers, and External Data Through Abstractions When Needed

## 1. Problem: Business Rules Can Accidentally Depend on the Outside World

Suppose an e-commerce system needs to issue a promotional quote:

- Promotions may only be issued while a campaign is active.
- **GOLD** members receive a 10% discount and **STANDARD** members receive a 5% discount.
- Quotes carry an identifier for persistence and lookup; validity lasts at most 10 minutes.
- Membership tier is supplied by an external customer service and may expire.

A hasty implementation lets `PromotionQuotePolicy` call `Instant.now()`, `UUID.randomUUID()`, and the membership HTTP API directly. The result is a class that looks like business logic yet suffers from three non-policy reasons to change: the clock, ID generation, and the vendor's API contract.

```java
// Anti-example: domain service pulls dependencies from the environment.
public Quote issueQuote(String customerId, long subtotalVnd) {
    Instant now = Instant.now();                  // Hidden clock
    UUID id = UUID.randomUUID();                 // Hidden randomness
    String tier = httpClient.getTier(customerId); // External protocol/SDK
    // Calculate discount and save quote...
}
```

This causes several problems:

1. **Flaky tests:** calling with the same data at two different times can yield different outcomes; tests near campaign start/end boundaries become flaky.
2. **Hard to reproduce decisions:** it is unclear what exact timestamp and customer data were used.
3. **Inverted dependencies:** domain must know HTTP clients, SDKs, or ID generation environments, violating separation of policy from details.
4. **Poor failure handling:** a membership API timeout can be mistaken for a low customer tier instead of “unable to verify promotion eligibility.”
5. **Hard to swap:** changing the membership service, ID algorithm, or time synchronization touches discount-decision code.

This lesson belongs to the **Domain Services** chapter of module `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE`. Following module goals, we apply Clean Architecture to separate business policies from UI, databases, and frameworks via the **Dependency Rule**, using entities, use cases, boundaries, adapters, and composition roots while deliberately testing dependencies.

**Learning objectives:** after this lesson, you will be able to identify when to abstract clocks, ID generators, and external data sources; design ports in the right owning layer; write easily testable domain services; organize adapter mapping; and manage freshness, data-source errors, uniqueness, and consistency.

## 2. Distinguishing Domain Service, Application Service, and Adapter

A **Domain service** executes a **business policy or calculation** that does not naturally belong to a single entity or value object. For example, `PromotionQuotePolicy` chooses a discount rate based on membership tier, campaign window, and quote expiration.

An **Application service/use case** orchestrates **an application goal**: reading membership tier, obtaining current time, invoking the domain policy, issuing an ID, and saving the quote.

**Adapters** work with **concrete mechanisms**: machine clock, UUID generator, customer service over HTTP, SQL, queues, or SDKs. The **Composition root** selects adapters and supplies them to the use case.

| Question | Domain service | Application service / use case | Adapter / infrastructure |
| --- | --- | --- | --- |
| Primary responsibility | Decide right/wrong and compute per domain policy | Step ordering and outcome of an action | Fetch and translate technical details |
| Example | “GOLD gets 10% off while tier is active” | “Read tier, lock timestamp, compute quote, issue ID, save” | “GET /members/{id}/tier” or “read `Clock.instant()`” |
| Types it should know | Domain entities, value objects, business snapshots | Domain types and appropriate output ports | Port types, HTTP/SQL/SDK |
| Reason to change | Discount/validity policy changes | Quote issuance workflow changes | Vendor, framework, schema, or ID strategy changes |
| Testing focus | Examples, thresholds, invariants, deterministic calculations | Orchestration, call counts, errors, persistence | Mapping, availability, integration, vendor contracts |

A **pure domain service** receives input data and produces a policy result; it does not need to query the clock or make HTTP calls itself. Whenever validated data can be passed into a domain service as a **parameter**, prefer that simpler approach.

A domain service does not have to be a class suffixed with `Service`. It can be a pure function or a policy object. Do not move logic out of an entity merely because it uses time: if a rule is tightly bound to entity state, the entity can take `Instant now` as a parameter and protect its own state transitions.

## 3. General Principle: Turn Implicit Dependencies Into Explicit Inputs

A business decision typically needs:

```text
Result = Policy(Business State, Eligibility Facts, Evaluation Timestamp)
```

Here, the **policy** belongs in the domain; **fetching eligibility facts and timestamps** is usually coordinated by the use case through abstractions. ID decisions are commonly issued in application before creating/saving an entity.

### 3.1. Two Common Design Patterns

**Pattern A — Pass values into the domain (usually the first choice):**

```java
// Pure domain code; never reads the clock or calls the network itself.
Decision decide(Order order, CustomerTierSnapshot tier, Instant now);
```

The use case fetches `tier` from a port, captures `now` from a clock, and passes both into the policy. Benefit: decisions can be replayed with exact inputs; tests need no HTTP or clock mocks inside the domain.

**Pattern B — Domain depends on an abstraction when genuinely needed:**

```java
// Conceptual example: domain-owned port, independent of SDKs.
interface DomainCalendar {
    boolean isBusinessDay(LocalDate date, Market market);
}
```

When a domain algorithm genuinely must query a stable capability provided externally mid-calculation, the domain can **define an interface in domain language** implemented by an adapter. Even then, consider first whether the use case can gather facts into a pure snapshot. Never let a domain service become an I/O orchestrator across dozens of ports.

### 3.2. When Is an Abstraction Useful?

| Need | When a simple approach suffices | When a dedicated port/adapter helps |
| --- | --- | --- |
| Rule comparing against a timestamp | Pass `Instant now` into entity/policy | Use case needs replaceable “current time,” fixed-time tests, or controlled time sources |
| Value object needs a pre-issued ID | Pass `OrderId` into constructor | Use case must generate IDs, support multiple strategies, or test deterministic IDs |
| Computing discount from a known tier | Pass `CustomerTierSnapshot` into policy | Tier must be loaded from HTTP/DB/cache behind an application-owned contract |
| Pure calculation needing no I/O | Function or domain service taking parameters | **No need** to create new abstractions just to “fill layers” |
| Querying an external exchange rate | Pass `ExchangeRate` with units and validity into policy | Port fetches rates; adapter handles provider, freshness, and errors |

**Not every `Instant.now()` or `UUID.randomUUID()` requires a brand-new interface.** In Java you can inject standard-library `java.time.Clock` and use `Clock.fixed(...)` in tests; IDs can also be generated in simple flows without extra interfaces. The goal is **clarifying dependencies where substitution and testing matter**, not maximizing abstraction count.

## 4. Running Example: Issuing a Promotional Quote

Let us use concrete assumptions to track three external sources:

1. A campaign is active over **[startInclusive, endExclusive)**.
2. GOLD gets **10%** off and STANDARD gets **5%** off the pre-discount subtotal.
3. Customer tier must still be valid at the **evaluation timestamp**.
4. A quote can be used for at most **10 minutes**, and never beyond campaign end or membership tier expiration.
5. The use case persists the quote with its ID and issuance timestamp.

The example uses **whole VND** and integer division to round discounts down. A multi-currency or complex discounting system should use `Money` and explicit rounding policies. The 5%/10% thresholds themselves are **learning assumptions**, not universal rules.

### 4.1. Architecture and Dependency Direction

```mermaid
flowchart TB
    subgraph Entry["Outer Layers"]
      API["HTTP Controller"]
      CLOCK["SystemTimeSource / Clock"]
      UUID["UuidQuoteIdGenerator"]
      LOYAL["LoyaltyTierAdapter / HTTP SDK"]
      SQL["SqlQuoteWriter / Database"]
      ROOT["Composition Root"]
    end
    subgraph Application["Application / Use Case"]
      UC["CreatePromotionQuote"]
      TIMEPORT["TimeSource (port)"]
      IDPORT["QuoteIdGenerator (port)"]
      TIERPORT["CustomerTierReader (port)"]
      WRITEPORT["QuoteWriter (port)"]
    end
    subgraph Domain["Domain / Entity & Domain Service"]
      POLICY["PromotionQuotePolicy"]
      TYPES["CampaignWindow / TierSnapshot / PromotionQuote"]
    end
    API --> UC
    UC --> TIMEPORT
    UC --> IDPORT
    UC --> TIERPORT
    UC --> WRITEPORT
    UC --> POLICY
    UC --> TYPES
    POLICY --> TYPES
    CLOCK -.->|"implements"| TIMEPORT
    UUID -.->|"implements"| IDPORT
    LOYAL -.->|"implements"| TIERPORT
    SQL -.->|"implements"| WRITEPORT
    ROOT --> UC
    ROOT --> CLOCK
    ROOT --> UUID
    ROOT --> LOYAL
    ROOT --> SQL
```

**Import direction:** application depends on domain and interfaces owned by application; adapters depend on interfaces to implement them. Domain knows only business types and core Java—it never imports Spring, HTTP clients, `DataSource`, or UUID generators.

**At runtime:** the use case calls ports; concrete adapters are passed via constructors. Calling outward **does not mean** source code dependencies point the wrong way.

## 5. Design Domain First: Modeling Meaningful Data

Code snippets use Java 17 or newer, with each block representing a logical file. The domain compiles and runs tests without any framework.

### 5.1. Distinct Identifier Types for Customers and Quotes

```java
// example/domain/CustomerId.java
package example.domain;

import java.util.Objects;
import java.util.UUID;

public record CustomerId(UUID value) {
    public CustomerId {
        Objects.requireNonNull(value, "value");
    }
}
```

```java
// example/domain/QuoteId.java
package example.domain;

import java.util.Objects;
import java.util.UUID;

public record QuoteId(UUID value) {
    public QuoteId {
        Objects.requireNonNull(value, "value");
    }
}
```

Both value objects share the underlying storage type `UUID` yet carry different **semantics**. The compiler prevents accidentally passing a `CustomerId` where a `QuoteId` is expected. An ID is a **value**; the quote bearing that ID is a business object with its own lifecycle and ownership.

### 5.2. Validity Windows and Membership Tier Snapshot

```java
// example/domain/CampaignWindow.java
package example.domain;

import java.time.Instant;
import java.util.Objects;

public record CampaignWindow(
        Instant startInclusive, Instant endExclusive) {
    public CampaignWindow {
        Objects.requireNonNull(startInclusive, "start");
        Objects.requireNonNull(endExclusive, "end");
        if (!startInclusive.isBefore(endExclusive)) {
            throw new IllegalArgumentException("Invalid campaign window");
        }
    }

    public boolean contains(Instant now) {
        Objects.requireNonNull(now, "now");
        return !now.isBefore(startInclusive)
                && now.isBefore(endExclusive);
    }
}
```

```java
// example/domain/CustomerTierSnapshot.java
package example.domain;

import java.time.Instant;
import java.util.Objects;

public record CustomerTierSnapshot(
        Tier tier, Instant validUntilExclusive) {

    public enum Tier { STANDARD, GOLD }

    public CustomerTierSnapshot {
        Objects.requireNonNull(tier, "tier");
        Objects.requireNonNull(validUntilExclusive, "validUntilExclusive");
    }

    public boolean isValidAt(Instant now) {
        return Objects.requireNonNull(now, "now")
                .isBefore(validUntilExclusive);
    }
}
```

`CustomerTierSnapshot` contains no `LoyaltySdk.Response` type or provider JSON structure. It states a business fact already translated by an adapter: **tier and expiration timestamp**. In a real product, `observedAt`, verification source, policy version, and confidence level may be added; add them only when rules genuinely require them.

Note: `validUntilExclusive` **does not by itself prove** data is trustworthy; the adapter must verify the source and semantics of fields returned by the provider. An arbitrary snapshot submitted by a client is never enough to grant promotion eligibility.

### 5.3. Domain Service Computes Only on Provided Inputs

```java
// example/domain/PromotionQuotePolicy.java
package example.domain;

import java.time.Duration;
import java.time.Instant;
import java.util.Objects;

public final class PromotionQuotePolicy {
    private static final Duration QUOTE_TTL = Duration.ofMinutes(10);

    public record Decision(long discountVnd, Instant expiresAtExclusive) {}

    public Decision decide(
            long subtotalVnd,
            CustomerTierSnapshot tierSnapshot,
            Instant now,
            CampaignWindow campaign) {
        Objects.requireNonNull(tierSnapshot, "tierSnapshot");
        Objects.requireNonNull(now, "now");
        Objects.requireNonNull(campaign, "campaign");

        if (subtotalVnd <= 0) {
            throw new IllegalArgumentException("Subtotal must be positive");
        }
        if (!campaign.contains(now)) {
            throw new IllegalStateException("Campaign is not active");
        }
        if (!tierSnapshot.isValidAt(now)) {
            throw new IllegalStateException("Membership tier has expired");
        }

        int percent = tierSnapshot.tier()
                == CustomerTierSnapshot.Tier.GOLD ? 10 : 5;
        // Whole VND; floor rounding with overflow detection.
        long discountVnd = Math.multiplyExact(subtotalVnd, percent) / 100L;

        Instant expires = now.plus(QUOTE_TTL);
        if (expires.isAfter(campaign.endExclusive())) {
            expires = campaign.endExclusive();
        }
        if (expires.isAfter(tierSnapshot.validUntilExclusive())) {
            expires = tierSnapshot.validUntilExclusive();
        }
        return new Decision(discountVnd, expires);
    }
}
```

This domain service:

- Receives **a concrete `now` value** instead of calling `Instant.now()`.
- Receives **business snapshots** instead of SDK responses or HTTP clients.
- Generates no IDs and touches no databases—those are not part of calculating a discount.
- Determines discount amount, handles boundary timestamps, and computes expiration per **business policy**.
- Can be recomputed with the same inputs to reproduce results regardless of when tests run.

The `validUntilExclusive` rule uses a half-open interval: if `now` **equals** the expiration timestamp, the data is already expired. Similarly, the campaign is no longer active at `endExclusive`.

### 5.4. Issued Quotes Carry Traceability Data

```java
// example/domain/PromotionQuote.java
package example.domain;

import java.time.Instant;
import java.util.Objects;

public record PromotionQuote(
        QuoteId id,
        CustomerId customerId,
        long subtotalVnd,
        long discountVnd,
        Instant issuedAt,
        Instant expiresAtExclusive) {

    public PromotionQuote {
        Objects.requireNonNull(id, "id");
        Objects.requireNonNull(customerId, "customerId");
        Objects.requireNonNull(issuedAt, "issuedAt");
        Objects.requireNonNull(expiresAtExclusive, "expiresAtExclusive");
        if (subtotalVnd <= 0 || discountVnd < 0
                || discountVnd > subtotalVnd) {
            throw new IllegalArgumentException("Invalid quote amounts");
        }
        if (!issuedAt.isBefore(expiresAtExclusive)) {
            throw new IllegalArgumentException("Quote is already expired");
        }
    }

    public long payableVnd() {
        return subtotalVnd - discountVnd;
    }
}
```

`PromotionQuote` in this example is an **immutable snapshot of an issued quote**, carrying a `QuoteId` for traceability. A record compares by all components; if the model evolves into an aggregate with mutable lifecycle transitions, consider an entity class with state-transition behavior and identity semantics instead of defaulting to a record.

For auditing or recalculation after policy changes, you may also need to store the **policy version** and **snapshot/tier used**, per data and security requirements. `issuedAt` alone cannot reconstruct an exact past decision if the membership service or policies changed later.

## 6. Application Owns Abstractions Tailored to Use Case Needs

The use case needs three replaceable capabilities: reading time, generating IDs, and reading membership tier. It also needs a port to persist results. These contracts reside **in application**, because the pure domain policy only needs already-supplied data.

### 6.1. Port for Time

```java
// example/application/TimeSource.java
package example.application;

import java.time.Instant;

@FunctionalInterface
public interface TimeSource {
    Instant now();
}
```

`TimeSource` expresses the need for an “evaluation timestamp.” Do not force the use case to import a container, NTP SDK, or `GlobalClock` utility class.

A simple Java application can also **inject `java.time.Clock` directly**, which is already a standard-library abstraction, using `Clock.fixed(...)` in tests. Creating a custom `TimeSource` interface is useful when you want application-owned contract terminology, want to hide library choices, or need specialized time sources. Do not create both layers when there is no benefit.

### 6.2. Port for Identifiers

```java
// example/application/QuoteIdGenerator.java
package example.application;

import example.domain.QuoteId;

@FunctionalInterface
public interface QuoteIdGenerator {
    QuoteId nextId();
}
```

The use case asks for **a quote identifier**, not a specific randomness algorithm. An adapter can use UUIDs, ordered distributed IDs, or a corporate numbering scheme, as long as the contract holds.

ID generation alone does not guarantee uniqueness: **persistence still needs unique constraints**, collision handling, and potentially idempotency keys when clients retry requests. Distinguish internal entity IDs from user-facing display codes; the two may have different security or formatting requirements.

### 6.3. Port for External Membership Data

```java
// example/application/CustomerTierReader.java
package example.application;

import example.domain.CustomerId;
import example.domain.CustomerTierSnapshot;

@FunctionalInterface
public interface CustomerTierReader {
    CustomerTierSnapshot readFor(CustomerId customerId);
}
```

The contract returns the domain's **`CustomerTierSnapshot`**, never raw JSON or vendor objects. Ports should speak in use case needs—“read active membership tier status”—rather than mirroring dozens of endpoints from a loyalty SDK.

When the provider times out, returns an unknown tier code, or cannot prove validity, the adapter should raise an **explicit error**. Silently defaulting to `STANDARD` can issue quotes violating policy and hide integration failures.

### 6.4. Port for Persisting Quotes

```java
// example/application/QuoteWriter.java
package example.application;

import example.domain.PromotionQuote;

@FunctionalInterface
public interface QuoteWriter {
    void save(PromotionQuote quote);
}
```

`QuoteWriter` hides SQL/ORM details. If the business requires versioning, transactions, or deduplication, express that explicitly in the contract or coordinate at the proper boundary; never assume a simple `void save` solves those issues automatically.

## 7. Use Case Orchestrates Fetching Data, Fixing Timestamp, and Saving

```java
// example/application/CreatePromotionQuote.java
package example.application;

import example.domain.CampaignWindow;
import example.domain.CustomerId;
import example.domain.CustomerTierSnapshot;
import example.domain.PromotionQuote;
import example.domain.PromotionQuotePolicy;
import example.domain.QuoteId;
import java.time.Instant;
import java.util.Objects;

public final class CreatePromotionQuote {
    public record Command(CustomerId customerId, long subtotalVnd) {
        public Command {
            Objects.requireNonNull(customerId, "customerId");
            if (subtotalVnd <= 0) {
                throw new IllegalArgumentException("Subtotal must be positive");
            }
        }
    }

    public record Result(
            QuoteId id, long discountVnd,
            long payableVnd, Instant expiresAtExclusive) {}

    private final TimeSource time;
    private final QuoteIdGenerator ids;
    private final CustomerTierReader tiers;
    private final QuoteWriter writer;
    private final PromotionQuotePolicy policy;
    private final CampaignWindow campaign;

    public CreatePromotionQuote(
            TimeSource time,
            QuoteIdGenerator ids,
            CustomerTierReader tiers,
            QuoteWriter writer,
            PromotionQuotePolicy policy,
            CampaignWindow campaign) {
        this.time = Objects.requireNonNull(time, "time");
        this.ids = Objects.requireNonNull(ids, "ids");
        this.tiers = Objects.requireNonNull(tiers, "tiers");
        this.writer = Objects.requireNonNull(writer, "writer");
        this.policy = Objects.requireNonNull(policy, "policy");
        this.campaign = Objects.requireNonNull(campaign, "campaign");
    }

    public Result execute(Command command) {
        Objects.requireNonNull(command, "command");

        // Read external data first, then capture time to avoid
        // evaluating with an overly stale timestamp after a slow network call.
        CustomerTierSnapshot tier = tiers.readFor(command.customerId());
        Instant now = time.now();

        PromotionQuotePolicy.Decision decision = policy.decide(
                command.subtotalVnd(), tier, now, campaign);

        // Generate an ID only after business conditions are accepted.
        QuoteId id = ids.nextId();
        PromotionQuote quote = new PromotionQuote(
                id, command.customerId(), command.subtotalVnd(),
                decision.discountVnd(), now,
                decision.expiresAtExclusive());
        writer.save(quote);
        return new Result(
                id, decision.discountVnd(),
                quote.payableVnd(), decision.expiresAtExclusive());
    }
}
```

Decisions in this use case are deliberate:

1. **Reads external data via port** `CustomerTierReader`, instead of letting the policy make HTTP calls.
2. **Captures a single `now`** after the read so time checks share the same instant. Calling `now()` multiple times can cause adjacent boundary checks to contradict one another.
3. **Calls the domain policy** with all facts explicit. Outputs depend on inputs, not hidden state.
4. **Issues IDs only after policy succeeds**, avoiding wasting IDs on rejected requests; this is a workflow choice, not a universal rule.
5. **Persists the quote via port**, returning an application response model that HTTP/gRPC/CLI adapters can map.

**Limitation:** Capturing time once does not make the network, clock, and database into a single atomic transaction. If saving takes past `expiresAtExclusive`, or the vendor revokes the tier right after the read, the business may need re-validation at commit time, versioned snapshots, locks, transactions, or revocation mechanisms. Consistency requirements must be specified before picking a solution.

In addition, a real-world use case must obtain `CustomerId` from a trusted identity source, check caller authorization, and prevent duplicate quotes on client retries. These are **orchestration/boundary** concerns, not reasons for the domain to import HTTP requests.

## 8. Adapters: Where Concrete Technologies Are Allowed

### 8.1. Real Clock Using Java Clock

```java
// example/adapter/time/SystemTimeSource.java
package example.adapter.time;

import example.application.TimeSource;
import java.time.Clock;
import java.time.Instant;
import java.util.Objects;

public final class SystemTimeSource implements TimeSource {
    private final Clock clock;

    public SystemTimeSource(Clock clock) {
        this.clock = Objects.requireNonNull(clock, "clock");
    }

    @Override
    public Instant now() {
        return clock.instant();
    }
}
```

In production you can pass `Clock.systemUTC()`. In tests, pass `Clock.fixed(...)` or implement `TimeSource` as a lambda. `Instant` carries no display timezone; if business rules require “09:00 local branch time,” the use case/domain also needs local calendar rules and the appropriate `ZoneId`, not just a clock abstraction.

Never equate the system clock with the database clock or an absolutely synchronized global time source. Systems requiring strict bounds on skew, monotonicity, event timestamps, or multi-node ordering must select time sources per business semantics.

### 8.2. Generating UUIDs in the Outer Layer

```java
// example/adapter/id/UuidQuoteIdGenerator.java
package example.adapter.id;

import example.application.QuoteIdGenerator;
import example.domain.QuoteId;
import java.util.UUID;

public final class UuidQuoteIdGenerator implements QuoteIdGenerator {
    @Override
    public QuoteId nextId() {
        return new QuoteId(UUID.randomUUID());
    }
}
```

If you want to swap UUID for ULID or database-assigned IDs, evaluate the **`QuoteId` contract and where IDs are assigned**, along with uniqueness, ordering, access control, and retry properties. Not every ID generation change is invisible to the domain: if ID representation shifts from UUID to a structured string, `QuoteId` itself may need intentional change.

### 8.3. Adapter Translates Vendor Data Into a Domain Snapshot

Suppose the external service returns `tierCode = "VIP"` and an expiration timestamp. The adapter maps `VIP` to `GOLD` per integration agreement. First, the technical client contract owned by the adapter layer:

```java
// example/adapter/loyalty/ExternalLoyaltyClient.java
package example.adapter.loyalty;

import java.time.Instant;

public interface ExternalLoyaltyClient {
    ExternalTierReply fetchTier(String customerId);

    record ExternalTierReply(String tierCode, Instant validUntil) {}
}
```

Next, the adapter implements the application port and translates the response:

```java
// example/adapter/loyalty/LoyaltyTierAdapter.java
package example.adapter.loyalty;

import example.application.CustomerTierReader;
import example.domain.CustomerId;
import example.domain.CustomerTierSnapshot;
import example.domain.CustomerTierSnapshot.Tier;
import java.util.Objects;

public final class LoyaltyTierAdapter implements CustomerTierReader {
    private final ExternalLoyaltyClient client;

    public LoyaltyTierAdapter(ExternalLoyaltyClient client) {
        this.client = Objects.requireNonNull(client, "client");
    }

    @Override
    public CustomerTierSnapshot readFor(CustomerId customerId) {
        ExternalLoyaltyClient.ExternalTierReply reply;
        try {
            reply = client.fetchTier(customerId.value().toString());
        } catch (RuntimeException ex) {
            throw new TierSourceUnavailable(
                    "Unable to fetch membership tier", ex);
        }

        if (reply == null || reply.tierCode() == null
                || reply.validUntil() == null) {
            throw new TierSourceUnavailable(
                    "Membership source returned incomplete data");
        }

        Tier tier = switch (reply.tierCode()) {
            case "VIP" -> Tier.GOLD;
            case "BASIC" -> Tier.STANDARD;
            default -> throw new TierSourceUnavailable(
                    "Unsupported membership tier code");
        };
        return new CustomerTierSnapshot(tier, reply.validUntil());
    }
}

// Technical error of the adapter; error types can be translated into an
// application error model depending on the use case's failure contract.
final class TierSourceUnavailable extends RuntimeException {
    TierSourceUnavailable(String message) { super(message); }
    TierSourceUnavailable(String message, Throwable cause) {
        super(message, cause);
    }
}
```

In this example, the error class lives in the adapter and is thrown outward. **If the use case needs to distinguish an unavailable source to retry, return an unverified outcome, or report a specific error**, define an application error or `Result` type owned by application, so the use case never imports `TierSourceUnavailable` from the adapter. Never force the use case to handle HTTP 429/503, SDK responses, or provider status codes directly.

You cannot arbitrarily translate `VIP` into `GOLD` if the two systems define them differently. This mapping is an **illustrative convention** that must be agreed upon with business owners. Adapters need contract tests for unknown tier codes, missing fields, expiration dates, and timeouts.

### 8.4. Composition Root Wires All Three Sources

```java
// Example wiring operations at bootstrap/entry point:
TimeSource time = new SystemTimeSource(Clock.systemUTC());
QuoteIdGenerator ids = new UuidQuoteIdGenerator();
CustomerTierReader tiers = new LoyaltyTierAdapter(externalLoyaltyClient);
QuoteWriter writer = sqlQuoteWriter;

CampaignWindow campaign = new CampaignWindow(
        Instant.parse("2026-12-01T00:00:00Z"),
        Instant.parse("2027-01-01T00:00:00Z"));

CreatePromotionQuote useCase = new CreatePromotionQuote(
        time, ids, tiers, writer, new PromotionQuotePolicy(), campaign);
```

This snippet illustrates **wiring**, not a standalone compilable Java file: the entry point already provides `externalLoyaltyClient`, `sqlQuoteWriter`, and corresponding imports. An IoC container such as Spring can also wire them, yet **DI does not require a container** and a container does not automatically guarantee proper dependency direction.

## 9. Testing: Same Inputs Yield the Same Output

### 9.1. Unit Testing the Domain Policy with Fixed Time

```java
// example/domain/PromotionQuotePolicyTest.java — JUnit 5
package example.domain;

import java.time.Instant;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class PromotionQuotePolicyTest {
    private final PromotionQuotePolicy policy = new PromotionQuotePolicy();
    private final CampaignWindow campaign = new CampaignWindow(
            Instant.parse("2026-12-01T00:00:00Z"),
            Instant.parse("2027-01-01T00:00:00Z"));

    @Test
    void goldTierGetsTenPercentAndExpiresAtSnapshotLimit() {
        Instant now = Instant.parse("2026-12-10T09:00:00Z");
        var tier = new CustomerTierSnapshot(
                CustomerTierSnapshot.Tier.GOLD,
                Instant.parse("2026-12-10T09:05:00Z"));

        var decision = policy.decide(200_000L, tier, now, campaign);

        assertEquals(20_000L, decision.discountVnd());
        assertEquals(Instant.parse("2026-12-10T09:05:00Z"),
                decision.expiresAtExclusive());
    }

    @Test
    void expiredTierIsNotAcceptedAtExactBoundary() {
        Instant now = Instant.parse("2026-12-10T09:00:00Z");
        var tier = new CustomerTierSnapshot(
                CustomerTierSnapshot.Tier.GOLD, now);

        assertThrows(IllegalStateException.class,
                () -> policy.decide(100_000L, tier, now, campaign));
    }

    @Test
    void campaignEndIsExclusive() {
        Instant atEnd = campaign.endExclusive();
        var tier = new CustomerTierSnapshot(
                CustomerTierSnapshot.Tier.STANDARD,
                Instant.parse("2027-01-02T00:00:00Z"));

        assertThrows(IllegalStateException.class,
                () -> policy.decide(100_000L, tier, atEnd, campaign));
    }
}
```

These tests use no `Instant.now()`, database, or HTTP. We can test timestamps **right at** the expiration boundary without running tests at that corresponding “wall-clock time.”

### 9.2. Unit Testing the Use Case with Fake Ports

```java
// example/application/CreatePromotionQuoteTest.java — JUnit 5
package example.application;

import example.domain.*;
import java.time.Instant;
import java.util.UUID;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class CreatePromotionQuoteTest {
    @Test
    void usesProvidedTimeAndIdAndPersistsCalculatedQuote() {
        Instant fixedNow = Instant.parse("2026-12-10T09:00:00Z");
        AtomicInteger clockCalls = new AtomicInteger();
        TimeSource time = () -> {
            clockCalls.incrementAndGet();
            return fixedNow;
        };

        QuoteId quoteId = new QuoteId(
                UUID.fromString("b3d8422d-53e0-43a2-b910-c6dafc049f8c"));
        QuoteIdGenerator ids = () -> quoteId;
        CustomerTierReader tiers = customerId ->
                new CustomerTierSnapshot(
                        CustomerTierSnapshot.Tier.GOLD,
                        Instant.parse("2026-12-10T09:05:00Z"));

        class FakeWriter implements QuoteWriter {
            PromotionQuote saved;
            @Override
            public void save(PromotionQuote quote) {
                saved = quote;
            }
        }
        FakeWriter writer = new FakeWriter();

        var useCase = new CreatePromotionQuote(
                time, ids, tiers, writer,
                new PromotionQuotePolicy(),
                new CampaignWindow(
                        Instant.parse("2026-12-01T00:00:00Z"),
                        Instant.parse("2027-01-01T00:00:00Z")));
        CustomerId customerId = new CustomerId(
                UUID.fromString("17ad404b-c217-4a87-b147-49fe7bd95fb5"));

        var result = useCase.execute(
                new CreatePromotionQuote.Command(customerId, 200_000L));

        assertEquals(quoteId, result.id());
        assertEquals(20_000L, result.discountVnd());
        assertEquals(180_000L, result.payableVnd());
        assertEquals(Instant.parse("2026-12-10T09:05:00Z"),
                result.expiresAtExclusive());
        assertEquals(1, clockCalls.get()); // One evaluation timestamp.
        assertNotNull(writer.saved);
        assertEquals(fixedNow, writer.saved.issuedAt());
        assertEquals(customerId, writer.saved.customerId());
    }

    @Test
    void doesNotGenerateIdOrWriteWhenPolicyRejects() {
        Instant fixedNow = Instant.parse("2026-12-10T09:00:00Z");
        TimeSource time = () -> fixedNow;
        CustomerTierReader tiers = id ->
                new CustomerTierSnapshot(
                        CustomerTierSnapshot.Tier.STANDARD, fixedNow);
        QuoteIdGenerator ids = () -> {
            throw new AssertionError("Must not issue ID");
        };
        QuoteWriter writer = quote -> {
            throw new AssertionError("Must not persist");
        };

        var useCase = new CreatePromotionQuote(
                time, ids, tiers, writer,
                new PromotionQuotePolicy(),
                new CampaignWindow(
                        Instant.parse("2026-12-01T00:00:00Z"),
                        Instant.parse("2027-01-01T00:00:00Z")));
        CustomerId customerId = new CustomerId(
                UUID.fromString("17ad404b-c217-4a87-b147-49fe7bd95fb5"));

        assertThrows(IllegalStateException.class,
                () -> useCase.execute(
                        new CreatePromotionQuote.Command(
                                customerId, 100_000L)));
    }
}
```

These tests demonstrate:

- **Time** can be fixed, and the use case reads it only once.
- **IDs** can be predetermined for assertions without guessing random UUIDs.
- **External data** can be replaced with deterministic snapshots.
- When the policy rejects, the use case neither saves nor generates an ID under the current flow.

**Integration tests** are still needed for `LoyaltyTierAdapter`, `SqlQuoteWriter`, and the composition root. Unit tests do not verify vendor mapping, HTTP error handling, transactions, or database unique constraints.

### 9.3. Testing Behavior When External Sources Are Unavailable

In addition to “member not eligible,” test **“unable to verify tier”** as a distinct scenario:

```text
Valid STANDARD tier  -> policy applies 5%.
Valid GOLD tier      -> policy applies 10%.
Expired tier         -> must not issue quote using that snapshot.
Provider timeout     -> source error/unverifiable; never default tier.
Provider unknown code -> mapping/contract error; never guess tier.
```

The use case can return an unverified result, request a retry, or temporarily reject depending on product policy. What matters is **never turning a technical failure into a false business fact**. For sensitive sources like credit scores, promotional entitlements, or fraud flags, fallback behavior must be explicitly approved rather than applying an arbitrary default.

## 10. Common Pitfalls with Time, IDs, and External Data

### 10.1. Calling the Clock Multiple Times in One Decision

```java
// Bad: two clock reads can land on opposite sides of a boundary.
if (Instant.now().isBefore(campaign.endExclusive())) {
    return new Quote(Instant.now().plusSeconds(600));
}
```

In most cases, **capture one `now` and pass it down**. If requirements demand verifying the actual persistence timestamp, perform an explicit check at the transaction boundary rather than assuming an immutable `now` represents all future moments.

### 10.2. Mixing Up Timezones

`Instant` suits comparing well-defined points in time. However, “the campaign starts at 09:00 AM on Jan 1 in store local time” is a **local calendar rule**, needing a `ZoneId` and DST policy when converting to `Instant`. Never replace `LocalDate`, `LocalTime`, or `ZoneId` concepts with a single UTC timestamp if doing so loses meaning.

### 10.3. Letting Entities Generate IDs Uncontrollably in Constructors

```java
// Hard to test and hard to control retries when constructors hide ID creation.
public Order() {
    this.id = UUID.randomUUID();
}
```

If a system has multiple creation paths, assigning `OrderId` in the use case/factory via `IdGenerator` makes policy clearer. Still, for simple entities, IDs can be created directly in application using a standard library without adding a new interface. There is no single mandatory pattern for every model.

### 10.4. Domain Importing HTTP/ORM/SDK Types Through an “Interface”

```java
// An interface carrying vendor types still couples domain to the vendor.
interface TierReader {
    LoyaltySdk.CustomerResponse findTier(String id);
}
```

A true port returns data speaking the policy's language, such as `CustomerTierSnapshot`. An interface by itself **does not** guarantee dependency direction; both parameter signatures and return types must be inspected.

### 10.5. Reading Stale Data While Pretending It Is Current

Caches can return expired membership tiers. Snapshots should carry `validUntil` or an explicit freshness contract; use cases/domain policies check it at the appropriate time. If a provider gives no expiration metadata, adapters and application must enforce an **agreed TTL policy** rather than inventing an ungrounded expiration time.

### 10.6. Ignoring Idempotency, Uniqueness, and Retries

Generating two distinct UUIDs does not prevent creating two quotes for the same request when a client retries. If business requires “one quote per request,” you need an **idempotency key**, request identification policy, and consistent persistence mechanism. A unique constraint prevents duplicate **IDs**, not duplicate **business intent**.

### 10.7. Turning Every Service Into a Port Without Need

A `DiscountCalculator` that simply takes `subtotalVnd` and `percent` and divides by 100 does not need a complex `IDiscountCalculatorProviderFactory`. When inputs are already available, a clear, well-tested pure function/domain policy is usually better. Create abstractions where there is a **real boundary, source of variation, or testing goal**.

## 11. Extended Decisions in Real Systems

### 11.1. Evaluation Timestamp vs. Persistence Timestamp

`issuedAt` in this example comes from the application clock; the database may store `created_at` using the database clock. The two timestamps can differ due to network latency, scheduling, or clock skew. Clarify:

- Which timestamp is **business effective time**?
- Which timestamp is strictly for **system observability** (audit logs, tracing)?
- Do you need a single time source across nodes or guaranteed event ordering?

A `TimeSource` port lets you swap how time is obtained; it **does not automatically solve clock precision, monotonicity, or cross-machine synchronization**. For money, auctions, or reservations, analyze consistency and source of truth according to business rules.

### 11.2. External Data Should Be Translated Into Meaningful Snapshots

A bare `String tier` is not always sufficient. If a decision depends on exchange rates, a snapshot might contain `baseCurrency`, `quoteCurrency`, rate value, `observedAt`, `validUntil`, and source. Domain policies should receive only the fields required to make decisions, while adapters handle mapping.

When external data comes from an unreliable provider, specify **trust level**, TTL, retry policies, circuit breakers, and handling of indeterminate states. These are integration/application concerns; never stuff raw technical clients into a domain service.

### 11.3. Some Domain Services Genuinely Need Domain Boundaries

Certain policies cannot simply pass everything as upfront inputs per call, such as pricing problems spanning many rule sources or large enterprise work calendars. In those cases, define a domain-level interface in domain terms, for instance:

```java
// Domain abstraction, when the policy genuinely needs this capability.
public interface BusinessCalendar {
    boolean isOpenForSettlement(
            java.time.LocalDate date, MarketId marketId);
}
```

This interface returns no `HttpResponse` or `DatabaseRow`. It expresses a **business capability**. An outer adapter implements it using a holiday table or calendar service; fakes can be supplied in tests. If data must be snapshotted to ensure consistency across multiple decisions, still consider loading in the use case and passing a transactional snapshot.

## 12. Design Process When Encountering a New Dependency

When writing a domain method and about to call `now()`, `randomUUID()`, or query an API, follow these steps:

1. **Name the business decision.** E.g., “determine discount and quote expiration.”
2. **List the data the decision requires.** Tier, timestamp, campaign window, subtotal.
3. **Identify which inputs are exogenous.** Timestamp, ID, membership tier from provider.
4. **Prefer passing pure data into the domain.** The domain service applies policy strictly over specified inputs.
5. **Define ports on the side needing the capability.** Application owns `TimeSource`, `QuoteIdGenerator`, and `CustomerTierReader` if it orchestrates; domain owns a port when the policy itself genuinely needs a domain abstraction.
6. **Build adapters and the composition root.** Only the outer layer knows the real Clock, UUID generator, HTTP/SDK, and JDBC.
7. **Design errors, freshness, and consistency.** Separate ineligible from unverifiable, specify TTLs, transactions, uniqueness, and retries.
8. **Test by layer.** Domain tests with fixed inputs; application tests with fake ports; adapter integration/contract tests; import checks to prevent inverted dependencies.

During code review, a positive sign is being able to read all of `PromotionQuotePolicy` and understand the policy **without knowing which vendor supplies tiers, what time the application runs, or which algorithm generates IDs**.

## 13. Self-Assessment Exercises

### Exercise A — Making Time-Based Decisions Testable

An entity has a method:

```java
public void activate() {
    if (Instant.now().isBefore(startDate)) {
        throw new IllegalStateException("Not yet effective");
    }
    status = ACTIVE;
}
```

**Task:** change the method to accept `Instant now`. State where `now` is obtained and write tests for before, equal to, and after `startDate`.

*Hint:* The use case injects `TimeSource` or `Clock`, captures one timestamp, and calls `entity.activate(now)`. The entity enforces state transition rules without knowing the real clock.

### Exercise B — Assigning Identifiers and Handling Retries

A client calls `POST /orders` twice because the first call timed out. Each time, the use case generates a different UUID.

**Task:** explain why unique UUIDs do not prevent duplicate orders, then propose `IdGenerator`, `idempotencyKey`, and persistence adapter responsibilities.

*Hint:* Entity identity, storage uniqueness, and uniqueness of **one business intent** are three distinct problems. Store the idempotency key alongside the outcome inside a transaction and return the prior outcome on valid retries.

### Exercise C — Mapping Provider Data

The membership service renames `VIP` to `PREMIUM` and adds a `SUSPENDED` state. The domain policy only understands GOLD and STANDARD.

**Task:** identify what must change, which cases must raise errors, and what business questions must be clarified before mapping `PREMIUM` to GOLD.

*Hint:* Check the provider contract in the adapter; confirm the semantics of `PREMIUM` and `SUSPENDED` with business stakeholders. Never default `SUSPENDED` to STANDARD; define explicit policy and integration tests.

### Exercise D — Data Freshness and Time Boundaries

GOLD tier expires at `2026-12-10T09:05:00Z`. The use case fixes `now = 09:04:59Z`, yet database persistence completes at `09:05:02Z`.

**Task:** under the example policy, what expiration timestamp does `PromotionQuotePolicy` return? Can the quote still be used at `09:05:02Z`? If business forbids **issuing** quotes after tier expiration, what safeguards must be added?

*Hint:* The domain policy caps `expiresAtExclusive` at `09:05:00Z`; the quote is no longer usable after that instant. If commit time must precede expiration, add re-validation or consistency enforcement at the transaction/issuance boundary rather than relying solely on the earlier `now`.

### Exercise E — Layering a Payment Service

A `PaymentPolicy` directly calls `StripeClient` to read exchange rates, calls `UUID.randomUUID()`, and then decides whether to issue a refund.

**Task:** redraw import directions and runtime flow when separating `ExchangeRateProvider`, `RefundIdGenerator`, and `RefundPolicy`.

*Hint:* The use case fetches the exchange rate via port and issues IDs via port; the domain policy receives `Money`, exchange rate with unit/validity, and refund status to decide; adapters implement Stripe/ID/storage; the composition root wires concrete implementations.

## 14. Key Takeaways

**Time, identifiers, and external data are sources of variation that must be controlled whenever they affect business decisions.** Separate **fetching** data from **interpreting** it: application/use cases usually coordinate ports, adapters retrieve and map from the environment, and domain services/entities decide over business-meaningful values.

**Abstractions are tools, not goals in themselves.** Passing `Instant`, `QuoteId`, or `CustomerTierSnapshot` directly into policies is often enough for determinism and testability. Add ports only where there is a genuine need for substitution, cross-boundary communication, or error control. Combined with the Dependency Rule, composition root, unit tests with fakes, and integration/contract tests for adapters, core policies stay stable even when clocks, ID strategies, data providers, or frameworks change.
