# Thiết kế projection và truy vấn để hạn chế N+1 mà không làm lộ ORM vào use case

Một màn hình **Danh sách đơn hàng** cần hiển thị 30 đơn của khách: mã đơn, trạng thái, thời điểm đặt, số dòng hàng, tổng số sản phẩm và thành tiền của các dòng hàng. Developer viết một truy vấn lấy 30 đơn, rồi lặp qua từng đơn để đọc `order.items`. Với ORM hỗ trợ lazy loading, mỗi lần đọc `items` có thể phát sinh một `SELECT` mới. Kết quả là **1 + 30 truy vấn**. Khi danh sách tăng đến 50, số truy vấn thành 51; nếu mỗi dòng còn phải truy vấn thông tin sản phẩm, số lần gọi có thể tăng hơn nữa.

Để sửa, một hướng vội vàng là để use case nhận `PrismaClient` hoặc `IQueryable<Order>`, tự quyết định `include`, `select`, `join` hoặc `AsNoTracking()`. Điều đó có thể giảm N+1 trong một tình huống, nhưng lại **đưa chi tiết ORM vào vòng trong**, khiến business policy gắn với driver, schema và chiến lược tải dữ liệu. Một hướng khác là `include` toàn bộ quan hệ “cho chắc” — cách này có thể tạo **row explosion**, đọc dư dữ liệu và làm phân trang sai.

Trong **Clean Architecture**, **application sở hữu nhu cầu dữ liệu và hợp đồng output port**; **persistence adapter sở hữu projection mapping, SQL/ORM query plan, batching và transaction/snapshot**. Use case yêu cầu “trả về một trang tóm tắt đơn hàng theo khách”, chứ không yêu cầu “thực hiện join bảng X” hoặc “include collection Y”. Domain tiếp tục sở hữu quy tắc nghiệp vụ; một projection chỉ phục vụ đọc không tự động trở thành aggregate root hay nguồn quyết định tài chính.

Bài thuộc chương **Ánh xạ lưu trữ**, thuộc module Clean Architecture về tách chính sách nghiệp vụ khỏi giao diện, database và framework theo **Dependency Rule**. Sau bài này, bạn có thể:

- Chẩn đoán N+1 bằng số câu truy vấn, call graph, lazy loading và dữ liệu thực tế, không chỉ đo thời gian request.
- Phân biệt **entity/aggregate**, **application read projection**, **database row/ORM model** và **HTTP response DTO**.
- Đặt `select`, `join`, `group by`, `batch loading` và mapping tại persistence adapter thay vì use case.
- Thiết kế một port đọc trang có **projection hẹp**, bộ lọc quyền, cursor và thứ tự ổn định.
- Hiện thực trang đơn hàng bằng **một truy vấn header + một truy vấn aggregate** không tăng số round trip theo số đơn trong trang.
- Nhận diện bẫy `JOIN` một-nhiều, nhân bản dòng, pagination trước/sau join, dữ liệu tiền mất chính xác và tính nhất quán giữa nhiều truy vấn.
- So sánh batched query, join/aggregate, eager loading, DataLoader, read model và keyset pagination theo bối cảnh.
- Viết unit test, adapter contract test, integration test, query-count test và kiểm tra Dependency Rule.

## 1. N+1 là vấn đề của chiến lược truy vấn, không chỉ của ORM

**N+1 query** là dạng truy cập dữ liệu mà việc tải **N đối tượng chính** kéo theo **N truy vấn bổ sung** để lấy dữ liệu liên quan, thường sau một truy vấn ban đầu. Đây là lỗi phổ biến ở ORM có lazy loading, nhưng cũng xảy ra khi code dùng SQL thuần hoặc gọi API ngoài từng phần tử.

Ví dụ:

~~~ts
// infrastructure/orm - mã gây N+1.
const orders = await orm.order.findMany({
  where: { tenantId, customerId },
  take: 30,
});

const result = [];
for (const order of orders) {
  // Một query cho từng order nếu items là lazy relation.
  const lines = await orm.orderLine.findMany({
    where: { orderId: order.id },
  });
  result.push({
    orderId: order.id,
    itemCount: lines.length,
  });
}
~~~

Số query minh họa:

\[
Q(N) = 1 + N
\]

Với `N=30`, có thể phát sinh 31 lần gửi query. Điều này **không** có nghĩa thời gian luôn đúng bằng 31 lần thời gian một query: connection pool, cache, query plan và network latency đều ảnh hưởng. Nhưng **query count tăng tuyến tính theo số đối tượng** là một tín hiệu thiết kế đáng chú ý.

### 1.1. N+1 có thể bị che khi dữ liệu demo nhỏ

| Số đơn trên trang | Truy vấn header | Truy vấn lines từng đơn | Tổng truy vấn |
| ---: | ---: | ---: | ---: |
| 1 | 1 | 1 | 2 |
| 10 | 1 | 10 | 11 |
| 30 | 1 | 30 | 31 |
| 50 | 1 | 50 | 51 |

Đây là **số đếm từ cấu trúc ví dụ**, không phải số đo benchmark. Nếu một ORM hỗ trợ **batch lazy loading** hoặc cache quan hệ, con số thực có thể khác; vì vậy cần đo bằng instrumentation thay vì chỉ đoán từ vòng lặp.

### 1.2. N+1 theo nhiều tầng

Một màn hình có đơn hàng → dòng hàng → thông tin sản phẩm:

~~~text
SELECT 30 orders                       -- 1 query
For each order: SELECT order_lines     -- tối đa 30 queries
For each line: SELECT product          -- có thể hàng trăm queries
~~~

Phụ thuộc vào ORM, identity map có thể tránh truy vấn lại **cùng một product**, nhưng không phải cam kết chặn N+1. Nếu view dùng `order.items[0].product.name`, vấn đề vẫn có thể phát sinh dù controller không gọi repository tường minh.

### 1.3. N+1 cũng có trong API/gateway

Thay vì một SQL query cho mỗi đơn, một adapter gọi pricing SDK 30 lần vẫn có “N+1 network calls” theo nghĩa rộng. Batching/gateway projection có thể cải thiện, nhưng phải dựa vào contract đối tác. **Bài này tập trung vào persistence**, song nguyên tắc là: chiến lược gom I/O thuộc adapter/gateway, không phải entity.

## 2. Xác định dữ liệu thật sự cần cho màn hình

Trước khi tối ưu, phân biệt **dữ liệu hiển thị** với **aggregate nghiệp vụ**.

Màn hình danh sách chỉ cần:

| Trường | Ý nghĩa | Nguồn/đơn vị |
| --- | --- | --- |
| `orderId` | Định danh đơn. | ID ổn định, không phải row/ORM handle. |
| `status` | Trạng thái đơn. | Enum thuộc ngôn ngữ ứng dụng. |
| `placedAtEpochMs` | Thời điểm đặt. | Unix milliseconds, số nguyên an toàn. |
| `lineCount` | Số dòng hàng. | Số nguyên không âm, kiểm tra giới hạn. |
| `itemQuantity` | Tổng số đơn vị sản phẩm. | Tổng `quantity`, không phải số dòng. |
| `lineSubtotalVnd` | Tổng `quantity × unitPriceVnd` của từng dòng. | **Chuỗi số nguyên VND**, không làm tròn bằng floating point. |

Trong ví dụ, `lineSubtotalVnd` là **tổng các dòng theo giá snapshot lúc đặt hàng**, chưa bao gồm giảm giá, thuế, phí vận chuyển hoặc hoàn tiền. Nó **không** được coi là “số tiền phải thanh toán” khi ứng dụng thật có chính sách giá phức tạp. Muốn hiển thị tổng tiền cuối cùng, thường nên đọc **con số authoritative đã chốt** hoặc projection có hợp đồng bao phủ đầy đủ các chính sách tài chính.

### 2.1. Projection là hình dạng dữ liệu theo nhu cầu đọc

~~~ts
export type OrderOverview = Readonly<{
  orderId: string;
  status: "PLACED" | "PACKED" | "SHIPPED";
  placedAtEpochMs: number;
  lineCount: number;
  itemQuantity: number;
  lineSubtotalVnd: string;
}>;
~~~

`OrderOverview` không phải entity có hành vi `ship()`, không phải row của ORM, cũng không phải JSON object chứa tên cột `placed_at_ms`. Đây là **application read model**: một hợp đồng dữ liệu mà use case cần để thực hiện mục tiêu liệt kê.

### 2.2. Không cần restore toàn bộ aggregate chỉ để render một dòng

Nếu màn hình chỉ có sáu trường nói trên, việc tải đầy đủ:

- tất cả dòng hàng;
- thông tin thanh toán chi tiết;
- lịch sử fulfillment;
- đối tượng khách hàng;
- biến thể sản phẩm, media và tồn kho;

chỉ để đếm dòng và cộng số lượng là **over-fetching**. Aggregate đầy đủ phù hợp khi use case cần **ra quyết định thay đổi trạng thái** dựa trên invariant của aggregate; còn read-only listing có thể dùng projection.

**Dùng projection không phá Clean Architecture.** Nó là một capability của output port do application sở hữu, được adapter hiện thực bằng SQL/ORM tối ưu. CQRS có thể dùng cách này mà không nhất thiết phải có hai database hay event sourcing.

## 3. Đúng hướng phụ thuộc: use case mô tả nhu cầu, adapter quyết định query plan

~~~mermaid
flowchart TB
    subgraph O["Interface Adapters / Infrastructure"]
      HTTP["HTTP List Orders Controller"]
      SQL["SqlOrderOverviewReader"]
      MAP["SQL Row/Projection Mapper"]
      DATABASE["Database / ORM Driver"]
      ROOT["Composition Root"]
    end
    subgraph A["Application"]
      IB["ListCustomerOrdersInputBoundary"]
      UC["ListCustomerOrders Interactor"]
      PORT["OrderOverviewReader Port"]
      DTO["OrderOverview / PageCursor DTO"]
    end
    subgraph D["Domain"]
      SEM["Order status vocabulary / policies"]
    end

    HTTP --> IB
    UC -. "implements" .-> IB
    UC --> PORT
    UC --> DTO
    UC --> SEM
    SQL -. "implements" .-> PORT
    SQL --> MAP
    SQL --> DATABASE
    ROOT --> UC
    ROOT --> SQL
    ROOT --> HTTP
~~~

Sơ đồ nhấn mạnh **source dependency**, không diễn tả thời gian thực thi. Khi chạy, use case gọi `OrderOverviewReader` và SQL adapter thực hiện I/O; nhưng application không import `PrismaClient`, `IQueryable`, query builder hay row/proxy.

### 3.1. So sánh interface đúng/sai

Không nên:

~~~ts
// Application phụ thuộc ORM: sai Dependency Rule.
interface OrderReader {
  query(): Prisma.OrderFindManyArgs;
  findMany(args: Prisma.OrderFindManyArgs):
    Promise<Prisma.OrderGetPayload<unknown>[]>;
}

// Cũng đáng ngại: IQueryable<T> trả ra cho use case gọi
// Where/Include/ToListAsync, đẩy quyền quyết định I/O vào vòng trong.
~~~

Nên:

~~~ts
interface OrderOverviewReader {
  readPage(query: OrderOverviewQuery): Promise<OrderOverviewPage>;
}
~~~

