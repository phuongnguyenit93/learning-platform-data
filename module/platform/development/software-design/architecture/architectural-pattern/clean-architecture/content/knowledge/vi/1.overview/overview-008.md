# Hiểu kiến trúc qua luồng xử lý một yêu cầu đặt hàng xuyên các ranh giới

## 1. Mục tiêu và bối cảnh

Clean Architecture tổ chức hệ thống thành các lớp có **trách nhiệm rõ ràng** và tuân thủ **Dependency Rule**: mã nguồn ở lớp bên trong không phụ thuộc vào lớp bên ngoài. Các quy tắc nghiệp vụ có thể tồn tại và được kiểm thử mà không cần khởi động HTTP server, kết nối cơ sở dữ liệu hay framework.

Bài này theo dõi **một yêu cầu đặt hàng** từ khi đi vào hệ thống đến khi nhận được phản hồi. Qua từng bước, người học sẽ nhận diện:

- **Entity** giữ bất biến nghiệp vụ của một đơn hàng.
- **Use case (interactor)** điều phối quy trình đặt hàng.
- **Input/output boundary** định nghĩa dữ liệu và thao tác trao đổi với use case.
- **Interface adapter** chuyển đổi dữ liệu ở ranh giới HTTP, dịch vụ bên ngoài và cơ sở dữ liệu.
- **Composition root** nối các implementation thật với các abstraction mà use case cần.
- **Dependency Rule** được bảo vệ như thế nào dù luồng chạy thực tế có lời gọi ra ngoài.

Đây là bài trong chương **Tổng quan** của module **SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE**: áp dụng Clean Architecture để tách chính sách nghiệp vụ khỏi giao diện, cơ sở dữ liệu và framework; thiết kế entity, use case, boundary, adapter, composition root và kiểm thử phụ thuộc, từ đó tái cấu trúc hệ thống dễ thay đổi hơn.

### Tình huống xuyên suốt

Người mua gửi yêu cầu:

```http
POST /orders
Content-Type: application/json

{
  "customerId": "cus-42",
  "items": [
    { "productId": "BOOK-CLEAN", "quantity": 2 },
    { "productId": "PEN-BLUE", "quantity": 1 }
  ]
}
```

Giả sử danh mục xác nhận cả hai sản phẩm đang được bán và trả về **giá hiện hành bằng VND**: `BOOK-CLEAN = 120000`, `PEN-BLUE = 80000`. Hệ thống tạo đơn có trạng thái `PENDING` (chờ xác nhận), ghi dữ liệu và trả:

```http
HTTP/1.1 201 Created
Content-Type: application/json

{
  "order_id": "ord-901",
  "status": "PENDING",
  "total_vnd": 320000
}
```

Tổng tiền được tính từ chính sách nghiệp vụ: `2 × 120000 + 1 × 80000 = 320000 VND`. Ví dụ này **chưa thực hiện thanh toán hoặc giữ tồn kho**; `PENDING` chỉ nói rằng yêu cầu đặt hàng đã được lưu để xử lý tiếp, không khẳng định hàng đã được giữ hoặc thanh toán thành công. Trong hệ thống thực tế, định danh khách hàng cần lấy từ phiên xác thực đã kiểm chứng thay vì tin trực tiếp trường `customerId` do client gửi.

## 2. Nhìn cùng một yêu cầu ở hai góc độ

### 2.1. Luồng thực thi: ai gọi ai khi hệ thống chạy?

```mermaid
sequenceDiagram
    autonumber
    actor Buyer as Người mua
    participant C as HTTP Controller
    participant U as PlaceOrder Use Case
    participant Cat as Catalog Adapter
    participant D as Order Entity
    participant R as SQL Order Adapter
    participant P as HTTP Presenter

    Buyer->>C: POST /orders (JSON)
    C->>U: execute(PlaceOrderCommand)
    loop Mỗi sản phẩm
        U->>Cat: ProductCatalog.findSaleable(id)
        Cat-->>U: ProductSnapshot
    end
    U->>D: Order.place(id, customerId, lines)
    D-->>U: Order (đã kiểm tra bất biến)
    U->>R: OrderRepository.save(order)
    R-->>U: Đã ghi thành công
    U-->>C: PlaceOrderResult
    C->>P: present(result)
    P-->>C: HTTP response model
    C-->>Buyer: 201 Created + JSON
```

