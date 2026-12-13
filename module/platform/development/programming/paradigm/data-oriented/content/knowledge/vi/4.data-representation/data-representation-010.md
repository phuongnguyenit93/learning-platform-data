# Lựa chọn biểu diễn theo hợp đồng sử dụng thay vì thói quen

## Mục tiêu

Khi bắt đầu một chức năng, chúng ta thường chọn kiểu dữ liệu theo thói quen: mỗi thực thể là một class, mọi tập hợp là một mảng, mọi trường đều cho vào một đối tượng, hoặc ngược lại, chuyển tất cả sang mảng số để “tối ưu”. Những lựa chọn đó có thể hoạt động với ví dụ nhỏ nhưng nhanh chóng bộc lộ giới hạn khi yêu cầu đọc, cập nhật và xử lý thay đổi.

Trong **Data Oriented Programming**, câu hỏi đi trước cấu trúc dữ liệu là:

> **Dữ liệu phải đáp ứng những hợp đồng sử dụng nào, ai sẽ truy cập nó, thao tác nào diễn ra thường xuyên và sự đúng đắn nào phải được duy trì?**

Bài học thuộc chương **Biểu diễn dữ liệu**. Ta sẽ chọn biểu diễn từ nhu cầu thực tế, bắt đầu bằng dữ liệu đơn hàng, rồi cân nhắc cách tổ chức để đọc một bản ghi, cập nhật một dòng hàng, thống kê theo lô và tận dụng tính cục bộ bộ nhớ. Đây cũng là cách kết nối thiết kế dễ hiểu, hạn chế trạng thái biến đổi với các lựa chọn như **AoS, SoA, ECS, batch processing và SIMD** khi hiệu năng trở thành yêu cầu có căn cứ.

Học xong, bạn cần có thể:

- Viết **hợp đồng sử dụng** trước khi chọn class, object, array, map hay buffer.
- Phân biệt **mô hình dữ liệu nghiệp vụ**, **biểu diễn cho truy vấn**, **biểu diễn cho xử lý nhanh** và **biểu diễn trao đổi dữ liệu**.
- Lựa chọn kiểu cấu trúc dựa trên phép toán, tần suất, độ lớn và quy tắc bất biến, thay vì một quy tắc “dùng cấu trúc X cho mọi trường hợp”.
- Nhận biết chi phí chuyển đổi, đồng bộ nhiều bản biểu diễn, sao chép, quyền sở hữu và giới hạn của các cấu trúc số.
- Chứng minh nhiều biểu diễn vẫn cho cùng một kết quả nghiệp vụ trước khi so sánh hiệu năng.

## 1. “Hợp đồng sử dụng” gồm những gì?

Một hợp đồng sử dụng là tập điều kiện mà dữ liệu và cách truy cập phải đáp ứng. Nó rộng hơn định nghĩa kiểu trong ngôn ngữ lập trình.

| Thành phần hợp đồng | Câu hỏi cần trả lời | Ví dụ với đơn hàng |
| --- | --- | --- |
| **Ngữ nghĩa** | Một trường nghĩa là gì, đơn vị đo và quy tắc nào đúng? | `unitPriceVnd` là giá của dòng hàng tại thời điểm lập đơn; số tiền dùng VND |
| **Cấu trúc và bất biến** | Trường nào bắt buộc, giá trị nào không hợp lệ? | `quantity` là số nguyên dương; mỗi `lineId` duy nhất trong đơn |
| **Phép đọc** | Đọc theo ID, quét toàn tập, lọc theo trạng thái hay tra cứu theo khách? | Trang chi tiết tìm một `orderId`; báo cáo quét các đơn `paid` |
| **Phép ghi** | Sửa một trường hay tạo phiên bản mới? Ai có quyền ghi? | Bộ xử lý lệnh thay số lượng; báo cáo chỉ đọc |
| **Quy mô và tần suất** | Có bao nhiêu phần tử, đọc bao nhiêu lần và trên môi trường nào? | Vài nghìn đơn trên giao diện, hàng triệu dòng trong lô tổng hợp |
| **Tính nhất quán** | Các nơi đọc cần cùng phiên bản, cùng thứ tự hay cập nhật tức thời? | Báo cáo phải sử dụng một snapshot nhất quán |
| **Tích hợp** | Dữ liệu đi qua JSON, cơ sở dữ liệu, worker hay API nào? | JSON trả về dữ liệu thuần; `Map` dùng nội bộ cho tra cứu |

**Hợp đồng ngữ nghĩa luôn đứng trước tối ưu bố trí.** Nếu đơn giá là giá tại thời điểm bán, chỉ chuyển sang một cột giá sản phẩm hiện tại để tiết kiệm bộ nhớ sẽ làm sai báo cáo lịch sử. Dù truy cập nhanh đến đâu, kết quả sai vẫn là một thiết kế không đạt yêu cầu.

