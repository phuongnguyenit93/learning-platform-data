# Phép gấp (fold) để rút cấu trúc dữ liệu về một kết quả

Trong lập trình hàm (**Functional Programming**), nhiều công việc quen thuộc có chung một hình dạng: duyệt một cấu trúc dữ liệu, kết hợp từng phần tử với kết quả đã tích lũy, rồi thu được **một giá trị cuối cùng**. Tính tổng giỏ hàng, tìm sản phẩm đắt nhất, đếm sự kiện theo loại, ghép chuỗi, xây dựng bản đồ tra cứu hay rút gọn một cây biểu thức đều có thể nhìn dưới góc độ **fold** (phép gấp).

Bài này thuộc chương **Gấp và tích lũy** của module **FUNCTIONAL_PROGRAMMING**. Ta sẽ xây dựng mô hình tư duy cho fold, liên hệ nó với hàm bậc cao, tính bất biến, đệ quy và hợp thành, đồng thời phân tích những đánh đổi khi xử lý cấu trúc lớn, dữ liệu có thứ tự hoặc nguồn dữ liệu lười (*lazy*). Các khái niệm tổng quát hơn như Functor và Monad chưa cần để hiểu cơ chế fold cơ bản.

## Mục tiêu học tập

Sau khi học, bạn có thể:

1. Diễn giải fold thông qua **giá trị khởi tạo**, **bộ tích lũy** (*accumulator*) và **hàm kết hợp**.
2. Viết và đọc được fold trái (*foldLeft*) và fold phải (*foldRight*); dự đoán kết quả khi thứ tự kết hợp quan trọng.
3. Sử dụng phép gấp để tạo tổng, bộ đếm, báo cáo nhiều chỉ số, nhóm dữ liệu và giá trị tổng hợp từ cây.
4. Chọn đúng kiểu giá trị khởi tạo và xử lý dữ liệu rỗng; giải thích vai trò của tính kết hợp và phần tử đơn vị.
5. Nhận ra ranh giới giữa fold thuần túy với I/O, cũng như ảnh hưởng về hiệu năng và khả năng xử lý song song.

## 1. Fold giải quyết vấn đề gì?

Giả sử ta có mảng số:

~~~ts
const amounts = [15, 20, 5];
~~~

Một vòng lặp tính tổng có thể viết:

~~~ts
let sum = 0;
for (const amount of amounts) {
  sum = sum + amount;
}
console.log(sum); // 40
~~~

Ta có thể tách thành ba thành phần:

- **Cấu trúc nguồn:** mảng chứa các giá trị 15, 20 và 5.
- **Giá trị khởi tạo:** số 0, đại diện cho tổng của một mảng rỗng.
- **Quy tắc kết hợp:** lấy tổng đang có cộng với phần tử tiếp theo.

Fold đặt quy tắc lặp lại này vào một hàm bậc cao:

~~~ts
const sum = amounts.reduce(
  (accumulator, amount) => accumulator + amount,
  0,
);
console.log(sum); // 40
~~~

Trong JavaScript/TypeScript, **Array.prototype.reduce** là cách thực hiện fold trái phổ biến. Tên “reduce” nhấn mạnh việc rút nhiều phần tử về một giá trị; tên “fold” nhấn mạnh cơ chế liên tục kết hợp chúng. Giá trị cuối có thể là số, chuỗi, đối tượng, mảng, Map hoặc thậm chí là một hàm mới, không nhất thiết phải nhỏ hơn dữ liệu nguồn về dung lượng.

Với phép cộng, quá trình có thể được quan sát như sau:

| Bước | Phần tử đang xét | Giá trị tích lũy trước bước | Giá trị sau bước |
| --- | ---: | ---: | ---: |
| Khởi tạo | — | — | 0 |
| 1 | 15 | 0 | 15 |
| 2 | 20 | 15 | 35 |
| 3 | 5 | 35 | 40 |

Ta chỉ cần hiểu **cách cập nhật accumulator** cho một phần tử. Fold chịu trách nhiệm lặp lại phép cập nhật đó trên toàn bộ dữ liệu.

## 2. Mô hình tổng quát: từ nhiều phần tử về một giá trị

Một fold trái trên danh sách có thể được mô tả bằng:

**foldLeft(xs, z, f)**, trong đó:

- **xs** là danh sách phần tử kiểu A.
- **z** là giá trị ban đầu của accumulator, kiểu B.
- **f** nhận accumulator kiểu B và một phần tử kiểu A, trả lại accumulator mới kiểu B.