Hình này biểu diễn **lời gọi ở thời gian chạy**. Trong mã nguồn, use case không import `CatalogHttpAdapter` hay `SqlOrderRepository`: nó chỉ biết các **port/interface** `ProductCatalog` và `OrderRepository`. Khi chạy, cơ chế đa hình hoặc dependency injection chuyển lời gọi qua các implementation thật đã được lắp tại composition root.

### 2.2. Phụ thuộc mã nguồn: module nào được phép biết module nào?

```mermaid
flowchart BT
    Domain["Domain / Entities: Order"]
    App["Application / Use Cases: PlaceOrder"]
    Ports["Application / Ports: ProductCatalog, OrderRepository, OrderIdSource"]
    HTTP["Interface Adapters: Controller, Presenter"]
    Infrastructure["Outer Adapters: Catalog HTTP, SQL Repository"]
    Root["Composition Root: cấu hình khởi tạo"]

    App --> Domain
    App --> Ports
    HTTP --> App
    Infrastructure --> Ports
    Infrastructure --> Domain
    Root --> HTTP
    Root --> App
    Root --> Infrastructure
```

**Chiều mũi tên là chiều phụ thuộc mã nguồn** (import, tham chiếu kiểu), không phải chiều dữ liệu di chuyển trong lúc chạy. Entity không import HTTP, ORM, repository, logger hoặc framework; application cũng không import SDK của dịch vụ danh mục hoặc driver SQL. Adapter bên ngoài được phép biết các kiểu ở bên trong để thực hiện port và chuyển đổi dữ liệu.

> Quy tắc tự kiểm tra: nếu chuyển từ HTTP sang hàng đợi hoặc thay PostgreSQL bằng một cơ chế lưu trữ khác mà phải sửa `Order` hay quy tắc `PlaceOrder`, hãy xem lại ranh giới. Một thay đổi **thực sự thuộc nghiệp vụ** vẫn có thể yêu cầu sửa use case hoặc entity; Clean Architecture không có nghĩa là lớp trong bất biến trước mọi yêu cầu mới.

## 3. Theo dấu dữ liệu khi đi qua từng ranh giới

| Bước | Bên nhận và trách nhiệm | Dữ liệu đi qua ranh giới | Điều không nên lọt qua |
| --- | --- | --- | --- |
| 1. Tiếp nhận | Router và **controller** nhận HTTP, xác thực, kiểm tra cấu trúc request. | JSON → `PlaceOrderCommand` với chuỗi, số và danh sách item. | `Request`, `Response`, cookie hay HTTP status vào entity. |
| 2. Khởi chạy | **Input boundary** của use case nhận command đã chuẩn hóa. | `customerId`, `{ productId, quantity }[]`. | Kiểu dữ liệu gắn riêng với Express/NestJS. |
| 3. Tra cứu | Use case gọi **output port** `ProductCatalog` để lấy giá và tình trạng bán. | `productId` → `ProductSnapshot` nội bộ. | DTO/SDK của dịch vụ danh mục đi thẳng vào use case. |
| 4. Áp quy tắc | **Entity** kiểm tra số lượng, giá, danh sách dòng và tính tổng. | Dữ liệu nghiệp vụ → `Order`. | Câu lệnh SQL, status code hoặc format JSON response. |
| 5. Lưu | Use case gọi **output port** `OrderRepository`; SQL adapter thực hiện ghi. | `Order` → hàng/cột trong database. | Đối tượng ORM trở thành model nghiệp vụ cốt lõi. |
| 6. Trả kết quả | Use case trả **result DTO**; presenter chuyển thành dữ liệu giao diện. | `PlaceOrderResult` → `201` và JSON có `order_id`. | Use case dựng trực tiếp `res.status(201).json(...)`. |

Có ba họ dữ liệu cần phân biệt. **Transport DTO** thuộc giao thức (HTTP JSON); **command/result của use case** diễn đạt ý định và kết quả nghiệp vụ; **entity/value object** giữ trạng thái và quy tắc. Các dạng này có thể có nhiều trường giống nhau nhưng không vì thế nên dùng chung một lớp cho cả ba: mục tiêu của việc chuyển đổi là cô lập nguyên nhân thay đổi.