`OrderOverviewQuery` dùng tiêu chí nghiệp vụ (tenant, customer, kích thước trang, cursor), không chứa `select`, `include`, `where` dạng ORM hoặc tên bảng. Từ đó SQL adapter có thể dùng JOIN, CTE, batch query hay materialized read model **mà không đổi use case**, nếu hợp đồng vẫn giữ nguyên.

### 3.2. Khi nào đọc projection, khi nào đọc entity?

| Mục tiêu | Dữ liệu phù hợp | Vì sao |
| --- | --- | --- |
| Liệt kê 50 đơn và tổng số lượng. | `OrderOverview` projection. | Ít trường, không cần hành vi aggregate. |
| Hiển thị báo cáo theo tháng. | Projection aggregate/grouping. | Truy vấn tập hợp có chủ đích. |
| Thay địa chỉ đơn với quy tắc trạng thái. | Entity `Order` + version. | Cần bảo vệ invariant và concurrency. |
| Chốt thanh toán có giảm giá, thuế, phí. | Domain policy/aggregate và dữ liệu authoritative. | Không thể coi SQL subtotal đơn giản là giá cuối. |
| Kiểm tra từng SKU trước khi giao hàng. | Aggregate hoặc port chuyên biệt. | Dữ liệu/hành vi quyết định cần chính xác. |

Đừng ép mọi màn hình đọc qua entity đầy đủ chỉ vì hệ thống dùng repository pattern; cũng đừng để projection thay thế mọi invariant của domain trong các thao tác ghi.

## 4. Ví dụ xuyên suốt: một trang đơn hàng của khách

Các giả định sau chỉ phục vụ bài học:

1. Một đơn đã đặt có `tenantId`, `customerId`, `orderId`, `status` và `placedAtEpochMs`.
2. Danh sách hiển thị các trạng thái `PLACED`, `PACKED` và `SHIPPED`; trạng thái khác không nằm trong danh sách này.
3. Mỗi đơn trong danh sách phải có ít nhất một dòng hàng hợp lệ.
4. Mỗi dòng lưu `quantity` nguyên dương và `unit_price_vnd` nguyên không âm **tại thời điểm đặt**, không đọc giá sản phẩm hiện tại.
5. `lineSubtotalVnd` là tổng `quantity × unit_price_vnd`, không phải tổng thanh toán đã trừ khuyến mãi/thuế/phí.
6. Actor được xác thực; `tenantId` và `customerId` của truy vấn phải lấy từ actor, không tin body/query do khách tự khai.
7. Danh sách có kích thước trang tối đa **50**, sắp xếp `placedAtEpochMs DESC, orderId DESC`; nếu bằng thời gian, orderId làm khóa phụ.
8. Cursor là vị trí sau bản ghi cuối cùng của trang trước; **không dùng cursor làm bằng chứng được phép xem**.
9. Trên mỗi trang, adapter cố gắng lấy dữ liệu theo **cùng một read snapshot** để không gộp header phiên bản cũ với aggregate dòng hàng phiên bản mới.

### 4.1. Vì sao nên sắp xếp xác định?

`ORDER BY placed_at_ms DESC` không đủ nếu nhiều đơn có cùng mốc thời gian. Hai lần truy vấn có thể hoán đổi các đơn đồng hạng, gây trùng hoặc thiếu khi phân trang. Thêm `id DESC` tạo thứ tự tổng quát **nếu ID duy nhất trong phạm vi và có phép so sánh ổn định**.

Với UUID dưới dạng chuỗi, thứ tự lexical theo database collation có thể khác thứ tự mà JavaScript dùng; **adapter phải dùng cùng quy ước** khi truy vấn và encode/decode cursor. Trong ví dụ, mọi so sánh cursor được thực hiện tại SQL, không sắp xếp lại bằng JavaScript.

### 4.2. Tại sao cần lọc tenant từ đầu?

Nếu adapter tải đơn toàn hệ thống rồi mới để use case lọc những dòng không thuộc khách, dữ liệu ngoài quyền **đã vượt boundary**. Nó còn đọc dư dữ liệu, làm sai phân trang và có nguy cơ side-channel. Cần lọc `tenant_id` và `customer_id` ngay ở query header; query aggregate tiếp tục giới hạn scope để phòng vệ.

## 5. Port và DTO do application sở hữu

Thay vì nhận một ORM query object, use case dùng các kiểu có ý nghĩa ứng dụng:

~~~ts
// application/order-overview-contract.ts
export type OrderOverviewStatus = "PLACED" | "PACKED" | "SHIPPED";

export type OrderListCursor = Readonly<{
  placedAtEpochMs: number;
  orderId: string;
}>;

export type OrderOverview = Readonly<{
  orderId: string;
  status: OrderOverviewStatus;
  placedAtEpochMs: number;
  lineCount: number;
  itemQuantity: number;
  lineSubtotalVnd: string;
}>;

export type OrderOverviewQuery = Readonly<{
  tenantId: string;
  customerId: string;
  pageSize: number;
  after: OrderListCursor | null;
}>;

export type OrderOverviewPage = Readonly<{
  items: readonly OrderOverview[];
  nextCursor: OrderListCursor | null;
}>;

export interface OrderOverviewReader {
  readPage(query: OrderOverviewQuery): Promise<OrderOverviewPage>;
}

export type VerifiedCustomer = Readonly<{
  tenantId: string;
  customerId: string;
}>;

export type ListCustomerOrdersInput = Readonly<{
  actor: VerifiedCustomer;
  pageSize: number;
  cursor: OrderListCursor | null;
}>;

export type ListCustomerOrdersResult =
  | Readonly<{ ok: true; page: OrderOverviewPage }>
  | Readonly<{ ok: false; code: "INVALID_INPUT" }>;

export interface ListCustomerOrdersInputBoundary {
  execute(input: ListCustomerOrdersInput):
    Promise<ListCustomerOrdersResult>;
}
~~~

**Không có kiểu SQL/ORM trong chữ ký.** Cursor ở đây gồm mốc thời gian và ID vì đó là **thứ tự liệt kê được application công bố**, không phải một `DbCursor` giữ transaction/session. Nếu sản phẩm cần giữ cursor hoàn toàn opaque, có thể chuyển encoding/version token ở input adapter hoặc giao cho port theo hợp đồng riêng; không cần cho application thấy query builder.

### 5.1. Tính “readonly” không phải validation runtime

`Readonly` của TypeScript không kiểm tra dữ liệu từ HTTP hoặc từ driver. Input adapter phải parse shape; use case kiểm tra các điều kiện cần thiết; SQL mapper kiểm tra row. Một token cursor được giải mã từ JSON có thể mang giá trị sai kiểu, số quá lớn hoặc ID rỗng dù TypeScript báo type đúng sau `as`.

## 6. Interactor điều phối, không quyết định JOIN hay SELECT

~~~ts
// application/list-customer-orders.ts
import type {
  ListCustomerOrdersInput,
  ListCustomerOrdersResult,
  ListCustomerOrdersInputBoundary,
  OrderOverviewReader,
  OrderListCursor,
} from "./order-overview-contract";

function isValidCursor(value: unknown): value is OrderListCursor {
  if (!value || typeof value !== "object" ||
      Array.isArray(value)) return false;
  const c = value as Record<string, unknown>;
  return Number.isSafeInteger(c.placedAtEpochMs) &&
    typeof c.placedAtEpochMs === "number" &&
    c.placedAtEpochMs >= 0 &&
    c.placedAtEpochMs <= 8_640_000_000_000_000 &&
    typeof c.orderId === "string" && c.orderId.trim().length > 0;
}

export class ListCustomerOrders
  implements ListCustomerOrdersInputBoundary {
  constructor(private readonly reader: OrderOverviewReader) {}

  async execute(
    input: ListCustomerOrdersInput,
  ): Promise<ListCustomerOrdersResult> {
    if (!input ||
        typeof input.actor?.tenantId !== "string" ||
        !input.actor.tenantId.trim() ||
        typeof input.actor.customerId !== "string" ||
        !input.actor.customerId.trim() ||
        !Number.isSafeInteger(input.pageSize) ||
        input.pageSize < 1 || input.pageSize > 50 ||
        (input.cursor !== null && !isValidCursor(input.cursor))) {
      return { ok: false, code: "INVALID_INPUT" };
    }

    // Không đọc request/PrismaClient, không tạo N+1 ở interactor.
    const page = await this.reader.readPage({
      tenantId: input.actor.tenantId,
      customerId: input.actor.customerId,
      pageSize: input.pageSize,
      after: input.cursor,
    });
    return { ok: true, page };
  }
}
~~~

Use case kiểm tra ngữ cảnh đã xác thực và giới hạn phân trang, gọi **một output port** rồi trả result. Nó không biết adapter sẽ chạy một SQL, hai SQL hay một read model đã materialize.

**Nguồn xác thực rất quan trọng:** `VerifiedCustomer` là hợp đồng, không phải dấu xác thực tự động của TypeScript. Controller phải lấy actor từ middleware/session đã được xác minh; nếu dùng token service-to-service hoặc CLI, adapter tương ứng phải cung cấp identity đúng với quyền thao tác.

### 6.1. Một lời gọi port không bảo đảm một lời gọi database

Đây là điểm dễ bị hiểu nhầm. `reader.readPage()` được gọi một lần nhưng có thể nội bộ chạy:

- 1 query lớn;
- 2 query batched;
- 1 query header + N query lines (**N+1**);
- query tới một materialized read table;
- cache hoặc một API.

Vì vậy ngoài **unit test use case**, phải có **adapter/query-count test** đo số I/O thực tế. Đưa N+1 xuống sau một interface không đồng nghĩa đã sửa N+1.

## 7. Kế hoạch truy vấn: hai query batched, độc lập với số đơn trong trang

Trong ví dụ, chọn:

1. **Query A:** lấy tối đa `pageSize + 1` header đơn đã lọc tenant/customer và có thứ tự keyset. Dòng dư cho biết còn trang tiếp theo.
2. **Query B:** lấy **aggregate các dòng hàng cho toàn bộ ID trong trang** bằng một câu SQL có `GROUP BY order_id`.
3. **Mapping:** ghép kết quả trong adapter bằng `Map<orderId, Aggregation>`, giữ đúng thứ tự header và tạo output DTO mới.

Số query ở trường hợp có trang không rỗng là **2** cho 1, 10, 30 hoặc 50 đơn, giả định đúng hai query driver được gọi. Nếu trang rỗng thì chỉ cần query A.

| Số đơn hiển thị | Chiến lược N+1 mẫu | Batch hai query |
| ---: | ---: | ---: |
| 1 | 2 | 2 |
| 10 | 11 | 2 |
| 30 | 31 | 2 |
| 50 | 51 | 2 |

Không phải “hai query luôn nhanh hơn một query”. Một `JOIN + GROUP BY` đúng với index và phân trang có thể tốt hơn. Ở đây, **hai truy vấn có giới hạn** giúp giải thích rõ cách tránh round trip theo N và cách không làm nở rowset; cần đo latency, rows examined, bytes transferred, CPU và plan trên dữ liệu thực.

### 7.1. Query A — lấy một trang header, không join collection

