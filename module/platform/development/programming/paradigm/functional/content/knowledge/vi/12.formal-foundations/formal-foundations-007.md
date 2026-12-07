# Thứ tự rút gọn, kết thúc và biểu thức không kết thúc

Một biểu thức có thể có cách tính ra đáp án nhưng chương trình lại không tìm được đáp án đó nếu chọn **thứ tự thực hiện phép tính** không phù hợp. Để hiểu hiện tượng này, lập trình hàm sử dụng mô hình hình thức như **lambda calculus**: chương trình được xem là biểu thức, việc tính toán là một chuỗi **bước rút gọn** (*reduction*), còn kết quả là một biểu thức không cần rút gọn thêm theo quy tắc đang xét.

Trong chương **Nền tảng hình thức** của module **FUNCTIONAL_PROGRAMMING**, bài học này phân tích **thứ tự rút gọn, điều kiện kết thúc và biểu thức không kết thúc**. Các khái niệm đó giúp lý giải sự khác nhau giữa đánh giá ngay và đánh giá lười, khả năng suy luận về hàm thuần, đệ quy, tác dụng phụ và những đánh đổi khi thiết kế phần mềm theo phong cách hàm.

## 1. Kết quả cần đạt

Sau bài học, bạn có thể:

- Nhận diện biểu thức lambda, **redex** và bước **beta-reduction**, bao gồm lý do phải đổi tên biến khi thay thế.
- Phân biệt **normal form**, **weak head normal form**, tính kết thúc của một chiến lược và tính kết thúc của mọi đường rút gọn.
- So sánh **normal order**, **call-by-value**, **call-by-name** và **call-by-need** qua cùng một biểu thức.
- Giải thích vì sao một biểu thức có thể có **dạng chuẩn** mà một chiến lược vẫn tính mãi không xong.
- Nhận diện biểu thức tự lặp, đệ quy không tiến triển, công việc có thể bỏ qua và dữ liệu vô hạn nhưng được sinh theo nhu cầu.
- Áp dụng kiến thức để quyết định thời điểm truyền giá trị, truyền hàm trì hoãn, ghi nhớ kết quả, kiểm soát tác dụng phụ và kiểm tra điều kiện kết thúc.

## 2. Lambda calculus: phép tính là rút gọn biểu thức

Trong **lambda calculus không định kiểu** (*untyped lambda calculus*), biểu thức có ba dạng cơ bản:

\[
M ::= x \mid (\lambda x.M) \mid (M\ N)
\]

Trong đó:

- `x` là một **biến**.
- `λx.M` là **hàm lambda** nhận tham số `x`, có thân `M`.
- `(M N)` là **phép áp dụng** hàm `M` cho đối số `N`.

Lambda calculus thuần không có sẵn số nguyên, phép cộng, vòng lặp hoặc I/O. Các ví dụ số học trong bài được hiểu là **ngôn ngữ mở rộng để minh họa**, còn các ví dụ chỉ dùng biến, lambda và áp dụng là các biểu thức lambda calculus nguyên bản.

### Beta-reduction và redex

Một **beta-redex** (*reducible expression*) là phép áp dụng có vế trái là một hàm lambda:

\[
(\lambda x.M)\ N
\]

Rút gọn beta thay biến `x` trong `M` bằng đối số `N`:

\[
(\lambda x.M)\ N \;\longrightarrow_{\beta}\; M[x := N]
\]

Ví dụ:

```text
(λx. x) z
   →β z

(λx. x) (λy. y)
   →β λy. y

(λx. λy. x) a
   →β λy. a
```

Ký hiệu `M[x := N]` không có nghĩa chỉ tìm và thay chuỗi ký tự; đó là **phép thay thế tránh bắt biến** (*capture-avoiding substitution*).

### Biến tự do, biến bị ràng buộc và alpha-conversion

Trong `λx.x`, lần xuất hiện của `x` trong thân hàm được liên kết với `λx`. Trong `λx.y`, `y` là **biến tự do** vì không có lambda nào bao quanh ràng buộc nó.

Xét:

```text
(λx. λy. x) y
```

Nếu thay thế ngây thơ `x` bằng `y`, ta có thể viết sai thành `λy.y`. Khi đó, `y` vốn tự do ở đối số đã vô tình bị lambda bên trong ràng buộc, làm đổi ý nghĩa biểu thức.

Cách đúng là **đổi tên biến bị ràng buộc** trước khi thay thế (*alpha-conversion*):

```text
(λx. λy. x) y
   =α (λx. λz. x) y
   →β λz. y
```

Tên `z` được chọn mới để không xung đột. Kết quả `λz.y` vẫn chứa `y` tự do như ban đầu.

**Điểm nền tảng:** Khi nghiên cứu các chiến lược rút gọn, ta mặc định thay thế theo đúng ngữ nghĩa, bảo toàn phạm vi biến; không dùng cách thay thế văn bản đơn giản.

## 3. Bước rút gọn, chuỗi rút gọn và dạng chuẩn

Một **bước rút gọn** biến biểu thức `M` thành `N`, ký hiệu:

\[
M \rightarrow N
\]

Một **chuỗi rút gọn** gồm không, một hoặc nhiều bước:

\[
M \rightarrow M_1 \rightarrow M_2 \rightarrow \cdots
\]

