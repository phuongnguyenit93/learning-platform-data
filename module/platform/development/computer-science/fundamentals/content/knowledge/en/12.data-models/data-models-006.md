# Data Invariants and the Responsibility for Keeping Data Valid

> **Chapter:** Data Models  
> **Course:** COMPUTER_SCIENCE_FUNDAMENTALS — building computer science foundations through computational thinking, information representation, logic, algorithms, data structures, and complexity; connecting concepts to programs running on operating systems, networks, databases, and real-world problems.

Suppose a store has **5 items** in stock. Two customers simultaneously order **4 items**. Both requests read the inventory count as 5, both pass the "sufficient stock" condition, and both subtract 4. The result can be **negative inventory**, or one request gets overwritten so the system records fewer orders than actually happened. The bug is not necessarily in the subtraction operation: the bug is that **a data property that must always hold was not protected at the concurrent update boundary**.

A property such as "inventory quantity is non-negative", "product SKU is unique", or "the sum of invoice line items equals the recorded total amount" is commonly called a **data invariant**. For a system to be reliable, we must not only state the invariant, but also determine **who is responsible for maintaining it, when it is checked, and what happens when an operation fails**.

This lesson builds the foundation for designing and protecting valid data in memory, APIs, data structures, databases, and multi-service systems.

**Learning objectives:** After this lesson, you can:

1. Express a data invariant as a logical condition over state.
2. Distinguish **data types, input validation rules, preconditions, invariants, and postconditions**.
3. Identify invariants at the level of a single field, an object, relationships across multiple objects, and the entire system.
4. Design update operations so data is **valid before and after the operation**; explain intermediate states.
5. Allocate responsibilities across callers, object constructors, domain methods, APIs, databases, and concurrent components.
6. Use encapsulation, object immutability, transactions, and database constraints to reduce the risk of breaking invariants.
7. Detect bugs caused by aliasing, partial updates, race conditions, stale data, and schema changes.
8. Build property-based tests and reason about invariant preservation.

## 1. A Data Model Is Not Just a List of Fields

A data model describes **which entities exist**, **what attributes they have**, **how they relate to one another**, and **which states are allowed**.

For example, an order line item can have the fields:

~~~text
OrderLine:
  sku: "BOOK-001"
  quantity: 3
  unit_price_cents: 12500
~~~

Simply listing field names and types `str, int, int` is not enough. The following record also looks well-typed, yet is invalid under standard sales rules:

~~~text
sku = ""
quantity = -3
unit_price_cents = -100
~~~

The model needs conditions such as:

\[
\begin{aligned}
&sku\ne\text{empty string},\\
&quantity\in\mathbb{Z},\quad quantity\ge1,\\
&unit\_price\_cents\in\mathbb{Z},\quad unit\_price\_cents\ge0.
\end{aligned}
\]

The set of all representable states is called the **state space** \(S\). An invariant \(I(s)\) is a predicate indicating whether a state \(s\in S\) belongs to the **set of valid states**:

\[
\boxed{S_{\text{valid}}=\{s\in S\mid I(s)\}.}
\]

Good data design not only clarifies `S`, it also expresses **`S_valid`**.

### 1.1. What Is a Data Invariant?

A **data invariant** is a condition required to be **maintained at defined observation boundaries** throughout the lifetime of an object or system.

Examples:

- **In an order object:** every line has a positive quantity.
- **In a product table:** one product SKU cannot be used for two different products if SKU is a unique key.
- **In an e-wallet:** available balance is non-negative, if the business disallows overdrafts.
- **In a buffer:** \(0\le size\le capacity\).
- **In a binary search tree:** nodes satisfy ordering relationships under the convention for duplicate keys.

An invariant is an **assertion that must hold**, not an imperative command forcing it to hold. Maintaining an invariant requires **designing appropriate state-creation and state-mutation mechanisms**.

### 1.2. Distinguishing "Always Holds" from "Value Never Changes"

Stock remaining in a warehouse can change 5 → 3 → 10, yet the condition **`quantity >= 0`** remains true. Therefore, an invariant does not mean **no variable can ever change**. It is a **relation that must continue to hold even as values change**.

Conversely, if a system permits negative balances under an overdraft contract, "balance is always non-negative" is **not** a true invariant of that system. Invariants must come from **the actual specification**, not from the designer's personal preference.

## 2. Categories of Data Invariants

They can be categorized by **the scope of information needed for checking**:

| Scope | Example Condition | Who Can Check It? |
|---|---|---|
| **Single field** | `quantity >= 0`; non-empty code | Constructor, API, `CHECK` in DB |
| **Object structure** | `size == len(elements)` | Methods owning the object |
| **Cross-field relation** | `start_time <= end_time` | Constructor or business layer |
| **Cross-record relation** | `order.customer_id` points to a real customer | Foreign keys and business logic |
| **Uniqueness** | `sku` is unique across the product set | `UNIQUE` constraint, key domain |
| **Aggregate invariant** | Total amount equals sum of lines | Aggregate root, domain logic |
| **Global invariant** | No two orders redeem the same single-use promo code | Transactions and cross-record constraints |
| **Temporal / workflow** | A paid order cannot automatically revert to draft | State machine, transition rules |

Categories can overlap: a business rule is sometimes encoded in both the application layer and the database. What matters is not **how many layers check it**, but **which layer has sufficient information and control to guarantee the condition across all update paths**.

### 2.1. Structural Invariants

A linked list has `next` pointers, a tree has a root and child nodes, or a circular queue has read and write indices. Structural correctness depends on relationships among these components.

For example, a queue with buffer capacity `capacity=C` and variable `size`:

\[
0\le size\le C.
\]

If `size>0` yet the read pointer does not point to a valid element, the structure can still be broken even while the condition above holds. A structural invariant usually requires **multiple combined conditions**, not just bounding a single variable.

### 2.2. Semantic Invariants

A promo code may have the right string type and be non-empty yet already be **expired**; an order may have a non-negative total yet violate tax rules. These are semantic conditions: they depend on business meaning and cannot be inferred from data types alone.

For instance, `paid_amount_cents <= amount_due_cents` may be a rule if the system **forbids overpayment**, yet would be wrong if the system supports **advance deposits or refunds**. The model must state the business rule clearly before turning it into an invariant.