Ví dụ cú pháp kiểu PostgreSQL; adapter có thể dùng query builder/ORM để sinh SQL tương đương:

~~~sql
-- Khi không có cursor, bỏ hẳn nhánh after.
SELECT
    o.id AS order_id,
    o.status,
    o.placed_at_epoch_ms
FROM orders AS o
WHERE o.tenant_id = :tenantId
  AND o.customer_id = :customerId
  AND o.status IN ('PLACED', 'PACKED', 'SHIPPED')
  AND (
      :afterPlacedAtMs IS NULL
      OR o.placed_at_epoch_ms < :afterPlacedAtMs
      OR (
          o.placed_at_epoch_ms = :afterPlacedAtMs
          AND o.id < :afterOrderId
      )
  )
ORDER BY o.placed_at_epoch_ms DESC, o.id DESC
LIMIT :pageSizePlusOne;
~~~

`:...` là **placeholder giả định**. Khi triển khai, dùng parameter binding đúng API driver, không nối string từ request vào SQL. `:afterPlacedAtMs` và `:afterOrderId` phải đi cùng nhau; adapter nên xây **hai template query** cho trường hợp có/không cursor để đơn giản hóa biểu thức và query planner, thay vì cố truyền null qua mọi driver.

Không dùng `OFFSET 200000` chỉ vì API gọi là trang 4000; offset lớn có thể làm database quét/bỏ qua nhiều hàng. Keyset pagination thường phù hợp hơn cho danh sách vô hạn, nhưng vẫn cần đánh giá nghiệp vụ phân trang và thứ tự.

### 7.2. Query B — aggregate tất cả dòng theo tập ID

~~~sql
SELECT
    li.order_id,
    COUNT(*)::text AS line_count_text,
    SUM(li.quantity::numeric)::text AS item_quantity_text,
    SUM(li.quantity::numeric * li.unit_price_vnd::numeric)::text
        AS line_subtotal_vnd_text
FROM order_lines AS li
JOIN orders AS o
  ON o.id = li.order_id
 AND o.tenant_id = li.tenant_id
WHERE o.tenant_id = :tenantId
  AND o.customer_id = :customerId
  AND li.order_id = ANY(:orderIds)
GROUP BY li.order_id;
~~~

Các điểm có chủ đích:

- `:orderIds` đến **từ kết quả Query A** đã được lọc scope, không đến trực tiếp từ một danh sách ID tùy ý của HTTP client.
- `JOIN orders` và `o.tenant_id/o.customer_id` bảo vệ scope thêm lần nữa; tên khóa và điều kiện join cần phù hợp **khóa thật** của schema, đặc biệt khi ID chỉ duy nhất trong tenant.
- `COUNT(*)` đếm số dòng; `SUM(quantity)` đếm số đơn vị. Hai đại lượng không giống nhau.
- `SUM(quantity::numeric * unit_price_vnd::numeric)` tránh mất chính xác trong JavaScript và giảm nguy cơ tràn kiểu integer ở phép nhân trước khi sum trong SQL. Ví dụ giả định giá và số lượng là số nguyên có representation phù hợp.
- Ép kết quả aggregate sang `text` giúp mapper nhận **chuỗi chữ số** rồi parse đúng; không dùng `Number(...)` cho thành tiền có thể lớn.
- `GROUP BY order_id` trả một hàng aggregate cho mỗi đơn có line; adapter phải xử lý khi hàng aggregate thiếu hoặc thừa.

**Khả năng SQL của driver khác nhau.** `::numeric` và `ANY(array)` là cú pháp PostgreSQL; với SQL Server, MySQL hoặc một ORM, phải triển khai bằng kiểu numeric/array parameter thích hợp, không chép nguyên cú pháp.

### 7.3. Vì sao không join headers và lines trước rồi mới LIMIT 50?

Sai:

~~~sql
SELECT o.id, li.id, li.quantity
FROM orders AS o
LEFT JOIN order_lines AS li ON li.order_id = o.id
WHERE o.customer_id = :customerId
ORDER BY o.placed_at_epoch_ms DESC
LIMIT 50;
~~~

`LIMIT 50` ở đây giới hạn **dòng của kết quả JOIN**, không giới hạn **50 đơn**. Nếu đơn đầu tiên có 20 dòng hàng, nó tiêu thụ 20 hàng trong kết quả; trang có thể chỉ chứa vài đơn và dữ liệu dòng hàng của đơn cuối bị cắt giữa chừng. Một số ORM cố giải quyết bằng subquery/distinct, nhưng không nên đoán.

Giải pháp là **paginate root/header trước, rồi join/aggregate trên tập root đã chọn**; hai-query strategy ở trên thực hiện điều đó rõ ràng.

## 8. Persistence adapter: mapper chỉ tạo application DTO, không trả row/ORM proxy

Adapter SQL sẽ:

- Chạy hai query trong một **read snapshot** (trừ trang rỗng).
- Parse row và aggregate thành kiểu có ngữ nghĩa thuộc application.
- Kiểm tra dữ liệu hỏng, đơn không có dòng hoặc aggregate trùng ID.
- Ghép bằng khóa `orderId` và giữ thứ tự của Query A.
- Tạo object mới với các trường cho phép; không trả raw row, connection hoặc lazy collection.

### 8.1. Interface database nội bộ adapter

~~~ts
// infrastructure/sql/order-overview-db.ts
import type {
  OrderListCursor,
} from "../../application/order-overview-contract";

export type SqlHeaderRow = Readonly<{
  order_id: unknown;
  status: unknown;
  placed_at_epoch_ms: unknown;
}>;

export type SqlAggregateRow = Readonly<{
  order_id: unknown;
  line_count_text: unknown;
  item_quantity_text: unknown;
  line_subtotal_vnd_text: unknown;
}>;

export interface SqlReadTransaction {
  selectPagedOrderHeaders(args: {
    tenantId: string;
    customerId: string;
    after: OrderListCursor | null;
    limit: number;
  }): Promise<readonly SqlHeaderRow[]>;

  selectLineAggregates(args: {
    tenantId: string;
    customerId: string;
    orderIds: readonly string[];
  }): Promise<readonly SqlAggregateRow[]>;
}

export interface OrderOverviewDatabase {
  // Hợp đồng kỹ thuật: callback chạy với một snapshot đọc
  // nhất quán, transaction kết thúc sau callback.
  withRepeatableRead<T>(
    task: (tx: SqlReadTransaction) => Promise<T>,
  ): Promise<T>;
}
~~~

`OrderOverviewDatabase` ở đây là **interface hạ tầng bên trong adapter**, không phải application output port. Một implementation PostgreSQL có thể dùng transaction **read-only + REPEATABLE READ** để cả hai `SELECT` nhìn cùng snapshot; một NoSQL/driver khác phải cung cấp cơ chế nhất quán tương đương hoặc làm rõ giới hạn. Không phải ORM nào cũng cần transaction khi thực hiện một SQL tổng hợp duy nhất.

### 8.2. Mapper dữ liệu ngoài có kiểm tra runtime

~~~ts
// infrastructure/sql/order-overview-mapping.ts
import type {
  OrderOverviewStatus,
} from "../../application/order-overview-contract";
import type {
  SqlHeaderRow, SqlAggregateRow,
} from "./order-overview-db";

export class CorruptOrderProjection extends Error {
  constructor() {
    super("Dữ liệu danh sách đơn không hợp lệ");
  }
}

export function nonemptyId(value: unknown): string {
  if (typeof value !== "string" || !value.trim()) {
    throw new CorruptOrderProjection();
  }
  return value;
}

export function parseCountText(
  value: unknown,
  allowZero: boolean,
): number {
  if (typeof value !== "string" ||
      !/^(0|[1-9][0-9]*)$/.test(value)) {
    throw new CorruptOrderProjection();
  }
  const n = BigInt(value);
  if ((!allowZero && n === 0n) ||
      n > BigInt(Number.MAX_SAFE_INTEGER)) {
    throw new CorruptOrderProjection();
  }
  return Number(n); // Đã kiểm tra miền số nguyên an toàn.
}

export function parseMoneyText(value: unknown): string {
  if (typeof value !== "string" ||
      !/^(0|[1-9][0-9]*)$/.test(value)) {
    throw new CorruptOrderProjection();
  }
  // Giữ nguyên chữ số; không chuyển tiền lớn sang number.
  return value;
}

export type ParsedHeader = Readonly<{
  orderId: string;
  status: OrderOverviewStatus;
  placedAtEpochMs: number;
}>;

export type ParsedAggregate = Readonly<{
  orderId: string;
  lineCount: number;
  itemQuantity: number;
  lineSubtotalVnd: string;
}>;

export function parseHeader(row: SqlHeaderRow): ParsedHeader {
  if (row.status !== "PLACED" &&
      row.status !== "PACKED" &&
      row.status !== "SHIPPED") {
    throw new CorruptOrderProjection();
  }
  const epoch = row.placed_at_epoch_ms;
  if (typeof epoch !== "number" ||
      !Number.isSafeInteger(epoch) ||
      epoch < 0 || epoch > 8_640_000_000_000_000) {
    throw new CorruptOrderProjection();
  }
  return {
    orderId: nonemptyId(row.order_id),
    status: row.status,
    placedAtEpochMs: epoch,
  };
}

export function parseAggregate(
  row: SqlAggregateRow,
): ParsedAggregate {
  return {
    orderId: nonemptyId(row.order_id),
    lineCount: parseCountText(row.line_count_text, false),
    itemQuantity: parseCountText(row.item_quantity_text, false),
    lineSubtotalVnd: parseMoneyText(row.line_subtotal_vnd_text),
  };
}
~~~

**Điểm quan trọng:** SQL aggregate dùng `numeric`, driver có thể trả chuỗi. Mapper kiểm tra regex chữ số, chuyển count/quantity sang `number` **chỉ sau khi kiểm tra số nguyên an toàn**, còn `lineSubtotalVnd` giữ nguyên string.

Nếu doanh nghiệp cho phép số tiền âm (điều chỉnh/hoàn phí) hoặc số thập phân, hợp đồng phải dùng một Value Object/decimal representation khác, không âm thầm đổi regex cho phù hợp “dữ liệu lạ”.

### 8.3. Ghép kết quả theo ID, không theo vị trí

~~~ts
// infrastructure/sql/sql-order-overview-reader.ts
import type {
  OrderOverviewReader, OrderOverviewQuery,
  OrderOverviewPage, OrderOverview,
} from "../../application/order-overview-contract";
import type {
  OrderOverviewDatabase,
} from "./order-overview-db";
import {
  CorruptOrderProjection,
  parseHeader, parseAggregate,
} from "./order-overview-mapping";

