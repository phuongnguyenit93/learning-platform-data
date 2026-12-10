# Chính sách nghiệp vụ và chi tiết kỹ thuật trong một hệ thống phần mềm

Trong một hệ thống phần mềm, có những quyết định mô tả **hệ thống phải làm gì theo nghiệp vụ**, và có những quyết định mô tả **hệ thống dùng công nghệ nào để thực hiện điều đó**. Phân biệt hai loại quyết định là nền tảng của **Clean Architecture**: giữ chính sách nghiệp vụ ở phía trong, đặt giao diện, cơ sở dữ liệu và framework ở phía ngoài, đồng thời buộc phụ thuộc trong mã nguồn tuân theo **Dependency Rule** (quy tắc phụ thuộc hướng vào trong).

Sau bài này, người học có thể:

- Nhận diện chính sách nghiệp vụ, quy tắc thuộc miền nghiệp vụ và quy trình ở cấp ứng dụng.
- Phân biệt chính sách với chi tiết triển khai như HTTP, ORM, SQL, thư viện và dịch vụ bên thứ ba.
- Giải thích vì sao chính sách cần độc lập với cơ chế nhập/xuất dữ liệu, lưu trữ và framework.
- Thiết kế entity/domain service, use case, boundary (port), adapter và composition root trong một ví dụ cụ thể.
- Xác định nên kiểm thử loại quy tắc nào ở đâu và nhận diện những trường hợp phân loại dễ nhầm lẫn.

## 1. Hai loại quyết định cùng tồn tại trong phần mềm

Giả sử một cửa hàng có yêu cầu: *Đơn hàng từ 1.000.000 VND được giảm 10% giá trị hàng hóa, nhưng tối đa 100.000 VND*. Đây là **chính sách nghiệp vụ**: nó quyết định số tiền khách hàng phải trả, bất kể khách mua trên website, ứng dụng di động hay tại quầy.

Để thực hiện chính sách này, nhóm phát triển còn phải quyết định dùng REST hay GraphQL, PostgreSQL hay MySQL, ORM nào, dùng framework nào và hiển thị kết quả ra sao. Đây là các **chi tiết kỹ thuật**. Chúng có thể rất quan trọng đối với hiệu năng, độ tin cậy, bảo mật và vận hành, nhưng bản thân chúng không định nghĩa quy tắc giảm giá.

Nếu mã tính tiền nằm trong controller HTTP hoặc truy vấn SQL gắn với một framework, khi thêm một kênh bán hàng hoặc đổi công nghệ lưu trữ, nhóm có thể phải sửa cùng một quy tắc ở nhiều nơi. Nếu quy tắc được biểu diễn thành một thành phần độc lập, nhiều kênh có thể dùng chung một chính sách và kiểm thử nó mà không cần khởi động máy chủ hay cơ sở dữ liệu.

**Nguyên tắc cốt lõi:** quyết định nào có thể thay đổi vì yêu cầu nghiệp vụ thì cần được thể hiện bằng ngôn ngữ và cấu trúc nghiệp vụ; quyết định nào có thể thay đổi vì lựa chọn công nghệ thì cần được cô lập tại biên hệ thống phù hợp.

## 2. Chính sách nghiệp vụ là gì?

**Chính sách nghiệp vụ (business policy)** là tập hợp các quy tắc, ràng buộc và quyết định hướng dẫn hệ thống xử lý tình huống trong một lĩnh vực cụ thể. Nó thường trả lời các câu hỏi:

- Điều kiện nào cho phép hoặc ngăn một hành động?
- Một giá trị được tính như thế nào?
- Trạng thái nào hợp lệ, và sự chuyển trạng thái nào bị cấm?
- Thông tin nào phải được duy trì nhất quán?
- Một quy trình nghiệp vụ phải thực hiện những bước nào và theo thứ tự nào?

