# Tách cấu hình môi trường, thông tin xác thực và connection pool khỏi nghiệp vụ

Một hệ thống quản lý đơn hàng chạy trên máy phát triển với một database cục bộ; khi lên môi trường kiểm thử và production, nó sử dụng database khác, bộ khóa xác minh token khác, thông tin truy cập đối tác khác và giới hạn connection pool khác. Một cách triển khai vội vàng là cho `GetMyOrders` tự đọc `process.env.DATABASE_URL`, tạo `new Pool()` mỗi lần thực thi, giải mã access token, rồi truy vấn SQL để lấy đơn của người dùng.

Ban đầu nó có vẻ tiện: một class tự làm mọi việc. Nhưng chỉ cần đổi môi trường triển khai, quay vòng mật khẩu database, tăng số lượng request đồng thời hoặc đổi framework HTTP, **use case phải sửa theo**. Nếu thông tin bí mật đi vào output DTO, log hoặc thông báo exception, rủi ro còn là **lộ credential và vượt ranh giới quyền truy cập**. Tạo pool mới theo request có thể nhanh chóng làm cạn giới hạn kết nối của database.

Trong **Clean Architecture**, môi trường triển khai, secrets, kết nối, pool và framework là **chi tiết vòng ngoài**. **Domain** quyết định invariant nghiệp vụ; **application/use case** quyết định mục tiêu và quyền thao tác; **ports** biểu diễn capability cần dùng; **interface adapters/infrastructure** truy cập hệ thống thật; **composition root** đọc cấu hình, dựng concrete adapters và lắp dependency theo **Dependency Rule**.

Chủ đề của bài thuộc chương **Framework và hạ tầng**: **tách cấu hình môi trường, thông tin xác thực và connection pool khỏi nghiệp vụ**. Bài dùng ví dụ API **xem danh sách đơn hàng của chính mình** cùng một gateway báo giá giao hàng để minh họa các ranh giới khác nhau.

Sau bài học, bạn có thể:

- Phân biệt **business policy**, **deployment configuration**, **secret**, **actor identity** và **hạ tầng có vòng đời** như connection pool.
- Giải thích tại sao use case không nên đọc `process.env`, dùng `PrismaClient`/`pg.Pool`, biết API key hoặc giữ HTTP `Request`.
- Tạo **application port** cho việc đọc đơn, kiểm tra quyền tại use case và để SQL adapter thực hiện truy vấn có giới hạn tenant.
- Thiết kế **environment configuration loader** có validate, fail fast và phân biệt cấu hình công khai với dữ liệu bí mật.
- Đặt **secret provider** và bộ xác minh token ở vòng ngoài, không nhầm credential của service với quyền của người dùng.
- Quản lý **một pool theo vòng đời application process**, acquire/release đúng, transaction dùng một connection riêng và cleanup khi shutdown.
- Xử lý pool exhaustion, timeout, credential rotation, autoscaling và lỗi hạ tầng mà không làm lộ driver/secret qua boundary.
- Kiểm thử dependency isolation, configuration, authentication, pooling, transaction cleanup và các tình huống bảo mật.

## 1. Năm loại dữ liệu/đối tượng không được trộn lẫn

Một cách giảm coupling là phân loại thông tin **trước khi** đặt vào constructor hay interface:

| Loại | Ví dụ | Ai sở hữu ý nghĩa? | Nên tồn tại ở đâu? |
| --- | --- | --- | --- |
| **Chính sách nghiệp vụ** | Đơn `CANCELLED` không được giao; khách chỉ xem đơn của mình. | Domain/application. | Entity, use case, authorization policy thuộc vòng trong. |
| **Cấu hình triển khai** | HTTP port, DB host, pool max, timeout, JWT issuer. | Vận hành và composition root. | Infrastructure/bootstrap, typed config nội bộ vòng ngoài. |
| **Thông tin bí mật** | Mật khẩu DB, API key của hãng giao hàng, private key. | Hệ thống quản lý bí mật/vận hành. | Secret provider, credential adapter; không chứa trong business DTO. |
| **Danh tính và quyền của caller** | `tenantId`, `customerId`, scope đã được xác minh. | Authentication adapter xác minh; application quyết định quyền thao tác. | Verified actor được truyền từng use case invocation. |
| **Tài nguyên runtime** | DB pool, connection/session, HTTP client, token verifier, cache. | Infrastructure và composition root. | Scoped theo application/request/operation phù hợp. |

Không phải mọi cấu hình là secret. `POOL_MAX=8` hay `HTTP_PORT=8080` thường là thông số vận hành; mật khẩu, private key và access token là dữ liệu nhạy cảm. Nhưng **cấu hình không bí mật cũng không nên rò vào domain**, vì số connection tối đa không phải luật về trạng thái đơn.

### 1.1. Service credential khác end-user identity

Ba thứ dễ bị gọi chung là “auth”:

1. **Database credential**: xác thực *ứng dụng* khi kết nối database (tài khoản service, managed identity hoặc token truy cập DB).
2. **Carrier API key**: xác thực *dịch vụ của chúng ta* khi gọi API hãng vận chuyển.
3. **Access token của người dùng**: xác thực *người gọi* đối với API của chúng ta; sau khi xác minh mới tạo `VerifiedActor`.

Mật khẩu DB hợp lệ **không** chứng minh khách hàng có quyền đọc một đơn. Access token hợp lệ **không** chứng minh DB pool được cấp đủ quyền `SELECT`. Một phản hồi `403` từ hãng vận chuyển có thể là API key tích hợp sai, **không phải** khách thiếu quyền nghiệp vụ.

### 1.2. Hai dòng dữ liệu đi qua hệ thống

**Dòng điều khiển lúc khởi động**:

~~~text
Environment / Secret store / Deployment settings
                 ↓
      Configuration adapter (validate)
                 ↓
           Composition root
                 ↓
     Pool + JWT verifier + Gateways
                 ↓
       Inject vào các adapters
~~~

**Dòng xử lý khi có request**:

~~~text
Authorization header → authentication adapter → VerifiedActor
HTTP input              → controller              → use case
                                                  → OrderSummaryReader port
                                                  → SQL adapter + shared pool
                                           result → presenter/HTTP response
~~~

Hai dòng **không nên nhập làm một**: use case nhận actor và port, không nhận thông tin bí mật dùng để tạo port.

## 2. Dependency Rule: cấu hình và connection đi từ ngoài vào

~~~mermaid
flowchart TB
  subgraph OUT["Frameworks & Infrastructure / Interface Adapters"]
    ENV["Environment config loader"]
    SEC["Secret provider"]
    JWKS["JWT verifier / auth middleware"]
    POOL["DB connection pool"]
    SQL["SqlOrderSummaryReader"]
    CAR["CarrierGatewayAdapter"]
    HTTP["HTTP controller"]
    ROOT["Composition Root"]
  end
  subgraph APP["Application"]
    IB["ListMyOrdersInputBoundary"]
    UC["ListMyOrders Interactor"]
    PORT["OrderSummaryReader Port"]
    ACTOR["VerifiedActor / Output DTO"]
    CPORT["CarrierQuoteGateway Port"]
  end
  subgraph DOM["Domain"]
    STATUS["Order status / Business rules"]
  end
  HTTP --> IB
  UC -. "implements" .-> IB
  UC --> PORT
  UC --> ACTOR
  UC --> STATUS
  SQL -. "implements" .-> PORT
  CAR -. "implements" .-> CPORT
  ROOT --> ENV
  ROOT --> SEC
  ROOT --> POOL
  ROOT --> JWKS
  ROOT --> SQL
  ROOT --> CAR
  ROOT --> HTTP
  ROOT --> UC
  SQL --> POOL
  HTTP --> JWKS
~~~

Sơ đồ diễn đạt **source dependency và quan hệ hiện thực**, không phải mọi lời gọi runtime. Application biết interface `OrderSummaryReader`, không biết `pg.Pool`. Infrastructure import contract của application để hiện thực; composition root biết tất cả concrete implementation để nối chúng lại.

### 2.1. Một lớp sai ngay cả khi chạy đúng

~~~ts
// SAI: application phụ thuộc trực tiếp triển khai.
import { Pool } from "pg";

export class ListMyOrders {
  async execute(userId: string) {
    const pool = new Pool({
      connectionString: process.env.DATABASE_URL,
    });
    const rows = await pool.query(
      "SELECT * FROM orders WHERE customer_id = $1",
      [userId],
    );
    return rows.rows;
  }
}
~~~

Vấn đề cụ thể:

- `pg` và `process.env` là chi tiết vòng ngoài bị import từ use case.
- Tạo `Pool` cho từng lần gọi, không có chủ sở hữu shutdown rõ.
- `userId` chỉ là chuỗi caller truyền vào, không phải actor đã xác thực.
- Không lọc tenant; `SELECT *` có thể đưa dữ liệu nhạy cảm/row schema vào response.
- Không validate dữ liệu row; không có error boundary trung lập driver.
- Unit test nghiệp vụ phải phụ thuộc DB config, network hoặc fake module phức tạp.

Sửa đúng **không phải** di chuyển file chứa mã trên vào thư mục `infrastructure` rồi để application gọi nó. Cần đổi **hướng phụ thuộc**: application gọi interface; adapter dùng pool.

### 2.2. Vị trí composition root

Composition root thường nằm ở entrypoint/bootstrapping của hệ thống, ví dụ `main.ts` hay module DI registration của framework. Nó **được phép** import cả application và concrete infrastructure; đây là nơi có chủ đích để tạo:

~~~text
EnvConfig → Pool → SqlOrderSummaryReader ─┐
                                         ├→ ListMyOrders interactor
Request verifier → HTTP route/controller ┘
~~~

Không để entity tự tạo dependency, không để repository tự đọc toàn bộ biến môi trường lúc mỗi query, không để use case khởi tạo HTTP client có API key.

## 3. Ví dụ xuyên suốt và các giả định nghiệp vụ

Chúng ta xây một ứng dụng minh họa:

- Endpoint `GET /my/orders?limit=20` trả các đơn của **khách đang đăng nhập** trong **tenant của họ**.
- Actor có `tenantId`, `customerId` và danh sách quyền đã được **xác minh** từ credential tin cậy.
- Use case yêu cầu `orders:read-own`. Người thiếu quyền nhận `FORBIDDEN`; không query DB.
- SQL query lọc `tenant_id` và `customer_id`, chỉ lấy các trường cần công bố.
- Danh sách tối đa 50 đơn, sắp xếp ổn định theo thời điểm và mã đơn.
- Tổng tiền đã chốt của đơn được lưu là **VND nguyên không âm**; output DTO biểu diễn bằng **chuỗi chữ số** để không mất độ chính xác JavaScript.
- Database service account chỉ có quyền cần thiết đối với schema tương ứng; các kết nối dùng pool theo vòng đời server.
- Endpoint báo giá vận chuyển (minh họa riêng) gọi carrier qua `CarrierQuoteGateway`; API key thuộc secret provider, **không** đi qua `ListMyOrders`.

Đây là quy ước giảng dạy, không phải cấu trúc bắt buộc cho mọi ứng dụng. Nếu đơn hàng có trạng thái hoặc quy tắc tiền khác, phải thay contract/domain policy có chủ đích. Nếu cần phân trang sâu, nên thiết kế keyset cursor riêng thay vì chỉ lấy `limit`.

## 4. Application port: mô tả khả năng đọc, không mô tả pool

Port mô tả **dữ liệu use case cần**, không đưa cấu trúc query/driver vào trong:

~~~ts
// application/list-my-orders-contract.ts
export type VerifiedActor = Readonly<{
  tenantId: string;
  customerId: string;
  permissions: readonly string[];
}>;

export type OrderStatus =
  | "PLACED" | "PAID" | "SHIPPED" | "CANCELLED";

export type OrderSummary = Readonly<{
  orderId: string;
  status: OrderStatus;
  placedAtEpochMs: number;
  totalVnd: string; // Số nguyên không âm, base 10.
}>;

export type OrderSummaryQuery = Readonly<{
  tenantId: string;
  customerId: string;
  limit: number;
}>;

export interface OrderSummaryReader {
  readForCustomer(
    query: OrderSummaryQuery,
  ): Promise<readonly OrderSummary[]>;
}

export type ListMyOrdersInput = Readonly<{
  actor: VerifiedActor;
  limit: number;
}>;

export type ListMyOrdersResult =
  | Readonly<{
      ok: true;
      orders: readonly OrderSummary[];
    }>
  | Readonly<{
      ok: false;
      code: "INVALID_INPUT" | "FORBIDDEN" | "DEPENDENCY_UNAVAILABLE";
    }>;

export interface ListMyOrdersInputBoundary {
  execute(input: ListMyOrdersInput):
    Promise<ListMyOrdersResult>;
}

// Lỗi kỹ thuật được adapter dịch sang contract trung lập.
export class OrderReadUnavailable extends Error {}
export class OrderStoreMisconfigured extends Error {}
export class CorruptOrderSummary extends Error {}
export class UnexpectedOrderStoreFailure extends Error {}
~~~

**Những gì cố ý không có** trong file này:

- `process.env`, `DATABASE_URL`, `POOL_MAX`, `PGPASSWORD`.
- `Pool`, `PoolClient`, `PrismaClient`, `EntityManager`, SQL row type.
- `Request`, `Response` của Express/Fastify và token JWT thô.
- Connection string, access token, credential của bên thứ ba, secret reference.

Đây là **application read projection**, không nhất thiết phải restore toàn bộ aggregate `Order` khi chỉ liệt kê bốn trường. Nhưng nếu một use case quyết định đổi trạng thái đơn, nó vẫn phải sử dụng entity/domain policy và lưu theo hợp đồng thích hợp; không dựa vào một DTO hiển thị để bỏ qua invariant.

### 4.1. Ai sở hữu việc lọc tenant?

Use case quyết định **actor chỉ được đọc đơn của mình**; SQL adapter bảo đảm áp bộ lọc tenant/customer ngay trong database query. Không tải đơn toàn hệ thống rồi để controller lọc: dữ liệu ngoài quyền đã vượt boundary, phân trang sai và dễ gây rò rỉ.

`VerifiedActor` là tên kiểu và lời hứa về nguồn gốc, **không phải chứng minh mật mã**. Authentication adapter phải xác minh credential, các trường claim và nguồn phát trước khi tạo actor. Use case tiếp tục kiểm tra quyền phù hợp.

## 5. Use case: chỉ chứa điều phối và quyền nghiệp vụ

~~~ts
// application/list-my-orders.ts
import type {
  ListMyOrdersInputBoundary,
  ListMyOrdersInput,
  ListMyOrdersResult,
  OrderSummaryReader,
} from "./list-my-orders-contract";
import {
  OrderReadUnavailable,
} from "./list-my-orders-contract";

export class ListMyOrders implements ListMyOrdersInputBoundary {
  constructor(private readonly reader: OrderSummaryReader) {}