Chữ ký khái niệm là:

~~~text
foldLeft: List<A> × B × (B, A) → B
~~~

Đặc biệt, A và B **không bắt buộc giống nhau**. Chẳng hạn, từ danh sách đơn hàng (A) ta có thể tạo một đối tượng thống kê (B). Đây là điểm khiến fold tổng quát hơn phép cộng hoặc các phép giảm về cùng một kiểu.

### 2.1. Tự cài đặt fold trái

~~~ts
function foldLeft<A, B>(
  items: readonly A[],
  initial: B,
  combine: (acc: B, item: A) => B,
): B {
  let acc = initial;

  for (const item of items) {
    acc = combine(acc, item);
  }

  return acc;
}

const total = foldLeft(
  [15, 20, 5],
  0,
  (acc, amount) => acc + amount,
); // 40
~~~

Hàm **combine** được truyền như một giá trị: đây chính là một ứng dụng của **hàm bậc cao**. Khi viết mã, ta khai báo *làm gì với một phần tử* thay vì viết lại cơ chế duyệt danh sách. Biến cục bộ acc thay đổi bên trong foldLeft chỉ là chi tiết cài đặt; nếu combine thuần túy và không làm thay đổi đối tượng dùng chung, hàm foldLeft có hành vi thuần túy quan sát được đối với cùng đầu vào.

Một cách mô tả trạng thái tích lũy:

~~~text
xs = [x1, x2, x3], initial = z

a0 = z
a1 = f(a0, x1)
a2 = f(a1, x2)
a3 = f(a2, x3)

kết quả = a3
~~~

Fold trái trên mảng đi từ phần tử đầu tiên đến cuối cùng. Giá trị sau mỗi bước là đầu vào cho bước kế tiếp.

### 2.2. Trường hợp mảng rỗng

Với một mảng rỗng, hàm **combine không được gọi** và fold trả về nguyên giá trị khởi tạo:

~~~ts
foldLeft([], 0, (acc: number, x: number) => acc + x); // 0
foldLeft([], 1, (acc: number, x: number) => acc * x); // 1
foldLeft([], "", (acc: string, x: string) => acc + x); // ""
~~~

Vì vậy, giá trị ban đầu không phải chi tiết phụ. Nó xác định cả ý nghĩa của tập rỗng và điểm xuất phát của phép tính. Nếu chọn sai, kết quả sai ngay cả khi hàm kết hợp được viết đúng.

## 3. Fold trái và fold phải: cùng phần tử, khác cách nhóm

**foldLeft** lồng kết quả từ bên trái:

~~~text
foldLeft([a, b, c], z, f)
  = f(f(f(z, a), b), c)
~~~

**foldRight** lồng từ bên phải:

~~~text
foldRight([a, b, c], z, f)
  = f(a, f(b, f(c, z)))
~~~

Ở fold trái, hàm kết hợp thường có tham số **(acc, item)**. Ở fold phải trong ví dụ dưới đây, hàm được viết thành **(item, acc)**. Chú ý vị trí các tham số, nhất là khi chuyển từ thư viện này sang thư viện khác.

~~~ts
function foldRight<A, B>(
  items: readonly A[],
  initial: B,
  combine: (item: A, acc: B) => B,
): B {
  let acc = initial;

  for (let i = items.length - 1; i >= 0; i--) {
    acc = combine(items[i]!, acc);
  }

  return acc;
}
~~~

Ký hiệu **!** sau **items[i]** là phép khẳng định không phải undefined của TypeScript; chỉ số i trong vòng lặp được giới hạn từ length − 1 về 0, nên luôn nằm trong phạm vi mảng. Nó không thay đổi hành vi lúc chạy.

### 3.1. Thứ tự kết hợp có thể đổi kết quả

Hãy dùng phép trừ, vốn không có tính kết hợp:

~~~ts
const values = [1, 2, 3];

const left = foldLeft(values, 0, (acc, x) => acc - x);
// ((0 - 1) - 2) - 3 = -6

const right = foldRight(values, 0, (x, acc) => x - acc);
// 1 - (2 - (3 - 0)) = 2
~~~

Hai hàm đã đi qua **cùng một danh sách** và dùng **cùng phép trừ**, nhưng vị trí ngoặc khác nhau tạo kết quả khác nhau. Với phép cộng số nguyên thông thường, sự khác biệt này thường không thấy vì cộng có tính kết hợp trong toán học. Tuy nhiên, số thực dấu phẩy động trong máy tính có thể sai khác do làm tròn, kể cả với phép cộng.

