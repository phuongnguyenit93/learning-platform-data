# Biến, biểu thức lambda và phép áp dụng

## Mục tiêu học tập

**Lambda calculus** (phép tính lambda) là mô hình hình thức nhỏ gọn để nghiên cứu hàm và phép tính. Đằng sau các hàm ẩn danh, hàm bậc cao, hợp thành hàm và nhiều nguyên lý lập trình hàm (Functional Programming) là ba thành phần cơ bản: **biến**, **trừu tượng lambda** và **phép áp dụng hàm**.

Sau bài này, người học có thể:

- Đọc, viết và phân tích biểu thức lambda theo cú pháp chính xác.
- Phân biệt biến **tự do** và **bị ràng buộc**, xác định phạm vi của biến.
- Diễn giải phép áp dụng dưới dạng **thay thế đối số** (beta reduction) mà không bắt nhầm biến.
- Nhận biết phép **đổi tên alpha**, phép **rút gọn beta** và phép **rút gọn eta** cùng các điều kiện liên quan.
- Liên hệ mô hình hình thức với hàm ẩn danh, closure, currying và higher-order function trong TypeScript/JavaScript.
- Giải thích vì sao chiến lược đánh giá và tác dụng phụ ảnh hưởng tới hành vi chương trình, dù biểu thức lambda có vẻ đơn giản.

## 1. Ba viên gạch xây dựng lambda calculus

Trong **lambda calculus không định kiểu** (untyped lambda calculus) thuần túy, tập biểu thức được định nghĩa đệ quy:

```text
M, N ::= x          -- Biến (variable)
       | (λx.M)     -- Trừu tượng hàm (abstraction)
       | (M N)      -- Áp dụng hàm (application)
```

Trong đó:

| Cấu trúc | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| **Biến** | `x`, `y`, `f` | Một tên tham chiếu đến giá trị hoặc tham số trong phạm vi thích hợp |
| **Trừu tượng** | `λx.x` | Một hàm nhận một đối số tên `x` và trả lại chính đối số đó |
| **Áp dụng** | `(λx.x) a` | Dùng biểu thức hàm với biểu thức đối số `a` |

Ký hiệu `λx.M` được đọc là “hàm nhận `x`, thân là `M`”; dấu chấm tách tham số khỏi thân. Cả hàm và đối số trong `M N` đều là **biểu thức**: hàm có thể là kết quả của một phép tính khác, còn đối số cũng có thể là hàm.

Ba quy tắc đủ để xây biểu thức lớn một cách đệ quy:

```text
x                            -- Một biến
λx.x                         -- Hàm đồng nhất
λx.λy.x                      -- Hàm nhận x rồi nhận y, trả x
(λx.x) y                    -- Áp dụng hàm đồng nhất cho y
(λf.λx.f (f x)) (λn.n)       -- Hàm bậc cao nhận một hàm khác
```

Lambda calculus cơ bản **không** có sẵn số, chuỗi, vòng lặp, đối tượng, phép cộng hay I/O. Chúng có thể được mã hóa bằng hàm hoặc bổ sung trong một ngôn ngữ mở rộng. Khi bài này viết `x + 1`, ta đang dùng một phần mở rộng có số và phép cộng để minh họa, chứ không khẳng định `+` là cú pháp nguyên thủy của lambda calculus.

### 1.1. Quy ước về dấu ngoặc

Hai quy ước đọc biểu thức rất quan trọng:

1. **Áp dụng kết hợp trái**: `f a b` nghĩa là `((f a) b)`, không phải `f (a b)`.
2. **Thân của lambda trải về bên phải hết mức có thể**: `λx.x y` nghĩa là `λx.(x y)`, không phải `(λx.x) y`.

```text
f a b c                = (((f a) b) c)

λx.λy.x y              = λx.(λy.(x y))

(λx.x) y               = (λx.x) được áp dụng cho y

λx.x y                 = hàm nhận x rồi áp dụng x cho y
```

Khi cần phân biệt ranh giới hàm và đối số, hãy thêm dấu ngoặc dù cú pháp cho phép lược bỏ.

## 2. Biến tự do, biến bị ràng buộc và phạm vi

Một **trừu tượng** `λx.M` giới thiệu tham số `x` có hiệu lực trong thân `M`. Các lần xuất hiện của `x` thuộc phạm vi này được gọi là **bị ràng buộc** (*bound occurrences*). Tên không bị trừu tượng tương ứng ràng buộc trong biểu thức là **biến tự do** (*free variable*).