export class SqlOrderOverviewReader
  implements OrderOverviewReader {
  constructor(private readonly db: OrderOverviewDatabase) {}

  async readPage(
    query: OrderOverviewQuery,
  ): Promise<OrderOverviewPage> {
    if (!Number.isSafeInteger(query.pageSize) ||
        query.pageSize < 1 || query.pageSize > 50 ||
        !query.tenantId || !query.customerId) {
      throw new TypeError("OrderOverviewQuery không hợp lệ");
    }

    return this.db.withRepeatableRead(async (tx) => {
      const rawHeaders = await tx.selectPagedOrderHeaders({
        tenantId: query.tenantId,
        customerId: query.customerId,
        after: query.after,
        limit: query.pageSize + 1,
      });
      if (rawHeaders.length > query.pageSize + 1) {
        throw new CorruptOrderProjection();
      }

      const headers = rawHeaders.map(parseHeader);
      const hasMore = headers.length > query.pageSize;
      const pageHeaders = headers.slice(0, query.pageSize);

      if (pageHeaders.length === 0) {
        return Object.freeze({
          items: Object.freeze([]),
          nextCursor: null,
        });
      }

      const ids = pageHeaders.map((h) => h.orderId);
      const idSet = new Set(ids);
      if (idSet.size !== pageHeaders.length) {
        throw new CorruptOrderProjection();
      }

      const rawAggregates = await tx.selectLineAggregates({
        tenantId: query.tenantId,
        customerId: query.customerId,
        orderIds: ids,
      });
      const aggregateById = new Map<
        string, ReturnType<typeof parseAggregate>
      >();

      for (const row of rawAggregates) {
        const agg = parseAggregate(row);
        if (!idSet.has(agg.orderId) ||
            aggregateById.has(agg.orderId)) {
          throw new CorruptOrderProjection();
        }
        aggregateById.set(agg.orderId, agg);
      }

      // Giả định ví dụ: mọi đơn trong trang đã đặt phải có line.
      if (aggregateById.size !== pageHeaders.length) {
        throw new CorruptOrderProjection();
      }

      const items: OrderOverview[] = pageHeaders.map((h) => {
        const agg = aggregateById.get(h.orderId);
        if (!agg) throw new CorruptOrderProjection();
        return Object.freeze({
          orderId: h.orderId,
          status: h.status,
          placedAtEpochMs: h.placedAtEpochMs,
          lineCount: agg.lineCount,
          itemQuantity: agg.itemQuantity,
          lineSubtotalVnd: agg.lineSubtotalVnd,
        });
      });

      const last = pageHeaders[pageHeaders.length - 1];
      const nextCursor = hasMore
        ? Object.freeze({
            placedAtEpochMs: last.placedAtEpochMs,
            orderId: last.orderId,
          })
        : null;

      return Object.freeze({
        items: Object.freeze(items),
        nextCursor,
      });
    });
  }
}
~~~

Sự khác biệt cốt lõi:

- **Không có** `for (const order) await db.selectLines(order.id)`.
- Chỉ gọi `selectLineAggregates` **một lần** cho tất cả ID đã chọn.
- `Map` ghép theo `orderId`, không giả định database trả aggregate đúng thứ tự header.
- Mapper ném lỗi khi aggregate thiếu/trùng/lạ, không lấy `0` làm fallback im lặng nếu hợp đồng đòi ít nhất một dòng.
- Mọi output là object dữ liệu mới, không giữ query builder, ORM relation, transaction hoặc row reference.
- `nextCursor` trỏ đến **header cuối cùng đã hiển thị** khi có thêm một dòng `pageSize+1`, không trỏ tới dòng lookahead.

### 8.4. Giới hạn của mã minh họa

Implementation thực tế cần xử lý thêm các khả năng từ driver: transaction snapshot unavailable, lỗi mạng, query timeout, SQL injection prevention, mapping row `Date` hoặc `bigint`, collation ID và query result bất thường. Nếu adapter dùng ORM, `withRepeatableRead` sẽ được nối với transaction API của ORM; **use case vẫn chỉ biết `OrderOverviewReader`**.

Không tự chuyển mọi exception trong `withRepeatableRead` thành `INVALID_INPUT`. Có thể dùng các lỗi trung lập công nghệ như `ReadStoreUnavailable`, `CorruptOrderProjection` hoặc `UnexpectedReadFailure` được adapter phân loại; outer error handler ghi nhận và trả lỗi an toàn, không lộ raw SQL exception. Khi thao tác chỉ đọc, nếu retry lỗi tạm thời thì vẫn cần giới hạn thời gian và số lần thử.

## 9. Một truy vấn cũng có thể đúng: CTE trang gốc rồi aggregate

Hai-query strategy không phải lựa chọn duy nhất. Một SQL duy nhất có thể vừa phân trang root vừa aggregate:

~~~sql
WITH page AS (
    SELECT o.id, o.status, o.placed_at_epoch_ms
    FROM orders AS o
    WHERE o.tenant_id = :tenantId
      AND o.customer_id = :customerId
      AND o.status IN ('PLACED', 'PACKED', 'SHIPPED')
      -- Phần keyset predicate giống Query A.
    ORDER BY o.placed_at_epoch_ms DESC, o.id DESC
    LIMIT :pageSizePlusOne
)
SELECT
    p.id AS order_id,
    p.status,
    p.placed_at_epoch_ms,
    COUNT(li.order_id)::text AS line_count_text,
    COALESCE(SUM(li.quantity::numeric), 0)::text
        AS item_quantity_text,
    COALESCE(
        SUM(li.quantity::numeric * li.unit_price_vnd::numeric),
        0
    )::text AS line_subtotal_vnd_text
FROM page AS p
LEFT JOIN order_lines AS li ON li.order_id = p.id
GROUP BY p.id, p.status, p.placed_at_epoch_ms
ORDER BY p.placed_at_epoch_ms DESC, p.id DESC;
~~~

Vì CTE chọn **root trước**, `LIMIT` không cắt các dòng của một đơn giữa chừng. `LEFT JOIN` cho phép nhìn thấy đơn thiếu line (với `lineCount = 0`), để mapper/domain contract phát hiện lỗi dữ liệu theo giả định. Với schema đa tenant có ID không globally unique, cần thêm điều kiện `li.tenant_id` phù hợp và index hỗ trợ. Query này chỉ là **cấu trúc minh họa**: phần keyset phải được triển khai đầy đủ, cursor và scope được bind an toàn.

### 9.1. Điều kiện để một-query approach hợp lý

- Query planner dùng index tốt cho bộ lọc `tenant/customer` và thứ tự.
- Dataset/hình dạng join không làm tăng kết quả quá lớn.
- Aggregation chỉ có **một collection** cần gộp, không gây nhân bản bởi nhiều quan hệ một-nhiều.
- Hạn chế đọc cả tập dữ liệu trước khi phân trang root.
- Kiểm thử trả đúng số đơn, đúng tổng và đúng thứ tự khi nhiều đơn có chung timestamp.

Lợi thế lớn là **một snapshot ngay trong một statement** và ít round trip hơn. Đổi lại câu SQL có thể phức tạp hơn, còn ORM không phải lúc nào cũng biểu diễn chính xác hoặc hiệu quả dạng CTE/aggregate này. Chọn dựa trên kết quả đo và khả năng duy trì, không theo khẩu hiệu “SQL càng ít càng tốt”.

## 10. Bẫy JOIN nhiều quan hệ một-nhiều: nhân bản tổng

Giả sử một đơn có:

- 3 dòng hàng (`order_lines`);
- 4 lần cập nhật tracking (`shipment_events`).

Nếu `JOIN` cả hai collection vào bảng đơn:

~~~sql
SELECT
    o.id,
    COUNT(li.id) AS line_count,
    SUM(li.quantity * li.unit_price_vnd) AS subtotal
FROM orders AS o
JOIN order_lines AS li ON li.order_id = o.id
JOIN shipment_events AS se ON se.order_id = o.id
WHERE o.id = :orderId
GROUP BY o.id;
~~~

Kết quả có thể có **3 × 4 = 12 dòng**, khiến `COUNT(li.id)` thành 12 và subtotal của mỗi line bị cộng bốn lần. Một lỗi thường gặp là thêm `COUNT(DISTINCT li.id)` và tưởng đã sửa hoàn toàn: `SUM(quantity * price)` vẫn bị nhân bản. `SUM(DISTINCT amount)` cũng không an toàn nếu hai line khác nhau có cùng số tiền, vì nó loại bớt giá trị hợp lệ.

### 10.1. Tách phép gộp trước khi JOIN

~~~sql
WITH line_totals AS (
  SELECT
      order_id,
      COUNT(*) AS line_count,
      SUM(quantity::numeric * unit_price_vnd::numeric) AS subtotal
  FROM order_lines
  GROUP BY order_id
),
event_totals AS (
  SELECT order_id, COUNT(*) AS event_count
  FROM shipment_events
  GROUP BY order_id
)
SELECT
    o.id,
    lt.line_count,
    lt.subtotal,
    COALESCE(et.event_count, 0) AS event_count
FROM orders AS o
LEFT JOIN line_totals AS lt ON lt.order_id = o.id
LEFT JOIN event_totals AS et ON et.order_id = o.id
WHERE o.id = :orderId;
~~~

Hai collection được gộp **riêng theo `order_id`** trước khi join nên không nhân `subtotal` theo số tracking events. Trong production, cần **lọc tập order ID trước** hoặc đẩy predicate vào CTE để không aggregate **toàn bộ bảng** chỉ vì xem một trang. Đây là skeleton để giải thích **đúng phép toán**, không phải query tối ưu hoàn chỉnh.

### 10.2. Khi cần danh sách con, không chỉ tổng

Một màn hình chi tiết đơn có thể cần 20 dòng hàng chứ không chỉ tổng. Có thể:

1. Query header của một đơn có quyền.
2. Query lines theo một ID.
3. Query tracking events theo ID nếu thật sự cần.

Với **một đơn**, ba query không phải N+1 theo số đơn. Với **50 đơn**, ba query cho từng đơn lại gây N+1; cần batch lines/tracking theo tập IDs, hoặc thiết kế endpoint khác. “Một query duy nhất” không phải thước đo chất lượng bằng **tính đúng, giới hạn dữ liệu và số I/O tăng theo N**.

## 11. Batching, eager loading và DataLoader: chọn theo nhu cầu

| Chiến lược | Phù hợp khi | Lợi ích | Rủi ro cần đo |
| --- | --- | --- | --- |
| **Batched SELECT IN** | N root, cần một tập thông tin liên quan. | Số round trip gần hằng số trong trang giới hạn. | IN quá lớn, memory, mapping và giới hạn parameter. |
| **JOIN + GROUP BY** | Summary một/nhiều bảng có thể tổng hợp đúng. | Ít round trip, DB làm aggregation. | Join explosion, sort/group nặng, phân trang sai. |
| **CTE page trước rồi JOIN** | Phân trang root và lấy aggregate đồng thời. | Một statement, snapshot nhất quán. | SQL phức tạp, execution plan không tối ưu nếu thiếu index. |
| **Eager load collection** | Thực sự cần toàn bộ entity/collection. | Tránh lazy query bất ngờ. | Over-fetching, cartesian product, object graph lớn. |
| **ORM split query** | ORM hỗ trợ nạp collection theo nhiều batch. | Có thể giảm row explosion. | Số query, snapshot consistency và semantics pagination. |
| **DataLoader/request batching** | Resolver GraphQL tải quan hệ theo nhiều field. | Gom nhiều request key thành batch, cache trong request. | Cache cross-user/tenant, batch scheduling, sai scope. |
| **Materialized read model** | Báo cáo/hệ thống đọc nhiều, ít thay đổi thời gian thực. | Query nhanh, ít join lúc đọc. | Staleness, đồng bộ event, version và đối soát. |

