# Quản lý tài nguyên và vòng đời kết nối tại tầng chịu trách nhiệm kỹ thuật

## 1. Bài toán: nghiệp vụ đúng nhưng tiến trình vẫn có thể không an toàn

Một dịch vụ trên nền tảng học tập có Use Case **GetEnrollment** rất đơn giản: nhận danh tính học viên đã được xác thực, tìm đăng ký khóa học và trả thông tin được phép công bố. Dù thuật toán nghiệp vụ đúng, hệ thống vẫn có thể gặp sự cố nếu:

- Mỗi HTTP request tự tạo một database client hoặc connection pool mới nhưng không đóng.
- Một transaction giữ kết nối rồi ném lỗi, khiến connection không được trả về pool.
- Tiến trình mở cổng HTTP trước khi database và message consumer sẵn sàng, nhận traffic khi phụ thuộc còn lỗi.
- Khi nhận SIGTERM, server đóng database ngay trong lúc request đang thực hiện lệnh ghi.
- Một background worker tiếp tục dùng queue connection sau khi connection đó đã bị đóng.
- Startup lỗi ở tài nguyên thứ ba nhưng hai tài nguyên đã mở trước đó không được dọn dẹp.
- Liveness probe chỉ kiểm tra database: một sự cố database làm nền tảng liên tục khởi động lại ứng dụng, khiến tình hình nặng thêm.

Đây là **trách nhiệm kỹ thuật của lớp Frameworks & Infrastructure**, không phải quy tắc của Domain Entity. **Clean Architecture** dùng Dependency Rule để bảo vệ chính sách khỏi framework, cơ sở dữ liệu và SDK; đồng thời vẫn cần một nơi bên ngoài chịu trách nhiệm **tạo, chia sẻ, giám sát và giải phóng tài nguyên**.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt vòng đời của process, connection pool, connection đang mượn, transaction, request và background worker.
2. Xác định **ai sở hữu tài nguyên và ai được phép đóng nó**, tránh leak và double-close.
3. Thiết kế **composition root** mở các tài nguyên theo thứ tự phụ thuộc và đóng chúng theo thứ tự ngược lại.
4. Đặt **startup, readiness/liveness, graceful shutdown, timeout và signal handling** vào đúng lớp kỹ thuật.
5. Dùng port và Dependency Injection mà không làm Domain/Application import database client, framework lifecycle hook hoặc connection.
6. Kiểm thử startup thất bại, shutdown lặp, request đang xử lý, transaction ném lỗi và mất kết nối.
7. Đưa ra checklist quan sát pool exhaustion, resource leak và sự cố khi triển khai nhiều instance.

## 2. “Tài nguyên” khác gì với một đối tượng nghiệp vụ?

Tài nguyên kỹ thuật là thứ được **cấp phát hoặc đăng ký**, có giới hạn và có thể đòi hỏi một bước đóng/ngừng/giải phóng:

| Tài nguyên | Khi tạo | Khi giải phóng | Người sở hữu hợp lý |
| --- | --- | --- | --- |
| Database connection pool | Khi tiến trình khởi động | Khi dừng tiến trình | Composition root / infrastructure |
| Connection mượn từ pool | Khi thực hiện truy vấn/transaction | Khi hoàn tất, kể cả lỗi | Repository/transaction adapter |
| HTTP server listener | Khi bắt đầu nhận traffic | Khi ngừng nhận traffic | HTTP framework adapter / bootstrap |
| HTTP client/agent có keep-alive | Khi cấu hình outbound adapter | Khi dịch vụ dừng | Infrastructure adapter / bootstrap |
| Redis/queue connection | Khi kết nối cache/broker | Khi worker hoặc service dừng | Infrastructure adapter |
| Background worker/poller | Khi dịch vụ đã đủ phụ thuộc | Sau khi ngừng nhận công việc và kết thúc phần đang xử lý | Worker host / bootstrap |
| Timer/interval hoặc subscription | Khi đăng ký chạy định kỳ | Khi stop/cancel/unsubscribe | Thành phần tạo timer/subscription |
| File stream, socket, cursor | Khi mở một thao tác | Khi thao tác hoàn thành hoặc thất bại | Adapter đang dùng tài nguyên |
| Presenter có trạng thái | Mỗi request | Sau request, do GC quản lý nếu không còn tham chiếu | HTTP adapter/request scope |

**Không phải mọi object cần close().** Domain Entity thuần và một Use Case không giữ trạng thái theo request có thể được tạo một lần rồi tái sử dụng. Ngược lại, một object có field reference đến socket hoặc timer thường cần một lifecycle rõ, ngay cả khi TypeScript không bắt buộc gọi dispose.

### 2.1. Hai quy tắc sở hữu

1. **Bên cấp phát hoặc nhận quyền sở hữu chịu trách nhiệm giải phóng.** Nếu một adapter mượn connection từ pool, adapter phải release nó; adapter không được tự gọi pool.end() vì pool thuộc vòng đời process.
2. **Đóng một lần, theo thứ tự ngược chiều phụ thuộc.** HTTP server và background worker sử dụng database, nên phải ngừng luồng công việc trước khi đóng database.

**Sở hữu không đồng nghĩa sử dụng:** nhiều repository cùng được inject một pool, nhưng không repository nào sở hữu quyền kết thúc pool. Composition root sở hữu pool đó.

### 2.2. Những vòng đời thường bị nhầm

~~~text
Process / application instance
├── PostgreSQL Pool                       [process scope]
│   ├── Connection đang rảnh               [pool quản lý]
│   └── Connection mượn cho transaction    [operation scope]
├── Redis/Broker Client                    [process scope]
├── Background Worker                      [process scope]
│   └── Một job đang xử lý                 [job scope]
└── HTTP Server                            [process scope]
    └── HTTP Request                       [request scope]
        ├── Verified identity             [request scope]
        └── Presenter/View Model           [request scope]
~~~

Một **pool không phải một connection độc quyền**. Tạo pool một lần cho tiến trình và **mượn/trả connection** cho mỗi thao tác là hai hành vi khác nhau. Một transaction phải giữ đúng connection trong phạm vi của nó nhưng không giữ connection đó mãi mãi sau transaction.

## 3. Dependency Rule không có nghĩa Application quản lý kết nối

Trong sơ đồ, mũi tên **A → B** chỉ hướng **mã nguồn A phụ thuộc vào B**.

~~~mermaid
flowchart TB
  subgraph OUTER["Frameworks, adapters và bootstrap"]
    ROOT["Composition Root"]
    SERVER["HTTP Server Lifecycle"]
    HTTP["HTTP Controller"]
    PG["PostgreSQL Pool Resource"]
    REPO["PgEnrollmentLookup Adapter"]
    WORKER["Outbox Worker Lifecycle"]
  end
  subgraph APP["Application"]
    UC["GetEnrollment Use Case"]
    PORT["EnrollmentLookup Port"]
  end
  subgraph DOMAIN["Domain"]
    POLICY["Enrollment access policy / model"]
  end
  ROOT --> SERVER
  ROOT --> PG
  ROOT --> WORKER
  ROOT --> REPO
  ROOT --> UC
  SERVER --> HTTP
  HTTP --> UC
  REPO --> PORT
  REPO --> PG
  UC --> PORT
  UC --> POLICY
~~~

Tại runtime, Controller gọi Use Case, Use Case gọi Repository Port và adapter thực tế truy vấn pool. Đó là **luồng thực thi**, không làm Use Case import module PostgreSQL.

Các nguyên tắc:

- **Domain:** invariant và hành vi nghiệp vụ; không biết SIGTERM, Prisma, pg.Pool, Redis, Node process hoặc DI container.
- **Application:** Use Case, input/output model và outbound port mô tả nhu cầu đọc/ghi; không gọi connect()/end() hay xử lý tín hiệu hệ điều hành.
- **Adapter hạ tầng:** hiện thực port, nắm library và xử lý I/O, lỗi kỹ thuật, timeout, connection release.
- **Composition root / application host:** tạo và sở hữu tài nguyên dài hạn, cấu hình, lắp các adapter, quản lý startup/shutdown.

**Dependency Injection** là truyền implementation vào nơi dùng. **Dependency Inversion** là đặt hợp đồng phía trong để hướng import không đi từ Use Case tới framework. Có DI container không tự bảo đảm resource cleanup hoặc Dependency Rule.

### 3.1. Vì sao không đưa start()/stop() vào Entity hoặc Use Case?

~~~ts
// SAI: Use Case biết vòng đời database.
import { Pool } from "pg";

export class GetEnrollment {
  private readonly pool = new Pool();

  async execute(enrollmentId: string) {
    await this.pool.connect();
    // ...
    await this.pool.end();
  }
}
~~~

Ngoài việc vi phạm Dependency Rule, đoạn trên có nguy cơ:

- Mỗi lần gọi tạo hoặc đóng pool, gây chi phí kết nối và tranh chấp tài nguyên.
- Nhánh lỗi hoặc return sớm có thể bỏ sót release.
- Request thứ hai dùng một pool đã end hoặc mở thêm pool khác.
- Unit test Use Case phải biết PostgreSQL dù mục tiêu chỉ là xác minh chính sách.

Giải pháp: Use Case nhận **EnrollmentLookup port**; pool thuộc infrastructure và được cấu hình ở bootstrap.

## 4. Thiết kế “hợp đồng vòng đời” ở lớp ngoài

Cần một cách thống nhất để khởi động/đóng tài nguyên **kỹ thuật**. Interface quản lý vòng đời dưới đây nằm ở **bootstrap/infrastructure**, không được import bởi Domain hay Application:

~~~ts
// src/bootstrap/managed-resource.ts
export interface ManagedResource {
  readonly name: string;

  /** Sẵn sàng sử dụng hoặc ném lỗi nếu startup thất bại. */
  open(): Promise<void>;

  /** Ngừng và giải phóng; an toàn khi đã mở một phần. */
  close(): Promise<void>;
}
~~~

Đây không phải Repository Port nghiệp vụ. Nó là interface dành cho **application host** để tổ chức tài nguyên và xử lý lifecycle kỹ thuật.

### 4.1. Nguyên tắc bắt buộc

- **Đăng ký cleanup trước khi mở**: open() có thể tạo socket/timer rồi thất bại; vẫn phải có đường close().
- **Mở tuần tự theo dependency** khi bước sau cần bước trước; không bắt buộc khởi động mọi thứ song song.
- **Đóng theo thứ tự ngược**, tiếp tục đóng các tài nguyên còn lại dù một close() ném lỗi.
- **Shutdown idempotent:** hai tín hiệu hoặc hai nhánh lỗi cùng gọi shutdown không được đóng lặp.
- **Không báo READY quá sớm:** chỉ công bố sẵn sàng khi phụ thuộc bắt buộc và listener/worker theo vai trò đã hoạt động.
- **Không dùng sleep cố định** thay cho sự kiện “đã kết nối” hoặc “worker đã dừng”.

### 4.2. Resource registry có cleanup ngược chiều

~~~ts
// src/bootstrap/resource-registry.ts
import type { ManagedResource } from "./managed-resource";

export class ResourceRegistry {
  private readonly resources: ManagedResource[] = [];
  private closing: Promise<void> | undefined;

  async open(resource: ManagedResource): Promise<void> {
    if (this.closing) {
      throw new Error("RESOURCE_REGISTRY_IS_CLOSING");
    }

    // Ghi nhận trước khi gọi open để cleanup được cả partial start.
    this.resources.push(resource);
    await resource.open();
  }

  close(): Promise<void> {
    if (this.closing) return this.closing;

    this.closing = (async () => {
      const errors: unknown[] = [];
      for (let i = this.resources.length - 1; i >= 0; i--) {
        try {
          await this.resources[i].close();
        } catch (error) {
          errors.push(error);
        }
      }

      if (errors.length > 0) {
        throw new AggregateError(
          errors,
          "RESOURCE_SHUTDOWN_FAILED",
        );
      }
    })();
    return this.closing;
  }
}
~~~

Ví dụ giả định **bootstrap mở tài nguyên tuần tự** và không có lời gọi open() mới khi shutdown bắt đầu. Nếu hệ thống chủ động startup song song, registry cần quản lý các lần open đang chạy và ngăn race giữa open/close. Một registry nhỏ không nên bị quảng cáo là đã xử lý mọi trường hợp cạnh tranh khi bản thân nó chưa có cơ chế đó.

**Tại sao giữ Promise đóng?** Nếu SIGTERM và một lỗi fatal cùng kích hoạt shutdown, cả hai sẽ nhận **cùng một Promise**. Kết nối không bị close hai lần và các caller quan sát chung kết quả.

**Tại sao tiếp tục đóng khi có lỗi?** Một Redis client đóng lỗi không được làm application bỏ qua pool PostgreSQL hay HTTP server. Lỗi cleanup được gom lại để log và đánh dấu shutdown không thành công.

## 5. Tình huống xuyên suốt: một HTTP API tra cứu đăng ký

Ta sẽ lắp ghép dịch vụ có:

- **GetEnrollment** thuộc Application, kiểm tra dữ liệu đã nhận và đọc thông tin đăng ký của học viên trong tenant.
- **EnrollmentLookup** là outbound port Application cần.
- **PgEnrollmentLookup** hiện thực port bằng một PostgreSQL pool.
- **HttpServerResource** nhận request và quản lý listener.
- **OutboxWorkerResource** (mở rộng) dùng pool và broker để xử lý sự kiện.
- **ResourceRegistry** và composition root quyết định thứ tự mở/đóng.

Quy tắc truy cập: một học viên chỉ được xem đăng ký của chính mình trong tenant được xác thực. Ngữ cảnh danh tính được kiểm tra ở inbound auth boundary; tầng lưu trữ cần **scope truy vấn theo tenant và learner**.

### 5.1. Application định nghĩa port thuần

~~~ts
// src/application/enrollment-lookup.ts
export type EnrollmentView = Readonly<{
  enrollmentId: string;
  courseId: string;
  status: "PENDING" | "CONFIRMED";
}>;

export type VerifiedActor = Readonly<{
  tenantId: string;
  learnerId: string;
}>;

export interface EnrollmentLookup {
  findVisibleTo(input: Readonly<{
    enrollmentId: string;
    actor: VerifiedActor;
  }>): Promise<EnrollmentView | null>;
}
~~~

Không có Pool, Socket, Request, Response, Client hoặc close() trong port này. Nó chỉ mô tả **hành vi ứng dụng cần**; nơi sử dụng không cần biết pool được tạo từ đâu và khi nào sẽ đóng.

### 5.2. Use Case chỉ quan tâm mục tiêu ứng dụng

~~~ts
// src/application/get-enrollment.ts
import type {
  EnrollmentLookup, EnrollmentView, VerifiedActor,
} from "./enrollment-lookup";

export class GetEnrollment {
  constructor(private readonly lookup: EnrollmentLookup) {}

  async execute(input: {
    enrollmentId: string;
    actor: VerifiedActor;
  }): Promise<EnrollmentView | null> {
    if (
      !input ||
      typeof input.enrollmentId !== "string" ||
      !input.enrollmentId.trim() ||
      !input.actor ||
      typeof input.actor.tenantId !== "string" ||
      !input.actor.tenantId.trim() ||
      typeof input.actor.learnerId !== "string" ||
      !input.actor.learnerId.trim()
    ) {
      throw new Error("INVALID_GET_ENROLLMENT_INPUT");
    }

    return this.lookup.findVisibleTo({
      enrollmentId: input.enrollmentId,
      actor: {
        tenantId: input.actor.tenantId,
        learnerId: input.actor.learnerId,
      },
    });
  }
}
~~~

**Lưu ý phân quyền:** Application chỉ được gọi với VerifiedActor được auth boundary **xác minh thật**. TypeScript chỉ biểu diễn contract; không xác minh token. Trong hệ thống phức tạp, Application còn phải kiểm tra role/policy của thao tác và ownership từ dữ liệu trả về. Repository scope theo tenant/learner là một lớp phòng vệ quan trọng, không được thay bằng việc frontend ẩn nút xem.

## 6. PostgreSQL pool là tài nguyên của tiến trình

Ví dụ dùng thư viện **pg (node-postgres)** ở adapter. Tham số cấu hình được kiểm tra ở composition root trước khi truyền vào; credential không được đặt trực tiếp trong mã nguồn.

~~~ts
// src/adapters/db/postgres-resource.ts
import { Pool } from "pg";
import type { ManagedResource } from "../../bootstrap/managed-resource";

export type PostgresConfig = Readonly<{
  connectionString: string;
  maxConnections: number;
}>;

export class PostgresResource implements ManagedResource {
  readonly name = "postgres";
  readonly pool: Pool;
  private closed = false;

  constructor(config: PostgresConfig) {
    this.pool = new Pool({
      connectionString: config.connectionString,
      max: config.maxConnections,
      connectionTimeoutMillis: 3000,
      idleTimeoutMillis: 10000,
      application_name: "learning-enrollment-api",
    });

    // Connection idle bị lỗi có thể phát error; phải có listener.
    this.pool.on("error", (_error) => {
      // Gửi tới logger/metrics đã làm sạch, không in connection URL.
      // Tùy loại lỗi có thể đánh dấu degraded hoặc trigger shutdown.
    });
  }

  async open(): Promise<void> {
    // Kiểm tra có thể mượn connection và thực hiện truy vấn tối thiểu.
    const client = await this.pool.connect();
    try {
      await client.query("SELECT 1");
    } finally {
      client.release();
    }
  }