Ví dụ: “Không cho hủy đơn đã bàn giao cho đơn vị vận chuyển”, “Không cấp hạn mức vượt mức rủi ro cho phép”, “Nhân viên chỉ phê duyệt khoản chi trong thẩm quyền” đều là những chính sách. Chúng có thể được bổ sung, sửa đổi hoặc có ngoại lệ theo thời gian.

Trong Clean Architecture, có thể phân biệt hai cấp chính sách:

| Cấp độ | Trách nhiệm | Ví dụ |
| --- | --- | --- |
| **Chính sách miền nghiệp vụ (entity / domain)** | Quy tắc, phép tính và bất biến có ý nghĩa cốt lõi, tương đối ổn định trong miền nghiệp vụ. | Cách tính chiết khấu, điều kiện chuyển trạng thái đơn, quy tắc số dư không được âm. |
| **Chính sách ứng dụng (use case)** | Điều phối một mục tiêu cụ thể của người dùng hoặc hệ thống: nhận đầu vào, gọi miền nghiệp vụ, làm việc với các boundary và tạo kết quả. | “Tạo đơn hàng”: lấy giá sản phẩm đáng tin cậy, tính tổng tiền, lưu đơn và trả mã đơn. |

Một use case **cũng thuộc phần chính sách của hệ thống**. Nó không chỉ là lớp trung chuyển gọi repository: use case quyết định *quy trình phải diễn ra như thế nào* và *điều kiện nào phải được thỏa mãn* để hoàn thành một mục tiêu. Ngược lại, entity hoặc domain service không nên biết quy trình được kích hoạt từ màn hình nào.

### Bất biến và quy trình

**Bất biến (invariant)** là điều kiện luôn phải đúng trong các trạng thái hợp lệ của đối tượng nghiệp vụ, ví dụ số lượng mua phải là số nguyên dương. **Quy trình ứng dụng (workflow)** xác định chuỗi hành động, ví dụ kiểm tra danh mục → định giá → lưu đơn.

Không phải mọi quy tắc đều cần một lớp `Entity`. Một phép tính thuần có thể nằm trong hàm hoặc domain service. Một quy trình liên quan đến nhiều đối tượng và cổng giao tiếp thường thuộc use case. Chọn cách tổ chức giúp biểu đạt đúng quy tắc, thay vì tạo lớp theo khuôn mẫu.

## 3. Chi tiết kỹ thuật là gì?

**Chi tiết kỹ thuật (implementation details / mechanisms)** là các lựa chọn giúp hệ thống hiện thực hóa chính sách và giao tiếp với thế giới bên ngoài.

| Mối quan tâm | Chính sách cần được bảo vệ | Chi tiết triển khai có thể thay đổi |
| --- | --- | --- |
| Nhận yêu cầu | Người dùng được phép đặt đơn trong điều kiện nào | REST endpoint, GraphQL resolver, CLI, message consumer |
| Lưu trữ | Đơn hàng hợp lệ có dữ liệu gì và cần tồn tại lâu dài | PostgreSQL, MongoDB, ORM, cấu trúc bảng, SQL |
| Thanh toán | Khi nào phải thu tiền, khi nào hoàn tiền và điều kiện thành công | API của nhà cung cấp thanh toán, webhook, HTTP client |
| Xác thực và phân quyền | Ai có quyền thực hiện thao tác nào | JWT, OAuth, cookie, middleware, nhà cung cấp danh tính |
| Thông báo | Sự kiện nghiệp vụ nào cần thông báo cho ai | Email, SMS, message broker, mẫu HTML |
| Thời gian | Hạn thanh toán hoặc khung giờ nào được chấp nhận | Đồng hồ hệ thống, thư viện ngày giờ, dịch vụ lấy thời gian |

Một yêu cầu có thể liên quan cả hai phía. Chẳng hạn, *“chỉ quản lý mới được hoàn tiền trên 5 triệu đồng”* là quy tắc nghiệp vụ; *“đọc quyền quản lý từ claim JWT do nhà cung cấp danh tính ký”* là cơ chế lấy thông tin để kiểm tra quy tắc đó.

