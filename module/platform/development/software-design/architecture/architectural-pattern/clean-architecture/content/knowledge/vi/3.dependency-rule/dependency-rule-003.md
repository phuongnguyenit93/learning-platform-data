# Các dạng phụ thuộc qua import, kiểu dữ liệu, kế thừa, annotation và cấu hình

## 1. Vì sao phải nhìn xa hơn câu lệnh `import`?

Trong **Clean Architecture**, *Dependency Rule* yêu cầu các phụ thuộc trong mã nguồn hướng **từ vòng ngoài vào vòng trong**. Entity chứa quy tắc nghiệp vụ cốt lõi; use case điều phối nghiệp vụ và định nghĩa các boundary/port cần thiết; controller, presenter, adapter cơ sở dữ liệu và framework nằm ở các vòng ngoài. Một lớp bên trong không được phải biết lớp, kiểu dữ liệu hoặc cơ chế kỹ thuật chỉ thuộc vòng ngoài.

Quy tắc này giúp thay HTTP bằng hàng đợi, thay PostgreSQL bằng một kho lưu trữ khác, hoặc thay framework mà không cần sửa chính sách nghiệp vụ. Tuy nhiên, chỉ tìm `import` trong source code là chưa đủ: phụ thuộc còn xuất hiện trong chữ ký hàm, lớp cha, annotation/decorator và cấu hình khởi tạo đối tượng.

Sau bài này, người học có thể:

- Nhận diện năm dạng phụ thuộc: **import, kiểu dữ liệu, kế thừa, annotation và cấu hình**.
- Xác định **ai biết ai** ở thời điểm biên dịch/định nghĩa mã nguồn, phân biệt với **ai gọi ai** khi chương trình chạy.
- Đặt interface/port ở đúng phía boundary, chuyển đổi dữ liệu tại adapter và nối các implementation ở composition root.
- Kiểm tra các phụ thuộc trực tiếp, gián tiếp và phụ thuộc ẩn trước khi tái cấu trúc.

### Hướng của phụ thuộc

Giả sử chức năng tạo đơn hàng có một use case `CreateOrder`, sử dụng một kho lưu trữ. Một thiết kế phù hợp có sơ đồ **phụ thuộc mã nguồn** như sau:

```mermaid
flowchart TB
    subgraph Inner["Vòng trong"]
      D["Domain: Order"]
      U["Application: CreateOrder + OrderRepository port"]
      U --> D
    end
    subgraph Outer["Vòng ngoài"]
      H["HTTP Controller"]
      A["PostgreSQL Adapter"]
      R["Composition Root"]
    end
    H --> U
    A --> U
    A --> D
    R --> H
    R --> A
    R --> U
```

`OrderRepository` là hợp đồng mà **use case cần**, nên được khai báo trong application (hoặc ở vòng trong phù hợp với thiết kế). `PostgreSQL Adapter` triển khai hợp đồng ấy và phụ thuộc vào nó. Composition root nằm ở vòng ngoài, được phép biết cả implementation lẫn interface để nối chúng lại.

Ở **thời điểm chạy**, `CreateOrder` vẫn gọi `repository.save(...)`, tức có lời gọi từ use case tới đối tượng adapter. Điều này không đảo ngược mũi tên phụ thuộc mã nguồn: use case chỉ biết `OrderRepository`, không biết `PgOrderRepository`. Đây là khác biệt cốt lõi giữa **luồng điều khiển** và **hướng phụ thuộc**.

## 2. Bảng nhận diện năm dạng phụ thuộc

