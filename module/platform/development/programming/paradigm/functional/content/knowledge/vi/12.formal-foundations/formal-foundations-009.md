# Điểm bất động và cách biểu diễn đệ quy

Đệ quy (*recursion*) cho phép mô tả một phép tính bằng chính phiên bản nhỏ hơn của phép tính đó: giai thừa, duyệt cây, phân tích cú pháp, xử lý danh sách hoặc một chuỗi dữ liệu có thể vô hạn. Trong lập trình hàm, ta có thể đi xa hơn cách “viết một hàm gọi lại tên của nó”: **đệ quy có thể được biểu diễn như bài toán tìm điểm bất động của một toán tử trên hàm**.

Bài học thuộc chương **Nền tảng hình thức** của module **FUNCTIONAL_PROGRAMMING**. Nó kết nối các ý tưởng hàm thuần, hàm bậc cao, hợp thành, đệ quy và đánh giá lười với hai câu hỏi: Vì sao một định nghĩa tự tham chiếu có thể có ý nghĩa toán học? Và một ngôn ngữ lập trình hiện thực định nghĩa đó như thế nào, đặc biệt khi ngôn ngữ đánh giá đối số ngay (*eager/call-by-value*)?

Sau bài học, người học cần phân biệt **điểm bất động của giá trị** và **điểm bất động của toán tử trên hàm**, giải thích được phương trình `f = F(f)`, hiểu vai trò của `fix` và các tổ hợp tử `Y`/`Z`, cũng như nhận ra rằng **có biểu diễn đệ quy không có nghĩa mọi lời gọi đều kết thúc**.

## 1. Từ đệ quy có tên đến một phương trình

Xét giai thừa trên các số nguyên không âm:

\[
\operatorname{fact}(0)=1,\qquad
\operatorname{fact}(n)=n\cdot\operatorname{fact}(n-1)\quad(n>0).
\]

Viết trực tiếp bằng TypeScript:

~~~ts
function factorial(n: bigint): bigint {
  if (n < 0n) {
    throw new RangeError("Giai thừa chỉ định nghĩa cho n >= 0");
  }
  return n === 0n ? 1n : n * factorial(n - 1n);
}

console.log(factorial(5n)); // 120n
~~~

Hàm `factorial` gọi chính nó. Nếu bỏ tên `factorial` ra khỏi thân hàm và thay bằng một **tham số hàm** `recur`, ta có một hàm bậc cao:

~~~ts
type BigIntFn = (n: bigint) => bigint;

function factorialStep(recur: BigIntFn): BigIntFn {
  return (n: bigint): bigint => {
    if (n < 0n) {
      throw new RangeError("Giai thừa chỉ định nghĩa cho n >= 0");
    }
    return n === 0n ? 1n : n * recur(n - 1n);
  };
}
~~~

`factorialStep` không tự gọi `factorialStep`: nó **nhận một hàm ứng viên và tạo một hàm mới**. Ta ký hiệu toán tử này là `F`:

\[
F(g)(n)=
\begin{cases}
1,& n=0,\\
n\cdot g(n-1),& n>0.
\end{cases}
\]

Với một hàm `g` bất kỳ, `F(g)` xử lý bước cơ sở và chuyển bước đệ quy cho `g`. Hàm giai thừa cần thỏa mãn:

\[
\operatorname{fact}=F(\operatorname{fact}).
\]

Đây chính là **phương trình điểm bất động**: một hàm `f` được gọi là điểm bất động của `F` nếu áp dụng `F` lên `f` vẫn cho ra `f` (theo ý nghĩa tương đương hàm trên miền quan sát).

> Phân biệt: `f(x) = x` là phương trình về giá trị đầu vào của một hàm; `F(f) = f` là phương trình mà **đối tượng chưa biết chính là cả một hàm**. Toán tử `F` nhận và trả về hàm.

## 2. Vì sao cách nhìn điểm bất động hữu ích?

Viết `factorial(n)` tự gọi rất trực quan, nhưng nó trộn hai điều:

1. **Quy tắc của một bước tính**: nếu `n = 0` thì trả `1`; nếu không, lấy `n` nhân với kết quả của bài toán nhỏ hơn.
2. **Cách gắn quy tắc đó với chính nó**: tên `factorial` được dùng để tiếp tục đệ quy.

Cách nhìn `F` tách hai phần này:

~~~text
                         Quy tắc của một bước
                                  |
                                  v
                    F(g) = hàm dùng g để gọi tiếp
                                  ^
                                  |
                       tìm f sao cho F(f) = f
                                  |
                                  v
                       Hàm đệ quy hoàn chỉnh
~~~

Điều này hữu ích khi nghiên cứu ngữ nghĩa chương trình, xây công cụ xử lý cây, mô tả bộ diễn giải (*interpreter*), hoặc kiểm tra luật đệ quy. Trong code sản phẩm, **không bắt buộc phải thay mọi đệ quy có tên bằng `fix`**; ở nhiều nơi lời gọi đệ quy trực tiếp dễ hiểu hơn.

## 3. Biểu diễn điểm bất động bằng hàm bậc cao `fix`

Ta muốn một công cụ nhận toán tử `F` rồi trả về một hàm `f` có hành vi như `F(f)`.

Với hàm một đối số, có thể tạo cơ chế gắn đệ quy bằng closure:

~~~ts
type Unary<A, B> = (input: A) => B;

function fix<A, B>(
  build: (self: Unary<A, B>) => Unary<A, B>
): Unary<A, B> {
  let implementation: Unary<A, B> | undefined;

  const self: Unary<A, B> = (input: A): B => {
    if (implementation === undefined) {
      throw new Error("Đã gọi đệ quy trước khi khởi tạo xong");
    }
    return implementation(input);
  };

  implementation = build(self);
  return self;
}

const factorialViaFix = fix<bigint, bigint>(
  recur => n => {
    if (n < 0n) {
      throw new RangeError("Giai thừa chỉ định nghĩa cho n >= 0");
    }
    return n === 0n ? 1n : n * recur(n - 1n);
  }
);

console.log(factorialViaFix(0n)); // 1n
console.log(factorialViaFix(5n)); // 120n
~~~

Hình thức của `fix` có thể đọc là:

\[
\mathrm{fix} : ((A\rightarrow B)\rightarrow(A\rightarrow B))
\rightarrow(A\rightarrow B).
\]

Và tính chất mong muốn là:

\[
\mathrm{fix}(F)\simeq F(\mathrm{fix}(F)),
\]

trong đó \(\simeq\) nói đến **tương đương hành vi quan sát được**, không nhất thiết cùng định danh đối tượng trong bộ nhớ. Ví dụ `self === implementation` không phải điều kiện cần cho sự tương đương này.

**Cơ chế thực hiện:** `build(self)` nhận một hàm `self` đã được tạo, còn `self` sẽ gọi `implementation` sau khi `implementation` được gán. Closure liên kết hai phía. Ở đây có một biến cục bộ được khởi tạo một lần; biến không thoát ra ngoài như trạng thái có thể sửa. Với một `build` thuần và lời gọi xác định, hành vi của hàm đệ quy có thể thuần, dù cách hiện thực dùng một phép gán cục bộ.

Một tiền điều kiện quan trọng: `build` phải **trả về hàm mà chưa gọi `self` ngay trong lúc dựng**. Mẫu `recur => n => ...` đáp ứng điều đó: lời gọi đệ quy chỉ xảy ra khi người tiêu thụ thật sự gọi hàm đã hoàn chỉnh. Nếu `build` chủ động gọi `self` trước khi trả về, nhánh kiểm tra của `fix` sẽ báo lỗi.

### Tự kiểm tra phương trình

Khi `factorialViaFix` được gọi với `5n`, hàm do `factorialStep` tương đương tạo ra sẽ yêu cầu `5n * self(4n)`; `self(4n)` tiếp tục gọi thân hàm cho `4n`; cho đến `self(0n)` trả `1n`. Vì vậy hai vế `f(5)` và `F(f)(5)` cho cùng kết quả.

