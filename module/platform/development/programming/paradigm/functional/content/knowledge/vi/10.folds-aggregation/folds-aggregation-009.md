# Phép gấp trên cây và các kiểu dữ liệu đệ quy

Trong **Functional Programming**, *fold* (phép gấp) là cách **rút gọn một cấu trúc dữ liệu thành một kết quả bằng quy tắc kết hợp nhất quán**. Với danh sách, ta thường dùng `reduce` để biến nhiều phần tử thành tổng, tích, chuỗi hoặc đối tượng thống kê. Nhưng dữ liệu của chương trình không chỉ là danh sách phẳng: cây thư mục, biểu thức toán học, tài liệu HTML, cú pháp của ngôn ngữ lập trình và nhiều mô hình nghiệp vụ đều có cấu trúc **đệ quy**.

Ở những cấu trúc ấy, phép gấp diễn đạt một ý tưởng mạnh hơn `reduce` trên mảng: **xử lý các phần con theo cùng một quy tắc, sau đó dùng kết quả của chúng để tính kết quả cho phần cha**. Ta tách được hai điều:

- **Cách đi qua cấu trúc**: nút nào có con, lúc nào xử lý con, và khi nào dừng.
- **Cách tổng hợp kết quả**: nút lá đóng góp gì, nút cha kết hợp kết quả con ra sao.

Bài này thuộc phần **Gấp và tích lũy**. Sau khi học, bạn sẽ biết cách tự định nghĩa `fold` cho cây và kiểu dữ liệu đệ quy; dùng cùng một `fold` để tính tổng, đếm nút, tính chiều cao, chuyển đổi cấu trúc hoặc đánh giá cây biểu thức; đồng thời hiểu các giới hạn về thứ tự, độ sâu đệ quy, tác dụng phụ và hiệu năng.

## 1. Từ `reduce` trên danh sách đến `fold` trên cấu trúc đệ quy

Trong JavaScript/TypeScript, phép gấp danh sách thường bắt đầu từ giá trị tích lũy ban đầu rồi lần lượt kết hợp từng phần tử:

~~~ts
const values = [3, 5, 7];

const sum = values.reduce(
  (total, value) => total + value,
  0
);

console.assert(sum === 15);
~~~

Ta có thể đọc biểu thức là:

~~~text
               bước 1        bước 2         bước 3
Giá trị đầu: 0 ──(+ 3)──▶ 3 ──(+ 5)──▶ 8 ──(+ 7)──▶ 15
~~~

Một danh sách cũng có thể được mô hình hóa như dữ liệu đệ quy:

\[
\operatorname{List}(A) = \operatorname{Nil} \mid \operatorname{Cons}(A,\operatorname{List}(A))
\]

Nó có hai trường hợp: danh sách rỗng `Nil` và một phần tử `Cons` nối với phần danh sách còn lại. Trong TypeScript:

~~~ts
type List<A> =
  | Readonly<{ kind: "nil" }>
  | Readonly<{ kind: "cons"; head: A; tail: List<A> }>;

const numbers: List<number> = {
  kind: "cons",
  head: 3,
  tail: {
    kind: "cons",
    head: 5,
    tail: {
      kind: "cons",
      head: 7,
      tail: { kind: "nil" },
    },
  },
};

function foldList<A, R>(
  list: List<A>,
  onNil: R,
  onCons: (head: A, foldedTail: R) => R
): R {
  switch (list.kind) {
    case "nil":
      return onNil;
    case "cons":
      return onCons(
        list.head,
        foldList(list.tail, onNil, onCons)
      );
  }
}

const listSum = foldList(
  numbers,
  0,
  (head, sumOfTail) => head + sumOfTail
);

console.assert(listSum === 15);
~~~

Chú ý rằng `foldList` không chứa phép cộng. Hàm này chỉ biết **cấu trúc danh sách** và cách thay trường hợp `nil`/`cons` bằng các quy tắc do người gọi cung cấp. Vì `foldList` xử lý phần đuôi trước, ví dụ này tương ứng với *fold right* (`foldr`), thay vì *left fold* như `Array.prototype.reduce`. Cả hai cho tổng bằng nhau với các số nhỏ thông thường, nhưng **thứ tự kết hợp có thể làm thay đổi kết quả** khi phép toán không kết hợp hoặc có tác dụng phụ.