**Dạng chuẩn beta** (*beta-normal form*) là biểu thức không chứa **bất kỳ beta-redex nào** có thể rút gọn tiếp, kể cả trong thân hàm lambda.

```text
(λx. x) a
    →β a
```

Ở đây, `a` là dạng chuẩn. Nhưng biểu thức sau **chưa** là beta-normal form:

```text
λx. ((λy. y) x)
```

Bởi vì còn redex `((λy.y) x)` bên trong thân:

```text
λx. ((λy. y) x)
    →β λx. x
```

### Weak head normal form không giống beta-normal form

Trong nhiều ngôn ngữ thực tế, chương trình chỉ cần rút gọn đến mức **thấy cấu trúc ngoài cùng** của giá trị. Đối với lambda calculus thuần, một hàm lambda ở vị trí đầu đã là một **weak head normal form** (*WHNF*), dù thân hàm chưa được tính xong:

```text
λx. ((λy. y) x)
```

Biểu thức này là một lambda ở ngoài cùng nên đã đạt WHNF; nhưng để thành beta-normal form đầy đủ, ta phải rút gọn thêm bên trong hàm thành `λx.x`.

| Khái niệm | Điều gì được yêu cầu? | Ví dụ |
| --- | --- | --- |
| Bước rút gọn | Áp dụng một quy tắc tính toán | `(λx.x) a → a` |
| Beta-normal form | Không còn beta-redex ở bất kỳ đâu | `λx.x` |
| Weak head normal form | Đã lộ cấu trúc ngoài cùng, chẳng hạn lambda | `λx.((λy.y) x)` |
| Kết thúc theo một chiến lược | Chiến lược ấy thực hiện hữu hạn bước để đến kết quả được quy định | Call-by-value tính xong một giá trị |
| Không kết thúc | Có quá trình rút gọn kéo dài vô hạn, không đạt đích của phép đánh giá | Biểu thức `Ω` ở phần sau |

Do các ngôn ngữ có quy tắc giá trị và ngoại lệ khác nhau, từ “kết thúc” trong lập trình thực tế cần ghi rõ: kết thúc **thành công**, dừng vì **ngoại lệ**, bị **hủy**, hay dừng do **hết tài nguyên**.

## 4. Một biểu thức không kết thúc: Omega

Xét biểu thức trong lambda calculus không định kiểu:

\[
\Omega = (\lambda x.x\ x)\;(\lambda x.x\ x)
\]

Mỗi lần rút gọn redex ở ngoài cùng, ta nhận lại **chính biểu thức ban đầu**:

```text
Ω
= (λx. x x) (λx. x x)
   →β (λx. x x) (λx. x x)
   →β (λx. x x) (λx. x x)
   →β ...
```

`Ω` không tạo tiến triển về cấu trúc; nó không có beta-normal form. Nó là ví dụ hình thức cho **divergence**: tính toán lặp mãi mà không thu được dạng chuẩn.

Với một ngôn ngữ lập trình có đệ quy, có thể tạo tình huống tương tự:

```ts
// Chỉ minh họa, không gọi hàm này.
function loopForever(): never {
  return loopForever();
}
```

Trong mô hình trừu tượng không giới hạn tài nguyên, lời gọi trên không đi đến kết quả. Trên JavaScript runtime thực tế, kiểu đệ quy này thường gây **tràn ngăn xếp** và dừng bằng lỗi, nên không đồng nhất hoàn toàn với chuỗi beta-reduction vô hạn.

Quan trọng hơn, một phép tính **có thể không kết thúc nếu bị yêu cầu**, nhưng một biểu thức lớn chứa nó **vẫn có thể tính được kết quả** nếu chiến lược bỏ qua phần đó.

## 5. Cùng một biểu thức, hai thứ tự rút gọn

Xét:

\[
(\lambda x.1)\ \Omega
\]

Hàm `λx.1` không sử dụng tham số `x`. Có hai lựa chọn tự nhiên:

### 5.1. Rút gọn bên ngoài trước

Ta chọn beta-redex ở ngoài cùng:

```text
(λx. 1) Ω
    →β 1
```

Kết quả đã đạt ngay. Đối số `Ω` **không cần được tính** vì biến `x` không xuất hiện trong thân hàm.

Đây là trực giác của **normal order**: chọn redex ở ngoài cùng, từ trái sang phải (*leftmost-outermost*), khi thực hiện quá trình chuẩn hóa beta đầy đủ.

### 5.2. Rút gọn đối số trước

Nếu chiến lược yêu cầu tính đối số `Ω` trước khi áp dụng hàm, quá trình cứ lặp:

```text
(λx. 1) Ω
    → (λx. 1) Ω
    → (λx. 1) Ω
    → ...
```

Đối số không bao giờ đạt giá trị cần thiết, nên ứng dụng hàm ở ngoài không được thực hiện. Đây là trực giác của **call-by-value** trên ngôn ngữ thuần có quy tắc đánh giá đối số trước.

**Kết luận chính xác:** Biểu thức `(λx.1) Ω` **có beta-normal form là `1`**; tuy nhiên, một chiến lược rút gọn đối số trước có thể tiếp tục vô hạn và không tìm thấy nó.

Điều này chứng minh rằng hai câu hỏi dưới đây khác nhau:

1. **Có tồn tại một chuỗi rút gọn đi đến dạng chuẩn hay không?**
2. **Chiến lược đang dùng có thực sự đi đến dạng chuẩn đó hay không?**

Không thể suy câu trả lời cho câu 2 chỉ từ câu 1.

## 6. Các chiến lược đánh giá thường gặp

| Chiến lược | Ý tưởng chính | Có tính đối số trước khi áp dụng hàm? | Có chia sẻ kết quả đối số? |
| --- | --- | --- | --- |
| **Call-by-value (CBV)** | Tính đối số đến giá trị theo quy tắc của ngôn ngữ, rồi áp dụng hàm | Có | Đối số đã được tính thành giá trị |
| **Call-by-name (CBN)** | Thay thế đối số chưa tính vào thân hàm; chỉ tính khi thân thực sự dùng | Không | Không nhất thiết; có thể tính lặp |
| **Call-by-need** | Như CBN nhưng ghi nhớ kết quả của phép tính được yêu cầu | Không, cho đến khi cần | Có, thông qua cơ chế chia sẻ |
| **Normal order** | Rút gọn beta-redex trái nhất, ngoài cùng trước; có thể tiếp tục dưới lambda để đạt normal form đầy đủ | Không | Không mặc định |

Cần phân biệt **normal order chuẩn hóa toàn bộ** với **call-by-name đánh giá yếu**. Call-by-name thường **không rút gọn vào trong thân lambda** sau khi đã thu được hàm ở ngoài cùng, nên có thể dừng tại WHNF mà chưa đạt beta-normal form.

### 6.1. Call-by-value

Ví dụ mang tính minh họa:

```text
(λx. x + 1) (2 × 3)
  → (λx. x + 1) 6
  → 6 + 1
  → 7
```

Đối số `2 × 3` được tính trước khi truyền vào hàm. Đây là cách phần lớn lời gọi hàm thông thường trong JavaScript/TypeScript hoạt động: các biểu thức đối số được đánh giá trước khi thân hàm chạy.

CBV thuận lợi khi cần mô hình thực thi rõ ràng, dự đoán tác dụng phụ và dùng giá trị nhiều lần mà không tính lại đối số. Nhưng CBV có thể **làm việc thừa** khi tham số không được sử dụng.

### 6.2. Call-by-name

Ví dụ:

```text
(λx. x + x) (2 × 3)
  → (2 × 3) + (2 × 3)
  → 6 + (2 × 3)
  → 6 + 6
  → 12
```

Cách thay thế CBN mang lại lợi ích tránh tính đối số **không dùng**, nhưng khi tham số được dùng nhiều lần, biểu thức đối số có thể bị **sao chép và tính lại**.

Trong ngôn ngữ thực tế, triển khai CBN không nhất thiết sao chép văn bản; ví dụ trên diễn tả chi phí ngữ nghĩa có thể phát sinh khi thiếu chia sẻ kết quả.

### 6.3. Call-by-need

Call-by-need trì hoãn như CBN nhưng **chia sẻ kết quả lần đánh giá đầu tiên**. Ta có thể hình dung:

```text
(λx. x + x) expensive
    x ↦ thunk(expensive)

Lần đầu cần x: tính expensive, lưu kết quả v
Lần sau cần x: dùng lại v
Kết quả: v + v
```

Hành vi này gần với cách các ngôn ngữ **lazy có chia sẻ** tổ chức phép tính. Nó giúp tránh tính lại, nhưng cần quản lý trạng thái đánh giá của thunk, thời gian sống của dữ liệu và bộ nhớ cache.

**Không đồng nhất call-by-need với memoization tùy ý của mọi hàm.** Call-by-need nói về việc các lần tham chiếu tới **cùng một biểu thức đã được chia sẻ** dùng chung kết quả, thường trong ngữ nghĩa thuần. Memoization thông thường có thể lưu kết quả theo tham số và có chính sách cache riêng.

### 6.4. Normal order và bảo đảm tìm được dạng chuẩn

Một định lý quan trọng của lambda calculus thuần: **nếu một biểu thức có beta-normal form, chiến lược normal order sẽ tìm được dạng chuẩn đó** bằng chuỗi rút gọn hữu hạn.

Định lý **không** khẳng định:

- Mọi biểu thức đều có beta-normal form.
- Mọi chiến lược rút gọn đều kết thúc.
- Call-by-name đánh giá yếu luôn tính sâu đến beta-normal form.
- Thay đổi thứ tự đánh giá của chương trình có I/O, ngoại lệ hoặc trạng thái có thể làm mà không đổi hành vi.

Phạm vi của định lý là các quy tắc rút gọn beta thuần với thay thế tránh bắt biến. Khi mở rộng sang ngôn ngữ thực tế, cần xác định lại ngữ nghĩa và các hiệu ứng quan sát được.

## 7. Tính chuẩn hóa yếu, tính chuẩn hóa mạnh và tính hợp lưu

Để tránh dùng từ “kết thúc” quá chung chung, lý thuyết phân biệt:

- **Weak normalization (WN):** Tồn tại **ít nhất một** chuỗi rút gọn hữu hạn đi đến dạng chuẩn.
- **Strong normalization (SN):** **Mọi** chuỗi rút gọn đều kết thúc; không tồn tại chuỗi rút gọn vô hạn.
- **Divergence theo chiến lược:** Chiến lược được chỉ định tạo một quá trình không kết thúc, dù biểu thức có thể có dạng chuẩn theo chiến lược khác.

| Biểu thức | Có dạng chuẩn beta? | WN? | SN? | Lý do |
| --- | --- | --- | --- | --- |
| `(λx.x) a` | `a` | Có | Có | Một redex đơn giản, không có vòng tự lặp |
| `(λx.1) Ω` | `1` | Có | Không | Có đường bỏ qua `Ω`, nhưng cũng có đường tiếp tục rút gọn `Ω` mãi |
| `Ω` | Không | Không | Không | Mỗi lần rút gọn quay lại chính nó |

Ở hàng đầu, `a` có thể là biến tự do; nhận định SN được xét trên biểu thức lambda thuần đúng như đã viết, không giả định `a` là một biểu thức tùy ý có thể phân kỳ.

### Tính hợp lưu không kéo theo tính kết thúc

Lambda calculus có tính **hợp lưu** (*confluence*, thường gắn với định lý Church–Rosser): nếu cùng một biểu thức rút gọn theo hai đường khác nhau, về nguyên tắc hai nhánh có thể tiếp tục rút gọn đến các biểu thức tương đương beta.

Hệ quả đáng chú ý: **nếu một biểu thức có beta-normal form, dạng chuẩn đó là duy nhất, nếu bỏ qua khác biệt đổi tên biến bị ràng buộc** (*alpha-equivalence*).

Nhưng **hợp lưu không có nghĩa mọi phép rút gọn đều kết thúc**. Với `(λx.1) Ω`, một đường tìm thấy `1`; đường khác có thể tiếp tục rút gọn `Ω` mãi. Tính hợp lưu nói về sự nhất quán của các kết quả có thể nối lại, còn tính kết thúc nói về việc một quá trình có dừng được hay không.

```mermaid
flowchart TB
  A["(λx. 1) Ω"] -->|"Rút gọn ngoài"| B["1 — dạng chuẩn"]
  A -->|"Rút gọn trong Ω"| C["(λx. 1) Ω"]
  C -->|"Lặp trong Ω"| C
```

Sơ đồ minh họa hai lựa chọn rút gọn; mũi tên vòng thể hiện khả năng chọn lại redex không tiến triển trong `Ω`.

## 8. Từ mô hình lambda đến JavaScript/TypeScript

JavaScript/TypeScript sử dụng **đánh giá đối số thông thường theo CBV**: biểu thức đối số được đánh giá trước khi gọi hàm. Điều này vẫn đúng khi thân hàm bỏ qua đối số.

Để tránh ví dụ treo chương trình, hãy dùng **ngoại lệ** thay cho phép tính vô hạn để quan sát phần nào có được thực thi:

```ts
function fail(): never {
  throw new Error("Đối số đã được đánh giá");
}

function chooseFirst<A, B>(first: A, _second: B): A {
  return first;
}

// chooseFirst(42, fail());
// Nếu bỏ dấu //, fail() sẽ ném lỗi trước khi thân chooseFirst chạy.

const chosen = true ? 42 : fail();
console.log(chosen); // 42; fail() không chạy
```

**Ngoại lệ không phải divergence**: nó dừng thực thi theo đường lỗi. Tuy vậy, ví dụ chứng minh rằng **vị trí của phép tính** quyết định xem nó có chạy hay không.

Nếu cần trì hoãn đối số, truyền **thunk**:

```ts
type Thunk<T> = () => T;

function chooseFirstLazy<A, B>(
  first: Thunk<A>,
  _second: Thunk<B>,
): A {
  return first();
}

const safe = chooseFirstLazy(
  () => 42,
  () => fail(),
);

console.log(safe); // 42
```

Tại đây, hai **giá trị hàm** đã được tạo và truyền vào; thân hàm `fail` nằm trong thunk thứ hai nên không được gọi.

### Cần phân biệt cú pháp điều kiện với lời gọi hàm

Trong JavaScript:

```ts
const token: string | null = "abc";

const result = token ?? fail();
// result = "abc", không gọi fail()

const ready = false && fail();
// ready === false, không gọi fail()
```

Các toán tử `??`, `&&`, `||` và `? :` có quy tắc **đánh giá ngắn mạch riêng**. Điều đó không biến lời gọi hàm JavaScript nói chung thành call-by-name hoặc call-by-need.

Trong mã có tác dụng phụ, chương trình phải bảo toàn **thứ tự quan sát được**. Việc chuyển đổi một biểu thức CBV sang dạng trì hoãn có thể bỏ qua log, cập nhật trạng thái, exception hoặc I/O vốn được thực hiện trước đó. Đây không chỉ là tối ưu hiệu năng; đó có thể là **thay đổi ngữ nghĩa**.

## 9. Tính kết thúc của đệ quy: tìm đại lượng giảm

Lập trình hàm thường dùng đệ quy để biểu diễn phép tính thay vì vòng lặp có biến thay đổi. Nhưng viết hàm đệ quy **không tự chứng minh hàm sẽ kết thúc**.

Một cách suy luận phổ biến là tìm **đại lượng đo lường giảm dần** (*decreasing measure*):

