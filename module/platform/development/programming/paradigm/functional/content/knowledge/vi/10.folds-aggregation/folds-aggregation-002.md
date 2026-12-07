# Gấp trái, gấp phải và hướng kết hợp phần tử

## Mục tiêu học tập

Trong lập trình hàm (Functional Programming), **fold** là cách biến một cấu trúc chứa nhiều phần tử thành một kết quả bằng cách lặp lại một phép kết hợp. Sau bài này, người học có thể:

- Diễn giải chính xác **gấp trái** (`foldLeft`, `foldl`) và **gấp phải** (`foldRight`, `foldr`), bao gồm giá trị khởi tạo và thứ tự truyền đối số.
- Viết và đọc biểu thức ngoặc lồng nhau để thấy **hướng kết hợp phần tử**.
- Xác định khi nào hai hướng fold cho cùng kết quả và khi nào khác nhau, nhất là với phép trừ, ghép chuỗi và số thực dấu phẩy động.
- Dùng `reduce` và `reduceRight` trong JavaScript/TypeScript để tính toán thuần, tích lũy trạng thái và dựng cấu trúc lồng nhau.
- Phân biệt **hướng gấp** với **thứ tự thực thi** và **đánh giá lười**, từ đó chọn cách fold phù hợp với dữ liệu và ràng buộc thực tế.

## 1. Fold là gì và vì sao phải quan tâm đến hướng gấp?

Cho danh sách `[x1, x2, x3]`, một giá trị khởi tạo `z` và một hàm kết hợp `f`. Fold lần lượt tiêu thụ các phần tử để tạo ra một giá trị mới: tổng tiền, số lượng, bản đồ tần suất, chuỗi văn bản, danh sách mới, cây cú pháp hoặc một đối tượng kết quả. Khác với vòng lặp sửa một biến dùng chung, ta có thể mô tả fold như việc **truyền giá trị tích lũy** từ bước này sang bước khác.

Tuy nhiên, câu “kết hợp các phần tử” chưa đủ: **bắt đầu ghép ở phía trái hay phía phải?** Với phép toán không có tính kết hợp, hai cách đặt ngoặc có thể cho kết quả khác nhau. Với cấu trúc lồng nhau, hướng fold còn quyết định hình dạng cấu trúc được tạo ra.

Ta dùng hai định nghĩa toán học sau, trong đó `z` là giá trị cơ sở (*seed* hoặc *initial value*):

```text
foldl f z [x1, x2, x3] = f(f(f(z, x1), x2), x3)

foldr g z [x1, x2, x3] = g(x1, g(x2, g(x3, z)))
```

Điểm cần chú ý:

- **Fold trái:** bước kế tiếp nhận **kết quả tích lũy trước đó ở đối số thứ nhất** rồi nhận phần tử mới ở đối số thứ hai.
- **Fold phải:** bước kết hợp nhận **phần tử hiện tại ở đối số thứ nhất** và **kết quả của phần bên phải ở đối số thứ hai**.
- Cả hai trả về `z` khi danh sách rỗng. Điều này giúp định nghĩa fold cho mọi số phần tử và làm rõ hành vi ở biên.

## 2. Gấp trái (`foldl`): tích lũy từ đầu danh sách

Gấp trái lần lượt hình thành giá trị tích lũy sau khi xử lý phần tử đầu, hai phần tử đầu, ba phần tử đầu, v.v. Có thể đọc công thức:

```text
foldl f z []           = z
foldl f z (x : xs)     = foldl f (f z x) xs
```

Đây là ký pháp danh sách quen thuộc trong Haskell: `x : xs` nghĩa là phần tử đầu `x` cùng phần đuôi `xs`. Công thức nói rằng khi đã kết hợp `z` với `x`, ta tiếp tục gấp phần còn lại bằng tích lũy mới.

Lấy phép trừ làm ví dụ, bắt đầu từ `0`:

```text
foldl (-) 0 [1, 2, 3]
= ((0 - 1) - 2) - 3
= -6
```

