# Lựa chọn phép gấp chuyên biệt thay vì một bộ tích lũy quá nhiều trách nhiệm

Một phép gấp (*fold*) dùng bộ tích lũy để biến dãy phần tử thành kết quả. Vì một lệnh `reduce` có thể tính tổng, đếm, tìm kiếm, phân nhóm và xây dựng báo cáo, người viết chương trình dễ bị cuốn vào việc đặt **mọi yêu cầu trong cùng một bộ tích lũy lớn**. Kết quả ban đầu có vẻ tiết kiệm số lần duyệt mảng, nhưng sau nhiều lần bổ sung tính năng, bộ tích lũy ấy có thể trở thành điểm tập trung logic khó hiểu và khó kiểm chứng.

Bài học thuộc chương **Gấp và tích lũy** của module **FUNCTIONAL_PROGRAMMING**. Mục tiêu là học cách nhận diện **ý định tính toán** rồi chọn đúng phép gấp hoặc phép duyệt chuyên biệt: `sum`, `count`, `some`, `every`, `find`, `groupBy`, `partition`...; đồng thời hiểu khi nào một bộ tích lũy tổng hợp nhiều trường vẫn là thiết kế hợp lý. Đây là một kỹ năng thiết kế theo tư duy hàm: hàm nhỏ, dữ liệu đầu vào/đầu ra rõ ràng, kiểm soát trạng thái và tác dụng phụ.

## 1. Bối cảnh: một danh sách đơn hàng, nhiều câu hỏi khác nhau

Giả sử hệ thống có danh sách đơn hàng. Mỗi đơn gồm mã, khách hàng, trạng thái và số tiền tính bằng VND. Bộ dữ liệu trong các ví dụ đã được kiểm tra hợp lệ; số tiền không âm, là số nguyên an toàn trong JavaScript và các phép cộng không vượt giới hạn `Number.MAX_SAFE_INTEGER`.

~~~ts
type Order = Readonly<{
  id: string;
  customerId: string;
  status: "paid" | "pending" | "cancelled";
  amountVnd: number;
}>;

const orders: readonly Order[] = [
  { id: "O1", customerId: "Lan",  status: "paid",      amountVnd: 180_000 },
  { id: "O2", customerId: "Minh", status: "pending",   amountVnd:  75_000 },
  { id: "O3", customerId: "Lan",  status: "paid",      amountVnd: 400_000 },
  { id: "O4", customerId: "An",   status: "paid",      amountVnd: 1_500_000 },
  { id: "O5", customerId: "Minh", status: "paid",      amountVnd: 300_000 },
  { id: "O6", customerId: "An",   status: "cancelled", amountVnd: 900_000 }
];

const isPaid = (order: Order): boolean =>
  order.status === "paid";

const isLargePayment = (order: Order): boolean =>
  order.amountVnd >= 1_000_000;
~~~

Bộ phận báo cáo có bốn câu hỏi:

1. Tổng doanh thu từ các đơn **đã thanh toán** là bao nhiêu?
2. Có bao nhiêu đơn đã thanh toán, và mã của chúng là gì?
3. Có đơn đã thanh toán nào trị giá từ 1 triệu VND không? Đơn đầu tiên trong **thứ tự đầu vào** là đơn nào?
4. Doanh thu đã thanh toán của từng khách hàng là bao nhiêu?

Kết quả mong đợi: doanh thu **2.380.000 VND**, **4** đơn thanh toán (`O1`, `O3`, `O4`, `O5`), đơn giá trị lớn đầu tiên là `O4`, và tổng theo khách hàng là Lan **580.000 VND**, An **1.500.000 VND**, Minh **300.000 VND**.

Các câu hỏi cùng dùng một danh sách, nhưng mỗi câu có **hình dạng kết quả và điều kiện dừng khác nhau**. Đây là dấu hiệu nên cân nhắc các phép xử lý có mục đích rõ ràng.

## 2. Dấu hiệu của bộ tích lũy quá nhiều trách nhiệm

Một cách hiện thực có thể dồn mọi chỉ số vào một lần `reduce`:

~~~ts
type Everything = {
  revenueVnd: number;
  paidCount: number;
  paidIds: string[];
  hasLargePaid: boolean;
  firstLargePaid: Order | undefined;
  revenueByCustomer: Map<string, number>;
};

