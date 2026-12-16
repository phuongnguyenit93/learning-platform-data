# Wrapping Mutable Libraries with Immutable Data Boundaries

In Java, many applications aim to build a **business core using immutable values and pure functions**, yet must still interact with object-oriented libraries featuring JavaBeans, setters, `Date`, mutable lists, ORM entities, caches, listeners, or stateful clients. Passing library objects directly throughout the system means one component calling a setter can alter another component's result even when the outer processing functions look read-only.

A pragmatic strategy is creating an **immutable data boundary**: on the way **into** the core, convert library objects into **domain-meaningful snapshots**; on the way **out**, construct fresh mutable objects for the library to use without granting permission to mutate core data. The adapter/facade layer continues taking responsibility for API calls, error handling, transactions, and resource lifecycles.

This lesson belongs to the **Object-Oriented Integration** chapter in the **FUNCTIONAL_PROGRAMMING** module. It connects pure functions, immutable data, higher-order functions, composition, and side-effect management with common Java designs: interfaces, facades, adapters, repositories, DTOs, JavaBeans, and storage systems. The goal is not forcing OOP libraries to become pure, but **preventing mutability from leaking unchecked across architectural boundaries**.

## 1. Learning Objectives

After this lesson, you can:

1. Explain why a mutable JavaBean can make business logic hard to reason about and test.
2. Distinguish **reference assignment**, **unmodifiable views**, **shallow copies**, **defensive copies**, and **domain-deep immutability**.
3. Build inbound mappers converting library objects into immutable value objects and outbound mappers constructing fresh mutable graphs.
4. Use `Instant`, `List.copyOf`, `record`, and invariant-checking constructors within their proper scope.
5. Encapsulate SDKs behind adapters/facades or port interfaces so the core need not depend on library classes.
6. Separate the **pure calculation core** from **effectful read/write orchestration**.
7. Distinguish immutable data from **consistent snapshots**, **latest data**, and **atomic transactions**.
8. Control risks involving callbacks, listeners, ORM entities, resource streams, non-thread-safe clients, and retries.
9. Design error handling that does not conflate not-found with infrastructure failures.
10. Test by deliberately mutating objects on **both sides** after conversion.

## 2. The Practical Problem: One Bean Mutated in Multiple Places

Suppose a product library provides a class with setters:

```java
import java.util.ArrayList;
import java.util.Date;
import java.util.List;

class LegacyProduct {
    String sku;
    long priceCents;
    Date updatedAt;
    List<String> tags = new ArrayList<>();

    void setPriceCents(long value) {
        this.priceCents = value;
    }
}
```

Application code might retain a reference:

```java
LegacyProduct fromSdk = new LegacyProduct();
fromSdk.priceCents = 10_000L;

LegacyProduct inBusinessLogic = fromSdk;
fromSdk.setPriceCents(5_000L);

System.out.println(inBusinessLogic.priceCents); // 5000
```

Both variables point to **one object**. Consequently, if service A calculates tax from `inBusinessLogic` and then service B modifies `fromSdk`, subsequent computations yield different results even though service A's function code never changed.

Beyond direct setters, mutable data can leak via getters returning lists, child objects, `Date`, arrays, proxies, or caches.

### Separating Two Responsibility Groups

```mermaid
flowchart LR
  A["OOP library: mutable objects"] --> B["Adapter: validate + capture snapshot"]
  B --> C["Domain: immutable values"]
  C --> D["Pure business functions"]
  D --> E["Commands / domain values"]
  E --> F["Adapter: fresh mutable DTOs"]
  F --> G["Library / DB with effects"]
```

The boundary leverages OOP at the adapter layer, while the domain prioritizes **expression substitutability**: same immutable inputs, same results, no observable side effects.

## 3. OOP and FP Can Complement Each Other

Using adapters does not reject object-oriented design. It leverages **encapsulation** to stop infrastructure details from leaking outward and **pure functions** to reduce business-rule complexity.

| Need | OOP mechanism | FP meaning |
| --- | --- | --- |
| Hide SDK details | Interface, adapter, facade | Expose only declared values/effects |
| Represent data | Immutable class, record | Values instead of changing state |
| Configure behavior | Strategy, functional interface | Higher-order function, composition |
| Orchestrate I/O | Service, repository | Functional core / imperative shell |
| Handle failures | Exceptions, discriminated types | Error as data, typed results |
| Testing | Dependency injection, fakes | Value-deterministic functions |

The crucial difference lies not in `record` or `->` syntax, but in **contracts over state**. A lambda reading a mutable cache is not automatically a pure function; a class with constructors and getters can be a genuine immutable value object.

## 4. Mutable State Leak Paths to Identify

1. **Getters returning internal references:** `getTags()` returns an internal `ArrayList`.
2. **Setters retaining aliases:** `setTags(list)` stores the caller-passed list.
3. **Mutable elements inside a list:** `List.copyOf` does not prevent mutating element beans.
4. **`Date` or `Calendar`:** callers can alter the instant via setters.
5. **Arrays and `ByteBuffer`:** read-only views are not necessarily copies.
6. **ORM entities:** calling a getter may lazy-load, and setters can dirty state.
7. **Listeners/callbacks:** SDKs emit events carrying objects that may continue being mutated.
8. **Stateful clients:** connections, sessions, tokens, cursors, or transactions.
9. **Data shared across requests/threads:** mutable state causes races.
10. **Lifecycle resources:** I/O `InputStream`/`ResultSet`/`Stream` must be closed per contract.

Each leak path requires its own handling; no generic `deepCopy` automatically solves every domain semantic.

## 5. Ownership Is the Foundation of the Boundary

Before copying an object, ask:

- **Who created the object?** The SDK or the application?
- **Who still holds references?** Both sides or only one?
- **Who is allowed to mutate it?** Before, during, and after the call?
- **How long must the data stay stable?** One call, a request, or hours?
- **Can it be mutated concurrently?** If so, how is the snapshot captured?
- **Is there identity to preserve?** Does the object graph have cycles or shared nodes?
- **Are there copy/ownership guarantees in the SDK docs?**

Ownership patterns:

| Case | Reality | Strategy |
| --- | --- | --- |
| Borrowing mutable data from SDK | SDK may keep mutating | Take a snapshot before retaining long-term |
| Transferring exclusive ownership per contract | Sender stops using it | May reduce copying if protocol is trustworthy |
| Sharing mutable data across threads | Races can happen | Synchronize or use immutable messages |
| Truly immutable pure data | Cannot modify values | Safely shareable if published properly |

Java has no compiler checking all ownership rules automatically. This must be established through API design, encapsulation, and tests.

## 6. `final`, Unmodifiable Views, and Snapshots Are Not the Same

A `final` variable only prevents **reassigning the reference**:

```java
import java.util.ArrayList;
import java.util.List;

final List<String> names = new ArrayList<>();
names.add("A"); // Still valid.
```

`Collections.unmodifiableList` blocks writes **through the view**, yet source edits still show up:

```java
import java.util.*;

List<String> source = new ArrayList<>();
source.add("A");

List<String> liveView = Collections.unmodifiableList(source);
source.add("B");

System.out.println(liveView); // [A, B]
```

`List.copyOf` (Java 10+) supplies an unmodifiable collection structurally independent of later source edits:

```java
List<String> snapshot = List.copyOf(source);
source.add("C");

System.out.println(snapshot); // [A, B]
```

However, **elements can still be mutable**:

```java
class MutableTag {
    String label;
    MutableTag(String label) { this.label = label; }
}

MutableTag tag = new MutableTag("sale");
List<MutableTag> shallow = List.copyOf(List.of(tag));

tag.label = "expired";
System.out.println(shallow.get(0).label); // expired
```

When immutability is needed, snapshot **all observable mutable components**, not just the outer list. `List.copyOf` also rejects `null` elements; policies for missing data must be defined.

## 7. Simulated Library Example: DTOs Containing Many Aliases

We use two classes simulating an external SDK. They deliberately keep passed references **without defensive copies**:

```java
import java.util.Date;
import java.util.List;

final class LegacyTag {
    private String label;

    LegacyTag(String label) {
        this.label = label;
    }

    String getLabel() { return label; }
    void setLabel(String value) { label = value; }
}

final class LegacyProduct {
    private String id;
    private String title;
    private long priceCents;
    private Date updatedAt;
    private List<LegacyTag> tags;

    LegacyProduct(
            String id,
            String title,
            long priceCents,
            Date updatedAt,
            List<LegacyTag> tags) {
        this.id = id;
        this.title = title;
        this.priceCents = priceCents;
        this.updatedAt = updatedAt;
        this.tags = tags;
    }

    String getId() { return id; }
    String getTitle() { return title; }
    long getPriceCents() { return priceCents; }
    Date getUpdatedAt() { return updatedAt; }
    List<LegacyTag> getTags() { return tags; }

    void setTitle(String title) { this.title = title; }
    void setPriceCents(long value) { this.priceCents = value; }
    void setUpdatedAt(Date date) { updatedAt = date; }
    void setTags(List<LegacyTag> value) { tags = value; }
}
```

Risks:

- `getUpdatedAt()` exposes a mutable `Date`.
- `getTags()` exposes a mutable list.
- `LegacyTag.setLabel` can alter elements even inside an unmodifiable list view.
- Clients/callers can mutate the bean **after** passing it to a mapper or service.
- If the SDK retains the object itself, changing the bean in one place affects results elsewhere.

Do not assume every SDK is designed like this: read the real contract. Still, a sound wrapper should withstand this common mutable API style.

## 8. Domain Model: Immutable Value Types

In Java 16+, `record` helps describe a snapshot:

```java
import java.time.Instant;
import java.util.List;
import java.util.Objects;

record ProductSnapshot(
        String id,
        String title,
        long priceCents,
        Instant updatedAt,
        List<String> tags) {

    ProductSnapshot {
        Objects.requireNonNull(id, "id");
        Objects.requireNonNull(title, "title");
        Objects.requireNonNull(updatedAt, "updatedAt");
        tags = List.copyOf(Objects.requireNonNull(tags, "tags"));

        if (id.isBlank()) {
            throw new IllegalArgumentException("Blank id");
        }
        if (title.isBlank()) {
            throw new IllegalArgumentException("Blank title");
        }
        if (priceCents < 0) {
            throw new IllegalArgumentException("Negative price");
        }
    }
}
```

`String` and `Instant` are immutable, `long` is a primitive value, and tag elements are `String`. Thus no library beans, `Date`s, or mutable lists exist inside the snapshot graph.

**Records are not automatically deeply immutable:** if components were `List<LegacyTag>` or `Date`, a `final` component field could still hold a mutable object. Choosing immutable component types and defensive copies in the constructor is what makes this example safe.

### Validity Differs from Immutability

A default record can still hold negative prices, blank IDs, or nulls if unchecked. Therefore, constructors/factories must protect **business invariants**, not just ownership.

Using `long` for money here assumes storing **minor currency units**, with appropriate bounds. It does not solve multi-currency, taxes, exchange rates, rounding, or overflow by itself. When domains need exact decimals, choose `BigDecimal` and a monetary value object with explicit rules.

## 9. Inbound Mapping: Mutable DTO to Snapshot

The mapper reads only needed fields and converts every mutable part into values:

```java
import java.time.Instant;
import java.util.ArrayList;
import java.util.Date;
import java.util.List;
import java.util.Objects;

final class ProductMapper {
    private ProductMapper() {}

    static ProductSnapshot fromLegacy(LegacyProduct source) {
        Objects.requireNonNull(source, "source");

        String id = Objects.requireNonNull(source.getId(), "id");
        String title = Objects.requireNonNull(source.getTitle(), "title");
        Date mutableDate =
            Objects.requireNonNull(source.getUpdatedAt(), "updatedAt");
        List<LegacyTag> mutableTags =
            Objects.requireNonNull(source.getTags(), "tags");

        Instant time = mutableDate.toInstant();
        List<String> labels = new ArrayList<>(mutableTags.size());

        for (LegacyTag tag : mutableTags) {
            Objects.requireNonNull(tag, "tag");
            labels.add(
                Objects.requireNonNull(tag.getLabel(), "tag.label")
            );
        }

        return new ProductSnapshot(
            id, title, source.getPriceCents(), time, labels
        );
    }
}
```

Analysis:

1. Retains no reference to `LegacyProduct` or `LegacyTag` inside the snapshot.
2. Converts `Date` to `Instant` once, never sharing the mutable `Date`.
3. Converts tag labels to immutable `String`.
4. Creates a fresh list, which the constructor snapshots via `List.copyOf`.
5. Rejects `null` for required fields.

This is **domain-semantic defensive copying**, not needlessly cloning already-immutable `String` or `BigDecimal` instances.

### What If the SDK Returns Meaningful `null`s?

Do not guess. Options:

- Represent optional attributes with `Optional<T>`.
- Supply a default value **only when** the contract allows it.
- Return a structured validation error.
- Report an integration error if the SDK omits a required field.

Never turn every `null` into an empty string just to stop the mapper from throwing.

## 10. Proving the Inbound Direction Leaks No Mutation

