# Eta-conversion và các điều kiện áp dụng

## 1. Eta-conversion giải quyết câu hỏi nào?

Trong **Functional Programming (lập trình hàm)**, ta thường gặp hai cách diễn tả một phép biến đổi:

```ts
const double = (n: number): number => n * 2;

// Định nghĩa thêm một hàm chỉ chuyển tiếp đối số.
const doubleViaWrapper = (n: number): number => double(n);
```

Ở góc nhìn **đầu vào → đầu ra**, hai hàm đều tính cùng giá trị cho một đối số kiểu `number`. Trong lambda calculus, ý tưởng loại bỏ một tham số chỉ được chuyển tiếp như vậy được gọi là **eta-reduction** (rút gọn η). Phép biến đổi ngược lại, thêm một tham số và chuyển tiếp nó, gọi là **eta-expansion** (mở rộng η). Cả hai cùng thuộc **eta-conversion**.

Nhưng hai định nghĩa TypeScript ở trên có phải **hoàn toàn tương đương trong mọi chương trình** không? Câu trả lời là **không**: `Object.is(double, doubleViaWrapper)` trả về `false` vì chúng là hai đối tượng hàm khác nhau. Các khác biệt khác có thể xuất hiện liên quan đến `this`, số lượng đối số, thời điểm tính một biểu thức, tác dụng phụ và tính kết thúc.

Vì thế, bài học này phân biệt rõ:

1. **Quy tắc η hình thức** trong lambda calculus, cùng điều kiện về biến tự do và kiểu.
2. **Sự tương đương theo giá trị trả về khi áp dụng hàm**.
3. **Sự tương đương quan sát được trong ngôn ngữ thực tế**, vốn còn chịu ảnh hưởng của chiến lược đánh giá, tác dụng phụ và đặc tính của đối tượng hàm.

Đây là một phần của nền tảng hình thức trong mô hình lập trình hàm: sau khi nắm pure function, bất biến dữ liệu, hợp thành và lazy evaluation, ta dùng các phép biến đổi β/η để suy luận về cấu trúc chương trình và nhận biết khi nào một phép rút gọn là an toàn.

## 2. Quy tắc η trong lambda calculus

### 2.1. Dạng của phép rút gọn và mở rộng

Trong lambda calculus, dạng η cơ bản là:

```text
η-reduction:
    λx. (M x)  →η  M

η-expansion:
    M  →η  λx. (M x)

Điều kiện bắt buộc:
    x ∉ FV(M)
```

Ký hiệu:

- `λx. E` là một hàm nhận tham số `x` rồi tính biểu thức `E`.
- `M x` nghĩa là áp dụng `M` cho đối số `x`.
- `FV(M)` (*free variables*) là tập các biến **tự do** trong `M`.
- `x ∉ FV(M)` nghĩa là `x` không xuất hiện tự do trong `M`.

Dạng `λx. M x` chỉ được rút thành `M` khi `x` thực sự là tham số **được chuyển nguyên vẹn vào vị trí đối số**, còn `M` không phụ thuộc vào `x` như một biến tự do.

Ví dụ hợp lệ:

```text
λx. f x            →η  f
λn. square n       →η  square
λmessage. send message →η send
```

Các ví dụ trên giả định `f`, `square` và `send` đều là hàm phù hợp về kiểu, `x`/`n`/`message` không tự do trong biểu thức đứng ở vị trí hàm, và ta đang suy luận trong hệ ngữ nghĩa cho phép quy tắc η.

Ví dụ **không phải** dạng η:

```text
λx. f (x + 1)      // Biến đổi đối số trước khi chuyển tiếp.
λx. f x x          // Dùng x hai lần, không chỉ là "M x".
λx. x              // Không có ứng dụng M x để rút gọn.
λx. g (f x)        // Hợp thành; không thể xóa x để được g hoặc f.
```

Có thể biểu diễn `λx. g (f x)` dưới dạng `g ∘ f` trong một hệ có toán tử hợp thành thích hợp, nhưng đó là **biểu diễn hợp thành**, không phải một bước η trực tiếp thành `g` hoặc `f`.

### 2.2. Mở rộng η không phải lúc nào cũng là thêm một callback tùy ý

Nếu `M` là một hàm kiểu `A → B`, ta có thể viết:

```text
M : A → B
x : A

M             : A → B
λx:A. (M x)   : A → B
```

Giả sử `M` là giá trị hàm thuần, được cố định và mô hình chỉ quan sát kết quả khi áp dụng hàm; khi đó hai biểu thức cho cùng kết quả đối với từng đầu vào kiểu `A`. Việc thêm một lớp hàm bao là **η-expansion**.

