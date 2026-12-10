# Trách nhiệm cung cấp cơ chế kỹ thuật của tầng infrastructure

Trong Clean Architecture, **tầng infrastructure (hạ tầng kỹ thuật)** chịu trách nhiệm cung cấp những cơ chế cụ thể để ứng dụng tương tác với thế giới bên ngoài: lưu dữ liệu, gửi yêu cầu mạng, phát thông điệp, đọc tệp, cung cấp thời gian, ghi log, lấy cấu hình và làm việc với SDK hoặc framework. Đây là nơi những quyết định như dùng PostgreSQL, Redis, Kafka hay một nhà cung cấp thanh toán được hiện thực hóa thành mã nguồn.

Điểm quan trọng là phân biệt **chính sách nghiệp vụ** với **cơ chế thực hiện**:

- **Chính sách** trả lời *hệ thống phải quyết định điều gì, khi nào và theo quy tắc nào*; thường nằm trong entity và use case.
- **Cơ chế kỹ thuật** trả lời *làm thế nào thực hiện một tác vụ lưu trữ, truyền thông, truy cập tài nguyên hay tích hợp bằng công nghệ cụ thể*; thường do infrastructure cung cấp.
- **Boundary/port** là hợp đồng giúp use case yêu cầu một khả năng kỹ thuật mà không phụ thuộc trực tiếp vào implementation.
- **Composition root** chọn implementation thực tế và nối các đối tượng khi ứng dụng khởi động.

Bài học thuộc phần **Chính sách và tầng** này giải thích trách nhiệm, giới hạn, điểm giao tiếp và cách kiểm thử tầng infrastructure, qua đó áp dụng đúng **Dependency Rule** để hệ thống dễ thay đổi hơn.

## 1. Infrastructure đứng ở đâu trong Clean Architecture?

Clean Architecture thường mô tả các vòng từ trong ra ngoài: **Entities → Use Cases → Interface Adapters → Frameworks & Drivers**. Trong một cấu trúc dự án thực tế, từ `infrastructure` thường chỉ phần hiện thực cơ chế kỹ thuật tại các vòng ngoài, nhất là lưu trữ, messaging, hệ thống tệp và tích hợp dịch vụ.

Không nên coi `infrastructure` là tên của một vòng bắt buộc hay nơi đặt *tất cả* thứ không thuộc domain. Chẳng hạn HTTP controller thường được xếp vào **input adapter**, còn cấu hình server và database driver có thể ở lớp framework/driver; cách đặt folder có thể khác nhau giữa các dự án. Điều phải được giữ là **hướng phụ thuộc của mã nguồn**.

```mermaid
flowchart TB
    subgraph Inside["Chính sách phía trong"]
        Domain["Order entity (domain)"]
        UseCase["CreateOrder use case (application)"]
        Port["OrderWriter port (application)"]
        ClockPort["Clock port (application)"]
        UseCase --> Domain
        UseCase --> Port
        UseCase --> ClockPort
    end
    subgraph Outside["Adapter và cơ chế phía ngoài"]
        Http["HTTP input adapter"]
        Store["PostgresOrderWriter"]
        Clock["SystemClock"]
        Driver["SQL driver"]
        Database[("PostgreSQL")]
        Http --> UseCase
        Store --> Port
        Store --> Domain
        Clock --> ClockPort
        Store --> Driver
        Driver --> Database
    end
    Root["Composition root / bootstrap"] --> Http
    Root --> UseCase
    Root --> Store
    Root --> Clock
```

**Các mũi tên biểu thị phụ thuộc mã nguồn**, ngoại trừ đường từ driver đến database là quan hệ sử dụng tài nguyên khi chạy. Sơ đồ đặt cạnh nhau hai loại quan hệ để thấy toàn cảnh; nếu kiểm tra import trong code, chỉ xét các cạnh giữa thành phần mã nguồn.

Ví dụ, `CreateOrder` biết interface `OrderWriter` nhưng không biết class `PostgresOrderWriter`. Adapter SQL lại biết và triển khai `OrderWriter`. Khi use case gọi `writer.save(order)`, đối tượng chạy thực tế là `PostgresOrderWriter`, nhưng mã nguồn use case vẫn phụ thuộc **vào trong**. Đây chính là ý nghĩa thực tế của **Dependency Inversion**.

## 2. Những cơ chế kỹ thuật mà infrastructure thường cung cấp

