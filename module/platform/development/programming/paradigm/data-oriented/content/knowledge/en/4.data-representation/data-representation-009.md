# Object Identity, Value Identity, and Comparison Rules

> **Chapter:** Data Representation  
> **Module:** DATA_ORIENTED_PROGRAMMING  
> **Focus:** Understanding precisely what "the same" means when designing data, checking for changes, deduplicating, and optimizing processing.

Are two records with identical contents the same record? Do two variables pointing to the same object necessarily hold the same value forever? When a business object changes state, is the system dealing with **one entity across multiple versions** or **multiple distinct entities**? These questions govern how comparisons are written, data keys are built, caches are stored, tests are structured, and state is synchronized.

In **Data-Oriented Programming (DOP)** thinking, data should have explicit structure and contracts; rules for transformation, sharing, and comparison are expressed clearly rather than relying on object references or implicit behavior. This lesson distinguishes three conceptual layers: **in-memory reference identity**, **business entity identity**, and **value equality**. They are related yet answer different questions.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish object identity, domain identity, value equality, and revision/snapshot equality; select the right relation for each situation.
2. Explain the rules of `===`, `Object.is`, `Map`, and `Set` in JavaScript/TypeScript, including `NaN`, `+0`, and `-0`.
3. Design comparison functions based on business contracts, accounting for identifiers, scope, versions, and values.
4. Build composite keys, normalize data before comparing, and recognize risks of `JSON.stringify`, floating-point numbers, and Unicode strings.
5. Understand the relationship between equality, hashing, data immutability, caching, batch processing, and Entity–Component–System (ECS) architectures.
6. Test reflexivity, symmetry, transitivity, and edge cases of comparison rules.

## 2. A Confusing Scenario: Orders and Copies

Suppose there are two order records:

```json
{
  "tenantId": "SHOP-A",
  "orderId": "O-1042",
  "status": "paid",
  "totalMinor": "125000",
  "currency": "VND"
}
```

One record was returned from an API; the other was read from a cache. They may be **two different objects in memory**, yet both describe **one order** and have **identical content** at read time.

The next day, the order status changes to `shipped`. Both records may still belong to **the same order**, yet their contents are no longer equal.

Meanwhile, two different customers may place two orders with identical line items and totals; payment contents may be equal, yet they are **not the same order**.

From this example, at least four questions emerge:

| Question | Relation to Consider | What the Answer Depends On |
| --- | --- | --- |
| Do two variables reference the same object in the process? | **Reference identity** | Object address/identity managed by the runtime |
| Do two records represent the same business order? | **Entity identity** | Identifier key and uniqueness scope |
| Do two records describe the same version of an order? | **Revision identity** | Entity key and properly managed version number |
| Do two records hold the same fields relevant to a purpose? | **Value equality** | Field contract and comparison rules |

No single default `equals` function is right for every row in the table.

## 3. Reference Identity: "Is It the Exact Same Object?"

### 3.1. References in JavaScript/TypeScript

For ordinary objects, `===` compares **references**, not individual properties:

```typescript
const a = { id: "O-1042", status: "paid" };
const alias = a;
const b = { id: "O-1042", status: "paid" };

console.log(a === alias); // true: same object
console.log(a === b);     // false: two distinct objects
```

Even though `a` and `b` have identical fields and values, they were created as two independent objects. Conversely, `alias` is another reference to `a` itself.

This matters when data can mutate:

```typescript
const source = { id: "O-1042", status: "paid" };
const otherReference = source;

source.status = "shipped";

console.log(otherReference.status); // "shipped"
console.log(source === otherReference); // true
```

A mutation through `source` is immediately observed through `otherReference` because both point to the same object.

### 3.2. Copying Does Not Preserve Reference Identity

```typescript
const original = {
  id: "O-1042",
  shipping: { city: "Hà Nội" },
};

const copy = { ...original };

console.log(copy === original);                // false
console.log(copy.shipping === original.shipping); // true
```

Object spread (`...`) creates a new outer object yet performs a **shallow copy**: the nested `shipping` object remains a shared reference.

`structuredClone` can produce deep copies for many supported data types, though not every JavaScript value is cloneable, and the new copy still has a different reference identity. Never choose a cloning approach just to force `===` to give a desired result.

### 3.3. "Readonly" and "Immutable" Are Not Quite the Same

```typescript
type OrderView = Readonly<{
  id: string;
  metadata: { note: string };
}>;

const order: OrderView = {
  id: "O-1042",
  metadata: { note: "giao giờ hành chính" },
};

// order.id = "O-2048"; // TypeScript reports an error
order.metadata.note = "giao cuối tuần"; // still mutable
```

TypeScript's `Readonly` is a **shallow, development-time** type constraint and does not freeze objects at runtime. `Object.freeze` likewise freezes only an object's direct properties unless applied recursively to nested objects.