Trong TypeScript, ví dụ gần với quy tắc này là:

```ts
type Formatter = (value: number) => string;

const format: Formatter = (value) => String(value);

const etaExpanded: Formatter = (value) => format(value);

// Cùng giá trị với đối số hợp lệ:
format(123);       // "123"
etaExpanded(123);  // "123"
```

Đây là một **minh họa về kết quả khi gọi**, chưa phải tuyên bố rằng hai đối tượng hàm giống nhau dưới mọi phép quan sát của JavaScript.

## 3. Vì sao biến tự do là điều kiện bắt buộc?

### 3.1. Phân biệt biến bị ràng buộc và biến tự do

Một biến được gọi là **bị ràng buộc** (*bound*) nếu nó nằm trong phạm vi của một `λ` định nghĩa biến đó. Biến xuất hiện mà không bị `λ` nào trong biểu thức ràng buộc là **biến tự do** (*free*).

```text
Biểu thức                  FV(biểu thức)

x                          {x}
λx. x                      {}
λx. f x                    {f}
λx. (f x) y                {f, y}
λy. x + y                  {x}
```

Định nghĩa quy nạp đơn giản:

```text
FV(x)       = {x}
FV(M N)     = FV(M) ∪ FV(N)
FV(λx. M)   = FV(M) \ {x}
```

Trong ví dụ `λx. f x`, `x` bị ràng buộc ở bên ngoài và `f` là biến tự do. Vì `x ∉ FV(f)`, có thể rút thành `f` trong hệ cho phép η.

### 3.2. Điều gì xảy ra nếu bỏ qua điều kiện?

Xét biểu thức **chưa đóng** sau, trong đó `x` là biến tự do:

```text
M = λy. x + y

// x là một giá trị từ môi trường bên ngoài.
// Ứng dụng M cho 3, khi x = 10, cho 13.
```

Nếu mở rộng η bằng chính tên `x`, ta sẽ viết:

```text
λx. ((λy. x + y) x)
```

Điều này **sai** vì `λx` mới đã **bắt** (*capture*) biến `x` vốn tự do trong `M`. Thay vì tham chiếu tới `x` từ môi trường bên ngoài, `x` trong hàm con giờ tham chiếu đến tham số mới. Biểu thức mới, khi áp dụng đối số `3`, trả `6` chứ không phải `13`.

Cách mở rộng hợp lệ là chọn tên biến **mới**, chẳng hạn `z`:

```text
M = λy. x + y

λz. ((λy. x + y) z)
              ↑    ↑
             x tự do trong M
                   z là tham số mới

Với x = 10 và z = 3, kết quả vẫn là 13.
```

Khi đổi tên biến bị ràng buộc để tránh va chạm, ta dùng **alpha-conversion** (đổi tên α):

```text
λx. x     ≡α     λz. z
```

Đổi tên α không thay đổi ý nghĩa biểu thức nếu tránh bắt biến tự do. Quy trình an toàn là **chọn biến mới không xuất hiện tự do trong M**, hoặc đổi tên các ràng buộc cần thiết trước khi thực hiện η-conversion.

**Kết luận tại bước này:** Điều kiện `x ∉ FV(M)` là điều kiện về **phạm vi và tính đúng đắn của phép thế**, không phải một mẹo tối ưu hóa tùy chọn.

## 4. Điều kiện kiểu trong lambda calculus có kiểu

Trong **simply typed lambda calculus**, mỗi hàm và đối số phải có kiểu tương thích. Quy tắc η có thể trình bày như sau:

```text
Giả thiết:
    Γ ⊢ M : A → B
    x : A
    x ∉ FV(M)

Khi đó:
    Γ ⊢ λx:A. (M x) : A → B

Với nguyên lý η cho hàm:
    λx:A. (M x) ≡η M
```

Ở đây `Γ` là môi trường kiểu của các biến tự do. Điều kiện kiểu bảo đảm ta không “rút” một biểu thức không phải hàm, hoặc đưa đối số thuộc kiểu không phù hợp vào `M`.

Ví dụ:

```text
f : Int → Bool

λx:Int. f x    ≡η    f

k : Int
λx:Int. k x    // Không hợp kiểu: k không phải hàm.
```

Nếu `M` là hàm nhận nhiều tham số theo mô hình **curried**, có thể mở rộng nhiều lớp:

```text
f : A → B → C

f
≡η λx:A. f x
≡η λx:A. λy:B. f x y
```