### Tình huống xuyên suốt

Một hệ thống bán hàng cần phục vụ bốn nhu cầu:

1. Mở chi tiết một đơn theo mã đơn, bao gồm những dòng hàng bên trong.
2. Thay số lượng một dòng hàng sau khi kiểm tra lệnh cập nhật.
3. Thống kê tổng giá trị đơn đã thanh toán.
4. Khi dữ liệu đủ lớn, chạy nhiều lượt phân tích trên số lượng và đơn giá.

Hãy ghi rõ các giả định của ví dụ:

- Trạng thái `paid` được tính vào **chỉ số giá trị đơn đã thanh toán trong ví dụ**; `pending` và `cancelled` không được tính. Đây không phải quy tắc ghi nhận doanh thu kế toán.
- Một đơn chứa một hoặc nhiều dòng hàng. Giá trị dòng bằng `quantity × unitPriceVnd`; giá trị đơn bằng tổng các dòng. Chưa xét thuế, vận chuyển, hoàn tiền, chiết khấu hay ngoại tệ.
- Giá tiền là số nguyên đơn vị **đồng Việt Nam**. Trong JavaScript, cả phép nhân và tổng tích lũy phải nằm trong giới hạn `Number.isSafeInteger`; ứng dụng có giá trị lớn cần kiểu số phù hợp hơn.
- `lineId` là duy nhất trong phạm vi một đơn, `id` là duy nhất trong tập đơn. Các ràng buộc này phải được kiểm tra khi nhận dữ liệu, không suy ra chỉ từ khai báo TypeScript.

## 2. Biểu diễn gốc theo ý nghĩa nghiệp vụ

Đối với một trang chi tiết cần mọi dòng hàng, dạng **đối tượng chứa mảng các dòng** là cách biểu diễn tự nhiên và dễ đọc:

```ts
type OrderStatus = "pending" | "paid" | "cancelled";

type OrderLine = Readonly<{
  lineId: string;
  sku: string;
  quantity: number;
  unitPriceVnd: number;
}>;

type Order = Readonly<{
  id: string;
  customerId: string;
  status: OrderStatus;
  lines: readonly OrderLine[];
}>;

const orders: readonly Order[] = [
  {
    id: "O-301",
    customerId: "C-01",
    status: "paid",
    lines: [
      { lineId: "L-1", sku: "P-01", quantity: 2, unitPriceVnd: 150_000 },
      { lineId: "L-2", sku: "P-02", quantity: 1, unitPriceVnd: 80_000 },
    ],
  },
  {
    id: "O-302",
    customerId: "C-02",
    status: "pending",
    lines: [
      { lineId: "L-3", sku: "P-03", quantity: 1, unitPriceVnd: 250_000 },
    ],
  },
  {
    id: "O-303",
    customerId: "C-01",
    status: "paid",
    lines: [
      { lineId: "L-4", sku: "P-04", quantity: 3, unitPriceVnd: 120_000 },
    ],
  },
  {
    id: "O-304",
    customerId: "C-03",
    status: "paid",
    lines: [
      { lineId: "L-5", sku: "P-05", quantity: 1, unitPriceVnd: 200_000 },
    ],
  },
];
```

Bản ghi `Order` gom các trường có **cùng ngữ nghĩa và vòng đời**. Mỗi `OrderLine` giữ `unitPriceVnd` đã chốt cho chính dòng hàng; thay giá trong danh mục sản phẩm sau này sẽ không làm biến động đơn hàng lịch sử.

| Đơn | Trạng thái | Giá trị từng dòng (VND) | Giá trị đơn (VND) | Tính vào báo cáo? |
| --- | --- | --- | ---: | --- |
| O-301 | paid | 2 × 150.000; 1 × 80.000 | **380.000** | Có |
| O-302 | pending | 1 × 250.000 | 250.000 | Không |
| O-303 | paid | 3 × 120.000 | **360.000** | Có |
| O-304 | paid | 1 × 200.000 | **200.000** | Có |
| **Tổng được tính** | | | **940.000** | 3 đơn |

Một hàm tính trên dữ liệu thuần:

```ts
function orderAmountVnd(order: Order): number {
  let total = 0;

  for (const line of order.lines) {
    const lineAmount = line.quantity * line.unitPriceVnd;
    if (!Number.isSafeInteger(lineAmount)) {
      throw new Error("Giá trị dòng vượt giới hạn số nguyên an toàn");
    }

    total += lineAmount;
    if (!Number.isSafeInteger(total)) {
      throw new Error("Giá trị đơn vượt giới hạn số nguyên an toàn");
    }
  }

  return total;
}

function sumPaidOrdersVnd(data: readonly Order[]): number {
  let total = 0;

  for (const order of data) {
    if (order.status !== "paid") continue;

    total += orderAmountVnd(order);
    if (!Number.isSafeInteger(total)) {
      throw new Error("Tổng báo cáo vượt giới hạn số nguyên an toàn");
    }
  }

  return total;
}

console.log(sumPaidOrdersVnd(orders)); // 940000
```

Các hàm không thay đổi dữ liệu được truyền vào. `Readonly` và `readonly OrderLine[]` chỉ giúp thể hiện và kiểm tra hợp đồng ở **thời điểm biên dịch**; chúng không tự đóng băng các đối tượng JavaScript ở runtime. Khi dữ liệu đến từ API, cần kiểm tra sự tồn tại, kiểu, giới hạn và tính duy nhất của các trường trước khi coi chúng là `Order` hợp lệ.

**Lựa chọn ban đầu:** biểu diễn lồng nhau này phù hợp với thao tác “lấy một đơn và hiển thị các dòng của nó”, vì tất cả thông tin cần thiết nằm cùng một cây dữ liệu, không phải phối ghép từ nhiều bảng hay bộ đệm.

## 3. Một nhu cầu mới có thể đòi hỏi một biểu diễn khác

Trang chi tiết cần một đối tượng đơn đầy đủ. Nhưng chức năng **tìm đơn hàng theo `id`** cần truy vấn trực tiếp, không nhất thiết quét mảng mỗi lần:

```ts
function indexOrdersById(data: readonly Order[]): ReadonlyMap<string, Order> {
  const index = new Map<string, Order>();

  for (const order of data) {
    if (index.has(order.id)) {
      throw new Error(`Trùng mã đơn hàng: ${order.id}`);
    }
    index.set(order.id, order);
  }

  return index;
}

const ordersById = indexOrdersById(orders);
console.log(ordersById.get("O-303")?.customerId); // C-01
```

Với `n` đơn, một lượt tìm bằng `find` trên mảng có độ phức tạp **O(n)** ở trường hợp xấu nhất. Tạo index cần khoảng **O(n)** thời gian và bộ nhớ bổ sung; thao tác `Map.get` có chi phí **kỳ vọng O(1)** trong điều kiện thông thường. Nếu người dùng chỉ tìm một lần trên vài đơn, chi phí xây index có thể không cần thiết. Nếu trang tìm kiếm lặp đi lặp lại, index có thể hợp lý.

Điểm cần làm rõ:

- `Map<string, Order>` ở trên là **bản biểu diễn bổ sung**: các giá trị vẫn trỏ đến những đối tượng `Order` đã có. Nó không tự sao chép hay làm dữ liệu bất biến.
- `ReadonlyMap` giúp người dùng API được kiểm tra kiểu tránh gọi `set`/`delete` qua tham chiếu đó; không chống lại một bí danh có quyền ghi hoặc mã JavaScript runtime.
- Nếu tập `orders` được thay bằng phiên bản mới, index cũ cũng phải **được xây lại hoặc cập nhật có kiểm soát**. Dùng một index cũ với dữ liệu mới tạo ra lỗi nhất quán.
- `Map` không phải dạng trao đổi JSON thông thường; khi trả API, cần chuyển về đối tượng hoặc mảng theo hợp đồng API.

**Không có mâu thuẫn khi một miền nghiệp vụ dùng nhiều biểu diễn**: mảng `Order[]` thuận tiện để duyệt, `Map` thuận tiện để tra cứu, còn dạng JSON thuận tiện để gửi qua mạng. Mỗi dạng phục vụ một hợp đồng cụ thể.

### Tránh nhầm dữ liệu lưu trữ với dữ liệu hiển thị

Ví dụ API chi tiết đơn có thể chỉ cần các trường hiện tại:

```ts
function toOrderDetail(order: Order) {
  return {
    orderId: order.id,
    status: order.status,
    items: order.lines.map(({ sku, quantity, unitPriceVnd }) => ({
      sku,
      quantity,
      unitPriceVnd,
    })),
    amountVnd: orderAmountVnd(order),
  };
}

console.log(toOrderDetail(orders[0]!));
// orderId: "O-301", status: "paid", items: [...], amountVnd: 380000
```

`toOrderDetail` là một **phép chiếu dữ liệu**: nó tạo dạng phù hợp với hợp đồng của bên nhận. Bên nhận không cần biết `lineId` hoặc cấu trúc `Map` nội bộ nếu những thông tin đó không nằm trong hợp đồng API. Mặt khác, nếu giao diện cần thao tác trên từng dòng, phải đưa một định danh dòng ổn định vào API thay vì dựa vào vị trí mảng có thể thay đổi.

