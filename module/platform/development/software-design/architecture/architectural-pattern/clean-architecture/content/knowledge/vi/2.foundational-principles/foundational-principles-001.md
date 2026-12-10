# Separation of Concerns và phân chia trách nhiệm theo lý do thay đổi

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **Separation of Concerns (SoC)** và nhận diện các mối quan tâm khác nhau trong cùng một luồng chức năng.
2. Phân chia trách nhiệm theo **lý do khiến mã phải thay đổi**, thay vì chỉ theo loại công nghệ hay số lượng hàm.
3. Liên hệ SoC với **Single Responsibility Principle (SRP)** và **Dependency Rule** trong Clean Architecture.
4. Thiết kế ranh giới giữa **entity/domain policy**, **use case**, **boundary (port)**, **adapter** và **composition root**.
5. Đánh giá một thiết kế bằng phạm vi ảnh hưởng khi yêu cầu nghiệp vụ, giao diện, cơ sở dữ liệu hoặc framework thay đổi.

## 1. Separation of Concerns là gì?

**Separation of Concerns** là nguyên tắc tổ chức phần mềm sao cho những mối quan tâm có bản chất và động lực thay đổi khác nhau được xử lý tại những vị trí có ranh giới rõ ràng. Một *concern* có thể là quy tắc tính giá, trình tự đặt hàng, cách biểu diễn lỗi HTTP, cách lưu một đơn hàng hoặc cách cấu hình framework.

Hãy hình dung tính năng **đặt hàng** của một cửa hàng trực tuyến. Khi khách gửi yêu cầu, hệ thống có thể phải:

- Kiểm tra dữ liệu gửi qua HTTP và chuyển nó thành đầu vào của ứng dụng.
- Áp dụng quy tắc giảm giá theo giá trị đơn hàng.
- Điều phối việc tạo và lưu đơn hàng.
- Chuyển đơn hàng thành câu lệnh SQL hoặc thao tác của ORM.
- Trả mã trạng thái và định dạng JSON theo hợp đồng API.

Tất cả đều phục vụ cùng một hành vi người dùng, nhưng **không có cùng lý do thay đổi**. Bộ phận kinh doanh có thể sửa mức giảm giá mà không yêu cầu thay đổi giao thức HTTP. Nhóm vận hành có thể chuyển công nghệ lưu trữ mà không thay đổi cách tính giá. Đây chính là cơ sở để đặt ranh giới trách nhiệm.

SoC **không đồng nghĩa** với việc tạo càng nhiều lớp hoặc tệp càng tốt. Nếu hai phần mã cùng thực thi một quy tắc nghiệp vụ, tách chúng thành hai tệp nhưng vẫn buộc sửa đồng thời có thể không tạo ra một ranh giới có ích. Mục tiêu là **giảm sự lan truyền của thay đổi** và giữ từng phần có trách nhiệm dễ hiểu.

## 2. Phân chia theo lý do thay đổi

Câu hỏi thiết kế quan trọng không phải là “đây là hàm xử lý dữ liệu hay hàm gọi API?”, mà là:

> **Ai hoặc điều gì có thể khiến quy tắc này thay đổi, và phần nào của hệ thống cần chịu trách nhiệm cho thay đổi đó?**

Trong một ứng dụng áp dụng Clean Architecture, có thể phân biệt như sau:

| Mối quan tâm | Ví dụ lý do thay đổi | Nơi chịu trách nhiệm chính |
| --- | --- | --- |
| **Quy tắc miền nghiệp vụ** | Chính sách giảm giá từ 5% thành 7% | Entity, value object hoặc domain service |
| **Quy trình ứng dụng** | Bổ sung bước kiểm tra tồn kho trước khi lưu đơn | Use case |
| **Hợp đồng giao tiếp** | API chuyển tên trường, định dạng lỗi hoặc mã HTTP | Controller, presenter, transport DTO trong interface adapter |
| **Lưu trữ dữ liệu** | Đổi schema, SQL, ORM, cơ sở dữ liệu | Persistence adapter |
| **Tích hợp ngoài** | Thay dịch vụ gửi email, cổng thanh toán | Adapter triển khai một port của ứng dụng |
| **Khởi tạo hệ thống** | Thay container DI, cấu hình kết nối, runtime | Composition root / bootstrap |

