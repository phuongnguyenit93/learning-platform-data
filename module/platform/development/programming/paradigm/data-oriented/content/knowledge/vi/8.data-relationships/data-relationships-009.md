# Tạo góc nhìn dữ liệu phù hợp cho từng nhu cầu sử dụng

Trong chương **Quan hệ dữ liệu** của **Data-Oriented Programming (DOP)**, việc thiết kế một mô hình dữ liệu đúng chỉ là điểm xuất phát. Hệ thống còn cần cung cấp dữ liệu cho nhiều tác vụ: người mua xem lịch sử đơn hàng, nhân viên kho chuẩn bị giao hàng, kế toán tính doanh thu, quản trị viên theo dõi trạng thái và một tác vụ nền cập nhật thống kê. **Mỗi tác vụ nhìn cùng những thực thể và mối quan hệ ấy qua một tập trường, cấu trúc và cách truy cập khác nhau.**

Giải pháp không nhất thiết là nhân bản toàn bộ dữ liệu hoặc buộc tất cả các màn hình sử dụng một đối tượng lớn. Ta có thể xác định **nguồn sự thật**, rồi xây dựng những **góc nhìn dữ liệu** (*data views*), **phép chiếu** (*projections*) hoặc **mô hình phục vụ đọc** (*read models*) có hợp đồng rõ ràng cho từng mục đích. DOP giúp tách dữ liệu và phép biến đổi, hạn chế trạng thái biến đổi chia sẻ; Data-Oriented Design (DOD) bổ sung cách tổ chức truy vấn, bộ nhớ, xử lý theo lô và tính cục bộ khi khối lượng lớn.

**Mục tiêu của bài:** sau khi học, bạn có thể xác định góc nhìn cần thiết từ các quan hệ dữ liệu, triển khai phép chiếu từ dữ liệu nguồn, chọn khi nào nên tính theo yêu cầu hoặc lưu kết quả dẫn xuất, và cân nhắc tính đúng đắn, nhất quán, bảo mật cùng hiệu năng.

## 1. Góc nhìn dữ liệu là gì?

**Góc nhìn dữ liệu** là cách biểu diễn một phần hoặc một kết quả biến đổi từ dữ liệu gốc để đáp ứng **một nhu cầu sử dụng xác định**. Nó có thể là:

- **Phép chiếu trường:** chỉ lấy các trường cần thiết từ một bản ghi, chẳng hạn `id`, `name` và `price` cho thẻ sản phẩm.
- **Góc nhìn quan hệ:** kết hợp thông tin theo khóa liên kết, ví dụ đơn hàng + khách hàng + dòng sản phẩm.
- **Góc nhìn tổng hợp:** đếm đơn theo trạng thái, tính doanh thu theo ngày hoặc tổng số lượng hàng.
- **Góc nhìn theo thời điểm:** biểu diễn trạng thái của các thực thể tại một phiên bản/snapshot nhất định.
- **Góc nhìn lưu sẵn:** kết quả dẫn xuất được cập nhật và lưu để phục vụ truy vấn thường xuyên.

Các thuật ngữ cần phân biệt:

| Thuật ngữ | Ý nghĩa | Có nhất thiết lưu riêng không? |
|---|---|---|
| **Projection** | Chọn/biến đổi trường thành cấu trúc đầu ra phù hợp | Không |
| **Join/relationship traversal** | Tìm và kết hợp dữ liệu liên quan qua khóa | Không |
| **View trong database** | Truy vấn được đặt tên, thường được thực thi khi đọc | Thường không lưu toàn bộ kết quả |
| **Materialized view** | Kết quả truy vấn được lưu và làm mới theo cơ chế cụ thể | Có |
| **Read model** | Biểu diễn phục vụ truy vấn hoặc một nhóm consumer | Có thể tính động hoặc lưu riêng |
| **DTO/API response** | Hợp đồng trao đổi dữ liệu với consumer | Không nhất thiết |

Một DTO có thể được tạo từ một view, nhưng **view là cách tổ chức dữ liệu cho nhu cầu**, còn DTO là hợp đồng truyền qua ranh giới. Tương tự, trong code TypeScript, một hàm trả object mới cũng có thể là projection mà không cần cơ sở dữ liệu hoặc khung kiến trúc chuyên dụng.

## 2. Bắt đầu từ nhu cầu và mẫu truy cập

Giả sử hệ thống bán hàng có các thực thể: `Customer`, `Product`, `Order` và `OrderLine`. Thay vì hỏi “có thể trả toàn bộ graph đơn hàng không?”, hãy hỏi:

1. **Ai dùng?** Người mua, kho, kế toán hay hệ thống tự động?
2. **Cần làm gì?** Xem nhanh, sửa, đối soát, tính tổng hợp hay xuất báo cáo?
3. **Cần những trường nào?** Có thật sự cần địa chỉ, email, giá hiện tại và lịch sử thay đổi không?
4. **Cần bản ghi nào, với thứ tự và giới hạn nào?** Một đơn, 20 đơn mới nhất hay mọi đơn trong một năm?
5. **Cần cập nhật tới đâu?** Dữ liệu ngay sau mỗi giao dịch hay chấp nhận độ trễ vài giây?
6. **Ai có quyền xem?** Giá vốn, địa chỉ giao hàng và thông tin cá nhân phải giới hạn theo vai trò.