| Bước | Phần tử sắp xử lý | Tích lũy sau bước |
| --- | ---: | ---: |
| Khởi tạo | — | `0` |
| 1 | `1` | `0 - 1 = -1` |
| 2 | `2` | `-1 - 2 = -3` |
| 3 | `3` | `-3 - 3 = -6` |

Đối với nhiều bài toán nghiệp vụ như tính tổng hóa đơn, đếm sự kiện hay duy trì một tập thống kê, gấp trái tự nhiên vì giá trị tích lũy mô tả **những gì đã xử lý tới thời điểm hiện tại**.

## 3. Gấp phải (`foldr`): kết hợp phần tử với kết quả phía sau

Gấp phải được xác định theo cấu trúc danh sách:

```text
foldr g z []           = z
foldr g z (x : xs)     = g x (foldr g z xs)
```

Với phép trừ và danh sách `[1, 2, 3]`:

```text
foldr (-) 0 [1, 2, 3]
= 1 - (2 - (3 - 0))
= 1 - (2 - 3)
= 2
```

Ta có thể hình dung hình dạng biểu thức của hai fold:

```text
GẤP TRÁI                           GẤP PHẢI

        (-)                         (-)
       /   \                       /   \
     (-)    3                     1    (-)
    /   \                            /   \
  (-)    2                          2    (-)
 /   \                                   /   \
0     1                                 3     0

((0 - 1) - 2) - 3              1 - (2 - (3 - 0))
```

Mặc dù cả hai đều dùng cùng ba phần tử theo thứ tự của danh sách, **cấu trúc ngoặc khác nhau**. Hướng gấp biểu diễn một cấu trúc phụ thuộc; với ngôn ngữ đánh giá nghiêm ngặt, việc thực thi callback còn phụ thuộc cách triển khai fold. Ta sẽ phân biệt hai khái niệm này ở phần sau.

## 4. Hiện thực trong TypeScript: `reduce` và `reduceRight`

JavaScript có sẵn `Array.prototype.reduce()` và `Array.prototype.reduceRight()`. Ta xây hai hàm bọc để nhìn rõ chữ ký giống với định nghĩa FP:

```ts
function foldLeft<A, B>(
  items: readonly A[],
  seed: B,
  step: (acc: B, item: A) => B,
): B {
  return items.reduce<B>((acc, item) => step(acc, item), seed);
}

function foldRight<A, B>(
  items: readonly A[],
  seed: B,
  step: (item: A, acc: B) => B,
): B {
  return items.reduceRight<B>((acc, item) => step(item, acc), seed);
}

const values = [1, 2, 3];

const left = foldLeft(values, 0, (acc, item) => acc - item);
// -6: ((0 - 1) - 2) - 3

const right = foldRight(values, 0, (item, acc) => item - acc);
// 2: 1 - (2 - (3 - 0))
```

Chữ ký trừu tượng tương ứng:

```text
foldLeft  : (B, A) -> B,  B, List<A> -> B
foldRight : (A, B) -> B,  B, List<A> -> B
```

`A` là kiểu của từng phần tử; `B` là kiểu tích lũy/kết quả. Chúng **không bắt buộc là cùng một kiểu**. Ví dụ, ta có thể gấp các dòng đơn hàng (`A`) thành một báo cáo (`B`).

**Một khác biệt API rất dễ nhầm:** callback JavaScript của **cả** `reduce` và `reduceRight` đều đặt `accumulator` ở vị trí đầu tiên, `currentValue` ở vị trí thứ hai. Trong khi đó, cách viết toán học của `foldr` thường đặt **phần tử** trước và **kết quả đuôi** sau. Bởi vậy hàm `foldRight` phía trên cố ý đảo vị trí khi chuyển lời gọi `step(item, acc)`:

```ts
values.reduce((acc, item) => acc - item, 0);       // -6
values.reduceRight((acc, item) => item - acc, 0); //  2

// Dùng cùng thân callback này lại là một phép tính khác:
values.reduceRight((acc, item) => acc - item, 0); // -6
// Lần lượt: 0 - 3 = -3; -3 - 2 = -5; -5 - 1 = -6.
```