function allInOne(input: readonly Order[]): Everything {
  return input.reduce<Everything>((acc, order) => {
    if (order.status !== "paid") return acc;

    acc.revenueVnd += order.amountVnd;
    acc.paidCount += 1;
    acc.paidIds.push(order.id);

    if (order.amountVnd >= 1_000_000) {
      acc.hasLargePaid = true;
      acc.firstLargePaid ??= order;
    }

    acc.revenueByCustomer.set(
      order.customerId,
      (acc.revenueByCustomer.get(order.customerId) ?? 0) +
        order.amountVnd
    );

    return acc;
  }, {
    revenueVnd: 0,
    paidCount: 0,
    paidIds: [],
    hasLargePaid: false,
    firstLargePaid: undefined,
    revenueByCustomer: new Map<string, number>()
  });
}
~~~

Đoạn mã có thể cho kết quả đúng. Việc cập nhật `acc` cũng không tự động là lỗi: bộ tích lũy được tạo mới bên trong hàm và không sửa `input`. Vấn đề chính là **độ gắn kết trách nhiệm (*cohesion*)**:

- Phải hiểu và bảo trì đồng thời sáu trường trạng thái trong cùng callback.
- Một quy tắc mới có thể cần sửa nhiều nhánh; ví dụ thay ngưỡng đơn giá trị lớn phải kiểm tra cả `hasLargePaid` lẫn `firstLargePaid`.
- Hai trường trên thực ra chứa thông tin phụ thuộc nhau: biết `firstLargePaid` có hay không đã đủ trả lời câu hỏi “có đơn lớn không?”.
- Logic tìm đơn đầu tiên vẫn tiếp tục chạy qua mọi phần tử dù đã tìm thấy; khó tận dụng việc dừng sớm.
- Việc tái sử dụng một phép tính đơn giản như “có đơn lớn không?” phải phụ thuộc vào cả cấu trúc báo cáo.
- Kiểm thử từng chỉ số bị gắn với toàn bộ đối tượng trả về. Khi thêm trường, giao diện và mã tiêu thụ kết quả tiếp tục phình ra.

Không nên xem kích thước của đối tượng là tiêu chí duy nhất: một bộ tích lũy gồm vài trường **phục vụ cùng một phép tính** vẫn có thể rất tốt. Cần xét mối quan hệ giữa các trường và lý do chúng phải được cập nhật cùng nhau.

## 3. Trước tiên, phân loại ý định tính toán

Ta có thể dùng bảng sau để lựa chọn công cụ. Các phương thức `map`, `filter` không trực tiếp thu nhỏ mảng thành một giá trị đơn như `reduce`, nhưng là **phép duyệt chuyên biệt** thể hiện rõ mục đích; về mặt mô hình, có thể diễn đạt nhiều phép như vậy bằng một dạng fold.

| Câu hỏi | Phép xử lý phù hợp | Đặc điểm quan trọng |
| --- | --- | --- |
| Tổng một thuộc tính | `reduce` với seed `0` hoặc hàm `sumBy` | Một đại lượng, một luật cộng |
| Đếm các phần tử đạt điều kiện | `filter(...).length` hoặc `countBy` | Đầu ra là số nguyên |
| Có ít nhất một phần tử đạt không? | `some` | Trả boolean, có thể dừng sớm |
| Tất cả có đạt không? | `every` | Trả boolean, có thể dừng sớm |
| Lấy phần tử đầu tiên phù hợp | `find` | Trả phần tử hoặc `undefined`, có thể dừng sớm |
| Lấy danh sách các giá trị biến đổi | `map` | Giữ thứ tự, tạo mảng kết quả |
| Lọc các phần tử phù hợp | `filter` | Giữ thứ tự các phần tử được giữ |
| Gom nhóm theo khóa | `groupBy` hoặc fold chuyên biệt vào `Map` | Kết quả là tập nhóm |
| Tách thành hai nhóm | `partition` hoặc fold chuyên biệt | Hai nhóm theo một điều kiện |
| Tính thống kê liên quan (tổng, đếm) | Fold vào `{sum, count}` | Bộ tích lũy có một trách nhiệm thống kê |

Hai câu hỏi hữu ích trước khi viết reducer: **Đầu ra phải có ý nghĩa gì?** và **có cần duyệt đến cuối để trả lời không?** Khi câu trả lời đơn giản như “có/không” hoặc “phần tử đầu tiên”, một phép duyệt chuyên biệt thường dễ diễn đạt hơn.