| Nhóm cơ chế | Infrastructure làm gì? | Chính sách nên giữ ở đâu? |
| --- | --- | --- |
| **Persistence**: SQL, NoSQL, object storage | Tạo kết nối, chạy truy vấn, ánh xạ row/document, quản lý driver, xử lý transaction theo hợp đồng | Quyết định lưu đối tượng nào, bất biến nghiệp vụ, trường hợp nào được thay đổi trạng thái |
| **Dịch vụ ngoài và SDK** | Gửi HTTP/gRPC, ký request, tuần tự hóa payload, chuyển đổi response, quản lý timeout | Quyết định khi nào cần thanh toán, gửi yêu cầu hoặc từ chối một thao tác |
| **Messaging và background jobs** | Publish/consume message, chọn broker, xử lý định dạng sự kiện, xác nhận nhận tin, lưu outbox nếu cần | Ý nghĩa sự kiện, điều kiện phát sự kiện, thứ tự và tính nhất quán mà use case yêu cầu |
| **Tệp và dữ liệu nhị phân** | Đọc/ghi file, upload lên S3 hoặc blob storage, quản lý đường dẫn, chuyển đổi định dạng | Quy tắc tài liệu nào được chấp nhận, ai được phép truy cập và khi nào cần lưu |
| **Thời gian, ID, ngẫu nhiên** | Cung cấp system clock, UUID generator hoặc nguồn ngẫu nhiên thích hợp | Quy tắc hết hạn, định danh nào hợp lệ, hành vi nghiệp vụ tại thời điểm xác định |
| **Cache và tối ưu truy cập** | Thực hiện cache get/set, TTL kỹ thuật, chỉ mục, connection pool, batch I/O | Độ mới dữ liệu được chấp nhận, điều kiện nào cần đọc nguồn chính |
| **Quan sát và vận hành** | Log, trace, metrics, health checks, telemetry exporter | Ngữ nghĩa sự kiện nghiệp vụ, ngưỡng quyết định của miền nếu có |
| **Bảo mật kỹ thuật** | Quản lý secret, TLS client, mã hóa lưu trữ, xác minh chữ ký hoặc token ở ranh giới | Quyết định quyền nghiệp vụ, điều kiện phê duyệt và quy tắc được phép thao tác |

Bảng thể hiện **phân chia trách nhiệm**, không bắt buộc mọi dự án phải xây đủ các loại adapter. Một ứng dụng không dùng message broker thì không cần thêm port/publisher chỉ để “đủ tầng”.

### 2.1. Persistence: lưu trữ là cách thực hiện, không phải nơi quyết định nghiệp vụ

Infrastructure có thể:

1. Triển khai phương thức `save(order)` bằng SQL `INSERT` hoặc lệnh ghi NoSQL.
2. Ánh xạ giữa `Order` và bản ghi bảng `orders`.
3. Tổ chức transaction và chuyển lỗi kỹ thuật sang kết quả/lỗi theo hợp đồng đã thống nhất.
4. Quản lý kết nối, migration, index và các đặc tính truy vấn của hệ quản trị dữ liệu.

Domain hoặc application phải quyết định một đơn hàng có hợp lệ hay không, ai có quyền hủy đơn và điều kiện chuyển trạng thái. Ví dụ, kiểm tra “đơn đã giao thì không được sửa địa chỉ” là **chính sách**, không nên chỉ cài trong `PostgresOrderWriter`.

Database vẫn có thể dùng `CHECK`, `UNIQUE`, foreign key và transaction để **bảo vệ tính toàn vẹn ở mức lưu trữ**. Những ràng buộc này bổ trợ cho chính sách, không thay thế việc thể hiện quy tắc ở nơi người đọc nghiệp vụ có thể hiểu và kiểm thử độc lập.

### 2.2. Tích hợp hệ thống ngoài: cô lập ngôn ngữ của nhà cung cấp

Adapter thanh toán, gửi email hoặc vận chuyển có thể chịu trách nhiệm:

- Chuyển yêu cầu nội bộ thành định dạng API riêng của nhà cung cấp.
- Quản lý xác thực, token, HTTP status, timeout và giới hạn tốc độ.
- Chuyển response và lỗi kỹ thuật thành kết quả được hợp đồng ứng dụng chấp nhận.
- Thực hiện retry, circuit breaker hoặc idempotency khi phù hợp với ngữ nghĩa của tác vụ.

Use case quyết định **khi nào** gọi cổng thanh toán, **số tiền nào** phải thanh toán và **kết quả nào** dẫn đến trạng thái nghiệp vụ nào. Adapter không nên tự ý áp một chương trình chiết khấu, thay đổi số tiền hoặc quyết định khách hàng đủ điều kiện hoàn tiền.

### 2.3. Cơ chế dùng chung không đồng nghĩa chính sách toàn cục

