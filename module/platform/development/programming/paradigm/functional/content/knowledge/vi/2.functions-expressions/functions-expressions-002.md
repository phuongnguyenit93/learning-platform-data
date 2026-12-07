# Phân biệt hàm toán học, hàm trong chương trình và phương thức

Trong **lập trình hàm (Functional Programming)**, từ *hàm* xuất hiện ở nhiều ngữ cảnh: hàm trong toán học, hàm do lập trình viên định nghĩa và phương thức được gọi qua một đối tượng hoặc một kiểu dữ liệu. Chúng có liên hệ chặt chẽ nhưng không đồng nhất. Hiểu rõ sự khác biệt giúp ta nhận ra khi nào một phép tính có thể được suy luận như công thức toán học, khi nào kết quả phụ thuộc vào trạng thái, và việc đặt hành vi trong một lớp có ảnh hưởng gì đến thiết kế chương trình.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Diễn giải hàm toán học dưới dạng ánh xạ từ miền xác định sang tập giá trị đích.
2. Phân biệt một hàm trong chương trình với hàm toán học, đặc biệt về thực thi và tác dụng phụ (*side effect*).
3. Nhận diện phương thức (*method*), đối tượng nhận lời gọi (*receiver*) và sự khác nhau giữa phương thức thể hiện với phương thức tĩnh.
4. Đánh giá riêng hai câu hỏi: **hành vi được tổ chức ở đâu?** và **hành vi có thuần khiết (*pure*) hay không?**

## 1. Hàm toán học: một quy tắc ánh xạ

Cho hai tập hợp \(A\) và \(B\). Một **hàm toán học** \(f: A \rightarrow B\) gán cho **mỗi** phần tử \(x \in A\) **đúng một** giá trị \(f(x) \in B\).

Ví dụ, xét:

\[
f: \mathbb{Z} \rightarrow \mathbb{Z}, \qquad f(x) = x^2.
\]

Với quy tắc này, \(f(3)=9\), \(f(-3)=9\) và mỗi khi xét cùng đầu vào \(3\), giá trị tương ứng vẫn là \(9\). Hai đầu vào khác nhau **có thể** cho cùng đầu ra; điều kiện của hàm chỉ là một đầu vào không có hai đầu ra khác nhau.

Ba điểm cần tách biệt:

- **Miền xác định (domain)**: tập các đầu vào mà hàm nhận; ở ví dụ trên là \(\mathbb{Z}\).
- **Tập đích (codomain)**: tập mà đầu ra được quy định phải thuộc về; ở đây cũng là \(\mathbb{Z}\). *Tập giá trị thực sự đạt được* (image/range) chỉ gồm các số chính phương không âm.
- **Quy tắc ánh xạ**: mô tả mối quan hệ giữa đầu vào và đầu ra; có thể viết bằng công thức, định nghĩa từng trường hợp hoặc đặc tả trừu tượng mà chưa cần thuật toán để thực thi.

Hàm toán học tự thân không nói tới bộ nhớ, đồng hồ, tệp tin, mạng, thứ tự chạy lệnh hay việc cập nhật biến. Trong mô hình này, biểu thức \(f(3)\) có thể thay bằng \(9\) trong lập luận mà không làm thay đổi ý nghĩa.

Điều kiện **mỗi đầu vào trong miền xác định đều có một kết quả** cũng quan trọng. Ví dụ \(h(x)=1/x\) không xác định tại \(x=0\) khi xét trên các số thực; để trở thành một hàm \(h: A\to\mathbb{R}\), ta chọn \(A=\mathbb{R}\setminus\{0\}\) hoặc định nghĩa thêm cách xử lý số \(0\). Miền xác định là một phần của định nghĩa hàm, không phải chi tiết có thể bỏ qua.

## 2. Hàm trong chương trình: một đơn vị hành vi được thực thi

Trong ngôn ngữ lập trình, **hàm chương trình** là một đơn vị mã có thể được gọi, nhận đối số, thực hiện các bước tính toán và thường trả về một giá trị. Ví dụ trong TypeScript:

```ts
function square(x: number): number {
  return x * x;
}

const result = square(3); // 9
```

Ở đây, `square` là **tên/tham chiếu tới hàm**, `x` là **tham số** (*parameter*) trong khai báo, `3` là **đối số** (*argument*) khi gọi, còn `square(3)` là biểu thức gọi hàm cho giá trị `9`.

Hàm `square` hiện thực một quy tắc gần với \(f(x)=x^2\), nhưng sự tương đồng không có nghĩa hai khái niệm hoàn toàn như nhau:

| Khía cạnh | Hàm toán học | Hàm trong chương trình |
|---|---|---|
| Bản chất | Ánh xạ được đặc tả trên các tập hợp | Mã được thực thi trong môi trường chạy |
| Đầu vào | Các phần tử của miền xác định đã nêu | Đối số, và có thể cả trạng thái/môi trường được đọc ngầm |
| Kết quả | Mỗi đầu vào hợp lệ có đúng một giá trị | Có thể trả về, ném lỗi, không kết thúc hoặc thực hiện tác dụng phụ |
| Trạng thái | Ánh xạ không tự thay đổi qua các lần xét | Có thể đọc/ghi biến, tệp, cơ sở dữ liệu, đối tượng, v.v. |
| Giới hạn | Phụ thuộc định nghĩa toán học | Phụ thuộc kiểu dữ liệu, độ chính xác số, bộ nhớ và khả năng thực thi |

Chẳng hạn, kiểu `number` của JavaScript/TypeScript sử dụng số dấu phẩy động với độ chính xác hữu hạn, không biểu diễn chính xác mọi số thực. Vì vậy `square` không phải một hiện thực hoàn hảo của hàm bình phương trên toàn bộ \(\mathbb{R}\), mặc dù công thức trong mã rất giống.

### 2.1. Hàm thuần khiết và khả năng thay thế biểu thức

Một **hàm thuần khiết** (*pure function*) thường được nhận diện qua hai tính chất:

1. **Cùng đầu vào tường minh và cùng ngữ nghĩa tính toán thì cùng kết quả**, không phụ thuộc vào trạng thái có thể thay đổi ở bên ngoài.
2. **Không tạo ra tác dụng phụ quan sát được**: không sửa trạng thái bên ngoài, không ghi tệp, gửi yêu cầu mạng, in log như một phần tác vụ, v.v.

Với hàm thuần khiết, lời gọi có thể được thay bằng kết quả của nó mà không làm đổi hành vi quan sát được của chương trình trong ngữ cảnh tương ứng. Tính chất này gọi là **tính trong suốt tham chiếu** (*referential transparency*) và là nền tảng để suy luận, kiểm thử, ghi nhớ kết quả (*memoization*) và hợp thành hàm.

Ví dụ sau **không thuần khiết** dù vẫn là hàm hợp lệ của ngôn ngữ lập trình:

```ts
let ticketNumber = 0;

function nextTicket(prefix: string): string {
  ticketNumber += 1; // Sửa trạng thái bên ngoài hàm
  return `${prefix}-${ticketNumber}`;
}

nextTicket("A"); // "A-1"
nextTicket("A"); // "A-2"
```

Hai lời gọi `nextTicket("A")` nhận cùng đối số nhưng cho kết quả khác nhau vì hàm sử dụng và thay đổi biến `ticketNumber`. Ta không thể thay mọi lời gọi bằng một chuỗi cố định mà giữ nguyên hành vi.

Có thể biểu diễn trạng thái thành **đầu vào và đầu ra tường minh** để tách phép tính khỏi thao tác lưu trạng thái:

```ts
type TicketState = Readonly<{
  number: number;
}>;

type TicketResult = Readonly<{
  ticket: string;
  nextState: TicketState;
}>;

function calculateNextTicket(
  prefix: string,
  state: TicketState
): TicketResult {
  const nextNumber = state.number + 1;
  return {
    ticket: `${prefix}-${nextNumber}`,
    nextState: { number: nextNumber }
  };
}

const state0: TicketState = { number: 0 };
const first = calculateNextTicket("A", state0);
// first.ticket === "A-1"
// first.nextState.number === 1; state0.number vẫn là 0
```

