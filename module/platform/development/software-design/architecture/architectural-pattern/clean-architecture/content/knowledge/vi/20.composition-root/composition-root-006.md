# Quản lý scope, thread safety và vòng đời của các dependency

Một API quản lý đơn hàng chạy nhiều request đồng thời. Ứng dụng có `OrderRepository` đọc database, `CurrentActor` giữ danh tính người dùng, `Clock` cung cấp thời gian, `HttpClient` gọi hãng vận chuyển và một `UnitOfWork` quản lý transaction. Nếu composition root đăng ký tất cả những dependency này thành **singleton**, request của khách A có thể ghi đè `CurrentActor` của khách B; repository có thể giữ nhầm transaction session đã đóng; một HTTP client có thể bị dispose khi request khác vẫn đang sử dụng.

Nếu ngược lại, ứng dụng tạo mọi dependency mới cho từng request, nó có thể tạo hàng trăm connection pool, HTTP connection handler, cache và background service không cần thiết. Cả hai cách đều bắt nguồn từ một câu hỏi chưa được trả lời: **mỗi dependency được chia sẻ trong phạm vi nào, có an toàn khi được dùng đồng thời không và ai chịu trách nhiệm kết thúc vòng đời của nó?**

Trong **Clean Architecture**, composition root là nơi lắp các implementation cụ thể vào application ports và quản lý vòng đời của chúng. Domain/application chỉ cần các capability như `OrderRepository`, `Clock` hay `PaymentGateway`; composition root và infrastructure quyết định instance nào được chia sẻ, instance nào được tạo theo request/transaction, khi nào giải phóng tài nguyên. Quyết định này phải tuân theo **Dependency Rule**: dependency hướng vào trong, còn framework/DI container chỉ là chi tiết triển khai vòng ngoài.

Bài thuộc chương **Composition Root** của module Clean Architecture: tách chính sách nghiệp vụ khỏi UI, database và framework; thiết kế entity, use case, boundary, adapter, composition root và kiểm thử phụ thuộc. Bài tập trung vào **scope, thread safety và lifecycle** của dependency trong ứng dụng đồng thời và có background worker.

Sau bài học, bạn có thể:

- Phân biệt **transient**, **scoped**, **singleton/application-scoped** và **per-operation/per-transaction** theo ngữ nghĩa sử dụng.
- Chọn lifetime theo vòng đời thực của tài nguyên, thay vì đăng ký theo thói quen.
- Nhận diện dependency **stateless/immutable** có thể chia sẻ và state mutable thuộc request/job phải cô lập.
- Giải thích thread safety trong cả môi trường nhiều thread lẫn event loop có async interleaving.
- Tránh **captive dependency**, service locator, ambient mutable context và transaction session bị chia sẻ sai.
- Dựng composition root rõ ràng, validate object graph và sở hữu shutdown/disposal.
- Tạo scope riêng cho HTTP request, message/job, transaction và tác vụ định kỳ.
- Thiết kế cache, HTTP client, DB pool, repository, clock và actor context với lifetime phù hợp.
- Kiểm thử isolation giữa hai request, disposal, concurrency, cancellation, retry và graceful shutdown.

## 1. Lifetime là một phần của hợp đồng runtime

Một dependency có ba câu hỏi quan trọng:

1. **Ai tạo nó?** Constructor, DI container, factory, request adapter hay transaction host?
2. **Ai dùng chung nó?** Một method, một request, một transaction, một process hay nhiều process?
3. **Ai kết thúc nó?** Caller, scope owner, application host, pool manager hay không ai (đối tượng thuần không giữ tài nguyên)?

Nếu không trả lời rõ, ứng dụng dễ gặp connection leak, race condition, state rò giữa người dùng, object bị dispose quá sớm hoặc resource bị tạo trùng.

### 1.1. Các lifetime thường gặp

| Lifetime | Ý nghĩa | Ví dụ thường phù hợp | Cần tránh |
| --- | --- | --- | --- |
| **Transient** | Tạo instance mới mỗi lần được resolve/requested theo container. | Mapper thuần, validator stateless, formatter nhỏ. | Tạo transient cho resource nặng mà không có owner/disposal rõ. |
| **Scoped** | Một instance trong một scope xác định; các resolve trong scope dùng cùng instance. | Request context, request handler state, transaction-bound repository. | Đưa scoped object vào singleton sống lâu hơn. |
| **Singleton / application-scoped** | Một instance cho một application container/process. | Immutable config, thread-safe HTTP client, DB connection pool, stateless service. | Lưu current user, current transaction hoặc mutable per-request data. |
| **Per-operation** | Tạo cho một lần thực thi use case/job cụ thể, không nhất thiết là DI scope. | Idempotency context, operation correlation, batch execution state. | Dùng chung state giữa hai lần gọi cùng interactor. |
| **Per-transaction** | Sống đúng trong một database transaction/session. | Connection client, transaction-scoped repository, lock/context của transaction. | Escape khỏi callback hoặc được request khác dùng lại. |

Các tên này là **mô hình lifetime phổ biến**, không phải chuẩn bắt buộc của mọi DI container. Một container có thể gọi scoped là request-scoped, lifetime scope hoặc child container. Cần đọc contract framework đang dùng và kiểm tra hành vi thực tế.

### 1.2. Lifetime không đồng nghĩa với “có bao nhiêu class”

Hai instance cùng class có thể có lifetime khác nhau:

- `OrderRepository` không giữ mutable state, chỉ nhận pool dùng chung: có thể application-scoped.
- `OrderRepository` giữ `SqlTransactionClient` của một transaction: phải sống trong transaction scope.
- `OrderRepository` giữ `CurrentActor` mutable của một request: nếu thiết kế như vậy, phải ít nhất request-scoped, nhưng thường tốt hơn là truyền actor theo invocation và giữ repository stateless.

Không nên quyết định lifetime chỉ dựa trên tên `Repository`, `Service`, `Manager` hoặc `Provider`. Hãy xem **state, resource, concurrency và ownership**.

## 2. Lifetime và thread safety là hai trục khác nhau

Một dependency singleton không mặc nhiên thread-safe; một dependency scoped cũng không mặc nhiên an toàn. Lifetime nói **instance được chia sẻ bao lâu**, thread safety nói **nhiều execution có thể truy cập nó đồng thời mà vẫn giữ invariant không**.

| Lifetime | Concurrency safety |
| --- | --- |
| Transient | Vẫn có thể bị chia sẻ nếu caller lưu và đưa cùng instance vào nhiều task. |
| Scoped | Có thể có nhiều task trong cùng request scope truy cập đồng thời. |
| Singleton | Thường được nhiều request/thread cùng truy cập; cần immutable hoặc thread-safe. |

Ví dụ:

| Dependency | Lifetime | Thread/concurrency safety | Vì sao |
| --- | --- | --- | --- |
| `RuntimeConfig` immutable | Singleton | An toàn chia sẻ nếu không có nested mutable field bị lộ. | Đọc chung, không sửa. |
| `pg.Pool` | Application-scoped | Driver pool được thiết kế cho concurrent acquisition theo contract của driver. | Quản lý nhiều connection. |
| Một `PoolClient` đang trong transaction | Per-transaction | Không chia sẻ giữa request/transaction khác; nhiều command đồng thời trên cùng client cần theo driver contract. | Session mang transaction state. |
| `CurrentActor` của một request | Request-scoped hoặc invocation value | Không chia sẻ với request khác. | Khác nhau theo người dùng. |
| `DateFormatter` stateless | Singleton/transient | Có thể chia sẻ nếu implementation thực sự stateless/thread-safe. | Không lưu kết quả mutable. |
| `Array` cache mutable không khóa | Singleton | Không an toàn nếu nhiều execution cập nhật. | Race/mất update/đọc trạng thái dở. |
| `Order` entity đang mutate | Per-use-case/per-aggregate operation | Không chia sẻ giữa các command đồng thời. | Có mutable business state. |

### 2.1. JavaScript có event loop vẫn gặp race condition

“Node.js chạy một JavaScript thread” không có nghĩa mọi đoạn async được thực hiện nguyên tử. Hai request có thể **xen kẽ tại `await`**:

~~~ts
class UnsafeCurrentActor {
  currentCustomerId = "";

  async loadOrders(customerId: string) {
    this.currentCustomerId = customerId;
    await someAsyncOperation();
    return repository.findByCustomer(this.currentCustomerId);
  }
}
~~~

Lịch thực thi có thể xảy ra:

~~~text
Request A: currentCustomerId = "CUSTOMER-A"
Request A: await ...
Request B: currentCustomerId = "CUSTOMER-B"
Request B: await ...
Request A: tiếp tục → đọc "CUSTOMER-B"
~~~