```text
λx. x y
    ^ ^
    | └── y tự do (không có λy bao ngoài)
    └──── x bị λx ràng buộc

λx.λy. x y
        ^ ^
        | └── y bị λy ràng buộc
        └──── x bị λx ràng buộc
```

Một tên có thể xuất hiện vừa tự do vừa bị ràng buộc trong cùng một biểu thức. Vì vậy, phải xét **từng lần xuất hiện** cùng phạm vi bao quanh nó, thay vì chỉ nhìn vào tên.

### 2.1. Tập biến tự do

Ký hiệu `FV(M)` là tập biến tự do của biểu thức `M`. Ta định nghĩa:

```text
FV(x)       = {x}
FV(M N)     = FV(M) ∪ FV(N)
FV(λx.M)    = FV(M) \ {x}
```

Các ví dụ:

| Biểu thức | Biến tự do | Diễn giải |
| --- | --- | --- |
| `x` | `{x}` | Chưa có lambda nào ràng buộc `x` |
| `λx.x` | `{}` | `x` đã được ràng buộc |
| `λx.y` | `{y}` | `x` là tham số không dùng; `y` vẫn tự do |
| `λx.x y` | `{y}` | `x` bị ràng buộc; `y` tự do |
| `(λx.x) x` | `{x}` | `x` ở đối số bên ngoài không nằm trong phạm vi `λx` |
| `λx.λy.x (y z)` | `{z}` | Chỉ `z` là biến tự do |

Biểu thức không có biến tự do gọi là **biểu thức đóng** (*closed term*). Chẳng hạn `λx.x` đóng, còn `λx.x y` là biểu thức mở (*open term*) vì còn `y` tự do.

### 2.2. Che khuất tên (shadowing)

```text
λx. (λx. x) x
         ^    ^
         |    └── Do λx ngoài ràng buộc
         └─────── Do λx trong ràng buộc
```

Hai ký hiệu `λx` giới thiệu **hai tham số khác nhau**. Trong thân của lambda bên trong, tên `x` mới che khuất tên `x` của lambda bên ngoài. Do đó:

```text
λx.(λx.x) x
≡α λa.(λb.b) a
```

Cách đổi tên thứ hai cho thấy rõ mỗi biến tham chiếu đến tham số nào. Trong TypeScript/JavaScript, tham số của hàm lồng nhau cũng có phạm vi từ vựng và có thể che khuất tên bên ngoài.

## 3. Biểu thức lambda là phép trừu tượng hóa

**Abstraction** mô tả phép tính dựa trên một tham số mà chưa cần cung cấp đối số. Ví dụ:

```text
λx.x                   -- Identity: trả chính đối số
λx.λy.x                -- Trả đối số thứ nhất
λf.λx.f x              -- Nhận f rồi tạo hàm áp dụng f lên x
λf.λg.λx.f (g x)       -- Hợp thành f và g
```

Biểu thức `λx.M` có một tham số ngay tại lớp ngoài cùng. Hàm nhận nhiều đối số có thể được biểu diễn bằng **các lambda lồng nhau**, mỗi lần áp dụng nhận một đối số. Đây là cơ sở của *currying*.

### 3.1. Liên hệ với arrow function

```ts
const identity = <T>(x: T): T => x;

const first = <A>(x: A) =>
  <B>(_y: B): A => x;

const compose = <A, B, C>(
  f: (b: B) => C,
  g: (a: A) => B,
) => (x: A): C => f(g(x));

identity(7);                     // 7
first("trái")(999);              // "trái"
compose((x: number) => x * 2,
        (x: number) => x + 1)(3); // 8
```

Tương ứng về ý tưởng:

```text
λx.x                  ↔  x => x
λx.λy.x               ↔  x => y => x
λf.λg.λx.f (g x)      ↔  f => g => x => f(g(x))
```

Dấu `↔` ở đây nói về **mẫu hình hàm**. TypeScript/JavaScript có thêm kiểu dữ liệu, ngoại lệ, đối tượng, trạng thái có thể đổi và tác dụng phụ; không nên đồng nhất mọi chương trình JavaScript với lambda calculus thuần.

### 3.2. Closure và phạm vi từ vựng

Khi một hàm được tạo bên trong hàm khác, nó có thể **giữ liên hệ với các biến thuộc môi trường định nghĩa**. Đây là *closure*:

```ts
function makeAdder(base: number) {
  return (amount: number): number => base + amount;
}

const addTen = makeAdder(10);

addTen(5); // 15
addTen(2); // 12
```

Hàm trả về vẫn có thể dùng `base` dù lời gọi `makeAdder(10)` đã kết thúc. Giá trị `base` thuộc môi trường từ vựng nơi hàm được định nghĩa.

Lưu ý rằng closure **không tự bảo đảm tính bất biến hay tính thuần**:

```ts
let bonus = 1;
const addBonus = (n: number): number => n + bonus;

addBonus(5); // 6
bonus = 20;
addBonus(5); // 25
```

Kết quả của `addBonus(5)` phụ thuộc trạng thái bên ngoài tại thời điểm gọi. Để xây các phép biến đổi dễ suy luận, ưu tiên truyền phụ thuộc thành đối số hoặc đóng gói **giá trị bất biến** có ngữ nghĩa rõ ràng.

## 4. Phép áp dụng: đưa đối số vào hàm

**Application** là biểu thức `M N`, nghĩa là áp dụng `M` vào `N` khi `M` biểu diễn một hàm. Quy tắc biến đổi cốt lõi là **beta reduction**:

```text
(λx.M) N   →β   M[x := N]
```

`M[x := N]` có nghĩa là: trong `M`, thay các **lần xuất hiện tự do của x** bằng biểu thức `N`, đồng thời tránh làm thay đổi liên kết biến ngoài ý muốn.

Ví dụ đơn giản:

```text
(λx.x) a
→β a

(λx.λy.x) a
→β λy.a

(λx.x x) (λz.z)
→β (λz.z) (λz.z)
→β λz.z
```

Trong ví dụ cuối, đối số `λz.z` được thay ở **hai vị trí** mà `x` xuất hiện. Quy tắc này mô tả phép thay thế ở mức biểu thức; nó không khẳng định mọi runtime phải sao chép một hàm vật lý hai lần.

### 4.1. Áp dụng nhiều đối số và currying

```text
((λx.λy.x) a) b
→β (λy.a) b
→β a
```

Như vậy, `λx.λy.x` là hàm **nhận x rồi trả về một hàm nhận y**. Lời gọi thứ nhất trả một hàm; lời gọi thứ hai mới trả kết quả cuối.

```ts
const add = (a: number) => (b: number): number => a + b;

const addFive = add(5);  // Áp dụng đối số thứ nhất
addFive(3);              // 8: áp dụng đối số thứ hai
add(5)(3);               // 8
```

Phân biệt:

- **Currying:** biểu diễn một phép tính nhận nhiều tham số thành chuỗi hàm một tham số.
- **Partial application:** cung cấp một phần đối số cho một hàm rồi nhận hàm chờ các đối số còn lại.

Hai khái niệm có liên hệ gần, nhưng không phải một: có thể áp dụng một phần đối số cho hàm đã được curry, hoặc dùng công cụ partial application cho hàm nhiều tham số thông thường.

### 4.2. Hàm bậc cao và hợp thành qua ứng dụng

```text
B = λf.λg.λx.f (g x)

B f g x
= (((B f) g) x)
→β f (g x)
```

`B` là một *combinator* hợp thành. Nó nhận hai hàm và trả về hàm mới. Chính cơ chế **hàm là giá trị có thể truyền và trả về** tạo nền tảng hình thức cho higher-order function và composition.

## 5. Thay thế phải tránh bắt nhầm biến (variable capture)

Thay thế ký hiệu `M[x := N]` không đơn giản là tìm và thay chuỗi ký tự. Nếu `N` có biến tự do trùng tên với một lambda bao quanh vị trí được thay, phép thay thế ngây thơ có thể **bắt** biến tự do ấy thành biến bị ràng buộc.

Ví dụ:

```text
(λx.λy.x) y
```

Nếu thay `x` bằng `y` chỉ bằng chữ viết, ta sẽ có `λy.y`. Kết quả này **sai**: `y` của đối số ban đầu là biến tự do, nhưng trong `λy.y` nó bị lambda mới ràng buộc.

Cách đúng là **đổi tên tham số ràng buộc thành một tên mới** trước khi thay:

```text
(λx.λy.x) y
≡α (λx.λz.x) y        -- z là tên mới, không xung đột
→β λz.y               -- y vẫn tự do
```