  async close(): Promise<void> {
    if (this.closed) return;
    this.closed = true;
    // Không gọi khi còn thao tác mượn connection chưa hoàn tất.
    await this.pool.end();
  }
}
~~~

Đây là ví dụ **Node.js + pg**; chi tiết API cần được xác nhận theo phiên bản thư viện sử dụng. Các thuộc tính **max**, **connectionTimeoutMillis** và **idleTimeoutMillis** là lựa chọn minh họa, không phải cấu hình phù hợp cho mọi tải thực tế.

**Phân biệt open với mỗi truy vấn:** pool có thể tạo connection theo nhu cầu. open() ở đây kiểm tra kết nối ban đầu rồi **trả connection về pool**. Adapter query về sau tự mượn connection khi cần. Không mở một connection cố định để chia sẻ giữa mọi request.

### 6.1. Tính toán ngân sách pool theo số instance

Nếu một deployment có nhiều process/replica:

\[
\text{Kết nối ứng dụng tối đa} \approx \text{số replica} \times \text{maxConnections mỗi pool} \times \text{số pool mỗi replica}
\]

Giả sử có 6 replica, mỗi replica dùng một pool tối đa 12 connection, ứng dụng có thể yêu cầu **tối đa 72 connection** chỉ từ các replica đó. Còn phải dự phòng kết nối của migration, admin, worker, tác vụ nền và các dịch vụ khác.

**Ví dụ 72 không phải khuyến nghị cấu hình.** Cần kiểm tra giới hạn database, đặc tính query, thời gian giữ transaction, số replica khi autoscaling, connection proxy/pooler và lưu lượng thực trước khi chọn giá trị.

### 6.2. Pool exhaustion có thể đến từ leak hoặc công việc quá dài

| Triệu chứng | Nguyên nhân có thể | Cách kiểm chứng |
| --- | --- | --- |
| Số connection đang mượn tăng mãi | Thiếu release ở nhánh lỗi | Instrument acquire/release, leak test |
| Pending acquire requests tăng | Pool max thấp hoặc truy vấn lâu | Pool waiting count, query duration |
| DB connection count tăng theo request | Tạo Pool/PrismaClient mỗi request | Kiểm tra composition root và metrics |
| Transaction giữ lock lâu | Network call hoặc sleep trong transaction | Tracing transaction, pg_stat_activity |
| Shutdown treo | Còn client chưa release hoặc worker tiếp tục tạo việc | Drain metrics, resource ownership |

Tăng kích thước pool có thể làm triệu chứng giảm tạm thời nhưng **không chữa leak**. Cần đo đúng phần nào đang giữ connection và vì sao.

## 7. Repository Adapter chỉ dùng pool, không sở hữu pool

~~~ts
// src/adapters/db/pg-enrollment-lookup.ts
import type { Pool } from "pg";
import type {
  EnrollmentLookup, EnrollmentView,
} from "../../application/enrollment-lookup";

type EnrollmentRow = {
  id: string;
  course_id: string;
  status: string;
};

export class PgEnrollmentLookup implements EnrollmentLookup {
  constructor(private readonly pool: Pool) {}

  async findVisibleTo(input: {
    enrollmentId: string;
    actor: { tenantId: string; learnerId: string };
  }): Promise<EnrollmentView | null> {
    const result = await this.pool.query<EnrollmentRow>(
      [
        "SELECT id, course_id, status",
        "FROM enrollments",
        "WHERE id = $1 AND tenant_id = $2 AND learner_id = $3",
        "LIMIT 1",
      ].join(" "),
      [
        input.enrollmentId,
        input.actor.tenantId,
        input.actor.learnerId,
      ],
    );

    const row = result.rows[0];
    if (!row) return null;
    if (row.status !== "PENDING" && row.status !== "CONFIRMED") {
      throw new Error("UNSUPPORTED_ENROLLMENT_STATUS");
    }

    return {
      enrollmentId: row.id,
      courseId: row.course_id,
      status: row.status,
    };
  }
}
~~~

Adapter biết SQL, **placeholder $1/$2/$3** và cách đặt tên cột. Use Case chỉ nhận EnrollmentView. Đoạn code giả định bảng enrollments có các trường đã nêu; khi áp dụng cần kiểm tra schema thật và validation ID ở inbound adapter.

**Tại sao không có close() ở PgEnrollmentLookup?** Nó **mượn một pool** được sở hữu bởi PostgresResource; nếu repository gọi pool.end(), những repository và request khác sẽ mất kết nối. Nếu adapter tự tạo resource riêng, nó có thể cần một ManagedResource tương ứng; trong ví dụ này nó không sở hữu tài nguyên.

### 7.1. Tạo Pool per request là anti-pattern

~~~ts
// SAI: tạo pool trong mỗi handler và không có vòng đời rõ.
app.get("/enrollments/:id", async (req, res) => {
  const pool = new Pool({ connectionString: process.env.DATABASE_URL });
  const row = await pool.query("SELECT ...");
  res.json(row.rows[0]);
  // Không end pool, tài nguyên tích lũy.
});
~~~

Một code review tốt cần hỏi: **Ai tạo pool này? Ai đóng? Nếu dòng query ném lỗi thì còn đường cleanup không?** Với pool process-scoped, câu trả lời phải nằm ở bootstrap/application host.

## 8. Connection mượn cho transaction: luôn release

Một transaction nhiều câu lệnh phải chạy trên **cùng connection**, không gọi pool.query() riêng rẽ cho từng câu lệnh rồi tưởng chúng thuộc cùng transaction.

~~~ts
// src/adapters/db/with-transaction.ts
import type { Pool, PoolClient } from "pg";

export async function withTransaction<T>(
  pool: Pool,
  operation: (tx: PoolClient) => Promise<T>,
): Promise<T> {
  const client = await pool.connect();
  let discard = false;

  try {
    await client.query("BEGIN");
    const result = await operation(client);
    await client.query("COMMIT");
    return result;
  } catch (error) {
    try {
      await client.query("ROLLBACK");
    } catch (rollbackError) {
      // Không trả connection nghi hỏng về pool để tái sử dụng.
      discard = true;
      throw new AggregateError(
        [error, rollbackError],
        "TRANSACTION_AND_ROLLBACK_FAILED",
      );
    }
    throw error;
  } finally {
    // release(true): loại connection khỏi pool khi có lỗi rollback.
    client.release(discard);
  }
}
~~~

**Giới hạn cần hiểu:** lỗi mạng ở thời điểm COMMIT có thể làm **kết quả commit không rõ**. Việc thử ROLLBACK sau lỗi không chứng minh database chưa commit. Với các thao tác không được lặp, cần idempotency key/đối soát theo nghiệp vụ; không tự retry mù. Mã ví dụ giải quyết **quyền sở hữu và release connection**, không giả vờ giải quyết toàn bộ semantics của giao dịch phân tán.

### 8.1. Sai phạm vi: một connection chia sẻ giữa hai request

~~~ts
// SAI: một adapter singleton giữ transaction client đang chạy.
class UnsafeEnrollmentRepository {
  private currentTransactionClient?: PoolClient;

  setCurrentTransaction(client: PoolClient) {
    this.currentTransactionClient = client;
  }

  // Request B có thể ghi đè client của request A.
}
~~~

Transaction client là tài nguyên **scope theo một transaction**, không đặt trong field mutable của một singleton dùng chung. Hãy truyền client qua callback hoặc tạo transaction-scoped adapter; không rò rỉ client ra Domain/Application.

### 8.2. Transaction callback nên ngắn và có deadline

Không nên:

- Gọi payment API, gửi email hoặc chờ message broker bên trong database transaction.
- Chạy batch dài hàng phút trong một transaction mở nếu không có yêu cầu thực sự.
- Đặt sleep/retry mạng ở giữa các câu lệnh đang giữ lock.
- Đóng pool trong catch của một thao tác duy nhất.

Nếu cần ghi database rồi phát thông điệp đáng tin, dùng **transactional outbox**: ghi event vào cùng database transaction, worker phát sau commit và hỗ trợ idempotent consumer.

## 9. Cache, broker và HTTP client: cùng nguyên tắc sở hữu

Không chỉ database mới cần lifecycle. Redis, RabbitMQ/Kafka client, HTTP keep-alive agent, gRPC channel và connection tới object storage cũng có chi phí tài nguyên và khả năng lỗi.

| Tài nguyên | Kết nối lúc nào? | Khi ngừng? | Điểm cần theo dõi |
| --- | --- | --- | --- |
| Redis cache connection | Trong startup khi cache là phụ thuộc bắt buộc; hoặc lazy theo policy | Sau khi các job/request dùng cache đã dừng | Reconnect state, command timeout, queue depth |
| Message broker producer | Khi worker/service chuẩn bị phát message | Sau khi producer đã flush hoặc có cơ chế retry bền vững | Pending publish, confirm, retries |
| Message broker consumer | Sau khi phụ thuộc xử lý sẵn sàng | Ngừng nhận message, xử lý xong hoặc NACK job đang chạy | In-flight messages, ACK/NACK, redelivery |
| HTTP client/connection agent | Khi tạo outbound adapter/host | Khi service shutdown nếu client sở hữu socket/agent | Connection reuse, request timeout, idle sockets |
| File handle/stream | Khi mở file xuất báo cáo | Sau thao tác, kể cả khi lỗi | Close count, open descriptors |
| Timer/subscription | Khi bắt đầu scheduler/consumer | Cancel và chờ callback đang chạy dừng | Timer count, unhandled rejection |