  async execute(input: ListMyOrdersInput):
    Promise<ListMyOrdersResult> {
    if (!input ||
        !input.actor ||
        typeof input.actor.tenantId !== "string" ||
        !input.actor.tenantId.trim() ||
        typeof input.actor.customerId !== "string" ||
        !input.actor.customerId.trim() ||
        !Array.isArray(input.actor.permissions) ||
        !Number.isSafeInteger(input.limit) ||
        input.limit < 1 || input.limit > 50) {
      return { ok: false, code: "INVALID_INPUT" };
    }

    if (!input.actor.permissions.includes("orders:read-own")) {
      return { ok: false, code: "FORBIDDEN" };
    }

    try {
      const orders = await this.reader.readForCustomer({
        tenantId: input.actor.tenantId,
        customerId: input.actor.customerId,
        limit: input.limit,
      });
      return { ok: true, orders };
    } catch (error) {
      if (error instanceof OrderReadUnavailable) {
        return { ok: false, code: "DEPENDENCY_UNAVAILABLE" };
      }
      // Misconfigured/corrupt/unknown: outer error boundary xử lý.
      throw error;
    }
  }
}
~~~

Lưu ý:

1. Không có `process.env` hay constructor nhận `poolMax`.
2. Không có SQL hoặc logic tạo connection trong `execute()`.
3. Quyền `orders:read-own` thuộc **application policy**.
4. Truy vấn nhận tenant/customer từ **actor đã xác thực**.
5. Lỗi database tạm thời được biểu diễn bằng code ứng dụng; lỗi credential DB sai **không biến thành `FORBIDDEN` của người dùng**.
6. Class interactor có thể được tạo một lần khi dependency chỉ gồm các port stateless/thread-safe; nó không giữ `currentActor` hay `lastOrders` giữa các request.

### 5.1. Unit test không cần môi trường hay database

~~~ts
// application/list-my-orders.test.ts
import { strict as assert } from "node:assert";
import { ListMyOrders } from "./list-my-orders";
import type {
  OrderSummaryReader,
  OrderSummaryQuery,
} from "./list-my-orders-contract";

const received: OrderSummaryQuery[] = [];
const fake: OrderSummaryReader = {
  async readForCustomer(query) {
    received.push(query);
    return [{
      orderId: "O-1",
      status: "PAID",
      placedAtEpochMs: 1_700_000_000_000,
      totalVnd: "9007199254740993",
    }];
  },
};
const uc = new ListMyOrders(fake);
const actor = {
  tenantId: "T-1",
  customerId: "C-1",
  permissions: ["orders:read-own"],
};

const ok = await uc.execute({ actor, limit: 20 });
assert.equal(ok.ok, true);
assert.deepEqual(received, [{
  tenantId: "T-1", customerId: "C-1", limit: 20,
}]);

const denied = await uc.execute({
  actor: { ...actor, permissions: [] },
  limit: 20,
});
assert.deepEqual(denied, { ok: false, code: "FORBIDDEN" });
assert.equal(received.length, 1); // Không gọi port khi thiếu quyền.
~~~

Test này chứng minh policy và dependency boundary của use case. Nó **chưa** chứng minh SQL adapter lọc tenant, pool chỉ tạo một lần hoặc connection được release — những điểm ấy cần test riêng ở vòng ngoài.

## 6. Đọc cấu hình môi trường một lần ở startup và validate fail fast

Điều kiện triển khai thay đổi giữa development, staging, production. Use case không cần biết các môi trường ấy được đặt tên gì; nó cần cùng `OrderSummaryReader` ở mọi nơi. Thông tin thay đổi khi deploy được giải quyết trong **configuration adapter** và **composition root**.

### 6.1. Không sử dụng `process.env` rải rác

Sai:

~~~ts
// Các đoạn code bất kỳ tự đọc env, mặc định khác nhau.
const max1 = Number(process.env.POOL_MAX || 10);
const max2 = parseInt(process.env.POOL_MAX ?? "100", 10);
const issuer = process.env.JWT_ISSUER!;
~~~

Vấn đề:

- `Number("abc")` có thể thành `NaN`, không phải cấu hình hợp lệ.
- Một service dùng mặc định 10, service khác 100.
- Assertion `!` không validate runtime.
- Một biến sai có thể chỉ phát hiện khi request đầu tiên đến.
- Unit test bị phụ thuộc môi trường máy chạy; đổi `process.env` giữa các test còn có thể gây nhiễm trạng thái.

Tốt hơn: **lấy snapshot nguồn cấu hình một lần**, parse thành một object có kiểu, kiểm tra ràng buộc, rồi inject đúng thuộc tính vào adapter cần nó.

### 6.2. Phân biệt giá trị cấu hình và tham chiếu secret

Một convention minh họa:

| Key | Ví dụ | Loại |
| --- | --- | --- |
| `HTTP_PORT` | `8080` | Config không bí mật. |
| `ORDERS_DB_POOL_MAX` | `8` | Config không bí mật. |
| `ORDERS_DB_CONNECT_TIMEOUT_MS` | `2500` | Config không bí mật. |
| `ORDERS_DB_IDLE_TIMEOUT_MS` | `30000` | Config không bí mật. |
| `ORDERS_DB_DSN_SECRET_REF` | `orders/prod/connection` | **Tham chiếu** đến secret; bản thân vẫn cần kiểm soát quyền. |
| `AUTH_ISSUER` | `https://identity.example.org/` | Config nguồn xác thực đáng tin. |
| `AUTH_AUDIENCE` | `order-api` | Config audience. |
| `AUTH_JWKS_URL` | `https://identity.example.org/keys` | Config vị trí khóa công khai của issuer được tin. |
| `CARRIER_API_BASE_URL` | `https://carrier.example.org` | Config endpoint của tích hợp. |
| `CARRIER_API_KEY_SECRET_REF` | `carrier/prod/api-key` | Tham chiếu secret, không phải API key. |

**Không lưu mật khẩu DB/API key trực tiếp trong source code hoặc file cấu hình commit lên repository.** Một số nền tảng cung cấp secret manager, workload identity hoặc credential phát hành ngắn hạn; chọn cơ chế theo hạ tầng. Biến môi trường chứa secret thực đôi khi được sử dụng trong container/deployment, nhưng nó vẫn là **secret** với quyền đọc, log/redaction và rotation phù hợp, không tự biến thành thông tin công khai.

### 6.3. Typed runtime config thuần ở vòng ngoài

~~~ts
// infrastructure/config/runtime-config.ts
export type EnvironmentVariables =
  Readonly<Record<string, string | undefined>>;

export type RuntimeConfig = Readonly<{
  http: Readonly<{ port: number }>;
  database: Readonly<{
    dsnSecretRef: string;
    poolMax: number;
    connectTimeoutMs: number;
    idleTimeoutMs: number;
  }>;
  auth: Readonly<{
    issuer: string;
    audience: string;
    jwksUrl: string;
  }>;
  carrier: Readonly<{
    baseUrl: string;
    apiKeySecretRef: string;
  }>;
}>;

export class InvalidRuntimeConfig extends Error {
  constructor(readonly key: string) {
    // Không nội suy giá trị: key có thể nhắc tới credential.
    super("Cấu hình ứng dụng không hợp lệ: " + key);
  }
}

function required(
  source: EnvironmentVariables,
  key: string,
): string {
  const value = source[key];
  if (typeof value !== "string" || !value.trim()) {
    throw new InvalidRuntimeConfig(key);
  }
  return value.trim();
}

function integerInRange(
  source: EnvironmentVariables,
  key: string,
  fallback: number,
  min: number,
  max: number,
): number {
  const raw = source[key];
  if (raw === undefined) return fallback;
  if (!/^(0|[1-9][0-9]*)$/.test(raw)) {
    throw new InvalidRuntimeConfig(key);
  }
  const n = Number(raw);
  if (!Number.isSafeInteger(n) || n < min || n > max) {
    throw new InvalidRuntimeConfig(key);
  }
  return n;
}

function httpsUrl(
  source: EnvironmentVariables,
  key: string,
): string {
  const raw = required(source, key);
  let url: URL;
  try {
    url = new URL(raw);
  } catch {
    throw new InvalidRuntimeConfig(key);
  }
  if (url.protocol !== "https:" ||
      !url.hostname ||
      url.username || url.password ||
      url.hash) {
    throw new InvalidRuntimeConfig(key);
  }
  return url.toString();
}

export function loadRuntimeConfig(
  env: EnvironmentVariables,
): RuntimeConfig {
  const database = Object.freeze({
    dsnSecretRef: required(env, "ORDERS_DB_DSN_SECRET_REF"),
    poolMax: integerInRange(
      env, "ORDERS_DB_POOL_MAX", 8, 1, 100,
    ),
    connectTimeoutMs: integerInRange(
      env, "ORDERS_DB_CONNECT_TIMEOUT_MS", 2500, 100, 60000,
    ),
    idleTimeoutMs: integerInRange(
      env, "ORDERS_DB_IDLE_TIMEOUT_MS", 30000, 1000, 300000,
    ),
  });

  return Object.freeze({
    http: Object.freeze({
      port: integerInRange(env, "HTTP_PORT", 8080, 1, 65535),
    }),
    database,
    auth: Object.freeze({
      issuer: httpsUrl(env, "AUTH_ISSUER"),
      audience: required(env, "AUTH_AUDIENCE"),
      jwksUrl: httpsUrl(env, "AUTH_JWKS_URL"),
    }),
    carrier: Object.freeze({
      baseUrl: httpsUrl(env, "CARRIER_API_BASE_URL"),
      apiKeySecretRef: required(
        env, "CARRIER_API_KEY_SECRET_REF",
      ),
    }),
  });
}
~~~

Đoạn trên:

- **Không đọc trực tiếp global `process.env`**; hàm nhận nguồn cấu hình để test xác định và entrypoint đưa nguồn thật vào.
- Chỉ nhận port/pool size trong miền cho phép; giá trị sai **làm startup fail**.
- Không đưa raw config vào domain/application interface.
- Kiểm tra URL HTTPS cho các endpoint tin cậy từ deployment; **chưa** tự động bảo đảm host không bị thay qua DNS hoặc mọi rủi ro SSRF. Với cấu hình nhạy cảm, tổ chức có thể cần allowlist domain/certificate policy.
- `Object.freeze` chỉ đóng băng **nông**; code chủ động freeze các object con, và mọi field là primitive.

Giới hạn `poolMax <= 100` chỉ là guard chống cấu hình vô lý trong ví dụ, **không có nghĩa 100 là con số an toàn cho production**. Giới hạn phù hợp cần tính theo số instance, tải và khả năng DB. Một mã lỗi config có thể log **tên key**; không log `source[key]` vì đôi khi nguồn này chứa secret thật.

### 6.4. Fail fast, nhưng không tiết lộ cấu hình

Nếu thiếu `ORDERS_DB_DSN_SECRET_REF` hoặc `AUTH_ISSUER` sai định dạng, ứng dụng nên **không nhận request** khi chưa lắp được dependencies bắt buộc. Startup log có thể ghi:

~~~text
BOOT_CONFIG_INVALID key=AUTH_ISSUER
~~~

Không ghi:

~~~text
AUTH_ISSUER=https://user:password@internal-host/... is invalid
DATABASE_URL=postgres://username:password@private-db/...
~~~

Khi fail fast, hãy phân biệt **cấu hình sai** với **dependency tạm không sẵn sàng**: credential không hợp lệ cần sửa vận hành; database bị nghẽn trong thời gian ngắn có thể được giám sát/retry có giới hạn hoặc để readiness báo không sẵn sàng, tùy kiến trúc deployment.

## 7. Secret provider: giữ giá trị bí mật bên ngoài application

Thay vì truyền `carrierApiKey` vào `ReserveOrderStock` hoặc `ListMyOrders`, tạo một hợp đồng **chỉ dành cho infrastructure**:

~~~ts
// infrastructure/secrets/secret-provider.ts
export interface SecretProvider {
  getSecret(reference: string): Promise<string>;
}

export class SecretUnavailable extends Error {}
export class SecretPermissionDenied extends Error {}
export class InvalidSecret extends Error {}

export async function resolveRequiredSecret(
  provider: SecretProvider,
  reference: string,
): Promise<string> {
  if (!reference.trim()) throw new InvalidSecret();
  const value = await provider.getSecret(reference);
  if (!value || !value.trim()) throw new InvalidSecret();
  return value; // Không trim giá trị bí mật, tránh đổi secret.
}
~~~

Một implementation có thể gọi managed secrets API bằng **workload identity** được cấp quyền. Nó không được log secret hoặc trả object chứa `credential` ra ứng dụng. `SecretProvider` được đặt trong infrastructure vì **business use case không cần khái niệm “lấy secret”**.

### 7.1. Dùng credential tại điểm cần, không truyền nó xuyên tầng

~~~text
Composition root
  ├─ secretProvider.getSecret(dbDsnRef)
  │       ↓
  │    Pool factory → Pool → SqlOrderSummaryReader → application port
  └─ secretProvider + carrierKeyRef
          ↓
      Carrier API adapter → CarrierQuoteGateway → application port
~~~

Khi pool đã được tạo, `ListMyOrders` chỉ nhận reader; khi carrier được gọi, use case chỉ nhận gateway có hợp đồng nghiệp vụ. **Không có đường truyền API key hoặc mật khẩu DB từ application tới infrastructure trong mỗi request.**

### 7.2. Quyền tối thiểu và truy cập theo danh tính workload

Nếu service chỉ cần đọc đơn hàng, database account nên được cấp quyền phù hợp với thao tác đọc, không mặc định là database superuser. Nếu một service có use case cần ghi, cấp quyền dựa trên capability và boundary thực tế, kiểm soát bảng/schema/row-level security khi phù hợp.

Secret manager cũng cần **least privilege**: ứng dụng đơn hàng chỉ đọc các secret nó dùng, không liệt kê/tải tất cả key của tổ chức. Không dùng credential chung của developer để chạy production hoặc đưa private key vào artifact build.

### 7.3. Secret không phải object cấu hình “an toàn để in”

Một lỗi phổ biến:

~~~ts
logger.info({ config, secrets }); // NGUY HIỂM.
~~~

Ngay cả khi type là `Readonly` hoặc `Object.freeze`, giá trị vẫn bí mật; đóng băng không ngăn log, snapshot memory hay serialization. Cần allowlist log các trường không nhạy cảm, tránh log toàn bộ config/dependency graph.

### 7.4. Đừng trộn secret rotation và business policy

Nếu API key của carrier đổi, adapter hoặc credential provider cần làm mới token; use case không có lý do sửa. Nếu JWT issuer đổi, authentication adapter/boot config cần cập nhật tin cậy; logic “khách được xem đơn của mình” vẫn không đổi. Nếu DB credential quay vòng, pool cần có chiến lược refresh hoặc thay instance, không làm entity biết mật khẩu mới.

## 8. Connection pool: tài nguyên dùng chung nhưng không phải dữ liệu nghiệp vụ