| Dạng | Dấu hiệu thường gặp | Phụ thuộc thực sự | Cách xử lý khi vi phạm |
| --- | --- | --- | --- |
| **Import trực tiếp** | `import { PrismaClient } from "@prisma/client"` trong use case | Use case biết thư viện database | Định nghĩa repository port trong application; chỉ adapter import ORM/client |
| **Kiểu dữ liệu** | Tham số là `Express.Request`, kết quả là `Prisma.Order` | Chữ ký nghiệp vụ bị buộc vào HTTP/ORM, kể cả khi dùng `import type` | Dùng command, result, entity/value object thuộc vòng trong; ánh xạ ở adapter |
| **Kế thừa/triển khai** | `class Order extends Model` hoặc `class CreateOrder extends FrameworkService` | Lớp nghiệp vụ bị ràng buộc bởi lớp cha/hợp đồng bên ngoài | Tách model nghiệp vụ; để lớp ngoài `implements` port bên trong |
| **Annotation/decorator** | `@Entity()`, `@Injectable()`, `@Controller()` trên entity/use case | Mã trong phải biết metadata, thư viện hoặc cơ chế vòng đời của framework | Đặt metadata kỹ thuật ở adapter; tạo đối tượng ở composition root |
| **Cấu hình và wiring** | `process.env`, DI container, chuỗi tên class, service locator trong use case | Chính sách nghiệp vụ biết cách triển khai hoặc lấy dependency | Đọc cấu hình, chọn implementation và inject tại composition root |

Một dòng code có thể mang **nhiều dạng phụ thuộc cùng lúc**. Ví dụ `class Order extends BaseEntity` vừa cần import `BaseEntity`, vừa kế thừa API và vòng đời của ORM. Ngược lại, một import từ adapter vào entity thường là **đúng hướng**. Tiêu chí quyết định không phải có bao nhiêu import, mà là **định nghĩa được tham chiếu thuộc vòng nào**.

## 3. Phụ thuộc qua `import`: dễ thấy nhất

Ví dụ sai: application tự tạo client database để xử lý use case.

```ts
// application/CreateOrder.ts — VI PHẠM
import { PrismaClient } from "@prisma/client";

export class CreateOrder {
  private readonly db = new PrismaClient();

  async execute(input: { id: string }) {
    await this.db.order.create({ data: { id: input.id } });
  }
}
```

Ở đây use case phải biết ORM, schema database và cách tạo client. Đổi công nghệ lưu trữ dẫn đến sửa use case, đồng thời kiểm thử nghiệp vụ có thể đòi hỏi database hoặc mock framework phức tạp.

Tách ra bằng một port do vòng trong sở hữu:

```ts
// application/ports/OrderRepository.ts
import type { Order } from "../../domain/Order";

export interface OrderRepository {
  save(order: Order): Promise<void>;
}

// application/CreateOrder.ts
import type { OrderRepository } from "./ports/OrderRepository";

export class CreateOrder {
  constructor(private readonly repository: OrderRepository) {}
  // Use case làm việc với repository, không tạo PrismaClient.
}
```

Adapter ngoài sẽ import `OrderRepository` rồi thực thi `save`. Nếu use case lại import implementation của adapter thì việc khai báo interface không có tác dụng bảo vệ boundary.

**Lưu ý:** import của module nền tảng hoặc thư viện tiện ích không tự động sai; cần xem API đó có làm vòng trong phụ thuộc vào chính sách/cơ chế vòng ngoài không. Import `type` trong TypeScript không tạo import JavaScript lúc chạy, nhưng **vẫn là phụ thuộc ở mức mã nguồn**.

## 4. Phụ thuộc qua kiểu dữ liệu: rò rỉ qua chữ ký hàm

Dependency Rule cũng bị vi phạm nếu không gọi trực tiếp framework nhưng dùng kiểu dữ liệu của nó trong API nghiệp vụ:

```ts
// application/SubmitOrder.ts — VI PHẠM
import type { Request } from "express";
import type { Prisma } from "@prisma/client";

export async function submitOrder(
  req: Request,
): Promise<Prisma.OrderGetPayload<{}>> {
  // ...
  throw new Error("Ví dụ chữ ký phụ thuộc bên ngoài");
}
```

Khi Express hoặc ORM thay đổi kiểu, use case có thể phải thay đổi theo. Các kiểu thuộc transport/persistence thường kéo theo chi tiết không liên quan nghiệp vụ như header HTTP, cursor database, trạng thái record hoặc quy tắc serialization.

Hãy dùng kiểu nói bằng ngôn ngữ nghiệp vụ, rồi **chuyển đổi ở boundary**:

```ts
// application/commands/SubmitOrderCommand.ts
export type SubmitOrderCommand = Readonly<{
  customerId: string;
  lines: ReadonlyArray<{ sku: string; quantity: number }>;
}>;

export type SubmitOrderResult = Readonly<{ orderId: string }>;

// adapters/http/SubmitOrderController.ts — minh họa
// const command: SubmitOrderCommand = {
//   customerId: req.body.customerId,
//   lines: req.body.lines,
// };
// const result = await useCase.execute(command);
// res.status(201).json(result);
```

Controller chịu trách nhiệm xác thực shape đầu vào, ánh xạ từ request sang command và chuyển result thành HTTP response. Adapter database ánh xạ giữa record/ORM model và entity/value object nghiệp vụ. Cả hai phía có thể biết kiểu của vòng trong; vòng trong không cần biết kiểu của hai adapter.

Đặc biệt chú ý những trường hợp khó phát hiện hơn:

- `import type { Row } from "../infra/db"` trong application vẫn làm application phụ thuộc vào infrastructure.
- Một interface nghiệp vụ trả về `Observable<HttpResponse>` hoặc `PrismaPromise<T>` vẫn làm lộ API thư viện, dù tên interface nghe có vẻ trung lập.
- Generic, kiểu kế thừa, kiểu suy ra từ hàm SDK (`ReturnType<typeof sdkCall>`) và `export type` chuyển tiếp đều có thể truyền phụ thuộc xuyên boundary.
- Việc hai tầng sử dụng object có cùng cấu trúc không đồng nghĩa chúng phải **dùng chung** một kiểu transport/ORM. Khi hợp đồng có vòng đời khác nhau, nên ánh xạ tường minh.

Không cần tạo DTO cho mọi giá trị nguyên thủy; hãy tạo boundary model khi nó bảo vệ nghiệp vụ khỏi thay đổi ở nguồn dữ liệu hoặc API bên ngoài.

## 5. Phụ thuộc qua kế thừa và hợp đồng lớp

Kế thừa tạo quan hệ phụ thuộc chặt: lớp con phải hiểu API, quy tắc khởi tạo và đôi khi cả lifecycle của lớp cha.

```ts
// domain/Order.ts — VI PHẠM
import { BaseEntity, Entity, PrimaryColumn } from "typeorm";

@Entity()
export class Order extends BaseEntity {
  @PrimaryColumn()
  id!: string;
}
```

`Order` lúc này đồng thời là entity nghiệp vụ và active-record model. Thao tác với `Order` có thể liên quan metadata, query và lifecycle ORM. Sự thay đổi ở TypeORM lan vào domain.

Cách tách:

```ts
// domain/Order.ts — không phụ thuộc ORM
export class Order {
  constructor(
    readonly id: string,
    readonly customerId: string,
  ) {
    if (!id || !customerId) throw new Error("Dữ liệu đơn hàng không hợp lệ");
  }
}

// adapters/db/OrderRow.ts — model lưu trữ thuộc vòng ngoài
import { Entity, PrimaryColumn, Column } from "typeorm";

@Entity("orders")
export class OrderRow {
  @PrimaryColumn()
  id!: string;

  @Column()
  customerId!: string;
}

// Adapter ánh xạ Order <-> OrderRow khi đọc/ghi dữ liệu.
```

Ngược lại, **adapter implements interface định nghĩa bên trong** là một phụ thuộc đúng hướng:

```ts
// adapters/db/SqlOrderRepository.ts
import type { OrderRepository } from "../../application/ports/OrderRepository";
import type { Order } from "../../domain/Order";

export class SqlOrderRepository implements OrderRepository {
  constructor(
    private readonly store: {
      saveOrder(id: string, customerId: string): Promise<void>;
    },
  ) {}

  async save(order: Order): Promise<void> {
    await this.store.saveOrder(order.id, order.customerId);
  }
}
```

Với Java/C#/Kotlin, nguyên tắc tương tự áp dụng cho `extends`, `implements`, generic bound và lớp cơ sở. Với TypeScript, `implements` chủ yếu được kiểm tra ở thời điểm biên dịch, nhưng hướng phụ thuộc của chữ ký vẫn cần đánh giá. Kế thừa từ abstraction **do vòng trong sở hữu** có thể phù hợp; kế thừa từ framework ở vòng ngoài trong domain/use case thì không.

## 6. Phụ thuộc qua annotation, decorator và metadata