## 4. Thiết kế từng phần bằng TypeScript

Các đoạn mã sau tập trung vào **hợp đồng và vị trí đặt logic**; import và chi tiết cấu hình thư viện được lược bỏ để dễ theo dõi. Có thể đặt các kiểu này vào các thư mục `domain/`, `application/`, `adapters/`, `infrastructure/` và `bootstrap/`, nhưng **chiều phụ thuộc quan trọng hơn tên thư mục**.

### 4.1. Entity: chính sách nghiệp vụ độc lập công nghệ

```ts
// domain/Order.ts
export type OrderLine = Readonly<{
  productId: string;
  quantity: number;
  unitPriceVnd: number;
}>;

export class DomainViolation extends Error {}

export class Order {
  private constructor(
    readonly id: string,
    readonly customerId: string,
    readonly lines: ReadonlyArray<OrderLine>,
    readonly status: "PENDING"
  ) {}

  static place(id: string, customerId: string, lines: OrderLine[]): Order {
    if (!id.trim() || !customerId.trim() || lines.length === 0) {
      throw new DomainViolation("ORDER_MUST_HAVE_CUSTOMER_AND_LINES");
    }

    const seen = new Set<string>();
    for (const line of lines) {
      if (!line.productId?.trim() || seen.has(line.productId)) {
        throw new DomainViolation("INVALID_OR_DUPLICATED_PRODUCT");
      }
      seen.add(line.productId);

      if (!Number.isSafeInteger(line.quantity) || line.quantity <= 0) {
        throw new DomainViolation("INVALID_QUANTITY");
      }
      if (!Number.isSafeInteger(line.unitPriceVnd) || line.unitPriceVnd <= 0) {
        throw new DomainViolation("INVALID_UNIT_PRICE");
      }
    }

    const total = lines.reduce(
      (sum, line) => sum + line.quantity * line.unitPriceVnd, 0
    );
    if (!Number.isSafeInteger(total)) {
      throw new DomainViolation("ORDER_TOTAL_OUT_OF_RANGE");
    }

    return new Order(
      id,
      customerId,
      lines.map((line) => Object.freeze({ ...line })),
      "PENDING"
    );
  }

  get totalVnd(): number {
    return this.lines.reduce(
      (sum, line) => sum + line.quantity * line.unitPriceVnd, 0
    );
  }
}
```

`Order.place(...)` quyết định một đơn hàng hợp lệ là gì, nên bộ quy tắc này vẫn đúng nếu đơn được tạo từ HTTP, CLI, sự kiện hay tác vụ chạy định kỳ. `Order` không tự truy vấn giá, vì việc lấy dữ liệu từ hệ thống danh mục cần tương tác với bên ngoài. Trong ví dụ, giá được chụp lại vào từng dòng đơn tại thời điểm tạo. Với tiền tệ có phần lẻ, cần dùng kiểu tiền/decimal thích hợp; ở đây VND được biểu diễn bằng **số nguyên trong phạm vi an toàn** của JavaScript.

### 4.2. Port: use case tự mô tả những gì nó cần

```ts
// application/ports.ts
export type ProductSnapshot = Readonly<{
  productId: string;
  priceVnd: number;
}>;

export interface ProductCatalog {
  // null: không tồn tại hoặc hiện không được phép bán
  findSaleable(productId: string): Promise<ProductSnapshot | null>;
}

export interface OrderRepository {
  save(order: Order): Promise<void>;
}

export interface OrderIdSource {
  next(): string;
}
```

`ProductCatalog`, `OrderRepository` và `OrderIdSource` được đặt cạnh **application/use case** vì use case là phía **cần** các khả năng này. Chúng là *output ports*: application định nghĩa hợp đồng, adapter ở ngoài thực thi. Trong TypeScript, `OrderRepository` có thể import kiểu `Order` từ domain; domain tuyệt đối không cần biết `OrderRepository`.

### 4.3. Use case: điều phối một mục tiêu của người dùng