<strong>Cần phân biệt:</strong> fold phải trên mảng hữu hạn không phải lúc nào cũng có nghĩa “tạo kết quả theo thứ tự đảo ngược”. Điều quan trọng là **hướng nhóm phép toán** và vai trò của mỗi tham số; nhiều phép kết hợp có thể tạo cùng kết quả ở cả hai hướng.

### 3.2. Dùng fold phải để xây dựng một cấu trúc

Ví dụ ghép phần tử thành cấu trúc lồng:

~~~ts
type LinkedList<T> =
  | Readonly<{ kind: "empty" }>
  | Readonly<{ kind: "node"; head: T; tail: LinkedList<T> }>;

const empty: LinkedList<number> = { kind: "empty" };

const linked = foldRight<number, LinkedList<number>>(
  [1, 2, 3],
  empty,
  (head, tail) => ({ kind: "node", head, tail }),
);

// node(1, node(2, node(3, empty)))
~~~

Ta không cần chỉnh sửa các node đã dựng: mỗi bước tạo node mới chứa phần tử hiện tại và cấu trúc đã tích lũy. Đây là cách fold diễn đạt tự nhiên việc **tháo một danh sách thành đầu và đuôi**, rồi xây dựng lại kết quả theo quy tắc đệ quy.

### 3.3. reduce và reduceRight trong JavaScript

~~~ts
const leftNative = [1, 2, 3].reduce(
  (acc, item) => acc - item,
  0,
); // -6

const rightNative = [1, 2, 3].reduceRight(
  (acc, item) => item - acc,
  0,
); // 2
~~~

**Lưu ý:** callback của Array.prototype.reduceRight vẫn nhận **(accumulator, currentValue)** theo thứ tự API JavaScript, dù nó đi từ phải sang trái. Khi viết lại bằng hàm foldRight tự định nghĩa ở trên, chữ ký là **(item, acc)**. Nhầm hai quy ước này dễ gây lỗi với phép toán không giao hoán như trừ, chia, ghép cấu trúc.

## 4. Biến fold thành các phép tổng hợp dữ liệu hữu ích

Các phép tổng hợp thường chỉ khác nhau ở **initial** và **combine**.

| Mục tiêu | Giá trị ban đầu | Quy tắc kết hợp |
| --- | --- | --- |
| Tổng | 0 | acc + x |
| Tích | 1 | acc × x |
| Đếm số phần tử thỏa điều kiện | 0 | acc + 1 nếu điều kiện đúng |
| Tất cả đều thỏa? | true | acc AND điều kiện(x) |
| Có ít nhất một phần tử thỏa? | false | acc OR điều kiện(x) |
| Ghép chuỗi | chuỗi rỗng | nối acc với phần tử |
| Xây dựng báo cáo | đối tượng thống kê ban đầu | cập nhật các trường từ phần tử |

### 4.1. Một fold có thể tính nhiều chỉ số cùng lúc

Giả sử đơn hàng có mã, trạng thái, tổng tiền. Ta cần tính tổng giá trị và số đơn đã hoàn thành:

~~~ts
type Order = Readonly<{
  id: string;
  status: "paid" | "pending";
  amount: number;
}>;

type Report = Readonly<{
  count: number;
  paidCount: number;
  totalAmount: number;
  paidAmount: number;
}>;

const orders: readonly Order[] = [
  { id: "A", status: "paid", amount: 120 },
  { id: "B", status: "pending", amount: 80 },
  { id: "C", status: "paid", amount: 50 },
];

const initialReport: Report = {
  count: 0,
  paidCount: 0,
  totalAmount: 0,
  paidAmount: 0,
};

const report = foldLeft(orders, initialReport, (acc, order): Report => {
  const isPaid = order.status === "paid";
  return {
    count: acc.count + 1,
    paidCount: acc.paidCount + (isPaid ? 1 : 0),
    totalAmount: acc.totalAmount + order.amount,
    paidAmount: acc.paidAmount + (isPaid ? order.amount : 0),
  };
});

console.log(report);
// { count: 3, paidCount: 2, totalAmount: 250, paidAmount: 170 }
~~~

