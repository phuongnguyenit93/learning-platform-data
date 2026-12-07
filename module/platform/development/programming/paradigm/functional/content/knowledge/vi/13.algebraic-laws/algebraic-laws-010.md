# Phân biệt cấu trúc đại số, giao diện API và cách cài đặt cụ thể

Khi học lập trình hàm, ta thường gặp những từ như **Semigroup**, **Monoid**, **Functor** và **Monad**. Chúng đôi khi xuất hiện cạnh các phương thức quen thuộc như `concat`, `map`, `flatMap` và `reduce`. Điều đó dễ dẫn đến ba sự nhầm lẫn: một đối tượng có phương thức `concat` thì đương nhiên là Monoid; một API có tên `map` thì chắc chắn tuân thủ luật Functor; hoặc chỉ cần viết một lớp `Monad` là đã bảo đảm tính đúng đắn.

Điểm cốt lõi là phải phân biệt **ba tầng**:

1. **Cấu trúc đại số** nói về tập giá trị, phép toán và **những định luật phải đúng**.
2. **Giao diện API** mô tả cách chương trình **truy cập** các phép toán: tên hàm, kiểu đầu vào/đầu ra, hợp đồng sử dụng.
3. **Cách cài đặt cụ thể** quyết định các phép toán được thực thi ra sao: dữ liệu lưu ở đâu, có sao chép hay thay đổi trạng thái, độ phức tạp và tác dụng phụ.

Bài học thuộc chương **Đại số và quy luật** của module **FUNCTIONAL_PROGRAMMING**. Nội dung kết nối tư duy hàm thuần, bất biến, hàm bậc cao và hợp thành với các định luật đại số. Nhờ vậy, người học có thể đánh giá chính xác một thư viện hoặc một thiết kế phần mềm, thay vì kết luận dựa trên tên lớp hoặc chữ ký hàm.

## 1. Ba tầng mô tả cùng một phép tính

Hãy bắt đầu từ bài toán cộng tổng tiền thanh toán. Ta muốn phép cộng được dùng lại cho nhiều danh sách và có thể tổng hợp theo từng nhóm.

| Tầng | Câu hỏi mà tầng đó trả lời | Ví dụ |
| --- | --- | --- |
| **Cấu trúc đại số** | Phép toán có những tính chất gì? | Cộng các số nguyên có tính kết hợp và phần tử đơn vị `0`. |
| **Giao diện API** | Chương trình gọi phép toán bằng cách nào? | `combine(a, b): bigint`, `empty: bigint`. |
| **Cài đặt cụ thể** | Hàm tính và lưu dữ liệu thế nào? | Dùng toán tử `+` với `bigint`; cộng trong `reduce`. |

Sơ đồ quan hệ:

~~~text
CẤU TRÚC ĐẠI SỐ
  Phép toán + định luật
           |
           | Được biểu diễn trong chương trình bằng
           v
GIAO DIỆN API
  Tên hàm + kiểu dữ liệu + hợp đồng
           |
           | Được hiện thực bởi một hoặc nhiều
           v
CÀI ĐẶT CỤ THỂ
  Thuật toán + biểu diễn dữ liệu + quản lý tài nguyên
~~~

Một API có thể có nhiều cách cài đặt. Một cấu trúc đại số cũng có thể xuất hiện qua nhiều API khác nhau. Và cùng một tên phương thức có thể mang ý nghĩa khác nhau giữa các thư viện. Quan hệ trên không phải phép đồng nhất: **API không tự chứng minh định luật, còn cài đặt không được phép tự nhận có định luật nếu thực tế vi phạm**.

## 2. Cấu trúc đại số là gì?

Một cấu trúc đại số được xác định bằng một **miền giá trị** (thường gọi là *carrier set*), các **phép toán** trên miền đó và những **định luật** phải thỏa mãn. Các định luật giúp ta biến đổi biểu thức mà vẫn giữ nguyên ý nghĩa.

### 2.1. Semigroup: phép kết hợp

Một **Semigroup** gồm tập `S` cùng phép hai ngôi \(\diamond:S\times S\to S\) có **tính kết hợp**:

\[
(a\diamond b)\diamond c
=
a\diamond(b\diamond c)
\quad\text{với mọi }a,b,c\in S.
\]

Điều kiện kiểu \(\diamond:S\times S\to S\) nói rằng kết quả vẫn thuộc cùng miền, tức phép toán **đóng** trên `S`.

