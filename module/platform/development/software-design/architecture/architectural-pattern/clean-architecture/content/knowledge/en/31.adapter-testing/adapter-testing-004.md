# Testing Transactions, Optimistic Locking, and Data Constraint Errors

A use case that updates an order often needs to persist multiple changes together: updating the order status, writing history, and appending an event to an outbox. If one operation fails mid-way, the database must roll back the entire transaction. When two requests edit the same order concurrently, the system must also detect any request writing based on an outdated version. Finally, constraints such as unique, foreign key, and check constraints must be handled properly by the adapter instead of letting raw SQL errors leak into the application.

In **Clean Architecture**, the use case defines the output ports and transaction boundaries required by the business logic. The persistence adapter implements these ports with a specific database. Integration tests verify the adapter against a real database to confirm that transactions, locking, constraints, and mappings match the database engine's semantics. Unit tests can verify application policies, but they cannot prove that PostgreSQL actually rolls back, locks rows, or returns the expected SQLSTATE.

This lesson belongs to the **Adapter Testing** chapter of the Clean Architecture module: separating business policy from UI, databases, and frameworks according to the Dependency Rule.

After this lesson, you will be able to:

- Define transaction boundaries via Unit of Work/output ports.
- Test atomicity by forcing an operation mid-transaction to fail.
- Test optimistic locking with two updates using the same expected version.
- Distinguish concurrency conflicts from unique, foreign key, and check constraint errors.
- Map database errors into typed errors understood by the application.
- Use a real database or disposable containers for integration tests.
- Keep tests independent of execution order, leftover data, and unnecessary implementation details.

## 1. What needs to be verified in a persistence adapter?

| Behavior | Question to answer | Appropriate test type |
| --- | --- | --- |
| Transaction atomicity | If writing to the outbox fails after saving the order, does the order roll back? | Integration test with a real database. |
| Commit | When all operations succeed, do both the order and outbox exist together? | Integration test. |
| Optimistic locking | Can two writers using the same version both succeed? | Integration/concurrency test. |
| Unique constraint | Are two requests creating the same business key blocked? | Integration test. |
| Foreign key/check/not-null | Does the database reject violating data? | Integration test. |
| Error translation | Does the adapter map SQLSTATE/constraint names to typed errors? | Mapper unit test and integration test confirming real errors. |
| Business decision | Upon receiving a conflict, does the use case ask the caller to reload or retry properly? | Application unit test. |

Do not use a mock database to prove transactions or locking. A mock can return "rollback succeeded" or "version conflict" according to a scripted scenario, but it does not test whether the engine actually enforces it.

## 2. Designing transaction boundaries via Unit of Work

The application owns the contract. It knows that saving the order and appending to the outbox must occur in a single atomic operation; it does not know whether the transaction is executed via a PostgreSQL connection, an ORM session, or a different database.

~~~ts
// application/orders/place-order-contract.ts
export type PlaceOrderInput = Readonly<{
  orderId: string;
  tenantId: string;
  customerId: string;
  externalRef: string;
  totalMinorUnits: bigint;
  currency: string;
}>;

export interface PlaceOrderTransaction {
  readonly orders: {
    save(order: PlaceOrderInput): Promise<void>;
  };
  readonly outbox: {
    append(event: {
      eventId: string;
      eventType: string;
      aggregateId: string;
      payload: unknown;
    }): Promise<void>;
  };
}

export interface PlaceOrderUnitOfWork {
  run<T>(
    work: (tx: PlaceOrderTransaction) => Promise<T>,
  ): Promise<T>;
}
~~~

The use case coordinates ports inside a single transaction:

~~~ts
// application/orders/place-order.ts
import type {
  PlaceOrderInput,
  PlaceOrderUnitOfWork,
} from "./place-order-contract";

export class PlaceOrder {
  constructor(
    private readonly uow: PlaceOrderUnitOfWork,
    private readonly ids: { next(): string },
  ) {}

  async execute(input: PlaceOrderInput): Promise<void> {
    await this.uow.run(async (tx) => {
      await tx.orders.save(input);
      await tx.outbox.append({
        eventId: this.ids.next(),
        eventType: "OrderPlaced",
        aggregateId: input.orderId,
        payload: {
          orderId: input.orderId,
          tenantId: input.tenantId,
        },
      });
    });
  }
}
~~~

