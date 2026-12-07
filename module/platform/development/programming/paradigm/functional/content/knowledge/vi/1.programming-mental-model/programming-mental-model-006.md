# Quan hệ giữa lập trình hàm, khai báo và hướng đối tượng

## Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt **lập trình khai báo** (declarative), **lập trình mệnh lệnh** (imperative), **lập trình hàm** (functional programming, FP) và **lập trình hướng đối tượng** (object-oriented programming, OOP) theo đúng câu hỏi mà mỗi khái niệm giải quyết.
- Nhận biết những đoạn mã vừa có tính khai báo, vừa sử dụng kỹ thuật FP, hoặc kết hợp FP với OOP.
- Chỉ ra tác dụng phụ, trạng thái có thể thay đổi, ranh giới bất biến và cách tổ chức mã để dễ suy luận, kiểm thử.
- Lựa chọn cách kết hợp các phong cách trong một tình huống thiết kế phần mềm thực tế và giải thích các đánh đổi.

## 1. Ba khái niệm không nằm trên cùng một trục

Lập trình hàm là một **mô hình lập trình** đặt trọng tâm vào việc biến đổi giá trị bằng hàm, đặc biệt là **hàm thuần** (pure function), **dữ liệu bất biến** (immutable data), hàm bậc cao và hợp thành hàm. Đây là một cách suy luận về chương trình: với cùng đầu vào, một hàm thuần luôn cho cùng kết quả quan sát được và không tạo tác dụng phụ.

Lập trình khai báo là một **cách mô tả lời giải**: nêu kết quả hoặc quan hệ mong muốn và để thư viện, trình biên dịch hoặc bộ thực thi quyết định nhiều bước tiến hành. Đối lập thường gặp là phong cách mệnh lệnh, nơi người viết chỉ rõ các bước và sự thay đổi trạng thái.

Lập trình hướng đối tượng là một **cách tổ chức phần mềm** quanh đối tượng có danh tính, dữ liệu/trạng thái và các thao tác hoặc giao diện của chúng. Đóng gói (encapsulation), tính đa hình (polymorphism) và giao tiếp qua phương thức là các cơ chế quan trọng; kế thừa là một lựa chọn thiết kế, không phải điều kiện để mọi chương trình được coi là OOP.

| Góc nhìn | Câu hỏi chính | Công cụ tiêu biểu | Điều không thể suy ra chỉ từ nhãn |
| --- | --- | --- | --- |
| Mệnh lệnh | *Thực hiện các bước nào, theo thứ tự nào?* | Vòng lặp, gán biến, nhánh điều kiện | Có biến cục bộ không đồng nghĩa với có tác dụng phụ ra bên ngoài |
| Khai báo | *Muốn kết quả hoặc quan hệ gì?* | SQL, biểu thức, truy vấn, pipeline biến đổi, giao diện khai báo | Cú pháp khai báo không bảo đảm tính thuần hoặc bất biến |
| FP | *Có thể suy luận bằng các phép biến đổi giá trị và hợp thành hàm không?* | Pure function, immutable data, `map`, `filter`, `reduce`, composition | Không bắt buộc mọi thao tác phải là một biểu thức ngắn hoặc dùng đệ quy |
| OOP | *Dữ liệu, trách nhiệm và hành vi được đóng gói thành đối tượng thế nào?* | Class, object, interface, method, polymorphism | Class không bắt buộc phải giữ trạng thái thay đổi được hoặc gây tác dụng phụ |

Vì trả lời những câu hỏi khác nhau, **khai báo và FP thường đi cùng nhau nhưng không đồng nhất; FP và OOP cũng không loại trừ nhau**. Một chương trình hoàn toàn có thể dùng lớp để tổ chức ranh giới hệ thống, hàm thuần để tính toán và truy vấn khai báo để lấy dữ liệu.

```mermaid
flowchart TD
    A["Thiết kế một chương trình"] --> B["Diễn đạt cách giải"]
    A --> C["Tổ chức dữ liệu và hành vi"]
    B --> D["Mệnh lệnh: nêu các bước"]
    B --> E["Khai báo: nêu kết quả mong muốn"]
    C --> F["FP: hàm và giá trị"]
    C --> G["OOP: đối tượng và giao diện"]
    E -. "thường phối hợp" .-> F
    F -. "có thể kết hợp" .-> G
```

## 2. Cùng một bài toán nhìn từ nhiều phong cách

