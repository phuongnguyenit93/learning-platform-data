# Traverse và sequence để chuyển đổi giữa cấu trúc với ngữ cảnh

Trong chương **Applicative** của **lập trình hàm (Functional Programming)**, chúng ta đã có một công cụ để kết hợp các giá trị nằm trong ngữ cảnh, chẳng hạn `Option<A>` (giá trị có thể vắng mặt), `Validation<A>` (kết quả hợp lệ hoặc danh sách lỗi) và `Promise<A>` (kết quả bất đồng bộ). Một bài toán xuất hiện thường xuyên là: **ta có nhiều phần tử, mỗi phần tử cần đi qua một phép tính tạo ngữ cảnh; làm thế nào thu được một kết quả chung vẫn mang ngữ cảnh đó?**

Ví dụ, đọc ba chuỗi số và chuyển từng chuỗi thành `Option<number>` sẽ tạo ra danh sách `Option`. Nhưng phần còn lại của chương trình có thể cần một **Option chứa cả danh sách số**: chỉ nhận được toàn bộ danh sách nếu mọi phép chuyển đổi đều thành công.

Đây là vai trò của hai thao tác **`traverse`** và **`sequence`**. Chúng giúp hoán đổi vị trí của *cấu trúc* và *ngữ cảnh tính toán* theo những quy tắc rõ ràng. Ngoài việc viết mã ngắn hơn, hai thao tác còn thể hiện tư duy quan trọng của lập trình hàm: ghép các phép biến đổi thuần khiết, kiểm soát tác dụng phụ, hiểu tính độc lập giữa các phép tính và chọn chiến lược xử lý lỗi phù hợp.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt `map`, `traverse` và `sequence` qua chữ ký kiểu và ví dụ.
2. Giải thích phép chuyển đổi `Array<Option<A>> → Option<Array<A>>` và điều kiện để có kết quả.
3. Hiểu vì sao `Applicative` đủ để kết hợp các kết quả độc lập, không nhất thiết cần `Monad`.
4. Xây dựng `traverse` cho `Option` và `Validation` bằng TypeScript; nhận biết khi nào lỗi dừng sớm và khi nào được tích lũy.
5. Dùng `Promise.all` như một ví dụ thực tế của việc gom nhiều kết quả bất đồng bộ, đồng thời tránh nhầm lẫn giữa tạo tác vụ và chờ tác vụ.
6. Đánh giá chi phí, thứ tự xử lý và các giới hạn khi chuyển đổi cấu trúc trong hệ thống thật.

## 1. Hai lớp bao: cấu trúc dữ liệu và ngữ cảnh

Đặt:

- `T<A>` là **cấu trúc có thể duyệt** (*traversable structure*) chứa các giá trị kiểu `A`; ví dụ trong bài là `Array<A>`.
- `F<A>` là **ngữ cảnh Applicative**; ví dụ `Option<A>`, `Validation<A>` hoặc `Promise<A>`.
- `f: A → F<B>` là một hàm biến đổi từng phần tử, nhưng kết quả nằm trong ngữ cảnh `F`.

Nếu dùng `map` của cấu trúc `T` với `f`, kết quả có hình dạng:

\[
\operatorname{map}(f):T<A>\rightarrow T<F<B>>.
\]

Nói cách khác, ta có **cấu trúc ở ngoài, ngữ cảnh ở trong**.

```text
T<A>                    T<F<B>>
 [a1, a2, a3]  --map(f)--> [F(b1), F(b2), F(b3)]
```

Nhưng nhiều ứng dụng cần **ngữ cảnh ở ngoài, cấu trúc ở trong**, để xử lý kết quả như một đơn vị:

```text
T<F<B>>                 F<T<B>>
 [F(b1), F(b2), F(b3)]  -->  F([b1, b2, b3])
```

Việc đổi vị trí hai lớp bao chính là thao tác mà `sequence` diễn đạt. `traverse` kết hợp luôn bước ánh xạ `f` với thao tác đó.

### 1.1. Chữ ký kiểu quan trọng nhất

\[
\boxed{
\operatorname{traverse}:
(A\rightarrow F<B>)\rightarrow T<A>\rightarrow F<T<B>>
}
\]

\[
\boxed{
\operatorname{sequence}:
T<F<A>>\rightarrow F<T<A>>
}
\]

Hai chữ ký này trả lời hai tình huống khác nhau:

| Tình huống | Công cụ | Đầu vào | Đầu ra |
|---|---|---|---|
| Đã có các giá trị nằm trong ngữ cảnh | `sequence` | `T<F<A>>` | `F<T<A>>` |
| Mới có dữ liệu thô, phải áp dụng hàm tạo ngữ cảnh | `traverse` | `T<A>` và `A → F<B>` | `F<T<B>>` |
| Chỉ cần đổi giá trị bằng hàm thuần `A → B` | `map` | `T<A>` | `T<B>` |

Không nên gọi hai thao tác trên là “bỏ lớp `F`”. `Option` có thể thất bại, `Validation` có thể giữ lỗi, còn `Promise` có thể bị từ chối. `F` **vẫn hiện diện**, chỉ được chuyển thành lớp ngoài của kết quả.

## 2. Ví dụ trực quan với `Option`

Giả sử người dùng nhập ba mã số. Mỗi chuỗi được chuyển thành `Option<number>`: có số hợp lệ thì là `some(value)`, không hợp lệ thì là `none`.

```ts
type Option<A> =
  | Readonly<{ kind: "none" }>
  | Readonly<{ kind: "some"; value: A }>;

const none = <A>(): Option<A> => ({ kind: "none" });

const some = <A>(value: A): Option<A> => ({
  kind: "some",
  value
});

function parsePositiveInt(text: string): Option<number> {
  if (text.trim() === "") return none<number>();

  const n = Number(text);
  return Number.isSafeInteger(n) && n > 0
    ? some(n)
    : none<number>();
}

const raw = ["12", "23", "45"];
const individually = raw.map(parsePositiveInt);

// individually:
// [some(12), some(23), some(45)]
// Kiểu: Option<number>[]
```

Kết quả `individually` có ba phần tử, mỗi phần tử tự mang thông tin thành công/thất bại. Nếu bước tiếp theo cần **cả ba số hoặc không nhận số nào**, biểu diễn mong muốn là:

```text
Option<number>[]
        |
        | sequence
        v
Option<number[]>
```

Trong trường hợp mọi phần tử là `some`:

```text
[some(12), some(23), some(45)]
                 |
              sequence
                 v
          some([12, 23, 45])
```

Nếu có một phần tử là `none`:

```text
[some(12), none, some(45)]
                 |
              sequence
                 v
                none
```

Quy tắc này diễn đạt một hợp đồng nghiệp vụ rõ ràng: **toàn bộ danh sách chỉ hợp lệ khi mọi phần tử hợp lệ**. Đây là cách hiểu của `sequence` **theo Applicative của `Option`**; với các Applicative khác, ý nghĩa kết hợp sẽ khác.

## 3. Từ Applicative đến `traverse`

Vì sao `traverse` liên quan đến Applicative? Ta cần một cách ghép hai giá trị có ngữ cảnh `F<A>` và `F<B>` thành một giá trị `F<C>`, bằng một hàm thuần khiết `(A, B) → C`. Trong nhiều thư viện, thao tác này thường được gọi là `map2`, `liftA2` hoặc được biểu diễn bằng `pure` và `ap`.

Về mặt khái niệm:

\[
\operatorname{map2}:
F<A>\times F<B>\times(A\times B\rightarrow C)\rightarrow F<C>.
\]

Nếu `F` là `Option`, `map2` chỉ cho kết quả `some` khi cả hai phía đều là `some`:

```ts
function map2Option<A, B, C>(
  left: Option<A>,
  right: Option<B>,
  combine: (a: A, b: B) => C
): Option<C> {
  if (left.kind === "none" || right.kind === "none") {
    return none<C>();
  }
  return some(combine(left.value, right.value));
}

const together = map2Option(
  some(2),
  some(3),
  (a, b) => a + b
);
// together = some(5)

const missing = map2Option(
  some(2),
  none<number>(),
  (a, b) => a + b
);
// missing = none
```

Từ `map2Option`, ta có thể xây dựng một phép `traverse` cho mảng bằng cách:

1. Bắt đầu từ danh sách kết quả rỗng được **đưa vào ngữ cảnh**: `some([])`. Đây là vai trò của `pure` trong Applicative `Option`.
2. Với từng phần tử `x`, tính `f(x): Option<B>`.
3. Kết hợp trạng thái hiện có `Option<B[]>` với kết quả mới `Option<B>` bằng `map2Option`.
4. Nếu cả hai hợp lệ, nối `B` vào danh sách; nếu không, giữ kết quả thất bại.