Không nên hiểu “chi tiết” là “không quan trọng”. Sự cố cơ sở dữ liệu, rò rỉ thông tin hay giao dịch trùng có thể gây hậu quả nghiêm trọng. Việc coi chúng là chi tiết về **phụ thuộc kiến trúc** chỉ có nghĩa là các thư viện và công nghệ cụ thể không nên quyết định cấu trúc của quy tắc nghiệp vụ.

## 4. Ranh giới giữa hai phía theo Dependency Rule

Trong Clean Architecture, phụ thuộc ở **mức mã nguồn** hướng từ vòng ngoài vào vòng trong. Một thành phần cốt lõi không cần import controller, ORM, cơ sở dữ liệu hoặc SDK của bên thứ ba để thực thi quy tắc.

~~~mermaid
flowchart TB
    subgraph O["Vòng ngoài: giao diện và hạ tầng"]
        H["HTTP adapter"]
        S["SQL adapter"]
        C["Composition root"]
    end
    subgraph A["Application: chính sách ứng dụng"]
        U["Use case: PlaceOrder"]
        P["Ports: ProductCatalog, OrderStore"]
    end
    subgraph D["Domain: chính sách cốt lõi"]
        E["priceOrder / quy tắc định giá"]
    end
    H --> U
    U --> P
    U --> E
    S -. "implements" .-> P
    C --> H
    C --> S
    C --> U
~~~

Các mũi tên biểu thị **phụ thuộc của mã nguồn**, không phải thứ tự chạy. Khi chương trình chạy, use case có thể gọi một phương thức của `OrderStore` và lời gọi được chuyển đến đối tượng SQL adapter. Nhưng lớp SQL adapter mới là nơi import hoặc implement giao diện `OrderStore` do phía ứng dụng định nghĩa; use case không cần import SQL adapter. Đó là **đảo chiều phụ thuộc (dependency inversion)**.

Ba thành phần giúp duy trì ranh giới:

1. **Boundary / port**: giao diện mô tả nhu cầu của phía trong bằng ngôn ngữ nghiệp vụ, ví dụ `OrderStore.create(order)` hoặc `ProductCatalog.getPrices(ids)`.
2. **Adapter**: chuyển đổi từ cơ chế thực tế (HTTP, SQL, SDK) sang dữ liệu và hành vi mà port yêu cầu, hoặc ngược lại.
3. **Composition root**: điểm lắp ghép ở vòng ngoài, khởi tạo đối tượng, cấu hình adapter cụ thể và truyền chúng vào use case.

Mũi tên về phía trong cũng chi phối **kiểu dữ liệu**. Nếu một use case nhận thẳng `HttpRequest`, trả về `HttpResponse` hoặc nhận `PrismaClient`, thì phần trong đã phụ thuộc vào định nghĩa thuộc vòng ngoài, ngay cả khi các lớp được đặt ở thư mục có tên `domain` hay `application`.

## 5. Ví dụ xuyên suốt: tạo đơn hàng với chính sách giảm giá

Giả định hệ thống bán hàng có các quy tắc sau:

1. Khách hàng gửi danh sách sản phẩm và số lượng. Đơn hàng phải có ít nhất một dòng; số lượng của mỗi dòng là số nguyên dương.
2. Giá đơn vị được tra từ danh mục phía máy chủ, không tin giá do trình duyệt tự gửi.
3. Tổng tiền hàng từ **1.000.000 VND trở lên** được giảm **10%**, tối đa **100.000 VND**. Chưa xét phí vận chuyển và thuế trong ví dụ.
4. Giá tiền tính theo **số nguyên VND**; kết quả giảm giá được làm tròn xuống đến VND nguyên gần nhất.
5. Khi tạo thành công, đơn hàng được lưu cùng giá đơn vị và số tiền đã tính tại thời điểm tạo.