Mở một kết nối database thường có chi phí thiết lập network, authentication và session. Pool tái sử dụng các connection đã thiết lập, giới hạn số connection active/idle và quản lý hàng chờ acquisition. Nhưng **pool là tài nguyên hạ tầng**, không phải repository nghiệp vụ.

### 8.1. Anti-pattern: tạo pool trong mỗi lời gọi use case

~~~ts
// Sai: 100 request có thể tạo 100 pool khác nhau.
async function execute() {
  const pool = new Pool({ connectionString: process.env.DATABASE_URL });
  const rows = await pool.query("SELECT ...");
  return rows.rows;
}
~~~

Nếu mỗi pool cho phép tối đa 10 connection và có 100 pool, **tiềm năng kết nối** lên đến 1.000 chỉ riêng process đó, dù cấu hình thực/nhu cầu có thể không dùng hết. Không có owner rõ của `pool.end()` còn gây connection leak. Đúng hơn: tạo **một pool hoặc một số pool được quản lý rõ theo data source** ở composition root và inject vào các SQL adapters.

### 8.2. Lifetime gợi ý

| Đối tượng | Lifetime khuyến nghị | Vì sao |
| --- | --- | --- |
| Parsed runtime config | Theo quá trình khởi động/phiên config. | Một snapshot đã validate, không đọc rải rác. |
| Secret manager client | Thường application-scoped. | Dùng chung client/identity; policy refresh riêng. |
| Database pool | Application/process-scoped, theo datasource. | Tái sử dụng kết nối, giới hạn số connection. |
| SQL repository adapter stateless | Có thể application-scoped. | Giữ pool, không giữ current user/query result. |
| HTTP request actor | **Mỗi request**. | Đúng danh tính và quyền, không dùng chung mutable state. |
| Transaction connection/client | **Mỗi transaction**; pinned. | Cùng transaction phải dùng đúng session; release sau khi xong. |
| Request-specific presenter/result | Mỗi operation hoặc stateless presenter. | Không chia sẻ output nhạy cảm qua request. |
| External API client | Application-scoped nếu thread-safe/stateless. | Cấu hình dùng chung, secret acquisition/refresh đúng. |

Một repository singleton **có thể an toàn** nếu chỉ giữ pool và không lưu `this.currentTenant`, `lastRow`, `currentClient`. Ngược lại, request scope không tự chữa việc lưu output vào biến module hoặc cache global không phân quyền.

### 8.3. Ngân sách connection khi autoscaling

Một ước lượng **giới hạn trên theo cấu hình**:

\[
C_{\text{possible}} \approx N_{\text{instances}} \times P_{\text{max per instance}}
\]

Nếu triển khai 24 instance và mỗi instance cấu hình `poolMax=8`, các instance có thể cần đến **192 connection** (chưa tính maintenance, worker, migration, admin, các service khác). Đây không phải số connection thực tế luôn mở; pool thường mở theo nhu cầu và giữ idle tùy cấu hình.

Khi thiết kế, cần tính:

- Giới hạn connection tổng và phần dành cho quản trị/replication/maintenance.
- Số app instances tối đa trong autoscale và deployment overlap.
- Số worker/background process có pool riêng.
- Số DB hoặc role/tenant có pool riêng, nếu có.
- Thời gian query/transaction/lock và tốc độ request.
- Hàng đợi acquisition, timeout và backpressure.

**Tăng `poolMax` không phải luôn làm ứng dụng nhanh hơn**: database có thể nghẽn CPU/IO hoặc quá nhiều session cạnh tranh, gây p95/p99 xấu hơn. Cần đo và chọn theo workload thật.

## 9. Tạo Pool ở infrastructure, chỉ một lần theo datasource

Ví dụ dùng `pg` (PostgreSQL driver) **chỉ trong infrastructure**:

~~~ts
// infrastructure/db/create-orders-pool.ts
import { Pool } from "pg";
import type { RuntimeConfig } from "../config/runtime-config";

export interface InfrastructureLogger {
  error(event: Readonly<{
    code: string;
    component: string;
  }>): void;
}

export function createOrdersPool(
  databaseDsn: string,
  config: RuntimeConfig["database"],
  logger: InfrastructureLogger,
): Pool {
  if (!databaseDsn || !databaseDsn.trim()) {
    throw new Error("DB credential chưa sẵn sàng");
  }

  const pool = new Pool({
    connectionString: databaseDsn,
    max: config.poolMax,
    connectionTimeoutMillis: config.connectTimeoutMs,
    idleTimeoutMillis: config.idleTimeoutMs,
    // TLS/CA/certificate policy phải được cấu hình chính xác
    // theo nhà cung cấp và môi trường triển khai.
  });

  // Pool có thể phát lỗi từ idle connection ngoài query đang chờ.
  pool.on("error", () => {
    logger.error({
      code: "DB_POOL_IDLE_CLIENT_ERROR",
      component: "OrdersPool",
    });
  });
  return pool;
}
~~~

Đoạn code chỉ minh họa vòng đời và cấu hình của pool, **chưa phải mẫu TLS production hoàn chỉnh**. Khi kết nối DB qua mạng, cần kiểm tra TLS, CA, hostname và chính sách của nhà cung cấp/driver. **Không sử dụng `rejectUnauthorized: false` để “sửa” lỗi certificate**; nó làm suy yếu xác thực server. Nếu credential là token ngắn hạn, pool factory còn phải có chiến lược cấp lại credential cho connection mới hoặc thay pool an toàn khi rotation.

### 9.1. `pool.query` so với `pool.connect`

Một lệnh SQL độc lập:

~~~ts
const result = await pool.query(
  "SELECT id FROM orders WHERE tenant_id = $1 LIMIT $2",
  [tenantId, 10],
);
~~~

`pool.query` tự acquire/release client theo hợp đồng driver, phù hợp khi chỉ cần **một câu query không yêu cầu giữ session riêng**.

Khi cần nhiều statement trong **cùng transaction**, phải acquire một client:

~~~ts
const client = await pool.connect();
try {
  await client.query("BEGIN");
  await client.query(
    "UPDATE inventory SET reserved = reserved + $1 " +
    "WHERE tenant_id = $2 AND sku = $3 " +
    "AND on_hand - reserved >= $1",
    [quantity, tenantId, sku],
  );
  // Các statement tiếp theo phải dùng cùng "client".
  await client.query("COMMIT");
} catch (error) {
  try {
    await client.query("ROLLBACK");
  } catch {
    // Ghi metric lỗi rollback nội bộ; không log SQL params.
  }
  throw error;
} finally {
  client.release();
}
~~~

**Lưu ý:** Đoạn transaction ở trên chỉ minh họa **connection pinning**, chưa phân loại kết quả commit chưa chắc chắn, lỗi rollback hoặc trách nhiệm kiểm tra `rowCount`. Trong production, nên đặt cơ chế này trong **transaction/UoW adapter** với contract chặt; **không** copy vào application use case.

Tuyệt đối không dùng `pool.query("BEGIN")` rồi `pool.query("UPDATE ...")` và `pool.query("COMMIT")` để dựng transaction nhiều lệnh: mỗi lần `pool.query` có thể dùng **connection khác nhau**.

### 9.2. Tài nguyên được tạo một lần nhưng mỗi request dùng context riêng

~~~ts
// Đúng: một pool, một repository adapter stateless.
const ordersPool = createOrdersPool(dbDsn, config.database, logger);
const reader = new PgOrderSummaryReader(ordersPool);
const useCase = new ListMyOrders(reader);

// Mỗi request truyền actor riêng, không sửa field global:
await useCase.execute({ actor: actorA, limit: 20 });
await useCase.execute({ actor: actorB, limit: 20 });
~~~

Trong kiến trúc này, shared pool quản lý **kênh kết nối**, không lưu `currentCustomerId`. Actor được truyền vào use case, rồi port query. Nếu repository có field `this.currentTenant` hoặc dùng biến module để giữ filter hiện tại, yêu cầu A/B có thể xen kẽ và rò dữ liệu chéo tenant.

## 10. SQL adapter: DB credential chỉ ở pool, output chỉ có dữ liệu cần dùng

Adapter nhận `Pool` qua constructor. Nó **không tự đọc `DATABASE_URL`** mỗi lần query và không cần quyền truy cập secret provider.

~~~ts
// infrastructure/sql/pg-order-summary-reader.ts
import type { Pool } from "pg";
import type {
  OrderSummaryReader,
  OrderSummaryQuery,
  OrderSummary,
  OrderStatus,
} from "../../application/list-my-orders-contract";
import {
  OrderReadUnavailable,
  OrderStoreMisconfigured,
  CorruptOrderSummary,
  UnexpectedOrderStoreFailure,
} from "../../application/list-my-orders-contract";

type DbOrderRow = Readonly<{
  id: unknown;
  status: unknown;
  placed_at_ms_text: unknown;
  total_vnd_text: unknown;
}>;

function sqlCode(error: unknown): string | null {
  if (!error || typeof error !== "object") return null;
  const value = (error as { code?: unknown }).code;
  return typeof value === "string" ? value : null;
}

function toBoundaryError(error: unknown): Error {
  // Các SQLSTATE bên dưới minh họa PostgreSQL;
  // một ORM có thể bọc code ở vị trí khác.
  const code = sqlCode(error);
  if (code === "08001" || code === "08006" ||
      code === "57P01" || code === "53300") {
    return new OrderReadUnavailable();
  }
  if (code === "28P01" || code === "42501") {
    // Quyền tài khoản DB, KHÔNG phải actor thiếu permission.
    return new OrderStoreMisconfigured();
  }
  return new UnexpectedOrderStoreFailure();
}

function requiredText(raw: unknown): string {
  if (typeof raw !== "string" || !raw.trim()) {
    throw new CorruptOrderSummary();
  }
  return raw;
}

function orderStatus(raw: unknown): OrderStatus {
  switch (raw) {
    case "PLACED":
    case "PAID":
    case "SHIPPED":
    case "CANCELLED":
      return raw;
    default:
      throw new CorruptOrderSummary();
  }
}

function unsignedIntegerText(raw: unknown): string {
  if (typeof raw !== "string" ||
      !/^(0|[1-9][0-9]*)$/.test(raw)) {
    throw new CorruptOrderSummary();
  }
  return raw;
}

function epochMilliseconds(raw: unknown): number {
  const s = unsignedIntegerText(raw);
  const value = BigInt(s);
  if (value > 8_640_000_000_000_000n) {
    throw new CorruptOrderSummary();
  }
  return Number(value); // Nằm trong vùng số nguyên an toàn.
}

function mapRow(row: DbOrderRow): OrderSummary {
  return Object.freeze({
    orderId: requiredText(row.id),
    status: orderStatus(row.status),
    placedAtEpochMs: epochMilliseconds(row.placed_at_ms_text),
    totalVnd: unsignedIntegerText(row.total_vnd_text),
  });
}

export class PgOrderSummaryReader
  implements OrderSummaryReader {
  constructor(private readonly pool: Pool) {}

  async readForCustomer(
    query: OrderSummaryQuery,
  ): Promise<readonly OrderSummary[]> {
    if (!query ||
        typeof query.tenantId !== "string" ||
        !query.tenantId.trim() ||
        typeof query.customerId !== "string" ||
        !query.customerId.trim() ||
        !Number.isSafeInteger(query.limit) ||
        query.limit < 1 || query.limit > 50) {
      throw new TypeError("OrderSummaryQuery không hợp lệ");
    }

    let rows: readonly DbOrderRow[];
    try {
      const result = await this.pool.query<DbOrderRow>(
        "SELECT id, status, " +
        "placed_at_epoch_ms::text AS placed_at_ms_text, " +
        "total_vnd::text AS total_vnd_text " +
        "FROM orders " +
        "WHERE tenant_id = $1 AND customer_id = $2 " +
        "ORDER BY placed_at_epoch_ms DESC, id DESC " +
        "LIMIT $3",
        [query.tenantId, query.customerId, query.limit],
      );
      rows = result.rows;
    } catch (error) {
      throw toBoundaryError(error);
    }

    // Mapping tách khỏi try/catch I/O: row sai ≠ network lỗi.
    if (rows.length > query.limit) {
      throw new CorruptOrderSummary();
    }
    return Object.freeze(rows.map(mapRow));
  }
}
~~~

Tại ranh giới:

- `pg.Pool` chỉ xuất hiện trong infrastructure.
- Một adapter dùng `pool.query` cho một SELECT; nó không mở kết nối mới cho từng row.
- Tenant/customer luôn được bind thành **SQL parameters**, không nội suy input vào câu SQL.
- `SELECT` chỉ trả bốn trường cần thiết; không phát tán toàn bộ row database, internal notes hay payment token.
- `total_vnd` được map thành **chuỗi số nguyên**. Không ép giá trị tiền lớn qua `Number` rồi làm tròn.
- Kết quả mapping là object mới, không phải ORM proxy/connection handle.
- Driver failure được chuyển thành lỗi trung lập application. **`42501` là quyền DB account, không thể map thành `FORBIDDEN` của actor**.

Trong hệ thống thật, nếu `placed_at_epoch_ms` lưu kiểu timestamp thay vì integer milliseconds, mapper phải chuyển đúng UTC/epoch contract. Không được dùng `new Date(ambiguousLocaleString)` rồi đoán timezone. Nếu output cần tổng sau giảm giá, thuế, phí, phải đọc giá trị authoritative hoặc thực hiện domain policy phù hợp, không tùy tiện đặt tên `totalVnd` cho một subtotal giản lược.

### 10.1. `StoreUnavailable` không đồng nghĩa `NOT_FOUND`

Lỗi kết nối, timeout chờ pool hoặc database fail **không chứng minh** khách không có đơn. Nếu adapter bắt mọi exception rồi trả `[]`, UI có thể hiển thị “chưa từng đặt hàng”, đồng thời monitoring mất dấu outage. Tách rõ:

| Tình huống | Ý nghĩa | Hướng xử lý |
| --- | --- | --- |
| Query thành công, `rows.length=0`. | Không có đơn phù hợp trong scope. | Trả mảng rỗng. |
| Pool timeout/DB không sẵn sàng. | Không thực hiện được đọc dữ liệu tin cậy. | `OrderReadUnavailable` hoặc internal fault. |
| DB credential hết hiệu lực. | Cấu hình/secret hạ tầng sai. | `OrderStoreMisconfigured` và cảnh báo vận hành. |
| Row sai status hoặc tiền. | Lỗi mapping/data integrity. | `CorruptOrderSummary`; không giả làm rỗng. |
| Query có lỗi code chưa biết. | Không thể suy đoán nguyên nhân. | `UnexpectedOrderStoreFailure`. |

### 10.2. Có nên catch lỗi pool exhaustion theo code?

`pool.connect()` hoặc `pool.query()` có thể thất bại do **client-side timeout chờ một client rảnh**, không nhất thiết có SQLSTATE `53300`. Ở ví dụ `toBoundaryError` chỉ xử lý vài mã cụ thể; trong triển khai production cần phân loại thêm các **typed error của pool/driver mà thư viện thật công bố** và đưa chúng về `OrderReadUnavailable` khi đúng bản chất. Không dùng `error.message.includes("timeout")` làm hợp đồng lâu dài và không bắt mọi TypeError/bug rồi giả thành unavailable.

