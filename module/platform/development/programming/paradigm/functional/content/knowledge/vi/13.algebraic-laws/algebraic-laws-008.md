# Hàm đồng cấu (homomorphism) và bảo toàn cấu trúc khi biến đổi

Một hàm biến đổi dữ liệu có thể cho kết quả đúng trên từng đầu vào nhưng lại **không tương thích với cách ghép các đầu vào**. Sự khác biệt này rất quan trọng khi chia dữ liệu thành nhiều phần, tối ưu pipeline, tính toán song song hoặc muốn thay một chuỗi thao tác bằng biểu thức tương đương.

**Hàm đồng cấu** (*homomorphism*) là hàm bảo toàn những phép toán cấu thành cấu trúc đang xét. Nếu dữ liệu nguồn có một cách ghép và dữ liệu đích có một cách ghép tương ứng, một đồng cấu cho phép **ghép trước rồi biến đổi** hoặc **biến đổi từng phần rồi ghép** mà vẫn nhận kết quả tương đương theo định nghĩa của cấu trúc.

Bài học thuộc chương **Đại số và quy luật** của module **FUNCTIONAL_PROGRAMMING**. Trọng tâm là suy luận ở mức mô hình ngôn ngữ: hàm thuần, dữ liệu bất biến, hợp thành, fold, cấu trúc đại số và những điều kiện thực tế để tận dụng quy luật mà không làm đổi hành vi chương trình.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phát biểu chính xác ý nghĩa của **bảo toàn phép toán** và **phần tử đơn vị** trong một đồng cấu monoid.
- Phân biệt hàm đồng cấu với một hàm thuần bất kỳ, với tính kết hợp và với tính giao hoán.
- Chứng minh các ví dụ như **độ dài danh sách**, **tổng**, **ánh xạ danh sách** và **đếm theo điều kiện** bảo toàn phép nối.
- Xây dựng `foldMap` từ một hàm ánh xạ và một phép gộp có các định luật thích hợp.
- Giải thích vì sao **trung bình**, **phép lấy tiền tố**, **sắp xếp rồi nối**, hoặc các phép tính phụ thuộc ranh giới có thể không là đồng cấu với phép gộp ngây thơ.
- Sử dụng trạng thái tóm tắt để thiết kế phép tổng hợp có thể chia phần và kiểm tra các giới hạn về thứ tự, số thực, tác dụng phụ, dữ liệu trùng và lỗi.
- Phân biệt các định luật của **Functor/Monad** với định luật đồng cấu đối với một phép gộp cụ thể.

## 2. Cấu trúc đại số: dữ liệu đi kèm phép toán

Trong lập trình thông thường, ta hay mô tả một giá trị bằng kiểu: `number`, `string`, `User[]`. Trong suy luận đại số, **kiểu dữ liệu chưa đủ**: còn phải nêu rõ phép toán nào trên kiểu đó đang được nghiên cứu.

Ví dụ:

| Tập giá trị | Phép gộp | Phần tử đơn vị |
| --- | --- | --- |
| Các số nguyên toán học | Cộng `+` | `0` |
| Các số nguyên toán học | Nhân `×` | `1` |
| Chuỗi ký tự | Nối chuỗi `++` | Chuỗi rỗng |
| Danh sách phần tử kiểu `T` | Nối danh sách `++` | Danh sách rỗng |
| Tập hợp | Hợp tập hợp `∪` | Tập rỗng |
| Giá trị Boolean | Phép AND `∧` | `true` |
| Giá trị Boolean | Phép OR `∨` | `false` |

Một phép toán hai ngôi `⊕` **có tính kết hợp** khi:

\[
(a \oplus b) \oplus c = a \oplus (b \oplus c)
\]

Một giá trị `e` là **phần tử đơn vị hai phía** khi:

\[
e \oplus x = x = x \oplus e
\]

Nếu phép toán **đóng** trên tập giá trị, có tính kết hợp và có phần tử đơn vị hai phía, bộ ba `(M, ⊕, e)` tạo thành một **monoid**.

Đây là một cấu trúc đặc biệt hữu ích cho tổng hợp: mỗi phần dữ liệu có thể tạo một giá trị trong `M`, còn các giá trị ấy được ghép bằng `⊕`. Khái niệm đồng cấu không chỉ áp dụng cho monoid; các nhóm, vành, không gian tuyến tính và nhiều cấu trúc khác cũng có ánh xạ bảo toàn các phép toán tương ứng. Bài này dùng **monoid** vì trực tiếp liên quan đến `fold` và dữ liệu trong lập trình hàm.

**Lưu ý về số máy:** Các ví dụ phép cộng trong toán học giả sử số nguyên chính xác. Với `number` của JavaScript, tràn miền số an toàn và làm tròn dấu phẩy động có thể phá hỏng các đẳng thức trên mọi đầu vào. Khi cần ví dụ cộng nguyên chính xác trong TypeScript, bài học dùng `bigint`.

## 3. Định nghĩa hàm đồng cấu monoid

Cho hai monoid:

\[
(M, \oplus, e_M)
\qquad\text{và}\qquad
(N, \otimes, e_N)
\]

Một hàm `h: M → N` là **đồng cấu monoid** khi thỏa **đồng thời**:

\[
\boxed{h(e_M) = e_N}
\]

và, với mọi `a, b ∈ M`:

\[
\boxed{h(a \oplus b) = h(a) \otimes h(b)}
\]

Định luật thứ hai nói rằng hai con đường tạo kết quả bằng nhau:

1. Gộp dữ liệu nguồn bằng `⊕`, rồi áp dụng `h`.
2. Áp dụng `h` cho từng phần, rồi gộp các kết quả bằng `⊗`.

```mermaid
flowchart TB
  A["Hai giá trị nguồn a, b"] --> B["Gộp nguồn a ⊕ b"]
  A --> C["Biến đổi riêng h(a), h(b)"]
  B --> D["Biến đổi h(a ⊕ b)"]
  C --> E["Gộp đích h(a) ⊗ h(b)"]
  D --> F["Kết quả tương đương"]
  E --> F
```

Một cách ngắn gọn:

> **Đồng cấu bảo toàn cấu trúc, không đòi giữ nguyên biểu diễn.** Dữ liệu có thể đổi kiểu, miễn cách các phép toán tương tác với ánh xạ vẫn tuân theo định luật.

Chẳng hạn, phép **nối danh sách** ở nguồn và phép **cộng số** ở đích khác hẳn nhau. Ta vẫn có thể có một hàm đồng cấu nối danh sách thành phép cộng, nếu nó bảo toàn hai định luật trên.

### Không phải cứ là hàm thuần thì là đồng cấu

Ví dụ, `square(x) = x²` là một hàm thuần trên các số nguyên, nhưng **không** bảo toàn phép cộng:

\[
\operatorname{square}(2+3)=25
\]

trong khi:

\[
\operatorname{square}(2)+\operatorname{square}(3)=4+9=13
\]

Vì `25 ≠ 13`, hàm bình phương **không** là đồng cấu của monoid cộng số nguyên sang chính nó với phép cộng.

Một hàm có thể bảo toàn **một** cấu trúc nhưng không bảo toàn **cấu trúc khác**. Vì vậy, hỏi “`h` có phải homomorphism không?” là chưa đủ; phải hỏi **đối với những phép toán nào ở nguồn và ở đích?**

## 4. Ví dụ 1: Độ dài danh sách bảo toàn phép nối

Xét hai monoid:

- Nguồn: danh sách các giá trị `T` với phép nối `++` và phần tử đơn vị `[]`.
- Đích: số nguyên không âm với phép cộng và phần tử đơn vị `0`.

Định nghĩa hàm `length` đếm số phần tử:

\[
\operatorname{length}([])=0
\]

\[
\operatorname{length}(xs ++ ys)
  = \operatorname{length}(xs)+\operatorname{length}(ys)
\]

Đẳng thức đúng vì số phần tử của hai danh sách nối nhau bằng tổng số phần tử của từng danh sách.

```ts
const first = ["Hà", "Linh"];
const second = ["Minh"];

const combinedFirst = first.concat(second).length;
const combinedAfter = first.length + second.length;

console.log(combinedFirst); // 3
console.log(combinedAfter); // 3
console.log([].length);     // 0
```

`length` biến một cấu trúc **danh sách** thành một **số** nhưng giữ quan hệ phép nối và phép cộng. Đó là một đồng cấu monoid.

Một ứng dụng thực tế là đếm số bản ghi trong nhiều phân đoạn: đếm mỗi phân đoạn rồi cộng lại cho cùng kết quả như đếm toàn bộ danh sách ghép lại, miễn dữ liệu được chia đúng một lần và không phát sinh bản ghi thêm hoặc mất.

### Số ký tự không luôn đơn giản như độ dài danh sách

Trong JavaScript, `string.length` đếm **đơn vị mã UTF-16**, nên cộng độ dài theo phép nối chuỗi tuân theo cấu trúc đơn vị mã. Nhưng “số ký tự người dùng nhìn thấy” (*grapheme clusters*) có thể phụ thuộc vào ranh giới giữa hai chuỗi được ghép.

Vì thế, khi nói một hàm “đếm ký tự” là đồng cấu, cần xác định chính xác **đơn vị đếm** và **quy tắc nối**. Quy tắc có vẻ đúng với byte hoặc đơn vị mã có thể không đúng với cụm ký tự hiển thị.

## 5. Ví dụ 2: Tổng danh sách và lọc theo điều kiện

Với dãy số nguyên:

\[
\operatorname{sum}(xs++ys)
  =\operatorname{sum}(xs)+\operatorname{sum}(ys)
\]

và:

\[
\operatorname{sum}([])=0
\]

Do đó, `sum` là đồng cấu từ **danh sách dưới phép nối** sang **các số nguyên dưới phép cộng**.

```ts
function sum(values: readonly bigint[]): bigint {
  return values.reduce((total, value) => total + value, 0n);
}

const a = [10n, 20n];
const b = [5n, 7n];

console.log(sum(a.concat(b))); // 42n
console.log(sum(a) + sum(b));   // 42n
console.log(sum([]));           // 0n
```

Số tiền trong phần mềm có thể lưu bằng **số nguyên đơn vị nhỏ nhất**, chẳng hạn đồng hoặc xu, để tránh sai số khi cộng các số thập phân nhị phân. `bigint` là một lựa chọn để minh họa phép cộng nguyên không bị giới hạn bởi `Number.MAX_SAFE_INTEGER`; ứng dụng thật còn cần quy định tiền tệ, đơn vị, tuần tự hóa và tích hợp hệ thống.

Nếu chỉ cộng những đơn hàng hợp lệ, mỗi phần tử có thể được **ánh xạ thành đóng góp**:

