# Đổi tên biến bằng alpha-conversion

Trong **lập trình hàm (Functional Programming)**, một hàm thường được hiểu như phép biến đổi đầu vào thành đầu ra. Khi phân tích các **pure function**, hàm bậc cao, phép hợp thành hay cách thay thế biểu thức, ta cần biết một tên biến đang chỉ đến **giá trị nào**. Hai biểu thức có thể dùng các tên tham số khác nhau mà vẫn biểu diễn cùng một hàm. Chẳng hạn, `x => x + 1` và `n => n + 1` có cùng ý nghĩa trong ngữ cảnh không có phụ thuộc đặc biệt vào tên tham số.

Trong **lambda calculus**, thao tác đổi tên một biến được ràng buộc mà giữ nguyên quan hệ giữa biến và nơi khai báo gọi là **alpha-conversion (chuyển đổi alpha)**. Đây là khái niệm cốt lõi của chương **Nền tảng hình thức**: muốn thay thế biểu thức một cách đúng đắn, trước tiên cần hiểu phạm vi (*scope*) và tránh tình trạng một biến tự do bị ràng buộc ngoài ý muốn (*variable capture*).

Alpha-conversion không thay giá trị hay thuật toán của hàm. Nó thay **cách đặt tên** nhưng phải bảo toàn **cấu trúc ràng buộc biến**. Điều kiện này khiến thao tác tinh tế hơn việc tìm rồi thay toàn bộ một chuỗi ký tự trong mã nguồn.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **biến tự do** (*free variable*) và **biến bị ràng buộc** (*bound variable*) trong biểu thức lambda.
2. Xác định **phạm vi của một binder** và nhận ra hiện tượng che khuất tên (*shadowing*).
3. Thực hiện alpha-conversion đúng, dùng tên mới đủ **fresh** để tránh bắt giữ biến.
4. Giải thích **alpha-equivalence** và phân biệt nó với **beta-reduction**.
5. Vận dụng việc đổi tên an toàn khi thay thế biểu thức và khi đọc mã có hàm lồng nhau.

## 1. Biểu thức lambda và quy tắc ràng buộc biến

Lambda calculus thuần túy có ba dạng biểu thức cơ bản:

```text
M ::= x          Biến
    | (M N)      Áp dụng hàm M lên đối số N
    | (λx.M)     Hàm với tham số x và thân M
```

Ký hiệu `λx.M` đọc là “hàm nhận `x` và trả về kết quả của biểu thức `M`”. Ví dụ:

```text
λx.x           Hàm đồng nhất
λx.(x y)       Hàm nhận x rồi áp dụng x lên y
(λx.x) z       Áp dụng hàm đồng nhất lên z
λx.λy.x        Hàm nhận x rồi trả về hàm nhận y, kết quả cuối là x
```

Các ví dụ `x`, `y` và `z` ở đây là **tên biến**; không phải phép nhân đại số. Biểu thức `(x y)` có nghĩa là *gọi x với đối số y*. Cú pháp lambda thường quy ước ứng dụng hàm kết hợp trái (`a b c` là `((a b) c)`), còn thân của lambda kéo dài sang phải nếu không có ngoặc giới hạn.

Trong `λx.M`, ký hiệu `λx` là **binder** (điểm ràng buộc), và `M` là **phạm vi** của binder đó. Một lần xuất hiện của biến `x` trong `M` được binder này ràng buộc khi không bị một binder `λx` ở bên trong che khuất.

Ví dụ:

```text
λx. (x (λx. x))
     ^      ^
     |      |
     |      +-- Do λx bên trong ràng buộc
     +--------- Do λx bên ngoài ràng buộc
```

Hai ký tự `x` trong phần thân **không cùng trỏ đến một binder**. Muốn đổi tên tham số ngoài, ta chỉ đổi những lần xuất hiện thuộc về binder ngoài.

## 2. Biến tự do và biến bị ràng buộc

Một lần xuất hiện của biến là **bị ràng buộc** nếu nằm trong phạm vi của binder tương ứng. Ngược lại, lần xuất hiện đó là **tự do** nếu không có binder nào trong biểu thức đang xét ràng buộc nó.

Hãy xem `λx.(x y)`:

- `x` trong thân là biến bị ràng buộc bởi `λx`.
- `y` là biến tự do vì không có `λy` nào trong biểu thức.