```ts
// application/PlaceOrder.ts
export type PlaceOrderCommand = Readonly<{
  customerId: string;
  items: ReadonlyArray<{ productId: string; quantity: number }>;
}>;

export type PlaceOrderResult = Readonly<{
  orderId: string;
  status: "PENDING";
  totalVnd: number;
}>;

export class ProductUnavailable extends Error {
  constructor(readonly productId: string) {
    super("PRODUCT_UNAVAILABLE");
  }
}

// Input boundary: adapter gọi qua hợp đồng này.
export interface PlaceOrderInputBoundary {
  execute(command: PlaceOrderCommand): Promise<PlaceOrderResult>;
}

export class PlaceOrder implements PlaceOrderInputBoundary {
  constructor(
    private readonly catalog: ProductCatalog,
    private readonly orders: OrderRepository,
    private readonly ids: OrderIdSource
  ) {}

  async execute(command: PlaceOrderCommand): Promise<PlaceOrderResult> {
    const lines: OrderLine[] = [];

    for (const item of command.items) {
      const product = await this.catalog.findSaleable(item.productId);
      if (product === null) {
        throw new ProductUnavailable(item.productId);
      }
      lines.push({
        productId: product.productId,
        quantity: item.quantity,
        unitPriceVnd: product.priceVnd
      });
    }

    const order = Order.place(this.ids.next(), command.customerId, lines);
    await this.orders.save(order);

    return {
      orderId: order.id,
      status: order.status,
      totalVnd: order.totalVnd
    };
  }
}
```

Điểm quan trọng: use case **quyết định thứ tự công việc** (lấy thông tin sản phẩm → tạo entity hợp lệ → lưu → báo kết quả), nhưng không biết việc tra cứu là REST, GraphQL hay truy vấn SQL. `PlaceOrderInputBoundary` là cổng đi vào; các interface mà constructor yêu cầu là cổng đi ra. Result trả về là dữ liệu application, chưa chứa mã HTTP. Khi use case có nhiều kênh hiển thị, có thể thay return DTO bằng một **output boundary** (ví dụ `PlaceOrderOutputBoundary.present(result)`); interface ấy vẫn phải được định nghĩa bên trong và presenter triển khai ở lớp ngoài.

Ví dụ đặt logic quy tắc **số lượng phải dương** trong `Order` thay vì chỉ trong controller giúp bảo vệ mọi luồng tạo đơn. Ngược lại, kiểm tra JSON có đúng kiểu `items` là một array hay không là trách nhiệm của adapter giao tiếp; entity không phải hiểu JSON.

### 4.4. Adapter ra ngoài: chuyển đổi giao thức, không viết chính sách

Adapter danh mục ánh xạ schema bên ngoài thành kiểu `ProductSnapshot` mà application định nghĩa:

```ts
// infrastructure/HttpProductCatalog.ts (mã minh họa)
class HttpProductCatalog implements ProductCatalog {
  constructor(private readonly http: CatalogHttpClient) {}

  async findSaleable(id: string): Promise<ProductSnapshot | null> {
    const response = await this.http.getProduct(id);
    if (response.status === 404) return null;
    if (response.status !== 200) throw new CatalogUnavailable();

    const external = response.body; // { sku, price_vnd, active }
    if (!external.active) return null;
    return { productId: external.sku, priceVnd: external.price_vnd };
  }
}
```

`CatalogHttpClient` là chi tiết giao tiếp HTTP và `CatalogUnavailable` là lỗi ứng dụng/hạ tầng đã được chuẩn hóa ở ranh giới; ví dụ không phụ thuộc SDK cụ thể. Adapter cần kiểm tra dữ liệu trả về trước khi chuyển đổi trong triển khai thực tế. Khi dịch vụ ngoài đổi tên `price_vnd`, phần lớn thay đổi chỉ diễn ra ở adapter.

Adapter lưu trữ chuyển entity thành các bảng, và có thể bảo đảm việc ghi **đầu đơn + dòng đơn** nguyên tử nếu dùng cùng một database:

```ts
// infrastructure/SqlOrderRepository.ts (mã minh họa)
class SqlOrderRepository implements OrderRepository {
  constructor(private readonly db: Database) {}

  async save(order: Order): Promise<void> {
    await this.db.transaction(async (tx) => {
      await tx.orders.insert({
        id: order.id,
        customer_id: order.customerId,
        status: order.status,
        total_vnd: order.totalVnd
      });
      await tx.order_lines.insertMany(order.lines.map((line) => ({
        order_id: order.id,
        product_id: line.productId,
        quantity: line.quantity,
        unit_price_vnd: line.unitPriceVnd
      })));
    });
  }
}
```