Mỗi bước trả về một đối tượng Report **mới**. Kết quả có thể được tính chỉ với một lượt qua mảng, trong khi dữ liệu đơn hàng và initialReport không bị thay đổi. Nếu viết nhiều lần filter và reduce độc lập cho từng chỉ số, ta cũng có thể có mã dễ đọc; fold thống nhất hữu ích khi muốn chia sẻ một lượt duyệt hoặc nhất quán logic tổng hợp.

### 4.2. Tính trung bình: accumulator cần lưu đủ dữ kiện

Trung bình cộng cần cả tổng và số lượng. Việc cập nhật “trung bình hiện tại” bằng trung bình của nó với giá trị mới, ví dụ lấy (average + x) / 2, **không** đúng với danh sách dài hơn hai phần tử.

~~~ts
type AvgState = Readonly<{ sum: number; count: number }>;

function average(values: readonly number[]): number | undefined {
  const state = foldLeft<number, AvgState>(
    values,
    { sum: 0, count: 0 },
    (acc, value) => ({
      sum: acc.sum + value,
      count: acc.count + 1,
    }),
  );

  return state.count === 0
    ? undefined
    : state.sum / state.count;
}

average([2, 4, 9]); // 5
average([]);        // undefined
~~~

Trường hợp dữ liệu rỗng không có trung bình được xác định; trả về undefined giúp caller xử lý rõ tình huống, tránh chia 0 hoặc đưa ra một số mặc định dễ hiểu nhầm.

### 4.3. Nhóm và đếm theo khóa

Accumulator có thể là một đối tượng ánh xạ:

~~~ts
type Category = "book" | "course" | "tool";
type Product = Readonly<{ category: Category; name: string }>;

const products: readonly Product[] = [
  { category: "book", name: "A" },
  { category: "course", name: "B" },
  { category: "book", name: "C" },
];

type Counts = Readonly<Record<Category, number>>;

const counts = foldLeft<Product, Counts>(
  products,
  { book: 0, course: 0, tool: 0 },
  (acc, item) => ({
    ...acc,
    [item.category]: acc[item.category] + 1,
  }),
);

// counts = { book: 2, course: 1, tool: 0 }
~~~

Với miền khóa không biết trước, có thể dùng Map hoặc đối tượng tra cứu được thiết kế phù hợp; lựa chọn cấu trúc dữ liệu ảnh hưởng tới cách sao chép, cập nhật và chi phí bộ nhớ. Ở ví dụ này, tập khóa cố định giúp code ngắn và có kiểm tra kiểu.

## 5. Quan hệ với map, filter và hợp thành

**map** giữ lại cấu trúc danh sách và biến đổi từng phần tử; **filter** giữ các phần tử thỏa điều kiện; **fold** linh hoạt hơn vì accumulator có thể mang *bất kỳ* kiểu kết quả nào. Về mặt biểu đạt, nhiều phép map và filter trên danh sách có thể xây dựng từ fold.

~~~ts
function mapViaFold<A, B>(
  items: readonly A[],
  transform: (item: A) => B,
): B[] {
  return foldLeft<A, B[]>(items, [], (acc, item) => [
    ...acc,
    transform(item),
  ]);
}

function filterViaFold<A>(
  items: readonly A[],
  predicate: (item: A) => boolean,
): A[] {
  return foldLeft<A, A[]>(items, [], (acc, item) =>
    predicate(item) ? [...acc, item] : acc
  );
}

mapViaFold([1, 2, 3], x => x * 2);     // [2, 4, 6]
filterViaFold([1, 2, 3], x => x > 1); // [2, 3]
~~~

Hai ví dụ nhấn mạnh **khả năng biểu đạt**, không phải lựa chọn tối ưu cho hiệu năng. Mỗi lần dùng toán tử trải để sao chép một accumulator dạng mảng đang lớn dần, ta có thể tốn tổng cộng **O(n²)** thời gian và nhiều cấp phát. Trong ứng dụng thông thường, nên dùng map/filter sẵn có hoặc một accumulator mảng mới do hàm tự sở hữu và thêm phần tử vào đó:

~~~ts
function mapEfficiently<A, B>(
  items: readonly A[],
  transform: (item: A) => B,
): B[] {
  return items.reduce<B[]>((acc, item) => {
    acc.push(transform(item));
    return acc;
  }, []);
}
~~~

Phép push làm thay đổi **accumulator cục bộ mới tạo**, chưa chia sẻ với bên ngoài. Nếu transform thuần túy, hàm mapEfficiently vẫn có thể được hiểu là phép biến đổi không sửa đầu vào và cho cùng đầu ra về giá trị. Tuy nhiên, nếu transform có tác dụng phụ hoặc accumulator bị lộ cho mã khác sửa, lập luận thuần túy sẽ không còn đúng. Một API không cho phép sửa mảng trả về sau đó có thể cần hợp đồng bất biến bổ sung.

