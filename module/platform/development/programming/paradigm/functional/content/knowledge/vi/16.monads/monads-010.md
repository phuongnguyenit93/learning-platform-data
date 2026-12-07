# Ngữ cảnh Writer để tích lũy dữ liệu kèm kết quả

Trong lập trình hàm, một phép tính thường cần trả về **kết quả chính** cùng **thông tin phụ** được tạo ra trong quá trình tính: nhật ký diễn giải, cảnh báo, dấu vết xử lý hoặc số liệu thống kê. Nếu mỗi hàm phải ghi trực tiếp ra console, thay đổi một biến log bên ngoài hay nhận thêm một đối tượng ghi log có thể thay đổi, ta sẽ khó suy luận về tính thuần và thứ tự hợp thành. **Writer** giải quyết vấn đề này bằng cách coi thông tin phụ cũng là **giá trị trả về**.

Đây là một ứng dụng của **Monad** trong module `FUNCTIONAL_PROGRAMMING`: kết hợp các hàm thuần, hàm bậc cao và dữ liệu bất biến để mô hình hóa những bước xử lý có phụ thuộc dữ liệu, đồng thời tích lũy thông tin kèm theo mà không tạo tác dụng phụ tại thời điểm tính toán.

Sau bài học, bạn có thể:

- Mô tả cấu trúc `Writer<W, A>` và vai trò của `Monoid<W>`.
- Giải thích cách `map`, `pure`, `flatMap` và `tell` xử lý giá trị chính lẫn dữ liệu tích lũy.
- Tự cài đặt Writer tối giản bằng TypeScript và hợp thành một quy trình thực tế.
- Phân biệt Writer với ghi log có tác dụng phụ, State, Reader và Validation.
- Nhận ra các ràng buộc về thứ tự, bộ nhớ, xử lý lỗi và khả năng quan sát trong ứng dụng thực.

## 1. Từ hàm trả một giá trị đến hàm trả cặp giá trị

Xét quy trình tính giá đơn hàng: áp dụng giảm giá, tính thuế, tạo tổng tiền. Ta muốn biết **số tiền cuối** và **từng bước đã tính như thế nào**.

Một cách viết theo phong cách hàm là để mỗi bước trả về một cặp:

```text
ápDụngGiảmGiá(250000)
  → (225000, ["Đã giảm 25000"])

tínhThuế(225000)
  → (243000, ["Đã cộng thuế 18000"])
```

Khi hợp thành hai bước, ta cần kết quả:

```text
(243000, ["Đã giảm 25000", "Đã cộng thuế 18000"])
```

Phép tính sau dùng **giá trị** của phép tính trước. Trong khi đó, phần nhật ký được **nối lại theo thứ tự thực hiện**. Nếu lặp lại cách làm thủ công ở mọi bước, mã sẽ chứa nhiều lần tách cặp, gọi hàm rồi nối log. Writer đóng gói đúng thao tác đó.

```mermaid
flowchart LR
    I["250000"] --> A["Bước 1: giảm giá"]
    A -->|"225000"| B["Bước 2: tính thuế"]
    B -->|"243000"| C["Bước 3: hoàn tất"]
    A -. "log giảm giá" .-> L["Ghép dữ liệu kèm theo"]
    B -. "log thuế" .-> L
    C -. "log hoàn tất" .-> L
    C --> O["Giá trị cuối"]
    L --> R["Danh sách log có thứ tự"]
```

Điểm quan trọng: các thông báo trong sơ đồ là **dữ liệu** nằm trong kết quả Writer. Chúng chưa được in ra màn hình, gửi đến máy chủ hay lưu vào cơ sở dữ liệu.

## 2. Cấu trúc `Writer<W, A>`

Mô hình trừu tượng:

```text
Writer<W, A> = (value: A, output: W)
```

- `A` là kiểu của kết quả chính, ví dụ số tiền hay đối tượng đơn hàng.
- `W` là kiểu dữ liệu kèm theo, ví dụ `string[]`, danh sách sự kiện, tập cảnh báo hoặc tổng số thao tác.
- `output` thường được gọi là *log* hoặc *written value*, nhưng không nhất thiết phải là chuỗi văn bản.

Để nối các kết quả Writer một cách nhất quán, `W` phải có phép kết hợp thỏa các quy tắc của **Monoid**:

| Thuộc tính | Ý nghĩa với `W` | Với danh sách sự kiện |
| --- | --- | --- |
| Phần tử đơn vị `empty` | Không tạo ra dữ liệu phụ nào | `[]` |
| Phép kết hợp `concat(x, y)` | Gộp dữ liệu của hai bước | Nối hai danh sách |
| Kết hợp | `concat(concat(a,b),c) = concat(a,concat(b,c))` | Nối danh sách theo nhóm nào cũng cho cùng dãy |
| Đơn vị | `concat(empty,w) = concat(w,empty) = w` | Nối với `[]` không đổi danh sách |

Ví dụ các Monoid phù hợp: danh sách với phép nối và `[]`; chuỗi với phép nối và `""`; số lượng với phép cộng và `0`; tập hợp với phép hợp và tập rỗng. Phải chọn **phép kết hợp phù hợp ý nghĩa nghiệp vụ**: với con số, phép cộng và phép nhân là hai Monoid khác nhau nếu dùng các phần tử đơn vị thích hợp.

Không cần `concat(a, b) = concat(b, a)`. Khi dùng danh sách log, **thứ tự quan trọng**:

```text
["giảm giá"] ++ ["tính thuế"]
  = ["giảm giá", "tính thuế"]

["tính thuế"] ++ ["giảm giá"]
  = ["tính thuế", "giảm giá"]
```

Vì vậy, Writer hợp thành các bước theo thứ tự rõ ràng và giữ lại thứ tự các thông tin đi kèm.

## 3. Bốn phép toán nền tảng

### `pure` / `of`: đưa giá trị vào Writer

```text
pure(a) = Writer(a, empty)
```

`pure` tạo một giá trị chính mà chưa sinh dữ liệu phụ. Phần `empty` là phần tử đơn vị của Monoid.

### `map`: biến đổi giá trị chính

```text
map(Writer(a, w), f) = Writer(f(a), w)
```

`map` thay đổi `value`, giữ nguyên `output`. Nó thể hiện tính chất **Functor** của Writer: ta có thể áp dụng hàm thuần cho giá trị nằm trong ngữ cảnh mà không cần tự tháo gói rồi gói lại.

### `flatMap` / `bind`: nối các bước có phụ thuộc

Giả sử `f(a)` tạo ra `Writer(b, w2)`. Khi đó:

```text
flatMap(Writer(a, w1), f) = Writer(b, w1 <> w2)
```

`flatMap` đưa `a` vào hàm `f` để tính tiếp, rồi ghép `w1` với `w2`. Ký hiệu `<>` là `concat` của Monoid. Chính phép này tạo nên hành vi Monad của Writer: **bước tiếp theo có thể phụ thuộc kết quả bước trước**, còn thông tin phụ tiếp tục được giữ lại.

### `tell`: tạo dữ liệu kèm theo

```text
tell(w) = Writer(undefined, w)
```

`tell` phát sinh một giá trị `W` trong ngữ cảnh Writer mà không tạo giá trị nghiệp vụ đáng kể (`void` trong TypeScript). Có thể dùng `map` trên kết quả của `tell` để gắn một giá trị chính, hoặc dùng `flatMap` để đưa `tell` vào giữa chuỗi xử lý. `tell` **không trực tiếp gọi** `console.log` hay ghi tệp.

## 4. Tự cài đặt Writer bằng TypeScript

Đầu tiên, xây dựng cốt lõi độc lập với kiểu dữ liệu phụ. Dưới đây là mã TypeScript tự chứa, không cần thư viện lập trình hàm:

```ts
type Monoid<W> = Readonly<{
  empty: W;
  concat: (left: W, right: W) => W;
}>;

type Writer<W, A> = Readonly<{
  value: A;
  output: W;
}>;

const pure = <W, A>(M: Monoid<W>, value: A): Writer<W, A> => ({
  value,
  output: M.empty,
});

const mapWriter = <W, A, B>(
  current: Writer<W, A>,
  f: (value: A) => B,
): Writer<W, B> => ({
  value: f(current.value),
  output: current.output,
});

const flatMapWriter = <W, A, B>(
  current: Writer<W, A>,
  f: (value: A) => Writer<W, B>,
  M: Monoid<W>,
): Writer<W, B> => {
  const next = f(current.value);
  return {
    value: next.value,
    output: M.concat(current.output, next.output),
  };
};

const tell = <W>(output: W): Writer<W, void> => ({
  value: undefined,
  output,
});
```

Các hàm trên đều thuần: với cùng đối số và các hàm truyền vào thuần, chúng tạo ra cùng kết quả. Không có biến log chung và không thay đổi đối tượng `current`. Để giữ tính bất biến trên thực tế, phép `concat` cũng phải trả về dữ liệu mới hoặc dùng cấu trúc dữ liệu bất biến.