Request A có thể truy vấn nhầm đơn của B. Đây là race condition dù không có hai lệnh JavaScript chạy cùng một thời điểm trên cùng event loop. Trong môi trường multi-thread, worker threads hoặc nhiều process, còn có thêm đồng bộ bộ nhớ, shared memory và process isolation.

**Quy tắc:** dữ liệu theo request/actor/operation nên được truyền tường minh trong input/context của invocation, không lưu trong field mutable của singleton.

### 2.2. Immutable là cách giảm nhu cầu khóa

Một config object immutable, một formatter không giữ state, hoặc một adapter chỉ giữ reference đến pool thread-safe thường dễ chia sẻ hơn một object có nhiều field mutable. Tuy nhiên `Object.freeze()` trong JavaScript chỉ đóng băng nông; nó không biến một nested `Map`, client hoặc resource thành thread-safe.

Không thể kết luận “readonly TypeScript là immutable runtime”. TypeScript `readonly` chủ yếu là ràng buộc ở compile time; object được tham chiếu từ nơi khác vẫn có thể bị mutate nếu alias cho phép.

## 3. Composition root quyết định object graph và ownership

Composition root là **điểm lắp ráp**: nó tạo concrete infrastructure, inject vào application và tạo adapter đầu vào. Nó không phải nơi đặt business policy, và không nên biến thành một service locator để mọi class tự tìm dependency.

~~~mermaid
flowchart TB
  subgraph BOOT["Composition Root / Application Host"]
    CFG["Validated Runtime Config"]
    FACTORY["Infrastructure Factories"]
    CONTAINER["DI Container / Explicit Wiring"]
    LIFECYCLE["Start / Stop / Dispose"]
  end
  subgraph SHARED["Application-scoped"]
    POOL["DB Pool"]
    HTTP["HTTP Client"]
    CLOCK["Clock"]
    READER["Stateless SQL Adapter"]
  end
  subgraph REQUEST["Request Scope"]
    AUTH["Verified Actor"]
    CTRL["HTTP Controller"]
    UC["Use Case Instance / Invocation"]
  end
  subgraph TX["Transaction Scope"]
    SESSION["Pinned DB Session"]
    REPO["Transaction-bound Repository"]
  end
  CFG --> FACTORY
  FACTORY --> CONTAINER
  CONTAINER --> POOL
  CONTAINER --> HTTP
  CONTAINER --> CLOCK
  CONTAINER --> READER
  CONTAINER --> CTRL
  CTRL --> AUTH
  CTRL --> UC
  UC --> READER
  UC --> SESSION
  SESSION --> REPO
  LIFECYCLE --> POOL
  LIFECYCLE --> HTTP
~~~

Sơ đồ là mô hình khái niệm. Trong một ứng dụng đọc đơn giản, use case không cần transaction scope; trong một command cần nhiều thay đổi nguyên tử, transaction host tạo scope riêng. DI container chỉ là một cách thực hiện wiring; constructor injection tường minh cũng hoàn toàn hợp lệ.

### 3.1. Explicit wiring làm lifetime dễ nhìn

~~~ts
// infrastructure/bootstrap/build-application.ts
const config = loadRuntimeConfig(environment);
const pool = createOrdersPool(config.database);
const httpClient = createHttpClient(config.http);
const clock = new SystemClock();

const orderReader = new PgOrderSummaryReader(pool);
const listOrders = new ListMyOrders(orderReader);

const verifier = new JwtActorVerifier(config.auth);
const server = createHttpServer({
  listOrders,
  verifier,
});

return {
  server,
  async stop() {
    await server.stopAcceptingAndDrain();
    await pool.end();
    await httpClient.close();
  },
};
~~~

Ví dụ này cho thấy:

- Config được validate trước khi tạo dependency.
- Pool và HTTP client được tạo một lần theo application host.
- Adapter stateless nhận pool qua constructor.
- Use case nhận application port, không nhận pool.
- Host giữ quyền sở hữu để đóng tài nguyên khi shutdown.

`SystemClock` là object thuần; nó có thể được tạo một lần hoặc dùng implementation stateless khác. Không cần ép mọi dependency phải đăng ký vào DI container nếu constructor wiring đã đủ rõ.

### 3.2. Composition root không phải service locator

Sai:

~~~ts
class ListMyOrders {
  async execute(input: Input) {
    const reader = GlobalContainer.resolve("OrderSummaryReader");
    return reader.read(input);
  }
}
~~~

Use case tự hỏi global container để lấy dependency khiến dependency **ẩn khỏi constructor và contract**, unit test phải cấu hình container và application biết cơ chế DI. Đúng hơn:

~~~ts
class ListMyOrders {
  constructor(private readonly reader: OrderSummaryReader) {}
}
~~~

Composition root resolve `OrderSummaryReader` concrete rồi inject. Container có thể được dùng ở **composition root**, không nên trở thành API truy cập tùy ý trong domain/application.

## 4. Dependency lifetime theo scope thực tế

### 4.1. Application/process scope

Dùng cho object:

- Được tạo một lần và tái sử dụng trong process.
- Không chứa state gắn với một request cụ thể.
- Thread-safe/concurrent-safe theo contract hoặc có synchronization đúng.
- Có một owner rõ ràng cho disposal/shutdown nếu giữ tài nguyên.

Ví dụ: immutable config, DB pool, stateless SQL adapter, HTTP client dùng chung, clock, metrics exporter.

**Application-scoped không có nghĩa tồn tại mãi mãi.** Nó tồn tại trong một application host/process; khi host dừng, owner phải đóng các resource.

### 4.2. Request scope

Mỗi HTTP request có thể có:

- Correlation/request ID.
- Verified actor và tenant context.
- Request-local DataLoader/cache.
- Một số handler có state ngắn hạn.
- Cancellation/deadline của request.

Không phải mọi use case phải được tạo mới theo request. Một interactor stateless có thể là singleton; **input và actor vẫn được truyền riêng mỗi lần execute**. Request scope hữu ích khi một nhóm adapter thật sự cần cùng request context, nhưng không phải lý do để lưu actor vào global.

### 4.3. Transaction scope

Một transaction scope thường gồm:

- Một pinned DB connection/client.
- Scoped repository dùng cùng session.
- Transaction metadata/isolation/cancellation.
- Một vòng đời kết thúc khi commit/rollback.

Không để transaction-scoped repository sống lâu hơn transaction. Không trả session hoặc ORM transaction client trong output DTO. Không dùng cùng transaction client cho hai request.

### 4.4. Job/message scope

Background worker không có HTTP request, nhưng mỗi job vẫn có một **execution scope**:

- Job ID, tenant/service actor đã xác minh.
- Idempotency key và retry attempt.
- Repository/gateway cần cho job.
- Transaction scope khi cập nhật trạng thái + outbox.

Tạo scope cho **mỗi message/job** giúp state không rò giữa các job. Một singleton worker host có thể nhận nhiều job đồng thời nếu các handler và dependency của nó được thiết kế thread-safe; scope không nhất thiết có nghĩa xử lý tuần tự.

### 4.5. Transient scope

Transient hữu ích cho mapper/validator thuần, nhưng nếu object transient implement `IDisposable`/`AsyncDisposable` hoặc giữ native handle, DI container/caller phải biết **ai sở hữu và dispose**. Một object mới mỗi lần resolve không tự bảo đảm không leak.

## 5. Captive dependency: dependency ngắn hạn bị giữ bởi object sống lâu

**Captive dependency** xảy ra khi một object có lifetime dài giữ reference tới object có lifetime ngắn hơn, khiến object ngắn hạn bị “bắt giữ” và tái sử dụng ngoài scope hợp lệ.

~~~ts
// Sai về lifetime.
class SingletonOrderService {
  constructor(
    private readonly requestContext: RequestContext,
    private readonly transactionRepository: TxOrderRepository,
  ) {}
}
~~~

Nếu `SingletonOrderService` được tạo một lần:

- `RequestContext` của request đầu tiên có thể bị dùng cho request tiếp theo.
- `TxOrderRepository` có thể giữ transaction client đã commit/release.
- Scope của DI container không còn ý nghĩa vì dependency đã thoát ra ngoài.

### 5.1. Cách sửa

**Cách 1: truyền dữ liệu theo invocation**

~~~ts
class ListMyOrders {
  constructor(private readonly reader: OrderSummaryReader) {}

  execute(input: { actor: VerifiedActor; limit: number }) {
    return this.reader.readForCustomer({
      tenantId: input.actor.tenantId,
      customerId: input.actor.customerId,
      limit: input.limit,
    });
  }
}
~~~

Interactor có thể được chia sẻ nếu nó stateless; actor thuộc invocation.

**Cách 2: tạo transaction scope bên trong operation**

~~~ts
class ReserveOrder {
  constructor(private readonly uow: ReservationUnitOfWork) {}

