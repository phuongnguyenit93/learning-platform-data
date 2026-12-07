# Semigroup: phép kết hợp có tính kết hợp

Trong lập trình hàm, ta thường phải ghép nhiều kết quả nhỏ thành một kết quả lớn hơn: nối các đoạn văn bản, hợp nhất danh sách lỗi, tính tổng giá trị đơn hàng, ghép các báo cáo hoặc tổng hợp dữ liệu theo từng phân đoạn. Điểm chung là một phép toán nhận **hai giá trị cùng kiểu** và tạo ra **một giá trị cùng kiểu**. Nếu phép toán cho phép **đổi cách đặt dấu ngoặc mà không đổi kết quả**, ta có cấu trúc đại số gọi là **Semigroup**.

Bài học thuộc chương **Đại số và quy luật** của module **FUNCTIONAL_PROGRAMMING**. Semigroup là một công cụ ở mức **mô hình ngôn ngữ**: giúp diễn đạt và suy luận về quy luật của hàm, dữ liệu bất biến, fold và hợp thành. Nó cũng tạo nền tảng để hiểu Monoid, một số cách tổng hợp dữ liệu và các cấu trúc trừu tượng hơn. Chủ đề không đòi hỏi biết trước Functor hay Monad; đặc biệt, **Monoid và Monad là hai khái niệm khác nhau**.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phát biểu đúng định nghĩa Semigroup gồm **tập giá trị**, **phép toán nhị phân đóng trên tập** và **luật kết hợp** (*associativity*).
2. Phân biệt **tính kết hợp** với **tính giao hoán** và **phần tử đơn vị**.
3. Viết giao diện Semigroup và các phép kết hợp điển hình trong TypeScript; phân tích trường hợp đúng, sai và các điều kiện ràng buộc.
4. Gấp một **danh sách không rỗng** bằng Semigroup và ghép kết quả của nhiều phân đoạn mà vẫn giữ đúng thứ tự.
5. Nhận diện giới hạn khi hiện thực quy luật toán học bằng số dấu phẩy động, đối tượng mutable hoặc hàm có tác dụng phụ.
6. Thiết kế một phép kết hợp rõ ràng, kiểm tra các trường hợp phản ví dụ và lựa chọn cấu trúc phù hợp cho bài toán.

## 1. Định nghĩa Semigroup

Một **Semigroup** gồm:

- Một tập giá trị **S**.
- Một phép toán nhị phân **⊕** nhận hai phần tử của S và trả về phần tử cũng thuộc S.
- Luật **kết hợp**: với mọi a, b, c thuộc S,

  **(a ⊕ b) ⊕ c = a ⊕ (b ⊕ c)**.

Chữ **nhị phân** nghĩa là phép toán nhận hai đối số; **đóng** nghĩa là kết quả không thoát khỏi tập S. Chẳng hạn, với hai chuỗi, phép nối chuỗi vẫn cho ra một chuỗi. Với hai số nguyên toán học, phép cộng cho ra số nguyên.

Ký hiệu kiểu:

~~~text
combine: (S, S) -> S

Luật:
combine(combine(a, b), c)
    ==
combine(a, combine(b, c))
~~~

Luật trên nói về **giá trị/ý nghĩa của kết quả**, không bắt buộc hai nhánh tạo ra đúng cùng một đối tượng trong bộ nhớ. Trong chương trình thực tế, muốn dùng luật để biến đổi mã an toàn, ta còn phải xem hàm có tác dụng phụ, ngoại lệ hoặc cách quan sát khác biệt nào không.

### 1.1. Đọc tính kết hợp bằng dấu ngoặc

~~~text
Danh sách theo đúng thứ tự: A, B, C

          combine                      combine
          /     \                      /     \
      combine    C                    A     combine
      /     \                                /     \
     A       B                              B       C

    (A ⊕ B) ⊕ C                         A ⊕ (B ⊕ C)
~~~

Semigroup cho phép hai cách nhóm trên có kết quả như nhau. **Thứ tự từ trái sang phải của A, B, C vẫn được giữ**. Đổi nhóm không có nghĩa được tráo vị trí A và B.

### 1.2. Ví dụ đơn giản: nối chuỗi

~~~ts
const a = "Lập";
const b = " trình";
const c = " hàm";

const left = (a + b) + c;
const right = a + (b + c);

console.log(left);               // "Lập trình hàm"
console.log(right);              // "Lập trình hàm"
console.log(left === right);     // true
~~~

Nối chuỗi có tính kết hợp, nhưng **không giao hoán**:

~~~ts
console.log("AB" + "CD"); // "ABCD"
console.log("CD" + "AB"); // "CDAB"
~~~

Do đó, một hệ thống có thể chia văn bản thành nhiều đoạn, nối từng nhóm rồi nối lại **theo thứ tự gốc**; không được trộn thứ tự các đoạn tùy ý.

