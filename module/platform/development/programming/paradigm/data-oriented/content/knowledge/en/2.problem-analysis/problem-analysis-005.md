# Separating Business Requirements from Storage Choices

## 1. Why Separate the Two Questions?

When starting to build a feature, development teams often jump straight to tables, documents, caches, or which database to use. Starting that way easily lets storage structures dictate how business rules are understood: a field gets named after an existing column, a status is added merely for query convenience, or a rule is skipped because the chosen technology makes it awkward to express.

Data-oriented thinking encourages clarifying data, contracts, and transformations. To do that, first distinguish:

- **Business requirements** describe what the system must enable users to achieve, which conditions must hold, and which outcomes are acceptable.
- **Storage choices** describe the technical mechanisms the system uses to organize, write, read, search, synchronize, and persist data.

The two questions are related, yet neither replaces the other. Business requirements define the guarantees the system must uphold. Storage is one of the means used to implement and preserve those guarantees. A requirement can be implemented across many different storage models; conversely, the same database can serve multiple business domains with very different rules.

For example, the rule "never sell more items than are currently in stock" is a business rule. Using a relational table, a key-value store, or an inventory service is a technical decision. If PostgreSQL is replaced by another system, the rule against overselling must still hold.

## 2. Separating Four Layers of Information

A helpful way to avoid mixing concepts is to examine four layers from intent down to implementation:

| Layer | Question to Answer | Example |
|---|---|---|
| **Business requirements** | What outcome does the user need? What is forbidden? | Never confirm an order without sufficient stock; a seat can only be held by one customer at a time |
| **Logical data model** | What concepts, attributes, relationships, and states exist in the domain? | Product, inventory lot, available quantity, reservation request, expiration time |
| **Contracts and transformations** | What data is valid? Which rules turn current state into next state? | Requested quantity must be positive; reserving reduces available quantity and creates a time-bounded hold |
| **Physical storage model** | Where does data live, and how is it organized and accessed? | SQL tables, documents, indexes, cache keys, partitions, replicas, and retention policies |

Do not jump straight from a feature description to table names or database product names. Before choosing physical structures, understand data semantics and the guarantees that must be maintained.

### Business Requirements Are Not Non-Functional Requirements

During problem analysis, capture two additional groups of constraints:

- **Functional requirements and business rules:** what actions the system performs, acceptance conditions, and permitted state transitions.
- **Quality attributes:** latency, throughput, availability, durability, recoverability, and consistency level required by the system.
- **Operational or organizational constraints:** budget, team skills, approved platforms, retention policies, and observability capabilities.

For example, "users can view their order history" is a functional requirement. "The history page responds within 300 ms at p95 under expected load" is a quality target. "Data must be retained for the duration mandated by organizational policy" is a data-lifecycle constraint. Quality and operational requirements strongly influence storage choices, yet they must still be stated independently with verifiable criteria.

## 3. How to Write Business Requirements Before Thinking About Databases

A solid requirement statement must be concrete enough for developers, testers, and business stakeholders to share the same understanding of behavior. One useful structure is:

**Actor + action + condition + expected outcome + rejection case.**

Example:

> When a customer requests to reserve a product with a positive quantity, the system accepts only if the available quantity at confirmation time is sufficient. If insufficient, the system rejects the request and leaves inventory unchanged.

From this sentence, we can derive testable rules:

1. Requested quantity must be greater than 0.
2. You cannot reserve more than the available quantity.
3. A rejected request must not alter available quantity.
4. On a successful hold, the system must record the reserved amount and the details needed to complete or release the hold.
5. Two concurrent requests must never consume the same unit of inventory.

The fifth rule is especially important: it concerns **correctness under concurrency**, not a specific database brand. It may require transactions, conditional updates, locks, or an ownership-partitioning protocol. The concrete mechanism is chosen only after understanding the required guarantees.

### Finding Business Invariants

An **invariant** is a condition that must always hold in every valid state of the business domain. Ask:

- Which values can never be negative, empty, or out of bounds?
- Which states can an entity occupy? Which state transitions are forbidden?
- Which relationships must be unique or must exist?
- How many times can an action occur? Is idempotency required?
- When an operation fails partway through, what must be rolled back?
- Which data must be retained to explain or audit a past decision?
- Do rules depend on time, time zones, price versions, or effective dates?

Not every invariant is enforced at the same layer. Some checks fit cleanly in business functions; others require unique constraints, foreign keys, or transactions in storage to guard against concurrency. What matters is identifying invariants first, then assigning where each one is enforced.

## 4. Decoupling the Business Model from the Storage Model

The business model describes concepts in the language of the problem domain. The storage model is optimized for writing, reading, querying, and operations. The two models may look close in small apps, yet they do not have to match one-to-one.