| Consumer / tác vụ | Trường và quan hệ chủ đạo | Kiểu xử lý | Điều cần chú ý |
|---|---|---|---|
| **Danh sách đơn của khách** | Order của một `customerId`; trạng thái, ngày, tổng tiền | Lọc + sắp xếp + phân trang + tổng hợp dòng | Độ trễ và không lộ đơn người khác |
| **Chi tiết chuẩn bị hàng** | Order → OrderLine → Product; Customer → địa chỉ giao | Join nhiều quan hệ | Chỉ nhân viên được phép mới xem địa chỉ |
| **Danh sách sản phẩm** | Product: tên, ảnh, giá hiện tại | Đọc trường chọn lọc | Không tải mô tả dài, kho vận nếu chưa cần |
| **Báo cáo doanh thu** | Order trạng thái hợp lệ + các OrderLine | Quét + group-by + sum | Xử lý hoàn tiền, múi giờ, số tiền lịch sử |
| **Thông báo trạng thái** | Order ID, trạng thái mới, người nhận | Đọc/biến đổi tối thiểu | Có idempotency và chính sách quyền riêng tư |

**Một góc nhìn tốt không chỉ ít trường:** nó phải đúng **ngữ nghĩa**, **phân quyền**, **độ mới**, **thứ tự truy cập** và **khối lượng cần xử lý**.

## 3. Giữ các quan hệ và nguồn sự thật rõ ràng

Trong một mô hình quan hệ đơn giản, bảng hoặc collection nguồn có thể biểu diễn:

| Thực thể | Khóa | Quan hệ | Ghi chú |
|---|---|---|---|
| `Customer` | `customerId` | Một khách có nhiều đơn | Chứa thông tin nhận dạng/địa chỉ cần bảo vệ |
| `Order` | `orderId` | Tham chiếu `customerId` | Ngày, trạng thái, phiên bản |
| `OrderLine` | `orderId` + vị trí dòng (hoặc line ID) | Tham chiếu `orderId`, `productId` | Số lượng và **đơn giá tại lúc bán** |
| `Product` | `productId` | Được nhiều OrderLine tham chiếu | Tên và **giá hiện hành** có thể đổi |

Đặt **khóa liên kết** thay vì tự nhúng toàn bộ dữ liệu liên quan vào mọi bản ghi giúp ranh giới sở hữu rõ ràng và giảm lặp không cần thiết. Khi tạo view, có thể theo các khóa để lấy dữ liệu phù hợp.

**Ví dụ rất quan trọng về ngữ nghĩa:** giá hiện tại của sản phẩm không phải giá đã tính cho một đơn cũ. Dòng đơn hàng nên giữ `salePriceMinor` (giá tại lúc mua), còn view danh mục sản phẩm dùng `currentPriceMinor`. Join một đơn cũ với giá hiện tại để tính tổng là một phép biến đổi có thể **sai nghiệp vụ**, dù mã chạy không lỗi.

```mermaid
flowchart TD
    C["Customer"] -->|"customerId"| O["Order"]
    O -->|"orderId"| L["OrderLine"]
    L -->|"productId"| P["Product"]
    O --> V1["Góc nhìn: danh sách đơn"]
    L --> V1
    O --> V2["Góc nhìn: chuẩn bị giao hàng"]
    L --> V2
    P --> V2
    C --> V2
    O --> V3["Góc nhìn: doanh thu theo ngày"]
    L --> V3
```

Các đường nét biểu diễn **quan hệ logic**; không có nghĩa bộ nhớ phải lưu mọi thực thể bằng con trỏ hoặc toàn bộ object được tự động tải khi mở một đơn hàng.

## 4. Phép chiếu là một phép biến đổi dữ liệu

Từ một bản ghi đầy đủ, tạo một view nhỏ là cách làm phổ biến:

```ts
type Product = Readonly<{
  id: string;
  name: string;
  description: string;
  currentPriceMinor: number;
  imageUrl: string | null;
  internalCostMinor: number;
}>;

type ProductCard = Readonly<{
  id: string;
  name: string;
  priceMinor: number;
  imageUrl: string | null;
}>;

function toProductCard(product: Product): ProductCard {
  return {
    id: product.id,
    name: product.name,
    priceMinor: product.currentPriceMinor,
    imageUrl: product.imageUrl,
  };
}
```

Hàm `toProductCard` nhận dữ liệu tường minh, tạo đầu ra tường minh và **không công bố** `internalCostMinor`. Đây là ưu điểm của projection đối với hợp đồng API và quyền tối thiểu.

Tuy nhiên, **không thể chỉ dựa vào việc bỏ một trường ở UI để bảo mật**. Phân quyền và giới hạn trường phải được thực hiện tại ranh giới server/consumer phù hợp; truy vấn nguồn cũng cần tránh tải dữ liệu nhạy cảm không cần thiết khi khả thi.

Các phép chiếu còn có thể:

- đổi tên trường cho hợp đồng bên ngoài;
- đổi định dạng, ví dụ timestamp → chuỗi ISO;
- áp dụng quy tắc hiển thị như ẩn email;
- chuẩn hóa giá trị thiếu thành `null`;
- tổng hợp nhiều trường thành một trạng thái hiển thị.