Trong thư viện thật, `Writer` có thể được biểu diễn bằng cặp, đối tượng hoặc cấu trúc trừu tượng khác; điều quan trọng là **ngữ nghĩa** của `pure`, `map` và `flatMap` được bảo toàn.

## 5. Ví dụ hoàn chỉnh: tính giá và lưu vết từng bước

Ví dụ sau **dùng tiếp** các kiểu và hàm ở mục 4. Giả sử đây là quy tắc của một hệ thống minh họa: đơn hàng từ `200.000` đồng được giảm `10%`; thuế mô phỏng là `8%` trên số tiền sau giảm; mỗi bước làm tròn xuống đến đồng nguyên. Đầu vào `subtotal` đã được kiểm tra trước là số nguyên không âm. Các tỷ lệ này chỉ phục vụ ví dụ lập trình, không phải quy định thuế thực tế.

```ts
type Stage = "discount" | "tax" | "total";

type LogEvent = Readonly<{
  stage: Stage;
  detail: string;
}>;

type Log = readonly LogEvent[];

const logMonoid: Monoid<Log> = {
  empty: [],
  concat: (left, right) => [...left, ...right],
};

// tell tạo một sự kiện; mapWriter gắn kết quả chính vào sự kiện đó.
const record = <A>(
  value: A,
  stage: Stage,
  detail: string,
): Writer<Log, A> =>
  mapWriter(tell<Log>([{ stage, detail }]), () => value);

type Discounted = Readonly<{
  subtotal: number;
  discount: number;
}>;

type Bill = Readonly<{
  subtotal: number;
  discount: number;
  tax: number;
  total: number;
}>;

const discountStep = (subtotal: number): Writer<Log, Discounted> => {
  const discount = subtotal >= 200_000
    ? Math.floor(subtotal * 0.10)
    : 0;

  return record(
    { subtotal, discount },
    "discount",
    `Giảm giá: ${discount} đồng`,
  );
};

const taxStep = ({ subtotal, discount }: Discounted): Writer<Log, Bill> => {
  const taxable = subtotal - discount;
  const tax = Math.floor(taxable * 0.08);

  return record(
    { subtotal, discount, tax, total: taxable + tax },
    "tax",
    `Thuế trên ${taxable} đồng: ${tax} đồng`,
  );
};

const totalStep = (bill: Bill): Writer<Log, Bill> =>
  record(bill, "total", `Thanh toán: ${bill.total} đồng`);

const calculateBill = (subtotal: number): Writer<Log, Bill> => {
  const start = pure(logMonoid, subtotal);
  const discounted = flatMapWriter(start, discountStep, logMonoid);
  const taxed = flatMapWriter(discounted, taxStep, logMonoid);
  return flatMapWriter(taxed, totalStep, logMonoid);
};

const result = calculateBill(250_000);
console.log(result);
```

`result.value` chứa dữ liệu nghiệp vụ:

```json
{
  "subtotal": 250000,
  "discount": 25000,
  "tax": 18000,
  "total": 243000
}
```

`result.output` chứa ba sự kiện theo thứ tự:

```json
[
  { "stage": "discount", "detail": "Giảm giá: 25000 đồng" },
  { "stage": "tax", "detail": "Thuế trên 225000 đồng: 18000 đồng" },
  { "stage": "total", "detail": "Thanh toán: 243000 đồng" }
]
```

Ta đã xây dựng một luồng trong đó `taxStep` thực sự cần **kết quả có giảm giá** từ `discountStep`. Mỗi bước chỉ tạo `Writer` của riêng nó; `flatMapWriter` lo phần tích lũy. Lệnh `console.log` ở cuối là **tác dụng phụ tại ranh giới chương trình** để quan sát kết quả, không phải một phần của các hàm tính toán.

Chú ý phép nối `[...]` tạo mảng mới. `readonly` trong TypeScript giúp ngăn sửa dữ liệu ở mức kiểm tra kiểu, nhưng không tự đóng băng đối tượng tại thời điểm chạy; người gọi vẫn phải tránh các cách sửa trạng thái không an toàn từ JavaScript.

## 6. Vì sao Writer là Monad?

Một Monad phải thỏa ba quy luật cho `pure` và `flatMap`. Với Writer, các quy luật này dựa trực tiếp vào quy luật Monoid của `W`:

| Quy luật | Biểu thức | Lý do đúng với Writer |
| --- | --- | --- |
| Đơn vị trái | `flatMap(pure(a), f) = f(a)` | `empty <> w = w` |
| Đơn vị phải | `flatMap(m, pure) = m` | `w <> empty = w` |
| Kết hợp | `flatMap(flatMap(m,f),g) = flatMap(m, x => flatMap(f(x),g))` | `(w1 <> w2) <> w3 = w1 <> (w2 <> w3)` |

Các biểu thức bằng nhau xét theo giá trị và output, với `pure` dùng đúng Monoid của cùng kiểu `W` và các hàm được hợp thành tuân theo ngữ nghĩa thuần. Nhờ vậy, có thể **đổi cách nhóm các bước xử lý** mà không thay đổi kết quả quan sát được.

Ví dụ một danh sách log:

```text
(["a"] ++ ["b"]) ++ ["c"]
  = ["a", "b", "c"]
  = ["a"] ++ (["b"] ++ ["c"])
```

Tính kết hợp **không** cho phép đảo vị trí các bước `f` và `g`. Nếu đảo thứ tự, dữ liệu phụ và cả giá trị chính có thể khác.

## 7. Truy cập hoặc biến đổi dữ liệu phụ

Ngoài các phép cơ bản, Writer còn thường có hai thao tác hữu ích:

**`listen`** đưa dữ liệu đã tích lũy vào *giá trị chính* để bước sau có thể đọc, trong khi vẫn giữ output vốn có:

```ts
const listen = <W, A>(current: Writer<W, A>): Writer<W, readonly [A, W]> => ({
  value: [current.value, current.output] as const,
  output: current.output,
});
```

Chẳng hạn, `listen(calculateBill(250_000)).value[1]` là danh sách ba sự kiện. `listen` không nhân đôi log ở `output`: danh sách ấy chỉ được đưa thêm vào `value` để tra cứu.

**`censor`** biến đổi dữ liệu phụ đã được tạo mà vẫn giữ giá trị chính:

```ts
const censor = <W, A>(
  current: Writer<W, A>,
  rewrite: (output: W) => W,
): Writer<W, A> => ({
  value: current.value,
  output: rewrite(current.output),
});

const withoutTotalEvent = censor(
  calculateBill(250_000),
  (events) => events.filter((event) => event.stage !== "total"),
);
```

Lúc này `withoutTotalEvent.value.total` vẫn là `243000`, nhưng `withoutTotalEvent.output` chỉ có sự kiện giảm giá và thuế. `censor` có thể phục vụ việc lọc, chuẩn hóa hoặc ẩn một loại sự kiện trước khi xuất dữ liệu ra ngoài. Nếu dữ liệu nhạy cảm được tạo ra, nên tránh đưa chúng vào log từ đầu; lọc ở cuối không thay thế kiểm soát bảo mật.

## 8. Phân biệt Writer với những ngữ cảnh gần gũi

| Mô hình | Đặc trưng | Khi nào dùng |
| --- | --- | --- |
| `Writer<W, A>` | Trả `A` và tích lũy thêm `W` bằng Monoid | Vết tính toán, cảnh báo không gây thất bại, số liệu tích lũy |
| `State<S, A>` | Luồng xử lý **nhận trạng thái trước**, tạo trạng thái sau và giá trị | Bộ đếm trạng thái, bộ phân tích cú pháp có vị trí, mô phỏng trạng thái |
| `Reader<R, A>` | Luồng xử lý **đọc chung môi trường** `R` | Cấu hình, dependency truyền dưới dạng giá trị chỉ đọc |
| `Either<E, A>` / `Result<E, A>` | Thành công hoặc lỗi; với phép nối thông thường thường dừng khi lỗi | Các bước có thể thất bại và cần rẽ nhánh |
| `Validation<E, A>` với Applicative tích lũy | Kết hợp lỗi từ nhiều phép kiểm tra độc lập | Kiểm tra biểu mẫu, cấu hình nhiều trường |

Writer và Validation có cùng từ khóa “tích lũy” nhưng **mục đích khác nhau**. Writer giữ thông tin phụ *kể cả khi phép tính chính thành công*; Validation biểu diễn khả năng *không tạo được giá trị chính* do các lỗi. Writer đơn thuần không xử lý thất bại. Nếu một bước có thể lỗi, phải biểu diễn lỗi bằng kiểu thích hợp hoặc kết hợp ngữ cảnh một cách có chủ đích, đồng thời quyết định liệu output của các bước trước lỗi có được giữ lại hay không.