```ts
type Order = Readonly<{
  id: string;
  paidVnd: bigint;
  confirmed: boolean;
}>;

function contribution(order: Order): bigint {
  return order.confirmed ? order.paidVnd : 0n;
}

function confirmedRevenue(orders: readonly Order[]): bigint {
  return orders.reduce(
    (total, order) => total + contribution(order),
    0n,
  );
}
```

Vì mỗi đơn hàng đóng góp độc lập, phép biến đổi từ **danh sách đơn hàng** đến **tổng doanh thu xác nhận** vẫn bảo toàn phép nối danh sách và phép cộng. Đây là hình thức cơ bản của `foldMap` được bàn ở phần tiếp theo.

Cần phân biệt: hàm `contribution` biến **một đơn hàng** thành một số. Ta chưa nói bản thân hàm này là đồng cấu, bởi chưa xác định phép toán gộp **hai đối tượng `Order`**. Đồng cấu đang xét là hàm `confirmedRevenue` trên **danh sách đơn hàng**.

## 6. FoldMap: xây đồng cấu từ ánh xạ và phép gộp

Cho một hàm `f: A → M` ánh xạ phần tử thành giá trị thuộc monoid `(M, ⊕, e)`. Định nghĩa:

\[
\operatorname{foldMap}(f, [a_1,\dots,a_n])
  = e\oplus f(a_1)\oplus\dots\oplus f(a_n)
\]

Khi phép gộp trên `M` là kết hợp và `e` là đơn vị, hàm `foldMap(f, \cdot)` là đồng cấu từ **danh sách `A` dưới phép nối** sang **`M` dưới phép gộp**:

\[
\operatorname{foldMap}(f, [])
  = e
\]

\[
\operatorname{foldMap}(f, xs++ys)
  =\operatorname{foldMap}(f,xs)\oplus
   \operatorname{foldMap}(f,ys)
\]

### Cài đặt TypeScript tổng quát

```ts
type Monoid<M> = Readonly<{
  empty: M;
  combine: (left: M, right: M) => M;
}>;

function foldMap<T, M>(
  values: readonly T[],
  toSummary: (value: T) => M,
  monoid: Monoid<M>,
): M {
  return values.reduce(
    (acc, value) => monoid.combine(acc, toSummary(value)),
    monoid.empty,
  );
}

const bigintSum: Monoid<bigint> = {
  empty: 0n,
  combine: (a, b) => a + b,
};

const words = ["pure", "fold", "map"];
const totalLength = foldMap(
  words,
  (word) => BigInt(word.length),
  bigintSum,
);

console.log(totalLength); // 11n
```

`foldMap` nhận một hàm `toSummary` bất kỳ về mặt kiểu dữ liệu, nhưng để **suy luận như một đồng cấu thuần**, hàm đó phải cho kết quả ổn định và không có tác dụng phụ làm thay đổi hành vi khi chia phần hoặc đổi thứ tự thực thi.

**Lưu ý:** Định nghĩa kiểu `Monoid<M>` chỉ đặt tên các thành phần. TypeScript **không chứng minh** `combine` thật sự có tính kết hợp hay `empty` là đơn vị. Định luật là **hợp đồng ngữ nghĩa** mà người triển khai phải đảm bảo.

### Tại sao định luật đúng?

Có thể chứng minh theo cấu trúc danh sách.

**Trường hợp cơ sở:** Với `xs = []`:

\[
F([]++ys)=F(ys)=e\oplus F(ys)=F([])\oplus F(ys)
\]

**Bước quy nạp:** Giả sử định luật đúng với `xs`. Đối với danh sách có phần tử đầu `a`:

\[
\begin{aligned}
F((a::xs)++ys)
&= f(a)\oplus F(xs++ys)\\
&= f(a)\oplus(F(xs)\oplus F(ys))\\
&= (f(a)\oplus F(xs))\oplus F(ys)\\
&= F(a::xs)\oplus F(ys).
\end{aligned}
\]

Bước đổi dấu ngoặc sử dụng **tính kết hợp** của `⊕`. Điều kiện đơn vị làm trường hợp danh sách rỗng đúng.

Đây là lý do `foldMap` không chỉ là một thủ thuật viết ngắn `map` + `reduce`; nó bộc lộ cấu trúc giúp **tổng hợp theo phần**.

## 7. Chia nhỏ dữ liệu mà vẫn bảo toàn kết quả

Giả sử dữ liệu được chia thành các đoạn liên tiếp:

\[
xs = c_1 ++ c_2 ++ \dots ++ c_k
\]

Từ định luật đồng cấu:

\[
F(xs)=F(c_1)\oplus F(c_2)\oplus\dots\oplus F(c_k)
\]

Ta có thể tính từng `F(c_i)` riêng, rồi gộp lại. Vì phép gộp có tính kết hợp, việc tạo cây tổng hợp cân bằng có thể giảm độ sâu phụ thuộc.

```text
                 Dữ liệu gốc
               [1, 2, 3, 4, 5, 6]
                /             \
            [1, 2, 3]       [4, 5, 6]
                |               |
              tổng 6          tổng 15
                 \             /
                       21
```

Ví dụ với `bigint`:

```ts
const sumBigInt = (xs: readonly bigint[]): bigint =>
  xs.reduce((acc, x) => acc + x, 0n);

const groups: readonly (readonly bigint[])[] = [
  [1n, 2n, 3n],
  [4n, 5n, 6n],
];

const partialSums = groups.map(sumBigInt); // [6n, 15n]
const combined = partialSums.reduce((a, b) => a + b, 0n);

console.log(combined); // 21n
```

