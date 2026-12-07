# Nhìn chương trình như quá trình biến đổi dữ liệu qua các hàm

Trong lập trình hàm (*Functional Programming*), một cách tư duy quan trọng là xem chương trình như **quá trình biến đổi các giá trị đầu vào thành giá trị đầu ra bằng những hàm có ý nghĩa rõ ràng**. Thay vì bắt đầu bằng câu hỏi “đối tượng nào cần đổi trạng thái?” hoặc “cần thực hiện những lệnh nào?”, ta thường bắt đầu bằng ba câu hỏi:

1. Dữ liệu đầu vào có hình dạng và ý nghĩa gì?
2. Cần áp dụng những phép biến đổi nào để thu được kết quả?
3. Những tương tác với thế giới bên ngoài (đọc tệp, gọi API, ghi cơ sở dữ liệu, lấy thời gian, ghi log) nằm ở đâu?

Cách nhìn này là nền tảng để học **hàm thuần (pure function)**, **dữ liệu bất biến (immutability)**, **hàm bậc cao**, **hợp thành hàm**, **đệ quy** và **đánh giá lười (lazy evaluation)**. Nó cũng giúp hiểu vì sao các khái niệm như Functor và Monad xuất hiện khi dữ liệu có thể vắng mặt, có lỗi hoặc phải xử lý trong một ngữ cảnh nhất định. Đây là một mô hình tư duy để thiết kế và suy luận về phần mềm; không bắt buộc mọi dòng mã đều phải dùng cú pháp hàm.

## 1. Chuyển từ chuỗi lệnh sang luồng dữ liệu

Xét yêu cầu: từ danh sách đơn hàng, tính tổng tiền của các đơn đã thanh toán. Ta có thể mô tả kết quả trước khi nghĩ đến vòng lặp hay biến tạm:

```text
Danh sách đơn hàng
    │
    ▼
Giữ lại đơn đã thanh toán       filter
    │
    ▼
Lấy số tiền của từng đơn       map
    │
    ▼
Cộng các số tiền               reduce
    │
    ▼
Tổng doanh thu đã thanh toán
```

Mỗi bước nhận một giá trị, áp dụng một quy tắc và trả về giá trị khác. Ta có thể diễn đạt toàn bộ phép tính là:

\[
\operatorname{doanhThu}(D)
= \operatorname{sum}\bigl(\operatorname{map}(\operatorname{soTien},\operatorname{filter}(\operatorname{daThanhToan},D))\bigr)
\]

Trong biểu thức trên, `D` là danh sách đơn hàng. `filter` chọn phần tử thỏa điều kiện, `map` chuyển mỗi phần tử sang một giá trị mới, còn `sum` gộp các giá trị thành kết quả. Thứ tự biến đổi có ý nghĩa: muốn cộng tiền của đơn đã thanh toán, ta cần biết đơn nào đã thanh toán trước khi lấy số tiền.

Ví dụ TypeScript sau thể hiện trực tiếp luồng dữ liệu ấy. Đơn vị tiền là **xu (cents)** dưới dạng số nguyên để tránh đưa sai số số thực vào ví dụ tính tổng:

```ts
type OrderStatus = "paid" | "pending" | "refunded";

type Order = Readonly<{
  id: string;
  amountCents: number;
  status: OrderStatus;
}>;

const isPaid = (order: Order): boolean => order.status === "paid";
const amountOf = (order: Order): number => order.amountCents;

const sumCents = (amounts: readonly number[]): number =>
  amounts.reduce((total, amount) => total + amount, 0);

const paidRevenueCents = (orders: readonly Order[]): number =>
  sumCents(orders.filter(isPaid).map(amountOf));

const sample: readonly Order[] = [
  { id: "A", amountCents: 1250, status: "paid" },
  { id: "B", amountCents: 3000, status: "pending" },
  { id: "C", amountCents: 750, status: "paid" },
];

console.assert(paidRevenueCents(sample) === 2000);
```

Ở đây `paidRevenueCents` mô tả **kết quả cần tính** qua những phép biến đổi có tên; mỗi phép biến đổi có thể kiểm tra và tái sử dụng riêng. Quy tắc nghiệp vụ của ví dụ là chỉ tính đơn có `status === "paid"`; nếu hệ thống có hoàn tiền từng phần hay các loại giao dịch khác, cần mô hình hóa quy tắc đó thành đầu vào và hàm bổ sung.