Decorator/annotation thường trông như khai báo, nhưng có thể là một kết nối trực tiếp đến thư viện điều khiển persistence, HTTP routing hoặc dependency injection:

```ts
// application/CreateOrder.ts — cần cân nhắc nếu framework là vòng ngoài
import { Injectable } from "@nestjs/common";

@Injectable()
export class CreateOrder {
  // ...
}
```

Khi dùng `@Injectable()` của NestJS, use case phải biết NestJS; khi dùng `@Entity()` của ORM trong domain, domain phải biết cách ORM quét và xử lý metadata. Đây là **phụ thuộc mã nguồn** dù không có lời gọi phương thức nào đến decorator trong nghiệp vụ.

Thiết kế tách biệt hơn là để `CreateOrder` là class TypeScript thuần, còn composition root hoặc module wiring bên ngoài tạo instance và đăng ký nó với framework. Chẳng hạn, NestJS module có thể cung cấp đối tượng `CreateOrder` bằng một provider factory; use case không cần annotation của NestJS. Decorator `@Controller()` vẫn có thể nằm trong lớp controller thuộc vòng ngoài.

**Không phải mọi annotation đều sai.** Metadata thuần nghiệp vụ, không nhập framework vòng ngoài và không buộc nghiệp vụ vào runtime kỹ thuật, có thể hợp lệ. Hãy kiểm tra annotation đó do ai định nghĩa, có tác động gì và yêu cầu phần nào của hệ thống phải thay đổi khi công nghệ thay đổi.

## 7. Phụ thuộc qua cấu hình và cơ chế khởi tạo

Phụ thuộc có thể **ẩn trong wiring**, ngay cả khi use case không import trực tiếp implementation. Các dấu hiệu gồm đọc biến môi trường để chọn database, gọi global container/service locator, tra tên class từ chuỗi, hoặc phụ thuộc vào XML/YAML/decorator scan của framework trong code nghiệp vụ.

```ts
// application/CreateOrder.ts — VI PHẠM
const storage = process.env.STORAGE_DRIVER;

// if (storage === "postgres") return new PgOrderRepository(...);
// else return new InMemoryOrderRepository();
```

Use case đang quyết định **dùng công nghệ gì**, thay vì chỉ nêu **cần năng lực gì**. Nếu chuyển sang message queue hay dịch vụ lưu trữ khác, mã use case có nguy cơ phải thay đổi.

Đưa quyết định môi trường ra composition root:

```ts
// bootstrap.ts — vòng ngoài
const pool = new Pool({ connectionString: process.env.DATABASE_URL });
const repository = new PgOrderRepository(pool);
const useCase = new CreateOrder(repository, randomUUID);
```

Vòng ngoài có thể đọc `.env`, dependency-injection container, tệp cấu hình, secret hoặc feature flag để tạo implementation. Vòng trong chỉ nhận interface và những **giá trị nghiệp vụ rõ nghĩa** cần cho quyết định của nó. Ví dụ, nếu hạn mức mua tối đa là chính sách nghiệp vụ, truyền một `PurchasePolicy`/`maxItemsPerOrder` qua constructor hoặc input; đừng cho domain tự đọc `process.env.MAX_ITEMS`.

Một tệp cấu hình trong infrastructure **nhắc đến** tên use case không nhất thiết vi phạm Dependency Rule: wiring ở vòng ngoài vốn được phép biết vòng trong. Vi phạm xảy ra khi vòng trong phải biết định dạng container, token/framework hoặc danh tính của implementation để làm việc.

## 8. Ví dụ liền mạch: tạo đơn hàng mà không phụ thuộc HTTP và PostgreSQL

Các đoạn sau minh họa vai trò mỗi lớp. Chúng lược bớt xác thực request, transaction và xử lý lỗi HTTP để tập trung vào hướng phụ thuộc.

**Entity ở domain:**

```ts
// src/domain/Order.ts
export type OrderLine = Readonly<{ sku: string; quantity: number }>;

export class Order {
  constructor(
    readonly id: string,
    readonly lines: ReadonlyArray<OrderLine>,
  ) {
    if (lines.length === 0 || lines.some((x) => !x.sku || x.quantity <= 0)) {
      throw new Error("Đơn hàng không hợp lệ");
    }
  }
}
```