**Tuy nhiên, chỉ tính kết hợp không đủ để thay đổi thứ tự các nhóm.** Nếu phép gộp không giao hoán, ta phải giữ thứ tự phân đoạn. Ví dụ, nối chuỗi có tính kết hợp nhưng:

```ts
const pieces = ["Học ", "lập trình ", "hàm"];
const ordered = pieces.reduce((a, b) => a + b, "");
const reordered = [pieces[2], pieces[0], pieces[1]]
  .reduce((a, b) => a + b, "");

console.log(ordered);   // "Học lập trình hàm"
console.log(reordered); // "hàmHọc lập trình "
```

Một hệ thống song song có thể hoàn tất các nhóm theo thứ tự bất kỳ. Nếu `⊕` không giao hoán, kết quả **không được gộp theo thứ tự hoàn tất** nếu thứ tự gốc là một phần của ý nghĩa.

Ngoài ra, việc tính đúng đòi hỏi các nhóm **bao phủ đầu vào theo quy tắc định sẵn**. Nếu làm mất một phần hoặc gộp lại cùng một phần hai lần, định luật đồng cấu không sửa được lỗi dữ liệu.

## 8. Ví dụ 3: Map bảo toàn phép nối danh sách

Với một hàm thuần `f: A → B`, phép `map(f, xs)` tạo danh sách các giá trị `f(x)` theo đúng thứ tự của danh sách `xs`.

Hai định luật:

\[
\operatorname{map}(f, [])=[]
\]

\[
\operatorname{map}(f, xs++ys)
=
\operatorname{map}(f, xs)++
\operatorname{map}(f, ys)
\]

Do đó, với **phép nối danh sách** ở cả hai phía, `map(f, \cdot)` là một đồng cấu monoid từ `List(A)` sang `List(B)`.

```ts
const a = [1, 2];
const b = [3, 4];
const double = (n: number): number => n * 2;

const combinedFirst = a.concat(b).map(double);
const mappedFirst = a.map(double).concat(b.map(double));

console.log(combinedFirst); // [2, 4, 6, 8]
console.log(mappedFirst);   // [2, 4, 6, 8]
```

**Điểm tinh tế:** Hàm `double` không cần là đồng cấu đối với một phép toán nào trên **từng phần tử** `number`. Định luật trên là của **phép ánh xạ danh sách** vì mỗi phần tử được ánh xạ độc lập và thứ tự phép nối được giữ nguyên.

Đồng thời, `map` còn tuân theo các **định luật Functor**:

\[
\operatorname{map}(id, xs)=xs
\]

\[
\operatorname{map}(g\circ f, xs)
=\operatorname{map}(g,\operatorname{map}(f,xs))
\]

Định luật Functor bảo toàn **hàm đồng nhất và phép hợp thành ánh xạ**; định luật đồng cấu monoid ở đây bảo toàn **danh sách rỗng và phép nối danh sách**. Chúng là **những định luật khác nhau**, dù cùng xuất hiện ở `map` của danh sách.

### FlatMap vẫn tương thích với phép nối

Giả sử `f` trả về **một danh sách** cho mỗi phần tử:

```ts
const expand = (n: number): number[] => [n, -n];

const a = [1, 2];
const b = [3];

const left = a.concat(b).flatMap(expand);
const right = a.flatMap(expand).concat(b.flatMap(expand));

console.log(left);  // [1, -1, 2, -2, 3, -3]
console.log(right); // [1, -1, 2, -2, 3, -3]
```

Ta có:

\[
\operatorname{flatMap}(f,xs++ys)
=
\operatorname{flatMap}(f,xs)++
\operatorname{flatMap}(f,ys)
\]

với điều kiện `f` ổn định và kết quả danh sách giữ thứ tự. Khi nghiên cứu **List Monad**, `flatMap` còn có các định luật riêng về đơn vị và kết hợp của phép gắn kết (*bind*). Không nên kết luận mọi Monad đều có thể gộp theo cùng một phép toán như danh sách; phải chỉ rõ cấu trúc và định luật đang xét.

## 9. Ví dụ 4: Mọi phần tử / tồn tại một phần tử

Không phải mọi đồng cấu đều đưa danh sách về số. Ví dụ, chọn một vị từ thuần `p: A → boolean`.

Hàm trả lời “mọi phần tử thỏa `p`” tương ứng với monoid Boolean **AND**, có đơn vị `true`:

\[
\operatorname{all}_p([])=true
\]

\[
\operatorname{all}_p(xs++ys)
=\operatorname{all}_p(xs)\land\operatorname{all}_p(ys)
\]

Tương tự, hàm “tồn tại phần tử thỏa `p`” tương ứng với monoid Boolean **OR**, có đơn vị `false`:

\[
\operatorname{any}_p([])=false
\]

\[
\operatorname{any}_p(xs++ys)
=\operatorname{any}_p(xs)\lor\operatorname{any}_p(ys)
\]

```ts
const isPositive = (n: number): boolean => n > 0;

const x = [1, 4];
const y = [7, -2];

const allCombined = x.concat(y).every(isPositive);
const allByParts = x.every(isPositive) && y.every(isPositive);

const anyCombined = x.concat(y).some(isPositive);
const anyByParts = x.some(isPositive) || y.some(isPositive);

console.log(allCombined === allByParts); // true
console.log(anyCombined === anyByParts); // true
console.log([].every(isPositive));       // true
console.log([].some(isPositive));        // false
```