Nhưng ở `λx.λy.(x y)`, cả hai lần xuất hiện `x` và `y` đều được ràng buộc. Khái niệm “tự do” phải được xét **tương đối với biểu thức đang phân tích**: một tên có thể tự do trong một biểu thức con nhưng được ràng buộc khi đặt biểu thức con đó trong một biểu thức lớn hơn.

### 2.1. Quy tắc tính tập biến tự do

Gọi `FV(M)` là tập các tên biến xuất hiện **tự do** trong `M`. Ta có định nghĩa đệ quy:

\[
\begin{aligned}
FV(x) &= \{x\},\\
FV(M\ N) &= FV(M) \cup FV(N),\\
FV(\lambda x.M) &= FV(M) \setminus \{x\}.
\end{aligned}
\]

Hàng cuối cùng nói rằng sau khi đặt `λx` bao quanh `M`, những lần xuất hiện của `x` vốn tự do trong `M` giờ trở thành bị ràng buộc; các tên tự do khác vẫn tự do.

| Biểu thức | Tập biến tự do | Giải thích |
|---|---|---|
| `x` | `{x}` | Chưa có binder |
| `λx.x` | `∅` | `x` được `λx` ràng buộc |
| `λx.(x y)` | `{y}` | Chỉ `y` không có binder |
| `λx.λy.(x y)` | `∅` | Cả `x` và `y` đã có binder |
| `(λx.x) y` | `{y}` | `λx` không ràng buộc `y` nằm ngoài nó |
| `λx.((λx.x) x)` | `∅` | Hai `x` thuộc hai binder khác nhau |

Một biểu thức có `FV(M)=∅` được gọi là **biểu thức đóng** (*closed term*). Nếu còn biến tự do, biểu thức là **biểu thức mở** (*open term*) và ý nghĩa của nó có thể phụ thuộc vào môi trường cung cấp giá trị cho các biến tự do ấy.

> **Lưu ý:** Nói “biến `x` bị ràng buộc” thường là cách nói tắt. Chính xác hơn, ta xét **từng lần xuất hiện** của `x`. Cùng một tên có thể vừa có lần xuất hiện bị ràng buộc, vừa có lần xuất hiện tự do trong một biểu thức lớn.

## 3. Alpha-conversion: đổi tên đúng biến thuộc một binder

Phép đổi tên cơ bản:

\[
\lambda x.x \;\equiv_\alpha\; \lambda z.z.
\]

Ký hiệu `≡α` nghĩa là hai biểu thức **alpha-equivalent (tương đương alpha)**: chúng chỉ khác cách đặt tên cho biến bị ràng buộc. Khi đặt tên mới là `z`, cả binder `λx` và **mọi lần xuất hiện do binder đó ràng buộc** phải được đổi thành `z`.

Một ví dụ có biến tự do:

\[
\lambda x.(x\ y)
\;\equiv_\alpha\;
\lambda z.(z\ y).
\]

`y` phải được giữ nguyên: đây là **biến tự do**, không phải một phần của tham số `x` cần đổi.

### 3.1. Công thức diễn đạt và điều kiện tên mới

Về ý tưởng:

\[
\lambda x.M \;\equiv_\alpha\; \lambda z.M',
\]

trong đó `M'` được tạo bằng cách đổi **những lần xuất hiện của `x` do `λx` này ràng buộc** thành `z`, và việc đổi tên **không làm thay đổi quan hệ ràng buộc của bất kỳ lần xuất hiện biến nào**.

Một điều kiện **đơn giản, đủ an toàn cho cách đổi tên thủ công** là chọn tên `z` **chưa xuất hiện ở bất kỳ đâu trong thân `M`** (tên mới *fresh* đối với thân). Khi làm vậy, ta tránh được việc biến tự do bị bắt và tránh được binder bên trong mang cùng tên mới. Đây là điều kiện bảo thủ nhưng dễ áp dụng. Các thuật toán alpha-renaming có thể sử dụng điều kiện tinh vi hơn nếu chúng đồng thời xử lý các binder lồng nhau một cách chính xác.

Các bước thực hành:

1. **Chỉ ra binder cần đổi**, ví dụ `λx` bên ngoài.
2. **Khoanh phạm vi của binder** và đánh dấu đúng những lần xuất hiện mà binder ấy ràng buộc.
3. **Chọn tên mới chưa xuất hiện trong phần thân** để bảo đảm an toàn.
4. **Đổi tên binder và các lần xuất hiện đã đánh dấu**; giữ nguyên biến tự do và các binder che khuất bên trong.
5. **Kiểm tra lại cấu trúc ràng buộc**, thay vì chỉ so sánh chuỗi ký tự.

### 3.2. Ví dụ với shadowing

Xét:

```text
Trước:
λx. ((λx.x) x)

Đổi tên binder ngoài x → outer:
λouter. ((λx.x) outer)
```

Phần `λx.x` ở trong là một hàm đồng nhất **độc lập**, có binder riêng tên `x`. Đổi cả biến `x` bên trong thành `outer` như một thao tác thay chuỗi tùy tiện không còn là “đổi tên binder ngoài” theo cách đã mô tả.

Nếu muốn, ta có thể đổi tên riêng **binder bên trong** tiếp:

```text
λouter. ((λx.x) outer)
      ≡α
λouter. ((λinner.inner) outer)
```

Kết quả cuối cùng vẫn giữ hai quan hệ ràng buộc độc lập. Trường hợp này cũng cho thấy **tên biến không phải danh tính của một binder**: danh tính được xác định bằng vị trí và phạm vi ràng buộc.

## 4. Variable capture: vì sao đổi tên tùy tiện gây sai?

**Variable capture (bắt giữ biến)** xảy ra khi một lần xuất hiện của biến vốn là **tự do** trở thành **bị ràng buộc** bởi một binder sau phép biến đổi, hoặc một lần xuất hiện vốn thuộc binder này lại bị gán nhầm cho binder khác.

### 4.1. Bắt giữ biến tự do

Biểu thức:

\[
\lambda x.(x\ y)
\]

có `FV = {y}`. Nếu đổi tên `x` thành `y` một cách ngây thơ:

\[
\lambda x.(x\ y)
\quad\not\equiv_\alpha\quad
\lambda y.(y\ y).
\]

Biến `y` ban đầu tự do nay bị binder `λy` mới ràng buộc. Ta đã thay đổi **ý nghĩa** của biểu thức, dù chỉ thao tác trên tên. Có thể nhìn thấy khác biệt qua tập biến tự do:

```text
FV(λx.(x y)) = {y}
FV(λy.(y y)) = ∅
```

Đây là phép đổi tên **không hợp lệ**.

### 4.2. Va chạm với binder bên trong

Xét:

```text
Ban đầu:
λx.λy.x

Đổi sai x → y:
λy.λy.y
```

Ở biểu thức ban đầu, kết quả cuối cùng lấy từ **tham số ngoài**. Ở biểu thức sau, `y` trong cùng được binder **λy bên trong** ràng buộc, nên hàm cuối cùng lấy từ tham số trong. Hai biểu thức có tập biến tự do đều rỗng nhưng vẫn **không tương đương alpha**.

Cách đổi đúng là chọn tên thật sự mới:

```text
λx.λy.x
     ≡α
λz.λy.z
```

Hoặc nếu thật sự muốn binder ngoài mang tên `y`, hãy đổi binder trong trước:

```text
λx.λy.x
     ≡α
λx.λz.x
     ≡α
λy.λz.y
```

Điểm quan trọng ở đây là **đổi tên theo từng binder với điều kiện tránh va chạm**, không phải cấm vĩnh viễn một tên mới đã từng xuất hiện. Ta có thể đổi tên các binder liên quan trước để tạo điều kiện cho bước tiếp theo.

### 4.3. Bất biến của alpha-conversion

Một phép alpha-conversion hợp lệ giữ nguyên:

- Vị trí và cấu trúc các phép **áp dụng hàm** và các **lambda abstraction**.
- Binder mà từng lần xuất hiện **bị ràng buộc** trỏ tới.
- Danh tính các **biến tự do** và do đó là tập `FV` của toàn biểu thức.

Giữ nguyên `FV` là **điều kiện cần nhưng chưa đủ**. Ví dụ `λx.λy.x` và `λx.λy.y` đều đóng (không có biến tự do), nhưng khác quan hệ binder mà lần xuất hiện trong cùng tham chiếu đến; chúng không alpha-equivalent.

## 5. Alpha-equivalence là quan hệ tương đương