1. Đại lượng đó nhận giá trị trong tập không thể giảm vô hạn, chẳng hạn số tự nhiên.
2. Mọi lần gọi đệ quy đi về **bài toán nhỏ hơn**.
3. Có **trường hợp cơ sở** dừng đệ quy.

### Ví dụ: cộng một danh sách

Định nghĩa trên danh sách bất biến:

\[
\operatorname{sum}([]) = 0
\]

\[
\operatorname{sum}(x::xs) = x + \operatorname{sum}(xs)
\]

Ở đây, `x::xs` nghĩa là phần tử đầu `x` nối với phần đuôi `xs`. Mỗi bước dùng phần đuôi ngắn hơn, nên chiều dài danh sách là một đại lượng giảm.

```ts
type List =
  | { readonly kind: "nil" }
  | { readonly kind: "cons"; readonly head: number; readonly tail: List };

function sumList(list: List): number {
  if (list.kind === "nil") {
    return 0;
  }
  return list.head + sumList(list.tail);
}

const example: List = {
  kind: "cons",
  head: 2,
  tail: {
    kind: "cons",
    head: 5,
    tail: { kind: "nil" },
  },
};

console.log(sumList(example)); // 7
```

Với **danh sách hữu hạn, không có chu kỳ**, số nút `cons` giảm sau mỗi lời gọi. Điều đó giải thích lý do đệ quy **kết thúc trong mô hình toán học**.

Trên runtime thật, một danh sách quá dài có thể gây tràn ngăn xếp trước khi đi hết; kết thúc về mặt lý thuyết và khả năng chạy được trong giới hạn tài nguyên là hai vấn đề khác nhau.

### Ví dụ sai: không có tiến triển

```ts
// Chỉ minh họa, không chạy.
function countDownWrong(n: number): number {
  if (n === 0) return 0;
  return countDownWrong(n); // n không thay đổi
}
```

Lời gọi với `n !== 0` không tiến gần tới trường hợp cơ sở. Ngoài ra, ngay cả khi viết `n - 1`, ta vẫn phải kiểm tra **miền đầu vào**: với `n < 0`, giảm `n` mãi không tiến tới `0`.

Bản đúng về lập luận cần quy định đầu vào không âm và giảm đến 0:

```ts
function countDown(n: number): number {
  if (!Number.isSafeInteger(n) || n < 0) {
    throw new Error("n phải là số nguyên an toàn không âm");
  }

  // Dạng lặp tránh dùng ngăn xếp đệ quy cho đầu vào lớn.
  while (n > 0) {
    n -= 1;
  }

  return n;
}

console.log(countDown(3)); // 0
```

Trường hợp lỗi đầu vào được **từ chối rõ ràng**; vòng lặp chỉ xét những giá trị có đại lượng `n` giảm chặt về `0`. Từ chối đầu vào không hợp lệ là một lựa chọn thiết kế và khác với việc trả một kết quả toán học cho mọi đầu vào bất kỳ.

## 10. Hàm toàn phần, hàm bộ phận và giới hạn của việc chứng minh kết thúc

**Hàm toàn phần** (*total function*) theo nghĩa toán học cho một đầu ra xác định với mọi đầu vào trong **miền đã công bố**. **Hàm bộ phận** (*partial function*) có thể không xác định với một số đầu vào, ví dụ do không kết thúc.

Ví dụ:

\[
f(n) = n + 1 \quad (n \in \mathbb{N})
\]

là toàn phần trên số tự nhiên trong toán học.

Ngược lại, định nghĩa “lấy phần tử đầu tiên của danh sách” mà không quy định trường hợp danh sách rỗng chỉ là bộ phận nếu miền là **tất cả danh sách**. Có thể chuyển nó thành hàm toàn phần bằng cách trả về dạng tùy chọn:

```ts
type Option<T> =
  | { readonly kind: "none" }
  | { readonly kind: "some"; readonly value: T };

function first<T>(values: readonly T[]): Option<T> {
  return values.length === 0
    ? { kind: "none" }
    : { kind: "some", value: values[0]! };
}

console.log(first([]));      // { kind: "none" }
console.log(first([10, 20])); // { kind: "some", value: 10 }
```

Hàm xử lý đủ các trường hợp dữ liệu theo hợp đồng. Trong runtime thực tế, vẫn có các giới hạn về bộ nhớ, môi trường, ngoại lệ và các điều kiện vận hành; vì vậy “toàn phần” trong lập luận kiểu dữ liệu không phải lời hứa hệ thống không bao giờ lỗi.

### Vì sao không thể tự động xác định mọi chương trình có kết thúc?

**Bài toán dừng** (*halting problem*) cho biết không tồn tại một thuật toán tổng quát có thể quyết định đúng cho **mọi chương trình và mọi đầu vào** của một mô hình tính toán đủ mạnh liệu chương trình có dừng hay không.

Từ đó:

- Không thể kỳ vọng một linter hoặc bộ biên dịch luôn chứng minh được mọi vòng lặp, mọi đệ quy trong ngôn ngữ Turing-complete đều kết thúc.
- Có thể dùng **kiểm tra được nhưng hạn chế**: đệ quy cấu trúc, hệ kiểu giới hạn khả năng đệ quy, bộ chứng minh tương tác hoặc thước đo giảm.
- Không chứng minh được kết thúc **không đồng nghĩa** đã chứng minh chương trình phân kỳ.