Các định luật này **đúng đối với giá trị kết quả Boolean** của vị từ thuần. Nhưng thời điểm và số lần gọi vị từ có thể khác nhau khi chia nhóm hoặc đánh giá song song. Nếu vị từ gây tác dụng phụ hoặc có thể ném lỗi, thay đổi cách thực thi có thể làm khác hành vi quan sát được.

**Liên hệ tính lười:** `every` và `some` có thể dừng sớm, nên không nhất thiết kiểm tra mọi phần tử. Tính chất đồng cấu về kết quả và chiến lược đánh giá để tránh công việc dư là hai khía cạnh bổ sung cho nhau.

## 10. Không thể gộp trung bình bằng trung bình cục bộ tùy ý

Hàm tính **trung bình số học** của dãy không rỗng thường không là đồng cấu từ danh sách dưới phép nối đến số dưới một phép gộp đơn giản kiểu “lấy trung bình của hai trung bình”.

Ví dụ:

- Nhóm A = `[10, 20]` có trung bình `15`.
- Nhóm B = `[30, 40, 50, 60]` có trung bình `45`.

Lấy trung bình hai kết quả cục bộ:

\[
(15+45)/2 = 30
\]

nhưng trung bình của sáu phần tử:

\[
(10+20+30+40+50+60)/6=35
\]

Thông tin bị mất là **số phần tử mỗi nhóm**.

### Chọn đúng cấu trúc đích

Thay vì ánh xạ từng danh sách thành **một số trung bình**, hãy ánh xạ thành cặp:

\[
S(xs)=(\operatorname{sum}(xs),\operatorname{count}(xs))
\]

Định nghĩa phép gộp cặp:

\[
(s_1,c_1)\otimes(s_2,c_2)=(s_1+s_2,c_1+c_2)
\]

với phần tử đơn vị:

\[
e=(0,0)
\]

Khi phép cộng được thực hiện chính xác, `S` bảo toàn nối danh sách:

\[
S(xs++ys)=S(xs)\otimes S(ys)
\]

Sau khi đã gộp **toàn bộ** trạng thái, mới hoàn thiện kết quả:

\[
\operatorname{avg}(xs)=
\frac{S(xs).sum}{S(xs).count},
\qquad S(xs).count>0
\]

Ví dụ TypeScript, dùng số nguyên nhỏ và chỉ thực hiện phép chia ở cuối:

```ts
type Stats = Readonly<{
  sum: bigint;
  count: bigint;
}>;

const emptyStats: Stats = { sum: 0n, count: 0n };

function mergeStats(a: Stats, b: Stats): Stats {
  return {
    sum: a.sum + b.sum,
    count: a.count + b.count,
  };
}

function summarize(values: readonly bigint[]): Stats {
  return values.reduce(
    (acc, value) => mergeStats(acc, { sum: value, count: 1n }),
    emptyStats,
  );
}

const groups = [
  [10n, 20n],
  [30n, 40n, 50n, 60n],
];

const merged = groups.map(summarize).reduce(mergeStats, emptyStats);
// { sum: 210n, count: 6n }

const mean = merged.count === 0n
  ? null
  : Number(merged.sum) / Number(merged.count);

console.log(mean); // 35
```

Việc chuyển `bigint` sang `number` ở bước cuối có thể **mất độ chính xác khi giá trị quá lớn**. Ở đây dữ liệu nhỏ chỉ để minh họa; hệ thống thật có thể giữ kết quả dưới dạng phân số, dùng thư viện decimal hoặc quy định cách làm tròn phù hợp.

**Nguyên tắc thiết kế:** Nếu giá trị mong muốn chưa đủ thông tin để gộp, tìm một **trạng thái tóm tắt** có phép gộp kết hợp, rồi chỉ tính kết quả cuối sau khi đã hợp nhất.

## 11. Khi phép biến đổi không bảo toàn cấu trúc đã chọn

Nhiều phép biến đổi rất hữu ích nhưng **không** là đồng cấu đối với cặp phép toán cụ thể đang xét.

### 11.1. Lấy tiền tố

Giả sử `take2(xs)` trả về nhiều nhất hai phần tử đầu:

```ts
const a = [1, 2];
const b = [3];

const left = a.concat(b).slice(0, 2);       // [1, 2]
const right = a.slice(0, 2).concat(b.slice(0, 2));
// [1, 2, 3]
```

`take2(xs++ys)` **khác** `take2(xs)++take2(ys)`. Hàm lấy tiền tố **không** bảo toàn phép nối theo cách gộp là nối kết quả.

Tuy nhiên, nếu chọn phép gộp đích khác:

\[
a \otimes b = \operatorname{take2}(a++b)
\]

trên miền các danh sách có chiều dài không quá hai, và phần tử đơn vị là `[]`, ta có thể thiết kế **tóm tắt tiền tố** gộp được. Không có đồng cấu đối với phép gộp này **không có nghĩa** bài toán không bao giờ có phương án chia phần; cấu trúc đích có thể cần thay đổi.

### 11.2. Sắp xếp rồi nối

```ts
const a = [3, 1];
const b = [2];

const left = a.concat(b).sort((x, y) => x - y);
// [1, 2, 3]

const right = a.slice().sort((x, y) => x - y)
  .concat(b.slice().sort((x, y) => x - y));
// [1, 3, 2]
```

`sort(xs++ys)` không bằng `sort(xs)++sort(ys)` nói chung. Có thể thiết kế phép gộp đích **merge hai danh sách đã sắp xếp** để có một cấu trúc phù hợp, nhưng phải định nghĩa rõ phép so sánh, thứ tự khi bằng khóa và quy ước hợp lệ.