## 2. Ba tính chất dễ bị nhầm

| Tính chất | Quy luật | Nó cho phép điều gì? |
| --- | --- | --- |
| **Đóng (closure)** | a ⊕ b vẫn thuộc S | Dùng kết quả làm đầu vào lần kết hợp kế tiếp |
| **Kết hợp (associativity)** | (a ⊕ b) ⊕ c = a ⊕ (b ⊕ c) | Đổi cách nhóm dấu ngoặc mà vẫn giữ thứ tự |
| **Giao hoán (commutativity)** | a ⊕ b = b ⊕ a | Đổi thứ tự hai giá trị |
| **Đơn vị (identity)** | e ⊕ a = a = a ⊕ e | Biểu diễn kết quả khi không có phần tử |

Semigroup **bắt buộc có tính đóng và kết hợp**, nhưng **không bắt buộc giao hoán hay có phần tử đơn vị**.

Đối với phép nối chuỗi:

~~~text
("A" + "B") + "C" = "A" + ("B" + "C") = "ABC"  [kết hợp]
"A" + "B" != "B" + "A"                        [không giao hoán]
"" + "A" = "A" = "A" + ""                     [có đơn vị]
~~~

Việc phép nối chuỗi tình cờ có **chuỗi rỗng** làm đơn vị nghĩa là nó còn thỏa cấu trúc mạnh hơn gọi là **Monoid**. Không cần đơn vị để chỉ gọi nó là Semigroup.

### Semigroup và Monoid

- **Semigroup:** tập S + phép kết hợp đóng và có tính kết hợp.
- **Monoid:** một Semigroup **có thêm phần tử đơn vị hai phía** e.

Mọi Monoid đều là Semigroup, nhưng không phải mọi Semigroup đều có đơn vị. Ví dụ, tập **các số nguyên dương** cùng phép cộng là Semigroup: tổng vẫn dương và phép cộng có tính kết hợp. Nó không có phần tử đơn vị trong chính tập đó, vì số 0 không thuộc tập số nguyên dương.

Đối chiếu trên một số miền toán học:

| Miền S | Phép kết hợp | Semigroup? | Lưu ý |
| --- | --- | --- | --- |
| Các chuỗi | Nối chuỗi | Có | Không giao hoán; chuỗi rỗng là đơn vị |
| Danh sách | Nối danh sách | Có | Giữ thứ tự; danh sách rỗng là đơn vị |
| Số nguyên toán học | Cộng | Có | Giao hoán; 0 là đơn vị |
| Số nguyên dương | Cộng | Có | Không có 0 trong miền |
| Số hữu hạn | Lấy giá trị lớn nhất | Có | Không cần giả định giao hoán để định nghĩa Semigroup |
| Số nguyên toán học | Trừ | **Không** | Phép trừ không có tính kết hợp |
| Số nguyên khác 0 | Cộng | **Không** | Không đóng: 1 + (-1) = 0 |

Với hàng **số hữu hạn**, hiểu miền là các giá trị số thực hữu hạn theo nghĩa toán học. Khi viết mã với kiểu number của JavaScript phải xem thêm các giới hạn được phân tích ở mục 8.

## 3. Biểu diễn Semigroup trong TypeScript

Ở mức API, Semigroup có thể được biểu diễn bằng **một hợp đồng chứa hàm kết hợp**:

~~~ts
interface Semigroup<A> {
  combine: (left: A, right: A) => A;
}

const stringSemigroup: Semigroup<string> = {
  combine: (left, right) => left + right,
};

console.log(stringSemigroup.combine("Xin ", "chào")); // "Xin chào"
~~~

Giao diện trên chỉ diễn đạt **kiểu đầu vào/đầu ra**. Trình biên dịch TypeScript **không thể chứng minh** rằng combine thỏa luật kết hợp. Người xây dựng Semigroup chịu trách nhiệm xác nhận quy luật.

### 3.1. Các hiện thực điển hình

~~~ts
const bigintSum: Semigroup<bigint> = {
  combine: (a, b) => a + b,
};

const stringConcat: Semigroup<string> = {
  combine: (a, b) => a + b,
};

function arrayConcat<A>(): Semigroup<readonly A[]> {
  return {
    combine: (a, b) => [...a, ...b],
  };
}

const numbers = arrayConcat<number>();
console.log(numbers.combine([1, 2], [3])); // [1, 2, 3]
~~~

Phép cộng **bigint** phù hợp để minh họa luật cộng số nguyên mà không chịu sai số của number. Với arrayConcat, kết quả là mảng mới; nó không sửa hai mảng đầu vào. Các phần tử đối tượng lồng bên trong vẫn có thể được chia sẻ tham chiếu, nên muốn giữ bất biến hoàn toàn phải quản lý cả chúng.