`calculateNextTicket` không tự thay đổi `state0`. Mã gọi hàm sẽ quyết định có lưu `nextState` vào nơi nào đó hay không; chính bước lưu mới là tác dụng phụ. Ví dụ này minh họa cách lập trình hàm diễn đạt chuyển trạng thái thành phép tính có thể kiểm tra độc lập.

> **Lưu ý:** Không phải hàm chương trình nào cũng thuần khiết. `Date.now()`, việc đọc tệp, gửi HTTP request hay tăng bộ đếm đều là những hành vi hợp lệ, nhưng chúng khiến kết quả và tác dụng của lời gọi phụ thuộc vào môi trường. Muốn mô hình hóa chúng như một ánh xạ xác định, cần tính cả trạng thái hoặc nguồn dữ liệu liên quan trong đầu vào của mô hình.

### 2.2. Hàm có thể là một giá trị

Trong nhiều ngôn ngữ hỗ trợ lập trình hàm, hàm là **giá trị hạng nhất** (*first-class value*): có thể gán cho biến, truyền làm đối số và trả về từ một hàm khác.

```ts
const double = (n: number): number => n * 2;

function applyToFive(f: (n: number) => number): number {
  return f(5);
}

applyToFive(double); // 10
```

`applyToFive` là **hàm bậc cao** (*higher-order function*) vì nhận một hàm khác làm đối số. Đặc tính này không đòi hỏi lớp hay đối tượng; nó nói về cách ta dùng hàm như dữ liệu để xây dựng phép tính lớn hơn.

## 3. Phương thức: hàm gắn với đối tượng hoặc kiểu

**Phương thức (method)** là một hành vi có thể gọi được, được định nghĩa hoặc cung cấp trong ngữ cảnh **đối tượng, lớp, kiểu dữ liệu hay giao diện**, tùy ngôn ngữ. Điểm khác biệt chính so với hàm độc lập là **cách hành vi được gắn với một đối tượng/kiểu và cách lời gọi được phân giải**; đó không phải tiêu chí xác định hàm có thuần khiết hay không.

Trong lập trình hướng đối tượng, phương thức thể hiện (*instance method*) thường nhận một **đối tượng nhận lời gọi** (*receiver*) thông qua `this` trong TypeScript/JavaScript hoặc `self` theo quy ước Python:

```ts
class Counter {
  private value = 0;

  increment(): number {
    this.value += 1;
    return this.value;
  }

  getValue(): number {
    return this.value;
  }
}

const counter = new Counter();
counter.increment(); // 1
counter.increment(); // 2
counter.getValue();  // 2
```

`counter.increment()` là lời gọi phương thức trên đối tượng `counter`. Từ `this` bên trong phương thức tham chiếu tới đối tượng nhận lời gọi, vì thế hành vi có thể sử dụng dữ liệu của chính đối tượng đó. Phương thức `increment` có tác dụng phụ vì sửa `counter.value`. Phương thức `getValue` không trực tiếp sửa đối tượng nhưng **đọc trạng thái có thể thay đổi**: nếu `value` đổi, `counter.getValue()` có thể cho kết quả khác dù không truyền thêm đối số nào. Vì thế chỉ nhìn vào việc có lệnh gán hay không chưa đủ để kết luận tính thuần khiết.

### 3.1. Receiver là một phần ngữ cảnh của phép tính

Về mặt ý tưởng, lời gọi:

```ts
counter.increment();
```

có thể được hình dung là một thao tác nhận `counter` làm đầu vào:

```text
increment(counter)
```

Phép viết thứ hai chỉ là **mô hình giải thích**, không nhất thiết là cú pháp hay cơ chế gọi thật của ngôn ngữ. Trong hệ thống hướng đối tượng, việc chọn phiên bản phương thức còn có thể phụ thuộc kiểu thực tế của receiver (**dynamic dispatch / đa hình**). Một số ngôn ngữ tự gắn receiver vào lời gọi; một số cho phép truy xuất hàm từ đối tượng nhưng yêu cầu chú ý tới cách ràng buộc `this`.