Chuyển sang cây, câu hỏi tương tự là: “Mỗi loại nút sẽ được thay bằng giá trị gì, và kết quả các cây con được kết hợp như thế nào?”

## 2. Cây nhị phân là một kiểu dữ liệu đệ quy

Ta bắt đầu bằng **cây nhị phân không rỗng**, gồm hai dạng nút:

1. Nút lá chứa một giá trị kiểu `A`.
2. Nút nhánh có đúng hai cây con, trái và phải.

Một mô tả gần với ký pháp đại số của kiểu dữ liệu là:

\[
\operatorname{Tree}(A)
= \operatorname{Leaf}(A)
\mid \operatorname{Branch}(\operatorname{Tree}(A),\operatorname{Tree}(A))
\]

Ví dụ cây chứa các giá trị `4`, `2` và `7`:

~~~text
               Branch
              /      \
          Leaf(4)    Branch
                    /      \
                Leaf(2)   Leaf(7)
~~~

Trong TypeScript, *discriminated union* giúp biểu diễn rõ hai trường hợp:

~~~ts
type Tree<A> =
  | Readonly<{
      kind: "leaf";
      value: A;
    }>
  | Readonly<{
      kind: "branch";
      left: Tree<A>;
      right: Tree<A>;
    }>;

const tree: Tree<number> = {
  kind: "branch",
  left: { kind: "leaf", value: 4 },
  right: {
    kind: "branch",
    left: { kind: "leaf", value: 2 },
    right: { kind: "leaf", value: 7 },
  },
};
~~~

Các nhánh trong `Tree<A>` mang giá trị phân biệt `kind`. Khi biết `kind === "leaf"`, trình kiểm tra kiểu xác định nút có `value`; khi biết `kind === "branch"`, nó xác định nút có `left` và `right`. Nhờ đó, mã không cần ép kiểu tùy tiện.

Kiểu này mô tả các **giá trị dạng cây hữu hạn, không có chu trình**, là đối tượng ta muốn xử lý. Tuy nhiên, `Readonly` chỉ ngăn một số phép gán khi kiểm tra kiểu; nó không tự đảm bảo đối tượng tại runtime không chứa chu trình hoặc không bị sửa qua tham chiếu khác. Với dữ liệu lấy từ JSON hay API, vẫn cần xác thực và quy định quyền sở hữu dữ liệu ở ranh giới ứng dụng.

## 3. Tách bước đệ quy khỏi quy tắc tổng hợp

Để tính tổng các nút lá, ta có thể viết trực tiếp:

~~~ts
function sumLeavesDirect(node: Tree<number>): number {
  if (node.kind === "leaf") {
    return node.value;
  }
  return sumLeavesDirect(node.left) +
    sumLeavesDirect(node.right);
}

console.assert(sumLeavesDirect(tree) === 13);
~~~

Để đếm số lá, ta gần như lặp lại cấu trúc duyệt cây:

~~~ts
function countLeavesDirect<A>(node: Tree<A>): number {
  if (node.kind === "leaf") {
    return 1;
  }
  return countLeavesDirect(node.left) +
    countLeavesDirect(node.right);
}

console.assert(countLeavesDirect(tree) === 3);
~~~

Hai hàm khác nhau ở **quy tắc giá trị lá**, nhưng giống nhau ở cách xử lý cây. Ta đưa phần lặp lại vào một hàm tổng quát:

~~~ts
type TreeAlgebra<A, R> = Readonly<{
  leaf: (value: A) => R;
  branch: (leftResult: R, rightResult: R) => R;
}>;

function foldTree<A, R>(
  node: Tree<A>,
  algebra: TreeAlgebra<A, R>
): R {
  switch (node.kind) {
    case "leaf":
      return algebra.leaf(node.value);
    case "branch": {
      const left = foldTree(node.left, algebra);
      const right = foldTree(node.right, algebra);
      return algebra.branch(left, right);
    }
  }
}
~~~

Hàm `foldTree` có hai trường hợp đối xứng với định nghĩa kiểu `Tree<A>`:

- Với `Leaf(value)`, dùng `algebra.leaf(value)` để chuyển giá trị lá thành kết quả kiểu `R`.
- Với `Branch(left, right)`, **gấp đệ quy** từng cây con thành `R`, rồi dùng `algebra.branch` để kết hợp hai kết quả kiểu `R` thành một kết quả `R`.