## 4. Hợp đồng cập nhật quyết định cách biểu diễn và chia sẻ

Một màn hình chỉ đọc và một màn hình chỉnh sửa có yêu cầu khác nhau. Cả hai có thể sử dụng `Order`, nhưng cần thống nhất **ai được quyền ghi**, dữ liệu nào là snapshot và có thể giữ những tham chiếu nào.

Ví dụ hàm cập nhật **trả về một đơn mới**:

```ts
function withLineQuantity(
  previous: Order,
  lineId: string,
  nextQuantity: number
): Order {
  if (!Number.isSafeInteger(nextQuantity) || nextQuantity <= 0) {
    throw new Error("Số lượng phải là số nguyên dương an toàn");
  }

  if (!previous.lines.some((line) => line.lineId === lineId)) {
    throw new Error("Không tìm thấy dòng hàng");
  }

  return {
    ...previous,
    lines: previous.lines.map((line) =>
      line.lineId === lineId
        ? { ...line, quantity: nextQuantity }
        : line
    ),
  };
}

const changed = withLineQuantity(orders[0]!, "L-1", 4);

console.log(orderAmountVnd(orders[0]!)); // 380000
console.log(orderAmountVnd(changed));    // 680000
```

Hàm tạo đối tượng đơn mới, mảng dòng mới và đối tượng dòng mới tại vị trí thay đổi. Những dòng **không thay đổi** có thể được dùng lại theo tham chiếu, miễn là tất cả bên sử dụng tuân thủ hợp đồng không sửa dữ liệu dùng chung. Đây là cách **chia sẻ cấu trúc có kiểm soát**; không phải sao chép sâu toàn bộ dữ liệu.

Nếu một lớp khác đang giữ tham chiếu tới một dòng hàng cũ và sửa `quantity` qua tham chiếu mutable, cả hai phiên bản có thể bị ảnh hưởng. Do đó, quyết định dùng biểu diễn bất biến phải đi cùng cơ chế quyền sở hữu và quy tắc xuất dữ liệu. `const`, `Readonly<T>`, spread ở cấp ngoài hoặc `Object.freeze` nông đều không thay thế cho phân tích bí danh tham chiếu.

| Trường hợp | Biểu diễn và chính sách nên cân nhắc |
| --- | --- |
| Giao diện sửa một đơn rồi cho phép hủy | Một bản nháp riêng, thay đổi có kiểm soát, không sửa trực tiếp đối tượng lưu trữ |
| Nhiều màn hình chỉ đọc cùng một snapshot | Có thể chia sẻ các đối tượng bất biến theo hợp đồng |
| Tác vụ xử lý rất lớn, có một writer độc quyền | Có thể sửa tại chỗ trong bộ đệm riêng để giảm sao chép |
| Hai dịch vụ cùng cập nhật tồn kho | Cần kiểm soát cập nhật nguyên tử ở nguồn có thẩm quyền; clone một object cục bộ không đủ |

Mục tiêu của Data Oriented Programming là **làm rõ trạng thái, ranh giới và luồng biến đổi**, chứ không cấm tuyệt đối mọi biến cục bộ hoặc mọi thao tác sửa tại chỗ. Một vòng lặp ghi vào bộ đệm do chính nó sở hữu vẫn có thể dễ lý giải và hiệu quả.

## 5. Đổi yêu cầu truy cập: quét nhiều dòng hàng với AoS và SoA

Các `Order` lồng nhau ở mục 2 là cách biểu diễn gần với **Array of Structures (AoS)**: dữ liệu được nhóm theo từng đơn và từng dòng. Nếu báo cáo chỉ cần số lượng, đơn giá và cờ đã thanh toán, việc duyệt nhiều đối tượng có thể kém phù hợp hơn cách sắp các trường tương tự cạnh nhau trong bộ nhớ.

**Structure of Arrays (SoA)** chuyển phép nhìn từ “từng dòng hàng có những trường nào?” sang “toàn bộ số lượng nằm ở đâu, toàn bộ đơn giá nằm ở đâu?”. Đây là một biểu diễn **phục vụ phép quét**, không phải một thay thế tự động cho mô hình nghiệp vụ.

```text
AoS (logic):   [line 1: quantity, price, paid]
               [line 2: quantity, price, paid]
               [line 3: quantity, price, paid] ...

SoA (logic):   quantity  -> [2, 1, 1, 3, 1]
               priceVnd  -> [150000, 80000, 250000, 120000, 200000]
               paidFlag  -> [1, 1, 0, 1, 1]
```