Một điều cần phân biệt nữa: `Writer` không tương đương một dịch vụ ghi nhật ký hoạt động thật. Sự kiện Writer là dữ liệu có thể kiểm tra bằng hàm thuần, còn ghi log vào tệp, máy chủ hoặc hệ thống giám sát là **I/O** thực hiện riêng ở ranh giới của chương trình. Với dữ liệu audit quan trọng, còn cần xử lý tính bền vững, lỗi khi ghi, quyền truy cập và tính toàn vẹn.

## 9. Những đánh đổi khi áp dụng

**Chi phí tích lũy.** Với `concat` là `[...left, ...right]`, mỗi lần nối tạo mảng mới và sao chép phần log đã có. Nhiều bước nối liên tiếp có thể dẫn đến tổng chi phí sao chép gần bậc hai theo số sự kiện. Với một quy trình nhỏ, cách này dễ đọc và phù hợp. Với lượng log lớn, có thể dùng cấu trúc nối hiệu quả hơn (ví dụ difference list, cây ghép, danh sách chunk) hoặc chọn cơ chế ghi luồng ở lớp bên ngoài.

**Giữ dữ liệu trong bộ nhớ.** Writer thường giữ output cho đến khi trả kết quả. Không nên dùng nó để lưu mọi dòng log của tiến trình kéo dài vô hạn. Khi cần phát dữ liệu theo thời gian thực, một luồng sự kiện hoặc cơ chế I/O có kiểm soát phù hợp hơn.

**Ranh giới trách nhiệm.** Một `Writer` thuần rất dễ kiểm thử, nhưng riêng nó không bảo đảm sự kiện đã được lưu trữ hay gửi đi thành công. Việc in hoặc lưu `output` cần một bước riêng có xử lý lỗi và chính sách truy cập phù hợp.

**Thông tin phụ phải có ý nghĩa.** Không nhất thiết ghi mọi trạng thái trung gian. Hãy xác định ai sẽ dùng output, thứ tự nào có ý nghĩa, những trường dữ liệu nào hữu ích và mức độ chi tiết nào phù hợp.

**Thứ tự hợp thành.** Monoid chỉ đòi hỏi tính kết hợp, không đòi giao hoán. Vì vậy, thay đổi thứ tự chuỗi tính toán có thể thay đổi thứ tự nhật ký. Điều này đặc biệt cần lưu ý khi chuyển một quy trình tuần tự sang thực thi đồng thời.

## 10. Bài tập vận dụng

**Bài 1 — Truy vết quy trình chuyển đổi nhiệt độ.** Tạo hai hàm `celsiusToFahrenheit` và `roundTemperature`, mỗi hàm trả `Writer<readonly string[], number>`. Dùng `flatMapWriter` để chuyển `25°C` sang Fahrenheit rồi làm tròn đến số nguyên. Kết quả mong đợi là `77` cùng hai thông báo theo đúng thứ tự xử lý. Hãy thêm một bước `pure` vào đầu và giải thích vì sao output không thay đổi.

**Bài 2 — Đổi cách tích lũy.** Thay `Log` bằng một bộ đếm số bước `number`, dùng Monoid cộng có `empty = 0`. Mỗi bước trả `output = 1`. Sau ba bước, `output` phải là `3`. Kết quả bài toán chính giữ nguyên. Qua đó thấy `W` không bắt buộc là danh sách thông báo.

**Bài 3 — Kiểm tra tính kết hợp.** Tạo ba hàm thuần lần lượt cộng `2`, nhân `3` và trừ `1`, mỗi hàm trả kèm một log. So sánh hai cách đặt ngoặc cho ba lần `flatMapWriter`. Kết quả chính và thứ tự log phải bằng nhau, nhưng nếu **đổi thứ tự** phép cộng và nhân thì giá trị sẽ khác.

**Câu hỏi tự kiểm tra:** Nếu `Writer(10, ["a"])` được nối với hàm trả `Writer(20, ["b", "c"])`, kết quả là gì? **Đáp án:** `Writer(20, ["a", "b", "c"])`; `flatMap` lấy giá trị chính mới từ bước sau và nối `W` của hai bước.

Writer minh họa một nguyên tắc quan trọng của tư duy lập trình hàm: nhiều nhu cầu tưởng như đòi hỏi tác dụng phụ thực chất có thể **được mô tả bằng dữ liệu thuần**. Nhờ cấu trúc `Writer<W, A>` và phép kết hợp Monoid, ta giữ được cả kết quả lẫn thông tin kèm theo khi hợp thành những bước phụ thuộc nhau, rồi chủ động xử lý I/O ở nơi thực sự cần thiết.