Kết quả `λz.y` có biến tự do `y`, đúng với ý nghĩa của biểu thức đầu vào.

### 5.1. Quy tắc thay thế có tránh capture

Có thể mô tả phép thay thế bằng bốn trường hợp sau:

```text
x[x := N]            = N
y[x := N]            = y                 khi y ≠ x

(P Q)[x := N]        = (P[x := N]) (Q[x := N])

(λx.P)[x := N]       = λx.P              vì x bị lambda này ràng buộc
```

Đối với `(λy.P)[x := N]` khi `y ≠ x`:

- Nếu `y ∉ FV(N)`, có thể thay bên trong: `λy.(P[x := N])`.
- Nếu `y ∈ FV(N)`, cần chọn tên mới `z` sao cho không gây xung đột, đổi `λy.P` thành một biểu thức tương đương alpha dùng `z`, **rồi** thay `x` bằng `N`.

Trong triển khai hình thức, “tên mới” phải thật sự **fresh** so với những tên liên quan; công cụ xử lý biểu thức thường dùng các biểu diễn như *De Bruijn indices* hoặc tên duy nhất để hạn chế nhầm lẫn. Người mới học có thể giải tay bằng cách đổi tên rõ ràng.

### 5.2. Biểu thức đóng và ngữ cảnh mở

```text
λx.x               -- Đóng: FV = {}
λx.x y             -- Mở: FV = {y}
(λx.λy.x) y        -- Mở: FV = {y}
```

Biểu thức mở vẫn có thể được nghiên cứu; ý nghĩa của nó phụ thuộc vào một **môi trường** cung cấp giá trị cho biến tự do. Biểu thức đóng không cần môi trường ngoài để giải quyết tên biến, nhưng vẫn có thể không kết thúc khi đánh giá trong lambda calculus không định kiểu.

## 6. Ba phép biến đổi: alpha, beta và eta

| Phép biến đổi | Mẫu chính | Ý nghĩa | Điều kiện quan trọng |
| --- | --- | --- | --- |
| **Alpha (α)** | `λx.M ≡α λz.M[x := z]` | Đổi tên biến bị ràng buộc | `z` phải mới và việc đổi tên không được gây capture |
| **Beta (β)** | `(λx.M) N →β M[x := N]` | Áp dụng hàm thông qua thay thế đối số | Thay thế phải tránh capture |
| **Eta (η)** | `λx.F x →η F` | Loại bỏ lớp hàm chỉ chuyển tiếp đối số | `x ∉ FV(F)`, trong mô hình hàm phù hợp |

Ví dụ alpha:

```text
λx.x          ≡α λu.u
λx.λy.x       ≡α λa.λb.a
```

Nhưng `λx.y` và `λy.y` **không** tương đương alpha: biểu thức đầu có `y` tự do, biểu thức sau không có biến tự do.

Ví dụ beta:

```text
(λf.λx.f x) g
→β λx.g x
```

Ví dụ eta:

```text
λx.f x
→η f                    khi x không xuất hiện tự do trong f
```

Không được rút gọn `λx.x x` thành `x` theo eta, vì biến `x` xuất hiện trong phần đóng vai trò `F`. Ngoài ra, eta thể hiện nguyên tắc **tính tương đương hàm theo hành vi** trong ngữ nghĩa phù hợp; khi chuyển sang ngôn ngữ có hiệu ứng, so sánh danh tính hàm hoặc chiến lược đánh giá khác nhau, việc coi hai biểu thức là thay thế tự do cần được kiểm chứng theo ngữ nghĩa ngôn ngữ đó.

## 7. Từng bước biến đổi một biểu thức phức hợp

Xét biểu thức hàm bậc cao sau, sử dụng phép cộng số nguyên như phần mở rộng để dễ nhìn kết quả:

```text
TWICE = λf.λx.f (f x)
INC   = λn.n + 1

((TWICE INC) 3)
```

Biến đổi bằng beta:

```text
((λf.λx.f (f x)) (λn.n + 1)) 3

→β (λx.(λn.n + 1) ((λn.n + 1) x)) 3

→β (λn.n + 1) ((λn.n + 1) 3)

→β (λn.n + 1) (3 + 1)

→  (λn.n + 1) 4

→β 4 + 1

→  5
```

Ở mỗi lần beta, một biểu thức hàm được **áp dụng vào đối số**. Việc tính `3 + 1` hay `4 + 1` là quy tắc đánh giá số học của phần mở rộng, không phải quy tắc beta của lambda calculus thuần.