Ví dụ: nối chuỗi, nối danh sách và cộng số nguyên toán học đều kết hợp. Nhưng phép trừ thì không:

\[
(10-4)-2=4,\qquad 10-(4-2)=8.
\]

Nếu phép tích lũy không kết hợp, ta không thể tùy ý thay đổi cách nhóm các phần tử mà đòi kết quả giữ nguyên.

### 2.2. Monoid: Semigroup có phần tử đơn vị

Một **Monoid** gồm Semigroup và một giá trị `e` sao cho:

\[
e\diamond a=a,\qquad a\diamond e=a
\quad\text{với mọi }a\in S.
\]

`e` gọi là **phần tử đơn vị** (*identity element*). Hai định luật đơn vị và một định luật kết hợp là nền tảng của Monoid.

| Miền và phép toán | Phần tử đơn vị | Ví dụ ứng dụng |
| --- | --- | --- |
| Số nguyên với phép cộng | `0` | Tổng số lượng, tổng tiền |
| Số nguyên với phép nhân | `1` | Tích hệ số |
| Chuỗi với phép nối | `""` | Ghép nội dung |
| Danh sách với phép nối | `[]` | Kết hợp các lô dữ liệu |
| Boolean với AND | `true` | Mọi điều kiện đều đạt |
| Boolean với OR | `false` | Có điều kiện nào đạt |

Không có một phần tử đơn vị đúng cho mọi phép toán. `0` là đơn vị của phép cộng nhưng là phần tử hấp thụ của phép nhân. Khi tập đầu vào rỗng, `fold` của một Monoid có thể trả về đơn vị mà không cần ngoại lệ nghiệp vụ.

**Lưu ý về miền:** `number` trong JavaScript không trùng với số thực lý tưởng. Do làm tròn, cộng số dấu phẩy động có thể không kết hợp chính xác. Chẳng hạn `(1e16 + -1e16) + 1` là `1`, còn `1e16 + (-1e16 + 1)` có thể là `0`. Với các ví dụ cộng nguyên chính xác ở phần sau, ta dùng `bigint`, có phép cộng và nhân không làm tròn theo kiểu `number`.

## 3. Giao diện API chỉ mô tả hình dạng phép toán

Ta có thể đưa khái niệm Monoid vào TypeScript bằng một giao diện:

~~~ts
interface Monoid<T> {
  readonly empty: T;
  combine(left: T, right: T): T;
}
~~~

Giao diện này nói rằng:

- Có một giá trị `empty` thuộc kiểu `T`.
- Có hàm `combine` nhận hai giá trị `T` và trả lại một giá trị `T`.

**TypeScript chỉ kiểm tra chữ ký kiểu**, không chứng minh ba định luật Monoid. Một đối tượng thỏa `Monoid<T>` về mặt cấu trúc vẫn có thể kết hợp sai hoặc dùng `empty` không hợp lệ.

Ví dụ cài đặt cộng `bigint`:

~~~ts
const bigintAddition: Monoid<bigint> = {
  empty: 0n,
  combine: (a, b) => a + b
};
~~~

Và cài đặt cộng sai đơn vị:

~~~ts
const misleadingAddition: Monoid<bigint> = {
  empty: 1n,
  combine: (a, b) => a + b
};

// Vẫn đúng hình dạng API nhưng sai luật đơn vị:
console.log(misleadingAddition.combine(
  misleadingAddition.empty, 5n
)); // 6n, không phải 5n.
~~~

Tên biến, tên giao diện và việc biên dịch thành công đều **không làm một phép toán trở nên hợp luật**. Luật thuộc về *hành vi trên miền dữ liệu*, không chỉ thuộc về kiểu.

### 3.1. Một cấu trúc, nhiều API

Cùng phép cộng `bigint` có thể được lộ qua:

~~~ts
const add = (a: bigint, b: bigint): bigint => a + b;

const sum = (items: readonly bigint[]): bigint =>
  items.reduce(add, 0n);
~~~

Hoặc một đối tượng `bigintAddition` như trên. Dù API là hàm tự do, phương thức đối tượng hay một tham số của hàm bậc cao, cấu trúc đại số vẫn là **cộng số nguyên với đơn vị `0`**.

### 3.2. Cùng API, nhiều cấu trúc đại số