### 3.2. Phương thức vẫn có thể thuần khiết

Vị trí khai báo bên trong lớp không bắt buộc phương thức phải sửa trạng thái. Xét kiểu điểm với thao tác tạo ra điểm mới:

```ts
class Point {
  constructor(
    readonly x: number,
    readonly y: number
  ) {}

  translate(dx: number, dy: number): Point {
    return new Point(this.x + dx, this.y + dy);
  }
}

const p = new Point(1, 2);
const q = p.translate(3, 4);

// p có tọa độ (1, 2)
// q có tọa độ (4, 6)
```

`translate` không sửa `p`, không đọc nguồn dữ liệu ngoài và tạo kết quả chỉ từ tọa độ của receiver cùng `dx`, `dy`. Khi receiver thực sự được giữ bất biến, đây là cách viết phương thức theo **phong cách hàm**. Từ khóa `readonly` của TypeScript giúp ngăn việc gán lại trong quá trình kiểm tra kiểu; riêng nó **không phải cơ chế đóng băng đối tượng tại runtime**. Trong hệ thống cần bảo đảm bất biến tuyệt đối, phải bảo vệ dữ liệu ở cả thời điểm chạy.

Cùng hành vi có thể được viết thành hàm độc lập:

```ts
function translatePoint(p: Point, dx: number, dy: number): Point {
  return new Point(p.x + dx, p.y + dy);
}

translatePoint(p, 3, 4); // Point(4, 6)
```

Hai cách trình bày đều có thể hỗ trợ suy luận hàm. Chọn phương thức khi muốn cung cấp một thao tác tự nhiên qua giao diện của kiểu (`p.translate(...)`); chọn hàm độc lập khi muốn nhấn mạnh các phụ thuộc tường minh hoặc sử dụng cùng thuật toán với nhiều kiểu dữ liệu.

### 3.3. Phương thức tĩnh không gắn với một thể hiện

Nhiều ngôn ngữ còn có **phương thức tĩnh** (*static method*), được gọi qua tên lớp hoặc kiểu, không cần tạo receiver là một thể hiện của lớp:

```ts
class Geometry {
  static squareArea(side: number): number {
    return side * side;
  }
}

Geometry.squareArea(5); // 25
```

`Geometry.squareArea` vẫn được gọi là phương thức vì thuộc giao diện của lớp `Geometry`, dù không cần `this` trỏ tới một đối tượng `Geometry` riêng lẻ. Phương thức tĩnh có thể thuần khiết hoặc không; tên gọi *static* không tự bảo đảm điều đó.

## 4. Bảng phân biệt nhanh

| Câu hỏi | Hàm toán học | Hàm chương trình | Phương thức |
|---|---|---|---|
| **Nó là gì?** | Ánh xạ trừu tượng trên tập hợp | Đơn vị mã có thể gọi và thực thi | Hành vi có thể gọi, gắn với đối tượng/kiểu |
| **Viết/gọi như thế nào?** | \(f(x)=x^2\) | `square(3)` | `p.translate(3, 4)` hoặc `Geometry.squareArea(5)` |
| **Đầu vào nằm ở đâu?** | Trong miền xác định | Đối số tường minh; đôi khi thêm trạng thái ngầm | Đối số, có thể kèm receiver và trạng thái của nó |
| **Luôn cho cùng kết quả với cùng đầu vào?** | Có, theo định nghĩa trên miền xác định | Chỉ chắc chắn nếu đã kiểm soát đầy đủ mọi phụ thuộc | Chỉ chắc chắn nếu đã kiểm soát receiver và mọi phụ thuộc |
| **Có thể gây tác dụng phụ?** | Khái niệm ánh xạ không mang tác dụng phụ | Có | Có |
| **Có thể viết theo phong cách hàm?** | Là nền tảng lý thuyết | Có, khi thuần khiết và kiểm soát tác dụng phụ | Có, khi hành vi dựa vào dữ liệu bất biến và không có tác dụng phụ |

