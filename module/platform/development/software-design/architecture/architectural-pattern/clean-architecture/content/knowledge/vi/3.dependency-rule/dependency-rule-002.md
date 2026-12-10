# Phân biệt hướng gọi lúc chạy với hướng phụ thuộc tại thời điểm biên dịch

Trong Clean Architecture, **Dependency Rule** yêu cầu phụ thuộc mã nguồn hướng **vào trong**, về phía chính sách nghiệp vụ. Một tình huống thường gây nhầm lẫn là: khi chạy, use case phải gọi database adapter để lưu dữ liệu; vậy tại sao lại nói database adapter phụ thuộc vào use case hoặc port ở phía trong?

Câu trả lời nằm ở việc tách biệt **hướng gọi khi thực thi (runtime call direction)** với **hướng phụ thuộc trong mã nguồn (source-code/compile-time dependency direction)**. Hai hướng này có thể khác nhau mà không mâu thuẫn. Hiểu được sự khác biệt giúp người học thiết kế đúng entity, use case, boundary, adapter và composition root; đồng thời kiểm tra xem nghiệp vụ đã thực sự độc lập với UI, cơ sở dữ liệu và framework hay chưa.

## 1. Hai câu hỏi khác nhau

| Góc nhìn | Câu hỏi cần trả lời | Căn cứ để xác định |
| --- | --- | --- |
| **Hướng gọi lúc chạy** | Khi một yêu cầu được xử lý, đối tượng hoặc thành phần nào thực sự gọi phương thức của đối tượng nào tiếp theo? | Call stack, sequence diagram, tracing, đối tượng được nối vào lúc khởi tạo |
| **Hướng phụ thuộc tại thời điểm biên dịch** | Mã nguồn của thành phần A cần biết tên, kiểu, interface hay thư viện nào để được biên dịch/kiểm tra kiểu? | `import`, kiểu tham số, kiểu trả về, kế thừa, interface, annotation, reference giữa module |
| **Hướng luồng dữ liệu** | Tham số, kết quả và thông báo di chuyển qua đâu? | Input/output, event, DTO, luồng dữ liệu; có thể đi hai chiều |

Ba góc nhìn này không nhất thiết trùng nhau. **Có lời gọi đến một đối tượng cụ thể khi chạy không có nghĩa mã nguồn nơi phát sinh lời gọi phải tham chiếu đến lớp cụ thể của đối tượng đó.**

Trong Java hoặc C#, phụ thuộc mã nguồn xuất hiện rõ qua kiểu được tham chiếu trong quá trình biên dịch. Trong TypeScript, `import type` và tên interface cũng biểu thị phụ thuộc ở mức mã nguồn/kiểm tra kiểu, dù interface có thể bị xóa khỏi JavaScript sau khi biên dịch. Với ngôn ngữ động, nguyên tắc tương tự vẫn xét **điều mà mã nguồn cần biết**, dù không có bước biên dịch tĩnh theo nghĩa chặt.

## 2. Dependency Rule thực sự quy định điều gì?

Có thể chia hệ thống theo trách nhiệm:

- **Entity / domain policy**: quy tắc và bất biến nghiệp vụ bền vững, độc lập với giao thức truyền thông và lưu trữ.
- **Use case / application policy**: điều phối hành vi ứng dụng và xác định các hợp đồng đầu vào/đầu ra cần thiết.
- **Interface adapter**: chuyển đổi dữ liệu giữa thế giới bên ngoài và hợp đồng bên trong; ví dụ HTTP controller, database adapter, message consumer.
- **Framework và driver**: web framework, ORM, database driver, hệ thống UI hoặc SDK cụ thể.
- **Composition root**: điểm khởi tạo đối tượng và nối implementation vào những hợp đồng mà phía trong yêu cầu.

**Quy tắc:** mã nguồn ở vòng trong không được phụ thuộc vào tên, kiểu hoặc cách làm đặc thù của vòng ngoài. Mã nguồn ở vòng ngoài được phép biết và sử dụng hợp đồng ở vòng trong.

Ví dụ, một use case có thể khai báo rằng nó cần `OrderWriter.save(order)`. Nó không cần biết `SqlOrderAdapter`, `PrismaClient` hoặc bảng SQL nào sẽ được dùng. Adapter lưu trữ phải biết và thực hiện hợp đồng `OrderWriter` do phía application định nghĩa.