  execute(input: ReserveInput) {
    return this.uow.run(async (tx) => {
      // tx và repository sống đúng transaction callback.
      return reserveUsing(tx, input);
    });
  }
}
~~~

UoW application-scoped có thể stateless và tạo transaction client theo mỗi `run()`. Scoped repository chỉ tồn tại trong callback.

**Cách 3: dùng factory/scope factory**

Một singleton có thể giữ factory thread-safe để tạo scoped object đúng lúc, thay vì giữ chính scoped object. Nhưng factory không nên biến thành service locator tùy tiện; chữ ký factory phải thể hiện scope và owner.

### 5.2. Container validation

Một số DI container có thể phát hiện singleton phụ thuộc scoped service khi validate object graph. Bật chế độ validate scope/lifetime nếu framework hỗ trợ. Tuy nhiên container không thể phát hiện mọi trường hợp:

- Một singleton lưu request data vào static field.
- Một object nhận scoped dependency qua callback/closure rồi giữ lại.
- Một transaction client được capture trong background task.
- Một cache singleton lưu kết quả theo tenant nhưng thiếu tenant trong key.

Vì vậy cần cả static review, architecture tests và concurrency tests.

## 6. Thread safety của dependency: các kiểu state và cách xử lý

### 6.1. Stateless

Một adapter chỉ nhận input, gọi port/driver và trả output, không lưu dữ liệu invocation vào field:

~~~ts
class PgOrderReader implements OrderSummaryReader {
  constructor(private readonly pool: Pool) {}

  async readForCustomer(query: OrderSummaryQuery) {
    const result = await this.pool.query(SQL, [
      query.tenantId,
      query.customerId,
      query.limit,
    ]);
    return result.rows.map(mapOrder);
  }
}
~~~

Nếu driver pool hỗ trợ concurrent queries, adapter có thể dùng chung. Nó không được thêm `this.currentTenant = query.tenantId`.

### 6.2. Immutable shared state

Runtime config, routing table bất biến hoặc policy snapshot có thể được chia sẻ. Khi cần cập nhật, tạo **snapshot mới** rồi thay reference bằng cơ chế atomic/safe theo runtime, thay vì mutate nhiều field giữa lúc request đọc.

### 6.3. Mutable shared state

Cache, counters, in-memory queue và rate limiter có thể được chia sẻ nhưng cần:

- Cơ chế synchronization/atomic operation đúng nền tảng.
- Phạm vi key gồm tenant/user khi dữ liệu phụ thuộc quyền.
- TTL/invalidation và giới hạn bộ nhớ.
- Hành vi khi nhiều process/instance cùng chạy (in-memory lock không đồng bộ xuyên process).

Không dùng `Map` singleton làm nguồn sự thật về inventory hoặc balance trong ứng dụng nhiều instance nếu không có consistency protocol phù hợp.

### 6.4. Per-request mutable state

Request-specific context nên là object mới theo request hoặc value bất biến được truyền qua các hàm. Không để `currentUser`, `currentLocale`, `currentTenant` trong singleton.

Nếu framework cung cấp AsyncLocalStorage/ambient context, nó có thể giúp truy cập correlation ID trong logging, nhưng cần hiểu:

- Context propagation qua Promise, callback và worker boundary.
- Context không tự xác thực actor.
- Không được truyền context sang background job như một credential đáng tin nếu chưa xác minh.
- Không giữ reference của request scope sau khi request hoàn tất.
- Dùng ambient context cho metadata phù hợp, không thay thế dependency injection và input contract.

### 6.5. Synchronization không phải thuốc chữa mọi lifetime sai

Có thể đặt mutex quanh một singleton mutable, nhưng điều đó không biến transaction client của request A thành resource hợp lệ cho request B. Trước khi thêm lock, hỏi xem state có nên được chia sẻ hay nên tạo theo scope. **Cô lập state đúng lifetime thường đơn giản và an toàn hơn đồng bộ một state dùng chung không cần thiết.**

## 7. DB pool và transaction client có lifetime khác nhau

Đây là ví dụ dễ nhầm:

| Đối tượng | Lifetime | Chia sẻ? | Owner |
| --- | --- | --- | --- |
| `Pool` | Application/process | Nhiều request có thể acquire đồng thời theo driver contract. | Composition root/application host. |
| `PoolClient` cho một query/transaction | Operation/transaction | Không chia sẻ cho request khác. | Adapter/transaction host. |
| `TxOrderRepository` giữ `PoolClient` | Transaction scope | Chỉ dùng trong transaction đó. | UoW callback. |
| `PgOrderSummaryReader` giữ `Pool` | Application scope nếu stateless. | Có thể dùng đồng thời. | Composition root. |

Một pool thread-safe không làm cho từng connection/session trong pool được phép dùng tùy ý từ nhiều transaction. Pool quản lý cấp phát; transaction host quản lý **một session được pin** trong suốt transaction.

### 7.1. Ví dụ transaction scope

~~~ts
interface TransactionScope {
  readonly orders: TxOrderRepository;
  readonly inventory: TxInventoryRepository;
}

interface UnitOfWork {
  run<T>(work: (scope: TransactionScope) => Promise<T>): Promise<T>;
}

class PgUnitOfWork implements UnitOfWork {
  constructor(private readonly pool: Pool) {}

  async run<T>(
    work: (scope: TransactionScope) => Promise<T>,
  ): Promise<T> {
    const client = await this.pool.connect();
    try {
      await client.query("BEGIN");
      const scope = createScopedRepositories(client);
      const result = await work(scope);
      await client.query("COMMIT");
      return result; // Chỉ trả sau commit.
    } catch (error) {
      try {
        await client.query("ROLLBACK");
      } catch {
        // Ghi nhận rollback failure/unknown outcome an toàn.
      }
      throw error;
    } finally {
      client.release();
    }
  }
}
~~~

Đây là **skeleton giảng dạy**; production implementation cần phân biệt lỗi BEGIN/statement/COMMIT/ROLLBACK, đặc biệt trạng thái commit chưa chắc chắn khi mất ACK. Nhưng lifetime quan trọng đã rõ: pool được chia sẻ; client, scope và repositories được tạo trong `run()` và kết thúc trong `finally`.

### 7.2. Không để scope thoát khỏi callback

Sai:

~~~ts
let savedScope: TransactionScope | undefined;
await uow.run(async (tx) => {
  savedScope = tx;
});
await savedScope!.orders.findById("O-1"); // Session đã đóng.
~~~

Không trả `TransactionScope` từ use case, không lưu nó vào singleton, không tạo fire-and-forget Promise dùng tx sau khi callback đã resolve. Mọi operation thuộc transaction phải được `await` trước khi callback kết thúc.

## 8. Scope của HTTP request và scope của application service

Một request thường đi qua authentication middleware, controller, use case, repository và presenter. Không phải tất cả đều phải được tạo mới:

~~~mermaid
sequenceDiagram
  participant HOST as Application Host
  participant SCOPE as Request Scope
  participant AUTH as Auth Adapter
  participant UC as Use Case
  participant READER as Shared SQL Adapter
  participant POOL as Shared DB Pool
  HOST->>SCOPE: create scope for request A
  SCOPE->>AUTH: verify credential
  AUTH-->>SCOPE: VerifiedActor A
  SCOPE->>UC: execute(input + actor A)
  UC->>READER: readForCustomer(query A)
  READER->>POOL: acquire/query/release
  POOL-->>READER: rows
  READER-->>UC: projection
  UC-->>SCOPE: result A
  SCOPE-->>HOST: dispose request scope
~~~

Request scope giữ context request; SQL adapter và pool có thể là shared dependencies. Khi request hoàn tất, chỉ resource **thật sự thuộc request** mới dispose; không dispose shared pool trong middleware.

### 8.1. Request context nên nhỏ

~~~ts
export type RequestContext = Readonly<{
  requestId: string;
  actor: VerifiedActor;
  locale: string;
}>;
~~~

Không đặt cả `Pool`, `RuntimeConfig`, toàn bộ `process.env`, raw bearer token hoặc transaction client vào `RequestContext`. Nó là dữ liệu invocation đã được xác minh/chuẩn hóa, không phải túi chứa mọi dependency.

### 8.2. Một use case singleton có thể xử lý nhiều request?

Có, **nếu stateless và các dependency nó giữ có thể dùng đồng thời**:

~~~ts
const useCase = new ListMyOrders(sharedReader);

await Promise.all([
  useCase.execute({ actor: actorA, limit: 20 }),
  useCase.execute({ actor: actorB, limit: 20 }),
]);
~~~

An toàn phụ thuộc vào:

- Interactor không ghi actor vào field.
- `sharedReader` không giữ tenant/user hiện tại.
- Pool/driver hỗ trợ concurrency theo contract.
- Mỗi request có query params riêng và được bind an toàn.
- Output không bị lưu chung trong mutable state.