Log, metrics, cấu hình và cache thường phục vụ nhiều use case. Có thể triển khai chúng dưới dạng thư viện, middleware hoặc adapter chia sẻ. Tuy nhiên, việc nhiều nơi dùng chung một cơ chế không làm cơ chế đó trở thành domain policy.

Ví dụ: **ghi log request** là hoạt động kỹ thuật; **ghi nhận một giao dịch tài chính có ý nghĩa pháp lý** có thể là nghiệp vụ cần mô hình và bảo đảm riêng. Tương tự, việc xác minh chữ ký JWT là kỹ thuật, nhưng việc một nhân viên có được phê duyệt khoản hoàn tiền cụ thể hay không phải dựa trên quy tắc phân quyền của ứng dụng.

## 3. Port là ranh giới giữa yêu cầu của use case và implementation

Tầng infrastructure thường **triển khai output port** do phía trong định nghĩa. Port không phải danh sách tùy ý các thao tác của một SDK. Nó mô tả chính xác khả năng mà chính sách cần.

Ví dụ, application có thể định nghĩa output port (trích lược từ ví dụ đầy đủ ở mục 4):

```typescript
// application/orders/ports.ts
import type { Order } from "../../domain/Order";

export interface OrderWriter {
  save(order: Order): Promise<void>;
}
```

Port này nói: “Ứng dụng cần lưu một Order”. Nó không quy định dùng SQL, database client, bảng dữ liệu hay ORM. Phía infrastructure sẽ cung cấp class `PostgresOrderWriter implements OrderWriter`, rồi chuyển `Order` thành câu `INSERT` tham số hóa và gọi driver. Ví dụ mã nguồn đầy đủ và composition root được trình bày ở mục 4.

**Không đưa kiểu kỹ thuật qua biên application.** Những chữ ký như `save(order: PrismaOrderModel)`, `find(id): Promise<SqlRow>` hoặc `execute(query: KnexQueryBuilder)` khiến phía trong hiểu công nghệ lưu trữ và khó đổi adapter. Hợp đồng cũng cần nêu rõ ngữ nghĩa: lưu mới hay ghi đè, phát hiện trùng mã như thế nào, khi nào được coi là thành công.

### Ai sở hữu interface?

Trong nhiều trường hợp, use case là bên **cần** hành vi nên application sở hữu `OrderWriter`. Với một hợp đồng biểu thị nhu cầu cốt lõi của domain, có thể đặt trong domain. Điểm bắt buộc là **adapter phụ thuộc vào hợp đồng phía trong**, không đảo ngược.

```text
ĐÚNG:
application/CreateOrder ──> application/OrderWriter
infrastructure/PostgresOrderWriter ──> application/OrderWriter

SAI:
application/CreateOrder ──> infrastructure/PostgresOrderWriter
application/CreateOrder ──> infrastructure/PrismaRepositoryInterface
```

Đặt chữ `Interface` trong tên class chưa đủ; phải kiểm tra **module sở hữu interface và các kiểu mà interface công khai**.

## 4. Ví dụ xuyên suốt: tạo đơn hàng và lưu xuống PostgreSQL

Ví dụ đơn giản sau minh họa cách một use case gửi yêu cầu lưu dữ liệu nhưng không biết SQL. Quy tắc giả định: mã đơn không được rỗng và tổng tiền (tính bằng đơn vị nhỏ nhất của tiền tệ) phải là số nguyên dương an toàn.

### 4.1. Domain định nghĩa chính sách

```typescript
// domain/Order.ts
export class Order {
  private constructor(
    public readonly id: string,
    public readonly totalCents: number,
    public readonly createdAt: Date
  ) {}

  static create(
    input: { id: string; totalCents: number },
    createdAt: Date
  ): Order {
    if (!input.id.trim()) {
      throw new Error("ORDER_ID_REQUIRED");
    }
    if (!Number.isSafeInteger(input.totalCents) || input.totalCents <= 0) {
      throw new Error("INVALID_ORDER_TOTAL");
    }
    return new Order(
      input.id.trim(),
      input.totalCents,
      new Date(createdAt.getTime())
    );
  }
}
```

`Order` không import database client, HTTP library, môi trường chạy hay framework DI. `createdAt` được cung cấp từ bên ngoài thay vì gọi đồng hồ hệ thống trực tiếp trong entity, giúp kiểm thử quy tắc dễ dự đoán.

### 4.2. Application chỉ biết các khả năng cần thiết

```typescript
// application/orders/ports.ts
import type { Order } from "../../domain/Order";

export interface OrderWriter {
  save(order: Order): Promise<void>;
}

export interface Clock {
  now(): Date;
}
```

