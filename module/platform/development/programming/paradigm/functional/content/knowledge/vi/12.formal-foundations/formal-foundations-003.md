# Biến tự do, biến bị ràng buộc và phạm vi tên

Trong lập trình hàm (*functional programming*), ta thường xem chương trình như sự kết hợp của các hàm và biểu thức. Nhưng để hiểu đúng một hàm, ta cần biết mỗi tên biến trong biểu thức **được khai báo ở đâu**, **bị ràng buộc bởi cấu trúc nào** và **được phép tham chiếu trong phạm vi nào**. Ba khái niệm nền tảng là **biến tự do** (*free variable*), **biến bị ràng buộc** (*bound variable*) và **phạm vi tên** (*scope*).

Các khái niệm này xuất phát từ phép tính lambda (*lambda calculus*), đồng thời giải thích nhiều hành vi thực tế trong JavaScript/TypeScript, Haskell, Scala và các ngôn ngữ hỗ trợ hàm bậc cao: closure giữ lại biến nào, vì sao đổi tên tham số phải cẩn thận, khi nào thay một biểu thức bằng biểu thức khác làm chương trình đổi nghĩa, và vì sao việc đọc trạng thái bên ngoài có thể ảnh hưởng tính thuần khiết.

**Trọng tâm bài:** phân biệt *lần xuất hiện của tên biến* với *nơi khai báo ràng buộc tên ấy*. Một biểu thức có thể chứa cả lần xuất hiện **tự do** và **bị ràng buộc** của cùng một tên. Để kết luận, phải xem **cấu trúc cú pháp và phạm vi**, không chỉ nhìn chuỗi ký tự.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Nhận diện biến tự do và lần xuất hiện của biến bị ràng buộc trong biểu thức lambda, kể cả khi các hàm lồng nhau và trùng tên tham số.
2. Tính tập biến tự do `FV(M)` bằng quy tắc đệ quy trên cấu trúc biểu thức.
3. Giải thích **lexical scope**, **shadowing** và **closure**, đồng thời phân biệt biến tự do *so với một hàm con* và biến đã được ràng buộc *ở chương trình bao ngoài*.
4. Kiểm tra tính đúng đắn của phép đổi tên biến bị ràng buộc (*alpha-renaming*) và phép thay thế tránh bắt biến (*capture-avoiding substitution*).
5. Truy vết một bước rút gọn beta (*beta-reduction*) mà không vô tình làm thay đổi liên kết tên.
6. Ứng dụng các nguyên tắc này khi viết, đọc và tái cấu trúc mã theo phong cách lập trình hàm.

## 1. Từ tên biến đến liên kết tên

Xét hai biểu thức TypeScript:

```ts
const square = (x: number): number => x * x;

const taxRate = 0.1;
const addTax = (amount: number): number =>
  amount * (1 + taxRate);
```

Trong `square`, mọi lần dùng `x` trong thân hàm đều do tham số `x` của chính hàm ràng buộc. Còn trong `addTax`, `amount` được ràng buộc bởi tham số; `taxRate` được tìm trong **môi trường bên ngoài** của biểu thức hàm.

Vì vậy, khi chỉ xét biểu thức hàm `(amount) => amount * (1 + taxRate)`:

- `amount` là một **biến bị ràng buộc** trong biểu thức đó.
- `taxRate` là một **biến tự do** của biểu thức hàm đó.

Khi xét **cả chương trình có khai báo `const taxRate = 0.1`**, tên `taxRate` lại có nơi khai báo ở phạm vi bao ngoài. “Tự do” là khái niệm **tương đối với biểu thức được xét**, không có nghĩa “chưa được khai báo ở bất cứ đâu”.

Thuật ngữ cần nhớ:

| Thuật ngữ | Ý nghĩa |
| --- | --- |
| **Lần xuất hiện của biến** (*variable occurrence*) | Một chỗ tên biến xuất hiện khi biểu thức dùng giá trị của nó |
| **Binder** (*cấu trúc ràng buộc*) | Cấu trúc khai báo tên và xác định những lần xuất hiện nào thuộc về tên đó, ví dụ `λx.` hoặc tham số hàm |
| **Phạm vi** (*scope*) | Phần biểu thức mà binder có hiệu lực |
| **Bound occurrence** | Lần xuất hiện của biến được liên kết với một binder bên trong biểu thức đang xét |
| **Free occurrence** | Lần xuất hiện không thuộc phạm vi binder tương ứng nào bên trong biểu thức đang xét |
| **Shadowing** (*che khuất tên*) | Binder bên trong khai báo trùng tên binder bên ngoài và được ưu tiên khi phân giải lần xuất hiện trong phạm vi của nó |