Data-oriented thinking favors **explicit ownership and update contracts**, so having two references to an object does not become a source of unexpected mutation.

## 4. Value Equality: "Do Two Values Represent the Same Meaning?"

Unlike entities, a **value object** is defined by its meaningful value components. For example, two monetary amounts with the same quantity and currency can be treated as equal even if constructed as two separate objects.

```typescript
type Currency = "VND" | "USD";

type Money = Readonly<{
  amountMinor: bigint;
  currency: Currency;
}>;

function sameMoney(a: Money, b: Money): boolean {
  return (
    a.amountMinor === b.amountMinor &&
    a.currency === b.currency
  );
}

const p1: Money = { amountMinor: 125000n, currency: "VND" };
const p2: Money = { amountMinor: 125000n, currency: "VND" };
const p3: Money = { amountMinor: 125000n, currency: "USD" };

console.log(p1 === p2);           // false: different objects
console.log(sameMoney(p1, p2));   // true: same value
console.log(sameMoney(p1, p3));   // false: different currency
```

In this example, `amountMinor` represents the count of **smallest currency units per the contract**. For USD that is usually cents; for VND the practical unit here is đồng. Never compare or add two monetary amounts with different currency units simply because their integers match.

Using `bigint` represents large integers accurately, yet `JSON.stringify` **does not serialize `bigint` automatically**; APIs or stores must define explicit string conversion, input string validation, and conversion back to `bigint`.

### 4.1. Choosing the Right Fields That Define a Value

An address includes recipient name, street number, ward, district, city, country, and postal code. If business rules require verifying that **two delivery addresses are genuinely equivalent**, comparing only the city name is wrong.

Conversely, to **group reports by city**, comparing only normalized city names may be right. Both comparisons can be valid, as long as their purpose and rules are named clearly:

```typescript
type Address = Readonly<{
  recipient: string;
  line1: string;
  cityCode: string;
  countryCode: string;
}>;

function sameDeliveryAddress(a: Address, b: Address): boolean {
  return (
    a.recipient === b.recipient &&
    a.line1 === b.line1 &&
    a.cityCode === b.cityCode &&
    a.countryCode === b.countryCode
  );
}

function sameReportingCity(a: Address, b: Address): boolean {
  return (
    a.cityCode === b.cityCode &&
    a.countryCode === b.countryCode
  );
}
```

In a real system, recipient names and address lines may need separate normalization rules; both functions above assume data was already validated and normalized beforehand. Grouping addresses by a few fields **does not prove** they are the exact same physical location.

### 4.2. Equality Does Not Necessarily Mean "Compare Every Byte"

If two JSON records carry identical meaning yet store properties in different orders, their JSON strings can differ. If a record includes metadata solely for logging, a payment-calculation comparison may intentionally ignore that field.

Therefore, "value equality" usually means **equal under a specific semantic contract**, not always identical byte-for-byte representation.

## 5. Entity Identity: "Is It the Same Thing Over Time?"

An **entity** has a stable identifier within a business scope, even when its attributes change.

Example:

```typescript
type OrderSnapshot = Readonly<{
  tenantId: string;
  orderId: string;
  version: number;
  status: "new" | "paid" | "shipped";
  total: Money;
}>;

function sameOrderEntity(
  a: OrderSnapshot,
  b: OrderSnapshot
): boolean {
  return (
    a.tenantId === b.tenantId &&
    a.orderId === b.orderId
  );
}

const before: OrderSnapshot = {
  tenantId: "SHOP-A",
  orderId: "O-1042",
  version: 7,
  status: "paid",
  total: { amountMinor: 125000n, currency: "VND" },
};

const after: OrderSnapshot = {
  ...before,
  version: 8,
  status: "shipped",
};

console.log(sameOrderEntity(before, after)); // true
console.log(before.status === after.status); // false
```

These are **two snapshots of the same order**, with different business contents.

### 5.1. Why Does Identifier Scope Also Matter?

In a multi-tenant system, the same string `orderId = "O-1042"` can appear in two different shops. Comparing `orderId` alone would wrongly merge orders.

A business identifier is meaningful only alongside its **uniqueness scope**. Depending on the system, that may be:

- `(tenantId, orderId)`;
- `(accountId, transactionId)`;
- a globally unique identifier guaranteed across all tenants;
- a natural composite key guaranteed immutable by business contract.

Do not assume a UUID-like string automatically guarantees the right scope and uniqueness. Generation source, lifetime, reuse policy, and data-import policies all affect the identity contract.

### 5.2. Version Is Not Entity Identity

Two snapshots may share `tenantId` and `orderId` yet have different `version` values: they are still the same entity. To check whether they represent **the same revision**, write:

```typescript
function sameOrderRevision(
  a: OrderSnapshot,
  b: OrderSnapshot
): boolean {
  return (
    sameOrderEntity(a, b) &&
    a.version === b.version
  );
}

console.log(sameOrderRevision(before, after)); // false
```