### 5.1. Tổng hợp sau khi lọc và biến đổi

Giả sử cần tổng số tiền của đơn đã thanh toán:

~~~ts
const totalPaid = orders
  .filter(order => order.status === "paid")
  .map(order => order.amount)
  .reduce((sum, amount) => sum + amount, 0);

// totalPaid = 170
~~~

Đường ống dữ liệu này dễ đọc và mỗi bước có một trách nhiệm rõ ràng. Cũng có thể viết thành một fold:

~~~ts
const totalPaidSinglePass = orders.reduce(
  (sum, order) =>
    sum + (order.status === "paid" ? order.amount : 0),
  0,
);

// totalPaidSinglePass = 170
~~~

Phiên bản đầu thể hiện ý định qua các bước filter → map → reduce. Phiên bản thứ hai duyệt mảng nguồn một lần và không tạo mảng trung gian. Trên dữ liệu nhỏ, **dễ hiểu** thường quan trọng hơn việc tối ưu trước; trên luồng dữ liệu lớn, số lần duyệt và việc tạo bản sao có thể đáng quan tâm.

~~~mermaid
flowchart LR
    A["Danh sách đơn hàng"] --> B["Hàm kết hợp"]
    C["Accumulator ban đầu"] --> B
    B --> D["Accumulator mới"]
    D -->|"Bước tiếp theo"| B
    D --> E["Báo cáo cuối"]
~~~

Fold không chỉ là một vòng lặp được đổi tên: nó cho ta một **giao diện nhất quán** để truyền vào chiến lược tích lũy, kết hợp và tái sử dụng logic trên nhiều tập dữ liệu.

## 6. Từ fold trên mảng đến fold trên cấu trúc đệ quy

Danh sách được xây dựng từ các phần tử nối tiếp, nhưng nhiều cấu trúc có dạng đệ quy như cây cú pháp, danh mục phân cấp, thư mục hay biểu thức. Fold có thể mở rộng bằng cách định nghĩa **cách xử lý từng loại nút** trong cấu trúc.

### 6.1. Fold trên cây nhị phân

~~~ts
type Tree<T> =
  | Readonly<{ kind: "leaf"; value: T }>
  | Readonly<{
      kind: "branch";
      left: Tree<T>;
      right: Tree<T>;
    }>;

function foldTree<A, B>(
  tree: Tree<A>,
  onLeaf: (value: A) => B,
  onBranch: (left: B, right: B) => B,
): B {
  if (tree.kind === "leaf") {
    return onLeaf(tree.value);
  }

  const left = foldTree(tree.left, onLeaf, onBranch);
  const right = foldTree(tree.right, onLeaf, onBranch);
  return onBranch(left, right);
}

const tree: Tree<number> = {
  kind: "branch",
  left: { kind: "leaf", value: 3 },
  right: {
    kind: "branch",
    left: { kind: "leaf", value: 5 },
    right: { kind: "leaf", value: 7 },
  },
};

const sumLeaves = foldTree(tree, x => x, (a, b) => a + b);
const leafCount = foldTree(tree, () => 1, (a, b) => a + b);

console.log(sumLeaves); // 15
console.log(leafCount); // 3
~~~

Trong mỗi nút **leaf**, hàm onLeaf chuyển một phần tử thành giá trị tổng hợp. Trong mỗi nút **branch**, hàm onBranch kết hợp hai kết quả đã gấp từ cây con. Fold này hoạt động theo **hình dạng đệ quy của cây**, không cần một accumulator tuần tự chạy từ trái sang phải như ở mảng.

Về mặt mô hình ngôn ngữ, đây là ví dụ của một **catamorphism**: thay cách dựng từng loại node bằng quy tắc xử lý tương ứng để rút một cấu trúc đệ quy về kết quả. Không cần nhớ thuật ngữ để dùng đúng ý tưởng.

### 6.2. Lưu ý về độ sâu đệ quy

Giả sử cây có **N** nút và chiều cao **H**. Ví dụ foldTree duyệt từng nút một lần, thường có thời gian **O(N)** nếu việc kết hợp tại nút có chi phí hằng số, và dùng ngăn xếp gọi hàm **O(H)**. Cây quá lệch hoặc quá sâu có thể vượt giới hạn call stack của môi trường JavaScript. Khi cần xử lý cấu trúc rất sâu, có thể thay đệ quy bằng stack tường minh hoặc dùng thư viện cấu trúc dữ liệu thích hợp.