Trong một hàm, tên tham số **không phải** là một lần đọc giá trị; đó là vị trí **khai báo ràng buộc**. Khi nói `x` “bị ràng buộc”, ta thường muốn nói đến **những lần xuất hiện của `x` trong thân hàm** được binder đó ràng buộc.

## 2. Ngôn ngữ tối giản của phép tính lambda

Để tập trung vào tên và phạm vi, phép tính lambda không kiểu (*untyped lambda calculus*) dùng ba dạng biểu thức:

```text
M, N ::= x             // Biến
      | (M N)           // Áp dụng hàm M cho đối số N
      | (λx. M)         // Hàm có tham số x, thân M
```

Trong đó:

- `x` là một tên biến, ví dụ `x`, `y`, `f`.
- `(M N)` là **phép áp dụng**: sử dụng `M` như hàm với đối số `N`.
- `λx. M` là **trừu tượng lambda** (*lambda abstraction*): tạo một hàm có tham số `x` và thân `M`.

Ví dụ:

| Lambda calculus | Ý nghĩa gần đúng trong TypeScript |
| --- | --- |
| `λx. x` | `(x) => x` |
| `λx. λy. x` | `(x) => (y) => x` |
| `(λx. x) y` | `((x) => x)(y)` |
| `λf. λx. (f x)` | `(f) => (x) => f(x)` |

Trong các biểu thức lambda, **`λx.` ràng buộc tên `x` trong chính phần thân `M`**. Một biến có thể xuất hiện nhiều lần trong thân và đều thuộc cùng binder, miễn không bị một binder `λx.` gần hơn che khuất.

Quy ước đọc thường gặp: áp dụng hàm kết hợp về trái, ví dụ `f x y` được hiểu là `((f x) y)`; thân sau ký hiệu `λx.` kéo dài về phía phải theo dấu ngoặc, ví dụ `λx. x y` là `λx. (x y)`. Trong các ví dụ dễ gây nhầm, bài này viết thêm dấu ngoặc.

## 3. Xác định biến tự do và biến bị ràng buộc

### 3.1. Ví dụ đơn giản

```text
λx. (x y)
```

Binder `λx.` có phạm vi là `(x y)`. Lần xuất hiện `x` trong thân được ràng buộc bởi `λx.`; còn `y` không có binder `λy.` nào bên trong toàn biểu thức, nên `y` **tự do**.

```text
       binder λx
          |
          v
        λx. (x y)
             | |
             | +--- y tự do
             +----- x bị λx ràng buộc
```

Tương tự, `λx. x` **không có biến tự do**. Nhưng `λx. y` vẫn có biến tự do `y`, dù có khai báo một tham số `x` không được sử dụng.

### 3.2. Tính tập biến tự do `FV(M)`

Ký hiệu `FV(M)` (*free variables*) là **tập hợp tên có ít nhất một lần xuất hiện tự do trong biểu thức `M`**. Với ba dạng cú pháp cơ bản:

\[
\begin{aligned}
FV(x) &= \{x\}\\
FV(M\ N) &= FV(M)\cup FV(N)\\
FV(\lambda x.\,M) &= FV(M)\setminus\{x\}
\end{aligned}
\]

Giải thích:

1. Một biến đứng đơn lẻ `x` là tự do trong chính biểu thức `x` vì chưa có binder nào bên trong biểu thức đó.
2. Trong phép áp dụng `(M N)`, tập biến tự do là **hợp** của hai phía.
3. Trong `λx. M`, binder `λx.` ràng buộc những lần xuất hiện tự do của `x` trong `M`, nên ta bỏ `x` khỏi tập `FV(M)`.

**Chú ý:** `FV` là một **tập hợp**, không đếm số lần xuất hiện. `FV((x x)) = {x}`, dù tên `x` được dùng hai lần.

Ví dụ:

| Biểu thức `M` | `FV(M)` | Giải thích |
| --- | --- | --- |
| `x` | `{x}` | Chưa có binder |
| `λx. x` | `∅` | `x` được ràng buộc |
| `λx. y` | `{y}` | `x` không được dùng, `y` tự do |
| `λx. (x y)` | `{y}` | `x` bị ràng buộc, `y` tự do |
| `(λx. x) x` | `{x}` | `x` bên phải ứng dụng nằm **ngoài** phạm vi `λx` |
| `λx. λy. (x y)` | `∅` | `x` và `y` đều được ràng buộc |
| `λx. (x (λx. x))` | `∅` | Hai binder cùng tên, mỗi cái ràng buộc phần thân của mình |
| `(λx. (x y)) (λy. (y z))` | `{y, z}` | `y` tự do bên trái, bị ràng buộc bên phải; `z` tự do |