Không nên hiểu việc này là ngôn ngữ đã giải một hệ phương trình đại số để tìm sẵn toàn bộ bảng giá trị của `f`. `fix` chỉ **tạo một cấu trúc tính toán tự gọi**, còn giá trị cụ thể được tính khi gọi hàm.

## 4. Điểm bất động trong lambda calculus: tổ hợp tử Y

Trong **lambda calculus không định kiểu** (*untyped lambda calculus*), có thể mô tả đệ quy mà không cần tên biến chỉ chính hàm. Một biểu thức nổi tiếng là **tổ hợp tử điểm bất động Y**:

\[
Y = \lambda F.(\lambda x.F(x\,x))(\lambda x.F(x\,x)).
\]

Ở đây, \(\lambda x.E\) có nghĩa là hàm nhận `x` rồi tính biểu thức `E`; `x\,x` là **tự áp dụng** một biểu thức hàm cho chính nó.

Khi áp dụng `Y` cho một toán tử `F`, các bước rút gọn beta cho thấy:

\[
\begin{aligned}
YF
&= (\lambda x.F(x\,x))(\lambda x.F(x\,x))\\
&\longrightarrow_\beta
F((\lambda x.F(x\,x))(\lambda x.F(x\,x)))\\
&=F(YF).
\end{aligned}
\]

Ta nhận phương trình `YF = F(YF)` theo quan hệ rút gọn phù hợp. Như vậy, `Y` cung cấp cơ chế **tự tham chiếu** chỉ từ việc áp dụng hàm, không cần một tên hàm đệ quy khai báo sẵn.

Điều cần hiểu rõ:

- Công thức này thuộc **lambda calculus không định kiểu**. Biểu thức tự áp dụng `x x` không thể được gán kiểu trong *simply typed lambda calculus* thông thường, nếu không mở rộng hệ thống kiểu.
- `Y` là mô tả hình thức, **không phải lời khuyên sao chép nguyên biểu thức vào JavaScript**.
- Tồn tại cơ chế đệ quy trong ngôn ngữ hình thức **không bảo đảm** lời gọi sẽ kết thúc: một phép tính có thể tiếp tục mở rộng mãi mà không tạo ra giá trị cuối.

### Tại sao Y dễ không hoạt động khi đánh giá đối số ngay?

JavaScript/TypeScript chủ yếu dùng **call-by-value**: trước khi gọi một hàm, nó đánh giá các biểu thức đối số đến giá trị. Với `YF`, phép rút gọn dẫn đến dạng `F(YF)`; nhưng để gọi `F`, cách đánh giá này muốn tính xong đối số `YF` trước. Việc tính `YF` lại yêu cầu chính nó, gây vòng đánh giá vô hạn ngay cả khi `F` định nghĩa một nhánh cơ sở.

Dưới **normal-order** hoặc cơ chế đánh giá không nghiêm ngặt (*non-strict*), đối số tự tham chiếu có thể được trì hoãn; phép tính sẽ chỉ mở đệ quy ở nhánh thực sự cần nó. Đây là lý do chiến lược đánh giá rất quan trọng khi nói đến tổ hợp tử điểm bất động.

## 5. Trì hoãn tự tham chiếu trong ngôn ngữ nghiêm ngặt: ý tưởng của Z

Một biến thể thường được gọi là **tổ hợp tử Z** làm chậm lời gọi đệ quy bằng cách gói nó trong một hàm nhận đối số:

\[
Z = \lambda F.
(\lambda x.F(\lambda v.(x\,x)\,v))
(\lambda x.F(\lambda v.(x\,x)\,v)).
\]

Khác biệt quan trọng so với `Y` là phần tự áp dụng được đặt **bên trong `\lambda v`**. Trong call-by-value, bản thân biểu thức lambda đã là một giá trị; trình đánh giá chưa cần tính `(x x) v` cho tới khi hàm trì hoãn đó được gọi.