Sơ đồ dưới đây biểu diễn **phụ thuộc mã nguồn**, không phải thứ tự thực thi:

```mermaid
flowchart LR
    direction LR
    H["HTTP adapter"] --> U["CreateOrder use case"]
    U --> P["OrderWriter port (application)"]
    U --> E["Order entity (domain)"]
    S["SQL adapter (infrastructure)"] --> P
    S --> E
    R["Composition root (outermost)"] --> H
    R --> U
    R --> S
    style P stroke-width:3px
```

Cả use case và SQL adapter đều trỏ về hợp đồng `OrderWriter`. Đây là điểm quan trọng của **Dependency Inversion**: hợp đồng được đặt và sở hữu bởi phía chứa chính sách, còn phần kỹ thuật phụ thuộc vào hợp đồng đó.

## 3. Khi thực thi: lời gọi đi đến adapter cụ thể

Giả sử người dùng gửi HTTP request tạo đơn. Composition root đã nối một `SqlOrderAdapter` vào use case. Khi request đến, các lời gọi thực tế có thể diễn ra như sau:

```mermaid
sequenceDiagram
    participant HTTP as HTTP adapter
    participant UC as CreateOrder use case
    participant SQL as SqlOrderAdapter
    participant DB as Database
    HTTP->>UC: execute(command)
    UC->>UC: Order.create(...) / kiểm tra quy tắc
    UC->>SQL: save(order) qua OrderWriter
    SQL->>DB: INSERT order
    DB-->>SQL: kết quả ghi
    SQL-->>UC: hoàn thành
    UC-->>HTTP: kết quả use case
```

Trong sơ đồ thực thi, lời gọi từ `CreateOrder` đi **ra ngoài**, đến đối tượng `SqlOrderAdapter`. Điều đó là bình thường: chính sách nghiệp vụ cần yêu cầu một tác vụ I/O để hoàn thành use case.

Nhưng khi biên dịch `CreateOrder`, mã nguồn chỉ phải biết **`OrderWriter`**, không phải lớp adapter. Bởi vậy:

- **Runtime:** `CreateOrder instance → SqlOrderAdapter instance → Database`.
- **Source dependency:** `CreateOrder → OrderWriter` và `SqlOrderAdapter → OrderWriter`.
- **Kết quả:** use case không phải import cơ sở dữ liệu, dù khi chạy nó vẫn kích hoạt thao tác lưu trữ.

**Không dùng chiều mũi tên trong sequence diagram để suy ra chiều phụ thuộc kiến trúc.** Sequence diagram thể hiện hành vi tại thời điểm chạy; dependency diagram thể hiện thành phần nào biết và cần mã nguồn của thành phần nào.

## 4. Ví dụ TypeScript: đảo chiều phụ thuộc với port và adapter

Xét use case tạo đơn hàng. Để dễ tập trung vào Dependency Rule, ví dụ dùng một quy tắc đơn giản: mã đơn không được rỗng và tổng tiền phải dương. Mỗi khối mã dưới đây tương ứng với **một file** trong dự án.

### 4.1. Entity ở domain

```typescript
// domain/Order.ts
export class Order {
  private constructor(
    public readonly id: string,
    public readonly total: number
  ) {}

  static create(id: string, total: number): Order {
    if (id.trim().length === 0) {
      throw new Error("Order ID must not be empty");
    }

    if (!Number.isFinite(total) || total <= 0) {
      throw new Error("Order total must be positive");
    }

    return new Order(id, total);
  }
}
```

`Order` không import controller, ORM, HTTP hay port của application. Quy tắc nghiệp vụ có thể được kiểm thử riêng.

### 4.2. Output port do application sở hữu

```typescript
// application/orders/OrderWriter.ts
import type { Order } from "../../domain/Order";

export interface OrderWriter {
  save(order: Order): Promise<void>;
}
```

Đây là **hợp đồng application cần**, không phải API do SQL adapter áp đặt. Thay adapter không phải lý do để thay đổi hợp đồng nếu nhu cầu nghiệp vụ không đổi.

### 4.3. Use case chỉ biết hợp đồng

```typescript
// application/orders/CreateOrder.ts
import { Order } from "../../domain/Order";
import type { OrderWriter } from "./OrderWriter";

export class CreateOrder {
  constructor(private readonly writer: OrderWriter) {}

  async execute(input: {
    orderId: string;
    total: number;
  }): Promise<void> {
    const order = Order.create(input.orderId, input.total);
    await this.writer.save(order);
  }
}
```