### 9.1. Redis Resource: minh họa adapter riêng

Giả sử dùng thư viện **redis** với client hỗ trợ connect()/quit(). API đóng kết nối khác nhau giữa các phiên bản thư viện, vì vậy cần đối chiếu phiên bản đã khóa khi triển khai.

~~~ts
// src/adapters/cache/redis-resource.ts — ví dụ với node-redis
import { createClient } from "redis";
import type { ManagedResource } from "../../bootstrap/managed-resource";

export class RedisResource implements ManagedResource {
  readonly name = "redis";
  readonly client;
  private closed = false;

  constructor(url: string) {
    this.client = createClient({
      url,
      socket: {
        connectTimeout: 3000,
        reconnectStrategy: (retries) =>
          retries > 8 ? new Error("REDIS_RETRY_EXHAUSTED") : 100 * retries,
      },
    });
    this.client.on("error", (_error) => {
      // Metrics/log có lọc dữ liệu nhạy cảm.
    });
  }

  async open(): Promise<void> {
    await this.client.connect();
    await this.client.ping();
  }

  async close(): Promise<void> {
    if (this.closed) return;
    this.closed = true;
    if (this.client.isOpen) await this.client.quit();
  }
}
~~~

**Cảnh báo về ví dụ:** đây là cấu trúc minh họa, không phải adapter tương thích với mọi node-redis version. Khi client đang reconnect hoặc connection đã lỗi, phương thức shutdown có thể khác **quit/close/destroy**; cần xử lý timeout đóng theo API của version thực tế. Không được bỏ qua lỗi close rồi coi như đã đảm bảo giải phóng ngay lập tức.

### 9.2. Cache có bắt buộc phải sẵn sàng trước khi nhận traffic?

Không có câu trả lời chung:

- Nếu Redis lưu **session bắt buộc** hoặc là nguồn dữ liệu không thể thiếu, readiness nên phản ánh khả năng phục vụ phù hợp.
- Nếu Redis chỉ lưu **cache có thể bỏ qua**, một Redis outage có thể làm hệ thống chậm hơn nhưng vẫn xử lý bằng database; không nên cho readiness thất bại chỉ vì cache tùy chọn bị gián đoạn.
- Nếu broker chỉ phục vụ background notification, API đọc dữ liệu có thể vẫn nhận traffic khi consumer tạm dừng; cần đánh giá nghĩa vụ vận hành cụ thể.

Một dependency outage có thể gây **degraded** chứ không nhất thiết **unready**. Quyết định này thuộc policy vận hành của application host, không thuộc Domain Entity.

### 9.3. Ai đóng HTTP agent?

Nếu adapter tạo HTTP agent/dispatcher riêng với keep-alive, adapter hoặc composition root sở hữu quyền đóng nó. Nếu dùng **global client/agent do runtime quản lý**, không tự đóng tài nguyên toàn cục mà các module khác đang chia sẻ.

Khi ứng dụng cần client dùng chung, composition root nên tạo cấu hình một lần rồi inject vào Gateway Adapter. Gateway chỉ nhận abstraction vừa đủ (ví dụ sendRequest) và không tự đổi global networking configuration cho toàn tiến trình.

## 10. HTTP server là một ManagedResource độc lập

HTTP listener có vòng đời khác database. Dịch vụ có thể mở pool thành công nhưng **không bind được cổng**, hoặc mở cổng thành công nhưng readiness chưa cho phép nhận request nghiệp vụ.

~~~ts
// src/adapters/http/http-server-resource.ts
import { createServer, type Server } from "node:http";
import type { Express } from "express";
import type { ManagedResource } from "../../bootstrap/managed-resource";

export class HttpServerResource implements ManagedResource {
  readonly name = "http-server";
  readonly server: Server;

  constructor(app: Express, private readonly port: number) {
    this.server = createServer(app);
    this.server.requestTimeout = 30000;
    this.server.headersTimeout = 10000;
  }

  async open(): Promise<void> {
    await new Promise<void>((resolve, reject) => {
      const onError = (error: Error) => reject(error);
      this.server.once("error", onError);
      this.server.listen(this.port, () => {
        this.server.off("error", onError);
        resolve();
      });
    });
  }

  async close(): Promise<void> {
    if (!this.server.listening) return;
    await new Promise<void>((resolve, reject) => {
      this.server.close((error) => {
        if (error) reject(error);
        else resolve();
      });
      // Với Node hỗ trợ API này, đóng idle keep-alive connections.
      this.server.closeIdleConnections?.();
    });
  }
}
~~~

Ví dụ giả định **Node.js phiên bản hiện đại** hỗ trợ các API trên. Cần kiểm chứng thời gian chờ và hành vi close của phiên bản Node được triển khai; nhất là xử lý keep-alive, WebSocket, Server-Sent Events và long-running requests.

**Không gọi closeAllConnections ngay khi nhận SIGTERM** nếu muốn request hiện tại hoàn thành. Force-close có thể là biện pháp cuối sau một deadline được quản lý rõ ràng, khi không thể chờ drain mãi.

### 10.1. Các loại kết nối mà server.close có thể chưa xử lý hết

- WebSocket đã nâng cấp giao thức có thể cần đóng qua WebSocket server riêng.
- SSE/long polling có thể yêu cầu thông báo client reconnect và kết thúc stream có kiểm soát.
- gRPC streaming có cơ chế drain/cancel theo thư viện của nó.
- Một request đang giữ transaction lâu có thể khiến shutdown phải chờ hoặc phải dùng deadline.

Vì vậy **đóng listener không đồng nghĩa tất cả hoạt động đã ngừng**. Application host cần biết những nhóm công việc nào phải drain trước khi giải phóng resource nền.

## 11. Readiness, liveness và startup theo giai đoạn

### 11.1. Ba trạng thái cần phân biệt

| Cơ chế | Câu hỏi nó trả lời | Cách dùng điển hình |
| --- | --- | --- |
| **Startup check** | Tiến trình đã khởi tạo đủ các thành phần cần thiết chưa? | Tránh chạy health checks trước khi khởi động xong |
| **Readiness** | Instance này có thể tiếp nhận loại traffic được định tuyến đến nó không? | Load balancer/orchestrator bỏ instance khỏi tập nhận request |
| **Liveness** | Tiến trình có đang ở trạng thái cần restart để phục hồi không? | Khởi động lại process kẹt/hỏng không thể tự phục hồi |

Không nên làm **/live** thất bại chỉ vì một database query tạm thời timeout; việc restart mọi replica đồng loạt có thể làm pool và database quá tải. Ngược lại, readiness không nên trả 200 khi không có cách nào hoàn thành request bắt buộc.

### 11.2. Một HTTP health adapter đơn giản

~~~ts
// src/adapters/http/create-http-app.ts
import express from "express";
import type { GetEnrollment } from "../../application/get-enrollment";

export type RuntimeReadiness = { ready: boolean };

export function createHttpApp(
  useCase: GetEnrollment,
  readiness: RuntimeReadiness,
) {
  const app = express();
  app.disable("x-powered-by");

  app.get("/live", (_req, res) => {
    res.status(200).json({ status: "alive" });
  });

  app.get("/ready", (_req, res) => {
    res.status(readiness.ready ? 200 : 503).json({
      status: readiness.ready ? "ready" : "not_ready",
    });
  });

  // Route nghiệp vụ: authentication middleware thực phải
  // xác minh danh tính trước khi dựng input Use Case.
  app.get(
    "/enrollments/:enrollmentId",
    verifiedAuthenticationMiddleware,
    async (req, res, next) => {
      if (!readiness.ready) {
        res.status(503).json({ code: "SERVICE_UNAVAILABLE" });
        return;
      }

      try {
        const actor = res.locals.verifiedActor;
        // Giả định middleware đã xác minh và validate actor.
        const result = await useCase.execute({
          enrollmentId: req.params.enrollmentId,
          actor: {
            learnerId: actor.learnerId,
            tenantId: actor.tenantId,
          },
        });
        if (!result) {
          res.status(404).json({ code: "ENROLLMENT_NOT_FOUND" });
          return;
        }
        res.status(200).json({
          enrollmentId: result.enrollmentId,
          courseId: result.courseId,
          status: result.status,
        });
      } catch (error) {
        next(error);
      }
    },
  );

  return app;
}
~~~