```java
import java.util.*;

Date date = new Date(1_700_000_000_000L);
LegacyTag first = new LegacyTag("sale");
List<LegacyTag> sourceTags = new ArrayList<>();
sourceTags.add(first);

LegacyProduct source = new LegacyProduct(
    "P-01", "Java", 12_000, date, sourceTags
);

ProductSnapshot stable = ProductMapper.fromLegacy(source);

// Mutate source data after snapshot time:
date.setTime(0L);
first.setLabel("expired");
sourceTags.add(new LegacyTag("new"));
source.setTitle("Changed");

System.out.println(stable.title());              // Java
System.out.println(stable.tags());               // [sale]
System.out.println(stable.updatedAt().toEpochMilli());
// 1700000000000
```

Edits after snapshot creation **do not alter values inside the snapshot**. However, this does not prove the mapper is safe if the library concurrently mutates the object **while** the mapper is reading it; that requires a consistent-snapshot contract.

## 11. Outbound Mapping: Creating a Fresh Mutable Graph

When the SDK expects a `LegacyProduct`, the mapper should allocate fresh mutable parts:

```java
import java.util.ArrayList;
import java.util.Date;
import java.util.List;
import java.util.Objects;

// Place this method inside the ProductMapper class.
static LegacyProduct toLegacy(ProductSnapshot source) {
    Objects.requireNonNull(source, "source");

    List<LegacyTag> tags = new ArrayList<>();
    for (String label : source.tags()) {
        tags.add(new LegacyTag(label));
    }

    return new LegacyProduct(
        source.id(),
        source.title(),
        source.priceCents(),
        Date.from(source.updatedAt()),
        tags
    );
}
```

`String` needs no cloning since it is immutable. `Date`, the list, and each `LegacyTag` must be newly allocated because the SDK is free to mutate them.

```java
ProductSnapshot snapshot = new ProductSnapshot(
    "P-01", "Java", 12_000,
    java.time.Instant.ofEpochMilli(1_700_000_000_000L),
    java.util.List.of("sale")
);

LegacyProduct outbound = ProductMapper.toLegacy(snapshot);
outbound.setPriceCents(0);
outbound.getUpdatedAt().setTime(0L);
outbound.getTags().get(0).setLabel("changed");
outbound.getTags().clear();

System.out.println(snapshot.priceCents()); // 12000
System.out.println(snapshot.tags());       // [sale]
```

**This is bidirectional isolation:** the library can mutate the DTO it receives without altering the core's model.

Calling `toLegacy` twice should give each result its own mutable graph, aside from intentionally shared immutable components.

## 12. Round-Trip Conversions Do Not Necessarily Preserve Identity

A conversion path:

\[
LegacyProduct \rightarrow ProductSnapshot \rightarrow LegacyProduct
\]

does not mean the final instance is the **same object** as the original. It can preserve business ID, title, price, and tags while changing list implementation, bean identity, and SDK metadata.

Type conversions also have limits:

- `Date` has millisecond precision; `Instant` supports nanosecond precision.
- `long` has finite range; sums or products can overflow.
- `BigDecimal.equals` distinguishes scale, even when values match under `compareTo`.
- A bean may contain transient fields or framework-specific flags.

Therefore, round-trip tests must specify **which attributes must be preserved** and **which belong strictly to SDK lifecycles**, rather than blindly comparing objects with `==`.

## 13. Encapsulating the SDK Behind Ports and Facades

A mapper alone is insufficient if every service still calls the SDK directly. Define an **application-owned port interface**:

```java
interface ProductPort {
    ProductSnapshot load(String id);
    void save(ProductSnapshot value);
}
```

An adapter implements the port using the library:

```java
final class LegacyProductAdapter implements ProductPort {
    private final LegacyCatalogClient sdk;

    LegacyProductAdapter(LegacyCatalogClient sdk) {
        this.sdk = java.util.Objects.requireNonNull(sdk);
    }

    @Override
    public ProductSnapshot load(String id) {
        LegacyProduct raw = sdk.fetch(id);
        return ProductMapper.fromLegacy(raw);
    }

    @Override
    public void save(ProductSnapshot value) {
        LegacyProduct raw = ProductMapper.toLegacy(value);
        sdk.save(raw);
    }
}
```

`LegacyCatalogClient` here represents an SDK class with `fetch` and `save`, serving as a **signature illustration**. The standalone program later defines a complete simulated client to run.

The core knows `ProductPort` and `ProductSnapshot`, with no need to know `LegacyProduct` or `Date`. This enables swapping SDKs, building unit-test fakes, and adjusting APIs without rewriting domain logic.

### A Facade Does Not Make I/O Pure

`load(id)` still reads changeable state; `save(value)` still causes side effects. The interface simply clarifies **where** those effects happen and their **contract**.

## 14. How Do Adapter, Facade, and Anti-Corruption Layer Differ?

```mermaid
flowchart TB
  U["Controller / CLI"] --> A["Application Service"]
  A --> C["Pure Domain Functions"]
  A --> P["Application-owned Port"]
  P --> D["Adapter / Facade"]
  D --> M["Mapper"]
  D --> S["Mutable SDK / DAO / ORM"]
```

- **Adapter:** translates an interface/data representation to the contract the application needs.
- **Facade:** provides a simplified surface hiding a complex sequence of SDK calls.
- **Anti-corruption layer:** shields the domain's conceptual model from an external system's terminology, states, and rules.
- **Port:** an application contract, usually implemented by an outer adapter.

One class can fulfill multiple roles; do not build four empty class layers just because there are four pattern names.

If the SDK uses numeric status `2` while the domain expects `SUSPENDED`, the mapper should convert it into a meaningful enum. **Semantic isolation** matters just as much as **reference isolation**.

## 15. Pure Core and Effectful Coordinator

Discount logic can accept a snapshot and return a new snapshot:

```java
final class ProductRules {
    private ProductRules() {}

    static ProductSnapshot discount(
            ProductSnapshot original,
            long reductionCents) {
        if (reductionCents < 0
                || reductionCents > original.priceCents()) {
            throw new IllegalArgumentException("Invalid reduction");
        }

        return new ProductSnapshot(
            original.id(),
            original.title(),
            Math.subtractExact(
                original.priceCents(), reductionCents
            ),
            original.updatedAt(),
            original.tags()
        );
    }
}
```

There is no mutation of `original`, no network access, and no clock reading. Given equivalent input data, the output is equivalent. This is a **pure function** under the defined value model.

The application service handles orchestration:

```java
final class ProductService {
    private final ProductPort port;

    ProductService(ProductPort port) {
        this.port = port;
    }

    void applyDiscount(String id, long reductionCents) {
        ProductSnapshot before = port.load(id);
        ProductSnapshot after =
            ProductRules.discount(before, reductionCents);
        port.save(after);
    }
}
```

However, **load and save are not automatically atomic**. If two concurrent requests read the same old value and write back, a lost update can occur. Concurrency requires versioning/transactions at the infrastructure layer, not just immutability in the model.

### The Clock Is an Effectful Dependency

If a new `updatedAt` is needed, instead of calling `Instant.now()` hidden inside the pricing function, pass `Instant now` from the coordinator:

```java
static ProductSnapshot withTime(
        ProductSnapshot source,
        java.time.Instant now) {
    return new ProductSnapshot(
        source.id(), source.title(), source.priceCents(),
        now, source.tags()
    );
}
```

The function remains pure when `now` is an explicit input.

## 16. Complete, Runnable Java Program

This is a standalone **Java 17+** example simulating an SDK that intentionally retains and mutates mutable beans. The adapter exchanges only immutable values with the application.

```java
import java.time.Instant;
import java.util.*;

public class ImmutableBoundaryDemo {
    static final class LegacyTag {
        String label;
        LegacyTag(String label) { this.label = label; }
    }

    static final class LegacyProduct {
        String id;
        String title;
        long cents;
        Date updatedAt;
        List<LegacyTag> tags;

        LegacyProduct(
                String id, String title, long cents,
                Date updatedAt, List<LegacyTag> tags) {
            this.id = id;
            this.title = title;
            this.cents = cents;
            this.updatedAt = updatedAt;
            this.tags = tags;
        }
    }

    static final class LegacyClient {
        final Map<String, LegacyProduct> store = new HashMap<>();

        LegacyProduct fetch(String id) {
            LegacyProduct value = store.get(id);
            if (value == null) {
                throw new IllegalArgumentException("Unknown " + id);
            }
            return value; // Exposes mutable cache reference.
        }

        void save(LegacyProduct supplied) {
            store.put(supplied.id, supplied); // Retains same object.
            supplied.tags.add(new LegacyTag("server-added"));
        }
    }

    record ProductValue(
            String id, String title, long cents,
            Instant updatedAt, List<String> tags) {
        ProductValue {
            Objects.requireNonNull(id);
            Objects.requireNonNull(title);
            Objects.requireNonNull(updatedAt);
            tags = List.copyOf(Objects.requireNonNull(tags));
            if (id.isBlank() || title.isBlank() || cents < 0) {
                throw new IllegalArgumentException("Invalid product");
            }
        }
    }

    interface ProductGateway {
        ProductValue load(String id);
        void save(ProductValue value);
    }

    static final class Adapter implements ProductGateway {
        private final LegacyClient sdk;

        Adapter(LegacyClient sdk) {
            this.sdk = Objects.requireNonNull(sdk);
        }

        @Override
        public ProductValue load(String id) {
            LegacyProduct raw = sdk.fetch(id);
            List<String> tags = new ArrayList<>();
            for (LegacyTag tag : raw.tags) {
                tags.add(Objects.requireNonNull(tag.label));
            }
            return new ProductValue(
                raw.id, raw.title, raw.cents,
                raw.updatedAt.toInstant(), tags
            );
        }

        @Override
        public void save(ProductValue value) {
            List<LegacyTag> tags = new ArrayList<>();
            for (String tag : value.tags()) {
                tags.add(new LegacyTag(tag));
            }
            sdk.save(new LegacyProduct(
                value.id(), value.title(), value.cents(),
                Date.from(value.updatedAt()), tags
            ));
        }
    }

    static ProductValue lowerPrice(
            ProductValue value,
            long reductionCents) {
        if (reductionCents < 0
                || reductionCents > value.cents()) {
            throw new IllegalArgumentException("Invalid reduction");
        }
        return new ProductValue(
            value.id(), value.title(),
            Math.subtractExact(value.cents(), reductionCents),
            value.updatedAt(), value.tags()
        );
    }

    public static void main(String[] args) {
        LegacyClient sdk = new LegacyClient();
        ProductGateway gateway = new Adapter(sdk);

        ProductValue initial = new ProductValue(
            "P-01", "Java", 10000,
            Instant.parse("2026-01-01T00:00:00Z"),
            List.of("book")
        );

        gateway.save(initial);
        ProductValue snapshot = gateway.load("P-01");

        // Another caller mutates the SDK's bean directly.
        LegacyProduct raw = sdk.fetch("P-01");
        raw.title = "Changed outside";
        raw.updatedAt.setTime(0L);
        raw.tags.get(0).label = "changed";

        System.out.println(snapshot.title()); // Java
        System.out.println(snapshot.tags());
        // [book, server-added]

        ProductValue cheaper = lowerPrice(snapshot, 2000);
        System.out.println(snapshot.cents()); // 10000
        System.out.println(cheaper.cents());  // 8000

        gateway.save(cheaper);
        System.out.println(cheaper.tags());
        // [book, server-added] (unmodified by SDK)
    }
}
```

The application allows the SDK to retain/mutate its own DTO, while **keeping that mutable graph out of the core**. `snapshot` was created **after** the SDK appended `server-added`, so that label appears in `snapshot`; subsequent SDK mutations do not change `snapshot`.

The example uses a single-threaded in-memory client with no transactions/locking. It demonstrates ownership isolation, not correctness under concurrent updates.

## 17. What the Boundary Guarantees and Does Not Guarantee

When mappers are written properly for domain data, a snapshot can guarantee:

- Mutating the source object **after capture** does not change domain values.
- Mutating the DTO sent to the SDK **after outbound conversion** does not change domain values.
- The core holds no references to SDK objects, beans, `Date`s, or mutable collections.
- Business logic can be tested with inline-constructed data without the SDK.

Yet the boundary does not automatically guarantee:

- The snapshot was read atomically from an object being mutated concurrently.
- Snapshot values are the **latest** in the storage system.
- Reads and writes form a transaction.
- The SDK is thread-safe or invoked within a valid session lifecycle.
- Write commands certainly succeed without duplicates or conflicts.
- Every immutable value is business-valid.
- Round-trips preserve full precision or non-domain metadata.

**Immutability of results** is a different commitment from **source consistency and write reliability**.

## 18. Snapshots Read Concurrently May Be Inconsistent

An immutable record is **stable once constructed**, yet it may have been assembled from fields read at **different instants**.

Suppose thread A updates `LegacyProduct.title`, `priceCents`, and `tags` while thread B runs `ProductMapper.fromLegacy`. Thread B could observe:

- Title from the new version.
- Price from the old version.
- A tag list being structurally modified during iteration.

The result can be an immutable snapshot that **never existed as a consistent state of the source**. If the source is an `ArrayList` undergoing concurrent structural edits, `ConcurrentModificationException` can also occur; nor is that exception a reliable race detector.

### Options for Consistent Snapshots

1. Read and convert on the **single thread owning the data**.
2. Use a **lock obeyed by both readers and writers**; a lock chosen solely by the adapter that the SDK ignores protects nothing.
3. Use **transactions** and suitable database isolation levels.
4. Consume a **projection/snapshot API** supplied by the SDK with a consistency contract.
5. Use **versioned reads** or version-validating retry protocols if the source supports atomicity.
6. Pass data via **immutable messages** instead of sharing live beans across threads.