Đây là **phân chia theo trách nhiệm**, không phải công thức một concern bằng một class. Chẳng hạn, một chính sách giá có thể cần nhiều value object và domain service; điều quan trọng là các thành phần đó cùng hướng vào một mục đích nghiệp vụ thống nhất.

### SoC và Single Responsibility Principle (SRP)

Hai nguyên tắc liên quan nhưng khác cấp độ:

- **SoC** hướng tới việc phân lập các mối quan tâm trên toàn hệ thống: nghiệp vụ, điều phối, giao tiếp, lưu trữ, vận hành.
- **SRP** giúp quyết định ranh giới của một module/class: nó nên chịu trách nhiệm trước **một nhóm tác nhân hoặc một lý do thay đổi gắn kết**, chứ không chỉ “làm đúng một việc nhỏ”.

Ví dụ, một lớp vừa tính chiết khấu theo chính sách của phòng kinh doanh, vừa định dạng JSON theo hợp đồng của nhóm API, vừa viết SQL theo schema của nhóm dữ liệu có **nhiều lý do độc lập để thay đổi**. Đây là tín hiệu nên tách trách nhiệm.

Ngược lại, một use case vừa gọi chính sách giá, vừa lưu đơn qua repository port vẫn có thể có trách nhiệm duy nhất là **điều phối việc đặt hàng**. Việc có nhiều thao tác hoặc nhiều dòng mã không tự động vi phạm SRP.

## 3. SoC trở thành ranh giới kiến trúc như thế nào?

Trong Clean Architecture, SoC được cụ thể hóa qua sự khác biệt giữa **policy** (quy tắc và quyết định của hệ thống) với **mechanism** (cơ chế nhập/xuất và triển khai kỹ thuật).

- **Entity và domain policy:** mô tả khái niệm, bất biến và quy tắc nghiệp vụ có ý nghĩa độc lập với API, cơ sở dữ liệu hay framework.
- **Use case / application policy:** tổ chức một mục tiêu ứng dụng, quản lý thứ tự các bước và gọi những khả năng cần thiết qua boundary.
- **Boundary / port:** hợp đồng được định nghĩa ở phía trong cho những khả năng bên ngoài mà use case cần (ví dụ lưu đơn hàng). Port mô tả **điều ứng dụng cần**, không áp đặt cách triển khai SQL, REST hay SDK.
- **Interface adapter:** chuyển đổi giữa mô hình phía ngoài và phía trong; controller nhận request, presenter tạo response, repository adapter thực hiện việc lưu trữ.
- **Composition root:** lắp ghép các lớp triển khai, cấu hình dependency injection và khởi tạo ứng dụng tại rìa hệ thống.

~~~mermaid
flowchart TB
    subgraph Outer["Bên ngoài — chi tiết triển khai"]
        HTTP["HTTP controller"]
        SQL["SQL repository adapter"]
        ROOT["Composition root"]
    end
    subgraph Inner["Bên trong — chính sách và hợp đồng"]
        UC["PlaceOrder use case + OrderRepository port"]
        DOMAIN["Order / chính sách tính giá"]
    end
    HTTP --> UC
    SQL -->|triển khai port| UC
    UC --> DOMAIN
    ROOT --> HTTP
    ROOT --> SQL
    ROOT --> UC
~~~

**Dependency Rule:** phụ thuộc trong mã nguồn hướng từ phần bên ngoài vào phần bên trong. Use case có thể biết domain và port do chính use case định nghĩa; use case không cần biết controller, ORM hay lớp SQL cụ thể. Adapter phụ thuộc vào hợp đồng của lõi để triển khai nó. Composition root là nơi duy nhất cần biết những lớp cụ thể để ghép chúng lại.

Phân biệt hai loại hướng:

1. **Luồng thực thi lúc chạy:** request đi từ HTTP controller vào use case; use case gọi repository; repository truy cập cơ sở dữ liệu.
2. **Hướng phụ thuộc mã nguồn:** SQL repository **import và triển khai** giao diện repository được định nghĩa ở phía trong. Use case không import lớp SQL. Việc use case gọi repository lúc chạy không làm đảo ngược Dependency Rule.

