# Intention Locks and Coordinating Multiple Lock Granularities

In a database, a transaction may need to lock an entire table, a data page, or just a single row. Coarse-grained locks are simple to manage but reduce concurrency. Fine-grained locks allow more transactions to work in parallel, but the DBMS must track many locks and still protect transactions requesting locks at coarser levels.

**Intention locks** solve this coordination problem. They record that a transaction intends to acquire locks on descendant nodes of a node in the data hierarchy. Thanks to that signal, the DBMS can check for conflicts right at the parent level without scanning all rows underneath.

## 1. Why Are Intention Locks Needed?

Imagine data organized in a hierarchical tree:

```text
Database
└── Table: Orders
    ├── Page 1
    │   ├── Row 1
    │   └── Row 2
    └── Page 2
        ├── Row 3
        └── Row 4
```

One transaction might lock the entire `Orders` table, while another transaction locks only `Row 3`. If the DBMS only recorded locks on the exact requested object, it might fail to notice that a table lock conflicts with a row lock inside the table.

For example:

- Transaction T1 wants to read the entire `Orders` table and requests a shared lock (`S`) on the table.
- Transaction T2 wants to update only `Row 3` and requests an exclusive lock (`X`) on the row.

These two requests must conflict: while T1 is reading the entire table under a table-level shared lock, T2 cannot silently modify a row inside it. But if T2 only places `X` on the row without leaving a signal on the table, the lock manager cannot easily detect the conflict with a table-level lock.

With intention locks, T2 must place `IX` (Intention Exclusive) on the parent nodes before placing `X` on the row. When T1 requests `S` on the table, the DBMS sees that `S` conflicts with the existing `IX` and forces T1 to wait. There is no need to scan every row to find exclusive locks.

Intention locks therefore serve two roles:

1. Signaling the type of lock a transaction intends to acquire at lower levels.
2. Enabling higher-level locks to detect conflicts with lower-level locking activity via the compatibility matrix at the parent node.

## 2. Lock Levels in a Hierarchy

A DBMS can organize lockable objects across multiple levels, such as:

| Level | Example Object | Protected Scope |
|---|---|---|
| Database | Sales database | The entire database or a major branch underneath |
| Table | `Orders` table | The table and data objects belonging to the table |
| Page | A page containing a group of rows | Rows residing on the page |
| Row | A specific `Order` row | A single data row |

This is a common illustrative model. An actual DBMS may include additional levels such as partitions, extents, or other storage structures; the exact organization and naming depend on the product.

Locks at the table level are called coarse-grained locks, whereas locks at the row level are fine-grained locks. Coarse-grained locks reduce the number of lock entries to manage, but generally restrict more transactions. Fine-grained locks increase concurrency, but increase lock count, lookup cost, memory usage, and conflict-checking overhead.

In the multiple-granularity locking model, each object is a node in a tree. To lock a child node, a transaction must declare the appropriate intention along the path from the root to that node. As a result, a lock request at a parent node can be checked without inspecting all descendants.

## 3. The Five Core Lock Modes

In addition to the familiar data locks `S` and `X`, the multiple-granularity locking model uses three intention modes: `IS`, `IX`, and `SIX`.

| Mode | Full Name | Meaning |
|---|---|---|
| `S` | Shared | Direct shared lock on the current node; multiple transactions can read concurrently within the lock scope |
| `X` | Exclusive | Direct exclusive lock on the current node; other transactions cannot acquire conflicting locks on that scope |
| `IS` | Intention Shared | The transaction intends to acquire shared locks on one or more child nodes |
| `IX` | Intention Exclusive | The transaction intends to acquire exclusive locks on one or more child nodes |
| `SIX` | Shared and Intention Exclusive | The transaction holds a shared lock on the current node and intends to acquire exclusive locks on some child nodes |

### 3.1. Shared Lock — `S`

`S` allows a transaction to read the locked object. Multiple transactions can simultaneously hold `S` on an object because read operations do not directly modify data. An `X` request on the same object must wait while `S` remains active.

For example, T1 and T2 both read the `Customers` table using a table-level `S` lock. The two `S` locks are compatible, so both can continue reading. If T3 wants to update the entire table using `X`, that request conflicts with the existing `S` locks.

### 3.2. Exclusive Lock — `X`