**Không nên nhúng quy tắc nghiệp vụ dễ thay đổi vào một phép chiếu “chỉ để trình bày” mà không ghi rõ hợp đồng.** Ví dụ tính thuế, chuyển đổi tiền tệ hay chọn tình trạng đơn có thể cần dữ liệu nguồn và chính sách tại thời điểm cụ thể.

## 5. Ví dụ hoàn chỉnh: nhiều góc nhìn từ các quan hệ cùng nguồn

Ví dụ TypeScript sau dùng dữ liệu đã có hợp đồng. Dữ liệu được giữ theo các collection riêng; mỗi hàm dựng view dựa trên trường và quan hệ mà consumer thực sự cần.

### 5.1. Hợp đồng dữ liệu nguồn

```ts
type Customer = Readonly<{
  id: string;
  displayName: string;
  shippingAddress: string;
}>;

type Product = Readonly<{
  id: string;
  name: string;
  currentPriceMinor: number;
}>;

type Order = Readonly<{
  id: string;
  customerId: string;
  createdAtMs: number;
  status: "pending" | "paid" | "shipped" | "cancelled";
}>;

type OrderLine = Readonly<{
  orderId: string;
  productId: string;
  quantity: number;
  salePriceMinor: number; // Giá chốt tại thời điểm bán
}>;

type ShopData = Readonly<{
  customers: ReadonlyArray<Customer>;
  products: ReadonlyArray<Product>;
  orders: ReadonlyArray<Order>;
  lines: ReadonlyArray<OrderLine>;
}>;
```

Ở đây **quan hệ được biểu diễn bằng ID**. Những giá trị như số lượng, đơn giá và timestamp cần được kiểm tra tại ranh giới tạo dữ liệu; các hàm view dưới đây giả định dữ liệu đã hợp lệ, không tự parse lại JSON mỗi lần gọi.

### 5.2. Tạo chỉ mục đọc để tránh tìm tuyến tính lặp lại

Nếu mỗi đơn đều phải quét toàn bộ danh sách sản phẩm để tìm tên, hoặc mỗi lần hiển thị một đơn phải quét mọi dòng hàng, tổng chi phí sẽ tăng nhanh khi số lượng bản ghi lớn. Có thể xây dựng các chỉ mục theo ID và theo quan hệ:

```ts
type ShopIndexes = Readonly<{
  customerById: ReadonlyMap<string, Customer>;
  productById: ReadonlyMap<string, Product>;
  orderById: ReadonlyMap<string, Order>;
  linesByOrderId: ReadonlyMap<string, ReadonlyArray<OrderLine>>;
}>;

function indexById<T extends { id: string }>(
  rows: ReadonlyArray<T>
): Map<string, T> {
  const result = new Map<string, T>();
  for (const row of rows) {
    if (result.has(row.id)) {
      throw new Error("Trùng ID: " + row.id);
    }
    result.set(row.id, row);
  }
  return result;
}

function buildIndexes(data: ShopData): ShopIndexes {
  const linesByOrderId = new Map<string, OrderLine[]>();
  for (const line of data.lines) {
    const group = linesByOrderId.get(line.orderId);
    if (group === undefined) {
      linesByOrderId.set(line.orderId, [line]);
    } else {
      group.push(line);
    }
  }
  return {
    customerById: indexById(data.customers),
    productById: indexById(data.products),
    orderById: indexById(data.orders),
    linesByOrderId,
  };
}
```

Việc tạo chỉ mục tốn khoảng **O(C + P + O + L)** thời gian và bộ nhớ phụ theo số khách, sản phẩm, đơn và dòng hàng, nếu thao tác bảng băm có chi phí trung bình gần hằng số. Đổi lại, tra cứu theo ID và lấy nhóm dòng hàng thường nhanh hơn so với quét lại toàn bộ collection. Các cấu trúc `Map` vẫn cần bộ nhớ và chi phí duy trì; không nên xây dựng lại chúng cho **mỗi dòng hiển thị**.

**Chú ý:** `ReadonlyMap` chỉ hạn chế thao tác mutate qua kiểu TypeScript, không làm `Map` bất biến tại runtime. Các chỉ mục trong ví dụ không tự cập nhật khi thêm/xóa dữ liệu nguồn. Trong hệ thống thật phải tạo lại theo snapshot, cập nhật cùng sự kiện ghi hoặc để database quản lý chỉ mục.

### 5.3. Góc nhìn lịch sử đơn hàng cho khách

```ts
type OrderListRow = Readonly<{
  orderId: string;
  createdAtMs: number;
  status: Order["status"];
  itemCount: number;
  totalMinor: number;
}>;

function orderListForCustomer(
  orders: ReadonlyArray<Order>,
  indexes: ShopIndexes,
  customerId: string
): OrderListRow[] {
  return orders
    .filter((order) => order.customerId === customerId)
    .map((order) => {
      const lines = indexes.linesByOrderId.get(order.id) ?? [];
      const totalMinor = lines.reduce(
        (sum, line) => sum + line.quantity * line.salePriceMinor, 0
      );
      const itemCount = lines.reduce(
        (sum, line) => sum + line.quantity, 0
      );
      return {
        orderId: order.id,
        createdAtMs: order.createdAtMs,
        status: order.status,
        itemCount,
        totalMinor,
      };
    })
    .sort((a, b) =>
      b.createdAtMs - a.createdAtMs ||
      a.orderId.localeCompare(b.orderId)
    );
}
```

