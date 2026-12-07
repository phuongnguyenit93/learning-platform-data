# Thu thập kết quả khi xử lý nhiều phần tử có thể thất bại

## 1. Vấn đề: nhiều phần tử, nhiều khả năng thất bại

Trong lập trình hàm (Functional Programming), một phép biến đổi thường được diễn đạt bằng hàm thuần `f: A → B`. Khi đầu vào là một danh sách `Array<A>`, phép `map` đưa `f` qua mọi phần tử để tạo `Array<B>`. Nhưng nếu mỗi phần tử **có thể thất bại**, kiểu hàm không còn là `A → B` mà có thể là:

```text
validate : A → Result<B, E>
parse    : String → Option<Number>
```

Gọi `map(validate)` trên một danh sách tạo ra **mảng kết quả từng phần tử**:

```text
Array<A> ── map(validate) ──> Array<Result<B, E>>
```

Đây là một cấu trúc hợp lệ, nhưng một bước nghiệp vụ khác có thể yêu cầu **một kết quả chung**:

```text
Result<Array<B>, E>
```

Hai dạng này trả lời hai câu hỏi khác nhau:

- **`Array<Result<B,E>>`:** Phần tử nào thành công, phần tử nào lỗi? Tiếp tục giữ thông tin theo từng vị trí.
- **`Result<Array<B>,E>`:** Toàn bộ thao tác có thành công không? Nếu thành công, có mảng các giá trị `B`; nếu thất bại, có lỗi `E`.

Khi nhiều phần tử đều sai, còn một quyết định quan trọng: **chỉ trả lỗi đầu tiên** hay **thu thập tất cả lỗi**? Nếu chấp nhận thành công một phần, ta lại cần báo cáo vừa chứa những phần tử hợp lệ vừa chứa các lỗi.

Bài học thuộc chương **Lỗi và giá trị thiếu**, kết nối `Result`, `Option` với `map`, `fold`, `sequence`, `traverse`, Monad/Applicative và việc kiểm soát tác dụng phụ trong thiết kế phần mềm. Ta sử dụng TypeScript để minh họa, với kiểu dữ liệu tự định nghĩa; đây không phải API `Result` có sẵn của JavaScript.

### Mục tiêu

Sau bài học, bạn có thể:

1. Phân biệt `map` với `sequence`, `traverse` và việc phân nhóm thành công/thất bại.
2. Viết các phép thu thập **fail-fast**, **accumulate-all** và **partial success**.
3. Diễn giải đúng sự khác nhau giữa **thiếu giá trị**, **lỗi đã biết**, **ngoại lệ**, và **Promise bị reject**.
4. Giữ thứ tự đầu vào, chỉ số dòng và nguyên nhân lỗi trong báo cáo.
5. Chọn cách chạy tuần tự hoặc song song phù hợp với sự phụ thuộc dữ liệu và tác dụng phụ.
6. Kiểm thử những bất biến quan trọng trước khi xử lý dữ liệu thật.

## 2. Mô hình `Result` trước khi gom nhiều kết quả

Để diễn tả một phép xử lý có thể thất bại, ta dùng kiểu tổng `Result<T,E>`:

```ts
type Result<T, E> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; error: E }>;

function ok<T>(value: T): Result<T, never> {
  return { ok: true, value };
}

function err<E>(error: E): Result<never, E> {
  return { ok: false, error };
}

function mapResult<A, B, E>(
  result: Result<A, E>,
  f: (value: A) => B,
): Result<B, E> {
  return result.ok
    ? ok(f(result.value))
    : result;
}
```

`ok(value)` mang một giá trị thành công; `err(error)` mang lý do thất bại. `mapResult` chỉ gọi callback ở nhánh thành công, còn nhánh lỗi được giữ nguyên.

Ví dụ một phép parse đơn giản:

```ts
type ParseError = Readonly<{
  code: "invalid_positive_integer";
  input: string;
}>;

function parsePositiveInt(
  text: string,
): Result<number, ParseError> {
  if (!/^[1-9][0-9]*$/.test(text)) {
    return err({ code: "invalid_positive_integer", input: text });
  }

  const n = Number(text);

  return Number.isSafeInteger(n)
    ? ok(n)
    : err({ code: "invalid_positive_integer", input: text });
}

parsePositiveInt("12"); // ok(12)
parsePositiveInt("0");  // err({ code: ..., input: "0" })
parsePositiveInt("abc"); // err({ code: ..., input: "abc" })
```

Ta cố tình chỉ nhận dạng số nguyên dương bằng chuỗi thập phân không có dấu, không có số 0 ở đầu. Đây là **chính sách parse của ví dụ**, không phải tiêu chuẩn bắt buộc cho mọi hệ thống. Nó ngăn việc vô tình cho phép các chuỗi như `"2e3"`, `" 2 "` hoặc số vượt giới hạn chính xác.

### 2.1. `map` trên mảng chưa có nghĩa là gom cả lô

```ts
const rawValues = ["12", "bad", "7", "0"];

const processed = rawValues.map(parsePositiveInt);
// [
//   ok(12),
//   err({ code: ..., input: "bad" }),
//   ok(7),
//   err({ code: ..., input: "0" }),
// ]
```

Đầu ra có kiểu `Result<number, ParseError>[]`, giữ **bốn vị trí**, bao gồm hai thành công và hai lỗi. Điều này phù hợp nếu UI cần hiển thị trạng thái của từng dòng.

Nhưng giả sử bước tiếp theo chỉ được chạy **khi tất cả dữ liệu hợp lệ**. Khi đó ta cần phép thu thập kiểu:

```text
Array<Result<A,E>> → Result<Array<A>,E>
```

Phép chuyển này thường gọi là **`sequence`** (trong các abstraction hỗ trợ). Khi vừa thực hiện `f: A → Result<B,E>` vừa thu kết quả, ta gọi là **`traverse`**.

## 3. Thu kết quả kiểu fail-fast bằng `sequence`

**Fail-fast** nghĩa là: gặp thất bại đầu tiên trong thứ tự xử lý, dừng xử lý các phần tử còn lại và trả lỗi đó. Phiên bản cho một mảng kết quả đã tính sẵn:

```ts
function sequenceResultArray<A, E>(
  items: ReadonlyArray<Result<A, E>>,
): Result<ReadonlyArray<A>, E> {
  const values: A[] = [];

  for (const item of items) {
    if (!item.ok) return item;
    values.push(item.value);
  }

  return ok(values);
}
```

Kiểm tra:

```ts
sequenceResultArray([ok(4), ok(5)]);
// ok([4, 5])

sequenceResultArray([
  ok(4),
  err("invalid_second"),
  err("invalid_third"),
]);
// err("invalid_second")

sequenceResultArray([]);
// ok([])
```

Đặc điểm:

- Khi **mọi phần tử thành công**, trả `ok` với các giá trị theo đúng **thứ tự đầu vào**.
- Khi gặp lỗi đầu tiên, trả lỗi tương ứng; các giá trị thành công tạm thu trước đó **không** có trong kết quả cuối.
- Danh sách rỗng trả `ok([])`: không có phần tử nào vi phạm điều kiện “tất cả thành công”.
- Hàm không sửa mảng nguồn; `values` là accumulator cục bộ.
- Thời gian là `O(k)` nếu lỗi đầu tiên ở vị trí `k`; trường hợp không lỗi là `O(n)`. Bộ nhớ phụ tối đa `O(n)` cho giá trị được thu.

Tuy nhiên, có một chi tiết rất quan trọng: với đầu vào `Array<Result<A,E>>`, **các phép xử lý tạo ra Result có thể đã chạy xong trước khi `sequence` bắt đầu**. “Dừng ở lỗi đầu tiên” ở đây chỉ nói về **việc duyệt và thu mảng kết quả**, không tự đảo ngược những phép tính đã thực hiện.

### 3.1. Hai đoạn mã giống kết quả nhưng khác công việc đã chạy

```ts
const inputs = ["12", "bad", "7"];

// parsePositiveInt chạy trên cả ba phần tử trước:
const allComputed = inputs.map(parsePositiveInt);
const collected = sequenceResultArray(allComputed);

// collected là lỗi của "bad", nhưng "7" đã được parse.
```

Nếu chỉ muốn xử lý đến lỗi đầu tiên, không tạo toàn bộ `Array<Result<...>>` trước. Hãy gộp **bước tính** và **bước thu** bằng một phép `traverse`.

## 4. `traverse` fail-fast: xử lý rồi thu trong một lượt

Một hàm `traverseResultArray` nhận mảng `A` và callback `A → Result<B,E>`, trả `Result<Array<B>, E>`:

```ts
function traverseResultArray<A, B, E>(
  items: ReadonlyArray<A>,
  f: (item: A, index: number) => Result<B, E>,
): Result<ReadonlyArray<B>, E> {
  const output: B[] = [];

  for (const [index, item] of items.entries()) {
    const result = f(item, index);

    if (!result.ok) return result;

    output.push(result.value);
  }

  return ok(output);
}
```

Áp dụng:

```ts
const parsed = traverseResultArray(
  ["12", "bad", "7"],
  (text) => parsePositiveInt(text),
);
// err({ code: "invalid_positive_integer", input: "bad" })
```

Chỉ các phần tử trước và tại lỗi đầu tiên được chuyển cho callback.

### 4.1. Vì sao `traverse` khác `map(...).sequence(...)` về thực thi?

Với **hàm thuần, có kết thúc**, hai cách thường cho cùng **giá trị cuối** theo chính sách fail-fast:

```text
traverse(f, xs)
    ≈
sequence(xs.map(f))
```

Nhưng trong JavaScript eager, `xs.map(f)` chạy callback cho cả mảng trước, còn vòng lặp `traverse` ở trên có thể **dừng sớm**. Nếu callback có log, gọi API, ném ngoại lệ ngoài Result hoặc không kết thúc, khác biệt về **số lần và thứ tự thực thi** có thể quan sát được.

```ts
const seen: string[] = [];

const result = traverseResultArray(
  ["12", "bad", "7"],
  (text) => {
    seen.push(text);
    return parsePositiveInt(text);
  },
);

// seen là ["12", "bad"].
```

Đây chỉ là ví dụ theo dõi; callback đã có tác dụng phụ vì sửa `seen`. Trong **functional core**, nên giữ hàm parse thuần và làm việc ghi log/đo lường ở ranh giới riêng.

### 4.2. Fail-fast thích hợp khi các bước phụ thuộc lẫn nhau

Một số trường hợp phù hợp:

- Phân tích một chuỗi bước trong đó bước sau chỉ có ý nghĩa nếu bước trước hợp lệ.
- Đọc các dòng có thứ tự, nơi lỗi đầu tiên phải làm dừng cả phép nhập.
- Chuẩn bị thao tác nghiệp vụ mà không muốn tiếp tục tạo công việc tốn kém nếu dữ liệu đã sai.
- Duyệt tuần tự một nguồn lớn và có thể dừng ngay khi gặp lỗi.

Đổi lại, nếu người dùng cần **biết tất cả lỗi** để sửa một lần, fail-fast sẽ khiến họ phải kiểm tra nhiều lần. Lúc đó ta cần một hợp đồng khác.

## 5. Thu thập tất cả lỗi: không chỉ lấy lỗi đầu tiên

Giả sử file CSV có 1.000 dòng. Trong một lần kiểm tra, ta muốn biết **mọi dòng và mọi trường sai**, chứ không muốn sửa lỗi đầu rồi tải lên lại nhiều lần. Đây là bài toán **error accumulation**.

Chúng ta cần hai accumulator:

1. Danh sách các giá trị hợp lệ đã kiểm tra.
2. Danh sách mọi lỗi tìm thấy.

Nếu có ít nhất một lỗi, trả toàn bộ lỗi; nếu không có lỗi, trả mảng giá trị thành công.

### 5.1. `traverseAll` cho các lỗi có thể ghép thành mảng

```ts
function traverseAll<A, B, E>(
  items: ReadonlyArray<A>,
  f: (item: A, index: number) =>
    Result<B, ReadonlyArray<E>>,
): Result<ReadonlyArray<B>, ReadonlyArray<E>> {
  const values: B[] = [];
  const errors: E[] = [];

  for (const [index, item] of items.entries()) {
    const outcome = f(item, index);

    if (outcome.ok) {
      values.push(outcome.value);
    } else {
      errors.push(...outcome.error);
    }
  }

  return errors.length === 0
    ? ok(values)
    : err(errors);
}
```