Xét chức năng báo giá giỏ hàng: mỗi dòng có đơn giá và số lượng; thành viên được giảm 10% tổng tiền hàng, làm tròn xuống đến đồng. Ví dụ dùng **số nguyên đồng Việt Nam** để tránh vấn đề biểu diễn số thập phân; hệ thống tài chính thực tế còn cần quy định rõ về tiền tệ, giới hạn giá trị và quy tắc làm tròn.

```ts
type Line = Readonly<{
  sku: string;
  unitPriceVnd: number;
  quantity: number;
}>;

type CartData = Readonly<{
  lines: readonly Line[];
  loyaltyMember: boolean;
}>;

type Quote = Readonly<{
  subtotalVnd: number;
  discountVnd: number;
  totalVnd: number;
}>;

const cart: CartData = {
  lines: [
    { sku: "BOOK", unitPriceVnd: 120_000, quantity: 2 },
    { sku: "PEN", unitPriceVnd: 10_000, quantity: 3 },
  ],
  loyaltyMember: true,
};
// Tổng trước giảm: 270_000; giảm: 27_000; phải trả: 243_000.
```

### 2.1. Cách viết thiên về mệnh lệnh

```ts
function quoteImperative(input: CartData): Quote {
  let subtotalVnd = 0;

  for (const line of input.lines) {
    subtotalVnd += line.unitPriceVnd * line.quantity;
  }

  const discountVnd = input.loyaltyMember
    ? Math.floor(subtotalVnd / 10)
    : 0;

  return {
    subtotalVnd,
    discountVnd,
    totalVnd: subtotalVnd - discountVnd,
  };
}
```

Mã này mô tả rõ thao tác cộng dồn và sử dụng biến cục bộ `subtotalVnd`. **Nó vẫn là một hàm thuần** trong các giả định đầu vào là giá trị hợp lệ: không ghi đè `input`, không truy cập trạng thái bên ngoài và trả cùng kết quả với cùng đầu vào. Vì thế, không nên đánh đồng *imperative* với *impure*.

### 2.2. Cách viết khai báo theo hướng FP

```ts
const lineTotal = (line: Line): number =>
  line.unitPriceVnd * line.quantity;

const sum = (values: readonly number[]): number =>
  values.reduce((total, value) => total + value, 0);

function quoteFunctional(input: CartData): Quote {
  const subtotalVnd = sum(input.lines.map(lineTotal));
  const discountVnd = input.loyaltyMember
    ? Math.floor(subtotalVnd / 10)
    : 0;

  return {
    subtotalVnd,
    discountVnd,
    totalVnd: subtotalVnd - discountVnd,
  };
}

quoteFunctional(cart);
// { subtotalVnd: 270000, discountVnd: 27000, totalVnd: 243000 }
```

Người đọc thấy các phép biến đổi: **biến dòng hàng thành thành tiền** bằng `map`, sau đó **cộng các thành tiền** bằng `reduce`. Hàm `lineTotal`, `sum` và `quoteFunctional` có thể kiểm thử độc lập, không cần cơ sở dữ liệu hay đồng hồ hệ thống. `map` và `reduce` là **hàm bậc cao** vì nhận hàm khác làm đối số. Ta có thể ghép các bước nhỏ này thành phép tính lớn hơn, tức **hợp thành** (composition).

Việc dùng `map` không tự biến mã thành thuần: callback ghi log, cập nhật biến toàn cục hoặc sửa phần tử đầu vào vẫn có tác dụng phụ. Ngược lại, các vòng lặp thuần ở ví dụ trước hoàn toàn hợp lệ trong thiết kế theo FP khi giúp mã dễ hiểu hơn.

### 2.3. Cách tổ chức bằng đối tượng

```ts
class Cart {
  constructor(private readonly data: CartData) {}

  quote(): Quote {
    return quoteFunctional(this.data);
  }

  withLine(newLine: Line): Cart {
    return new Cart({
      ...this.data,
      lines: [...this.data.lines, newLine],
    });
  }
}

const original = new Cart(cart);
const expanded = original.withLine({
  sku: "ERASER",
  unitPriceVnd: 5_000,
  quantity: 1,
});

original.quote().totalVnd; // 243000
expanded.quote().totalVnd; // 247500
```

Ở đây, lớp `Cart` đóng gói dữ liệu và cung cấp hành vi có tên rõ ràng. Phương thức `quote()` **ủy quyền cho hàm thuần**; `withLine()` **trả về đối tượng mới** thay vì sửa giỏ cũ. Đây là một ví dụ OOP áp dụng nguyên tắc FP.