Tham số `R` không nhất thiết cùng kiểu với dữ liệu trong lá. Ta có thể gấp `Tree<number>` thành `number`, `string`, `boolean`, một đối tượng thống kê, hoặc thậm chí một cây mới.

Điểm khác biệt quan trọng: `algebra.branch` chỉ nhận **kết quả đã gấp của hai cây con**. Nó không cần biết hai cây con được duyệt thế nào. Trong ngôn ngữ lập trình hàm, cặp quy tắc `leaf`/`branch` có thể gọi là một **đại số gấp** (*fold algebra*).

## 4. Một cấu trúc, nhiều phép gấp

Sử dụng `foldTree` vừa định nghĩa, ta viết nhiều bài toán mà không lặp lại phần duyệt cây.

### 4.1. Tính tổng và đếm lá

~~~ts
const total = foldTree(tree, {
  leaf: (value) => value,
  branch: (left, right) => left + right,
});

const leafCount = foldTree(tree, {
  leaf: () => 1,
  branch: (left, right) => left + right,
});

console.assert(total === 13); // 4 + 2 + 7
console.assert(leafCount === 3);
~~~

Nhìn qua, hai lời gọi rất giống nhau. Sự khác biệt chỉ là **lá đóng góp giá trị nào**: số được lưu trong lá hay số lượng một lá.

### 4.2. Tính chiều cao của cây

Quy ước **chiều cao tính theo số nút** trên đường đi dài nhất từ gốc tới lá. Với quy ước này, cây chỉ có một lá cao `1`, còn một nút nhánh cao hơn cây con cao nhất một đơn vị:

~~~ts
const height = foldTree(tree, {
  leaf: () => 1,
  branch: (left, right) => 1 + Math.max(left, right),
});

console.assert(height === 3);
~~~

Nếu dùng quy ước số cạnh, lá sẽ có chiều cao `0`; cả hai quy ước đều có thể hợp lệ khi được nêu rõ. Chỉ thay quy tắc `leaf`, ta đã thay định nghĩa kết quả mà không đổi cách duyệt cây.

### 4.3. Tạo chuỗi thể hiện cấu trúc

~~~ts
const representation = foldTree(tree, {
  leaf: (value) => String(value),
  branch: (left, right) => "(" + left + " | " + right + ")",
});

console.assert(representation === "(4 | (2 | 7))");
~~~

Chuỗi trả về cho thấy `fold` không chỉ dùng để tính tổng. Quy tắc kết hợp tạo thành **biểu diễn mới của toàn cây**. Tuy nhiên, với cây rất lớn, nối chuỗi lặp lại có thể tạo chi phí sao chép đáng kể; phân tích hiệu năng cần xét cả chi phí của hàm kết hợp.

### 4.4. Tính nhiều thống kê trong một lần gấp

Đôi khi ta cần đồng thời tổng giá trị lá, số lá và chiều cao. Một giá trị `R` có thể là đối tượng chứa cả ba thông tin:

~~~ts
type TreeStats = Readonly<{
  sum: number;
  leafCount: number;
  height: number;
}>;

const stats: TreeStats = foldTree<number, TreeStats>(tree, {
  leaf: (value) => ({
    sum: value,
    leafCount: 1,
    height: 1,
  }),
  branch: (left, right) => ({
    sum: left.sum + right.sum,
    leafCount: left.leafCount + right.leafCount,
    height: 1 + Math.max(left.height, right.height),
  }),
});

console.assert(stats.sum === 13);
console.assert(stats.leafCount === 3);
console.assert(stats.height === 3);
~~~

Hàm gấp duyệt mỗi nút **một lần**, và mỗi kết quả cây con mang những thông tin cần để tổng hợp ở cha. Khi dữ liệu rất lớn hoặc khi phải tính nhiều chỉ số, cách này có thể tránh nhiều lần duyệt cây. Đổi lại, cấu trúc `TreeStats` và quy tắc kết hợp sẽ phức tạp hơn.

## 5. `fold` cũng có thể dựng một cây mới: liên hệ với `map`

Một phép biến đổi không nhất thiết phải rút gọn cây thành một số. Nếu kiểu kết quả `R` là **một cây**, phép gấp có thể thay từng lá và giữ nguyên cấu trúc nhánh:

~~~ts
function mapTree<A, B>(
  node: Tree<A>,
  transform: (value: A) => B
): Tree<B> {
  return foldTree<A, Tree<B>>(node, {
    leaf: (value) => ({
      kind: "leaf",
      value: transform(value),
    }),
    branch: (left, right) => ({
      kind: "branch",
      left,
      right,
    }),
  });
}

const multiplied = mapTree(tree, (value) => value * 10);

console.assert(foldTree(multiplied, {
  leaf: (value) => value,
  branch: (a, b) => a + b,
}) === 130);
~~~

`mapTree` trả về cây mới với các giá trị `40`, `20` và `70`; cây `tree` ban đầu vẫn giữ `4`, `2`, `7` khi đầu vào không bị chỉnh sửa từ bên ngoài. Hàm trên tạo các nút mới ở mọi mức, nên có chi phí bộ nhớ tương ứng với kích thước cây được dựng.

Ví dụ này chỉ ra quan hệ với **Functor** ở mức trực giác: `map` đổi giá trị chứa trong một cấu trúc mà giữ lại hình dạng cấu trúc. Khi chọn `R = Tree<B>` và tự dựng lại hai trường hợp `leaf`/`branch`, ta có thể biểu diễn phép ánh xạ ấy bằng chính `foldTree`. Nếu callback `transform` đọc hoặc sửa trạng thái bên ngoài, `mapTree` cũng không còn là phép biến đổi thuần.

## 6. Cây có số lượng con bất kỳ: `fold` trên *rose tree*

Cây nhị phân phù hợp với những cấu trúc mỗi nhánh có đúng hai con. Nhưng thư mục, cây danh mục hay giao diện thường có **không, một hoặc nhiều con**. Một mô hình khác là:

~~~ts
type RoseTree<A> = Readonly<{
  value: A;
  children: readonly RoseTree<A>[];
}>;

const categories: RoseTree<string> = {
  value: "Khóa học",
  children: [
    { value: "Toán", children: [] },
    {
      value: "Lập trình",
      children: [
        { value: "Hàm", children: [] },
        { value: "Đối tượng", children: [] },
      ],
    },
  ],
};
~~~

Điều kiện dừng bây giờ là nút có `children` rỗng. Một phép gấp tổng quát xử lý mọi con, sau đó chuyển giá trị nút hiện tại và **danh sách kết quả đã gấp của các con** thành kết quả cha:

~~~ts
function foldRose<A, R>(
  node: RoseTree<A>,
  combine: (value: A, childResults: readonly R[]) => R
): R {
  const childResults = node.children.map((child) =>
    foldRose(child, combine)
  );
  return combine(node.value, childResults);
}

const nodeCount = foldRose(
  categories,
  (_value, counts) =>
    1 + counts.reduce((total, count) => total + count, 0)
);

const maxDepth = foldRose(
  categories,
  (_value, depths) => 1 + Math.max(0, ...depths)
);

console.assert(nodeCount === 5);
console.assert(maxDepth === 3);
~~~

Sử dụng `Math.max(0, ...depths)` giúp lá có độ sâu `1`. Tuy nhiên, nếu một nút có số lượng con cực lớn, việc trải một mảng vào `Math.max` có thể vượt giới hạn số lượng đối số của runtime. Trong mã cần chịu tải lớn, một phép `reduce` để tìm giá trị lớn nhất sẽ ổn định hơn:

~~~ts
const maxDepthSafe = foldRose(
  categories,
  (_value, depths) => 1 + depths.reduce(
    (highest, depth) => Math.max(highest, depth),
    0
  )
);

console.assert(maxDepthSafe === 3);
~~~

Với cây nhị phân, `branch` nhận đúng hai kết quả; với `RoseTree`, `combine` nhận một mảng kết quả có độ dài bất kỳ. Cả hai đều cùng nguyên tắc: **gấp con trước, kết hợp ở cha sau**. Cần chú ý thứ tự con trong mảng nếu phép kết hợp phụ thuộc thứ tự, như nối chuỗi hay dựng giao diện.

## 7. Một ứng dụng điển hình: đánh giá cây biểu thức

Một **cây cú pháp trừu tượng** (*Abstract Syntax Tree*, AST) biểu diễn biểu thức qua những nút như hằng số, phép cộng và phép nhân. Đây là một kiểu dữ liệu đệ quy có **nhiều dạng nút**, mỗi dạng có số con khác nhau:

~~~ts
type Expr =
  | Readonly<{ kind: "num"; value: number }>
  | Readonly<{ kind: "add"; left: Expr; right: Expr }>
  | Readonly<{ kind: "mul"; left: Expr; right: Expr }>;

const expression: Expr = {
  kind: "mul",
  left: {
    kind: "add",
    left: { kind: "num", value: 2 },
    right: { kind: "num", value: 3 },
  },
  right: { kind: "num", value: 4 },
};

// Cấu trúc tương ứng: (2 + 3) * 4
~~~

Theo mô hình fold, **mỗi dạng nút cần một quy tắc tạo kết quả**:

~~~ts
type ExprAlgebra<R> = Readonly<{
  num: (value: number) => R;
  add: (left: R, right: R) => R;
  mul: (left: R, right: R) => R;
}>;

function foldExpr<R>(
  expr: Expr,
  algebra: ExprAlgebra<R>
): R {
  switch (expr.kind) {
    case "num":
      return algebra.num(expr.value);
    case "add":
      return algebra.add(
        foldExpr(expr.left, algebra),
        foldExpr(expr.right, algebra)
      );
    case "mul":
      return algebra.mul(
        foldExpr(expr.left, algebra),
        foldExpr(expr.right, algebra)
      );
  }
}
~~~

### 7.1. Đánh giá giá trị của biểu thức

~~~ts
const evaluation = foldExpr(expression, {
  num: (value) => value,
  add: (a, b) => a + b,
  mul: (a, b) => a * b,
});

console.assert(evaluation === 20);
~~~

### 7.2. Sinh lại biểu thức dạng chuỗi

~~~ts
const printed = foldExpr(expression, {
  num: (value) => String(value),
  add: (a, b) => "(" + a + " + " + b + ")",
  mul: (a, b) => "(" + a + " * " + b + ")",
});

console.assert(printed === "((2 + 3) * 4)");
~~~

### 7.3. Đếm số nút trong biểu thức

~~~ts
const expressionNodeCount = foldExpr(expression, {
  num: () => 1,
  add: (a, b) => 1 + a + b,
  mul: (a, b) => 1 + a + b,
});

console.assert(expressionNodeCount === 5);
~~~

Ba phép tính dùng chung một `foldExpr`; chỉ **đại số** `num`/`add`/`mul` thay đổi. Nếu ngôn ngữ bổ sung kiểu nút mới, ví dụ phép chia `div`, ta phải mở rộng định nghĩa `Expr`, hàm duyệt và mọi đại số tương ứng. Đó là một đánh đổi của cách tiếp cận theo *discriminated union*: thêm **một phép xử lý mới** khá dễ, nhưng thêm **một biến thể dữ liệu mới** cần xem lại các nơi xử lý cấu trúc.

AST trong thực tế còn có biến, phạm vi, kiểu dữ liệu, lỗi chia cho không và nhiều loại biểu thức khác. Khi đó, `R` có thể là kiểu `Result<Number, Error>` để diễn đạt thất bại hoặc là **một hàm nhận môi trường biến** để xử lý việc đánh giá phụ thuộc ngữ cảnh. Điều quan trọng vẫn là chọn kiểu kết quả thể hiện đúng nhu cầu, thay vì ép mọi trường hợp thành một số.

## 8. Tại sao phép gấp hoạt động? Suy luận theo cấu trúc

Với cây nhị phân đã định nghĩa, mọi nút hợp lệ thuộc đúng một trong hai trường hợp:

1. **Cơ sở:** `Leaf(value)` không có cây con. Giá trị kết quả được xác định trực tiếp bằng `algebra.leaf(value)`.
2. **Bước đệ quy:** `Branch(left, right)` có hai cây con. Giả sử phép gấp trả kết quả đúng trên cả `left` và `right`; khi đó `algebra.branch` kết hợp hai kết quả đúng thành kết quả của nút cha.

Đây chính là cách **quy nạp cấu trúc** (*structural induction*) giúp chứng minh tính đúng của các phép tính trên cây. Ví dụ với phép đếm lá:

\[
\operatorname{count}(\operatorname{Leaf}(v)) = 1
\]

\[
\operatorname{count}(\operatorname{Branch}(l,r))
= \operatorname{count}(l) + \operatorname{count}(r)
\]

Vì nút lá đóng góp đúng một lá và nhánh có tổng số lá bằng số lá của hai con, kết quả đúng cho mọi cây hữu hạn được tạo bởi hai dạng nút đó.