**Port và use case ở application:**

```ts
// src/application/CreateOrder.ts
import { Order, type OrderLine } from "../domain/Order";

export interface OrderRepository {
  save(order: Order): Promise<void>;
}

export class CreateOrder {
  constructor(
    private readonly repository: OrderRepository,
    private readonly newId: () => string,
  ) {}

  async execute(lines: ReadonlyArray<OrderLine>): Promise<string> {
    const order = new Order(this.newId(), lines);
    await this.repository.save(order);
    return order.id;
  }
}
```

**Adapter PostgreSQL phụ thuộc ngược vào port của application:**

```ts
// src/adapters/postgres/PgOrderRepository.ts
import type { Pool } from "pg";
import type { Order } from "../../domain/Order";
import type { OrderRepository } from "../../application/CreateOrder";

export class PgOrderRepository implements OrderRepository {
  constructor(private readonly pool: Pool) {}

  async save(order: Order): Promise<void> {
    await this.pool.query(
      "INSERT INTO orders (id, lines_json) VALUES ($1, $2)",
      [order.id, JSON.stringify(order.lines)],
    );
  }
}
```

Ở ví dụ này, bảng `orders` có các cột `id` và `lines_json`; cách lưu JSON chỉ nhằm minh họa adapter, không đặt ràng buộc thiết kế database lên entity.

**Adapter HTTP chuyển request thành input nghiệp vụ:**

```ts
// src/adapters/http/OrderHandler.ts
import type { Request, Response } from "express";
import type { CreateOrder } from "../../application/CreateOrder";

export const orderHandler = (useCase: CreateOrder) =>
  async (req: Request, res: Response) => {
    // Trong thực tế, kiểm tra và chuẩn hóa req.body trước khi gọi use case.
    const id = await useCase.execute(req.body.lines);
    res.status(201).json({ id });
  };
```

**Composition root tạo và nối các đối tượng:**

```ts
// src/bootstrap.ts
import express from "express";
import { Pool } from "pg";
import { randomUUID } from "node:crypto";
import { CreateOrder } from "./application/CreateOrder";
import { PgOrderRepository } from "./adapters/postgres/PgOrderRepository";
import { orderHandler } from "./adapters/http/OrderHandler";

const pool = new Pool({ connectionString: process.env.DATABASE_URL });
const repository = new PgOrderRepository(pool);
const useCase = new CreateOrder(repository, randomUUID);

const app = express();
app.use(express.json());
app.post("/orders", orderHandler(useCase));
```

Kiểm tra hướng tham chiếu ở ví dụ:

1. `domain/Order.ts` không import application, HTTP, PostgreSQL hoặc framework.
2. `application/CreateOrder.ts` chỉ import `domain/Order.ts`; interface `OrderRepository` thuộc application.
3. Hai adapter import application/domain và được phép import Express hoặc `pg`.
4. `bootstrap.ts` ở vòng ngoài import tất cả thành phần cần thiết để dựng đồ thị đối tượng.
5. Khi thay PostgreSQL bằng adapter khác, thay wiring ở bootstrap; logic tạo đơn hàng và port không cần đổi.

## 9. Cách phát hiện phụ thuộc sai trong một codebase

Trước khi sửa mã, hãy vẽ sơ đồ layer và xác định rõ **chủ sở hữu của mỗi kiểu/hợp đồng**. Sau đó kiểm tra theo các bước:

1. **Import và re-export:** tìm `import`, `require`, dynamic import và barrel file (`index.ts`) để phát hiện đường dẫn trực tiếp/gián tiếp từ domain hoặc application ra adapters/framework.
2. **Chữ ký public:** đọc tham số, kiểu trả về, `extends`, `implements`, generic, event/payload và exception; tìm kiểu HTTP, ORM, SDK hoặc persistence lọt vào vòng trong.
3. **Decorator và metadata:** kiểm tra annotation trên entity/use case, thư viện cung cấp annotation và cơ chế tự động scan/khởi tạo mà chúng đòi hỏi.
4. **Cấu hình và tạo đối tượng:** tìm `process.env`, container/service locator, factory chọn implementation, token string và module registration nằm trong vòng trong.
5. **Đồ thị phụ thuộc:** kiểm tra cả đường đi **bắc cầu** (A → B → C), chu trình và quy tắc giới hạn import theo thư mục/module; công cụ như ESLint boundary rules hoặc dependency-cruiser có thể chạy trong CI.
6. **Đổi một adapter trong thử nghiệm:** thử thay repository thật bằng fake in-memory và chạy use case mà không cần web server hay database.