Nếu một DI container đăng ký use case transient hay scoped cũng có thể hợp lệ, nhưng không giải quyết được lỗi mutable state trong **shared reader**. Hãy kiểm tra toàn bộ object graph, không chỉ lifetime của class ở đầu.

## 9. Scope của background job và message consumer

Một worker singleton có thể chạy hàng chục message đồng thời. Nếu worker giữ `CurrentJob`, `TenantId` hoặc transaction repository trong field, hai message có thể dùng nhầm context.

### 9.1. Tạo execution scope cho mỗi message

~~~ts
interface JobScopeFactory {
  create(): Promise<{
    readonly listOrders: ListMyOrdersInputBoundary;
    readonly reserveOrder: ReserveOrderJobInputBoundary;
    dispose(): Promise<void>;
  }>;
}

interface ReserveOrderJobInputBoundary {
  execute(input: {
    actor: VerifiedActor;
    orderId: string;
  }): Promise<unknown>;
}

type OrderMessage = Readonly<{
  orderId: string;
  tenantId: string;
  producerIdentity: string;
}>;

class OrderMessageHandler {
  constructor(private readonly scopes: JobScopeFactory) {}

  async handle(message: OrderMessage): Promise<void> {
    const scope = await this.scopes.create();
    try {
      const actor = verifyServiceOrTenantActor(message);
      await scope.reserveOrder.execute({
        actor,
        orderId: message.orderId,
      });
    } finally {
      await scope.dispose();
    }
  }
}
~~~

`JobScopeFactory` là abstraction minh họa ở vòng ngoài. Trong thực tế, scope có thể được tạo bằng DI container child scope, factory tường minh hoặc transaction host. Điều quan trọng:

- Một message có context/actor riêng.
- Mọi repository/handler request-bound của message nằm trong scope đó.
- Scope được dispose cả khi handler throw.
- Worker host chỉ chia sẻ dependency đã được thiết kế cho concurrent use.

### 9.2. Retry message tạo invocation mới, không tái sử dụng transaction cũ

Nếu job thất bại và broker redeliver, message attempt mới cần **scope mới**. Không giữ `PoolClient`/transaction từ attempt trước; transaction cũ phải đã rollback/được phân loại. Idempotency key và attempt number được truyền trong message context, còn transaction session được tạo mới cho attempt.

Một retry có thể chạy trên process khác; in-memory cache/lock của process cũ không phải cơ chế dedup xuyên instance. Cần unique constraint, idempotency store hoặc cơ chế broker phù hợp.

### 9.3. Job không được tin tenant từ message nếu message chưa được xác minh

Một message queue là input boundary khác HTTP. Xác thực producer, chữ ký/ACL broker, schema, tenant claim và permission service-to-service cần được xác minh theo kiến trúc. `tenantId` trong JSON không tự trở thành actor đáng tin. Sau xác minh, worker tạo actor/service context riêng và use case vẫn áp dụng business policy.

## 10. DI container và quy tắc captive dependency

DI container có thể quản lý transient/scoped/singleton, nhưng **cú pháp đăng ký không thay thế thiết kế lifetime**.

### 10.1. Ví dụ đăng ký lifetime (minh họa kiểu .NET)

~~~csharp
// Composition root / Program.cs
services.AddSingleton<IRuntimeConfig>(runtimeConfig);
services.AddSingleton<NpgsqlDataSource>(dataSource);
services.AddSingleton<IOrderSummaryReader, PgOrderSummaryReader>();

services.AddScoped<IRequestContext, RequestContext>();
services.AddScoped<IOrderRequestHandler, OrderRequestHandler>();

services.AddTransient<IOrderSummaryMapper, OrderSummaryMapper>();
~~~

Đây là cách viết theo một DI container cụ thể để minh họa lifetime, không phải yêu cầu dùng .NET. Một `NpgsqlDataSource` được thiết kế để chia sẻ theo contract của driver; `IOrderSummaryReader` phải stateless nếu singleton; `IRequestContext` thuộc request scope; mapper thuần có thể transient.

### 10.2. Container nên bắt lỗi singleton giữ scoped service

Một đăng ký nguy hiểm:

~~~csharp
services.AddSingleton<OrderRequestHandler>();
services.AddScoped<IRequestContext, RequestContext>();
~~~

Nếu constructor của singleton nhận `IRequestContext`, object context của scope đầu tiên có thể bị giữ suốt process hoặc container từ chối resolve khi validate scope. Cách sửa:

- Đổi handler thành scoped nếu thật sự cần request context.
- Tốt hơn, truyền `RequestContext`/actor như input method và giữ handler stateless nếu phù hợp.
- Nếu cần tạo scope trong background service, inject `IServiceScopeFactory`, tạo scope cho mỗi job, rồi dispose scope sau khi xử lý.

### 10.3. Không inject `IServiceProvider` vào mọi service

Một service nhận `IServiceProvider` rồi resolve tùy ý:

~~~csharp
public sealed class OrderService(IServiceProvider provider)
{
    public async Task Handle()
    {
        var repository = provider.GetRequiredService<IOrderRepository>();
        // ...
    }
}
~~~

đang dùng service locator trá hình. Dependency không còn rõ trong constructor; scope validation khó phát hiện việc resolve sai; unit test phải dựng container. Hãy inject `IOrderRepository` hoặc một factory có contract cụ thể.

`IServiceScopeFactory`/child-scope factory có thể hợp lệ ở **host/worker boundary**, nơi chính nó chịu trách nhiệm tạo và dispose scope. Không nên đưa service provider chung vào entity hoặc interactor.

### 10.4. Scope nesting không tự tạo transaction nesting

Tạo một child DI scope không đồng nghĩa mở database transaction. Tương tự, mở transaction không đồng nghĩa tạo một HTTP request scope. **DI scope và transaction scope là hai khái niệm khác nhau**; một transaction có thể nằm trong request scope, nhưng mỗi thứ có owner và cleanup riêng.

## 11. Cache và singleton: tenant isolation, invalidation, consistency

Cache thường được đăng ký singleton vì muốn chia sẻ và giảm I/O. Điều đó làm cache trở thành một dependency có **state mutable được nhiều request truy cập**, nên phải định nghĩa key, quyền, TTL và invalidation.

### 11.1. Key cache phải chứa mọi chiều ảnh hưởng kết quả

Sai:

~~~ts
const key = "orders:" + customerId;
~~~

Nếu dữ liệu khác nhau theo tenant, role, locale hoặc policy version, key trên có thể trả nhầm dữ liệu. Một key minh họa:

~~~ts
const key = [
  "order-summary",
  tenantId,
  customerId,
  permissionVersion,
  pageCursor ?? "first",
].join(":");
~~~

Chỉ đưa chiều thật sự ảnh hưởng kết quả vào key; tránh PII rõ ràng trong cache key/log. Nếu cache là shared distributed store, cần namespace, ACL và TTL phù hợp.

### 11.2. Cache không thay authorization

Use case vẫn xác thực actor và quyết định quyền trước khi đọc cache. Cache hit không chứng minh người hiện tại có quyền xem dữ liệu đã cache. Nếu permission bị thu hồi, cần invalidation/version hoặc TTL phù hợp với security requirement.

### 11.3. Thread-safe cache vẫn có thể sai về nghiệp vụ

Một cache có lock hoàn hảo nhưng dùng key thiếu tenant vẫn có thể trả dữ liệu sai người. Một `Map` an toàn về cấu trúc không bảo đảm dữ liệu đúng version hoặc nhất quán giữa nhiều process. **Thread safety bảo vệ truy cập bộ nhớ; authorization và consistency bảo vệ ý nghĩa dữ liệu.**

### 11.4. Single-flight và stampede

Khi cache miss cùng lúc, nhiều request có thể cùng gọi DB/API. Một cơ chế single-flight có thể gộp các request cùng key thành một computation. Nhưng:

- Key vẫn phải chứa scope tenant/authorization thích hợp.
- Promise đang chạy cần timeout/cancellation policy.
- Không giữ kết quả lỗi vô thời hạn.
- Một request hủy không nhất thiết được phép hủy computation dùng chung cho mọi caller.
- Cơ chế in-memory chỉ gộp trong một process, không đồng bộ giữa các instance.

## 12. HTTP client, message producer và các resource dùng chung

### 12.1. HTTP client thường application-scoped

Một HTTP client/pool có thể quản lý keep-alive, TLS session, socket pool và DNS behavior. Tạo mới mỗi request làm mất lợi ích pooling và tăng socket churn. Dùng chung nếu thư viện cam kết thread-safe/concurrent-safe, không lưu per-request headers mutable vào client global.

Sai:

~~~ts
sharedHttpClient.defaults.headers.Authorization =
  "Bearer " + currentUserToken;
await sharedHttpClient.get("/profile");
~~~

Hai request có thể ghi đè header nhau. Thay bằng header/options theo invocation:

~~~ts
await sharedHttpClient.get("/profile", {
  headers: { Authorization: "Bearer " + tokenForThisCall },
});
~~~

Token vẫn không nên log; nếu gọi đối tác bằng service credential, adapter/gateway tự cấp credential phù hợp. Không lưu token end-user trong singleton HTTP client.

### 12.2. Message producer và consumer

Một producer client có thể application-scoped nếu driver cho phép dùng chung; mỗi message payload và correlation ID là dữ liệu invocation. Consumer worker có thể application-scoped nhưng handler/job scope phải tách riêng. Nếu producer/consumer có `close()` hoặc async dispose, composition root/host là owner.

### 12.3. Logger, metrics và tracing

Logger/metrics exporter thường shared. Request ID, actor ID, tenant metadata và span context phải được truyền/propagate đúng invocation. Tránh đặt `currentRequestId` trong field singleton. Không thêm raw secret/token/PII vào structured log chỉ vì logger được chia sẻ.

## 13. Resource disposal và graceful shutdown

Lifetime đúng phải có **điểm kết thúc**. Đối tượng thuần không giữ resource thường không cần dispose; connection pool, socket, timer, consumer, file handle và background task thì cần lifecycle rõ.

### 13.1. Ai dispose dependency?

| Resource | Owner thường gặp | Khi kết thúc |
| --- | --- | --- |
| DI request scope | HTTP host/framework | Sau response/exception và middleware hoàn tất. |
| Transaction client | Transaction/UoW adapter | Sau commit/rollback, kể cả lỗi. |
| DB pool/data source | Composition root/application host | Sau khi ngừng nhận request và drain. |
| HTTP client/socket handler | Application host hoặc gateway factory | Sau khi các request đang chạy hoàn tất. |
| Background consumer | Worker host | Sau khi ngừng polling, xử lý/ack policy xong. |
| Timer/periodic task | Hosted service/application host | Khi cancellation và await task hoàn tất. |
| Transient object thuần | Không cần owner dispose. | Khi không còn reference/GC. |

Không dispose một dependency **chỉ vì bạn đang dùng nó** nếu bạn không sở hữu nó. Ví dụ controller không được `pool.end()` sau mỗi request khi pool do application host sở hữu.

### 13.2. Graceful shutdown có thứ tự

~~~mermaid
flowchart TD
  A["Receive SIGTERM / stop signal"] --> B["Mark app stopping"]
  B --> C["Stop accepting new HTTP requests"]
  C --> D["Stop polling new jobs"]
  D --> E["Drain in-flight requests and jobs"]
  E --> F["Finish or rollback active transactions"]
  F --> G["Close consumers / producers / HTTP clients"]
  G --> H["Close DB pools and other shared resources"]
  H --> I["Exit process"]
~~~

Thứ tự cụ thể phụ thuộc ứng dụng; worker có thể cần ngừng nhận job trước khi drain. Một transaction đang ở giai đoạn commit có thể có trạng thái chưa chắc chắn nếu process bị kill; không tuyên bố tất cả đã rollback chỉ vì shutdown. Hãy có deadline và đối soát/idempotency cho command quan trọng.

### 13.3. Cancellation token không tự rollback mọi thứ

Request abort có thể truyền cancellation signal tới query/network operation nếu driver hỗ trợ. Nhưng cancellation:

- Có thể đến sau khi DB đã commit.
- Có thể chỉ dừng caller chờ, không dừng operation phía server.
- Có thể khiến rollback/cleanup phải chạy trong `finally`.
- Không được truyền sang shared computation/cache fill nếu caller duy nhất hủy nhưng computation còn caller khác.

Cần quy định semantics: **hủy trước khi bắt đầu ghi**, **hủy giữa transaction**, **hủy khi commit đang diễn ra** là các tình huống khác nhau.

### 13.4. Dispose bất đồng bộ phải được await

Sai:

~~~ts
void pool.end();
process.exit(0);
~~~

Process có thể thoát trước khi cleanup hoàn tất. Nên:

~~~ts
await server.stopAcceptingAndDrain();
await worker.stopAndDrain();
await pool.end();
await httpClient.close();
~~~

Nếu dispose một resource lỗi, host cần log an toàn và tiếp tục cleanup các resource khác theo chính sách. Dùng `try/finally` hoặc một lifecycle manager để một lỗi không làm bỏ qua tất cả cleanup phía sau.

## 14. Thread safety ở các runtime khác nhau

### 14.1. Một event loop, nhiều async operation

Trong Node.js, một singleton mutable vẫn có race do interleaving tại `await`, callback và event handler. Không dựa vào “single-thread” để giữ actor/transaction trong field.

### 14.2. Multi-thread process

Trong Java/.NET/Go hoặc worker thread, nhiều thread có thể truy cập object cùng lúc. Nếu dependency giữ mutable shared state, cần synchronization/atomic collections hoặc thiết kế không chia sẻ state. Một `DbContext`/ORM session thường có contract không được dùng đồng thời; phải theo tài liệu framework/driver.

### 14.3. Multi-process / multi-instance

Singleton là **một instance trên mỗi process/container**, không phải một singleton toàn hệ thống. Nếu chạy 20 replicas, có thể có 20 pool, 20 in-memory caches và 20 hosted services. Mutex trong một process không đồng bộ giữa các replicas; distributed lock/cache/queue cần protocol riêng.

### 14.4. Serverless và warm instance

Một serverless execution environment có thể được tái sử dụng cho nhiều invocation hoặc scale thành nhiều instance. Module-level pool có thể tái sử dụng trong một warm instance, nhưng không bảo đảm chỉ có một pool toàn hệ thống. Cần tính connection budget và tuân thủ runtime freeze/thaw/termination semantics.

### 14.5. Đọc contract concurrency của thư viện

Đừng giả định mọi client đều thread-safe:

- Một số HTTP clients/pools được thiết kế chia sẻ; request options vẫn phải riêng.
- Một ORM context/session có thể không hỗ trợ concurrent operations.
- Một transaction connection thường không được dùng bởi nhiều transaction khác nhau.
- Một SDK có thể yêu cầu một client per thread hoặc cung cấp client factory.
- Một cache implementation có thể thread-safe nhưng cache value vẫn mutable.

Lifetime và thread safety phải được quyết định theo **tài liệu driver/framework cụ thể**, rồi kiểm chứng bằng tests/load tests khi cần.

## 15. Quản lý lifetime bằng factory và scope factory

Một dependency application-scoped đôi khi cần tạo object ngắn hạn. Khi đó dùng factory có contract rõ để tạo instance mới trong phạm vi đúng.

### 15.1. Factory cho transaction-bound repository

~~~ts
interface TransactionScope {
  readonly orders: TxOrderRepository;
  readonly inventory: TxInventoryRepository;
}

interface UnitOfWork {
  run<T>(work: (scope: TransactionScope) => Promise<T>): Promise<T>;
}

class ReserveOrderStock {
  constructor(private readonly uow: UnitOfWork) {}

  execute(input: ReserveInput) {
    return this.uow.run(async (tx) => {
      const order = await tx.orders.findInTenant(
        input.orderId,
        input.actor.tenantId,
      );
      if (!order) return { ok: false as const, code: "NOT_FOUND" };

      // Chính sách domain/application tiếp tục ở đây.
      return reserveWithScope(tx, order, input);
    });
  }
}
~~~

`UnitOfWork` là application-scoped nếu nó chỉ giữ một pool/host thread-safe và không giữ transaction hiện tại. Mỗi lần `run()` tạo session mới và repository scoped mới. Không cần đăng ký một singleton `TxOrderRepository` rồi đổi field connection bên trong nó.

### 15.2. Factory cho scope của background job

~~~ts
interface JobExecutionScope {
  readonly handler: OrderJobHandler;
  dispose(): Promise<void>;
}

interface JobExecutionScopeFactory {
  create(): Promise<JobExecutionScope>;
}

class OrderWorker {
  constructor(private readonly scopes: JobExecutionScopeFactory) {}

  async process(message: OrderMessage) {
    const scope = await this.scopes.create();
    try {
      await scope.handler.handle(message);
    } finally {
      await scope.dispose();
    }
  }
}
~~~

Factory là dependency được chia sẻ; **scope trả về là object mới theo job**. Factory phải bảo đảm mọi disposable resource bên trong scope được dispose khi scope đóng, kể cả khi handler lỗi.

### 15.3. Factory không được che một service locator tổng quát

Tốt:

~~~ts
interface ReportJobScopeFactory {
  createForReportJob(): Promise<ReportJobScope>;
}
~~~