Điều cốt lõi không nằm ở việc thay mọi vòng lặp bằng `map` và `reduce`. Cùng phép tính trên có thể dùng vòng lặp và một biến tổng cục bộ mà vẫn là hàm thuần. Tư duy biến đổi dữ liệu quan tâm đến **đầu vào, đầu ra, quy tắc và khả năng suy luận**, không chỉ hình thức cú pháp.

## 2. Hàm như một phép biến đổi có hợp đồng

Một hàm có thể được xem như ánh xạ từ miền giá trị đầu vào sang miền giá trị đầu ra:

\[
f : A \rightarrow B
\]

Trong mã, kiểu `A` và `B` giúp diễn đạt hợp đồng ấy. Ví dụ `isPaid: Order → boolean`, `amountOf: Order → number`, còn `paidRevenueCents: readonly Order[] → number`.

**Hàm thuần** có hai đặc điểm quan trọng:

- Với cùng đầu vào, hàm luôn cho cùng kết quả (giả sử các giá trị đầu vào không bị thay đổi từ bên ngoài).
- Việc gọi hàm không gây tác dụng phụ có thể quan sát từ bên ngoài, chẳng hạn ghi vào biến toàn cục, chỉnh sửa đối tượng được chia sẻ, gửi yêu cầu mạng hay ghi tệp.

Nhờ đó, có thể thay một lời gọi hàm bằng giá trị kết quả của nó mà không làm đổi ý nghĩa chương trình; tính chất này gọi là **tính thay thế tham chiếu** (*referential transparency*).

```ts
// Thuần: thời điểm được truyền vào một cách tường minh.
const isExpired = (expiresAtMs: number, nowMs: number): boolean =>
  expiresAtMs <= nowMs;

// Không thuần: kết quả phụ thuộc thời gian lúc hàm chạy.
const isExpiredNow = (expiresAtMs: number): boolean =>
  expiresAtMs <= Date.now();
```

`Date.now()` không phải lúc nào cũng sai: ứng dụng thật vẫn phải lấy thời gian. Nhưng nếu lấy thời gian ở ranh giới ứng dụng rồi truyền `nowMs` vào hàm xử lý, phần quy tắc có thể được kiểm thử ở bất kỳ mốc thời gian nào mà không cần mô phỏng đồng hồ.

| Câu hỏi khi đọc một hàm | Dấu hiệu dễ suy luận | Dấu hiệu cần xem xét |
| --- | --- | --- |
| Kết quả phụ thuộc vào đâu? | Tham số truyền vào | Đồng hồ, biến toàn cục, trạng thái ẩn |
| Hàm có thay đổi dữ liệu được chia sẻ không? | Trả về giá trị mới | Ghi đè phần tử trong đầu vào |
| Hàm có tương tác bên ngoài không? | Chỉ tính toán | Gọi API, ghi DB, ghi log ngay trong logic |
| Có thể thử nghiệm riêng không? | Gọi hàm với dữ liệu mẫu | Phải khởi động nhiều dịch vụ mới chạy được |

Hàm thuần không đồng nghĩa với “không được dùng biến cục bộ”. Chẳng hạn, dùng `let total` trong một vòng lặp rồi trả về tổng vẫn có thể là thuần nếu không đọc/ghi trạng thái được chia sẻ và không làm thay đổi đầu vào. Tính thuần là **thuộc tính của hành vi quan sát được**, không phải danh sách từ khóa bị cấm.

## 3. Dữ liệu bất biến giúp từng bước độc lập

Nếu một bước sửa trực tiếp dữ liệu đang được bước khác sử dụng, việc xác định “giá trị tại thời điểm nào?” sẽ phức tạp. Với lối tư duy bất biến, ta tạo giá trị mới khi cần thay đổi thông tin:

```ts
type CartItem = Readonly<{ sku: string; quantity: number }>;

const increaseQuantity = (
  items: readonly CartItem[],
  targetSku: string
): readonly CartItem[] =>
  items.map((item) =>
    item.sku === targetSku
      ? { ...item, quantity: item.quantity + 1 }
      : item
  );

const original: readonly CartItem[] = [
  { sku: "BOOK", quantity: 1 },
];
const updated = increaseQuantity(original, "BOOK");

// original[0].quantity vẫn là 1; updated[0].quantity là 2.
```

Đầu vào `original` không bị thay đổi nên có thể được dùng để so sánh, hoàn tác hoặc truyền cho một phép biến đổi khác. Với cấu trúc lồng nhau, toán tử spread (`...`) chỉ sao chép **một mức**; muốn cập nhật an toàn thuộc tính sâu hơn phải sao chép các mức bị thay đổi hoặc dùng cấu trúc dữ liệu phù hợp. `Readonly` trong TypeScript chủ yếu giúp kiểm tra kiểu lúc biên dịch, không tự đóng băng đối tượng khi chương trình chạy.

Bất biến không có nghĩa là lúc nào cũng phải sao chép toàn bộ dữ liệu. Trong một hàm thuần, có thể tạo và chỉnh sửa một bộ đệm **chỉ thuộc sở hữu nội bộ**, sau đó trả về kết quả mà không để lộ tham chiếu có thể sửa. Điều cần bảo vệ là không có sự thay đổi ngoài dự kiến đối với dữ liệu được chia sẻ và các giá trị mà người gọi đang nắm giữ.

## 4. Hàm bậc cao và hợp thành tạo nên đường ống

**Hàm bậc cao** (*higher-order function*) là hàm nhận một hàm khác làm tham số hoặc trả về một hàm. `filter`, `map` và `reduce` là các ví dụ quen thuộc:

| Phép biến đổi | Ý nghĩa | Hình dạng kết quả |
| --- | --- | --- |
| `filter(predicate)` | Chọn các phần tử thỏa điều kiện | Danh sách có thể ngắn hơn |
| `map(transform)` | Biến đổi từng phần tử | Danh sách giữ số lượng phần tử |
| `reduce(combine, initial)` | Gộp nhiều phần tử vào một giá trị tích lũy | Một giá trị tổng hợp |
| `flatMap(transform)` | Biến đổi mỗi phần tử thành một danh sách rồi làm phẳng một mức | Danh sách có độ dài thay đổi |

Khi các bước có kiểu tương thích, chúng có thể **hợp thành** (*compose*): đầu ra của hàm này trở thành đầu vào của hàm kế tiếp. Nếu `f: A → B` và `g: B → C`, thì `g ∘ f: A → C`, với `(g ∘ f)(x) = g(f(x))`.

```ts
const multiplyByTwo = (value: number): number => value * 2;
const addOne = (value: number): number => value + 1;

const transform = (value: number): number =>
  addOne(multiplyByTwo(value));

transform(3); // 7: thực hiện multiplyByTwo trước, rồi addOne
```

Trong ví dụ đơn hàng, `orders.filter(isPaid).map(amountOf)` cũng là một chuỗi phép biến đổi, dù dùng phương thức của mảng thay vì một hàm `compose` tổng quát. Đặt tên các hàm nhỏ theo **nghĩa nghiệp vụ** thường làm mã dễ đọc hơn những biểu thức lambda dài lồng vào nhau.

Hợp thành đặc biệt dễ suy luận khi từng bước là thuần. Chẳng hạn, đối với các hàm thuần `f`, `g`, ta có thể suy luận:

```ts
values.map(f).map(g);
// Có cùng các giá trị phần tử với:
values.map((value) => g(f(value)));
```

Sự tương đương có thể bị phá vỡ nếu `f` hoặc `g` ghi log, sửa đối tượng dùng chung, phụ thuộc vào số lần gọi hay ném lỗi khác nhau do trạng thái ngoài. Bởi vậy, tính thuần vừa giúp kiểm thử vừa tạo cơ sở cho việc thay đổi hoặc tối ưu đường ống.

## 5. Đặt tác dụng phụ ở ranh giới ứng dụng

Ứng dụng thực tế không thể tránh tác dụng phụ: cần nhận HTTP request, truy vấn dữ liệu, hiển thị kết quả và lưu thay đổi. Một cách tổ chức dễ hiểu là **phần bao ngoài thực hiện I/O; phần bên trong biến đổi dữ liệu**:

```mermaid
flowchart LR
    A[HTTP / DB / Tệp] --> B[Đọc và kiểm tra dữ liệu]
    B --> C[Hàm biến đổi thuần]
    C --> D[Kết quả nghiệp vụ]
    D --> E[API / UI / Lưu trữ]
```

```ts
// Hàm nghiệp vụ: thuần và không biết dữ liệu được lấy từ đâu.
const calculate = (orders: readonly Order[]): number =>
  paidRevenueCents(orders);

// Hàm điều phối: làm việc với các nguồn vào/ra có tác dụng phụ.
async function displayRevenue(
  loadOrders: () => Promise<readonly Order[]>,
  publishCents: (amount: number) => void
): Promise<void> {
  const orders = await loadOrders();
  const result = calculate(orders);
  publishCents(result);
}
```

`loadOrders` và `publishCents` là những khả năng được truyền vào từ bên ngoài. Chúng có thể gọi API hoặc ghi giao diện; `calculate` thì chỉ xử lý các giá trị. Điều này cho phép kiểm thử quy tắc tính doanh thu bằng một mảng tĩnh, và kiểm thử riêng cách ứng dụng xử lý lỗi mạng hoặc cập nhật giao diện.

Không nên coi `loadOrders(): Promise<readonly Order[]>` là bảo đảm dữ liệu JSON nhận từ mạng đã hợp lệ. Ở ranh giới thực tế, ta vẫn phải kiểm tra kiểu dữ liệu, giá trị số tiền và trạng thái hợp lệ trước khi biến chúng thành `Order`.

## 6. Biến đổi dữ liệu cũng phải xử lý trường hợp thất bại

Không phải mọi đầu vào đều có thể biến đổi thành đầu ra mong muốn. Ví dụ, một chuỗi chứa số tiền có thể không phải số nguyên hợp lệ. Thay vì che giấu khả năng thất bại, ta biểu diễn nó trong **kiểu kết quả**:

```ts
type Result<T> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; error: string }>;

const parseCents = (input: string): Result<number> => {
  const cents = Number(input);

  return Number.isSafeInteger(cents) && cents >= 0
    ? { ok: true, value: cents }
    : { ok: false, error: "Số tiền xu không hợp lệ" };
};

parseCents("1250");  // { ok: true, value: 1250 }
parseCents("12.5");  // { ok: false, error: ... }
```

Hàm `parseCents` vẫn là hàm thuần: nó không thay đổi dữ liệu ở nơi khác, và đầu vào giống nhau cho kết quả giống nhau. Sự khác biệt nằm ở hợp đồng đầu ra `Result<number>` thay vì `number`. Bước tiếp theo phải xét `ok` trước khi dùng `value`; nhờ vậy nhánh lỗi được thể hiện tường minh. Ví dụ này chấp nhận chuỗi chuyển được thành số nguyên không âm; hệ thống thực tế có thể cần kiểm tra định dạng chặt chẽ hơn (chẳng hạn từ chối khoảng trắng hoặc ký hiệu khoa học).

Chính nhu cầu **tiếp tục biến đổi khi có giá trị, nhưng giữ nguyên ngữ cảnh khi vắng giá trị hoặc gặp lỗi** dẫn tới những công cụ trừu tượng hơn:

- **Functor**: một cấu trúc/ngữ cảnh hỗ trợ `map` để biến đổi giá trị bên trong mà giữ kiểu ngữ cảnh. `Array<T>` ánh xạ trên từng phần tử; một `Option<T>` có thể ánh xạ khi có giá trị và giữ nguyên trạng thái `None` khi không có.
- **Monad**: ngoài thao tác ánh xạ, hỗ trợ kết nối các bước mà **bản thân bước tiếp theo cũng trả về cùng loại ngữ cảnh**, thường được gọi là `flatMap`, `bind` hoặc `andThen`. Điều này tránh lồng nhiều tầng ngữ cảnh như `Result<Result<T>>` trong các chuỗi xử lý phụ thuộc nhau.