## 7. Khi nào có thể gộp các phần kết quả theo thứ tự bất kỳ?

Ta thường muốn chia dữ liệu thành nhiều phần, tổng hợp từng phần, rồi kết hợp kết quả. Điều này cần hiểu ba tính chất:

- **Tính kết hợp (associativity):** (a ⊕ b) ⊕ c = a ⊕ (b ⊕ c). Có thể đổi cách nhóm dấu ngoặc.
- **Phần tử đơn vị (identity):** tồn tại e sao cho e ⊕ x = x và x ⊕ e = x. Tập rỗng có thể trả về e.
- **Tính giao hoán (commutativity):** a ⊕ b = b ⊕ a. Có thể đổi thứ tự phần tử.

Một phép toán có tính kết hợp và có phần tử đơn vị tạo nên cấu trúc đại số gọi là **monoid**. Điều này khác với khái niệm **Monad**; hai tên dễ bị nhầm nhưng vai trò và định nghĩa khác nhau.

| Phép kết hợp | Phần tử đơn vị | Thứ tự ảnh hưởng? |
| --- | --- | --- |
| Cộng số nguyên toán học | 0 | Không |
| Nhân số nguyên toán học | 1 | Không |
| Nối chuỗi | Chuỗi rỗng | Có, vì phép nối không giao hoán |
| Nối danh sách | Danh sách rỗng | Có, vì thứ tự phần tử thay đổi |
| AND trên Boolean | true | Không |
| Trừ số | Không có phần tử đơn vị hai phía phù hợp | Có; phép trừ không kết hợp |

**Tính kết hợp không có nghĩa là tính giao hoán.** Nối chuỗi có tính kết hợp, nên có thể chia thành các đoạn rồi nối theo đúng thứ tự; nhưng đảo thứ tự hai đoạn sẽ làm thay đổi nội dung. Khi tổng hợp song song, thứ tự ghép các kết quả phải tuân theo hợp đồng nghiệp vụ. Với số thực dấu phẩy động, việc đổi cách nhóm phép cộng có thể cho kết quả hơi khác do sai số làm tròn; khi yêu cầu kết quả bit-for-bit ổn định, phải dùng chiến lược tích lũy và thứ tự xác định rõ.

Ví dụ tổng hợp hai phần đã có các thống kê tương thích:

~~~ts
type Stats = Readonly<{ sum: number; count: number }>;

const combineStats = (a: Stats, b: Stats): Stats => ({
  sum: a.sum + b.sum,
  count: a.count + b.count,
});

const emptyStats: Stats = { sum: 0, count: 0 };
const first: Stats = { sum: 12, count: 2 };
const second: Stats = { sum: 21, count: 3 };

combineStats(emptyStats, first); // { sum: 12, count: 2 }
combineStats(first, second);     // { sum: 33, count: 5 }
~~~

Nếu mỗi nhóm dữ liệu cùng dùng một kiểu thống kê và combineStats đúng quy tắc, ta có thể tổng hợp từng nhóm rồi ghép. Điều này gắn fold với các hệ thống phân tích dữ liệu phân tán. Dẫu vậy, việc tính tổng bằng kiểu number còn chịu giới hạn chính xác của số dấu phẩy động và số nguyên quá lớn.

## 8. Những lỗi thường gặp khi dùng fold

### 8.1. Quên giá trị khởi tạo

Trong JavaScript, reduce **không truyền initialValue** sẽ lấy phần tử đầu tiên (có tồn tại) làm accumulator khởi đầu; nếu mảng không có phần tử, nó ném TypeError:

~~~ts
const items: number[] = [];

// items.reduce((acc, x) => acc + x); // TypeError khi chạy
items.reduce((acc, x) => acc + x, 0); // 0
~~~

Khi hai kiểu A và B khác nhau, cần truyền giá trị khởi tạo phù hợp để diễn đạt phép tích lũy. Với **max** trên tập bất kỳ, thay vì mặc định 0 (sai nếu tất cả số âm), có thể biểu diễn kết quả tùy chọn hoặc dùng Number.NEGATIVE_INFINITY khi miền giá trị và tình huống rỗng cho phép.

### 8.2. Dùng hàm kết hợp có tác dụng phụ