Bài toán tương tự trong TypeScript:

```ts
const twice = <A>(f: (value: A) => A) =>
  (value: A): A => f(f(value));

const increment = (n: number): number => n + 1;

twice(increment)(3); // 5
```

Hàm `twice` minh họa **hàm bậc cao**; `increment` là hàm thuần nếu xét kiểu số và quy tắc cộng của ví dụ; các lần gọi được **hợp thành** thành phép tính lớn hơn.

## 8. Hình thức biểu thức và chiến lược đánh giá là hai điều khác nhau

Một biểu thức có thể chứa nhiều vị trí có thể beta-reduce (*redex*). **Chiến lược đánh giá** quyết định vị trí nào được giảm trước và khi nào một đối số cần được tính.

Xét:

```text
K = λa.λb.a

Ω = (λx.x x) (λx.x x)

K 42 Ω = ((λa.λb.a) 42) Ω
```

`Ω` là biểu thức **không có dạng chuẩn beta**: rút gọn nó sẽ tái tạo chính cấu trúc đó và lặp mãi.

- **Call by name** (ưu tiên phép áp dụng ngoài và không buộc tính đối số chưa dùng): `K 42 Ω →β (λb.42) Ω →β 42`. Đối số `Ω` không cần đánh giá.
- **Call by value** (đánh giá đối số đến giá trị trước khi áp dụng): khi chuẩn bị áp dụng `(λb.42) Ω`, chương trình phải cố đánh giá `Ω` nên không kết thúc.
- **Call by need** cũng hoãn tính đối số đến khi cần, đồng thời thường **ghi nhớ kết quả** để không đánh giá lặp các đối số được dùng nhiều lần.

Ví dụ này cho thấy sự khác biệt về **khả năng kết thúc** dù biểu thức hàm và phép áp dụng được viết giống nhau. Trong JavaScript, đối số hàm thông thường được đánh giá trước khi thân hàm chạy; việc dùng lambda dạng arrow không tự làm phép gọi trở thành lazy.

Một cách hoãn đối số tường minh trong JavaScript là dùng **thunk**:

```ts
const returnFirst = <A, B>(firstValue: A, _second: B): A =>
  firstValue;

const returnFirstDeferred = <A, B>(
  firstValue: A,
  _second: () => B,
): A => firstValue;

const fail = (): number => { throw new Error("Không dùng tới"); };

// returnFirst(42, fail());          // Ném lỗi trước khi vào hàm.
returnFirstDeferred(42, () => fail()); // 42; fail chưa được gọi.
```

Thunk trì hoãn phép tính nhưng **không mặc định memoize**. Cơ chế tính lười của một ngôn ngữ cần được xem xét độc lập với cú pháp lambda.

### 8.1. Phân biệt rút gọn hình thức và thực thi thật

- Trong lambda calculus thuần, ta nghiên cứu phép biến đổi biểu thức theo các quy tắc hình thức.
- Trong runtime, một hàm có thể được biểu diễn bằng closure và một môi trường; chương trình không nhất thiết sao chép văn bản thân hàm khi gọi.
- **Full beta reduction** theo lý thuyết có thể giảm bên trong thân lambda. Nhiều ngôn ngữ thực tế dùng chiến lược không giảm vào thân hàm cho tới khi hàm được gọi.
- Các thuật toán đánh giá có thể khác nhau về bước thực hiện mà vẫn cho cùng kết quả trong những điều kiện thích hợp. Không nên suy từ quy tắc `→β` rằng có duy nhất một thứ tự chạy.

## 9. Tính thuần, dữ liệu bất biến và tác dụng phụ

Lambda calculus cổ điển là một mô hình **thuần**: các phép biến đổi dựa trên cấu trúc biểu thức và không tự đọc/ghi tệp, truy cập mạng hoặc thay đổi dữ liệu dùng chung. Điều này rất gần mục tiêu của tư duy lập trình hàm: chia chương trình thành những phép biến đổi có thể suy luận mà không cần theo dõi lịch sử tác dụng phụ.

Nhưng ký pháp lambda **không tự làm code thực tế trở thành thuần**:

```ts
let counter = 0;

const incrementCounter = (): number => {
  counter += 1;
  return counter;
};

incrementCounter(); // 1
incrementCounter(); // 2
```