## 4. Giải bài toán bằng các phép chuyên biệt

### 4.1. Lọc một lần, dùng kết quả cho nhiều chỉ số

Trước hết, tạo danh sách những đơn đã thanh toán bằng `filter`. Kết quả là một mảng mới; các đối tượng đơn hàng bên trong vẫn là cùng tham chiếu, vì vậy không được sửa các đối tượng đó nếu muốn giữ tính bất biến.

~~~ts
const paidOrders = orders.filter(isPaid);

const paidCount = paidOrders.length;
const paidIds = paidOrders.map(order => order.id);

const totalPaidRevenue = paidOrders.reduce(
  (sum, order) => sum + order.amountVnd,
  0
);

console.log(paidCount);        // 4
console.log(paidIds);          // ["O1", "O3", "O4", "O5"]
console.log(totalPaidRevenue); // 2380000
~~~

Ở đây `length` giải quyết nhu cầu đếm mà không cần tạo trạng thái `paidCount` trong một reducer. `map` chuyên cho việc biến đổi sang danh sách mã đơn. `reduce` chuyên cho việc cộng tiền. Mỗi phép có **kiểu trả về dễ dự đoán**.

Nếu bài toán chỉ yêu cầu đếm mà không cần giữ danh sách đã lọc, `filter(...).length` vẫn rõ nghĩa nhưng phải tạo mảng trung gian. Có thể viết hàm `countBy` để đếm qua một lượt:

~~~ts
function countBy<T>(
  items: readonly T[],
  predicate: (item: T) => boolean
): number {
  return items.reduce(
    (count, item) => count + (predicate(item) ? 1 : 0),
    0
  );
}

console.log(countBy(orders, isPaid)); // 4
~~~

Một hàm nhỏ có tên phù hợp giúp tập trung vào **đếm**, dù bên dưới vẫn dùng `reduce`.

### 4.2. `some` và `find` thể hiện điều kiện dừng

~~~ts
const hasLargePaid = paidOrders.some(isLargePayment);
const firstLargePaid = paidOrders.find(isLargePayment);

console.log(hasLargePaid);       // true
console.log(firstLargePaid?.id); // "O4"
~~~

Cả hai tìm trong **thứ tự hiện tại của mảng**. `some` chỉ cần biết có ít nhất một kết quả; `find` trả về phần tử đầu tiên. Chúng có thể ngừng gọi predicate ngay khi câu trả lời đã xác định, trong khi `reduce` chuẩn của mảng vẫn duyệt các phần tử hiện hữu còn lại.

Không cần duy trì riêng `hasLargePaid` và `firstLargePaid` nếu cả hai câu hỏi luôn đi cùng nhau. Khi đã có `firstLargePaid`, ta có thể suy ra `firstLargePaid !== undefined` bởi mỗi phần tử ở đây là đối tượng `Order`, không phải `undefined`.

Điều kiện dừng sớm cũng quan trọng với dữ liệu lớn: nếu đơn `O4` là đơn thứ tư trong hàng triệu đơn, `find` có thể tránh quét phần sau. Hiệu năng thực tế vẫn cần được đo theo dữ liệu và điều kiện tìm kiếm.

### 4.3. Phép gấp riêng cho doanh thu theo khách hàng

Bài toán gom nhóm không có một phương thức `reduce` mặc định nào tự hiểu ý nghĩa “theo `customerId`”, nên ta tạo một fold **chỉ làm việc gom tổng theo khóa**:

~~~ts
function sumPaidByCustomer(
  input: readonly Order[]
): ReadonlyMap<string, number> {
  const result = input.reduce((totals, order) => {
    if (order.status !== "paid") return totals;

    totals.set(
      order.customerId,
      (totals.get(order.customerId) ?? 0) + order.amountVnd
    );
    return totals;
  }, new Map<string, number>());

  return result;
}

const revenueByCustomer = sumPaidByCustomer(orders);

console.log(revenueByCustomer.get("Lan"));  // 580000
console.log(revenueByCustomer.get("An"));   // 1500000
console.log(revenueByCustomer.get("Minh")); // 300000
~~~