`PlaceOrder` only states that both changes must succeed together. The `PostgresUnitOfWork` adapter must provide the same connection/transaction to both repositories. If each repository acquires its own connection and commits independently, this contract is no longer guaranteed.

### 2.1. Illustrative schema

~~~sql
CREATE TABLE orders (
  id UUID PRIMARY KEY,
  tenant_id UUID NOT NULL,
  customer_id UUID NOT NULL,
  external_ref TEXT NOT NULL,
  CONSTRAINT orders_tenant_external_ref_key
    UNIQUE (tenant_id, external_ref),
  total_minor_units BIGINT NOT NULL
    CHECK (total_minor_units >= 0),
  currency CHAR(3) NOT NULL,
  status TEXT NOT NULL
    CHECK (status IN ('PLACED', 'CONFIRMED', 'CANCELLED')),
  version INTEGER NOT NULL DEFAULT 0
    CHECK (version >= 0),
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE outbox_events (
  event_id UUID PRIMARY KEY,
  aggregate_id UUID NOT NULL REFERENCES orders(id),
  event_type TEXT NOT NULL CHECK (length(event_type) > 0),
  payload JSONB NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
~~~

Database constraints are the final line of defense for data written from any entry point: HTTP, consumers, migrations, or operational scripts. The domain must still enforce invariants in memory; constraints prevent the database from storing invalid state during race conditions or when another writer bypasses the application.

## 3. PostgreSQL adapter must share the same transaction

A minimal Unit of Work acquires a connection from the pool, opens a transaction, constructs repositories bound to that connection, and then commits or rolls back:

~~~ts
// adapters/persistence/postgres-unit-of-work.ts
import type {
  PlaceOrderTransaction,
  PlaceOrderUnitOfWork,
} from "../../application/orders/place-order-contract";

interface PgClient {
  query(sql: string, values?: readonly unknown[]): Promise<{
    rows: unknown[];
    rowCount: number | null;
  }>;
  release(error?: Error): void;
}

interface PgPool {
  connect(): Promise<PgClient>;
}

export class PostgresUnitOfWork implements PlaceOrderUnitOfWork {
  constructor(private readonly pool: PgPool) {}

  async run<T>(
    work: (tx: PlaceOrderTransaction) => Promise<T>,
  ): Promise<T> {
    const client = await this.pool.connect();
    let discardClient: Error | undefined;
    try {
      await client.query("BEGIN");
      const tx: PlaceOrderTransaction = {
        orders: new PostgresOrderRepository(client),
        outbox: new PostgresOutboxRepository(client),
      };
      const result = await work(tx);
      await client.query("COMMIT");
      return result;
    } catch (error) {
      try {
        await client.query("ROLLBACK");
      } catch {
        // Transaction state is no longer reliable; tell the pool to discard the connection.
        discardClient = new Error("ROLLBACK_FAILED");
      }
      throw mapPersistenceError(error);
    } finally {
      client.release(discardClient);
    }
  }
}
~~~

This is an adapter skeleton; `PgClient`, repositories, and `mapPersistenceError` need to be wired to the actual driver. In production implementations:

- Do not share a connection currently in a transaction across concurrent requests.
- Always roll back when the callback or commit fails; handle broken connections according to the pool contract.
- Do not swallow the original error when rollback also fails.
- Do not call external APIs or publish to a broker inside a database transaction.
- Choose the isolation level based on invariants; the default transaction level does not automatically solve every race.
- Ensure repositories inside `tx` use the exact connection provided by the Unit of Work.

## 4. Integration tests proving rollback and commit

Tests need to use a real PostgreSQL database, such as an ephemeral instance in CI or Testcontainers. Each test creates its own schema/database or data namespace, then cleans up via rollback/truncate according to the harness. Never run two tests concurrently on the same table while deleting each other's data.

### 4.1. Success: order and outbox commit together

~~~ts
import { test } from "node:test";
import assert from "node:assert/strict";
import { PlaceOrder } from "../../application/orders/place-order";

test("commits order and outbox in the same transaction", async () => {
  const { db, uow } = await createPostgresHarness();
  try {
    await new PlaceOrder(uow, { next: () => "00000000-0000-4000-8000-000000000001" })
      .execute({
        orderId: "00000000-0000-4000-8000-000000000010",
        tenantId: "00000000-0000-4000-8000-000000000020",
        customerId: "00000000-0000-4000-8000-000000000030",
        externalRef: "checkout-10",
        totalMinorUnits: 125_000n,
        currency: "VND",
      });

    const orders = await db.query(
      "SELECT id FROM orders WHERE id = $1",
      ["00000000-0000-4000-8000-000000000010"],
    );
    const events = await db.query(
      "SELECT event_id FROM outbox_events WHERE aggregate_id = $1",
      ["00000000-0000-4000-8000-000000000010"],
    );

    assert.equal(orders.rowCount, 1);
    assert.equal(events.rowCount, 1);
  } finally {
    await db.close();
  }
});
~~~

This test confirms post-commit state. `createPostgresHarness()` is a project fixture: it initializes PostgreSQL, runs migrations, and returns a pool/query client along with the real Unit of Work. Never replace `uow` with a fake in integration tests.

### 4.2. Mid-way failure: order must roll back along with outbox

You can trigger an intentional database error by writing an event type that violates a `CHECK` constraint. The test invokes the same Unit of Work and queries again via a different connection after the transaction finishes:

~~~ts
import { test } from "node:test";
import assert from "node:assert/strict";

test("rolls back order if appending outbox violates constraint", async () => {
  const { db, uow } = await createPostgresHarness();
  const orderId = "00000000-0000-4000-8000-000000000011";

  try {
    await assert.rejects(() =>
      uow.run(async (tx) => {
        await tx.orders.save({
          orderId,
          tenantId: "00000000-0000-4000-8000-000000000020",
          customerId: "00000000-0000-4000-8000-000000000030",
          externalRef: "checkout-11",
          totalMinorUnits: 50_000n,
          currency: "VND",
        });

        // Adapter test intentionally sends an invalid event type so the DB rejects it.
        await tx.outbox.append({
          eventId: "00000000-0000-4000-8000-000000000002",
          eventType: "",
          aggregateId: orderId,
          payload: {},
        });
      }),
    );

    const order = await db.query(
      "SELECT id FROM orders WHERE id = $1",
      [orderId],
    );
    const event = await db.query(
      "SELECT event_id FROM outbox_events WHERE aggregate_id = $1",
      [orderId],
    );

    assert.equal(order.rowCount, 0);
    assert.equal(event.rowCount, 0);
  } finally {
    await db.close();
  }
});
~~~

For this test to be valid, the schema must have the appropriate constraint, such as `CHECK (length(event_type) > 0)`. If the constraint is removed, the test no longer triggers an error and will fail. Verification queries after the callback must run on a connection outside the transaction to confirm the data was not committed.

**Critical bug to catch:** repository A commits on its own before repository B writes to the outbox. In that case, the rollback test will find that the order still exists even though the outbox failed. This indicates that the transaction boundary is split incorrectly.

## 5. Testing optimistic locking

Optimistic locking works well when write conflicts are infrequent. Each row has a `version`; a writer reads version `v`, then updates only if the database is still at that version. A successful update increments the version to `v + 1`.

~~~sql
UPDATE orders
SET status = $1,
    version = version + 1
WHERE id = $2
  AND tenant_id = $3
  AND version = $4
RETURNING version;
~~~

- One row returned: update succeeded.
- No row returned: the version changed, or the row does not exist / does not belong to the tenant.

The adapter can throw `ConcurrencyConflict` when zero rows are updated. If the API needs to distinguish `NOT_FOUND` from a stale version, perform an additional tenant-scoped query according to policy; avoid leaking resources belonging to other tenants.

### 5.1. Port and adapter

~~~ts
// application/orders/order-repository.ts
import { ConcurrencyConflict } from "../shared/persistence-errors";

export type OrderSnapshot = Readonly<{
  id: string;
  tenantId: string;
  status: "PLACED" | "CONFIRMED" | "CANCELLED";
  version: number;
}>;

export interface OrderRepository {
  findById(id: string, tenantId: string): Promise<OrderSnapshot | null>;
  updateStatus(input: {
    id: string;
    tenantId: string;
    expectedVersion: number;
    status: OrderSnapshot["status"];
  }): Promise<OrderSnapshot>;
}
~~~

~~~ts
// adapters/persistence/postgres-order-repository.ts
async updateStatus(input: {
  id: string;
  tenantId: string;
  expectedVersion: number;
  status: OrderSnapshot["status"];
}): Promise<OrderSnapshot> {
  const result = await this.client.query(
    "UPDATE orders SET status = $1, version = version + 1 " +
    "WHERE id = $2 AND tenant_id = $3 AND version = $4 " +
    "RETURNING id, tenant_id, status, version",
    [
      input.status,
      input.id,
      input.tenantId,
      input.expectedVersion,
    ],
  );

  if (result.rowCount !== 1) {
    throw new ConcurrencyConflict("ORDER_VERSION_CHANGED");
  }
  return mapOrderRow(result.rows[0]);
}
~~~

The application decides what to do on conflict: return a conflict result so the caller can reload, or retry a bounded workflow if the action can be safely recomputed. Never blindly auto-retry a command that has side effects or carries user-confirmed values.

### 5.2. Integration test with two writers

Two requests read version `0` concurrently. They send updates over two separate connections with the same `expectedVersion`. The database must accept only one writer:

~~~ts
import { test } from "node:test";
import assert from "node:assert/strict";
import type { OrderRepository } from "../../application/orders/order-repository";
import { ConcurrencyConflict } from "../../application/shared/persistence-errors";

interface ConnectedOrderRepository extends OrderRepository {
  close(): Promise<void>;
}

test("only one writer can update with the same expected version", async () => {
  const { pool, seedOrder, orderRepositoryForNewConnection } =
    await createPostgresHarness();
  let writerA: ConnectedOrderRepository | undefined;
  let writerB: ConnectedOrderRepository | undefined;

  try {
    const order = await seedOrder({ version: 0, status: "PLACED" });
    writerA = await orderRepositoryForNewConnection();
    writerB = await orderRepositoryForNewConnection();

    const [snapshotA, snapshotB] = await Promise.all([
      writerA.findById(order.id, order.tenantId),
      writerB.findById(order.id, order.tenantId),
    ]);
    assert.ok(snapshotA);
    assert.ok(snapshotB);
    assert.equal(snapshotA.version, 0);
    assert.equal(snapshotB.version, 0);

    const results = await Promise.allSettled([
      writerA.updateStatus({
        id: snapshotA.id,
        tenantId: snapshotA.tenantId,
        expectedVersion: snapshotA.version,
        status: "CONFIRMED",
      }),
      writerB.updateStatus({
        id: snapshotB.id,
        tenantId: snapshotB.tenantId,
        expectedVersion: snapshotB.version,
        status: "CANCELLED",
      }),
    ]);

    assert.equal(
      results.filter((result) => result.status === "fulfilled").length,
      1,
    );
    assert.equal(
      results.filter(
        (result) =>
          result.status === "rejected" &&
          result.reason instanceof ConcurrencyConflict,
      ).length,
      1,
    );

    const persisted = await pool.query(
      "SELECT status, version FROM orders WHERE id = $1",
      [order.id],
    );
    assert.equal(persisted.rowCount, 1);
    assert.equal(persisted.rows[0].version, 1);
  } finally {
    await writerA?.close();
    await writerB?.close();
    await pool.close();
  }
});
~~~

The two repositories must use two real connections. Calling the same repository object sequentially over one connection does not test a race between writers. Under PostgreSQL `READ COMMITTED`, the second `UPDATE` targeting version `0` waits for the first writer if needed; once the first writer commits, the predicate is re-evaluated and no longer matches. If tests run under a different isolation level, identify and also test the corresponding serialization failure.

Both snapshots are read completely before launching the two updates. This ensures the test confirms both writers used version `0` before competing to write across two independent connections.

### 5.3. Optimistic locking does not replace all locking

- Optimistic locking detects stale writes; it does not automatically solve business rules that require serialization across multiple rows.
- When invariants span multiple aggregates/rows, consider transaction isolation, row locks, or redesigning boundaries.
- Serialization failures/deadlocks can have bounded full-transaction retries if the use case is safe to rerun.
- Incrementing a version in the application without a version predicate in SQL is not optimistic locking.

## 6. Testing data constraint errors

Databases report structured errors. Adapters should rely on SQLSTATE and constraint names to translate into typed errors; do not parse error message text because messages can change across locales and versions.

| PostgreSQL SQLSTATE | Meaning | Common classification |
| --- | --- | --- |
| `23505` | Unique violation | Duplicate business key or idempotency conflict. |
| `23503` | Foreign key violation | Reference does not exist or was deleted concurrently. |
| `23514` | Check violation | Data violates a constraint/invariant stored in the DB. |
| `23502` | Not-null violation | Missing required data; usually a mapping/contract bug. |
| `40001` | Serialization failure | Transaction needs bounded retry if safe. |
| `40P01` | Deadlock detected | Transaction can be retried according to policy. |

Not every constraint violation is a user error. For example, a `NOT NULL` violation on a column the application must always provide likely indicates an adapter mapping bug; returning `400` to the caller hides a programming error.

### 6.1. Neutral error types in the application

~~~ts
// application/shared/persistence-errors.ts
export class DuplicateBusinessKey extends Error {}
export class UniqueConstraintViolation extends Error {}
export class ReferenceConflict extends Error {}
export class PersistenceInvariantViolation extends Error {}
export class ConcurrencyConflict extends Error {}
export class TransientTransactionFailure extends Error {}
export class UnexpectedPersistenceFailure extends Error {}
~~~

Adapter translating driver errors:

~~~ts
// adapters/persistence/postgres-error-mapper.ts
type PgErrorLike = {
  code?: unknown;
  constraint?: unknown;
};

function isPgErrorLike(error: unknown): error is PgErrorLike {
  return typeof error === "object" && error !== null;
}

export function mapPersistenceError(error: unknown): Error {
  const pg = isPgErrorLike(error) ? error : undefined;

  if (pg?.code === "23505") {
    if (pg.constraint === "orders_tenant_external_ref_key") {
      return new DuplicateBusinessKey("ORDER_REFERENCE_EXISTS");
    }
    return new UniqueConstraintViolation("UNRECOGNIZED_UNIQUE_CONSTRAINT");
  }
  if (pg?.code === "23503") {
    return new ReferenceConflict("REFERENCE_NOT_FOUND");
  }
  if (pg?.code === "23514" || pg?.code === "23502") {
    return new PersistenceInvariantViolation("PERSISTENCE_CONSTRAINT");
  }
  if (pg?.code === "40001" || pg?.code === "40P01") {
    return new TransientTransactionFailure("RETRYABLE_TRANSACTION_FAILURE");
  }
  if (typeof pg?.code === "string") {
    return new UnexpectedPersistenceFailure("UNEXPECTED_PERSISTENCE_FAILURE");
  }
  return error instanceof Error
    ? error
    : new Error("UNEXPECTED_PERSISTENCE_FAILURE");
}
~~~

In production code, verify the runtime type of the driver error before reading `code` or `constraint`; the example above is condensed for readability. Map only known constraint names to specific business errors. Unrecognized unique constraints are mapped to a generic unique violation error without guessing business meaning. Other unrecognized SQLSTATE codes become `UnexpectedPersistenceFailure`; log safe telemetry inside the adapter.

### 6.2. Mapper tests and real database tests

Mapper unit tests verify error classification:

~~~ts
import { test } from "node:test";
import assert from "node:assert/strict";
import { mapPersistenceError } from "../../adapters/persistence/postgres-error-mapper";
import {
  DuplicateBusinessKey,
  UniqueConstraintViolation,
  PersistenceInvariantViolation,
  TransientTransactionFailure,
  UnexpectedPersistenceFailure,
} from "../../application/shared/persistence-errors";

test("maps unique violation by constraint name", () => {
  const error = mapPersistenceError({
    code: "23505",
    constraint: "orders_tenant_external_ref_key",
  });
  assert.ok(error instanceof DuplicateBusinessKey);
});

test("does not guess meaning of unrecognized unique constraint", () => {
  const error = mapPersistenceError({
    code: "23505",
    constraint: "some_other_unique_key",
  });
  assert.ok(error instanceof UniqueConstraintViolation);
});

test("maps serialization failure to retryable error", () => {
  const error = mapPersistenceError({ code: "40001" });
  assert.ok(error instanceof TransientTransactionFailure);
});

test("maps check and not-null violations to persistence invariant error", () => {
  assert.ok(
    mapPersistenceError({ code: "23514" }) instanceof
      PersistenceInvariantViolation,
  );
  assert.ok(
    mapPersistenceError({ code: "23502" }) instanceof
      PersistenceInvariantViolation,
  );
});

test("does not leak unrecognized driver SQLSTATE into application", () => {
  const error = mapPersistenceError({ code: "ZZ999" });
  assert.ok(error instanceof UnexpectedPersistenceFailure);
});
~~~

Integration tests confirm that PostgreSQL actually emits the errors handled by the mapper:

~~~ts
import { test } from "node:test";
import assert from "node:assert/strict";
import { DuplicateBusinessKey } from "../../application/shared/persistence-errors";

test("unique constraint prevents duplicate external reference within tenant", async () => {
  const { db, orderRepository } = await createPostgresHarness();
  try {
    await orderRepository.insert(orderFixture({
      tenantId: "00000000-0000-4000-8000-000000000020",
      externalRef: "checkout-17",
    }));

    await assert.rejects(
      () => orderRepository.insert(orderFixture({
        tenantId: "00000000-0000-4000-8000-000000000020",
        externalRef: "checkout-17",
      })),
      DuplicateBusinessKey,
    );
  } finally {
    await db.close();
  }
});
~~~

If the unique key is `(tenant_id, external_ref)`, the same external reference in another tenant can be valid. Tests should verify both the duplicate case within the same tenant and the same value in a different tenant if that matches the policy.

Testing foreign keys through the transaction adapter follows the same pattern:

~~~ts
import { test } from "node:test";
import assert from "node:assert/strict";
import { ReferenceConflict } from "../../application/shared/persistence-errors";

test("outbox cannot reference a non-existent order", async () => {
  const { uow, db } = await createPostgresHarness();
  try {
    await assert.rejects(
      () => uow.run((tx) => tx.outbox.append({
        eventId: "00000000-0000-4000-8000-000000000003",
        eventType: "OrderPlaced",
        aggregateId: "00000000-0000-4000-8000-000000000099",
        payload: {},
      })),
      ReferenceConflict,
    );
  } finally {
    await db.close();
  }
});
~~~

The fixture must ensure that the trailing order UUID does not exist. The test verifies that the foreign key is enforced by the database and that the Unit of Work translates the SQLSTATE into the defined application error. The rollback case in Section 4.2 tests the check constraint; the next test checks not-null.

A not-null test can pass an SQL `NULL` payload for a required `JSONB` column:

~~~ts
import { test } from "node:test";
import assert from "node:assert/strict";
import {
  PersistenceInvariantViolation,
} from "../../application/shared/persistence-errors";

test("outbox rejects SQL NULL payload", async () => {
  const { uow, db, seedOrder } = await createPostgresHarness();
  try {
    const order = await seedOrder({ version: 0, status: "PLACED" });
    await assert.rejects(
      () => uow.run((tx) => tx.outbox.append({
        eventId: "00000000-0000-4000-8000-000000000004",
        eventType: "OrderPlaced",
        aggregateId: order.id,
        payload: null,
      })),
      PersistenceInvariantViolation,
    );
  } finally {
    await db.close();
  }
});
~~~

With `node-postgres`, a JavaScript `null` parameter is sent as SQL `NULL`; this tests the `NOT NULL` constraint, which differs from the JSON literal `null` stored inside a `JSONB` value.

## 7. Isolation, test data, and stability

Integration tests must control the database lifecycle:

- Use a dedicated database/container for the test suite or an isolated schema namespace per worker.
- Run the application's real migrations before tests; avoid crafting a simplified schema that diverges from production.
- Seed minimal, deterministic data; never depend on IDs or order from earlier tests.
- Clean up in foreign-key order; never truncate a shared database while other tests are running.
- Concurrency tests use independent connections; finish reading both snapshots before launching updates.
- Assert only observable results at the boundary; do not assert internal SQL strings when multiple query plans are equally valid.
- Keep timezone, locale, isolation level, and database version close to the deployment environment.

`READ COMMITTED`, `REPEATABLE READ`, and `SERIALIZABLE` have different semantics. Tests must run against the actual engine and isolation level configured by the adapter. In-memory SQLite or mocked SQL does not prove PostgreSQL locking or constraint behavior.

If the connection drops right while sending `COMMIT`, the client may not know whether the transaction committed on the server. This is an **unknown commit outcome**, which must not be assumed to be a rollback and blindly retried. Commands with side effects should carry an idempotency key / unique business key so retries can look up the committed outcome; the adapter can classify connection errors during the commit phase as a distinct outcome-unknown error.

PostgreSQL drivers often return `BIGINT` columns as strings to avoid precision loss. The mapper should convert them to `BigInt` after format validation; when writing, the adapter passes a decimal string or `BigInt` value per the driver's contract. Never coerce to a JavaScript `number` if the value domain can exceed `Number.MAX_SAFE_INTEGER`.

### 7.1. When to use outer-transaction rollback in tests?

Some suites wrap each test in a transaction and roll it back for fast cleanup. This works well for single-connection tests, but it is unsuitable when a test needs multiple connections to verify concurrency or needs to verify that a commit is visible from another connection. Those tests must manage commit and cleanup themselves.

## 8. Combining unit, adapter integration, and application tests

| Layer | What to test | Dependencies |
| --- | --- | --- |
| Domain unit test | Invariants, state transitions, and calculations. | Domain types/functions. |
| Application unit test | Use cases selecting policies, calling ports, and handling typed conflicts. | Fake output ports / Unit of Work. |
| Persistence adapter integration | SQL mapping, transactions, locking, constraints, and error translation. | Real database. |
| End-to-end | Wiring from entry point to database/broker. | Production-like infrastructure; small count. |

Example application test when an optimistic conflict is returned:

~~~ts
import { test } from "node:test";
import assert from "node:assert/strict";
import { ConcurrencyConflict } from "../../application/shared/persistence-errors";
import { ChangeOrderStatus } from "../../application/orders/change-order-status";

test("use case returns conflict and does not blindly retry", async () => {
  let writes = 0;
  const repository = {
    async updateStatus() {
      writes++;
      throw new ConcurrencyConflict("ORDER_VERSION_CHANGED");
    },
  };
  const useCase = new ChangeOrderStatus(repository);

  await assert.rejects(
    () => useCase.execute({
      orderId: "order-1",
      tenantId: "tenant-1",
      expectedVersion: 3,
      status: "CONFIRMED",
    }),
    ConcurrencyConflict,
  );
  assert.equal(writes, 1);
});
~~~

This test verifies application behavior with a fake port; it does not replace the integration test in Section 5 proving two competing writers against a database.

## 9. Anti-patterns and review checklist

| Anti-pattern | Risk | Fix |
| --- | --- | --- |
| Each repository opens/commits its own transaction. | A multi-repository use case is no longer atomic. | Unit of Work provides a shared connection/transaction. |
| Testing transactions only with mocks. | Fails to test real rollback. | Integration tests against a real database engine. |
| Incrementing version without `WHERE version = expected`. | Lost updates still occur. | Conditional update and check affected rows. |
| Using one connection for both writers in a test. | Does not create real concurrency. | Two independent connections/sessions. |
| Mapping all SQL errors to `400`. | Hides infrastructure errors and mapping bugs. | Typed persistence errors and presenter mapping. |
| Parsing error messages to find constraints. | Depends on text/locale. | Rely on SQLSTATE and constraint names. |
| Infinite retries on serialization/deadlock. | Amplifies load and risks repeating side effects. | Bounded full-transaction retry with backoff and idempotency. |
| Using SQLite to prove PostgreSQL behavior. | Differences in locking, types, and constraint semantics. | Run integration tests on the target engine. |

Checklist:

- [ ] Application defines transaction boundaries via Unit of Work/output ports.
- [ ] Repositories in the same use case share the same connection and transaction.
- [ ] Success test confirms order and outbox commit together.
- [ ] Mid-way failure test confirms all changes roll back.
- [ ] Optimistic update checks expected version and affected rows.
- [ ] Concurrency test uses two independent connections.
- [ ] Constraint tests cover unique, foreign key, check, and not-null per schema.
- [ ] Adapter maps SQLSTATE/constraint names to typed errors without leaking driver types into the domain.
- [ ] Serialization failure/deadlock has a bounded and safe retry policy.
- [ ] Tests run real migrations, use the right isolation level, and clean up without affecting other tests.
- [ ] Unit tests, adapter integration tests, and application tests verify each layer's proper responsibilities.

## Conclusion

Transactions, optimistic locking, and database constraints are behaviors of the persistence adapter, so they must be verified against a real database engine. Integration tests must prove that multiple operations commit or roll back together; concurrency tests must use two connections to prove only one writer can update from the same expected version; constraint tests must confirm that real errors are mapped by the adapter into typed errors.

Clean Architecture keeps SQL and driver details in the outer ring. The application defines the Unit of Work and how to react to conflicts; the domain preserves invariants; the PostgreSQL adapter executes transactions, version predicates, and constraints. When these boundaries are tested independently, the system protects data against race conditions while remaining able to swap persistence technologies without pulling driver-specific behavior into business policies.