```ts
function traverseOption<A, B>(
  items: readonly A[],
  f: (value: A) => Option<B>
): Option<readonly B[]> {
  return items.reduce<Option<readonly B[]>>(
    (acc, item) =>
      map2Option(
        acc,
        f(item),
        (values, value) => [...values, value]
      ),
    some<readonly B[]>([])
  );
}

const allValid = traverseOption(
  ["12", "23", "45"],
  parsePositiveInt
);
// some([12, 23, 45])

const hasInvalid = traverseOption(
  ["12", "oops", "45"],
  parsePositiveInt
);
// none

const noItems = traverseOption(
  [] as string[],
  parsePositiveInt
);
// some([])
```

**Trường hợp mảng rỗng rất quan trọng:** không có phần tử nào thất bại, nên ngữ cảnh kết quả là `some([])`, chứ không phải `none`. Nói bằng luật Applicative, `traverse` trên cấu trúc rỗng phải trả về `pure(emptyStructure)`.

> Trong đoạn `reduce` trên, JavaScript vẫn gọi `f(item)` với **mọi phần tử** vì callback của `reduce` vẫn được thực thi. Sau khi gặp `none`, kết quả cuối là `none` nhưng các callback sau vẫn được gọi. Đừng đánh đồng **kết quả thất bại của `Option`** với việc JavaScript chắc chắn **dừng chạy ngay**. Nếu `f` thuần khiết, sự khác biệt này thường không ảnh hưởng ý nghĩa giá trị; nếu `f` có tác dụng phụ, phải xem xét lại cách hiện thực và thứ tự thực thi.

### 3.1. Chi phí của cách cài đặt minh họa

Biểu thức `[...values, value]` sao chép danh sách trung gian tại mỗi lượt. Nếu có `n` phần tử hợp lệ, tổng lượng sao chép có thể tăng theo `O(n²)`. Đây là cách viết dễ giải thích luật Applicative, nhưng không nhất thiết phù hợp dữ liệu lớn.

Ta có thể dùng một bộ đệm cục bộ trong hàm để triển khai `Option` theo thời gian `O(n)`, đồng thời dừng ở phần tử lỗi đầu tiên:

```ts
function traverseOptionFast<A, B>(
  items: readonly A[],
  f: (value: A) => Option<B>
): Option<readonly B[]> {
  const output: B[] = [];

  for (const item of items) {
    const next = f(item);
    if (next.kind === "none") return none<readonly B[]>();
    output.push(next.value);
  }

  return some(output);
}
```

Phần bộ đệm `output` được tạo và sử dụng hoàn toàn **bên trong** hàm, không sửa `items` hay một trạng thái từ bên ngoài. Nếu `f` thuần khiết và mảng đầu vào không bị thay đổi trong lúc chạy, hai cách cài đặt cho kết quả tương đương về dữ liệu. Với callback có tác dụng phụ, `traverseOptionFast` khác phiên bản `reduce` về số lần gọi sau phần tử lỗi. Tên hàm và kiểu `readonly` chỉ diễn tả hợp đồng ở mức TypeScript, không tự đóng băng mảng trả về ở runtime.

## 4. `sequence` là trường hợp riêng của `traverse`

Giả sử dữ liệu đã ở dạng `Option<A>[]`. Ta không cần tạo thêm kết quả `Option` từ từng phần tử; chỉ cần đưa **hàm đồng nhất** vào `traverse`:

\[
\boxed{\operatorname{sequence}(xs)=
\operatorname{traverse}(\mathrm{id},xs)}
\]

Vì `xs` đã có kiểu `T<F<A>>`, hàm đồng nhất chỉ trả lại `F<A>` tương ứng.

```ts
function sequenceOption<A>(
  items: readonly Option<A>[]
): Option<readonly A[]> {
  return traverseOption(items, item => item);
}

const a = sequenceOption([
  some(1),
  some(2),
  some(3)
]);
// a = some([1, 2, 3])

const b = sequenceOption([
  some(1),
  none<number>(),
  some(3)
]);
// b = none
```

Ở chiều ngược lại, `traverse` có thể được hiểu là **`map` rồi `sequence`**:

\[
\boxed{\operatorname{traverse}(f,xs)
=\operatorname{sequence}(\operatorname{map}(f,xs))}
\]

Trong bài toán chuyển đổi chuỗi số:

```ts
const input = ["10", "20", "30"];

const byTraverse = traverseOption(input, parsePositiveInt);

const byMapThenSequence = sequenceOption(
  input.map(parsePositiveInt)
);

// Cả hai biểu diễn some([10, 20, 30]).
```