`Database`/`tx` chỉ là giao diện minh họa cho thao tác SQL/ORM của adapter. Repository **không** quyết định sản phẩm nào được mua hoặc công thức tính tổng; nó chỉ ánh xạ và lưu entity đã hợp lệ. Nếu transaction thất bại, `save` phải báo thất bại để use case không trả một đơn đã tạo thành công giả.

### 4.5. Adapter vào và presenter: HTTP nằm ở lớp ngoài

```ts
// adapters/http/PlaceOrderHttp.ts (mã minh họa)
function presentPlaceOrder(result: PlaceOrderResult) {
  return {
    statusCode: 201,
    body: {
      order_id: result.orderId,
      status: result.status,
      total_vnd: result.totalVnd
    }
  };
}

function makePlaceOrderHandler(useCase: PlaceOrderInputBoundary) {
  return async (req: HttpRequest, res: HttpResponse) => {
    try {
      // Kiểm tra shape, kiểu dữ liệu; ánh xạ JSON sang command.
      const command = parsePlaceOrderRequest(req.body);
      const result = await useCase.execute(command);
      const view = presentPlaceOrder(result);
      res.status(view.statusCode).json(view.body);
    } catch (error) {
      const view = mapOrderErrorToHttp(error);
      res.status(view.statusCode).json(view.body);
    }
  };
}
```

Trong đoạn minh họa, `HttpRequest`, `HttpResponse`, `parsePlaceOrderRequest` và `mapOrderErrorToHttp` là thành phần của **HTTP adapter**. `parsePlaceOrderRequest` phải từ chối payload sai kiểu trước khi gọi use case; controller cũng lấy `customerId` từ thông tin xác thực khi có cơ chế đăng nhập. `mapOrderErrorToHttp` biểu diễn lỗi bằng HTTP, ví dụ lỗi nghiệp vụ `ProductUnavailable` → `422 Unprocessable Content`, `DomainViolation` do nội dung lệnh không hợp lệ → `400 Bad Request`, dịch vụ danh mục tạm không khả dụng → `503 Service Unavailable`. Việc chọn HTTP status là chính sách của giao diện API, không là tri thức của entity.

**Input boundary** nhận command trung lập; **output** của use case là `PlaceOrderResult` trung lập; presenter mới quyết định các khóa `snake_case`, `201`, và JSON. Vì vậy cùng một use case có thể phục vụ GraphQL resolver hoặc message consumer với adapter vào/ra khác.

### 4.6. Composition root: nơi duy nhất lắp ghép dependency thật

```ts
// bootstrap/main.ts (mã minh họa)
const catalog: ProductCatalog = new HttpProductCatalog(catalogHttpClient);
const orders: OrderRepository = new SqlOrderRepository(database);
const ids: OrderIdSource = { next: () => randomUUID() };

const placeOrder: PlaceOrderInputBoundary = new PlaceOrder(catalog, orders, ids);
httpApp.post("/orders", makePlaceOrderHandler(placeOrder));
```

Composition root biết tất cả implementation cụ thể để chọn và khởi tạo đúng đối tượng. `PlaceOrder` nhận dependency qua constructor, nên unit test có thể thay `HttpProductCatalog` hoặc `SqlOrderRepository` bằng fake mà không phải dựng HTTP server hay database. Đây là **dependency inversion**: nhu cầu của application quyết định interface; hạ tầng phụ thuộc vào interface đó để đáp ứng nhu cầu.

## 5. Diễn giải lại đường đi của yêu cầu với dữ liệu cụ thể