Đầu ra chỉ cần ngày, trạng thái, số lượng và tổng tiền; **không có địa chỉ giao hàng, tên sản phẩm hay giá vốn nội bộ**. Tổng tiền lấy từ `salePriceMinor` của từng dòng, **không lấy giá sản phẩm hiện tại**.

Hàm minh họa tạo toàn bộ kết quả rồi sắp xếp. Với lịch sử rất dài, query trên database thường nên **lọc theo customer ID, sắp xếp và phân trang ở phía lưu trữ**, đồng thời chọn chiến lược tính tổng phù hợp. Quan trọng hơn, server phải xác minh người gọi có quyền đọc `customerId` được yêu cầu; việc truyền một ID tùy ý vào hàm không tự cấp quyền truy cập.

### 5.4. Góc nhìn đóng gói đơn hàng cho nhân viên kho

```ts
type PickingLine = Readonly<{
  productId: string;
  productName: string;
  quantity: number;
}>;

type PickingView = Readonly<{
  orderId: string;
  recipient: string;
  shippingAddress: string;
  lines: ReadonlyArray<PickingLine>;
}>;

type LookupResult<T> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; reason: string }>;

function pickingView(
  orderId: string,
  indexes: ShopIndexes
): LookupResult<PickingView> {
  const order = indexes.orderById.get(orderId);
  if (order === undefined) {
    return { ok: false, reason: "Không tìm thấy đơn hàng" };
  }
  const customer = indexes.customerById.get(order.customerId);
  if (customer === undefined) {
    return { ok: false, reason: "Thiếu khách hàng liên kết" };
  }
  const lines = indexes.linesByOrderId.get(order.id) ?? [];
  const items: PickingLine[] = [];
  for (const line of lines) {
    const product = indexes.productById.get(line.productId);
    if (product === undefined) {
      return { ok: false, reason: "Thiếu sản phẩm liên kết" };
    }
    items.push({
      productId: product.id,
      productName: product.name,
      quantity: line.quantity,
    });
  }
  return {
    ok: true,
    value: {
      orderId: order.id,
      recipient: customer.displayName,
      shippingAddress: customer.shippingAddress,
      lines: items,
    },
  };
}
```

Góc nhìn này **đi theo nhiều quan hệ** để tạo dữ liệu mà nhân viên kho có thể sử dụng ngay. Nó không cần mang theo lịch sử thanh toán hoặc thông tin quyền quản trị. Tuy nhiên, địa chỉ giao hàng là dữ liệu nhạy cảm; **phân quyền phải diễn ra trước khi cấp góc nhìn này cho người gọi**. Một phần kết quả có thể cần được che bớt hoặc hết hiệu lực sau khi giao xong.

Ví dụ xử lý quan hệ thiếu bằng kết quả lỗi, thay vì tự đưa giá trị rỗng làm như dữ liệu hợp lệ. Tùy nghiệp vụ, sản phẩm đã xóa có thể phải dùng **tên sản phẩm lịch sử đã lưu trên OrderLine**, chứ không dựa vào Product hiện tại. Hợp đồng dữ liệu nguồn cần được thiết kế theo yêu cầu thực tế đó.

### 5.5. Dùng chung một snapshot cho nhiều góc nhìn

```ts
const data: ShopData = {
  customers: [{
    id: "c-1",
    displayName: "An",
    shippingAddress: "Quận 3, TP.HCM",
  }],
  products: [{
    id: "p-1",
    name: "Sổ ghi chú",
    currentPriceMinor: 9_000,
  }],
  orders: [{
    id: "o-1",
    customerId: "c-1",
    createdAtMs: 1_735_689_600_000,
    status: "paid",
  }],
  lines: [{
    orderId: "o-1",
    productId: "p-1",
    quantity: 2,
    salePriceMinor: 7_000,
  }],
};

const indexes = buildIndexes(data);
const history = orderListForCustomer(
  data.orders, indexes, "c-1"
);
const picking = pickingView("o-1", indexes);

console.log(history[0].totalMinor); // 14000
console.log(picking.ok ? picking.value.lines[0].productName : null);
// "Sổ ghi chú"
```

Cùng nguồn dữ liệu tạo ra **hai kết quả có cấu trúc và mức quyền truy cập khác nhau**. Giá hiện tại 9.000 và giá bán lịch sử 7.000 minh họa sự khác biệt ngữ nghĩa. Dữ liệu trên là ví dụ giả định, không đại diện cho hệ thống bán hàng thực.

## 6. Góc nhìn động, kết quả lưu sẵn và mô hình phục vụ đọc

Không phải truy vấn nào cũng cần giữ một bản view độc lập. Có ba cách phổ biến:

| Cách phục vụ | Cơ chế | Điểm mạnh | Đánh đổi |
|---|---|---|---|
| **Tính khi đọc** | Truy vấn/join/aggregate dữ liệu hiện thời | Không phải đồng bộ bản lưu dẫn xuất riêng | Truy vấn nặng có thể tăng độ trễ |
| **Cache kết quả** | Giữ tạm một kết quả đọc | Giảm truy vấn lặp | Cần TTL/invalidation và quản lý dữ liệu cũ |
| **Materialized view / read model** | Lưu sẵn projection hoặc aggregate, cập nhật theo thay đổi nguồn | Đọc nhanh với workload phù hợp | Thêm chi phí ghi, bộ nhớ và quy trình đồng bộ |

Ví dụ hệ thống báo cáo doanh thu theo ngày có thể truy vấn trực tiếp Order/OrderLine khi số liệu nhỏ. Khi lượng dữ liệu và số lượt truy vấn tăng, có thể duy trì một bảng `DailySales` với `day` và `totalMinor`; nhưng phải định nghĩa:

- Trạng thái đơn nào được tính vào doanh thu?
- Đơn hủy, hoàn tiền hoặc sửa giá phải cộng/trừ lại ra sao?
- Một event gửi trùng có bị cộng hai lần không?
- Dữ liệu đến muộn có cập nhật ngày cũ không?
- Dùng múi giờ nào để xác định “ngày”?
- View được làm mới ngay trong transaction hay cập nhật bất đồng bộ?

Không nên lấy kết quả tổng hợp “nhanh” rồi mặc nhiên xem đó là nguồn sự thật. **Read model thường là dữ liệu dẫn xuất**, có thể xây lại từ nguồn dữ liệu và lịch sử thay đổi nếu thiết kế đủ thông tin.

### CQRS có liên quan nhưng không bắt buộc

**Command Query Responsibility Segregation (CQRS)** là tư duy tách đường xử lý lệnh thay đổi dữ liệu khỏi đường truy vấn. Một hệ CQRS có thể có read model tối ưu cho giao diện và write model tập trung vào bất biến/transaction. Nhưng **tạo DTO hoặc projection không có nghĩa bắt buộc phải dựng CQRS, event sourcing hoặc nhiều database**. Nên chọn mức tách phù hợp với độ phức tạp và tải thực tế.

## 7. Tính nhất quán, phiên bản và thời điểm của góc nhìn

Một trang có thể hiển thị “20 đơn hàng, tổng 5 triệu” nhưng danh sách đơn lại là phiên bản mới hơn thống kê. Điều này xảy ra khi các thành phần của view được tính vào **những thời điểm khác nhau**.

Nếu yêu cầu nghiệp vụ cần kết quả nhất quán, hãy xác định:

1. **Nguồn dữ liệu đã chốt tại mốc nào?** Snapshot/transaction hoặc version nào?
2. **Dữ liệu dẫn xuất được cập nhật đến đâu?** Có offset, event ID hay watermark không?
3. **Độ trễ cho phép là bao nhiêu?** Cần đọc-sau-ghi ngay (read-your-writes) hay chấp nhận vài giây?
4. **Có thể tính lại không?** Khi view hỏng, lạc hậu hoặc đổi schema, có quy trình rebuild?
5. **Khi nào trả về “đang đồng bộ”?** Không nên che giấu dữ liệu lỗi thời bằng một con số trông có vẻ mới.

```mermaid
flowchart LR
    S["Nguồn sự thật / Write model"] -->|"Ghi hợp lệ"| E["Sự kiện thay đổi / CDC"]
    E --> W["Projection worker"]
    W --> R["Read model: Dashboard"]
    C["Consumer"] --> R
    W --> V["Checkpoint / version"]
```

Ở mô hình cập nhật bất đồng bộ, một event có thể đến trễ, gửi lại hoặc đến không theo thứ tự. Worker cần quy tắc **idempotency**, phiên bản và thứ tự để không làm sai view. Nếu yêu cầu giao dịch cần nhất quán tức thời, có thể phải xây dựng view trong transaction hoặc dùng truy vấn trực tiếp trên snapshot nhất quán thay vì đợi luồng bất đồng bộ.

**Vấn đề gắn quyền truy cập:** nếu quyền của người dùng thay đổi, view đã cache trước đó không được tiếp tục cung cấp dữ liệu mà họ không còn được phép xem. Cache key, TTL và invalidation cần xét cả **danh tính, phạm vi quyền và phiên bản dữ liệu**, không chỉ ID của bản ghi.

## 8. Quan hệ nhiều-nhiều, dữ liệu thiếu và quy tắc join

Trong mô hình quan hệ, join không tự bảo đảm “một kết quả cho một thực thể”. Một đơn có nhiều dòng; một sản phẩm nằm trong nhiều đơn; một học viên tham gia nhiều khóa học và một khóa học có nhiều học viên.

Khi tạo view cần quyết định:

- **Một-một:** Có thật sự đúng một bản liên kết không? Nếu không, thiếu hay nhiều là lỗi?
- **Một-nhiều:** Kết quả nên lồng danh sách hay trải phẳng thành nhiều dòng?
- **Nhiều-nhiều:** Có cần bảng liên kết hoặc thông tin thuộc quan hệ (vai trò, thời điểm đăng ký)?
- **Liên kết tùy chọn:** Khi thiếu bản ghi liên quan, trả `null`, bỏ qua, hay báo lỗi?
- **Liên kết bị xóa:** Dùng dữ liệu snapshot lịch sử, tombstone hay từ chối?
- **Thứ tự:** Danh sách lồng nhau có cần sắp xếp ổn định theo một trường cụ thể không?