**Giả định quan trọng:** verifiedAuthenticationMiddleware là thành phần **cần hiện thực thật** ở inbound adapter: xác minh chữ ký token/session, issuer/audience/expiry và các quyền liên quan. Không lấy learnerId/tenantId từ request body hay header tự khai rồi gán vào res.locals. Route cũng cần runtime validation cho UUID và một error middleware không rò rỉ SQL/stack, được lược bỏ để tập trung vào lifecycle.

Trạng thái readiness là **thông tin hạ tầng**; Use Case không import, không tự chuyển ready=true và không quyết định health probe của Node/Kubernetes.

### 11.3. Phân biệt startup với runtime dependency health

Một bước SELECT 1 lúc startup chỉ chứng minh database **đã truy cập được tại thời điểm ấy**. Nó không đảm bảo database luôn khỏe trong suốt vòng đời. Khi kết nối mất sau startup, adapter cần timeout/retry có giới hạn; health policy có thể chuyển instance sang degraded/unready nếu mất phụ thuộc bắt buộc.

Không đặt SQL query nặng hoặc gọi đủ mọi downstream API bên trong liveness endpoint. Probe quá tốn kém có thể trở thành nguồn tải bổ sung trong lúc hệ thống đã yếu.

## 12. Composition root mở tài nguyên theo dependency

Giả sử hệ thống cần pool PostgreSQL, một background outbox worker và HTTP server. Thứ tự lý tưởng:

~~~text
START:
  1. Kiểm tra config và secrets
  2. Mở PostgreSQL pool và xác minh truy cập
  3. Kết nối broker/cache bắt buộc (nếu có)
  4. Khởi chạy Outbox Worker dùng các phụ thuộc đã mở
  5. Bắt đầu lắng nghe HTTP
  6. Đánh dấu readiness = true

STOP:
  1. Đánh dấu readiness = false
  2. HTTP ngừng nhận yêu cầu mới, drain in-flight requests
  3. Outbox Worker ngừng nhận job, drain/ack hoặc requeue
  4. Đóng broker/cache dùng riêng
  5. Đóng PostgreSQL pool sau khi không ai còn mượn connection
~~~

Đối với nhiều hệ thống, cần có khoảng thời gian chờ ngắn **để bộ điều phối nhận tín hiệu unready và gỡ khỏi load balancer**, trước khi đóng listener. Đây là **propagation delay theo hệ thống triển khai**, không thay thế drain có kiểm soát.

### 12.1. Bootstrap mẫu

~~~ts
// src/bootstrap/main.ts — cấu trúc lắp ghép minh họa
import { GetEnrollment } from "../application/get-enrollment";
import { PgEnrollmentLookup } from "../adapters/db/pg-enrollment-lookup";
import { PostgresResource } from "../adapters/db/postgres-resource";
import { HttpServerResource } from
  "../adapters/http/http-server-resource";
import { createHttpApp } from
  "../adapters/http/create-http-app";
import { ResourceRegistry } from "./resource-registry";
import { loadValidatedRuntimeConfig } from "./runtime-config";

export async function bootstrap() {
  const config = loadValidatedRuntimeConfig();
  const registry = new ResourceRegistry();
  const readiness = { ready: false };

  try {
    const postgres = new PostgresResource({
      connectionString: config.databaseUrl,
      maxConnections: config.dbPoolMax,
    });
    await registry.open(postgres);

    // Tạo các adapter còn lại SAU khi pool đã được quản lý.
    // Nếu construction lỗi, catch vẫn cleanup pool đã mở.
    const repository = new PgEnrollmentLookup(postgres.pool);
    const useCase = new GetEnrollment(repository);
    const app = createHttpApp(useCase, readiness);
    const http = new HttpServerResource(app, config.httpPort);

    // Nếu có cache/broker/worker bắt buộc, mở ở đây,
    // TRƯỚC khi mở HTTP server và đánh dấu readiness.
    await registry.open(http);
    readiness.ready = true;

    return {
      readiness,
      registry,
      stop: async () => {
        readiness.ready = false;
        await registry.close();
      },
    };
  } catch (error) {
    readiness.ready = false;
    try {
      await registry.close();
    } catch (cleanupError) {
      throw new AggregateError(
        [error, cleanupError],
        "STARTUP_AND_CLEANUP_FAILED",
      );
    }
    throw error;
  }
}
~~~

Hàm loadValidatedRuntimeConfig là **thành phần minh họa** được định nghĩa ở mục 19 để kiểm tra biến môi trường, port và giới hạn pool trước khi tạo resource. Không lưu các giá trị cấu hình nhạy cảm vào Domain, và không in nguyên database URL khi báo lỗi.

**Điểm bảo vệ chính:** registry đăng ký tài nguyên trước khi gọi open; nếu PostgreSQL hoặc HTTP listener mở một phần rồi lỗi, cleanup vẫn chạy. Các adapter và HTTP app cũng được tạo trong khối try **sau khi pool đã được đăng ký** để một lỗi khởi tạo không bỏ qua cleanup. HTTP được mở **sau PostgreSQL** nên đóng **trước PostgreSQL**, đúng thứ tự phụ thuộc.

### 12.2. Khi cần cache/worker

~~~ts
// Pseudocode lắp ghép tại bootstrap, sau khi mở postgres:
await registry.open(redisResource);
await registry.open(outboxWorkerResource);
await registry.open(httpResource);
readiness.ready = true;

// Registry đóng theo chiều ngược:
// HTTP -> Worker -> Redis -> PostgreSQL.
~~~

Đây là pseudocode mở rộng của ví dụ trước, **không** phải khối code được chạy song song với bootstrap đã có. Chỉ thêm các tài nguyên khi chúng thực sự thuộc tiến trình; nếu worker là một deployment riêng, worker phải có composition root và lifecycle độc lập.

## 13. Graceful shutdown: không chỉ gọi process.exit()

Trong môi trường orchestrator, một tiến trình có thể nhận **SIGTERM** khi rollout, scale down hoặc hệ thống chuẩn bị bảo trì. Shutdown cần:

1. Chuyển readiness sang **false** để giảm traffic mới.
2. Ngừng nhận request/job mới.
3. Cho công việc đang chạy hoàn tất trong giới hạn deadline.
4. Dừng worker/consumer, ACK/NACK hoặc bảo đảm việc chưa hoàn thành có thể retry.
5. Đóng các dependency kết nối sau khi người dùng của chúng đã dừng.
6. Ghi metric/log cuối cùng và trả mã kết thúc phù hợp.

**Không đóng database ngay trước khi ngừng HTTP/worker**, bởi các request đang chạy có thể mất connection giữa transaction.

### 13.1. Signal handling idempotent

~~~ts
// src/bootstrap/entrypoint.ts — minh họa
import { bootstrap } from "./main";

async function main(): Promise<void> {
  const running = await bootstrap();
  let shutdown: Promise<void> | undefined;

  function requestShutdown(_reason: string): Promise<void> {
    if (shutdown) return shutdown;

    // Đánh dấu không sẵn sàng ngay khi bắt đầu shutdown.
    running.readiness.ready = false;
    shutdown = running.stop();
    return shutdown;
  }

  for (const signal of ["SIGTERM", "SIGINT"] as const) {
    process.on(signal, () => {
      void requestShutdown(signal).catch((_error) => {
        // Log/metric có lọc secrets; báo exit status thất bại.
        process.exitCode = 1;
      });
    });
  }
}

void main().catch((_error) => {
  // Chỉ log thông tin an toàn: không in credentials/URL chứa secret.
  process.exitCode = 1;
});
~~~

Mẫu tối giản này cho thấy **giữ chung shutdown Promise** và không gọi exit ngay khi có signal. Ở production cần:

- Đăng ký xử lý signal đủ sớm để không bỏ qua tín hiệu trong lúc startup.
- Cấu hình **shutdown deadline** và giám sát tiến trình treo; không chờ vô hạn.
- Đảm bảo request không tiếp tục khởi tạo transaction sau khi bắt đầu drain.
- Xử lý các tác vụ không nằm trong HTTP server (SSE/WebSocket, scheduler, worker).
- Chọn cơ chế buộc dừng cuối cùng theo orchestrator và thời hạn đã cấu hình.

**Chỉ đặt process.exitCode không tự ép process đang treo phải thoát.** Khi tài nguyên không chịu đóng, cần deadline, cơ chế force-close phù hợp và kế hoạch supervisor chấm dứt tiến trình sau thời gian cho phép. Không dùng process.exit(0) trước khi cleanup vì nó có thể cắt ngang commit, log flush hoặc ACK.

### 13.2. Timeout shutdown không làm biến mất công việc đang chạy

Giả sử giới hạn drain là 20 giây:

- Request hoàn thành trước deadline: gửi response và release connection bình thường.
- Request chưa hoàn tất: quyết định cancel theo policy, trả lỗi nếu còn kết nối, hoặc để client retry với idempotency key.
- Transaction có thể đã commit nhưng client không nhận ACK: **đối soát kết quả** trước khi replay một tác dụng phụ không idempotent.
- Outbox job đang publish: giữ event đủ bền để worker khác tiếp tục; consumer phải dedupe nếu nhận lặp.

Timeout là **giới hạn thời gian chờ**, không phải một lời đảm bảo rằng transaction đã rollback hay message chưa phát.

## 14. Background worker: vòng đời phải kết thúc trước dependency

Một outbox worker dùng database và broker để đọc event, phát thông điệp rồi ghi trạng thái. Nếu composition root đóng pool trước khi worker ngừng, worker có thể ném lỗi giữa lần xử lý.

### 14.1. Worker Resource có tín hiệu dừng

~~~ts
// src/adapters/jobs/outbox-worker-resource.ts
import type { ManagedResource } from "../../bootstrap/managed-resource";

export class OutboxWorkerResource implements ManagedResource {
  readonly name = "outbox-worker";
  private readonly controller = new AbortController();
  private running: Promise<void> | undefined;
  private closed = false;

  constructor(
    private readonly runLoop: (signal: AbortSignal) => Promise<void>,
    private readonly onFailure: (error: unknown) => void,
  ) {}

  async open(): Promise<void> {
    if (this.running) throw new Error("WORKER_ALREADY_STARTED");
    this.running = this.runLoop(this.controller.signal);

    // Không để background rejection thành unhandled rejection.
    void this.running.then(
      () => {
        if (!this.controller.signal.aborted) {
          this.onFailure(new Error("WORKER_EXITED_UNEXPECTEDLY"));
        }
      },
      (error) => {
        if (!this.controller.signal.aborted) this.onFailure(error);
      },
    );
  }

  async close(): Promise<void> {
    if (this.closed) return;
    this.closed = true;
    this.controller.abort();
    if (this.running) await this.running;
  }
}
~~~

**Giả định của hợp đồng:** runLoop quan sát AbortSignal, ngừng nhận job mới và **chờ job đang xử lý** hoàn tất hoặc xử lý requeue đúng cách trước khi kết thúc. Với việc dừng chủ động, runLoop nên **kết thúc bình thường** thay vì ném AbortError được coi là sự cố; nếu ném lỗi, close() sẽ báo lỗi và host phải phân loại. Chỉ gọi abort() không đủ nếu phần triển khai không hỗ trợ cancellation; trường hợp đó close() vẫn có thể chờ mãi.

Một lỗi worker bất ngờ phải báo qua onFailure để host chuyển trạng thái vận hành, đánh dấu unready hoặc chủ động shutdown theo chính sách. **Không nuốt lỗi rồi giữ readiness = true mãi** khi một chức năng bắt buộc đã ngừng chạy.

### 14.2. Cancellation khác với rollback

AbortSignal được dùng để **yêu cầu** hủy việc. Nó không đảm bảo:

- Một câu SQL đang COMMIT chắc chắn bị rollback.
- Provider ngoài đã nhận yêu cầu chưa thực hiện.
- Message chưa được ACK hoặc chưa được gửi.

Đối với các tác vụ có tác dụng phụ, cần transaction/idempotency/outbox/reconciliation. Không coi cancellation là cách thay thế các cơ chế nhất quán dữ liệu.

### 14.3. Các worker độc lập nên có host độc lập

Nếu nền tảng triển khai API, outbox publisher và batch processor thành các process riêng, mỗi process có **composition root, pool, health policy và shutdown riêng**. Không dùng một singleton toàn hệ thống giả định có thể chia sẻ trực tiếp qua nhiều process; singleton chỉ có ý nghĩa trong phạm vi tiến trình/DI container được cấu hình.

## 15. Connection loss, reconnect và circuit breaker

Một connection có thể mất khi process đang chạy: database failover, DNS thay đổi, firewall timeout, broker restart hoặc kết nối TLS hết hiệu lực. Resource lifecycle không chỉ là **open một lần rồi close một lần**.

### 15.1. Phân biệt ba loại lỗi

| Loại | Ví dụ | Chính sách phù hợp |
| --- | --- | --- |
| **Lỗi cấu hình** | Sai credentials, certificate, URL | Startup fail có log an toàn; không retry vô hạn |
| **Lỗi tạm thời** | Network glitch, broker unavailable vài giây | Retry có giới hạn/backoff, đánh dấu degraded |
| **Lỗi không rõ kết quả ghi** | Mất kết nối sau COMMIT hoặc sau publish | Reconcile bằng key/idempotency, không tự coi rollback |

Không nên tạo một vòng reconnect vô hạn tự tăng timer hoặc socket mà không đóng tài nguyên cũ. Library thường có chiến lược reconnect riêng; adapter phải dùng nó có chủ đích và quan sát trạng thái.

### 15.2. Timeout và retry budget

Với một API có thời hạn xử lý 2 giây, một repository call chờ 10 giây rồi một gateway tự retry 5 lần không phải thiết kế hợp lý. Cần phân bổ **deadline tổng** cho request, các thành phần I/O và shutdown.

- Connection acquire timeout: giới hạn thời gian chờ mượn pool.
- Query/statement timeout: giới hạn truy vấn quá lâu ở database.
- Gateway request timeout: không để outbound HTTP treo vô hạn.
- Retry: chỉ cho lỗi phù hợp, có backoff/jitter và số lần tối đa.
- Cancellation: truyền AbortSignal/deadline qua adapter nếu library hỗ trợ, nhưng không rò loại HTTP/Node vào Domain model.

Nếu Application thật sự cần ý niệm deadline để điều phối một Use Case, có thể dùng **deadline value** hoặc abstraction thuần do Application sở hữu; adapter ánh xạ sang cơ chế hủy cụ thể. Không ép mọi Domain Entity nhận AbortSignal chỉ vì backend dùng Node.js.

### 15.3. Circuit breaker thuộc nơi nào?

Circuit breaker cho HTTP Gateway hoặc broker là kiểm soát **khả năng hoạt động hạ tầng**. Nó có thể được thực hiện trong adapter hoặc wrapper tầng ngoài, với trạng thái, metrics và chính sách retry phù hợp. Use Case có thể nhận một mã lỗi **DEPENDENCY_UNAVAILABLE** có ngữ nghĩa, nhưng không nên import library circuit breaker.

## 16. Kiểm thử ResourceRegistry: đúng thứ tự, đúng một lần

Registry có thể được kiểm thử hoàn toàn bằng fake ManagedResource; không cần PostgreSQL hay HTTP listener thật để chứng minh **logic sở hữu**.

### 16.1. Mở theo thứ tự và đóng ngược lại

~~~ts
// tests/bootstrap/resource-registry.test.ts
import { it, expect } from "vitest";
import { ResourceRegistry } from
  "../../src/bootstrap/resource-registry";

it("đóng theo thứ tự ngược dependency", async () => {
  const events: string[] = [];
  const fake = (name: string) => ({
    name,
    open: async () => { events.push("open:" + name); },
    close: async () => { events.push("close:" + name); },
  });

  const registry = new ResourceRegistry();
  await registry.open(fake("postgres"));
  await registry.open(fake("worker"));
  await registry.open(fake("http"));
  await registry.close();

  expect(events).toEqual([
    "open:postgres",
    "open:worker",
    "open:http",
    "close:http",
    "close:worker",
    "close:postgres",
  ]);
});
~~~

### 16.2. Startup thất bại vẫn giải phóng tài nguyên đã mở

~~~ts
import { it, expect } from "vitest";
import { ResourceRegistry } from
  "../../src/bootstrap/resource-registry";

it("cleanup cả resource mở một phần khi startup lỗi", async () => {
  const events: string[] = [];
  const registry = new ResourceRegistry();

  await registry.open({
    name: "postgres",
    open: async () => { events.push("open:postgres"); },
    close: async () => { events.push("close:postgres"); },
  });

  await expect(registry.open({
    name: "broker",
    open: async () => {
      events.push("open:broker");
      throw new Error("BROKER_START_FAILED");
    },
    close: async () => { events.push("close:broker"); },
  })).rejects.toThrow("BROKER_START_FAILED");

  await registry.close();
  expect(events).toEqual([
    "open:postgres",
    "open:broker",
    "close:broker",
    "close:postgres",
  ]);
});
~~~

**Điều đang được chứng minh:** registry có cleanup đúng khi caller của startup thực sự gọi close() trong nhánh catch. Trong bootstrap ví dụ, chính catch thực hiện điều đó. Test này không tự chứng minh một thư viện Redis hoặc PostgreSQL thật giải phóng socket đúng; chúng cần integration test riêng.

### 16.3. Hai lần gọi close chỉ đóng một lần

~~~ts
import { it, expect } from "vitest";
import { ResourceRegistry } from
  "../../src/bootstrap/resource-registry";