### 11.1. Eager loading không có nghĩa luôn tối ưu

Với ORM, thêm `include: { lines: true, payments: true, shipmentEvents: true }` có thể loại bỏ lazy N+1 nhưng tạo:

- Dữ liệu nhân bản do join nhiều collection.
- Hàng ngàn object trong memory chỉ để hiển thị vài con số.
- Query planner khó tối ưu, lock/memory usage tăng.
- Tập root sai khi pagination áp dụng trên join.

Nếu ORM dùng **split query**, nó có thể tự chạy nhiều query batched thay vì một join; cần đo số query, kiểm tra điều kiện phân trang và độ nhất quán. Không đánh giá chỉ bằng chữ `include` hay `select` trong code.

### 11.2. DataLoader phải có scope theo request/tenant

Một batch loader theo `orderId` có thể hữu ích trong GraphQL. Nhưng **cache DataLoader singleton** dùng chung nhiều khách và chỉ key theo orderId có thể phân phối dữ liệu tenant khác hoặc dữ liệu đã hết quyền. Cần tạo loader **theo request/operation** hoặc thiết kế key, authorization và invalidation chặt chẽ.

Với màn hình tóm tắt trong bài, `OrderOverviewReader.readPage` có hợp đồng chuyên biệt rõ ràng thường đơn giản hơn việc đưa DataLoader hoặc ORM relation vào application.

### 11.3. Không thay một N+1 bằng một truy vấn khổng lồ

Một câu `WHERE id IN (:allIds)` với vài triệu ID có thể vượt giới hạn bind parameter, tiêu tốn memory, gây query plan xấu hoặc timeout. **Kích thước trang 50** trong ví dụ là giới hạn có chủ đích, không chỉ là lựa chọn UI.

Nếu tác vụ thật cần xử lý hàng triệu bản ghi, đó có thể là một **batch/export use case** khác với streaming/chunking, watermark, deadline, checkpoint và hợp đồng riêng; không dùng endpoint danh sách để kéo toàn bộ database.

## 12. Keyset pagination, cursor và thay đổi dữ liệu đồng thời

### 12.1. Keyset so với offset

`OFFSET n LIMIT k` thường dễ implement nhưng có hai vấn đề:

1. Khi offset lớn, database có thể phải xử lý nhiều hàng trước khi lấy trang.
2. Nếu có đơn mới chèn vào đầu danh sách giữa hai lần gọi, offset có thể khiến **lặp hoặc bỏ sót** bản ghi ở ranh giới trang.

Keyset dùng khóa sắp xếp của dòng cuối trang trước:

~~~sql
-- Sort DESC theo (placed_at_epoch_ms, id).
WHERE o.tenant_id = :tenantId
  AND o.customer_id = :customerId
  AND (
      o.placed_at_epoch_ms < :afterPlacedAtMs
      OR (
          o.placed_at_epoch_ms = :afterPlacedAtMs
          AND o.id < :afterOrderId
      )
  )
ORDER BY o.placed_at_epoch_ms DESC, o.id DESC
LIMIT :pageSizePlusOne;
~~~

Không đổi operator `<` thành `>` nếu giữ thứ tự DESC. Dữ liệu ở timestamp và ID phải có representation/ordering nhất quán qua các lần gọi.

### 12.2. Cursor là vị trí, không phải chứng thực quyền

Một cursor encode từ `{ placedAtEpochMs, orderId }` có thể bị người dùng sửa. **Chỉ cần cursor bị giả mạo không được dẫn tới quyền đọc khác**: query vẫn luôn lọc tenant/customer lấy từ actor đã xác thực, và adapter vẫn validate shape.

Nếu API cần chống thay đổi cursor, tránh lộ ID, hỗ trợ expiration hoặc gắn cursor vào bộ lọc/version query, có thể dùng token versioned **được ký HMAC** hoặc lưu server-side. Ký token không thay thế kiểm tra authorization. Hợp đồng cần quy định khi cursor không hợp lệ hoặc đã hết hạn: trả `INVALID_INPUT` hay một mã rõ khác.

### 12.3. Snapshot consistency trong một page khác consistency xuyên nhiều page

Giả sử Query A đọc header lúc `t1`; trước Query B, một dòng hàng bị sửa. Nếu chạy hai `SELECT` dưới isolation không bảo đảm cùng snapshot, output có thể trộn header cũ và aggregate mới.

Một **read-only REPEATABLE READ transaction** ở PostgreSQL có thể cho cả hai query nhìn cùng MVCC snapshot trong transaction (với một số lưu ý triển khai thực tế). Hợp đồng `withRepeatableRead` của adapter hướng tới bảo đảm ấy.

Tuy nhiên, trang 1 đọc ở request A và trang 2 đọc ở request B thường là **hai transaction khác nhau**, nên có thể nhìn hai snapshot khác nhau. Keyset giúp ổn định điều hướng theo khóa sắp xếp, **không bảo đảm snapshot bất biến cho toàn bộ phiên duyệt**. Báo cáo yêu cầu ảnh chụp dữ liệu nhất quán xuyên nhiều trang có thể cần snapshot token, as-of watermark, versioned view hoặc một cơ chế riêng.

### 12.4. Không giữ database transaction mở qua lời gọi mạng

Adapter có thể giữ transaction đọc ngắn để chạy hai SQL, nhưng không nên giữ transaction mở trong khi controller chờ gọi carrier SDK, render template từ mạng hoặc người dùng thao tác. Ranh giới transaction thuộc persistence/ứng dụng được thiết kế rõ và có giới hạn thời gian.

## 13. Index và execution plan: giảm query count chưa đủ

Một adapter chạy đúng hai truy vấn nhưng cả hai đều quét hàng triệu bản ghi vẫn có thể chậm. Mục tiêu tối ưu gồm:

- **Round trip**: số lần ứng dụng liên lạc với database.
- **Rows examined**: bao nhiêu row/index entry database phải đọc.
- **Bytes transferred**: có trả thừa các cột/collection không.
- **CPU/sort/aggregate**: có cần sắp xếp và nhóm trên tập dữ liệu lớn không.
- **Memory**: có tạo object graph/row explosion trong ORM không.
- **Latency tail**: p95/p99 của endpoint, không chỉ trung bình.
- **Consistency**: các trường trả về có cùng snapshot/ngữ nghĩa không.

### 13.1. Index cho truy vấn header

Với bộ lọc tenant/customer và thứ tự ổn định, một ứng viên index PostgreSQL:

~~~sql
CREATE INDEX idx_orders_customer_timeline
ON orders (
    tenant_id,
    customer_id,
    placed_at_epoch_ms DESC,
    id DESC
);
~~~

Index này có thể giúp database tìm hàng của một customer và đi theo thứ tự thời gian mà không sort toàn bộ tập, tùy phân phối dữ liệu và kế hoạch thực thi. Nếu chỉ liệt kê một nhóm status cố định, **partial index** cũng có thể hữu ích:

~~~sql
CREATE INDEX idx_orders_visible_timeline
ON orders (
    tenant_id,
    customer_id,
    placed_at_epoch_ms DESC,
    id DESC
)
WHERE status IN ('PLACED', 'PACKED', 'SHIPPED');
~~~

Không nên tạo cả hai index trong mọi hệ thống một cách máy móc. Index tăng chi phí ghi, disk usage và bảo trì; cần xem query workload, cardinality, tình trạng cập nhật và database planner. Dùng công cụ như `EXPLAIN (ANALYZE, BUFFERS)` trên môi trường an toàn để kiểm tra **actual plan**, không tự suy index chắc chắn được chọn.

### 13.2. Index cho truy vấn aggregate lines

~~~sql
CREATE INDEX idx_order_lines_tenant_order
ON order_lines (tenant_id, order_id);
~~~

Query B lọc theo một tập order ID và tenant. Index phù hợp giúp lấy các dòng thuộc đúng tập đó. Có thể cân nhắc index covering với `INCLUDE (quantity, unit_price_vnd)` trên PostgreSQL nếu workload đọc nhiều và chi phí index chấp nhận được; không mặc định index-only scan luôn xảy ra vì visibility map và điều kiện thực tế vẫn ảnh hưởng.

### 13.3. Dùng số liệu có ngữ cảnh

Khi điều tra:

~~~text
Endpoint: GET /orders (pageSize=50)
queryCount: 2
headerRowsReturned: 51
aggregateRowsReturned: 50
linesExamined: số đo từ DB, không tự suy từ row trả về
bytesTransferred: số đo
p95Latency: số đo
planIndex: quan sát EXPLAIN, không phỏng đoán
~~~

Không gắn các con số latency giả định vào quyết định. Test số truy vấn chứng minh **không phát sinh 1 query cho mỗi order** trong đường code được test; performance test và production tracing mới giúp đánh giá tải, index và latency.

## 14. HTTP input adapter: cursor ở biên, không mang ORM handle vào application

Trong ví dụ, client có thể gửi:

~~~text
GET /orders?pageSize=20&cursor=<opaque-token>
~~~

Input adapter:

1. Lấy `tenantId` và `customerId` từ actor đã xác thực.
2. Parse page size, giới hạn cấu trúc và độ dài token.
3. Giải mã cursor thành `OrderListCursor` thuộc application (hoặc báo input lỗi).
4. Gọi `ListCustomerOrdersInputBoundary.execute()`.
5. Encode `nextCursor` và serialize kết quả DTO; không trả `PrismaCursor` hoặc SQL row.

### 14.1. Ví dụ mapper cursor ở vòng ngoài

~~~ts
// infrastructure/http/order-cursor-codec.ts (Node.js)
import { Buffer } from "node:buffer";
import type {
  OrderListCursor,
} from "../../application/order-overview-contract";

export class InvalidPageCursor extends Error {}

export function encodeCursor(cursor: OrderListCursor): string {
  return Buffer.from(JSON.stringify({
    v: 1,
    t: cursor.placedAtEpochMs,
    id: cursor.orderId,
  }), "utf8").toString("base64url");
}

export function decodeCursor(value: unknown): OrderListCursor | null {
  if (value === undefined) return null;
  if (typeof value !== "string" ||
      value.length < 1 || value.length > 512 ||
      !/^[A-Za-z0-9_-]+$/.test(value)) {
    throw new InvalidPageCursor();
  }

  let parsed: unknown;
  try {
    parsed = JSON.parse(
      Buffer.from(value, "base64url").toString("utf8"),
    );
  } catch {
    throw new InvalidPageCursor();
  }

  if (!parsed || typeof parsed !== "object" ||
      Array.isArray(parsed)) throw new InvalidPageCursor();
  const c = parsed as Record<string, unknown>;
  if (c.v !== 1 ||
      typeof c.t !== "number" ||
      !Number.isSafeInteger(c.t) ||
      c.t < 0 || c.t > 8_640_000_000_000_000 ||
      typeof c.id !== "string" ||
      !c.id.trim() || c.id.length > 160) {
    throw new InvalidPageCursor();
  }
  return { placedAtEpochMs: c.t, orderId: c.id };
}
~~~