### 2.3. Referential and Uniqueness Invariants

If an order has `customer_id=17`, the system must define when ID 17 is valid:

- Must a customer exist in the customers table?
- Is a deactivated customer accepted?
- Is deleting a customer allowed while orders still exist?

A **foreign key** can guarantee that **the referenced record exists** at the times the constraint is checked. It does not automatically enforce "customer is active" or "customer is allowed to purchase this item category"; those requirements need an additional business contract.

## 3. Data Types, Data Validation, and Invariants Are Not the Same

To assign responsibilities properly, distinguish:

| Concept | Question | Example |
|---|---|---|
| **Data type** | How is the value represented? | `quantity: int` |
| **Input validation** | Does data at the entry boundary satisfy rules? | `quantity` must be a positive integer |
| **Precondition** | What condition must hold before performing an operation? | Warehouse has enough stock to reserve |
| **Invariant** | What must remain true at valid state boundaries? | Available stock is non-negative |
| **Postcondition** | What must a successful operation achieve? | Stock decreased by exact quantity |
| **Frame condition** | Which data must remain unchanged? | Do not modify stock of other SKUs |

A value can be **well-typed yet out-of-domain**: `quantity=-5` is an integer, yet may be invalid. Conversely, the string `"5"` might be **converted** to the integer `5` at an API boundary, yet that does not mean every internal function should accept strings.

### 3.1. Syntax Checking Differs from Business Checking

Suppose an API receives:

~~~json
{
  "sku": "BOOK-001",
  "quantity": 3
}
~~~

Validation steps might include:

1. Is the JSON parseable?
2. Are all required fields present?
3. Is `quantity` of the integer type accepted by the API?
4. Is `quantity > 0`?
5. Does `sku` exist and is it allowed to be ordered?
6. **At the moment of reservation**, does the warehouse have enough stock?

Steps 1–4 mainly check **the format and values of the request**; steps 5–6 may need to look up **current state** and be protected by a transaction. "Input was valid upon receipt" does not guarantee "the update operation will be valid at commit".

### 3.2. Do Not Mix Source Data and Derived Data

If the total amount is computed by:

\[
\text{total}=\sum_i (\text{quantity}_i\times\text{unit price}_i),
\]

then `total` is **derived data** from the line items. If both lines and total are stored simultaneously, we must decide:

- Compute `total` only when needed, avoiding two copies that could contradict each other; or
- Store `total` for performance/auditing, and ensure it is updated consistently with the lines.

Storing derived data is an **intentional trade-off**. Never expect two stored copies to automatically maintain their mathematical relationship when one copy changes.

## 4. Who Owns the Responsibility for Protecting Data?

An invariant must have an **ownership boundary**: which component is allowed to create, modify, delete, or record the relevant state?

| Layer | Typical Responsibility | What Should Not Be Overpromised |
|---|---|---|
| **Caller / UI** | Guide valid input, catch errors early | Cannot be the sole defense: UI data can be forged |
| **API / system boundary** | Parse, validate types/domains, authorization, unit conversion | Cannot by itself guarantee DB state won't change between check and update |
| **Domain model / object** | Prevent constructing invalid states, provide meaningful operations | Cannot control other writers if data is persisted outside the object |
| **Business service** | Coordinate multiple objects, compute rules, select transactions | Cannot automatically create distributed atomicity via a few sequential calls |
| **Database** | Enforce types, keys, uniqueness, references, and transactions | Does not inherently understand all business policies or data from other services |
| **Infrastructure / OS** | Provide resources, storage, and synchronization per contract | Cannot fix a flawed business specification |

**Responsibility must be layered without leaving gaps.** If only the UI checks `quantity>=0` while an API or background job can write directly to the DB, the invariant has a path by which it can be broken.

### 4.1. A Design Principle

> Whichever component **owns state** should provide operations that keep state valid; whichever component **crosses an untrusted boundary** must validate or transform inputs per contract.

For example, a `BankAccount` should not expose arbitrary assignment `balance=-999` if business rules forbid negative balances; instead, expose `deposit` and `withdraw` with appropriate checks. Yet if the account can also be modified via direct SQL or another service, the object class alone cannot be the sole protection mechanism.

### 4.2. Are Repeated Checks Always Wasteful?

No. Some checks across multiple layers serve different purposes:

- **API** returns user-friendly error messages immediately upon receiving bad data.
- **Domain objects** prevent internal developers from accidentally creating invalid data.
- **DB** blocks alternative write paths and protects against concurrent contention.

However, repeating a very expensive computation at every step without increasing guarantees can hurt performance. Identify **the source of truth** of an invariant and complementary check layers, rather than copying the same vague rule everywhere.

## 5. Making Objects Valid from Creation

One way to reduce invalid states is to **validate at object creation**, and then restrict arbitrary mutation. For example, in Python 3, we can use `dataclass(frozen=True)`:

~~~python
from dataclasses import dataclass


@dataclass(frozen=True)
class OrderLine:
    sku: str
    quantity: int
    unit_price_cents: int

    def __post_init__(self):
        if type(self.sku) is not str or not self.sku.strip():
            raise ValueError("sku must be a non-empty string")
        if type(self.quantity) is not int or self.quantity <= 0:
            raise ValueError("quantity must be a positive integer")
        if (
            type(self.unit_price_cents) is not int
            or self.unit_price_cents < 0
        ):
            raise ValueError("unit price must be a non-negative integer")

    @property
    def subtotal_cents(self) -> int:
        return self.quantity * self.unit_price_cents
~~~

Two key arithmetic invariants:

\[
\text{quantity}>0,\qquad
\text{unit\_price\_cents}\ge0,
\]

hence:

\[
\text{subtotal\_cents}
=\text{quantity}\cdot\text{unit\_price\_cents}
\ge0.
\]

**Why use `unit_price_cents` instead of floating-point numbers?** In an introductory example, storing prices as integers in minor units (such as cents in a currency with two decimal places) avoids many comparison and rounding errors of binary floats. In real production systems, specify **currency, minor unit, taxes, rounding, and numeric limits**, since not all currencies share the same decimal conventions.

### 5.1. The `int` Type Is Not Enough to Express the Invariant