Các phép kết hợp trong ví dụ sử dụng giá trị theo đúng miền. Không nên suy rằng cứ một hàm (A, A) → A thì tự động là Semigroup: phép trừ, chia hoặc một hàm phụ thuộc trạng thái toàn cục có thể vi phạm luật.

### 3.2. Hàm kết hợp có ý nghĩa nghiệp vụ

Giả sử một hệ thống có hai đoạn nhật ký đã được tạo theo thứ tự. Nối chúng là một phép kết hợp hợp lý:

~~~ts
type LogEntry = Readonly<{
  eventId: string;
  description: string;
}>;

const logSemigroup: Semigroup<readonly LogEntry[]> = {
  combine: (earlier, later) => [...earlier, ...later],
};

const first: readonly LogEntry[] = [
  { eventId: "e1", description: "Bắt đầu" },
];
const second: readonly LogEntry[] = [
  { eventId: "e2", description: "Hoàn thành" },
];

const logs = logSemigroup.combine(first, second);
// [e1, e2], giữ trình tự sự kiện theo thứ tự truyền vào.
~~~

Luật kết hợp cho phép ghép nhiều **đoạn nhật ký liền nhau** theo bất kỳ cách đặt ngoặc nào. Nó không cho phép đảo thứ tự nhật ký, vì phép nối mảng không có tính giao hoán.

## 4. Fold một danh sách không rỗng bằng Semigroup

Fold là thao tác tích lũy từng giá trị thành kết quả. Nếu đã có Monoid, ta dùng phần tử đơn vị làm giá trị khởi tạo để fold được **danh sách rỗng**. Semigroup chỉ bảo đảm kết hợp được **hai giá trị**, vì vậy lời gọi tổng hợp chung cần **ít nhất một phần tử**.

### 4.1. Kiểu danh sách không rỗng

~~~ts
type NonEmptyArray<A> = readonly [A, ...A[]];

function fold1<A>(
  items: NonEmptyArray<A>,
  semigroup: Semigroup<A>,
): A {
  const [head, ...tail] = items;
  return tail.reduce(
    (acc, item) => semigroup.combine(acc, item),
    head,
  );
}

const words: NonEmptyArray<string> = [
  "Lập",
  " trình",
  " hàm",
];

const sentence = fold1(words, stringSemigroup);
console.log(sentence); // "Lập trình hàm"
~~~

Giá trị **head** làm accumulator khởi đầu, không cần tự tạo một phần tử đơn vị. Những phần tử còn lại được kết hợp lần lượt từ trái sang phải. Kiểu NonEmptyArray diễn đạt ở mức TypeScript rằng mảng có ít nhất một phần tử:

~~~ts
// fold1([], stringSemigroup); // TypeScript báo lỗi kiểu.
fold1(["Một phần tử"], stringSemigroup); // "Một phần tử"
~~~

Tuy nhiên, kiểu TypeScript không xác thực dữ liệu lấy từ JSON hoặc code JavaScript không kiểm soát. Với đầu vào động, kiểm tra không rỗng lúc chạy:

~~~ts
function isNonEmpty<A>(
  items: readonly A[],
): items is NonEmptyArray<A> {
  return items.length > 0;
}

const fromApi: readonly string[] = ["A", "B"];

if (isNonEmpty(fromApi)) {
  const combined = fold1(fromApi, stringSemigroup);
  console.log(combined); // "AB"
} else {
  // Không có kết quả Semigroup để gấp.
}
~~~

Đối với đầu vào rỗng, có ba quyết định phổ biến: trả về **kiểu kết quả tùy chọn**, báo lỗi theo hợp đồng, hoặc nâng cấu trúc thành Monoid bằng cách cung cấp một phần tử đơn vị hợp lệ. **Không tự bịa** giá trị khởi tạo nếu nó không có nghĩa trong miền dữ liệu.

### 4.2. Vì sao luật kết hợp làm fold hữu ích?

Với danh sách [a, b, c, d], một fold trái là:

~~~text
(((a ⊕ b) ⊕ c) ⊕ d)
~~~

Nhờ associativity, ta có thể tính theo nhóm:

~~~text
(a ⊕ b) ⊕ (c ⊕ d)
~~~

Đây là nền tảng cho việc tính tổng hợp theo từng phân đoạn hoặc từng nhánh của cây. Nhưng cần phân biệt:

1. **Đổi cách nhóm** các phần tử theo thứ tự cũ là hợp lệ.
2. **Đảo thứ tự** các nhóm chỉ hợp lệ nếu phép toán còn có tính giao hoán (hoặc bài toán quy định thứ tự không quan trọng).
3. **Đổi thời điểm thực thi** có thể không giữ nguyên tác dụng phụ; muốn dùng luật đại số như phép biến đổi chương trình, hàm kết hợp nên thuần túy và đầu vào ổn định.