Đây là các quy tắc giả định cho tình huống học tập, không phải quy định chung của mọi hệ thống thương mại điện tử.

### 5.1. Domain: định giá mà không biết HTTP hay SQL

~~~ts
// domain/order-pricing.ts
export type PricedLine = Readonly<{
  productId: string;
  quantity: number;
  unitPriceVnd: number;
}>;

export type OrderAmount = Readonly<{
  subtotalVnd: number;
  discountVnd: number;
  totalVnd: number;
}>;

export function priceOrder(lines: readonly PricedLine[]): OrderAmount {
  if (lines.length === 0) {
    throw new Error("Đơn hàng phải có ít nhất một sản phẩm");
  }

  const subtotalVnd = lines.reduce((sum, line) => {
    if (
      !Number.isSafeInteger(line.quantity) ||
      line.quantity <= 0 ||
      !Number.isSafeInteger(line.unitPriceVnd) ||
      line.unitPriceVnd < 0
    ) {
      throw new Error("Số lượng hoặc giá sản phẩm không hợp lệ");
    }

    const lineTotal = line.quantity * line.unitPriceVnd;
    const nextSubtotal = sum + lineTotal;
    if (!Number.isSafeInteger(nextSubtotal)) {
      throw new Error("Giá trị đơn hàng vượt giới hạn an toàn");
    }
    return nextSubtotal;
  }, 0);

  const discountVnd =
    subtotalVnd >= 1_000_000
      ? Math.min(Math.floor(subtotalVnd / 10), 100_000)
      : 0;

  return {
    subtotalVnd,
    discountVnd,
    totalVnd: subtotalVnd - discountVnd,
  };
}
~~~

Hàm `priceOrder` chỉ sử dụng dữ liệu đầu vào và quy tắc nghiệp vụ. Nó không biết dữ liệu đến từ HTTP, mobile app, tệp CSV hay batch job. Nó cũng không mở kết nối cơ sở dữ liệu. Nhờ đó, việc thay đổi ngưỡng giảm giá chỉ cần xem xét chính sách và các kiểm thử tương ứng.

Trong hệ thống thực tế, có thể biểu diễn tiền bằng value object hoặc số nguyên đơn vị nhỏ nhất (ví dụ `bigint` khi cần), quy định rõ tiền tệ, làm tròn, thuế, thứ tự áp dụng khuyến mại và thời điểm chốt giá. Đối với ví dụ đơn giản dùng VND nguyên, `Number.isSafeInteger` giúp tránh tính toán vượt giới hạn số nguyên an toàn của JavaScript.

### 5.2. Application: điều phối use case thông qua port

Port là hợp đồng do use case cần, không phải bản sao API của ORM.

~~~ts
// application/ports.ts
import type { OrderAmount, PricedLine } from "../domain/order-pricing";

export interface ProductCatalog {
  getPrices(productIds: readonly string[]): Promise<ReadonlyMap<string, number>>;
}

export type OrderDraft = Readonly<{
  customerId: string;
  lines: readonly PricedLine[];
  amount: OrderAmount;
}>;

export interface OrderStore {
  create(order: OrderDraft): Promise<string>;
}
~~~

~~~ts
// application/place-order.ts
import { priceOrder } from "../domain/order-pricing";
import type { OrderStore, ProductCatalog } from "./ports";

export type PlaceOrderInput = Readonly<{
  customerId: string;
  items: readonly { productId: string; quantity: number }[];
}>;

export class PlaceOrder {
  constructor(
    private readonly catalog: ProductCatalog,
    private readonly orders: OrderStore,
  ) {}

  async execute(input: PlaceOrderInput) {
    if (!input.customerId) {
      throw new Error("Thiếu khách hàng");
    }

    const prices = await this.catalog.getPrices(
      input.items.map((item) => item.productId),
    );
    const lines = input.items.map((item) => {
      const unitPriceVnd = prices.get(item.productId);
      if (unitPriceVnd === undefined) {
        throw new Error("Sản phẩm không tồn tại trong danh mục");
      }
      return { ...item, unitPriceVnd };
    });

    const amount = priceOrder(lines);
    const orderId = await this.orders.create({
      customerId: input.customerId,
      lines,
      amount,
    });

    return { orderId, totalVnd: amount.totalVnd };
  }
}
~~~