**Lưu ý bảo mật:** `base64url` chỉ là **encoding**, không phải mã hóa bí mật hay chữ ký. Client có thể giải mã/sửa cursor. Ví dụ chấp nhận điều đó vì `tenant/customer` vẫn được ràng buộc bởi actor trong mỗi query; cursor chỉ là vị trí. Nếu cần chống chỉnh sửa hoặc chống phát lại qua bộ lọc, dùng token versioned được ký và kiểm tra scope/expiry theo yêu cầu sản phẩm.

### 14.2. Controller nhận use case, không nhận ORM

~~~ts
// infrastructure/http/list-orders-route.ts (minh họa)
import type {
  ListCustomerOrdersInputBoundary,
} from "../../application/order-overview-contract";
import {
  InvalidPageCursor, decodeCursor, encodeCursor,
} from "./order-cursor-codec";

function parsePageSize(value: unknown): number {
  if (value === undefined) return 20;
  if (typeof value !== "string" ||
      !/^[1-9][0-9]?$/.test(value)) {
    throw new TypeError("pageSize không hợp lệ");
  }
  const size = Number(value);
  if (size < 1 || size > 50) {
    throw new TypeError("pageSize ngoài giới hạn");
  }
  return size;
}

export function registerOrderListRoute(
  router: Router,
  useCase: ListCustomerOrdersInputBoundary,
): void {
  router.get(
    "/orders",
    requireVerifiedCustomer,
    async (req, res, next) => {
      try {
        let pageSize: number;
        let cursor;
        try {
          pageSize = parsePageSize(req.query.pageSize);
          cursor = decodeCursor(req.query.cursor);
        } catch (error) {
          if (error instanceof TypeError ||
              error instanceof InvalidPageCursor) {
            res.status(400).json({ code: "INVALID_INPUT" });
            return;
          }
          throw error;
        }

        const result = await useCase.execute({
          actor: {
            tenantId: req.auth.tenantId,
            customerId: req.auth.customerId,
          },
          pageSize,
          cursor,
        });

        if (!result.ok) {
          res.status(400).json({ code: result.code });
          return;
        }

        res.setHeader("Cache-Control", "private, no-store");
        res.status(200).json({
          items: result.page.items,
          nextCursor: result.page.nextCursor === null
            ? null : encodeCursor(result.page.nextCursor),
        });
      } catch (error) {
        next(error);
      }
    },
  );
}
~~~

`Router`, `requireVerifiedCustomer` và `req.auth` là các thành phần minh họa của HTTP framework. Cần bảo đảm cả **phản hồi lỗi** trên endpoint nhạy cảm cũng tuân thủ chính sách cache/logging phù hợp; ví dụ đặt header cache ở middleware trước khi rẽ nhánh.

### 14.3. Vì sao không trả nguyên `OrderOverviewPage` vào tất cả kênh?

Một HTTP API có thể trả `lineSubtotalVnd` dưới dạng chuỗi số nguyên và cursor opaque; CLI có thể hiển thị tiền đã format, batch export có thể ghi CSV. Application output cung cấp **fact đã chuẩn hóa**. Presenter/HTTP adapter chọn representation theo kênh. Nếu UI muốn format VND, đừng thêm dấu phân cách/`₫` vào SQL mapper để tránh làm một projection phục vụ nhiều kênh mất tính trung lập.

## 15. Kiểm thử query-count và bảo đảm mapping

Một unit test `ListCustomerOrders` dùng fake port chỉ chứng minh interactor **gọi đúng capability**. Muốn chứng minh đã tránh N+1, cần test adapter bằng fake transaction **đếm query thực thi** và kiểm tra shape dữ liệu.

### 15.1. Fake database trả 30 đơn

~~~ts
// infrastructure/sql/sql-order-overview-reader.test.ts
import { strict as assert } from "node:assert";
import { SqlOrderOverviewReader } from "./sql-order-overview-reader";
import type {
  OrderOverviewDatabase, SqlReadTransaction,
} from "./order-overview-db";

function makeFakeDb(orderCount: number) {
  let headerQueries = 0;
  let aggregateQueries = 0;

  const tx: SqlReadTransaction = {
    async selectPagedOrderHeaders(args) {
      headerQueries++;
      return Array.from(
        { length: Math.min(args.limit, orderCount) },
        (_, i) => ({
          order_id: "ORD-" + String(i + 1),
          status: "PLACED",
          placed_at_epoch_ms: 2_000_000 - i,
        }),
      );
    },
    async selectLineAggregates(args) {
      aggregateQueries++;
      return args.orderIds.map((id) => ({
        order_id: id,
        line_count_text: "2",
        item_quantity_text: "3",
        line_subtotal_vnd_text: "9007199254740993",
      }));
    },
  };

  const db: OrderOverviewDatabase = {
    async withRepeatableRead<T>(
      task: (t: SqlReadTransaction) => Promise<T>,
    ): Promise<T> {
      return task(tx);
    },
  };

  return {
    db,
    counters: () => ({ headerQueries, aggregateQueries }),
  };
}

for (const count of [1, 10, 30, 50]) {
  const fake = makeFakeDb(count);
  const reader = new SqlOrderOverviewReader(fake.db);
  const page = await reader.readPage({
    tenantId: "T-1",
    customerId: "C-1",
    pageSize: 50,
    after: null,
  });
  assert.equal(page.items.length, count);
  assert.deepEqual(fake.counters(), {
    headerQueries: 1, aggregateQueries: 1,
  });
  assert.equal(page.items[0].lineSubtotalVnd, "9007199254740993");
}

const empty = makeFakeDb(0);
const emptyPage = await new SqlOrderOverviewReader(empty.db).readPage({
  tenantId: "T-1",
  customerId: "C-1",
  pageSize: 50,
  after: null,
});
assert.equal(emptyPage.items.length, 0);
assert.deepEqual(empty.counters(), {
  headerQueries: 1, aggregateQueries: 0,
});
~~~

Test trên cho thấy `SqlOrderOverviewReader` gọi đúng **một header query và một aggregate query** cho số lượng root từ 1 đến 50 với fake DB. Nó không thể chứng minh query thực do ORM sinh ra không chứa N+1 ngầm. Cần **integration test với SQL driver/ORM thực** và query logging/counter để kiểm tra round trip thật.

### 15.2. Test phân trang có dòng lookahead

~~~ts
import { strict as assert } from "node:assert";

const fake = makeFakeDb(51);
const reader = new SqlOrderOverviewReader(fake.db);
const page = await reader.readPage({
  tenantId: "T-1",
  customerId: "C-1",
  pageSize: 50,
  after: null,
});

assert.equal(page.items.length, 50);
assert.equal(page.items[0].orderId, "ORD-1");
assert.equal(page.items[49].orderId, "ORD-50");
assert.deepEqual(page.nextCursor, {
  placedAtEpochMs: 2_000_000 - 49,
  orderId: "ORD-50",
});
assert.deepEqual(fake.counters(), {
  headerQueries: 1, aggregateQueries: 1,
});
~~~

Đoạn này sử dụng helper `makeFakeDb` ở mục 15.1. Nó xác nhận **dòng thứ 51 không xuất hiện trong items**, cursor dựa trên dòng thứ 50 và aggregate query chỉ nhận ID được hiển thị. Để test trang 2, fake phải mô phỏng **điều kiện keyset theo cursor**, không chỉ trả 50 ID đầu như fake đơn giản này.

### 15.3. Test mapping không lộ row, không tin thứ tự aggregate

Một fake có thể cố tình trả aggregate theo thứ tự ngược:

~~~ts
// Gợi ý test: giả sử header là [A, B, C],
// aggregate trả [C, A, B].
const headerIds = ["A", "B", "C"];
const aggregateIds = ["C", "A", "B"];

// Kỳ vọng page.items vẫn giữ A, B, C theo thứ tự header.
// Với từng ID, số lượng/thành tiền phải khớp đúng ID đó.
// Không được ghép bằng array index của hai query.
~~~

Các trường hợp cần kiểm tra thêm:

| Raw dữ liệu adapter nhận | Kết quả mong đợi |
| --- | --- |
| Header hợp lệ, aggregate trả đảo thứ tự. | Ghép đúng ID, giữ thứ tự header. |
| Header có hai dòng cùng `order_id`. | `CorruptOrderProjection`. |
| Aggregate thiếu một ID khi mọi đơn phải có lines. | `CorruptOrderProjection`. |
| Aggregate trả ID ngoài trang. | `CorruptOrderProjection`. |
| `line_count_text = "3.5"`. | Từ chối dữ liệu không nguyên. |
| `item_quantity_text = "-1"`. | Từ chối quantity âm. |
| `line_subtotal_vnd_text = "1e6"`. | Từ chối định dạng không đúng hợp đồng. |
| `line_subtotal_vnd_text = "9007199254740993"`. | Giữ **nguyên** chuỗi, không mất chữ số. |
| `placed_at_epoch_ms` là chuỗi khi hợp đồng đòi number. | Lỗi mapping hoặc parse theo driver contract rõ ràng. |
| Header status không được hỗ trợ. | Lỗi mapping, không tùy tiện map về PLACED. |
| Trang rỗng. | Items rỗng, cursor null, không chạy Query B. |

**Không dùng `JSON.parse(JSON.stringify(ormModel))` để “xóa proxy”**: cách này có thể làm mất `bigint`, phá kiểu `Date` và vô tình chọn quá nhiều trường. Mapper nên đọc các scalar cần thiết và tạo object có cấu trúc đã kiểm tra.

### 15.4. Test use case độc lập với SQL

~~~ts
// application/list-customer-orders.test.ts
import { strict as assert } from "node:assert";
import { ListCustomerOrders } from "./list-customer-orders";
import type {
  OrderOverviewReader, OrderOverviewQuery,
} from "./order-overview-contract";

const received: OrderOverviewQuery[] = [];
const reader: OrderOverviewReader = {
  async readPage(query) {
    received.push(query);
    return Object.freeze({ items: Object.freeze([]), nextCursor: null });
  },
};
const useCase = new ListCustomerOrders(reader);

const ok = await useCase.execute({
  actor: { tenantId: "T-1", customerId: "C-1" },
  pageSize: 20,
  cursor: null,
});
assert.equal(ok.ok, true);
assert.equal(received.length, 1);
assert.deepEqual(received[0], {
  tenantId: "T-1",
  customerId: "C-1",
  pageSize: 20,
  after: null,
});

const invalid = await useCase.execute({
  actor: { tenantId: "T-1", customerId: "C-1" },
  pageSize: 999,
  cursor: null,
});
assert.deepEqual(invalid, {
  ok: false, code: "INVALID_INPUT",
});
assert.equal(received.length, 1); // Không gọi DB khi size sai.
~~~

Unit test này không import bất kỳ driver, query builder hoặc repository SQL concrete nào. Đây là **bằng chứng của dependency boundary**, không phải performance test.

## 16. Integration test: query plan, snapshot và phân tách tenant

Sau adapter fake test, một suite tích hợp dùng database thật cần xác nhận:

1. **Kích thước trang:** 0, 1, 20, 50, 51 đơn; số items và next cursor đúng.
2. **Đồng hạng thời gian:** nhiều đơn có cùng `placedAtEpochMs` vẫn được phân trang không trùng/thiếu theo `id DESC`.
3. **Kết quả aggregate:** 1 đơn có nhiều lines, nhiều đơn có các giá/quantity khác nhau, không nhân bản tổng.
4. **Hai tenant:** actor T1/C1 không đọc được order T2/C1 hoặc T1/C2; cả Query A và Query B đều lọc đúng scope.
5. **Dữ liệu thay đổi:** sửa lines giữa Query A và Query B; snapshot bảo đảm kết quả nhất quán trong một lần gọi (nếu contract yêu cầu).
6. **Số round trip:** dùng query instrumentation của driver/ORM; xác minh query count không tăng theo `N` trong giới hạn trang.
7. **Execution plan:** quan sát index scan/bitmap/seq scan/sort tùy dữ liệu; không suy ra index sẽ được dùng từ tên index.
8. **Độ chính xác:** subtotal lớn hơn `Number.MAX_SAFE_INTEGER` không thay đổi chữ số.
9. **Lỗi mapping:** row status lạ, giá trị tiền/quantity sai, transaction lỗi được phân loại và không biến thành trang trống.
10. **Pagination qua thay đổi concurrent:** kiểm tra hành vi có chủ đích, ghi rõ hạn chế xuyên request.

### 16.1. Xác minh không có N+1 ẩn sau ORM relation

Một SQL adapter có thể viết:

~~~ts
const orders = await orm.order.findMany({ /* ... */ });
return Promise.all(
  orders.map(async (order) => ({
    id: order.id,
    lines: await orm.orderLine.findMany({
      where: { orderId: order.id },
    }),
  })),
);
~~~

`Promise.all` có thể chạy truy vấn **đồng thời**, nhưng vẫn có **N truy vấn bổ sung**. N+1 nói về **số round trip và cách scale theo N**, không chỉ thời gian thực thi tuần tự. Nó còn gây áp lực connection pool và tăng tải DB.

Query logging phải kiểm đếm cả câu SQL do ORM tự sinh khi đọc relation/serialize entity. Việc viết `await Promise.all(...)` hoặc giảm số `await` trong code không tự sửa N+1.

### 16.2. Test page consistency không đồng nghĩa test khóa ghi

Một read-only snapshot giúp tránh ghép dữ liệu ở hai thời điểm khác nhau, nhưng không phải cơ chế ngăn người khác sửa đơn. Use case đọc không cần giữ lock trong suốt quá trình người dùng xem màn hình. Các lệnh **ghi** sau đó vẫn cần kiểm tra trạng thái/version và invariant ở application/domain.

### 16.3. Kiểm soát dữ liệu đo lường

Query logs và distributed traces có thể chứa ID đơn, customer ID, SQL parameter, giá tiền hoặc dữ liệu cá nhân. Khi thêm observability cho N+1:

- Ưu tiên **số query, thời gian, loại operation và correlation ID**.
- Redact hoặc hash identifier theo chính sách.
- Không ghi raw customer address, payment token hoặc toàn bộ output DTO.
- Chỉ bật query parameter logging chi tiết trong môi trường thử nghiệm có kiểm soát khi thật sự cần.

## 17. Các anti-pattern phổ biến

| Dấu hiệu | Vấn đề | Cách sửa |
| --- | --- | --- |
| Use case import `PrismaClient` hoặc ORM model. | Vi phạm Dependency Rule, khó đổi ORM. | Port thuộc application; SQL adapter map row/projection. |
| Port trả `IQueryable<Order>`/query builder. | Caller vòng trong quyết định SQL và vòng đời I/O. | Trả `OrderOverviewPage` đã materialize. |
| Loop `findLines(order.id)` trong adapter cho trang N đơn. | 1+N truy vấn. | Batch theo IDs hoặc query aggregate đúng. |
| `Promise.all(orders.map(fetchLines))`. | N query chạy song song, chưa hết N+1. | Một batch query. |
| Eager load mọi collection. | Row explosion, object graph lớn. | Projection hẹp đúng nhu cầu. |
| Join lines và events rồi SUM tiền. | Nhân bản subtotal do cartesian multiplication. | Aggregate từng collection riêng trước join. |
| `LIMIT 50` sau JOIN order-lines. | 50 result rows, không phải 50 orders. | Page root trước. |
| `SELECT *` rồi spread row vào DTO. | Over-fetch, lộ field và coupling schema. | Select/allowlist, parse scalar tường minh. |
| Để frontend tự tổng tiền cuối cùng từ line subtotal. | Có thể bỏ sót thuế, giảm giá, phí. | Domain pricing policy/authoritative total. |
| `Number(totalVnd)` để format. | Mất precision với số lớn. | BigInt/decimal rồi format ở presenter. |
| Load rồi lọc tenant trong use case. | Lộ dữ liệu ngoài quyền và sai phân trang. | Lọc tenant/customer ngay trong SQL adapter. |
| Cursor chỉ `placedAt`, không có ID tie-breaker. | Trùng/thiếu ở timestamp bằng nhau. | Total ordering có khóa phụ ổn định. |
| Cache DataLoader singleton theo `orderId`. | Rò dữ liệu qua tenant/actor. | Request-scoped loader hoặc cache có isolation. |
| Hai query không cùng snapshot nhưng cần consistency. | Header và subtotal có thể lệch. | Read snapshot/one-statement query. |
| Chỉ assert thời gian < 100 ms trong test. | Máy CI biến động; không phát hiện cấu trúc N+1. | Query-count + correctness, benchmark riêng. |
| Đổi N+1 sang một `IN` với hàng triệu IDs. | Memory/bind/plan problems. | Giới hạn trang, chunk/stream khi batch. |

### 17.1. Tránh chuyển query problem thành domain coupling

Đây là thiết kế kém:

~~~ts
// Application quyết định persistence shape.
async function execute(query: Prisma.OrderWhereInput) {
  return this.prisma.order.findMany({
    where: query,
    include: { lines: { include: { product: true } } },
  });
}
~~~

Nó vi phạm nguyên tắc **hướng phụ thuộc vào trong** và biến query plan thành API của use case. Nếu tối ưu bằng `include` làm code chạy nhanh hơn hiện tại, lợi ích performance ngắn hạn không bù đắp được việc domain/application bị khóa vào ORM. Có thể áp dụng cùng `select/include` **bên trong adapter** mà không xuất type ra port.

### 17.2. Query tối ưu nhưng dữ liệu sai vẫn là thất bại

Một query chạy một lần nhưng subtotal nhân 4 vì join tracking events không được xem là “tối ưu thành công”. **Correctness là tiền đề**, sau đó mới tối ưu I/O và latency. Với số tiền, lỗi tổng cộng còn nghiêm trọng hơn thời gian tải chậm.

## 18. Quy trình refactor từ N+1 sang projection có hợp đồng

Giả sử hệ thống hiện có controller đọc `OrderEntity[]`, rồi view truy cập `order.lines` và `line.product`. Một lộ trình có kiểm soát:

1. **Ghi rõ màn hình cần gì:** ID, status, thời gian, lineCount, itemQuantity, lineSubtotal, page size/cursor.
2. **Định nghĩa semantics tiền:** subtotal hay total payable; dùng giá snapshot hoặc giá hiện tại; rounding/tax thuộc policy nào.
3. **Đo hiện trạng:** query count theo N=1/10/30/50, số rows, endpoint p95 và dữ liệu scale; không chỉ đo với 2 đơn demo.
4. **Vẽ dependency:** application/domain có import ORM/SQL? View có truy cập lazy relation không?
5. **Định nghĩa `OrderOverview` ở application:** output DTO/port độc lập ORM, unit và representation rõ.
6. **Thiết kế input boundary:** actor đã xác thực, pageSize giới hạn, cursor ổn định, không nhận SQL expression.
7. **Chọn query strategy:** CTE one-query hoặc header + batched aggregate; đảm bảo root pagination đúng.
8. **Đưa SQL/ORM mapping vào adapter:** parser status, epoch, count và tiền; không trả row/proxy.
9. **Đặt filter tenant/customer tại query:** không đợi use case lọc sau khi nhận dữ liệu.
10. **Xem consistency:** một SQL statement hoặc read snapshot cho nhiều query nếu kết quả cần nhất quán.
11. **Tạo index có cân nhắc:** phân tích query plan trước/sau trên dữ liệu đủ lớn, tính chi phí ghi.
12. **Viết test correctness:** nhiều lines, timestamp bằng nhau, thiếu aggregate, overflow, status sai và page cursor.
13. **Viết query-count test:** xác minh số query không tăng theo số root của một trang.
14. **Chạy integration test với ORM/driver thật:** quan sát lazy loading, statement count và transaction isolation.
15. **Chuyển controller/view sang output DTO:** không gọi lại repository trong presenter, không format tiền trong SQL.
16. **Xóa đường cũ và theo dõi production:** đảm bảo không còn eager/lazy path song song, quan sát regression.

### 18.1. Không trộn refactor performance với thay đổi chính sách

Nếu trước đây hệ thống hiển thị **tổng thanh toán đã trừ giảm giá**, việc đổi thành **tổng line snapshot chưa trừ** dù nhanh hơn là **thay đổi nghiệp vụ sai**. Trước khi sửa truy vấn, phải xác định con số hiển thị đang được hiểu như thế nào và giữ test làm đặc tả.

Khi cần tính tổng có giảm giá, thuế hoặc đổi giá, hãy chọn đúng nguồn authoritative hoặc read model do quy trình nghiệp vụ cập nhật, không cố nhét logic pricing phức tạp vào `SUM(quantity * unitPrice)` rồi gọi nó là domain policy.

### 18.2. Ghi nhận một quyết định thiết kế

Một ADR ngắn có thể nêu:

~~~text
Decision: ListCustomerOrders sử dụng OrderOverviewReader.
Read shape: 6 scalar fields, không trả lines hoặc ORM entity.
Query: page headers + batch aggregate, cùng read snapshot.
Page limit: 50, order by placed_at_ms DESC, id DESC.
Authorization: scope theo tenantId/customerId đã xác thực.
Money: VND nguyên ở dạng chuỗi; không dùng number cho subtotal.
Observability: query count và plan được kiểm tra trong integration tests.
Tradeoff: hai round trip thay vì một SQL CTE phức tạp hơn.
Revisit when: workload thực tế hoặc yêu cầu snapshot toàn bộ thay đổi.
~~~

ADR giúp đội ngũ hiểu **vì sao** chọn chiến lược thay vì vô tình thêm `include: true` và tạo lại N+1 ở lần sửa tiếp theo.

## 19. Bài tập thực hành

### Bài tập A — Đếm N+1 qua số truy vấn

Một màn hình lấy 40 đơn bằng một query, sau đó với mỗi đơn gọi một query lấy lines và một query lấy tracking.

**Yêu cầu:** tính số query tối đa của cách viết tuần tự và đề xuất cách giảm theo số lượng root.

**Gợi ý:** `1 + 40 + 40 = 81` query (nếu mỗi lệnh phát sinh đúng một query). Một hướng là query headers, query lines theo `orderIds IN (...)` và query tracking events theo tập IDs — khoảng 3 query cho trang không rỗng, trước khi tính đến các query khác. Không cần đẩy ORM vào use case.

### Bài tập B — JOIN và phân trang sai

Một developer viết:

~~~sql
SELECT o.id, li.quantity
FROM orders o
JOIN order_lines li ON li.order_id = o.id
ORDER BY o.placed_at_epoch_ms DESC
LIMIT 20;
~~~