Lệnh `this.writer.save(order)` thực sự chạy khi xử lý request. Tuy nhiên, trình kiểm tra kiểu chỉ cần khai báo `OrderWriter`. Không có `import SqlOrderAdapter` trong use case. **Lời gọi hướng ra hạ tầng ở runtime không tạo ra phụ thuộc hạ tầng trong mã nguồn của use case.**

### 4.4. Adapter ở infrastructure hiện thực port

```typescript
// infrastructure/persistence/SqlOrderAdapter.ts
import type { OrderWriter } from "../../application/orders/OrderWriter";
import type { Order } from "../../domain/Order";

type SqlConnection = {
  execute(statement: string, params: readonly unknown[]): Promise<void>;
};

export class SqlOrderAdapter implements OrderWriter {
  constructor(private readonly connection: SqlConnection) {}

  async save(order: Order): Promise<void> {
    await this.connection.execute(
      "INSERT INTO orders (id, total) VALUES ($1, $2)",
      [order.id, order.total]
    );
  }
}
```

Adapter có quyền biết `OrderWriter` và `Order` ở phía trong, đồng thời biết SQL/driver ở phía ngoài. Cách viết `implements OrderWriter` tạo phụ thuộc **adapter → port**, đúng với Dependency Rule.

Trong một dự án thật, `SqlConnection` có thể được bọc bởi adapter cho thư viện database đang dùng; cú pháp placeholder `$1` ở đây chỉ minh họa truy vấn tham số hóa kiểu PostgreSQL.

### 4.5. Input adapter và composition root

```typescript
// adapters/http/CreateOrderHttpAdapter.ts
import { CreateOrder } from "../../application/orders/CreateOrder";

export class CreateOrderHttpAdapter {
  constructor(private readonly useCase: CreateOrder) {}

  async handle(request: {
    orderId: string;
    total: number;
  }): Promise<{ status: number }> {
    await this.useCase.execute(request);
    return { status: 201 };
  }
}
```

```typescript
// composition-root.ts (minh họa phần wiring)
import { CreateOrder } from "./application/orders/CreateOrder";
import { SqlOrderAdapter } from "./infrastructure/persistence/SqlOrderAdapter";
import { CreateOrderHttpAdapter } from "./adapters/http/CreateOrderHttpAdapter";

// connection được tạo từ cấu hình và database driver của ứng dụng.
const orderWriter = new SqlOrderAdapter(connection);
const createOrder = new CreateOrder(orderWriter);
const endpoint = new CreateOrderHttpAdapter(createOrder);
```

Đoạn `composition-root.ts` minh họa cách nối phụ thuộc, giả định `connection` đã được tạo tại điểm khởi động ứng dụng. Đây không phải ví dụ khởi chạy HTTP server đầy đủ. Composition root được phép import cả use case và adapter để quyết định implementation dùng tại runtime; **use case không được import ngược composition root**.

Khi gọi `new CreateOrder(orderWriter)`, đối tượng `SqlOrderAdapter` được truyền vào tham số có kiểu `OrderWriter`. Khi `save()` được gọi, cơ chế dispatch tại runtime chuyển lời gọi đến phương thức của adapter đang được gắn vào. Ta có thể thay adapter bằng phiên bản ghi vào bộ nhớ mà không sửa use case.

**Điểm cần phân biệt:** Dependency Injection là cách **cung cấp phụ thuộc** lúc tạo đối tượng. Dependency Inversion là quyết định **đặt hợp đồng ở đâu và mã nguồn phụ thuộc về đâu**. Có dùng DI container nhưng để use case import lớp ORM cụ thể thì vẫn vi phạm Dependency Rule.

## 5. So sánh hai cách tổ chức cùng một yêu cầu lưu dữ liệu

### Cách ghép chặt: hướng gọi và phụ thuộc đều đi ra ngoài

```typescript
// application/orders/CreateOrder.ts -- ví dụ KHÔNG phù hợp
import { PrismaClient } from "@prisma/client";

export class CreateOrder {
  constructor(private readonly prisma: PrismaClient) {}

  async execute(input: { orderId: string; total: number }) {
    // Dù có đặt tại application/, mã vẫn biết PrismaClient.
    await this.prisma.order.create({
      data: { id: input.orderId, total: input.total }
    });
  }
}
```