```typescript
// application/orders/CreateOrder.ts
import { Order } from "../../domain/Order";
import type { OrderWriter, Clock } from "./ports";

export class CreateOrder {
  constructor(
    private readonly orders: OrderWriter,
    private readonly clock: Clock
  ) {}

  async execute(input: {
    id: string;
    totalCents: number;
  }): Promise<{ id: string }> {
    const order = Order.create(input, this.clock.now());
    await this.orders.save(order);
    return { id: order.id };
  }
}
```

Use case **quyết định tạo đơn hợp lệ rồi yêu cầu lưu**; nó không quyết định cách tạo database connection, ghép SQL hay xử lý network packet. Dependency Rule được đáp ứng vì `CreateOrder` chỉ import domain và port của application.

### 4.3. Infrastructure cung cấp implementation

```typescript
// infrastructure/persistence/PostgresOrderWriter.ts
import type { OrderWriter } from "../../application/orders/ports";
import type { Order } from "../../domain/Order";

// Có thể được triển khai bằng driver PostgreSQL cụ thể.
export interface SqlExecutor {
  execute(sql: string, values: readonly unknown[]): Promise<void>;
}

export class PostgresOrderWriter implements OrderWriter {
  constructor(private readonly client: SqlExecutor) {}

  async save(order: Order): Promise<void> {
    await this.client.execute(
      "INSERT INTO orders (id, total_cents, created_at) VALUES ($1, $2, $3)",
      [order.id, order.totalCents, order.createdAt]
    );
  }
}
```

```typescript
// infrastructure/time/SystemClock.ts
import type { Clock } from "../../application/orders/ports";

export class SystemClock implements Clock {
  now(): Date {
    return new Date();
  }
}
```

SQL và thời gian hệ thống đều là **cơ chế**. Thay PostgreSQL bằng một adapter phù hợp khác hay dùng đồng hồ giả khi test không đòi hỏi sửa chính sách. Câu SQL, mapping kiểu dữ liệu và cách quản lý kết nối được kiểm thử ở tầng infrastructure.

### 4.4. Composition root nối các tầng

```typescript
// bootstrap/createOrderUseCase.ts (minh họa phần wiring)
import { CreateOrder } from "../application/orders/CreateOrder";
import { PostgresOrderWriter } from "../infrastructure/persistence/PostgresOrderWriter";
import { SystemClock } from "../infrastructure/time/SystemClock";
import type { SqlExecutor } from "../infrastructure/persistence/PostgresOrderWriter";

export function createOrderUseCase(client: SqlExecutor): CreateOrder {
  const orders = new PostgresOrderWriter(client);
  const clock = new SystemClock();
  return new CreateOrder(orders, clock);
}
```

Mã khởi động chịu trách nhiệm tạo `client` thật với cấu hình kết nối, secrets và vòng đời phù hợp trước khi truyền vào factory. Composition root được phép biết cả use case và adapter; **use case không import composition root**.

Luồng gọi khi chạy và luồng phụ thuộc mã nguồn có hướng khác nhau:

```mermaid
sequenceDiagram
    participant H as HTTP input adapter
    participant U as CreateOrder
    participant P as PostgresOrderWriter
    participant D as PostgreSQL
    H->>U: execute(input)
    U->>U: Order.create(...) + kiểm tra quy tắc
    U->>P: save(order) qua OrderWriter
    P->>D: INSERT với tham số
    D-->>P: kết quả
    P-->>U: hoàn thành
    U-->>H: { id }
```

Trong runtime, lời gọi đi **từ use case ra adapter**. Nhưng import/kiểu tham chiếu là `CreateOrder → OrderWriter` và `PostgresOrderWriter → OrderWriter`. Đây là sự đảo chiều phụ thuộc ở boundary, không có mâu thuẫn giữa hai sơ đồ.

### 4.5. Infrastructure chịu trách nhiệm đến đâu trong ví dụ?

| Thay đổi hoặc tình huống | Nơi xử lý chính | Vì sao |
| --- | --- | --- |
| Tổng tiền phải dương | `Order` | Bất biến nghiệp vụ |
| Thời điểm tạo được lấy từ đâu | `SystemClock` | Cơ chế cung cấp thời gian |
| Khi nào tạo đơn và yêu cầu lưu | `CreateOrder` | Điều phối use case |
| SQL `INSERT`, tên bảng và kiểu cột | `PostgresOrderWriter` | Chi tiết persistence |
| Chọn PostgreSQL hay adapter trong bộ nhớ | Composition root | Cấu hình implementation khi chạy |
| Trùng mã đơn được báo thế nào | Hợp đồng application + mapping lỗi ở adapter | Chính sách cần ý nghĩa ổn định, adapter nhận lỗi constraint kỹ thuật |
| Kết nối DB mất giữa chừng | Adapter và thành phần vận hành; use case xử lý kết quả theo hợp đồng | Cơ chế retry, timeout và quyết định phản ứng phải được phối hợp |
| Thêm quy tắc tổng tiền tối đa theo loại khách hàng | Domain/application | Không nên chôn chính sách trong câu SQL |