Ví dụ, thống kê số đơn của khách sau một join Order ↔ OrderLine dễ **đếm trùng đơn** nếu mỗi dòng hàng tạo một hàng kết quả. Cần chọn `COUNT(DISTINCT orderId)`, group-by hoặc đếm trên tập Order phù hợp. Tương tự, phép join nhiều quan hệ một-nhiều có thể làm số hàng tăng theo tích số lượng phần tử liên kết.

Một phép join cũng phải giữ **quyền lọc theo tenant/user**. Nếu ứng dụng đa tenant, chỉ lọc danh sách Order theo tenant mà không lọc một bảng liên kết nhạy cảm có thể tạo đường rò dữ liệu. Hợp đồng view nên nêu rõ điều kiện phạm vi dữ liệu và chính sách phân quyền.

## 9. Chọn cách thực thi từ mẫu truy cập và bố trí bộ nhớ

Góc nhìn logic giống nhau có thể được triển khai rất khác nhau:

| Mẫu truy cập | Triển khai đáng cân nhắc | Điều cần đo |
|---|---|---|
| Đọc một thực thể theo ID | Bảng băm, chỉ mục khóa chính | Độ trễ point lookup, bộ nhớ chỉ mục |
| Đọc các thực thể con theo khóa cha | Chỉ mục theo foreign key, map từ ID sang danh sách | Số phần tử liên quan, chi phí cập nhật nhóm |
| Danh sách có lọc/sắp xếp/phân trang | Query phù hợp, chỉ mục tổ hợp | Bản ghi bị quét, độ trễ p95, kế hoạch truy vấn |
| View tổng hợp đọc rất thường xuyên | Aggregate/materialized view | Chi phí refresh, độ trễ đồng bộ, độ mới |
| Quét một vài trường số qua hàng triệu dòng | SoA, columnar storage, vectorized batch | Cache locality, byte đọc, CPU, cấp phát |
| Mô phỏng ECS với các system dùng component khác nhau | Truy vấn component theo hệ thống, chunk/archetype phù hợp | Chi phí iteration, sync, thay đổi archetype |

### AoS, SoA và các góc nhìn tính toán

Với dữ liệu cấu trúc theo bản ghi (**AoS — Array of Structures**), mỗi thực thể chứa các trường của nó; mô hình này thuận tiện khi consumer thường dùng hầu hết trường của một bản ghi. Với **SoA — Structure of Arrays**, mỗi trường có một dãy riêng; khi tính trung bình hoặc lọc trên hàng triệu giá trị, CPU có thể đọc các mảng số liên tục mà không phải mang theo những trường không liên quan.

Ví dụ một hệ ECS có `Position`, `Velocity`, `Health` và `RenderAppearance`. System chuyển động chỉ cần Position + Velocity; system dựng hình cần Position + RenderAppearance; UI chi tiết có thể cần Health và tên. Từng system tạo một **góc nhìn logic lên những component cần thiết**, còn cách lưu trữ vật lý quyết định mức locality của việc quét. Bố trí theo archetype, sparse set hay SoA đều có đánh đổi; không phải sử dụng ECS là tự động nhanh.

### Batch processing và SIMD