Khác với `traverseResultArray`, hàm này **không trả sớm khi gặp lỗi**. Callback được gọi cho tất cả phần tử, kể cả sau một lỗi, và lỗi được nối theo **thứ tự duyệt**.

Một điều kiện của API là callback ở nhánh lỗi trả **mảng lỗi**; với phiên bản trên, nên bảo đảm **mỗi thất bại chứa ít nhất một lỗi**, tránh trường hợp kết quả là `err([])` nhưng không có gì được thêm vào accumulator. Nếu hệ thống có thể trả `err([])`, hãy thay hợp đồng bằng kiểu danh sách không rỗng hoặc theo dõi cờ `hasFailure` riêng.

### 5.2. Tại sao dùng phép nối mảng lỗi?

Nối mảng có phần tử đơn vị là `[]` và có tính kết hợp:

```text
[] ++ issues = issues
issues ++ [] = issues

(a ++ b) ++ c = a ++ (b ++ c)
```

Nhưng phép nối **không giao hoán**, vì thứ tự lỗi có thể quan trọng:

```text
["row2"] ++ ["row4"] = ["row2", "row4"]
["row4"] ++ ["row2"] = ["row4", "row2"]
```

Đó là lý do việc **thu tất cả lỗi** thường được diễn giải bằng một cấu trúc **Validation/Applicative** kết hợp lỗi, thay vì dùng `Result` Monad fail-fast mặc định.

Việc **kết hợp** nhiều lỗi độc lập giúp giữ các thông tin lỗi đầy đủ; tuy nhiên những bước phụ thuộc dữ liệu (ví dụ cần parse thành công ID mới có thể truy vấn sản phẩm) vẫn phải tuần tự hóa theo phụ thuộc. Không thể tích lũy lỗi từ bước mà đầu vào hợp lệ chưa tồn tại.

## 6. Ví dụ thực hành: kiểm tra bảng nhập đơn hàng

Ta dùng một mẫu nhập đơn hàng với ba trường dạng chuỗi: mã sản phẩm, số lượng và đơn giá VND. Mỗi dòng có thể có **nhiều lỗi cùng lúc**.

### 6.1. Kiểu dữ liệu đầu vào và kết quả đã xác thực

```ts
type RawRow = Readonly<{
  sku: string;
  quantity: string;
  unitPriceVnd: string;
}>;

type ValidRow = Readonly<{
  sku: string;
  quantity: number;
  unitPriceVnd: number;
}>;

type Field = "sku" | "quantity" | "unitPriceVnd";

type RowIssue = Readonly<{
  field: Field;
  code: "required" | "invalid_positive_int" | "invalid_price";
}>;

type IndexedIssue = RowIssue & Readonly<{
  rowNumber: number;
}>;
```

Ta kiểm tra số nguyên an toàn dưới dạng chuỗi thập phân để tránh vô tình chấp nhận dữ liệu không đúng hợp đồng:

```ts
function positiveInt(text: string): number | undefined {
  if (!/^[1-9][0-9]*$/.test(text)) return undefined;

  const value = Number(text);

  return Number.isSafeInteger(value)
    ? value
    : undefined;
}

function nonnegativeInt(text: string): number | undefined {
  if (!/^(0|[1-9][0-9]*)$/.test(text)) return undefined;

  const value = Number(text);

  return Number.isSafeInteger(value)
    ? value
    : undefined;
}
```

Các parser đều thuần: từ cùng chuỗi đầu vào, trả cùng số hoặc `undefined`. `0` được phép đối với **giá** nhưng không được phép đối với **số lượng** trong chính sách ví dụ.

### 6.2. Thu nhiều lỗi ngay trong một dòng

```ts
function validateRow(
  row: RawRow,
): Result<ValidRow, ReadonlyArray<RowIssue>> {
  const issues: RowIssue[] = [];

  const sku = row.sku.trim();
  const quantity = positiveInt(row.quantity);
  const unitPriceVnd = nonnegativeInt(row.unitPriceVnd);

  if (sku.length === 0) {
    issues.push({ field: "sku", code: "required" });
  }

  if (quantity === undefined) {
    issues.push({
      field: "quantity",
      code: "invalid_positive_int",
    });
  }

  if (unitPriceVnd === undefined) {
    issues.push({
      field: "unitPriceVnd",
      code: "invalid_price",
    });
  }

  if (
    sku.length === 0 ||
    quantity === undefined ||
    unitPriceVnd === undefined
  ) {
    return err(issues);
  }

  return ok({ sku, quantity, unitPriceVnd });
}
```

Đây là hàm thuần theo dữ liệu đầu vào đã có đúng hình thức `RawRow`; nó kiểm tra độc lập cả ba trường và **tích lũy lỗi trong cùng một dòng**. Kết quả chỉ là `ok(ValidRow)` khi cả ba trường hợp lệ.

`ReadonlyArray` giúp người gọi không sửa mảng lỗi qua kiểu, nhưng TypeScript không tự làm mảng bất biến ở runtime. Trong hàm, biến `issues` được cập nhật cục bộ rồi trả ra; không có trạng thái chia sẻ bị chỉnh sửa.

### 6.3. Bốn dòng dữ liệu mẫu

```ts
const rawRows: ReadonlyArray<RawRow> = [
  { sku: "BOOK", quantity: "2", unitPriceVnd: "120000" },
  { sku: "", quantity: "-1", unitPriceVnd: "abc" },
  { sku: "PEN", quantity: "3", unitPriceVnd: "15000" },
  { sku: "BOOK", quantity: "0", unitPriceVnd: "10000" },
];
```

Kết quả kiểm tra:

| Dòng | Trạng thái | Lỗi |
| --- | --- | --- |
| 1 | Thành công | Không |
| 2 | Thất bại | Thiếu `sku`, số lượng không hợp lệ, đơn giá không hợp lệ |
| 3 | Thành công | Không |
| 4 | Thất bại | Số lượng không hợp lệ |

Giả sử số dòng trong giao diện bắt đầu từ **1**, không phải từ chỉ số mảng `0`. Mã lỗi được giữ trong cấu trúc có `rowNumber`, `field`, `code` để dễ hiển thị, lọc và kiểm thử.