### 11.3. Phép biến đổi làm mất ngữ cảnh

Một số phép tính phụ thuộc vào **ranh giới giữa các phần**: đếm số lần đổi trạng thái, nhận dạng mẫu trải qua hai khối văn bản, hoặc tính hàm băm phụ thuộc thứ tự ghép. Tổng hợp độc lập mà chỉ giữ kết quả cuối của mỗi nhóm có thể thiếu thông tin.

Ví dụ, muốn đếm số lần giá trị thay đổi giữa hai sự kiện liên tiếp, trạng thái cục bộ cần biết **đầu nhóm**, **cuối nhóm** và **số lần đổi trong nhóm**. Khi nối hai nhóm, kiểm tra phần tử cuối của nhóm trái với phần tử đầu nhóm phải để cộng thêm lần đổi ở ranh giới.

Điều quan trọng là tìm được phép gộp `mergeSummary` thỏa:

\[
\operatorname{summary}(xs++ys)
=
\operatorname{mergeSummary}(
\operatorname{summary}(xs),
\operatorname{summary}(ys))
\]

Nếu định luật này đúng với **mọi** `xs, ys` hợp lệ và có trạng thái rỗng phù hợp, ta đã xây được một đồng cấu mới, dù hàm tính thẳng kết quả ban đầu không gộp được bằng cách ngây thơ.

## 12. Hợp thành các đồng cấu

Giả sử có hai đồng cấu monoid:

\[
h:M\rightarrow N
\qquad\text{và}\qquad
g:N\rightarrow P
\]

thì **hợp thành** `g ∘ h` cũng là đồng cấu, miễn các cấu trúc nguồn, trung gian và đích khớp nhau.

Thật vậy:

\[
\begin{aligned}
(g\circ h)(a\oplus b)
&=g(h(a\oplus b))\\
&=g(h(a)\otimes h(b))\\
&=g(h(a))\star g(h(b))\\
&=(g\circ h)(a)\star(g\circ h)(b).
\end{aligned}
\]

Đơn vị cũng được bảo toàn:

\[
(g\circ h)(e_M)=g(h(e_M))=g(e_N)=e_P.
\]

### Ví dụ: lấy độ dài rồi kiểm tra số chẵn

Lấy `length: List(A) → \mathbb{N}` bảo toàn phép nối thành cộng. Tiếp theo, ánh xạ mỗi số nguyên không âm thành **phần dư modulo 2**:

\[
parity(n)=n\bmod 2
\]

Phép `parity` bảo toàn cộng về cộng modulo 2:

\[
parity(a+b)
=
(parity(a)+parity(b))\bmod 2.
\]

Do đó, hàm `parity(length(xs))` bảo toàn phép nối danh sách thành phép cộng modulo 2:

```ts
const parity = (length: number): 0 | 1 =>
  (length % 2) as 0 | 1;

const concatParity = <T>(items: readonly T[]): 0 | 1 =>
  parity(items.length);

const a = ["x", "y"];
const b = ["z"];

const combined = concatParity(a.concat(b)); // 1
const byParts = ((concatParity(a) + concatParity(b)) % 2);
// 1

console.log(combined === byParts); // true
```

Ví dụ chỉ dùng độ dài mảng thực tế trong phạm vi an toàn; về mặt toán học, phép tính là trên các số tự nhiên. **Hợp thành các đồng cấu** là một nguyên tắc giúp thiết kế pipeline nhiều bước có thể được suy luận bằng định luật thay vì chỉ dựa vào chạy thử.

## 13. Tính giao hoán, tính lũy đẳng và xử lý song song

Các định luật liên quan nhưng cần phân biệt rõ:

| Tính chất | Phát biểu | Cho phép |
| --- | --- | --- |
| Kết hợp | `(a⊗b)⊗c=a⊗(b⊗c)` | Thay đổi cách nhóm, xây cây gộp |
| Giao hoán | `a⊗b=b⊗a` | Thay đổi thứ tự các phần khi gộp |
| Lũy đẳng | `a⊗a=a` | Gộp lặp lại một giá trị không đổi kết quả |
| Đồng cấu | `h(a⊕b)=h(a)⊗h(b)`, `h(e_M)=e_N` | Thực hiện biến đổi trước hoặc sau phép gộp |

Một đồng cấu **không bắt buộc** có phép gộp đích giao hoán. Ví dụ `map(f, xs)` bảo toàn **nối danh sách**, nhưng nối danh sách không giao hoán.

Một đồng cấu cũng **không bắt buộc** có phép gộp đích lũy đẳng. `sum(xs)` là đồng cấu, song:

```ts
const firstPartial = 100n;
const secondPartial = 50n;

const expected = firstPartial + secondPartial; // 150n
const retriedTwice = firstPartial + firstPartial + secondPartial;
// 250n
```

Nếu một hệ thống phân tán gửi lại kết quả cục bộ sau lỗi, phép cộng không tự loại bỏ việc tính trùng. Cần mã nhóm, cơ chế deduplication hoặc quy tắc xác nhận kết quả theo hợp đồng xử lý sự kiện. **Tính đồng cấu không đồng nghĩa với khả năng xử lý trùng an toàn.**

Ngược lại, phép hợp tập hợp `∪` vừa kết hợp, giao hoán, vừa lũy đẳng. Tuy vậy, dùng tập hợp để đếm đơn hàng sẽ loại bỏ các phần tử trùng về mặt khóa đã chọn — đúng hay sai tùy định nghĩa nghiệp vụ.

