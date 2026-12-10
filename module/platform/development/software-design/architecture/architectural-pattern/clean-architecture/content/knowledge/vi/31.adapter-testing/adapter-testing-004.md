# Kiểm thử transaction, optimistic locking và lỗi ràng buộc dữ liệu

Một use case cập nhật đơn hàng thường phải ghi nhiều thay đổi cùng lúc: cập nhật trạng thái order, ghi lịch sử và thêm event vào outbox. Nếu một thao tác thất bại giữa chừng, database phải rollback toàn bộ transaction. Khi hai request cùng sửa một order, hệ thống cũng phải phát hiện request đang ghi dựa trên version cũ. Cuối cùng, các constraint như unique, foreign key và check constraint phải được adapter xử lý đúng, thay vì để lỗi SQL rò vào application.

Trong **Clean Architecture**, use case định nghĩa output ports và ranh giới transaction mà nghiệp vụ cần. Persistence adapter triển khai các port bằng database cụ thể. Integration test kiểm tra adapter với database thật để xác nhận transaction, locking, constraint và mapping hoạt động đúng với semantics của hệ quản trị. Unit test có thể kiểm tra chính sách application, nhưng không thể chứng minh PostgreSQL thực sự rollback, khóa row hay trả SQLSTATE như mong đợi.

Bài thuộc chương **Kiểm thử adapter** của module Clean Architecture: tách chính sách nghiệp vụ khỏi giao diện, database và framework theo Dependency Rule.

Sau bài học, bạn có thể:

- Xác định transaction boundary qua Unit of Work/output ports.
- Kiểm thử atomicity bằng cách buộc một thao tác giữa transaction thất bại.
- Kiểm thử optimistic locking bằng hai cập nhật dùng cùng expected version.
- Phân biệt concurrency conflict với lỗi unique, foreign key và check constraint.
- Ánh xạ lỗi database thành lỗi có kiểu mà application hiểu.
- Dùng database thật hoặc container dùng một lần cho integration tests.
- Giữ test độc lập với thứ tự chạy, dữ liệu tồn dư và implementation detail không cần thiết.

## 1. Điều gì cần được kiểm chứng ở persistence adapter?

| Hành vi | Câu hỏi cần trả lời | Loại test phù hợp |
| --- | --- | --- |
| Transaction atomicity | Nếu ghi outbox thất bại sau khi ghi order, order có rollback không? | Integration test với database thật. |
| Commit | Khi tất cả thao tác thành công, order và outbox có cùng tồn tại không? | Integration test. |
| Optimistic locking | Hai writer dùng cùng version có thể cùng ghi thành công không? | Integration/concurrency test. |
| Unique constraint | Hai request tạo cùng business key có bị chặn không? | Integration test. |
| Foreign key/check/not-null | Database có từ chối dữ liệu vi phạm không? | Integration test. |
| Error translation | Adapter có chuyển SQLSTATE/constraint name thành lỗi có kiểu không? | Unit test mapper và integration test xác nhận lỗi thật. |
| Business decision | Khi nhận conflict, use case có yêu cầu caller reload hoặc retry đúng cách không? | Application unit test. |

Không nên dùng mock database để chứng minh transaction hay locking. Mock có thể trả về “rollback thành công” hoặc “version conflict” theo kịch bản được viết sẵn, nhưng không kiểm tra engine có thực hiện điều đó hay không.

## 2. Thiết kế transaction boundary qua Unit of Work

Application sở hữu contract. Nó biết cần lưu order và outbox trong cùng một thao tác nguyên tử; nó không biết transaction được thực hiện bằng PostgreSQL connection, ORM session hay database khác.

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

Use case điều phối các port trong một transaction:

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

PlaceOrder chỉ mô tả hai thay đổi phải cùng thành công. Adapter PostgresUnitOfWork phải cấp cùng một connection/transaction cho cả hai repository. Nếu mỗi repository tự lấy connection và tự commit, contract này không còn được bảo đảm.

### 2.1. Schema minh họa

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

Database constraints là lớp bảo vệ cuối cho dữ liệu được ghi từ mọi đường vào: HTTP, consumer, migration hoặc script vận hành. Domain vẫn phải bảo vệ invariant trong bộ nhớ; constraint giúp database không lưu trạng thái sai khi có race condition hoặc một writer khác bỏ qua application.