## 11. Xác thực người gọi tại input adapter, ủy quyền tại use case

Mọi request mang access token phải đi qua **authentication boundary** trước khi tạo `VerifiedActor`. Việc parse payload JWT bằng `Buffer.from(token.split(".")[1])` chỉ là giải mã dữ liệu không đáng tin, **không phải xác minh chữ ký**.

Một quy trình đúng:

1. Lấy credential từ `Authorization: Bearer ...` qua HTTPS.
2. Xác minh chữ ký bằng tập khóa **được tin theo issuer đã cấu hình**.
3. Kiểm tra `issuer`, `audience`, thời gian hết hạn, thuật toán hỗ trợ và các claim bắt buộc.
4. Map claim đáng tin thành `VerifiedActor` với `tenantId`, `customerId` và permissions được chấp nhận.
5. Chỉ sau đó gọi use case; use case tiếp tục kiểm tra permission và giới hạn tài nguyên.

### 11.1. Ví dụ adapter xác minh JWT

~~~ts
// infrastructure/auth/jwt-actor-verifier.ts
import { createRemoteJWKSet, jwtVerify } from "jose";
import type {
  VerifiedActor,
} from "../../application/list-my-orders-contract";
import type { RuntimeConfig } from "../config/runtime-config";

export class UnauthenticatedRequest extends Error {}

export class JwtActorVerifier {
  private readonly keySet;
  private readonly config: RuntimeConfig["auth"];

  constructor(config: RuntimeConfig["auth"]) {
    this.config = config;
    this.keySet = createRemoteJWKSet(new URL(config.jwksUrl));
  }

  async verifyBearer(
    authorizationHeader: unknown,
  ): Promise<VerifiedActor> {
    if (typeof authorizationHeader !== "string") {
      throw new UnauthenticatedRequest();
    }
    const match = /^Bearer ([A-Za-z0-9_.-]+)$/i.exec(
      authorizationHeader,
    );
    if (!match || match[1].length > 8192) {
      throw new UnauthenticatedRequest();
    }

    let claims: Awaited<ReturnType<typeof jwtVerify>>["payload"];
    try {
      const verified = await jwtVerify(match[1], this.keySet, {
        issuer: this.config.issuer,
        audience: this.config.audience,
        algorithms: ["RS256"], // Theo hợp đồng với issuer đã chọn.
      });
      claims = verified.payload;
    } catch {
      // Không gửi token hoặc raw verifier error ra client/log.
      throw new UnauthenticatedRequest();
    }

    const tenantId = claims.tenant_id;
    const customerId = claims.sub;
    const permissions = claims.permissions;

    if (typeof tenantId !== "string" ||
        !tenantId.trim() ||
        typeof customerId !== "string" ||
        !customerId.trim() ||
        !Array.isArray(permissions) ||
        !permissions.every(
          (p): p is string => typeof p === "string",
        )) {
      throw new UnauthenticatedRequest();
    }

    return Object.freeze({
      tenantId,
      customerId,
      permissions: Object.freeze([...permissions]),
    });
  }
}
~~~

Ví dụ dùng API của thư viện xác minh JWT để minh họa cách đặt công nghệ ở infrastructure; cần đối chiếu **phiên bản thư viện, thuật toán và claim contract** với identity provider thật. Một hệ thống có thể dùng opaque token/introspection thay JWT, hoặc mTLS/service identity; khi đó thay authentication adapter, không sửa `ListMyOrders`.

**Phân biệt lỗi:** verifier không xác thực được token → **UNAUTHENTICATED/HTTP 401**; actor xác thực nhưng thiếu `orders:read-own` → **FORBIDDEN/HTTP 403**. Nếu hệ thống JWKS/identity provider mất kết nối, cần phân loại tình trạng dependency riêng thay vì mặc định coi mọi lỗi kỹ thuật là token sai, tùy security policy và failure modes được hỗ trợ.

### 11.2. Actor không được lấy từ request body

Sai:

~~~ts
const actor = {
  tenantId: req.body.tenantId,
  customerId: req.query.customerId,
  permissions: req.body.permissions,
};
~~~

Đúng là **HTTP middleware/adapter** truyền actor đã được xác minh:

~~~ts
const actor = await verifier.verifyBearer(
  req.headers.authorization,
);
const result = await useCase.execute({ actor, limit: 20 });
~~~

`sub` của JWT trong ví dụ được giả định là `customerId`. Nếu identity provider dùng `sub` làm ID đăng nhập chung và customer ID được map qua bảng nội bộ, phải có bước **identity mapping có contract** trước khi tạo `VerifiedActor`, không ép mọi token có `sub` bất kỳ thành một customer.

### 11.3. Authorization là policy, không phải phần của pool

Pool không được có `currentUser` hay `currentTenant` trong singleton field. Use case biết actor cần permission; SQL adapter ràng buộc tenant/customer trong câu query. Nếu muốn dùng database Row-Level Security, cần chọn thiết kế session/transaction context riêng, đặc biệt khi pool tái sử dụng connection (xem mục 16).

### 11.4. Token hợp lệ nhưng quyền có thể đã thay đổi

Một access token có hạn sử dụng; permissions bên trong có thể **cũ** nếu quyền đã bị thu hồi sau lúc phát hành. Hệ thống thật phải xác định chính sách thời hạn token, revocation/introspection, session expiry và quyền động. Không dựa vào chữ ký hợp lệ để khẳng định quyền không bao giờ đổi. Use case giữ quyền business cụ thể và có thể tham chiếu authorization port nếu cần dữ liệu quyền cập nhật.

## 12. Gateway đối tác: API key nằm ở adapter, không nằm trong business input

Cùng nguyên tắc áp dụng cho dịch vụ hãng giao hàng. Một use case cần **báo giá giao hàng**, không cần biết hãng dùng header `X-Api-Key` hay OAuth bearer token.

### 12.1. Port ở application diễn đạt nghiệp vụ

~~~ts
// application/carrier-quote-contract.ts
export type ShippingQuoteInput = Readonly<{
  provinceCode: string;
  weightGrams: number;
}>;

export type ShippingQuote = Readonly<{
  priceVnd: string;
  estimatedBusinessDays: number;
}>;

export interface CarrierQuoteGateway {
  getQuote(input: ShippingQuoteInput): Promise<ShippingQuote>;
}

export class CarrierUnavailable extends Error {}
export class CarrierMisconfigured extends Error {}
export class InvalidCarrierResponse extends Error {}
~~~

Không có `apiKey`, `Authorization`, HTTP status, URL provider hay SDK response object trong hợp đồng này. Use case có thể kiểm tra địa bàn, trọng lượng, quyền xem báo giá rồi gọi `CarrierQuoteGateway` và trả dữ liệu nghiệp vụ trung lập.

### 12.2. Adapter dùng secret provider, HTTPS và timeout

~~~ts
// infrastructure/carrier/http-carrier-quote-gateway.ts
import type {
  CarrierQuoteGateway,
  ShippingQuoteInput,
  ShippingQuote,
} from "../../application/carrier-quote-contract";
import {
  CarrierUnavailable,
  CarrierMisconfigured,
  InvalidCarrierResponse,
} from "../../application/carrier-quote-contract";
import type {
  SecretProvider,
} from "../secrets/secret-provider";
import { resolveRequiredSecret } from "../secrets/secret-provider";

interface HttpJsonClient {
  postJson(
    url: string,
    options: Readonly<{
      headers: Readonly<Record<string, string>>;
      body: unknown;
      timeoutMs: number;
    }>,
  ): Promise<Readonly<{ status: number; body: unknown }>>;
}

function record(value: unknown): Record<string, unknown> {
  if (!value || typeof value !== "object" ||
      Array.isArray(value)) {
    throw new InvalidCarrierResponse();
  }
  return value as Record<string, unknown>;
}

export class HttpCarrierQuoteGateway
  implements CarrierQuoteGateway {
  constructor(
    private readonly baseUrl: string,
    private readonly keyRef: string,
    private readonly secrets: SecretProvider,
    private readonly http: HttpJsonClient,
  ) {}

  async getQuote(
    input: ShippingQuoteInput,
  ): Promise<ShippingQuote> {
    if (!input ||
        typeof input.provinceCode !== "string" ||
        !input.provinceCode.trim() ||
        !Number.isSafeInteger(input.weightGrams) ||
        input.weightGrams <= 0) {
      throw new TypeError("Thông số báo giá không hợp lệ");
    }

    // Credential chỉ nằm trong infrastructure adapter.
    let apiKey: string;
    try {
      apiKey = await resolveRequiredSecret(
        this.secrets, this.keyRef,
      );
    } catch {
      throw new CarrierMisconfigured();
    }

    let reply: Readonly<{ status: number; body: unknown }>;
    try {
      reply = await this.http.postJson(
        new URL("/quotes", this.baseUrl).toString(),
        {
          headers: { "X-Api-Key": apiKey },
          body: {
            province_code: input.provinceCode,
            weight_grams: input.weightGrams,
          },
          timeoutMs: 3000,
        },
      );
    } catch {
      // Trong implementation thật phân loại thêm abort/network
      // và loại lỗi client HTTP có contract được tài liệu hóa.
      throw new CarrierUnavailable();
    }

    if (reply.status === 401 || reply.status === 403) {
      throw new CarrierMisconfigured();
    }
    if (reply.status === 429 || reply.status === 503) {
      throw new CarrierUnavailable();
    }
    if (reply.status !== 200) {
      throw new InvalidCarrierResponse();
    }

    const body = record(reply.body);
    if (typeof body.price_vnd !== "string" ||
        !/^(0|[1-9][0-9]*)$/.test(body.price_vnd) ||
        !Number.isSafeInteger(body.days) ||
        typeof body.days !== "number" ||
        body.days < 1 || body.days > 60) {
      throw new InvalidCarrierResponse();
    }
    return {
      priceVnd: body.price_vnd,
      estimatedBusinessDays: body.days,
    };
  }
}
~~~

**Đây là protocol carrier giả định**: ví dụ sử dụng `POST /quotes`, `X-Api-Key`, `price_vnd` và `days` để minh họa boundary, không khẳng định một hãng cụ thể có API như vậy. Adapter thật phải theo tài liệu provider về endpoint, cách xác thực, retry/rate limit, schema, validation và timeout.

**Lỗi 401/403 từ carrier** nghĩa credential của *dịch vụ tích hợp* không được chấp nhận, **không có nghĩa actor đang dùng API của chúng ta thiếu quyền**. Secret manager gặp lỗi mạng cũng không luôn là “cấu hình sai”: ví dụ trên cố ý đơn giản hóa catch khi lấy secret; production nên phân biệt `SecretUnavailable` (tạm thời) và `SecretPermissionDenied`/`InvalidSecret` (quyền/cấu hình) để retry, alert đúng.

### 12.3. Có nên đọc secret trên mọi request?

Ví dụ trên lấy secret ở mỗi lời gọi để giữ code dễ theo dõi, nhưng service thật có thể cần cache **theo secret reference + version** với TTL/refresh có kiểm soát; mọi request gọi secret manager trực tiếp có thể tăng latency và làm dependency thứ ba trở thành điểm nghẽn.

Nếu cache credential:

- Bảo đảm thời hạn/token rotation được hỗ trợ.
- Không log cache contents; không dùng credential làm key hiển thị.
- Tránh cache vô thời hạn khi quyền bị thu hồi.
- Khi nhận lỗi xác thực provider, có thể invalidate credential cache theo policy và retry **có giới hạn** nếu request idempotent.
- Không lưu “API key hiện tại của user A” vào singleton nếu credential thực ra thuộc nhiều tenant khác nhau.

**Secret caching là quyết định hạ tầng**, không chuyển `secretRefreshSeconds` hay `providerApiKey` vào domain.

### 12.4. Use case báo giá vẫn sở hữu quyền và input policy

Không nên vì có `CarrierQuoteGateway` mà để HTTP controller gọi thẳng gateway rồi bỏ qua policy. Một interactor nhỏ vẫn làm đúng trách nhiệm của application:

~~~ts
// application/get-shipping-quote.ts
import type {
  VerifiedActor,
} from "./list-my-orders-contract";
import type {
  CarrierQuoteGateway, ShippingQuote,
} from "./carrier-quote-contract";
import {
  CarrierUnavailable,
} from "./carrier-quote-contract";

export type GetShippingQuoteInput = Readonly<{
  actor: VerifiedActor;
  provinceCode: string;
  weightGrams: number;
}>;

export type GetShippingQuoteResult =
  | Readonly<{ ok: true; quote: ShippingQuote }>
  | Readonly<{
      ok: false;
      code: "INVALID_INPUT" | "FORBIDDEN" |
        "DEPENDENCY_UNAVAILABLE";
    }>;

export interface GetShippingQuoteInputBoundary {
  execute(input: GetShippingQuoteInput):
    Promise<GetShippingQuoteResult>;
}

export class GetShippingQuote implements GetShippingQuoteInputBoundary {
  constructor(private readonly gateway: CarrierQuoteGateway) {}

  async execute(
    input: GetShippingQuoteInput,
  ): Promise<GetShippingQuoteResult> {
    if (!input ||
        !input.actor ||
        typeof input.actor.tenantId !== "string" ||
        !input.actor.tenantId.trim() ||
        typeof input.actor.customerId !== "string" ||
        !input.actor.customerId.trim() ||
        !Array.isArray(input.actor.permissions) ||
        typeof input.provinceCode !== "string" ||
        !/^[A-Za-z0-9-]{2,20}$/.test(input.provinceCode) ||
        !Number.isSafeInteger(input.weightGrams) ||
        input.weightGrams <= 0) {
      return { ok: false, code: "INVALID_INPUT" };
    }
    if (!input.actor.permissions.includes("shipping:quote")) {
      return { ok: false, code: "FORBIDDEN" };
    }
    try {
      const quote = await this.gateway.getQuote({
        provinceCode: input.provinceCode,
        weightGrams: input.weightGrams,
      });
      return { ok: true, quote };
    } catch (error) {
      if (error instanceof CarrierUnavailable) {
        return { ok: false, code: "DEPENDENCY_UNAVAILABLE" };
      }
      // CarrierMisconfigured và invalid vendor response
      // thuộc sự cố nội bộ, không gán thành quyền của user.
      throw error;
    }
  }
}
~~~

Application nhận **capability báo giá**, không nhận API key, HTTP client hay secret provider. Controller gọi `GetShippingQuoteInputBoundary` sau khi xác thực actor. Quy tắc giá cụ thể của hãng còn có thể cần kiểm tra hiệu lực báo giá, quy đổi tiền tệ hoặc version; khi có, phải mô hình hóa riêng thay vì tin mọi response vendor là giá thanh toán cuối cùng.

## 13. HTTP adapter: tách xác thực, authorization và lỗi hạ tầng