This function is meaningful if the system maintains these invariants:

1. `version` is scoped to a single entity.
2. Every meaningful state change increments or updates the version consistently.
3. Each recorded version represents an immutable snapshot; data is never silently edited while keeping the same version.

Without those guarantees, two records sharing a version **do not prove** they share identical contents. Versions can **detect update conflicts**, yet a version number alone is not content data.

### 5.3. Content Equality Differs from Identity Equality

```typescript
function sameOrderDisplayedValues(
  a: OrderSnapshot,
  b: OrderSnapshot
): boolean {
  return (
    a.status === b.status &&
    sameMoney(a.total, b.total)
  );
}

const independentOrder: OrderSnapshot = {
  ...before,
  orderId: "O-2048",
};

console.log(
  sameOrderDisplayedValues(before, independentOrder)
); // true
console.log(sameOrderEntity(before, independentOrder)); // false
```

The name `sameOrderDisplayedValues` emphasizes that we are only comparing fields used for **display**. Never use this function to distinguish orders in a database or authorize actions on a specific order.

## 6. What Properties Should "Equals" Satisfy?

In mathematics and software design, a **true equality** relation is generally expected to be an **equivalence relation** over valid domain values:

1. **Reflexivity:** for every valid `a`, `equals(a, a) = true`.
2. **Symmetry:** `equals(a, b) = equals(b, a)`.
3. **Transitivity:** if `equals(a, b)` and `equals(b, c)`, then `equals(a, c)`.

These properties matter when using comparisons to build sets, group data, or hash keys. Without transitivity, grouping can depend on traversal order.

### 6.1. Examining Numeric Equality in JavaScript

```javascript
console.log(NaN === NaN);            // false
console.log(Object.is(NaN, NaN));    // true

console.log(+0 === -0);              // true
console.log(Object.is(+0, -0));      // false

console.log(1 === "1");              // false
console.log(Object.is(1, 1));        // true
```

`===` fails reflexivity for the numeric value `NaN`. `Object.is` distinguishes `+0` from `-0`, whereas `===` treats them as equal. That does not mean `Object.is` is always better; the choice depends on **whether the distinction matters** in the problem.

| Mechanism | `NaN` vs `NaN` | `+0` vs `-0` | Two Structurally Identical Objects |
| --- | --- | --- | --- |
| `===` | Different | Equal | Different unless same reference |
| `Object.is` | Equal | Different | Different unless same reference |
| `Map` / `Set` with *SameValueZero* | Equal | Equal | Different unless same reference |
| Custom value comparison function | Per contract | Per contract | Can be equal by fields |

JavaScript `Map` and `Set` use **SameValueZero** for keys/elements: like `===` in most cases, except treating `NaN` as equal to itself. They **do not automatically deep-compare** objects.

### 6.2. Approximate Comparison Is Not an Equivalence Relation

For measurements or floating-point computations, a tolerance may be accepted:

```typescript
function approximatelyEqual(
  a: number,
  b: number,
  epsilon: number
): boolean {
  return (
    Number.isFinite(a) &&
    Number.isFinite(b) &&
    epsilon >= 0 &&
    Number.isFinite(epsilon) &&
    Math.abs(a - b) <= epsilon
  );
}

const eps = 1;
console.log(approximatelyEqual(0, 0.9, eps));   // true
console.log(approximatelyEqual(0.9, 1.8, eps)); // true
console.log(approximatelyEqual(0, 1.8, eps));   // false
```

The relation "differs by at most epsilon" **is not transitive**. Hence, do not use it as an equality relation for `Map` keys, equivalence-class deduplication, or entity identification.

In practice, floating-point comparisons may combine **absolute and relative tolerances** depending on units, value scales, and algorithms. For money, billing points, or integer counts, choose an exact representation rather than hiding rounding bugs behind `epsilon`.

## 7. Normalizing Data Before Comparing

Two distinct representations can carry the same business meaning. That holds true only when the system defines explicit **normalization rules** beforehand.

### 7.1. Whitespace, Casing, and Unicode

```typescript
const rawA = "  Café ";
const rawB = "Cafe\u0301";

console.log(rawA === rawB); // false

function normalizeLabel(value: string): string {
  return value.trim().normalize("NFC");
}

console.log(
  normalizeLabel(rawA) === normalizeLabel(rawB)
); // true
```

`"é"` can appear as a precomposed character or as `e` followed by a combining accent mark. Unicode `NFC` normalization unifies canonically equivalent Unicode strings.

However, **do not normalize arbitrarily**:

- Email addresses follow complex, provider-dependent matching rules; do not strip dots or drop `+` suffixes to assume two accounts are identical.
- Product codes may be case-sensitive—for instance, `sku-1` and `SKU-1` may be distinct codes.
- Personal names are not reliable identifier keys; two people sharing a name are not the same entity.
- Stripping whitespace, removing Vietnamese diacritics, or lowercasing everything can corrupt data meaning.