Để giữ ranh giới có hiệu lực, các kiểu dữ liệu trong domain/use case cũng không được phụ thuộc lén vào loại do framework hoặc ORM cung cấp, chẳng hạn HTTP request, ORM entity hoặc truy vấn database cụ thể.

## 4. Ví dụ xuyên suốt: tách một luồng đặt hàng

Giả sử quy tắc: đơn hàng có tổng tiền hàng **từ 1.000.000 VND trở lên được giảm 5%**, phần giảm giá làm tròn xuống đơn vị VND. API nhận danh sách sản phẩm, tạo đơn hàng và trả tổng tiền sau giảm.

### 4.1. Thiết kế trộn lẫn trách nhiệm

~~~typescript
// Ví dụ minh họa một endpoint bị trộn concern.
app.post("/orders", async (req, res) => {
  const lines = req.body.lines;
  const subtotal = lines.reduce(
    (sum, line) => sum + line.unitPriceVnd * line.quantity, 0
  );
  const totalVnd = subtotal >= 1_000_000
    ? subtotal - Math.floor(subtotal * 5 / 100)
    : subtotal;

  await prisma.order.create({
    data: {
      id: req.body.orderId,
      linesJson: JSON.stringify(lines),
      totalVnd
    }
  });
  res.status(201).json({ orderId: req.body.orderId, totalVnd });
});
~~~

Đoạn mã này chỉ nhằm chỉ ra vấn đề phân chia, chưa phải cách triển khai an toàn hay đầy đủ. Một handler đang quyết định **chiết khấu**, **schema persistence** và **HTTP response**. Khi quy tắc giảm giá thay đổi, người sửa phải đi vào lớp giao tiếp; khi ORM/schema thay đổi, họ lại phải sửa chính handler chứa nghiệp vụ. Khó kiểm thử chính sách giá mà không gắn với HTTP hoặc mock ORM.

### 4.2. Domain giữ quy tắc tính giá

~~~typescript
// domain/Order.ts
export type OrderLine = Readonly<{
  sku: string;
  unitPriceVnd: number;
  quantity: number;
}>;

export type Order = Readonly<{
  id: string;
  lines: readonly OrderLine[];
  totalVnd: number;
}>;

export function calculateTotalVnd(lines: readonly OrderLine[]): number {
  if (lines.length === 0) throw new Error("Đơn hàng phải có sản phẩm");

  const subtotal = lines.reduce((sum, line) => {
    if (!line.sku.trim()
        || !Number.isSafeInteger(line.unitPriceVnd)
        || line.unitPriceVnd < 0
        || !Number.isSafeInteger(line.quantity)
        || line.quantity < 1) {
      throw new Error("Dòng đơn hàng không hợp lệ");
    }
    return sum + line.unitPriceVnd * line.quantity;
  }, 0);

  if (!Number.isSafeInteger(subtotal)) {
    throw new Error("Tổng tiền vượt giới hạn biểu diễn");
  }

  const discount = subtotal >= 1_000_000
    ? Math.floor(subtotal * 5 / 100)
    : 0;
  return subtotal - discount;
}
~~~

Quy tắc tính tiền và bất biến dữ liệu đầu vào nằm trong domain, không sử dụng HTTP, ORM hoặc framework. Số tiền dùng **VND dạng số nguyên** để minh họa; trong hệ thống thực tế có thể dùng value object **Money**, giới hạn chính xác/giá trị tối đa và một quy tắc làm tròn được nghiệp vụ xác nhận. Điều kiện giảm giá phải được kiểm thử tại ngưỡng 999.999 và 1.000.000 VND.

### 4.3. Use case điều phối qua port

~~~typescript
// application/PlaceOrder.ts
import {
  calculateTotalVnd, type Order, type OrderLine
} from "../domain/Order";

export interface OrderRepository {
  save(order: Order): Promise<void>;
}

export type PlaceOrderInput = Readonly<{
  orderId: string;
  lines: readonly OrderLine[];
}>;

export class PlaceOrder {
  constructor(private readonly orders: OrderRepository) {}

  async execute(input: PlaceOrderInput) {
    if (!input.orderId.trim()) throw new Error("Thiếu mã đơn hàng");

    const totalVnd = calculateTotalVnd(input.lines);
    const order: Order = {
      id: input.orderId,
      lines: input.lines,
      totalVnd
    };
    await this.orders.save(order);
    return { orderId: order.id, totalVnd: order.totalVnd };
  }
}
~~~