## 5. Tổng hợp dữ liệu có cấu trúc: thống kê theo từng phần

Semigroup không chỉ dành cho số hoặc chuỗi. Hai báo cáo có cùng cấu trúc có thể được ghép thành một báo cáo mới.

Giả sử mỗi nhóm đơn hàng tạo ra thống kê:

~~~ts
type Stats = Readonly<{
  orderCount: bigint;
  totalCents: bigint;
}>;

const statsSemigroup: Semigroup<Stats> = {
  combine: (left, right) => ({
    orderCount: left.orderCount + right.orderCount,
    totalCents: left.totalCents + right.totalCents,
  }),
};

const morning: Stats = {
  orderCount: 2n,
  totalCents: 18_500n,
};
const afternoon: Stats = {
  orderCount: 3n,
  totalCents: 27_000n,
};
const evening: Stats = {
  orderCount: 1n,
  totalCents: 6_500n,
};

const report = statsSemigroup.combine(
  statsSemigroup.combine(morning, afternoon),
  evening,
);

console.log(report);
// { orderCount: 6n, totalCents: 52000n }
~~~

Vì **cả hai trường đều dùng phép cộng số nguyên**, quy tắc ghép Stats có tính kết hợp: dù ghép sáng với chiều trước hay ghép chiều với tối trước, hai chỉ số cuối cùng đều như nhau về giá trị.

Ở đây totalCents sử dụng **đơn vị tiền nhỏ nhất** và bigint để minh họa phép cộng chính xác trong phạm vi mô hình; ứng dụng thực tế phải xác định rõ tiền tệ, đơn vị, thuế, quy tắc làm tròn và dữ liệu nào được phép ghép.

### 5.1. Từ một đơn hàng đến một báo cáo

Giả sử mỗi đơn hàng được chuyển thành một Stats:

~~~ts
type Order = Readonly<{
  id: string;
  amountCents: bigint;
}>;

const toStats = (order: Order): Stats => ({
  orderCount: 1n,
  totalCents: order.amountCents,
});

const orders: NonEmptyArray<Order> = [
  { id: "A", amountCents: 1_500n },
  { id: "B", amountCents: 2_200n },
  { id: "C", amountCents: 800n },
];

const orderStats: NonEmptyArray<Stats> = [
  toStats(orders[0]),
  ...orders.slice(1).map(toStats),
];

const totals = fold1(orderStats, statsSemigroup);
console.log(totals);
// { orderCount: 3n, totalCents: 4500n }
~~~

Đây là mô hình **map rồi fold**: mỗi phần tử được biến đổi thành một giá trị trong miền Semigroup, sau đó các giá trị được kết hợp. Nếu danh sách đầu vào có thể rỗng, việc chuyển đổi nên trả kiểu tùy chọn hoặc sử dụng Monoid với đối tượng thống kê rỗng, thay vì giả định có phần tử đầu tiên.

### 5.2. Vì sao không tính trung bình các trung bình?

Xét hai nhóm:

- Nhóm A: điểm [10, 10] có trung bình 10.
- Nhóm B: điểm [0] có trung bình 0.

Lấy trung bình của hai trung bình: **(10 + 0) / 2 = 5**. Nhưng trung bình của cả ba điểm là **20 / 3 ≈ 6,67**. Công thức “lấy trung bình của hai trung bình” làm mất thông tin về số lượng phần tử của từng nhóm.

Thiết kế đúng cho dữ liệu chia nhóm là giữ **(tổng, số lượng)** trong accumulator rồi chia ở bước cuối:

~~~ts
type AverageParts = Readonly<{
  sum: number;
  count: number;
}>;

const combineParts = (
  a: AverageParts,
  b: AverageParts,
): AverageParts => ({
  sum: a.sum + b.sum,
  count: a.count + b.count,
});

const merged = combineParts(
  { sum: 20, count: 2 },
  { sum: 0, count: 1 },
);
const average = merged.sum / merged.count; // 6.666...
~~~

Quy tắc ghép thành phần có tính kết hợp **trong số học chính xác**; với number của JavaScript, sai số dấu phẩy động có thể khiến kết quả khác nhau chút ít khi đổi cách nhóm. Ý chính là cần giữ **đủ dữ kiện để phép ghép không làm mất thông tin**.

## 6. Những Semigroup khác trong thiết kế phần mềm

### 6.1. Hợp nhất tập hợp

Với tập hợp theo nghĩa toán học, phép **hợp** có tính kết hợp và giao hoán:

~~~text
(A ∪ B) ∪ C = A ∪ (B ∪ C)
A ∪ B = B ∪ A
~~~

Trong TypeScript, có thể tạo Set mới:

~~~ts
function setUnion<A>(): Semigroup<ReadonlySet<A>> {
  return {
    combine: (left, right) => new Set([...left, ...right]),
  };
}