Với các **hàm thuần khiết** và cùng quy tắc ghép ngữ cảnh, hai cách có cùng ý nghĩa kết quả. Sự khác nhau trong cách tạo các tác vụ và thứ tự tác dụng phụ có thể trở nên quan trọng đối với những ngữ cảnh bất đồng bộ hoặc callback có tác dụng phụ.

### 4.1. Chữ ký kiểu là công cụ đọc mã

Ta có thể lần theo kiểu mà không cần nhìn toàn bộ hiện thực:

```text
f: A -> Option<B>
xs: Array<A>

xs.map(f)       : Array<Option<B>>
sequence(xs...) : Option<Array<B>>

traverse(f, xs) : Option<Array<B>>
```

Đây là lợi thế của cách thiết kế hướng mô hình ngôn ngữ: khi biết kiểu đầu vào, kiểu kết quả và những luật Applicative liên quan, ta có thể suy ra cấu trúc của phép tính.

## 5. Tại sao `Applicative` đủ cho bài toán này?

`map` của Functor giúp biến đổi một giá trị trong một ngữ cảnh. Applicative bổ sung khả năng **ghép nhiều kết quả có ngữ cảnh với một hàm thuần khiết**. Với `traverse`, mỗi phần tử sinh ra một `F<B>`, sau đó các kết quả này được kết hợp thành `F<T<B>>`.

Điều kiện quan trọng là **hình dạng và lựa chọn phép tính cho phần tử tiếp theo không cần phụ thuộc vào giá trị đã nhận từ các phần tử trước**. Chẳng hạn, việc kiểm tra định dạng tên, tuổi và email có thể được mô tả độc lập, rồi tổng hợp kết quả.

Nếu phép tính tiếp theo **phải được lựa chọn dựa trên giá trị trả về của phép tính trước**, ta cần khả năng biểu đạt sự phụ thuộc động, thường được cung cấp bởi **Monad** thông qua `flatMap`/`bind`.

| Vấn đề | Thường dùng | Lý do |
|---|---|---|
| Biến đổi từng `A` bằng `A → B` | `map` | Không tạo thêm ngữ cảnh |
| Biến đổi cả dãy với `A → F<B>` | `traverse` | Tổ hợp các ngữ cảnh thành một |
| Đã có `T<F<A>>`, cần `F<T<A>>` | `sequence` | Sắp lại vị trí của hai lớp ngữ cảnh |
| Bước tiếp theo phụ thuộc giá trị do bước trước tạo ra | `flatMap`/`bind` | Biểu đạt phụ thuộc tuần tự |

**Chú ý:** Một số thư viện triển khai `traverse` bằng các hàm `flatMap` vì kiểu ngữ cảnh chúng cung cấp là Monad. Điều đó không có nghĩa `traverse` *về mặt khái niệm* đòi hỏi Monad; **Applicative là năng lực đủ** để ghép các phép tính độc lập theo cấu trúc có thể duyệt.

## 6. `Validation`: giữ toàn bộ lỗi khi duyệt

`Option` chỉ phân biệt “có” và “không”; khi chuyển đổi thất bại, ta không biết lý do. Đối với biểu mẫu hoặc dữ liệu nhập hàng loạt, ứng dụng thường muốn **thu thập nhiều lỗi** trong một lần kiểm tra. Đây là ví dụ rõ ràng về việc **chọn Applicative khác sẽ thay đổi ý nghĩa của `traverse`**.

Ta định nghĩa một kiểu `Validation<A>`:

```ts
type Validation<A> =
  | Readonly<{ kind: "valid"; value: A }>
  | Readonly<{ kind: "invalid"; errors: readonly string[] }>;

const valid = <A>(value: A): Validation<A> => ({
  kind: "valid",
  value
});

const invalid = <A>(
  errors: readonly string[]
): Validation<A> => ({
  kind: "invalid",
  errors
});

function map2Validation<A, B, C>(
  left: Validation<A>,
  right: Validation<B>,
  combine: (a: A, b: B) => C
): Validation<C> {
  if (left.kind === "valid" && right.kind === "valid") {
    return valid(combine(left.value, right.value));
  }

  const errors: string[] = [];
  if (left.kind === "invalid") errors.push(...left.errors);
  if (right.kind === "invalid") errors.push(...right.errors);
  return invalid<C>(errors);
}
```

Trong nhánh có lỗi, `map2Validation` **cộng dồn danh sách lỗi** từ cả hai đầu vào. Để phép tích lũy này có hành vi rõ ràng, danh sách lỗi nên được coi là dữ liệu, và phép nối danh sách dùng để ghép lỗi theo thứ tự nhất quán. Trong thực tế có thể dùng lỗi có cấu trúc như `{ field, code, message }` thay vì chuỗi.