Ở mức trừu tượng hơn, **catamorphism** là tên thường dùng cho phép gấp đi theo cấu trúc của một kiểu dữ liệu đệ quy. Với cây, nó “thay thế” từng cấu tử `Leaf`/`Branch` bằng phép xử lý `leaf`/`branch`, đi từ các phần nhỏ tới toàn bộ. Bạn chưa cần biết biểu diễn kiểu cố định (*fixed point*) hay các định luật Functor để sử dụng `foldTree`; đó là những công cụ để khái quát hóa mẫu này cho nhiều kiểu dữ liệu đệ quy.

### Fold có nhất thiết cần phép kết hợp giao hoán hoặc kết hợp không?

**Không.** Định nghĩa `foldTree` ở trên chỉ yêu cầu hai callback tạo ra kết quả đúng kiểu `R`. Ví dụ nối chuỗi giữ nguyên trật tự trái và phải, dù nối chuỗi không giao hoán. Không có yêu cầu rằng `branch(a,b) === branch(b,a)`.

Tuy nhiên, nếu muốn **đổi thứ tự duyệt, cân bằng lại cây hoặc chạy song song rồi kết hợp kết quả theo cách khác**, phải xét các tính chất toán học của phép kết hợp. Tính **kết hợp** (*associativity*) và phần tử đơn vị thường rất hữu ích trong các phép tổng hợp có thể nhóm lại tùy ý. Với số thực IEEE 754, ngay cả phép cộng cũng có thể cho sai khác nhỏ do quy tắc làm tròn khi đổi thứ tự hoặc cách nhóm.

## 9. Điều gì không thể gói gọn trong một `fold` đơn giản?

Fold từ dưới lên rất phù hợp khi kết quả tại nút cha được tính chỉ từ:

- Dữ liệu riêng của nút hiện tại.
- Kết quả đã tính của các cây con.

Nhưng có các yêu cầu cần thêm ngữ cảnh hoặc thay đổi cách điều khiển:

| Nhu cầu | Giới hạn của fold từ dưới lên | Cách tiếp cận khả thi |
| --- | --- | --- |
| In đường dẫn đầy đủ từ gốc tới mỗi nút | Con cần biết tên những nút tổ tiên | Truyền ngữ cảnh từ trên xuống, dùng hàm nhận đường dẫn hoặc phép duyệt có tham số |
| Dừng ngay khi gặp nút thỏa điều kiện | `foldTree` hiện tại gấp cả trái và phải trước khi gọi `branch` | Dùng duyệt có dừng sớm hoặc biểu diễn lười |
| Đọc dữ liệu cho nút qua API | Bản thân I/O có độ trễ và lỗi | Đưa I/O vào phần điều phối hoặc dùng phép duyệt có kiểm soát effect |
| Tổng hợp một đồ thị có cạnh quay lại | Đệ quy cấu trúc thông thường có thể lặp vô hạn | Xác định quy tắc cho chu trình; dùng tập nút đã thăm hoặc thuật toán đồ thị |
| Dữ liệu lớn hơn ngăn xếp đệ quy | Call stack có thể tràn | Duyệt lặp với stack tường minh hoặc cơ chế trampoline |

**Ví dụ về dừng sớm:** Nếu muốn biết cây có lá mang giá trị `0` hay không, ta có thể viết một phép gấp:

~~~ts
const containsZero = foldTree(tree, {
  leaf: (value) => value === 0,
  branch: (left, right) => left || right,
});
~~~

Kết quả logic đúng cho cây hữu hạn có dữ liệu ổn định; nhưng `foldTree` hiện tại **đã tính cả hai cây con** trước khi callback `branch` thực hiện `left || right`. Vì vậy, dấu `||` không giúp tránh duyệt cây con bên phải. Nếu cần bỏ qua công việc sau khi gặp `0`, phải dùng một thuật toán duyệt có khả năng dừng sớm hoặc thiết kế callback nhận các phép tính trì hoãn.

### Hiểu đúng quan hệ với lazy evaluation

`foldTree` ở trên là **eager**: tính xong từng cây con trước khi kết hợp tại cha. Trong những ngôn ngữ có đánh giá lười hoặc khi dùng thunk/iterator, một phép gấp có thể được thiết kế để tính kết quả con khi thực sự cần. Tuy nhiên, **trì hoãn đánh giá** không tự động làm chương trình thuần, và cách chạy thực tế còn phụ thuộc vào semantics của ngôn ngữ.