const union = setUnion<string>();
const combined = union.combine(
  new Set(["read", "write"]),
  new Set(["write", "share"]),
);

console.log([...combined]); // ["read", "write", "share"]
~~~

Semigroup ở đây xét **tập hợp phần tử**, không phải thứ tự khi duyệt Set. JavaScript Set giữ thứ tự chèn để lặp, nên nếu ý nghĩa của kết quả phụ thuộc vào **thứ tự duyệt**, hai cách ghép khác nhau hoặc đảo toán hạng có thể cho thứ tự quan sát khác nhau. Trường hợp này cần quyết định đúng quan hệ tương đương và những quan sát mà API cam kết.

### 6.2. Ghép các hàm biến đổi cùng kiểu

Các hàm kiểu **A → A** có thể ghép bằng phép hợp thành:

~~~ts
type Endo<A> = (value: A) => A;

function compose<A>(f: Endo<A>, g: Endo<A>): Endo<A> {
  return value => f(g(value));
}

const surroundLeft: Endo<string> = x => "[" + x;
const surroundRight: Endo<string> = x => x + "]";
const upper: Endo<string> = x => x.toUpperCase();

const leftGrouped = compose(
  compose(surroundLeft, surroundRight),
  upper,
);
const rightGrouped = compose(
  surroundLeft,
  compose(surroundRight, upper),
);

console.log(leftGrouped("fp"));  // "[FP]"
console.log(rightGrouped("fp")); // "[FP]"
~~~

Với các hàm thuần túy cùng miền và đối miền, hợp thành có tính kết hợp **theo kết quả khi áp dụng hàm**. Hai hàm được tạo bởi hai cách nhóm có thể không cùng tham chiếu, nên **không** dùng === để so sánh chúng; hãy so sánh hành vi trên các đầu vào hoặc chứng minh từ định nghĩa hợp thành.

Hợp thành **không giao hoán** nói chung: surroundLeft(surroundRight(x)) và surroundRight(surroundLeft(x)) có thể cho cùng một trường hợp đặc biệt, nhưng với các hàm khác như thêm chữ và cắt chuỗi, đảo thứ tự thường tạo kết quả khác. Nếu hàm có tác dụng phụ, cần phân tích thêm thứ tự và thời điểm các tác dụng đó.

### 6.3. Ghép lỗi xác thực

Khi cần thu thập **tất cả lỗi** thay vì dừng ở lỗi đầu tiên, danh sách thông báo lỗi có thể kết hợp bằng phép nối:

~~~ts
type ValidationIssues = readonly string[];

const issueSemigroup: Semigroup<ValidationIssues> = {
  combine: (left, right) => [...left, ...right],
};

const nameIssues = ["Tên không được để trống"];
const quantityIssues = ["Số lượng phải lớn hơn 0"];

const allIssues = issueSemigroup.combine(
  nameIssues,
  quantityIssues,
);
// ["Tên không được để trống", "Số lượng phải lớn hơn 0"]
~~~

Nối mảng lỗi có tính kết hợp và **giữ thứ tự báo lỗi**, nên các kết quả xác thực có thể được ghép theo từng nhóm. Tuy nhiên, phép kết hợp này **không tự thực thi các phép kiểm tra**: tầng điều phối phải quyết định chạy những kiểm tra nào, và có chấp nhận thu thập tất cả lỗi hay cần dừng sớm trong trường hợp nhất định.

## 7. Quy luật kết hợp giúp xử lý theo phân đoạn

Tưởng tượng một hệ thống nhận dữ liệu theo trang. Thay vì giữ toàn bộ dữ liệu rồi tổng hợp một lần, hệ thống có thể tạo kết quả từng trang và tiếp tục kết hợp:

~~~mermaid
flowchart LR
    A["Đoạn 1"] --> D["Tổng hợp 1"]
    B["Đoạn 2"] --> E["Tổng hợp 2"]
    C["Đoạn 3"] --> F["Tổng hợp 3"]
    D --> G["Kết hợp"]
    E --> G
    G --> H["Kết hợp cuối"]
    F --> H
    H --> I["Báo cáo"]
~~~

Nếu mỗi đoạn liên tiếp được gấp theo cùng quy tắc, Semigroup bảo đảm:

~~~text
combine(fold1(đoạn_1), fold1(đoạn_2))
    =
fold1(đoạn_1 nối tiếp đoạn_2)
~~~

Ở đây cần hai đoạn **không rỗng**, cùng phép kết hợp thuần túy và thứ tự phần tử được giữ nguyên. Với một phép kết hợp như nối chuỗi, hãy luôn ghép đoạn 1 **trước** đoạn 2. Nếu đổi đoạn, kết quả không còn được Semigroup bảo đảm.

### 7.1. Minh họa bằng chuỗi

~~~ts
const chunk1: NonEmptyArray<string> = ["Lập", " trình"];
const chunk2: NonEmptyArray<string> = [" hàm", " hữu ích"];