### 6.1. Duyệt danh sách và gom lỗi

```ts
function traverseValidation<A, B>(
  items: readonly A[],
  f: (item: A) => Validation<B>
): Validation<readonly B[]> {
  return items.reduce<Validation<readonly B[]>>(
    (acc, item) =>
      map2Validation(
        acc,
        f(item),
        (values, value) => [...values, value]
      ),
    valid<readonly B[]>([])
  );
}

function validatePositiveInt(
  text: string
): Validation<number> {
  const n = Number(text);

  if (
    text.trim() === "" ||
    !Number.isSafeInteger(n) ||
    n <= 0
  ) {
    return invalid<number>(["Không hợp lệ: " + text]);
  }

  return valid(n);
}

const checked = traverseValidation(
  ["15", "-2", "abc", "7"],
  validatePositiveInt
);

// checked = {
//   kind: "invalid",
//   errors: ["Không hợp lệ: -2", "Không hợp lệ: abc"]
// }
```

Trong ví dụ này, callback `validatePositiveInt` được gọi cho **toàn bộ** phần tử. Nếu đã có lỗi đầu tiên, các phần tử sau vẫn được kiểm tra để thu thêm lỗi. Khác biệt so với cách hiện thực `Option` dừng sớm là lựa chọn **ngữ nghĩa xử lý lỗi**, không chỉ là cú pháp.

### 6.2. Gom các trường độc lập trong một biểu mẫu

Không chỉ danh sách, `map2Validation` còn giúp kết hợp các giá trị hợp lệ độc lập:

```ts
type UserInput = Readonly<{
  name: string;
  ageText: string;
}>;

type User = Readonly<{
  name: string;
  age: number;
}>;

function validateName(text: string): Validation<string> {
  const name = text.trim();
  return name.length > 0
    ? valid(name)
    : invalid<string>(["Tên không được rỗng"]);
}

function validateUser(input: UserInput): Validation<User> {
  return map2Validation(
    validateName(input.name),
    validatePositiveInt(input.ageText),
    (name, age): User => ({ name, age })
  );
}

const user = validateUser({
  name: "   ",
  ageText: "-1"
});

// user.kind === "invalid"
// user.errors chứa lỗi tên và lỗi tuổi.
```

Hai phép kiểm tra **độc lập** nên có thể thực hiện và gộp lỗi theo Applicative. Nếu xác thực trường B chỉ có nghĩa sau khi truy xuất kết quả trường A, bài toán có thể cần cách tổ chức phụ thuộc theo `flatMap`/Monad.

> **Giới hạn hiệu năng:** các đoạn dùng `reduce` và `[...values, value]` ưu tiên giải thích kiểu và luật. Với danh sách lớn, việc sao chép mảng kết quả sau mỗi bước có thể làm độ phức tạp tăng tới `O(n²)`; danh sách lỗi cũng có chi phí sao chép. Khi sản xuất thực tế, có thể dùng bộ dựng cục bộ hoặc cấu trúc dữ liệu tối ưu, miễn là giữ nguyên hợp đồng về thứ tự, tính bất biến quan sát được và cách gộp lỗi.

## 7. `Promise`: gom các tác vụ bất đồng bộ

Một bài toán khác là có danh sách đầu vào và cần gọi một tác vụ bất đồng bộ cho từng phần tử. Với JavaScript/TypeScript, `Promise.all` có thể được dùng để gom nhiều Promise thành một Promise cho danh sách kết quả:

```ts
function traversePromise<A, B>(
  items: readonly A[],
  f: (item: A) => Promise<B>
): Promise<B[]> {
  return Promise.all(items.map(f));
}

async function fetchStatus(id: number): Promise<string> {
  // Ví dụ minh họa: một tác vụ bất đồng bộ.
  return "Status-" + id;
}

async function loadStatuses(): Promise<string[]> {
  return traversePromise([101, 102, 103], fetchStatus);
}

// await loadStatuses() cho:
// ["Status-101", "Status-102", "Status-103"]
```

Nhìn vào kiểu:

```text
number[] --map(fetchStatus)--> Promise<string>[]
                  |
                  | Promise.all / sequence
                  v
             Promise<string[]>
```

Hàm `traversePromise` ở trên có cấu trúc **`sequence(map(f, items))`**. Đây là một hiện thực thực dụng cho Applicative dựa trên Promise, dù việc dùng Promise trong JavaScript còn có các chi tiết runtime cần hiểu chính xác.