Kết quả của ví dụ cuối tình cờ bằng gấp trái ở ví dụ trên vì phép trừ liên tiếp từ `0` thành `-(1+2+3)`. **Không được suy ra hai callback tương đương với mọi phép toán hoặc mọi seed.**

### 4.1. Danh sách rỗng và giá trị khởi tạo

```ts
foldLeft<number, number>([], 100, (a, x) => a + x);  // 100
foldRight<number, number>([], 100, (x, a) => x + a); // 100
```

Nếu bỏ `initialValue` khi dùng trực tiếp `reduce`/`reduceRight`, API JavaScript tự lấy một phần tử làm tích lũy ban đầu. Với mảng rỗng, cả hai sẽ ném `TypeError`. Việc **truyền seed tường minh** giúp kết quả ở trường hợp rỗng được định nghĩa rõ; đồng thời cho phép kiểu tích lũy khác kiểu phần tử.

## 5. Vì sao hướng gấp có lúc quan trọng, có lúc không?

### 5.1. Tính kết hợp (*associativity*) là yếu tố then chốt

Một phép toán `⊕` có **tính kết hợp** nếu:

```text
(a ⊕ b) ⊕ c = a ⊕ (b ⊕ c)
```

Nếu `⊕` có tính kết hợp và `e` là **phần tử đơn vị** ở cả hai phía (`e ⊕ x = x` và `x ⊕ e = x`), thì khi dùng cùng danh sách, cùng phép toán thuần `⊕` và seed `e`, gấp trái và gấp phải cho cùng kết quả theo nghĩa toán học:

```text
foldl (⊕) e [a, b, c] = ((e ⊕ a) ⊕ b) ⊕ c
foldr (⊕) e [a, b, c] = a ⊕ (b ⊕ (c ⊕ e))
```

Ví dụ điển hình là cộng số nguyên trong miền không tràn, nhân số nguyên phù hợp, hoặc nối chuỗi. **Không cần phép toán có tính giao hoán** (`a ⊕ b = b ⊕ a`): nối chuỗi theo thứ tự `"A" + "B"` khác `"B" + "A"`, nhưng vẫn có tính kết hợp.

```ts
foldLeft(["a", "b", "c"], "", (acc, x) => acc + x);   // "abc"
foldRight(["a", "b", "c"], "", (x, acc) => x + acc); // "abc"
```

Ngược lại, phép trừ và phép chia nhìn chung **không kết hợp**, do đó hướng đặt ngoặc ảnh hưởng trực tiếp đến giá trị. Bên cạnh kết quả, các phép dựng cấu trúc như tạo cây hoặc danh sách liên kết có thể biểu diễn khác nhau dù cùng duyệt các phần tử ban đầu.

### 5.2. Cẩn trọng với số thực trên máy tính

Phép cộng số thực theo toán học có tính kết hợp, nhưng cộng số **IEEE 754** có thể làm tròn sau mỗi phép tính. Vì vậy, đổi thứ tự đặt ngoặc có thể làm thay đổi kết quả trên JavaScript:

```ts
const amounts = [1e16, -1e16, 1];

foldLeft(amounts, 0, (acc, x) => acc + x);   // 1
foldRight(amounts, 0, (x, acc) => x + acc); // 0
```

Với dữ liệu tiền, thường nên dùng số nguyên trong đơn vị nhỏ nhất ở miền giá trị an toàn, `BigInt` trong trường hợp thích hợp hoặc kiểu decimal chuyên dụng; quy định riêng về làm tròn vẫn phải rõ ràng. Khi triển khai tính toán song song hoặc thay đổi hướng fold, không nên giả định kết quả số thực dấu phẩy động luôn bất biến.

### 5.3. Tác dụng phụ có thể làm khác cả hành vi quan sát được

`reduce` duyệt callback từ đầu sang cuối; `reduceRight` duyệt từ cuối về đầu. Nếu callback in log, cập nhật biến ngoài hoặc gọi API, những tác dụng phụ ấy diễn ra theo thứ tự khác nhau:

```ts
const leftOrder: number[] = [];
const rightOrder: number[] = [];

[1, 2, 3].reduce((acc, x) => {
  leftOrder.push(x);
  return acc + x;
}, 0);

[1, 2, 3].reduceRight((acc, x) => {
  rightOrder.push(x);
  return acc + x;
}, 0);

// leftOrder  = [1, 2, 3]
// rightOrder = [3, 2, 1]
```

Ví dụ này cố tình dùng tác dụng phụ để **quan sát thứ tự callback**. Trong tính toán lõi theo FP, hãy ưu tiên callback thuần và trả về giá trị tích lũy mới. Nếu cần I/O, nên điều phối riêng, đồng thời xác định rõ thứ tự thực hiện thay vì phụ thuộc ngẫu nhiên vào cách triển khai fold.

## 6. Ứng dụng gấp trái: báo cáo thống kê bằng dữ liệu bất biến

Giả sử ta cần tính tổng số sản phẩm và tổng giá trị trước giảm của một giỏ hàng. Ta có thể gấp các dòng hàng thành một báo cáo mà không sửa mảng đầu vào hay đối tượng tích lũy cũ:

```ts
type Line = Readonly<{
  sku: string;
  quantity: number;
  unitPriceVnd: number;
}>;

type Summary = Readonly<{
  lineCount: number;
  units: number;
  subtotalVnd: number;
}>;

const lines: readonly Line[] = [
  { sku: "BOOK", quantity: 2, unitPriceVnd: 120_000 },
  { sku: "PEN", quantity: 3, unitPriceVnd: 10_000 },
];

const summary = foldLeft<Line, Summary>(
  lines,
  { lineCount: 0, units: 0, subtotalVnd: 0 },
  (acc, line) => ({
    lineCount: acc.lineCount + 1,
    units: acc.units + line.quantity,
    subtotalVnd: acc.subtotalVnd + line.quantity * line.unitPriceVnd,
  }),
);

// summary = { lineCount: 2, units: 5, subtotalVnd: 270000 }
```

Ở từng bước, `acc` là ảnh chụp của số liệu đã xử lý. Phép biến đổi cho ra một `Summary` mới, nên hàm tính toán không gây tác dụng phụ đối với đầu vào hay môi trường. Bài toán này không cần fold phải: tính tổng và số lượng có thể biểu diễn dễ hiểu bằng gấp trái, còn seed định nghĩa báo cáo của giỏ trống.

Nếu một pipeline `lines.map(lineTotal).reduce(...)` chỉ dùng để tính tổng, có thể kết hợp biến đổi và tích lũy trong một fold nhằm tránh tạo mảng trung gian. Điều này là một lựa chọn hiệu năng và diễn đạt; `map` trước rồi `reduce` cũng hoàn toàn hợp lệ khi rõ nghĩa hơn.

## 7. Ứng dụng gấp phải: giữ cấu trúc danh sách và tạo biểu thức lồng nhau

### 7.1. Xây dựng danh sách liên kết

Với danh sách liên kết bất biến, thao tác `cons(head, tail)` tạo nút mới ở **đầu** danh sách. Gấp phải rất tự nhiên: tạo phần đuôi trước, sau đó ghép phần tử hiện tại vào đầu phần đuôi ấy.

```ts
type List<T> =
  | Readonly<{ kind: "nil" }>
  | Readonly<{ kind: "cons"; head: T; tail: List<T> }>;

const nil: List<never> = { kind: "nil" };

function fromArray<T>(values: readonly T[]): List<T> {
  return foldRight<T, List<T>>(
    values,
    nil,
    (head, tail) => ({ kind: "cons", head, tail }),
  );
}

const linked = fromArray([1, 2, 3]);
// cons(1, cons(2, cons(3, nil)))

const reversed = foldLeft<number, List<number>>(
  [1, 2, 3],
  nil,
  (tail, head) => ({ kind: "cons", head, tail }),
);
// cons(3, cons(2, cons(1, nil)))
```