Một cách phân tích hữu ích là đặt **hai trục độc lập**: (1) *hàm độc lập hay phương thức gắn với kiểu/đối tượng?* và (2) *thuần khiết hay có tác dụng phụ?*. Ta có thể gặp cả bốn trường hợp: hàm thuần khiết, hàm có tác dụng phụ, phương thức thuần khiết và phương thức có tác dụng phụ.

## 5. Những nhầm lẫn thường gặp

**Nhầm lẫn 1: “Đã gọi là hàm thì luôn cho cùng kết quả”.** Điều này đúng với ánh xạ toán học khi đầu vào được xác định đầy đủ, nhưng sai với hàm chương trình có thể đọc đồng hồ, sinh số ngẫu nhiên hoặc cập nhật biến. `Date.now()` là một lời gọi hàm hợp lệ; kết quả phụ thuộc thời gian.

**Nhầm lẫn 2: “Phương thức thì không thể là lập trình hàm”.** Phương thức chỉ nói về tổ chức và cách gọi. `Point.translate` tạo đối tượng mới từ dữ liệu đầu vào mà không sửa đối tượng cũ, nên vẫn phù hợp phong cách hàm.

**Nhầm lẫn 3: “Không sửa dữ liệu trong phương thức nghĩa là thuần khiết”.** Một phương thức chỉ đọc `this.balance` nhưng `balance` có thể bị cập nhật ở nơi khác vẫn phụ thuộc trạng thái thay đổi. Tính thuần khiết đòi hỏi xét **toàn bộ** phụ thuộc quan sát được.

**Nhầm lẫn 4: “Hàm toán học và hàm code có chung miền xác định”.** Công thức \(x^2\) có thể được định nghĩa trên các số nguyên tùy ý, còn `number` trong JavaScript/TypeScript có giới hạn về độ chính xác và biểu diễn. Khi cần chứng minh tính đúng đắn, phải xét cả kiểu và miền đầu vào mà chương trình thực sự xử lý.

**Nhầm lẫn 5: “Hàm có tên là phương thức, hàm vô danh thì không”.** Có tên hay vô danh là một tiêu chí khác. Phương thức được nhận diện bởi cách nó gắn với một kiểu/đối tượng; hàm vô danh có thể được truyền vào phương thức. Chẳng hạn:

```ts
const values = [1, 2, 3];

const doubled = values.map(x => x * 2);
// doubled = [2, 4, 6]
// values vẫn là [1, 2, 3]
```

`map` là **phương thức** của mảng; `x => x * 2` là **hàm vô danh** truyền vào `map`; phép biến đổi này không sửa mảng đầu vào. Tuy nhiên, `map` không tự bảo đảm toàn bộ đoạn mã thuần khiết: callback vẫn có thể đọc/ghi trạng thái bên ngoài nếu lập trình viên viết như vậy.

## 6. Vận dụng vào thiết kế phần mềm

Giả sử cần tính số tiền sau giảm giá cho một đơn hàng. Về toán học, có thể mô tả:

\[
T(p,r)=p(1-r),\qquad p\ge 0,\quad 0\le r\le 1.
\]

Trong chương trình, ta có thể triển khai thành một hàm tường minh về đầu vào:

```ts
function totalAfterDiscount(price: number, rate: number): number {
  return price * (1 - rate);
}

totalAfterDiscount(200_000, 0.1); // 180000
```

Nếu `price` và `rate` hợp lệ theo miền đã thỏa thuận, hàm không cần biết đơn hàng đang lưu ở đâu, ai đang đăng nhập hay cơ sở dữ liệu đã thay đổi thế nào. Điều này khiến các phép tính nghiệp vụ dễ kiểm thử và hợp thành. Trong ứng dụng thực, phải bổ sung kiểm tra miền dữ liệu và quy tắc làm tròn tiền tệ phù hợp; phép tính dấu phẩy động ở đây chỉ nhằm minh họa phân biệt khái niệm.

