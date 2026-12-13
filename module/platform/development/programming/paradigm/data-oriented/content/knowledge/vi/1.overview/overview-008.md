# Ví dụ xuyên suốt: từ bản ghi đơn hàng đến xử lý nhiều đơn hàng

## Mục tiêu và tình huống

Ta xây dựng một chức năng theo dõi **tổng giá trị các đơn hàng đã thanh toán** cho một cửa hàng. Ban đầu hệ thống chỉ cần tính tiền một đơn; sau đó phải xử lý hàng chục nghìn hoặc hàng triệu đơn, thống kê theo khách hàng và cân nhắc hiệu năng.

Ví dụ này kết nối hai góc nhìn của **Data Oriented Programming**:

- **Thiết kế xoay quanh dữ liệu:** mô tả hợp đồng dữ liệu rõ ràng, giữ dữ liệu tách khỏi hàm xử lý, hạn chế sửa đổi trạng thái có thể quan sát từ bên ngoài và tổ chức các phép biến đổi thành từng bước.
- **Thiết kế theo cách truy cập dữ liệu:** khi khối lượng lớn, xem chương trình đọc những trường nào, theo thứ tự nào và bố trí chúng trong bộ nhớ ra sao; từ đó cân nhắc tính cục bộ bộ nhớ, xử lý theo lô, ECS hoặc SIMD khi phù hợp.

Ta sẽ đi từ **một bản ghi → một hàm tính toán → một tập bản ghi → phép tổng hợp → biểu diễn dạng cột**. Cùng một bộ dữ liệu được dùng trong suốt bài để có thể kiểm chứng các kết quả.

> **Quy ước nghiệp vụ trong bài:** `status = "paid"` nghĩa là đơn được tính vào báo cáo; `pending` và `cancelled` không được tính. Giá trị đơn bằng số lượng nhân đơn giá, trừ chiết khấu. Chưa xét thuế, phí vận chuyển, hoàn tiền, thời điểm ghi nhận doanh thu hay nhiều dòng sản phẩm trong một đơn. Đây là quy ước minh họa, không phải quy tắc kế toán dùng ngay trong sản phẩm thực tế.

## 1. Bắt đầu từ một bản ghi đơn hàng

Một đơn có thể được biểu diễn bằng dữ liệu thuần, không cần một đối tượng giữ cả dữ liệu lẫn phương thức xử lý:

```json
{
  "id": "O-101",
  "customerId": "C-01",
  "quantity": 2,
  "unitPriceVnd": 150000,
  "discountVnd": 20000,
  "status": "paid"
}
```

Các trường quan trọng tạo thành **hợp đồng dữ liệu**:

| Trường | Ý nghĩa | Ràng buộc |
| --- | --- | --- |
| `id` | Mã đơn hàng | Chuỗi không rỗng, duy nhất trong nguồn đơn hàng |
| `customerId` | Mã khách | Chuỗi không rỗng |
| `quantity` | Số lượng của một loại sản phẩm trong ví dụ | Số nguyên dương |
| `unitPriceVnd` | Đơn giá, đơn vị đồng Việt Nam | Số nguyên không âm |
| `discountVnd` | Tổng giảm giá của đơn | Số nguyên từ 0 đến giá trị trước giảm |
| `status` | Trạng thái tại thời điểm đọc | `pending`, `paid` hoặc `cancelled` |

Đặt tên `unitPriceVnd` và `discountVnd` giúp tránh nhầm đơn vị. Dùng số nguyên đồng thay vì số thực biểu diễn phần thập phân tiền tệ làm ví dụ dễ kiểm soát hơn; khi tính toán với JavaScript vẫn cần kiểm tra giới hạn số nguyên an toàn.

Trong TypeScript, định nghĩa **hình dạng dữ liệu** và viết phép tính thành hàm riêng:

```ts
type OrderStatus = "pending" | "paid" | "cancelled";

type Order = Readonly<{
  id: string;
  customerId: string;
  quantity: number;
  unitPriceVnd: number;
  discountVnd: number;
  status: OrderStatus;
}>;

function netAmountVnd(order: Order): number {
  return order.quantity * order.unitPriceVnd - order.discountVnd;
}

const firstOrder: Order = {
  id: "O-101",
  customerId: "C-01",
  quantity: 2,
  unitPriceVnd: 150000,
  discountVnd: 20000,
  status: "paid",
};

console.log(netAmountVnd(firstOrder)); // 280000
```

`netAmountVnd` chỉ nhận dữ liệu và trả về số tiền. Hàm không gọi cơ sở dữ liệu, không ghi log, không sửa `order` hay sử dụng một biến trạng thái toàn cục. Với cùng đầu vào, nó luôn cho cùng kết quả: `2 × 150000 − 20000 = 280000`.

`Readonly` giúp trình biên dịch TypeScript phát hiện việc gán lại các trường trong mã nguồn; bản thân nó **không khóa đối tượng ở runtime**. Hợp đồng không sửa đầu vào cần được duy trì ở ranh giới hàm, và có thể dùng bản sao hoặc cơ chế đóng băng dữ liệu khi thực sự cần bảo vệ ở runtime.

## 2. Kiểm tra dữ liệu ở ranh giới hệ thống

Dữ liệu từ API, file JSON hoặc hàng đợi thường đi vào ứng dụng dưới dạng `unknown`. Khai báo kiểu TypeScript không biến dữ liệu bên ngoài thành hợp lệ. Trước khi chạy phép tính, cần kiểm tra và chuẩn hóa:

```ts
function isNonNegativeSafeInteger(value: unknown): value is number {
  return (
    typeof value === "number" &&
    Number.isSafeInteger(value) &&
    value >= 0
  );
}

function parseOrder(raw: unknown): Order {
  if (raw === null || typeof raw !== "object" || Array.isArray(raw)) {
    throw new Error("Đơn hàng phải là một đối tượng");
  }

  const o = raw as Record<string, unknown>;

  if (
    typeof o.id !== "string" || o.id.trim() === "" ||
    typeof o.customerId !== "string" || o.customerId.trim() === "" ||
    !isNonNegativeSafeInteger(o.quantity) || o.quantity === 0 ||
    !isNonNegativeSafeInteger(o.unitPriceVnd) ||
    !isNonNegativeSafeInteger(o.discountVnd) ||
    (o.status !== "pending" &&
      o.status !== "paid" &&
      o.status !== "cancelled")
  ) {
    throw new Error("Các trường của đơn hàng không hợp lệ");
  }

  const grossVnd = o.quantity * o.unitPriceVnd;
  if (!Number.isSafeInteger(grossVnd) || o.discountVnd > grossVnd) {
    throw new Error("Số tiền của đơn hàng không hợp lệ");
  }

  return {
    id: o.id.trim(),
    customerId: o.customerId.trim(),
    quantity: o.quantity,
    unitPriceVnd: o.unitPriceVnd,
    discountVnd: o.discountVnd,
    status: o.status,
  };
}
```

Sau bước này, phần tính toán chỉ làm việc với các `Order` đã hợp lệ. Nếu `id` phải duy nhất, cần kiểm tra tính duy nhất ở cấp **tập đơn hàng** hoặc nguồn lưu trữ; kiểm tra một bản ghi riêng lẻ không thể chứng minh điều đó.

Một luồng xử lý dễ theo dõi là:

```text
JSON/API → kiểm tra & chuẩn hóa → Order[] → hàm tính toán → kết quả báo cáo
```

Việc tách ranh giới nhập/xuất khỏi xử lý giúp phép tính được kiểm thử bằng dữ liệu trong bộ nhớ mà không cần khởi động API hay cơ sở dữ liệu.

## 3. Từ một đơn sang nhiều đơn

Giả sử hệ thống nhận năm đơn dưới đây, đều tuân theo hợp đồng đã xác định:

```ts
const orders: readonly Order[] = [
  firstOrder,
  {
    id: "O-102", customerId: "C-02", quantity: 1,
    unitPriceVnd: 300000, discountVnd: 0, status: "pending",
  },
  {
    id: "O-103", customerId: "C-02", quantity: 3,
    unitPriceVnd: 100000, discountVnd: 50000, status: "paid",
  },
  {
    id: "O-104", customerId: "C-01", quantity: 1,
    unitPriceVnd: 120000, discountVnd: 0, status: "cancelled",
  },
  {
    id: "O-105", customerId: "C-01", quantity: 1,
    unitPriceVnd: 100000, discountVnd: 0, status: "paid",
  },
];
```

| Mã đơn | Khách | Trạng thái | Phép tính giá trị đơn (VND) | Được cộng vào báo cáo? |
| --- | --- | --- | ---: | --- |
| O-101 | C-01 | paid | 2 × 150.000 − 20.000 = **280.000** | Có |
| O-102 | C-02 | pending | 1 × 300.000 = 300.000 | Không |
| O-103 | C-02 | paid | 3 × 100.000 − 50.000 = **250.000** | Có |
| O-104 | C-01 | cancelled | 1 × 120.000 = 120.000 | Không |
| O-105 | C-01 | paid | 1 × 100.000 = **100.000** | Có |

Yêu cầu mới: đếm số đơn `paid`, cộng tổng tiền và tính tổng theo `customerId`. Ta vẫn dùng `netAmountVnd`; không đưa chức năng thống kê vào từng đối tượng `Order`.

```ts
type PaidSummary = Readonly<{
  paidOrderCount: number;
  revenueVnd: number;
  revenueByCustomerVnd: Readonly<Record<string, number>>;
}>;

function summarizePaid(orders: readonly Order[]): PaidSummary {
  const totalsByCustomer = new Map<string, number>();
  let paidOrderCount = 0;
  let revenueVnd = 0;

  for (const order of orders) {
    if (order.status !== "paid") continue;

    const amountVnd = netAmountVnd(order);
    paidOrderCount += 1;
    revenueVnd += amountVnd;
    totalsByCustomer.set(
      order.customerId,
      (totalsByCustomer.get(order.customerId) ?? 0) + amountVnd
    );
  }

  return {
    paidOrderCount,
    revenueVnd,
    revenueByCustomerVnd: Object.fromEntries(totalsByCustomer),
  };
}

console.log(summarizePaid(orders));
/*
{
  paidOrderCount: 3,
  revenueVnd: 630000,
  revenueByCustomerVnd: { "C-01": 380000, "C-02": 250000 }
}
*/
```

Vòng lặp sử dụng biến và `Map` **cục bộ** để cộng dồn hiệu quả. Hàm không làm thay đổi danh sách `orders` hoặc đối tượng đơn hàng nào do bên gọi sở hữu. Phân biệt này quan trọng: giảm trạng thái biến đổi không có nghĩa là cấm mọi biến cục bộ; điều cần kiểm soát là **trạng thái chia sẻ và tác dụng phụ quan sát được**.

Với `n` đơn và `k` khách khác nhau, phép tổng hợp này cần thời gian kỳ vọng **O(n)** và thêm **O(k)** bộ nhớ cho bảng tổng theo khách (giả sử thao tác `Map` trung bình có chi phí hằng số). Hàm tạo kết quả mới mỗi lần, nên gọi lại với một đầu vào hợp lệ không bị ảnh hưởng bởi lần chạy trước.

### Thử một phép thay đổi mà không sửa dữ liệu cũ

Giả sử có xác nhận thanh toán đáng tin cậy cho đơn `O-102`. Ta có thể tạo bản ghi và danh sách mới:

```ts
const paidSecondOrder: Order = {
  ...orders[1]!,
  status: "paid",
};

const updatedOrders: readonly Order[] = orders.map((order) =>
  order.id === paidSecondOrder.id ? paidSecondOrder : order
);

console.log(summarizePaid(orders).revenueVnd);        // 630000
console.log(summarizePaid(updatedOrders).revenueVnd); // 930000
```