Hàm ở trên không nhận đối số nhưng vẫn tạo kết quả phụ thuộc trạng thái bên ngoài và sửa trạng thái ấy. Để có thể suy luận như phép biến đổi giá trị, chuyển trạng thái thành **đầu vào và đầu ra tường minh**:

```ts
type Counter = Readonly<{ value: number }>;

const increment = (previous: Counter): Counter => ({
  value: previous.value + 1,
});

const initial: Counter = { value: 0 };
const afterOne = increment(initial);
const afterTwo = increment(afterOne);

initial.value;  // 0
afterOne.value; // 1
afterTwo.value; // 2
```

Hàm `increment` mô tả một phép biến đổi dữ liệu bất biến ở mức API TypeScript. `Readonly` chỉ được kiểm tra ở thời điểm biên dịch, nên để bảo vệ bất biến ở runtime khi dữ liệu có nhiều tham chiếu chia sẻ, cần thêm quy tắc quản lý sở hữu, đóng gói hoặc cấu trúc dữ liệu bất biến.

Trong ứng dụng có I/O, có thể tổ chức **lõi tính toán thuần** thành các hàm nhỏ rồi để tầng ngoài điều phối việc đọc dữ liệu, lưu kết quả và thông báo. Cách này nối nền tảng hình thức với mục tiêu thiết kế phần mềm dễ kiểm thử và dễ hợp thành.

## 10. Lambda calculus có kiểu và ý nghĩa của kiểu hàm

Lambda calculus **không định kiểu** cho phép viết `λx.x x`; biểu thức tự áp dụng là hợp lệ về mặt cú pháp. Trong **simply typed lambda calculus**, tham số được gắn kiểu và phép áp dụng phải thỏa điều kiện kiểu.

Ở mức ý tưởng:

```text
x : A ⊢ x : A

Nếu, trong ngữ cảnh có x : A, thân M có kiểu B:
λx:A.M : A → B

Nếu f : A → B và a : A:
f a : B
```

Trong TypeScript:

```ts
const id = <T>(value: T): T => value;

const lengthOf = (text: string): number => text.length;

id("abc");           // "abc"
lengthOf("abc");     // 3
// lengthOf(123);     // Lỗi kiểm tra kiểu.
```

Kiểu hàm `A → B` có nghĩa là “nhận giá trị kiểu `A`, trả giá trị kiểu `B`”; loại hàm bậc cao có thể có kiểu `(A → B) → C` hoặc `(A → A) → A → A`. Trong simply typed lambda calculus thuần với các kiểu đơn giản hữu hạn, biểu thức tự áp dụng `x x` không định kiểu được theo quy tắc kiểu hàm thông thường; do đó biểu thức gây lặp `Ω` ở mục trước không thuộc tập chương trình hợp lệ của hệ này.

Mỗi hệ kiểu có phạm vi riêng: ngôn ngữ thực tế có thể thêm generic, union, kiểu đệ quy và cơ chế khác. TypeScript là một ngôn ngữ và hệ kiểu phong phú hơn ví dụ hình thức nêu ở đây.

## 11. Dùng các combinator để hình dung hàm như giá trị

Một **combinator** là biểu thức lambda **đóng** (không chứa biến tự do). Một số combinator kinh điển:

| Tên | Định nghĩa | Hành vi |
| --- | --- | --- |
| **I** | `λx.x` | Identity: trả nguyên đối số |
| **K** | `λx.λy.x` | Bỏ qua đối số thứ hai |
| **B** | `λf.λg.λx.f (g x)` | Hợp thành hai hàm |
| **S** | `λf.λg.λx.(f x) (g x)` | Áp dụng hai phép biến đổi vào cùng đầu vào rồi kết hợp bằng `f x` |

Ví dụ với `B`:

```text
B f g a
→β f (g a)
```

Khi học các khái niệm Functor và Monad ở các bài sau, việc quen với **hàm bậc cao**, **áp dụng** và **hợp thành** sẽ giúp đọc được các phép biến đổi kiểu `map` và `flatMap`. Tuy nhiên, một biểu thức lambda bất kỳ chưa đủ để tạo ra Functor hay Monad: những cấu trúc đó còn đòi hỏi kiểu/hình thức thích hợp và các **quy luật hợp thành** phải được đáp ứng.

## 12. Những lỗi suy luận thường gặp