If the contract requires uppercase ISO country codes, normalize on **ingestion**:

```typescript
function normalizeCountryCode(raw: string): string {
  return raw.trim().toUpperCase();
}
```

That only normalizes form; the next step must still **validate that the value belongs to supported codes**. With normalized data, downstream comparisons become simpler and more stable.

### 7.2. Date and Time Representations

Two timestamp strings can differ lexically while representing the exact same instant:

```typescript
const a = "2026-01-01T09:00:00+07:00";
const b = "2026-01-01T02:00:00Z";

console.log(a === b); // false
console.log(Date.parse(a) === Date.parse(b)); // true
```

`Date.parse` can return `NaN` on invalid inputs. When handling external data, validate supported formats and verify the parsed result is a finite instant before comparing. For **calendar dates** such as birthdates or payroll dates, converting to a UTC instant is not always appropriate; contracts must state whether a value is a calendar date, instant, or zoned local date-time.

### 7.3. Normalization Requires a Consistent Contract

Distinguish clearly:

- **Raw value:** string or object received/read externally.
- **Validated value:** data checked for structure, types, and bounds.
- **Canonical value:** data converted into the standard representation accepted by the contract.

For instance, if IDs are defined as uppercase ASCII strings, all components using IDs must agree on parsing/normalization rules and **the same uniqueness scope**. Never let writers use case-sensitive comparisons while readers use case-insensitive comparisons.

## 8. Do Not Use `JSON.stringify` as a Default "Deep Equal"

A common shortcut is converting two objects to JSON strings and comparing the strings:

```javascript
const a = { x: 1, y: 2 };
const b = { y: 2, x: 1 };

console.log(JSON.stringify(a)); // {"x":1,"y":2}
console.log(JSON.stringify(b)); // {"y":2,"x":1}
console.log(JSON.stringify(a) === JSON.stringify(b)); // false
```

Here, both objects have identical key–value pairs yet different property insertion order, yielding different strings. In addition:

- `undefined` and function-valued properties can be omitted when serializing objects.
- `NaN` and `Infinity` in JSON serialization turn into `null`.
- `Date` serializes into a string rather than preserving its `Date` type.
- `Map` and `Set` are not serialized completely like plain JSON objects.
- `bigint` throws an error during serialization without a conversion strategy.
- Circular references cause errors with default `JSON.stringify`.

This does not mean JSON is useless: with a **strictly defined canonical format** (canonical JSON or deterministic binary encoding), it can support signatures, content addressing, or interchange. Calling `JSON.stringify` directly on arbitrary objects **does not create a sound equality contract**.

### 8.1. Deep Comparison Should Know Types and Intent

A general-purpose structural comparator must decide how to treat arrays, objects, `Date`, `Map`, `Set`, special values, prototypes, circular references, and custom application types. For example:

- In an **ordered** list, `[A, B]` differs from `[B, A]`.
- In an **unordered** set, those two lists may represent the same group.
- For money, a missing currency unit is a contract error, not a reason to treat two numbers as equal.

Dedicated business-type comparators like `sameMoney` are usually easier to test than an unscoped "deepEqual everything" utility.

## 9. Using Identifiers as Keys in Map, Set, and Storage

### 9.1. Maps with Object Keys Use Reference Identity

```typescript
const first = { orderId: "O-1042" };
const second = { orderId: "O-1042" };

const cache = new Map<object, string>();
cache.set(first, "đã tải");

console.log(cache.get(first));  // "đã tải"
console.log(cache.get(second)); // undefined
```

Using an object as a `Map` key is valid when **the object reference itself is the identity being tracked**, such as metadata attached to a runtime instance. To cache **by business order**, build keys from business identifiers.

### 9.2. Composite Keys Must Be Unambiguous

If identity combines `tenantId` and `orderId`, joining strings with an arbitrary delimiter can cause collisions:

```text
tenantId = "A|B", orderId = "C" → "A|B|C"
tenantId = "A",   orderId = "B|C" → "A|B|C"
```

Encode components **in a format with unambiguous boundaries**. Given two validated string fields, a simple example is:

```typescript
type OrderKeyFields = Readonly<{
  tenantId: string;
  orderId: string;
}>;

function orderKey(order: OrderKeyFields): string {
  return JSON.stringify([order.tenantId, order.orderId]);
}

const key1 = orderKey({ tenantId: "A|B", orderId: "C" });
const key2 = orderKey({ tenantId: "A", orderId: "B|C" });

console.log(key1 === key2); // false
```

Here, `JSON.stringify` encodes only a **fixed-length tuple of validated strings**, not arbitrary objects. In distributed systems, key contracts should also define encoding versions, Unicode normalization, tenant scoping, and escaping rules across multiple languages.