Example in inventory reservation:

| Business Concept | Domain Meaning | Possible Storage Representations |
|---|---|---|
| Product | Identified item | A product record or document |
| Available stock | Quantity still eligible to reserve | Integer column, atomic counter, or derived value |
| Reservation | A hold request with status and expiration | Separate record, document, or event |
| Hold expiration | Timestamp after which a hold expires | Indexed timestamp, delayed queue, or scan job |
| Change history | Events explaining why quantities changed | Event log, history table, or audit system |

Column names and storage types should not implicitly define semantics. For example, `reserved_quantity` could mean current active holds, cumulative holds ever created, or unexpired holds. Those three meanings differ despite similar names. The contract must explicitly define scope, units, timing, and update rules.

### Example of a Storage-Independent Transformation

We can express the business decision as a function taking data and returning a result:

~~~typescript
type Stock = Readonly<{
  sku: string;
  available: number;
}>;

type ReservationDecision =
  | { accepted: true; quantity: number; remaining: number }
  | { accepted: false; reason: "INVALID_QUANTITY" | "INSUFFICIENT_STOCK" };

function decideReservation(
  stock: Stock,
  quantity: number
): ReservationDecision {
  if (!Number.isSafeInteger(quantity) || quantity <= 0) {
    return { accepted: false, reason: "INVALID_QUANTITY" };
  }

  if (quantity > stock.available) {
    return { accepted: false, reason: "INSUFFICIENT_STOCK" };
  }

  return {
    accepted: true,
    quantity,
    remaining: stock.available - quantity,
  };
}
~~~

This function expresses the rule clearly and can be tested with input values without a database connection. However, it decides based only on a snapshot already read. If two requests both read `available = 5` and each reserves 4 units, both isolated calls return success. Therefore, the business calculation alone cannot guarantee correctness under concurrent updates.

The storage layer must perform the change atomically. With a relational database, one implementation uses a conditional update:

~~~sql
UPDATE inventory
SET available = available - :quantity
WHERE sku = :sku
  AND available >= :quantity;
~~~

The application checks the affected row count: one row means the reservation claimed the quantity; zero rows mean either the SKU does not exist or stock is no longer sufficient. In practice, distinguish the two causes if business rules require distinct error messages, and create the reservation record inside the same transaction as the inventory update.

Key takeaway: the SQL statement is **one way to enforce the business guarantee**. If migrating to another data store, the system must still prevent over-reservation and handle concurrency equivalently.

## 5. Choosing Storage Based on Requirements and Access Patterns

After understanding the rules and logical model, describe the concrete operations the system must perform. Helpful questions include:

- Is data read by primary key, by relationships, by time range, or by multiple combined filters?
- What is the read/write ratio? Are writes per record or in batches?
- Must multiple entities update inside a single atomic transaction?
- Are full-text search, columnar aggregations, or long-term historical queries needed?
- Does data have strict relationships, flexible schemas, or highly uneven payload sizes?
- What consistency level is required immediately after writes? Are stale reads from replicas acceptable?
- How long must data live, and how are backups and recovery handled?
- What are current and projected volumes? What growth curves are backed by evidence?

These answers form **access patterns**. Access patterns are vital inputs to physical design, yet they must never alter the meaning of business requirements.

### Common Storage Categories

| Category | Often Fits When | Considerations |
|---|---|---|
| Relational databases | Clear relationships, joins, constraints, and multi-record transactions matter | Requires schema, index, transaction, and scaling design |
| Document stores | Nested records typically read/written as a single aggregate | Cross-references, partial updates, and multi-document queries can get complex |
| Key-value stores | Access is primarily by key, needing simple, fast operations | Attribute queries and relationships are limited; requires key and lifecycle design |
| Caches | Reducing read load or latency for reproducible or expiring data | Should not be assumed authoritative by default; handle stale data and invalidation |
| Event logs / event stores | Ordered event history is needed to rebuild or explain changes | Must manage event versioning, projections, idempotency, and read lag |
| Columnar analytical stores | Large-scale aggregations reading a few columns across many rows | Not necessarily suited for frequent small transactional updates |
| Search engines | Full-text search, ranking, and content filtering | Indexes are typically updated asynchronously; does not replace transactional source of truth |

No single category is "best" for every problem. A product may use a transactional database as the source of truth, a cache for hot reads, a search engine for text queries, and an analytical warehouse for reporting. Each copy needs a clear owner, sync method, acceptable lag, and recovery procedure.

### Traceability Matrix from Requirement to Technical Decision

A storage choice can be justified with a traceability chain:

| Requirement or Rule | Logical Data | Access Pattern | Technical Mechanism to Evaluate | Verification Method |
|---|---|---|---|---|
| Never reserve beyond stock | Product, available quantity, hold | Concurrent requests updating one SKU | Atomic update, transaction, or compare-and-set | Concurrency tests; total holds never exceed stock |
| Query reservation history | Hold, status, timestamp | Filter by product/customer and time range | Key + time indexes; history table or event log | Measure latency on representative data scale |
| Auto-release expired holds | Expiration time, hold status | Find due holds in batches | Time index, delayed queue, or scheduled scan | Verify no double-release and never release confirmed holds |
| Monthly trend reports | Stock changes and transactions | Aggregate many records over time | Summary tables or analytical warehouse | Reconcile totals against transactional source |

A traceability table answers "why was this mechanism chosen?" and exposes ungrounded decisions. If a technology choice cannot trace back to a rule, access pattern, or quality attribute, it may have been chosen out of habit.

## 6. Common Confusions That Lead to Poor Design

### 6.1. Letting Table Structure Dictate Business Rules

For example, because an existing table has only one `status` column, the team crams "pending confirmation", "paid", and "shipping" into arbitrary strings. Different parts of the app then guess the next state independently.

**How to address:** define the state machine and valid transitions first; then decide whether to store current state, transition history, or both.

### 6.2. Treating Database Types as the Complete Contract

An `INTEGER NOT NULL` column cannot express "positive integer count in product units not exceeding business limits". Nor does a timestamp column automatically communicate time zone, effective date, or holiday rules.

**How to address:** document units, value domains, time semantics, and boundary validation. Use database constraints to reinforce invariants enforceable at storage level.

### 6.3. Picking a Database Before Understanding Queries and Consistency

Choosing a store just because it is popular or familiar can force awkward, error-prone application-level emulation of transactions, joins, or unique constraints.

**How to address:** list read/write operations, consistency needs, volumes, and operational limits; prototype a representative vertical slice before committing.

### 6.4. Treating a Cache as the Authoritative Source

Caches can expire, evict entries, or hold stale values. Making final inventory decisions from a cache without a proper synchronization protocol can cause the system to accept requests based on outdated data.

**How to address:** specify the authoritative data source for every rule. If a cache participates in write decisions, design consistency, recovery, and failure handling as part of the system contract.

### 6.5. Equating the Business Model with ORM Models

When business objects directly inherit ORM base classes or carry lazy-loading, transactions, and database relations, testing and changing storage becomes harder. Still, not every application needs a separate mapping layer for every table.

**How to address:** separate models when differences in semantics, lifecycles, or rate of change provide clear value. In small apps, sharing a type can be reasonable as long as storage dependencies do not leak into core rules.

### 6.6. Normalizing or Denormalizing by Slogan

Normalization reduces duplication and prevents inconsistent updates. Denormalization can cut read round-trips or optimize common query patterns. Both carry costs.

**How to address:** keep the logical model clear; introduce replicas or precomputed summaries only when access patterns and measurements justify the benefit. Define how derived data is updated, corrected, and rebuilt.

## 7. An Actionable Analysis Workflow

Walk through these steps for every feature or data flow:

**Step 1 — Describe the outcome users need.** Write in business language, avoiding table names, cache names, or service names.

**Step 2 — List rules and edge cases.** Detail acceptance/rejection criteria, invariants, state transitions, retries/idempotency, partial failures, and concurrent updates.

**Step 3 — Define logical data.** Name concepts, attributes, relationships, units, value domains, lifecycles, and origins. Distinguish source data from derived data.

**Step 4 — Write processing contracts.** Specify inputs, outputs, possible errors, and state transformations. Separate independently testable rules from I/O when doing so clarifies responsibilities.

**Step 5 — List access patterns and quality attributes.** Capture queries, frequencies, volumes, consistency levels, latency, durability, and recovery needs. Separate measured data from projections.

**Step 6 — Evaluate several storage options.** For each option, note how invariants are enforced, strengths for access patterns, operational cost, limits, and migration path.

**Step 7 — Validate with a thin slice.** Prototype with representative data, verify correctness first, then measure performance. Do not rely on a microbenchmark loop if real bottlenecks sit in transactions, networking, or queries.

**Step 8 — Document the decision.** Record context, choice, alternatives considered, consequences, assumptions, and triggers for re-evaluation. When requirements or load change, you have a clear basis to revisit it.

## 8. Complete Example: Reserving a Seat in a Class Session

Suppose a platform lets students reserve seats in capacity-limited classes.

### 8.1. Stating Business Requirements

- A student can request a seat reservation in a class with remaining capacity.
- A student cannot hold two active reservations for the same class.
- On success, the system holds one seat for a specified duration.
- If the hold expires without confirmation, the seat is released for others.
- Once the class is full, new requests must be rejected.