Bộ tích lũy `Map<string, number>` có một trách nhiệm: **mỗi khóa giữ tổng doanh thu thanh toán của khách hàng đó**. Việc sửa `Map` cục bộ bên trong hàm là lựa chọn thực dụng để tránh sao chép toàn bộ `Map` sau mỗi đơn. Hàm không sửa danh sách đầu vào và tạo `Map` mới mỗi lần gọi; kiểu trả về `ReadonlyMap` ngăn thao tác `set` qua tham chiếu này ở cấp kiểm tra kiểu TypeScript (không tự khóa đối tượng ở thời gian chạy).

Nếu cần lấy **danh sách đơn theo từng khách hàng**, ta nên viết `groupOrdersByCustomer` trả `ReadonlyMap<string, readonly Order[]>`, với luật tích lũy phù hợp. Đó là một phép gấp khác: lưu các đơn vào nhóm không đồng nghĩa với cộng tiền của nhóm.

## 5. Giá trị khởi đầu và tập rỗng cần thể hiện đúng hợp đồng

Một lợi ích của các phép chuyên biệt là hành vi khi tập rỗng dễ quan sát và mô tả:

~~~ts
const emptyOrders: readonly Order[] = [];

const emptyPaid = emptyOrders.filter(isPaid);

console.log(emptyPaid.length); // 0
console.log(emptyPaid.map(o => o.id)); // []
console.log(emptyPaid.reduce((sum, o) => sum + o.amountVnd, 0)); // 0
console.log(emptyPaid.some(isLargePayment)); // false
console.log(emptyPaid.find(isLargePayment)); // undefined
console.log(emptyPaid.every(isLargePayment)); // true
console.log(sumPaidByCustomer(emptyOrders).size); // 0
~~~

`reduce` cần seed `0` cho phép cộng; nó sẽ trả đúng `0` khi không có đơn đã thanh toán. `some([])` trả `false`, `find([])` trả `undefined`; `every([])` trả `true` theo quy tắc logic “không có phần tử nào vi phạm”. Nếu điều kiện nghiệp vụ là **phải có ít nhất một đơn và tất cả đều đạt**, viết `paidOrders.length > 0 && paidOrders.every(isLargePayment)`.

Ngược lại, **giá trị trung bình** không có ý nghĩa số học khi không có phần tử; một fold trả tổng và số lượng nên được xử lý bằng `number | null` hoặc kiểu `Option/Maybe`. Những quyết định này chính là lý do nên đặt tên và hợp đồng đầu ra cho từng phép tổng hợp, thay vì thêm một trường kiểu `average: 0` vào bộ tích lũy chung.

## 6. Khi nào bộ tích lũy nhiều trường lại là lựa chọn đúng?

**Đừng tách những trạng thái vốn cùng phục vụ một phép tính.** Ví dụ tính số tiền trung bình cần cả tổng và số lượng:

~~~ts
type MoneyStats = Readonly<{
  sumVnd: number;
  count: number;
}>;

function averagePaidOrder(
  input: readonly Order[]
): number | null {
  const stats = input.reduce<MoneyStats>(
    (acc, order) =>
      order.status === "paid"
        ? {
            sumVnd: acc.sumVnd + order.amountVnd,
            count: acc.count + 1
          }
        : acc,
    { sumVnd: 0, count: 0 }
  );

  return stats.count === 0
    ? null
    : stats.sumVnd / stats.count;
}

console.log(averagePaidOrder(orders)); // 595000
console.log(averagePaidOrder([]));     // null
~~~

`sumVnd` và `count` tuy là hai trường nhưng cùng thể hiện **một đại lượng trung gian** để tính trung bình. Trong tình huống này, `{sumVnd: 0, count: 0}` là trạng thái rỗng hợp lệ, còn kết quả trung bình của tập rỗng là `null`.

Có thể định nghĩa một phép kết hợp các trạng thái thống kê:

~~~ts
const zeroStats: MoneyStats = { sumVnd: 0, count: 0 };

function combineStats(a: MoneyStats, b: MoneyStats): MoneyStats {
  return {
    sumVnd: a.sumVnd + b.sumVnd,
    count: a.count + b.count
  };
}

console.log(
  combineStats(
    { sumVnd: 180_000, count: 1 },
    { sumVnd: 400_000, count: 1 }
  )
); // { sumVnd: 580000, count: 2 }
~~~