`PlaceOrder` nắm chính sách ứng dụng: lấy giá đáng tin cậy, áp dụng chính sách định giá, lưu đơn, trả kết quả. Nó chỉ phụ thuộc vào domain và hai port. Công nghệ lưu dữ liệu và cơ chế tiếp nhận yêu cầu được chọn ở vòng ngoài.

Ví dụ tập trung vào ranh giới phụ thuộc. Hệ thống thật cần thêm các ràng buộc phù hợp, như xác minh quyền đặt hàng, sản phẩm còn bán, chống tạo đơn trùng, kiểm soát tồn kho và xử lý cạnh tranh khi giá thay đổi. Các yêu cầu đó cần được thiết kế thành chính sách hoặc cơ chế nhất quán tương ứng, không thể suy ra chỉ từ ví dụ.

### 5.3. Adapter: kết nối với giao diện và cơ sở dữ liệu

Một HTTP adapter nhận và kiểm tra định dạng yêu cầu, lấy danh tính đã xác thực từ ngữ cảnh của framework, gọi use case và biến kết quả thành mã trạng thái HTTP. Nó **không** tự tính lại chiết khấu:

~~~ts
// infrastructure/http/order-route.ts (mã minh họa)
router.post("/orders", async (req, res, next) => {
  try {
    const output = await placeOrder.execute({
      customerId: req.auth.userId,
      items: req.body.items,
    });
    res.status(201).json(output);
  } catch (error) {
    next(error);
  }
});
~~~

Ở đây giả định middleware đã xác thực `req.auth` và adapter có kiểm tra cấu trúc `req.body`. Xử lý lỗi nghiệp vụ, lỗi xác thực và lỗi cơ sở dữ liệu thành HTTP status phù hợp cũng thuộc trách nhiệm của lớp giao tiếp ngoài.

Một SQL adapter hiện thực `OrderStore`, chuyển dữ liệu nghiệp vụ thành thao tác lưu trữ:

~~~ts
// infrastructure/sql/sql-order-store.ts (mã minh họa)
import type { OrderDraft, OrderStore } from "../../application/ports";

export class SqlOrderStore implements OrderStore {
  constructor(private readonly db: Database) {}

  async create(order: OrderDraft): Promise<string> {
    return this.db.transaction(async (tx) => {
      const orderId = await tx.insertOrder({
        customerId: order.customerId,
        ...order.amount,
      });
      for (const line of order.lines) {
        await tx.insertOrderLine(orderId, line);
      }
      return orderId;
    });
  }
}
~~~

`Database` và `tx.insertOrder` trong đoạn trên là API hạ tầng minh họa, không phải API chuẩn của một ORM cụ thể. Adapter danh mục sản phẩm cũng sẽ hiện thực `ProductCatalog`. Điều quan trọng là **adapter phụ thuộc vào hợp đồng phía trong**, còn use case không cần biết bảng dữ liệu hoặc tên phương thức của thư viện SQL.

Composition root đặt ở nơi khởi động ứng dụng:

~~~ts
// infrastructure/bootstrap.ts (mã minh họa)
const database = createDatabase(config.databaseUrl);
const catalog = new SqlProductCatalog(database);
const orders = new SqlOrderStore(database);
const placeOrder = new PlaceOrder(catalog, orders);
const router = createOrderRouter(placeOrder);

startHttpServer(router);
~~~

Composition root biết cả phần trong và phần ngoài để lắp ghép chúng. Điều này không làm vi phạm Dependency Rule, vì nó nằm ở vòng ngoài và không buộc domain hoặc use case tham chiếu vào cơ chế kỹ thuật.