## 5. Xử lý lỗi, transaction và độ tin cậy ở ranh giới hạ tầng

Chỉ viết `implements OrderWriter` chưa đủ để có một hệ thống dễ thay đổi. Port còn cần thỏa thuận rõ **ngữ nghĩa thao tác**.

### 5.1. Phân loại lỗi để không làm rò rỉ framework

Đầu ra từ database có thể gồm mã lỗi trùng khóa, lỗi timeout, lỗi mất kết nối hoặc deadlock. Infrastructure nên chuyển chúng thành những lỗi/kết quả phù hợp với hợp đồng mà phía trong hiểu.

Ví dụ, application có thể định nghĩa `OrderAlreadyExists` như một trường hợp nghiệp vụ mà use case cần phân biệt. Adapter nhận lỗi unique constraint từ PostgreSQL rồi ánh xạ sang `OrderAlreadyExists` khi chứng minh được lỗi ấy chính là trùng mã đơn. Các lỗi hạ tầng khác có thể được biểu diễn qua lỗi tạm thời hoặc lỗi không khả dụng để application có phản ứng hợp lý.

**Không nên bắt tất cả lỗi rồi trả “tạo đơn thành công” hoặc biến mọi lỗi thành “đơn đã tồn tại”.** Điều đó làm mất thông tin và tạo hành vi sai. Ngược lại, application không nên phụ thuộc trực tiếp vào `PrismaClientKnownRequestError` hay mã lỗi gắn với một driver. Cần giữ nguyên nguyên nhân đủ mức để ghi log/điều tra, nhưng không làm rò rỉ chi tiết nhạy cảm qua API.

### 5.2. Transaction: cơ chế kỹ thuật thực hiện yêu cầu nguyên tử

Nếu use case cần “ghi đơn và giữ chỗ tồn kho phải **cùng thành công hoặc cùng thất bại**”, yêu cầu nguyên tử là **ngữ nghĩa nghiệp vụ/application**. Infrastructure hiện thực transaction tương ứng bằng DB transaction, unit-of-work adapter hoặc cơ chế phù hợp với môi trường.

Không nên để use case import `BEGIN TRANSACTION` hoặc truyền trực tiếp `PrismaTransactionClient` qua các entity. Thay vào đó, thiết kế port/boundary biểu thị phạm vi nguyên tử cần thiết. Một adapter có thể cung cấp một operation giao dịch trọn vẹn nếu use case chỉ cần một thao tác như vậy.

Nếu hai thao tác trải trên **nhiều hệ thống** (ví dụ database và API thanh toán), transaction DB không khiến cả hai hệ thống tự động nguyên tử. Khi cần, thiết kế thêm outbox, idempotency, retry có giới hạn, workflow bù trừ hoặc xử lý kết quả bất đồng bộ. Đây là quyết định kiến trúc gắn cả **mục tiêu nhất quán của nghiệp vụ** lẫn **khả năng thực tế của hạ tầng**.

### 5.3. Timeout, retry và idempotency không được làm đổi ý nghĩa nghiệp vụ

- **Timeout** của HTTP client, DB driver hay broker thuộc cơ chế kỹ thuật; use case có thể cần biết hành động đang thất bại tạm thời hay đã chắc chắn thất bại.
- **Retry** có thể đúng với truy vấn đọc hoặc thao tác ghi idempotent, nhưng nguy hiểm nếu một lần gửi lại tạo thêm thanh toán hoặc đơn hàng trùng.
- **Idempotency key** có thể được xây dựng và lưu ở infrastructure, nhưng yêu cầu “cùng lệnh phải có cùng hiệu quả nghiệp vụ” cần được xác định ở cấp application.
- **Circuit breaker và rate limiter** bảo vệ tài nguyên, song phải cân nhắc hành vi thất bại nào có thể chấp nhận đối với use case.

Infrastructure không nên tự chọn retry mọi thao tác vô hạn hay giả định hệ thống ngoài luôn trả lời tức thì.

## 6. Mapping, cấu hình và những ranh giới dễ bị làm mờ

### 6.1. Chuyển đổi giữa model nghiệp vụ và model kỹ thuật

Một database row có thể là:

```json
{
  "order_id": "ORD-42",
  "total_cents": 9500,
  "created_at": "2026-12-01T12:00:00.000Z"
}
```