### 6.4. Thu mọi lỗi ở mọi dòng

```ts
function validateAllRows(
  rows: ReadonlyArray<RawRow>,
): Result<ReadonlyArray<ValidRow>, ReadonlyArray<IndexedIssue>> {
  return traverseAll(
    rows,
    (row, index): Result<
      ValidRow,
      ReadonlyArray<IndexedIssue>
    > => {
      const checked = validateRow(row);

      if (checked.ok) return checked;

      return err(
        checked.error.map((issue) => ({
          ...issue,
          rowNumber: index + 1,
        })),
      );
    },
  );
}

const allRows = validateAllRows(rawRows);
// err([
//   { rowNumber: 2, field: "sku", code: "required" },
//   { rowNumber: 2, field: "quantity", code: "invalid_positive_int" },
//   { rowNumber: 2, field: "unitPriceVnd", code: "invalid_price" },
//   { rowNumber: 4, field: "quantity", code: "invalid_positive_int" },
// ])
```

Với bốn dòng mẫu, có **4 lỗi từ 2 dòng**. Tất cả đã được thu trong một lượt xử lý.

Nếu không có lỗi, kết quả là `ok` chứa danh sách `ValidRow` theo thứ tự đầu vào. Khi có lỗi, hợp đồng của `validateAllRows` là **không trả danh sách thành công làm kết quả chính** vì ta yêu cầu cả lô hợp lệ trước khi tiến hành lưu dữ liệu.

### 6.5. So sánh fail-fast và tích lũy

Dùng lại `rawRows`:

```ts
const failFast = traverseResultArray(
  rawRows,
  (row) => validateRow(row),
);
// err([...3 lỗi trong dòng 2])
// Không kiểm tra dòng 3 và dòng 4.

const allErrors = validateAllRows(rawRows);
// err([...4 lỗi ở dòng 2 và dòng 4])
// Đã kiểm tra cả bốn dòng.
```

Cần đọc chính xác kết quả: **fail-fast ở cấp dòng** vẫn có thể trả **nhiều lỗi của dòng đầu tiên bị lỗi**, bởi vì `validateRow` đã tích lũy toàn bộ lỗi trong một dòng. “Fail-fast” và “tích lũy” có thể xuất hiện **ở các cấp khác nhau** của cùng một ứng dụng.

Một ứng dụng có thể chọn: tích lũy mọi lỗi trên từng dòng, nhưng dừng cả lô ở dòng lỗi đầu; hoặc tích lũy lỗi ở tất cả dòng; hoặc dừng từ trường sai đầu tiên. Đây là các hợp đồng khác nhau và cần nói rõ.

## 7. Trường hợp cần thành công một phần: đừng vứt các giá trị tốt

Có bài toán không cần “tất cả hoặc không có gì”. Ví dụ, hệ thống đồng bộ một danh sách sản phẩm độc lập có thể lưu bản ghi hợp lệ và báo lại các bản ghi sai, theo chính sách sản phẩm.

Thay vì `Result<Array<B>, E>`, ta có thể giữ một **báo cáo đầy đủ**:

```ts
type SuccessAt<B> = Readonly<{
  index: number;
  value: B;
}>;

type FailureAt<E> = Readonly<{
  index: number;
  error: E;
}>;

type BatchReport<B, E> = Readonly<{
  successes: ReadonlyArray<SuccessAt<B>>;
  failures: ReadonlyArray<FailureAt<E>>;
}>;

function partitionResults<A, B, E>(
  input: ReadonlyArray<A>,
  f: (item: A, index: number) => Result<B, E>,
): BatchReport<B, E> {
  const successes: SuccessAt<B>[] = [];
  const failures: FailureAt<E>[] = [];

  for (const [index, item] of input.entries()) {
    const result = f(item, index);

    if (result.ok) {
      successes.push({ index, value: result.value });
    } else {
      failures.push({ index, error: result.error });
    }
  }

  return { successes, failures };
}
```

Áp dụng:

```ts
const report = partitionResults(rawRows, validateRow);

// report.successes có dòng chỉ số 0 và 2.
// report.failures có dòng chỉ số 1 và 3.
// Lưu ý: index ở đây bắt đầu từ 0.
```

Khác với `validateAllRows`, báo cáo này vẫn giữ thông tin thành công ngay cả khi có lỗi.

### 7.1. Quyết định nghiệp vụ trước khi lưu thành công một phần

**Có thông tin thành công một phần** không đồng nghĩa **được phép cam kết một phần**. Hệ thống phải định nghĩa:

- Các phần tử có độc lập về nghiệp vụ không?
- Dữ liệu tốt có thể lưu trước, hay cả lô cần tính nguyên tử (*atomic*)?
- Nếu xử lý lại lô, làm sao tránh ghi trùng?
- Người dùng có cần tải lại danh sách lỗi, giữ liên kết tới dòng đầu vào không?
- Nếu có ràng buộc liên dòng (ví dụ tổng tiền hoặc trùng SKU), kiểm tra từng dòng có đủ không?

Ví dụ, nhập sổ cái tài chính có thể yêu cầu **tất cả bút toán cân đối trước khi ghi**, nên chỉ chọn thành công một phần dựa trên báo cáo `partitionResults` là không đủ. Với dữ liệu độc lập, phương án đó có thể hợp lý nếu sản phẩm chấp nhận partial success.

## 8. `Option`: “không có” không đồng nghĩa “lỗi”

`Option<A>` có thể phù hợp khi không tìm thấy dữ liệu là một trạng thái bình thường và **không cần nguyên nhân lỗi**:

```ts
type Option<T> =
  | Readonly<{ kind: "some"; value: T }>
  | Readonly<{ kind: "none" }>;

const none: Option<never> = { kind: "none" };

function some<T>(value: T): Option<T> {
  return { kind: "some", value };
}
```

Chuyển một mảng các Option thành một Option của mảng, với chính sách **tất cả phần tử đều phải có mặt**:

```ts
function sequenceOptionArray<A>(
  items: ReadonlyArray<Option<A>>,
): Option<ReadonlyArray<A>> {
  const values: A[] = [];

  for (const item of items) {
    if (item.kind === "none") return none;
    values.push(item.value);
  }

  return some(values);
}
```

Các trường hợp:

```ts
sequenceOptionArray([some(1), some(2)]);
// some([1, 2])

sequenceOptionArray([some(1), none, some(3)]);
// none

sequenceOptionArray([]);
// some([])
```

Nếu cần chỉ ra **phần tử nào thiếu**, một kết quả `none` chung là không đủ. Ta có thể giữ `Array<Option<A>>` và chỉ số, hoặc đổi sang `Result` với kiểu lỗi mang vị trí.

### 8.1. Ba chiến lược với giá trị thiếu

| Nhu cầu | Kết quả phù hợp | Ý nghĩa |
| --- | --- | --- |
| Tất cả phải có giá trị | `Option<Array<A>>` | Một `none` làm mất kết quả chung |
| Giữ vị trí thiếu | `Array<Option<A>>` | Vị trí nào không có vẫn được giữ |
| Bỏ các vị trí thiếu | `Array<A>` sau lọc có chủ đích | Số lượng và vị trí có thể thay đổi |

Lọc bỏ phần tử thiếu là một **quyết định nghiệp vụ**, không phải hệ quả mặc định của Functor hay Monad. Nếu vị trí hàng, thời điểm đo hoặc quyền truy cập mang ý nghĩa, việc xóa những vị trí `none` có thể làm báo cáo sai.

## 9. Liên hệ Functor, Monad và Applicative khi gom kết quả

Phép thu thập kết quả chạm đến ba khái niệm thường gặp:

| Khái niệm | Trực giác | Ví dụ |
| --- | --- | --- |
| **Functor** | Biến đổi bên trong ngữ cảnh | `mapResult(ok(5), f)` |
| **Monad** | Nối các bước phụ thuộc, kết quả bước trước quyết định bước tiếp | `flatMapResult(m, f)` |
| **Applicative/Traversable** | Kết hợp kết quả của nhiều bước theo một cấu trúc đã biết | `traverse`, `sequence` |

### 9.1. Vì sao `flatMap` thường giữ lỗi đầu tiên?

Một `Result` với phép `flatMap` thông thường:

```ts
function flatMapResult<A, B, E>(
  input: Result<A, E>,
  f: (value: A) => Result<B, E>,
): Result<B, E> {
  return input.ok ? f(input.value) : input;
}
```

Nếu `input` đã lỗi, `f` không chạy. Kết quả `f` không có để kết hợp. Đây là hành vi hợp lý với các bước **phụ thuộc nhau**.

Ngược lại, nhiều phép kiểm tra **độc lập** có thể cùng chạy và trả các lỗi riêng. Một abstraction **Validation** với phép kết hợp lỗi có thể tích lũy tất cả; nó có thể dùng phép ghép danh sách lỗi có **tính kết hợp** và phần tử đơn vị `[]`.

Điểm cần nhớ: **Monad laws không tự quy định phải tích lũy lỗi**, và không phải mọi `Result` được gọi bằng tên giống nhau đều có chính sách kết hợp lỗi giống nhau. Hãy đọc hợp đồng của implementation cụ thể.

### 9.2. Một dạng `map`, hai cách thu

```text
input: [a, b, c]
f: A → Result<B,E>

Phần tử:
    [f(a), f(b), f(c)]

Fail-fast:
    Có lỗi đầu → err(e đầu)
    Không lỗi  → ok([b1, b2, b3])

Accumulate-all:
    Có lỗi → err([e1, e2, ...])
    Không lỗi → ok([b1, b2, b3])

Partial success:
    { successes: [...], failures: [...] }
```

Cả ba đều sử dụng cùng logic biến đổi `f`, nhưng **quy tắc gom kết quả là khác nhau**. Chọn sai quy tắc có thể dẫn đến báo thiếu lỗi, che giấu dữ liệu đã xử lý hoặc thực hiện tác dụng phụ không mong muốn.

## 10. Khi nhiều bước xử lý bất đồng bộ

Ở ứng dụng mạng, callback có thể trả `Promise<Result<B,E>>` thay vì `Result<B,E>`. Khi đó ta phải phân biệt **thứ tự bắt đầu**, **thứ tự hoàn thành**, **thứ tự báo cáo kết quả** và **chính sách dừng**.

### 10.1. Duyệt tuần tự: chỉ khởi động bước sau khi bước trước thành công

```ts
async function traverseSequential<A, B, E>(
  items: ReadonlyArray<A>,
  f: (item: A, index: number) => Promise<Result<B, E>>,
): Promise<Result<ReadonlyArray<B>, E>> {
  const values: B[] = [];

  for (const [index, item] of items.entries()) {
    const result = await f(item, index);

    if (!result.ok) return result;

    values.push(result.value);
  }

  return ok(values);
}
```

Đặc tính:

- Xử lý phần tử theo thứ tự từ trái sang phải.
- Chỉ gọi `f` cho phần tử tiếp theo **sau khi Promise trước đã fulfilled** với kết quả thành công.
- Khi nhận `Result.err`, không khởi động các phần tử còn lại.
- Tổng thời gian có thể dài nếu các tác vụ độc lập, vì không chạy song song.
- Nếu Promise bị **reject**, `await` ném lỗi; hàm trên không tự chuyển rejection thành `Result.err`.

Hàm này là **fail-fast về lỗi biểu diễn bằng Result**, không tự bắt mọi ngoại lệ. Nếu muốn biểu diễn lỗi mạng trong `Result`, hãy chuyển tại ranh giới I/O theo hợp đồng.

### 10.2. Chạy song song: `Promise.all` rồi gom kết quả

Nếu các phần tử độc lập và được phép chạy đồng thời:

```ts
async function traverseConcurrent<A, B, E>(
  items: ReadonlyArray<A>,
  f: (item: A, index: number) => Promise<Result<B, E>>,
): Promise<Result<ReadonlyArray<B>, E>> {
  const outcomes = await Promise.all(
    items.map((item, index) => f(item, index)),
  );

  return sequenceResultArray(outcomes);
}
```

`Promise.all` giữ **thứ tự phần tử kết quả theo thứ tự Promise đầu vào**, dù các Promise hoàn thành không cùng thứ tự. `sequenceResultArray` sau đó chọn **lỗi đầu tiên theo thứ tự mảng kết quả**, không nhất thiết là lỗi xảy ra sớm nhất về thời gian.