Use case này phụ thuộc mã nguồn vào kiểu `PrismaClient` và cấu trúc API `prisma.order.create`. Việc đổi ORM hoặc muốn chạy test không cần Prisma sẽ ảnh hưởng trực tiếp đến ứng dụng. Chuyển file sang thư mục `application` **không sửa được hướng phụ thuộc**.

### Cách đảo chiều: runtime vẫn gọi ra ngoài, mã nguồn hướng vào trong

```text
Runtime:
HTTP adapter -> CreateOrder -> SqlOrderAdapter -> Database

Phụ thuộc mã nguồn:
HTTP adapter    -> CreateOrder
CreateOrder     -> OrderWriter (application)
SqlOrderAdapter -> OrderWriter (application)
CreateOrder     -> Order (domain)
```

Khi thay `SqlOrderAdapter` bằng `InMemoryOrderAdapter` hay adapter API từ xa, composition root thay đối tượng được truyền vào `CreateOrder`; các quy tắc trong `Order` và mã nguồn use case giữ nguyên **nếu hợp đồng và ngữ nghĩa nghiệp vụ không thay đổi**.

| Câu hỏi | Ghép chặt vào ORM | Qua port do use case sở hữu |
| --- | --- | --- |
| Use case gọi thao tác lưu dữ liệu lúc chạy? | Có | Có |
| Use case biết thư viện lưu trữ cụ thể? | Có | Không |
| Adapter có thể được thay ở composition root? | Khó, vì use case biết kiểu cụ thể | Có, nếu implementation mới tuân thủ port |
| Có thể kiểm thử chính sách bằng fake adapter? | Thường phải mock lớp hạ tầng hoặc chạy DB | Có thể dùng fake thỏa interface |
| Còn cần integration test với DB thật? | Có | Vẫn có |

**Dependency Rule bảo vệ hướng phụ thuộc mã nguồn, chứ không phủ nhận mọi tương tác giữa nghiệp vụ và hạ tầng.**

## 6. Vì sao interface phải nằm ở phía trong?

Xét tình huống đặt `OrderWriter` ở module `infrastructure`:

```text
application/CreateOrder
  └─ import infrastructure/OrderWriter
                           └─ SQL implementation
```

Dù use case chỉ tham chiếu một interface, nó vẫn import **interface thuộc infrastructure**. Mã application biết mô-đun phía ngoài và không thực sự độc lập với nó. Đây là lỗi vị trí hợp đồng, thường bị che khuất khi chỉ nhìn tên lớp có chữ `Interface` hoặc `Port`.

Cách đúng là để **bên cần hành vi** (use case) sở hữu sự trừu tượng:

```text
application/
  orders/
    CreateOrder
    OrderWriter        <-- hợp đồng phía trong

infrastructure/
  persistence/
    SqlOrderAdapter    --> thực hiện OrderWriter
```

Khi đó adapter lệ thuộc vào hợp đồng phục vụ nghiệp vụ. Một thay đổi nội bộ của driver không buộc application sửa import. Port nên diễn đạt nhu cầu nghiệp vụ như `save(order)`, `findEligibleOrders(...)` thay vì phơi bày SQL query builder, transaction handle cụ thể hoặc cấu trúc entity ORM.

**Không nhất thiết phải tạo port cho mọi class.** Một hàm thuần thực hiện phép tính trong domain có thể được gọi trực tiếp. Port đặc biệt có giá trị ở ranh giới nơi use case cần một hành vi do hạ tầng thực hiện (lưu trữ, thời gian, gửi thông báo, thanh toán) hoặc nơi việc thay implementation/kiểm thử độc lập có ý nghĩa.

## 7. Các tình huống dễ đọc sai mũi tên

### 7.1. Callback và event đi ngược thứ tự lời gọi ban đầu

Khi use case đăng ký callback với event source, event source có thể gọi callback sau đó. Chiều lời gọi runtime thay đổi theo thời điểm, nhưng chiều phụ thuộc mã nguồn vẫn được xác định từ **kiểu dữ liệu và module mà mỗi bên cần biết**. Callback hoặc event interface do application định nghĩa có thể giúp adapter thông báo kết quả mà không ép application import event bus cụ thể.