Một interface có thể dùng cho những Monoid khác nhau:

~~~ts
const bigintMultiplication: Monoid<bigint> = {
  empty: 1n,
  combine: (a, b) => a * b
};

const stringConcat: Monoid<string> = {
  empty: "",
  combine: (a, b) => a + b
};

const booleanAll: Monoid<boolean> = {
  empty: true,
  combine: (a, b) => a && b
};

const booleanAny: Monoid<boolean> = {
  empty: false,
  combine: (a, b) => a || b
};
~~~

Việc tái sử dụng một interface không có nghĩa các giá trị có thể đổi lẫn cho nhau. Mỗi cài đặt có miền, đơn vị và luật kết hợp riêng. Cách sử dụng phải chọn đúng **ngữ nghĩa nghiệp vụ**.

## 4. Một cài đặt cụ thể còn có đặc tính vận hành

Lấy `stringConcat` làm ví dụ. Ở mức đại số, điều quan trọng là thứ tự ký tự và luật nối:

\[
(a+b)+c = a+(b+c),\quad ""+a=a=a+"".
\]

Ở mức cài đặt, một hệ thống có thể dùng:

- Phép nối chuỗi trực tiếp.
- Bộ đệm các đoạn chuỗi rồi nối một lần.
- Một cấu trúc dạng cây (*rope*) để tổ chức các đoạn dài.

Các cách này có thể cho cùng kết quả quan sát được nhưng **khác chi phí cấp phát, bộ nhớ và thời gian**. Một cách tối ưu hợp lệ phải giữ những tính chất mà API cam kết, kể cả thứ tự phần tử nếu phép nối không giao hoán.

Phân biệt thêm:

- **Bất biến:** API có thay đổi đối tượng đầu vào hay không?
- **Thuần:** kết quả có chỉ phụ thuộc vào đối số và có tránh tác dụng phụ quan sát được hay không?
- **Hiệu năng:** chi phí phụ thuộc vào kích thước dữ liệu thế nào?
- **Ngữ nghĩa lỗi:** khi đầu vào bất hợp lệ, có ném lỗi, trả `Result` hay bỏ qua?

Các câu hỏi này không được giải quyết đầy đủ chỉ bằng tên `Monoid` hoặc kiểu `combine`. Định luật đại số thường được phát biểu trong một **miền xác định và một quan hệ tương đương đã chọn**; cách xử lý lỗi và tác dụng phụ cần hợp đồng riêng.

## 5. Dùng luật để viết một fold tổng quát

Có Monoid, ta có thể cài đặt một hàm gấp không cần biết nội dung phép kết hợp:

~~~ts
function foldMap<A, M>(
  items: readonly A[],
  map: (item: A) => M,
  monoid: Monoid<M>
): M {
  return items.reduce(
    (acc, item) => monoid.combine(acc, map(item)),
    monoid.empty
  );
}

type Order = Readonly<{
  id: string;
  customerId: string;
  paid: boolean;
  amountVnd: bigint;
}>;

const orders: readonly Order[] = [
  { id: "O1", customerId: "An",  paid: true,  amountVnd: 150_000n },
  { id: "O2", customerId: "Lan", paid: false, amountVnd: 200_000n },
  { id: "O3", customerId: "An",  paid: true,  amountVnd: 75_000n },
  { id: "O4", customerId: "Lan", paid: true,  amountVnd: 90_000n }
];

const revenue = foldMap(
  orders,
  order => order.paid ? order.amountVnd : 0n,
  bigintAddition
);

console.log(revenue); // 315000n
console.log(foldMap([], (n: bigint) => n, bigintAddition)); // 0n
~~~

`foldMap` là một **API tổng quát**. Nó không tự bảo đảm phép kết hợp đúng luật; nó **giả định** `monoid` do người gọi cung cấp tuân thủ hợp đồng. Nhờ đó, cùng thuật toán có thể dùng cho cộng tiền, nối mã, hay kiểm tra logic.

Ở mức quy luật, nếu \(\diamond\) kết hợp và có đơn vị `e`, ta có:

\[
\operatorname{fold}([x_1,\dots,x_n]) =
e\diamond x_1\diamond\dots\diamond x_n.
\]

Với danh sách rỗng:

\[
\operatorname{fold}([])=e.
\]

Đặc biệt, nếu `xs` và `ys` là hai danh sách, thứ tự các phần tử được giữ, thì:

\[
\operatorname{fold}(xs \mathbin{+\!\!+} ys)
=
\operatorname{fold}(xs)\diamond\operatorname{fold}(ys).
\]

Luật này cho phép tổng hợp từng lô rồi **ghép kết quả của các lô**, miễn cách ghép giữ đúng thứ tự của dãy ban đầu.

### Cẩn thận: kết hợp khác giao hoán

\[
(a\diamond b)\diamond c = a\diamond(b\diamond c)
\]

không suy ra

\[
a\diamond b=b\diamond a.
\]

Ví dụ nối chuỗi có tính kết hợp nhưng không giao hoán: `"AB" + "CD"` khác `"CD" + "AB"`.

Vì vậy, **đổi cách nhóm** có thể hợp lệ với Monoid, còn **đảo thứ tự phần tử hoặc nhóm** thường đòi hỏi thêm tính giao hoán. Nếu xử lý song song rồi gộp kết quả theo thứ tự không xác định, không được chỉ viện dẫn luật kết hợp để khẳng định đầu ra giống hệt.

## 6. Khi cùng một ý nghĩa có nhiều cách cài đặt

Giả sử muốn thống kê số đơn đã thanh toán và doanh thu. Ta có thể định nghĩa một Monoid trên bản ghi thống kê:

~~~ts
type PaidStats = Readonly<{
  count: bigint;
  totalVnd: bigint;
}>;

const paidStatsMonoid: Monoid<PaidStats> = {
  empty: { count: 0n, totalVnd: 0n },
  combine: (a, b) => ({
    count: a.count + b.count,
    totalVnd: a.totalVnd + b.totalVnd
  })
};

const toPaidStats = (order: Order): PaidStats =>
  order.paid
    ? { count: 1n, totalVnd: order.amountVnd }
    : { count: 0n, totalVnd: 0n };

const stats = foldMap(orders, toPaidStats, paidStatsMonoid);

console.log(stats); // { count: 3n, totalVnd: 315000n }
~~~

Phân tích ba tầng ở ví dụ này:

| Tầng | Nội dung |
| --- | --- |
| Cấu trúc đại số | Cộng từng thành phần của cặp `(count, total)`; đơn vị là `(0, 0)`. |
| Giao diện API | `Monoid<PaidStats>`, `foldMap`, `toPaidStats`. |
| Cài đặt cụ thể | Tạo đối tượng `Readonly` mới khi `combine`, duyệt mảng bằng `reduce`. |

Đây là **Monoid tích**: nếu mỗi thành phần có Monoid, ta có thể kết hợp hai thành phần theo từng trường. Cấu trúc này giúp tính tổng và đếm trong một lượt duyệt mà không đưa các trách nhiệm nghiệp vụ không liên quan vào cùng bộ tích lũy.

Có thể hiện thực bằng mutation cục bộ để giảm cấp phát:

~~~ts
function summarizePaidImperative(
  input: readonly Order[]
): PaidStats {
  let count = 0n;
  let totalVnd = 0n;

  for (const order of input) {
    if (order.paid) {
      count += 1n;
      totalVnd += order.amountVnd;
    }
  }

  return { count, totalVnd };
}
~~~

Hai hàm cho **cùng kết quả theo giá trị** với đầu vào hợp lệ. Một hàm tận dụng Monoid và `foldMap` để hợp thành, hàm còn lại thay đổi các biến cục bộ; đây là **quyết định cài đặt**, không tự thay đổi luật cộng của bộ thống kê. Hàm thứ hai vẫn có thể thuần ở ranh giới vì không sửa đầu vào hoặc trạng thái bên ngoài.

### Readonly không tự tạo bất biến sâu

Trong TypeScript, `Readonly<T>` là ràng buộc ở thời điểm kiểm tra kiểu, không phải cơ chế đóng băng đối tượng tại runtime. Nếu `T` chứa `Map`, mảng hoặc đối tượng lồng nhau, một API trả `Readonly<T>` vẫn có thể làm rò trạng thái thay đổi được nếu có tham chiếu khác tới đối tượng ấy.

Chẳng hạn, dùng cùng một `Map` làm seed rồi gọi `set` trong `combine` có thể khiến kết quả của lần gấp sau phụ thuộc vào lần gấp trước. Một API “trông giống Monoid” nhưng có tác dụng phụ như vậy cần được xem xét riêng về luật, quan hệ tương đương và tính an toàn khi tái sử dụng.