## 6. Kiểm thử chính sách độc lập với công nghệ

Khi quy tắc được tách riêng, có thể kiểm thử nó như một phép biến đổi dữ liệu thông thường:

~~~ts
// domain/order-pricing.test.ts
import { strict as assert } from "node:assert";
import { priceOrder } from "./order-pricing";

const result = priceOrder([
  { productId: "book", quantity: 2, unitPriceVnd: 600_000 },
]);

assert.deepEqual(result, {
  subtotalVnd: 1_200_000,
  discountVnd: 100_000, // 10% = 120.000, bị chặn ở mức tối đa
  totalVnd: 1_100_000,
});

assert.equal(
  priceOrder([{ productId: "pen", quantity: 2, unitPriceVnd: 400_000 }])
    .discountVnd,
  0,
);
~~~

Use case có thể được kiểm thử bằng **fake adapter** hoặc stub thực hiện đúng port, không cần một cơ sở dữ liệu:

~~~ts
// application/place-order.test.ts (rút gọn)
import { strict as assert } from "node:assert";
import { PlaceOrder } from "./place-order";
import type { OrderDraft, OrderStore, ProductCatalog } from "./ports";

const catalog: ProductCatalog = {
  async getPrices() {
    return new Map([["book", 600_000]]);
  },
};

const saved: OrderDraft[] = [];
const orders: OrderStore = {
  async create(order) {
    saved.push(order);
    return "order-123";
  },
};

const output = await new PlaceOrder(catalog, orders).execute({
  customerId: "customer-1",
  items: [{ productId: "book", quantity: 2 }],
});

assert.equal(output.totalVnd, 1_100_000);
assert.equal(output.orderId, "order-123");
assert.equal(saved[0]?.amount.discountVnd, 100_000);
~~~

Những kiểm thử đáng bổ sung gồm ngưỡng đúng 1.000.000 VND, dưới ngưỡng một VND, số lượng 0 hoặc âm, giá âm, danh mục thiếu sản phẩm và lỗi lưu trữ. Kiểm thử tích hợp riêng sẽ xác nhận SQL adapter lưu đúng giá chốt, transaction hoạt động và HTTP adapter chuyển đổi lỗi chính xác. Unit test chứng minh quy tắc và hành vi của use case; integration test chứng minh các cơ chế thực sự kết nối đúng.

## 7. Điều gì xảy ra khi yêu cầu thay đổi?

| Thay đổi | Phần chính cần xem xét | Phần được giữ độc lập |
| --- | --- | --- |
| Giảm giá đổi thành 8%, tối đa 150.000 VND | Quy tắc `priceOrder` và kiểm thử domain | HTTP framework, cấu hình SQL |
| Bổ sung kênh đặt hàng qua ứng dụng di động | Adapter vào cho mobile/API mới | Quy tắc giảm giá, use case tạo đơn |
| Chuyển từ SQL sang dịch vụ lưu trữ khác | `OrderStore` adapter và kiểm thử tích hợp | Use case và domain, nếu hợp đồng vẫn phù hợp |
| Thêm quy trình phê duyệt đơn hàng giá trị lớn | Use case và chính sách liên quan | Logic định giá không liên quan |
| Đổi nhà cung cấp định danh | Adapter xác thực, ánh xạ danh tính/quyền | Quy tắc nghiệp vụ quyết định ai được phép đặt/hủy đơn |

Phân tách tốt giúp **giới hạn vùng ảnh hưởng của thay đổi**, chứ không bảo đảm mọi thay đổi chỉ sửa đúng một tệp. Khi nghiệp vụ thay đổi cấu trúc dữ liệu, hợp đồng port, transaction hoặc giao diện đầu ra, các thành phần liên quan có thể cần cùng thay đổi. Mục tiêu là giữ nguyên chiều phụ thuộc và đặt lý do thay đổi ở đúng nơi.

## 8. Những trường hợp dễ nhầm lẫn