Đối với miền số nguyên an toàn, `combineStats` có cấu trúc giống **Monoid**: phép kết hợp kết hợp được về mặt toán học, với giá trị đơn vị là `zeroStats`. Điều này cho phép tổng hợp thống kê theo từng phân vùng rồi ghép kết quả. Khi dùng số dấu phẩy động, thứ tự cộng có thể gây sai số làm tròn, nên cần xem xét yêu cầu độ chính xác.

Những tình huống thường biện minh cho **một lần duyệt với trạng thái tổng hợp**:

- Các trường tạo thành **một khái niệm nghiệp vụ** (tổng và số đếm cho trung bình; `min`, `max`, `count` cho một bộ thống kê xác định).
- Dữ liệu là luồng chỉ đọc một lần, hoặc việc đọc lại rất tốn kém.
- Cần kết hợp thống kê từ nhiều phân vùng theo một luật đã xác định.
- Số lần duyệt và cấp phát trung gian thực sự là nút thắt đã được đo.

Khi đó nên **đặt tên rõ cho kiểu thống kê** và **tách reducer thành hàm riêng**. Gộp trạng thái phải dựa trên tính gắn kết hoặc yêu cầu hiệu năng, thay vì mặc định “một lượt duyệt luôn tốt hơn”.

## 7. Thiết kế API: thay bộ tích lũy khổng lồ bằng các hàm có hợp đồng nhỏ

Các hàm chuyên biệt có thể tái sử dụng cho nhiều báo cáo. Ví dụ `sumBy` chỉ yêu cầu phần tử và cách chọn giá trị số:

~~~ts
function sumBy<T>(
  items: readonly T[],
  select: (item: T) => number
): number {
  return items.reduce(
    (sum, item) => sum + select(item),
    0
  );
}

const paid = orders.filter(isPaid);
const paidRevenue = sumBy(paid, order => order.amountVnd);

console.log(paidRevenue); // 2380000
~~~

Một `sumBy` tốt có hợp đồng đơn giản: với đầu vào rỗng trả `0`; không sửa dữ liệu; mỗi phần tử được ánh xạ sang số rồi cộng. Nó không cần biết `Order`, `customerId` hay tên báo cáo.

Với việc nhóm, có thể tạo tên hàm bộc lộ cả **khóa và loại kết quả** như `sumPaidByCustomer`. Không nhất thiết phải xây một hệ thống các combinator tổng quát để dùng được mọi chỗ; tổng quát hóa quá sớm có thể khiến mã khó đọc.

Một cấu trúc báo cáo có thể hợp thành các hàm nhỏ:

~~~ts
type RevenueReport = Readonly<{
  paidRevenueVnd: number;
  paidOrderCount: number;
  firstLargePaidId: string | null;
  byCustomer: ReadonlyMap<string, number>;
}>;

function createRevenueReport(
  input: readonly Order[]
): RevenueReport {
  const paid = input.filter(isPaid);

  return {
    paidRevenueVnd: sumBy(paid, o => o.amountVnd),
    paidOrderCount: paid.length,
    firstLargePaidId: paid.find(isLargePayment)?.id ?? null,
    byCustomer: sumPaidByCustomer(paid)
  };
}
~~~

Điểm đáng chú ý: `createRevenueReport` **kết hợp kết quả** chứ không tự cài đặt lại toàn bộ điều kiện và phép cộng trong một callback. Hàm này là lớp điều phối có trách nhiệm tổng hợp báo cáo; các phép tính riêng vẫn có thể kiểm thử độc lập.

Do `sumPaidByCustomer` cũng kiểm tra `isPaid`, khi được truyền `paid` đã lọc, điều kiện đó dư về mặt tính toán nhưng vẫn làm hàm **đúng với đầu vào bất kỳ**. Nếu việc lặp kiểm tra này là chi phí đáng kể, có thể tách rõ phiên bản `sumByCustomer(ordersAlreadyPaid)` nhận dữ liệu có tiền điều kiện được thể hiện trong hợp đồng; tránh tối ưu làm mơ hồ phạm vi xử lý.

## 8. Đừng đánh đồng tính chuyên biệt với số lần duyệt ít nhất

Một bộ tích lũy khổng lồ có lợi thế tiềm năng: xử lý nhiều chỉ số trong một lần duyệt. Nhưng một lần duyệt **không đồng nghĩa** với luôn nhanh hơn hoặc dễ bảo trì hơn.