## 7. Functor: tên `map` khác với luật của `map`

Một **Functor** mô tả cách ánh xạ hàm lên các giá trị trong một ngữ cảnh, với hai luật chính. Với một cấu trúc `F<A>`, phép `map` có hình dạng:

\[
\operatorname{map}:(A\to B)\to(F<A>\to F<B>).
\]

Các định luật là:

**Luật đồng nhất:**

\[
\operatorname{map}(\mathrm{id},fa)=fa.
\]

**Luật hợp thành:**

\[
\operatorname{map}(g,\operatorname{map}(f,fa))
=
\operatorname{map}(g\circ f,fa).
\]

Ở đây \(\mathrm{id}(x)=x\); \((g\circ f)(x)=g(f(x))\). Dấu bằng được hiểu theo **tương đương nội dung/quan sát của cấu trúc**, không bắt buộc hai lời gọi trả cùng một tham chiếu.

Ví dụ với mảng:

~~~ts
const xs = [1, 2, 3];

const id = <T>(x: T): T => x;
const double = (x: number): number => x * 2;
const asLabel = (x: number): string => "N" + x;

const identityResult = xs.map(id); // [1, 2, 3]
const successive = xs.map(double).map(asLabel);
const composed = xs.map(x => asLabel(double(x)));

console.log(successive); // ["N2", "N4", "N6"]
console.log(composed);   // ["N2", "N4", "N6"]
~~~

`Array.prototype.map` có hành vi phù hợp với các luật Functor trên mảng thông thường **khi các hàm ánh xạ thuần** và xét tương đương theo phần tử/cấu trúc thích hợp.

**Phản ví dụ:** ta có thể tự tạo một phương thức có tên `map` nhưng vi phạm luật:

~~~ts
function brokenMap<A, B>(
  input: readonly A[],
  f: (value: A) => B
): B[] {
  return input.map(f).reverse();
}

console.log(brokenMap([1, 2, 3], id)); // [3, 2, 1]
~~~

`brokenMap(xs, id)` đã đổi thứ tự nên **không bằng** `xs` theo ý nghĩa danh sách có thứ tự. API đúng tên và kiểu đầu ra vẫn chưa đủ để thành một Functor hợp luật.

### Tác dụng phụ làm thay đổi cách đánh giá luật

Nếu callback `f` ghi log, đọc đồng hồ hoặc sửa trạng thái, hai biểu thức trong luật hợp thành có thể có **thứ tự hoặc số lần quan sát tác dụng phụ khác nhau**. Vì vậy, các luật Functor thường được phát biểu với **hàm thuần** trong mô hình tương đương thích hợp. Không nên dùng luật như giấy phép viết lại mã có tác dụng phụ mà không xét hành vi thực thi.

## 8. Monad: API `flatMap` còn cần luật ghép phép tính

Đối với ngữ cảnh như mảng, **Monad** cho phép ghép những hàm có kết quả vẫn nằm trong ngữ cảnh đó. Thay vì chỉ ánh xạ `A → B`, phép liên kết có dạng:

\[
\operatorname{flatMap}:M<A>\times(A\to M<B>)\to M<B>.
\]

Monad thường được mô tả với `of` (hoặc `pure`/`return`) và `flatMap` (hoặc `bind`), theo ba luật:

1. **Đơn vị trái:** \(\operatorname{flatMap}(\operatorname{of}(a),f)=f(a)\).
2. **Đơn vị phải:** \(\operatorname{flatMap}(ma,\operatorname{of})=ma\).
3. **Kết hợp:** \(\operatorname{flatMap}(\operatorname{flatMap}(ma,f),g)=\operatorname{flatMap}(ma,x\mapsto\operatorname{flatMap}(f(x),g))\).

Mảng trong JavaScript có `flatMap`; lựa chọn `of(a) = [a]`:

~~~ts
const ofArray = <T>(value: T): T[] => [value];

const f = (n: number): number[] => [n, n + 1];
const g = (n: number): string[] => [String(n), String(n * 10)];

const leftIdentity = ofArray(2).flatMap(f); // [2, 3]
const direct = f(2);                        // [2, 3]

const ma = [1, 2];
const rightIdentity = ma.flatMap(ofArray);  // [1, 2]