Nếu `F` có dạng `recur => n => ...` và chỉ gọi `recur` sau khi đã nhận `n`, cơ chế trì hoãn cho phép xử lý nhánh cơ sở rồi mở dần đệ quy khi cần. Có thể hiểu điều này qua bảng:

| Cơ chế | Tự tham chiếu xuất hiện ở đâu? | Tác động của call-by-value |
| --- | --- | --- |
| `Y` cổ điển | Đối số `x x` cần đánh giá ngay | Có thể mở rộng vô hạn trước khi vào thân nghiệp vụ |
| `Z` (hàm một đối số) | Trong `λv.(x x) v` | Trì hoãn tự áp dụng cho đến lúc gọi đệ quy |
| `fix` bằng closure trong TypeScript | Trong `self(input)` | Chạy khi người dùng gọi hàm được trả về |

Với một `F` phù hợp, `ZF` có hành vi điểm bất động theo nghĩa tương đương hàm (có thể cần dùng tương đương eta), không nhất thiết tạo ra **cùng một đối tượng hàm** với `F(ZF)`.

Trong TypeScript thực tế, việc sử dụng `fix` với closure như mục 3 đơn giản và dễ kiểm tra kiểu hơn là mã hóa trực tiếp `Z` bằng tự áp dụng. Ý tưởng nền tảng chung là **gắn vòng đệ quy một cách trì hoãn**, chứ không cưỡng ép đánh giá tự tham chiếu khi xây hàm.

## 6. Đệ quy có nghiệm nào? Tại sao cần “điểm bất động nhỏ nhất”?

Phương trình `f = F(f)` chưa đủ để khẳng định luôn có đúng **một** nghiệm có ý nghĩa. Ví dụ toán tử đồng nhất:

\[
F(g)=g.
\]

Mọi hàm `g` đều là điểm bất động của `F`. Vì vậy, “một điểm bất động” và “điểm bất động được chọn làm ngữ nghĩa chương trình” không phải lúc nào cũng là cùng một khái niệm.

Trong lý thuyết ngữ nghĩa miền (*domain theory*), ta có thể xét các **hàm bộ phận**: một hàm có thể chỉ cho kết quả ở một số đầu vào, còn các đầu vào khác chưa có kết quả xác định (có thể biểu thị phép tính không kết thúc).

Ký hiệu:

- \(\bot\) (*bottom*) là phần tử “chưa có kết quả/không có thông tin tính toán” trong miền ngữ nghĩa; **không đồng nhất** với giá trị `undefined` của JavaScript.
- \(f\sqsubseteq g\) có nghĩa là thông tin đã xác định trong `f` cũng được `g` giữ nguyên; `g` có thể định nghĩa thêm kết quả.
- \(F^0(\bot)=\bot\), \(F^1(\bot)=F(\bot)\), \(F^2(\bot)=F(F(\bot))\), v.v.

Với các điều kiện miền thích hợp, như một **pointed \(\omega\)-CPO** và toán tử `F` **Scott-continuous**, định lý điểm bất động Kleene cho phép lấy:

\[
\operatorname{lfp}(F)
=\bigsqcup_{k\ge 0}F^k(\bot).
\]

\(\bigsqcup\) ở đây là cận trên bé nhất của chuỗi xấp xỉ ngày càng có nhiều thông tin. \(\operatorname{lfp}\) là **điểm bất động nhỏ nhất** theo thứ tự thông tin. Không nên bỏ các giả thiết liên tục và cấu trúc miền: không phải mọi toán tử tùy ý trên mọi tập đều có công thức này.

### Quan sát các xấp xỉ của giai thừa

Gọi `F` là toán tử xây hàm giai thừa ở mục 1. Bắt đầu từ hàm hoàn toàn chưa xác định:

| Xấp xỉ | Đầu vào đã có kết quả | Kết quả tiêu biểu |
| --- | --- | --- |
| \(h_0=\bot\) | Chưa có đầu vào nào | Chưa xác định ở mọi `n` |
| \(h_1=F(h_0)\) | `n = 0` | `h1(0) = 1` |
| \(h_2=F(h_1)\) | `n = 0, 1` | `h2(1) = 1` |
| \(h_3=F(h_2)\) | `n = 0, 1, 2` | `h3(2) = 2` |
| \(h_4=F(h_3)\) | `n = 0, 1, 2, 3` | `h4(3) = 6` |
| \(\bigsqcup_k h_k\) | Mọi số tự nhiên hữu hạn | Hàm giai thừa toán học |

Bước đầu đã cho kết quả ở `0` vì nhánh cơ sở **không cần gọi** hàm `h0`. Bước sau định nghĩa được `1` vì có thể dùng `h1(0)`; cứ thế, mỗi lần áp dụng `F` bổ sung một mức đệ quy có nghĩa.

Đây là cách diễn giải hình thức trực quan: **một định nghĩa đệ quy có thể được hiểu là giới hạn thông tin từ các phép khai triển hữu hạn**. Nó cũng giải thích vì sao nhánh cơ sở rất quan trọng trong phép tính kết thúc.

## 7. Điểm bất động không đồng nghĩa với tính kết thúc

Xét định nghĩa:

~~~ts
function forever(n: number): number {
  return forever(n);
}
~~~

Về hình thức, nó vẫn mô tả một phép tự tham chiếu. Nhưng với bất kỳ `n` nào, không có nhánh cơ sở và không có tiến triển về đầu vào. Thực thi trong JavaScript có thể dẫn tới tràn ngăn xếp; trong mô hình ngữ nghĩa hàm bộ phận, hàm này không tạo ra kết quả số nào và tương ứng với hành vi \(\bot\).

Sự khác biệt quan trọng:

- **Có thể viết được định nghĩa đệ quy:** tồn tại cách nối lời gọi hàm với chính nó.
- **Có nghĩa ngữ nghĩa:** lý thuyết có thể giải thích sự tự tham chiếu, kể cả trường hợp không kết thúc.
- **Kết thúc với đầu vào cụ thể:** trong số hữu hạn bước thực thi, hàm thực sự trả về kết quả.
- **An toàn tài nguyên:** ngay cả đệ quy kết thúc về mặt toán học cũng có thể tràn stack hoặc tốn bộ nhớ khi chạy.

### Chứng minh kết thúc bằng đại lượng giảm dần

Đối với giai thừa trên số nguyên không âm, có thể chọn **hàm đo** (*variant/ranking function*) là chính `n`:

1. Miền của `n` là tập số nguyên không âm, không có chuỗi giảm nghiêm ngặt vô hạn.
2. Nhánh cơ sở `n = 0` không tiếp tục gọi đệ quy.
3. Mỗi bước `n > 0` gọi `n - 1`, nhỏ hơn `n` và vẫn nằm trong miền.

Do đó, về mặt toán học, định nghĩa giai thừa kết thúc trên mọi số nguyên không âm. Với TypeScript thực thi bằng ngăn xếp lời gọi thông thường, đầu vào quá lớn vẫn có thể gây lỗi ngăn xếp trước khi hoàn tất; chứng minh kết thúc toán học không tự giải quyết giới hạn máy.

### Phân biệt tính đúng bằng quy nạp

Nếu muốn chứng minh `factorial(n) = n!`, ta có thể dùng quy nạp trên `n`: đúng ở `0`; giả sử đúng với `n-1`, nhánh đệ quy trả `n * (n-1)! = n!`. Chứng minh này khác với thao tác thử vài đầu vào bằng `console.log`; kiểm thử hữu ích nhưng không thay thế lập luận tổng quát.

## 8. Đệ quy, fold và sự chọn lựa ở mức thiết kế

Nhiều thuật toán đệ quy trên danh sách có thể diễn đạt bằng **fold**, là một hàm bậc cao ẩn cơ chế lặp/đệ quy sau giao diện nhỏ.

Ví dụ tính tổng:

~~~ts
const sum = (values: readonly number[]): number =>
  values.reduce((acc, value) => acc + value, 0);

console.log(sum([2, 3, 4])); // 9
console.log(sum([]));        // 0
~~~

Hình thức toán học của một fold trên danh sách:

\[
\operatorname{foldr}(c,z,[])
=z,
\]

\[
\operatorname{foldr}(c,z,x::xs)
=c(x,\operatorname{foldr}(c,z,xs)).
\]

Đây cũng là đệ quy có nhánh cơ sở và bước quy nạp, nhưng người dùng `foldr` chỉ cung cấp **luật kết hợp** `c` và **giá trị khởi đầu** `z`. Chọn `z` đúng quyết định ý nghĩa của danh sách rỗng.

Trong ứng dụng thực tế, nên ưu tiên phép duyệt có ý nghĩa cụ thể nếu nó diễn đạt đủ bài toán: `map`, `filter`, `reduce`, `some`, `find` hoặc fold trên cấu trúc cây. `fix` hữu ích nhất khi muốn mô hình hóa vòng đệ quy như một thực thể có thể truyền vào, thay đổi hoặc nghiên cứu, chẳng hạn viết bộ diễn giải nhỏ hay xây thư viện về cấu trúc đệ quy.

### Một ví dụ fold trên cây nhị phân

~~~ts
type Tree<T> =
  | { kind: "leaf"; value: T }
  | { kind: "branch"; left: Tree<T>; right: Tree<T> };

function foldTree<T, R>(
  tree: Tree<T>,
  onLeaf: (value: T) => R,
  onBranch: (left: R, right: R) => R
): R {
  if (tree.kind === "leaf") return onLeaf(tree.value);
  return onBranch(
    foldTree(tree.left, onLeaf, onBranch),
    foldTree(tree.right, onLeaf, onBranch)
  );
}

const example: Tree<number> = {
  kind: "branch",
  left: { kind: "leaf", value: 2 },
  right: {
    kind: "branch",
    left: { kind: "leaf", value: 3 },
    right: { kind: "leaf", value: 4 }
  }
};

const treeSum = foldTree(example, value => value, (a, b) => a + b);
console.log(treeSum); // 9
~~~

`foldTree` là một cách tái sử dụng **hình dạng đệ quy của cây**; các đối số `onLeaf` và `onBranch` chọn ý nghĩa phép gấp. Người sử dụng không cần lặp lại logic đi qua từng nhánh.

## 9. Đệ quy lười và sinh cấu trúc vô hạn

Trong bối cảnh đánh giá lười, ta có thể mô tả một cấu trúc vô hạn theo cách **sinh phần tiếp theo khi cần**, miễn mỗi phần tử có thể được tạo sau hữu hạn bước. Đặc tính này được gọi là **tính sản xuất** (*productivity*), khác với yêu cầu toàn bộ phép tính phải kết thúc.

Ví dụ minh họa một chuỗi số tự nhiên:

~~~ts
function* naturals(start = 0): Generator<number, void, unknown> {
  let current = start;

  while (true) {
    yield current;
    current += 1;
  }
}

const numbers = naturals();
console.log(numbers.next().value); // 0
console.log(numbers.next().value); // 1
console.log(numbers.next().value); // 2
~~~

Generator này không bao giờ tự kết thúc, nhưng mỗi lần `next()` có thể trả một phần tử trong hữu hạn bước. Trong ngôn ngữ có danh sách lười, ta có thể biểu diễn một chuỗi toàn số `1` theo dạng phương trình:

\[
\mathrm{ones}=1:\mathrm{ones}
\]

với `:` là phép tạo ô danh sách có đầu là `1` và đuôi được trì hoãn. Phương trình có điểm bất động là một danh sách vô hạn; người tiêu thụ chỉ yêu cầu tiền tố hữu hạn. **Tính sản xuất** đòi hỏi mỗi vòng đệ quy cung cấp được một phần kết quả trước khi lặp tiếp, thường được mô tả bằng *guarded corecursion*.