### 7.1. Khi nào tác vụ bắt đầu?

Điểm rất dễ nhầm là `Promise.all` **không phải lệnh bắt đầu tất cả tác vụ**. Với `items.map(f)`, `f` được **gọi đồng bộ** cho từng phần tử khi `map` duyệt mảng; nếu `f` tạo yêu cầu mạng hoặc khởi chạy tác vụ, các hoạt động đó thường bắt đầu ngay tại lúc gọi `f`.

```ts
function startJob(id: number): Promise<string> {
  console.log("Bắt đầu " + id);
  return Promise.resolve("Xong " + id);
}

const jobs = [1, 2, 3].map(startJob);
// In "Bắt đầu 1", "Bắt đầu 2", "Bắt đầu 3".

const all = Promise.all(jobs);
// all là Promise cho toàn bộ kết quả; các job đã được tạo.
```

`Promise.all` **chờ và phối hợp kết quả**. Nó trả về một Promise được hoàn thành thành công khi tất cả phần tử hoàn thành thành công; mảng kết quả được sắp theo **vị trí đầu vào**, dù thời điểm các tác vụ hoàn thành có thể khác nhau.

### 7.2. Lỗi và việc hủy tác vụ

Nếu một Promise đầu vào bị từ chối, `Promise.all` trả về Promise bị từ chối theo lý do thất bại đầu tiên được quan sát. Các tác vụ khác **không tự động bị hủy** và có thể tiếp tục tạo tác dụng phụ. Do đó, “thất bại toàn nhóm” của `Promise.all` không đồng nghĩa hệ thống đã tự rollback hoặc dừng mọi request.

Nếu cần gom **tất cả** kết quả thành công/thất bại, có thể xem xét `Promise.allSettled`. Nhưng nó có **kiểu kết quả và ý nghĩa ngữ cảnh khác**: mỗi phần tử mang một trạng thái thành công/thất bại, thay vì một Promise từ chối toàn nhóm ngay khi có lỗi. Đối với tác vụ có giới hạn tốc độ, cần cơ chế giới hạn số lời gọi `f` chạy đồng thời; `Promise.all(items.map(f))` có thể khởi động quá nhiều công việc cùng lúc.

### 7.3. Thứ tự kết quả khác thứ tự tác dụng phụ

`Promise.all` duy trì thứ tự **các ô kết quả trong mảng**. Nó không bảo đảm các request, log, ghi dữ liệu hay callback bất đồng bộ xảy ra theo thứ tự đó. Nếu yêu cầu nghiệp vụ cần thứ tự thực hiện, phải thiết kế cơ chế tuần tự hóa rõ ràng. Nếu yêu cầu các tác vụ độc lập, phối hợp theo `Promise.all` thường đơn giản và hiệu quả.

## 8. Applicative của mảng: không phải lúc nào cũng là “ghép từng vị trí”

Trong các ví dụ trước, `T` thường là mảng còn `F` là `Option`, `Validation` hoặc `Promise`. Nhưng chính **mảng cũng có thể được dùng như ngữ cảnh Applicative**, với cách hiểu mỗi mảng là **tập các khả năng lựa chọn**.

Khi đó:

```text
Array<Array<A>> → Array<Array<A>>
```

không thể kết luận điều gì chỉ từ chữ ký; cần chỉ rõ **quy tắc Applicative của `F`**. Với Applicative mảng kiểu **Cartesian product**, `sequence` tạo ra mọi tổ hợp chọn một phần tử từ mỗi danh sách con.

```ts
function sequenceChoices<A>(
  groups: readonly (readonly A[])[]
): A[][] {
  return groups.reduce<A[][]>(
    (combinations, options) =>
      combinations.flatMap(prefix =>
        options.map(value => [...prefix, value])
      ),
    [[]]
  );
}

const combinations = sequenceChoices([
  [1, 2],
  [10, 20]
]);

// [
//   [1, 10],
//   [1, 20],
//   [2, 10],
//   [2, 20]
// ]
```

Đặc điểm của cách hiểu này:

- Nếu một danh sách lựa chọn con rỗng, không có tổ hợp hoàn chỉnh, kết quả là `[]`.
- Nếu danh sách các nhóm rỗng, có **một cách lựa chọn rỗng**: kết quả là `[[]]`.
- Số tổ hợp có thể tăng rất nhanh, bằng tích số lựa chọn của các nhóm.