Các biến mới phải được chọn không gây bắt biến và các kiểu phải khớp. Với hàm hai đối số **không curried** như `(a, b) => ...` trong JavaScript, không thể máy móc đồng nhất với `A → B → C`: cách nhận tham số và kết quả trung gian là khác nhau.

### 4.1. η cho kiểu dữ liệu khác hàm

Trong các hệ ngôn ngữ giàu kiểu, có các **nguyên lý tương tự η** cho một số cấu trúc khác. Ví dụ đối với tích `A × B` trong một số hệ hình thức:

```text
p : A × B
(π₁(p), π₂(p)) ≡η p
```

Ý tưởng là một cặp được nhận diện qua hai thành phần của nó. Tuy nhiên, **bài này tập trung vào η cho hàm**; nguyên lý η dành cho cặp, bản ghi hoặc loại dữ liệu khác phụ thuộc vào hệ kiểu và dạng tương đương được định nghĩa. Không nên tự suy ra quy luật cho mọi kiểu dữ liệu từ quy tắc hàm.

## 5. Phân biệt eta-conversion và beta-reduction

**Beta-reduction** (rút gọn β) là phép **áp dụng hàm**: thay tham số bằng đối số, với phép thế tránh bắt biến. **Eta-reduction** là phép bỏ một lớp bao chuyển tiếp tham số.

```text
β-reduction:
    (λx. M) N    →β    M[x := N]

η-reduction:
    λx. (M x)    →η    M
    với x ∉ FV(M)
```

Ví dụ với `f` là hàm thích hợp:

```text
(λx. f x) 5
      |
      +--- β ---> f 5

λx. f x
      |
      +--- η ---> f
```

Hai phép biến đổi giải quyết câu hỏi khác nhau:

| Khái niệm | Đối tượng được rút gọn | Điều kiện đáng chú ý |
| --- | --- | --- |
| α | Tên của biến bị ràng buộc | Đổi tên không được bắt biến tự do |
| β | Phép áp dụng `(λx.M) N` | Thay thế tránh bắt biến; chú ý chiến lược đánh giá khi triển khai |
| η | Hàm bao `λx. M x` | `x` không tự do trong `M`; yêu cầu tương đương phù hợp |
| Hợp thành | Ghép hai hoặc nhiều phép biến đổi | Kiểu đầu ra/đầu vào phải khớp |

Đối với lambda calculus thuần, các quy tắc α, β và η tạo một ngôn ngữ suy luận về biểu thức. Nhưng **đẳng thức trong một lý thuyết hình thức** và **phép tối ưu bảo toàn hành vi của một chương trình cụ thể** không mặc nhiên giống nhau. Từ đây ta phải hỏi chương trình được đánh giá ra sao và có thể quan sát điều gì.

## 6. Tương đương theo đầu ra và tương đương theo ngữ cảnh

Có ít nhất hai mức “giống nhau” đáng phân biệt:

**Tương đương ngoại diên** (*extensional equivalence*): hai hàm cho cùng kết quả khi áp dụng cho mọi đầu vào tương ứng của miền đang xét.

```text
f ≈ext g  nếu  với mọi x, f x và g x có cùng kết quả phù hợp.
```

**Tương đương theo ngữ cảnh** (*contextual equivalence*): không một ngữ cảnh chương trình hợp lệ nào có thể phân biệt hai biểu thức qua những quan sát mà ngôn ngữ cho phép, chẳng hạn giá trị, việc kết thúc, ngoại lệ, I/O hoặc danh tính tham chiếu.

Trong một hệ hàm **thuần, toàn phần** (*total*) với phép quan sát chỉ dựa trên kết quả ứng dụng, quy tắc η phản ánh ý tưởng rằng hàm được xác định bởi hành vi trên từng đầu vào. Điều kiện *toàn phần* nghĩa là các phép tính liên quan luôn cho kết quả theo hợp đồng, thay vì có thể không kết thúc hoặc vấp lỗi.

Trong một ngôn ngữ thực tế, ta cần xét thêm:

- **Partiality:** biểu thức có thể không kết thúc, ném lỗi hoặc chỉ xác định trên một số đầu vào.
- **Effects:** biểu thức có thể ghi log, đọc thời gian, sửa trạng thái, thực hiện I/O.
- **Evaluation strategy:** việc dựng hàm bao có thể hoãn việc tính biểu thức ở vị trí hàm.
- **Intensional observations:** chương trình có thể so sánh tham chiếu hàm, đọc `name`, `length` hoặc quan sát các đặc điểm khác.
- **Calling convention:** `this`, số lượng tham số thực nhận, đối số mặc định, rest parameters, overload, `new`, async/generator.