`List.copyOf` does not fix earlier concurrent multi-field reads. It only snapshots collection structure at one moment under the source's actual guarantees.

### Safe Publication

Once a truly immutable snapshot is created, sharing across threads is generally simpler. Even so, follow the **Java Memory Model**, avoid leaking `this` during construction, and keep unsafe mutable objects out of the graph.

## 19. Lost Update: Immutability Does Not Replace Optimistic Locking

A common sequence:

```text
T1 reads price = 100, version = 5
T2 reads price = 100, version = 5
T2 writes price = 90,  version becomes 6
T1 writes price = 80,  without checking version
=> T2's update may be overwritten
```

Each thread's `ProductSnapshot` is immutable; a **lost update still occurs** if the system writes without concurrency checks.

A stronger contract:

```java
interface VersionedProductPort {
    ProductSnapshot load(String id);

    ProductSnapshot saveIfVersionMatches(
        ProductSnapshot updated,
        long expectedVersion
    );
}
```

Merely declaring the interface **does not create a transaction**. The adapter must use an API/DB supporting **atomic compare-and-write**, such as:

```sql
UPDATE products
SET price_cents = ?, version = version + 1
WHERE id = ? AND version = ?;
```

If affected rows equal 0, report a version conflict. SQL syntax is illustrative; exact execution depends on database and transaction settings.

### Checking Then Writing Separately Is Insufficient

```text
adapter reads version
adapter compares in Java
adapter calls unconditional save
```

A race window exists between comparison and write. **Optimistic locking must be enforced atomically by the storage layer per contract**, not just via an `if` statement in an application service.

### Snapshots Are Stable Data, Not Necessarily the Latest Data

A snapshot is great for evaluating rules within a single request pass, yet right after creation the source may change. Volatile conditions like stock, balances, and limits must be revalidated at **execution time** per business rules.

## 20. ORMs and Managed Entities

JPA/Hibernate entities carry far more than plain data:

- Identity managed by a persistence context.
- Setters, dirty checking, lazy fields, and proxies.
- Potentially cyclic relationships, cascades, or orphan removal.
- Transactions and optimistic versions.
- Queries potentially firing as soon as a getter is called.
- Framework-managed collections rather than ordinary `ArrayList`s.

Passing an entity directly into a pricing function can cause a supposedly read-only function to **accidentally query the DB** or affect managed state.

### Repository–Domain Boundary

```mermaid
flowchart TB
  ORM["EntityManager / ORM Entity"] -->|"query in transaction"| MAP["Repository Adapter + Mapper"]
  MAP --> SNAP["Immutable Domain Snapshot"]
  SNAP --> PURE["Pure Domain Rules"]
  PURE --> CMD["Update Command"]
  CMD --> WRITE["Repository: version + transaction"]
  WRITE --> ORM
```

Inside the repository adapter:

1. Query exact attributes needed to avoid over-fetching and N+1 queries.
2. Convert entities/proxies into snapshots inside an appropriate transaction scope.
3. Detach domain values from the persistence context.
4. Persist via commands carrying explicit ID/version/changed fields.
5. Let the ORM/DB enforce transactions, versioning, and storage.

Do not pass domain records straight into `EntityManager.merge` assuming they behave like managed entities. `merge` has its own contract for entities, identifiers, and state; mappers must translate commands into proper operations.

## 21. JavaBeans/JSON: Being Deserializable Does Not Mean Valid Data

A JSON framework may bind a request into a JavaBean:

```java
class UpdatePriceRequest {
    private String id;
    private Long newPriceCents;

    public UpdatePriceRequest() {}

    public String getId() { return id; }
    public void setId(String id) { this.id = id; }

    public Long getNewPriceCents() { return newPriceCents; }
    public void setNewPriceCents(Long value) {
        this.newPriceCents = value;
    }
}
```

Successful deserialization can still yield `null`, blank IDs, negative prices, or out-of-range numbers.

Convert to an immutable command:

```java
record SetPrice(String id, long newPriceCents) {
    SetPrice {
        if (id == null || id.isBlank()) {
            throw new IllegalArgumentException("Missing id");
        }
        if (newPriceCents < 0) {
            throw new IllegalArgumentException("Negative price");
        }
    }
}

// Illustrative method to place inside a class.
static SetPrice toCommand(UpdatePriceRequest raw) {
    java.util.Objects.requireNonNull(raw, "request");
    Long newPrice = java.util.Objects.requireNonNull(
        raw.getNewPriceCents(), "newPriceCents"
    );
    return new SetPrice(raw.getId(), newPrice);
}
```

This establishes two conditions: **valid values** and **no mutable bean retained after conversion**. Still, conditions like price-editing permissions, limits, version, or write timing remain; those belong to orchestration and business rules, not just constructors.

`record` arrived in Java 16. Direct record deserialization depends on framework/version/configuration; never assume every JSON library automatically enforces application validation rules.

## 22. Listeners and Callbacks: Do Not Spread SDK References

An SDK may notify of changes:

```java
interface LegacyListener {
    void onChanged(LegacyProduct product);
}
```

Passing `LegacyProduct` directly into business callbacks lets callbacks retain references and observe unexpected mutations.

A bridge:

```java
import java.util.Objects;
import java.util.function.Consumer;

final class ProductListenerAdapter implements LegacyListener {
    private final Consumer<ProductSnapshot> consumer;

    ProductListenerAdapter(Consumer<ProductSnapshot> consumer) {
        this.consumer = Objects.requireNonNull(consumer);
    }

    @Override
    public void onChanged(LegacyProduct product) {
        ProductSnapshot event = ProductMapper.fromLegacy(product);
        consumer.accept(event);
    }
}
```

Each callback receives a snapshot of the event as of when the adapter converted it. This stops callbacks from retaining mutable SDK beans.

However, also consider:

- **Thread:** which thread does the SDK invoke the listener on, and must the callback be thread-safe?
- **Timing:** can the SDK still mutate that same bean while the callback is snapshotting it?
- **Errors:** how does the SDK handle exceptions thrown by callbacks?
- **Lifecycle:** who registers and unregisters the listener?
- **Data:** does a single event carry enough data to build a complete snapshot?
- **Ordering:** does the SDK guarantee event order?

### Do Not Hide Side Effects in the Receiver

```java
// If the SDK can invoke listeners concurrently, this is unsafe:
// List<ProductSnapshot> shared = new ArrayList<>();
// new ProductListenerAdapter(shared::add);
```

A `Consumer<ProductSnapshot>` can still update shared state. Being written as a lambda does not make a callback pure or thread-safe.

To store events, route them through a queue or explicitly synchronized mechanism in the adapter layer, then apply pure domain functions on snapshots.

## 23. Stateful Clients: Lifetimes Also Belong to the Contract