**Yêu cầu:** giải thích vì sao đây không phải “20 đơn gần nhất” và viết lại thành kế hoạch truy vấn đúng.

**Gợi ý:** `LIMIT` áp lên các dòng sau JOIN nên một đơn nhiều dòng chiếm nhiều slot. Chọn 20 **header IDs trước** bằng CTE/query A, sau đó join/aggregate hoặc load lines theo tập IDs.

### Bài tập C — Hai collection làm sai subtotal

Một đơn có 3 lines: 10.000, 20.000, 30.000 VND và 4 shipment events. Truy vấn join cả lines lẫn events rồi `SUM(line.price)`.

**Yêu cầu:** subtotal sai thành bao nhiêu, vì sao `SUM(DISTINCT ...)` không phải giải pháp tổng quát?

**Gợi ý:** 60.000 bị nhân 4 thành 240.000 VND. `SUM(DISTINCT price)` loại những khoản tiền bằng nhau của các dòng khác nhau; không biểu diễn tổng đúng. Aggregate từng collection riêng trước khi join.

### Bài tập D — Ranh giới port và ORM

Application dùng:

~~~ts
interface OrderReader {
  list(args: Prisma.OrderFindManyArgs): Promise<Prisma.Order[]>;
}
~~~

**Yêu cầu:** thay bằng một output port đúng ý nghĩa của use case, và chỉ rõ nơi đặt `select`/`include`.

**Gợi ý:** Dùng `OrderOverviewReader.readPage(OrderOverviewQuery): Promise<OrderOverviewPage>` thuộc application. `PrismaClient`, `select`, `orderBy`, batching và row mapping ở persistence adapter.

### Bài tập E — Dùng projection cho thao tác ghi

Một use case `CancelOrder` lấy `OrderOverview` gồm ID, status và subtotal rồi trực tiếp `UPDATE orders SET status='CANCELLED'`.

**Yêu cầu:** vì sao read projection không đủ để quyết định hủy?

**Gợi ý:** Hủy có thể phụ thuộc thanh toán, giao hàng, hoàn tiền, quyền và version. Cần domain invariant/use case với dữ liệu authoritative và cập nhật có điều kiện. Projection đọc nhanh không tự bảo đảm nhất quán cho command.

### Bài tập F — Tiền lớn và độ chính xác

SQL aggregate trả `line_subtotal_vnd_text = "9007199254740993"`. Developer muốn dùng `Number(value)` để gắn ký hiệu đồng.

**Yêu cầu:** mô tả lỗi có thể xảy ra và thiết kế chuẩn.

**Gợi ý:** Giá trị vượt `Number.MAX_SAFE_INTEGER` có thể bị làm tròn. Adapter giữ chuỗi số nguyên đã kiểm tra, application DTO công bố đơn vị VND; presenter chuyển sang `BigInt`/decimal phù hợp để định dạng mà không mất chữ số.

### Bài tập G — Cursor, timestamp trùng và đổi dữ liệu

Đơn A và B có cùng `placedAtEpochMs`. API chỉ đặt cursor bằng timestamp của dòng cuối trang 1.

**Yêu cầu:** điều gì có thể xảy ra với B ở trang 2, và giải pháp?

**Gợi ý:** Dùng `(placedAtEpochMs, id)` làm khóa tổng quát; keyset predicate phải dùng cả hai, đúng chiều DESC. Đơn có thể thay đổi giữa hai request nên keyset không tự tạo snapshot toàn phiên duyệt.

### Bài tập H — Lazy relation trong presenter

Use case trả ORM `Order[]` cho presenter, presenter gọi `order.lines.length` để hiển thị `lineCount`. Trong test demo không thấy query nào tăng vì ORM đã cache relations, nhưng production xảy ra N+1.

**Yêu cầu:** xác định hai loại sai và cách test.

**Gợi ý:** ORM proxy vượt boundary, presenter tạo I/O ngầm. Trả projection đã tính số dòng; adapter/integration test với query instrumentation và relation chưa được cache, xác minh query count không tăng theo N.

### Bài tập I — Hai truy vấn và snapshot

Query A lấy 20 đơn ở `t1`. Giữa Query A và B, một job sửa quantity của dòng hàng. Query B trả subtotal mới trong khi status/timestamp là ảnh chụp cũ.

**Yêu cầu:** cơ chế nào có thể bảo đảm cùng một snapshot và giới hạn nào vẫn còn?

**Gợi ý:** Một SQL statement hoặc transaction read-only với isolation giữ snapshot như `REPEATABLE READ` trên DB phù hợp. Hai request phân trang riêng thường vẫn nhìn hai snapshot khác nhau; muốn báo cáo snapshot toàn phiên cần thiết kế bổ sung.

### Bài tập J — Lọc tenant ở đâu?

Adapter tải 100 đơn của tất cả tenant rồi trả sang use case; use case lọc còn 20 đơn của khách.

**Yêu cầu:** nêu rủi ro hiệu năng, bảo mật và phân trang.

**Gợi ý:** Dữ liệu ngoài quyền đã vượt boundary; đọc thừa; 20 mục sau lọc không phải một trang 20 mục đúng trong scope. `WHERE tenant_id/customer_id` phải nằm ở query root, aggregate cũng giới hạn scope.

### Bài tập K — Chọn index sau khi giảm query count

Đã giảm 51 query xuống 2 nhưng trang vẫn chậm khi khách có một triệu đơn. Query A lọc tenant/customer, sắp theo thời gian DESC và ID DESC.

**Yêu cầu:** đề xuất một index ứng viên và cách xác minh có ích.

**Gợi ý:** Composite index `(tenant_id, customer_id, placed_at_epoch_ms DESC, id DESC)`. Dùng `EXPLAIN (ANALYZE, BUFFERS)` trong môi trường an toàn và so sánh rows scanned, sort, p95; cân nhắc chi phí ghi và partial index.

### Bài tập L — Test hai query có đủ để công bố “đã sửa N+1”?

Fake transaction cho `selectPagedOrderHeaders` một lần và `selectLineAggregates` một lần. Unit test xanh, nhưng ORM implementation của `selectLineAggregates` tự gọi `findOne` cho mỗi ID.

**Yêu cầu:** bổ sung test và chỉ ra giới hạn của fake.

**Gợi ý:** Fake chỉ kiểm tra lời gọi abstraction bên trong adapter. Cần query counter trên **driver/ORM thực**, với số lượng root khác nhau, kèm correctness và latency/plan trên dữ liệu đại diện.

## 20. Checklist review projection và truy vấn tránh N+1

- [ ] Mục tiêu use case đọc rõ ràng, dữ liệu cần hiển thị được liệt kê theo trường và đơn vị.
- [ ] Read projection chỉ mang field cần thiết; không tự động tải nguyên aggregate/ORM graph.
- [ ] Projection thuộc application/output port, không sử dụng tên cột, transaction handle hoặc ORM model.
- [ ] Domain/application không import `PrismaClient`, `IQueryable`, `EntityManager` hay SQL query builder.
- [ ] Use case gọi capability như `readPage`, không chỉ đạo `select/include/join`.
- [ ] Lazy loading không phát sinh ngoài persistence adapter, đặc biệt trong presenter/controller.
- [ ] Đã đo query count với N=1, 10, 30 và 50 hoặc các kích thước phù hợp.
- [ ] Số query không tăng tuyến tính theo số root trong trang được giới hạn.
- [ ] `Promise.all` không bị nhầm là cách xóa N+1 khi vẫn gọi N query.
- [ ] Page size có giới hạn hợp lý; không thay bằng một `IN` khổng lồ.
- [ ] Pagination áp dụng cho **root trước** khi join/aggregate collection.
- [ ] Sort có tie-breaker ổn định, cursor dùng đúng chiều so sánh keyset.
- [ ] Cursor không được dùng làm authorization; tenant/customer đến từ actor tin cậy.
- [ ] Query header lọc tenant/customer và trạng thái theo hợp đồng.
- [ ] Query aggregate chỉ dùng IDs được chọn và vẫn giới hạn scope dữ liệu.
- [ ] Không nhân bản subtotal khi join hai collection một-nhiều.
- [ ] `COUNT(lines)` và `SUM(quantity)` được phân biệt; subtotal có định nghĩa đúng.
- [ ] Tiền VND nguyên được tính/serialize chính xác, không ép `number` lớn trong JavaScript.
- [ ] Mapper kiểm tra status, epoch, count, quantity, subtotal và dữ liệu thiếu/trùng.
- [ ] Aggregate ghép theo `orderId`, không theo thứ tự hàng SQL.
- [ ] Output DTO không chứa row/proxy, SDK response, lazy relation hay dữ liệu nhạy cảm thừa.
- [ ] Adapter có chiến lược snapshot/transaction cho hai query nếu hợp đồng đòi tính nhất quán.
- [ ] Đã ghi rõ rằng consistency trong một page không tự bảo đảm consistency xuyên nhiều page.
- [ ] Index được đánh giá bằng query plan và workload, không chọn chỉ từ phỏng đoán.
- [ ] Có query-count/integration test dùng ORM/driver thật, không chỉ fake port.
- [ ] Unit test use case độc lập database; adapter contract test xác minh mapping và scope.
- [ ] Presenter chỉ format output; không gọi repository để bổ sung thiếu field.
- [ ] Domain write policy không bị thay bằng tính toán subtotal SQL dành cho màn hình.
- [ ] Logging và tracing không vô tình ghi PII, query parameters hoặc nội dung tài chính.
- [ ] Có quyết định rõ khi nào dùng JOIN, batch, split query, DataLoader hoặc read model.

## Kết luận

**N+1 thường hình thành khi cách điều hướng object graph quyết định số lần I/O**: một danh sách N đơn kéo theo N lượt đọc dòng hàng, dù code chỉ có vài dòng và ORM che việc truy vấn sau thuộc tính. Cách sửa bền vững không phải chuyển `include` hoặc `PrismaClient` vào use case, mà là **định nghĩa đúng nhu cầu dữ liệu và giao chiến lược truy vấn cho persistence adapter**.

Trong ví dụ `ListCustomerOrders`, application chỉ biết `OrderOverviewReader`, `OrderOverviewPage` và cursor có ngữ nghĩa ổn định. SQL adapter chọn một trang header trong phạm vi tenant/customer, tổng hợp lines theo tập ID bằng một batch query, kiểm tra row và tạo **projection thuần**, không để ORM proxy hoặc query builder vượt boundary. Khi cần, adapter có thể thay hai query bằng một CTE, split query hoặc read model mà không sửa chính sách của use case.

Tối ưu đúng phải thỏa đồng thời **tính đúng của tổng tiền/số lượng, bảo vệ tenant, giới hạn bộ nhớ và I/O, snapshot phù hợp, thứ tự phân trang ổn định và khả năng kiểm thử**. Query count, plan và latency là các bằng chứng bổ sung cho nhau. Đây chính là lợi ích của **Dependency Rule** trong thực tế: doanh nghiệp quyết định *cần dữ liệu gì và có ý nghĩa gì*, còn persistence adapter quyết định *lấy dữ liệu đó hiệu quả bằng công nghệ hiện tại như thế nào*.