### 7.2. Framework chủ động gọi controller

Web framework thường nhận request trước rồi gọi handler của adapter. Runtime có thể có chuỗi `framework → controller → use case`. Điều đó không đồng nghĩa entity phải import framework. Controller có thể dùng framework ở vòng ngoài, còn use case nhận dữ liệu đầu vào dưới dạng thuần và trả kết quả không mang kiểu đặc thù của framework.

### 7.3. Dependency Injection container tạo tất cả đối tượng

Container có thể thực hiện nhiều lời gọi constructor và resolver lúc khởi động. Hướng tạo đối tượng không quyết định Dependency Rule. Điểm quyết định là use case có tham chiếu container, service locator hay annotation/framework-specific type ở mã của nó hay không. Composition root dùng framework hoặc container để nối các adapter là hợp lý, miễn phụ thuộc đó không lan vào chính sách lõi.

### 7.4. `import type` không sinh JavaScript khi chạy

Trong TypeScript, `import type { OrderWriter }` có thể biến mất khỏi mã JavaScript sau khi biên dịch. Nó vẫn biểu thị **phụ thuộc mã nguồn**: application cần tên và hợp đồng đó để kiểm tra kiểu. Ngược lại, một object có thể được truyền vào qua constructor và được gọi tại runtime mà application không import lớp constructor của nó.

### 7.5. Một thư viện không được import trực tiếp nhưng vẫn lộ vào API

Ví dụ use case không gọi `PrismaClient` nhưng port yêu cầu trả về `PrismaOrderRecord`, hoặc entity chứa decorator ORM và kế thừa base class của framework. Khi đó công nghệ bên ngoài vẫn rò rỉ vào mô hình phía trong. Cần kiểm tra cả **kiểu dữ liệu trong chữ ký phương thức**, không chỉ dòng `import` dễ nhìn.

### 7.6. Phụ thuộc dữ liệu không đồng nghĩa phụ thuộc mã nguồn

Use case có thể truyền một `Order` cho adapter và nhận kết quả bất đồng bộ. Dữ liệu đi từ use case ra ngoài; điều đó không chứng minh use case import adapter. Tương tự, kết quả database đi vào application qua port mà không bắt buộc application biết loại bản ghi ORM. Adapter chịu trách nhiệm chuyển đổi.

### 7.7. Không nên nhầm phụ thuộc source với phụ thuộc vận hành

Một use case không import database driver vẫn **cần database hoạt động** trong luồng sản phẩm nhất định nếu không có đường xử lý khác. Dependency Rule làm giảm **coupling ở mức mã nguồn/chính sách**, không tự xóa ràng buộc vận hành, yêu cầu transaction, network, latency hay khả năng sẵn sàng của dịch vụ ngoài.

## 8. Kiểm thử xác nhận tính độc lập ở đúng ranh giới

Vì use case nhận `OrderWriter`, có thể thay SQL adapter bằng implementation bộ nhớ trong unit test:

```typescript
// tests/CreateOrder.test.ts (minh họa với Vitest)
import { describe, it, expect } from "vitest";
import { CreateOrder } from "../application/orders/CreateOrder";
import type { OrderWriter } from "../application/orders/OrderWriter";
import type { Order } from "../domain/Order";

class FakeOrderWriter implements OrderWriter {
  readonly saved: Order[] = [];

  async save(order: Order): Promise<void> {
    this.saved.push(order);
  }
}

describe("CreateOrder", () => {
  it("lưu đơn hợp lệ qua port", async () => {
    const fake = new FakeOrderWriter();
    const useCase = new CreateOrder(fake);

    await useCase.execute({ orderId: "A-001", total: 120 });

    expect(fake.saved).toHaveLength(1);
    expect(fake.saved[0].id).toBe("A-001");
  });

  it("từ chối tổng tiền không hợp lệ", async () => {
    const fake = new FakeOrderWriter();
    const useCase = new CreateOrder(fake);

    await expect(
      useCase.execute({ orderId: "A-002", total: 0 })
    ).rejects.toThrow("Order total must be positive");

    expect(fake.saved).toHaveLength(0);
  });
});
```

Các bài test này không cần kết nối database hay khởi động HTTP server, vì kiểm thử **quy tắc và điều phối của use case**. Tuy nhiên, chúng không xác minh câu SQL, mapping, ràng buộc database hoặc transaction. Phải có **integration test** cho `SqlOrderAdapter` với cơ sở dữ liệu phù hợp, và có thể thêm end-to-end test cho đường đi từ HTTP đến storage.