Many SDK clients hold state:

- Sessions, tokens, headers.
- Current connections or transactions.
- Retry counters, cursors.
- Caches and rate-limit state.
- Buffers, queues, schedulers.

A correct mapper cannot fix bugs caused by **improperly sharing a non-thread-safe client** across concurrent requests.

| Resource | Potentially suitable scope |
| --- | --- |
| Client documented as thread-safe by SDK | Can be shared application-wide |
| Single-threaded client | Use only on owning thread |
| Mutable transaction/session | Per unit of work or request |
| `InputStream`/`ResultSet` | Inside `try-with-resources` |
| Mutable builder | Create fresh per construction |
| Long-lived listener | Register and unregister per lifecycle |

Never assume from a name like `Client` or `Repository` that an object is safe for concurrent use. **Rely on the actual library contract.**

### Do Not Put Clients Inside Snapshots

```java
// Avoid mixing I/O capabilities with domain values:
// record ProductSnapshot(String id, LegacyCatalogClient client) {}
```

Doing so lets functions taking only snapshots make network calls and depend on SDK state. Good snapshots hold only **business information**; effect-performing capabilities belong in services/adapters/ports.

## 24. External Failures: Absence Is Not the Same as Failure

Loading a product can produce distinct outcomes:

| Outcome | Example | Potentially suitable representation |
| --- | --- | --- |
| Found | Valid product | `ProductSnapshot` |
| Not found per contract | ID absent from catalog | `Optional.empty()` or NotFound error |
| DTO missing required data | Null field, negative price | Validation/Mapping error |
| Infrastructure failure | Timeout, lost connection | Exception with cause or typed Result |
| Version conflict | Another writer updated first | Structured conflict |
| Canceled or interrupted | Stop/timeout requested | Dedicated cancellation/interrupt policy |

Avoid:

```java
// Risk: masks network errors as "not found".
// Optional<ProductSnapshot> find(String id) {
//     try { ... } catch (Exception ignored) {
//         return Optional.empty();
//     }
// }
```

`Optional.empty()` carries no cause. A system with retries or error classification cannot behave properly when timeouts and not-found both turn into empty.

### Wrapping Exceptions Must Preserve `cause`

```java
class ProductIntegrationFailure extends RuntimeException {
    ProductIntegrationFailure(String message, Throwable cause) {
        super(message, cause);
    }
}
```

When translating SDK exceptions into application errors, pass the original throwable as `cause` to preserve stack traces, add safe context, and never leak secrets into messages.

In particular, `InterruptedException` must be propagated or the interrupt flag restored if the contract forbids throwing it. `CancellationException` should not blindly be converted into a retryable temporary timeout error.

## 25. Immutable Commands Do Not Replace Retry Policies

Suppose a `decreaseStock` command executed on the server, yet the client lost connection before receiving the response. The adapter wraps the error and the application service retries automatically.

If the command is **not idempotent**, the operation can decrement stock twice.

A reliable retry policy may require:

- Stable request ID / idempotency key.
- Versioning and atomic write conditions.
- Ability to query the status of an already-submitted command.
- Distinguishing transient errors from non-recoverable errors.
- Backoff, timeouts, and retry limits.
- Skipping retries upon cancellation/interrupt.
- Monitoring and logging without leaking sensitive information.

**Immutability of the input command** tells us exactly what we intended to send, yet cannot guarantee once-only execution on a remote system.

## 26. Structuring Functional Core / Imperative Shell

A controllable structure:

```text
HTTP / SDK / DB
  -> read, validate, capture snapshot
  -> pure domain functions
  -> produce immutable decision / command
  -> adapter translates command to mutable DTO
  -> I/O: transaction, retry, audit
```

A pure domain function can return a **decision** instead of executing commands immediately:

```java
record PriceChange(
    String productId,
    long oldPriceCents,
    long newPriceCents
) {}

static PriceChange decideDiscount(
        ProductSnapshot product,
        long reductionCents) {
    if (reductionCents < 0
            || reductionCents > product.priceCents()) {
        throw new IllegalArgumentException("Invalid reduction");
    }

    return new PriceChange(
        product.id(),
        product.priceCents(),
        Math.subtractExact(product.priceCents(), reductionCents)
    );
}
```

The application service can:

1. Load snapshot via port.
2. Invoke `decideDiscount`.
3. Verify permissions, version, and update conditions.
4. Send command through adapter.
5. Handle write outcome.

Purity lives in step 2; the full use case remains effectful. Never skip transactions at step 4 just because pure functions were used.

## 27. Arrays, `ByteBuffer`, and Binary Data

Some SDKs pass mutable byte arrays or byte buffers:

```java
import java.util.Objects;

final class BinaryPayload {
    private final byte[] bytes;

    BinaryPayload(byte[] data) {
        bytes = Objects.requireNonNull(data, "data").clone();
    }

    byte[] copyBytes() {
        return bytes.clone();
    }
}
```

`clone()` on `byte[]` copies the primitive bytes; copying in both constructor and accessor prevents mutation from either side.

`ByteBuffer.asReadOnlyBuffer()` **is not necessarily a snapshot**: a read-only view can share backing storage with another mutable buffer. If fixed contents are needed, copy the required bytes or establish an exclusive ownership protocol.

### When Payloads Are Very Large

You do not have to deep-copy hundreds of megabytes just to read one metadata field. Options:

- Read/copy only the needed slice.
- Process in chunks via streaming.
- Transfer exclusive ownership if the API supports it.
- Use shared-memory immutable structures with explicit contracts.
- Measure allocations, GC, and throughput.

Immutability is a **semantic goal**, not a mandate to physically copy every byte everywhere.

## 28. Snapshot Caches: Stop Mutation Leaks, Not Stale Data

A cache storing `LegacyProduct` and handing references to callers lets any caller mutate it directly. A cache storing immutable snapshots avoids that bug:

```java
import java.util.concurrent.ConcurrentHashMap;
import java.util.Map;

final class ProductCache {
    private final Map<String, ProductSnapshot> values =
        new ConcurrentHashMap<>();

    void put(ProductSnapshot value) {
        values.put(value.id(), value);
    }

    ProductSnapshot get(String id) {
        return values.get(id);
    }
}
```

Yet caching issues remain:

- Data can go **stale** relative to DB/SDK.
- Invalidation and TTL require their own strategies.
- Concurrent updates can overwrite newer entries with older ones.
- `ConcurrentHashMap` ensures thread-safe map operations per contract, without making cache+database updates transactional.
- If values contain mutable elements, the cache can still be mutated via aliases.

Versions in values/cache entries can prevent blind overwrites. Still, versions and CAS only help when properly supported by the data source contract.

## 29. Manual Mappers, Automated Libraries, and Trade-offs