Use case biết **cần lưu một Order**, nhưng không biết lưu ở SQL, tài liệu JSON hay dịch vụ bên ngoài. Giao diện **OrderRepository** là *output port*, do phía ứng dụng sở hữu. Ví dụ nhận mã đơn hàng từ đầu vào để tập trung vào ranh giới; trong sản phẩm thực tế, chiến lược cấp mã có thể được biểu diễn bằng một port riêng.

Nếu nghiệp vụ yêu cầu kiểm tra tồn kho, xác thực quyền đặt hàng hoặc phát sự kiện sau khi lưu, ta xem xét chúng là **chính sách miền**, **trình tự use case** hay **cơ chế hạ tầng** rồi đặt vào đúng ranh giới; không mặc định nhét tất cả vào controller.

### 4.4. Adapter xử lý kỹ thuật giao tiếp và lưu trữ

~~~typescript
// adapters/persistence/SqlOrderRepository.ts
import { type Order } from "../../domain/Order";
import { type OrderRepository } from "../../application/PlaceOrder";

type SqlClient = {
  execute(sql: string, params: readonly unknown[]): Promise<void>;
};

export class SqlOrderRepository implements OrderRepository {
  constructor(private readonly db: SqlClient) {}

  async save(order: Order): Promise<void> {
    await this.db.execute(
      "INSERT INTO orders (id, lines_json, total_vnd) VALUES (?, ?, ?)",
      [order.id, JSON.stringify(order.lines), order.totalVnd]
    );
  }
}
~~~

Ở đây **SQL, tên cột và JSON serialization** nằm hoàn toàn trong adapter. Schema chỉ có tính minh họa; hệ thống thực có thể dùng bảng dòng đơn hàng, giao dịch và ràng buộc dữ liệu phù hợp. Khi đổi ORM hoặc database, lớp này có thể thay đổi mà không buộc sửa công thức giảm giá hoặc use case.

~~~typescript
// adapters/http/CreateOrderHandler.ts
import {
  PlaceOrder, type PlaceOrderInput
} from "../../application/PlaceOrder";

export async function handleCreateOrder(
  request: { body: PlaceOrderInput },
  placeOrder: PlaceOrder
) {
  const receipt = await placeOrder.execute(request.body);
  return { statusCode: 201, body: receipt };
}
~~~

Trong ví dụ rút gọn, body **đã được adapter parse và xác thực cấu trúc** trước khi gọi handler. Ở ứng dụng thực, adapter phải kiểm tra dữ liệu JSON không tin cậy, ánh xạ transport DTO sang input của use case và chuyển lỗi sang mã HTTP thích hợp. TypeScript type annotation tự nó không thay thế runtime validation. Domain vẫn kiểm tra các bất biến nghiệp vụ để có giá trị khi use case được gọi từ CLI, message consumer hay test.

Tại **composition root**, ứng dụng tạo SQL client, khởi tạo **SqlOrderRepository**, truyền nó vào **PlaceOrder**, rồi gắn use case với HTTP handler. Nếu sau này có CLI hoặc message consumer, chúng có thể tái sử dụng cùng use case mà không đưa HTTP vào lõi.

### 4.5. Kiểm thử phụ thuộc và hành vi

Một kiểm thử use case có thể thay repository thật bằng fake nhỏ:

~~~typescript
import assert from "node:assert/strict";
import { PlaceOrder, type OrderRepository } from "./application/PlaceOrder";
import { type Order } from "./domain/Order";

const saved: Order[] = [];
const fakeRepo: OrderRepository = {
  async save(order) { saved.push(order); }
};

const result = await new PlaceOrder(fakeRepo).execute({
  orderId: "ORD-001",
  lines: [{ sku: "SKU-A", unitPriceVnd: 600_000, quantity: 2 }]
});

assert.equal(result.totalVnd, 1_140_000);
assert.equal(saved.length, 1);
assert.equal(saved[0].totalVnd, 1_140_000);
~~~

Kiểm thử này xác nhận quy tắc tổng tiền kết hợp với việc lưu đơn, không cần khởi tạo máy chủ HTTP hoặc kết nối SQL. Nên bổ sung **unit test riêng cho domain** (ngưỡng giảm giá, số âm, số lượng bằng 0, tràn số) và **integration test cho adapter** (mapping schema, persistence, transaction). Một bài kiểm tra phụ thuộc có thể cấm các import từ package domain/application sang các package framework, database và adapters.