`X` allows a transaction to modify an object and excludes conflicting locks from other transactions on the same object. A row being updated is typically protected by a row-level `X` lock.

For example, T1 acquires `X` on the row with `order_id = 42`. T2 cannot simultaneously acquire `S` or `X` on that exact row until the conflict is resolved. T2 can still operate on a different row if the locks at the related levels are compatible.

### 3.3. Intention Shared — `IS`

`IS` signals that a transaction will acquire shared locks at a lower level. `IS` by itself does not mean the transaction has placed shared locks on all rows underneath.

For example, to read a row in a table, a transaction can place `IS` on the database, `IS` on the table and page, and then place `S` directly on the row to be read.

### 3.4. Intention Exclusive — `IX`

`IX` signals that a transaction intends to acquire exclusive locks at one or more lower levels. It does not automatically exclusively lock every row in the table.

For example, to update a row, a transaction places `IX` on the database, table, and page, and then places `X` on the row to be updated. Another transaction can still acquire compatible locks and operate on other rows.

### 3.5. Shared and Intention Exclusive — `SIX`

`SIX` combines two meanings:

- The transaction holds `S` on the current node.
- The transaction intends to acquire `X` on some child nodes.

This mode is useful when a transaction needs to read an entire scope while updating a few small objects inside that scope. For example, T1 needs to scan the entire `Orders` table for calculations, then update a few rows matching a condition. T1 can hold `SIX` on the table and acquire `X` on each row to be modified.

`SIX` does not mean all child rows are already locked with `X`. It records a shared lock on the current node and an intention to acquire exclusive locks at lower levels; the rows being modified still require explicit `X` locks.

## 4. Lock Compatibility Matrix

Two locks are compatible when they can coexist on a node without violating data protection rules. The matrix below is the standard matrix for the multiple-granularity locking model with the five modes `IS`, `IX`, `S`, `SIX`, and `X`.

| Held Lock \ New Lock | `IS` | `IX` | `S` | `SIX` | `X` |
|---|:---:|:---:|:---:|:---:|:---:|
| `IS` | ✓ | ✓ | ✓ | ✓ | ✗ |
| `IX` | ✓ | ✓ | ✗ | ✗ | ✗ |
| `S` | ✓ | ✗ | ✓ | ✗ | ✗ |
| `SIX` | ✓ | ✗ | ✗ | ✗ | ✗ |
| `X` | ✗ | ✗ | ✗ | ✗ | ✗ |

The matrix is symmetric: if `A` is compatible with `B`, then `B` is also compatible with `A`. A ✓ symbol means they can coexist; ✗ means the new request must wait or be handled according to the DBMS locking policy.

Several important pairs are worth understanding clearly:

- `IS` is compatible with `IS`, `IX`, `S`, and `SIX`. A transaction that only intends to read some rows does not necessarily have to block another transaction reading or updating other rows.
- `IX` is compatible with `IX`. Multiple transactions can simultaneously intend to update different rows in a table; actual conflicts are checked next at the row level.
- `S` is incompatible with `IX`. A transaction reading the entire table under an `S` lock must block another transaction declaring an intent to update rows in the table.
- `SIX` is compatible only with `IS` among the listed modes. It allows another transaction to declare read intent at a lower level, while preventing another transaction from acquiring `IX` to update rows within the same scope.
- `X` is incompatible with every other mode. It is the completely exclusive mode on the locked node itself.

The matrix is checked at each locked node. Two transactions holding `IX` on the same table can still update concurrently if they acquire `X` on two different rows and there are no conflicts at lower levels. Conversely, if they both request `X` on the same row, the later request must wait.

## 5. Rules for Acquiring and Releasing Locks in the Tree

Multiple-granularity locking must follow an ordering protocol so that locks at parent levels always accurately reflect activity at child levels.

### 5.1. Acquiring Locks from Root to Leaf

A transaction starts at the root node and walks down toward the node it needs to access. Before locking a child node, the transaction must hold an appropriate intention lock on the parent node.

Typical rules in the multiple-granularity locking protocol:

1. The root node can be locked in one of the modes appropriate for the transaction's operation.
2. To acquire `S` or `IS` on a node, the transaction must hold `IS` or `IX` on the parent node. `SIX` on the parent node also carries an exclusive intention component, so it can satisfy downward descent requirements.
3. To acquire `X`, `IX`, or `SIX` on a node, the transaction must hold `IX` or `SIX` on the parent node.
4. If a parent node is already directly locked with `S` or `X`, that lock already protects the scope underneath under hierarchical semantics; it is usually unnecessary to acquire separate locks on child nodes within the already protected scope.