const leftAssociate = ma.flatMap(f).flatMap(g);
const rightAssociate = ma.flatMap(
  n => f(n).flatMap(g)
);

console.log(leftIdentity); // [2, 3]
console.log(direct);       // [2, 3]
console.log(rightIdentity);// [1, 2]
console.log(leftAssociate);// ["1","10","2","20","2","20","3","30"]
console.log(rightAssociate);// Cùng dãy theo thứ tự tương ứng.
~~~

Ví dụ cho thấy hai cách nhóm `flatMap` tạo cùng một dãy kết quả khi các hàm tạo dãy thuần. **Có `flatMap` là dấu hiệu về giao diện**, còn việc thực sự là Monad phải xét các luật trên miền và ngữ nghĩa đã chọn. Không nên suy rằng mọi API trả `Promise`, `Result` hoặc `List` đều tự động hợp luật trong mọi cách cài đặt và mọi loại tác dụng phụ.

Cấu trúc **Functor** nhấn mạnh ánh xạ giữ ngữ cảnh; **Monad** nhấn mạnh ghép phép tính tiếp theo phụ thuộc vào giá trị trước. Chúng mô tả những cấu trúc và luật khác nhau, dù nhiều thư viện cùng cung cấp `map` và `flatMap` trong một API.

## 9. Kiểm tra định luật khác với kiểm tra chữ ký hàm

Trình kiểm tra kiểu có thể xác nhận `combine` trả lại đúng kiểu; nó không thể khẳng định tính kết hợp trên mọi đầu vào. Kiểm thử vì vậy cần có hai tầng: **kiểm thử ví dụ nghiệp vụ** và **kiểm thử các định luật**.

Ví dụ một tập kiểm thử hữu hạn đối với Monoid cộng `bigint`:

~~~ts
function checkMonoidOnSamples<T>(
  m: Monoid<T>,
  samples: readonly T[],
  equal: (a: T, b: T) => boolean
): boolean {
  for (const a of samples) {
    if (!equal(m.combine(m.empty, a), a)) return false;
    if (!equal(m.combine(a, m.empty), a)) return false;

    for (const b of samples) {
      for (const c of samples) {
        const left = m.combine(m.combine(a, b), c);
        const right = m.combine(a, m.combine(b, c));
        if (!equal(left, right)) return false;
      }
    }
  }
  return true;
}

console.log(
  checkMonoidOnSamples(
    bigintAddition,
    [-10n, 0n, 1n, 7n, 100n],
    (a, b) => a === b
  )
); // true

console.log(
  checkMonoidOnSamples(
    misleadingAddition,
    [0n, 1n, 7n],
    (a, b) => a === b
  )
); // false
~~~

Đây là **kiểm tra bằng mẫu**, không phải chứng minh toán học cho toàn bộ miền `bigint`. Có thể dùng *property-based testing* để sinh đa dạng dữ liệu và tìm phản ví dụ, nhưng bộ kiểm thử dù lớn vẫn cần dựa trên hợp đồng và lý luận về miền giá trị.

Đối với `PaidStats`, hai đối tượng khác tham chiếu nhưng cùng trường nên được xem là bằng nhau theo giá trị:

~~~ts
const equalStats = (a: PaidStats, b: PaidStats): boolean =>
  a.count === b.count && a.totalVnd === b.totalVnd;

const sampleStats: PaidStats[] = [
  { count: 0n, totalVnd: 0n },
  { count: 1n, totalVnd: 5n },
  { count: 2n, totalVnd: 12n }
];

console.log(
  checkMonoidOnSamples(
    paidStatsMonoid,
    sampleStats,
    equalStats
  )
); // true
~~~

Nếu dùng `===` để so sánh hai đối tượng `PaidStats`, ta đang kiểm tra **đồng nhất tham chiếu**, không phải luật theo giá trị. Định nghĩa quan hệ tương đương là phần quan trọng của việc đánh giá định luật.

## 10. Những tình huống nhìn đúng API nhưng sai về cấu trúc

### 10.1. Tính toán trung bình bằng phép “ghép trung bình”

~~~ts
const combineAverage = (a: number, b: number): number =>
  (a + b) / 2;

console.log(combineAverage(combineAverage(2, 4), 10)); // 6.5
console.log(combineAverage(2, combineAverage(4, 10))); // 4.5
~~~