Khó kiểm soát:

~~~ts
interface UniversalResolver {
  resolve<T>(name: string): T;
}
~~~

Factory có tên và contract cụ thể thể hiện loại scope cần tạo; resolver chung khiến caller tự chọn tùy tiện dependency và lifetime.

## 16. AsyncLocalStorage và ambient context

Một số ứng dụng Node.js dùng `AsyncLocalStorage` để gắn request ID, trace context hoặc locale vào chuỗi async mà không truyền tham số qua mọi hàm. Cách này có thể hữu ích, nhưng **không phải mặc định thay thế input boundary**.

### 16.1. Dùng ambient context cho metadata phù hợp

Ví dụ khái niệm:

~~~ts
import { AsyncLocalStorage } from "node:async_hooks";

type TraceContext = Readonly<{
  requestId: string;
  traceId: string;
}>;

const traceStorage = new AsyncLocalStorage<TraceContext>();

export function withTrace<T>(
  context: TraceContext,
  work: () => Promise<T>,
): Promise<T> {
  return traceStorage.run(context, work);
}

export function currentTrace(): TraceContext | undefined {
  return traceStorage.getStore();
}
~~~

Trace context giúp logger thêm request ID mà không phải sửa mọi chữ ký method. Nó **không** cấp quyền truy cập order, không chứng minh actor đã xác thực và không nên chứa raw access token hoặc DB connection.

### 16.2. Không để actor authorization phụ thuộc ambient global mơ hồ

Nếu use case âm thầm gọi `currentActor()` từ AsyncLocalStorage:

- Contract `execute(input)` không cho thấy use case cần identity.
- Unit test phải thiết lập ambient context.
- Background job không có HTTP context có thể dùng nhầm fallback.
- Context có thể mất qua worker/process boundary hoặc callback không được propagate như mong muốn.

Truyền `VerifiedActor` qua input boundary làm dependency **hiển thị và kiểm thử được**. Nếu framework bắt buộc ambient context, adapter có thể lấy context và tạo input rõ trước khi gọi use case.

### 16.3. Không capture request scope trong Promise sống lâu

Một background task được tạo trong request có thể capture trace/request context và giữ reference tới object request sau khi response đã kết thúc. Nếu công việc cần tiếp tục sau request, hãy tạo **job payload** chỉ chứa dữ liệu được phép lưu, correlation ID và identity/service authorization phù hợp; tạo job scope mới khi worker xử lý.

## 17. Cancellation, timeout và resource ownership

Cancellation là một phần của lifecycle nhưng không phải mọi dependency đều được hủy giống nhau.

### 17.1. Phân biệt caller cancellation và shared operation cancellation

Một HTTP request gọi một HTTP client singleton:

- Nếu client đang chạy riêng cho request đó, có thể truyền signal của request để hủy operation.
- Nếu request tham gia một single-flight computation dùng chung với request khác, hủy một caller không nên hủy computation của tất cả caller.
- Nếu một background job đã được nhận và có semantics durable, client disconnect không nhất thiết được phép hủy job.

### 17.2. Timeout không phải lifetime

Timeout là giới hạn thời gian cho operation/resource wait; lifetime là phạm vi sống của instance. Một HTTP client application-scoped có thể thực hiện request timeout 2 giây; một DB transaction per-operation có thể có lock timeout 500 ms. Không tạo client mới chỉ để có timeout khác nếu client cho phép request options riêng.

### 17.3. Deadline nên truyền theo invocation

~~~ts
export type ExecutionContext = Readonly<{
  requestId: string;
  deadlineEpochMs: number;
  signal?: AbortSignal;
}>;
~~~

`ExecutionContext` có thể hữu ích nếu use case/gateway cần deadline hoặc cancellation. Nhưng:

- Không chứa mutable singleton state.
- Không dùng `signal` sau khi scope đã đóng.
- Không giả định driver hỗ trợ cancellation nếu chưa xác minh.
- Không trả `AbortSignal` hoặc raw HTTP request trong output DTO.
- Nếu transaction commit đã bắt đầu, kết quả có thể chưa chắc chắn dù caller đã cancel.

## 18. Kiểm thử lifetime và thread safety

Unit test một class riêng lẻ không thể chứng minh object graph được tạo/dispose đúng. Cần kiểm thử ở **application**, **composition root**, **adapter** và **integration/runtime**.

### 18.1. Test interactor không giữ state giữa hai lần gọi

~~~ts
import { strict as assert } from "node:assert";
import { ListMyOrders } from "./list-my-orders";

const calls: Array<{ tenantId: string; customerId: string }> = [];
const reader: OrderSummaryReader = {
  async readForCustomer(query) {
    calls.push({
      tenantId: query.tenantId,
      customerId: query.customerId,
    });
    return [];
  },
};

const useCase = new ListMyOrders(reader); // Có thể là singleton.
const actorA = {
  tenantId: "TENANT-A",
  customerId: "CUSTOMER-A",
  permissions: ["orders:read-own"],
};
const actorB = {
  tenantId: "TENANT-B",
  customerId: "CUSTOMER-B",
  permissions: ["orders:read-own"],
};

await Promise.all([
  useCase.execute({ actor: actorA, limit: 10 }),
  useCase.execute({ actor: actorB, limit: 20 }),
]);

assert.deepEqual(calls, [
  { tenantId: "TENANT-A", customerId: "CUSTOMER-A" },
  { tenantId: "TENANT-B", customerId: "CUSTOMER-B" },
]);
~~~

Test này xác minh interactor truyền input riêng; thứ tự `calls` có thể cần kiểm soát nếu fake có async delay. Mục tiêu là chứng minh không có field `currentActor` dùng chung.

### 18.2. Test tái hiện race condition của mutable singleton

~~~ts
function deferred() {
  let resolve!: () => void;
  const promise = new Promise<void>((r) => { resolve = r; });
  return { promise, resolve };
}

class UnsafeActorReader {
  currentCustomerId = "";
  constructor(private readonly pause: () => Promise<void>) {}

  async read(customerId: string): Promise<string> {
    this.currentCustomerId = customerId;
    await this.pause();
    return this.currentCustomerId;
  }
}

const gate = deferred();
const unsafe = new UnsafeActorReader(() => gate.promise);
const first = unsafe.read("CUSTOMER-A");
const second = unsafe.read("CUSTOMER-B");
gate.resolve();

assert.equal(await first, "CUSTOMER-B"); // Race được tái hiện.
assert.equal(await second, "CUSTOMER-B");
~~~

Test cố ý minh họa lỗi; test thật nên dùng barrier/deferred riêng để kiểm soát thứ tự từng bước. Kết quả đúng của implementation an toàn phải trả A cho request A và B cho request B, vì ID được truyền như giá trị invocation thay vì field mutable.

### 18.3. Test factory tạo scope riêng

~~~ts
let nextScopeId = 0;
let disposed = 0;

const factory: JobExecutionScopeFactory = {
  async create() {
    const id = ++nextScopeId;
    let closed = false;
    return {
      handler: {
        async handle(message: OrderMessage) {
          if (closed) throw new Error("Scope đã đóng");
          assert.equal(message.scopeTestId, id);
        },
      },
      async dispose() {
        if (!closed) {
          closed = true;
          disposed++;
        }
      },
    };
  },
};
~~~

Với hai message đồng thời, kiểm tra factory trả hai scope ID khác nhau và cả hai được dispose sau thành công/lỗi. Không cần test container cụ thể nếu factory là contract rõ.

### 18.4. Test captive dependency bằng DI validation

Nếu container hỗ trợ validate lifetime, dựng một graph sai:

- Singleton handler constructor nhận scoped context.
- Build/resolve container phải fail theo cấu hình validation.

Sau đó đổi handler thành scoped hoặc loại context khỏi constructor và test graph resolve thành công. Đây là test **composition root/DI registration**, không phải test business policy.

### 18.5. Test pool/transaction client lifetime

Một fake pool có bộ đếm:

| Tình huống | Assertion |
| --- | --- |
| Hai request đọc đồng thời. | Pool shared; mỗi query acquire/release theo driver contract. |
| Hai transaction đồng thời. | Hai client/session độc lập. |
| Callback resolve. | COMMIT trước khi `run()` resolve; client release sau đó. |
| Callback throw. | Rollback được thử; client release trong `finally`. |
| Query throw. | Không leak client; error không bị đổi thành `NOT_FOUND`. |
| Scope được dùng sau callback. | Guard từ chối hoặc test chứng minh scope không escape. |
| Shutdown. | Server drain trước pool close; pool end đúng một lần. |

Fake test không chứng minh driver thật thread-safe hay rollback thật. Cần integration test với DB/driver được dùng trong production, nhất là khi dùng transaction context, RLS hoặc pooler.