Python treats `bool` as a subclass of `int`; `isinstance(True,int)` returns `True`. Because the example wants to reject `True` as a quantity, it uses **`type(x) is int`**. That is a contract-specific choice, not a universal requirement for every system.

### 5.2. What `frozen=True` Helps With, and What It Does Not

With `OrderLine` above, after creation, ordinary assignment syntax like `line.quantity = -1` is rejected. This lowers the risk of breaking invariants via direct mutation.

Yet understand the limits:

- `frozen=True` **is not a security mechanism** against code deliberately tampering with Python internals.
- If an object's field holds **a mutable list or dict**, locking only the outer attribute **does not make the inner elements immutable**.
- Existing guarantees rely on data being constructed via the constructor and not bypassed through other mutation paths.

Thus, object immutability is a **design tool**, not a complete substitute for external data-control boundaries.

## 6. Aggregate Invariants: An Order

An order contains multiple lines. For this example, we choose the following rules:

1. An order must have **at least one** line.
2. Each line is a valid `OrderLine`.
3. Each SKU appears **at most once** within the same order.
4. The total amount is **computed from the lines**, rather than storing an independent field that can drift.
5. In-place mutation of existing lines after object creation is disallowed.

~~~python
from dataclasses import dataclass


@dataclass(frozen=True)
class Order:
    lines: tuple[OrderLine, ...]

    def __post_init__(self):
        if type(self.lines) is not tuple or not self.lines:
            raise ValueError("order requires a non-empty tuple of lines")
        if any(type(line) is not OrderLine for line in self.lines):
            raise TypeError("every line must be an OrderLine")
        skus = [line.sku for line in self.lines]
        if len(set(skus)) != len(skus):
            raise ValueError("duplicate SKUs are not allowed")

    @property
    def total_cents(self) -> int:
        return sum(line.subtotal_cents for line in self.lines)


order = Order((
    OrderLine("BOOK-001", 2, 12500),
    OrderLine("PEN-002", 3, 1500),
))
assert order.total_cents == 29500
~~~

**Aggregate invariant:** for every `line` in `order.lines`, quantity is a positive integer, price is non-negative, and SKUs are unique. The total is defined as:

\[
\boxed{\text{total\_cents}
=\sum_{line\in order.lines}
line.quantity\times line.unit\_price\_cents.}
\]

In the example, \(2\times12500+3\times1500=29500\). The invariant does not require the total **to stay constant across different orders**; it requires **each order's** total to equal the sum of that order's current lines.

### 6.1. Why Choose a Tuple?

`tuple` does not support length-mutating operations like `append` or indexed item assignment. Each `OrderLine` in the example also disallows direct attribute assignment under normal syntax. Combining both choices prevents an `Order` from being constructed validly and then having someone mutate `lines` into a list with negative quantities.

When an order needs adjustment, we **create a new state** via a defined business operation rather than arbitrarily mutating individual fields.

## 7. Valid State Transitions: From One Order to a New Order

Safe design examines not only **the current state** but also **state-transformation rules**.

If \(I(s)\) is an invariant, an operation \(F\) preserves the invariant when:

\[
\boxed{
I(s)\land Pre_F(s,x)
\ \Longrightarrow\
I(F(s,x)),
}
\]

assuming \(F(s,x)\) completes successfully with well-defined semantics. A stronger rule also requires data outside the allowed modification scope to **remain unchanged**.

Example updating an SKU's quantity by returning a **new order**:

~~~python
def change_quantity(order: Order, sku: str, new_quantity: int) -> Order:
    if type(order) is not Order:
        raise TypeError("order must be an Order")
    if type(sku) is not str:
        raise TypeError("sku must be a string")
    if type(new_quantity) is not int or new_quantity <= 0:
        raise ValueError("new quantity must be positive")

    found = False
    updated = []
    for line in order.lines:
        if line.sku == sku:
            found = True
            updated.append(
                OrderLine(line.sku, new_quantity, line.unit_price_cents)
            )
        else:
            updated.append(line)
    if not found:
        raise KeyError(sku)
    return Order(tuple(updated))


original = Order((OrderLine("BOOK-001", 2, 12500),))
changed = change_quantity(original, "BOOK-001", 3)
assert original.total_cents == 25000
assert changed.total_cents == 37500
~~~

This operation **does not support quantity 0** because the model chose every line to have a positive quantity. To remove a line, provide a **separate operation** and decide what to do when removing the last line: reject because an empty order is invalid, or revise the specification to allow empty draft orders.

### 7.1. Why Is the Invariant Preserved?

Assume the initial `order` is valid:

1. Unchanged lines keep their invariants because they reference valid `OrderLine` instances.
2. The replaced line has `new_quantity>0`, unchanged price, and unchanged SKU.
3. No SKU is added or duplicated, so uniqueness still holds.
4. Line count is unchanged, so the order remains non-empty.
5. The `Order` constructor re-checks aggregate conditions before returning the result.

Thus, given valid preconditions and a present SKU, **the new order is valid**. The old order is not mutated by this operation. This reasoning holds for the pure object model, excluding database persistence or concurrent updates.

### 7.2. Two Update Strategies

| Strategy | How It Works | Things to Watch |
|---|---|---|
| **Create new version** | Build a new valid state and swap reference | Copying cost; multi-place updates must coordinate |
| **In-place mutation** | Modify fields of an existing object | Requires encapsulation, ownership, and guarding intermediate states |

Neither strategy is always optimal. Large datasets can use immutable structures with structural sharing (*persistent data structures*) to avoid full copies; yet that is a specialized data-structure design, not something you automatically get from plain `tuple` and copying.

## 8. Intermediate States May Be Invalid: Observation Boundaries

A multi-step operation can temporarily violate a relationship while **incomplete**. For example, updating two balances:

~~~text
Before: A = 100, B = 50; sum = 150
Subtract 30 from A: A = 70, B = 50; temporary sum = 120
Add 30 to B: A = 70, B = 80; sum = 150
~~~

If the system invariant is "the total balance across both accounts remains constant through a **fee-free** transfer", the state after subtraction but before addition does not satisfy the formula. Depending on the model, this may be acceptable **inside an atomic operation**, provided **no one observes it as a committed state** and if an error occurs the system has a valid recovery mechanism.

### 8.1. Invariants Must Specify Their Effective Checkpoints

There are two different ways to state them:

- **Invariant after every assignment:** strong, often unnecessary for operations modifying multiple fields.
- **Invariant at method/transaction boundaries:** the object or data must be valid after a successful operation or commit, per the defined contract.

Never claim "using a transaction guarantees every read under any isolation mode always obeys every business rule". Observation and isolation guarantees vary by DBMS, isolation level, and operation structure.

### 8.2. Atomicity and Durability Are Not Synonymous

- **Atomicity:** a group of changes is treated as a single succeed/fail unit per the transaction contract.
- **Consistency:** defined and enforced constraints remain protected at the applicable boundary.
- **Isolation:** what concurrent transactions can observe and how they affect one another.
- **Durability:** committed results persist according to system guarantees.

These are the **ACID** concepts, yet preserving a cross-record invariant still requires **designing appropriate constraints and concurrency mechanisms**, not merely writing the keyword `transaction` in code.

## 9. Inventory: Conserving Quantity Across Two-Warehouse Transfers

Consider a simple model with warehouses A and B holding non-negative integer stock. Operation **transfer stock** from A to B with quantity \(q>0\). Specification:

**Preconditions:**

\[
A\ne B,\qquad q>0,\qquad stock[A]\ge q.
\]

**Postconditions on success:**

\[
\begin{aligned}
stock'[A]&=stock[A]-q,\\
stock'[B]&=stock[B]+q,\\
stock'[K]&=stock[K]\quad(K\notin\{A,B\}).
\end{aligned}
\]

From this follow two invariants:

1. **Stock at each warehouse is non-negative.**
2. **Total stock across warehouses is conserved by transfers**, assuming no loss or external restocking/sales outside the model.

### 9.1. Pure Function Creating a New State

~~~python
def transfer_stock(
    stocks: dict[str, int], source: str, destination: str, quantity: int
) -> dict[str, int]:
    """Transfer q units between two warehouses in a snapshot dict.

    Does not mutate input stocks. Applies only to non-negative integer
    quantities, str warehouse codes, and present source/destination.
    """
    if type(stocks) is not dict:
        raise TypeError("stocks must be a dictionary")
    if any(
        type(code) is not str or type(value) is not int or value < 0
        for code, value in stocks.items()
    ):
        raise ValueError("invalid warehouse data")
    if type(source) is not str or type(destination) is not str:
        raise TypeError("warehouse codes must be strings")
    if source == destination:
        raise ValueError("source and destination must differ")
    if source not in stocks or destination not in stocks:
        raise KeyError("unknown warehouse")
    if type(quantity) is not int or quantity <= 0:
        raise ValueError("quantity must be positive")
    if stocks[source] < quantity:
        raise ValueError("insufficient stock")

    updated = stocks.copy()
    updated[source] -= quantity
    updated[destination] += quantity
    return updated


before = {"A": 5, "B": 7}
after = transfer_stock(before, "A", "B", 3)
assert before == {"A": 5, "B": 7}
assert after == {"A": 2, "B": 10}
assert sum(before.values()) == sum(after.values()) == 12
~~~

This function is easy to analyze because we fixed **an in-memory dictionary snapshot**. If a system has hundreds of processes concurrently modifying both warehouses stored in a DB, calling a pure function and writing back each result **does not automatically create atomicity or isolation**. Transferring stock in a DB requires designing an appropriate transaction.

### 9.2. Do Not Confuse Local Invariants with Global Invariants

The condition `stock[A]>=0` is a **local** invariant of a single warehouse record. The condition:

\[
\sum_{k\in warehouses} stock[k]=\text{a fixed constant total}
\]

is a **global** invariant scoped to operations that **only transfer between warehouses**. It cannot hold once the system supports **receiving new stock, selling items, or write-offs**. In real systems, model inbound/outbound flows or a ledger of stock movements rather than trying to force a constant total inventory across all business operations.

## 10. Why Check-Then-Update Can Fail

Consider a warehouse currently holding **5** items; two concurrent requests both order **4** items.

~~~text
Time            Request A                 Request B
----------      --------------------      --------------------
1               Read stock = 5
2                                         Read stock = 5
3               Check 5 >= 4: pass
4                                         Check 5 >= 4: pass
5               Subtract 4; write result
6                                         Subtract 4; write result
~~~

Depending on how writes happen, we can encounter:

- **Lost update:** both write value 1; the system records two orders yet stock decreased only once.
- **Oversell / negative stock:** both subtractions execute sequentially based on stale check conditions, leaving a result violating the invariant.

Writing `if stock >= quantity` in application code **is insufficient** if reading and updating are not protected as one consistent operation.

### 10.1. Conditional Update in the Database

One approach puts **the condition and the subtraction** into a single conditional update operation:

~~~sql
UPDATE inventory
SET quantity = quantity - :requested
WHERE sku = :sku
  AND quantity >= :requested;
~~~

In the application contract:

- `:requested` must be a **positive** integer, validated before running.
- `sku` must identify a single record by key.
- Treat the update as successful only if affected row count is **1** (per the row-count semantics of the DBMS in use).
- If zero rows were modified, treat it as **SKU does not exist or insufficient stock**, per the defined API rules.

A conditional `UPDATE` is an important tool for avoiding splitting "check" and "write" into two decisions based on stale data. However, if the operation must also **insert an order record, create a reservation, or update another warehouse**, all related updates must be coordinated inside a transaction with appropriate guarantees.

### 10.2. When Relationships Across Multiple Records Must Be Protected

Example transferring \(q\) items from warehouse A to B:

~~~text
BEGIN TRANSACTION
  Check and subtract q from warehouse A (conditionally)
  If insufficient: ROLLBACK
  Add q to warehouse B
  If step two fails: ROLLBACK
COMMIT
~~~

This is a **transaction algorithm description**, not complete SQL for every DBMS. Implementing it accurately requires accounting for **locks, isolation levels, deadlock handling, retry policies, unique keys, operation queues, and error rules** of the specific system.

## 11. Database Constraints: Which Invariants Can Move Down to Storage?

Relational databases provide many constraints to protect data even when multiple applications write concurrently.

~~~sql
CREATE TABLE products (
    sku VARCHAR(64) PRIMARY KEY,
    name VARCHAR(255) NOT NULL,
    unit_price_cents BIGINT NOT NULL
        CHECK (unit_price_cents >= 0)
);