Hai ví dụ chỉ khác hướng fold. Với thao tác *thêm vào đầu*, fold phải giữ nguyên thứ tự phần tử, còn fold trái tạo danh sách đảo ngược. Mỗi lần `cons` chỉ cấp phát một nút: tổng công việc tuyến tính theo số phần tử. Trong JavaScript, dùng `[head, ...tail]` ở từng bước thay cho danh sách liên kết có thể phải sao chép nhiều phần tử, dẫn đến chi phí bậc hai; không nên mặc định hai biểu diễn có cùng hiệu năng.

### 7.2. Dựng các lớp bao lồng nhau

```ts
const labels = ["A", "B", "C"];

const rightNested = foldRight(
  labels,
  "END",
  (label, inner) => `${label}(${inner})`,
);
// "A(B(C(END)))"

const leftNested = foldLeft(
  labels,
  "BEGIN",
  (inner, label) => `${label}(${inner})`,
);
// "C(B(A(BEGIN)))"
```

Ở đây kết quả là **cấu trúc lồng nhau**, không phải chỉ một con số. Gấp phải thường phù hợp khi phần tử đầu phải bao quanh kết quả của phần đuôi (xây dựng cây, biểu thức, hàm hợp thành hoặc middleware có thứ tự lồng ghép xác định). Gấp trái phù hợp khi mỗi phần tử mới tiếp tục mở rộng giá trị đã tích lũy ở phía trước. Khi tích hợp middleware, phải kiểm tra thứ tự **đăng ký** và **thực thi** vì chúng có thể ngược nhau khi các hàm được bọc lồng nhau.

## 8. Hướng gấp khác với chiến lược đánh giá

Đây là điểm đặc biệt quan trọng trong tư duy FP ở mức **mô hình ngôn ngữ**: *hình dạng biểu thức* và *thời điểm tính biểu thức* không phải cùng một điều.

### 8.1. Trong JavaScript/TypeScript: đánh giá nghiêm ngặt

`Array.reduce()` và `Array.reduceRight()` xử lý các phần tử mảng hữu hạn theo thứ tự duyệt tương ứng. Với callback thông thường, `reduceRight` chạy lần lượt từ phần tử cuối về đầu; nó **không** trì hoãn tính toàn bộ phần bên phải dưới dạng một biểu thức có thể bỏ qua. Do đó:

- `reduceRight` không tự dừng khi phần tử đầu tiên đã đủ để xác định kết quả.
- Nó không nhận danh sách vô hạn vì mảng JavaScript là cấu trúc hữu hạn.
- Đối với mảng, cả `reduce` và `reduceRight` thực thi lặp trong API thư viện; chúng không tự yêu cầu phải viết hàm đệ quy trong chương trình của người dùng.

### 8.2. Trong ngôn ngữ có đánh giá lười: `foldr` có thêm khả năng

Với danh sách lười như trong Haskell, công thức `foldr g z (x:xs) = g x (foldr g z xs)` có thể trì hoãn việc tính phần đuôi. Nếu hàm `g` không cần đối số thứ hai để quyết định kết quả, chương trình có thể chỉ tiêu thụ một phần danh sách.

```haskell
-- Đây là Haskell, không phải JavaScript.
foldr (||) False (True : repeat False)  -- True

take 3 (foldr (:) [] [1..])           -- [1,2,3]
```

Ví dụ đầu có thể trả `True` mà không phải duyệt hết chuỗi `False` vô hạn: toán tử `||` không cần tính vế phải khi vế trái đã `True`. Ví dụ sau chỉ lấy ba phần tử đầu của kết quả lười. Đây là ưu điểm của **fold phải kết hợp với tính lười và hàm kết hợp thích hợp**, không phải đặc tính chung của mọi `reduceRight`.

Ngược lại, `foldl` cần đi qua toàn bộ danh sách để tạo tích lũy cuối cùng, nên không trả được một kết quả hoàn chỉnh khi đầu vào là danh sách vô hạn. Trong Haskell, `foldl` lười còn có thể tích lũy các biểu thức chưa tính (*thunk*) và dùng nhiều bộ nhớ; `foldl'` trong `Data.List` buộc tính tích lũy ở mỗi bước để hạn chế vấn đề này. Chọn `foldl'` để tính tổng dữ liệu hữu hạn lớn thường phù hợp hơn `foldl` thông thường.