## 14. Sai số số thực và hành vi quan sát được

Một định luật toán học cần được áp dụng trên **đúng miền giá trị và phép toán thực tế**.

### Số thực trong máy không kết hợp tuyệt đối

JavaScript `number` dùng số dấu phẩy động IEEE 754. Phép cộng có thể cho kết quả khác khi đổi cách nhóm:

```ts
const a = 1e16;
const b = -1e16;
const c = 1;

const left = (a + b) + c;  // 1
const right = a + (b + c); // 0

console.log(left === right); // false
```

Vì vậy, một hàm tính tổng kiểu `number` có thể bảo toàn phép nối chỉ **xấp xỉ** hoặc theo thứ tự đánh giá cố định, chứ không bảo toàn phép cộng số thực toán học **từng bit** khi tách nhóm rồi hợp nhất theo cách khác.

Các lựa chọn thực tế gồm:

- Sử dụng số nguyên đơn vị nhỏ nhất nếu dữ liệu và phạm vi cho phép.
- Quy định thứ tự gộp, chuẩn làm tròn và ngưỡng sai số.
- Dùng thuật toán cộng ổn định hơn hoặc kiểu decimal khi bài toán cần.
- Không suy diễn tính kết hợp trên dữ liệu `NaN`, vô hạn và trường hợp tràn số khi chưa có hợp đồng xử lý rõ ràng.

### Tác dụng phụ làm hỏng phép thay thế theo hành vi

Xem bộ đếm sau:

```ts
let calls = 0;

function observableLength(xs: readonly string[]): number {
  calls += 1;
  return xs.length;
}

const x = ["A"];
const y = ["B"];

calls = 0;
const oneCall = observableLength(x.concat(y));
console.log(oneCall, calls); // 2, 1

calls = 0;
const twoCalls = observableLength(x) + observableLength(y);
console.log(twoCalls, calls); // 2, 2
```

Giá trị cuối cùng đều là `2`, nhưng dấu vết tác dụng phụ khác nhau. Nếu kết quả quan sát của chương trình bao gồm `calls`, hai cách tính **không tương đương về hành vi**.

Những vấn đề tương tự xảy ra với log, đồng hồ hệ thống, số ngẫu nhiên, ném ngoại lệ, đọc/ghi file, gọi mạng, hoặc đối tượng mutable được chia sẻ. Để sử dụng định luật đồng cấu làm phép biến đổi chương trình an toàn, nên giữ phần ánh xạ và gộp **thuần**, tách I/O sang ranh giới có thứ tự rõ ràng.

## 15. Kiểm chứng định luật: ví dụ, thuộc tính và chứng minh

Định nghĩa hàm đồng cấu đòi hỏi đẳng thức đúng cho **mọi** đầu vào thuộc miền đã công bố. Kiểm tra trên vài ví dụ có ích nhưng chưa là chứng minh tổng quát.

### Ba phép kiểm tra cơ bản

Với đồng cấu monoid `h`:

1. **Bảo toàn đơn vị:** `h(e_M) = e_N`.
2. **Bảo toàn phép gộp:** `h(a⊕b)=h(a)⊗h(b)` trên nhiều cặp đầu vào.
3. **Đóng và kết hợp của phép gộp đích:** `combine` không tạo giá trị ngoài miền hợp lệ và phải kết hợp; `empty` là đơn vị hai phía.

Ví dụ với độ dài mảng:

```ts
function lengthOf<T>(items: readonly T[]): number {
  return items.length;
}

const samples: readonly number[][] = [
  [],
  [1],
  [2, 3],
  [4, 5, 6],
];

for (const a of samples) {
  for (const b of samples) {
    if (lengthOf(a.concat(b)) !== lengthOf(a) + lengthOf(b)) {
      throw new Error("Vi phạm định luật bảo toàn nối danh sách");
    }
  }
}

if (lengthOf([]) !== 0) {
  throw new Error("Vi phạm định luật phần tử đơn vị");
}
```

Kiểm thử dựa trên thuộc tính (*property-based testing*) mở rộng cách tiếp cận này bằng cách tạo nhiều trường hợp đầu vào, bao gồm danh sách rỗng, dữ liệu lớn, trùng, âm, bất thường và các ranh giới số học. Với TypeScript, bộ kiểm thử không thể tự chứng minh luật đại số cho mọi giá trị; nếu cần bảo đảm chặt, hãy kết hợp **lập luận toán học** và **kiểm tra giới hạn miền thực thi**.

### Quy trình thiết kế trước khi tối ưu

Khi muốn phân chia một phép biến đổi, hãy tự hỏi:

1. **Cấu trúc nguồn là gì?** Danh sách với phép nối, tập hợp với phép hợp hay cây với phép ghép cụ thể?
2. **Giá trị đích là gì?** Số, chuỗi, cặp thống kê, Map đếm theo khóa hay cấu trúc tóm tắt khác?
3. **Phép gộp đích và phần tử đơn vị là gì?** Chúng có tính kết hợp, đóng và trung lập đúng cách không?
4. **Có bảo toàn phép gộp và đơn vị không?** Kiểm tra bằng phản ví dụ, nhất là nhóm rỗng và các ranh giới.
5. **Thứ tự có quan trọng không?** Nếu phép gộp không giao hoán, kế hoạch xử lý phải giữ thứ tự.
6. **Hành vi thực tế có phù hợp không?** Số thực, ngoại lệ, side effect, bản ghi trùng và tài nguyên có làm đẳng thức mất ý nghĩa không?
7. **Chi phí thay đổi ra sao?** Tạo trạng thái trung gian, sao chép dữ liệu hoặc truyền các bản tóm tắt có thể tốn hơn xử lý tuần tự với dữ liệu nhỏ.