**Quan trọng:** `items.map(f)` đã khởi động mọi tác vụ trước khi `Promise.all` nhận kết quả. Nếu một `Result.err` xuất hiện, nó **không hủy** các tác vụ còn lại; mọi tác vụ vẫn có thể đang chạy. Thậm chí nếu một Promise bị reject khiến `Promise.all` reject sớm, các Promise đã khởi động cũng **không tự bị hủy**. Muốn hủy phải thiết kế cơ chế riêng như `AbortSignal` được các tác vụ hỗ trợ, có tính đến tình trạng các hành động đã xảy ra.

### 10.3. Bảng so sánh

| Tính chất | Tuần tự | Song song với `Promise.all` |
| --- | --- | --- |
| Bắt đầu tác vụ | Mỗi lần một phần tử | Thường khởi động tất cả |
| Thứ tự kết quả thu được | Theo đầu vào | Theo đầu vào |
| Khi có `Result.err` | Không khởi động tác vụ sau | Các tác vụ khác đã được khởi động |
| Lỗi được trả trong ví dụ | Lỗi đầu tiên được gặp khi duyệt | Lỗi đầu tiên trong mảng kết quả |
| Promise rejection | Có thể ném từ `await` | Có thể làm `Promise.all` reject |
| Mức đồng thời | Một | Có thể lên đến toàn bộ số phần tử |
| Phù hợp | Các bước phụ thuộc, cần dừng sớm | Công việc độc lập, có giới hạn tải hợp lý |

Nếu hàng nghìn request độc lập, không nên mặc định khởi động tất cả cùng lúc: cần **giới hạn đồng thời**, timeout, retry hợp lý, bảo vệ API và chính sách thu hồi tài nguyên. Những yêu cầu đó thuộc thiết kế bất đồng bộ, không được giải quyết chỉ bằng việc có `traverse`.

### 10.4. Thu tất cả lỗi từ các tác vụ độc lập

Có thể chờ tất cả `Promise<Result<...>>` fulfilled, rồi dùng một hàm **tích lũy lỗi** thay vì `sequenceResultArray` fail-fast. Nhưng trước hết phải quyết định xử lý **Promise rejection** thế nào:

- Chuẩn hóa rejection thành `Result.err` tại mỗi tác vụ rồi mới gom.
- Hoặc dùng `Promise.allSettled` để có báo cáo về các Promise fulfilled/rejected, sau đó chuyển sang cấu trúc lỗi của ứng dụng.
- Không được âm thầm bỏ rejected Promise hoặc coi nó như phần tử thành công.

Cả hai hướng đều cần gắn **chỉ số, mã phần tử hoặc ID nghiệp vụ** vào mỗi lỗi để giải thích được thất bại ở đâu.

## 11. Thứ tự và danh tính phần tử trong báo cáo

Khi xử lý nhiều phần tử có thể thất bại, thông tin **lỗi nào thuộc phần tử nào** thường quan trọng bằng chính lỗi.

Chỉ trả mảng `["invalid", "missing"]` chưa đủ nếu không biết chúng thuộc dòng nào. Một dạng lỗi có cấu trúc:

```ts
type Issue = Readonly<{
  rowNumber: number;
  field: string;
  code: string;
}>;
```

Giúp UI gắn thông báo đúng vị trí, đồng thời hỗ trợ kiểm thử và thống kê.

Các nguyên tắc:

1. **Chỉ số 0-based/1-based:** chọn và ghi rõ; trong UI CSV thường dùng `rowNumber = index + 1` nếu không tính dòng header.
2. **Thứ tự lỗi:** nếu quan trọng, giữ thứ tự dòng và thứ tự trường đã xác định, không phụ thuộc thứ tự request hoàn thành.
3. **ID ổn định:** nếu dữ liệu có thể được lọc, sắp xếp hoặc retry, `id` nghiệp vụ thường ổn định hơn chỉ số mảng.
4. **Bản ghi trùng:** cùng SKU hoặc ID lặp có thể là lỗi liên dòng; không thể phát hiện chỉ bằng `validateRow` trên từng dòng độc lập.
5. **Thông điệp cho người dùng:** phân biệt `code` ổn định với chuỗi hiển thị theo ngôn ngữ; không ràng buộc logic vào thông điệp.

### 11.1. Không để `sort` sửa dữ liệu nguồn ngoài ý muốn

Nếu cần sắp kết quả theo số dòng:

```ts
const sortedIssues = [...issues].sort(
  (a, b) => a.rowNumber - b.rowNumber,
);
```

`sort` là thao tác sửa mảng, nhưng ở đây được dùng trên **bản sao** qua `[...issues]`. Dữ liệu nguồn `issues` không bị sửa bởi câu lệnh này. Nếu lỗi được xử lý song song, quy tắc sắp xếp nên dựa trên **chỉ số nguồn** hoặc khóa nghiệp vụ tường minh, không dựa trên thời điểm từng tác vụ hoàn thành.

## 12. Tác dụng phụ: xác thực trước, lưu sau

Việc thu thập kết quả thường nằm giữa **kiểm tra đầu vào** và **thực hiện hành động bên ngoài**. Một kiến trúc an toàn và dễ kiểm thử là:

```text
Nguồn dữ liệu không tin cậy
       │
       ▼
Parse & validate từng phần tử (lõi thuần)
       │
       ▼
Thu kết quả theo chính sách rõ ràng
       │
       ├── Có lỗi  ──> Báo cáo lỗi, không ghi dữ liệu
       │
       └── Tất cả hợp lệ
                 │
                 ▼
            Ghi dữ liệu qua I/O
                 │
                 ▼
            Báo kết quả lưu
```

Chẳng hạn:

```ts
type SaveRows = (
  rows: ReadonlyArray<ValidRow>,
) => Promise<void>;

async function validateAndSave(
  rows: ReadonlyArray<RawRow>,
  save: SaveRows,
): Promise<Result<number, ReadonlyArray<IndexedIssue>>> {
  const checked = validateAllRows(rows);

  if (!checked.ok) return checked;

  await save(checked.value);
  return ok(checked.value.length);
}
```