Hai kết quả khác nhau vì phép này **không kết hợp**. Nó không phù hợp làm toán tử tổng hợp Monoid trên giá trị trung bình đơn lẻ. Giải pháp là lưu **tổng và số lượng**, kết hợp từng thành phần theo phép cộng rồi chia ở cuối, như `PaidStats` ở mục 6.

### 10.2. Dùng phần tử đơn vị sai miền

Nếu bài toán tìm `max` trên các số nguyên âm và dùng seed `0`, danh sách `[-8, -3]` sẽ trả `0`, dù `0` không thuộc tập và không phải cực đại thực tế. Có thể dùng kiểu tùy chọn như `number | null` để biểu diễn trường hợp rỗng, hoặc chọn giá trị đơn vị phù hợp sau khi xác định **chính xác miền dữ liệu**.

### 10.3. Cài đặt có tác dụng phụ

~~~ts
let calls = 0;

const countingCombine: Monoid<bigint> = {
  empty: 0n,
  combine: (a, b) => {
    calls++;
    return a + b;
  }
};
~~~

Về **giá trị số trả về**, phép cộng vẫn kết hợp. Nhưng việc đếm số lần gọi là tác dụng phụ quan sát được. Nếu thay đổi cách nhóm hoặc dùng tối ưu giảm bớt lời gọi trong một ngữ cảnh khác, hành vi phụ có thể khác. Vì vậy, một hợp đồng cho phép biến đổi đại số cần nói rõ **giả định về tính thuần và tác dụng phụ**, hoặc đưa tác dụng phụ vào mô hình ngữ nghĩa một cách tường minh.

### 10.4. Cấu trúc dữ liệu thay đổi được và seed dùng chung

~~~ts
const shared: string[] = [];

const unsafeArrayConcat: Monoid<string[]> = {
  empty: shared,
  combine: (a, b) => {
    a.push(...b);
    return a;
  }
};

const first = foldMap(["A"], x => [x], unsafeArrayConcat);
const second = foldMap([], x => [x], unsafeArrayConcat);

console.log(first);  // ["A"]
console.log(second); // ["A"] - bị ảnh hưởng từ lần gọi trước.
~~~

Hành vi này làm lộ mutation qua cùng một seed; `empty` không còn là giá trị trung lập ổn định giữa những lần sử dụng. Các đẳng thức đại số có thể bị vô hiệu khi quan sát theo trạng thái hoặc khi hai biến trỏ tới cùng một đối tượng. Đối với danh sách, cài đặt an toàn về mặt bất biến có thể dùng `readonly T[]` và `[...a, ...b]`, hoặc một cấu trúc dữ liệu bền vững (*persistent data structure*).

## 11. Khi thiết kế thư viện hoặc module, nên đặt luật ở đâu?

Một thiết kế rõ ràng có thể tách thành ba phần về mặt khái niệm:

**Định nghĩa hợp đồng.** Mô tả các luật bằng tài liệu, tên và mô hình kiểu. Ví dụ: `combine` phải kết hợp và `empty` phải là đơn vị hai phía theo quan hệ bằng nhau theo giá trị.

**Các cài đặt theo miền.** Cung cấp `bigintAddition`, `stringConcat`, `paidStatsMonoid` với ngữ nghĩa được đặt tên rõ; ghi lại chính sách về `null`, lỗi, thay đổi trạng thái và độ lớn dữ liệu.

**Các thuật toán dùng hợp đồng.** Viết `foldMap` và phép tổng hợp theo lô dựa trên luật, không dựa trên chi tiết lưu trữ bên trong từng cài đặt. Điều này giúp thay một cài đặt khác mà không phải viết lại mọi thuật toán, miễn cài đặt mới giữ đúng các bảo đảm mà người dùng API trông đợi.

Không phải dự án nào cũng cần tạo một interface `Monoid` tổng quát. Nếu chỉ có một phép cộng tiền, một hàm `sumAmounts` thuần và tài liệu về tập rỗng có thể là lựa chọn dễ bảo trì hơn. Lợi ích của cấu trúc đại số xuất hiện rõ khi **nhiều phép tính thực sự dùng chung luật**, cần ghép nhóm hay tổng quát hóa có chủ đích.

### Quy trình đánh giá một API mới