Alpha-conversion mô tả **một bước đổi tên an toàn**; **alpha-equivalence** mô tả việc hai biểu thức có thể được biến đổi qua một hoặc nhiều bước đổi tên an toàn để có cùng cấu trúc ràng buộc.

Ví dụ:

```text
λx.λy.(x y)
    ≡α
λa.λy.(a y)
    ≡α
λa.λb.(a b)
```

Hai biểu thức đầu và cuối chỉ khác cách đặt tên. Trái lại:

```text
λx.λy.(x y)
λa.λb.(b a)
```

không alpha-equivalent, vì biểu thức thứ nhất áp dụng **tham số ngoài lên tham số trong**, còn biểu thức thứ hai làm ngược lại.

Tương đương alpha có ba tính chất quen thuộc của một quan hệ tương đương:

1. **Phản xạ:** `M ≡α M`.
2. **Đối xứng:** nếu `M ≡α N` thì `N ≡α M`.
3. **Bắc cầu:** nếu `M ≡α N` và `N ≡α P` thì `M ≡α P`.

Trong suy luận lý thuyết, người ta thường coi các biểu thức tương đương alpha như các cách viết khác nhau của **cùng một cấu trúc hàm**, nhờ đó việc chọn tên tham số không làm ảnh hưởng kết quả biến đổi.

### 5.1. Nhìn qua de Bruijn indices

Một cách biểu diễn tránh phụ thuộc vào tên biến bị ràng buộc là dùng **de Bruijn indices**. Với quy ước chỉ số `0` là binder gần nhất, `1` là binder kế bên ngoài, ta có:

```text
λx.λy.(x y)   ↔   λ.λ.(1 0)
λa.λb.(a b)   ↔   λ.λ.(1 0)

λx.λy.(y x)   ↔   λ.λ.(0 1)
```

Hai biểu thức đầu cùng có cấu trúc chỉ số, nên alpha-equivalent. Biểu thức thứ ba khác thứ tự tham chiếu tới binder. De Bruijn indices có ích trong trình biên dịch và bộ xử lý biểu thức vì giảm việc phải chọn tên biến mới khi so sánh cấu trúc. Tuy vậy, khi cài đặt các phép thay thế trên chỉ số, ta phải xử lý thao tác **dịch chỉ số** (*shifting*) đúng để bảo toàn phạm vi.

## 6. Alpha-conversion và beta-reduction: liên hệ quan trọng

Alpha-conversion **chỉ đổi tên**. **Beta-reduction** (*rút gọn beta*) là phép áp dụng hàm bằng cách thay thế đối số vào thân hàm:

\[
(\lambda x.M)\ N \;\longrightarrow_\beta\; M[x := N].
\]

Ký hiệu `M[x := N]` nghĩa là thay **những lần xuất hiện tự do của `x` trong `M`** bằng biểu thức `N`. Để phép thay thế đúng, những biến **tự do trong `N` phải tiếp tục tự do**, trừ khi cấu trúc ngữ cảnh có chủ đích bên ngoài đã ràng buộc chúng. Đây gọi là **capture-avoiding substitution (thay thế tránh bắt giữ biến)**.

Ví dụ đơn giản:

```text
(λx.x) z
   →β z
```

Không cần alpha-conversion vì không có nguy cơ va chạm với binder bên trong. Nhưng xét trường hợp:

\[
(\lambda x.\lambda y.x)\ y.
\]

Đối số ngoài là biến `y` **tự do**. Nếu chỉ thay chuỗi `x` bằng `y` trong thân, ta được `λy.y`, và `y` tự do đã bị bắt giữ. Kết quả đó sai.

Ta đổi tên binder `λy` bên trong thành một tên mới `λz` trước:

```text
(λx.λy.x) y
     ≡α
(λx.λz.x) y
     →β
λz.y
```

Trong kết quả `λz.y`, biến `y` vẫn tự do. Điều này giữ nguyên ý nghĩa “hàm nhận một đối số bất kỳ rồi trả về giá trị `y` từ môi trường bên ngoài”.

### 6.1. Ví dụ có áp dụng hàm trong thân

```text
(λx.λy.(x y)) y
```

Thay thế ngây thơ cho kết quả **sai**:

```text
λy.(y y)       -- Sai: y của đối số bị bắt giữ.
```

Thay thế đúng:

```text
(λx.λy.(x y)) y
     ≡α
(λx.λz.(x z)) y
     →β
λz.(y z)
```

`z` chỉ là tham số mới, còn `y` tự do giữ nguyên. Kết quả có nghĩa “nhận `z`, rồi áp dụng `y` (hàm được cung cấp từ bên ngoài) lên `z`”.

Trong các ngôn ngữ thực tế, thay thế biểu thức cũng liên quan tới **phạm vi từ vựng (lexical scope)**. Trình biên dịch, bộ thông dịch, macro expander hay công cụ biến đổi AST cần bảo toàn quy tắc này để tránh tạo chương trình khác ý nghĩa.

## 7. Quy tắc thay thế tránh capture

Giả sử cần tính `M[x := N]`. Ta có thể mô tả quy tắc đệ quy:

**Trường hợp biến:**

\[
x[x:=N] = N,\quad
y[x:=N] = y \quad (y \ne x).
\]

**Trường hợp áp dụng hàm:**

\[
(P\ Q)[x:=N] = (P[x:=N]\ Q[x:=N]).
\]

**Trường hợp lambda có binder trùng biến cần thay:**

\[
(\lambda x.P)[x:=N] = \lambda x.P.
\]

Không đi vào trong vì `λx` đã **che khuất** `x` từ bên ngoài: mọi lần xuất hiện `x` mà nó ràng buộc không phải biến tự do cần thay.

**Trường hợp lambda có binder khác tên:** với `y ≠ x`,

- Nếu `y ∉ FV(N)`, ta có thể giữ binder `λy` và thay tiếp trong thân:

  \[
  (\lambda y.P)[x:=N] = \lambda y.(P[x:=N]).
  \]

- Nếu `y ∈ FV(N)`, cần **đổi tên binder `y` thành `z` mới** trước khi thay, vì các biến `y` tự do trong đối số `N` có nguy cơ bị bắt.

Một mô tả thuật toán khái niệm:

```text
substitute(term, targetName, replacement):
  nếu term là Var(name):
    nếu name == targetName: trả replacement
    ngược lại: trả term

  nếu term là Apply(left, right):
    trả Apply(
      substitute(left, targetName, replacement),
      substitute(right, targetName, replacement)
    )

  nếu term là Lambda(param, body):
    nếu param == targetName:
      trả term

    nếu param không thuộc FV(replacement):
      trả Lambda(
        param,
        substitute(body, targetName, replacement)
      )

    chọn freshName chưa xuất hiện trong body,
      replacement hoặc các tên cần tránh
    renamedBody = đổi những lần xuất hiện do param ràng buộc
                  thành freshName, tôn trọng shadowing
    trả Lambda(
      freshName,
      substitute(renamedBody, targetName, replacement)
    )
```

Đây là **pseudocode**, không phải hiện thực TypeScript chạy trực tiếp. Nhánh cuối có thể bỏ qua việc đổi tên nếu đã biết `targetName` không xuất hiện tự do trong `body`, nhưng dạng trên vẫn biểu diễn một cách an toàn khi `freshName` được chọn đúng. Trình biên dịch thực tế thường dùng danh tính biến hoặc cơ chế quản lý binder thay vì dựa hoàn toàn vào việc so khớp chuỗi tên.

Hai điều rất dễ sai khi tự viết thuật toán:

1. Phải đổi tên **chỉ những lần xuất hiện thuộc binder đang xét**; bỏ qua vùng bị một lambda trùng tên bên trong che khuất.
2. Tên mới phải tránh cả **biến tự do có thể bị bắt** lẫn **binder lồng nhau có thể bắt nhầm các lần xuất hiện được đổi tên**. Chọn một tên chưa dùng trong toàn bộ các biểu thức liên quan là phương án an toàn đơn giản.

## 8. Từ lambda calculus sang mã TypeScript

Trong TypeScript, tham số của hàm và tên trong hàm lồng nhau cũng tuân theo **phạm vi từ vựng**. Một ví dụ tương ứng:

```ts
const tax = 2;

const calculate = (factor: number) =>
  (value: number) =>
    factor * value + tax;

const renamed = (multiplier: number) =>
  (amount: number) =>
    multiplier * amount + tax;

console.log(calculate(3)(4)); // 14
console.log(renamed(3)(4));   // 14
```