Một biểu thức có `FV(M) = ∅` được gọi là **biểu thức đóng** (*closed term*). Biểu thức có biến tự do được gọi là **biểu thức mở** (*open term*). “Đóng” chỉ nói về liên kết tên; nó **không** bảo đảm biểu thức sẽ kết thúc khi chạy. Trong phép tính lambda không kiểu, vẫn có các biểu thức đóng không kết thúc.

### 3.3. Một tên có thể vừa có lần xuất hiện tự do vừa có lần xuất hiện bị ràng buộc

Xét:

```text
(λx. x) x
```

`x` trong thân `λx. x` được ràng buộc. Nhưng `x` phía bên phải của phép áp dụng nằm **ngoài phạm vi** của `λx.` và là một lần xuất hiện tự do. Vì vậy toàn biểu thức có `FV = {x}`.

Điều này giải thích vì sao không nên kết luận “biến `x` đã bị ràng buộc trong toàn bộ chương trình” chỉ vì nhìn thấy một `λx`: ta phải xét **từng lần xuất hiện**.

## 4. Phạm vi lồng nhau và shadowing

Trong biểu thức lambda lồng nhau, binder **gần lần xuất hiện nhất và có phạm vi bao phủ lần xuất hiện đó** quyết định liên kết tên.

```text
λx. ((λx. x) x)
```

Các lần xuất hiện của `x` được đọc như sau:

- `x` trong thân của `λx` **bên trong** được liên kết với binder bên trong.
- `x` ở đối số của `(λx. x) x` được liên kết với binder `λx` **bên ngoài**.
- Không có lần xuất hiện `x` tự do trong **toàn bộ** biểu thức này.

Binder bên trong `λx` **che khuất** (*shadow*) binder bên ngoài trong phạm vi của chính nó. Việc trùng tên không đồng nghĩa hai binder biểu diễn cùng một biến.

Một ví dụ khác:

```text
λx. (λy. (x (λx. (x y))))
```

Phân tích theo chiều từ trong ra ngoài:

1. `x` trong `λx. (x y)` bên trong cùng thuộc binder `λx` **trong cùng**.
2. `y` trong `(x y)` thuộc binder `λy` ở lớp giữa.
3. Binder `λx` ngoài cùng bị che khuất ở phần thân của binder `λx` trong cùng; trong ví dụ này, tham số `x` ngoài cùng không có lần sử dụng nào.
4. Toàn biểu thức đóng: `FV = ∅`.

Các quy tắc tương tự xuất hiện trong ngôn ngữ thực: tham số hàm, biến cục bộ, khai báo `let` và nhánh mẫu (*pattern matching*) đều có thể tạo phạm vi mới. Tuy nhiên **phạm vi cụ thể của từng dạng cú pháp** phải đọc theo định nghĩa của ngôn ngữ.

### Phân biệt `let` không đệ quy và `letrec`

Trong một ngôn ngữ hàm dùng cú pháp `let` **không đệ quy**:

```text
let x = M in N
```

Tên `x` được ràng buộc trong `N` nhưng **không** được ràng buộc bởi chính `let` đó trong `M`. Vì thế, trong mô hình này:

\[
FV(\mathrm{let}\ x=M\ \mathrm{in}\ N)
=FV(M)\cup(FV(N)\setminus\{x\}).
\]

Ví dụ `let x = y in x` có biến tự do `y`, không có biến tự do `x`.

Ngược lại, `letrec` hoặc dạng khai báo đệ quy phù hợp cho phép tên đã khai báo hiện diện **trong biểu thức định nghĩa chính nó**, giúp mô tả hàm đệ quy. Đây là khác biệt về quy tắc phạm vi, không phải chỉ khác cách viết. **Không lấy quy tắc `let` trừu tượng này áp dụng máy móc cho JavaScript `let`**: khai báo `let` trong JavaScript có phạm vi khối và quy tắc *temporal dead zone* riêng.

## 5. Đổi tên biến bị ràng buộc: alpha-equivalence

Đối với phép tính lambda thuần khiết, bản thân **tên** của biến bị ràng buộc không quan trọng bằng **quan hệ liên kết** giữa binder và các lần xuất hiện.

Ví dụ:

```text
λx. x
λz. z
```

Hai biểu thức này khác chuỗi ký tự nhưng có cùng cấu trúc liên kết: “nhận một tham số rồi trả về chính tham số đó”. Chúng **tương đương alpha** (*alpha-equivalent*), viết `λx. x ≡α λz. z`.