### Hiểu đúng về tác dụng phụ

Ví dụ này có thể gấp ra một mảng thông báo cần ghi log, rồi để lớp bên ngoài thực hiện việc ghi:

~~~ts
const leafMessages = foldTree(tree, {
  leaf: (value) => ["leaf=" + value],
  branch: (left, right) => left.concat(right),
});

// Lớp điều phối quyết định lúc nào ghi:
leafMessages.forEach((message) => console.log(message));
~~~

Các callback của `foldTree` đang tạo **dữ liệu chuỗi**, còn `console.log` là tác dụng phụ được thực hiện sau. Cần chú ý rằng việc nối mảng lặp nhiều lần có thể tốn bộ nhớ và thời gian đối với cây lớn. Trong thực tế, có thể tích lũy theo một cấu trúc phù hợp hoặc duyệt các lá thành luồng để tránh tạo danh sách trung gian khổng lồ.

Một phép gấp chỉ được coi là thuần nếu **dữ liệu đầu vào ổn định và các callback đều thuần**. Nếu callback gọi API, sửa bộ đếm toàn cục hoặc ghi tệp, toàn bộ phép gấp sẽ có tác dụng phụ, kể cả khi tên hàm là `foldTree`.

## 10. Chi phí, độ sâu đệ quy và cấu trúc dùng chung

Giả sử cây hữu hạn có `n` nút và chiều cao `h`. Nếu phép kết hợp tại mỗi nút mất thời gian hằng số:

- **Thời gian:** phép gấp thăm mỗi nút một lần, nên `O(n)`.
- **Ngăn xếp đệ quy:** nhiều nhất khoảng `O(h)` lời gọi đang hoạt động. Cây cân bằng có thể có `h = O(log n)`; cây lệch sâu có thể có `h = O(n)`.
- **Bộ nhớ kết quả:** phụ thuộc kiểu `R`; phép tính một số khác với phép dựng một cây mới hay chuỗi lớn. `foldRose` còn tạo các mảng kết quả con trung gian.

Không nên hiểu `O(n)` là bảo đảm tuyệt đối cho mọi đại số. Nếu `branch` liên tục sao chép chuỗi hoặc mảng con, tổng chi phí có thể lớn hơn tuyến tính. Ví dụ, ghép hai chuỗi tạo một chuỗi mới có chi phí tỷ lệ chiều dài của chúng; nhiều lần ghép dọc một cây sâu có thể dẫn tới chi phí bậc hai trong những trường hợp nhất định.

### Cây quá sâu: khi nào dùng vòng lặp?

Một ví dụ chuyên biệt cho tổng lá có thể dùng stack tự quản lý:

~~~ts
function sumLeavesIterative(root: Tree<number>): number {
  const pending: Tree<number>[] = [root];
  let total = 0;

  while (pending.length > 0) {
    const current = pending.pop()!;

    if (current.kind === "leaf") {
      total += current.value;
    } else {
      pending.push(current.right);
      pending.push(current.left);
    }
  }

  return total;
}

console.assert(sumLeavesIterative(tree) === 13);
~~~

`pending` và `total` là trạng thái **cục bộ**, không sửa cây đầu vào và không tác động đến thế giới ngoài. Vì vậy, hàm vẫn có thể là thuần từ góc nhìn người gọi. Đây là một **thuật toán duyệt chuyên biệt**, không phải hàm `foldTree` tổng quát; muốn mô phỏng toàn bộ phép gấp từ dưới lên bằng stack tường minh, cần lưu thêm trạng thái để biết khi nào hai kết quả con đã sẵn sàng.

### Cây, DAG và đồ thị có chu trình không giống nhau

Trong thực tế, hai nhánh có thể trỏ tới **cùng một đối tượng con** (*shared subtree*), làm cấu trúc giống đồ thị không chu trình (DAG) hơn là cây không chia sẻ nút. `foldTree` sẽ xử lý đối tượng con đó **mỗi lần xuất hiện trên đường duyệt**, nên số lần xử lý có thể lớn hơn số đối tượng phân biệt. Nếu mục đích là đếm **số vị trí theo cấu trúc**, điều này có thể đúng. Nếu mục đích là đếm **số nút đối tượng duy nhất**, cần một quy tắc khác và có thể cần tập đã thăm.