Một ví dụ lý thuyết quan trọng là **simply typed lambda calculus thuần không có đệ quy tổng quát**: các biểu thức đúng kiểu trong mô hình này có tính **strong normalization**. Nhưng khi bổ sung toán tử điểm cố định, đệ quy tổng quát hoặc các cơ chế đủ mạnh tương đương, ta có thể diễn đạt biểu thức không kết thúc.

Đây là một đánh đổi thiết kế: hệ thống ngôn ngữ có khả năng đảm bảo kết thúc mạnh thường giới hạn một số cách biểu đạt tính toán; ngôn ngữ thực dụng cho phép đệ quy tổng quát thì cần thêm kỷ luật và kiểm chứng ở cấp chương trình.

## 11. Vô hạn nhưng vẫn hữu ích: tính sinh được (*productivity*)

**Một cấu trúc dữ liệu có thể biểu diễn chuỗi vô hạn mà chương trình tiêu thụ một đoạn hữu hạn của nó vẫn kết thúc.**

Khái niệm này được gọi là **productivity**: phép tính có thể cung cấp phần kết quả tiếp theo khi được yêu cầu, thay vì mắc kẹt mãi trước khi tạo ra kết quả quan sát được.

Generator trong JavaScript là ví dụ dễ thấy:

```ts
function* naturals(): Generator<bigint> {
  let n = 0n;

  while (true) {
    yield n;
    n += 1n;
  }
}

function take<T>(count: number, values: Iterable<T>): T[] {
  if (!Number.isSafeInteger(count) || count < 0) {
    throw new Error("count phải là số nguyên an toàn không âm");
  }

  const result: T[] = [];
  if (count === 0) return result;

  for (const value of values) {
    result.push(value);
    if (result.length === count) break;
  }

  return result;
}

const prefix = take(5, naturals());
// [0n, 1n, 2n, 3n, 4n]
```

`naturals()` có khả năng tạo không giới hạn giá trị theo nhu cầu, nhưng `take(5, ...)` chỉ yêu cầu năm phần tử rồi dừng. Ta không cần chờ “toàn bộ dãy số tự nhiên” được tính xong.

Phân biệt:

- **Termination:** quá trình tính toán được hỏi có kết thúc sau hữu hạn bước không?
- **Productivity:** với cấu trúc đồng đệ quy hoặc luồng lười, hệ thống có thể tiếp tục cung cấp từng phần kết quả quan sát được không?

Một generator có vòng lặp nhưng không bao giờ `yield` trong khi người dùng đang chờ `next()` là ví dụ **không productive** đối với yêu cầu đó. Việc có cú pháp generator không tự đảm bảo tính sinh được.

## 12. Thứ tự đánh giá và tác dụng phụ

Các lập luận beta-reduction thuần dựa vào tính chất một biểu thức có thể được thay bằng biểu thức tương đương mà không làm thay đổi hành vi quan sát được. Với I/O và trạng thái, bỏ qua hoặc tính lặp một biểu thức có thể làm thay đổi chương trình.

```ts
const events: string[] = [];

function logAndReturn(): number {
  events.push("Đã chạy");
  return 99;
}

function ignore(_value: number): number {
  return 1;
}

const answer = ignore(logAndReturn());

console.log(answer); // 1
console.log(events); // ["Đã chạy"]
```

Vì JavaScript đánh giá đối số trước khi gọi `ignore`, thông báo được ghi dù tham số bị bỏ qua.

Nếu thay bằng thunk:

```ts
const events: string[] = [];

function logAndReturn(): number {
  events.push("Đã chạy");
  return 99;
}

function ignoreLazy(_compute: () => number): number {
  return 1;
}

const answer = ignoreLazy(() => logAndReturn());

console.log(answer); // 1
console.log(events); // []
```

Hai chương trình trả cùng một **số** nhưng khác **dấu vết tác dụng phụ**. Vậy không thể áp dụng phép biến đổi tùy ý chỉ dựa trên giá trị cuối cùng, trừ khi tác dụng phụ không thuộc hành vi cần bảo toàn.

Tương tự, với **call-by-name không chia sẻ**, một phép tính tạo tác dụng phụ có thể chạy nhiều lần nếu tham số được dùng nhiều lần; với **call-by-need**, nó có thể chỉ chạy một lần. Trong thực tế, các hệ thống theo phong cách hàm thường **cô lập hiệu ứng**, ví dụ chỉ biểu diễn tác vụ I/O như dữ liệu rồi thực thi ở ranh giới chương trình, hoặc dùng các abstraction để kiểm soát thứ tự thực thi.

**Lập trình hàm không yêu cầu mọi thứ đều lười.** Sử dụng hàm thuần, dữ liệu bất biến và hợp thành vẫn mang lại lợi ích trong ngôn ngữ CBV. Thứ tự đánh giá là một quyết định ngữ nghĩa cần hiểu rõ, không phải thước đo mức độ “hàm” của mã.

## 13. Chi phí và đánh đổi khi trì hoãn phép tính

Các chiến lược đánh giá giải quyết những vấn đề khác nhau; không có chiến lược nào luôn tốt nhất.