### 9.3. Caching by ID vs. Caching by Version

These two caching styles carry different semantics:

```text
cache by entity:
  key = (tenantId, orderId)
  value = latest known snapshot

cache by snapshot:
  key = (tenantId, orderId, version)
  value = snapshot at specific version
```

Entity caching needs refresh or invalidation strategies because data changes over time. Snapshot caching can keep immutable data per version, **provided** versions are never reused and snapshots at a version are never silently mutated.

Object references can still optimize within a single process, yet **cannot replace stable IDs** when exchanging data over APIs, message queues, or databases.

## 10. Equality and Hashing Must Stay Consistent

In some languages and data structures, objects supply `equals` and `hashCode`. A crucial invariant is:

> If two values are defined as equal, they **must produce the same hash** under the same contract.

The converse is not required: **two distinct values may share a hash** due to hash collisions.

Suppose a business key is `(tenantId, orderId)`. If equality compares both fields while the hash function uses only order status, distinct entities will collide frequently. That does not break correctness of hash tables that verify equality, yet typically degrades performance.

Far more dangerous is hashing properties that **can mutate after insertion**. In structures computing hashes on insertion, changing a hashed field can make subsequent lookups fail unexpectedly. Therefore, **value-based keys should remain immutable while stored**.

JavaScript `Map` handles hashing internally and compares object keys by reference; you do not supply custom `hashCode` methods like in Java. This avoids certain user-defined hash bugs, yet **does not turn `Map` into a deep-equality structure**.

### 10.1. Content Hashing Differs from Entity Identification

**Content addressing** identifies content via a hash of its canonical representation. Two identical payloads in the same canonical format yield the same hash; changing one byte can yield a different hash. This helps with immutable storage, integrity checks, and deduplication.

However:

- Hashes do not replace business identity across content updates.
- You must define the exact **canonical representation** before hashing.
- Collisions remain theoretically possible; security requirements dictate cryptographic hash algorithms and trust models.
- Including irrelevant fields like log timestamps causes identical business content to yield different hashes.

Do not pick a content hash as an order ID when business logic needs to track an entity whose state evolves over time.

## 11. Ordering Comparison Rules Differ from Equality Rules

**Equality** answers "are two values considered equivalent?" **Ordering** answers "which value comes first?" They are related but distinct.

### 11.1. Numeric Sorting: Avoid the Default Sort Trap

```typescript
const numbers = [20, 3, 100];

console.log([...numbers].sort()); // [100, 20, 3]
console.log([...numbers].sort((a, b) => a - b)); // [3, 20, 100]
```

Without a comparator, `Array.prototype.sort` converts elements to strings by default. In this example, `[...numbers]` allocates a new array so sorting does not mutate the original array.

### 11.2. Sorting Money Requires a Common Unit

```typescript
function compareSameCurrencyMoney(
  a: Money,
  b: Money
): number {
  if (a.currency !== b.currency) {
    throw new Error("Không thể so số tiền khác đơn vị");
  }

  if (a.amountMinor < b.amountMinor) return -1;
  if (a.amountMinor > b.amountMinor) return 1;
  return 0;
}
```

With `bigint`, comparing via `<` and `>` avoids subtracting and converting to `number`. To sort across multiple currencies, define conversion policies, exchange rates, rate-lock timestamps, and rounding rules; never compare raw `amountMinor` values directly across currencies.

### 11.3. Record Sorting Needs Tie-Breakers

For example, sorting orders by ascending `version` and then by ID:

```typescript
function compareOrders(
  a: OrderSnapshot,
  b: OrderSnapshot
): number {
  if (a.version !== b.version) {
    return a.version < b.version ? -1 : 1;
  }

  const keyA = orderKey(a);
  const keyB = orderKey(b);

  if (keyA < keyB) return -1;
  if (keyA > keyB) return 1;
  return 0;
}
```

This comparator establishes a deterministic order by **version number and encoded key string**, suited to a specific technical need. It **does not** imply that versions across two different entities carry global chronological meaning.

For human names or natural language text, `Intl.Collator` can be used per locale and purpose, though collation rules depend on configuration and language. When sorting must be strictly reproducible across systems, agree on collation versions and contracts or use specific canonical keys.

### 11.4. Properties a Comparator Must Preserve

For valid inputs, a sort comparator should be consistent: return the same result for unchanged inputs, return `0` for equal-rank values, flip signs when arguments swap, and preserve transitivity. A random or clock-dependent comparator produces unreliable ordering.

Some ordering rules allow two distinct values to return `0`. In that case, `0` means **tied under the chosen sorting criteria**, not necessarily the same entity or content.

## 12. Practical Example: Event Deduplication

An order system consumes events from a queue. An *at-least-once* delivery system may redeliver the same event. How do we distinguish:

1. A new event that needs processing.
2. A valid redelivery of an already-processed event.
3. Two events sharing an ID yet carrying conflicting payloads?

First, choose the **event identity** contract: `(tenantId, eventId)`. Then define **business payload equality**.

```typescript
type PaymentEvent = Readonly<{
  tenantId: string;
  eventId: string;
  orderId: string;
  amount: Money;
}>;

function samePaymentEventContent(
  a: PaymentEvent,
  b: PaymentEvent
): boolean {
  return (
    a.orderId === b.orderId &&
    sameMoney(a.amount, b.amount)
  );
}

type DedupDecision = "new" | "duplicate" | "id_conflict";

function decideDedup(
  existing: PaymentEvent | null,
  incoming: PaymentEvent
): DedupDecision {
  if (existing === null) return "new";

  if (
    existing.tenantId !== incoming.tenantId ||
    existing.eventId !== incoming.eventId
  ) {
    throw new Error("Truy vấn sự kiện cũ sai khóa");
  }

  return samePaymentEventContent(existing, incoming)
    ? "duplicate"
    : "id_conflict";
}
```

Assume `existing` was queried by `incoming`'s exact key. `decideDedup` is an **I/O-free** decision function; it does not write to a database or acknowledge messages.

The orchestration layer executes:

```mermaid
flowchart TD
    A["Receive PaymentEvent"] --> B["Validate schema and normalize"]
    B --> C["Look up processed event by tenantId + eventId"]
    C --> D["decideDedup(existing, incoming)"]
    D --> E{"Result?"}
    E -->|new| F["Record event and apply business changes in transaction"]
    E -->|duplicate| G["Return cached result / ACK per contract"]
    E -->|id_conflict| H["Report data conflict, do not reprocess"]
    F --> I["COMMIT then ACK"]
```

**Important note:** Two workers can concurrently read "event not seen yet" and both obtain `new`. Therefore, deduplication **must be enforced via unique constraints and atomic transactions in storage**, never by in-memory checks alone. If processing also triggers external side effects like calling a payment gateway, dedicated idempotency and delivery guarantees are required for those effects.

If the event schema adds new business fields affecting outcomes, `samePaymentEventContent` must be updated to match the new contract. Never silently skip meaningful fields merely because the sample code compares two fields.

### 12.1. Retrying Same ID with Different Payload Is Not a Valid Duplicate

Example:

```typescript
const existing: PaymentEvent = {
  tenantId: "SHOP-A",
  eventId: "EV-88",
  orderId: "O-1042",
  amount: { amountMinor: 50000n, currency: "VND" },
};

const duplicate: PaymentEvent = {
  ...existing,
  amount: { amountMinor: 50000n, currency: "VND" },
};

const conflict: PaymentEvent = {
  ...existing,
  amount: { amountMinor: 70000n, currency: "VND" },
};

console.log(decideDedup(existing, duplicate)); // "duplicate"
console.log(decideDedup(existing, conflict));  // "id_conflict"
```

Here **ID equality** determines we are talking about the same event; **payload equality** determines whether the retry is compatible with the recorded event.

## 13. Role of Data Immutability, Caching, and Performance

### 13.1. Reference Equality Optimizes When Paired with Update Contracts

In UI and memoization libraries, reference comparison serves as a fast check:

```typescript
const previous = {
  id: "O-1042",
  status: "paid",
};

const unchanged = previous;
const updated = { ...previous, status: "shipped" };

console.log(unchanged === previous); // true
console.log(updated === previous);   // false
```

If an architecture obeys the rule **"if unchanged, keep the same reference; if changed, allocate a new object along the changed path,"** reference checks can skip deep comparisons or recomputations.

Keep in mind:

- **Two different references can still hold equal values.** That can trigger unnecessary recomputation.
- **The same reference can still be mutated.** If someone mutates an object in place, reference checks miss the change.
- **Structural sharing** lets new records reuse unchanged subtrees, cutting deep-copy costs while requiring consistent mutation discipline.

Thus, reference equality is an **optimization enabled by an update contract**, not a default value-equality rule.

### 13.2. Cost of Each Comparison Type

| Comparison Type | Typical Cost | Benefit | Risk When Misused |
| --- | --- | --- | --- |
| Object reference comparison | Usually constant | Fast, fits identity-based memoization | Misses equal values in distinct objects |
| Fixed identifier key comparison | Depends on key size; usually small | Clear domain identity, works across systems | Missing scope causes accidental merging |
| Value comparison over selected fields | Scales with field count and per-field cost | Matches business intent | Omits critical fields or compares extraneous ones |
| Deep structural comparison | Can grow with total data size | Useful for complex snapshots under a contract | Slow; cycles and special types complicate handling |
| Content hash comparison | Cached hash: fast filter; hashing scales with data size | Useful for storage and immutable content checks | Collisions, inconsistent canonicalization |