**1. “Dữ liệu ở database nên quy tắc phải viết trong SQL.”** Dữ liệu có thể được lưu trong SQL, nhưng chính sách đặt hàng không nhất thiết thuộc SQL. Ràng buộc `UNIQUE`, khóa ngoại và transaction là công cụ bảo vệ toàn vẹn dữ liệu; chúng có thể bổ sung cho quy tắc nghiệp vụ ở domain/use case. Không nên để một stored procedure trở thành nơi duy nhất định nghĩa quy tắc tính giá nếu nhiều kênh khác cũng cần dùng.

**2. “Dùng port cho mọi hàm là Clean Architecture.”** Port có ích tại ranh giới cần thay thế cơ chế hoặc cô lập phụ thuộc, chẳng hạn kho dữ liệu, email, đồng hồ hay cổng thanh toán. Bọc mọi phép tính thuần bằng interface làm tăng chi phí hiểu và bảo trì mà không mang lại lợi ích tương xứng.

**3. “Mọi quy tắc đều đặt trong entity.”** Quy tắc tính giá hoặc bất biến của đơn có thể thuộc domain; điều phối lấy giá, lưu đơn hoặc gửi thông báo sau khi đặt đơn thuộc use case. Chính sách có nhiều cấp. Nhồi toàn bộ quy trình vào entity sẽ làm domain biết các hoạt động bên ngoài mà nó không cần biết.

**4. “Dữ liệu chạy từ use case ra SQL nên mã nguồn phải phụ thuộc vào SQL.”** Chiều **lời gọi khi chạy** không đồng nhất với chiều **import trong mã**. Use case gọi port; adapter SQL implement port; composition root ghép hai phía. Đây chính là giá trị của đảo chiều phụ thuộc.

**5. “Bảo mật, transaction và hiệu năng chỉ là chi tiết nên bỏ qua.”** Bảo mật và tính nhất quán là yêu cầu cốt yếu. Nhưng “không cho người dùng xem đơn của người khác” là chính sách phân quyền, còn đọc token ở header là cơ chế. Tương tự, “không được tạo hai lần một đơn khi khách bấm lặp” là yêu cầu hành vi; khóa, idempotency key và transaction là những cơ chế giúp hiện thực hóa yêu cầu đó.

**6. “Tách lớp là đủ, miễn folder đặt tên đúng.”** Một lớp `application/PlaceOrder` import trực tiếp `PrismaClient` vẫn phụ thuộc vào ORM. Tên thư mục không thay thế được việc kiểm tra chiều phụ thuộc thật.

**7. “Đặt adapter ra ngoài là tự động giải quyết consistency.”** Nếu use case vừa ghi database vừa gọi dịch vụ thanh toán hoặc phát sự kiện, ranh giới port chưa bảo đảm hai thao tác đồng bộ hay có thể phục hồi khi một thao tác thất bại. Cần quyết định chính sách nhất quán trước, rồi chọn transaction, outbox, idempotency, saga hoặc cơ chế bù trừ thích hợp.

## 9. Cách phân loại một quyết định khi thiết kế

Khi gặp một yêu cầu mới, hãy trả lời lần lượt:

1. **Nguồn gốc quyết định:** chuyên gia nghiệp vụ thay đổi điều kiện này, hay đội kỹ thuật thay đổi công cụ thực hiện?
2. **Ý nghĩa khi đổi kênh:** nếu thay website bằng mobile/CLI/batch job, quy tắc có còn đúng không?
3. **Ý nghĩa khi đổi hạ tầng:** nếu thay database, framework hoặc nhà cung cấp API, quy tắc có còn đúng không?
4. **Ranh giới dữ liệu:** đối tượng phía trong cần biết dữ liệu nghiệp vụ nào, và có đang vô tình nhận kiểu của HTTP, ORM hay SDK không?
5. **Kiểm thử:** có thể xác nhận quy tắc quan trọng chỉ bằng đầu vào và đầu ra, không khởi động hạ tầng hay không?