## 3. Adapter PostgreSQL phải chia sẻ cùng transaction

Một Unit of Work tối thiểu lấy connection từ pool, mở transaction, tạo repository gắn với connection đó, rồi commit hoặc rollback:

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
        // Transaction state không còn đáng tin; yêu cầu pool loại connection.
        discardClient = new Error("ROLLBACK_FAILED");
      }
      throw mapPersistenceError(error);
    } finally {
      client.release(discardClient);
    }
  }
}
~~~

Đây là skeleton adapter; PgClient, repository và mapPersistenceError cần được nối với driver thực tế. Trong implementation production:

- Không chia sẻ một connection đang transaction giữa các request đồng thời.
- Luôn rollback khi callback hoặc commit thất bại; xử lý connection bị hỏng theo pool contract.
- Không swallow lỗi gốc khi rollback cũng thất bại.
- Không gọi external API hoặc publish broker trong transaction database.
- Chọn isolation level theo invariant; transaction mặc định không tự giải quyết mọi race.
- Đảm bảo repository trong tx dùng đúng connection do Unit of Work cấp.

## 4. Integration test chứng minh rollback và commit

Test cần dùng database PostgreSQL thật, ví dụ instance ephemeral trong CI hoặc Testcontainers. Mỗi test tạo schema/database riêng hoặc namespace dữ liệu riêng, sau đó dọn dẹp bằng rollback/truncate theo harness. Không chạy đồng thời hai test trên cùng một bảng rồi xóa dữ liệu của nhau.

### 4.1. Thành công: cả order và outbox cùng được commit

~~~ts
import { test } from "node:test";
import assert from "node:assert/strict";
import { PlaceOrder } from "../../application/orders/place-order";