## 5. Ma trận tác động thay đổi

Thiết kế tốt không bảo đảm mọi yêu cầu chỉ sửa đúng một tệp; nó hướng tới việc thay đổi **tập trung vào đúng vùng chịu trách nhiệm**, với phạm vi kiểm thử phù hợp.

| Yêu cầu mới | Nơi dự kiến thay đổi | Nơi không nên bị buộc phải đổi vì lý do đó |
| --- | --- | --- |
| Mức giảm giá 5% thành 7% | Domain policy và kiểm thử của policy | HTTP controller, SQL adapter |
| Cần xác nhận tồn kho trước khi lưu | Use case, port cần thiết và adapter triển khai port | Cách biểu diễn HTTP, công thức giảm giá nếu không liên quan |
| Đổi từ HTTP sang message consumer | Thêm inbound adapter và bootstrap | Domain policy, use case |
| Chuyển schema hoặc thay ORM | Persistence adapter và kiểm thử tích hợp | Domain policy, use case |
| API cần mã lỗi và response mới | Inbound/outbound adapter hoặc presenter | Quy tắc tính tiền |

Ma trận cũng giúp phát hiện ranh giới sai. Nếu đổi JSON response mà phải sửa domain, có thể một DTO của HTTP đã lọt vào lõi. Nếu đổi từ PostgreSQL sang một storage khác mà phải sửa use case vì nó dùng đối tượng truy vấn ORM, output port đang **rò rỉ chi tiết hạ tầng**.

## 6. Những ranh giới dễ nhầm

### Kiểm tra dữ liệu: controller hay domain?

Cả hai, nhưng với **trách nhiệm khác nhau**. Adapter chịu trách nhiệm cấu trúc và giao thức: JSON có parse được không, trường có đúng kiểu không, có vi phạm định dạng request không. Domain chịu trách nhiệm bất biến nghiệp vụ: không đặt đơn rỗng, số lượng phải dương, tổng tiền hợp lệ. Use case có thể kiểm tra điều kiện của chính luồng ứng dụng, chẳng hạn người dùng có được phép thực hiện thao tác tại thời điểm này hay không.

### Ủy quyền, giao dịch và log đặt ở đâu?

- **Xác thực token, cookie, session:** chi tiết của giao tiếp/bảo mật ở rìa. **Quy tắc ai được duyệt đơn** có thể là application/domain policy nếu gắn với nghiệp vụ.
- **Transaction:** yêu cầu nhất quán thuộc use case, nhưng cách mở/commit/rollback transaction là chi tiết triển khai, thường được điều phối bằng port hoặc cơ chế tại composition root. Không để domain import transaction manager của ORM.
- **Logging, metrics, tracing:** là concern xuyên suốt (*cross-cutting*), có thể được thực hiện qua middleware, decorator hoặc adapter; không cần sao chép mã logging vào từng entity.
- **Thông báo sau khi đặt hàng:** use case quyết định **khi nào cần thông báo**, output port nêu khả năng cần có; adapter quyết định **gửi bằng dịch vụ nào**. Với yêu cầu bảo đảm giao hàng, cần thiết kế thêm transaction/outbox và xử lý retry.

SoC không có nghĩa mọi concern phải được cô lập tuyệt đối. Một hành vi thực tế thường cần nhiều phần phối hợp. Chất lượng ranh giới nằm ở **hợp đồng rõ ràng và hướng phụ thuộc nhất quán**.

### Đừng tạo “layer” chỉ để có layer

Những dấu hiệu đáng xem lại:

1. **Controller mập:** xử lý chính sách giá, phân quyền nghiệp vụ và truy vấn SQL cùng chỗ.
2. **Use case lệ thuộc ORM:** nhận/ trả entity ORM, dùng session/query builder trong application.
3. **Domain biết framework:** entity dùng decorator HTTP hoặc kế thừa lớp của framework chỉ để được lưu trữ.
4. **Lớp service đa năng:** một service đảm nhiệm mọi lý do thay đổi của nghiệp vụ, API, email, database.
5. **Abstraction hình thức:** mỗi phương thức có nhiều lớp chuyển tiếp vô nghĩa, nhưng sửa một quy tắc vẫn phải chạm đồng thời mọi lớp.
6. **Port quá tổng quát:** giao diện truyền truy vấn SQL hay đối tượng IQueryable từ use case ra ngoài, khiến lõi vẫn phụ thuộc đặc trưng database.