"Usually constant" does not guarantee uniform speed in every context: comparing long ID strings scales with string length, while deep comparison can exit early if the first field differs. Measure when datasets grow large.

### 13.3. Working with Columnar Data, Batching, and SIMD

In **data-oriented design**, data may be laid out as a **Structure of Arrays (SoA)** to process selected fields sequentially via loops, batches, or SIMD. In that layout, **array index** is not necessarily a business identifier:

```text
entityIds: [E-10, E-20, E-30]
positionX: [10.0, 5.0,  7.0]
velocityX: [1.0,  0.5, -1.0]
```

After deleting `E-20` and compacting the arrays, entity `E-30` may shift from index `2` to `1`. Using array indexes as durable IDs would update the wrong entity.

In ECS, an **entity handle** may pair an index with a generation counter to detect reused slots. That identifies an entity inside a specific ECS runtime contract; it is not necessarily a durable business key across processes or restarts.

The key insight is that **each layer may need a distinct kind of identifier**:

- **Business ID:** stable across business workflows, used in databases, APIs, and events.
- **Runtime handle:** fast in-memory lookup with its own lifecycle.
- **Revision:** distinguishes versions of the same entity.
- **Value equality:** determines whether two value sets mean the same thing.

Using the right identifier lets you optimize memory without sacrificing data correctness.

## 14. Choosing a Comparison Relation Through a Decision Flow

```mermaid
flowchart TD
    A["Want to know 'are two pieces of data equal?'"] --> B{"What are you asking about?"}
    B -->|"Same object in process?"| C["Compare references"]
    B -->|"Same business entity?"| D["Compare ID + scope"]
    B -->|"Same entity revision?"| E["Compare ID + scope + revision"]
    B -->|"Same value for a task?"| F["Compare fields per contract"]
    B -->|"Numerically close within tolerance?"| G["Use approximate comparison; do not treat as equivalence"]
    B -->|"Display/compute ordering?"| H["Use comparator with explicit rules"]
    D --> I["Verify valid IDs without improper reuse"]
    F --> J["Check normalization, units, missing values, and schema version"]
```

You can apply this quick decision table:

| Practical Need | Rule to Use | Example |
| --- | --- | --- |
| Tracking a live object in memory | Reference identity | Per-instance runtime metadata |
| Accessing an order across services | Scoped entity identity | `tenantId + orderId` |
| Detecting conflicting updates | Scoped ID + revision | `WHERE id = ? AND version = ?` |
| Comparing payment amounts | Unit-aware value equality | `amountMinor + currency` |
| Detecting redelivered events | Scoped event ID + payload check | `tenantId + eventId` |
| Grouping analytics by region | Group-key equality | `countryCode + cityCode` |
| Comparing two floating-point results | Defined error tolerance | `approximatelyEqual` |
| Sorting a list | Explicitly defined comparator | Ascending number, secondary tie-breaker key |

## 15. Testing Comparison Contracts

### 15.1. Business-Scenario Tests

```typescript
import { strict as assert } from "node:assert";

const orderA: OrderSnapshot = {
  tenantId: "SHOP-A",
  orderId: "O-1",
  version: 1,
  status: "paid",
  total: { amountMinor: 100000n, currency: "VND" },
};

const equivalentSnapshot: OrderSnapshot = {
  ...orderA,
  total: { amountMinor: 100000n, currency: "VND" },
};

const laterRevision: OrderSnapshot = {
  ...orderA,
  version: 2,
  status: "shipped",
};

const otherTenant: OrderSnapshot = {
  ...orderA,
  tenantId: "SHOP-B",
};

assert.equal(orderA === equivalentSnapshot, false);
assert.equal(sameOrderEntity(orderA, equivalentSnapshot), true);
assert.equal(sameOrderRevision(orderA, equivalentSnapshot), true);
assert.equal(sameOrderEntity(orderA, laterRevision), true);
assert.equal(sameOrderRevision(orderA, laterRevision), false);
assert.equal(sameOrderEntity(orderA, otherTenant), false);
assert.equal(sameOrderDisplayedValues(orderA, otherTenant), true);
```

The final assertion intentionally highlights a subtle trap: **two entities from different tenants can share identical display values**.

### 15.2. Testing Mathematical Properties

For an `equals` function defined over valid domain values, add property checks:

```typescript
const samples: Money[] = [
  { amountMinor: 0n, currency: "VND" },
  { amountMinor: 10n, currency: "VND" },
  { amountMinor: 10n, currency: "VND" },
  { amountMinor: 10n, currency: "USD" },
];

for (const a of samples) {
  assert.equal(sameMoney(a, a), true); // reflexivity

  for (const b of samples) {
    assert.equal(sameMoney(a, b), sameMoney(b, a)); // symmetry

    for (const c of samples) {
      if (sameMoney(a, b) && sameMoney(b, c)) {
        assert.equal(sameMoney(a, c), true); // transitivity
      }
    }
  }
}
```