Mỗi vị trí `i` trong ba cột phải đại diện cho **cùng một dòng hàng**. Trong ví dụ này, cờ `paidFlag` được lặp lại cho mỗi dòng thuộc đơn đã thanh toán. Để trả lời báo cáo tổng tiền, phép chiếu không cần giữ `id`, `customerId` hay `sku`; nếu cần báo cáo theo khách, phải bổ sung mã khách hoặc một mapping tương ứng.

### Tạo biểu diễn cột từ dữ liệu đã kiểm tra

```ts
type RevenueColumns = Readonly<{
  quantity: Float64Array;
  unitPriceVnd: Float64Array;
  paidFlag: Uint8Array;
}>;

function toRevenueColumns(data: readonly Order[]): RevenueColumns {
  const lineCount = data.reduce(
    (count, order) => count + order.lines.length,
    0
  );

  const quantity = new Float64Array(lineCount);
  const unitPriceVnd = new Float64Array(lineCount);
  const paidFlag = new Uint8Array(lineCount);

  let i = 0;
  for (const order of data) {
    for (const line of order.lines) {
      quantity[i] = line.quantity;
      unitPriceVnd[i] = line.unitPriceVnd;
      paidFlag[i] = order.status === "paid" ? 1 : 0;
      i++;
    }
  }

  return { quantity, unitPriceVnd, paidFlag };
}

function sumRevenueColumns(data: RevenueColumns): number {
  const n = data.quantity.length;

  if (
    data.unitPriceVnd.length !== n ||
    data.paidFlag.length !== n
  ) {
    throw new Error("Các cột phải có cùng số phần tử");
  }

  let total = 0;
  for (let i = 0; i < n; i++) {
    if (data.paidFlag[i] !== 1) continue;

    const value = data.quantity[i]! * data.unitPriceVnd[i]!;
    if (!Number.isSafeInteger(value)) {
      throw new Error("Giá trị dòng không an toàn");
    }

    total += value;
    if (!Number.isSafeInteger(total)) {
      throw new Error("Tổng báo cáo không an toàn");
    }
  }

  return total;
}

const revenueColumns = toRevenueColumns(orders);
console.log(sumRevenueColumns(revenueColumns)); // 940000
console.log(sumPaidOrdersVnd(orders));           // 940000
```

**Điều kiện quan trọng:** `toRevenueColumns` giả định đầu vào đã được kiểm tra để `quantity` và `unitPriceVnd` là số nguyên an toàn, không âm (với số lượng phải lớn hơn 0), còn `lines` là mảng hợp lệ. `Float64Array` lưu chính xác các số nguyên trong miền **safe integer** của JavaScript, nhưng không tự xác minh dữ liệu đúng nghiệp vụ. Trong ví dụ này chọn `Float64Array` cho cả số lượng và giá để tránh việc `Uint32Array` âm thầm ép/tràn giá trị khi số lượng nằm ngoài giới hạn 32 bit.

`toRevenueColumns` phải duyệt qua các đơn để đếm số dòng rồi thêm một lượt để điền cột. Với `n` đơn và `m` dòng hàng, thời gian chuyển đổi là **O(n + m)**, thêm **O(m)** bộ nhớ cho ba mảng. Khi chỉ cần một báo cáo duy nhất, chuyển đổi có thể khiến tổng thời gian **lâu hơn** phép quét AoS trực tiếp. Nếu một tập dữ liệu được quét nhiều lần để tính nhiều chỉ số, cách tổ chức cột mới có cơ hội phát huy lợi ích.

Bộ nhớ chứa phần tử số trong ba `TypedArray` ở trên xấp xỉ **8 + 8 + 1 = 17 byte cho mỗi dòng** (không tính chi phí quản lý buffer, đối tượng và căn chỉnh); số này chỉ mô tả dữ liệu số của **phép chiếu** chứ không phải toàn bộ bộ nhớ lưu đơn hàng.

### Tại sao bố trí cột có thể nhanh?

CPU thường lấy dữ liệu theo từng khối cache. Quét liên tục các phần tử số của cùng một mảng có khả năng tận dụng cache hiệu quả. Với AoS dưới dạng nhiều đối tượng JavaScript, một vòng lặp có thể phải theo các tham chiếu đến nhiều vùng nhớ; chi phí thực tế phụ thuộc cách runtime tối ưu cấu trúc đối tượng.

Bảng cân nhắc:

| Tiêu chí | AoS / object lồng nhau | SoA / các cột số |
| --- | --- | --- |
| Xem hoặc chỉnh một đơn đầy đủ | Thuận tiện | Phải dựng lại đơn từ nhiều cột và mapping |
| Quét nhiều lần trên ít trường | Có thể phải duyệt nhiều đối tượng | Thích hợp để thử tối ưu truy cập tuần tự |
| Duy trì `id`, khách, nhiều dòng, trạng thái | Rõ ràng trong cùng cây dữ liệu | Cần cột/mapping và bất biến căn chỉnh |
| Đổi trạng thái hoặc thêm/xóa dòng | Tương đối dễ biểu đạt | Phải cập nhật đồng bộ các cột |
| Chuyển từ API JSON | Gần với dữ liệu trao đổi | Cần một bước chiếu và cấp phát |
| Làm việc với SIMD | Không tự nhiên cho phép toán trên cột số | Có thể thuận lợi hơn nếu công cụ/runtime hỗ trợ |

**Không suy ra rằng SoA luôn nhanh hơn AoS.** Hiệu quả còn tùy kích thước, số lần quét, nhánh điều kiện, JIT, cấp phát, chi phí chuyển đổi và nền tảng chạy. Khẳng định có tối ưu cần được kiểm chứng bằng benchmark đại diện.

### Cẩn thận với “view” và quyền sở hữu buffer

Một `TypedArray` có thể có nhiều view nhìn vào cùng bộ nhớ:

```ts
const data = new Float64Array([10, 20, 30, 40]);
const view = data.subarray(1, 3);

view[0] = 99;
console.log(data[1]); // 99: subarray không sao chép

const isolated = data.slice(1, 3);
isolated[0] = 77;
console.log(data[1]); // 99: TypedArray.slice sao chép phần tử
```

Bởi vậy, quyền ghi không chỉ gắn với tên biến `data`; phải xét ai giữ **view** và **ArrayBuffer** phía dưới. Chia vùng xử lý theo lô có thể dùng view cho từng đoạn không chồng lấn. Nếu dữ liệu được ghi từ nhiều worker trên bộ nhớ chia sẻ, cần các quy tắc đồng bộ phù hợp. `Readonly<RevenueColumns>` không làm phần tử `TypedArray` bất biến ở runtime.

## 6. Khi nào phải nghĩ đến ECS, batch và SIMD?

**ECS (Entity–Component–System)** thường phù hợp với game hoặc mô phỏng: rất nhiều thực thể dùng chung một tập component, và các system đọc/ghi một số component nhất định. Chẳng hạn một system chỉ cần vị trí và vận tốc có thể quét cột `Position` và `Velocity` mà không đọc tên, hình ảnh hay lịch sử của mỗi entity.

```text
Entity ID    Position    Velocity    Health
    1        (2, 3)      (1, 0)        90
    2        (4, 6)      (0, 1)        75
    3        (8, 1)     (-1, 0)       100

MovementSystem: đọc Position + Velocity, ghi Position
HealthSystem:   đọc và cập nhật Health theo quy tắc riêng
```

ECS là một **cách tổ chức thành phần và hệ thống** có thể cho phép lưu dữ liệu thân thiện với cache. Nó không phải công thức áp dụng cho mọi hệ thống bán hàng: nếu biểu diễn đơn hàng theo ECS làm các thao tác nghiệp vụ phức tạp hơn mà không đem lại lợi ích đo được, ta nên giữ mô hình đơn giản.

**Batch processing** phù hợp khi các phép xử lý có thể gom thành lô hoặc luồng nhiều bản ghi. Ví dụ, đọc 10.000 dòng một lượt từ nguồn dữ liệu, kiểm tra, tính tổng cục bộ rồi hợp nhất kết quả. Hợp đồng batch cần nói rõ lô có thể chạy lại hay không, có được đếm trùng không và dữ liệu phải nhất quán ở thời điểm nào.

**SIMD (Single Instruction, Multiple Data)** cho phép thực hiện một phép tính trên nhiều phần tử trong các làn xử lý. Các cột số liên tiếp thường thuận lợi hơn cho vector hóa, nhưng việc dùng `TypedArray` trong TypeScript **không bảo đảm** JavaScript engine sẽ phát lệnh SIMD. Cần xét công cụ, môi trường chạy, kiểu dữ liệu và đo kết quả thực tế.

Ba lựa chọn này có một điểm chung: **hợp đồng truy cập xác định biểu diễn hữu ích**. Không cần chuyển sang ECS, SIMD hay xử lý theo lô chỉ để “theo đúng phong cách”.

## 7. Quy trình lựa chọn một cách có thể kiểm chứng

Để tránh quyết định theo sở thích, có thể dùng một quy trình ngắn với đầu ra rõ ràng.

### Bước 1 — Liệt kê việc thực sự cần làm với dữ liệu

Thay cho yêu cầu mơ hồ “xử lý đơn hàng nhanh”, hãy ghi các thao tác và khối lượng dự kiến:

| Thao tác | Đầu vào cần đọc | Tần suất ví dụ | Yêu cầu quyết định |
| --- | --- | --- | --- |
| Chi tiết đơn theo ID | ID, trạng thái, dòng hàng | Nhiều lần khi người dùng thao tác | Cần tìm một đơn nhanh và đủ dữ liệu |
| Sửa số lượng dòng | ID đơn, `lineId`, quantity | Khi người dùng gửi lệnh | Không làm thay đổi snapshot đang được reader dùng |
| Tổng đơn `paid` | Status, quantity, price | Một vài lần cho dashboard | Kết quả chính xác, đúng phiên bản |
| Phân tích nhiều chỉ số trên dòng | Cột số của hàng triệu dòng | Rất nhiều lượt | Đo khả năng quét, cache và chi phí dựng dữ liệu |

*Tần suất trong bảng là tình huống giả định, không phải số liệu benchmark.*

### Bước 2 — Ghi các bất biến và ranh giới trách nhiệm

Phải mô tả rõ đơn vị tiền, ý nghĩa trạng thái, tính duy nhất ID, quyền ghi, phiên bản dữ liệu và khả năng thay đổi schema. Đối với `TypedArray`, cần ghi thêm các cột căn chỉnh theo chỉ số, giới hạn miền giá trị và quyền sở hữu buffer.

### Bước 3 — Chọn biểu diễn tối thiểu đủ đáp ứng hợp đồng

Một thiết kế có thể bắt đầu từ `readonly Order[]` vì dễ kiểm tra và hiển thị, thêm `Map` khi thực sự có nhiều truy vấn ID, rồi chiếu thành SoA ở ranh giới xử lý phân tích nếu cần. Đừng đưa mọi trường vào mọi phép chiếu “để dùng sau”; mỗi trường thêm vào làm tăng chi phí, phụ thuộc và khả năng không nhất quán.

```mermaid
flowchart TD
    A["Dữ liệu API/DB"] --> B["Kiểm tra & chuẩn hóa"]
    B --> C["Bản ghi Order trong miền nghiệp vụ"]
    C --> D["Chi tiết JSON theo hợp đồng API"]
    C --> E["Index Map theo ID khi tra cứu thường xuyên"]
    C --> F["Phép chiếu cột để quét số liệu"]
    C --> G["Hàm biến đổi tạo phiên bản mới"]
    F --> H["Thống kê / batch / phép tính số"]
```

Các nhánh là **những biểu diễn phục vụ các trường hợp sử dụng**. Nếu duy trì nhiều bản dưới dạng cache lâu sống, phải quy định lúc nào tái dựng hoặc vô hiệu hóa chúng để tránh dùng dữ liệu cũ.

### Bước 4 — Kiểm chứng ngữ nghĩa trước hiệu năng

Trước khi tối ưu, hãy dùng cùng tập đầu vào cho hai cách tính:

```ts
const fromObjects = sumPaidOrdersVnd(orders);
const fromColumns = sumRevenueColumns(toRevenueColumns(orders));

if (fromObjects !== fromColumns) {
  throw new Error("Hai biểu diễn cho kết quả khác nhau");
}
```

Cần thêm trường hợp biên: mảng rỗng, đơn không có trạng thái `paid`, nhiều dòng trong một đơn, ID trùng, số lượng hoặc đơn giá không hợp lệ, tổng vượt giới hạn số nguyên an toàn và sự thay đổi phiên bản khi reader còn giữ snapshot. Với dữ liệu phát sinh nhiều quy mô, so sánh kết quả trước/sau phép chuyển đổi để phát hiện lỗi căn chỉnh cột.

### Bước 5 — Đo tổng chi phí thực sự

Một phép so sánh hữu ích đo cả:

- **Thời gian chuyển đổi** từ nguồn dữ liệu thực sang biểu diễn mới.
- **Thời gian xử lý** từng truy vấn và số lần truy vấn được thực hiện.
- **Bộ nhớ tăng thêm**, số đối tượng/buffer phát sinh và áp lực garbage collector.
- **Chi phí cập nhật/đồng bộ**, đặc biệt nếu cùng dữ liệu tồn tại trong `Order[]`, `Map` và SoA.
- **Khả năng bảo trì**: độ phức tạp thêm vào có phù hợp với lợi ích đo được không?

Nên thử với kích thước và kiểu phân bố dữ liệu đại diện, chạy sau khi môi trường đã khởi động, thực hiện nhiều lượt và so sánh trên cùng điều kiện. Việc chỉ đo một vòng `for` trên dữ liệu đã nằm sẵn trong SoA sẽ bỏ sót chi phí chuyển đổi nếu ứng dụng thực luôn nhận JSON.

## 8. Các dấu hiệu lựa chọn theo thói quen