| Approach | Benefits | Limitations |
| --- | --- | --- |
| Using SDK DTOs directly in core | Less initial code | Tight coupling, aliasing, hard to test |
| Centralized manual mappers | Explicit copy/validation policies | Must update when schemas change |
| Generated mappers | Less boilerplate for many DTOs | Must verify deep copies, nulls, time types |
| Reflection/serialization copies | Easy to prototype in some cases | Hard to control identity, performance, metadata |
| Adapter + immutable domain + port | Strong SDK and effect isolation | Extra layers and allocations |
| Exclusive ownership without copies | Efficient for large data | Requires very strict contracts |

**Never assume** an automated mapping library will:

- Deep-copy nested beans.
- Convert `Date` to `Instant` at the right precision.
- Understand missing-data semantics.
- Preserve versions/identity.
- Handle ORM proxies/circular graphs as intended.
- Create transactions or ensure thread safety.

Even with automated mappers, **bidirectional mutation tests** remain essential.

## 30. Performance Cost: When Is the Boundary Worth It?

Snapshots typically add allocations. Yet cost comparisons must weigh **fewer bugs and simpler logic**, not just allocated object counts.

Useful questions:

1. How many items must be converted per request?
2. Which elements are genuinely mutable? Can immutable `String`, `Instant`, `BigDecimal` be reused?
3. Does the mapper accidentally trigger ORM N+1 queries?
4. Must the whole graph be captured or just a few business fields?
5. Is data concurrently mutated; is the copy consistent?
6. Can snapshots be cached; what is the invalidation policy?
7. Across how many modules/threads is the data shared?
8. Do benchmarks reflect realistic workloads, warm-up, and memory allocation?

For a simple script calling one SDK method and exiting, a tiny mapper suffices; no elaborate architecture is needed. For rule-heavy business systems with stateful SDKs, the cost of a clean boundary usually pays off.

## 31. Testing Against Aliasing on Both Sides

A test checking values right after mapping **is not enough**. It must deliberately mutate source and target after conversion.

### Case Categories

- Inputs with `Date`, lists, nested beans, and mutable fields.
- Mutate input after `fromLegacy`; snapshot stays unchanged.
- Mutate DTO after `toLegacy`; snapshot stays unchanged.
- Two outbound DTOs must have independent mutable graphs.
- Null inputs, null tags, negative prices, or blank IDs must follow the contract.
- Separate not-found errors from infrastructure failures.
- Real repository version conflicts, not just in-memory `if` checks.
- Concurrency: capture snapshots under guaranteed scope.
- Listeners: lifecycles, event ordering, callback errors.
- Timestamps: milli/nano precision per contract.

### JUnit 5 Sample: Inbound and Outbound

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.Date;
import java.util.List;
import org.junit.jupiter.api.Test;

class ProductMapperTest {
    @Test
    void changesToInputDoNotAffectSnapshot() {
        Date date = new Date(1_700_000_000_000L);
        LegacyTag tag = new LegacyTag("sale");
        List<LegacyTag> tags = new ArrayList<>();
        tags.add(tag);

        LegacyProduct source = new LegacyProduct(
            "P-1", "Java", 2000, date, tags
        );

        ProductSnapshot snapshot =
            ProductMapper.fromLegacy(source);

        date.setTime(0L);
        tag.setLabel("changed");
        tags.clear();
        source.setTitle("changed");

        assertEquals("Java", snapshot.title());
        assertEquals(List.of("sale"), snapshot.tags());
        assertEquals(1_700_000_000_000L,
                     snapshot.updatedAt().toEpochMilli());
        assertThrows(UnsupportedOperationException.class,
                     () -> snapshot.tags().add("another"));
    }

    @Test
    void changesToOutputDoNotAffectSnapshot() {
        ProductSnapshot snapshot = new ProductSnapshot(
            "P-1", "Java", 2000L,
            java.time.Instant.ofEpochMilli(1_700_000_000_000L),
            List.of("sale")
        );

        LegacyProduct outbound =
            ProductMapper.toLegacy(snapshot);

        outbound.setPriceCents(0L);
        outbound.getUpdatedAt().setTime(0L);
        outbound.getTags().get(0).setLabel("changed");

        assertEquals(2000L, snapshot.priceCents());
        assertEquals(List.of("sale"), snapshot.tags());
    }
}
```

JUnit 5 is an external dependency outside Java SE. The sample relies on illustrative classes from earlier sections; in real applications, define matching package/visibility.

### Testing Pure Functions Separately

```java
ProductSnapshot before = new ProductSnapshot(
    "P-1", "Java", 3000L,
    java.time.Instant.parse("2026-01-01T00:00:00Z"),
    java.util.List.of("book")
);

ProductSnapshot after = ProductRules.discount(before, 500L);