Nếu một đối tượng con trỏ ngược về tổ tiên, phép gấp đệ quy thông thường có thể không kết thúc. `Readonly` và chú thích kiểu TypeScript **không ngăn được** việc tạo hoặc nhận chu trình tại runtime. Không nên âm thầm thêm memoization vào mọi phép gấp: với callback có tác dụng phụ hoặc khi yêu cầu tính theo từng lần xuất hiện, việc bỏ qua những đường đi lặp lại có thể làm đổi ý nghĩa kết quả.

## 11. Bài tập thực hành và cách tự kiểm tra

Sử dụng lại `Tree<number>` và `foldTree` đã định nghĩa ở mục 2–3.

**Bài 1 — Tìm giá trị lớn nhất trong cây không rỗng.** Viết `maxLeafValue(tree): number` bằng `foldTree`. Kết quả với cây mẫu phải là `7`. Vì `Tree<A>` đã định nghĩa luôn có ít nhất một lá, bài tập này không cần tạo giá trị khởi tạo vô nghĩa cho cây rỗng. Hãy thử cả trường hợp lá mang số âm.

**Bài 2 — Đếm số nhánh.** Viết `countBranches(tree): number` với quy tắc lá đóng góp `0` và nhánh đóng góp `1 + left + right`. Kết quả với cây mẫu phải là `2`.

**Bài 3 — Kiểm tra mọi lá thỏa điều kiện.** Viết `allLeavesPositive(tree): boolean`. Lá chỉ đạt khi giá trị lớn hơn `0`; nhánh kết hợp hai kết quả bằng `&&`. Với cây mẫu, kết quả phải là `true`. Sau đó thay một lá bằng `0` và giải thích vì sao phép gấp đang dùng vẫn duyệt toàn bộ cây.

**Bài 4 — Chuyển đổi hình dạng.** Viết `mirrorTree(tree): Tree<number>` bằng `foldTree`; ở quy tắc nhánh, đổi vị trí kết quả trái và phải. Với cây mẫu, chuỗi biểu diễn theo quy tắc `leaf: String` và `branch: "(" + left + " | " + right + ")"` phải chuyển từ `"(4 | (2 | 7))"` thành `"((7 | 2) | 4)"`. Đảm bảo cây đầu vào không bị sửa.

**Bài 5 — Tổng hợp nhiều chỉ số.** Bổ sung `branchCount` vào `TreeStats` của mục 4.4. Kiểm tra: `sum = 13`, `leafCount = 3`, `branchCount = 2` và `height = 3`. Giải thích vì sao một lần gấp vẫn đủ để tính cả bốn giá trị.

Để tự đánh giá lời giải, hãy kiểm tra ít nhất bốn điểm: đúng giá trị cơ sở tại lá; đúng phép kết hợp ở nhánh; không sửa cây đầu vào; và nhận diện rõ phép kết hợp nào **phụ thuộc thứ tự**. Với các bài tập có xử lý chuỗi, đặc biệt cần thử cây chỉ có một lá và cây nhiều mức lồng nhau.

## Ghi nhớ

**Fold trên cây là phép biến đổi có cấu trúc từ dưới lên:** mỗi cây con được biến thành một kết quả trung gian, rồi các kết quả ấy được kết hợp ở nút cha. Định nghĩa kiểu dữ liệu đệ quy cho biết những trường hợp cần xử lý; đại số gấp quy định cách mỗi trường hợp tạo kết quả. Cùng một hàm duyệt có thể tính tổng, chiều cao, số nút, xây dựng chuỗi hoặc dựng một cây mới.

Tư duy này kết nối **hàm thuần, dữ liệu bất biến, hàm bậc cao, hợp thành và đệ quy** trong một mô hình cụ thể. Nó giúp tách logic duyệt khỏi logic nghiệp vụ và tạo điều kiện suy luận theo cấu trúc. Khi đưa vào phần mềm thực tế, cần quan tâm đến kiểu dữ liệu rỗng, ngữ cảnh từ tổ tiên, khả năng dừng sớm, tác dụng phụ, mức tiêu thụ bộ nhớ, độ sâu call stack và việc dữ liệu có thực sự là cây hữu hạn hay là đồ thị có chia sẻ hoặc chu trình.