For example, T1 updates a row in `Orders`:

```text
IX(Database)
  └── IX(Orders)
      └── IX(Page 2)
          └── X(Row 3)
```

Each intention lock along the path informs the lock manager that T1 will acquire an exclusive lock at a lower level. When T1 acquires `X(Row 3)`, it already holds the necessary intention locks on all parent nodes.

To merely read that row, another transaction can follow a corresponding path with `IS`:

```text
IS(Database)
  └── IS(Orders)
      └── IS(Page 2)
          └── S(Row 3)
```

The two lock paths can coexist at the parent nodes because `IX` is compatible with `IS`. However, `X(Row 3)` conflicts with `S(Row 3)`, so the transaction reading row 3 must wait if T1 still holds the exclusive lock.

### 5.2. Releasing Locks from Leaf to Root

When a transaction ends or no longer needs a lock, it must release lower-level locks first and only then release parent-level locks. A parent lock must not be released while child locks within that scope are still held.

For example, if T1 still holds `X(Row 3)` but has already released `IX(Orders)`, another transaction might no longer see the signal that T1 is updating a row inside the table. The bottom-up release rule prevents this inconsistent state.

In multiple-granularity locking combined with two-phase locking (2PL), a transaction does not acquire any new locks after starting the lock-release phase. This preserves the locking properties required for serializability. DBMSs may implement specific details differently, but the parent-child lock coordination principle must still be preserved.

## 6. Examples of Coordinating Multiple Transactions

Suppose the `Orders` table has rows 42, 43, and 44. These rows may reside on the same page.

### Scenario A: Two Transactions Update Two Different Rows

T1 updates row 42, and T2 updates row 43:

```text
T1: IX(Database) -> IX(Orders) -> IX(Page 3) -> X(Row 42)
T2: IX(Database) -> IX(Orders) -> IX(Page 3) -> X(Row 43)
```

At the database, table, and page levels, T1's `IX` is compatible with T2's `IX`. The two `X` locks are on two different rows, so they do not conflict. Both transactions can proceed concurrently.

If T2 also requests `X(Row 42)`, the two exclusive locks on the same row will conflict and one transaction must wait for the other to release the lock.

### Scenario B: One Transaction Reads the Entire Table, Another Updates a Row

T1 wants to read the entire `Orders` table:

```text
T1: IS(Database) -> S(Orders)
```

T2 wants to update row 42:

```text
T2: IX(Database) -> IX(Orders) -> IX(Page 3) -> X(Row 42)
```

T1 holds `S(Orders)`, while T2 needs `IX(Orders)`. These two modes are incompatible. Therefore, T2 must wait before descending to lower levels to acquire the row lock. T1 can read the table while the data is not being concurrently modified by T2.

### Scenario C: One Transaction Reads the Entire Table and Updates Some Rows

T1 needs to read the `Orders` table and then update rows 42 and 44. T1 can use `SIX` on the table:

```text
T1: IX(Database)
    -> SIX(Orders)
    -> IX(Page 3)
    -> X(Row 42)
    -> X(Row 44)
```

`SIX(Orders)` indicates that T1 holds a shared lock at the table level and intends to acquire exclusive locks at lower levels. T1 acquires separate `X` locks on each row to be modified.

Another transaction T2 that only reads row 43 can use `IS(Orders)` and then acquire `S(Row 43)`, because `SIX` is compatible with `IS`. T2 still has to check locks at row 43. If T2 wants to update row 43, it needs `IX(Orders)`, which conflicts with `SIX(Orders)` and therefore must wait.

## 7. Intention Locks and Lock Escalation

When a transaction acquires locks on very many rows, the cost of tracking individual locks can become large. The DBMS may perform **lock escalation**: replacing many fine-grained locks with a single coarser-grained lock covering an equivalent scope.

For example, a transaction reading very many rows may be converted from many row-level `S` locks to a single table-level `S` lock. A transaction updating many rows may be converted to a broader exclusive lock, depending on DBMS policy and the set of locks held.

Lock escalation is beneficial when it reduces the number of lock entries and management overhead. However, a coarse-grained lock can force many other transactions to wait, even when they only need to access different rows. Thus, lock escalation is a trade-off between lock management cost and concurrency.