### 18.6. Load/concurrency test cho shared dependency

Test tải có thể gửi nhiều request khác tenant/actor đồng thời, xen kẽ delay có chủ đích, và kiểm tra:

- Không trả dữ liệu tenant chéo.
- Không dùng nhầm correlation/request context.
- Pool active/waiting không tăng vô hạn.
- Không có connection leak sau request lỗi/cancel.
- Cache key không trùng giữa scope cần tách.
- HTTP headers không bị request khác ghi đè.
- Shutdown/drain không làm resource bị dispose khi operation còn chạy.

Load test cần dữ liệu giả lập và môi trường kiểm soát; không dùng production secrets hoặc dữ liệu cá nhân thật nếu không được phê duyệt.

### 18.7. Test multi-instance và distributed coordination

Nếu một invariant cần được bảo vệ xuyên nhiều process, test một process với mutex không đủ. Hãy chạy nhiều worker/process hoặc integration test trên DB/queue/cache thật để xác minh:

- Unique constraint/conditional update ngăn ghi trùng.
- Distributed lock có lease, expiry và fencing token nếu cần.
- Cache invalidation/consistency đúng khi nhiều replica cùng cập nhật.
- Một process restart không làm mất idempotency/dedup state cần bền vững.

## 19. Refactor lifetime từng bước

Giả sử code hiện tại có singleton `OrderService` giữ `currentUser`, tạo pool trong repository và controller gọi `pool.end()` sau mỗi request. Một lộ trình:

1. **Lập inventory dependency:** class, concrete type, state mutable, external resource, creator, current owner và nơi dispose.
2. **Đánh dấu scope hiện tại:** singleton/transient/request/transaction/job; ghi rõ nơi container/framework tạo instance.
3. **Tìm captive dependency:** singleton giữ scoped service, closure giữ transaction, background task capture request.
4. **Tách input invocation:** chuyển actor, tenant, locale, request ID cần thiết thành parameter/context bất biến.
5. **Làm interactor stateless:** chỉ giữ application ports; không lưu kết quả/actor hiện tại vào field.
6. **Chọn lifetime cho shared adapter:** chỉ singleton khi implementation và mọi dependency con thread-safe/concurrent-safe.
7. **Tách pool khỏi repository state:** pool được tạo ở composition root; stateless repository nhận pool qua constructor.
8. **Tạo transaction scope riêng:** mỗi UoW `run()` acquire client mới, tạo scoped repositories, commit/rollback và release.
9. **Tạo request/job scope nếu cần:** actor, correlation và request-local cache sống đúng invocation.
10. **Đặt factory tại boundary cần tạo scope:** background worker tạo scope mỗi message; không inject service locator vào application.
11. **Làm rõ disposal:** xác định ai dispose request scope, transaction client, pool, HTTP client, consumer, timer.
12. **Thiết kế graceful shutdown:** stop accept/poll, drain, await active work, close shared resources theo thứ tự.
13. **Kiểm tra cache và ambient context:** tenant key, invalidation, AsyncLocalStorage propagation, request context không escape.
14. **Thêm tests:** DI validation, isolation, concurrency, disposal, cancellation, retry, transaction.
15. **Đo runtime:** connection budget, pool waiting, lock duration, memory/cache, socket count và shutdown duration.
16. **Xóa đường cũ:** không còn field `currentUser`, `currentTenant`, `currentTransaction` hoặc pool per request.

### 19.1. Ghi lại lifetime decision

Một bảng decision nhỏ trong ADR có thể đủ:

| Dependency | Lifetime chọn | Thread-safe? | Owner/dispose |
| --- | --- | --- | --- |
| Runtime config | Application | Immutable | Bootstrap, không dispose. |
| DB pool | Application | Theo driver pool contract | Host, `pool.end()`. |
| SQL reader | Application | Stateless; dùng pool | Host/container. |
| Use case | Application hoặc transient | Stateless, ports concurrent-safe | Container/host. |
| Verified actor | Request/invocation | Immutable value | HTTP auth adapter/request. |
| Transaction client | Transaction | Không chia sẻ | UoW adapter. |
| Tx repository | Transaction | Không chia sẻ ngoài scope | UoW callback. |
| Job handler context | Job scope | Tách từng message | Worker scope factory. |
| Cache | Application | Phụ thuộc implementation | Cache host; TTL/invalidation. |

Thêm **giới hạn và giả định**: ví dụ driver pool nào được dùng, số replicas, DI container validation bật hay không, background concurrency, timeout/shutdown deadline. Bảng này giúp người review hiểu quyết định mà không phải đoán từ annotation.

## 20. Những anti-pattern cần nhận diện

| Anti-pattern | Hậu quả | Cách sửa |
| --- | --- | --- |
| Singleton giữ `CurrentActor`. | Rò actor/tenant giữa request. | Truyền actor theo invocation hoặc request scope đúng. |
| Singleton giữ transaction repository. | Dùng session đã đóng/nhầm transaction. | Tạo scoped repository trong UoW callback. |
| Mọi dependency đều transient. | Pool/client/resource bị tạo lặp, leak. | Application-scope resource dùng chung; dispose đúng owner. |
| Mọi dependency đều singleton. | Captive dependency, mutable state bị chia sẻ. | Chọn lifetime theo state/resource. |
| Inject `IServiceProvider` khắp nơi. | Service locator, dependency ẩn. | Constructor injection/factory contract cụ thể. |
| Dùng DI scope như transaction. | Scope không tự BEGIN/COMMIT. | Transaction host riêng, một pinned connection. |
| Fire-and-forget trong transaction. | Callback resolve trước khi I/O xong. | Await mọi operation trước commit. |
| Cache singleton key thiếu tenant. | Trả dữ liệu sai tenant. | Cache key/isolation đúng quyền. |
| Lưu request ID trong logger singleton field. | Trace lẫn request. | Invocation context/AsyncLocalStorage có kiểm soát. |
| Dispose pool trong controller. | Request khác bị hỏng. | Application host sở hữu pool. |
| Không dispose pool/client/consumer. | Connection/socket/thread leak. | Graceful shutdown và async disposal. |
| Dùng một mutex để sửa mọi race. | Chia sẻ state sai scope vẫn tồn tại. | Cô lập state trước; synchronize phần thực sự shared. |
| Singleton worker giữ current job. | Job xử lý song song dùng nhầm tenant/state. | Job scope riêng mỗi message. |
| Giả định singleton là toàn hệ thống. | Cache/lock không đồng bộ giữa replicas. | Phân biệt process scope và distributed coordination. |
| Để request cancellation hủy shared cache fill. | Caller khác bị ảnh hưởng. | Ownership/cancellation policy theo shared operation. |

## 21. Bài tập thực hành

### Bài tập A — Chọn lifetime cho sáu dependency

Một API có `RuntimeConfig`, `Pool`, `PgOrderReader`, `VerifiedActor`, `TxOrderRepository`, `OrderEntity`.

**Yêu cầu:** chọn lifetime và owner phù hợp cho từng đối tượng.

**Gợi ý:** Config/pool/reader stateless có thể application-scoped; actor là request/invocation value; transaction repository chỉ sống trong transaction; entity mutable sống trong một use case/aggregate operation, không chia sẻ giữa command đồng thời.

### Bài tập B — Vì sao singleton không thread-safe?

Một singleton có field `currentTenant`, được set trước mỗi `await`. Hai request chạy cùng lúc và trả dữ liệu chéo tenant.

**Yêu cầu:** mô tả interleaving có thể gây lỗi và sửa chữ ký method.

**Gợi ý:** Truyền tenant như parameter trong query mỗi lần gọi, không giữ field mutable. Event loop vẫn interleave qua await.

### Bài tập C — Captive dependency

`SingletonOrderService` nhận `IRequestContext` scoped trong constructor.

**Yêu cầu:** mô tả hậu quả và hai cách sửa.

**Gợi ý:** Context của một request bị giữ lâu hơn scope; có thể lộ actor. Đổi service thành scoped nếu thật sự cần context, hoặc tốt hơn truyền actor vào method để service stateless.

### Bài tập D — Pool và client khác lifetime

Một transaction host singleton có field `currentClient`. Request A bắt đầu transaction, request B ghi đè field, A commit nhầm client.

**Yêu cầu:** thiết kế lại ownership.

**Gợi ý:** Host giữ pool stateless; mỗi `run()` acquire client local, tạo scope/repository riêng, commit/rollback/release trong `try/finally`. Không dùng shared mutable field.

### Bài tập E — Một use case singleton có xử lý hai actor?

`ListMyOrders` chỉ giữ `OrderSummaryReader` stateless; mỗi `execute` nhận actor/limit riêng.

**Yêu cầu:** điều kiện nào cho phép đăng ký singleton và test nào cần có?