Vì vậy, **η không phải phép biến đổi văn bản áp dụng vô điều kiện cho mọi đoạn code chứa một wrapper**.

## 7. Điều kiện về chiến lược đánh giá: strict và lazy có thể khác nhau

### 7.1. Call by value có thể đánh giá biểu thức hàm sớm hơn

Trong một ngôn ngữ đánh giá chặt như JavaScript, xét `M` là **biểu thức sinh ra một hàm**, không phải biến đã được gắn với một hàm ổn định:

```ts
function makeFunction(): (n: number) => number {
  console.log("creating");
  return (n) => n * 2;
}

// Phép tính makeFunction() xảy ra ngay:
const direct = makeFunction();

// Phép tính makeFunction() được hoãn đến khi gọi wrapper:
const etaExpanded = (n: number) => makeFunction()(n);
```

Nếu chỉ quan sát kết quả gọi `direct(3)` và `etaExpanded(3)` trong bối cảnh không có tác dụng phụ, cả hai đều có thể trả `6`. Nhưng các ví dụ này khác nhau về **thời điểm** log và **số lần** gọi `makeFunction` nếu wrapper được gọi nhiều lần. Nếu `makeFunction` ném lỗi hoặc không kết thúc, một chương trình chưa bao giờ gọi wrapper có thể chạy tiếp; biểu thức dùng trực tiếp có thể không đi tiếp được.

Sự khác nhau vẫn quan trọng ngay cả khi bỏ log:

```text
M = biểu thức tốn thời gian vô hạn trước khi trả về một hàm

Call by value:
    M                      // Không kết thúc.

Eta-expanded:
    λx. M x                 // Giá trị hàm có thể được tạo ngay.
                            // Chỉ không kết thúc khi cần gọi nó.
```

Với **call by value** và khả năng không kết thúc, việc η-expansion một biểu thức tùy ý có thể thay đổi hành vi. Một điều kiện đủ thường dùng khi suy luận cục bộ là `M` **đã là một giá trị hàm** và ta chỉ quan sát kết quả gọi với các đầu vào hợp lệ, không xét danh tính hay thông tin phản chiếu của hàm. Đây là điều kiện ngữ nghĩa bổ sung, ngoài `x ∉ FV(M)`.

### 7.2. Call by name và call by need cũng đòi hỏi xem ngữ cảnh

Với **call by name**, biểu thức có thể bị đánh giá lại khi được sử dụng. Với **call by need**, biểu thức có thể được hoãn và ghi nhớ sau lần ép đánh giá đầu. Cả hai thay đổi **khi nào** biểu thức được yêu cầu, nhưng không có nghĩa η-conversion tự động an toàn trong mọi ngôn ngữ lazy.

Trong Haskell, ví dụ kinh điển là `seq`, phép toán có thể quan sát xem đối số đầu có được đánh giá đến **weak head normal form (WHNF)** hay chưa:

```haskell
f :: Int -> Int
f = undefined

g :: Int -> Int
g x = f x

a = seq f "ready"   -- Không cho ra "ready": f là bottom.
b = seq g "ready"   -- Cho ra "ready": g là một lambda, đã ở WHNF.
```

Nếu chỉ áp dụng hàm vào một số nguyên, cả `f 3` và `g 3` đều không có kết quả xác định. Tuy nhiên, `seq` phân biệt chính bản thân giá trị hàm `f` và hàm bao `g`. Do đó, η có thể đổi hành vi quan sát được ngay trong một ngôn ngữ **thuần có lazy evaluation** khi ngôn ngữ cung cấp phép quan sát về độ xác định như `seq`.

Hãy phân biệt hai mệnh đề:

1. **Định luật η** thuộc một lý thuyết đẳng thức xác định trước, với khái niệm tương đương cụ thể.
2. **Một phép rewrite bảo toàn ngữ nghĩa chương trình** phải tôn trọng tất cả cách quan sát mà ngôn ngữ và bối cảnh thực thi cho phép.

Không suy từ “Haskell thuần” hoặc “JavaScript có thunk” rằng mọi eta-reduction đều bảo toàn hành vi dưới mọi ngữ cảnh.

## 8. Tác dụng phụ, dữ liệu biến đổi và thời điểm đọc giá trị

Ngay cả khi `M` đã là một biến hàm, trong ngôn ngữ có **ràng buộc có thể thay đổi**, việc đọc biến vào lúc tạo wrapper và vào lúc wrapper chạy có thể khác nhau:

```ts
let transform = (n: number) => n + 1;

const snapshot = transform;
const etaWrapper = (n: number) => transform(n);

transform = (n: number) => n + 100;

snapshot(1);   // 2: dùng hàm đã được giữ lại trước khi gán lại.
etaWrapper(1); // 101: đọc biến transform ở thời điểm gọi.
```

Hai đoạn này biểu diễn hai hợp đồng khác nhau:

- `snapshot` giữ tham chiếu đến một giá trị hàm cụ thể.
- `etaWrapper` giữ một closure có thể đọc ràng buộc `transform` mới nhất.

Trong lambda calculus thuần, biến tự do không phải là một ô có thể tùy ý gán lại trong lúc thực thi. Bởi vậy, nếu áp dụng luật η từ hệ thuần sang mã có trạng thái mutable, ta phải phân tích **biến được đọc vào lúc nào**, chứ không chỉ nhìn xem cú pháp có dạng `(x) => f(x)` hay không.

Tương tự, nếu `M` thực hiện I/O hoặc đọc thời gian khi được đánh giá, eta-expansion có thể hoãn hoặc lặp lại tác dụng phụ. Nếu `M` tự nó thuần và không thay đổi, nhưng **hàm do `M` trả về** có tác dụng phụ khi gọi, cả hai biểu thức có thể thực hiện cùng hiệu ứng **trong phạm vi ứng dụng với một đối số**; vẫn phải kiểm tra danh tính, thứ tự, số lần gọi và phạm vi đánh giá. Tính thuần của hàm không thể kết luận chỉ bằng hình thức eta.

## 9. Những điểm khiến wrapper và hàm gốc khác nhau trong JavaScript/TypeScript

### 9.1. Danh tính hàm và đăng ký callback

```ts
const handle = (value: number): void => {
  console.log(value);
};

const wrapper = (value: number): void => handle(value);

Object.is(handle, wrapper); // false

const listeners = new Set<(value: number) => void>();
listeners.add(handle);

listeners.delete(wrapper); // false, không xóa được handle.
listeners.delete(handle);  // true
```

Nếu dùng wrapper trong API yêu cầu **cùng một callback** để hủy đăng ký, việc thêm/bỏ wrapper sẽ thay đổi hành vi. Ngoài tham chiếu, một số chương trình còn quan sát thuộc tính của hàm, stack trace hoặc cơ chế phản chiếu.

**Điều kiện thực hành:** Nếu API dùng identity của callback để đăng ký/hủy đăng ký, giữ cùng tham chiếu hàm; không tùy tiện áp dụng η-expansion để “viết cho rõ” rồi thay đổi tham chiếu truyền đi.

### 9.2. `this` và phương thức của đối tượng

Một phương thức JavaScript thường nhận `this` từ **cách gọi**. Việc thêm wrapper có thể làm thay đổi receiver:

```ts
const printer = {
  prefix: "ORDER",
  format(id: string): string {
    return this.prefix + "-" + id;
  },
};

const direct = printer.format;
const wrapped = (id: string) => printer.format(id);

wrapped("7"); // "ORDER-7"

// Trong strict mode, gọi direct("7") khiến this là undefined,
// nên truy cập this.prefix có thể ném TypeError.
```

`wrapped` gọi `printer.format` dưới dạng lời gọi phương thức; `direct` là hàm được tách ra khỏi receiver. Ngược lại, một wrapper khác như `(id) => direct(id)` vẫn không phục hồi `this`. Vì thế, quy tắc η hình thức về một hàm một đối số **không tự bao quát cơ chế receiver** của JavaScript.

Khi cần đóng băng receiver, có thể dùng `printer.format.bind(printer)`, nhưng `bind` cũng tạo một đối tượng hàm mới với đặc tính riêng.

### 9.3. Callback có thể nhận nhiều đối số hơn ta nghĩ

Trong toán học, `λx. f x` mô tả **một** đối số. Nhưng một callback JavaScript có thể nhận thêm vị trí, mảng nguồn hoặc các đối số bổ sung khác:

```ts
const inputs = ["10", "10", "10"];

inputs.map(parseInt);             // [10, NaN, 2]
inputs.map((text) => parseInt(text)); // [10, 10, 10]
```

`Array.prototype.map` truyền `(element, index, array)`. `parseInt` nhận tham số thứ hai là `radix`, nên `index` bị hiểu nhầm là cơ số: `0` thường dùng mặc định, `1` không hợp lệ, `2` đọc "10" thành `2`. Wrapper một tham số chỉ chuyển tiếp `text`, nên kết quả khác.