Với `n` đơn hàng và một số lượng chỉ số cố định, thực hiện vài phép `filter`, `map`, `reduce` thường vẫn là độ phức tạp **O(n)**. Tuy vậy, có thêm hệ số thời gian, cấp phát mảng trung gian và có thể duyệt lại dữ liệu. Khi dữ liệu rất lớn, cần đo chứ không suy đoán.

Mặt khác, `some`, `every` và `find` có thể **dừng sớm**; gộp chúng vào một `reduce` luôn duyệt hết có thể bỏ lỡ lợi thế này. Một phép gấp vào `Map` cục bộ thay đổi được thường dùng ít bộ nhớ hơn cách sao chép `Map` ở từng bước; sử dụng thay đổi trạng thái cục bộ không nhất thiết đánh mất tính thuần ở ranh giới hàm.

| Tiêu chí | Nhiều phép chuyên biệt | Một fold tổng hợp |
| --- | --- | --- |
| Mục đích của từng phép | Dễ thấy từ tên hàm và kiểu trả về | Phải đọc trạng thái và toàn bộ callback |
| Sửa một quy tắc độc lập | Thường cục bộ | Có thể ảnh hưởng nhiều trường |
| Tái sử dụng và kiểm thử | Dễ chia theo hành vi | Cần tách trường hoặc kiểm thử tích hợp |
| Số lần duyệt | Có thể nhiều lần | Thường một lần |
| Bộ nhớ trung gian | Tùy `filter`, `map`, cấu trúc kết quả | Tùy kích thước bộ tích lũy |
| Dừng sớm | `some`, `find`, `every` hỗ trợ | `Array.reduce` không dừng sớm trực tiếp |
| Phù hợp | Các yêu cầu độc lập, dữ liệu thường | Chỉ số gắn kết, luồng một lượt, giới hạn hiệu năng |

Nếu dữ liệu là stream bất đồng bộ, nên cân nhắc cách duyệt một lượt và các hàm xử lý luồng phù hợp; không thể áp dụng nguyên trạng mọi phương thức của `Array`. Với *lazy evaluation*, các phép biến đổi có thể chỉ chạy khi phần tử được tiêu thụ, giảm mảng trung gian; nhưng cần hiểu chính xác semantics của thư viện hoặc ngôn ngữ đang dùng.

## 9. Mối liên hệ với các khái niệm lập trình hàm

**Hàm thuần và bất biến.** Một hàm tổng hợp tốt có kết quả chỉ phụ thuộc vào đầu vào, không sửa dữ liệu của bên gọi và không phát sinh I/O. Các callback trong `reduce` vẫn có thể ghi log, gọi API hoặc sửa biến toàn cục: việc dùng cú pháp hàm không tự bảo đảm tính thuần. Trạng thái cục bộ do hàm sở hữu có thể thay đổi được, miễn không rò rỉ tác dụng phụ quan sát được.

**Hàm bậc cao và hợp thành.** `filter(isPaid)`, `find(isLargePayment)`, `sumBy(paid, selectAmount)` nhận hàm làm đối số. Việc ghép chúng cho phép tái sử dụng predicate và selector, đồng thời kiểm thử từng phần. Không nên tạo các hàm vô danh phức tạp chỉ để né khai báo tên.

**Đệ quy và fold.** Trong ngôn ngữ hàm thuần, một fold có thể được định nghĩa đệ quy theo cấu trúc danh sách: tập rỗng trả seed, tập có phần tử gọi tiếp với trạng thái mới. Với JavaScript/TypeScript, `reduce` là cách viết quen thuộc và không phải tự quản lý độ sâu đệ quy.

**Functor/Monad.** `map` thể hiện thao tác ánh xạ trong cấu trúc; `flatMap` có thể ghép các phép biến đổi trả về danh sách. Đây là các khái niệm khác với quyết định “cần một bộ tích lũy hay nhiều phép chuyên biệt”, dù đều khuyến khích biểu diễn luồng dữ liệu có cấu trúc. Không cần đưa Monad vào báo cáo doanh thu nếu bài toán không yêu cầu xử lý ngữ cảnh tính toán phức tạp.

**Tác dụng phụ ở ranh giới.** Lấy đơn hàng từ cơ sở dữ liệu và xuất báo cáo là I/O; có thể giữ các phép lọc, đếm, tìm và nhóm thành hàm tính toán độc lập rồi thực hiện I/O trong lớp điều phối bên ngoài. Nhờ vậy các phép tổng hợp nhỏ có thể được kiểm thử bằng dữ liệu tĩnh.