Đừng nhầm với ghép theo cùng chỉ số (*zip*). Một cấu trúc như `ZipList` có cách định nghĩa Applicative khác, nên việc `sequence` có nghĩa gì phụ thuộc vào **ngữ cảnh `F` và các luật của nó**, không chỉ phụ thuộc tên phương thức.

## 9. Các quy luật và mối quan hệ giúp suy luận

Trong mô hình Applicative đúng luật, `traverse` và `sequence` không phải hai thuật toán tùy tiện. Chúng phải tôn trọng sự kết hợp giữa cấu trúc, phép ánh xạ và ngữ cảnh.

Hai quan hệ thực dụng nhất:

\[
\operatorname{sequence}=\operatorname{traverse}(\operatorname{id})
\]

\[
\operatorname{traverse}(f,xs)
=\operatorname{sequence}(\operatorname{map}(f,xs)).
\]

Khi `f` chỉ là hàm thuần, ta có thể xây một Applicative **Identity** để hiểu rằng duyệt không thêm hiệu ứng gì sẽ giữ nguyên cấu trúc:

\[
\operatorname{traverse}(\operatorname{pure},xs)
=\operatorname{pure}(xs).
\]

Ở đây `pure` đưa một giá trị vào ngữ cảnh `F`; phương trình áp dụng trong ngữ cảnh các luật Traversable/Applicative thích hợp và theo quan hệ tương đương ngữ nghĩa. Đây là trực giác **bảo toàn cấu trúc khi duyệt bằng phép nâng thuần túy**.

Ở mức hình thức sâu hơn, một cấu trúc `Traversable` đúng luật còn phải tôn trọng **tính tự nhiên (naturality)** và **hợp thành của các ngữ cảnh Applicative**. Điều này bảo đảm những cách chuyển đổi ngữ cảnh tương ứng không mâu thuẫn khi ghép pipeline. Bài này tập trung vào cách sử dụng và đọc kiểu; chứng minh tổng quát các luật đó thuộc phần lý thuyết nâng cao.

### 9.1. Thứ tự duyệt là một phần của thiết kế

Với mảng, ta thường mong đợi duyệt từ trái sang phải. Với cấu trúc dạng cây, có thể có nhiều thứ tự duyệt khác nhau (theo chiều sâu, theo tầng, v.v.). Nếu `F` mang tác dụng quan sát được hoặc quy tắc tích lũy có thứ tự, **thứ tự duyệt** quyết định thứ tự ghép hiệu ứng và có thể quyết định thứ tự các lỗi trong `Validation`.

Không nên giả định mọi kiểu `T` có cùng thứ tự với mảng. Một triển khai Traversable hợp lệ phải làm rõ cách nó đi qua cấu trúc và giữ các luật tương ứng.

### 9.2. `sequence` không có nghĩa hoán đổi ngược được ở mọi trường hợp

Chuyển `Array<Option<A>>` thành `Option<Array<A>>` làm thay đổi cách tổ chức kết quả: nếu có `none`, thông tin về những phần tử `some` ở các vị trí khác không còn hiện diện trong kết quả `none`. Ta **không thể** từ `none` khôi phục chính xác mảng `Option` ban đầu.

Vì vậy, “đổi vị trí” là cách diễn đạt **hình dạng kiểu**, không phải một phép đảo hai chiều bảo toàn mọi thông tin. Từng Applicative quyết định thông tin nào được giữ lại, kết hợp hoặc bị bỏ.

## 10. Chọn `traverse` hay `sequence` trong thiết kế thực tế

| Nhu cầu | Đầu vào | Lựa chọn | Kết quả mong muốn |
|---|---|---|---|
| Kiểm tra một loạt chuỗi số, thất bại nếu có chuỗi sai | `string[]` | `traverseOption(parse)` | `Option<number[]>` |
| Gom các kết quả parse đã có | `Option<number>[]` | `sequenceOption` | `Option<number[]>` |
| Xác thực biểu mẫu, cần hiển thị mọi lỗi độc lập | Nhiều trường thô | `map2Validation` / `traverseValidation` | `Validation<User>` hoặc `Validation<User[]>` |
| Gom nhiều tác vụ bất đồng bộ | `Promise<A>[]` | `Promise.all` | `Promise<A[]>` |
| Tạo và gom tác vụ bất đồng bộ từ đầu vào | `A[]` và `A → Promise<B>` | `traversePromise` | `Promise<B[]>` |
| Liệt kê mọi tổ hợp lựa chọn | `A[][]` | `sequenceChoices` | Các tổ hợp `A[]` |