**Gợi ý:** Reader/pool concurrent-safe, interactor không lưu invocation state. Test hai actor/tenant đồng thời và kiểm tra query params/output đúng.

### Bài tập F — Job retry

Worker singleton nhận message A, transaction timeout, broker redeliver A. Developer tái sử dụng `TxOrderRepository` của lần đầu.

**Yêu cầu:** giải thích vì sao sai và đề xuất lifecycle.

**Gợi ý:** Transaction client cũ đã rollback/đóng/unknown; retry cần job scope và transaction mới, idempotency key ổn định và dedup.

### Bài tập G — DI scope và database transaction

Một developer mở child DI scope và tin rằng mọi câu SQL tự động cùng transaction.

**Yêu cầu:** phân biệt hai khái niệm và thiết kế contract.

**Gợi ý:** DI scope quản lý instance lifetime; transaction scope quản lý DB session/atomicity. UoW `run(callback)` tạo pinned client và scoped repositories; DI scope có thể chứa UoW nhưng không thay nó.

### Bài tập H — Cache thread-safe nhưng sai tenant

Cache concurrent-safe dùng key `orders:C-1`; customer C-1 có trong hai tenant.

**Yêu cầu:** vì sao thread safety không giải quyết rò dữ liệu và sửa key.

**Gợi ý:** Key phải gồm tenant và các chiều quyền/version/cursor ảnh hưởng kết quả. Authorization vẫn chạy trước cache read.

### Bài tập I — Dispose đúng owner

Controller gọi `pool.end()` sau mỗi response; request đồng thời khác đang query.

**Yêu cầu:** hậu quả và nơi chuyển cleanup.

**Gợi ý:** Shared pool bị đóng giữa request. Composition root/application host sở hữu pool; controller chỉ dùng adapter, shutdown drain rồi close một lần.

### Bài tập J — AsyncLocalStorage

Use case lấy actor từ `currentActor()` global thay vì input. Unit test cần set ambient context.

**Yêu cầu:** nêu hai vấn đề và vai trò phù hợp của ambient context.

**Gợi ý:** Dependency bị ẩn và test khó; context propagation qua worker/async boundary cần kiểm soát. Dùng ambient cho request ID/trace metadata có thể phù hợp; actor nên được truyền tường minh từ auth adapter.

### Bài tập K — Cancellation trong single-flight

Hai request cùng chờ một cache fill; request A disconnect và hủy Promise dùng chung, khiến B cũng lỗi.

**Yêu cầu:** đề xuất cách quản lý cancellation.

**Gợi ý:** Phân biệt cancellation của caller với lifecycle của computation chia sẻ. Chỉ hủy khi không còn subscriber hoặc computation owner quyết định; áp timeout riêng.

### Bài tập L — Shutdown khi transaction đang commit

Process nhận SIGTERM đúng lúc DB đang xử lý COMMIT nhưng chưa trả ACK.

**Yêu cầu:** shutdown handler nên tuyên bố gì và cần cơ chế nào?

**Gợi ý:** Không khẳng định transaction đã rollback. Drain có deadline, giữ correlation/operation ID, phân loại commit unknown và đối soát/idempotency sau restart.

### Bài tập M — Multi-instance singleton

Ứng dụng có 12 replicas, mỗi process có một singleton in-memory lock.

**Yêu cầu:** lock có bảo vệ tài nguyên dùng chung toàn hệ thống không?

**Gợi ý:** Không. Mỗi process có lock riêng. Cần DB constraint/atomic update, distributed coordination có protocol hoặc resource manager authoritative.

### Bài tập N — Test captive dependency

Container hỗ trợ validate scopes nhưng project chưa bật.

**Yêu cầu:** đề xuất một test registration và một test runtime khác.

**Gợi ý:** Build container với scope validation bật để bắt singleton giữ scoped; thêm concurrency test hai request và disposal test để phát hiện state escape mà container không thể thấy.

### Bài tập O — Transient disposable

Một mapper transient giữ native file handle và container tạo nó nhiều lần nhưng không dispose.

**Yêu cầu:** vì sao transient không tự giải quyết ownership và cần làm gì?

**Gợi ý:** Tạo mới không tự đóng tài nguyên. Caller/container cần scope/ownership rõ và dispose đúng; nếu không cần resource, tách mapper thành object thuần.

## 22. Checklist review scope, thread safety và lifecycle

- [ ] Mỗi dependency có creator, consumer scope và disposer/owner rõ.
- [ ] Lifetime được chọn theo state, resource và concurrency contract, không theo tên class.
- [ ] Singleton chỉ giữ state immutable/stateless hoặc mutable state được bảo vệ rõ.
- [ ] Interactor không lưu actor, tenant, request ID, last result hoặc transaction hiện tại vào field.
- [ ] Request-specific values được truyền theo invocation hoặc request scope có kiểm soát.
- [ ] Singleton không giữ request-scoped hoặc transaction-scoped dependency (captive dependency).
- [ ] DI scope được phân biệt với database transaction scope.
- [ ] Pool/application resource được chia sẻ đúng contract; connection/client/session được scope riêng.
- [ ] Mỗi transaction dùng một pinned connection và release sau commit/rollback.
- [ ] Transaction repository không escape khỏi callback/scope.
- [ ] Không có fire-and-forget I/O chưa await trong transaction hoặc trước dispose.
- [ ] Background job/message có execution scope riêng cho mỗi attempt.
- [ ] Retry tạo transaction mới; idempotency key không bị thay đổi tùy tiện giữa attempts.
- [ ] Cache key chứa tenant/permission/version/cursor cần thiết; cache không thay authorization.
- [ ] HTTP client không mutate default headers theo user request; per-call options riêng.
- [ ] AsyncLocalStorage/ambient context chỉ dùng cho metadata phù hợp và propagation được test.
- [ ] Cancellation/timeout được phân biệt với resource lifetime và trạng thái commit.
- [ ] DI container validate scope/lifetime nếu framework hỗ trợ.
- [ ] Service locator không xuất hiện trong domain/application.
- [ ] Factory/scope factory có contract cụ thể và owner dispose rõ.
- [ ] Multi-process/multi-instance được phân biệt với singleton per process.
- [ ] Distributed locks/cache không bị thay bằng mutex in-memory khi cần coordination xuyên replicas.
- [ ] Application host ngừng nhận request/job trước khi dispose shared resource.
- [ ] In-flight operations được drain/cancel theo deadline và policy.
- [ ] Async disposal được await; lỗi cleanup không làm bỏ qua các resource còn lại.
- [ ] Startup failure cleanup các dependency đã tạo trước đó.
- [ ] Unit tests xác minh invocation state không rò giữa actor.
- [ ] Concurrency tests kiểm tra race ở async interleaving/multi-thread.
- [ ] Job tests kiểm tra scope mới cho retry và disposal cả khi exception.
- [ ] Pool tests kiểm tra acquire/release, transaction pinning và không leak.
- [ ] Integration tests kiểm tra driver/ORM concurrency contract thực tế.
- [ ] Cache tests kiểm tra tenant isolation và invalidation.
- [ ] Shutdown tests xác minh thứ tự drain/dispose và xử lý commit chưa chắc chắn.
- [ ] ADR ghi lifetime, thread safety, owner, limits và assumptions của driver/framework.

## Kết luận

**Composition root không chỉ nối interface với class cụ thể; nó còn quyết định ai sở hữu instance, instance được chia sẻ trong phạm vi nào và khi nào resource kết thúc.** Transient, scoped, singleton, per-operation và per-transaction là những công cụ diễn đạt vòng đời; không có lifetime nào tự động thread-safe. Một singleton stateless có thể phục vụ nhiều request đồng thời, trong khi một singleton giữ actor hoặc transaction client có thể làm rò dữ liệu và phá tính nguyên tử.

Trong Clean Architecture, **domain/application giữ policy và capability**, còn composition root/infrastructure quản lý pool, HTTP client, request/job scope, transaction session, cache, authentication adapter và shutdown. Truyền actor theo invocation, tạo transaction repository trong callback, tạo execution scope cho mỗi job và dispose shared resources theo đúng owner giúp object graph dễ hiểu, dễ kiểm thử và an toàn khi scale.

Thiết kế lifetime tốt phải được kiểm chứng bằng **scope validation, concurrency tests, integration tests với driver thật và shutdown tests**. Đừng suy ra thread safety từ việc code chạy được trên một request; đừng suy ra transaction scope từ một DI child scope; và đừng coi mutex trong một process là đồng bộ toàn hệ thống. Khi mỗi dependency có scope, concurrency contract và owner rõ ràng, composition root giữ được vai trò của nó: lắp ráp chi tiết triển khai mà không kéo framework hoặc mutable runtime state vào lõi nghiệp vụ.