## 10. Cách quyết định trong một dự án thực tế

Khi đang định viết một `reduce` chứa nhiều trường, hãy rà soát theo thứ tự:

1. **Viết ra các câu hỏi nghiệp vụ.** Câu nào trả boolean, câu nào trả phần tử, danh sách, số tổng, hoặc bảng nhóm?
2. **Chọn phép có nghĩa gần nhất.** Dùng `some` cho tồn tại, `find` cho phần tử đầu tiên, `every` cho tất cả, `map` cho biến đổi, `filter` cho chọn lọc; viết `sumBy`, `countBy` hay fold nhóm khi cần.
3. **Xét tính gắn kết.** Các trường `sum` và `count` tạo thành trạng thái tính trung bình; `firstLargePaid` và `hasLargePaid` có thể bị dư; doanh thu theo khách hàng là một phép nhóm độc lập.
4. **Chỉ rõ seed và hành vi khi rỗng.** Tổng rỗng trả `0`; tìm kiếm rỗng trả `undefined`/`null`; trung bình rỗng không xác định; `every([])` trả `true`.
5. **Đảm bảo ranh giới trạng thái.** Mỗi lần gọi tạo seed mới đối với đối tượng hoặc mảng, không sửa dữ liệu của bên gọi và tránh callback có tác dụng phụ.
6. **Tối ưu dựa trên đo lường.** Nếu pipeline tạo quá nhiều trung gian hoặc dữ liệu bắt buộc chỉ duyệt một lượt, hợp nhất các phép liên quan vào một reducer có tên và giao diện rõ ràng.

Cần phân biệt **hợp thành** với **gom tất cả logic vào một chỗ**. Hợp thành cho phép mỗi phép biến đổi giữ trách nhiệm riêng, trong khi một hàm tầng trên kết hợp kết quả thành báo cáo hoàn chỉnh.

## 11. Bài tập vận dụng

**Bài 1 — chọn phép xử lý.** Với mảng `orders` ở đầu bài, hãy viết mỗi yêu cầu bằng một biểu thức rõ nghĩa: (a) có đơn đang chờ thanh toán không; (b) lấy mã đơn bị hủy đầu tiên; (c) lấy danh sách tất cả mã đơn đã trả tiền; (d) tính tổng tiền các đơn đã trả.

**Bài 2 — phát hiện trạng thái dư.** Một reducer có các trường `count`, `sum`, `average` và tính `average = sum / count` ở mỗi phần tử. Trường nào có thể hoãn tính đến cuối? Nêu cách xử lý trường hợp rỗng.

**Bài 3 — hành vi dừng sớm.** Viết ví dụ với `some` và `reduce` để kiểm tra xem danh sách có số âm hay không. Nếu số âm nằm ở đầu danh sách, hai cách khác nhau ở điểm nào?

**Bài 4 — một lượt duyệt có chủ đích.** Giả sử có luồng một triệu giao dịch chỉ đọc được một lần. Cần tính tổng và số lượng giao dịch hợp lệ để tính trung bình. Thiết kế kiểu trạng thái, seed và hàm cập nhật. Giải thích vì sao hai trường này phù hợp ở chung một bộ tích lũy.

**Gợi ý đối chiếu:** bài 1: `orders.some(o => o.status === "pending")`, `orders.find(o => o.status === "cancelled")?.id`, `orders.filter(isPaid).map(o => o.id)`, `sumBy(orders.filter(isPaid), o => o.amountVnd)`; bài 2 bỏ trường `average` khỏi bộ tích lũy, chỉ chia ở cuối khi `count > 0`; bài 3 `some` có thể ngừng ngay khi thấy số âm, `reduce` vẫn duyệt hết; bài 4 dùng `{sum:0,count:0}` và cập nhật hai trường cho mỗi giao dịch phù hợp.

---

**Ghi nhớ:** kỹ năng quan trọng không phải dùng `reduce` cho mọi việc, mà là **chọn phép tính thể hiện đúng mục đích**. Những phép chuyên biệt giúp giảm trách nhiệm của bộ tích lũy, biểu diễn rõ kiểu kết quả và điều kiện dừng; một bộ tích lũy nhiều trường vẫn tốt khi các trường hợp thành một phép tính gắn kết hoặc có lý do hiệu năng cụ thể.