const result1 = fold1(chunk1, stringSemigroup);
const result2 = fold1(chunk2, stringSemigroup);

const joined = stringSemigroup.combine(result1, result2);
const direct = fold1(
  [...chunk1, ...chunk2] as NonEmptyArray<string>,
  stringSemigroup,
);

console.log(joined === direct); // true
// "Lập trình hàm hữu ích"
~~~

Sự tương đương này có thể dùng khi hệ thống chia dữ liệu thành các nhóm, tổng hợp từng nhóm rồi ghép kết quả. Luật kết hợp là **điều kiện cần quan trọng**, nhưng khi chạy song song vẫn phải quản lý I/O, thứ tự kết quả, tài nguyên và lỗi; nếu phép toán không giao hoán, không thể gộp các kết quả theo **thứ tự hoàn thành bất kỳ**.

### 7.2. Cây gộp thay cho vòng lặp tuần tự

Với bốn kết quả a, b, c, d:

~~~text
Gộp tuần tự:  (((a ⊕ b) ⊕ c) ⊕ d)

Gộp theo cây: (a ⊕ b) ⊕ (c ⊕ d)
~~~

Với phép toán kết hợp **thuần túy**, hai cách nhóm cho cùng giá trị. Gộp theo cây có thể mở đường cho tính toán phân đoạn hoặc song song, nhưng hiệu quả thực tế còn tùy thời gian combine và chi phí điều phối. Tính kết hợp **không** tự động làm phép kết hợp chạy song song hay nhanh hơn.

## 8. Các bẫy quan trọng khi hiện thực quy luật trong JavaScript

### 8.1. Phép cộng number không luôn kết hợp chính xác

Trong toán học, phép cộng số thực có tính kết hợp. Nhưng kiểu number của JavaScript sử dụng số dấu phẩy động nhị phân, nên có thể xuất hiện:

~~~ts
const a = 1e16;
const b = -1e16;
const c = 1;

console.log((a + b) + c); // 1
console.log(a + (b + c)); // 0
~~~

Sự khác biệt đến từ làm tròn. Vì thế, không thể coi phép cộng number là Semigroup **kết hợp chính xác theo === với mọi bộ giá trị**. Khi cần tổng hợp số liệu có yêu cầu chính xác, hãy xem xét miền dữ liệu bị giới hạn, bigint cho số nguyên, biểu diễn thập phân chính xác, thuật toán cộng bù hoặc quy tắc thứ tự tổng hợp cố định.

Chú ý rằng **bigint** chỉ hỗ trợ số nguyên, không phải phép thay thế chung cho mọi phép toán tài chính hay thập phân. Không trộn bigint và number trong cùng một phép cộng mà không có chuyển đổi chủ đích.

### 8.2. Sửa trực tiếp accumulator dùng chung

~~~ts
const shared = ["A"];

function appendMutating(
  left: string[],
  right: string[],
): string[] {
  left.push(...right);
  return left;
}

const first = appendMutating(shared, ["B"]);
const second = appendMutating(shared, ["C"]);

console.log(shared); // ["A", "B", "C"]
console.log(first === second); // true
~~~

Hàm này làm thay đổi tham số left; một biểu thức dùng chung dữ liệu có thể cho kết quả phụ thuộc lịch sử gọi và thứ tự thực thi. Mặc dù thao tác nối mảng **về mặt giá trị** là kết hợp, không thể tùy tiện áp dụng luật để tái sắp xếp các lời gọi có thể quan sát được tác dụng phụ này.

Thay vào đó, tạo một mảng kết quả mới và không sửa hai toán hạng:

~~~ts
const concatPure = (
  left: readonly string[],
  right: readonly string[],
): readonly string[] => [...left, ...right];
~~~

Không nhất thiết cấm mọi phép cập nhật nội bộ để đạt hiệu năng. Điều quan trọng là **không để sự thay đổi phá vỡ hợp đồng quan sát được** của phép kết hợp, và phải nêu rõ nơi sở hữu dữ liệu.

### 8.3. Tính kết hợp không có nghĩa là hiệu năng tốt

Phép nối mảng bất biến bằng [...left, ...right] thường phải sao chép cả hai mảng. Nếu liên tục gấp từ trái sang phải một chuỗi dài, các phần tử trước có thể bị sao chép nhiều lần, khiến chi phí tăng gần **O(n²)** trong tình huống accumulator cứ dài dần.

Nối chuỗi, xây dựng cây cân bằng, dùng cấu trúc dữ liệu bất biến có chia sẻ cấu trúc hoặc thu thập vào một buffer riêng rồi xuất kết quả ở cuối có thể phù hợp hơn tùy bài toán. **Luật đại số mô tả tính đúng đắn khi kết hợp, không bảo đảm thuật toán cụ thể có hiệu năng tối ưu.**