it("idempotent khi hai tín hiệu cùng yêu cầu đóng", async () => {
  let closes = 0;
  const registry = new ResourceRegistry();
  await registry.open({
    name: "db",
    open: async () => {},
    close: async () => { closes += 1; },
  });

  await Promise.all([registry.close(), registry.close()]);
  expect(closes).toBe(1);
});
~~~

### 16.4. Một resource close lỗi không ngăn cleanup resource khác

~~~ts
import { it, expect } from "vitest";
import { ResourceRegistry } from
  "../../src/bootstrap/resource-registry";

it("vẫn đóng resource còn lại nếu một close lỗi", async () => {
  const events: string[] = [];
  const registry = new ResourceRegistry();
  await registry.open({
    name: "postgres",
    open: async () => {},
    close: async () => { events.push("postgres"); },
  });
  await registry.open({
    name: "http",
    open: async () => {},
    close: async () => {
      events.push("http");
      throw new Error("HTTP_CLOSE_FAILED");
    },
  });

  await expect(registry.close()).rejects.toThrow(
    "RESOURCE_SHUTDOWN_FAILED",
  );
  expect(events).toEqual(["http", "postgres"]);
});
~~~

## 17. Integration test vòng đời kết nối thật

Các bài test registry ở trên **không kiểm tra socket, pool hay row lock**. Cần integration test với PostgreSQL, một HTTP server thật và, nếu sử dụng, Redis/broker sandbox.

### 17.1. Chứng minh connection được release khi transaction lỗi

Một cách kiểm tra mạnh hơn chỉ đếm lệnh release trên mock là tạo pool **max = 1**, làm transaction ném lỗi, rồi xem có thể mượn lại connection hay không.

~~~ts
// tests/integration/connection-release.test.ts
import { Pool } from "pg";
import { it, expect } from "vitest";
import { withTransaction } from
  "../../src/adapters/db/with-transaction";

it("trả connection sau khi transaction callback ném lỗi", async () => {
  const pool = new Pool({
    connectionString: process.env.TEST_DATABASE_URL,
    max: 1,
    connectionTimeoutMillis: 1000,
  });

  try {
    await expect(withTransaction(pool, async (tx) => {
      await tx.query("SELECT 1");
      throw new Error("INJECTED_FAILURE");
    })).rejects.toThrow("INJECTED_FAILURE");

    // Nếu connection bị leak, mượn lại trong pool max=1 sẽ timeout.
    const client = await pool.connect();
    try {
      const result = await client.query("SELECT 1 AS ok");
      expect(result.rows[0].ok).toBe(1);
    } finally {
      client.release();
    }
  } finally {
    await pool.end();
  }
});
~~~

Test chạy trên **test database đã chuẩn bị**, không dùng database production. Để tránh test treo, cấu hình acquire timeout và test timeout. Nếu operation bị kẹt do lock thật, cần có statement timeout trong DB và cleanup đúng scope.

### 17.2. Kiểm thử readiness theo thời điểm

Các kịch bản cần tự động hóa:

| Trạng thái | Kỳ vọng |
| --- | --- |
| Trước khi kết nối các phụ thuộc | /ready = 503 nếu listener đã mở |
| PostgreSQL đã open nhưng worker bắt buộc chưa start | /ready = 503 |
| Startup hoàn tất | /ready = 200 |
| Bắt đầu shutdown | readiness chuyển false trước khi drain |
| DB outage sau startup | Policy cập nhật readiness/degraded theo dependency bắt buộc |
| Liveness khi DB tạm lỗi | Không tự động fail nếu process vẫn có thể phục hồi |
| Listener không bind được cổng | Startup fail, pool đã mở phải được close |

Trong ví dụ ở mục 12, HTTP được mở gần cuối nên có thể chưa truy cập được /ready trong phần lớn startup; đây là hành vi hợp lệ. Readiness không nhất thiết luôn có HTTP response 503 **trước khi listener tồn tại**.

### 17.3. Kiểm thử drain request

Test có thể tạo một handler chờ một Promise do test giữ:

1. Mở HTTP listener trên cổng tạm.
2. Gửi request, xác nhận handler đã bắt đầu.
3. Yêu cầu shutdown; đánh dấu readiness false và gọi server.close().
4. Xác nhận **pool chưa bị đóng trước khi handler hoàn tất**.
5. Giải phóng Promise của handler, cho response hoàn tất.
6. Xác nhận server đóng, rồi pool mới đóng.

Đừng sử dụng sleep đoán thời gian như bằng chứng đã drain. Dùng barrier/promise fixture kiểm soát rõ thời điểm handler bắt đầu và kết thúc. Khi thử nghiệm deadline, có thể dùng fake timer hoặc bộ điều phối kiểm thử để hạn chế thời gian chờ và tránh treo CI.

### 17.4. Kiểm thử worker đang xử lý lúc dừng

| Tình huống | Kỳ vọng |
| --- | --- |
| Worker đang idle, nhận stop | Ngừng polling/timer, hoàn tất close |
| Worker đã nhận job nhưng chưa ACK | Chờ hoàn tất hoặc requeue theo contract |
| Worker publish rồi crash trước ACK | Job có thể chạy lại; consumer dedupe bằng event ID |
| Broker đóng trước worker | Test phải phát hiện lỗi thứ tự đóng |
| Worker loop ném lỗi bất ngờ | Host ghi nhận lỗi; không im lặng giữ ready |

**Không thể suy ra exactly-once delivery** chỉ vì chỉ có một instance worker. Khi retry hoặc crash ở thời điểm ACK, message có thể xuất hiện lại.

## 18. Quan sát và vận hành vòng đời tài nguyên

Nếu không quan sát được số connection và thời gian drain, sự cố leak thường chỉ xuất hiện khi hệ thống đã bị quá tải.

### 18.1. Metrics và log hữu ích

| Chỉ số/sự kiện | Mục đích |
| --- | --- |
| DB pool total / idle / waiting | Phát hiện pool cạn hoặc quá nhiều connection |
| Connection acquire latency | Biết request đang chờ pool lâu |
| Query duration / long transaction count | Phát hiện query hoặc lock giữ lâu |
| Redis/Broker reconnect count | Nhận diện kết nối chập chờn |
| In-flight HTTP requests | Theo dõi tốc độ drain |
| Worker in-flight jobs, queue lag | Xác định backlog khi shutdown/restart |
| Time to readiness | Phát hiện startup chậm bất thường |
| Shutdown duration và error count | Phát hiện leak hoặc close treo |
| Open file descriptors / memory | Nhận diện leak tài nguyên hệ điều hành |
| Retry count / ambiguous-commit count | Theo dõi lỗi mạng và kết quả chưa xác định |

Ghi log trạng thái theo **tên resource, action, duration, mã lỗi đã chuẩn hóa và correlation ID**. Không log nguyên connection string, password, bearer token, cookie hoặc private SQL bind parameters.

### 18.2. Alert theo triệu chứng thay vì log quá nhiều

Ví dụ nên cảnh báo khi:

- Pool waiting tăng liên tục trong một khoảng thời gian đáng kể.
- Thời gian mượn connection tăng cao so với baseline.
- Instance không đạt readiness sau startup budget.
- Worker đã dừng bất ngờ nhưng tiến trình vẫn tồn tại.
- Shutdown lặp lại vượt deadline hoặc cleanup có lỗi.

Không dùng một lần TCP retry làm điều kiện restart ngay; nhiều kết nối tạm thời lỗi trong các đợt failover có thể tự phục hồi khi có policy thích hợp.

## 19. Cấu hình, secret, TLS và quyền truy cập

Composition root chịu trách nhiệm đọc và kiểm tra **cấu hình kỹ thuật** trước khi tạo kết nối:

- URL/hostname, port, tên database và connection limit.
- Credentials/secret từ secret manager hoặc biến môi trường được kiểm soát.
- TLS certificate, CA, verification policy và rotation.
- Timeout, retry budget, idle timeout và shutdown grace period.
- Môi trường/test config tách khỏi production.

### 19.1. Kiểm tra config ngay khi startup

~~~ts
// src/bootstrap/runtime-config.ts — ví dụ kiểm tra tối thiểu
export type RuntimeConfig = Readonly<{
  databaseUrl: string;
  httpPort: number;
  dbPoolMax: number;
}>;

export function loadValidatedRuntimeConfig(): RuntimeConfig {
  const databaseUrl = process.env.DATABASE_URL;
  const httpPort = Number(process.env.PORT ?? "3000");
  const dbPoolMax = Number(process.env.DB_POOL_MAX ?? "10");

  if (!databaseUrl || !databaseUrl.trim()) {
    throw new Error("MISSING_DATABASE_CONFIG");
  }
  if (
    !Number.isSafeInteger(httpPort) ||
    httpPort < 1 || httpPort > 65535
  ) {
    throw new Error("INVALID_PORT");
  }
  if (
    !Number.isSafeInteger(dbPoolMax) ||
    dbPoolMax < 1 || dbPoolMax > 100
  ) {
    throw new Error("INVALID_DB_POOL_MAX");
  }
  return { databaseUrl, httpPort, dbPoolMax };
}
~~~