Tương tự:

```text
λx. λy. (x y)
  ≡α
λa. λb. (a b)
```

Trong cả hai, biến ở vị trí áp dụng hàm thứ nhất trỏ tới **tham số ngoài**, biến thứ hai trỏ tới **tham số trong**.

Nhưng không phải phép đổi tên nào cũng an toàn:

```text
λx. λy. x
```

Nếu đổi `x` ngoài cùng thành `y` một cách tùy tiện, ta có thể viết nhầm:

```text
λy. λy. y           // KHÔNG alpha-equivalent với biểu thức gốc
```

Trong biểu thức mới, `y` ở thân bị binder `λy` **trong cùng** ràng buộc; trước đó, `x` ở thân thuộc binder **ngoài cùng**. Ta đã làm thay đổi ý nghĩa liên kết.

Cách đổi tên đúng là chọn một tên **mới** không gây xung đột, ví dụ:

```text
λx. λy. x
  ≡α
λa. λy. a
```

Quy tắc thực hành: khi đổi tên một binder, phải đổi **đúng những lần xuất hiện thuộc binder ấy**, không đụng đến những lần xuất hiện tự do hoặc lần xuất hiện thuộc binder khác; tên mới không được vô tình bắt biến. Compiler, trình biến đổi AST và công cụ refactor cần bảo toàn điều kiện này.

### Một cách nhìn nâng cao: de Bruijn index

Để tránh phải phân biệt các tên như `x`, `y`, nhiều biểu diễn hình thức dùng **chỉ số de Bruijn**: `0` trỏ tới binder gần nhất, `1` trỏ tới binder ngoài nó một tầng, v.v. Theo quy ước này:

```text
λx. λy. y   →   λ. λ. 0
λx. λy. x   →   λ. λ. 1
```

Hai biểu thức alpha-equivalent khi được chuyển sang biểu diễn chỉ số phù hợp sẽ có cùng cấu trúc, giúp giảm vấn đề đổi tên. Đổi lại, phép thay thế với chỉ số đòi hỏi thao tác **dịch chỉ số** khi đi qua binder.

## 6. Phép thay thế và nguy cơ bắt nhầm biến

Một bước tính toán cơ bản trong lambda calculus là **rút gọn beta** (*beta-reduction*):

\[
(\lambda x.\,M)\ N \longrightarrow_\beta M[x:=N].
\]

Ký hiệu `M[x := N]` nghĩa là **thay mọi lần xuất hiện tự do của `x` trong `M` bằng biểu thức `N`**, đồng thời **không làm thay đổi những liên kết tên vốn có**. Phép thay thế đúng được gọi là **capture-avoiding substitution** (*thay thế tránh bắt biến*).

### 6.1. Ví dụ không có xung đột

```text
((λx. (x x)) (λz. z))
    →β
((λz. z) (λz. z))
```

Ta thay hai lần xuất hiện của tham số `x` trong thân bằng đối số `λz. z`. Hai bản sao của đối số là những biểu thức đóng; không có biến tự do nào bị binder khác bắt nhầm.

### 6.2. Ví dụ dễ sai: biến tự do bị bắt

Xét:

```text
((λx. (λy. x)) y)
```

Trong toàn biểu thức, `y` ở **đối số** là tự do. Nếu chỉ “thay chữ `x` bằng chữ `y`” trong thân, ta có:

```text
λy. y               // SAI: y tự do của đối số đã bị λy bắt
```

Kết quả này là hàm đồng nhất, trong khi biểu thức ban đầu mô tả một hàm trả lại giá trị của `y` **từ môi trường bên ngoài**, bất kể tham số của hàm mới là gì.

Cần đổi tên binder `λy` trong thân sang một tên tươi (*fresh name*) như `z` trước:

```text
((λx. (λy. x)) y)
    ≡α
((λx. (λz. x)) y)
    →β
λz. y               // ĐÚNG: y vẫn tự do
```

Kiểm tra bằng tập biến tự do: trước khi rút gọn, toàn ứng dụng có `FV = {y}`; kết quả đúng `λz. y` cũng có `FV = {y}`. Kết quả sai `λy. y` lại có `FV = ∅`. Việc một biến tự do biến mất trong ví dụ này cho thấy ta đã đổi nghĩa của biểu thức.

Một ví dụ có cả tham số ngoài và tham số trong:

```text
((λx. λy. (x y)) y)
  ≡α
((λx. λz. (x z)) y)
  →β
λz. (y z)
```

Trong kết quả, `z` bị ràng buộc bởi lambda; `y` vẫn tự do như lúc nó được cung cấp ở đối số.