| Dấu hiệu | Vì sao có thể sai | Cách đặt lại câu hỏi |
| --- | --- | --- |
| “Mọi thứ đều là class có method” | Trộn hành vi, dữ liệu và vòng đời; tăng số đối tượng có thể phải truy cập | Người dùng thực sự cần những thao tác nào? Hàm thuần và record có đủ không? |
| “Chỉ dùng mảng vì đơn giản” | Tìm ID lặp lại có thể phải quét toàn bộ | Tần suất tra cứu có xứng đáng tạo một index không? |
| “Cứ dùng Map vì O(1)” | Tốn bộ nhớ, xây và duy trì index; không thuận tiện cho mọi API | Có bao nhiêu lượt tra cứu và nguồn dữ liệu thay đổi bao lâu một lần? |
| “Copy sâu mọi thứ để an toàn” | Tăng cấp phát, phá chia sẻ cấu trúc cần thiết | Ai thật sự có quyền sửa và reader cần snapshot đến cấp nào? |
| “SoA luôn nhanh hơn AoS” | Có chi phí chuyển đổi, khó cập nhật từng bản ghi, dễ lệch cột | Luồng thực có nhiều phép quét số lặp lại hay không? |
| “Dùng ECS/SIMD là hiện đại” | Tăng độ phức tạp mà có thể không hỗ trợ tác vụ chính | Có mẫu truy cập và kết quả đo nào chứng minh lợi ích? |
| “Một mô hình dùng cho cả DB, API và UI” | Các ranh giới cần trường, kiểu và vòng đời khác nhau | Cần phép chiếu riêng ở mỗi ranh giới nào? |

## 9. Bài tập vận dụng

**Bài 1 — Chọn biểu diễn theo tác vụ.** Dữ liệu có 50.000 đơn và một trang tìm kiếm nhận `orderId` liên tục. Hãy so sánh việc giữ mảng `Order[]` với xây thêm `Map<string, Order>`. Mô tả thời điểm xây lại index nếu đơn được cập nhật. Không cần benchmark để giải thích sự khác nhau về độ phức tạp, nhưng cần phép đo để quyết định tối ưu trong sản phẩm.

**Bài 2 — Giữ đúng ngữ nghĩa.** Danh mục sản phẩm `P-01` đổi giá từ 150.000 sang 170.000 đồng sau khi đơn O-301 thanh toán. Nếu lưu đơn hàng chỉ chứa `sku` và `quantity`, rồi lấy giá từ danh mục hiện tại khi báo cáo, kết quả sẽ sai thế nào? Hãy xác định nơi nên lưu đơn giá lịch sử.

**Bài 3 — Mở rộng phép chiếu.** Yêu cầu mới là **tổng tiền đơn `paid` theo `customerId`**. Biểu diễn `RevenueColumns` hiện tại có đủ không? Thiết kế cột mã khách hoặc bảng ánh xạ để giữ quan hệ với từng dòng. Nêu điều kiện căn chỉnh và thử với dữ liệu mẫu: **C-01 = 740.000 VND**, **C-03 = 200.000 VND**.

**Bài 4 — Quyền sở hữu dữ liệu.** Một tác vụ thống kê nhận `subarray(0, 100)` của cột số lượng, tác vụ khác nhận `subarray(50, 150)` và cả hai đều ghi. Hãy chỉ ra khoảng chồng lấn và đề xuất phân vùng không chồng lấn hoặc một bước phối hợp cập nhật. Giải thích vì sao `const` không ngăn lỗi này.

**Bài 5 — Ước lượng chi phí.** Một bộ dữ liệu có 2 triệu dòng. Phép chiếu gồm hai `Float64Array` và một `Uint8Array`, không tính overhead. Tính dung lượng phần tử: `2.000.000 × 17 = 34.000.000` byte (xấp xỉ **32,4 MiB**). Hãy thảo luận khi nào phần bộ nhớ này đáng đổi lấy khả năng quét nhanh hơn và khi nào chi phí dựng cột có thể lớn hơn lợi ích.

## Ghi nhớ

**Biểu diễn dữ liệu là một quyết định theo hợp đồng sử dụng.** Bắt đầu bằng ngữ nghĩa và bất biến, sau đó xem **ai đọc, ai ghi, cần truy cập gì, bao nhiêu lần và ở quy mô nào**. Record lồng nhau, `Map`, JSON, AoS, SoA hay các component ECS đều có chỗ đứng khi phục vụ đúng thao tác. Hãy giữ phần xử lý tách biệt khỏi mô hình dữ liệu, kiểm soát biến đổi và quyền sở hữu, kiểm chứng các biểu diễn có cùng kết quả, rồi mới tối ưu bộ nhớ, xử lý theo lô hoặc SIMD dựa trên số đo.