Chênh lệch là `300000` đồng, đúng bằng giá trị đơn mới được tính. Mảng ban đầu không bị sửa nên có thể dùng để so sánh trước/sau, kiểm thử hoặc ghi nhật ký sự kiện ở lớp riêng. Trong hệ thống thực tế, bước xác minh thanh toán phải diễn ra ở lớp tích hợp trước khi tạo bản ghi trạng thái mới.

## 4. Khi số lượng đơn tăng: quan sát cách chương trình đọc dữ liệu

Mảng `Order[]` ở trên là biểu diễn **Array of Structures (AoS)**: mỗi phần tử chứa tất cả các trường của một đơn. Nó rất thuận tiện cho API, hiển thị chi tiết, kiểm tra từng đơn và các phép xử lý cần nhiều trường của cùng bản ghi.

Nhưng phép tính **tổng giá trị đơn paid** thực tế chỉ đọc bốn trường: `status`, `quantity`, `unitPriceVnd`, `discountVnd`. Khi quét hàng triệu đơn, các trường chuỗi như `id`, `customerId` không tham gia phép tính tổng. Một lựa chọn là bố trí dữ liệu dạng **Structure of Arrays (SoA)**: mỗi trường cần quét nằm trong một cột liên tiếp.

| Khía cạnh | AoS: mảng các `Order` | SoA: các mảng theo cột |
| --- | --- | --- |
| Bố trí logic | `[{id, quantity, price, ...}, ...]` | `{quantity: [...], price: [...], ...}` |
| Thuận lợi | Đọc/sửa một bản ghi đầy đủ, xử lý nghiệp vụ từng đơn | Quét cùng trường trên rất nhiều đơn |
| Chi phí cần lưu ý | Truy cập nhiều đối tượng, trường không dùng đến vẫn nằm trong mô hình | Phải giữ các cột thẳng hàng, tốn công chuyển đổi, cập nhật một hàng phức tạp hơn |
| Nên cân nhắc khi | Khối lượng vừa phải hoặc ưu tiên mã nguồn rõ ràng | Đã đo thấy quét dữ liệu là điểm nghẽn quan trọng |

Dưới đây là **cùng năm đơn** được chiếu thành bốn cột cần thiết cho phép cộng tiền. Vị trí `i` trong mọi cột phải cùng chỉ một đơn:

```ts
type OrderColumns = Readonly<{
  quantity: Uint32Array;
  unitPriceVnd: Float64Array;
  discountVnd: Float64Array;
  isPaid: Uint8Array; // 1 = paid; 0 = không phải paid
}>;

const columns: OrderColumns = {
  quantity: new Uint32Array([2, 1, 3, 1, 1]),
  unitPriceVnd: new Float64Array([150000, 300000, 100000, 120000, 100000]),
  discountVnd: new Float64Array([20000, 0, 50000, 0, 0]),
  isPaid: new Uint8Array([1, 0, 1, 0, 1]),
};

function sumPaidRevenueColumns(data: OrderColumns): number {
  const n = data.quantity.length;
  if (
    data.unitPriceVnd.length !== n ||
    data.discountVnd.length !== n ||
    data.isPaid.length !== n
  ) {
    throw new Error("Các cột đơn hàng phải có cùng số phần tử");
  }

  let totalVnd = 0;
  for (let i = 0; i < n; i++) {
    if (data.isPaid[i] !== 1) continue;
    totalVnd +=
      data.quantity[i]! * data.unitPriceVnd[i]! - data.discountVnd[i]!;
  }
  return totalVnd;
}

console.log(sumPaidRevenueColumns(columns)); // 630000
```

Các `TypedArray` lưu giá trị số trong các vùng nhớ liên tiếp, giúp truy cập tuần tự có tính cục bộ tốt và giảm chi phí liên quan đến nhiều đối tượng JavaScript trong một số bài toán. `Float64Array` được dùng cho giá tiền để tránh giới hạn số nguyên 32-bit của `Int32Array`; các phép tính tiền vẫn phải nằm trong phạm vi `Number.isSafeInteger`.