CREATE TABLE inventory (
    sku VARCHAR(64) PRIMARY KEY,
    quantity BIGINT NOT NULL
        CHECK (quantity >= 0),
    FOREIGN KEY (sku) REFERENCES products(sku)
);

CREATE TABLE order_lines (
    order_id BIGINT NOT NULL,
    sku VARCHAR(64) NOT NULL,
    quantity BIGINT NOT NULL
        CHECK (quantity > 0),
    unit_price_cents BIGINT NOT NULL
        CHECK (unit_price_cents >= 0),
    PRIMARY KEY (order_id, sku),
    FOREIGN KEY (sku) REFERENCES products(sku)
);
~~~

Meanings:

- `PRIMARY KEY` prevents two records from sharing the same key per DBMS semantics.
- `NOT NULL` rejects null values on required fields.
- `CHECK` protects value conditions on a single row.
- `FOREIGN KEY` protects referential relationships between records.
- Composite key `(order_id, sku)` enforces at most one occurrence of each SKU per order, under the chosen model.

**Example scope:** this DDL only illustrates selected rules; it omits creating an `orders` table or `order_id` foreign key, and does not define taxes, currencies, or full business constraints. In production, add the remaining schema and appropriate migration mechanisms.

### 11.1. Two Easy-to-Miss SQL Details

**First, `CHECK` does not always replace `NOT NULL`.** Under SQL three-valued logic, a check expression evaluating to **UNKNOWN** due to `NULL` is generally not treated as failing `CHECK`. Therefore, a quantity column needs both `NOT NULL` **and** `CHECK (quantity >= 0)` if both NULL and negative numbers must be rejected.

**Second, a constraint only enforces what it states.** `FOREIGN KEY (sku)` proves the referenced product exists per database semantics; it does not prove the product is active for sale, stock is sufficient, the customer is authorized to buy, or the total amount is valid.

### 11.2. Cross-Row Rules Are Harder Than Per-Row Constraints

The constraint:

\[
\text{order.total}=\sum_{\text{lines of order}}\text{line.subtotal}
\]

involves **multiple rows**. It generally cannot be protected fully by a simple per-row `CHECK`. Options include:

- **Do not store a separate total**, computing it from lines when needed.
- **Use transaction logic** to update total and lines together.
- **Use triggers or DBMS mechanisms** appropriately, with concurrency control and careful testing.
- **Store the finalized total as historical data** and forbid editing lines after finalization, or record adjustment entries rather than mutating the past.

The choice depends on query requirements, historical immutability, and DBMS characteristics. There is no single solution for every data model.

## 12. Shared Data, Aliasing, and Ownership

An object can be referenced in multiple places. If one component mutates it, another component can observe state that no longer satisfies prior assumptions.

~~~python
original = {"sku": "BOOK-001", "quantity": 5}
alias = original
alias["quantity"] = -3

assert original["quantity"] == -3
~~~

`alias` does not make a copy; it is just **another name for the same dict**. If a service hands a partner a direct reference to an internal structure, the partner can modify data without passing through invariant-checking operations.

### 12.1. Shallow Copy Does Not Equal Full Independence

~~~python
order_data = {"lines": [{"sku": "BOOK-001", "quantity": 2}]}
copy_data = order_data.copy()
copy_data["lines"][0]["quantity"] = -1

assert order_data["lines"][0]["quantity"] == -1
~~~

`dict.copy()` creates a new outer dict yet **keeps references to the old `lines` list**. To completely isolate mutable elements, design a deep copy, immutable objects, or clear ownership rules. Deep copy must also be evaluated for cost and semantics on connection/resource objects.

### 12.2. Encapsulate Operations Instead of Exposing Arbitrary Mutation

A well-designed API can expose:

~~~text
increase_quantity(sku, delta)
reserve_stock(sku, requested)
release_reservation(reservation_id)
~~~

instead of letting every caller write directly:

~~~text
inventory[sku].quantity = some_value
~~~

Business-named operations check **preconditions**, update **the exact intended scope**, and provide **post-guarantees**. Yet if an uncontrolled direct database write path still exists, invariants can be broken through that path; access permissions and data-protection mechanisms must be consistent.

## 13. Lifecycle Invariants: Order State Machine

Many conditions depend not only on current values, but also on **state-transition history**.

Example order rules:

~~~text
DRAFT ───────→ PLACED ───────→ PAID ───────→ FULFILLED
  │               │              │
  └─→ CANCELLED ←─┘              └─→ REFUND_PENDING
                                     │
                                     └─→ REFUNDED
~~~

This is an **illustrative design**, not a standard flow for every e-commerce system.

We can state invariants or transition rules:

- An order in state `PAID` must have proof of successful payment from the integrated payment system.
- A `FULFILLED` order must not revert to `DRAFT` via an arbitrary status update.
- A refund transaction must have a **valid identifier and amount**, avoiding multiple refunds for the same request.

### 13.1. State Invariants Differ from Transition Rules

"An order in state `PAID` has a payment transaction ID" is a **constraint on the current state**.

"Never transition directly from `FULFILLED` to `DRAFT`" is a **constraint on a before-after state pair**. It cannot be proven from a final state record alone without knowing the prior state or transition history.

If rules must depend on history, an **event log, transaction records, or a transition-controlled state machine** may be required.

### 13.2. Historical Invariants and Temporal Data

A finalized order may need to preserve **unit prices at purchase time**, even when catalog prices change later. Querying only the current price from the products table can cause historical totals to change over time.

Models typically store a **unit-price snapshot on the order line**, along with currency and tax rules in effect at finalization. The responsibility for the invariant "historical invoices do not silently change" sits in the domain model and update paths, not merely in summing line totals.

## 14. Invariants and Concurrency: When Is Isolation Required?

In sequential programs, we can prove:

\[
I(S_t)\land Pre\Longrightarrow I(S_{t+1}).
\]

In multi-threaded or multi-process systems, an operation can be **interleaved** with another. If two operations both read the same stale state and update independently, proving "each operation is correct when run alone" does not prove valid outcomes under all interleavings.

### 14.1. Write Skew Bug

Suppose a system rule requires **at least one staff member on duty at all times**. Two staff members A and B are both on duty. Two transactions:

1. Transaction 1 checks B is on duty, so it lets A go off duty.
2. Transaction 2 checks A is on duty, so it lets B go off duty.
3. Each transaction updates **a different record**.

If isolation permits both transactions to commit from stale snapshots, the result can be **nobody on duty**, violating the global invariant. Each individual record remains valid on its own.

Thus, row-level `CHECK (on_duty IN (...))` cannot protect "at least one person on duty". A concurrency mechanism or data/transaction organization that guarantees the global relation in practice is needed—such as an appropriate isolation level, coordinated locking, or turning the problem into a conditional update on a shared-ownership record.

### 14.2. Invariants Requiring a "Consistency Window"

Record A being valid at \(t_1\) and record B being valid at \(t_2\) **do not prove** the relationship between A and B holds at a common point in time. Checking cross-table constraints requires a snapshot or transaction with **consistency semantics** strong enough for that invariant.

Never promise "reading inside a transaction guarantees seeing every table match" without checking the isolation level and read/write mechanisms of the DBMS in use.

## 15. Local Invariants and Eventual Consistency in Distributed Systems

When data spans multiple services or databases, a single atomic transaction covering everything is not always available.

Example:

~~~text
Order Service ── emit event ──→ Inventory Service
       │                              │
   create order                 reserve stock
       │                              │
       └──────── state converges gradually ───────┘
~~~

One service may have saved an order while the inventory service **has not yet processed the event**. If product requirements allow **eventual consistency**, the contract must specify states like `PENDING_RESERVATION`, `RESERVED`, `REJECTED`, and failure-handling behavior.

### 15.1. Do Not Pretend to Have Instant Invariants When Only Eventual Consistency Is Promised

A constraint:

> "Every order in state `CONFIRMED` has successfully reserved stock"

can be protected by **transitioning to `CONFIRMED` only after receiving proof of reservation**. Before that, the order remains in a pending state. Modeling states this way keeps the invariant **locally meaningful** even when services finish at different times.

If a system only promises a reconciliation job will fix discrepancies later, do not claim "cross-service data always matches at every instant".

### 15.2. Retries and Deduplication

Network events can be redelivered; a stock-reservation action processed twice can subtract stock twice. An **idempotency** contract is needed—for instance, each `reservation_id` is applied at most once at the inventory-owning service.

Yet attaching an ID to a message **is not enough** if the service does not store and check that ID atomically alongside the inventory update. Deduplication protection must be designed at **the component authorized to mutate state**.

### 15.3. Compensation Is Not Turning Back Time

In the *saga* pattern, a failed step can trigger a **compensating action**: such as canceling an order or releasing a reservation. A compensation is a **new business operation** and can itself fail, be retried, or require concurrency control. Do not treat it as identical to an instant ACID rollback across independent databases.

## 16. Testing Invariants: From Boundary Cases to Property-Based Testing

An invariant can be verified after **every public operation** on an object in a test environment.

### 16.1. Systematic Test Cases

For `OrderLine`:

| Case | Input | Expectation |
|---|---|---|
| Valid | `("A", 2, 100)` | Succeeds, subtotal = 200 |
| Zero quantity | `("A", 0, 100)` | Rejected |
| Negative quantity | `("A", -1, 100)` | Rejected |
| Negative price | `("A", 2, -100)` | Rejected |
| Empty SKU | `("", 2, 100)` | Rejected |
| Wrong type | `("A", True, 100)` | Rejected per strict contract |

For `Order`:

- Empty tuple is rejected.
- Two lines with the same SKU are rejected.
- Total equals sum of subtotals.
- After `change_quantity`, old object is unchanged, new object is valid.

### 16.2. Python Test Example

~~~python
def test_order_invariants():
    line = OrderLine("A", 2, 100)
    assert line.subtotal_cents == 200

    order = Order((line, OrderLine("B", 1, 50)))
    assert order.total_cents == 250

    changed = change_quantity(order, "A", 3)
    assert changed.total_cents == 350
    assert order.total_cents == 250

    try:
        OrderLine("A", 0, 100)
    except ValueError:
        pass
    else:
        raise AssertionError("zero quantity should be rejected")

    try:
        Order((OrderLine("A", 1, 100), OrderLine("A", 2, 100)))
    except ValueError:
        pass
    else:
        raise AssertionError("duplicate SKU should be rejected")
~~~

This is **illustrative code** intended alongside the classes and functions above, not test output run during lesson authoring.

### 16.3. Property-Based Testing

Instead of checking only a few concrete values, we can state properties for all valid inputs:

> For every `stocks` state with non-negative quantities, every pair of distinct existing warehouses, and every `q` satisfying \(0<q\le stocks[source]\), after `transfer_stock`, all quantities remain non-negative, the sum is unchanged, and the input state is not mutated.

A testing framework can generate many `stocks`, `source`, `destination`, and `q` values and verify these properties. Automatically generated cases provide **broader empirical evidence** than manual examples, yet are still not mathematical proofs over **every** possible state.

### 16.4. Concurrency Testing

To verify inventory invariants, test execution schedules with multiple concurrent reserve or transfer requests. These tests should check:

- Does negative stock or overselling occur?
- Are updates lost?
- Is a retried request applied twice?
- If an intermediate step fails, does the transaction roll back properly?
- When reading across transactions, do users observe valid states per contract?

Ordinary testing struggles to cover **every interleaving**. For strict requirements, combine concurrency design analysis, DB constraints, and appropriate verification methods.

## 17. Data Migration and Contract Evolution Over Time

Invariants do not stay static forever: products change requirements. For example, from "an order cannot have duplicate SKUs" to "allow multiple lines with the same SKU for different delivery batches".

When changing a rule:

1. Identify **the old invariant** and **the new invariant**.
2. Check whether existing data satisfies the new invariant.
3. Design transformations/migrations when needed.
4. Update APIs, validation, domain layer, DB constraints, and update operations.
5. Consider deployment order when old and new versions run concurrently.
6. Check whether old read/write paths could produce data violating the new rule.

### 17.1. Tightening and Widening Domains

If a new rule is **stricter**, legacy data may become invalid. For example, adding `NOT NULL` to a previously nullable column requires handling existing records before applying the constraint.