Intention locks and lock escalation are related, but they are two distinct mechanisms:

| Mechanism | Purpose | What Changes |
|---|---|---|
| Intention locks (`IS`, `IX`) | Announce intent to lock at lower levels to coordinate with higher-level locks | Adds signals on parent nodes; fine-grained data locks remain on child nodes |
| Lock escalation | Reduce the number of small locks a transaction is holding | Replaces many fine-grained locks with a single coarser-grained lock |

`SIX` is also not lock escalation in the general sense. It is a specific lock mode used when a transaction needs a shared lock on the current node and exclusive locks on some child nodes.

## 8. Benefits and Costs of Multiple-Granularity Locking

Multiple-granularity locking allows a DBMS to balance lock granularity and concurrency:

- **Higher concurrency:** transactions can lock different rows in the same table if intention locks at parent levels are compatible.
- **Multi-scope lock coordination:** table-lock requests can detect row-locking activity via `IS` or `IX` at the table level.
- **Reduced checking overhead:** the lock manager can check compatibility at nodes along the path instead of traversing all child objects.
- **Support for choosing appropriate granularity:** full-table read transactions can use table locks; small-update transactions can use row locks.
- **Increased management complexity:** the DBMS must maintain locks across multiple levels, enforce acquisition/release ordering, and handle lock mode conversions.
- **Possible concurrency loss when locks are too coarse:** a table-level lock can cause many independent transactions on different rows to wait.

Intention locks do not eliminate deadlocks on their own. Two transactions can still wait on each other if they acquire multiple locks in inconsistent orders. The DBMS still needs deadlock detection, timeouts, or lock-wait handling policies. Standardizing object access order at the application level can reduce deadlock risk.

Furthermore, multiple-granularity locking solves lock coordination across nodes in a data tree. It does not replace every mechanism for protecting predicate-based queries. For example, preventing new records from appearing within a value range (phantoms) also depends on the transaction isolation level and range-locking or predicate-locking mechanisms supported by the DBMS.

## 9. Common Misconceptions

**`IS` means all rows underneath are already shared-locked.** Incorrect. `IS` only signals an intent to acquire shared locks at a lower level. The transaction must still acquire `S` on the specific objects it needs to protect.

**`IX` means the entire table is already exclusively locked.** Incorrect. `IX` indicates the transaction intends to acquire exclusive locks on one or more child nodes. Other transactions can still hold compatible `IX` locks on the same table and update different rows.

**A row lock can be acquired without intention locks on parent nodes.** This violates the multiple-granularity locking protocol. Intention locks enable requests at the table or higher levels to recognize locking activity happening underneath.

**`SIX` is the same as `S` or `IX`.** `SIX` combines a shared lock on the current node with an exclusive intention lock on child nodes. It suits transactions that need to read a broad scope and update part of that scope.

**Intention locks prevent all deadlocks.** Incorrect. Intention locks help check compatibility across levels; deadlocks can still happen when multiple transactions wait on each other's resources.

## 10. How to Read a Lock Chain

When inspecting lock logs or analyzing a transaction, read from the root down to the data node:

1. Identify the root object and intermediate levels the transaction traverses.
2. Check whether each parent node holds `IS`, `IX`, or `SIX` matching the lock on the child node.
3. Identify which level holds the direct data lock (`S` or `X`) and which object it protects.
4. Compare against locks of other transactions using the compatibility matrix at each node with overlapping scope.
5. Check the release order: child nodes must be released before parent nodes.
6. If many small locks are replaced by a large lock, check whether the DBMS performed lock escalation.

For example, the following chain shows that a transaction intends to update a specific row:

```text
IX(Database) -> IX(Orders) -> IX(Page 3) -> X(Row 42)
```

Reading this chain level by level reveals that T1 does not exclusively lock the entire database or the entire table. T1 only declares update intent at the parent levels and acquires a direct exclusive lock on `Row 42`. Because of this, other transactions can still work on other rows if their lock paths and row locks are compatible.

When analyzing the behavior of a specific DBMS, also check the product documentation for lock mode names, supported lock levels, escalation policies, and isolation levels. The `IS`/`IX`/`S`/`SIX`/`X` model provides the foundation for understanding multi-level coordination, while implementation details may differ across database management systems.