Hàm `validateAndSave` này có I/O qua `save`. Đặc biệt, **lỗi từ `save` có thể khiến Promise bị reject**; nó không tự biến thành `Result.err` vì kiểu lỗi hiện tại chỉ mô tả lỗi validation. Trong ứng dụng thật nên mở rộng kiểu lỗi thành phân biệt **validation error** và **persistence error**, rồi xử lý `try/catch` tại lớp điều phối nếu hợp đồng đòi Promise luôn fulfilled với một Result.

Một số thao tác ghi nhiều bản ghi cần **giao dịch nguyên tử**. Xác thực bằng hàm thuần chỉ đảm bảo logic trước ghi; không bảo đảm cơ sở dữ liệu không thay đổi trong lúc ghi, không tự ngăn xung đột và không thay thế transaction.

### 12.1. Chọn lúc nào các phần tử được phép chạy song song

Một phép kiểm tra như “mã SKU có định dạng hợp lệ không?” thường độc lập và thuần. Một phép như “số dư có đủ sau mỗi giao dịch trước đó không?” phụ thuộc **thứ tự và trạng thái tích lũy**. Dù đều có thể trả `Result`, không được mặc định song song hóa bước sau.

Với xử lý có I/O như gửi email hoặc thanh toán, “thu thập mọi lỗi” không có nghĩa có thể thực hiện mọi hiệu ứng rồi chỉ cuối cùng mới quyết định thành công. Một thất bại ở bước giữa có thể đã để lại các hiệu ứng trước đó; cần quy tắc idempotency, bù trừ, retry hoặc transaction riêng.

## 13. Các bất biến để đánh giá phép thu thập

Một phép thu thập tốt phải có hợp đồng kiểm chứng được.

### Fail-fast

- Nếu tất cả phần tử hợp lệ, trả `ok` với **đúng `n` giá trị**, cùng thứ tự.
- Nếu có lỗi, trả lỗi của **phần tử sai đầu tiên theo thứ tự duyệt**.
- Không gọi callback cho các phần tử sau lỗi trong phiên bản `traverse` tuần tự.
- Mảng rỗng trả `ok([])`.
- Không sửa dữ liệu đầu vào.

### Accumulate-all

- Callback được gọi **mỗi phần tử đúng một lần** trong phiên bản tuần tự thông thường.
- Nếu không có lỗi, trả `ok` gồm tất cả giá trị theo thứ tự.
- Nếu có lỗi, trả `err` với **tất cả lỗi** theo quy tắc gộp đã chọn.
- Lỗi có vị trí và thông tin đủ để xác định phần tử.
- Nếu chính sách đòi toàn bộ lô hợp lệ, không thực hiện lưu dữ liệu khi có lỗi.

### Partial success

- Mỗi phần tử thuộc **đúng một** nhóm thành công hoặc thất bại.
- Tổng số kết quả thuộc hai nhóm bằng số phần tử nguồn (khi mỗi phần tử có đúng một outcome).
- Mỗi mục báo cáo gắn chỉ số/ID nguồn.
- Quy tắc chấp nhận và cam kết thành công một phần phải được xác định ở cấp nghiệp vụ.

Nếu `n` là số phần tử và `e` là tổng số lỗi, việc quét tuần tự và gom mảng lỗi như ví dụ thường có độ phức tạp `O(n + e)` về thời gian, và `O(n + e)` bộ nhớ phụ trong trường hợp phải giữ cả dữ liệu thành công lẫn lỗi. Những ước lượng này giả định chi phí kiểm tra từng dòng và kích thước lỗi cơ bản được tính riêng; các quy tắc validation rất tốn kém sẽ chi phối hiệu năng thực tế.

## 14. Những nhầm lẫn thường gặp

### 14.1. Nhầm `Array<Result<A,E>>` với `Result<Array<A>,E>`

Kiểu thứ nhất biểu diễn kết quả theo **từng phần tử**; kiểu thứ hai biểu diễn **kết quả chung của cả lô**. Chúng không thay thế nhau tự động.

### 14.2. Nghĩ rằng `map` sẽ dừng ở lỗi đầu tiên

`Array.map` gọi callback trên các phần tử hiện có của mảng theo cơ chế ngôn ngữ, không tự hiểu `Result.err`. Muốn dừng khi gặp Result lỗi phải dùng `traverse`/vòng lặp phù hợp.

### 14.3. Tích lũy lỗi nhưng làm mất vị trí

Gộp lỗi vào một chuỗi chung mà bỏ chỉ số/ID khiến khó sửa dữ liệu. Giữ `rowNumber`, `field`, `code` trong cấu trúc lỗi.

### 14.4. Thấy `err([])` rồi kết luận lô hợp lệ

Nếu một nhánh thất bại có mảng lỗi rỗng, hàm `traverseAll` kiểm tra `errors.length === 0` sẽ không phát hiện thất bại đó. Cần bảo đảm nhánh lỗi **không rỗng** hoặc dùng cờ trạng thái thất bại riêng.

### 14.5. Chuyển mọi lỗi thành `none`

`Option.none` không chứa nguyên nhân. Nếu ứng dụng phải phân biệt dữ liệu chưa có, sai định dạng, không được phép hoặc lỗi mạng, hãy giữ `Result` và kiểu lỗi phù hợp.

### 14.6. Nghĩ `Promise.all` có fail-fast là tự hủy phần còn lại

`Promise.all` có thể reject sớm, nhưng các tác vụ đã khởi động **không tự bị hủy**. Đối với nhiều Promise fulfilled chứa `Result.err`, `Promise.all` còn đợi tất cả fulfilled rồi mới có mảng Result để thu.

### 14.7. Tưởng kiểm tra thuần đồng nghĩa ghi dữ liệu an toàn

Validation có thể đúng trên snapshot cũ; ghi dữ liệu vẫn cần ràng buộc nhất quán. Với tác vụ I/O đã có hiệu ứng, trả lỗi không tự hoàn tác các bước trước.

### 14.8. Gộp nhiều lỗi độc lập bằng Monad fail-fast

`flatMapResult` dùng khi bước sau **phụ thuộc kết quả bước trước**. Với nhiều kiểm tra độc lập cần gom tất cả lỗi, chọn cấu trúc tích lũy lỗi và phép kết hợp phù hợp.

## 15. Bài tập thực hành tổng hợp

### Bài 1 — Dự đoán kết quả của `sequence`

Với:

```ts
const cases = [
  [ok(1), ok(2)],
  [ok(1), err("bad"), ok(3)],
  [],
];
```