Ngược lại, thao tác **lưu kết quả** vào cơ sở dữ liệu có tác dụng phụ:

```ts
async function saveDiscountedTotal(
  orderId: string,
  total: number,
  repository: {
    updateTotal(id: string, value: number): Promise<void>;
  }
): Promise<void> {
  await repository.updateTotal(orderId, total);
}
```

`saveDiscountedTotal` vẫn là một hàm chương trình, nhưng hành vi của nó tương tác với môi trường bên ngoài. Trong thiết kế theo phong cách hàm, ta thường **tách bước tính toán thuần khiết khỏi bước thực hiện tác dụng phụ**. Việc tác vụ lưu trữ được cung cấp dưới dạng phương thức `repository.updateTotal` là quyết định tổ chức giao diện, không làm thay đổi bản chất có tác dụng phụ của thao tác lưu.

Khi lựa chọn cách biểu diễn hành vi, có thể tự hỏi:

- Quy tắc này có thể được mô tả chỉ bằng dữ liệu đầu vào và đầu ra không? Nếu có, ưu tiên một phép tính thuần khiết, dễ kiểm thử.
- Hành vi có là một phần tự nhiên trong giao diện của một kiểu dữ liệu không? Nếu có, phương thức có thể giúp mã gọi rõ nghĩa, kể cả khi phương thức đó thuần khiết.
- Có phụ thuộc vào trạng thái thay đổi, đồng hồ, mạng hoặc thiết bị không? Nếu có, thể hiện phụ thuộc này rõ ràng và cô lập tác dụng phụ ở phần thích hợp.

## 7. Tự kiểm tra

**Câu 1.** Với \(f:\mathbb{Z}\to\mathbb{Z}\), \(f(x)=x^2\), việc \(f(2)=f(-2)=4\) có vi phạm định nghĩa hàm không?

**Câu 2.** Hàm `nextTicket("A")` ở trên có thuần khiết không? Vì sao?

**Câu 3.** `p.translate(3, 4)` là phương thức hay hàm độc lập? Nó có nhất thiết gây tác dụng phụ không?

**Câu 4.** Trong `[1, 2, 3].map(x => x * 2)`, hãy xác định đâu là phương thức và đâu là hàm được truyền làm đối số.

**Câu 5.** Một phương thức `getPrice()` chỉ đọc trường `price` của đối tượng có thể được coi là thuần khiết trong mọi trường hợp không?

<details>
<summary>Đáp án gợi ý</summary>

1. Không. Hàm có thể ánh xạ nhiều đầu vào tới cùng một đầu ra; chỉ cần mỗi đầu vào cho đúng một đầu ra.
2. Không. Nó đọc và sửa `ticketNumber`, khiến các lời gọi với cùng đối số cho kết quả khác nhau.
3. Là phương thức thể hiện của `Point`. Trong ví dụ, nó tạo điểm mới và không sửa `p`, nên có thể thuần khiết nếu receiver được giữ bất biến.
4. `map` là phương thức trên mảng; `x => x * 2` là hàm vô danh được truyền vào phương thức.
5. Không. Nếu `price` có thể bị thay đổi bên ngoài, kết quả còn phụ thuộc trạng thái hiện tại của đối tượng. Có thể suy luận thuần khiết khi dữ liệu được bảo đảm bất biến và không có phụ thuộc ẩn.

</details>

## Ghi nhớ

- **Hàm toán học** mô tả ánh xạ: một đầu vào thuộc miền xác định ứng với đúng một đầu ra.
- **Hàm chương trình** là mã được thực thi: có thể hiện thực phép tính thuần khiết hoặc tương tác với trạng thái và môi trường.
- **Phương thức** là hành vi gắn với kiểu hoặc đối tượng: bản thân cách tổ chức này không quyết định tính thuần khiết.
- Trong lập trình hàm, điều quan trọng là làm rõ **đầu vào, đầu ra, dữ liệu bất biến và tác dụng phụ** để việc suy luận về chương trình gần với suy luận về các hàm toán học.