### 6.3. Quy tắc thay thế theo cấu trúc

Đặt `[x := N]M` là phép thay thế tránh bắt biến của `N` cho các lần xuất hiện tự do của `x` trong `M`. Ta có những trường hợp chính:

\[
\begin{aligned}
[x:=N]x &= N,\\
[x:=N]y &= y \quad (y\ne x),\\
[x:=N](M\ P) &= ([x:=N]M)\ ([x:=N]P),\\
[x:=N](\lambda x.\,M) &= \lambda x.\,M.
\end{aligned}
\]

Trường hợp cuối cần chú ý: khi gặp một `λx.` **mới**, những lần xuất hiện của `x` trong thân của binder đó thuộc binder mới; vì vậy phép thay thế cho `x` từ môi trường ngoài phải **dừng tại binder này**.

Khi gặp `λy. M` với `y ≠ x`:

- Nếu `y ∉ FV(N)`, có thể giữ nguyên binder: `[x := N](λy. M) = λy. ([x := N]M)`.
- Nếu `y ∈ FV(N)`, phải tránh để `λy` bắt các biến `y` tự do có thể xuất hiện trong `N`. Một cách an toàn là **đổi alpha** binder `y` sang một tên tươi `z` (không đụng độ với các tên đang liên quan), rồi tiếp tục thay thế.

Đây là lý do bộ thay thế trong interpreter hoặc compiler phải làm việc trên **cây cú pháp có cấu trúc liên kết**, chứ không thể dùng thay thế chuỗi văn bản thông thường.

## 7. Phạm vi từ vựng và closure trong JavaScript/TypeScript

Trong ngôn ngữ thực, một biểu thức hàm có thể chứa tên tự do **so với bản thân biểu thức**, nhưng vẫn chạy được vì tên ấy được phân giải trong **môi trường từ vựng** (*lexical environment*) khi hàm được tạo.

Ví dụ:

```ts
function makeAdder(base: number): (value: number) => number {
  return (value: number) => base + value;
}

const add10 = makeAdder(10);

console.log(add10(7));  // 17
console.log(add10(12)); // 22
```

Trong biểu thức hàm **trả về** `(value) => base + value`:

- `value` bị ràng buộc bởi tham số của hàm trong.
- `base` là biến tự do **so với hàm trong**.
- Nhưng `base` đã được ràng buộc bởi tham số của `makeAdder` ở phạm vi ngoài.

Khi `makeAdder(10)` trả về, hàm trong vẫn có quyền truy cập **liên kết `base` thuộc lần gọi đã tạo ra nó**. Hàm đi kèm môi trường cần thiết để giải quyết các tên tự do đó được gọi là **closure** (*bao đóng*). Đây là nền tảng của các hàm bậc cao, kỹ thuật cấu hình một hàm bằng tham số (*partial application*), và nhiều cách xây dựng API hàm.

### 7.1. Lexical scope khác tìm tên theo người gọi

```ts
const rate = 2;

function multiply(value: number): number {
  return value * rate;
}

function run(): number {
  const rate = 100;
  return multiply(3);
}

console.log(run()); // 6, không phải 300
```

`multiply` tìm `rate` theo **vị trí khai báo hàm trong mã nguồn**, nơi `rate` bằng `2`, chứ không tìm biến `rate` cục bộ của hàm `run` đang gọi nó. Cách này gọi là **lexical/static scoping**. Một số mô hình hoặc ngôn ngữ khác có **dynamic scoping**, trong đó môi trường gọi có thể tham gia phân giải tên; đó **không phải** quy tắc phân giải biến từ vựng của JavaScript.

### 7.2. Closure lưu liên kết, không nhất thiết lưu một bản chụp giá trị

```ts
function makeRateReader(): () => number {
  let rate = 0.1;

  const read = () => rate;
  rate = 0.2;

  return read;
}

const readRate = makeRateReader();
console.log(readRate()); // 0.2
```

Hàm `read` giữ quyền truy cập đến **liên kết có thể thay đổi** `rate`. Trong ví dụ, giá trị đã đổi trước khi trả về closure. Closure không mặc định sao chép mọi giá trị tại thời điểm tạo hàm.

Ta còn có thể tạo một trạng thái được chia sẻ và chủ động thay đổi:

```ts
function makeCounter() {
  let count = 0;

  return () => {
    count += 1;
    return count;
  };
}

const next = makeCounter();
next(); // 1
next(); // 2
```