1. **Xác định miền và quan hệ tương đương:** giá trị nào hợp lệ, hai kết quả được xem là “bằng nhau” như thế nào?
2. **Liệt kê phép toán và định luật:** luật nào bắt buộc; đâu chỉ là tên phương thức hoặc hành vi dự kiến?
3. **Kiểm tra cách cài đặt:** có mutation, I/O, sai số số học, trường hợp rỗng hoặc lỗi làm thay đổi ý nghĩa không?
4. **Viết phản ví dụ và kiểm thử luật:** tập rỗng, một phần tử, nhiều phần tử, giá trị biên, các thứ tự nhóm khác nhau.
5. **Chỉ áp dụng phép viết lại được luật cho phép:** kết hợp cho đổi nhóm; giao hoán mới cho đổi thứ tự; tính thuần cho suy luận bằng thay thế biểu thức.
6. **Đo chi phí thực tế:** luật đại số không nói hàm đã có độ phức tạp thời gian hay bộ nhớ tối ưu.

## 12. Bài tập vận dụng

**Bài 1 — ba tầng.** Một thư viện có hàm `merge(a, b)` nối hai danh sách, lớp `ListMerger` và cài đặt dùng mảng. Hãy chỉ ra phần nào là cấu trúc đại số, phần nào là API và phần nào là cách hiện thực. Có cần thay đổi định luật nếu chuyển từ mảng sang rope không?

**Bài 2 — tìm phản ví dụ.** Xét `combine(a, b) = a - b`, `empty = 0`. Chứng minh bằng các giá trị cụ thể rằng interface `Monoid<number>` không đủ làm phép trừ thành Monoid.

**Bài 3 — Functor hợp luật.** Một lớp `Box<T>` có phương thức `map` luôn trả `Box(f(value))` và không thay đổi đầu vào. Hãy phát biểu hai luật cần kiểm tra. Nếu `map(identity)` luôn tự cộng thêm `1` cho giá trị số, luật nào bị vi phạm?

**Bài 4 — ghép báo cáo theo lô.** Với `PaidStats` và `paidStatsMonoid`, tính thống kê của hai nửa `orders` rồi ghép bằng `combine`. Vì sao tổng và số lượng phải giống cách fold toàn bộ danh sách? Điều gì cần chú ý nếu phép kết hợp là nối chuỗi theo thứ tự?

**Bài 5 — Monad.** Cho `ofArray(a) = [a]` và `flatMap` trên mảng. Hãy đối chiếu luật đơn vị trái, đơn vị phải và kết hợp với `f(n) = [n, n + 1]`. Việc phương thức có tên `flatMap` đã đủ làm một cấu trúc khác thành Monad chưa?

**Bài 6 — luật và thực thi.** Một phép cộng tiền dùng `number` có thể đổi cách nhóm không gây sai khác trong mọi trường hợp không? Nếu không, hãy nêu một lựa chọn biểu diễn phù hợp hơn khi yêu cầu tổng chính xác số tiền nguyên và phân biệt yêu cầu toán học với yêu cầu hiệu năng.

**Gợi ý đối chiếu:** Bài 1: nối danh sách với tính kết hợp và đơn vị rỗng là cấu trúc; `merge`/`ListMerger` là giao diện; mảng hoặc rope là cài đặt. Bài 2: `(10-4)-2=4` nhưng `10-(4-2)=8`; đồng thời `a-0=a` nhưng `0-a` không bằng `a` nói chung. Bài 3: đồng nhất và hợp thành; cách cộng `1` phá luật đồng nhất. Bài 4: phép cộng từng thành phần là kết hợp và có đơn vị; nối chuỗi cần giữ đúng thứ tự. Bài 5: ba luật Monad phải kiểm theo hành vi, tên API không đủ. Bài 6: `number` có làm tròn; `bigint` cho tiền nguyên là một lựa chọn khi miền và khả năng tích hợp cho phép.

---

**Ghi nhớ:** **Cấu trúc đại số là phép toán cùng định luật; API là cách gọi và hợp đồng; cài đặt là cách thực thi.** TypeScript có thể kiểm tra hình dạng API nhưng không tự chứng minh các định luật Semigroup, Monoid, Functor hay Monad. Muốn tận dụng khả năng ghép nhóm, tái cấu trúc và tái sử dụng một cách an toàn, phải xác định miền dữ liệu, quan hệ tương đương, các luật thực sự đúng và các tác dụng phụ hoặc sai số có thể làm đổi hành vi quan sát được.