Một dấu hiệu thiết kế tốt là **unit test có thể tự tạo use case bằng fake port mà không khởi chạy framework**. Đây là chỉ dấu hữu ích, nhưng chưa đủ để khẳng định mọi phụ thuộc đều tuân thủ kiến trúc.

## 9. Kiểm tra hướng phụ thuộc trong review và CI

Có thể kiểm tra từng bước, đặc biệt khi tái cấu trúc hệ thống cũ:

1. **Vẽ hai sơ đồ riêng.** Một sequence diagram cho luồng thực thi và một dependency graph cho `import`/kiểu tham chiếu. Gắn nhãn rõ mũi tên đang biểu thị loại quan hệ nào.
2. **Xác định chính sách thuộc tầng nào.** Entity và use case phải không phụ thuộc vào HTTP, ORM, SQL driver, web framework hoặc SDK cụ thể.
3. **Tìm các phụ thuộc thực tế.** Rà `import`, `extends`, `implements`, constructor parameter, method signature, decorator/annotation, factory và type alias. Kiểm tra cả sự phụ thuộc gián tiếp qua DTO hoặc base class.
4. **Xem vị trí sở hữu port.** Khi use case cần hành vi bên ngoài, hợp đồng nằm trong application (hoặc domain nếu đó thực sự là hợp đồng của domain), và adapter có phụ thuộc về hợp đồng đó.
5. **Kiểm tra nơi lắp ghép.** Composition root là nơi chọn adapter, kết nối database/client và khởi tạo use case. Mã application không lấy dependency từ container toàn cục.
6. **Thêm kiểm thử kiến trúc khi quy mô xứng đáng.** Quy tắc static analysis/lint hoặc boundary test có thể cấm application import infrastructure và cấm domain import application/framework. Cần cấu hình phù hợp với ngôn ngữ và cách chia module thực tế.
7. **Kiểm chứng bằng test hành vi.** Unit test chính sách độc lập hạ tầng, integration test adapter thực và một số kiểm thử theo đường đi người dùng.

Ví dụ quy tắc import kỳ vọng trong dự án chia module:

| Module nguồn | Có thể phụ thuộc vào | Không nên phụ thuộc vào |
| --- | --- | --- |
| `domain` | Standard library và code domain cần thiết | `application`, `adapters`, `infrastructure`, ORM, web framework |
| `application` | `domain`, các hợp đồng do application sở hữu | `infrastructure`, HTTP adapter, database driver, UI framework |
| `adapters/http` | Hợp đồng/use case phía trong, thư viện HTTP cần thiết | Chi tiết SQL của adapter lưu trữ nếu không trực tiếp được giao nhiệm vụ đó |
| `infrastructure/persistence` | Port application/domain và database driver | API/controller hoặc chi tiết UI |
| `composition root` | Các thành phần cần nối với nhau | Không được để application/domain import ngược vào composition root |

Bảng là một **quy ước triển khai điển hình**, không phải quy định đặt tên thư mục bắt buộc. Trong một codebase khác, module có thể tổ chức theo chức năng (feature) thay vì các folder ngang; hướng phụ thuộc vẫn cần giữ đúng.

## 10. Các ngộ nhận và cách sửa

| Ngộ nhận | Vì sao sai? | Cách hiểu đúng |
| --- | --- | --- |
| “Use case gọi repository nên use case phải phụ thuộc SQL adapter.” | Đang suy từ runtime call sang mã nguồn. | Use case gọi qua port; adapter phụ thuộc vào port. |
| “Có interface là tự động đúng Dependency Rule.” | Interface có thể nằm ở hạ tầng hoặc lộ kiểu framework. | Xem interface thuộc tầng nào và chứa kiểu gì. |
| “Chỉ cần dùng DI framework là đã đảo chiều phụ thuộc.” | Container có thể inject concrete type trực tiếp vào lõi. | Đảo chiều xảy ra khi lõi phụ thuộc abstraction do phía trong sở hữu. |
| “Sơ đồ sequence có mũi tên ra ngoài là vi phạm.” | Sequence diagram không phải dependency graph. | Đánh giá `import`, kiểu và API được tham chiếu. |
| “`import type` được xóa khi build nên không tính là phụ thuộc.” | Kiểm tra kiểu vẫn cần biết khai báo từ module khác. | Tính là phụ thuộc mã nguồn khi đánh giá Dependency Rule. |
| “Cứ có port thì thay database được mà không sửa gì.” | Khả năng, transaction và ngữ nghĩa lưu trữ có thể khác. | Port giảm coupling, nhưng tính tương thích phải được kiểm chứng. |
| “Không tạo port thì luôn sai.” | Không phải mọi tương tác nội bộ cần đảo chiều phụ thuộc. | Dùng abstraction khi có ranh giới và nhu cầu thực sự. |