Domain có thể dùng `Order` với tên trường `id`, `totalCents`, `createdAt` và bất biến riêng. Adapter là nơi phù hợp để ánh xạ giữa hai cách biểu diễn. **Không buộc domain thêm annotation ORM chỉ vì driver cần nhận tên cột hoặc serialization metadata.**

Đôi lúc truy vấn báo cáo chỉ cần DTO tối giản thay vì entity giàu hành vi. Có thể thiết kế một **read port/read model riêng** theo nhu cầu use case và triển khai bằng truy vấn tối ưu. Clean Architecture không yêu cầu mọi truy vấn phải đi qua cùng một entity hoặc generic repository.

### 6.2. Cấu hình và secret thuộc điểm khởi động/hạ tầng

URL database, credential, khóa API, pool size, endpoint và certificate là chi tiết triển khai. Chúng thường được đọc từ environment/config manager/secret store tại bootstrap hoặc infrastructure.

Domain và use case không cần biết `process.env.DB_URL` hoặc tên secret của nhà cung cấp. Với thông số thực sự điều khiển **chính sách** (ví dụ ngưỡng hạn mức phê duyệt), application nên nhận cấu hình đã được diễn giải thành giá trị hoặc hợp đồng có ý nghĩa nghiệp vụ; không đọc trực tiếp biến môi trường rải rác trong use case.

### 6.3. Bảo mật và observability cần phân chia theo ý nghĩa

- Infrastructure có thể kiểm tra TLS, chữ ký message, xác thực token ở ranh giới mạng, mã hóa dữ liệu và phát telemetry.
- Application quyết định quyền thực hiện use case: “người dùng này có được sửa đơn đó không?”.
- Domain thực hiện bất biến nghiệp vụ bất kể request đến từ web, batch hay message consumer.
- Cả adapter và use case có thể ghi nhận sự kiện ở cấp phù hợp, nhưng không để log/metrics làm thay đổi quyết định nghiệp vụ hoặc làm lộ dữ liệu nhạy cảm.

### 6.4. Mã hạ tầng vẫn cần thiết kế sạch

“Hạ tầng là chi tiết” **không có nghĩa hạ tầng không quan trọng**. Adapter có thể chứa logic kỹ thuật phức tạp: pagination, batch updates, deadlock retry, mapping schema, cache invalidation hay network error handling. Những phần này cần kiểm thử, đo hiệu năng và vận hành nghiêm túc.

Điểm cần tránh là **nhiễm chính sách nghiệp vụ** vào adapter. Đánh giá một đoạn logic bằng câu hỏi: nếu thay PostgreSQL thành công nghệ khác nhưng giữ nguyên nghiệp vụ, đoạn logic này có còn bắt buộc phải giữ nguyên không? Nếu có, có khả năng nó thuộc phía trong; nếu chỉ liên quan cú pháp SQL/kết nối, nó thuộc infrastructure. Đây là phép gợi ý, không thay thế phân tích trách nhiệm từng trường hợp.

## 7. Các kiểu thiết kế sai và cách điều chỉnh

| Dấu hiệu | Vấn đề | Cách sửa |
| --- | --- | --- |
| `CreateOrder` trực tiếp import `PrismaClient` | Application phụ thuộc công nghệ bên ngoài | Định nghĩa port application, chuyển truy vấn vào adapter |
| `PostgresOrderWriter` quyết định chính sách giá, khuyến mãi, điều kiện hoàn tiền | Nghiệp vụ bị khóa vào database implementation | Đưa quyết định về domain/use case; adapter chỉ thực hiện tác vụ |
| Port trả về entity ORM hoặc nhận HTTP request | Rò rỉ kiểu framework qua boundary | Dùng entity/DTO/hợp đồng phù hợp với phía trong, mapping tại adapter |
| Mỗi class đều có interface tương ứng dù không tồn tại ranh giới thay đổi | Chi phí đọc và bảo trì tăng mà ít lợi ích | Chỉ tạo port khi giúp bảo vệ chính sách hay thay implementation/test |
| Mọi lỗi database đều được đổi thành lỗi nghiệp vụ chung | Mất khả năng chẩn đoán và phản ứng sai | Thiết kế taxonomy lỗi; ánh xạ có điều kiện và giữ nguyên nguyên nhân kỹ thuật ở log |
| Gọi DB và broker nối tiếp rồi coi là một transaction | Có thể ghi DB thành công nhưng phát message thất bại | Xác định yêu cầu nhất quán; cân nhắc outbox và xử lý bất đồng bộ |
| Sử dụng retry vô hạn cho lệnh thanh toán | Có nguy cơ lặp side effect và kéo dài sự cố | Làm rõ idempotency, retry budget và hành vi khi kết quả không chắc chắn |
| Mỗi use case tự tạo connection hoặc đọc biến môi trường | Phụ thuộc hạ tầng phân tán, khó test/đổi cấu hình | Quản lý lifetime và wiring tại composition root |
| Chỉ test use case bằng mock, bỏ integration test adapter | SQL, mapping, serialization hoặc migration có thể sai | Thử adapter thật với phụ thuộc kỹ thuật phù hợp |
| Đổi database buộc sửa tất cả entity và use case | Boundary đang để lộ chi tiết kỹ thuật | Rà kiểu trong port, mapping, import và ngữ nghĩa hợp đồng |