Ở mức mô hình tư duy, ta chỉ cần nắm: `map` diễn đạt “biến đổi một giá trị trong ngữ cảnh”; `flatMap` diễn đạt “biến đổi tiếp bằng một hàm cũng tạo ra ngữ cảnh”. Những abstraction này hữu ích khi lặp lại cùng quy tắc lan truyền lỗi, giá trị thiếu hoặc nhiều kết quả. Không cần đưa Functor/Monad vào mọi bài toán đơn giản chỉ để mã trông “mang phong cách hàm”.

## 7. Đệ quy và đánh giá lười cũng là biến đổi dữ liệu

Một chuỗi `map`/`filter` phù hợp với danh sách phẳng, nhưng dữ liệu cũng có thể có **cấu trúc đệ quy** như cây thư mục, cây cú pháp hay danh mục lồng nhau. Khi đó, hàm xử lý một nút có thể kết hợp kết quả xử lý các nút con:

```ts
type TreeNode = Readonly<{
  name: string;
  children: readonly TreeNode[];
}>;

const countNodes = (node: TreeNode): number =>
  1 + node.children.reduce(
    (total, child) => total + countNodes(child),
    0
  );
```

Ở trường hợp cơ sở, nút lá có `children` rỗng nên tổng từ `reduce` bằng `0` và kết quả là `1`. Với nút có con, ta cộng kết quả của những cây con. Đây vẫn là một phép biến đổi `TreeNode → number`. Với cây cực sâu, đệ quy có thể vượt giới hạn ngăn xếp; thuật toán dùng ngăn xếp tường minh có thể phù hợp hơn.

**Đánh giá lười** (*lazy evaluation*) là trì hoãn thực hiện phép biến đổi đến khi cần kết quả. `Array.prototype.map` và `filter` trong JavaScript xử lý ngay và tạo mảng trung gian. `Generator` cho phép tạo lần lượt từng giá trị khi được yêu cầu:

```ts
function* paidAmounts(
  orders: Iterable<Order>
): Generator<number> {
  for (const order of orders) {
    if (order.status === "paid") {
      yield order.amountCents;
    }
  }
}

const iterator = paidAmounts(sample);
iterator.next(); // { value: 1250, done: false }
iterator.next(); // { value: 750, done: false }
```

Với nguồn dữ liệu lớn hoặc chỉ cần một số kết quả đầu, cách xử lý theo nhu cầu có thể giảm bộ nhớ và công việc không cần thiết. Tuy nhiên, tính lười **không tự bảo đảm tính thuần**: generator vẫn có thể đọc trạng thái ngoài, và việc duyệt nhiều lần có thể cho kết quả khác nhau nếu nguồn vào thay đổi. Cần phân biệt *khi nào* tính toán diễn ra với *tính toán có tác dụng phụ hay không*.

## 8. Khi nào mô hình này có ích, và các đánh đổi

Lối tư duy biến đổi dữ liệu đặc biệt phù hợp với các bài toán xử lý danh sách, chuẩn hóa input, tính toán nghiệp vụ, xử lý sự kiện, phân tích dữ liệu, quy tắc xác thực và xây dựng pipeline. Nó có những lợi ích và giới hạn cụ thể:

| Khía cạnh | Lợi ích | Điểm cần cân nhắc |
| --- | --- | --- |
| Khả năng đọc hiểu | Các bước có tên và kiểu dữ liệu rõ ràng | Quá nhiều hàm một dòng có thể làm mất mạch đọc |
| Kiểm thử | Hàm thuần chạy được với input cố định | Vẫn phải kiểm thử I/O, tích hợp và xử lý lỗi thực tế |
| Trạng thái | Ít lỗi do chỉnh sửa dữ liệu được chia sẻ | Sao chép cấu trúc lớn có thể tốn bộ nhớ/CPU |
| Hợp thành | Tái sử dụng các phép biến đổi nhỏ | Kiểu dữ liệu và thứ tự bước phải tương thích |
| Xử lý dữ liệu lớn | Có thể dùng iterator/stream để tính theo nhu cầu | Lười có thể làm khó dự đoán thời điểm lỗi hoặc tác dụng phụ |
| Trừu tượng | `Result`, `Option`, `map`, `flatMap` nhất quán hóa xử lý | Khái niệm mới tạo chi phí học tập nếu dùng quá mức |