1. **Đọc sai phép áp dụng:** `f a b` là `(f a) b`; thứ tự kết hợp này khác `f (a b)`.
2. **Cho rằng `λx.x y` đồng nghĩa `(λx.x) y`:** biểu thức đầu là một hàm, biểu thức sau là phép áp dụng.
3. **Nhầm biến tự do với biến bị ràng buộc:** tên trong `(λx.x) x` ở bên phải là biến tự do.
4. **Đổi tên biến tùy tiện:** `λx.y` không thể đổi thành `λy.y` bằng alpha, vì điều đó thay đổi ràng buộc.
5. **Thay thế theo văn bản thô:** `(λx.λy.x) y` phải rút thành dạng tương đương alpha với `λz.y`, không phải `λy.y`.
6. **Cho rằng mọi biểu thức đều kết thúc:** `Ω` là ví dụ phản chứng trong lambda calculus không định kiểu.
7. **Cho rằng dấu `=>` có nghĩa hàm thuần hoặc lazy:** hàm JavaScript vẫn có thể gây tác dụng phụ và đối số hàm thông thường vẫn được đánh giá sớm.
8. **Cho rằng đóng trong lambda calculus cũng đồng nghĩa đóng trong mọi ngữ cảnh runtime:** lambda calculus dùng biến tự do như khái niệm hình thức; closure runtime có thể mang theo môi trường và dữ liệu phụ thuộc hệ thống.

## 13. Bài tập thực hành

**Bài 1 — Phân tích cú pháp.** Thêm đầy đủ dấu ngoặc cho `f x y` và `λx.f x y`. Giải thích tại sao hai biểu thức có kiểu cấu trúc bên ngoài khác nhau.

**Bài 2 — Phạm vi.** Tìm tập biến tự do của từng biểu thức:

```text
a) λx.x z
b) λx.λy.x (y z)
c) (λx.x) x
d) λx.(λx.x) y
```

**Bài 3 — Tránh capture.** Rút gọn `(λx.λy.x y) y`. Đổi tên biến bị ràng buộc trước khi thay và chỉ ra biến nào còn tự do.

**Bài 4 — Beta reduction.** Rút gọn:

```text
((λf.λx.f (f x)) (λn.n * 2)) 3
```

Giả sử phép nhân là phép toán số học nguyên thủy của ngôn ngữ mở rộng.

**Bài 5 — Currying và closure.** Viết hàm TypeScript nhận trước một tỉ lệ phần trăm rồi trả về hàm áp dụng tỉ lệ đó cho một số; giải thích đối số nào được closure giữ lại.

**Bài 6 — Chiến lược đánh giá.** Với `K 42 Ω`, giải thích vì sao đánh giá theo tên có thể trả `42` nhưng đánh giá theo giá trị không kết thúc. Kết luận này có áp dụng cho một hàm JavaScript thông thường nhận `Ω` như đối số không?

### Đáp án định hướng

- **Bài 1:** `f x y = ((f x) y)`; `λx.f x y = λx.((f x) y)`. Biểu thức thứ nhất là application, biểu thức thứ hai là abstraction.
- **Bài 2:** a) `{z}`; b) `{z}`; c) `{x}`; d) `{y}`.
- **Bài 3:** Đổi `λy.x y` thành `λz.x z` trước: `(λx.λz.x z) y →β λz.y z`. Biến `y` vẫn tự do.
- **Bài 4:** Hàm nhân đôi được áp dụng hai lần: `3 → 6 → 12`, kết quả `12`.
- **Bài 5:** Ví dụ: `const scale = (rate: number) => (amount: number) => amount * rate / 100;`. Closure trả về giữ `rate`.
- **Bài 6:** Theo tên có thể bỏ đối số không dùng, theo giá trị buộc đánh giá đối số; JavaScript thông thường đánh giá biểu thức đối số trước khi vào thân hàm.

## Kết luận

**Biến** cho phép tham chiếu đến tham số hoặc giá trị trong ngữ cảnh; **biểu thức lambda** tạo ra hàm bằng cách ràng buộc biến; **phép áp dụng** dùng hàm với một đối số và được mô tả hình thức bằng beta reduction. Biến tự do, phạm vi và phép đổi tên alpha giúp phép thay thế giữ nguyên ý nghĩa. Từ ba cấu trúc này, ta có thể xây hàm bậc cao, currying và hợp thành; khi chuyển sang ngôn ngữ thực tế, cần xét thêm kiểu, chiến lược đánh giá, bất biến và tác dụng phụ để thiết kế phần mềm dễ suy luận.