## 11. Bài tập phân tích hướng mũi tên

Cho ba module: `PaymentUseCase` (application), `PaymentGateway` (port trong application), `StripePaymentAdapter` (infrastructure). Composition root khởi tạo adapter và truyền vào use case.

**Tình huống A:** `PaymentUseCase.execute()` gọi `gateway.charge(amount)`; đối tượng tại runtime là `StripePaymentAdapter`.

- Runtime: `PaymentUseCase → StripePaymentAdapter`.
- Phụ thuộc mã nguồn: `PaymentUseCase → PaymentGateway`, `StripePaymentAdapter → PaymentGateway`.
- Kết luận: chiều runtime ra ngoài không vi phạm Dependency Rule nếu use case không biết lớp/SDK Stripe.

**Tình huống B:** port khai báo `charge(input: StripeChargeRequest): Promise<StripeChargeResponse>` và import các kiểu từ SDK Stripe.

- Runtime vẫn giống A.
- Phụ thuộc mã nguồn của port application lại đi ra SDK Stripe.
- Kết luận: **vi phạm ranh giới** ở hợp đồng. Nên dùng request/result thể hiện nhu cầu của ứng dụng; adapter chuyển đổi sang kiểu SDK.

**Tình huống C:** controller gọi `PaymentUseCase`; use case phát ra một sự kiện qua `EventPublisher` port, và Kafka adapter thực hiện gửi message.

- Runtime: controller → use case → Kafka adapter → broker.
- Phụ thuộc mã nguồn: use case → `EventPublisher` (application), Kafka adapter → `EventPublisher`, controller → use case.
- Kết luận: cùng một nguyên tắc được áp dụng ở nhiều output boundary, không chỉ database.

### Câu hỏi tự kiểm tra

1. Trong ví dụ tạo đơn hàng, vì sao `CreateOrder` có thể gọi `SqlOrderAdapter.save()` lúc chạy mà không import `SqlOrderAdapter`?
2. Nếu chuyển `OrderWriter` từ `application` sang `infrastructure` mà không đổi phương thức, hướng phụ thuộc nào thay đổi?
3. Tại sao composition root được phép import cả port/use case lẫn adapter? Tại sao không nên đặt việc chọn adapter bên trong use case?
4. `import type` trong TypeScript có phải là phụ thuộc mã nguồn không, dù không sinh import JavaScript ở runtime?
5. Làm cách nào chứng minh use case kiểm thử độc lập, và những gì unit test với fake repository chưa chứng minh được?
6. Khi sequence diagram và dependency graph có mũi tên khác hướng, cần điều tra điều gì trước khi kết luận có vi phạm Dependency Rule?

## 12. Kết luận

Điểm then chốt của Clean Architecture là **hướng phụ thuộc trong mã nguồn** phải hướng về chính sách nghiệp vụ; không có yêu cầu mọi lời gọi runtime phải đi vào trong. Use case vẫn có thể thực thi thao tác lưu trữ, gửi thông báo hoặc gọi thanh toán ở vòng ngoài, miễn nó chỉ biết **hợp đồng do vòng trong sở hữu**. Adapter bên ngoài thực hiện hợp đồng, và composition root cung cấp implementation lúc chạy.

Khi phân tích kiến trúc, hãy luôn đặt song song hai câu hỏi: **“Khi chạy ai gọi ai?”** và **“Khi viết/biên dịch mã, ai phải biết kiểu hoặc module của ai?”**. Sự phân biệt này là nền tảng để đặt entity, use case, boundary, adapter đúng trách nhiệm, phát hiện phụ thuộc ngược và tái cấu trúc hệ thống dễ thay đổi, dễ kiểm thử hơn.