Với mảng lớn, nhiều bước `filter().map().reduce()` có thể tạo mảng trung gian. Khi đo đạc cho thấy đây là điểm nghẽn, có thể dùng một lần duyệt, iterator, streaming hoặc cấu trúc dữ liệu chuyên biệt. Đừng kết luận rằng “càng nhiều phép hợp thành càng tối ưu”; ưu tiên mô hình rõ nghĩa, sau đó đo hiệu năng trong bối cảnh thật.

Một lỗi thường gặp là giấu tác dụng phụ trong một phép biến đổi tưởng như thuần:

```ts
// Khó suy luận: map vừa tạo dữ liệu vừa thay đổi trạng thái ngoài.
const audit: string[] = [];
const amounts = sample.map((order) => {
  audit.push(order.id);
  return order.amountCents;
});
```

Ở ví dụ này, thứ tự và số lần thực thi callback ảnh hưởng đến `audit`. Nếu mục tiêu là tạo cả danh sách số tiền lẫn danh sách mã đơn, tốt hơn nên **trả về hai giá trị như dữ liệu** rồi để phần điều phối quyết định có cần ghi log hay không.

## 9. Quy trình thực hành khi thiết kế một chức năng

Khi nhận một yêu cầu xử lý dữ liệu mới, có thể đi từ ngoài vào trong theo các bước sau:

1. **Định nghĩa input và output**: xác định kiểu, đơn vị đo, điều kiện hợp lệ và các trường hợp thiếu dữ liệu.
2. **Viết các phép biến đổi theo ngôn ngữ nghiệp vụ**: ví dụ `selectPaidOrders`, `extractAmounts`, `sumCents`, thay vì bắt đầu từ thao tác với biến tạm.
3. **Chọn hợp đồng cho lỗi**: input không hợp lệ sẽ bị từ chối, loại bỏ có chủ đích hay trả về `Result`? Quyết định này phải rõ ràng.
4. **Ghép các bước**: kiểm tra đầu ra của bước trước đúng là đầu vào mà bước sau mong đợi; chỉ trừu tượng hóa các bước thực sự được tái sử dụng hoặc cần đặt tên.
5. **Khoanh vùng I/O**: việc tải dữ liệu, đọc đồng hồ và hiển thị kết quả thuộc phần điều phối; truyền các giá trị cần thiết vào hàm nghiệp vụ.
6. **Kiểm thử các ví dụ và biên**: dữ liệu rỗng, trạng thái khác nhau, số tiền bằng 0, dữ liệu lỗi và số lượng phần tử lớn.

**Bài tự luyện.** Với `sample` ở mục 1, hãy viết `paidOrderCount(orders): number` để đếm đơn đã thanh toán mà không sửa mảng đầu vào. Sau đó viết `paidRevenueAbove(orders, minCents): number` để tính tổng tiền của các đơn đã thanh toán có `amountCents > minCents`. Tự kiểm tra các trường hợp: mảng rỗng; không có đơn thanh toán; ngưỡng `1000` cho dữ liệu mẫu (kết quả doanh thu phải là `1250`). Hãy xác định phần nào là quy tắc thuần và phần nào sẽ là tác dụng phụ nếu ứng dụng hiển thị kết quả này trên giao diện.

## Ghi nhớ

Hãy hình dung chương trình như **một dòng chảy của các giá trị có kiểu và ý nghĩa xác định**. Hàm thuần diễn đạt quy tắc biến đổi; dữ liệu bất biến giúp các bước không can thiệp ngoài dự kiến vào nhau; hàm bậc cao và hợp thành kết nối những quy tắc nhỏ; đệ quy xử lý cấu trúc lồng nhau; lazy evaluation quyết định khi nào cần tạo kết quả; còn các mô hình như `Result`, Functor và Monad giúp tổ chức chuỗi biến đổi khi có thêm ngữ cảnh hoặc khả năng thất bại. Chương trình vẫn phải tương tác với thế giới bên ngoài, nhưng việc tách rõ ranh giới giữa **tính toán giá trị** và **thực hiện tác dụng phụ** làm cho phần logic dễ kiểm tra, suy luận và thay đổi hơn.