test("commit order và outbox trong cùng transaction", async () => {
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

Test này xác nhận trạng thái sau commit. createPostgresHarness() là fixture của dự án: khởi tạo PostgreSQL, chạy migration và trả về pool/query client cùng Unit of Work thật. Không thay uow bằng fake trong integration test.

### 4.2. Thất bại giữa chừng: order phải rollback cùng outbox

Có thể tạo lỗi database có chủ đích bằng cách ghi event type vi phạm CHECK constraint. Test gọi cùng Unit of Work và truy vấn lại bằng connection khác sau khi transaction kết thúc:

~~~ts
import { test } from "node:test";
import assert from "node:assert/strict";

test("rollback order nếu ghi outbox vi phạm constraint", async () => {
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

        // Test adapter cố ý gửi event type không hợp lệ để DB từ chối.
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

Để test này có hiệu lực, schema phải có constraint phù hợp, ví dụ CHECK (length(event_type) > 0). Nếu bỏ constraint, test không còn tạo lỗi và phải thất bại. Truy vấn kiểm tra sau callback phải chạy trên connection ngoài transaction để xác nhận dữ liệu không được commit.

**Lỗi quan trọng cần phát hiện:** repository A tự commit trước khi repository B ghi outbox. Khi đó test rollback sẽ thấy order còn tồn tại dù outbox lỗi. Đây là dấu hiệu transaction boundary đang bị chia cắt sai.

## 5. Kiểm thử optimistic locking

Optimistic locking phù hợp khi xung đột ghi không thường xuyên. Mỗi row có version; writer đọc version v, sau đó chỉ cập nhật nếu database vẫn đang ở version đó. Cập nhật thành công tăng version lên v+1.

~~~sql
UPDATE orders
SET status = $1,
    version = version + 1
WHERE id = $2
  AND tenant_id = $3
  AND version = $4
RETURNING version;
~~~

- Trả về một row: cập nhật thành công.
- Không trả row: version đã thay đổi hoặc row không tồn tại/không thuộc tenant.

Adapter có thể trả ConcurrencyConflict khi không có row được cập nhật. Nếu API cần phân biệt NOT_FOUND với stale version, thực hiện query tenant-scoped bổ sung theo policy; tránh tiết lộ resource thuộc tenant khác.

### 5.1. Port và adapter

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

Application quyết định khi gặp conflict: trả kết quả conflict để caller reload, hoặc retry workflow có giới hạn nếu hành động có thể tính lại an toàn. Không tự động retry mù một command có side effect hoặc có giá trị đã được người dùng xác nhận.

### 5.2. Integration test với hai writer

Hai request cùng đọc version 0. Chúng gửi update qua hai connection khác nhau với cùng expectedVersion. Database phải chỉ chấp nhận một writer:

~~~ts
import { test } from "node:test";
import assert from "node:assert/strict";
import type { OrderRepository } from "../../application/orders/order-repository";
import { ConcurrencyConflict } from "../../application/shared/persistence-errors";

interface ConnectedOrderRepository extends OrderRepository {
  close(): Promise<void>;
}

test("chỉ một writer cập nhật được cùng expected version", async () => {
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

Hai repository phải dùng hai connection thật. Gọi cùng một object repository có connection tuần tự sẽ không kiểm tra race giữa writers. Với PostgreSQL READ COMMITTED, câu UPDATE có version 0 thứ hai chờ writer đầu nếu cần; sau khi writer đầu commit, predicate được đánh giá lại và không còn match. Nếu test chạy ở isolation khác, cần xác định và kiểm tra cả serialization failure tương ứng.

Hai snapshot được đọc hoàn tất trước khi khởi chạy hai update. Nhờ vậy test xác nhận cả hai writer đều dùng version 0, rồi cạnh tranh ghi qua hai connection độc lập.

### 5.3. Optimistic locking không thay mọi loại khóa

- Optimistic locking phát hiện stale write; nó không tự giải quyết nghiệp vụ phải serialize theo nhiều row.
- Khi cần giữ invariant qua nhiều aggregate/row, cân nhắc transaction isolation, row lock hoặc thiết kế lại boundary.
- Serialization failure/deadlock có thể retry toàn bộ transaction có giới hạn nếu use case an toàn để chạy lại.
- Một version tăng ở application nhưng không có predicate version trong SQL không phải optimistic locking.

## 6. Kiểm thử lỗi ràng buộc dữ liệu

Database báo lỗi có cấu trúc. Adapter nên dựa vào SQLSTATE và constraint name để chuyển sang lỗi có kiểu; không parse message text vì message có thể đổi theo locale/version.

| PostgreSQL SQLSTATE | Ý nghĩa | Cách phân loại thường gặp |
| --- | --- | --- |
| 23505 | Unique violation | Duplicate business key hoặc idempotency conflict. |
| 23503 | Foreign key violation | Reference không tồn tại hoặc bị xóa đồng thời. |
| 23514 | Check violation | Dữ liệu vi phạm constraint/invariant được lưu ở DB. |
| 23502 | Not-null violation | Thiếu dữ liệu bắt buộc; thường là mapping/contract bug. |
| 40001 | Serialization failure | Transaction cần retry có giới hạn nếu an toàn. |
| 40P01 | Deadlock detected | Có thể retry transaction theo policy. |

Không phải mọi constraint violation đều là lỗi người dùng. Ví dụ NOT NULL ở cột do application luôn phải cung cấp có thể chỉ ra adapter mapping sai; trả 400 cho caller sẽ che lỗi lập trình.

### 6.1. Error type trung lập ở application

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

Adapter chuyển lỗi driver:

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

Trong code production, kiểm tra runtime type của lỗi driver trước khi đọc code/constraint; ví dụ trên rút gọn cho dễ thấy mapping. Chỉ map constraint name đã biết sang lỗi nghiệp vụ cụ thể. Unique constraint không nhận diện được chuyển thành lỗi unique tổng quát, không đoán business meaning. SQLSTATE khác không nhận diện được chuyển thành UnexpectedPersistenceFailure; ghi telemetry an toàn ở adapter.

### 6.2. Test mapper và test database thật

Unit test mapper xác nhận phân loại:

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

test("map unique violation theo constraint name", () => {
  const error = mapPersistenceError({
    code: "23505",
    constraint: "orders_tenant_external_ref_key",
  });
  assert.ok(error instanceof DuplicateBusinessKey);
});

test("không đoán ý nghĩa của unique constraint không nhận diện", () => {
  const error = mapPersistenceError({
    code: "23505",
    constraint: "some_other_unique_key",
  });
  assert.ok(error instanceof UniqueConstraintViolation);
});

test("map serialization failure thành lỗi retryable", () => {
  const error = mapPersistenceError({ code: "40001" });
  assert.ok(error instanceof TransientTransactionFailure);
});

test("map check và not-null violation thành lỗi persistence invariant", () => {
  assert.ok(
    mapPersistenceError({ code: "23514" }) instanceof
      PersistenceInvariantViolation,
  );
  assert.ok(
    mapPersistenceError({ code: "23502" }) instanceof
      PersistenceInvariantViolation,
  );
});

test("không đưa SQLSTATE không nhận diện của driver vào application", () => {
  const error = mapPersistenceError({ code: "ZZ999" });
  assert.ok(error instanceof UnexpectedPersistenceFailure);
});
~~~

Integration test xác nhận PostgreSQL thực sự phát lỗi mà mapper xử lý:

~~~ts
import { test } from "node:test";
import assert from "node:assert/strict";
import { DuplicateBusinessKey } from "../../application/shared/persistence-errors";

test("unique constraint ngăn trùng external reference trong tenant", async () => {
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

Nếu unique key là (tenant_id, external_ref), cùng external reference ở tenant khác có thể hợp lệ. Test nên xác minh cả trường hợp duplicate trong cùng tenant và cùng giá trị ở tenant khác nếu đó là policy.

Kiểm tra foreign key bằng transaction adapter cũng tương tự:

~~~ts
import { test } from "node:test";
import assert from "node:assert/strict";
import { ReferenceConflict } from "../../application/shared/persistence-errors";

test("outbox không thể tham chiếu order không tồn tại", async () => {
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

Fixture cần bảo đảm UUID order ở cuối không tồn tại. Test xác minh foreign key được database thực thi và Unit of Work chuyển SQLSTATE thành lỗi application đã định nghĩa. Case rollback ở mục 4.2 kiểm tra check constraint; test tiếp theo kiểm tra not-null.

Test not-null có thể dùng payload SQL NULL cho cột JSONB bắt buộc:

~~~ts
import { test } from "node:test";
import assert from "node:assert/strict";
import {
  PersistenceInvariantViolation,
} from "../../application/shared/persistence-errors";

test("outbox từ chối payload SQL NULL", async () => {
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

Với node-postgres, tham số JavaScript null được gửi thành SQL NULL; đây là test cho NOT NULL constraint, khác JSON literal null được lưu bên trong một giá trị JSONB.

## 7. Isolation, test data và độ ổn định

Integration tests phải kiểm soát database lifecycle:

- Dùng database/container riêng cho test suite hoặc schema namespace riêng cho mỗi worker.
- Chạy migrations thật của ứng dụng trước test; tránh tự tạo schema giản lược khác production.
- Seed dữ liệu tối thiểu và deterministic; không phụ thuộc ID hoặc thứ tự test trước đó.
- Cleanup theo thứ tự foreign key; không truncate shared database khi test khác đang chạy.
- Test concurrency dùng connection độc lập; đọc xong cả hai snapshot trước khi khởi chạy update.
- Chỉ assert kết quả quan sát được ở boundary; không assert câu SQL nội bộ nếu nhiều query plan có thể cùng đúng.
- Giữ timezone, locale, isolation level và database version gần môi trường triển khai.

READ COMMITTED, REPEATABLE READ và SERIALIZABLE có semantics khác nhau. Test phải chạy trên engine thực tế và isolation level mà adapter cấu hình. SQLite in-memory hoặc mock SQL không chứng minh PostgreSQL locking/constraint behavior.

Nếu connection mất ngay khi gửi COMMIT, client có thể không biết transaction đã commit ở server hay chưa. Đây là **commit outcome unknown**, không được mặc định coi là rollback rồi retry mù. Command có side effect nên có idempotency key/unique business key để lần gọi lại tra được kết quả đã commit; adapter có thể phân loại lỗi kết nối trong pha commit thành lỗi outcome-unknown riêng.

PostgreSQL driver thường trả cột BIGINT dưới dạng string để tránh mất chính xác. Mapper nên chuyển thành BigInt sau khi kiểm tra format; khi ghi, adapter truyền decimal string hoặc giá trị BigInt theo contract driver. Không ép sang JavaScript number nếu miền giá trị có thể vượt Number.MAX_SAFE_INTEGER.

### 7.1. Khi nào dùng test rollback bằng transaction ngoài?

Một số suite bọc từng test trong transaction rồi rollback để dọn dữ liệu nhanh. Cách này hữu ích với test đơn connection, nhưng không phù hợp nếu test cần nhiều connection để kiểm tra concurrency hoặc cần xác minh commit nhìn thấy từ connection khác. Những test đó phải tự quản lý commit/cleanup.

## 8. Kết hợp unit, adapter integration và application tests

| Tầng | Điều cần kiểm tra | Phụ thuộc |
| --- | --- | --- |
| Domain unit test | Invariant, state transition và tính toán. | Domain types/functions. |
| Application unit test | Use case chọn policy, gọi ports và xử lý typed conflict. | Fake output ports/Unit of Work. |
| Persistence adapter integration | SQL mapping, transaction, locking, constraints và error translation. | Database thật. |
| End-to-end | Wiring từ entry point đến database/broker. | Hạ tầng gần production; số lượng ít. |

Ví dụ application test khi optimistic conflict được trả về:

~~~ts
import { test } from "node:test";
import assert from "node:assert/strict";
import { ConcurrencyConflict } from "../../application/shared/persistence-errors";
import { ChangeOrderStatus } from "../../application/orders/change-order-status";

test("use case trả conflict và không retry mù", async () => {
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

Test này kiểm tra application behavior với port giả; nó không thay thế integration test ở mục 5 chứng minh hai writer cạnh tranh trên database.

## 9. Anti-pattern và checklist review

| Anti-pattern | Rủi ro | Cách sửa |
| --- | --- | --- |
| Mỗi repository tự mở/commit transaction. | Một use case nhiều repository không còn atomic. | Unit of Work cấp chung connection/transaction. |
| Test transaction chỉ dùng mock. | Không kiểm tra rollback thật. | Integration test với database engine thực. |
| Tăng version nhưng không WHERE version = expected. | Lost update vẫn xảy ra. | Conditional update và kiểm tra affected rows. |
| Dùng một connection cho cả hai writer test. | Không tạo concurrency thật. | Hai connection/session độc lập. |
| Map mọi lỗi SQL thành 400. | Che lỗi hạ tầng và bug mapping. | Typed persistence errors và presenter mapping. |
| Parse error message để tìm constraint. | Phụ thuộc text/locale. | Dựa vào SQLSTATE và constraint name. |
| Retry vô hạn serialization/deadlock. | Tăng tải và có thể lặp side effect. | Retry toàn transaction có giới hạn, có backoff và idempotency. |
| Dùng SQLite để chứng minh PostgreSQL behavior. | Khác biệt locking, type và constraint semantics. | Chạy integration test trên engine mục tiêu. |

Checklist:

- [ ] Application định nghĩa transaction boundary qua Unit of Work/output ports.
- [ ] Repository trong cùng use case dùng chung connection và transaction.
- [ ] Test thành công xác nhận order và outbox cùng commit.
- [ ] Test lỗi giữa chừng xác nhận toàn bộ thay đổi rollback.
- [ ] Optimistic update kiểm tra expected version và affected rows.
- [ ] Concurrency test dùng hai connection độc lập.
- [ ] Constraint tests bao phủ unique, foreign key, check và not-null theo schema.
- [ ] Adapter map SQLSTATE/constraint name thành lỗi có kiểu, không rò driver type vào domain.
- [ ] Serialization failure/deadlock có retry policy hữu hạn và an toàn.
- [ ] Test chạy migration thật, isolation level đúng và cleanup không ảnh hưởng test khác.
- [ ] Unit test, adapter integration test và application test kiểm tra đúng trách nhiệm từng tầng.

## Kết luận

Transaction, optimistic locking và database constraints là hành vi của persistence adapter, vì vậy cần được xác minh với database engine thật. Integration test phải chứng minh nhiều thao tác cùng commit hoặc cùng rollback; concurrency test phải dùng hai connection để chứng minh chỉ một writer có thể cập nhật từ cùng expected version; constraint test phải xác nhận lỗi thật được adapter ánh xạ thành lỗi có kiểu.

Clean Architecture giữ các chi tiết SQL và driver ở vòng ngoài. Application định nghĩa Unit of Work và cách phản ứng với conflict; domain giữ invariant; PostgreSQL adapter thực thi transaction, version predicate và constraint. Khi các boundary này được kiểm thử riêng, hệ thống vừa bảo vệ dữ liệu trước race condition vừa có thể thay persistence technology mà không kéo driver-specific behavior vào chính sách nghiệp vụ.