### 8.4. Dùng sai khái niệm tương đương

Với hai mảng được nối theo cách nhóm khác nhau:

~~~ts
const left = [...[1, 2], ...[3]];
const right = [...[1], ...[2, 3]];

console.log(left === right); // false: khác tham chiếu.
console.log(JSON.stringify(left) === JSON.stringify(right)); // true
~~~

Ở đây luật cần so sánh **nội dung và thứ tự** của hai mảng, không so sánh tham chiếu. Với Set, cần so sánh tập phần tử; với hàm, cần so sánh hành vi theo đầu vào; với đối tượng có cấu trúc, cần một quan hệ bằng nhau phù hợp. Dùng JSON.stringify chỉ thích hợp như minh họa với hai mảng số đơn giản, **không phải bộ so sánh tổng quát** cho mọi đối tượng.

## 9. Kiểm tra luật Semigroup

Kiểu dữ liệu giúp kiểm tra tính đóng ở một mức nhất định, còn **tính kết hợp là quy luật phải được kiểm tra hoặc chứng minh**. Một cách đơn giản là duyệt qua các bộ ba đầu vào mẫu:

~~~ts
function assertAssociative<A>(
  items: readonly A[],
  combine: (left: A, right: A) => A,
  equals: (left: A, right: A) => boolean,
): void {
  for (const a of items) {
    for (const b of items) {
      for (const c of items) {
        const left = combine(combine(a, b), c);
        const right = combine(a, combine(b, c));

        if (!equals(left, right)) {
          throw new Error("Phát hiện vi phạm tính kết hợp");
        }
      }
    }
  }
}

assertAssociative(
  ["", "A", "BC", "Đ"],
  (a, b) => a + b,
  (a, b) => a === b,
);
// Không ném lỗi trên các bộ ba được thử.
~~~

Đối với phép trừ, có phản ví dụ ngay:

~~~ts
const a = 5;
const b = 3;
const c = 1;

console.log((a - b) - c); // 1
console.log(a - (b - c)); // 3
~~~

Một vài bộ mẫu **không đủ chứng minh** luật đúng với mọi giá trị. Có thể dùng *property-based testing* để sinh nhiều bộ ba đa dạng, gồm giá trị biên, mảng rỗng, giá trị lớn, giá trị âm hoặc dữ liệu Unicode. Dù vậy, với quy luật tổng quát, lập luận toán học trên phép kết hợp mới là nền tảng vững chắc; kiểm thử còn giúp phát hiện sai sót của bản hiện thực cụ thể.

### 9.1. Các câu hỏi cần kiểm tra

1. **Tập giá trị có rõ ràng không?** Nếu đầu vào không hợp lệ, NaN hay null bị lọt vào, phép toán còn thỏa hợp đồng không?
2. **Kết quả có cùng kiểu và cùng miền không?** Ví dụ, tính toán có làm tràn phạm vi số an toàn không?
3. **Có phản ví dụ cho tính kết hợp không?** Kiểm tra bộ ba mà cách nhóm tạo kết quả khác.
4. **Phép kết hợp có tác dụng phụ hoặc thay đổi đối số không?** Nếu có, luật ở mức giá trị có đủ cho mục đích đổi nhóm thực thi không?
5. **Điều gì được coi là bằng nhau?** Mảng, Set, hàm, đồ thị đối tượng hay dữ liệu có thứ tự cần quan hệ so sánh khác nhau.
6. **Có cần xử lý tập rỗng không?** Nếu có, Semigroup có thể chưa đủ; xem xét Monoid hoặc kiểu tùy chọn.

## 10. Bài tập thực hành

### Bài 1 — Xác định đâu là Semigroup

Với từng cặp (miền, phép toán), hãy giải thích tính đóng và tính kết hợp, đồng thời xác định có giao hoán hay không:

1. Số nguyên toán học với phép cộng.
2. Số nguyên toán học với phép trừ.
3. Chuỗi với phép nối.
4. Tập các số nguyên dương với phép cộng.
5. Mảng các chuỗi với phép nối theo thứ tự.

### Bài 2 — Fold không rỗng

Sử dụng fold1 và stringSemigroup để gộp ["Xin", " chào", " bạn"]. Nếu đầu vào đến từ API dưới kiểu string[] có thể rỗng, hãy viết đoạn mã xử lý riêng trường hợp không có phần tử. Giải thích vì sao không thể ngầm giả định đã có phần tử đơn vị chỉ từ định nghĩa Semigroup.

### Bài 3 — Tổng hợp báo cáo

Một hệ thống chia giao dịch theo hai nhóm:

~~~ts
const groupA = { orderCount: 3n, totalCents: 8_000n };
const groupB = { orderCount: 2n, totalCents: 5_500n };
~~~