Ở bước này ta **chỉ tính tổng chung**, vì chưa đưa `customerId` vào dạng cột. Muốn tổng hợp theo khách, cần thêm cột mã khách hoặc mã khách đã mã hóa thành chỉ số; đừng giả định một phép chiếu bốn cột có thể trả lời mọi báo cáo. `Readonly` trên `OrderColumns` cũng không biến các phần tử `TypedArray` thành bất biến: mã có quyền giữ tham chiếu có thể thay đổi chúng. Khi chia sẻ, cần xác định rõ quyền sở hữu bộ đệm hoặc tạo bản sao.

### Vì sao tính cục bộ bộ nhớ có thể quan trọng?

Bộ xử lý thường nạp dữ liệu từ bộ nhớ theo từng khối (cache line). Nếu vòng lặp liên tục đọc các phần tử của cùng một mảng số, các lần truy cập kế tiếp có cơ hội sử dụng dữ liệu đã được nạp vào cache. Ngược lại, một mảng các đối tượng JavaScript có thể cần theo các tham chiếu đến nhiều vị trí bộ nhớ khác nhau; mức độ ảnh hưởng phụ thuộc runtime và cách đối tượng thực sự được lưu.

SoA thường đáng thử với các tác vụ quét nhiều lần trên một vài trường, nhưng **không mặc nhiên nhanh hơn**. Chi phí chuyển đổi từ JSON/AoS sang SoA, số lần quét, nhánh điều kiện, bộ nhớ bổ sung, JIT và cấu trúc dữ liệu thực tế đều ảnh hưởng kết quả.

## 5. Xử lý theo lô, SIMD và ECS nằm ở đâu?

**Xử lý theo lô (batch processing)** là gom nhiều đơn để xử lý bằng một quy trình chung: kiểm tra → chọn các đơn `paid` → tính giá trị → tổng hợp. Khi đọc dữ liệu từ kho lưu trữ, có thể chia thành nhiều lô vừa bộ nhớ, cộng dồn thống kê và trả kết quả cuối. Cần giữ ngữ nghĩa tính toán không thay đổi, tránh đếm trùng khi lô được chạy lại và tính đến yêu cầu nhất quán của nguồn dữ liệu.

**SIMD (Single Instruction, Multiple Data)** là khả năng thực hiện cùng phép toán trên nhiều phần tử dữ liệu bằng các làn tính toán. Những cột số đều đặn thường thuận lợi hơn cho việc vector hóa so với cấu trúc chứa nhiều đối tượng và nhánh phức tạp. Tuy nhiên, đoạn TypeScript dùng `TypedArray` ở trên **không bảo đảm** trình biên dịch hoặc JavaScript engine sẽ phát lệnh SIMD. Muốn khẳng định có tăng tốc phải dùng công cụ/runtime thích hợp và đo trên môi trường đích.

**ECS (Entity–Component–System)** thường hữu ích trong game hoặc mô phỏng với rất nhiều thực thể cùng chia sẻ các thành phần dữ liệu. Có thể hình dung `orderId` là định danh thực thể, còn trạng thái/giá/số lượng là những thành phần mà hệ thống tổng hợp đọc. Bài toán đơn hàng này không bắt buộc áp dụng kiến trúc ECS; ý tưởng có ích là **tổ chức dữ liệu theo nhu cầu của phép xử lý**, thay vì mặc định gắn mọi hành vi vào từng đối tượng.

Ba kỹ thuật trên liên quan đến hiệu năng, còn hợp đồng dữ liệu, hàm tách biệt và luồng biến đổi rõ ràng liên quan trực tiếp đến khả năng hiểu, kiểm thử và bảo trì. Một chương trình có thể vận dụng tốt tư duy lập trình hướng dữ liệu mà chưa cần chuyển sang SoA, SIMD hay ECS.

## 6. Kiểm chứng tính đúng đắn trước khi tối ưu

Các đầu vào sau đáng có trong kiểm thử tự động:

| Trường hợp | Kết quả mong đợi |
| --- | --- |
| Danh sách năm đơn mẫu | Ba đơn `paid`; tổng `630000` VND |
| Tổng theo khách trên dữ liệu mẫu | `C-01 = 380000`; `C-02 = 250000` VND |
| Danh sách rỗng hoặc không có đơn `paid` | Số đơn bằng 0, tổng bằng 0, bảng theo khách rỗng |
| `discountVnd > quantity × unitPriceVnd` | Bị từ chối tại ranh giới kiểm tra |
| Số lượng âm, số tiền không nguyên, trạng thái lạ | Bị từ chối tại ranh giới kiểm tra |
| AoS và SoA biểu diễn cùng bộ dữ liệu | Phải cùng trả về `630000` VND |
| Thay trạng thái trong bản sao đơn | Kết quả mới thay đổi đúng; danh sách gốc giữ nguyên |

Để đánh giá hiệu năng, tạo dữ liệu **đã kiểm tra** với phân bố trạng thái, số khách và kích thước gần nhu cầu thực; đo thời gian sau giai đoạn khởi động JIT, lặp nhiều lần và quan sát cả bộ nhớ. Nếu dữ liệu ban đầu ở dạng AoS, cần tính **chi phí chuyển sang SoA** khi so sánh tổng thời gian. Tối ưu chỉ đáng giữ lại khi chênh lệch có ý nghĩa và mã nguồn vẫn được kiểm chứng bằng cùng một bộ kết quả.

Hai lưu ý khi mở rộng sang sản phẩm thực:

- **Độ chính xác của tiền:** cả giá trị một đơn lẫn tổng nhiều đơn phải nằm trong giới hạn số nguyên an toàn của JavaScript. Với số tiền lớn hoặc quy tắc làm tròn phức tạp, chọn kiểu số nguyên/decimal phù hợp, có thể dùng `BigInt` theo một hợp đồng thống nhất; không tùy tiện trộn `BigInt` và `number`.
- **Ngữ nghĩa nghiệp vụ:** đơn hoàn tiền, thuế, phí, nhiều dòng hàng, tỷ giá, thay đổi trạng thái theo thời gian và ghi nhận doanh thu cần quy tắc riêng. Không nên dùng trực tiếp ví dụ `status === "paid"` để lập báo cáo tài chính chính thức.

## 7. Tự luyện tập

1. Thêm đơn `O-106` đã thanh toán cho `C-02`, số lượng 2, đơn giá 80000 VND, giảm 10000 VND. Dự đoán tổng mới, sau đó kiểm tra bằng `summarizePaid` (**đáp án kiểm tra:** tổng mới `780000` VND; `C-02 = 400000` VND).
2. Viết hàm chỉ trả về `paidOrderCount` từ `readonly Order[]`. So sánh tính dễ đọc giữa `filter` và một vòng lặp. Với tập dữ liệu lớn, đo thay vì giả định cách nào nhanh hơn.
3. Viết hàm chuyển `Order[]` sang `OrderColumns` và kiểm tra mọi cột có cùng số phần tử. Dùng dữ liệu phát sinh để so sánh kết quả AoS với SoA cho hàng nghìn đơn.
4. Nếu báo cáo mới cần tổng theo `customerId`, xác định cột bổ sung nào phải có và cách mã hóa chuỗi khách hàng sao cho các chỉ số vẫn thẳng hàng.

## Ghi nhớ

Từ một bản ghi đơn hàng đến hàng triệu đơn, cách suy nghĩ nhất quán là: **xác định hợp đồng dữ liệu → kiểm tra đầu vào → viết các phép xử lý độc lập → tổng hợp trên nhiều phần tử → đo mô hình truy cập trước khi đổi cách lưu trữ**. Dữ liệu thuần và hàm dễ kiểm thử là nền tảng; bố trí cột, tính cục bộ, batch, SIMD hay ECS là các lựa chọn có điều kiện khi yêu cầu hiệu năng thực sự xuất hiện.