1. **Controller** nhận `POST /orders`, xác thực người gọi, kiểm tra JSON và tạo command `{ customerId: 'cus-42', items: [...] }`. Nó không tự tính tổng tiền.
2. **Input boundary** `execute` nhận command; use case gọi `ProductCatalog.findSaleable('BOOK-CLEAN')` và `findSaleable('PEN-BLUE')`. Hai lời gọi ở runtime được thực hiện bởi HTTP catalog adapter, nhưng use case chỉ biết interface.
3. **Catalog adapter** chuyển phản hồi ngoài như `{ sku: 'BOOK-CLEAN', price_vnd: 120000, active: true }` thành `{ productId: 'BOOK-CLEAN', priceVnd: 120000 }` và trả về application.
4. **Use case** tạo `OrderLine[]` gồm hai dòng, chuyển cho `Order.place(...)` cùng mã `ord-901` do `OrderIdSource` cung cấp.
5. **Entity** xác nhận danh sách không rỗng, số lượng và giá là số nguyên dương, không trùng sản phẩm, tổng nằm trong phạm vi số nguyên an toàn; sau đó tính `totalVnd = 320000`.
6. **Use case** gọi `OrderRepository.save(order)`. `SqlOrderRepository` ánh xạ entity thành dữ liệu bảng và commit transaction.
7. **Use case** trả `{ orderId: 'ord-901', status: 'PENDING', totalVnd: 320000 }`. **Presenter** chuyển result thành JSON công khai, và controller gửi `201 Created`.

Đường đi này **không tương đương** với một chuỗi import. Ví dụ `PlaceOrder` gọi đối tượng mang kiểu `ProductCatalog` trong lúc chạy nhưng file `PlaceOrder.ts` không cần import `HttpProductCatalog.ts`. Chính sự phân biệt giữa **runtime call flow** và **source-code dependency direction** là chìa khóa để hiểu Dependency Rule.

## 6. Các nhánh lỗi cũng phải đi đúng ranh giới

| Tình huống | Nơi phát hiện / xử lý | Phản hồi gợi ý | Tại sao? |
| --- | --- | --- | --- |
| Thiếu `items` hoặc `quantity` không phải số | HTTP parser/validator; entity vẫn bảo vệ bất biến giá trị | `400 Bad Request` | Hình dạng dữ liệu đầu vào thuộc giao thức; bất biến nghiệp vụ được bảo vệ độc lập. |
| Sản phẩm không có hoặc tạm ngừng bán | `ProductCatalog` trả `null`; use case phát sinh `ProductUnavailable` | `422 Unprocessable Content` | Application diễn đạt thất bại về điều kiện đặt hàng; HTTP adapter quyết định mã trả về. |
| Số lượng bằng `0` | `Order.place` báo `DomainViolation` | `400 Bad Request` | Không kênh đầu vào nào được phép tạo entity vi phạm chính sách. |
| Dịch vụ danh mục gặp lỗi hoặc timeout | HTTP catalog adapter chuyển lỗi công nghệ thành lỗi có nghĩa | `503 Service Unavailable` hoặc `502 Bad Gateway` | Use case không cần biết exception đặc thù của SDK HTTP. |
| Transaction lưu đơn thất bại | SQL adapter báo lỗi, use case không báo thành công | `500` hoặc `503` tùy nguyên nhân | Không được trả `201` nếu dữ liệu chưa commit. |

Một nhánh lỗi cụ thể: nếu sản phẩm `PEN-BLUE` ngừng bán, adapter trả `null`; use case ném `ProductUnavailable`; HTTP adapter ánh xạ thành phản hồi lỗi. Không có lệnh ghi đơn được gọi. Nếu ghi database thất bại, exception đi ngược lên boundary và caller nhận kết quả lỗi; transaction cần rollback để tránh lưu nửa đơn.

Để API ổn định, nên dùng **mã lỗi nghiệp vụ** có tên rõ ràng và cho adapter chuyển chúng sang format từng kênh. Không nên để message nội bộ của SQL hay stack trace lộ trong JSON trả cho người dùng.

## 7. Kiểm thử điều gì ở từng lớp?

| Mức kiểm thử | Phạm vi | Ví dụ kỳ vọng |
| --- | --- | --- |
| **Domain unit test** | Chỉ `Order`, không HTTP/DB. | Hai dòng có giá `120000`, `80000`, số lượng `2`, `1` → tổng `320000`; số lượng `0` phải bị từ chối. |
| **Use-case unit test** | `PlaceOrder` với fake `ProductCatalog`, `OrderRepository`, `OrderIdSource`. | Đọc giá từ fake, lưu đúng một đơn, trả đúng result; catalog báo sản phẩm không bán → không gọi `save`. |
| **Adapter contract/integration test** | HTTP catalog adapter, SQL repository với hệ thống phụ thuộc tương ứng. | `price_vnd` ánh xạ đúng sang `priceVnd`; transaction lưu cả header và lines hoặc rollback. |
| **API test** | Router + controller + presenter + use case. | Payload hợp lệ → `201` và JSON đúng schema; payload sai → HTTP status/response phù hợp. |
| **Architecture/dependency test** | Quy tắc import giữa các package. | `domain/` không import `application/`, `adapters/`, `infrastructure/`; `application/` không import HTTP/ORM/framework. |