Cảnh báo: các thao tác yêu cầu gom **toàn bộ** đầu ra như `[...naturals()]` sẽ không kết thúc và có thể tiếp tục dùng thêm bộ nhớ. Ngoài ra, generator JavaScript là iterator có trạng thái thay đổi cục bộ; nó là công cụ minh họa đánh giá theo yêu cầu, không đồng nghĩa với danh sách bất biến được chia sẻ/memoize của mọi ngôn ngữ hàm.

## 10. Đánh đổi và giới hạn của biểu diễn đệ quy

| Cách biểu diễn | Ưu điểm | Hạn chế cần biết |
| --- | --- | --- |
| Đệ quy có tên | Rõ, gần công thức toán, dễ debug | Ngăn xếp có thể tăng theo độ sâu |
| `fix` qua closure | Tách luật một bước khỏi cơ chế tự tham chiếu | Trừu tượng hơn; cần bảo đảm `build` không gọi `self` khi khởi tạo |
| Tổ hợp tử `Y` | Minh họa đệ quy trong lambda calculus không định kiểu | Không thể bê nguyên vào call-by-value mà mong chạy đúng |
| Tổ hợp tử `Z` hoặc trì hoãn | Giải thích tự tham chiếu trong ngôn ngữ strict | Khó đọc và khó định kiểu khi mã hóa trực tiếp |
| Fold chuyên biệt | Tránh tự viết lại lời gọi đệ quy trên cấu trúc | Chỉ phù hợp nếu phép tính theo khuôn fold đó |
| Vòng lặp hoặc trampoline | Có thể kiểm soát độ sâu stack | Cần cấu trúc trạng thái hoặc trampoline rõ ràng |

Các ngôn ngữ và runtime khác nhau có quy tắc tối ưu lời gọi đuôi (*tail-call optimization*) khác nhau. **Không được mặc định** JavaScript/TypeScript sẽ tối ưu mọi đệ quy đuôi thành vòng lặp. Đối với độ sâu rất lớn, vòng lặp, fold lặp, hoặc trampoline có thể phù hợp hơn. Trampoline biến bước gọi tiếp thành một giá trị biểu diễn công việc, sau đó một vòng lặp điều phối thực hiện các bước đó mà không cần tăng độ sâu ngăn xếp theo từng bước.

Memoization có thể giảm việc tính lại trong một số hàm đệ quy (ví dụ Fibonacci ngây thơ), nhưng đổi lại dùng cache và yêu cầu quản lý vòng đời dữ liệu. Nếu hàm có tác dụng phụ như ghi log, gọi API hoặc sửa biến toàn cục, luật thay thế biểu thức của hàm thuần không còn áp dụng trực tiếp; cơ chế điểm bất động vẫn nối được lời gọi, nhưng suy luận về kết quả phải tính cả tác dụng phụ.

## 11. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
| --- | --- |
| “Điểm bất động là đầu vào `n` làm `f(n) = n`.” | Trong bài này, điểm bất động là **hàm `f`** thỏa `F(f) = f`. |
| “Tìm được fixed point thì chắc chắn chương trình kết thúc.” | Sai. Đệ quy có thể không có nhánh cơ sở hoặc không tiến gần nhánh cơ sở. |
| “`fix` tạo sẵn toàn bộ giá trị của hàm đệ quy.” | Sai. Nó nối lời gọi và quy tắc tính; kết quả được tính khi gọi. |
| “Mọi toán tử đều có một fixed point duy nhất.” | Sai. Cần xét miền, thứ tự và các giả thiết; có thể có nhiều hoặc không có điểm bất động theo mô hình. |
| “`Y` chạy giống nhau trong mọi chiến lược đánh giá.” | Sai. Call-by-value và non-strict evaluation khác nhau ở cách đánh giá tự áp dụng. |
| “`Z` bảo đảm mọi đệ quy chạy đúng và dừng.” | Sai. Nó giúp trì hoãn tự áp dụng trong tình huống thích hợp, không chứng minh kết thúc. |
| “Hàm thuần không thể đệ quy.” | Sai. Đệ quy thuần có thể tính kết quả chỉ từ đầu vào, không đụng trạng thái ngoài. |
| “Đệ quy trên cấu trúc vô hạn nhất định vô dụng.” | Không hẳn. Cấu trúc lười có thể cho tiền tố hữu hạn khi được định nghĩa có tính sản xuất. |