Ví dụ phép thử đơn vị ngay trên port:

```ts
import { strict as assert } from "node:assert";
import { CreateOrder, type OrderRepository } from "../src/application/CreateOrder";
import type { Order } from "../src/domain/Order";

const saved: Order[] = [];
const fakeRepository: OrderRepository = {
  async save(order) { saved.push(order); },
};

const useCase = new CreateOrder(fakeRepository, () => "order-001");
const id = await useCase.execute([{ sku: "SKU-A", quantity: 2 }]);

assert.equal(id, "order-001");
assert.equal(saved[0].lines[0].sku, "SKU-A");
```

Phép thử cho thấy `CreateOrder` không cần cơ sở dữ liệu để thực thi nghiệp vụ. Nó **không thay thế** kiểm tra kiến trúc tĩnh: một use case có thể vẫn import nhầm framework dù test với fake chạy thành công. Hãy kết hợp kiểm tra bằng test, review và quy tắc dependency trong CI.

### Các câu hỏi tự kiểm tra khi review

- Nếu thay Express bằng một giao thức khác, phải sửa những file nào? Có phải sửa use case/entity không?
- Nếu đổi ORM, còn kiểu ORM nào xuất hiện trong chữ ký hàm ở application/domain không?
- Interface mà adapter triển khai được định nghĩa ở vòng trong hay nằm trong chính adapter?
- Domain/use case có phụ thuộc vào lớp cha, decorator hoặc service locator của framework không?
- Cấu hình triển khai được đọc ở composition root hay đang chi phối nhánh xử lý bên trong use case?
- Có thể khởi chạy use case bằng một adapter giả và dữ liệu thuần mà không dựng framework không?

## 10. Bài tập ứng dụng

Xét lớp sau:

```ts
import { Injectable } from "@nestjs/common";
import { PrismaClient, type Order } from "@prisma/client";

@Injectable()
export class CancelOrder {
  private db = new PrismaClient();

  async execute(id: string): Promise<Order> {
    return this.db.order.update({
      where: { id },
      data: { status: "CANCELLED" },
    });
  }
}
```

**Yêu cầu:** chỉ ra ít nhất bốn phụ thuộc đối với vòng ngoài, sau đó phác thảo `CancelOrder` thuần nghiệp vụ, port repository, adapter Prisma và nơi khởi tạo.

**Gợi ý đáp án:** (1) import `@nestjs/common`; (2) decorator `@Injectable`; (3) import và khởi tạo `PrismaClient`; (4) kiểu trả về ORM `Order`; (5) cấu trúc lệnh update và chuỗi trạng thái persistence trong use case. Tạo entity `Order` có hành vi `cancel()` để kiểm tra điều kiện nghiệp vụ; định nghĩa `OrderRepository` với `findById`/`save` ở application; để adapter Prisma ánh xạ record với entity; trả về `CancelOrderResult` thuộc application; nối adapter vào use case tại composition root. Đảm bảo việc hủy đơn hàng hợp lệ được quyết định bởi entity/use case, không phó mặc cho lệnh `UPDATE`.

## Ghi nhớ

**Dependency Rule áp dụng cho mọi cách mã nguồn biết đến vòng ngoài, không riêng `import`.** Type-only import, kiểu tham số, kế thừa, decorator và lựa chọn implementation trong cấu hình đều đáng kiểm tra. Cách giữ kiến trúc linh hoạt là đặt nghiệp vụ và port ở vòng trong, để adapter phụ thuộc vào chúng, ánh xạ dữ liệu ở boundary và làm wiring ở composition root. Khi đó đường gọi lúc chạy có thể đi ra infrastructure, còn chiều phụ thuộc trong mã nguồn vẫn hướng vào chính sách nghiệp vụ.