Hai biểu thức hàm trên chỉ khác tên các tham số bị ràng buộc: `factor`/`multiplier` và `value`/`amount`. Biến `tax` được đọc từ phạm vi bên ngoài và **không** được đổi thành tên tham số mới.

Nếu đổi `factor` thành `tax` mà không xử lý va chạm:

```ts
const tax = 2;

const broken = (tax: number) =>
  (value: number) =>
    tax * value + tax;

console.log(broken(3)(4)); // 15, khác kết quả 14.
```

Ở ví dụ `broken`, tham số mới tên `tax` **che khuất** `tax` từ phạm vi bên ngoài. Lần xuất hiện `tax` cuối cùng giờ chỉ đến tham số thay vì biến ngoài; hành vi bị thay đổi. Đây là một hình thức **variable capture/shadowing** tương tự lỗi trong lambda calculus.

> Hai đoạn TypeScript trên là **các ví dụ tách biệt**; nếu đặt trong cùng một file, không cần khai báo `const tax = 2` lần thứ hai. Trong bài tập thực tế, hãy thay tên của tham số cùng các tham chiếu tương ứng bên trong cùng một định nghĩa, thay vì sao chép cả khối khai báo.

### 8.1. Alpha-conversion có phải chỉ là refactor đổi tên?

Về ý tưởng, một lần đổi tên tham số cục bộ an toàn là ví dụ gần với alpha-conversion. Tuy nhiên, **ngôn ngữ lập trình thực tế có nhiều cơ chế quan sát tên** mà lambda calculus thuần túy không mô tả:

- Tên **export**, API, tham số được gọi theo tên, key trong JSON và hợp đồng dữ liệu có thể là phần giao diện bên ngoài.
- Reflection, debugging, stack trace, serialization hoặc macro có thể quan sát một số thông tin về tên khai báo.
- JavaScript có các trường hợp đặc biệt như `eval`; công cụ đổi tên phải tuân thủ đúng quy tắc phạm vi của ngôn ngữ.

Vì vậy không nên suy luận rằng *mọi đổi tên ký tự trong mã nguồn đều vô hại*. Alpha-conversion là khẳng định hình thức về **biến bị ràng buộc trong mô hình biểu thức và quan hệ ràng buộc được bảo toàn**. Đổi tên mã thực phải thêm kiểm tra về API, công cụ và quy tắc đặc thù ngôn ngữ.

## 9. Phân biệt alpha, beta và eta

Ba khái niệm thường xuất hiện cạnh nhau trong nền tảng hình thức của lập trình hàm:

| Phép biến đổi | Ví dụ | Ý nghĩa |
|---|---|---|
| **Alpha (α)** | `λx.x ≡α λy.y` | Đổi tên biến **bị ràng buộc**, giữ nguyên cấu trúc ràng buộc |
| **Beta (β)** | `(λx.x) z →β z` | Áp dụng hàm bằng **thay thế tránh capture** |
| **Eta (η)** | `λx.(f x) ≡η f` với `x ∉ FV(f)` | Biểu diễn tính tương đương theo mở rộng hàm trong mô hình thích hợp |

Ở đây điều kiện `x ∉ FV(f)` là quan trọng đối với eta: nếu `f` phụ thuộc vào `x` của lambda mới, việc bỏ lambda có thể đổi ý nghĩa. Eta-equivalence cũng cần thận trọng khi chuyển sang ngôn ngữ thực thi có tác dụng phụ, không kết thúc hoặc có cách quan sát khác nhau giữa giá trị hàm và biểu thức.

**Alpha** không chạy hàm và không thay đối số vào thân. Vai trò của nó là làm cho **beta** và các biến đổi khác có thể diễn ra mà không làm sai phạm vi.

## 10. Ví dụ tổng hợp: phân tích trước khi đổi tên

Xét biểu thức:

\[
M = \lambda x.\big((\lambda y.(x\ y))\ z\big).
\]

Hãy phân tích theo bốn bước:

**Bước 1 — Tìm binder:** có `λx` bên ngoài và `λy` bên trong. `x` trong thân `λy` vẫn được binder ngoài ràng buộc; `y` được binder trong ràng buộc.

**Bước 2 — Tìm biến tự do:** `z` không có binder trong `M`. Vì vậy:

\[
FV(M) = \{z\}.
\]

**Bước 3 — Đổi tên an toàn:** chọn `a` thay cho `x` và `b` thay cho `y`:

```text
λx.((λy.(x y)) z)
      ≡α
λa.((λy.(a y)) z)
      ≡α
λa.((λb.(a b)) z)
```

Tập biến tự do vẫn là `{z}`. Quan hệ binder của mọi lần xuất hiện biến vẫn giữ nguyên.

**Bước 4 — Rút gọn beta bên trong:** áp dụng `(λb.(a b))` lên `z`:

```text
λa.((λb.(a b)) z)
           →β
λa.(a z)
```

Biểu thức sau beta mang ý nghĩa “nhận một hàm `a`, rồi áp dụng nó lên `z` từ môi trường bên ngoài”. Phép đổi tên alpha trước đó không tạo ra giá trị mới; nó chỉ làm các quan hệ ràng buộc dễ theo dõi hơn.

## 11. Bài tập tự kiểm tra

### Bài 1 — Tập biến tự do

Tính `FV` của từng biểu thức:

1. `λx.(x z)`
2. `λx.λy.(x y)`
3. `(λx.x) x`
4. `λx.((λx.x) y)`

### Bài 2 — Đổi tên đúng hay sai?

Cho `M = λx.(x y)`. Xác định các phép biến đổi sau có phải alpha-conversion hợp lệ không, và giải thích:

1. `λx.(x y) ≡α λa.(a y)`
2. `λx.(x y) ≡α λy.(y y)`
3. `λx.(x y) ≡α λa.(x y)`

### Bài 3 — Va chạm với lambda bên trong

Biểu thức `λx.λy.x` có alpha-equivalent với `λy.λy.y` không? Hãy viết một cách đổi tên hợp lệ để binder ngoài mang tên `y`.

### Bài 4 — Beta-reduction tránh capture

Rút gọn:

```text
(λx.λy.(x y)) y
```

Giải thích tại sao `λy.(y y)` là kết quả sai.

### Bài 5 — Phân biệt alpha và beta

Trong hai phép biến đổi sau, phép nào là alpha và phép nào là beta?

```text
A. λx.(x z)    → λt.(t z)
B. (λx.x) z    → z
```

<details>
<summary>Đáp án và giải thích</summary>

1. **Bài 1:** lần lượt là `{z}`, `∅`, `{x}` và `{y}`. Ở câu 3, `λx` chỉ ràng buộc `x` trong phần thân của chính nó, không ràng buộc `x` đứng bên ngoài trong phép áp dụng.
2. **Bài 2:** (1) đúng vì `a` fresh và `y` vẫn tự do; (2) sai vì `y` tự do bị bắt; (3) sai vì đổi tên binder nhưng chưa đổi lần xuất hiện `x` do binder đó ràng buộc.
3. **Bài 3:** không tương đương alpha. Có thể đổi `λx.λy.x ≡α λx.λz.x ≡α λy.λz.y`, với `z` là tên mới.
4. **Bài 4:** đổi `λy` thành `λz` trước để có `(λx.λz.(x z)) y`, rồi beta-reduction thành `λz.(y z)`. Ở kết quả sai `λy.(y y)`, biến `y` vốn tự do trong đối số bị ràng buộc bởi lambda mới.
5. **Bài 5:** A là alpha-conversion (đổi tên binder và biến tương ứng); B là beta-reduction (thay đối số vào thân của hàm đồng nhất).

</details>

## Ghi nhớ

- **Alpha-conversion** đổi tên **biến bị ràng buộc** mà không đổi quan hệ giữa các lần xuất hiện biến và binder.
- **Biến tự do** phải giữ nguyên danh tính. Khi đổi tên, luôn xác định phạm vi và lưu ý **shadowing** ở các lambda lồng nhau.
- Chọn tên mới **fresh** là cách an toàn để tránh **variable capture** khi đổi tên thủ công.
- **Alpha-equivalence** nói rằng hai biểu thức chỉ khác tên của các biến bị ràng buộc; việc có cùng tập biến tự do **chưa đủ** để chứng minh tương đương alpha.
- **Beta-reduction** thay đối số vào thân và cần **capture-avoiding substitution**; alpha-conversion thường được dùng trước beta để tránh bắt giữ biến.
- Những quy tắc hình thức này giúp suy luận chính xác về **pure function**, closure, hàm bậc cao và phép biến đổi chương trình trong phong cách lập trình hàm.