~~~ts
const audit: number[] = [];
const total = [1, 2, 3].reduce((acc, x) => {
  audit.push(x); // Sửa biến bên ngoài
  return acc + x;
}, 0);
~~~

Phép tính tổng có kết quả đúng, nhưng bây giờ việc gọi hàm còn sửa **audit**. Thực thi lại, kiểm thử riêng, xử lý lỗi và ghép các bước có thể phức tạp hơn. Khi cần ghi log hoặc gửi sự kiện thực sự, nên xem đó là tác dụng phụ được quản lý ở ranh giới chương trình. Một fold **không mặc nhiên thuần túy** nếu hàm kết hợp có tác dụng phụ.

### 8.3. Coi accumulator là đầu vào riêng biệt rồi vô tình sửa dữ liệu chia sẻ

~~~ts
const initial: number[] = [];
const values = [1, 2, 3];

const result = values.reduce((acc, value) => {
  acc.push(value);
  return acc;
}, initial);

console.log(initial); // [1, 2, 3] — initial cũng bị sửa
~~~

Ở đây accumulator ban đầu đã tồn tại bên ngoài và có thể dùng tiếp sau fold. Nếu muốn tránh tác dụng ngoài ý muốn, tạo accumulator mới ngay bên trong hàm thực hiện fold hoặc thực hiện cập nhật bất biến. Không có quy tắc “mọi accumulator đều phải bất biến”; điều quan trọng là **quyền sở hữu và khả năng quan sát thay đổi**.

### 8.4. Nhầm fold với phép biến đổi dừng sớm

Array.prototype.reduce đi qua toàn bộ các phần tử hiện diện trong mảng, trừ khi callback ném lỗi; nó **không có cơ chế dừng sớm theo một điều kiện** như một số hàm tìm kiếm. Nếu chỉ cần biết “có phần tử nào thỏa điều kiện?”, hãy cân nhắc **some**; nếu cần tìm phần tử đầu tiên, hãy cân nhắc **find**. Một số thư viện hỗ trợ fold có cơ chế short-circuit riêng, nhưng không thể áp đặt tính chất đó cho mọi API reduce.

### 8.5. Giả định fold xử lý được danh sách vô hạn

Các ví dụ foldLeft và foldRight ở trên duyệt mảng hữu hạn một cách **eager**, nên không thể tạo kết quả cho danh sách vô hạn. Trong ngôn ngữ có đánh giá lười (*lazy evaluation*), một số biến thể fold có thể tạo kết quả từng phần hoặc dừng sớm nếu hàm kết hợp không cần xét phần còn lại; điều này phụ thuộc nghiêm ngặt vào **chiến lược đánh giá**, cấu trúc dữ liệu và phép kết hợp.

Chẳng hạn, không nên suy từ “đây là foldRight” thành “nó luôn chạy với luồng vô hạn”: foldRight ở ví dụ TypeScript đã duyệt từ cuối mảng bằng vòng lặp, nên cần biết điểm cuối và xử lý toàn bộ mảng.

## 9. Cách chọn fold cho bài toán thực tế

Đặt các câu hỏi sau khi thiết kế một phép tổng hợp:

| Câu hỏi | Quyết định nên làm rõ |
| --- | --- |
| Kết quả cần kiểu gì? | Chọn kiểu accumulator B đủ thông tin cho các bước tiếp theo |
| Mảng rỗng nghĩa là gì? | Chọn initial hợp lý hoặc dùng kiểu kết quả tùy chọn |
| Có cần giữ nguyên thứ tự không? | Chọn hướng gấp, quy tắc ghép và cách xử lý song song |
| Combine có thuần túy không? | Tránh phụ thuộc ẩn và ghi đối tượng dùng chung ngoài ý muốn |
| Accumulator có lớn dần? | Xem lại chi phí sao chép/cấp phát và cấu trúc dữ liệu |
| Dữ liệu rất lớn, sâu, hoặc lazy? | Chọn vòng lặp, iterator, stream/transducer hoặc fold theo cấu trúc |
| Có cần dừng sớm? | Dùng API hỗ trợ dừng hoặc phép tìm kiếm chuyên dụng |

Chi phí của fold trái trên mảng N phần tử là **O(N)** lần gọi combine. Độ phức tạp toàn bộ là **O(N × chi phí combine)**, cộng với chi phí tạo/lưu accumulator. Một fold tạo đối tượng thống kê kích thước cố định thường gọn; một fold liên tục sao chép cấu trúc lớn có thể tốn nhiều tài nguyên dù nhìn giống cùng một vòng lặp.