Nếu view cần tổng hợp một dải số lớn, xử lý theo lô có thể giảm chi phí gọi hàm và thuận lợi cho vector hóa/**SIMD** khi phép toán đồng nhất. Nhưng join ngẫu nhiên, nhánh điều kiện phức tạp hoặc truy cập con trỏ rời rạc thường có đặc tính khác. **SoA hoặc typed array không bảo đảm runtime tự phát sinh lệnh SIMD**; cần benchmark và kiểm tra phần thực thi trên nền tảng mục tiêu.

Một view tốt cho danh sách đơn của khách **không nhất thiết** là view tối ưu cho quét doanh thu toàn hệ thống. Có thể duy trì các biểu diễn dẫn xuất khác nhau khi số đo chứng minh giá trị của chúng và cơ chế đồng bộ đủ tin cậy.

## 10. Tránh vấn đề N+1 và dữ liệu truyền quá mức

Một cách hiện thực dễ mắc lỗi là: lấy 100 đơn hàng, rồi với **mỗi đơn** lại gọi database để lấy dòng hàng và khách hàng. Nếu mọi đơn đều cần hai lần truy vấn bổ sung, tổng số lượt truy vấn tăng theo số đơn (**N+1** hoặc nhiều hơn).

Các cách thay thế tùy công nghệ:

- **Batch load:** lấy tất cả dòng hàng có `orderId` trong tập cần hiển thị, sau đó group theo ID.
- **Join/select đúng cột:** để database tối ưu kế hoạch truy vấn, tránh lấy toàn bộ record nếu chỉ cần ít trường.
- **Projection trong query:** tổng hợp số lượng hoặc số tiền khi truy vấn, thay vì tải mọi dòng về ứng dụng.
- **Index theo quan hệ:** tránh quét toàn bộ bảng để tìm con của từng cha.
- **Cache hoặc read model:** phù hợp khi một góc nhìn lặp đi lặp lại, chi phí xây dựng cao và có thể kiểm soát độ mới.

Không nên khẳng định “JOIN luôn tốt hơn nhiều query”. Một join có thể nhân số hàng, làm tăng dữ liệu truyền hoặc khiến kết quả phải giải lặp phức tạp. Tùy dạng quan hệ, batch query và group tại ứng dụng có thể dễ kiểm soát hơn. **Đo số truy vấn, số hàng, byte truyền, độ trễ và cấp phát** thay vì kết luận chỉ từ một cú pháp.

## 11. Quy tắc thiết kế góc nhìn an toàn và dễ tiến hóa

Một góc nhìn dữ liệu là hợp đồng giữa nơi cung cấp và nơi tiêu thụ. Hãy xác định rõ:

| Vấn đề | Câu hỏi thiết kế |
|---|---|
| **Tên và kiểu trường** | Consumer có biết đơn vị đo, giá trị thiếu và ý nghĩa dữ liệu không? |
| **Quyền truy cập** | View có đưa ra trường mà consumer không được phép biết không? |
| **Nguồn giá trị** | Giá trị lấy từ dữ liệu lịch sử hay hiện tại? Có được tính lại không? |
| **Tính mới** | View phản ánh version/snapshot nào? Độ trễ cập nhật có chấp nhận được không? |
| **Quan hệ thiếu** | Trả lỗi, bỏ qua, để null hay dùng dữ liệu lịch sử? |
| **Sắp xếp/phân trang** | Có thứ tự xác định và token/offset phân trang phù hợp không? |
| **Phiên bản hợp đồng** | Khi thêm/đổi trường, consumer cũ có tiếp tục hoạt động được không? |
| **Dữ liệu dẫn xuất** | Có thể tính lại nếu cache bị hỏng hay schema đổi không? |

### Đừng để view trở thành nguồn ghi mập mờ

Nếu consumer sửa `totalMinor` trong một read model, hệ thống chưa chắc biết cần thay đổi những OrderLine nào hoặc tính lại thuế, chiết khấu ra sao. **Đường ghi phải đi qua hợp đồng lệnh hoặc thao tác nghiệp vụ có quyền sở hữu rõ**, chứ không suy ngược bằng cách ghi lại object của view.

Khi cần cập nhật từ giao diện, có thể gửi lệnh như `ChangeOrderStatus` hay `UpdateShippingAddress` với ID, phiên bản dự kiến và quyền truy cập; hệ thống kiểm tra bất biến rồi cập nhật nguồn sự thật. Sau đó view được tính lại hoặc làm mới theo cơ chế đã định.

### View có thể có hợp đồng khác model nguồn

Thay đổi schema nguồn không nhất thiết đòi đổi API nếu adapter vẫn dựng được cùng `OrderListRow`. Đây là lợi ích của việc đặt phép chiếu ở ranh giới: consumer không bị ghép chặt với cách lưu trữ bên dưới. Tuy nhiên, nếu ý nghĩa giá trị thay đổi, ví dụ từ “tổng trước thuế” sang “tổng sau thuế”, phải quản lý thay đổi hợp đồng một cách tường minh.

## 12. Quy trình xây dựng view từng bước

1. **Xác định tác vụ và consumer.** Ghi màn hình, API, system hoặc báo cáo cần phục vụ, quyền truy cập và mục tiêu độ trễ.
2. **Liệt kê các trường thực sự cần.** Phân biệt trường cần hiển thị, cần tính toán và trường nhạy cảm tuyệt đối không được đưa vào view.
3. **Vẽ mối quan hệ và xác định nguồn sự thật.** Khóa chính, khóa ngoại, một-nhiều/nhiều-nhiều, dữ liệu lịch sử và quyền sở hữu ghi.
4. **Định nghĩa hợp đồng đầu ra.** Tên trường, kiểu, đơn vị, trường hợp không tìm thấy, quy tắc thứ tự và độ mới.
5. **Cài đặt phép chiếu/join/tổng hợp.** Tách khỏi I/O khi phù hợp để kiểm thử bằng dữ liệu xác định; không để consumer tự lắp ghép quan hệ tùy tiện ở mỗi nơi.
6. **Bảo vệ ranh giới.** Xác thực dữ liệu vào, phân quyền trước khi cấp view, xử lý dữ liệu quan hệ thiếu và bất biến liên trường.
7. **Chọn tính động hay lưu sẵn.** Chỉ tạo cache/materialized view/read model khi truy vấn lặp hoặc quá nặng và có chiến lược cập nhật cụ thể.
8. **Xác định nhất quán và làm mới.** Snapshot/version, thứ tự sự kiện, idempotency, retry, rebuild và cảnh báo khi độ trễ vượt mức.
9. **Đo và kiểm tra.** So sánh độ trễ p95/p99, số truy vấn, số dòng đọc, cấp phát, bộ nhớ, byte truyền, tỷ lệ cache hit và độ mới; xác minh output vẫn đúng nghiệp vụ.

## 13. Sai lầm thường gặp

**“Một model dữ liệu nên phục vụ mọi consumer.”** Không nhất thiết. Một model chuẩn giúp thống nhất ý nghĩa, nhưng từng view có thể chọn cấu trúc tối ưu cho danh sách, chi tiết, cảnh báo hoặc thống kê.

**“Càng ít trường trả ra thì truy vấn chắc chắn càng nhanh.”** Không luôn đúng. Hệ lưu trữ có thể vẫn phải đọc cả trang/row, thực hiện join hoặc tính toán. Cần xem kế hoạch truy vấn và byte thực tế.

**“Read model là nguồn sự thật mới.”** Không mặc nhiên. Một kết quả dẫn xuất có thể lỗi thời; phải biết cách đồng bộ hoặc xây lại và xác định nơi chốt các quy tắc ghi.

**“Đã phân trang ở UI thì đủ.”** Không. Nếu server tải mọi đơn rồi mới chọn 20 đơn, tải và CPU vẫn có thể quá lớn. Nên phân trang tại nguồn/truy vấn phù hợp.

**“Join luôn giữ một hàng cho mỗi thực thể.”** Sai với quan hệ một-nhiều và nhiều-nhiều; phải xét nhân hàng, group-by và đếm trùng.

**“Dữ liệu đã có ID thì có thể cho mọi người lấy theo ID.”** Sai. ID không phải bằng chứng phân quyền; server phải kiểm tra người gọi và phạm vi tài nguyên trước khi trả view.

**“Có SoA/ECS là mọi góc nhìn đều tối ưu.”** Không. Layout phù hợp cho quét component có thể kém cho truy vấn đơn lẻ. Chọn theo workload và đo kết quả.

## 14. Bài tập tự kiểm tra

### Tình huống A — Hệ thống học tập

Hệ thống có `Student`, `Course`, `Enrollment` và `LessonProgress`. Học viên cần trang “Khóa đang học”, giảng viên cần danh sách tiến độ từng người, bộ phận vận hành cần tổng tỷ lệ hoàn thành theo khóa. Nên tạo những góc nhìn nào?

> **Gợi ý:** Trang học viên lấy enrollment + tên khóa + tiến độ của chính họ; trang giảng viên join enrollment với học viên, tiến độ và quyền quản lý khóa; báo cáo vận hành dùng tổng hợp theo course ID. Không đưa email hoặc dữ liệu riêng tư vào góc nhìn không cần thiết. Nếu báo cáo đắt, cân nhắc read model và chỉ rõ độ trễ.

### Tình huống B — Thay đổi giá sản phẩm

Một sản phẩm có giá hiện tại 120.000, nhưng đơn của tháng trước đã bán với giá 100.000. Báo cáo doanh thu lịch sử nên lấy giá từ Product hay OrderLine?

> **Gợi ý:** Lấy giá đã chốt cho giao dịch, kèm chính sách hoàn tiền/thuế phù hợp. Join với Product hiện tại có thể dùng để lấy tên hoặc phân loại nếu chính sách cho phép, nhưng không tự thay đổi số tiền lịch sử.

### Tình huống C — Giao diện chậm khi tải 200 đơn

Mã server lấy 200 đơn rồi gọi database hai lần cho từng đơn để lấy dòng hàng và khách hàng. Đề xuất cải tiến nhưng không đổi ý nghĩa dữ liệu.

> **Gợi ý:** Đo N+1, batch load theo tập order ID/customer ID, hoặc dùng query/join/projection có chỉ mục thích hợp. Lọc trường, giới hạn số bản ghi và phân trang tại nguồn. So sánh độ trễ/byte trước và sau; không để join nhân hàng làm tính tổng sai.

### Tình huống D — Dashboard không khớp với danh sách

Dashboard hiển thị 50 đơn, nhưng danh sách hiển thị 51 vì read model thống kê cập nhật chậm vài giây. Đây có nhất thiết là lỗi không?

> **Gợi ý:** Tùy hợp đồng độ mới. Nếu yêu cầu nhất quán tức thời, cần cùng snapshot hoặc cơ chế cập nhật đồng bộ. Nếu chấp nhận eventual consistency, nên thể hiện version/thời điểm cập nhật và đảm bảo quy trình làm mới đáng tin cậy.

## Kết luận

**Tạo góc nhìn dữ liệu phù hợp cho từng nhu cầu sử dụng** là chuyển cùng một mô hình quan hệ thành **những kết quả có hợp đồng đúng cho từng consumer**: danh sách, chi tiết, tổng hợp, hành động nghiệp vụ hoặc xử lý theo lô. Ta bắt đầu bằng xác định nguồn sự thật, khóa liên kết, ngữ nghĩa dữ liệu lịch sử, trường cần dùng và quyền truy cập; sau đó chọn phép chiếu, join, aggregate hoặc read model phù hợp. DOP giữ rõ ranh giới dữ liệu–xử lý, hạn chế mutation chia sẻ và giúp kiểm thử phép biến đổi; DOD giúp cân nhắc chỉ mục, batch, SoA, ECS và locality khi cần. **Một góc nhìn tốt phải vừa dễ dùng, đúng nghiệp vụ, an toàn, có độ mới được xác định, vừa đủ hiệu quả cho mẫu truy cập thực tế.**