System.out.println(before.priceCents()); // 3000
System.out.println(after.priceCents());  // 2500
```

The discount test needs no SDK or DB—only immutable inputs and output assertions. Meanwhile, the application service should be tested with a fake `ProductPort` to verify read–compute–write ordering and error handling.

## 32. Common Misconceptions

| Misconception / bug | Consequence | Fix |
| --- | --- | --- |
| “`final` makes an object immutable” | Internal objects remain mutable | Inspect the entire graph |
| “`List.copyOf` deep-copies all beans” | Mutable elements still change | Map each bean to a value |
| “Unmodifiable view is a snapshot” | Source edits alter the view | Create an independent snapshot |
| “`record` validates data automatically” | Can hold nulls/negative prices | Validate in constructor/factory |
| “Storing `Date` in a `final` field is safe” | Getters/aliases can mutate `Date` | Use `Instant` or bidirectional defensive copy |
| “Adapter returns snapshot so `load` is pure” | `load` still reads I/O/external state | Separate effects from domain functions |
| “Snapshots are always consistent” | Multi-field reads can race | Transactions/locks/ownership |
| “Snapshots are always fresh” | Stale data | Versioning, validation at write time |
| “Checking version then saving separately is atomic” | Still suffers lost updates | Atomic CAS/optimistic locking in DB |
| “SDK DTOs do not change after `save`” | SDK may retain and mutate them | Create independent mutable graphs |
| “ORM getters only read memory” | Lazy loading can query DB | Snapshot at repository boundary |
| “Deserialized DTO equals valid data” | Missing fields, out-of-range values | Validation into values/commands |
| “Every SDK error means not-found” | Masks timeouts/permissions | Classify errors preserving `cause` |
| “Exception wrappers only need a message” | Loses original stack/cause | Constructor taking `Throwable cause` |
| “Lambda listeners are thread-safe” | Callbacks still mutate shared state | Thread policies, immutable events |
| “Read-only `ByteBuffer` is a copy” | Shares backing storage | Copy bytes or establish clear ownership |
| “Deep-copying every graph is always good” | Wastes memory and CPU | Scope copies properly, measure workloads |
| “Idempotency is unneeded for immutable commands” | Retries can duplicate effects | Idempotency keys/transactions |
| “Every facade needs 5 pattern layers” | Adds internal coupling/boilerplate | Pick purposeful abstractions |

## 33. Checklist for Implementing a New Boundary

1. Read the SDK contract: mutable types, reference retention, thread safety, and resources.
2. Identify the **layer owning** the SDK, transactions/sessions, and exceptions.
3. Design the **domain model** with meaningful types: IDs, money, timestamps, states, versions.
4. Pick immutable **value objects**, validating in constructors/factories.
5. Write inbound mappers: convert every mutable element into domain data.
6. Write outbound mappers: allocate new DTOs, lists, child beans, and `Date`s if the SDK may mutate.
7. Extract **pure functions** to evaluate rules from snapshots.
8. Introduce ports/facades only where real contract boundaries exist.
9. Separate absence, validation, timeouts, conflicts, and cancellation.
10. Determine SDK concurrency and how consistent snapshots are captured.
11. Design updates with real transactions/versions, avoiding check-then-act races.
12. Preserve resource ownership: close, unsubscribe, release transactions promptly.
13. Test mutating inputs and outputs after conversion.
14. Test errors and transactions with real integration tests when possible.
15. Measure copy/ORM lazy-loading costs and optimize from real data.

## 34. Practice Exercises

### Exercise 1 — Pseudo-Immutability

```java
record Wrapper(List<LegacyTag> tags) {
    Wrapper {
        tags = List.copyOf(tags);
    }
}
```

Is this deeply immutable?

**Answer:** No. List structure cannot be modified, yet each `LegacyTag` remains mutable. Convert each tag to a `String` or immutable value object before building the snapshot list.

### Exercise 2 — `Date` in Constructor and Getter

A class holds `Date` in a `private final` field, stores the input `Date` directly in the constructor, and returns the field directly in the getter. How many mutation paths exist?

**Answer:** At least two: mutating the `Date` through the reference retained by the caller and mutating it through the getter. Defensively copy on input and output, or store `Instant`.

### Exercise 3 — Is the Mapper a Pure Function?

`ProductMapper.fromLegacy(bean)` does not modify `bean`. Is that enough to conclude it is a pure function?

**Answer:** Not if `bean` is mutable. The same `bean` reference can produce different results as external state changes; however, the resulting snapshot can be used in pure functions afterward.

### Exercise 4 — Writing Back to the SDK

The SDK accepts `LegacyProduct` and appends a tag to `getTags()`. Why not pass the domain snapshot's original tag list to the SDK?

**Answer:** The SDK is permitted to mutate DTOs. Allocate a fresh mutable list and fresh tag beans so write access from the library never leaks into the domain.

### Exercise 5 — Concurrent Reads

Thread A modifies title and price while thread B runs the mapper. Is the resulting record guaranteed to be an atomic version?

**Answer:** No. You need an ownership protocol, shared lock, transaction, or source-provided snapshot API.

### Exercise 6 — Lost Update

T1 and T2 both read version 5, T2 writes version 6, and T1 proceeds to write. Does record immutability prevent overwriting?

**Answer:** No. Atomic optimistic locking/CAS at the DB/SDK or suitable transactions are required.

### Exercise 7 — Lookup Errors

The SDK returns `null` when a product is missing and throws an exception on timeout. Should the port return `Optional.empty()` for both?

**Answer:** No. `null` can become `Optional.empty()` for not-found per contract. Timeout is a distinct failure requiring preserving exception/cause or typed errors.

### Exercise 8 — ORM Getters

Why can a domain function merely calling `entity.getOrders()` still trigger I/O?

**Answer:** Relationships can lazy-load through the persistence context. Convert entities into snapshots within the repository/transaction boundary before passing into the core.

### Exercise 9 — Listeners

The SDK passes the same mutable bean across multiple events. How do you protect the business pipeline?

**Answer:** Create immutable events/snapshots inside the adapter per emission, manage threads and listener lifecycles, and ensure consistent capture per SDK contract.

### Exercise 10 — Should You Copy 300 MB?

The SDK returns a 300 MB `ByteBuffer`, and the domain function only needs a 16-byte header. Should you copy the entire payload?

**Answer:** Not necessarily. Extract and copy just the header bytes per contract; if the whole payload is needed, consider streaming/chunking or exclusive ownership. A read-only view is not a snapshot.

### Exercise 11 — Is a Full Facade Necessary?

A short script calls one thread-safe SDK method, shares no mutable objects, and contains no business logic. Do you need a port, facade, mapper, and repository?

**Answer:** Not mandatory. Choose abstractions by real risks and maintenance cost; a thin adapter or direct call may suffice.

### Exercise 12 — Pure Functions

`ProductRules.discount(snapshot, 500)` accepts an immutable snapshot and returns a new value without reading clocks or DBs. Why is it easier to test than calculating prices inside the SDK client?

**Answer:** Inputs and outputs are explicit; no network or session mocks are required, no shared mutable state exists, and results can be compared by value.

### Exercise 13 — Retrying Stock Decrement Commands

The server executed a stock decrement command, yet the response timed out. Can the adapter retry unconditionally because the input command is immutable?

**Answer:** No. Command immutability does not guarantee at-most-once/exactly-once execution. You need idempotency keys, status checks, or supported transactions/versioning.

### Exercise 14 — Right Boundaries

Which items belong in `ProductSnapshot`: title, price, version, SDK connection, session token, last-used cursor?

**Answer:** Essential **business values** such as title/price and optionally version for conditional writes. SDK connections, session tokens, and cursors are mutable infrastructure capabilities/details and belong in adapters or dedicated resources, not domain snapshots.

## 35. Summary

**Wrapping mutable libraries with immutable data boundaries** is a pragmatic strategy combining object-oriented and functional programming: use interfaces, facades, and adapters to encapsulate SDKs; convert mutable objects into domain-meaningful snapshots on read; build independent mutable DTOs on write; and keep the calculation core on immutable values and pure transformations.

`final`, `record`, `Collections.unmodifiableList`, and `List.copyOf` do not automatically ensure deep immutability for graphs with mutable elements. `Date`, byte arrays, buffers, ORM entities, and listeners require dedicated ownership, lifetime, and conversion policies. An immutable record can still hold invalid data or represent an inconsistent snapshot if assembled from a concurrently mutated source.

Clean boundaries **do not replace** transactions, optimistic locking, cancellation handling, integration errors, or idempotency. Those responsibilities belong to layers capable of executing effects. The greatest benefit is **confining mutable state strictly to where explicit contracts and accountable owners exist**, keeping the core easy to reason about, compose, and test.

**You do not need to eliminate mutation from every library; you need to stop mutation rights and hidden dependencies from crossing the boundary of your business model.**