Trong các ngôn ngữ strict, nếu muốn xử lý luồng theo yêu cầu hoặc dừng sớm, hãy dùng API dành cho iterator/stream hoặc một fold hỗ trợ điều kiện dừng. Đừng coi việc đổi từ `reduce` sang `reduceRight` là đã có tính lười.

## 9. Hiệu năng, độ sâu ngăn xếp và khả năng song song

| Đặc tính | Fold trái | Fold phải | Lưu ý thực hành |
| --- | --- | --- | --- |
| Hướng tích lũy | Từ đầu về cuối | Từ cuối về đầu đối với `reduceRight` | Hướng diễn đạt cấu trúc kết hợp; trong ngôn ngữ lười, thứ tự tính có thể tinh tế hơn |
| Mảng hữu hạn với `reduce`/`reduceRight` | Thường `O(n)` lần gọi callback | Thường `O(n)` lần gọi callback | Chi phí mỗi callback có thể thay đổi tổng độ phức tạp |
| Tích lũy số liệu | Tự nhiên để cập nhật báo cáo qua từng phần tử | Có thể làm nếu phép toán phù hợp | Ưu tiên cách viết rõ quy tắc nghiệp vụ |
| Dựng danh sách bằng `cons` đầu danh sách | Dễ đảo thứ tự | Giữ thứ tự nguồn | Không đánh đồng `cons` với trải mảng `...` |
| Đệ quy tự viết | Có thể tối ưu bằng vòng lặp/tail recursion tùy runtime | Bản đệ quy trực tiếp có thể tăng độ sâu stack | JavaScript không nên dựa vào tối ưu đệ quy đuôi phổ quát |
| Dữ liệu vô hạn trong mô hình lười | Không thể lấy kết quả fold tổng quát nếu phải duyệt hết | Có thể tạo kết quả từng phần với hàm phù hợp | Không áp dụng trực tiếp cho `Array.reduceRight` |

Với phép kết hợp **thuần, có tính kết hợp và phần tử đơn vị đúng**, có thể thay đổi cách đặt ngoặc để triển khai phép tổng hợp theo cây hoặc song song, miễn là **giữ nguyên thứ tự các phần tử khi phép toán không giao hoán**. Các phép cộng floating-point, phép trừ, việc gọi hàm có tác dụng phụ hoặc thao tác xây cấu trúc phụ thuộc ngoặc cần được xem xét riêng.

Độ phức tạp của fold còn phụ thuộc thao tác tích lũy: cộng một số thường tốn thời gian hằng số trên một mô hình số cố định; nhưng nối chuỗi dài hoặc sao chép cả một mảng ở mỗi bước có thể làm tổng thời gian và lượng cấp phát tăng đáng kể. Hướng fold một mình không quyết định hiệu năng.

## 10. Cách chọn fold trong thiết kế phần mềm

Khi cần biến đổi một danh sách thành một kết quả, hãy xác định **kiểu kết quả**, **giá trị của đầu vào rỗng**, **ý nghĩa của bước kết hợp**, rồi mới chọn hướng gấp:

| Nhu cầu | Gợi ý | Lý do |
| --- | --- | --- |
| Tính tổng, đếm, thống kê hóa đơn | `foldLeft` hoặc `reduce` | Tích lũy một báo cáo có ý nghĩa theo từng bước |
| Giữ thứ tự khi tạo danh sách liên kết bằng `cons` | `foldRight` | Kết hợp phần tử với phần đuôi đã xây |
| Xây AST, bộ xử lý hoặc wrapper lồng nhau | Chọn hướng theo hình dạng ngoặc mong muốn | Thứ tự lồng ghép ảnh hưởng trực tiếp đến cấu trúc |
| Gộp bằng phép toán không kết hợp | Vẽ rõ biểu thức có ngoặc rồi mới code | Hai hướng có thể cho đáp án khác nhau |
| Mong dừng sớm hoặc xử lý dữ liệu không giới hạn | Iterator/stream hoặc fold lười có kiểm soát | `Array.reduceRight` không giải quyết nhu cầu này |
| Gom dữ liệu lớn và muốn xử lý song song | Kiểm tra tính kết hợp, seed và tác dụng phụ | Đổi nhóm phép toán có thể thay đổi nghĩa hoặc kết quả số thực |