## 10. Bài tập thực hành

**Bài 1 — Diễn giải từng bước.** Cho mảng [2, 3, 4]. Dự đoán kết quả của foldLeft với initial = 1, combine là phép nhân; liệt kê giá trị accumulator sau mỗi phần tử. Sau đó thực hiện foldLeft và foldRight với phép trừ và initial = 0, chỉ ra lý do kết quả có thể khác.

**Bài 2 — Một lượt duyệt, nhiều chỉ số.** Từ danh sách điểm [8, 5, 9, 6], dùng fold để tính đối tượng chứa tổng điểm, số bài, số bài đạt từ 7 trở lên và điểm trung bình. Quyết định cách trả kết quả khi danh sách rỗng.

**Bài 3 — Tìm và sửa lỗi.** Đoạn sau sai trong trường hợp nào?

~~~ts
const largest = scores.reduce(
  (max, score) => Math.max(max, score),
  0,
);
~~~

Hãy giải thích trường hợp tất cả điểm là số âm và trường hợp mảng rỗng; đề xuất kiểu trả về phù hợp nếu không có kết quả cực đại.

**Bài 4 — Fold trên cây.** Dùng foldTree ở mục 6 để tính giá trị lớn nhất của các lá trong cây số và để tạo chuỗi biểu diễn thứ tự lá. Những phép kết hợp nào cần giữ thứ tự trái/phải?

**Bài 5 — Phân tích hiệu năng.** So sánh mapViaFold dùng toán tử trải với mapEfficiently dùng accumulator riêng. Xét mảng đầu vào có 100.000 phần tử: số lần sao chép phần tử tăng thế nào khi accumulator dài dần? Vì sao cách cài đặt fold ảnh hưởng hiệu năng dù giao diện trừu tượng giống nhau?

### Đáp án gợi ý để tự đối chiếu

- **Bài 1:** Với phép nhân, accumulator đi qua 1 → 2 → 6 → 24. Với phép trừ, fold trái cho -9, fold phải cho 3: **2 - (3 - (4 - 0)) = 3**.
- **Bài 2:** Nên lưu ít nhất sum, count và passed trong accumulator; với dữ liệu trên, sum = 28, count = 4, passed = 2, average = 7. Nếu count = 0, có thể đặt average = undefined.
- **Bài 3:** Giá trị khởi tạo bằng 0 làm sai cực đại của danh sách chỉ có số âm. Có thể dùng kiểu number | undefined, xử lý rỗng riêng, hoặc khởi tạo từ phần tử đầu tiên khi biết chắc mảng không rỗng.
- **Bài 4:** Phép lấy max không phụ thuộc thứ tự trong toán học; phép nối chuỗi cần giữ thứ tự nhánh khi cấu trúc cây biểu diễn trình tự.
- **Bài 5:** Phép trải sao chép 0 + 1 + 2 + … + (n − 1) phần tử, tăng theo O(n²); thêm vào accumulator cục bộ có thể có chi phí phân bổ O(n) cho toàn bộ thao tác trên mảng động thông thường.

## Ghi nhớ

- Fold **khái quát hóa việc duyệt và tích lũy**: bắt đầu từ initial, dùng combine để thu kết quả cuối cùng.
- **Kiểu accumulator** có thể khác kiểu phần tử; nó cần giữ đủ dữ kiện cho phép tính.
- **Fold trái** và **fold phải** có cách nhóm khác nhau. Với phép không kết hợp, kết quả có thể khác; API từng thư viện cũng có quy ước tham số riêng.
- Chọn **initial** là một phần của ngữ nghĩa, đặc biệt khi dữ liệu rỗng. Tính kết hợp và phần tử đơn vị giúp kết hợp kết quả phân đoạn một cách có cơ sở.
- Fold liên hệ trực tiếp với **hàm bậc cao, đệ quy và hợp thành**, nhưng không tự đảm bảo tính thuần túy, dừng sớm hay hiệu năng tối ưu. Hãy quản lý phụ thuộc, tác dụng phụ, thứ tự thực thi và quyền sở hữu accumulator một cách rõ ràng.

Khi bạn nhận ra “duyệt dữ liệu và cập nhật một kết quả” là một fold, bạn có thể biến các vòng lặp cụ thể thành các phép tính có hợp đồng rõ ràng, dễ tái sử dụng và dễ kiểm chứng hơn.