Mã minh họa dưới đây dùng shape tương tự Express; các kiểu `Router`, `req`, `res` và `next` thuộc vòng ngoài. Mục tiêu là nhìn thấy ranh giới:

~~~ts
// infrastructure/http/list-my-orders-route.ts (minh họa)
import type {
  ListMyOrdersInputBoundary,
} from "../../application/list-my-orders-contract";
import {
  JwtActorVerifier,
  UnauthenticatedRequest,
} from "../auth/jwt-actor-verifier";

function readLimit(raw: unknown): number | null {
  if (raw === undefined) return 20;
  if (typeof raw !== "string" ||
      !/^[1-9][0-9]?$/.test(raw)) return null;
  const value = Number(raw);
  return value >= 1 && value <= 50 ? value : null;
}

export function registerListMyOrdersRoute(
  router: Router,
  verifier: JwtActorVerifier,
  useCase: ListMyOrdersInputBoundary,
): void {
  router.get("/my/orders", async (req, res, next) => {
    // Response nhạy cảm: không cache công khai.
    res.setHeader("Cache-Control", "no-store");
    try {
      let actor;
      try {
        actor = await verifier.verifyBearer(
          req.headers.authorization,
        );
      } catch (error) {
        if (error instanceof UnauthenticatedRequest) {
          res.status(401).json({ code: "UNAUTHENTICATED" });
          return;
        }
        throw error;
      }

      const limit = readLimit(req.query.limit);
      if (limit === null) {
        res.status(400).json({ code: "INVALID_INPUT" });
        return;
      }

      const result = await useCase.execute({ actor, limit });
      if (!result.ok) {
        const status = result.code === "FORBIDDEN" ? 403 :
          result.code === "INVALID_INPUT" ? 400 : 503;
        res.status(status).json({ code: result.code });
        return;
      }
      res.status(200).json({ orders: result.orders });
    } catch (error) {
      next(error);
    }
  });
}
~~~

Application không biết JWT, Express, cache header hoặc HTTP status. Một CLI/worker khác có thể dựng actor bằng cơ chế identity được tin tương ứng rồi gọi `ListMyOrders` với cùng policy quyền. Một presenter frontend có thể format `totalVnd` bằng `BigInt`/decimal theo locale, không yêu cầu SQL trả chuỗi có ký hiệu tiền.

### 13.1. Không trả nguyên exception của driver/JWT/secret manager

Đoạn route chỉ trả code ổn định. Error handler vòng ngoài có thể bắt `OrderStoreMisconfigured` và `CorruptOrderSummary` thành thông điệp lỗi nội bộ chung, ghi **correlation ID** và metric tương ứng. Không serialize raw exception:

~~~ts
// SAI:
res.status(500).json({
  message: error.message,
  stack: error.stack,
  config: process.env,
});
~~~

Thông tin raw driver có thể chứa SQL text, đường dẫn, hostname, query params hoặc credential; thông tin verifier có thể chứa token claim không cần công bố. Chỉ log metadata an toàn theo allowlist và phân quyền truy cập logs.

## 14. Composition root: lắp ứng dụng mà không đưa config vào business

Composition root nằm ở **entrypoint**, nơi đủ quyền biết driver, config, secret manager và framework. Nó tạo một object graph theo thứ tự:

1. Parse/validate runtime config.
2. Khởi tạo secret provider dựa trên workload identity.
3. Lấy DB DSN secret và tạo một `Pool` với lifetime thuộc application.
4. Tạo SQL reader từ pool, inject vào `ListMyOrders`.
5. Tạo JWT verifier từ issuer/audience/JWKS URL.
6. Tạo carrier adapter từ base URL, secret reference, secret provider và HTTP client.
7. Gắn use cases với controllers/routes; không cho controller truy cập driver trực tiếp.
8. Khởi động HTTP server khi những phụ thuộc bắt buộc đã sẵn sàng.
9. Đăng ký shutdown để ngừng nhận request, đóng transaction còn dang dở theo policy và `pool.end()`.

### 14.1. Ví dụ composition root có injection rõ

~~~ts
// infrastructure/bootstrap/application-bootstrap.ts
import type {
  EnvironmentVariables,
} from "../config/runtime-config";
import { loadRuntimeConfig } from "../config/runtime-config";
import type {
  SecretProvider,
} from "../secrets/secret-provider";
import {
  resolveRequiredSecret,
} from "../secrets/secret-provider";
import {
  createOrdersPool,
  type InfrastructureLogger,
} from "../db/create-orders-pool";
import { PgOrderSummaryReader } from
  "../sql/pg-order-summary-reader";
import { JwtActorVerifier } from "../auth/jwt-actor-verifier";
import { ListMyOrders } from "../../application/list-my-orders";
import { GetShippingQuote } from
  "../../application/get-shipping-quote";
import { HttpCarrierQuoteGateway } from
  "../carrier/http-carrier-quote-gateway";

// Những interface này ở vòng bootstrap, không thuộc application.
interface AppHttpServer {
  start(port: number): Promise<void>;
  stopAcceptingAndDrain(): Promise<void>;
}
interface AppHttpServerFactory {
  create(dependencies: {
    listMyOrders: ListMyOrders;
    shippingQuote: GetShippingQuote;
    verifier: JwtActorVerifier;
  }): AppHttpServer;
}
interface CarrierHttpClient {
  postJson(
    url: string,
    options: {
      headers: Readonly<Record<string, string>>;
      body: unknown;
      timeoutMs: number;
    },
  ): Promise<Readonly<{ status: number; body: unknown }>>;
}

export async function buildApplication(deps: {
  env: EnvironmentVariables;
  secrets: SecretProvider;
  logger: InfrastructureLogger;
  carrierHttp: CarrierHttpClient;
  httpServerFactory: AppHttpServerFactory;
}): Promise<{
  start(): Promise<void>;
  stop(): Promise<void>;
}> {
  const config = loadRuntimeConfig(deps.env);
  const dbDsn = await resolveRequiredSecret(
    deps.secrets, config.database.dsnSecretRef,
  );
  const pool = createOrdersPool(
    dbDsn, config.database, deps.logger,
  );

  try {
    // Lỗi kết nối được xử lý ở startup/readiness của hệ thống.
    await pool.query("SELECT 1");

    const reader = new PgOrderSummaryReader(pool);
    const listMyOrders = new ListMyOrders(reader);
    const verifier = new JwtActorVerifier(config.auth);
    const carrierQuoteGateway = new HttpCarrierQuoteGateway(
      config.carrier.baseUrl,
      config.carrier.apiKeySecretRef,
      deps.secrets,
      deps.carrierHttp,
    );
    const shippingQuote = new GetShippingQuote(carrierQuoteGateway);
    const server = deps.httpServerFactory.create({
      listMyOrders,
      shippingQuote,
      verifier,
    });

    let stopped = false;
    return {
      async start() {
        if (stopped) throw new Error("Ứng dụng đã đóng");
        await server.start(config.http.port);
      },
      async stop() {
        if (stopped) return;
        stopped = true;
        try {
          await server.stopAcceptingAndDrain();
        } finally {
          await pool.end();
        }
      },
    };
  } catch (error) {
    await pool.end(); // Startup lỗi không giữ pool mở.
    throw error;
  }
}
~~~

Ở ví dụ, `buildApplication` nhận secret provider, HTTP client và server factory từ **bootstrap framework** (chưa minh họa implementation cụ thể). Chúng được tạo ở vòng infrastructure, thường từ SDK/DI registry của deployment. Code ở trên cho thấy **object ownership**, không khẳng định server factory của một framework cụ thể có API như vậy.

**Điều cần chú ý:** `AppHttpServerFactory.create` nhận các interactor ứng dụng `ListMyOrders` và `GetShippingQuote`, không nhận carrier gateway để controller gọi trực tiếp. Các HTTP route trong implementation thật có thể nhận kiểu interface `ListMyOrdersInputBoundary` và `GetShippingQuoteInputBoundary` nhằm giảm coupling thêm. Mọi credential nằm ở adapter; application chỉ phụ thuộc `CarrierQuoteGateway` port.

### 14.2. Entrypoint là nơi duy nhất lấy `process.env`

~~~ts
// infrastructure/bootstrap/main.ts (mã phác thảo)
// const app = await buildApplication({
//   env: process.env, // Chỉ tại bootstrap.
//   secrets: secretProviderFromWorkloadIdentity,
//   logger: safeInfrastructureLogger,
//   carrierHttp: configuredHttpsClient,
//   httpServerFactory: frameworkServerFactory,
// });
// await app.start();
// Đăng ký shutdown handler để await app.stop().
~~~

Phương án này còn giúp unit test `loadRuntimeConfig` và `buildApplication` với fake dependencies mà không sửa biến môi trường toàn cục. Không buộc mọi file infrastructure đều cấm dùng env tuyệt đối, nhưng **mọi việc lấy cấu hình phải có một ownership rõ ràng** và không lan vào domain/use case.

### 14.3. Startup probe không thay readiness runtime

`SELECT 1` tại startup chứng minh kết nối **tại thời điểm đó**, không bảo đảm DB luôn sẵn sàng sau này. Khi database mất kết nối hoặc pool quá tải, readiness phải phản ánh trạng thái phù hợp để orchestrator giảm traffic, trong khi liveness không nhất thiết bị phụ thuộc trực tiếp vào mọi dịch vụ bên ngoài. Thiết kế probe cần có timeout, rate limit và tránh tạo thêm tải khi dependency đang gặp sự cố.

### 14.4. Shutdown phải có owner

Khi server nhận tín hiệu dừng:

1. Ngừng nhận request mới.
2. Đợi request đang chạy hoàn thành theo deadline, hoặc hủy theo policy.
3. Kết thúc các transaction đang dang dở/đánh dấu unknown khi cần đối soát.
4. Đóng pool (`pool.end()`) và các client/runtime resource khác.
5. Nếu vượt deadline, xử lý shutdown cưỡng bức theo cơ chế platform, không tuyên bố mọi tác vụ đã commit.

Nếu đóng pool **trước** khi ngừng nhận request, các request đang hoạt động có thể thất bại không cần thiết. Nếu không bao giờ đóng, process có thể giữ connection và kéo dài shutdown/deploy.

## 15. Secret rotation, credential expiry và thay pool an toàn

“Secret lưu bên ngoài source code” **không đủ** nếu ứng dụng chỉ đọc secret một lần rồi dùng mãi. Secrets có vòng đời: được phát hành, sử dụng, quay vòng, thu hồi và cuối cùng bị vô hiệu hóa.

### 15.1. Rotation API key khác rotation DB credential

| Credential | Cách dùng | Vấn đề khi rotation | Cách thiết kế |
| --- | --- | --- | --- |
| Carrier API key | Gửi header trong HTTPS request. | Key cũ bị thu hồi; request mới cần key mới. | Cache secret có TTL/version, refresh/invalidate, retry có giới hạn nếu idempotent. |
| Password database | Dùng khi tạo connection. | Pool có thể giữ connection cũ, tạo connection mới bằng password hết hiệu lực. | Hỗ trợ overlap credential và thay/reconfigure pool có quản lý. |
| Token DB ngắn hạn | Cấp quyền kết nối trong khoảng ngắn. | Token hết hạn trước khi pool mở connection mới. | Dùng cơ chế driver/provider hỗ trợ **credential refresh per connection** hoặc rebuild pool đúng thời điểm. |
| JWT signing key của issuer | Verifier dùng public keys/JWKS để xác minh. | Key `kid` mới, key cũ hết hạn hoặc bị thu hồi. | JWKS caching/refresh đúng policy issuer; không lưu private signing key trong API chỉ verify. |
| TLS certificate | Xác thực endpoint DB/API. | CA/cert thay mới, chain không khớp. | Trust store/CA lifecycle và deploy có kiểm soát; không tắt certificate verification. |

### 15.2. Thay pool không có nghĩa tắt mọi request ngay

Giả sử service dùng pool A với DB credential thế hệ cũ, và secret manager đã có credential thế hệ mới. Một tiến trình chuyển đổi có thể:

1. Lấy secret mới từ nguồn đã xác thực.
2. Tạo **pool B** với cấu hình/TLS phù hợp.
3. Kiểm tra connectivity và quyền cần thiết của B.
4. Ngừng cấp **operation mới** qua pool A, chuyển reader/gateway sang B bằng một cơ chế adapter/router an toàn.
5. Chờ các operation/transaction đang dùng A hoàn thành theo deadline; đóng A sau drain.
6. Thu hồi credential cũ theo chính sách overlap được xác định và giám sát lỗi.

Đây là một **phương án vận hành**, không phải bắt buộc cho mọi driver. Một số nền tảng hỗ trợ refresh credential tự động, một số thích redeploy/rolling restart. Quan trọng là use case **không biết chuyện pool A/B**; abstraction connection thuộc infrastructure.

### 15.3. Không ghi secrets vào error hoặc metrics label

Khi credential không hợp lệ:

~~~text
Auth failed for DB user ... password=...  // Không log trực tiếp.
carrier error request headers={X-Api-Key: ...} // Không log.
~~~

Logging nên chỉ giữ `component`, `operation`, mã lỗi đã phân loại, correlation ID và metadata an toàn. Nếu cần forensic details, áp dụng quyền truy cập riêng, redaction và retention đúng chính sách. **Không dùng raw secret/connection string làm label metrics**: cardinality và khả năng lộ dữ liệu đều tăng.

### 15.4. Managed identity cũng là một credential boundary

Nếu hạ tầng dùng workload identity để lấy DB token hoặc truy cập secret manager, nó vẫn là credential. Ưu điểm là không cần đặt mật khẩu tĩnh vào file môi trường, nhưng cần cấu hình identity/role, token refresh và giới hạn quyền. Application vẫn chỉ nhận `OrderSummaryReader`, không nhận token của workload.

## 16. Multi-tenancy, pooled session và Row-Level Security

Một ứng dụng nhiều tenant có thể kết hợp **lọc tenant ở SQL adapter** và **Row-Level Security (RLS)** tại database để phòng vệ nhiều tầng.

### 16.1. Rủi ro lưu tenant vào pooled session

Sai:

~~~sql
-- Không an toàn nếu connection được tái sử dụng cho tenant khác
-- mà không reset context.
SET app.tenant_id = 'TENANT-A';
SELECT * FROM orders;  -- Giả định RLS dùng app.tenant_id.
-- Connection về pool, TENANT-A context vẫn còn!
~~~

Request B nhận lại session cũ. Nếu adapter không đặt context đúng/reset, chính sách RLS có thể nhìn sai tenant. Một shared pool **không được** giữ `currentTenant` qua connection mà không có lifecycle bảo đảm.

### 16.2. Session local theo transaction, không phải global

Với PostgreSQL, một phương án là dùng `SET LOCAL` hoặc `set_config(..., true)` **trong transaction**, trên client đã pin:

~~~ts
// infrastructure/sql/tenant-scoped-reader.ts (minh họa)
const client = await pool.connect();
try {
  await client.query("BEGIN");
  await client.query(
    "SELECT set_config('app.tenant_id', $1, true)",
    [verifiedActor.tenantId],
  );
  const result = await client.query(
    "SELECT id FROM orders WHERE customer_id = $1",
    [verifiedActor.customerId],
  );
  await client.query("COMMIT");
  return result.rows;
} catch (error) {
  try { await client.query("ROLLBACK"); } catch { /* log an toàn */ }
  throw error;
} finally {
  client.release();
}
~~~

Tham số thứ ba `true` của `set_config` biểu diễn phạm vi **local trong transaction** ở PostgreSQL. Cần bảo đảm RLS policy thực sự đọc setting ấy, thiếu context bị **deny by default**, service account không vô tình bypass RLS, transaction/connection cleanup đúng, và pooler mode tương thích.

**Cảnh báo quan trọng:** Đây là một kỹ thuật hạ tầng cụ thể, không phải cách mọi ứng dụng bắt buộc dùng. Không truyền `verifiedActor` từ controller trực tiếp vào SQL driver trong business layer; một **tenant-scoped database adapter** sẽ nhận tenant từ port query/application context đã được kiểm chứng. Nếu chỉ dùng SQL WHERE tenant/customer kết hợp quyền tối thiểu và không dùng session state, thiết kế có thể đơn giản hơn.

### 16.3. RLS không thay authorization use case

RLS giúp giới hạn hàng ở database; nó không tự biết người dùng có quyền `orders:read-own`, được refund hay được chuyển trạng thái đơn khi nào. Application/domain vẫn quyết định **quyền và luật nghiệp vụ**. Cũng không được tin query string `?tenant=T2` để đặt session tenant — nguồn identity phải đã xác thực.

### 16.4. Một pool trên mỗi tenant có thể gây cạn kết nối

Nếu hệ thống có 500 tenant và khởi tạo một pool max 10 cho mỗi tenant trên mỗi instance, khả năng connection demand rất lớn. Việc chọn mô hình **shared pool + tenant filter/RLS** hay **tenant-specific database/pool** phải dựa trên isolation/security requirements và ngân sách connection. Nếu tenant có database riêng, cần cache/eviction/drain pool theo số tenant đang hoạt động, không tạo pool bất tận theo một ID người dùng bất kỳ.

## 17. Lỗi hạ tầng và thông điệp vận hành: phân loại đúng chủ thể

| Sự kiện | Đâu là ranh giới nhận biết? | Hệ quả nên có | Không nên làm |
| --- | --- | --- | --- |
| Thiếu `AUTH_ISSUER`. | Config loader startup. | Fail startup, log key hợp lệ. | Khởi động rồi chấp nhận JWT không kiểm tra issuer. |
| `POOL_MAX=abc`. | Config loader startup. | Fail startup. | Dùng `NaN` hoặc silent default. |
| DB password hết hạn. | Pool/DB authentication adapter. | Misconfigured/credential refresh và alert. | Trả 403 “khách không có quyền”. |
| Pool chờ connection quá lâu. | Pool/driver adapter. | Unavailable/backpressure, đo saturation. | Tạo pool thứ hai mỗi request để “né hàng chờ”. |
| DB trả zero rows hợp lệ. | SQL adapter. | Mảng rỗng, không có đơn trong scope. | Coi là outage. |
| DB query không thực hiện được. | SQL adapter. | Lỗi trung lập, outer error mapping. | Trả `[]` và hiển thị “không có đơn”. |
| JWT không hợp lệ/chưa xác thực. | Auth adapter. | 401, không gọi use case. | Decode token rồi tin `sub`. |
| Actor hợp lệ nhưng thiếu permission. | Use case. | 403 hoặc mapping tương đương. | Bắt `42501` của DB để quyết quyền. |
| JWKS endpoint tạm lỗi. | Authentication adapter/dependency. | Phân loại lỗi xác minh không thể hoàn tất theo security policy, fail closed. | Chấp nhận token chưa xác minh. |
| Carrier trả 401 vì API key sai. | Carrier adapter. | CarrierMisconfigured + alert. | Trả 401 cho user như token đăng nhập sai. |
| Carrier bị rate limit. | Carrier adapter. | Unavailable/backoff theo retry policy. | Retry vô hạn trên request đồng bộ. |
| Pool shutdown còn request. | Bootstrap/HTTP adapter. | Drain/cancel có deadline; log an toàn. | Bỏ qua promise hoặc hứa mọi request thành công. |
| Mất ACK sau COMMIT. | Transaction host/UoW. | Trạng thái chưa chắc chắn, đối soát. | Tự khẳng định rollback vì mạng lỗi. |

### 17.1. Không đưa raw error vượt ứng dụng

Application port có thể công bố lỗi `OrderReadUnavailable`. Tại SQL adapter, map lỗi cụ thể, tại HTTP adapter map sang 503 (theo API contract), còn outer handler xử lý unknown error thành thông điệp chung.

Không làm điều này:

~~~ts
if (error.message.includes("password authentication failed")) {
  return { ok: false, code: "FORBIDDEN" };
}
~~~

Thông điệp driver có thể đổi theo version/locale và tiết lộ chi tiết. Lỗi authentication của **service account DB** không liên quan quyền business của customer.

### 17.2. Pool exhaustion là sự cố hệ thống, không phải hạn mức của khách

Nếu pool đạt max, request phải đợi connection rảnh hoặc hết timeout. Điều này không có nghĩa một khách “quá nhiều đơn” hay “không được xem dữ liệu”. Cần xem:

- Số connection active/idle/waiting.
- Số request đồng thời, transaction duration và lock wait.
- Slow queries, connection leak hoặc poolMax quá nhỏ so với workload.
- DB CPU/IO, số instance sau autoscale và max_connections.

Giải pháp có thể là tối ưu query/transaction, rút ngắn thời gian giữ connection, điều chỉnh admission control hoặc pool size hợp lý, chứ không luôn chỉ tăng max.

## 18. Observability và chính sách log an toàn

Điều phối hạ tầng cần **nhìn thấy tình trạng** mà không mang secret vào dữ liệu giám sát.

### 18.1. Metrics có ích

| Chỉ số | Ý nghĩa | Cách dùng |
| --- | --- | --- |
| `db.pool.total`, `idle`, `waiting` | Quy mô pool/hàng chờ (tùy driver hỗ trợ). | Phát hiện saturation/leak, theo dõi sau autoscale. |
| `db.acquire.duration` | Độ trễ nhận connection. | Phân biệt nghẽn pool với query chạy chậm. |
| `db.query.duration` | Thời gian truy vấn. | Tìm slow query/N+1, p95/p99. |
| `db.transaction.duration` | Thời gian giữ transaction. | Tìm lock contention/transaction quá dài. |
| `db.unavailable.count` | Lỗi kết nối/DB tạm không sẵn sàng. | Theo dõi outage và retry policy. |
| `db.credential.failure.count` | Sai/hết hạn service credential. | Cảnh báo vận hành và rotation. |
| `auth.invalid_token.count` | Token không xác minh được. | Theo dõi an ninh, không log token gốc. |
| `secrets.fetch.failure.count` | Lỗi secret provider. | Phân biệt thiếu quyền với outage. |
| `carrier.auth_failure.count` | API key đối tác không được chấp nhận. | Phát hiện key rotation lỗi. |

Không nhất thiết mọi driver cung cấp sẵn tên metric này; đây là **tên minh họa** cho hệ thống đo của tổ chức. Không tạo metric labels bằng customerId, raw token, connection string hoặc secret reference động để tránh cardinality cao và lộ dữ liệu.

### 18.2. Log theo allowlist

~~~ts
logger.error({
  requestId: safeRequestId,
  code: "ORDER_DB_UNAVAILABLE",
  operation: "readForCustomer",
  component: "PgOrderSummaryReader",
  // Không có dbDsn, SQL params, Authorization header, raw error.
});
~~~

Nếu cần chẩn đoán chuyên sâu, logs có thể giữ chi tiết kỹ thuật ở kênh nội bộ có bảo vệ/redaction. Dữ liệu người dùng, SQL bindings và bí mật phải tuân thủ chính sách retention, access controls và kiểm soát xuất sang hệ thống quan sát bên thứ ba.

### 18.3. Health/readiness không lộ private infrastructure

Một endpoint public không nên trả:

~~~json
{
  "databasePassword": "...",
  "jdbcUrl": "...",
  "poolConnections": ["...raw internal address..."]
}
~~~

Thay bằng tín hiệu sức khỏe tổng hợp tối thiểu (ví dụ ready/not ready, request/correlation ID khi thích hợp). Thông tin chuyên sâu thuộc kênh vận hành có quyền kiểm soát riêng. Readiness có thể phụ thuộc DB nếu chức năng chính không phục vụ được khi DB down, nhưng cần tránh probe quá thường xuyên tạo thêm tải.

## 19. Kiểm thử theo ranh giới: không cần secret thật cho use case

Một thiết kế tách biệt tốt phải chứng minh được **use case test bằng fake port**, config loader test bằng map key/value, authentication test bằng credential test và pooling test ở adapter/bootstrapping. Không cần đưa production DSN vào unit test.

### 19.1. Unit test cấu hình không đọc `process.env` toàn cục

~~~ts
// infrastructure/config/runtime-config.test.ts
import { strict as assert } from "node:assert";
import {
  loadRuntimeConfig,
  InvalidRuntimeConfig,
} from "./runtime-config";

const validEnv = Object.freeze({
  HTTP_PORT: "8080",
  ORDERS_DB_POOL_MAX: "8",
  ORDERS_DB_CONNECT_TIMEOUT_MS: "2500",
  ORDERS_DB_IDLE_TIMEOUT_MS: "30000",
  ORDERS_DB_DSN_SECRET_REF: "test/orders/db",
  AUTH_ISSUER: "https://identity.example.org/",
  AUTH_AUDIENCE: "order-api",
  AUTH_JWKS_URL: "https://identity.example.org/keys",
  CARRIER_API_BASE_URL: "https://carrier.example.org/",
  CARRIER_API_KEY_SECRET_REF: "test/carrier/key",
});

const cfg = loadRuntimeConfig(validEnv);
assert.equal(cfg.http.port, 8080);
assert.equal(cfg.database.poolMax, 8);
assert.equal(cfg.auth.audience, "order-api");
assert.equal(cfg.database.dsnSecretRef, "test/orders/db");

assert.throws(
  () => loadRuntimeConfig({
    ...validEnv, ORDERS_DB_POOL_MAX: "NaN",
  }),
  InvalidRuntimeConfig,
);
assert.throws(
  () => loadRuntimeConfig({
    ...validEnv, ORDERS_DB_POOL_MAX: "0",
  }),
  InvalidRuntimeConfig,
);
assert.throws(
  () => loadRuntimeConfig({
    ...validEnv, AUTH_JWKS_URL: "http://unsafe.invalid/keys",
  }),
  InvalidRuntimeConfig,
);
assert.throws(
  () => loadRuntimeConfig({
    ...validEnv, ORDERS_DB_DSN_SECRET_REF: "",
  }),
  InvalidRuntimeConfig,
);
~~~

Test không sửa `process.env`, không kết nối database và không dùng credential thật. Cũng cần assert error message **không chứa giá trị nhạy cảm** nếu input sai; với hàm `InvalidRuntimeConfig` trong bài, message chỉ có tên key.

### 19.2. Unit test của use case với fake port

Ví dụ ở mục 5.1 đã kiểm tra quyền và giới hạn truy vấn. Bổ sung:

~~~ts
import { strict as assert } from "node:assert";
import { ListMyOrders } from "./list-my-orders";
import {
  OrderReadUnavailable,
  type OrderSummaryReader,
} from "./list-my-orders-contract";

let called = 0;
const failingReader: OrderSummaryReader = {
  async readForCustomer() {
    called++;
    throw new OrderReadUnavailable();
  },
};
const useCase = new ListMyOrders(failingReader);
const actor = {
  tenantId: "T-1",
  customerId: "C-1",
  permissions: ["orders:read-own"],
};

assert.deepEqual(await useCase.execute({
  actor, limit: 20,
}), { ok: false, code: "DEPENDENCY_UNAVAILABLE" });
assert.equal(called, 1);

assert.deepEqual(await useCase.execute({
  actor: { ...actor, permissions: [] },
  limit: 20,
}), { ok: false, code: "FORBIDDEN" });
assert.equal(called, 1); // Thiếu quyền: không gọi dependency.
~~~

Ở đây, fake không biết DSN/secret/pool. Nếu phải tạo `Pool` để test `ListMyOrders`, thiết kế đã để rò hạ tầng vào use case.

### 19.3. Contract test SQL adapter: kiểm tra scope và dữ liệu công bố

Adapter test nên kiểm tra các tình huống:

| Tình huống | Kỳ vọng |
| --- | --- |
| `tenantId=T1`, `customerId=C1`. | SQL nhận đúng hai parameter; trả chỉ đơn của T1/C1. |
| ID giống nhau ở hai tenant. | Không truy xuất chéo tenant, kể cả khi ID trùng trong scope khác. |
| Query trả 0 row. | `[]`, không báo unavailable. |
| DB connection lỗi. | `OrderReadUnavailable`, không trả `[]`. |
| Driver trả `42501`. | `OrderStoreMisconfigured`, không FORBIDDEN actor. |
| Raw status ngoài enum. | `CorruptOrderSummary`. |
| `total_vnd_text = "9007199254740993"`. | Giữ nguyên chuỗi, không mất precision. |
| `total_vnd_text = "-1"`. | Lỗi mapping theo contract tiền không âm. |
| Raw row có cột token/internal_note. | DTO chỉ bốn trường cho phép. |
| `limit > 50`. | Adapter từ chối; không gửi SQL. |
| Có lỗi chưa biết mã. | Không giả thành NOT_FOUND hoặc FORBIDDEN. |

Một test unit dùng fake `Pool.query` có thể assert **mẫu SQL parameter hóa** và mapping. Nhưng fake không chứng minh DB thực sự áp RLS, index phù hợp, transaction đúng hoặc thư viện driver có error shape như ta giả định. Cần bổ sung integration test trên database/schema thực.

### 19.4. Test pool lifetime và connection release

Một test composition/bootstrap nên xác nhận:

1. Một lần khởi tạo application tạo **đúng một pool** cho datasource trong ví dụ.
2. Gửi 100 request không tạo thêm 100 pool.
3. Hai repository dùng chung datasource nhận **cùng pool instance**, không phải cùng **transaction client**.
4. `stop()` ngừng nhận request rồi gọi `pool.end()` một lần theo owner.
5. Startup thất bại sau khi tạo pool thì cleanup tài nguyên.
6. Khi dùng `pool.connect()`, connection được release trong `finally` khi thành công, query lỗi hoặc callback throw.
7. Một transaction nhiều statement dùng cùng client; không dùng ba `pool.query()` làm BEGIN/UPDATE/COMMIT.
8. Nếu connection acquisition timeout, hệ thống trả lỗi unavailable theo contract, không mở pool ngoài chính sách.