Đây là ví dụ quan trọng: **gọi một hàm bằng một đối số** và **đưa hàm ấy vào mọi ngữ cảnh có thể gọi với nhiều đối số** không phải cùng một điều kiện quan sát.

Một ví dụ nữa là số đối số thực nhận:

```ts
function countArgs(...args: unknown[]): number {
  return args.length;
}

const wrapper = (x?: unknown) => countArgs(x);

countArgs(); // 0
wrapper();   // 1: x là undefined nhưng vẫn được truyền.
```

Trong bối cảnh cho phép gọi không có đối số hoặc nhiều đối số, wrapper unary không nhất thiết tương đương hàm gốc.

### 9.4. Constructor, async, generator, overload và generic

Khi xét eta-conversion trong hệ sinh thái TypeScript/JavaScript, cần kiểm tra thêm:

- **Constructor / `new`:** Một hàm thường hoặc class có thể được dùng với `new`; arrow wrapper không thể dùng làm constructor theo cách tương tự.
- **`async`:** `async (x) => f(x)` luôn liên quan tới Promise; nó có thể thay đổi danh tính Promise, thời điểm xử lý lỗi và stack trace so với việc trả trực tiếp `f(x)`.
- **Generator:** Thay một generator function bằng wrapper bình thường có thể làm thay đổi thời điểm thân generator bắt đầu chạy, kiểu giá trị trả về và tính chất iterator.
- **Overload:** Một hàm overload có thể có nhiều chữ ký gọi; wrapper chỉ ghi một chữ ký có thể làm mất khả năng kiểm tra kiểu khi sử dụng.
- **Generic:** Một hàm đa hình có thể giữ quan hệ kiểu giữa đầu vào và đầu ra; wrapper dùng `unknown` hoặc ép kiểu quá rộng có thể làm mất quan hệ ấy.
- **Mặc định / rest parameters:** Thêm/bớt lớp hàm có thể thay đổi thông tin về sự có mặt của đối số; không nên giả định kiểu `(x: A) => B` nói hết mọi quy tắc gọi runtime.

Ví dụ giữ đa hình khi viết wrapper:

```ts
function identity<T>(value: T): T {
  return value;
}

// Đầu vào và đầu ra giữ cùng kiểu T:
const genericWrapper = <T>(value: T): T => identity(value);

const result = genericWrapper({ id: 1 });
// TypeScript suy ra { id: number }.

const widenedWrapper = (value: unknown): unknown => identity(value);
// Kiểu đầu ra đã bị mở rộng thành unknown.
```

Hai wrapper vẫn có thể trả cùng **giá trị runtime** trong các phép gọi thích hợp, nhưng **API kiểu** của chúng không tương đương. Trong một dự án TypeScript, bảo toàn hợp đồng kiểu cũng là một điều kiện khi refactor.

## 10. Khi nào eta-reduction thực sự hữu ích?

Sau khi xác nhận các điều kiện, η-reduction giúp bỏ lớp chuyển tiếp thừa và làm rõ ý định:

```ts
type Item = Readonly<{ priceVnd: number }>;

const getPrice = (item: Item): number => item.priceVnd;

const items: ReadonlyArray<Item> = [
  { priceVnd: 10_000 },
  { priceVnd: 20_000 },
];

// Phiên bản có wrapper:
const pricesA = items.map((item) => getPrice(item));

// Phiên bản dùng trực tiếp:
const pricesB = items.map(getPrice);

// Cả hai cho [10000, 20000] với getPrice đã định nghĩa.
```

Tại sao ví dụ này có thể refactor hợp lý?

1. `getPrice` là hàm thuần, ổn định và nhận đúng một tham số cần dùng.
2. `map` có truyền thêm `index` và `array`, nhưng `getPrice` không sử dụng chúng.
3. Không ai dựa vào danh tính của wrapper đã tạo ra.
4. Không có yêu cầu về receiver `this`, constructor hay thứ tự hiệu ứng ở điểm này.
5. Việc bỏ wrapper vẫn giữ hợp đồng kiểu đầu vào/đầu ra.

Ngược lại, nếu thay `getPrice` bằng `parseInt`, điều kiện thứ hai có thể không còn đúng.

### 10.1. Eta-expansion cũng có công dụng

Thêm lớp bao `(x) => f(x)` là lựa chọn tốt khi cần:

- **Giới hạn đối số** được chuyển tiếp cho một API như `map`.
- **Cố định cách gọi receiver** của một phương thức đối tượng.
- **Truyền thêm ngữ cảnh** theo ý định, ví dụ `(x) => f(x, options)`; lúc này biểu thức không còn là η-expansion thuần túy của `f`.
- **Đặt ranh giới** để điều chỉnh thời điểm gọi, đo lường hoặc bắt lỗi; nếu wrapper thêm xử lý, đây là sự thay đổi hành vi có chủ đích.
- **Phù hợp hợp đồng kiểu callback** trong thư viện hoặc ứng dụng.

Vì vậy “dạng không tham số” (*point-free*) không nhất thiết dễ đọc hơn. Hàm bậc cao, hợp thành và η-conversion nên phục vụ khả năng suy luận và bảo trì, không phải giảm số ký tự.

## 11. Quy trình kiểm tra một phép eta-conversion

Trước khi tự động hoặc thủ công đổi `(x) => f(x)` thành `f`, hãy đi qua các câu hỏi sau:

| Kiểm tra | Câu hỏi cần trả lời | Nếu không đạt |
| --- | --- | --- |
| **Dạng cú pháp** | Tham số có được chuyển nguyên vẹn, đúng một lần, làm đối số của `M`? | Đây có thể là biến đổi khác, không phải η cơ bản |
| **Biến tự do** | `x ∉ FV(M)`? Tên biến mới có tránh bắt biến? | Phép η hình thức không hợp lệ |
| **Kiểu** | `M : A → B` và biểu thức bao có cùng kiểu thích hợp? | Không thể bảo đảm hợp đồng kiểu |
| **Đánh giá** | `M` đã là giá trị ổn định hay được tính ở thời điểm khác? | Có thể thay đổi kết thúc, lỗi và chi phí |
| **Tác dụng phụ** | Có log, I/O, random, đọc/gán trạng thái, thời gian? | Phải kiểm tra số lần/thời điểm/thứ tự hiệu ứng |
| **Quan sát hàm** | Có nơi dùng identity, `new`, `name`, `length`, stack trace? | Wrapper có thể quan sát được là khác |
| **Quy tắc gọi** | Có `this`, overload, generic, tham số phụ, rest/default? | Trực tiếp và wrapper có thể không thay thế được |
| **Bằng chứng** | Có ví dụ kiểm thử giá trị, trường hợp biên và hành vi API liên quan? | Chưa đủ cơ sở để refactor |

Hãy chọn **mức tương đương** cần bảo toàn trước khi quyết định. Nếu bài toán chỉ yêu cầu hàm thuần một đối số trả cùng kết quả, một kiểm tra ngắn có thể đủ. Nếu hàm là callback trong hệ thống sự kiện, là method có `this`, hoặc là công việc bất đồng bộ có I/O, cần xét các đặc điểm runtime cụ thể.

### 11.1. Một ví dụ refactor có kiểm soát

Giả sử ứng dụng phân tích giỏ hàng cần lấy các `sku` từ dữ liệu bất biến:

```ts
type Product = Readonly<{
  sku: string;
  quantity: number;
}>;

const selectSku = (p: Product): string => p.sku;

function skus(products: ReadonlyArray<Product>): string[] {
  return products.map(selectSku);
}
```

Có thể giải thích phép rút từ `(p) => selectSku(p)` sang `selectSku` vì:

- Tham số chỉ được chuyển tiếp.
- `p` không tự do trong `selectSku`.
- Hai biểu thức đều có kiểu `Product → string`.
- `selectSku` là giá trị hàm không đổi và không phụ thuộc trạng thái bên ngoài.
- Hàm bỏ qua các đối số phụ mà `map` có thể truyền.
- Kết quả mảng giữ nguyên và không có cơ chế nhận diện wrapper cần bảo toàn.

Đây là trường hợp η-reduction hữu ích ở cấp thiết kế: tạo pipeline ngắn gọn mà **không làm mờ các điều kiện ngữ nghĩa**.

## 12. Bài tập phân tích đúng/sai và lý do

### Bài 1 — Nhận diện quy tắc hình thức

Cho các biểu thức lambda, quyết định biểu thức nào rút η được:

```text
a) λx. f x
b) λx. f (g x)
c) λx. (λy. x y) x
d) λz. h z
e) λx. (k x) + 1
```

Đáp án gợi ý:

- **a:** Được, nếu `x ∉ FV(f)` và kiểu phù hợp.
- **b:** Không trực tiếp thành `f` hoặc `g`; cần phân tích hợp thành.
- **c:** Không được rút theo dạng `λx. M x` với `M = λy. x y`, vì `x` là biến tự do của `M`.
- **d:** Được, nếu `z ∉ FV(h)` và `h` có kiểu hàm thích hợp.
- **e:** Không, vì toàn bộ thân là phép cộng; `x` không đơn thuần là đối số ngoài cùng của một ứng dụng `M x`.

### Bài 2 — Chọn biến mới để tránh capture

Cho `M = λy. x + y` với `x` là biến tự do. Viết một η-expansion đúng của `M` và một phiên bản sai do bắt biến.

Đáp án:

```text
Đúng:  λz. ((λy. x + y) z)
Sai:   λx. ((λy. x + y) x)
```

Giải thích tại sao với giá trị ngoài `x = 10` và đối số `3`, biểu thức đúng cho `13` còn biểu thức sai cho `6`.

### Bài 3 — Phân biệt β và η

```text
(λx. increment x) 5
```

Có thể:

- Rút **β** cả phép áp dụng để nhận `increment 5`.
- Rút **η** hàm bên trong, dưới điều kiện `x ∉ FV(increment)`, để nhận cùng biểu thức `increment 5`.

Hãy chỉ ra phần nào của biểu thức được biến đổi trong từng cách.

### Bài 4 — Ngữ cảnh runtime khiến kết quả khác

Dự đoán kết quả và giải thích:

```ts
let f = (n: number) => n + 1;

const a = f;
const b = (n: number) => f(n);

f = (n: number) => n * 10;

console.log(a(2));         // ?
console.log(b(2));         // ?
console.log(Object.is(a, b)); // ?
```

Đáp án: `3`, `20`, `false`. Đây không phải phản ví dụ đối với đẳng thức của lambda calculus thuần; nó minh họa sự khác biệt khi có **biến mutable** và quan sát identity của closure.

### Bài 5 — Kiểm tra callback

Vì sao `["10", "10", "10"].map(parseInt)` không tương đương `["10", "10", "10"].map(x => parseInt(x))` trong JavaScript? Hãy nêu **đầy đủ đối số được API truyền cho callback**, rồi đề xuất cách viết an toàn với cơ số 10:

```ts
const result = ["10", "10", "10"].map((x) => parseInt(x, 10));
// [10, 10, 10]
```

### Bài 6 — η và lazy evaluation

Giải thích vì sao `f = undefined` và `g x = f x` trong Haskell có thể cho hai kết quả khác nhau khi đưa vào `seq`. Hãy phân biệt **giá trị hàm đã ở WHNF** với **thân hàm chưa được tính**.

### Bài 7 — Chọn phép biến đổi trong ứng dụng thực

Cho đoạn code:

```ts
const ids = orders.map((order) => extractId(order));
```

Có nên đổi thành `orders.map(extractId)` không? Trước khi đổi, phải biết: kiểu của `extractId`, nó có nhận thêm tham số không, có dùng `this` không, có đọc trạng thái biến đổi không, có tạo hiệu ứng không, và callback có được dùng ở nơi yêu cầu identity không. Nếu `extractId` là hàm thuần một đối số, bỏ qua đối số phụ, thì đây là refactor hợp lý.

## 13. Tổng hợp các điều kiện đủ và ranh giới áp dụng

**Eta-conversion hình thức** cho hàm nói rằng:

```text
λx. M x  ≡η  M
```

với điều kiện `x` không tự do trong `M` và kiểu tương thích. Ý tưởng nền tảng là: nếu một hàm chỉ nhận đối số và chuyển nguyên vẹn vào một hàm khác, lớp chuyển tiếp có thể không đóng góp thêm điều gì **trong mô hình tương đương đã chọn**.

Để vận dụng an toàn vào thiết kế phần mềm, phải xác nhận thêm **đặc tính quan sát được** mà ngôn ngữ và API cho phép. Trong chương trình thuần có hàm ổn định và chỉ xét kết quả áp dụng trên đối số hợp lệ, eta-reduction thường là phép đơn giản hóa tốt. Trong chương trình có I/O, tham chiếu hàm, `this`, overload, async, lazy/strict evaluation hoặc tính không kết thúc, lớp bao có thể thay đổi ngữ nghĩa đáng kể.

Nắm được η giúp bạn đọc và viết **higher-order function**, **composition**, **point-free style** và các phép biến đổi chương trình dựa trên lambda calculus một cách có cơ sở. Năng lực cần đạt không phải rút mọi wrapper, mà là **chứng minh được lớp wrapper nào thật sự thừa, trong phạm vi điều kiện cụ thể nào**.