Trước khi chọn, hãy trả lời ba câu hỏi: **T** là cấu trúc gì, **F** đại diện cho ngữ cảnh gì, và **F kết hợp nhiều kết quả theo chính sách nào**? Với `Option`, chính sách là tất cả thành công; với `Validation`, có thể tích lũy lỗi; với `Promise.all`, kết quả hợp lại khi các Promise thành công; với mảng lựa chọn, có thể là tích Descartes.

Khi triển khai, còn cần xét **quy mô dữ liệu**, **tính thuần khiết**, **cách biểu diễn lỗi**, **số lượng tác vụ chạy đồng thời**, **thứ tự cần bảo toàn** và **vòng đời tài nguyên**. Một đoạn mã đúng theo công thức nhưng kích hoạt hàng nghìn request cùng lúc hoặc sao chép mảng `O(n²)` vẫn có thể không phù hợp với ứng dụng thực.

## 11. Bài tập tự kiểm tra

**Câu 1.** Phân biệt kiểu đầu ra của `xs.map(f)` và `traverse(f, xs)` khi `f: A → Option<B>` và `xs: Array<A>`.

**Câu 2.** Tính kết quả của `sequenceOption([some(1), some(2), some(3)])` và `sequenceOption([some(1), none<number>(), some(3)])`.

**Câu 3.** Vì sao `traverseOption([] as string[], parsePositiveInt)` trả về `some([])` thay vì `none`?

**Câu 4.** Một người muốn hiển thị cùng lúc lỗi tên, tuổi và email trên biểu mẫu. Dùng `Option` dừng sớm hay `Validation` tích lũy lỗi phù hợp hơn? Điều kiện quan trọng về sự độc lập giữa các bước kiểm tra là gì?

**Câu 5.** `Promise.all(inputs.map(startRequest))` có phải chỉ bắt đầu request khi gọi `Promise.all` không? Nếu một Promise bị từ chối, các request khác có tự động hủy không?

**Câu 6.** Cho `sequenceChoices([[1, 2], [3, 4]])`. Hãy viết tất cả các kết quả. `sequenceChoices([])` bằng gì?

**Câu 7.** Dùng công thức `sequence = traverse(id)` để giải thích tại sao `sequence` không cần hàm parse mới khi đầu vào vốn đã là `Option<A>[]`.

<details>
<summary>Đáp án gợi ý</summary>

1. `map` tạo `Array<Option<B>>`, còn `traverse` tạo `Option<Array<B>>`. Trường hợp thứ hai tổng hợp trạng thái có/không thành một kết quả chung.
2. Lần lượt là `some([1,2,3])` và `none`.
3. Không có phần tử nào thất bại. Ngữ cảnh “thành công với danh sách rỗng” là `pure([]) = some([])`.
4. `Validation` phù hợp vì có thể gộp mọi lỗi. Các bước kiểm tra cần có thể diễn đạt độc lập để Applicative ghép chúng mà không phải chọn bước tiếp theo dựa vào kết quả của bước trước.
5. Không. `map(startRequest)` đã gọi hàm cho các phần tử và có thể khởi động request ngay. `Promise.all` không tự hủy các tác vụ khác khi một Promise bị từ chối.
6. `[[1,3],[1,4],[2,3],[2,4]]`. Với không có nhóm lựa chọn, có một tổ hợp rỗng: `[[]]`.
7. Các phần tử đầu vào đã là các giá trị trong ngữ cảnh `Option`; `id` giữ nguyên mỗi phần tử để `traverse` chỉ làm công việc tổ hợp các ngữ cảnh thành một.

</details>

## Ghi nhớ

- **`map`:** `T<A> → T<B>` khi áp dụng hàm thuần `A → B`.
- **`traverse`:** biến `T<A>` thành `F<T<B>>` khi áp dụng `A → F<B>` lên từng phần tử và kết hợp các ngữ cảnh.
- **`sequence`:** chuyển `T<F<A>>` thành `F<T<A>>`; có thể xem là `traverse(id)`.
- **Applicative** cho phép tổng hợp các phép tính độc lập; `F` quyết định ngữ nghĩa khi kết hợp: thiếu giá trị, tích lũy lỗi, chờ bất đồng bộ hoặc tạo các tổ hợp lựa chọn.
- Trong chương trình thực, cần xem **thời điểm kích hoạt**, thứ tự, trường hợp lỗi, tính bất biến và chi phí xử lý để dùng traverse/sequence đúng với nghiệp vụ.