These rules say nothing about SQL tables, Redis, or document stores. They state that the system must protect seat capacity and the reservation lifecycle.

### 8.2. Logical Data Model

| Concept | Typical Attributes | Meaning |
|---|---|---|
| Class | `classId`, `capacity`, `schedule` | A class with identifier, seat capacity, and schedule |
| Reservation | `reservationId`, `studentId`, `classId`, `status`, `expiresAt` | A time-bounded hold request |
| Available seats | `classId`, `availableSeats` | Seats currently eligible to reserve at a point in time |

Reservation statuses can be represented as `HELD`, `CONFIRMED`, `EXPIRED`, and `CANCELLED`. Transitions from `HELD` to `CONFIRMED` or `EXPIRED` follow timing rules and business logic. A confirmed reservation must never be flipped backward to `EXPIRED` by an expiration job.

### 8.3. Access Patterns

- Read class details and remaining seat count.
- Create a reservation and decrement available seats.
- Look up reservations by student and class to prevent duplicate holds.
- Find due holds to release seats.
- List confirmed students.

Creating a hold, preventing duplicates, and decrementing seats must coordinate so two requests never claim the single remaining seat. The expiration task must also transition status and restore capacity without running twice and inflating seat counts.

### 8.4. A Relational Storage Option

You can use `class` and `reservation` tables with an available-seat counter on `class`. A conditional unique constraint or equivalent mechanism can prevent multiple active holds by the same student for the same class. A transaction wraps checking/decrementing seats and inserting the reservation.

To avoid race conditions on the last seat, a conditional update may look like:

~~~sql
UPDATE class
SET available_seats = available_seats - 1
WHERE class_id = :class_id
  AND available_seats > 0;
~~~

The application inserts the reservation only if the update succeeds, within the same transaction. If the transaction fails, both changes roll back. When releasing expired holds, ensure only rows in `HELD` status past expiration transition and return a seat; the conditional status update must prevent double release.

This is one option—not a business requirement. Another system might use a dedicated seating service or another store, provided it upholds the same invariants, recovers cleanly from failures, and supports the required access patterns.

### 8.5. What Would Prompt a Different Option?

If classes are massive and reservations arrive continuously, measure write contention on the single seat-counter row. If users frequently filter classes by many criteria, evaluate indexes and a search engine. If long-term enrollment trend reports are needed, export derived data to an analytical store. Each change addresses an access pattern or quality attribute; none alters the rule that "one seat is granted to at most one student".

## 9. Checklist Before Finalizing Storage Design

Use this checklist during analysis or design reviews:

- [ ] Requirements are written in business language without relying on table or product names.
- [ ] Invariants, valid states, and rejection cases are enumerated.
- [ ] Units, value domains, effective times, and data origins are clear.
- [ ] The logical model distinguishes source data from derived data.
- [ ] Core transformations have defined inputs, outputs, and errors.
- [ ] Read/write patterns, concurrency, and consistency requirements are described.
- [ ] Latency, throughput, durability, and recovery targets have measurable acceptance criteria.
- [ ] Every storage choice maps to a specific requirement, access pattern, or constraint.
- [ ] Authoritative sources and sync strategies for replicas/caches are defined.
- [ ] There is a plan to test invariants, concurrency, and failure recovery.
- [ ] Operational, migration, and schema-evolution costs are accounted for.

## 10. Practice Exercises

**Exercise 1 — Separating requirement statements:** For "users can cancel an order", write at least five business rules. Clarify cancellation cutoff windows, refunds, whether shipped orders can be canceled, and how duplicate requests are handled. Do not mention tables or databases.

**Exercise 2 — Creating two models:** For a shopping cart, describe a logical data model with product, line items, quantities, and price at checkout. Then sketch one relational storage model and one document model. Point out what differs and which rules must remain unchanged.

**Exercise 3 — Decision traceability:** Pick a requirement such as "view 12-month transaction history". List access patterns, projected volume, latency targets, and two storage options. Describe how to verify each option using representative data.

**Exercise 4 — Spotting concurrency bugs:** Two requests both read 1 remaining seat and both write it down to 0. Explain why application-layer checks alone are insufficient, and name the atomic mechanism needed at the storage layer.

You have mastered this topic when you can justify any storage decision with concrete requirements and evidence, while identifying the business rules that must remain true even if the storage technology changes.

## Conclusion

Start by defining **what users need, which states are valid, and what guarantees the system must uphold**. From there, build the logical data model and processing contracts. Only after understanding how data is read, written, shared, and retained over time should you choose a physical storage model. This separation keeps data-oriented designs faithful to business meaning, easy to test, and adaptable when load or requirements evolve.