## 12. Bài tập tự kiểm tra

**Bài 1 — tìm toán tử trên hàm.** Viết toán tử `F(g)(n)` tương ứng với hàm tính tổng các số từ `0` đến `n`, với `sumTo(0) = 0` và `sumTo(n) = n + sumTo(n - 1)` khi `n > 0`. Chỉ ra nhánh cơ sở và điểm bất động cần tìm.

**Bài 2 — dùng `fix`.** Áp dụng hàm `fix` ở mục 3 để viết `sumToViaFix` trên số nguyên không âm. Kiểm tra `sumToViaFix(4)` cho kết quả bao nhiêu? Nêu điều kiện tránh đệ quy vô hạn.

**Bài 3 — xấp xỉ từ \(\bot\).** Với toán tử giai thừa, `F²(⊥)` cho giá trị ở những đầu vào nào? Vì sao `F³(⊥)` có thể trả giá trị `2` tại `n = 2`?

**Bài 4 — Y so với Z.** Trong một ngôn ngữ gọi theo giá trị, vì sao việc truyền trực tiếp kết quả của tự áp dụng vào `F` dễ dẫn đến lặp vô hạn? Thành phần `λv` trong `Z` giải quyết điều gì, và điều gì nó **không** bảo đảm?

**Bài 5 — đệ quy hay fold?** Một chương trình cần cộng các phần tử trong danh sách hữu hạn, còn một chương trình khác cần duyệt cấu trúc cú pháp đệ quy gồm nhiều kiểu nút. Khi nào `reduce` hoặc một `foldTree` chuyên biệt giúp giảm độ phức tạp so với viết hàm đệ quy bằng tay?

**Bài 6 — kết thúc và sản xuất.** Phân biệt `forever(n) = forever(n)` với generator `naturals()` ở mục 9 về khả năng cung cấp giá trị cho người tiêu thụ. Vì sao một phép chuyển generator vô hạn thành mảng toàn bộ vẫn có vấn đề?

**Gợi ý đối chiếu:** Bài 1: `F(g)(n) = (n === 0 ? 0 : n + g(n - 1))`, và `sumTo = F(sumTo)`. Bài 2: `fix<number, number>(recur => n => n === 0 ? 0 : n + recur(n - 1))` sau khi kiểm tra `n` là số nguyên không âm, kết quả `10`. Bài 3: `F²(⊥)` định nghĩa `0!` và `1!`; bước thứ ba dùng `1!` để tính `2!`. Bài 4: `λv` trì hoãn lời gọi tự áp dụng cho đến lúc có đối số; không bảo đảm chương trình kết thúc. Bài 5: fold thích hợp khi bài toán đi đúng hình dạng kết hợp của cấu trúc và không cần tự quản lý nhánh đệ quy. Bài 6: `forever` không cung cấp kết quả, còn `naturals` cho từng phần tử, nhưng không có “toàn bộ mảng hữu hạn” để vật chất hóa.

---

**Ghi nhớ:** Đệ quy có thể được viết dưới dạng **tìm một hàm `f` sao cho `F(f) = f`**. `fix` biến luật một bước thành hàm đệ quy; tổ hợp tử `Y` cho thấy tự tham chiếu xuất hiện từ lambda calculus không định kiểu, còn `Z` minh họa vai trò của việc trì hoãn trong ngôn ngữ strict. **Điểm bất động nhỏ nhất** giúp giải thích nghĩa của đệ quy theo các xấp xỉ thông tin, trong khi chứng minh kết thúc, tính sản xuất và giới hạn bộ nhớ/ngăn xếp là những câu hỏi riêng khi triển khai chương trình.