If a new rule is **wider**, older service versions may not know how to handle new values. For instance, an order-status API adds `PARTIALLY_REFUNDED` while old clients only recognize `PAID` and `REFUNDED`; a compatibility and unknown-value strategy is needed.

### 17.2. Historical Data May Need to Remain Unchanged

A product price change today must not automatically alter prices on an invoice issued yesterday if the contract treats invoices as historical records. Therefore, distinguish **current reference data** from **values finalized at transaction time**.

## 18. Invariants, Security, and Reliability

Data that is "valid" in shape does not mean "authorized for use". A request with `quantity=3`, an existing `sku`, and well-formed JSON can still come from someone **not authorized** to place an order.

### 18.1. Distinguishing Validity and Authorization

- **Validation:** does data satisfy types, domains, and rules?
- **Authentication:** who is the caller according to the authentication mechanism?
- **Authorization:** is the caller permitted to perform the operation on the specific resource?

A system must make all three explicit. Never use data invariants as an excuse to skip access-control checks, or vice versa.

### 18.2. Do Not Use Untrusted Data to "Prove" Validity

For example, a client sends:

~~~json
{
  "order_id": 17,
  "quantity": 4,
  "stock_verified": true
}
~~~

The client's `stock_verified: true` field **does not prove** the warehouse has enough stock when the server reserves it. The inventory-owning component must check against its protected state. Similarly, a client-supplied total should not be trusted as final if the server must apply authoritative price tables, taxes, and discount policies.

### 18.3. Hardware Failures and Data Corruption

A proof that an update **preserves invariants in program logic** rests on the assumption that the runtime and storage behave according to the model. In real operations, also consider backups, integrity checks, recovery, error monitoring, and access management. No application invariant by itself keeps data safe against every hardware fault or malicious actor.

## 19. Cost of Maintaining Invariants and Design Trade-Offs

Protecting invariants carries computational and operational costs:

| Protection Approach | Potential Cost / Trade-Off | Benefit |
|---|---|---|
| Validation at object creation | Increases construction and error-handling overhead | Prevents bad states from existing from the constructor onward |
| Disallowing direct mutation | May require creating new versions | Reduces uncontrolled update paths |
| Computing totals on read | Must traverse lines | Avoids stale redundant stored totals |
| Storing controlled totals | Must update consistently on write | Faster total queries in some cases |
| DB constraints | Increases checking and index maintenance overhead | Blocks many invalid write paths |
| Transactions / locks | Can increase waiting and contention | Protects multi-step or competing updates |
| Snapshots or copies | Memory and copying overhead | Isolates state during processing |

Never remove critical checks merely because they have a cost. Instead:

1. Identify **which invariants are truly mandatory**.
2. Choose **the smallest control boundary sufficient to guarantee** them.
3. Reduce redundant data or design types that make invalid states **hard to represent**.
4. Measure costs on realistic data volumes and concurrency levels.
5. When optimizing, verify the optimization does not open new paths to break invariants.

## 20. Common Misconceptions

| Misconception | Why It Is Wrong | Fix |
|---|---|---|
| "Right type means valid data." | Negative numbers are still `int`s | Add domain and relational constraints |
| "Invariant means value never changes." | Values can change while the relation stays true | State logical conditions rather than freezing variables |
| "Checking in the UI is enough." | APIs, batch jobs, and direct SQL can still write | Validate at ownership and storage boundaries |
| "`frozen=True` makes everything immutable." | Nested fields can still be mutated | Use immutable child data and proper encapsulation |
| "Copying a dict gives complete independence." | Shallow copy shares nested objects | Analyze aliasing and copying depth |
| "Adding `CHECK >= 0` automatically blocks NULL." | `CHECK` with UNKNOWN may not fail | Combine with `NOT NULL` when needed |
| "A transaction always solves all concurrency issues." | Isolation level and write paths dictate guarantees | Design concrete constraints and isolation mechanisms |
| "Two individually correct transactions stay correct concurrently." | Lost updates and write skew can happen | Analyze interleavings and atomicity |
| "Distributed transactions act like a single UPDATE." | Multiple services have independent failures and timing | Use pending states, idempotency, and contractual compensation |
| "Data with `verified=true` is already verified." | The field could be forged by the client | Verify at the authoritative component |
| "Storing `total` is always accurate and fast." | `total` can drift when a line changes | Derive from source or update transactionally |
| "Valid today means valid for all versions." | Schemas and rules can change | Plan migrations, versioning, and compatibility tests |

## 21. Process for Designing and Protecting Invariants

When creating a new data structure or feature, follow this sequence:

**Step 1 — Identify the source of truth.** Is the data owned by an object, a DB table, or a service? How many write paths exist?

**Step 2 — Define the valid state set.** Write single-field, cross-field, uniqueness, referential, and lifecycle conditions.

**Step 3 — Specify checkpoints where it must hold.** Does the invariant hold after constructor, after public methods, after commit, or even during intermediate states?

**Step 4 — List permitted operations.** Create, update, delete, transfer, reserve, refund, etc. What pre/postconditions does each operation have?

**Step 5 — Verify preservation.** For every operation \(F\), check whether \(I(s)\land Pre_F\Rightarrow I(F(s))\) holds; which parts are allowed to change?

**Step 6 — Protect concurrent paths.** Consider transactions, locks, conditional updates, version checks, and sufficient isolation for cross-record invariants.

**Step 7 — Define failure paths.** If something fails halfway, does data roll back, stay valid, or enter a pending state with recovery?

**Step 8 — Push constraints to appropriate layers.** Constructors for objects; APIs for untrusted data; DB for storage constraints; state machines for lifecycles.

**Step 9 — Test.** Empty cases, boundary values, wrong types, negative numbers, duplicates, concurrency, retries, and migrations.

**Step 10 — Monitor and refine.** Set up alerts on violations, reconciliation jobs, and appropriate recovery paths; update contracts when business rules change.

## 22. Practice Exercises

**Exercise 1 — Right type, wrong domain.** An `int` field `quantity` receives `−2`. Does it satisfy `quantity>=0`? Is the `int` type sufficient?

**Exercise 2 — Writing invariants.** A room booking has `start_date`, `end_date`, `guest_count`. State two invariant conditions and one condition that may require checking current room state.