Từ đó có thể quyết định dùng fold tuần tự, `foldMap`, gộp theo cây hay một hệ thống phân tán có cơ chế quản lý lỗi và dữ liệu trùng.

## 16. Bài tập tự luyện

### Bài 1 — Chỉ rõ cấu trúc

Một hàm `countUsers` nhận danh sách người dùng rồi trả về độ dài của danh sách. Hãy nêu cấu trúc nguồn, cấu trúc đích, phần tử đơn vị và hai định luật cần kiểm tra.

**Gợi ý đáp án:** Nguồn `(List(User), ++, [])`, đích `(\mathbb{N}, +, 0)`. Cần `countUsers([])=0` và `countUsers(xs++ys)=countUsers(xs)+countUsers(ys)`.

### Bài 2 — Phản ví dụ bình phương

Hàm `square: \mathbb{Z} → \mathbb{Z}`, `square(x)=x²` có là đồng cấu của monoid cộng số nguyên không?

**Gợi ý đáp án:** Không. Với `a=2` và `b=3`, `square(2+3)=25` còn `square(2)+square(3)=13`. Một phản ví dụ đã đủ bác bỏ định luật tổng quát.

### Bài 3 — Số lượng đơn đã xác nhận

Có hai nhóm đơn hàng `A` và `B`. Mỗi nhóm chỉ cần tính **số đơn được xác nhận**. Hãy định nghĩa bộ ánh xạ phần tử và bộ gộp sao cho có thể tổng hợp theo phần.

**Gợi ý đáp án:** `f(order)=1` nếu xác nhận, ngược lại `0`; đích là số nguyên với phép cộng và đơn vị `0`. Định nghĩa `F(xs)=sum(map(f,xs))` sẽ bảo toàn nối danh sách.

### Bài 4 — Trung bình theo nhóm

Nhóm A có tổng `10` trên `1` phần tử; nhóm B có tổng `90` trên `3` phần tử. Vì sao không nên lấy trung bình của hai trung bình nhóm? Hãy tính đúng từ trạng thái tóm tắt.

**Gợi ý đáp án:** Trung bình nhóm A là `10`, nhóm B là `30`; lấy trung bình đều cho `20`, trong khi toàn bộ có `sum=100`, `count=4` nên trung bình đúng là `25`. Dùng cặp `(sum,count)` để gộp.

### Bài 5 — Nối chuỗi và hoàn thành nhóm

Ba nhóm có kết quả `"ab"`, `"cd"`, `"ef"`. Nếu các nhóm tính song song và hoàn thành theo thứ tự 3, 1, 2, có thể nối kết quả theo thứ tự hoàn thành không?

**Gợi ý đáp án:** Không nếu yêu cầu giữ thứ tự dữ liệu gốc. Nối chuỗi có tính kết hợp nhưng không giao hoán. Phải gộp `"ab" ++ "cd" ++ "ef"` để được `"abcdef"`.

### Bài 6 — Phân biệt định luật Functor

Cho `map(f, xs)`. Viết một định luật Functor và một định luật đồng cấu monoid mà `map` trên danh sách thỏa.

**Gợi ý đáp án:** Functor: `map(id,xs)=xs` hoặc `map(g∘f,xs)=map(g,map(f,xs))`. Đồng cấu với nối: `map(f,xs++ys)=map(f,xs)++map(f,ys)` và `map(f,[])=[]`, với cách quan sát giá trị thuần.

### Bài 7 — Bản ghi gửi lại

Một hệ thống tổng hợp doanh thu dùng phép cộng và nhận cùng kết quả cục bộ hai lần do gửi lại. Tính đồng cấu có bảo đảm tổng không bị sai không?

**Gợi ý đáp án:** Không. Cộng không lũy đẳng; cần khử trùng lặp hoặc quy trình xác nhận kết quả. Đồng cấu chỉ nói về sự tương thích giữa phép nối đầu vào và phép gộp đích trên dữ liệu đã xác định.

## 17. Ghi nhớ

**Hàm đồng cấu bảo toàn các phép toán của cấu trúc được chọn.** Với hai monoid, điều đó nghĩa là bảo toàn **phần tử đơn vị** và **phép gộp**. Nhờ vậy, ta có thể biến đổi dữ liệu trước hoặc sau khi ghép các phần, và `foldMap` cung cấp cách xây dựng đồng cấu tổng hợp từ ánh xạ phần tử và phép gộp hợp lệ.

Trong lập trình hàm, giá trị của định luật nằm ở khả năng **suy luận và thay thế biểu thức** dựa trên cấu trúc, thay vì dự đoán bằng trực giác. Để áp dụng vào phần mềm thực tế, cần phân biệt định luật toán học với hành vi của số máy, tác dụng phụ, thứ tự xử lý và bản ghi gửi lại; đôi khi phải **mở rộng trạng thái tóm tắt** để tìm một phép gộp bảo toàn ý nghĩa. Một phép biến đổi không là đồng cấu theo cách gộp ban đầu vẫn có thể được thiết kế lại thành một đồng cấu trên cấu trúc phù hợp hơn.