`readonly` của TypeScript giúp kiểm tra lúc biên dịch; nó không tự đóng băng đối tượng ở thời gian chạy và không bảo vệ hoàn toàn trước tham chiếu có thể sửa được từ bên ngoài. Nếu cần bảo đảm bất biến ở runtime, cần kiểm soát tham chiếu, sao chép tại ranh giới hoặc dùng cấu trúc dữ liệu bất biến thích hợp.

### 2.4. Điều gì thực sự khác nhau?

Ba cách viết trên có thể cho ra cùng một kết quả và cùng quy tắc nghiệp vụ. Khác biệt nằm ở **điểm người đọc chú ý**: trình tự cộng dồn, phép biến đổi dữ liệu, hay giao diện của một đối tượng. Đó là lựa chọn cách biểu đạt và tổ chức, không phải ba thuật toán với ba đáp án khác nhau.

## 3. Vì sao FP thường tạo cảm giác khai báo?

Ở ví dụ `map` rồi `reduce`, ta mô tả *phần tử biến đổi thành gì* và *các giá trị được gộp thế nào*. Chi tiết duyệt phần tử do thư viện xử lý. Việc bỏ bớt các bước điều khiển tường minh làm mã gần với phong cách khai báo.

```ts
type User = Readonly<{ name: string; active: boolean }>;

const activeNames = (users: readonly User[]): string[] =>
  users.filter((user) => user.active)
       .map((user) => user.name);
```

Nhưng khai báo **rộng hơn** FP:

```sql
SELECT customer_id, SUM(amount_vnd) AS total_vnd
FROM payments
WHERE state = 'completed'
GROUP BY customer_id;
```

Truy vấn SQL mô tả quan hệ đầu ra; bộ tối ưu truy vấn chọn kế hoạch thực hiện. Đây là lập trình khai báo, nhưng tác vụ truy vấn một cơ sở dữ liệu ngoài vẫn phụ thuộc trạng thái cơ sở dữ liệu. Tính khai báo của câu truy vấn không khiến toàn bộ thao tác đọc dữ liệu trở thành một hàm thuần.

Tương tự, một thư viện UI có thể cho phép viết giao diện như một hàm của trạng thái, nhưng việc gửi yêu cầu mạng, đọc thời gian hoặc sửa DOM vẫn cần xử lý như những tương tác với thế giới bên ngoài. **Khai báo mô tả cấu trúc lời giải; tính thuần mô tả khả năng dự đoán hành vi và tác dụng phụ**.

## 4. FP và OOP phối hợp tại ranh giới tác dụng phụ

Hệ thống thực tế không thể tránh mọi tác dụng phụ: phải đọc dữ liệu, ghi đơn hàng, gửi thông báo, gọi API. FP hữu ích khi tách phần **quyết định nghiệp vụ** khỏi phần **thực hiện tương tác**. OOP có thể cung cấp các giao diện và đối tượng phụ trách tương tác đó.

```ts
interface OrderStore {
  load(orderId: string): Promise<CartData>;
}

interface QuoteStore {
  save(orderId: string, quote: Quote): Promise<void>;
}

class CheckoutUseCase {
  constructor(
    private readonly orders: OrderStore,
    private readonly quotes: QuoteStore,
  ) {}

  async execute(orderId: string): Promise<Quote> {
    const input = await this.orders.load(orderId);   // I/O
    const result = quoteFunctional(input);            // Tính toán thuần
    await this.quotes.save(orderId, result);          // I/O
    return result;
  }
}
```

`CheckoutUseCase` là một đối tượng phối hợp các phụ thuộc qua interface (một lựa chọn OOP). `quoteFunctional` nhận dữ liệu thuần và trả giá trị thuần (một lựa chọn FP). Trật tự tác vụ I/O vẫn được nêu rõ bằng `await` (mang tính mệnh lệnh). Cả ba cùng tồn tại trong một chức năng.

Mô hình này thường được gọi là **functional core, imperative shell**: phần lõi tính quy tắc và phần vỏ nhận dữ liệu, điều phối tác dụng phụ. Đây là một mẫu thiết kế hữu ích, không phải quy định rằng toàn bộ ứng dụng phải viết bằng một phong cách duy nhất.

Một số dấu hiệu để phát hiện tác dụng phụ hoặc phụ thuộc ngữ cảnh:

- Ghi/đọc biến toàn cục, sửa đối tượng đầu vào, dùng trạng thái có thể thay đổi được chia sẻ giữa nhiều lời gọi.
- Gọi mạng, đọc/ghi tệp hoặc cơ sở dữ liệu, in log, phát thông báo.
- Đọc `Date.now()` hoặc `Math.random()` trực tiếp bên trong phép tính vốn cần kết quả tái lập.