Ví dụ, yêu cầu “khách VIP được miễn phí giao hàng nếu đạt mức mua tối thiểu” là chính sách; dùng Redis để lưu cấp độ VIP là lựa chọn kỹ thuật. Use case có thể cần một `CustomerTierPort` để lấy cấp độ, nhưng quy tắc miễn phí vận chuyển phải được diễn đạt bên trong phần chính sách phù hợp.

Không cần áp dụng cùng mức độ phân lớp cho mọi dự án. Với chương trình nhỏ, một module domain và một use case đã có thể đủ. Hãy thêm boundary khi có phụ thuộc cần cô lập hoặc khả năng thay đổi có giá trị thực tế, và giữ hợp đồng đủ hẹp để phản ánh đúng nhu cầu của use case.

## 10. Tự kiểm tra hiểu biết

**Tình huống A:** Hệ thống cho phép hủy đơn khi đơn chưa giao cho đơn vị vận chuyển; bộ phận vận hành muốn thay PostgreSQL bằng một hệ quản trị khác. Quy tắc hủy đơn nằm ở đâu? Phần nào nên thay đổi?

<details>
<summary>Gợi ý trả lời</summary>

Điều kiện hủy đơn là chính sách miền nghiệp vụ (thường biểu diễn trong trạng thái/hành vi đơn hàng). Use case hủy đơn đọc đơn, kiểm tra quyền, áp dụng quy tắc và lưu kết quả qua port. Khi đổi database, adapter lưu trữ cùng kiểm thử tích hợp sẽ thay đổi; chính sách hủy đơn không cần phụ thuộc vào database mới.

</details>

**Tình huống B:** Framework cung cấp decorator phân quyền `@Roles("admin")`. Nhóm muốn dùng decorator này trực tiếp trong entity. Vấn đề là gì?

<details>
<summary>Gợi ý trả lời</summary>

Entity sẽ phải biết về framework và có nguy cơ gắn quy tắc phân quyền với cách framework biểu diễn vai trò. Adapter hoặc lớp giao tiếp ngoài có thể xác thực, chuyển thông tin thành danh tính/quyền ở dạng dữ liệu phía trong hiểu được; chính sách cho phép thao tác cần được thực thi ở domain/use case phù hợp.

</details>

**Tình huống C:** Một use case đã phụ thuộc vào `PaymentPort`; đổi nhà cung cấp thanh toán thì không sửa use case. Có thể kết luận hệ thống xử lý tốt lỗi thanh toán trùng hoặc lỗi sau khi trừ tiền không?

<details>
<summary>Gợi ý trả lời</summary>

Chưa thể. Port chỉ giảm phụ thuộc vào SDK và nhà cung cấp. Cần xác định chính sách thanh toán, yêu cầu idempotency, trạng thái giao dịch và cơ chế phục hồi (ví dụ lưu trạng thái, webhook, retry an toàn, outbox/saga khi phù hợp), rồi kiểm thử các tình huống lỗi và cạnh tranh.

</details>

## Kết luận

Trong Clean Architecture, **chính sách nghiệp vụ** diễn đạt điều kiện, phép tính, bất biến và quy trình tạo ra giá trị cho hệ thống; **chi tiết kỹ thuật** cung cấp cách tiếp nhận yêu cầu, lưu dữ liệu, gọi dịch vụ và vận hành. Entity/domain service giữ những quy tắc cốt lõi, use case điều phối mục tiêu ứng dụng, port mô tả các nhu cầu tại ranh giới, adapter hiện thực bằng công nghệ cụ thể và composition root kết nối chúng.

Đặc điểm quan trọng nhất để đánh giá sự tách biệt không nằm ở số lớp hoặc tên thư mục, mà ở **chiều phụ thuộc của mã nguồn** và **khả năng kiểm thử, thay đổi chính sách độc lập với công nghệ**.