Đừng dùng fold khi một vòng lặp đơn giản dễ hiểu hơn, đặc biệt nếu cần dừng giữa chừng, xử lý ngoại lệ theo từng bước hoặc cập nhật trạng thái bên ngoài theo thứ tự bắt buộc. Trong thiết kế FP, giá trị lớn nhất của fold là **mô hình hóa phép tích lũy rõ ràng và dễ suy luận**, chứ không phải thay thế mọi vòng lặp bằng một lời gọi hàm.

## 11. Lỗi thường gặp và cách tự kiểm tra

1. **Nhầm hướng duyệt với đối số của callback.** `reduceRight((acc, x) => ...)` vẫn nhận `acc` trước, mặc dù cách định nghĩa toán học của `foldr` thường đặt `x` trước. Luôn viết rõ hai tham số.
2. **Cho rằng fold trái/phải luôn bằng nhau.** Chỉ suy ra tính tương đương khi điều kiện về phép toán, seed, kiểu dữ liệu và tác dụng phụ được thỏa mãn.
3. **Nhầm tính kết hợp với tính giao hoán.** Nối chuỗi có tính kết hợp nhưng thứ tự hai chuỗi vẫn quan trọng.
4. **Bỏ seed dù có đầu vào rỗng.** Mảng rỗng với `reduce` hoặc `reduceRight` không truyền seed sẽ gây lỗi.
5. **Trông chờ `reduceRight` tự đánh giá lười.** Đây là API lặp eager của JavaScript, không tương đương `foldr` trên danh sách lười của Haskell.
6. **Dùng callback có tác dụng phụ rồi thay đổi hướng fold.** Kết quả số học có thể không đổi nhưng log, I/O và trạng thái ngoài có thể đổi thứ tự.
7. **Sao chép toàn bộ cấu trúc tích lũy trong mỗi bước mà không xét chi phí.** Một fold có `O(n)` bước không đồng nghĩa tổng chi phí `O(n)`.

### Bài tập ngắn

**Bài 1.** Tính bằng tay hai biểu thức `foldl (-) 0 [2, 3, 4]` và `foldr (-) 0 [2, 3, 4]`, viết đủ dấu ngoặc.

**Bài 2.** Dùng `foldLeft` viết một hàm nhận mảng số nguyên và trả về `{ evenCount, oddCount }` mà không sửa đầu vào. Xác định seed đúng cho mảng rỗng.

**Bài 3.** Cho phép toán nối chuỗi với seed `""`: giải thích tại sao gấp trái và gấp phải đều trả `"abc"` từ `["a", "b", "c"]`, dù nối chuỗi không có tính giao hoán.

**Bài 4.** Giải thích vì sao `foldr (||) False` có thể xử lý danh sách lười vô hạn bắt đầu bằng `True`, còn `Array.reduceRight` không làm được điều tương tự.

**Gợi ý kiểm tra bài 1:** fold trái là `((0 - 2) - 3) - 4 = -9`; fold phải là `2 - (3 - (4 - 0)) = 3`. Nếu thu được hai kết quả bằng nhau, hãy kiểm tra lại vị trí seed và dấu ngoặc.

## Kết luận

**Fold trái** kết hợp tích lũy với phần tử tiếp theo: `((z ⊕ x1) ⊕ x2) ⊕ x3`. **Fold phải** kết hợp từng phần tử với kết quả phần đuôi: `x1 ⊕ (x2 ⊕ (x3 ⊕ z))`. Hướng gấp ảnh hưởng đến dấu ngoặc, cấu trúc kết quả, khả năng suy luận và trong một số trường hợp đến hiệu năng. Tính kết hợp, seed, tác dụng phụ và chiến lược đánh giá của ngôn ngữ là những yếu tố cần xét trước khi đổi hướng hoặc tối ưu một phép fold.