| Khía cạnh | Đánh giá ngay / CBV | Đánh giá lười có chia sẻ / call-by-need |
| --- | --- | --- |
| Đối số không dùng | Có thể tính dư | Có thể bỏ qua |
| Đối số dùng nhiều lần | Đã có giá trị sẵn | Tính lần đầu rồi dùng lại nếu chia sẻ đúng |
| Thời điểm xảy ra lỗi | Thường xuất hiện khi tính đối số trước lời gọi | Có thể chỉ xuất hiện khi kết quả bị buộc đánh giá |
| Thứ tự I/O | Thường rõ theo quy tắc thực thi ngôn ngữ | Cần mô hình hiệu ứng rõ, tránh phụ thuộc thời điểm buộc tính |
| Bộ nhớ | Có thể tạo dữ liệu trung gian sớm | Thunk và cache có thể giữ tham chiếu lâu |
| Hiệu năng | Dễ dự đoán hơn cho phép tính nhỏ | Có lợi khi bỏ qua được nhánh đắt, nhưng có overhead quản lý |
| Giá trị vô hạn | Không thể tạo toàn bộ một cách háo hức | Có thể khai thác tiền tố hữu hạn nếu tính toán productive |

Lợi ích của tính lười thường đến từ việc **tránh công việc không được yêu cầu**, ví dụ tìm thấy phần tử phù hợp sớm, bỏ qua tính toán dự phòng hoặc chỉ tiêu thụ tiền tố của luồng dữ liệu. Nhưng sự trì hoãn cũng có thể tạo:

- **Chi phí tạo và gọi thunk**, cùng việc kiểm tra cache.
- **Giữ bộ nhớ lâu hơn** nếu thunk còn giữ tham chiếu tới cấu trúc lớn hoặc kết quả cache.
- **Khó dự đoán thời điểm lỗi** và thời điểm xảy ra tác dụng phụ nếu chương trình không cô lập hiệu ứng.
- **Khó định vị nút nghẽn** nếu chuỗi tính toán dài chỉ được kích hoạt muộn.

Trong thiết kế phần mềm, hãy đo chi phí thật của chương trình, tránh áp dụng lười cho mọi bước chỉ vì biểu thức có vẻ gọn.

### Ví dụ bộ nhớ kết quả của một thunk đồng bộ

```ts
function once<T>(compute: () => T): () => T {
  let cache: { value: T } | undefined;

  return () => {
    if (cache === undefined) {
      cache = { value: compute() };
    }
    return cache.value;
  };
}

let calls = 0;

const getReport = once(() => {
  calls += 1;
  return { rows: [1, 2, 3] };
});

const firstReport = getReport();
const secondReport = getReport();

console.log(calls); // 1
console.log(firstReport === secondReport); // true
```

Đây là mô phỏng đơn giản của **trì hoãn rồi chia sẻ giá trị**. Nếu `compute` ném lỗi, cache chưa được gán và lần sau sẽ thử lại. Mẫu này không bao quát tính toán bất đồng bộ, tái nhập khi đang tính, chính sách cache lỗi hay nhiều tác vụ đồng thời; những trường hợp ấy cần quy ước và triển khai riêng.

## 14. Cách phân tích một biểu thức có nguy cơ không kết thúc

Khi đánh giá một biểu thức phức tạp, có thể đi theo quy trình:

1. **Xác định ngữ nghĩa thực thi.** Ngôn ngữ dùng CBV, CBN, call-by-need hay một quy tắc ngắn mạch cục bộ?
2. **Tách các redex và nhánh có thể bỏ qua.** Phần nào bắt buộc phải tính để tạo kết quả ngoài cùng?
3. **Tìm trường hợp cơ sở.** Với đệ quy, tìm đại lượng giảm và miền đầu vào mà sự giảm đó có hiệu lực.
4. **Xem yêu cầu là giá trị hoàn chỉnh hay chỉ quan sát một phần.** Một hàm/lazy stream có thể cung cấp phần đầu trong khi bên trong còn phép tính chưa hoàn tất.
5. **Phân biệt kết thúc về toán học với dừng do runtime.** Tràn ngăn xếp, ngoại lệ, timeout và thiếu bộ nhớ có ngữ nghĩa khác nhau.
6. **Đánh giá tác dụng phụ và chi phí.** Trì hoãn hoặc tính lại biểu thức có thay đổi log, I/O, trạng thái hoặc thời điểm ném lỗi không?
7. **Chỉ tối ưu sau khi hiểu tính đúng.** Khi phép biến đổi có thể thay đổi hành vi, hãy bổ sung ranh giới hiệu ứng, điều kiện hoặc bằng chứng cần thiết.

### Ba câu hỏi để kiểm tra trực giác

**Câu hỏi A:** Với `(λx.7) Ω`, biểu thức có beta-normal form không? Mọi chiến lược đều tìm được dạng đó không?

**Đáp án:** Có, beta-normal form là `7`. Không: một chiến lược cứ rút gọn `Ω` trước có thể lặp vô hạn. Biểu thức weakly normalizing nhưng không strongly normalizing.

**Câu hỏi B:** Với `λx.((λy.y) x)`, khi nào phép tính có thể xem là xong?