Không cần tạo interface cho mọi class. Một port có giá trị khi nó bảo vệ ranh giới thay đổi hoặc phục vụ khả năng thay thế, kiểm thử và điều phối thực sự.

## 7. Cách tái cấu trúc một chức năng đang bị trộn concern

Với một endpoint hiện có, có thể tiến hành theo thứ tự:

1. **Liệt kê các lý do thay đổi:** quy tắc nghiệp vụ, điều phối, hợp đồng API, lưu trữ, tích hợp ngoài; đánh dấu phần mã và nhóm chịu trách nhiệm.
2. **Ghi lại hành vi hiện tại bằng kiểm thử:** ưu tiên các tình huống nghiệp vụ quan trọng, điều kiện biên và lỗi; điều này giúp tách mã mà không vô tình đổi chính sách.
3. **Rút logic nghiệp vụ thuần:** đưa công thức, bất biến, quyết định nghiệp vụ vào entity/value object/domain service không phụ thuộc hạ tầng.
4. **Tạo use case và port đúng nhu cầu:** use case diễn đạt luồng công việc, port có phương thức theo ngôn ngữ nghiệp vụ như **save(order)** thay vì rò rỉ câu SQL.
5. **Đưa kỹ thuật ra adapter:** HTTP parsing/response, SQL/ORM mapping, bên thứ ba; lắp ghép tại composition root.
6. **Kiểm tra lại hướng import và tác động thay đổi:** đổi giả định một rule, một schema và một transport rồi xem những file nào thực sự phải sửa; chạy unit test và integration test tương ứng.

Không nhất thiết tái cấu trúc cả ứng dụng trong một lần. Có thể chọn một use case quan trọng, thiết lập ranh giới rõ ràng, sau đó nhân rộng khi phát sinh nhu cầu.

## 8. Tự kiểm tra khả năng thiết kế

Xét một hệ thống duyệt hoàn tiền:

- Chính sách: chỉ hoàn toàn bộ trong 7 ngày kể từ khi thanh toán.
- Quy trình: kiểm tra đơn, áp dụng chính sách, yêu cầu cổng thanh toán hoàn tiền, cập nhật trạng thái.
- Kỹ thuật: nhận HTTP request, gọi SDK của cổng thanh toán, ghi bản ghi SQL, trả JSON.

Hãy thử xác định: **(a)** quy tắc “7 ngày” nên nằm ở đâu; **(b)** use case cần những port nào; **(c)** ai triển khai port gọi cổng thanh toán; **(d)** điều gì phải sửa nếu chuyển từ HTTP sang xử lý hàng đợi; **(e)** làm sao kiểm thử trường hợp ngày thứ 7 mà không cần gọi cổng thanh toán thật?

Một cách phân chia hợp lý: quy tắc “7 ngày” nằm trong domain policy với thời điểm được truyền rõ ràng để dễ kiểm thử; use case điều phối hoàn tiền và phụ thuộc vào những port như **RefundGateway** và **RefundRepository**; các adapter triển khai việc gọi SDK và lưu trữ. Inbound adapter có thể thay thế từ HTTP bằng consumer, trong khi domain và use case giữ nguyên nếu hợp đồng nghiệp vụ không đổi. Kiểm thử dùng thời điểm cố định và fake gateway/repository để xác nhận quyết định tại ranh giới 7 ngày.

## Ghi nhớ

**Separation of Concerns trong Clean Architecture bắt đầu từ lý do thay đổi.** Những gì phải bảo vệ lâu dài — quy tắc miền và mục tiêu ứng dụng — nên nằm phía trong. Những gì dễ thay đổi theo công nghệ — HTTP, SQL, ORM, SDK, framework — được thích nghi ở rìa thông qua boundary. **Dependency Rule** giữ các chính sách phía trong độc lập với chi tiết triển khai, giúp mỗi thay đổi chủ yếu được xử lý và kiểm thử tại đúng nơi nó thuộc về.