Khi một quy tắc phụ thuộc thời gian, có thể **truyền thời gian vào như dữ liệu**:

```ts
// Thời gian được lấy ở ranh giới hệ thống.
const isExpired = (expiresAtMs: number, nowMs: number): boolean =>
  nowMs >= expiresAtMs;

isExpired(1_800_000_000_000, 1_800_000_000_001); // true
```

Nhờ vậy phần quyết định `isExpired` không tự đọc đồng hồ và dễ kiểm thử ở các mốc thời gian cụ thể. Việc lưu hay gửi kết quả vẫn thuộc về lớp điều phối.

## 5. Các khái niệm FP mở rộng góc nhìn thiết kế

Những khái niệm sau liên hệ đến cách nghĩ bằng giá trị và phép biến đổi, nhưng không phải điều kiện tiên quyết để một chương trình kết hợp FP, khai báo và OOP.

**Hàm bậc cao và hợp thành.** Hàm có thể được truyền như dữ liệu và ghép thành pipeline. Ta có thể dùng `map` để biến đổi, `filter` để chọn và `reduce` để tổng hợp. Đừng biến một chuỗi dài thành mục tiêu tự thân: tách biến trung gian có tên thường giúp diễn đạt quy tắc rõ hơn.

**Đệ quy.** Với cấu trúc đệ quy như cây, cách định nghĩa hàm theo trường hợp cơ sở và bài toán con thường tự nhiên hơn nhiều vòng lặp lồng nhau. Tuy nhiên, trong JavaScript/TypeScript, đệ quy sâu có thể tràn ngăn xếp; vòng lặp hoặc ngăn xếp tường minh đôi khi an toàn hơn. FP không đồng nghĩa với cấm vòng lặp.

**Đánh giá lười (lazy evaluation).** Biểu thức chỉ được tính khi cần. Ví dụ, generator JavaScript có thể tạo các giá trị theo yêu cầu:

```ts
function* sequence(): Generator<number> {
  let n = 1;
  while (true) yield n++;
}

const values = sequence();
values.next().value; // 1
values.next().value; // 2
```

Generator giữ trạng thái lặp nội bộ nhưng chỉ tạo giá trị khi được yêu cầu. `Array.map()` thông thường của JavaScript lại **eager**, tạo một mảng kết quả ngay. Việc dùng API trông có vẻ FP không bảo đảm toàn bộ hệ thống được đánh giá lười.

**Functor và Monad.** Đây là các phép trừu tượng về cách biến đổi hoặc nối các phép tính trong một *ngữ cảnh* như `Option` (có hoặc không có giá trị). Với `Option<A>`, `map` nhận `A -> B` và cho `Option<B>`; `flatMap` nhận `A -> Option<B>` và cho `Option<B>`, tránh kết quả lồng kiểu `Option<Option<B>>` khi nối bước có thể thất bại.

```ts
type Option<T> =
  | { readonly kind: "some"; readonly value: T }
  | { readonly kind: "none" };

function mapOption<A, B>(o: Option<A>, f: (x: A) => B): Option<B> {
  return o.kind === "some"
    ? { kind: "some", value: f(o.value) }
    : { kind: "none" };
}

function flatMapOption<A, B>(
  o: Option<A>,
  f: (x: A) => Option<B>,
): Option<B> {
  return o.kind === "some" ? f(o.value) : { kind: "none" };
}
```

Trong thực hành, các phép trừu tượng này còn phải tuân thủ những **quy luật hợp thành** tương ứng; chỉ có phương thức tên `map` hay `flatMap` chưa đủ để chứng minh một kiểu dữ liệu là Functor hoặc Monad hợp lệ. Mục đích ở đây là thấy việc kết hợp các phép biến đổi có thể được mô tả có hệ thống, thay vì gắn nhãn “FP” cho mọi đoạn code sử dụng callback.

## 6. Đánh đổi khi chọn cách phối hợp