Một kiểm thử use case có thể viết theo cách không phụ thuộc công nghệ lưu trữ:

```ts
const saved: Order[] = [];
const catalog: ProductCatalog = {
  findSaleable: async (id) => ({
    productId: id,
    priceVnd: id === "BOOK-CLEAN" ? 120000 : 80000
  })
};
const repository: OrderRepository = {
  save: async (order) => { saved.push(order); }
};
const ids: OrderIdSource = { next: () => "ord-901" };

const result = await new PlaceOrder(catalog, repository, ids).execute({
  customerId: "cus-42",
  items: [
    { productId: "BOOK-CLEAN", quantity: 2 },
    { productId: "PEN-BLUE", quantity: 1 }
  ]
});

// Kỳ vọng: result.totalVnd === 320000
// Kỳ vọng: result.status === "PENDING"
// Kỳ vọng: saved.length === 1 && saved[0].totalVnd === 320000
```

Fake cho phép kiểm tra chính sách và thứ tự kết quả nhanh, nhưng không chứng minh SQL thực hiện transaction đúng; vì thế vẫn cần kiểm thử tích hợp adapter. Với quy tắc phụ thuộc, có thể dùng công cụ kiểm tra import/biên module trong CI để chặn việc use case vô tình import ORM hay HTTP client.

## 8. Điều gì xảy ra khi hệ thống lớn lên?

Trong một ứng dụng thật, tạo đơn thường phải xử lý thêm **đặt hàng trùng do client retry, cạnh tranh tồn kho, biến động giá và sự kiện hậu xử lý**. Những tình huống này làm rõ giá trị của ranh giới:

- **Idempotency:** Controller lấy `Idempotency-Key` từ HTTP và chuyển thành một trường trung lập như `requestKey` trong command. Application quyết định cùng khóa phải cho cùng kết quả; repository/transaction đảm bảo uniqueness. Chỉ đặt khóa trong controller mà không có bảo đảm bền vững ở nơi lưu chưa đủ để chống đơn trùng khi có yêu cầu đồng thời.
- **Tồn kho:** Nếu cần giữ hàng, use case thêm một output port như `InventoryReservation`; adapter triển khai việc gọi hệ thống kho. Chỉ gọi `checkStock()` trước khi lưu không tránh được race condition: hai đơn có thể đều thấy đủ hàng. Cần cơ chế giữ hàng nguyên tử, phiên bản tồn kho hoặc workflow có bù trừ tùy hệ thống.
- **Giao dịch nhiều hệ thống:** Transaction SQL trong ví dụ chỉ bảo đảm tính nguyên tử **trong cùng cơ sở dữ liệu**. Nếu vừa lưu SQL vừa gọi kho/thanh toán từ xa, một transaction SQL không thể tự rollback hành động đã hoàn tất ở dịch vụ khác; cân nhắc saga/compensation, outbox và xử lý sự kiện lặp.
- **Quy tắc giá/khuyến mãi:** Nếu phải tính giảm giá theo điều kiện nghiệp vụ, đưa phép tính và bất biến vào domain service/entity/value object phù hợp; adapter chỉ lấy dữ liệu điều kiện hoặc bảng giá. Giá đã chọn cho đơn cần được chụp lại và có chính sách rõ ràng khi danh mục thay đổi.
- **Đa kênh:** Thêm CLI, consumer của message queue hay GraphQL thường cần adapter mới và mapping phù hợp; ứng dụng vẫn dùng `PlaceOrderInputBoundary` nếu cùng một ý định nghiệp vụ.

Vì thế Clean Architecture không tự cung cấp khả năng nhất quán phân tán, bảo mật hay hiệu năng. Nó **định vị nơi diễn đạt chính sách và nơi triển khai kỹ thuật** để các vấn đề đó được xử lý minh bạch, kiểm thử được và thay đổi có kiểm soát.

## 9. Những lỗi thiết kế dễ mắc khi đọc sơ đồ luồng