## 8. Kiểm thử trách nhiệm tầng infrastructure

Việc tách tầng tạo hai nhóm kiểm thử với mục tiêu khác nhau.

### 8.1. Unit test cho chính sách: thay infrastructure bằng fake

```typescript
// tests/CreateOrder.test.ts (minh họa với Vitest)
import { expect, it } from "vitest";
import { CreateOrder } from "../application/orders/CreateOrder";
import type { OrderWriter, Clock } from "../application/orders/ports";
import type { Order } from "../domain/Order";

class FakeWriter implements OrderWriter {
  readonly saved: Order[] = [];
  async save(order: Order): Promise<void> {
    this.saved.push(order);
  }
}

class FixedClock implements Clock {
  now(): Date {
    return new Date("2026-12-01T00:00:00.000Z");
  }
}

it("lưu đơn hợp lệ mà không cần PostgreSQL", async () => {
  const writer = new FakeWriter();
  const useCase = new CreateOrder(writer, new FixedClock());

  const result = await useCase.execute({
    id: "ORD-42",
    totalCents: 9500
  });

  expect(result.id).toBe("ORD-42");
  expect(writer.saved).toHaveLength(1);
  expect(writer.saved[0].createdAt.toISOString())
    .toBe("2026-12-01T00:00:00.000Z");
});
```

Fake thực hiện **chính port do application sở hữu**. Unit test xác nhận quy tắc và điều phối, không chạy database; có thể bổ sung trường hợp mã đơn rỗng và tổng tiền không hợp lệ để xác nhận use case không gọi `save()`.

### 8.2. Integration test cho cơ chế thật

Các kiểm tra đáng có với `PostgresOrderWriter`:

1. Chạy `save()` với PostgreSQL phù hợp và xác minh bản ghi được lưu đúng cột, đúng kiểu, đúng timezone.
2. Kiểm tra unique constraint, lỗi mạng, timeout và cách adapter ánh xạ lỗi sang hợp đồng.
3. Xác minh transaction, rollback, query và migration tương thích; không chỉ kiểm tra rằng mock `execute()` được gọi.
4. Với messaging: kiểm tra serialization, schema compatibility, acknowledgment và retry/idempotency.
5. Với dịch vụ ngoài: kiểm tra hợp đồng HTTP/status/error mapping bằng sandbox, stub đáng tin cậy hoặc contract test thích hợp.

Unit test của use case **không thay thế integration test** cho adapter; integration test adapter cũng không thay thế kiểm thử nghiệp vụ. Kết hợp các tầng test giúp tìm đúng lỗi và giảm phụ thuộc của bài test vào thành phần không liên quan.

### 8.3. Kiểm tra Dependency Rule ở mức mã nguồn

Có thể quy định trong code review hoặc bằng công cụ phân tích kiến trúc:

- `domain` không import `application`, `infrastructure`, adapter hay framework.
- `application` không import driver, ORM, SDK bên ngoài hoặc implementation cụ thể.
- `infrastructure` được phép import port phía trong và thư viện kỹ thuật.
- Composition root có thể import cả adapter lẫn use case để nối wiring.
- DTO/port không lộ kiểu đặc thù của công nghệ ngoài nếu chính sách phải độc lập với chúng.

Các quy tắc nên kiểm tra **cả kiểu dữ liệu, class kế thừa, decorator và import gián tiếp**. Tên folder đẹp nhưng ranh giới import bị phá vẫn là phụ thuộc sai.

## 9. Áp dụng từng bước với hệ thống đang ghép chặt

Giả sử controller trực tiếp truy vấn SQL, kiểm tra điều kiện đơn hàng rồi gửi email. Có thể cải tiến theo thứ tự:

1. **Xác định chính sách:** tách bất biến và điều kiện xử lý thành entity hoặc use case, viết test ghi lại hành vi hiện tại trước khi đổi cấu trúc.
2. **Xác định hành vi cần từ bên ngoài:** ví dụ `OrderReader`, `OrderWriter`, `NotificationSender` và `Clock`; chỉ tạo port cho nhu cầu có thật.
3. **Định nghĩa hợp đồng phía trong:** tên phương thức, input/output và ý nghĩa lỗi phải phục vụ use case, không dựa trên API của ORM/SDK.
4. **Chuyển cơ chế sang adapter:** gom SQL, cấu hình kết nối, mapping, SMTP/API client vào phần infrastructure tương ứng.
5. **Lắp ghép ở composition root:** tạo adapter, quản lý lifetime và inject implementation; bỏ chỗ use case tự tạo database client.
6. **Kiểm thử hai phía boundary:** unit test với fake port; integration test SQL, HTTP và messaging; kiểm tra các trường hợp lỗi/transaction.
7. **Đo kết quả sau các thay đổi thật:** xem khi đổi adapter hoặc thêm kênh đầu vào, cần sửa những module nào và test nào bị ảnh hưởng. Chỉ mở rộng abstraction khi lợi ích rõ ràng.

Không nhất thiết chuyển cả hệ thống cũ trong một lần. Có thể thực hiện một **vertical slice** có nhiều quy tắc và thường thay đổi trước, sau đó tái sử dụng cách tổ chức ở những phần thực sự có nhu cầu.

## 10. Bài tập nhận diện trách nhiệm

Với hệ thống quản lý đơn hàng, hãy xác định thành phần phù hợp nhất cho từng yêu cầu:

| Yêu cầu | Vị trí chủ yếu |
| --- | --- |
| Đơn đã hoàn tất không được quay về trạng thái “đang tạo” | Domain/entity |
| Khi người dùng xác nhận hợp lệ, thực hiện use case tạo đơn | Application/use case |
| Chuyển `Order` thành row và chạy `INSERT` tham số hóa | Infrastructure/persistence adapter |
| Tự động gắn trace ID vào yêu cầu HTTP và gọi SDK tracing | Infrastructure/middleware phù hợp |
| Chọn implementation PostgreSQL cho môi trường production | Composition root/bootstrap |
| Kiểm tra khách hàng thuộc nhóm được hưởng chính sách miễn phí vận chuyển | Domain/application |
| Đọc khóa API của nhà cung cấp giao hàng từ secret store | Infrastructure/bootstrap |
| Đảm bảo gửi thông báo không bị lặp khi broker giao lại message | Yêu cầu idempotency của ứng dụng + cơ chế xử lý của infrastructure |
| Quyết định quá bao lâu thì đơn được xem là quá hạn | Domain/application; `Clock` cung cấp thời gian thật |
| Kiểm thử `OrderWriter` có ánh xạ đúng khi PostgreSQL báo trùng khóa | Integration test của adapter |

### Câu hỏi tự kiểm tra

1. Vì sao `CreateOrder` có thể kích hoạt `INSERT` khi chạy nhưng vẫn không cần import PostgreSQL driver?
2. Nếu `OrderWriter` nhận tham số kiểu `PrismaOrderModel`, ranh giới nào đang bị rò rỉ? Nên thay bằng kiểu gì?
3. Ai quyết định một khách hàng được hoàn tiền? Ai thực hiện HTTP request đến nhà cung cấp thanh toán?
4. Nếu một use case lưu dữ liệu rồi phát event và bước phát event lỗi, chỉ dùng DB transaction có giải quyết được không? Hãy nêu một cơ chế bổ sung.
5. Vì sao fake `OrderWriter` đủ cho một số unit test nhưng chưa chứng minh câu SQL của adapter đúng?
6. Khi thay Redis bằng một cache khác, thành phần nào nên thay? Khi nào quy tắc về độ mới dữ liệu vẫn phải được xem xét tại application?

## 11. Kết luận

**Infrastructure cung cấp cơ chế; domain và application giữ chính sách.** Infrastructure biến các khả năng mà use case yêu cầu thành lời gọi database, network, message broker, hệ thống tệp hay dịch vụ vận hành cụ thể. Use case định nghĩa *cần làm gì và theo quy tắc nào*; port diễn đạt nhu cầu đó mà không gắn vào công nghệ; adapter *thực hiện* port; composition root chọn adapter khi chạy.

Tách trách nhiệm như vậy **không loại bỏ độ phức tạp kỹ thuật**: transaction, xử lý lỗi, độ trễ, bảo mật và tính nhất quán vẫn cần thiết kế và kiểm thử. Giá trị của Clean Architecture là giữ những chi tiết biến động ấy ở đúng ranh giới, tuân thủ Dependency Rule và cho phép thay đổi framework, cơ sở dữ liệu hoặc tích hợp mà ít làm tác động tới chính sách nghiệp vụ.