| Tình huống | Lựa chọn thường phù hợp | Điểm cần cân nhắc |
| --- | --- | --- |
| Quy tắc tính giá, phân quyền, kiểm tra hợp lệ | Hàm thuần nhận dữ liệu tường minh | Quy định rõ đầu vào, trường hợp lỗi và quy tắc làm tròn |
| Quy trình tải, lưu, gửi thông báo | Service/use case với các interface hoặc hàm điều phối | Tác dụng phụ, thứ tự thực hiện, giao dịch, retry và lỗi I/O |
| Mô hình có vòng đời, danh tính và hành vi riêng | Đối tượng đóng gói trạng thái và trách nhiệm | Tránh trạng thái ẩn khó kiểm thử, nhất là trạng thái chia sẻ |
| Biến đổi một tập dữ liệu | `map`/`filter`/`reduce` hoặc truy vấn khai báo | Pipeline nhiều lượt có thể tốn bộ nhớ; đo hiệu năng trước khi tối ưu |
| Dữ liệu lớn hoặc luồng không hữu hạn | Iterator, generator hoặc API stream thích hợp | Quản lý tài nguyên, thứ tự đánh giá và khả năng xử lý lỗi |
| Cấu trúc cây, biểu thức lồng nhau | Đệ quy hoặc thuật toán duyệt cây | Độ sâu ngăn xếp, tính dễ đọc và chi phí cấp phát |

Hai trường phái thường được đặt đối lập là **dữ liệu + hàm** và **đối tượng + phương thức**. Trong thực tế, có thể dùng dữ liệu bất biến ở biên module, hàm thuần cho quyết định và object/interface cho các phụ thuộc có vòng đời. Sự kết hợp hợp lý phụ thuộc vào kiểu bài toán, khả năng bảo trì của nhóm và ràng buộc hiệu năng.

Không nên tối ưu theo số dòng code hoặc mức độ “thuần FP”. Một pipeline tạo nhiều mảng trung gian có thể rõ ràng nhưng tốn cấp phát; một vòng lặp đơn thuần có thể nhanh và dễ hiểu hơn. Ngược lại, trạng thái ẩn trong nhiều đối tượng cùng sửa dữ liệu khiến việc suy luận theo thời gian khó hơn. Hãy **đo đạc** khi hiệu năng thực sự là vấn đề và **cô lập tác dụng phụ** khi tính đúng đắn là ưu tiên.

## 7. Những nhầm lẫn phổ biến

1. **“Khai báo nghĩa là FP.”** Sai: SQL là ví dụ khai báo nhưng thao tác với dữ liệu ngoài; FP tập trung thêm vào phép biến đổi và khả năng suy luận về tác dụng phụ.
2. **“Có class là không thể dùng FP.”** Sai: phương thức có thể gọi hàm thuần, trả đối tượng bất biến và sử dụng hợp thành hàm.
3. **“Hễ `map`/`reduce` là không có tác dụng phụ.”** Sai: callback vẫn có thể ghi log, sửa trạng thái hoặc gọi API.
4. **“Dùng vòng lặp là vi phạm FP.”** Sai: biến cục bộ trong một hàm thuần không nhất thiết làm thay đổi hành vi quan sát được từ bên ngoài.
5. **“`readonly` bảo đảm bất biến tuyệt đối.”** Sai: trong TypeScript, `readonly` chủ yếu có tác dụng lúc biên dịch; việc chia sẻ tham chiếu có thể gây thay đổi ở runtime.
6. **“FP có nghĩa là không thực hiện I/O.”** Sai: ứng dụng cần I/O; vấn đề thiết kế là biểu diễn, kiểm soát và cô lập nó để phần quyết định có thể kiểm thử độc lập.

## 8. Câu hỏi tự kiểm tra

1. Một hàm TypeScript dùng `for` và biến cộng dồn cục bộ nhưng không đụng vào dữ liệu ngoài có thể là pure function không? Vì sao?
2. Vì sao một câu truy vấn SQL được xem là khai báo nhưng việc đọc kết quả truy vấn không nhất thiết thuần?
3. Trong ví dụ `CheckoutUseCase`, phần nào thuộc tổ chức OOP, phần nào là tính toán FP và phần nào có tác dụng phụ?
4. Nếu `Cart.withLine()` sửa trực tiếp mảng `lines` đã được truyền từ bên ngoài, rủi ro phát sinh là gì? Cần kiểm soát ranh giới dữ liệu ra sao?
5. Khi nào vòng lặp sẽ phù hợp hơn pipeline `map`/`filter`? Khi nào generator hữu ích hơn mảng được tính ngay?

**Điểm cần nắm:** Khai báo nói về cách mô tả kết quả; FP nói về hàm, giá trị và cách suy luận về hiệu ứng; OOP nói về cách đóng gói và phối hợp trách nhiệm. Thiết kế tốt có thể sử dụng cả ba để mã rõ nghĩa, có ranh giới tác dụng phụ và dễ kiểm thử.