Khoảng 1–100 cho pool trong ví dụ chỉ là **rào kiểm tra dữ liệu cấu hình** để minh họa; giới hạn thực tế phải được xác định dựa trên khả năng database và số replica. TLS config cũng cần schema/check riêng khi triển khai.

### 19.2. Secrets có vòng đời riêng

Khi credential hết hạn hoặc bị rotate, việc **thay một chuỗi trong config** không đảm bảo các connection cũ tự tái xác thực. Một adapter có thể cần cơ chế tạo connection mới, drain pool cũ hoặc phối hợp restart có kiểm soát. Đây là câu hỏi vận hành/bảo mật của tầng hạ tầng, không nên sửa Domain logic để đổi password database.

Không gắn đầy đủ connection URL vào exception text hoặc telemetry. Nếu cần nhận diện đích, ghi nhãn logical resource/cluster thay vì secret.

## 20. Những phản ví dụ dễ mắc

| Phản ví dụ | Hậu quả | Thiết kế phù hợp hơn |
| --- | --- | --- |
| New PrismaClient/Pool mỗi request | Bùng số connection, khó shutdown | Một pool/client được host sở hữu, adapter dùng chung |
| Use Case gọi connect()/disconnect() | Domain/Application dính framework lifecycle | Composition root quản lý vòng đời |
| Repo gọi pool.end() sau mỗi query | Request khác không dùng được pool | Repo chỉ mượn và release connection |
| Không có finally khi mượn connection | Leak khi query/transaction ném lỗi | try/finally, release/discard phù hợp |
| Khởi HTTP trước khi dependency bắt buộc sẵn sàng và báo ready | Nhận traffic rồi trả lỗi hàng loạt | Startup theo dependency, ready cuối cùng |
| /live truy vấn database | DB outage làm restart loop | Liveness cho process, readiness cho khả năng phục vụ |
| Đóng DB trước HTTP/worker | Lỗi giữa request/job đang chạy | Đóng theo thứ tự ngược dependency |
| Signal handler gọi process.exit(0) ngay | Bỏ dở commit, ACK, log flush | Drain và deadline có kiểm soát |
| Singleton giữ transaction client trong field mutable | Request đồng thời trộn transaction | Transaction client per operation |
| AbortSignal được xem là rollback | Commit có thể đã xảy ra | Đối soát/idempotency |
| Dùng Redis reconnect vô hạn không quan sát | Treo startup hoặc tăng pending work | Retry budget, metrics, degraded policy |
| Tạo timer/worker nhưng quên unsubscribe/cancel | Process không thoát, tác vụ chạy sau shutdown | ManagedResource stop/cancel |
| Retry mọi lỗi của DB khi shutdown | Làm việc mới xuất hiện trong lúc drain | Chặn admission, chỉ retry trong deadline hợp lệ |
| Chỉ unit test fake registry rồi cho rằng pool không leak | Mock không có socket/lock thật | Integration test với pool max=1 và shutdown |

## 21. Checklist review tài nguyên và kết nối

- [ ] Mỗi socket, pool, listener, worker hoặc timer có **owner** và trách nhiệm close rõ ràng.
- [ ] Domain và Application không import Node process, HTTP server, PostgreSQL/Redis client hoặc SDK lifecycle.
- [ ] Adapter dùng port do phía trong định nghĩa; composition root lắp implementation.
- [ ] Pool được chia sẻ theo **process scope**, không tạo mới mỗi request.
- [ ] Connection/transaction client được mượn và release trong try/finally, không giữ ở field singleton dùng chung.
- [ ] Startup có validation cấu hình, kết nối và readiness policy rõ ràng.
- [ ] Resource mở một phần rồi lỗi vẫn được cleanup; không để partial startup làm rò connection.
- [ ] Resource đóng **ngược thứ tự phụ thuộc**; lỗi của một close không ngăn close khác.
- [ ] Shutdown idempotent khi có nhiều tín hiệu hoặc nhiều nguyên nhân dừng.
- [ ] HTTP/worker ngừng nhận việc trước khi pool/broker đóng; in-flight work được drain trong deadline.
- [ ] Có chính sách cho WebSocket/SSE/stream, timer và background jobs nếu được sử dụng.
- [ ] Liveness không phụ thuộc máy móc vào tất cả downstream; readiness phản ánh khả năng phục vụ thực.
- [ ] Timeouts/retries/cancellation không vượt request budget và không giả định hủy đồng nghĩa rollback.
- [ ] Credential/TLS/secret được quản lý và log an toàn; rotation có quy trình.
- [ ] Có unit tests cho registry và integration tests cho connection leak, startup failure, drain, real DB.
- [ ] Có metrics pool waiting/idle, reconnect, in-flight jobs và shutdown duration.
- [ ] Import graph có kiểm tra Dependency Rule trong CI.

## 22. Bài tập thực hành

Một dịch vụ đăng ký học tập đang dùng NestJS hoặc Express với những hành vi:

~~~ts
// Ví dụ CỐ Ý SAI, minh họa nhiều lỗi lifecycle.
app.post("/enrollments", async (req, res) => {
  const pool = new Pool({ connectionString: process.env.DATABASE_URL });
  const client = await pool.connect();
  await client.query("BEGIN");
  await client.query("INSERT INTO enrollments (...) VALUES (...)");
  await emailGateway.sendEmail(req.body.email);
  await client.query("COMMIT");
  res.status(201).json({ ok: true });
  // Không release client, không pool.end().
});

process.on("SIGTERM", () => process.exit(0));
~~~

**Yêu cầu:**

1. Tìm ít nhất **sáu lỗi** về Dependency Rule, owner tài nguyên, transaction, side effect và shutdown.
2. Vẽ sơ đồ ownership cho HTTP Server, pool, borrowed connection, transaction, worker và presenter; xác định scope của từng tài nguyên.
3. Định nghĩa EnrollmentRepository/RegistrationTransaction port tại Application; đặt implementation và mọi lời gọi SQL vào adapter.
4. Viết PostgresResource có open/close và một ResourceRegistry mở theo dependency, đóng theo thứ tự ngược.
5. Thiết kế startup khi DB fail, Redis fail hoặc HTTP không bind được cổng; chỉ ra tài nguyên nào cần cleanup.
6. Viết graceful shutdown khi SIGTERM đến lúc một request đang chạy transaction; xác định điều gì xảy ra nếu vượt deadline.
7. Giải thích vì sao một transaction callback ném lỗi vẫn phải release client; viết integration test với pool max=1.
8. Thiết kế readiness/liveness riêng. Nếu Redis chỉ là cache tùy chọn, readiness có nên thất bại khi Redis tạm mất không? Lập luận theo contract.
9. Viết unit test registry cho thứ tự đóng, startup mở một phần và shutdown hai lần.
10. Thử triển khai 8 replica với pool max=15; tính ngân sách connection tối đa, rồi xác định những nguồn connection khác phải dự phòng.
11. Đề xuất cách outbox worker dừng an toàn khi đã nhận một job nhưng chưa ACK; xử lý replay thế nào?
12. Thiết kế metrics/alerts để phát hiện pool leak và worker không chịu stop; bảo đảm log không lộ credentials.

**Gợi ý tự đánh giá:** khi thay Express/NestJS hoặc PostgreSQL, Domain và Use Case vẫn giữ logic. Khi startup thất bại, không còn pool/socket mồ côi. Khi SIGTERM xảy ra, instance ngừng nhận việc mới, xử lý có kiểm soát công việc đang chạy, rồi mới đóng các kết nối mà chúng cần. Một connection bị mượn phải luôn được trả về pool dù thành công hay thất bại.

## 23. Tổng kết

Trong Clean Architecture, **quản lý tài nguyên và vòng đời kết nối thuộc tầng chịu trách nhiệm kỹ thuật**, chủ yếu là Infrastructure Adapters và Composition Root/Application Host. Domain bảo vệ chính sách nghiệp vụ; Application diễn đạt nhu cầu bằng port; adapter thực hiện I/O; host quyết định tạo pool, mở listener, sắp thứ tự khởi động, readiness và graceful shutdown.

Một thiết kế bền vững cần **ownership rõ, scope phù hợp, mở theo dependency, đóng theo chiều ngược, cleanup cả partial startup, release connection ở mọi nhánh, shutdown idempotent và có deadline**. Readiness/liveness, retry, cancellation, outbox và observability giúp hệ thống chịu được lỗi vận hành mà không đưa chi tiết framework vào phần nghiệp vụ. Unit test bảo vệ logic quản lý vòng đời; integration test trên database/broker thật chứng minh tài nguyên được giải phóng và công việc đang chạy được xử lý đúng.