This small loop illustrates the idea. For richer data types, *property-based testing* can generate diverse valid inputs and catch edge cases. Also test duplicate IDs across two tenants, invalid IDs, alternative Unicode forms, equivalent instants in different time zones, `NaN`/`-0`, and conflicting event payloads.

### 15.3. Naming Functions to Express Intent

Instead of naming every function `equals`, clear names remove guesswork:

- `sameOrderEntity`: same entity across versions.
- `sameOrderRevision`: same entity and revision.
- `sameMoney`: same monetary amount and unit.
- `sameReportingCity`: same reporting group key.
- `samePaymentEventContent`: equivalent payload under the event contract.

When schemas evolve, explicit names and contract docs identify which functions must be updated.

## 16. Common Misconceptions

**"Two objects with the same data return `true` under `===`."** False for separately constructed objects in JavaScript. `===` checks object references.

**"If I deep-clone an object, both objects become equal under `===`."** No. A new clone gets a new reference, even though contents match.

**"Same ID always means the same entity."** Only when ID scope, uniqueness, and lifecycle are defined. Local IDs from two tenants can collide as strings.

**"Same entity means contents must be identical."** No. One entity goes through multiple revisions and states over time.

**"Just `JSON.stringify` both objects and compare strings."** Unsafe for arbitrary objects; suffers from property ordering, special types, omitted fields, and circular references.

**"Matching hashes prove matching contents."** No. Hashes can collide; use verification policies appropriate for the use case.

**"Using an epsilon tolerance for floats produces a valid `equals`."** No. Approximate comparison is generally non-transitive, making it unsuitable for identity keys.

**"An element's index in an SoA array is the entity's durable ID."** Not necessarily. Slots shift after deletions, compaction, or reordering. Use lifecycle-aware handle mappings.

**"Immutable data removes the need for concurrency control."** False. Two immutable snapshots can still cause lost updates without transactions or version checks on writes.

## 17. Practice Exercises

### Exercise 1: Choosing the Comparison

Given two orders:

```text
A = { tenantId: "T1", orderId: "10", version: 3, total: 100000 VND }
B = { tenantId: "T1", orderId: "10", version: 4, total: 110000 VND }
```

**Question:** Do A and B share reference identity, entity identity, revision identity, and monetary value equality?

**Hint:** Reference identity cannot be inferred from printed data alone. They share entity identity if `(tenantId, orderId)` is stable, differ in revision, and differ in monetary value. If constructed as two separate objects, their references differ.

### Exercise 2: Designing Composite Keys

A system stores transaction keys by `(tenantId, deviceId, transactionId)`. Input IDs may contain `:`, `|`, or Unicode characters.

**Task:** Design a key-generation function usable across multiple services without accidentally merging distinct triples. Describe where each component is validated and normalized.

**Hint:** Use a structured format or length-prefixed/canonical encoding instead of joining strings with arbitrary delimiters; specify encoding version and empty-string handling.

### Exercise 3: Comparing Product Prices

Two items cost `100000 VND` and `100000 USD`. A `samePrice` function currently compares only `amountMinor`.

**Task:** Explain the bug and rewrite the comparison. If prices must be sorted across both currencies, what additional data is needed?

**Hint:** Compare currency units too, and if converting, specify exchange rates, effective timestamp, and rounding rules.

### Exercise 4: Spotting Deduplication Bugs

A system receives two events:

```text
event 1: tenant=T1, id=EV-9, amount=50000 VND
event 2: tenant=T1, id=EV-9, amount=70000 VND
```

**Task:** Classify the second event and describe how storage prevents two workers from concurrently processing the same ID.

**Hint:** This is an **ID-reuse conflict with a different payload**, not a valid duplicate. Enforce unique constraints or atomic writes alongside payload verification/reconciliation policies.

### Exercise 5: Choosing Identity in ECS

A simulation deletes an entity at slot 7 and reuses slot 7 for a new entity. Another module still holds `index = 7`.

**Task:** Explain the hazard and propose an identification mechanism.

**Hint:** The index can point to the new entity. Use handles combining index and generation with generation checks, while keeping a separate domain ID if durable persistence is required.

## 18. Takeaways

Whenever you hear **"two pieces of data are equal,"** ask specifically: equal in **reference**, **business identity**, **revision**, **value under a contract**, or merely **numerically close**? Each question leads to a different comparison.

Explicit data design keeps those relations stable: entities have clear IDs and scopes, value objects have equality rules, external data is validated/normalized, and caches/hashes/sorts use the exact relation they require. When optimizing with SoA, batching, SIMD, or ECS, keep durable identity separate from temporary memory slots.

**A correct comparison depends not merely on `===` syntax or a deep-equal library; it depends first on the business question and data contract the application chose.**