Dự đoán `sequenceResultArray` trả gì cho từng trường hợp. Giải thích tại sao mảng rỗng trả `ok([])`, và tại sao lỗi đầu tiên được chọn theo **thứ tự đầu vào**.

### Bài 2 — So sánh `map + sequence` với `traverse`

Dùng `parsePositiveInt` trên `["10", "oops", "20"]`. Thêm một biến quan sát số lượt parse để kiểm tra:

- `inputs.map(parse).sequence` thực hiện callback bao nhiêu lần?
- `traverseResultArray(inputs, parse)` thực hiện callback bao nhiêu lần?
- Cả hai có cùng lỗi cuối không, nếu callback thuần và không ném ngoại lệ?

### Bài 3 — Thu tất cả lỗi từ dữ liệu CSV

Dùng `rawRows` của phần thực hành. Viết lại `validateAllRows` để trả chính xác **4 lỗi** và kiểm tra `rowNumber`, `field`, `code`. Với dữ liệu toàn hợp lệ, kết quả phải là `ok` chứa tất cả dòng với số nguyên đã parse.

### Bài 4 — Một phần tử sai nhiều trường

Phân biệt hai chính sách:

- Dừng ngay ở trường sai đầu của dòng đầu tiên có lỗi.
- Thu mọi lỗi trong dòng đầu tiên có lỗi, rồi dừng các dòng sau.
- Thu mọi lỗi của mọi dòng.

Hãy viết ví dụ đối chiếu để ba chính sách cho **số lượng lỗi khác nhau**.

### Bài 5 — Thành công một phần

Dùng `partitionResults` để trả danh sách hai dòng hợp lệ và hai dòng lỗi từ `rawRows`. Giải thích vì sao có đủ báo cáo **không có nghĩa** đã được phép lưu hai dòng tốt trong mọi hệ thống.

### Bài 6 — Promise: thứ tự kết quả và tác vụ đang chạy

Có ba tác vụ độc lập hoàn thành theo thứ tự thứ ba, thứ nhất, thứ hai; tác vụ thứ hai trả `Result.err`. Với `traverseConcurrent`, lỗi nào được chọn và thứ tự kết quả ban đầu được xác định như thế nào? Nếu tác vụ thứ hai làm Promise reject, hành vi khác gì? Các tác vụ còn lại có tự hủy không?

### Bài 7 — Thiết kế hệ thống nhập liệu

Thiết kế luồng nhập 10.000 dòng có các yêu cầu:

1. Hiển thị **tất cả lỗi validation** trên một màn hình.
2. Không ghi dữ liệu nếu **bất kỳ dòng nào sai**.
3. Giữ vị trí từng lỗi trong tệp gốc.
4. Đảm bảo phần kiểm tra độc lập được kiểm thử không cần cơ sở dữ liệu.
5. Có giới hạn tải khi thực hiện tra cứu danh mục bất đồng bộ.
6. Khi không có lỗi, ghi dữ liệu theo cơ chế nhất quán và báo riêng lỗi persistence.

Hãy chỉ rõ kiểu kết quả của từng giai đoạn, điểm đặt tác dụng phụ và chính sách xử lý Promise rejection.

### Câu hỏi tự đánh giá

1. Tại sao `Array<Result<A,E>>` không tự động là `Result<Array<A>,E>`?
2. `sequence` và `traverse` khác nhau về kiểu hàm đầu vào ở đâu?
3. Có thể gọi `Array.map` rồi trông đợi ngừng khi gặp `Result.err` không?
4. Fail-fast có nhất thiết chỉ trả một mã lỗi đơn lẻ không, hay phụ thuộc cấp độ gom?
5. Khi nào nên chọn tích lũy tất cả lỗi thay cho dừng ở lỗi đầu?
6. Tại sao cần gắn `rowNumber` và `field` vào lỗi?
7. `err([])` có thể gây lỗi logic gì trong hàm gom dựa vào `errors.length`?
8. Khi nào danh sách các giá trị thiếu nên giữ `Array<Option<A>>` thay vì lọc đi?
9. Vì sao `Promise.all` không bảo đảm hủy tác vụ đã khởi động?
10. Tại sao Monad `Result` fail-fast và Validation tích lũy thường phục vụ các mục tiêu khác nhau?
11. Thế nào là “tất cả hợp lệ trước khi lưu”, và cơ chế nào còn cần thiết ở tầng I/O?
12. Làm thế nào kiểm thử thứ tự và bất biến khi thu kết quả của nhiều phần tử?

## 16. Kết luận: chọn chính sách thu thập trước khi viết vòng lặp

Một phép biến đổi từng phần tử có thể thất bại:

```text
f : A → Result<B,E>
```

có thể được nâng lên nhiều kiểu kết quả khác nhau:

```text
map:
Array<A> → Array<Result<B,E>>

traverse fail-fast:
Array<A> → Result<Array<B>,E>

traverse accumulate:
Array<A> → Result<Array<B>,Array<E>>

partition:
Array<A> → { successes: Array<B>, failures: Array<E> }
          (nên giữ thêm ID hoặc chỉ số ở mỗi mục)
```

Không có một cách thu thập tối ưu cho mọi nghiệp vụ. **Fail-fast** hữu ích khi bước sau cần dữ liệu hợp lệ và không cần biết các lỗi còn lại. **Accumulate-all** phù hợp để báo cáo toàn bộ lỗi độc lập, nhất là ở biểu mẫu và nhập liệu. **Partial success** phù hợp khi phần tử độc lập và hệ thống được phép chấp nhận một phần. Với `Option`, phải định nghĩa rõ thiếu dữ liệu có phải thất bại hay không; với `Promise`, phải tính đến thứ tự, rejection, khả năng hủy và giới hạn đồng thời.

Tư duy lập trình hàm giúp tách **hàm biến đổi thuần**, **ngữ nghĩa lỗi** và **chiến lược thu thập** thành các phần có hợp đồng rõ ràng. Khi quyết định trước điều gì được giữ, điều gì làm dừng và lỗi cần báo tới đâu, bạn có thể dùng `map`, `fold`, `traverse`, `sequence`, Functor/Monad và các phép kết hợp theo cách vừa dễ suy luận, vừa phù hợp với yêu cầu thực tế của phần mềm.