`count` là biến tự do **so với lambda được trả về**, nhưng được ràng buộc bởi khai báo trong `makeCounter`. Closure này có trạng thái nội bộ biến đổi theo các lần gọi. Vì thế, **có closure hoặc có biến tự do không chứng minh một hàm là thuần khiết**.

### 7.3. Shadowing trong ngôn ngữ thực

```ts
const name = 'outer';

function show(name: string): string {
  const render = (suffix: string) => name + suffix;
  return render('!');
}

show('inner'); // 'inner!'
```

Trong `render`, `suffix` bị ràng buộc bởi tham số của chính hàm trong; `name` được ràng buộc bởi tham số của `show`. Khai báo `name` ngoài cùng bị **che khuất**, không được dùng ở đây.

Một giới hạn cần nhớ: **phạm vi tên** và **thời điểm có thể đọc giá trị** là hai câu hỏi khác nhau. JavaScript `let`/`const` có *temporal dead zone*: tên có thể đã thuộc phạm vi khối, nhưng truy cập nó trước khi khởi tạo sẽ gây `ReferenceError`.

## 8. Tính biến tự do trên AST bằng TypeScript

Phép tính `FV` có thể triển khai trực tiếp thành đệ quy trên cây cú pháp trừu tượng (*abstract syntax tree*, AST). Ví dụ sau cố tình chỉ hỗ trợ ba dạng của lambda calculus, giúp thấy rõ sự tương ứng giữa định nghĩa toán học và code:

```ts
type Term =
  | Readonly<{ kind: 'var'; name: string }>
  | Readonly<{ kind: 'app'; fn: Term; arg: Term }>
  | Readonly<{ kind: 'lam'; param: string; body: Term }>;

function freeVariables(term: Term): Set<string> {
  switch (term.kind) {
    case 'var':
      return new Set([term.name]);

    case 'app':
      return new Set([
        ...freeVariables(term.fn),
        ...freeVariables(term.arg),
      ]);

    case 'lam': {
      const result = freeVariables(term.body);
      result.delete(term.param);
      return result;
    }
  }
}

// Biểu thức: (λx. (x y)) z
const example: Term = {
  kind: 'app',
  fn: {
    kind: 'lam',
    param: 'x',
    body: {
      kind: 'app',
      fn: { kind: 'var', name: 'x' },
      arg: { kind: 'var', name: 'y' },
    },
  },
  arg: { kind: 'var', name: 'z' },
};

console.log([...freeVariables(example)].sort()); // ['y', 'z']
```

Các điểm đáng chú ý:

1. `var` đóng góp tên của chính nó vào tập biến tự do.
2. `app` hợp tập biến tự do ở phía hàm và phía đối số.
3. `lam` tính tập biến tự do của thân, rồi loại đi tham số bị binder ấy ràng buộc.
4. `result.delete(...)` thay đổi một `Set` **vừa được tạo cục bộ** bởi lời gọi đệ quy; nó không sửa AST đầu vào hoặc trạng thái dùng chung. Hàm vẫn có thể có hành vi thuần khiết khi quan sát từ bên ngoài với đầu vào không thay đổi.

Ví dụ chỉ tính tập **tên tự do**. Một công cụ phân tích code thực tế cần theo dõi thêm **định danh binder** và vị trí từng lần xuất hiện, vì hai lần khai báo `x` trong phạm vi lồng nhau là hai liên kết khác nhau dù có chung cách viết.

## 9. Vì sao vấn đề tên và phạm vi quan trọng với lập trình hàm?

### 9.1. Phân biệt sự phụ thuộc tường minh và phụ thuộc môi trường

```ts
let discount = 0.1;

const finalPrice = (price: number): number =>
  Math.round(price * (1 - discount));

finalPrice(100); // 90
discount = 0.2;
finalPrice(100); // 80
```

`discount` là biến tự do so với biểu thức hàm; hơn nữa, nó là biến **có thể thay đổi** ở môi trường bên ngoài. Do đó cùng đối số `100` nhưng hai lần gọi có thể trả về hai giá trị. Đây là một nguồn gây khó khăn khi suy luận về tính thuần khiết (*purity*) và tính thay thế bằng giá trị (*referential transparency*).

Để làm phụ thuộc rõ ràng, truyền `discount` thành tham số:

```ts
const finalPrice = (
  price: number,
  discount: number,
): number => Math.round(price * (1 - discount));

finalPrice(100, 0.1); // 90
finalPrice(100, 0.2); // 80
```

Tuy nhiên, **không phải mọi biến tự do đều gây tác dụng phụ**. Một closure đọc hằng số bất biến đã cố định, hoặc đóng trên một giá trị bất biến được cung cấp trước, vẫn có thể có hành vi thuần khiết. Điều cần đánh giá là **biến ấy trỏ tới dữ liệu nào, dữ liệu có thể thay đổi không, và hàm có thực hiện I/O không**.