Test có thể inject **pool factory/HTTP server factory giả** tại composition root hoặc dùng adapter composition test trong môi trường tách biệt. Ví dụ `buildApplication` hiện tại nhận server factory nhưng cố định `createOrdersPool`; để unit test thuần dễ hơn có thể đưa pool factory thành tham số của **bootstrap** (không đưa vào application), hoặc test riêng `createOrdersPool` bằng integration harness. Đây là một **seam của vòng ngoài**, không thay đổi use case.

### 19.5. Kiểm thử authentication không được dừng ở decode payload

Test bằng khóa **test-only**, token và JWKS test server có kiểm soát:

- Token hợp lệ với issuer, audience, signature, exp, tenant ID, subject và permission đúng → `VerifiedActor`.
- Token thiếu/sai chữ ký, `alg=none`, hết hạn, audience khác, issuer khác → bị từ chối.
- Token có `tenant_id` sai kiểu, `permissions` không phải mảng string, thiếu `sub` → bị từ chối.
- Token hợp lệ nhưng không có `orders:read-own` → **use case** trả FORBIDDEN.
- JWKS endpoint không sẵn sàng hoặc key rotation → security policy fail closed, có phân loại dependency để không nhầm là user sai credential nếu hệ thống cần.
- Không có test nào log raw access token hay private test key vào output công khai.

Không dùng một token production hoặc secret thật làm fixture. Test claim mapping phải dựa trên **hợp đồng của identity provider thật**, không giả sử mọi issuer dùng cùng cấu trúc claim.

### 19.6. Test secret provider và carrier gateway

Fake secret provider có thể trả `"test-key"` cho reference test, giả lập `SecretUnavailable` hoặc `SecretPermissionDenied`. Fake HTTP client kiểm tra:

- API key đi vào header adapter, **không** xuất hiện trong input/output DTO.
- HTTP request gọi HTTPS endpoint đã cấu hình và có timeout.
- Provider trả 200/body hợp lệ → `ShippingQuote` đúng kiểu; không dùng floating point làm tiền.
- Provider trả 401/403 → `CarrierMisconfigured`, không phải permission của user.
- Provider trả 429/503 → `CarrierUnavailable`.
- Provider trả body sai kiểu/giá âm → `InvalidCarrierResponse`.
- Secret fetch lỗi → hệ thống xử lý theo policy đã thiết kế, không chuyển raw secret exception ra user.
- Cơ chế cache/refresh credential nếu có phải được test với rotation/expiry có thể điều khiển được.

Kết quả test nên kiểm tra **mã và side effects** chứ không assert nguyên message chứa header/URL nhạy cảm.

### 19.7. Integration test bảo vệ tài nguyên thực

Với môi trường DB/identity test được cô lập:

1. Dữ liệu T1/C1 và T2/C1 phải tách biệt trong query; actor không thể tự sửa tenant bằng query string.
2. DB account thiếu quyền phải gây **lỗi vận hành**, không tạo response rỗng/403 user.
3. Pool nhỏ và nhiều request đồng thời không làm vượt connection budget đã cấu hình; khi timeout xử lý có kiểm soát.
4. Một transaction dùng cùng client và rollback đúng khi câu lệnh thứ hai thất bại.
5. RLS nếu có phải deny khi session context thiếu/sai; client quay lại pool không giữ tenant của request trước.
6. Connection leak detection: nhiều lần query lỗi/rollback không làm số active client tăng mãi.
7. Rolling restart/rotation không làm lộ secret và không cắt transaction theo cách trái contract.
8. Observability có metric cần thiết và không ghi raw DSN, token, API key, PII.

Không cần test mọi thứ bằng một bộ end-to-end khổng lồ. Unit test chứng minh chính sách, adapter contract test chứng minh mapping và integration test chứng minh hành vi hạ tầng — ba loại bổ sung cho nhau.

### 19.8. Architecture test: cấm import chiều ngược

Có thể dùng luật static dependency check theo thư mục/layer:

~~~text
domain/**       KHÔNG IMPORT infrastructure/**, framework, pg, prisma
application/**  KHÔNG IMPORT infrastructure/**, process.env, pg.Pool,
               Express.Request, SecretProvider implementation
infrastructure/** ĐƯỢC import application ports để implement
bootstrap/**    ĐƯỢC biết cả application lẫn concrete adapters
~~~

Điểm tinh tế: **cấm string `process.env` bằng regex không đủ** nếu application import một `ConfigService` từ framework hoặc nhận `DatabaseSettings` trong constructor rồi tự tạo pool. Architecture review phải xem **phạm vi và ý nghĩa dependency**, không chỉ từ khóa.

## 20. Anti-pattern: những cách tách hạ tầng chưa đủ

### 20.1. Đưa `process.env` vào một util rồi gọi từ use case

~~~ts
// application
const dsn = envUtil.getDatabaseUrl();
~~~

Vẫn sai: application đang hỏi config hạ tầng. Chuyển vị trí đọc env sang util không đổi Dependency Rule nếu use case phụ thuộc util đó.

### 20.2. Pass toàn bộ `RuntimeConfig` cho mọi class

~~~ts
new ListMyOrders(reader, runtimeConfig);
~~~

Use case có thể vô tình đọc poolMax hoặc API key; constructor trở nên coupling với mọi thay đổi triển khai. **Inject đúng business port**, không inject một “config bag” toàn hệ thống.

### 20.3. Tạo pool per request hoặc per repository method

Mỗi request tạo pool không phải “connection pooling”. Pool cần được tạo ở composition root theo datasource và tái sử dụng qua nhiều request, có owner shutdown.

### 20.4. Dùng một singleton để giữ `currentTenant`

~~~ts
class UnsafeDbGateway {
  currentTenant = "";
}
~~~

Request A/B có thể ghi đè field, khiến query sai tenant. Dùng tham số per invocation, filter SQL và tenant context scoped.

### 20.5. Dùng `pool.query` cho transaction nhiều statement

`pool.query("BEGIN")` và `pool.query("COMMIT")` có thể chạy trên connection khác nhau. Transaction phải pin đúng client/session, có rollback và release.

### 20.6. Cấu hình pool tối đa thật lớn để “chữa hết chậm”

Có thể làm DB quá tải hoặc chạm max_connections khi autoscale. Cần đo waiting, query duration, pool leak và budget toàn deployment, không chọn bằng cảm giác.

### 20.7. Giải mã JWT mà không verify chữ ký

`JSON.parse(Buffer.from(payload).toString())` chỉ đọc nội dung **do attacker có thể tự tạo**. Authentication adapter phải xác minh issuer, audience, expiry và chữ ký bằng cơ chế được tin.

### 20.8. Tin `tenantId` và `permissions` từ HTTP body

Đây là lỗi authorization boundary. Actor phải được dựng từ credential đã xác minh; application tiếp tục enforce policy, SQL adapter lọc scope.

### 20.9. Gọi `OrderStoreMisconfigured` là `FORBIDDEN`

Quyền của database service account và quyền business của user là hai chủ thể khác nhau. Phải phân loại và báo lỗi vận hành.

### 20.10. Đưa secret vào exception, logs hoặc health response

Ngay cả khi `logger.debug(config)` chỉ chạy ở staging, staging vẫn có thể chứa credential thật. Dùng allowlist, redaction, chặn response raw error ở outer boundary.

### 20.11. Giữ credential mãi trong singleton không hỗ trợ rotation

Pool với DSN cũ hoặc carrier client với API key hardcoded có thể ngừng hoạt động sau rotation. Credential lifecycle thuộc infrastructure, cần refresh/rebuild phù hợp.

### 20.12. Tắt TLS certificate verification để kết nối được

`rejectUnauthorized: false` có thể khiến kết nối không còn xác thực server đúng mức. Giải quyết trust chain/CA/hostname và cấu hình deploy, không né xác thực.

### 20.13. Dùng `SET tenant` không reset trên pooled connection

Session state có thể lưu lại cho request khác. Với RLS dựa vào session variables, dùng transaction-local context và test thiếu context/connection reuse kỹ lưỡng.

### 20.14. Cache DataLoader, actor hoặc response của tenant trong một global object

Shared singleton phù hợp cho **tài nguyên trung lập người dùng** như pool; không phù hợp cho mutable per-request data. Cache có dữ liệu nhạy cảm cần isolation, quyền và invalidation; không mặc định dùng chung.

### 20.15. Repository tự tạo secret provider và DB pool

~~~ts
class OrdersRepository {
  constructor() {
    const cfg = loadRuntimeConfig(process.env);
    // this.pool = new Pool(...);
  }
}
~~~

Một repository khởi tạo pool riêng che ownership và khó test/shutdown. Nhận pool hoặc query executor từ composition root, không tự sở hữu toàn bộ application configuration.

### 20.16. Đẩy hết lỗi về `[]` để “UI không crash”

Nếu DB mất kết nối mà repository trả danh sách rỗng, người dùng thấy sai sự thật và monitoring không phân biệt được không có dữ liệu với outage. Dùng result/error contract tường minh và presenter thân thiện.

## 21. Quy trình refactor từ hạ tầng nằm trong use case

Một codebase có thể đang có use case gọi `process.env`, tạo `PrismaClient`, xác minh JWT, lấy API key và trả JSON HTTP. Cần refactor theo **hợp đồng và test**, không chỉ “di chuyển thư mục”:

1. **Ghi nhận mục tiêu nghiệp vụ hiện tại.** Ví dụ `ListMyOrders` chỉ trả đơn của caller đã đăng nhập và có quyền `orders:read-own`.
2. **Liệt kê các dependency công nghệ.** Tìm `process.env`, connection string, DB pool, ORM, JWT library, HTTP framework, SDK, cache và log nơi use case/domain đang import.
3. **Phân loại thông tin.** Tách business policy, config triển khai, secret, verified actor và runtime resource; xác định owner từng loại.
4. **Viết unit test bảo vệ policy.** Actor thiếu quyền không được gọi repository; tenant/customer của query lấy từ actor đã xác thực; dữ liệu tiền giữ độ chính xác.
5. **Định nghĩa application output port.** `OrderSummaryReader.readForCustomer(query)` trả projection hẹp, không trả ORM model hoặc pool.
6. **Tạo interactor chỉ nhận port.** Loại bỏ `DATABASE_URL`, JWT, SQL, `Request` và connection manager khỏi constructor/method của use case.
7. **Tạo configuration loader typed.** Đọc env tại entrypoint, validate range/URL/secret reference, fail fast khi sai; không log giá trị bí mật.
8. **Thiết kế secret provider.** Chọn nguồn credential được tin, quyền đọc tối thiểu, rotation/cache theo chính sách vận hành.
9. **Di chuyển SQL vào infrastructure adapter.** Bind tenant/customer, select trường tối thiểu, parse row và translate driver error.
10. **Tạo pool ở composition root.** Một pool per datasource/process trong ví dụ; dùng chung qua các stateless repository adapters.
11. **Tách authentication adapter.** Xác minh token với issuer/audience/key đáng tin, map thành `VerifiedActor`; application quyết định permission.
12. **Đưa external API key vào gateway adapter.** Application chỉ phụ thuộc capability `CarrierQuoteGateway`.
13. **Đổi controller.** Parse HTTP, gọi verifier/use case, map result sang status; không tự query DB hoặc gọi carrier trực tiếp để né policy.
14. **Thiết kế shutdown/readiness.** Server drain, pool end, secret refresh/rotation, health check không lộ nội bộ.
15. **Bổ sung test theo tầng.** Config unit, application fake, adapter contract, auth verifier, DB integration, pooling/concurrency, cache/logging safety.
16. **Kiểm tra quy mô triển khai.** Budget connection = số instance × max pool, kể cả worker và rolling deployment.
17. **Kiểm tra transaction riêng.** Một transaction nhiều lệnh dùng cùng client; không dùng global session hoặc `pool.query` cho BEGIN/COMMIT độc lập.
18. **Bảo vệ tenant và dữ liệu nhạy cảm.** SQL filter/RLS policy, response cache, log redaction, không leak secret/stack.
19. **Xóa đường cũ.** Không để một route còn khởi tạo pool trong handler hoặc dùng identity từ body.
20. **Theo dõi production.** Pool waiting, query p95, auth failures, DB credential issues, secret fetch failures và unexpected errors.

### 21.1. Bảng trước/sau refactor

| Trước | Sau | Giá trị |
| --- | --- | --- |
| `new Pool(process.env.DATABASE_URL)` trong use case. | Pool được tạo ở composition root, inject vào SQL adapter. | Pool có lifecycle rõ, không rò driver vào application. |
| Dùng `req.body.customerId`. | Verified actor từ auth adapter, policy ở use case. | Không tin danh tính caller tự khai. |
| `useCase.execute(token, dbPassword)`. | `useCase.execute({ actor, limit })`. | Business input không mang secret. |
| Repository trả `Prisma.Order[]`. | Port trả `OrderSummary[]`. | Không lộ ORM proxy/query implementation. |
| Mỗi repository tự đọc `POOL_MAX`. | Typed config startup + pool factory. | Một nguồn cấu hình được validate. |
| Controller catch `pg.DatabaseError`. | Adapter dịch lỗi; controller map application result. | Đổi driver ít ảnh hưởng API và không lộ exception. |
| API key nằm trong class use case. | Secret provider + carrier gateway adapter. | Secret lifecycle độc lập chính sách nghiệp vụ. |
| Không có `pool.end()`. | Bootstrap quản lý drain/close. | Tránh connection leak lúc deploy/shutdown. |
| Test cần DB thật cho mọi logic. | Use case fake port; integration test tập trung adapter. | Test nhanh và rõ ranh giới. |

### 21.2. Không biến feature flags thành cấu hình nghiệp vụ vô kiểm soát

Một biến `POOL_MAX` là hạ tầng. Nhưng một biến `DISCOUNT_RATE=20%` có thể là **chính sách kinh doanh** đang bị giấu trong env. Khi tỷ lệ chiết khấu đổi theo khách, thời gian, phiên bản chính sách hoặc yêu cầu audit, không nên để entity đọc `process.env.DISCOUNT_RATE`.

Cách phù hợp là mô hình hóa **pricing policy** ở domain/application và inject một **nguồn dữ liệu chính sách đáng tin** khi cần, có version/effective time/kiểm thử. Runtime config có thể chọn một **implementation** (ví dụ strategy) ở composition root, nhưng business rule và invariant vẫn phải được thể hiện rõ ở vòng trong. Không đồng nhất “chuyển mọi thứ thành env” với tách hạ tầng thành công.

### 21.3. Serverless và worker vẫn cần một chủ sở hữu resource

Ở môi trường serverless, một instance có thể được tái sử dụng giữa các invocation, nhưng nhiều cold starts tạo nhiều pool độc lập. Cách tạo pool module-scoped theo instance có thể giảm việc tạo mới trong cùng instance, song **không ngăn tổng connection tăng** khi autoscale.

Do đó cần cân nhắc dịch vụ proxy/managed pooling phù hợp, giảm pool max, transaction duration và tính toán connection budget. Với worker xử lý queue, pool có thể sống theo worker process; từng job có actor/service identity và transaction session **riêng**, không ghi `currentJobTenant` vào singleton.

### 21.4. ADR cho quyết định hạ tầng

Một quyết định ngắn nhưng có thể review:

~~~text
Decision: Use case ListMyOrders chỉ nhận OrderSummaryReader.
Auth: verified actor từ HTTP auth adapter; quyền xét ở application.
Config: load/validate một lần tại bootstrap.
Secrets: DSN/API key lấy qua secret provider, không qua business port.
DB pool: 1 pool per datasource per process, max 8 theo environment.
Connection: pool.query cho single read; pinned client cho transaction.
Tenant isolation: query WHERE tenant/customer; RLS nếu có policy riêng.
HTTP: no-store cho dữ liệu cá nhân, error code công khai ổn định.
Rotation: credential mới qua refresh/rebuild pool theo runbook.
Tests: application fake, config parser, DB adapter contract,
       auth verifier, pool lifecycle và integration tenant tests.
Revisit when: autoscale, secret rotation, RLS hoặc DB topology thay đổi.
~~~

ADR không thay thế code/test, nhưng làm rõ các bảo đảm và giới hạn; giúp người tiếp theo không vô tình tạo pool per request hoặc ném SQL error sang use case.

## 22. Bài tập thực hành

### Bài tập A — Phân loại dependency

Một class chứa: `discountRate`, `DATABASE_URL`, `poolMax`, `customerId` từ JWT và `carrierApiKey`.

**Yêu cầu:** mỗi giá trị thuộc nhóm nào? Giá trị nào được phép vào domain/use case?

**Gợi ý:** `discountRate` có thể là business policy cần mô hình hóa; DSN/poolMax là hạ tầng, API key là secret. `customerId` chỉ được dùng sau khi xác minh credential và thuộc **actor của invocation**. Domain/use case không nhận raw secret hay pool settings.

### Bài tập B — Pool per request và autoscale

Hệ thống chạy 20 instance. Mỗi request khởi tạo một pool max 10; một instance có thể có 40 request đồng thời.

**Yêu cầu:** tính **khả năng số connection** cực đại nếu mọi pool đều mở đủ, và giải thích vì sao đó không phải số thực tế cố định.

**Gợi ý:** 20 × 40 × 10 = **8.000 potential connections** trong mô hình giả định. Pool mở theo nhu cầu và tài nguyên thực tế có thể giới hạn thấp hơn; vấn đề là tạo quá nhiều pool không được quản lý. Với một pool max 10 mỗi instance, ngân sách cấu hình trở thành 20 × 10 = 200, trước khi tính worker/maintenance.

### Bài tập C — Mất quyền truy cập database

API caller đã xác thực với `orders:read-own`, nhưng PostgreSQL trả SQLSTATE `42501` khi truy vấn bảng orders.

**Yêu cầu:** HTTP nên trả lỗi thiếu quyền của customer không? Vì sao?

**Gợi ý:** Không. `42501` là quyền của tài khoản kết nối DB, thuộc configuration/operation fault; adapter dịch thành `OrderStoreMisconfigured`. Không giả thành `FORBIDDEN`; outer handler trả lỗi chung và cảnh báo.

### Bài tập D — JWT payload có thể tự tạo

Một developer chỉ decode JWT để lấy `sub` và `tenant_id`, sau đó gọi `ListMyOrders`.

**Yêu cầu:** mô tả cách attacker có thể lợi dụng và các kiểm tra cần thêm.

**Gợi ý:** Payload chưa ký/xác minh có thể bị tự sửa để mạo danh. Auth adapter phải verify signature, algorithm whitelist, issuer, audience, expiration và claim contract bằng khóa đáng tin; user input không trực tiếp trở thành `VerifiedActor`.

### Bài tập E — Test application không có credential

`ListMyOrders` constructor đang nhận `Pool` và `JwtVerifier`. Mỗi unit test phải cấp DB URL/JWKS.

**Yêu cầu:** refactor signatures và thiết kế fake nào?

**Gợi ý:** Interactor nhận `OrderSummaryReader`, input nhận `VerifiedActor`. Test fake `readForCustomer` và assert quyền/tenant/limit, không cần JWT hay pool. Verifier và SQL adapter test riêng.

### Bài tập F — Pool được chia sẻ, tenant không được chia sẻ

Hai request A/Tenant-A và B/Tenant-B đồng thời truy vấn. SQL adapter singleton có `setTenant(tenant)` rồi dùng `this.currentTenant` khi gọi query.

**Yêu cầu:** chỉ ra lỗi và cách sửa.

**Gợi ý:** Field mutable có thể bị ghi đè giữa request, gây rò dữ liệu. Truyền tenant vào từng `readForCustomer(query)`, dùng parameterized SQL, không lưu `currentTenant` trong singleton.

### Bài tập G — Transaction sai với `pool.query`

Một repository thực thi:

~~~ts
await pool.query("BEGIN");
await pool.query("UPDATE orders SET ...");
await pool.query("COMMIT");
~~~

**Yêu cầu:** vì sao không có bảo đảm cùng transaction?

**Gợi ý:** `pool.query` có thể tự lấy và trả client mỗi lần. Phải `const client=await pool.connect()`, gọi mọi statement qua **cùng client** trong try/catch/finally và release; tốt hơn khi nhiều repository là transaction/UoW adapter.

### Bài tập H — Database secret quay vòng

Secret manager đã cập nhật password DB nhưng pool được tạo từ DSN cũ và vẫn giữ connection đang hoạt động.

**Yêu cầu:** ứng dụng cần cơ chế nào mà không sửa use case?

**Gợi ý:** Refresh/recreate pool theo credential mới, kiểm tra connectivity, chuyển operation mới sang pool mới, drain/close pool cũ. Hoặc dùng driver credential callback/managed identity nếu hỗ trợ. Không đưa password vào `ListMyOrders`.

### Bài tập I — Pool max và giới hạn DB

Database cho phép 300 kết nối từ nhóm dịch vụ, nhưng deployment có 45 app instances (mỗi pool max 8) và 8 worker instances (mỗi pool max 6).

**Yêu cầu:** tính khả năng connection theo cấu hình và đề xuất hai biện pháp.

**Gợi ý:** 45×8 + 8×6 = **408**, vượt ngân sách 300 (chưa tính phần dự phòng). Điều chỉnh pool maxima/instance concurrency, tối ưu query-duration, cân nhắc managed pool proxy hoặc phân phối lại workload; đo p95/waiting.

### Bài tập J — Secret xuất hiện trong log

Ứng dụng log `logger.info({ runtimeConfig, dbDsn, error })` khi startup lỗi.

**Yêu cầu:** nêu các dữ liệu cần bỏ, cách duy trì khả năng debug mà không lộ secret.

**Gợi ý:** Không log DSN/password/token/raw error chứa SQL params. Chỉ log config **key**, mã lớp lỗi, component, request/correlation ID và metadata an toàn; chi tiết kỹ thuật ở kênh nội bộ có redaction/access control.

### Bài tập K — RLS và pooled connection

Request A gọi `SET app.tenant_id='A'` rồi release connection; request B dùng lại nhưng không set tenant.

**Yêu cầu:** có thể xảy ra gì và cách thiết kế context an toàn?

**Gợi ý:** Session state của A có thể ảnh hưởng B. Dùng một pinned transaction với `SET LOCAL`/`set_config(..., true)`, deny-by-default khi thiếu context, cleanup và integration test reuse; hoặc dùng SQL tenant filter đúng và không dựa vào session state.

### Bài tập L — Carrier trả 403

Khách có quyền `shipping:quote`, nhưng đối tác trả `403 INVALID_API_KEY`.

**Yêu cầu:** mã lỗi thuộc tầng nào và có nên yêu cầu khách đăng nhập lại?

**Gợi ý:** Credential của dịch vụ tích hợp bị từ chối; gateway map `CarrierMisconfigured`, cảnh báo vận hành/rotation. Không tự suy thành token đăng nhập của khách sai.

### Bài tập M — Readiness khi pool nghẽn

`SELECT 1` thành công lúc startup. Sau một giờ, pool có hàng chờ dài và hầu hết request timeout.

**Yêu cầu:** vì sao startup probe không đủ, theo dõi những chỉ số nào?

**Gợi ý:** Connectivity tại startup không bảo đảm phục vụ được sau này. Theo dõi active/idle/waiting, acquisition latency, query duration, transaction duration, error counts và DB resource budget; readiness/backpressure với timeout phù hợp.

### Bài tập N — Dùng env cho business discount

Một nhóm đổi giá giảm `DISCOUNT=0.20` qua environment mỗi khi chạy chiến dịch.

**Yêu cầu:** nêu điểm cần xem xét để business policy không bị chôn trong hạ tầng.

**Gợi ý:** Cần domain pricing policy, hiệu lực theo thời gian, version và audit/test; config có thể chọn implementation nhưng không nên biến quy tắc business động thành một global env variable không kiểm soát.

### Bài tập O — Unit test với token/JWKS thật

Một bộ test yêu cầu đăng nhập bằng tài khoản production để lấy JWT và gọi secret manager thật.

**Yêu cầu:** đề xuất cách tách test.

**Gợi ý:** Application unit test dùng fake reader và actor đã kiểm tra type, verifier test dùng key/token test-only và JWKS fake, secret provider/gateway test dùng stub, integration test dùng identity/DB sandbox được cô lập. Không lưu production token/secret trong fixture.

## 23. Checklist review tách framework, cấu hình và secrets khỏi nghiệp vụ

- [ ] Domain/application không đọc `process.env`, OS keychain, secret store hay deployment metadata.
- [ ] Domain/application không import `pg.Pool`, `PrismaClient`, `EntityManager`, HTTP framework hoặc cloud SDK.
- [ ] Use case nhận capability port, không nhận DSN/API key/JWT/token raw hoặc config bag toàn cục.
- [ ] Business policies được mô hình hóa rõ, không vô tình giấu trong `POOL_MAX` hoặc env-only discounts.
- [ ] Runtime config chỉ được parse/validate ở ranh giới bootstrap/config adapter có owner rõ.
- [ ] Các số port/pool/timeout được kiểm tra định dạng, range và miền số nguyên an toàn.
- [ ] Secret reference khác secret value; không serialize value vào config public.
- [ ] Không hardcode credential/private key trong source, image build hoặc fixture.
- [ ] Secret provider có quyền tối thiểu, phân loại lỗi thiếu quyền và tạm unavailable.
- [ ] Có chiến lược credential rotation/expiry tương ứng driver, pool và external API client.
- [ ] TLS/CA/hostname verification được cấu hình phù hợp; không tắt verify để né lỗi.
- [ ] Pool được tạo theo datasource/lifecycle ứng dụng, không khởi tạo per request.
- [ ] Pool/factory có owner shutdown, startup failure cleanup và graceful drain.
- [ ] Ngân sách connection tính cả autoscaling, worker, rolling deployment và DB reserve.
- [ ] Pool max được đo theo workload; không tăng vô hạn khi query chậm.
- [ ] Single independent query dùng pool đúng contract; multi-statement transaction dùng một pinned client.
- [ ] Transaction client luôn được release trong finally và không escape khỏi scope.
- [ ] Interactor/repository singleton không giữ `currentTenant`, `currentUser`, `currentConnection` hoặc lastResult.
- [ ] Identity caller đến từ token/session đã xác minh; body/query không tự cấp `tenantId` hoặc permissions.
- [ ] Authentication adapter kiểm tra signature, issuer, audience, expiry và claim schema.
- [ ] Token invalid/unauthenticated khác actor hợp lệ nhưng thiếu quyền.
- [ ] Use case vẫn kiểm tra permission và các quy tắc nghiệp vụ sau bước authentication.
- [ ] SQL query luôn lọc tenant/customer đúng scope và bind parameter.
- [ ] Nếu dùng RLS qua pooled session, context được đặt transaction-local, deny-by-default và test reuse.
- [ ] DB service account có quyền tối thiểu; `42501` không bị hiểu là FORBIDDEN của actor.
- [ ] SQL adapter chỉ trả output DTO/projection cần thiết, không raw row/ORM proxy.
- [ ] Tiền và thời gian được map với đơn vị/precision rõ; không làm tròn giá trị lớn bằng Number.
- [ ] DB network/credential/data-corruption được phân loại khác `NOT_FOUND`/mảng rỗng.
- [ ] Gateway đối tác giữ secret trong adapter; use case báo giá không nhận API key.
- [ ] Carrier 401/403 được phân biệt với HTTP 401/403 của end user.
- [ ] API response/error không xuất raw SQL, stack trace, secret, bearer token hoặc private endpoint.
- [ ] Logging dùng allowlist và redaction; metrics labels không chứa secret/PII.
- [ ] Readiness/liveness có timeout và không leak private infrastructure state.
- [ ] Unit test application dùng fake port, không cần production env hay DB thật.
- [ ] Config loader test bằng map giả, không thay đổi `process.env` toàn cục giữa test.
- [ ] Auth verifier được test với key/token test-only, bao gồm issuer/audience/expiry/forgery.
- [ ] DB adapter test kiểm tra tenant SQL parameter, kết quả giới hạn và mã lỗi.
- [ ] Pool lifecycle test xác minh reuse, release, shutdown và error cleanup.
- [ ] DB integration test xác minh tenant isolation, connection limits và RLS nếu có.
- [ ] Test secret rotation/failover và network failure không che error thành dữ liệu rỗng.
- [ ] Static architecture rules giữ Dependency Rule; composition root là nơi nối concrete dependencies.
- [ ] ADR/runbook ghi rõ owner config, secret, pool, retry, rotation và ngân sách kết nối.

## Kết luận

**Tách cấu hình môi trường, thông tin xác thực và connection pool khỏi nghiệp vụ** không chỉ là gom `process.env` vào một file tiện dụng. Đó là quyết định về **quyền sở hữu dependency và vòng đời tài nguyên**: domain/application không cần biết mình chạy ở development hay production, DB dùng driver nào, API key đang quay vòng ra sao hoặc connection pool có bao nhiêu client.

Trong ví dụ `ListMyOrders`, **authentication adapter** xác minh credential và tạo `VerifiedActor` riêng cho request; **use case** kiểm tra permission và gọi `OrderSummaryReader`; **SQL adapter** dùng pool được inject để lọc tenant/customer, đọc projection và dịch lỗi driver; **composition root** validate env, lấy secret, tạo pool/JWT verifier/carrier gateway và quản lý startup/shutdown. Các dependency đều đi theo **Dependency Rule**, còn secret/driver không vượt vào business input/output.

Một thiết kế production đáng tin còn cần **least privilege, TLS, rotation, pool budgeting, transaction session isolation, monitoring và kiểm thử trên hạ tầng thực**. Khi những điều đó được triển khai ở vòng ngoài đúng trách nhiệm, business policy có thể thay đổi độc lập framework/database, hệ thống có thể mở rộng mà không làm cạn kết nối, và sự cố hạ tầng không bị che giấu thành kết quả nghiệp vụ sai.