| Thiết kế có vấn đề | Hệ quả | Cách đặt lại ranh giới |
| --- | --- | --- |
| `PlaceOrder` gọi `axios.get(...)` hay viết câu SQL. | Use case phụ thuộc protocol, khó test và khó đổi hạ tầng. | Khai báo output port ở application; adapter xử lý Axios/SQL. |
| `Order` là entity ORM có annotation, session hoặc quan hệ lazy-loading. | Domain lệ thuộc framework và trạng thái persistence. | Entity nghiệp vụ độc lập; mapper/repository chuyển giữa entity và model lưu trữ. |
| Controller tự tính giá và kiểm tra bất biến chính. | Kênh khác có thể tạo đơn sai; quy tắc trùng lặp. | Controller chỉ parse/ủy quyền; domain/use case nắm chính sách. |
| Use case trả `Response`, `HttpException`, JSON public schema. | Quy trình nghiệp vụ bị buộc vào giao diện HTTP. | Use case trả result/lỗi trung lập; presenter/controller ánh xạ sang HTTP. |
| Application import trực tiếp lớp `SqlOrderRepository`. | Mũi tên phụ thuộc bị đảo ra ngoài dù có sử dụng interface ở nơi khác. | Application phụ thuộc `OrderRepository`; composition root khởi tạo SQL implementation. |
| Repository tính lại tổng tiền từ dữ liệu client gửi. | Có hai nguồn chân lý về quy tắc tiền. | Entity quản lý tổng; repository chỉ lưu bản chụp hợp lệ. |

## 10. Tự luyện tập trên luồng đặt hàng

1. **Vẽ hai sơ đồ riêng:** một sơ đồ `sequence` mô tả lời gọi lúc chạy và một sơ đồ mũi tên `import` mô tả dependency. Giải thích tại sao đường `PlaceOrder → SqlOrderRepository` có thể xuất hiện về mặt thực thi nhưng không nên xuất hiện về mặt import.
2. **Đổi công nghệ:** thay HTTP API danh mục bằng dữ liệu cache, hoặc PostgreSQL bằng một storage engine khác. Chỉ ra adapter và composition root cần sửa; kiểm tra những quy tắc nào trong `Order`/`PlaceOrder` không đổi.
3. **Thêm điều kiện nghiệp vụ:** khách chỉ được đặt tối đa 10 đơn vị mỗi dòng. Đặt điều kiện trong entity và thêm test domain; giải thích tại sao chỉ kiểm tra tại controller là chưa đủ.
4. **Thiết kế luồng lỗi:** giả sử catalog trả 503 sau khi tra cứu thành công sản phẩm đầu tiên. Use case có nên gọi repository không? HTTP adapter trả trạng thái nào, và dữ liệu lỗi nội bộ nào không được rò rỉ?
5. **Mở rộng stock reservation:** đề xuất `InventoryReservation` port, chỉ rõ điểm rủi ro nếu giữ kho thành công nhưng lưu đơn thất bại và phác thảo cách bù trừ hoặc workflow nhất quán cuối cùng.

### Câu hỏi tự kiểm tra

- Ai chịu trách nhiệm với **giá trị tổng tiền hợp lệ**? — **Entity/domain** thực thi công thức và bất biến; use case chọn dữ liệu giá đáng tin cậy để đưa vào.
- Ai biết endpoint của dịch vụ danh mục và schema `price_vnd`? — **Catalog adapter**, không phải `PlaceOrder`.
- Ai biết HTTP `201` và key `order_id`? — **Presenter/controller**, không phải entity/use case.
- Ai chọn dùng `SqlOrderRepository` ở môi trường production hay fake khi test? — **Composition root/test setup**.
- Tại sao việc use case gọi repository lúc chạy không vi phạm Dependency Rule? — Vì **mã nguồn use case chỉ phụ thuộc interface do application sở hữu**; implementation nằm ngoài và được injection vào lúc khởi tạo.

Khi lần theo một yêu cầu từ `POST /orders` đến `201 Created`, mỗi lần dữ liệu đổi hình dạng nên gắn với **một ranh giới có chủ đích**. Đó là cách nhìn thực hành giúp phân biệt luồng xử lý với chiều phụ thuộc, đồng thời giữ chính sách đặt hàng có thể thay đổi và kiểm thử độc lập với giao diện, cơ sở dữ liệu và framework.