**Exercise 3 — Order total.** Given two lines `(quantity=2, price=12500)` and `(quantity=3, price=1500)`, calculate the total. If the first line's quantity is changed to 3 without updating a pre-stored total field, what breaks?

**Exercise 4 — Valid at creation, broken later.** Why can an object checked by its constructor still become invalid if a nested list is shared externally?

**Exercise 5 — Valid state update.** State the preconditions and postconditions of `transfer_stock({"A":5,"B":7},"A","B",3)`. Does total stock change?

**Exercise 6 — Race condition.** Two requests both read stock 5, each wanting to order 4. Why is `if stock >= 4` before `UPDATE` insufficient? Propose a safer update approach.

**Exercise 7 — SQL `NULL`.** Why might `CHECK (quantity >= 0)` fail to block a `NULL` value? What constraint should be added?

**Exercise 8 — Foreign keys.** An `order.customer_id` references an existing customer. Does that prove the customer is permitted to buy a restricted product? Why or why not?

**Exercise 9 — Historical data.** Why should a finalized invoice store the unit price at purchase time rather than merely referencing the current selling price?

**Exercise 10 — Write skew.** Two doctors are both on duty and the rule requires at least one doctor on duty. Two concurrent transactions each put one doctor off duty. Which invariant can be broken?

**Exercise 11 — Order statuses.** Distinguish the two requirements: "a `PAID` order has a payment code" and "a `FULFILLED` order must not transition back to `DRAFT`".

**Exercise 12 — Distributed systems.** An order is saved successfully, yet the inventory service has not received the reservation event. What order state should be used if the contract requires confirming only after reservation succeeds?

**Exercise 13 — Property-based testing.** For in-memory stock transfers, state at least three properties that can be automatically checked across many valid inputs.

**Exercise 14 — Schema changes.** Previously a DB allowed `phone=NULL`, and the new version mandates `phone NOT NULL`. What must be reviewed before rolling out the new constraint?

**Exercise 15 — Trusting client data.** An API receives `stock_verified=true` from a mobile app. Should this be treated as sufficient proof of available stock? Who is responsible for checking?

**Exercise 16 — Choosing the source of truth.** Why can computing `total` from order lines on each read be safer than storing two values that can be updated independently? What cost is paid in return?

### Suggested Answers

1. **No:** −2 violates `quantity>=0` despite being an `int`. Data type and domain invariant are two separate conditions.
2. Example: `start_date < end_date` and `guest_count > 0` if the contract uses non-empty stays. State-dependent condition: the room is free during the requested dates and the guest is permitted to book, which must be checked/updated safely under concurrent requests.
3. Total is \(2\times12500+3\times1500=\mathbf{29500}\). If the first line's quantity increases to 3, the true total must be \(3\times12500+3\times1500=\mathbf{42000}\); the stale total field 29500 no longer equals the sum of line details.
4. If inner elements are mutable and external code holds a reference to them, data can be modified without passing through constructor validation; **outer** immutability does not lock nested objects.
5. Preconditions: both warehouses exist and differ, transfer quantity is a positive integer, and A has at least 3. Postconditions: A becomes **2**, B becomes **10**, other warehouses are unchanged. The total remains **12**.
6. Both requests can see the stale stock and both be allowed, causing lost updates or overselling. Use a **conditional `UPDATE` and check affected row count** inside an appropriate transaction, along with mechanisms protecting related order records.
7. In SQL, `NULL >= 0` can evaluate to **UNKNOWN**, and `CHECK` does not necessarily reject UNKNOWN. Add **`NOT NULL`**.
8. **No.** A foreign key primarily ensures the referenced record exists; it does not check purchasing permissions by role, age, region, or business rules.
9. Current product prices can change; an invoice must record **facts at transaction time**. Storing a snapshot of unit price, currency, and calculation rules keeps historical results from changing silently.
10. The invariant **at least one doctor on duty** can be broken if both transactions commit based on stale snapshots.
11. The first requirement is a **state invariant**: checking data of a single state. The second is a **state-transition rule**: relating prior and subsequent states.
12. Use a pending state like **`PENDING_RESERVATION`**; transition to `CONFIRMED` only after receiving reservation confirmation per contract.
13. Examples: every quantity is **non-negative**, **total stock is unchanged**, **the input dictionary is unmutated**, warehouses other than source/destination stay unchanged, source decreases by exact `q` and destination increases by exact `q`.
14. Locate/handle records currently `NULL`, decide rules for populating missing phone numbers, verify whether old APIs/clients send missing data, and design compatible migrations and rollout ordering.
15. **No.** The client does not own warehouse state, and client data may be forged or stale. **The inventory-owning service/DB** must validate and update against protected state.
16. Computing from lines creates **a single source of truth**, preventing a separately stored `total` from drifting. In return, each total query may have to scan lines or run an aggregation.

## 23. Self-Check Checklist

- [ ] I can define the valid state set using a condition \(I(s)\).
- [ ] I distinguish **types**, **validation**, **preconditions**, **invariants**, and **postconditions**.
- [ ] I can identify single-field, cross-field, cross-record, and lifecycle invariants.
- [ ] I state explicitly **at which boundaries invariants must hold**: after constructor, after operation, or after commit.
- [ ] I know which **write paths** can modify data and who owns those paths.
- [ ] I design operations that keep state valid, rather than allowing arbitrary field edits everywhere.
- [ ] I understand object immutability and shallow copies do not eliminate all aliasing risks.
- [ ] I recognize derived data that can drift from the source of truth.
- [ ] I know how to apply `NOT NULL`, `CHECK`, unique keys, and foreign keys within their proper scope.
- [ ] I understand why separated check-then-update easily causes race conditions.
- [ ] I consider atomicity, isolation, and observation boundaries for multi-step operations.
- [ ] I distinguish local invariants from global constraints in distributed systems.
- [ ] I specify retry behavior, idempotency, pending states, and compensation when needed.
- [ ] I can write property-based tests verifying invariant preservation across operations.
- [ ] I account for legacy data, migrations, access permissions, and recovery when invariants evolve.

**Key takeaway:** data invariants define **which states the system is permitted to consider valid**. Input validation is only the first step; the more important responsibility is designing **every update path** so that published or committed states still satisfy invariants, even under errors, shared references, or concurrent operations. That is the bridge between data models and the correctness of algorithms, programs, databases, and distributed systems.