Viết Semigroup cho kiểu Stats và tính kết quả cuối. Sau đó mở rộng thêm trường refundedCents kiểu bigint. Tại sao cần kết hợp **tất cả các trường có ý nghĩa tích lũy** để luật tổng hợp phản ánh đúng nghiệp vụ?

### Bài 4 — Phân biệt kết hợp và giao hoán

Cho ba đoạn chuỗi "A", "B", "C". So sánh (A + B) + C với A + (B + C), rồi so sánh (A + C) + B với A + (B + C). Trong một luồng sự kiện cần giữ thứ tự, phép biến đổi nào được bảo đảm an toàn nhờ associativity?

### Bài 5 — Tìm phản ví dụ trong máy tính

Dùng các số a = 1e16, b = -1e16, c = 1 để chứng minh hai cách nhóm phép cộng number có thể cho kết quả khác nhau. Hãy nêu hai hướng xử lý nếu hệ thống cần kết quả ổn định hoặc tính toán số nguyên chính xác.

### Bài 6 — Phân tích hiệu năng và thay đổi dữ liệu

Một nhóm sử dụng fold1 với Semigroup nối mảng bất biến và mỗi lần combine đều sao chép toàn bộ accumulator. Dữ liệu đầu vào có 100.000 mảng con, mỗi mảng con chỉ một phần tử. Điều gì xảy ra với số lần sao chép? Hãy đề xuất cách triển khai có chi phí bộ nhớ/thời gian hợp lý hơn mà vẫn giữ ý nghĩa kết hợp danh sách.

### Gợi ý đáp án

- **Bài 1:** Cộng số nguyên, nối chuỗi, cộng số nguyên dương và nối mảng đều là Semigroup trên miền đã nêu. Trừ số nguyên không có tính kết hợp. Cộng số nguyên giao hoán; nối chuỗi và nối mảng nói chung không giao hoán.
- **Bài 2:** Kết quả là "Xin chào bạn". Có thể dùng isNonEmpty để kiểm tra rồi mới fold1; nếu rỗng, trả undefined/kiểu tùy chọn hoặc báo lỗi theo hợp đồng.
- **Bài 3:** Kết quả gồm orderCount = 5n, totalCents = 13500n. Khi thêm refundedCents, phải đưa trường này vào combine để báo cáo sau gộp vẫn phản ánh số tiền hoàn.
- **Bài 4:** Hai cách nhóm cùng thứ tự A, B, C đều cho "ABC". Đổi thứ tự thành A, C, B cho "ACB", không được associativity bảo đảm bằng nhau.
- **Bài 5:** (a + b) + c = 1 còn a + (b + c) = 0 trong JavaScript. Dùng bigint khi nghiệp vụ là số nguyên phù hợp, hoặc cố định thứ tự/tìm thuật toán số phù hợp nếu buộc dùng dấu phẩy động.
- **Bài 6:** Nếu mỗi lần sao chép toàn bộ kết quả đã tích lũy, tổng số phần tử được sao chép có thể tăng theo O(n²). Có thể thu thập một lần vào buffer riêng, dùng cấu trúc nối hiệu quả hơn hoặc xây dựng theo nhóm; tránh thay đổi đầu vào mà bên ngoài còn sử dụng.

## Ghi nhớ

- **Semigroup** là một miền giá trị với phép kết hợp nhị phân **đóng** và **có tính kết hợp**: (a ⊕ b) ⊕ c = a ⊕ (b ⊕ c).
- **Tính kết hợp không phải tính giao hoán**. Có thể đổi cách nhóm mà vẫn giữ thứ tự, không có quyền đảo thứ tự tùy ý.
- **Semigroup không yêu cầu phần tử đơn vị**. Vì vậy, một phép fold chỉ dùng Semigroup thường cần đầu vào **không rỗng**; Monoid bổ sung phần tử đơn vị để xử lý tập rỗng.
- Các ứng dụng điển hình gồm nối chuỗi, nối danh sách, hợp tập hợp, hợp thành hàm, ghép thông báo lỗi và tổng hợp báo cáo theo phân đoạn.
- Quy luật toán học chỉ hỗ trợ biến đổi chương trình an toàn khi xét thêm **tính thuần túy, dữ liệu bất biến, quan hệ bằng nhau và giới hạn biểu diễn trên máy tính**.
- Kiểm thử tính kết hợp với nhiều bộ ba giúp phát hiện lỗi, nhưng phải kết hợp với việc hiểu định nghĩa miền và lập luận về quy luật; hiệu năng của cách cài đặt vẫn cần đo riêng.

Khi nhận diện được một Semigroup, bạn có một hợp đồng rõ ràng để **ghép kết quả từng phần**. Điều đó giúp tái sử dụng phép tổng hợp và suy luận về fold, cấu trúc đệ quy và xử lý phân đoạn mà không phụ thuộc vào một vòng lặp cụ thể.