### 9.2. Kiểm tra tính đúng khi tái cấu trúc hàm

Khi trích một biểu thức ra thành một hàm riêng, những tên trước đó có binder trong phần code bao quanh có thể trở thành **biến tự do của hàm mới**. Ta có thể:

- Đưa chúng thành tham số tường minh, giúp hàm dễ kiểm thử và tái sử dụng.
- Chủ động để closure giữ các giá trị cấu hình cần thiết.
- Tránh vô tình giữ tham chiếu tới trạng thái có vòng đời dài hoặc có thể thay đổi ngoài dự kiến.

Phân tích `FV(M)` giúp xác định những phụ thuộc mà một hàm được tách ra cần nhận hoặc capture. Đây cũng là cơ sở cho kỹ thuật **closure conversion** trong trình biên dịch: biến một hàm có biến tự do thành biểu diễn gồm mã hàm cùng môi trường chứa các biến cần thiết.

### 9.3. Liên hệ với đệ quy, hợp thành và đánh giá lười

Trong hàm đệ quy, tên hàm cần một cơ chế ràng buộc cho phép tham chiếu đến chính hàm; các dạng `letrec` và phép tìm điểm bất động (*fixed point*) là cách mô tả hình thức của ý tưởng ấy.

Trong **hợp thành hàm** và hàm bậc cao, hàm được truyền qua nhiều tầng lời gọi vẫn tuân theo **môi trường từ vựng khi được tạo**, không tự động lấy các biến cùng tên ở người gọi sau này.

Trong **lazy evaluation**, một thunk có thể phải mang theo môi trường cho các biến tự do của biểu thức được trì hoãn. Nếu các biến ấy thay đổi trước lần tính đầu tiên, thời điểm ép đánh giá có thể ảnh hưởng kết quả khi chương trình cho phép trạng thái có thể thay đổi. Call-by-need còn chia sẻ kết quả đã tính; cả hai vấn đề đều phụ thuộc việc xác định đúng môi trường tên và vòng đời của nó.

Các khái niệm như **Functor** và **Monad** tập trung vào ánh xạ/ghép các phép tính trong ngữ cảnh; chúng không thay thế quy tắc liên kết tên. Khi dùng chúng trong một ngôn ngữ thực, các callback và closure vẫn cần có phạm vi rõ ràng như mọi hàm khác.

## 10. Những nhầm lẫn phổ biến

| Nhầm lẫn | Điều cần hiểu đúng |
| --- | --- |
| “Biến tự do là biến chưa được khai báo.” | Biến tự do được xác định **so với biểu thức đang xét**; nó có thể được ràng buộc bởi phạm vi bên ngoài. |
| “Tên `x` có một `λx` ở đâu đó là đã bị ràng buộc.” | Cần xem **lần xuất hiện** có nằm trong phạm vi binder ấy không. |
| “Hai hàm đổi tên tham số bất kỳ đều tương đương.” | Chỉ tương đương alpha khi vẫn bảo toàn quan hệ binder và lần xuất hiện, không bắt nhầm biến. |
| “Để thay tham số, chỉ cần tìm và thay chuỗi.” | Thay thế hình thức phải tránh **variable capture** và dừng ở binder che khuất đúng tên. |
| “Closure luôn lưu ảnh chụp giá trị.” | Closure giữ môi trường/liên kết cần thiết; các liên kết có thể trỏ tới dữ liệu thay đổi. |
| “Có biến tự do nghĩa là hàm không thuần khiết.” | Hàm đọc một giá trị bất biến cố định từ closure vẫn có thể thuần khiết. |
| “Đổi tên biến cục bộ không bao giờ thay đổi hành vi.” | Đổi tên sai có thể gây shadowing, bắt biến, hoặc thay đổi tên được phân giải. |
| “Biểu thức đóng luôn tính được kết quả.” | Trong lambda calculus không kiểu, biểu thức đóng vẫn có thể không kết thúc. |

Một điểm tinh tế: **tập biến tự do không đủ để chứng minh hai biểu thức tương đương**. Hai biểu thức có thể cùng `FV = {x}` nhưng thực hiện những phép tính khác nhau. `FV` là công cụ phân tích **phụ thuộc theo tên**, không phải phương pháp quyết định tính tương đương ngữ nghĩa tổng quát.

## 11. Tự kiểm tra

### Bài 1 — xác định biến tự do

Tính `FV` cho các biểu thức:

1. `λx. (x z)`
2. `(λx. x) (λy. y)`
3. `λx. ((λy. (x y)) z)`
4. `(λx. (x y)) (λy. (y z))`

**Gợi ý đáp án:**

1. `{z}`: `x` được ràng buộc.
2. `∅`: cả hai lambda đều đóng; ứng dụng của chúng cũng đóng.
3. `{z}`: `x` thuộc binder ngoài, `y` thuộc binder trong, còn `z` ở đối số không bị ràng buộc.
4. `{y, z}`: `y` tự do ở lambda bên trái và được ràng buộc ở lambda bên phải; `z` tự do.

### Bài 2 — phân biệt các binder trùng tên

Với `λx. ((λx. x) x)`, hãy xác định binder của từng lần xuất hiện `x` trong thân.

**Gợi ý đáp án:** `x` thuộc thân `(λx. x)` được liên kết với binder **bên trong**; `x` làm đối số của phép áp dụng được liên kết với binder **ngoài cùng**. Toàn biểu thức có `FV = ∅`.

### Bài 3 — nhận diện đổi tên sai

Hai biểu thức sau có tương đương alpha không?

```text
A = λx. λy. x
B = λy. λy. y
```

**Đáp án:** Không. Trong `A`, thân trỏ đến tham số **ngoài**; trong `B`, thân trỏ đến tham số **trong**. Một biểu thức đổi tên hợp lệ của `A` là `λa. λb. a`.

### Bài 4 — beta-reduction tránh bắt biến

Rút gọn `((λx. λy. (x y)) y)` bằng cách đổi alpha trước khi thế đối số.

**Đáp án:**

```text
((λx. λy. (x y)) y)
  ≡α ((λx. λz. (x z)) y)
  →β λz. (y z)
```

Tên `y` đến từ đối số vẫn **tự do**; `z` là tham số của hàm kết quả.

### Bài 5 — phân tích closure

```ts
function makeScale(factor: number) {
  return (value: number) => factor * value;
}

const triple = makeScale(3);
triple(4); // ?
```

**Câu hỏi:** Trong arrow function trả về, tên nào là tự do? Tên nào bị ràng buộc? Vì sao `factor` vẫn sử dụng được sau khi `makeScale` trả về?

**Đáp án:** `value` bị ràng buộc bởi tham số của arrow function; `factor` là tự do **so với arrow function đó**, nhưng được tham số của `makeScale` ràng buộc ở phạm vi ngoài. Closure giữ liên kết `factor` tương ứng với lần gọi `makeScale(3)`. Kết quả `triple(4)` là `12`.

### Bài 6 — áp dụng vào refactor

Một hàm tính giá phụ thuộc biến `let rate` thay đổi bên ngoài. Hãy viết lại để kết quả chỉ phụ thuộc dữ liệu truyền vào; giải thích thay đổi đó liên quan thế nào đến biến tự do.

**Gợi ý đáp án:** truyền `rate` làm tham số của hàm tính giá. Khi đó `rate` trở thành tên được binder tham số của **chính hàm** ràng buộc; hai lời gọi với cùng `price` và `rate` sẽ có cùng kết quả nếu phép tính thuần khiết. Tác dụng phụ đọc cấu hình, nếu có, nên đặt ở lớp gọi hàm và truyền tỷ lệ đã lấy được vào phần lõi tính toán.

## 12. Cách đọc nhanh một biểu thức có nhiều tên

Khi gặp một biểu thức lambda hoặc một closure khó hiểu, hãy lần lượt làm bốn việc:

1. **Khoanh phạm vi đang xét.** Ta đang tính biến tự do của toàn chương trình, một hàm, hay một biểu thức con?
2. **Đánh dấu từng binder.** Với mỗi `λx.`, tham số hàm hay khai báo cục bộ, xác định phần thân mà tên có hiệu lực.
3. **Nối từng lần xuất hiện với binder gần nhất có hiệu lực.** Nếu không có binder nào *bên trong biểu thức đang xét*, đó là lần xuất hiện tự do.
4. **Kiểm tra thao tác biến đổi.** Nếu đổi tên hoặc thay thế biểu thức, mối liên kết này có được giữ nguyên không; có biến tự do nào bị bắt hoặc bị thay đổi phạm vi không?

Hiểu **biến tự do, biến bị ràng buộc và phạm vi tên** giúp ta suy luận về chương trình như các biểu thức có cấu trúc, thay vì những chuỗi văn bản. Đây là nền tảng để làm chủ closure, hàm bậc cao, đệ quy, phép rút gọn lambda và các kỹ thuật xây dựng phần lõi thuần khiết trong thiết kế phần mềm.