**Đáp án:** Nếu chỉ cần hàm ở ngoài cùng theo chiến lược yếu, biểu thức đã là WHNF. Nếu yêu cầu beta-normal form đầy đủ, phải rút gọn bên trong để có `λx.x`.

**Câu hỏi C:** Đổi một tham số kiểu `T` thành `() => T` có luôn giữ nguyên hành vi không?

**Đáp án:** Không. Thời điểm và số lần phép tính được thực hiện thay đổi. Nếu biểu thức có tác dụng phụ, ném lỗi hoặc phụ thuộc trạng thái môi trường, hành vi quan sát được cũng có thể thay đổi.

## 15. Bài tập thực hành

### Bài tập 1 — Đổi tên tránh bắt biến

Rút gọn:

```text
(λx. λy. x y) y
```

**Đáp án tham khảo:**

```text
(λx. λy. x y) y
   =α (λx. λz. x z) y
   →β λz. y z
```

Không được viết `λy.y y` vì khi đó `y` tự do của đối số bị bắt vào binder bên trong.

### Bài tập 2 — Nhận diện redex và normal form

Cho:

```text
λz. ((λx. x) ((λy. y) z))
```

Biểu thức có là WHNF không? Có là beta-normal form không?

**Đáp án:** Nó là WHNF vì có lambda ở ngoài cùng. Nó chưa là beta-normal form, vì bên trong có hai beta-redex. Có thể rút gọn thành `λz.z`.

### Bài tập 3 — CBN và CBV

Xét:

```text
(λx. 5) ((λy. y) 10)
```

Hãy viết một đường rút gọn theo hướng “ngoài trước” và một đường theo hướng “đối số trước”.

**Đáp án tham khảo:**

```text
Ngoài trước:
(λx. 5) ((λy. y) 10) → 5

Đối số trước:
(λx. 5) ((λy. y) 10)
    → (λx. 5) 10
    → 5
```

Cả hai đều kết thúc vì đối số cũng có dạng chuẩn. Khác biệt chủ yếu là bước tính bị bỏ qua trong cách ngoài trước.

### Bài tập 4 — Đệ quy không kết thúc

Xét:

```ts
// Không gọi với đầu vào âm.
function reachZero(n: number): number {
  if (n === 0) return 0;
  return reachZero(n - 1);
}
```

Điều kiện miền đầu vào nào đủ để lập luận thuật toán kết thúc, nếu bỏ qua giới hạn ngăn xếp?

**Đáp án:** `n` phải là số nguyên hữu hạn **không âm**; mỗi bước `n-1` làm giảm số tự nhiên cho đến `0`. Trên JavaScript, với số quá lớn và giới hạn tài nguyên thực tế, cần thêm ràng buộc triển khai. Chỉ biết `n` là `number` thì không đủ.

### Bài tập 5 — Phân biệt kết thúc và productivity

Generator sinh số tự nhiên liên tục, còn chương trình gọi `take(3, naturals())`. Toàn bộ generator có kết thúc không? Lời gọi `take` có kết thúc không?

**Đáp án:** Bộ sinh có thể tiếp tục mãi nếu luôn được yêu cầu giá trị; nó không có điểm kết thúc tự nhiên. Nhưng `take(3, ...)` kết thúc sau khi nhận ba phần tử, vì generator cung cấp từng giá trị sau hữu hạn công việc.

### Bài tập 6 — Tác dụng phụ khi trì hoãn

Xem hai đoạn:

```ts
let logs = 0;

const sideEffect = () => {
  logs += 1;
  return 100;
};

const eager = ((ignored: number) => 5)(sideEffect());
// logs === 1

logs = 0;

const lazy = ((ignored: () => number) => 5)(sideEffect);
// logs === 0
```

Vì sao cả hai cho cùng kết quả số nhưng không tương đương về hành vi?

**Đáp án:** Đoạn đầu gọi `sideEffect()` trong lúc đánh giá đối số; đoạn sau chỉ truyền hàm và không gọi nó. Việc tăng biến `logs` là tác dụng phụ quan sát được nên cách chuyển đổi làm thay đổi ngữ nghĩa chương trình.

## 16. Ghi nhớ

**Thứ tự rút gọn ảnh hưởng đến việc một chương trình có tìm thấy kết quả hay không.** Trong lambda calculus thuần, một biểu thức có thể có dạng chuẩn nhưng một đường rút gọn vẫn phân kỳ. **Normal order** có bảo đảm tìm được beta-normal form nếu dạng đó tồn tại; **call-by-value** tính đối số trước; **call-by-name** trì hoãn nhưng có thể lặp phép tính; **call-by-need** trì hoãn và chia sẻ kết quả.

Để suy luận về kết thúc, cần chỉ rõ **chiến lược đánh giá**, **miền đầu vào**, **điều kiện cơ sở** và **đại lượng giảm**. Với chuỗi vô hạn, cần phân biệt **kết thúc toàn bộ** với **khả năng sinh từng phần kết quả**. Khi áp dụng vào phần mềm thực tế, hãy tính đến tác dụng phụ, ngoại lệ, bộ nhớ và tài nguyên: những yếu tố đó quyết định một phép biến đổi nhìn có vẻ tương đương về mặt toán học có thực sự bảo toàn hành vi chương trình hay không.
