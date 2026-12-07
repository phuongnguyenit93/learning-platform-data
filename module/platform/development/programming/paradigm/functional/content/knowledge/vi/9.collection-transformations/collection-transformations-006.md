# Chọn, bỏ và cắt dãy theo số lượng hoặc điều kiện

## Mục tiêu học tập

Khi xây dựng ứng dụng, chúng ta thường cần **lấy N phần tử đầu**, **bỏ qua K phần tử**, **lấy các phần tử liên tiếp trong lúc một điều kiện còn đúng**, hoặc **tách một dãy tại ranh giới nghiệp vụ**. Những thao tác này nhìn qua có vẻ giống `filter`, nhưng có khác biệt quan trọng về **thứ tự, điều kiện dừng và lượng dữ liệu được duyệt**.

Ví dụ, từ dãy số `[2, 4, 7, 8, 10]`, lọc tất cả số chẵn cho `[2, 4, 8, 10]`, còn **chọn tiền tố chẵn liên tiếp** chỉ cho `[2, 4]`. Một thao tác hỏi “bao nhiêu phần tử hợp lệ liên tiếp ở đầu?”; thao tác kia hỏi “những phần tử nào hợp lệ ở bất kỳ vị trí nào?”. Chọn sai sẽ làm thay đổi ý nghĩa nghiệp vụ, dù cả hai đều sử dụng predicate.

Bài này thuộc chương **Biến đổi tập hợp** của module **FUNCTIONAL_PROGRAMMING**. Nội dung gắn với tư duy hàm thuần, dữ liệu bất biến, hàm bậc cao, hợp thành, đệ quy, lazy evaluation và suy luận về side effects. Đồng thời, việc mô hình hóa lỗi và ranh giới dữ liệu sẽ liên hệ tới `Result`, `Option` cũng như những đánh đổi giữa cách viết khai báo và hiệu quả thực thi. Ở đây, “tập hợp” trong tên chương được hiểu theo nghĩa **collection/sequence**: dãy có thứ tự và có thể có phần tử trùng, **không đồng nghĩa với tập toán học không có thứ tự**.

Sau bài học, bạn có thể:

1. Phân biệt rõ **`take`, `drop`, `takeWhile`, `dropWhile`, `filter` và `partition`**.
2. Hiểu số lượng phần tử và điều kiện predicate là **hai kiểu ranh giới khác nhau**.
3. Tự xây `take`/`drop` và `splitAt` với semantics xác định cho 0, dãy rỗng, số lớn hơn độ dài và tham số không hợp lệ.
4. Tự xây `takeWhile`/`dropWhile` và `span`, hiểu điểm cắt là **lần đầu predicate trả false**.
5. Giải thích luật `take(n,xs) ++ drop(n,xs) = xs` khi `n` hợp lệ và thứ tự được giữ nguyên.
6. Dùng `slice` mà không nhầm với `splice`; không vô tình sửa input.
7. Chia dãy thành `chunk` theo kích thước, thành **cửa sổ trượt** hay thành nhóm theo dấu phân cách.
8. Phân biệt dãy **eager Array** và **lazy Iterable/generator**, nhất là với luồng dữ liệu dài hoặc vô hạn.
9. Nhận diện giới hạn của **one-shot iterator**, nguồn I/O và callback có tác dụng phụ.
10. Cân nhắc khi nào tạo nhiều mảng trung gian, khi nào tính biên một lần và khi nào có thể **dừng sớm**.
11. Viết các luật/property tests cho thao tác cắt, tách, ghép, giữ thứ tự và bảo toàn input.
12. Hoàn thành chương trình TypeScript ES2020 minh họa các tổ hợp trên dãy hữu hạn và generator lazy.

> **Ngôn ngữ minh họa:** TypeScript ở chế độ `strict: true`, chạy trên JavaScript ES2020 hoặc mới hơn, không cần thư viện FP bên thứ ba. Các hàm `take`/`drop` trong ví dụ là **helper do chúng ta tự cài**, không phải phương thức có sẵn trên `Array.prototype` ở mọi JS runtime. Các hàm kiểm tra sẽ quy định rõ tham số số nguyên không âm; đừng ngầm đánh đồng hợp đồng này với cách `Array.slice` xử lý chỉ số âm.

## 1. Dãy có thứ tự: tập hợp theo nghĩa sequence, không phải Set

Một `Array<T>` hoặc `Iterable<T>` có thể chứa:

- Những phần tử **theo thứ tự xác định** khi nguồn có hợp đồng thứ tự.
- Các giá trị **trùng nhau**, ví dụ `[1, 1, 2]`.
- Những phần tử có cùng giá trị nhưng khác identity.
- Trên Iterable, nguồn có thể **hữu hạn, vô hạn, chỉ đọc một lần hoặc sinh theo nhu cầu**.

```ts
const sequence = [1, 1, 2, 3];
const uniqueSet = new Set(sequence);

console.log(sequence);               // [1, 1, 2, 3]
console.log([...uniqueSet]);         // [1, 2, 3]
```

`take(3,sequence)` phải có nghĩa **lấy ba vị trí đầu** là `[1,1,2]`, không phải lấy ba giá trị khác nhau. Nếu chuyển dữ liệu sang `Set` trước, ý nghĩa số lượng đã đổi.

### 1.1. Vì sao cần quan tâm thứ tự?

Với lịch sử giao dịch:

```text
[txA, txB, txC, txD, txE]
```

“Lấy ba giao dịch đầu” chỉ có nghĩa ổn định nếu thứ tự của nguồn được **định nghĩa**. Nếu truy vấn database không có `ORDER BY`, việc `take(3)` ở application layer có thể chọn ba mục khác giữa các lần truy vấn.

### 1.2. Mô hình thao tác prefix/suffix

Một dãy `xs` dài `m` và số `n` không âm có thể chia tại biên:

\[
k=\min(n,m).
\]

Sau đó:

\[
take(n,xs)=xs[0..k)
\]

\[
drop(n,xs)=xs[k..m).
\]

Dấu `[a..b)` chỉ đoạn **bao gồm a và không bao gồm b**.

## 2. Bốn câu hỏi khác nhau: chọn, bỏ, cắt và lọc

Từ dãy:

```text
xs = [2, 4, 7, 8, 10]
```

Ta hỏi:

| Ý định | Hàm | Kết quả |
| --- | --- | --- |
| Lấy 2 phần tử đầu | `take(2, xs)` | `[2, 4]` |
| Bỏ 2 phần tử đầu | `drop(2, xs)` | `[7, 8, 10]` |
| Lấy tiền tố liên tiếp còn chẵn | `takeWhile(even, xs)` | `[2, 4]` |
| Bỏ tiền tố liên tiếp còn chẵn | `dropWhile(even, xs)` | `[7, 8, 10]` |
| Lấy mọi số chẵn trong cả dãy | `filter(even, xs)` | `[2, 4, 8, 10]` |
| Bỏ mọi số chẵn trong cả dãy | `filter(notEven, xs)` | `[7]` |

**Điểm mấu chốt:** `takeWhile` và `dropWhile` tìm **một ranh giới duy nhất từ đầu dãy**. Sau khi gặp `7`, `takeWhile(even)` đã kết thúc; nó không tiếp tục “nhặt” số `8` phía sau.

### 2.1. Theo số lượng: không cần predicate

`take(3,xs)` chỉ phụ thuộc số `3` và thứ tự dãy. Với array có random access, ta thường không cần xem nội dung phần tử để xác định ranh giới.

### 2.2. Theo điều kiện: cần predicate

`takeWhile(p,xs)` xét `p` lần lượt từ đầu đến lần đầu sai. Với predicate thuần, ta có thể suy luận về **tiền tố dài nhất** thỏa điều kiện.

### 2.3. Chọn toàn cục khác chọn liên tiếp

`filter(p,xs)` là phép **lựa chọn theo từng phần tử**. Nó có thể giữ phần tử ở cuối ngay cả khi nhiều phần tử trước đó không thỏa. Vì thế, “lọc các giao dịch đang thành công” và “lấy liên tiếp các giao dịch thành công cho đến lỗi đầu tiên” thường là hai yêu cầu nghiệp vụ khác nhau.

## 3. `take`: lấy đúng tối đa N phần tử đầu

Ta định nghĩa:

```ts
function take<T>(
  values: readonly T[],
  count: number
): T[] {
  assertCount(count);
  return values.slice(0, count);
}
```

Hàm `assertCount` sẽ được định nghĩa ở phần 4. Với `count` là số nguyên không âm, `slice(0,count)` trả **mảng mới** từ đầu đến trước vị trí `count`.

```ts
take([10, 20, 30, 40], 2); // [10, 20]
take([10, 20, 30, 40], 0); // []
take([10, 20, 30, 40], 8); // [10, 20, 30, 40]
take([], 3);               // []
```

### 3.1. Quy tắc biên

Nếu `count > length`, ta chọn **toàn bộ dãy**. Không nên tự sinh các phần tử `undefined` để lấp số lượng còn thiếu, vì `take` có nghĩa **chọn phần tử đang có**, không phải pad.

### 3.2. Thứ tự và phần tử trùng được giữ nguyên

```ts
take(["A", "A", "B"], 2); // ["A", "A"]
```

Không sắp xếp, không deduplicate và không thay thế các giá trị bị chọn.

### 3.3. Trả mảng mới không có nghĩa deep copy

```ts
const item = { id: "X" };
const input = [item];
const chosen = take(input, 1);

console.log(chosen !== input); // true
console.log(chosen[0] === item); // true
```

Mảng mới vẫn chứa **tham chiếu tới các object gốc**. Nếu các object đó mutable, một alias bên ngoài vẫn có thể thay đổi nội dung nhìn thấy ở `chosen`.

## 4. Hợp đồng tham số: `count` không âm, nguyên và an toàn

Khi tự thiết kế `take`/`drop`, phải chọn chính sách với các đầu vào như `-1`, `1.5`, `NaN` và `Infinity`.

Bài dùng hợp đồng **từ chối count không phải số nguyên an toàn không âm**:

```ts
function assertCount(count: number): void {
  if (!Number.isSafeInteger(count) || count < 0) {
    throw new RangeError(
      "count phải là số nguyên an toàn không âm"
    );
  }
}
```

Có hai lý do:

1. Hàm helper có **ngữ nghĩa dễ dự đoán**: số lượng phần tử là một số tự nhiên.
2. Nó không vô tình kế thừa cách JavaScript chuẩn hóa chỉ số âm, phân số, `NaN` hoặc `Infinity` trong API `slice`.

### 4.1. Có thể chọn chính sách clamp không?

Một thư viện khác có thể định nghĩa `take(-3,xs)=[]`. Đây là một **lựa chọn contract khác**, không đương nhiên sai. Nhưng phải giữ nhất quán giữa `take`, `drop`, `splitAt` và các luật được công bố.

Trong bài này:
- `count=0`: hợp lệ.
- `count=1,2,...`: hợp lệ khi là số nguyên an toàn.
- `count>length`: hợp lệ, clamp ở độ dài.
- `count<0`, `NaN`, `Infinity`, số thập phân: **throw `RangeError`**.

### 4.2. Lỗi đầu vào nghiệp vụ có thể biểu diễn bằng Result

Với dữ liệu trang lấy từ query string, có thể dùng:

```ts
type Result<T, E> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; error: E }>;

function parseCount(raw: string): Result<number, "INVALID_COUNT"> {
  if (!/^(0|[1-9]\d*)$/.test(raw)) {
    return { ok: false, error: "INVALID_COUNT" };
  }

  const count = Number(raw);

  return Number.isSafeInteger(count)
    ? { ok: true, value: count }
    : { ok: false, error: "INVALID_COUNT" };
}
```

Tầng boundary chuyển `string/unknown` thành số đã kiểm tra, còn helper thuần dùng contract rõ. Nếu ứng dụng có hạn mức page size, thêm ràng buộc **tối đa** vào parse/validation; `take` không tự giải quyết bảo mật hay phân quyền.

## 5. `drop`: bỏ đúng tối đa N phần tử đầu

```ts
function drop<T>(
  values: readonly T[],
  count: number
): T[] {
  assertCount(count);
  return values.slice(count);
}
```

`drop` bỏ phần đầu và giữ toàn bộ phần còn lại:

```ts
drop(["a", "b", "c", "d"], 2); // ["c", "d"]
drop(["a", "b", "c", "d"], 0); // ["a", "b", "c", "d"]
drop(["a", "b", "c", "d"], 9); // []
drop([], 9);                  // []
```

### 5.1. `drop` không lọc theo giá trị

`drop(2,[2,2,2,3])` cho `[2,3]`. Nó bỏ **hai vị trí đầu**, không bỏ tất cả giá trị bằng `2`.

### 5.2. `drop` và `take` bổ sung nhau

Nếu `n` hợp lệ:

\[
take(n,xs)\mathbin{++}drop(n,xs)=xs,
\]

trong đó `++` là phép nối dãy **giữ thứ tự và số phần tử trùng**.

```ts
const xs = [3, 3, 8, 9];
const joined = [...take(xs, 2), ...drop(xs, 2)];

console.log(joined); // [3, 3, 8, 9]
```

Luật này so **nội dung theo thứ tự**, không đòi kết quả nối phải có cùng array reference với `xs`.

### 5.3. `drop` trên array cần lưu ý allocation

`values.slice(count)` tạo array mới chứa phần tử còn lại: với `m` phần tử, chi phí copy thường tỷ lệ với độ dài output `max(0,m-count)`. Với dãy lớn và chỉ cần duyệt mà không cần giữ mảng mới, có thể dùng **iterator lazy** ở phần sau.

## 6. `splitAt`: cắt một dãy thành hai nửa theo số lượng

Hàm `splitAt` trả một **pair**: tiền tố và phần còn lại.

```ts
type Split<T> = Readonly<{
  prefix: readonly T[];
  rest: readonly T[];
}>;

function splitAt<T>(
  values: readonly T[],
  count: number
): Split<T> {
  assertCount(count);

  return {
    prefix: values.slice(0, count),
    rest: values.slice(count)
  };
}
```

Ví dụ:

```ts
splitAt([10, 20, 30, 40], 2);
// { prefix: [10, 20], rest: [30, 40] }

splitAt([10, 20], 10);
// { prefix: [10, 20], rest: [] }
```

### 6.1. Ưu điểm khi cần cả hai nửa

Nếu logic nghiệp vụ cần cả phần đã xử lý và phần chờ xử lý, `splitAt` thể hiện ý định rõ hơn việc gọi `take` và `drop` riêng rẽ.

### 6.2. Luật cần kiểm tra

Với `n ≥ 0`:

\[
splitAt(n,xs).prefix = take(n,xs)
\]

\[
splitAt(n,xs).rest = drop(n,xs)
\]

và:

\[
|prefix|+|rest|=|xs|.
\]

### 6.3. Nhiều kiểu kết quả đều hợp lệ

Một số ngôn ngữ/thư viện trả tuple `[prefix,rest]`. Bài chọn object có tên trường để tránh nhầm vị trí, nhất là khi một đoạn code dài truyền cả hai nửa qua nhiều hàm.

## 7. `slice`, `splice` và `toSpliced`: đừng nhầm đọc với sửa

Trong JavaScript:

- `array.slice(start,end)`: **trả một array mới**, giữ các phần tử trong đoạn chỉ số.
- `array.splice(start,deleteCount,...)`: **sửa array gốc**, trả các phần tử bị xóa.
- `array.toSpliced(...)`: phiên bản thay đổi theo kiểu copy, tạo array mới khi runtime có hỗ trợ ES2023.

Ví dụ:

```ts
const original = [10, 20, 30, 40];

const picked = original.slice(1, 3);
// picked = [20, 30]
// original = [10, 20, 30, 40]

const changed = [...original];
const removed = changed.splice(1, 2);
// removed = [20, 30]
// changed = [10, 40]
```

### 7.1. End index là exclusive

`xs.slice(1,3)` lấy vị trí `1` và `2`, **không lấy** vị trí `3`. Với mảng zero-based, điều này rất thích hợp để biểu diễn đoạn `[start,end)`.

### 7.2. Chỉ số âm có nghĩa khác count âm

```ts
const xs = [10, 20, 30, 40];

xs.slice(-2);   // [30, 40]: hai phần tử cuối
xs.slice(0, -1);// [10, 20, 30]: trừ phần tử cuối
xs.slice(0, -0);// []: -0 được xử lý như 0
```

Vì vậy, nếu `count` âm mà helper tự truyền vào `slice`, nó có thể chọn **đầu ra bất ngờ** thay vì báo lỗi.

### 7.3. `slice` không deep-copy

`slice` tạo một array mới nhưng giữ cùng reference các phần tử object. Không sửa array gốc **không đồng nghĩa** tạo bản sao sâu hay snapshot độc lập hoàn toàn.

### 7.4. Mảng thưa (sparse array) là ca riêng

```ts
const sparse = Array(3);
sparse[1] = "A";

const copied = sparse.slice();
```

Mảng thưa chứa **lỗ** không giống một mảng dense có giá trị `undefined` tường minh. `slice` bảo toàn tính thưa ở nhiều vị trí; `for...of` và `filter` lại có semantics khác nhau với các vị trí trống. **Các luật về “dãy phần tử” trong bài áp dụng trực tiếp cho dense arrays hoặc Iterables có semantics đã xác định.** Nếu đầu vào sparse, cần quyết định chính sách chuẩn hóa trước.

## 8. `takeWhile`: lấy tiền tố dài nhất thỏa predicate

Định nghĩa từ dãy `xs` và điều kiện `p`:

> `takeWhile(p,xs)` trả **tiền tố liên tiếp dài nhất** sao cho **mọi** phần tử của tiền tố thỏa `p`. Nó dừng trước phần tử đầu tiên làm `p` sai.

```ts
type Predicate<T> = (value: T) => boolean;

function takeWhile<T>(
  values: readonly T[],
  predicate: Predicate<T>
): T[] {
  const result: T[] = [];

  for (const value of values) {
    if (!predicate(value)) {
      break;
    }

    result.push(value);
  }

  return result;
}
```

Ví dụ:

```ts
const values = [2, 4, 7, 8, 10];

takeWhile(values, x => x % 2 === 0);
// [2, 4]
```

### 8.1. Điều kiện sai ngay đầu dãy

```ts
takeWhile([7, 2, 4], x => x % 2 === 0);
// []
```

Phần tử đầu `7` không thỏa, nên tiền tố hợp lệ rỗng. Hàm **không** tiếp tục tìm `2` hoặc `4`.

### 8.2. Điều kiện đúng trên toàn dãy

```ts
takeWhile([2, 4, 6], x => x % 2 === 0);
// [2, 4, 6]
```

Nó cần xét các phần tử để biết chưa từng gặp điểm dừng.

### 8.3. Predicate được gọi đến phần tử sai đầu tiên

Với `[2,4,7,8]` và `even`, thứ tự xét là `2,4,7`; `8` **không được xét**. Nếu predicate ghi log hoặc increment counter, số lần gọi khác với `filter`. Vì vậy, callback nghiệp vụ nên **thuần** nếu muốn suy luận và refactor an toàn.

## 9. `dropWhile`: bỏ tiền tố liên tiếp thỏa predicate

`dropWhile` bỏ phần đầu **trong lúc điều kiện còn đúng** rồi trả **toàn bộ phần còn lại**, kể cả những mục sau này lại thỏa điều kiện.

```ts
function dropWhile<T>(
  values: readonly T[],
  predicate: Predicate<T>
): T[] {
  let boundary = 0;

  while (
    boundary < values.length
    && predicate(values[boundary] as T)
  ) {
    boundary++;
  }

  return values.slice(boundary);
}
```

Với những array dense, đoạn trên tăng `boundary` cho đến phần tử đầu không thỏa; sau đó copy hậu tố.

```ts
dropWhile([2, 4, 7, 8, 10], x => x % 2 === 0);
// [7, 8, 10]
```

### 9.1. Vì sao `filter(x => !p(x))` không tương đương?

```ts
const values = [2, 4, 7, 8, 10];

values.filter(x => x % 2 !== 0);
// [7]
```

Lọc toàn cục bỏ `8` và `10`; `dropWhile` giữ chúng vì đã vượt qua điểm cắt tại `7`.

### 9.2. Hai biên đặc biệt

```ts
dropWhile([7, 2, 4], x => x % 2 === 0);
// [7, 2, 4]: điều kiện sai ngay đầu.

dropWhile([2, 4, 6], x => x % 2 === 0);
// []: điều kiện luôn đúng.
```

### 9.3. Đừng yêu cầu callback đúng một số lần cố định

Một implementation có thể tìm biên bằng `while` hoặc `findIndex`. Với callback có side effects, việc chuyển implementation có thể đổi thứ tự/lượt gọi khi xử lý sparse arrays, lỗi hoặc tối ưu hóa. Một contract tốt tập trung vào **kết quả theo giá trị**, đồng thời chỉ nêu về short-circuit khi đó là semantics API muốn bảo đảm.

## 10. `span`: tìm điểm cắt theo điều kiện một lần

Khi cần cả hai phần:

\[
span(p,xs)=(takeWhile(p,xs),dropWhile(p,xs)).
\]

Ta không nhất thiết phải gọi hai hàm riêng rồi đánh giá predicate lặp lại trên cùng tiền tố. Dùng một vòng tìm **boundary**:

```ts
function span<T>(
  values: readonly T[],
  predicate: Predicate<T>
): Split<T> {
  let boundary = 0;

  while (boundary < values.length) {
    const value = values[boundary] as T;

    if (!predicate(value)) {
      break;
    }

    boundary++;
  }

  return {
    prefix: values.slice(0, boundary),
    rest: values.slice(boundary)
  };
}
```

```ts
span([2, 4, 7, 8, 10], x => x % 2 === 0);

// {
//   prefix: [2, 4],
//   rest: [7, 8, 10]
// }
```

### 10.1. Luật phân hoạch theo một biên

Với predicate thuần, array dense và tham chiếu ổn định:

\[
span(p,xs).prefix\mathbin{++}span(p,xs).rest=xs.
\]

Ngoài ra, tất cả phần tử trong `prefix` thỏa `p` và **nếu `rest` không rỗng, phần tử đầu của `rest` không thỏa `p`**.

### 10.2. Một lần tìm boundary

Nếu có `k` phần tử đầu thỏa và phần tử thứ `k+1` không thỏa, `span` thường gọi predicate đúng `k+1` lần để tìm biên, rồi dùng `slice` copy hai đoạn. Nếu cả dãy thỏa, gọi `p` `length` lần. Với callback đắt, tìm biên một lần có thể hữu ích.

### 10.3. Khi nào tách thành `takeWhile` và `dropWhile`?

Khi chỉ cần tiền tố hoặc chỉ cần hậu tố, dùng hàm tương ứng để biểu đạt ý định. Khi cần cả hai, `span` giúp tránh xét điều kiện hai lần và bảo đảm cả hai đoạn dùng **cùng một lần đánh giá điểm cắt**. Điều này đặc biệt quan trọng khi callback không thuần, dù giải pháp tốt hơn vẫn là làm predicate thuần nếu có thể.

## 11. `breakAt`: cắt **trước khi** gặp phần tử thỏa điều kiện

Nếu `span(p,xs)` dừng khi `p` **sai**, thì `breakAt(p,xs)` dừng khi `p` **đúng**:

```ts
function breakAt<T>(
  values: readonly T[],
  stopWhen: Predicate<T>
): Split<T> {
  return span(values, x => !stopWhen(x));
}
```

Ví dụ dữ liệu có dấu chấm dứt `0`:

```ts
breakAt([3, 5, 7, 0, 9], x => x === 0);

// {
//   prefix: [3, 5, 7],
//   rest: [0, 9]
// }
```

### 11.1. Phần tử kích hoạt ranh giới nằm ở đâu?

Trong định nghĩa trên, phần tử `0` **nằm ở `rest`**. Điều này khác với một hàm `takeUntilInclusive` có thể **bao gồm** phần tử dừng trong tiền tố.

### 11.2. Chọn semantics inclusive hay exclusive có chủ đích

Nếu yêu cầu “đọc đến trước ký hiệu END”, cách `breakAt` hợp lý. Nếu yêu cầu “lấy cả bản ghi kết thúc phiên”, có thể dùng một hàm inclusive riêng. Không nên thay đổi âm thầm chỉ bằng một câu chú thích.

### 11.3. Điều kiện dừng không xuất hiện

Nếu không có phần tử nào thỏa `stopWhen`, toàn bộ dãy nằm trong `prefix` và `rest` rỗng. Đây là trường hợp hợp lệ nếu nghiệp vụ cho phép “không thấy delimiter”. Nếu delimiter là bắt buộc, một **validator/Result** bên ngoài cần phát lỗi thay vì mặc định chấp nhận.

## 12. `filter` và `partition`: chọn theo điều kiện trên toàn dãy

`filter` kiểm tra **từng phần tử** thay vì dừng ở một biên.

```ts
const values = [2, 4, 7, 8, 10];

const even = values.filter(x => x % 2 === 0);
// [2, 4, 8, 10]
```

Nếu muốn chia thành hai nhóm **thỏa/không thỏa** mà vẫn giữ thứ tự nội bộ, dùng `partition`:

```ts
function partition<T>(
  values: readonly T[],
  predicate: Predicate<T>
): Readonly<{
  accepted: readonly T[];
  rejected: readonly T[];
}> {
  const accepted: T[] = [];
  const rejected: T[] = [];

  for (const value of values) {
    if (predicate(value)) {
      accepted.push(value);
    } else {
      rejected.push(value);
    }
  }

  return { accepted, rejected };
}
```

```ts
partition([2, 4, 7, 8, 10], x => x % 2 === 0);

// {
//   accepted: [2, 4, 8, 10],
//   rejected: [7]
// }
```

### 12.1. `partition` không tương đương `span`

`span` cắt tại **một vị trí** rồi giữ nguyên thứ tự toàn dãy qua phép nối `prefix ++ rest`.

`partition` chia theo **hai nhóm giá trị**. Nếu ghép `accepted ++ rejected`, thứ tự tổng thể thường **khác input**, dù thứ tự trong mỗi nhóm vẫn được bảo toàn.

### 12.2. Luật của partition

Khi predicate là boolean thuần, mỗi phần tử được đưa vào **đúng một trong hai nhóm**:

\[
|accepted|+|rejected|=|xs|.
\]

`accepted` có cùng các phần tử theo cùng thứ tự với `filter(p,xs)`, còn `rejected` tương đương `filter(\neg p,xs)`.

### 12.3. `partition` khác validation

“Không thỏa predicate lọc” chưa hẳn là **dữ liệu sai**. Ví dụ mặt hàng hợp lệ nhưng hết hàng có thể nằm trong `rejected` khi lọc theo `available`; dòng có giá âm nên được báo lỗi ở tầng validation, không âm thầm ghép cùng hàng “hết hàng”.

## 13. Lấy hoặc bỏ phần tử cuối: `takeRight` và `dropRight`

Dãy hữu hạn có thể chọn từ **cuối** mà không đảo toàn bộ:

```ts
function takeRight<T>(
  values: readonly T[],
  count: number
): T[] {
  assertCount(count);

  const boundary = Math.max(0, values.length - count);
  return values.slice(boundary);
}

function dropRight<T>(
  values: readonly T[],
  count: number
): T[] {
  assertCount(count);

  const boundary = Math.max(0, values.length - count);
  return values.slice(0, boundary);
}
```

```ts
takeRight([10, 20, 30, 40], 2); // [30, 40]
dropRight([10, 20, 30, 40], 2); // [10, 20]
takeRight([10, 20], 0);        // []
dropRight([10, 20], 0);        // [10, 20]
```

### 13.1. Bẫy `slice(-count)` khi `count=0`

```ts
const xs = [10, 20, 30];

xs.slice(-0); // [10, 20, 30], KHÔNG phải [].
```

Nếu muốn `takeRight(xs,0)=[]`, phải xử lý `0` rõ hoặc dùng công thức `slice(length-count)` như trên.

### 13.2. Với luồng vô hạn, “phần tử cuối” có thể không có nghĩa

`takeRight` trên một array hữu hạn rất rõ. Với một Iterable vô hạn, không có “N phần tử cuối” đã xác định khi stream không kết thúc. Một hàm như `takeRightFromIterable` có thể cần **tiêu thụ hết nguồn** và giữ bộ đệm N phần tử, nên không phù hợp với nguồn vô hạn hoặc nguồn thiếu termination policy.

### 13.3. Lấy trang mới nhất chưa chắc là lấy phần tử cuối

Nếu danh sách chưa có thứ tự thời gian xác định, `takeRight(10)` chỉ lấy **mười vị trí cuối**, không bảo đảm là mười sự kiện gần đây nhất. Muốn “mới nhất” cần order/selection đúng trước khi take.

## 14. `chunk`: cắt dãy thành các nhóm kích thước cố định

Hàm `chunk(xs,size)` thường chia dãy từ trái sang phải thành các đoạn **không chồng lấn**. Mỗi đoạn đầy có `size` phần tử; đoạn cuối có thể ngắn hơn.

```ts
function assertPositiveSize(size: number): void {
  if (!Number.isSafeInteger(size) || size <= 0) {
    throw new RangeError(
      "size phải là số nguyên an toàn dương"
    );
  }
}

function chunk<T>(
  values: readonly T[],
  size: number
): T[][] {
  assertPositiveSize(size);

  const groups: T[][] = [];

  for (let start = 0; start < values.length; start += size) {
    groups.push(values.slice(start, start + size));
  }

  return groups;
}
```

```ts
chunk([1, 2, 3, 4, 5], 2);
// [[1, 2], [3, 4], [5]]

chunk([], 2);
// []
```

### 14.1. Vì sao `size=0` phải bị từ chối?

Với `for (start += size)`, `size=0` làm `start` không tăng, tạo vòng lặp vô hạn. Kích thước âm cũng không hợp lệ với chính sách chunk tiến về cuối.

### 14.2. Trường hợp đoạn cuối không đầy

Bài chọn **giữ đoạn cuối**, dù ngắn hơn. Một API khác có thể bỏ đoạn lẻ hoặc pad để đủ size; đó là những thao tác khác, cần đặt tên `chunkExact`, `chunkPadded` hoặc tham số policy riêng.

### 14.3. Tổng số phần tử được bảo toàn

Với size dương và array dense:

\[
flatten(chunk(xs,size))=xs.
\]

Và số nhóm khi `xs` không rỗng:

\[
\left\lceil\frac{|xs|}{size}\right\rceil.
\]

Với `xs=[]`, số nhóm là 0.

### 14.4. Chunk có thể hữu ích nhưng không phải transaction

Cắt một batch thành các nhóm 100 mục giúp giới hạn số item/request. Tuy nhiên, việc commit từng nhóm, retry, idempotency và rollback vẫn là quyết định của **imperative shell**, không tự được xử lý bởi `chunk` thuần.

## 15. Cửa sổ trượt: `windows` không giống `chunk`

Một **sliding window** dài `size` di chuyển theo bước `step`. Các cửa sổ có thể **chồng lấn**.

```ts
function windows<T>(
  values: readonly T[],
  size: number,
  step: number = 1
): T[][] {
  assertPositiveSize(size);
  assertPositiveSize(step);

  const result: T[][] = [];

  for (
    let start = 0;
    start + size <= values.length;
    start += step
  ) {
    result.push(values.slice(start, start + size));
  }

  return result;
}
```

```ts
windows([1, 2, 3, 4, 5], 3);
// [[1, 2, 3], [2, 3, 4], [3, 4, 5]]

windows([1, 2, 3, 4, 5], 3, 2);
// [[1, 2, 3], [3, 4, 5]]

windows([1, 2], 3);
// []
```

### 15.1. Bài chọn **chỉ cửa sổ đầy**

Hàm chỉ thêm window khi `start + size <= length`. Với dãy ngắn hơn `size`, kết quả rỗng. Nếu cần cửa sổ cuối không đầy, phải **thiết kế API khác** và test rõ số lượng phần tử.

### 15.2. Đếm cửa sổ

Với `m = |xs| ≥ size`:

\[
count = \left\lfloor\frac{m-size}{step}\right\rfloor+1.
\]

Nếu `m < size`, số cửa sổ bằng 0.

### 15.3. Chi phí bộ nhớ

Mỗi cửa sổ là một array mới có `size` phần tử. Nếu tạo tất cả cửa sổ đầy và chồng lấn mạnh, tổng số reference được copy có thể là **O(size × số cửa sổ)**. Với input rất lớn, một giải pháp lazy hoặc rolling-buffer có thể dùng ít peak memory hơn.

### 15.4. Ứng dụng

- Tính trung bình trượt theo `k` phiên đo.
- Kiểm tra mẫu xuất hiện trong `k` sự kiện liên tiếp.
- Phân tích n-gram từ token sequence.
- Gom ngữ cảnh trước/sau một sự kiện.

Nhưng cần xác định dữ liệu có thứ tự và timestamp ổn định. Một window trên mảng chứa dữ liệu out-of-order có thể không phù hợp với “cửa sổ thời gian” thực.

## 16. Cắt theo dấu phân cách: `splitWhen` và quy tắc giữ/bỏ delimiter

Không phải lúc nào điểm cắt cũng được xác định bằng một **số lượng cố định** hay chỉ **một lần xuất hiện đầu tiên**. Có những dãy chứa nhiều dấu phân cách, cần chia thành nhiều đoạn.

Ví dụ, `0` đánh dấu kết thúc một nhóm:

```text
[1, 2, 0, 3, 0, 4, 5]
           ↑     ↑
     delimiter delimiter
```

Ta muốn:

```text
[[1, 2], [3], [4, 5]]
```

### 16.1. Một hợp đồng rõ cho `splitWhen`

Trong bài, `splitWhen(xs,isSeparator)` có quy tắc:

- Mọi phần tử làm `isSeparator(value)` đúng là **delimiter** và **không xuất hiện** trong các đoạn kết quả.
- Các phần tử khác giữ nguyên thứ tự và giá trị.
- Mỗi delimiter tạo **một ranh giới**, vì vậy hai delimiter liên tiếp tạo một đoạn rỗng.
- Nếu input bắt đầu hoặc kết thúc bằng delimiter, ta **giữ đoạn rỗng** ở đầu hoặc cuối.
- Với input rỗng, kết quả là **một đoạn rỗng `[[]]`**.

Một triển khai:

```ts
function splitWhen<T>(
  values: readonly T[],
  isSeparator: (value: T) => boolean
): T[][] {
  const groups: T[][] = [];
  let current: T[] = [];

  for (const value of values) {
    if (isSeparator(value)) {
      groups.push(current);
      current = [];
    } else {
      current.push(value);
    }
  }

  groups.push(current);
  return groups;
}
```

```ts
splitWhen([1, 2, 0, 3, 0, 4, 5], x => x === 0);
// [[1, 2], [3], [4, 5]]

splitWhen([0, 1, 0, 0], x => x === 0);
// [[], [1], [], []]

splitWhen([], x => x === 0);
// [[]]
```

### 16.2. Vì sao giữ đoạn rỗng?

Với định dạng nhiều trường phân cách bằng ký tự, hai delimiter liên tiếp có thể đại diện **một trường trống cần được ghi nhận**. Nếu mặc định bỏ đoạn rỗng, ta có thể làm mất số lượng cột, vị trí dữ liệu hoặc thông tin “thiếu giá trị”.

Tuy nhiên, một use case xử lý từ có thể muốn bỏ phần rỗng. Khi đó nên đặt tên policy như `splitWhen(...).filter(segment => segment.length > 0)`, với ý nghĩa **thay đổi semantics có chủ đích**.

### 16.3. Delimiter bị bỏ: tính bảo toàn thay đổi

Không có luật `flatten(splitWhen(xs,p)) == xs` nếu có delimiter, vì các phần tử phân cách bị loại. Luật phù hợp hơn:

\[
flatten(splitWhen(xs,p)) = filter(x\mapsto \neg p(x),xs)
\]

với predicate thuần trên array dense.

### 16.4. Đừng dùng `splitWhen` đơn giản để parse CSV tổng quát

CSV có dấu phân cách nằm trong trường được quote, escaped quotes và newline trong quote. Một phép chia chỉ dựa vào ký tự `','` **không hiểu trạng thái parser**; dùng parser CSV đúng chuẩn khi nhập dữ liệu thực.

## 17. Nhóm các phần tử liền kề theo khóa: `groupAdjacentBy`

Đôi khi ranh giới không phải dấu phân cách riêng, mà là **sự thay đổi giá trị của một phép chiếu**.

Ví dụ các sự kiện đã được sắp theo trạng thái:

```text
[OPEN, OPEN, PAID, PAID, OPEN]
```

Ta muốn chia thành **ba runs liên tiếp**:

```text
[[OPEN, OPEN], [PAID, PAID], [OPEN]]
```

Chú ý hai nhóm `OPEN` không được tự gộp lại vì giữa chúng có `PAID`.

### 17.1. Code minh họa

```ts
function groupAdjacentBy<T, K>(
  values: readonly T[],
  keyOf: (value: T) => K,
  sameKey: (a: K, b: K) => boolean = Object.is
): T[][] {
  const groups: T[][] = [];

  let current: T[] = [];
  let previousKey: K | undefined;
  let hasPrevious = false;

  for (const value of values) {
    const key = keyOf(value);

    if (hasPrevious && !sameKey(previousKey as K, key)) {
      groups.push(current);
      current = [];
    }

    current.push(value);
    previousKey = key;
    hasPrevious = true;
  }

  if (hasPrevious) groups.push(current);
  return groups;
}
```

```ts
groupAdjacentBy(
  ["OPEN", "OPEN", "PAID", "PAID", "OPEN"],
  value => value
);
// [["OPEN","OPEN"],["PAID","PAID"],["OPEN"]]
```

Ở đây `hasPrevious` phân biệt “chưa có khóa” với một khóa thực sự có giá trị `undefined`. Đừng chỉ dùng `previousKey === undefined` làm tín hiệu nhóm đầu nếu `undefined` có thể là một khóa hợp lệ.

### 17.2. `groupAdjacentBy` khác `groupBy` toàn cục

Một `groupBy` tổng quát có thể gom **mọi** item có khóa `OPEN` vào cùng nhóm bất kể vị trí. `groupAdjacentBy` chỉ gom **đoạn liền kề**. Nếu mục tiêu là “chia phiên liên tục theo người dùng” thì ranh giới vị trí rất quan trọng.

### 17.3. Một phép chiếu có hiệu ứng làm kết quả khó tin cậy

Nếu `keyOf` đọc mutable cache hoặc đồng hồ, hai item có cùng giá trị có thể bị chia khác nhau ở các lần chạy. Hãy dùng phép chiếu thuần và snapshot dữ liệu nếu cần các đoạn ổn định.

## 18. Ứng dụng thực tế: cắt theo thứ tự, số lượng và ranh giới nghiệp vụ

### 18.1. Phân trang danh sách đã có thứ tự

Ví dụ đã có dữ liệu:

```ts
type Event = Readonly<{
  id: string;
  createdAt: number;
}>;

const sortedEvents: readonly Event[] = [
  // Đã sắp theo createdAt và ID với tie-break.
];

function page<T>(
  values: readonly T[],
  offset: number,
  limit: number
): T[] {
  assertCount(offset);
  assertCount(limit);

  return take(drop(values, offset), limit);
}
```

Một trang dựa trên **offset + limit** có semantics rõ, nhưng:

- `take` không tự đảm bảo thứ tự nguồn.
- Offset pagination trên tập dữ liệu đang thay đổi có thể **bị trùng/thiếu mục giữa các trang**.
- Với nguồn cực lớn, tạo mảng trung gian bằng `drop` rồi `take` có thể cấp phát không cần thiết; `values.slice(offset, offset + limit)` (sau khi kiểm tra tổng chỉ số) hoặc query ở database thường phù hợp hơn.
- Database pagination cần `ORDER BY` ổn định, cursor/keyset pagination trong các trường hợp yêu cầu nhất quán hơn.
- `limit` cần một **giới hạn hệ thống** ở boundary; không phải user gửi 2 tỷ thì cứ đọc 2 tỷ.

### 18.2. Lấy sự kiện đến trước lỗi đầu tiên

```ts
type JobResult =
  | Readonly<{ tag: "ok"; value: number }>
  | Readonly<{ tag: "error"; message: string }>;

const prefix = takeWhile(results, r => r.tag === "ok");
```

Nếu yêu cầu “dừng xử lý ngay khi lỗi đầu tiên xảy ra”, `takeWhile` đúng với một danh sách **kết quả đã có thứ tự**. Cần phân biệt nó với việc **thực thi** các job: nếu toàn bộ job đã chạy và tạo mảng `results`, `takeWhile` chỉ cắt **kết quả**, không thể hoàn tác những job trước đó.

Để thực sự không chạy các job sau lỗi đầu tiên, cần một **pipeline lazy/sequential**, hoặc một vòng lặp điều phối có policy lỗi.

### 18.3. Gói request theo batch

```ts
const batches = chunk(items, 100);
```

Chia batch là biến đổi dữ liệu thuần. Gửi mỗi batch ra network là **side effect** nằm ở shell; cần xử lý concurrency limit, retry, timeout, partial failure và idempotency.

### 18.4. Kiểm tra một cửa sổ liên tiếp

Nếu phát hiện “ba tín hiệu xấu liên tiếp”:

```ts
const badTriples = windows(signals, 3).filter(
  group => group.every(isBadSignal)
);
```

Cách này rõ ràng trên dãy nhỏ. Với hàng triệu phần tử, tạo **mọi** cửa sổ có thể lãng phí memory; cân nhắc rolling counter hoặc generator chỉ phát một window mỗi lần.

### 18.5. Lấy những phần tử sau một sentinel

```ts
const { rest } = breakAt(lines, x => x === "START");

// rest chứa chính "START", nếu có.
const afterStart = rest.length > 0
  ? rest.slice(1)
  : [];
```

Nếu "START" là bắt buộc, chỉ kiểm tra `rest.length` không đủ khi dãy trống hoặc khi sentinel là loại giá trị khác; dùng một API trả `Result` hoặc tìm vị trí delimiter một cách tường minh để phân biệt không tìm thấy.

## 19. Những luật đại số giúp kiểm chứng thao tác cắt

Lập trình hàm giúp chúng ta viết **các phương trình có thể kiểm tra bằng property-based tests** thay vì chỉ kiểm tra vài ví dụ cố định. Các luật dưới đây giả định:

- `xs` là dãy hữu hạn, dense và giữ thứ tự.
- `a`, `b`, `n` là số nguyên không âm trong miền an toàn.
- Predicate là **thuần, không ném exception**, dữ liệu không bị sửa giữa các phép tính.
- Ký hiệu `≈` nói đến **bằng nhau theo nội dung và thứ tự**, không phải cùng array reference.

### 19.1. Luật ghép `take` và `drop`

\[
take(n,xs) \mathbin{++} drop(n,xs) \approx xs.
\]

Cùng với:

\[
|take(n,xs)| = \min(n,|xs|),
\]

\[
|drop(n,xs)| = \max(0,|xs|-n).
\]

Các luật này dùng để bắt lỗi off-by-one.

### 19.2. Lấy nhiều lần

\[
take(a,take(b,xs)) \approx take(\min(a,b),xs).
\]

Ví dụ:

```ts
take(take([1, 2, 3, 4, 5], 4), 2);
// [1, 2]
```

### 19.3. Bỏ nhiều lần

\[
drop(a,drop(b,xs)) \approx drop(a+b,xs)
\]

khi `a+b` vẫn là số nguyên an toàn theo contract. Với dãy hữu hạn, cả hai đều bỏ tối đa `a+b` phần tử đầu.

### 19.4. Chọn sau khi bỏ: một lát cắt

\[
take(a,drop(b,xs)) \approx xs[b..b+a).
\]

Trong thực hành, biểu thức tương ứng `xs.slice(b,b+a)` chỉ an toàn nếu không có overflow chỉ số và input phù hợp với semantics đã nêu.

### 19.5. Span giữ nguyên dãy khi nối

\[
span(p,xs).prefix \mathbin{++} span(p,xs).rest \approx xs.
\]

Mọi phần tử `prefix` phải thỏa `p`; nếu `rest` không rỗng, phần tử đầu của `rest` không thỏa `p`.

### 19.6. Chunk bảo toàn khi làm phẳng

\[
flatten(chunk(xs,size)) \approx xs.
\]

Hàm `flatten` ở đây nối các chunk theo thứ tự; size phải dương.

### 19.7. Partition không giữ nguyên thứ tự sau khi ghép nhóm

`accepted ++ rejected` **không nhất thiết** bằng `xs` theo thứ tự. Property đúng hơn là:
- Mỗi vị trí nguồn được phân vào đúng một nhánh.
- Cả hai nhánh giữ thứ tự tương đối trong chính nhánh đó.
- Tổng số phần tử bằng số đầu vào.
- Các phần tử `accepted` thỏa `p`; các phần tử `rejected` không thỏa.

### 19.8. Các luật có thể sai khi predicate có side effects

Nếu `p` trả true ở lần gọi đầu và false ở lần gọi sau, `takeWhile(p,xs)` và `dropWhile(p,xs)` khi gọi độc lập có thể xác định **hai ranh giới khác nhau**. Khi đó luật ghép hai kết quả không còn đáng tin. Điều này lý giải vì sao **tính thuần là điều kiện thực tế để áp dụng luật đại số**.

## 20. Dãy eager và lazy: khi nào phần tử được tiêu thụ?

`Array.filter`, `Array.map`, `Array.slice` trong JavaScript thường tạo kết quả **eager** khi gọi. Ngược lại, một `Iterable` có thể sản sinh phần tử **khi consumer yêu cầu** qua `next()`.

### 20.1. Generator tạo dãy vô hạn

```ts
function* countFrom(start: number): Generator<number, void, unknown> {
  let n = start;

  while (true) {
    yield n;
    n++;
  }
}
```

Không thể làm:

```ts
// Không bao giờ hoàn tất trên generator vô hạn:
// const values = Array.from(countFrom(1));
```

Nhưng có thể lấy **5 phần tử đầu** nếu cắt lazy:

```ts
function* takeIterable<T>(
  source: Iterable<T>,
  count: number
): Generator<T, void, unknown> {
  assertCount(count);

  if (count === 0) return;

  let emitted = 0;

  for (const item of source) {
    yield item;
    emitted++;

    if (emitted >= count) return;
  }
}

const firstFive = Array.from(takeIterable(countFrom(1), 5));
// [1, 2, 3, 4, 5]
```

### 20.2. Lazy `drop`

```ts
function* dropIterable<T>(
  source: Iterable<T>,
  count: number
): Generator<T, void, unknown> {
  assertCount(count);
  let dropped = 0;

  for (const item of source) {
    if (dropped < count) {
      dropped++;
      continue;
    }

    yield item;
  }
}

const afterThree = Array.from(
  takeIterable(dropIterable(countFrom(1), 3), 4)
);
// [4, 5, 6, 7]
```

`dropIterable` chỉ bỏ ba phần tử **khi consumer yêu cầu dữ liệu**. Với source vô hạn, nó vẫn tạo một iterable vô hạn; ở đây `takeIterable(...,4)` khiến consumer kết thúc sau bốn phần tử cần thiết.

### 20.3. Lazy `takeWhile`

```ts
function* takeWhileIterable<T>(
  source: Iterable<T>,
  predicate: Predicate<T>
): Generator<T, void, unknown> {
  for (const item of source) {
    if (!predicate(item)) return;
    yield item;
  }
}

const belowFive = Array.from(
  takeWhileIterable(countFrom(1), n => n < 5)
);
// [1, 2, 3, 4]
```

Để xác định điểm dừng, hàm **phải đọc phần tử đầu tiên làm predicate sai** — số `5` trong ví dụ. Phần tử đó đã được **tiêu thụ từ iterator**, dù không nằm trong output.

### 20.4. Lazy `dropWhile`

```ts
function* dropWhileIterable<T>(
  source: Iterable<T>,
  predicate: Predicate<T>
): Generator<T, void, unknown> {
  let dropping = true;

  for (const item of source) {
    if (dropping && predicate(item)) {
      continue;
    }

    dropping = false;
    yield item;
  }
}
```

Khi tìm thấy phần tử đầu tiên **không** thỏa `predicate`, `dropWhileIterable` yield chính phần tử đó và **không gọi predicate cho các phần tử sau**. Đây là khác biệt cốt lõi với `filter(!p)`.

### 20.5. Độ phức tạp và bộ nhớ của lazy slicing

Một iterator generator thường chỉ cần vài biến trạng thái để đại diện phép cắt tại thời điểm chạy. `takeIterable` trên nguồn vô hạn vẫn có thể lấy kết quả hữu hạn nếu `count` hữu hạn. Nhưng **nguồn có thể giữ resource**, closure và buffer riêng; không được suy ra bộ nhớ tổng thể luôn O(1).

## 21. Iterator một lần, hủy nguồn và rủi ro khi tách hai nhánh lazy

Không phải mọi `Iterable<T>` đều có thể **duyệt lại từ đầu**. Ví dụ generator object do hàm `function*` trả về vừa là iterable, vừa giữ một vị trí iteration hiện tại và thường là **one-shot iterator**.

### 21.1. Sai: xem hai phép cắt như hai lần đọc cùng một nguồn

```ts
const source = countFrom(1);

const prefix = takeIterable(source, 3);
const rest = dropIterable(source, 3);

// Không thể mặc định prefix/rest là hai nửa của cùng
// một snapshot: cả hai cùng tiêu thụ một generator.
```

Khi iterate `prefix`, `takeIterable` có thể **đóng source** lúc dừng (do quy tắc iterator closing của `for...of` khi thoát sớm). Ngay cả khi một implementation không đóng, con trỏ của source cũng đã thay đổi. Phần `rest` không thể được coi là “nửa còn lại độc lập” chỉ nhờ dùng cùng object `source`.

### 21.2. Vì sao `splitAtIterable` khó hơn `splitAt(Array)`?

Với array, ta có random access và dễ tạo hai array từ cùng snapshot. Với một luồng chỉ đọc một lần, muốn trả hai nhánh lazy độc lập thường cần:

- **Buffer** giữ dữ liệu đã đọc cho nhánh còn lại.
- **Tee/fork** điều phối hai consumers, với chính sách backpressure.
- Quy định thứ tự consumption.
- Quy tắc đóng nguồn khi một nhánh không được dùng.
- Giới hạn bộ nhớ để không giữ vô hạn khi hai consumers có tốc độ khác nhau.

Vì vậy, không nên giới thiệu một `splitAtIterable` “đơn giản” bằng `[takeIterable(source,n),dropIterable(source,n)]` mà không giải quyết **ownership và state của iterator**.

### 21.3. Trường hợp cần phần prefix và phần còn lại

Nếu nguồn **hữu hạn và cho phép materialize**, cách dễ hiểu:

```ts
const snapshot = Array.from(sourceFinite);
const both = splitAt(snapshot, 3);
```

Nhưng cách này tiêu thụ toàn bộ nguồn và dùng bộ nhớ theo kích thước input; với dữ liệu rất lớn hoặc vô hạn, cần thiết kế streaming/buffering theo nhu cầu thay vì materialize tùy tiện.

### 21.4. Iterator closing

Trong nhiều iterator/generator JavaScript, thoát `for...of` sớm có thể gọi phương thức `return()` của iterator; với generator có `finally`, logic cleanup được thực thi khi iterator được đóng. Khi xây API lazy đọc file/socket, cần hiểu **ai sở hữu resource và ai chịu trách nhiệm gọi `return`/cancel**.

Không nên chỉ xem generator là một array rẻ tiền; nó có **thời điểm thực thi và vòng đời tài nguyên**.

## 22. Dữ liệu bất đồng bộ: `AsyncIterable` và giới hạn của callback `async`

Nếu phần tử đến từ network, file hoặc stream bất đồng bộ, có thể dùng `AsyncIterable<T>`. Một trình cắt theo số lượng:

```ts
async function* takeAsync<T>(
  source: AsyncIterable<T>,
  count: number
): AsyncGenerator<T, void, unknown> {
  assertCount(count);

  if (count === 0) return;

  let emitted = 0;

  for await (const item of source) {
    yield item;
    emitted++;

    if (emitted >= count) return;
  }
}
```

### 22.1. `async filter` không tự đợi Promise

```ts
// Sai: Array.filter không await kết quả Promise<boolean>.
const wrong = records.filter(async record =>
  await isAllowed(record)
);
```

Một `Promise` là object truthy, nên kết quả không diễn đạt điều kiện bất đồng bộ mong muốn. Nếu số bản ghi hữu hạn và khối lượng có thể kiểm soát:

```ts
const decisions = await Promise.all(
  records.map(record => isAllowed(record))
);

const chosen = records.filter((_, i) => decisions[i]);
```

Cần lưu ý `Promise.all` có thể khởi chạy nhiều tác vụ cùng lúc, không tự giới hạn concurrency, và không tự cancel các tác vụ đã khởi chạy khi một Promise reject.

### 22.2. Lọc theo điều kiện bất đồng bộ trên stream

Một `takeWhileAsync` cần `await predicate(item)` **tuần tự** đến phần tử không thỏa; thiết kế này khác hẳn dùng `Promise.all` đánh giá tất cả item trước khi biết ranh giới.

```ts
async function* takeWhileAsync<T>(
  source: AsyncIterable<T>,
  predicate: (value: T) => Promise<boolean>
): AsyncGenerator<T, void, unknown> {
  for await (const item of source) {
    if (!(await predicate(item))) return;
    yield item;
  }
}
```

Để giữ semantics “dừng trước phần tử đầu tiên không thỏa”, phép xét predicate phải có một **thứ tự logic xác định**.

### 22.3. Cancellation và cleanup

Trong hệ thống production, cần chính sách:
- Timeout và cancellation (ví dụ `AbortSignal`) khi nguồn hỗ trợ.
- Đóng iterator/stream nếu consumer dừng sớm.
- Backpressure khi producer nhanh hơn consumer.
- Retry và idempotency cho thao tác có side effects.
- Xác định một lỗi ở giữa stream có trả partial data hay thất bại toàn bộ.

Những yếu tố này thuộc **imperative shell/stream orchestration**; phép cắt dãy thuần chỉ mô tả logic lựa chọn.

## 23. Hiệu năng: dừng sớm, cấp phát mảng và số lần gọi predicate

Không có một cách triển khai nhanh nhất cho mọi workload. Phải xét **kiểu nguồn** và **đầu ra thật sự cần**.

| Thao tác (array dense dài `m`) | Công việc thường gặp | Cấp phát đầu ra |
| --- | --- | --- |
| `take(n)` | Copy tối đa `min(n,m)` mục | Array mới dài ≤ n |
| `drop(n)` | Copy hậu tố dài `max(0,m-n)` | Array mới |
| `splitAt(n)` | Hai đoạn copy với tổng độ dài m | Hai array mới |
| `takeWhile(p)` | Gọi p đến lần sai đầu, copy tiền tố | Array mới |
| `dropWhile(p)` | Tìm biên rồi copy hậu tố | Array mới |
| `span(p)` | Tìm biên một lần rồi copy cả hai đoạn | Hai array mới |
| `filter(p)` | Xét từng item của array | Array mới, độ dài ≤ m |
| `partition(p)` | Xét từng item và đẩy vào một nhóm | Hai array mới |
| `chunk(size)` | Copy mỗi phần tử vào một chunk | Nhiều array |
| `windows(size,step)` | Copy các cửa sổ, có thể chồng lấn | Có thể lớn nếu nhiều window |
| `takeIterable(n)` | Tiêu thụ tối đa n mục từ nguồn lazy | Không phải tạo array cho đến khi materialize |

### 23.1. Tránh làm việc không cần thiết

Nếu chỉ cần **tìm xem có phần tử thỏa điều kiện**, `some` thường phù hợp hơn tạo toàn bộ `filter`. Nếu cần **phần tử đầu thỏa**, `find` hoặc `findIndex` biểu đạt ý định. Nếu cần **tiền tố đến lỗi đầu**, `takeWhile` phù hợp hơn lọc toàn cục.

### 23.2. Tối ưu phân trang hữu hạn

Đoạn:

```ts
take(drop(values, offset), limit)
```

có thể tạo **hai mảng trung gian**. Nếu nguồn là array dense và `offset`/`limit` đã được validate, dùng một `slice`:

```ts
const start = Math.min(offset, values.length);
const end = Math.min(values.length, start + limit);

const pageItems = values.slice(start, end);
```

Với `start` và `limit` là số nguyên an toàn không âm, phép cộng `start + limit` có thể vượt `Number.MAX_SAFE_INTEGER` về lý thuyết; nếu API yêu cầu chính xác tuyệt đối với chỉ số rất lớn, thêm kiểm tra overflow hoặc tính độ dài giới hạn bằng `Math.min(limit, values.length - start)` trước khi cộng.

### 23.3. Giới hạn số lượng ở boundary

Nếu người dùng gửi `limit=1_000_000_000`, `take` có thể clamp theo length, nhưng truy vấn database/stream có thể tốn tài nguyên lớn. Bảo vệ hệ thống cần:
- Giới hạn page size tối đa.
- Phân quyền dữ liệu trước khi trả.
- Giới hạn thời gian/chi phí request.
- Pagination/cursor đúng hợp đồng.
- Monitoring để phát hiện việc đọc quá nhiều.

### 23.4. Local mutation không nhất thiết là side effect ngoài

`chunk` và `partition` dùng `push` vào array builder cục bộ. Nếu builder không bị leak trong lúc dựng, callback thuần và input ổn định, hàm có thể được xem là **thuần theo giá trị**. Functional Programming không đồng nghĩa “không được dùng `for` hay `push` bất cứ lúc nào”.

### 23.5. Không suy đoán hiệu năng theo số dòng mã

Một lời gọi `values.filter(...).slice(0,10)` ngắn nhưng có thể xét **toàn bộ `values`** trước khi cắt 10 mục. Nếu mục tiêu chỉ là 10 item thỏa đầu tiên, một iterator hoặc vòng lặp với đếm và dừng sớm có thể tiết kiệm đáng kể.

Tuy nhiên, nếu predicate có side effect, thay đổi thứ tự/số lần xét có thể đổi hành vi. **Bảo toàn semantics trước khi tối ưu**.

## 24. Chương trình TypeScript ES2020 hoàn chỉnh

Bài thực hành sau triển khai các API quan trọng **không phụ thuộc thư viện ngoài**, gồm:

- `take`, `drop`, `splitAt` theo số lượng.
- `takeWhile`, `dropWhile`, `span`, `breakAt` theo điều kiện.
- `takeRight` và `dropRight` với `count=0` chính xác.
- `partition`, `chunk`, `windows`, `splitWhen`, `groupAdjacentBy`.
- `takeIterable`, `dropIterable`, `takeWhileIterable`, `dropWhileIterable` cho dữ liệu lazy.
- Các kiểm tra bằng expected độc lập, property ghép tiền tố/hậu tố, không sửa input, dừng sớm và xử lý tham số sai.

Lưu toàn bộ code sau thành `CollectionCutsDemo.ts`, dùng TypeScript `strict: true`, target ES2020 hoặc mới hơn:

```ts
// CollectionCutsDemo.ts — TypeScript ES2020, no libraries.

type Predicate<T> = (value: T) => boolean;

type Split<T> = Readonly<{
  prefix: readonly T[];
  rest: readonly T[];
}>;

function check(
  condition: unknown,
  message: string
): asserts condition {
  if (!condition) throw new Error(message);
}

function sameValues<T>(
  left: readonly T[],
  right: readonly T[]
): boolean {
  return left.length === right.length
    && left.every((value, index) =>
      Object.is(value, right[index])
    );
}

function assertCount(count: number): void {
  if (!Number.isSafeInteger(count) || count < 0) {
    throw new RangeError(
      "count phải là số nguyên an toàn không âm"
    );
  }
}

function assertPositiveSize(size: number): void {
  if (!Number.isSafeInteger(size) || size <= 0) {
    throw new RangeError(
      "size phải là số nguyên an toàn dương"
    );
  }
}

function take<T>(
  values: readonly T[],
  count: number
): T[] {
  assertCount(count);
  return values.slice(0, count);
}

function drop<T>(
  values: readonly T[],
  count: number
): T[] {
  assertCount(count);
  return values.slice(count);
}

function splitAt<T>(
  values: readonly T[],
  count: number
): Split<T> {
  assertCount(count);

  return {
    prefix: values.slice(0, count),
    rest: values.slice(count)
  };
}

function takeWhile<T>(
  values: readonly T[],
  predicate: Predicate<T>
): T[] {
  const output: T[] = [];

  for (const item of values) {
    if (!predicate(item)) break;
    output.push(item);
  }

  return output;
}

function dropWhile<T>(
  values: readonly T[],
  predicate: Predicate<T>
): T[] {
  let boundary = 0;

  while (
    boundary < values.length
    && predicate(values[boundary] as T)
  ) {
    boundary++;
  }

  return values.slice(boundary);
}

function span<T>(
  values: readonly T[],
  predicate: Predicate<T>
): Split<T> {
  let boundary = 0;

  while (
    boundary < values.length
    && predicate(values[boundary] as T)
  ) {
    boundary++;
  }

  return {
    prefix: values.slice(0, boundary),
    rest: values.slice(boundary)
  };
}

function breakAt<T>(
  values: readonly T[],
  stopWhen: Predicate<T>
): Split<T> {
  return span(values, x => !stopWhen(x));
}

function takeRight<T>(
  values: readonly T[],
  count: number
): T[] {
  assertCount(count);

  return values.slice(
    Math.max(0, values.length - count)
  );
}

function dropRight<T>(
  values: readonly T[],
  count: number
): T[] {
  assertCount(count);

  return values.slice(
    0, Math.max(0, values.length - count)
  );
}

function partition<T>(
  values: readonly T[],
  predicate: Predicate<T>
): Readonly<{
  accepted: readonly T[];
  rejected: readonly T[];
}> {
  const accepted: T[] = [];
  const rejected: T[] = [];

  for (const item of values) {
    if (predicate(item)) {
      accepted.push(item);
    } else {
      rejected.push(item);
    }
  }

  return { accepted, rejected };
}

function chunk<T>(
  values: readonly T[],
  size: number
): T[][] {
  assertPositiveSize(size);
  const groups: T[][] = [];

  for (
    let start = 0;
    start < values.length;
    start += size
  ) {
    groups.push(values.slice(start, start + size));
  }

  return groups;
}

function windows<T>(
  values: readonly T[],
  size: number,
  step = 1
): T[][] {
  assertPositiveSize(size);
  assertPositiveSize(step);

  const output: T[][] = [];

  for (
    let start = 0;
    start + size <= values.length;
    start += step
  ) {
    output.push(values.slice(start, start + size));
  }

  return output;
}

function splitWhen<T>(
  values: readonly T[],
  isSeparator: Predicate<T>
): T[][] {
  const groups: T[][] = [];
  let current: T[] = [];

  for (const item of values) {
    if (isSeparator(item)) {
      groups.push(current);
      current = [];
    } else {
      current.push(item);
    }
  }

  groups.push(current);
  return groups;
}

function groupAdjacentBy<T, K>(
  values: readonly T[],
  keyOf: (value: T) => K,
  sameKey: (a: K, b: K) => boolean = Object.is
): T[][] {
  const output: T[][] = [];
  let group: T[] = [];
  let lastKey: K | undefined;
  let hasLast = false;

  for (const item of values) {
    const key = keyOf(item);

    if (hasLast && !sameKey(lastKey as K, key)) {
      output.push(group);
      group = [];
    }

    group.push(item);
    lastKey = key;
    hasLast = true;
  }

  if (hasLast) output.push(group);
  return output;
}

function* takeIterable<T>(
  source: Iterable<T>,
  count: number
): Generator<T, void, unknown> {
  assertCount(count);
  if (count === 0) return;

  let emitted = 0;

  for (const item of source) {
    yield item;
    emitted++;

    if (emitted >= count) return;
  }
}

function* dropIterable<T>(
  source: Iterable<T>,
  count: number
): Generator<T, void, unknown> {
  assertCount(count);
  let dropped = 0;

  for (const item of source) {
    if (dropped < count) {
      dropped++;
      continue;
    }

    yield item;
  }
}

function* takeWhileIterable<T>(
  source: Iterable<T>,
  predicate: Predicate<T>
): Generator<T, void, unknown> {
  for (const item of source) {
    if (!predicate(item)) return;
    yield item;
  }
}

function* dropWhileIterable<T>(
  source: Iterable<T>,
  predicate: Predicate<T>
): Generator<T, void, unknown> {
  let dropping = true;

  for (const item of source) {
    if (dropping && predicate(item)) continue;

    dropping = false;
    yield item;
  }
}

function* countFrom(
  start: number
): Generator<number, void, unknown> {
  let current = start;

  while (true) {
    yield current;
    current++;
  }
}

function throwsRangeError(action: () => unknown): boolean {
  try {
    action();
    return false;
  } catch (error: unknown) {
    return error instanceof RangeError;
  }
}

function runDemo(): void {
  const input = [2, 4, 7, 8, 10];
  const original = [...input];
  const even: Predicate<number> = n => n % 2 === 0;

  check(sameValues(take(input, 2), [2, 4]),
    "take theo count sai");
  check(sameValues(drop(input, 2), [7, 8, 10]),
    "drop theo count sai");
  check(sameValues(take(input, 0), []),
    "take(0) phải rỗng");
  check(sameValues(drop(input, 0), input),
    "drop(0) phải giữ nội dung");
  check(sameValues(take(input, 100), input),
    "take quá length phải clamp");
  check(sameValues(drop(input, 100), []),
    "drop quá length phải rỗng");

  const two = splitAt(input, 2);
  check(sameValues(two.prefix, [2, 4]),
    "splitAt.prefix sai");
  check(sameValues(two.rest, [7, 8, 10]),
    "splitAt.rest sai");

  check(sameValues(takeWhile(input, even), [2, 4]),
    "takeWhile sai");
  check(sameValues(dropWhile(input, even), [7, 8, 10]),
    "dropWhile sai");
  check(sameValues(input.filter(even), [2, 4, 8, 10]),
    "filter toàn cục sai");

  const split = span(input, even);
  check(sameValues(split.prefix, [2, 4]),
    "span.prefix sai");
  check(sameValues(split.rest, [7, 8, 10]),
    "span.rest sai");

  const stopping = breakAt([1, 3, 0, 5], n => n === 0);
  check(sameValues(stopping.prefix, [1, 3]),
    "breakAt.prefix sai");
  check(sameValues(stopping.rest, [0, 5]),
    "breakAt phải giữ delimiter ở rest");

  check(sameValues(takeRight(input, 2), [8, 10]),
    "takeRight sai");
  check(sameValues(dropRight(input, 2), [2, 4, 7]),
    "dropRight sai");
  check(sameValues(takeRight(input, 0), []),
    "takeRight(0) phải rỗng");
  check(sameValues(dropRight(input, 0), input),
    "dropRight(0) sai");

  const halves = partition(input, even);
  check(sameValues(halves.accepted, [2, 4, 8, 10]),
    "partition.accepted sai");
  check(sameValues(halves.rejected, [7]),
    "partition.rejected sai");

  const chunks = chunk([1, 2, 3, 4, 5], 2);
  check(
    JSON.stringify(chunks)
      === JSON.stringify([[1, 2], [3, 4], [5]]),
    "chunk sai hoặc làm mất đoạn cuối"
  );

  const sliding = windows([1, 2, 3, 4, 5], 3, 2);
  check(
    JSON.stringify(sliding)
      === JSON.stringify([[1, 2, 3], [3, 4, 5]]),
    "windows sai"
  );
  check(windows([1, 2], 3).length === 0,
    "Không có full window phải rỗng");

  const segments = splitWhen([0, 1, 0, 0], n => n === 0);
  check(
    JSON.stringify(segments)
      === JSON.stringify([[], [1], [], []]),
    "splitWhen không giữ đoạn rỗng"
  );
  check(JSON.stringify(splitWhen([], n => n === 0))
      === JSON.stringify([[]]),
    "splitWhen([]) theo contract phải là [[]]");

  const runs = groupAdjacentBy(
    ["OPEN", "OPEN", "PAID", "PAID", "OPEN"],
    status => status
  );
  check(
    JSON.stringify(runs) === JSON.stringify([
      ["OPEN", "OPEN"],
      ["PAID", "PAID"],
      ["OPEN"]
    ]),
    "groupAdjacentBy gom sai các đoạn không liền"
  );

  // Dãy lazy có thể là vô hạn; consumer cắt hữu hạn.
  const lazyFive = Array.from(
    takeIterable(countFrom(1), 5)
  );
  check(sameValues(lazyFive, [1, 2, 3, 4, 5]),
    "takeIterable trên source vô hạn sai");

  const lazyAfterDrop = Array.from(
    takeIterable(
      dropIterable(countFrom(1), 5),
      3
    )
  );
  check(sameValues(lazyAfterDrop, [6, 7, 8]),
    "dropIterable + takeIterable sai");

  let generatorStarted = 0;

  function* watched(): Generator<number, void, unknown> {
    generatorStarted++;
    yield 123;
  }

  const zero = Array.from(takeIterable(watched(), 0));
  check(zero.length === 0 && generatorStarted === 0,
    "takeIterable(0) không được kéo nguồn");

  let pulled = 0;

  function* counted(): Generator<number, void, unknown> {
    for (const n of [2, 4, 7, 8]) {
      pulled++;
      yield n;
    }
  }

  const lazyPrefix = Array.from(
    takeWhileIterable(counted(), even)
  );
  check(sameValues(lazyPrefix, [2, 4]),
    "takeWhileIterable sai");
  check(pulled === 3,
    "takeWhile phải đọc mục không thỏa đầu tiên");

  const lazyRest = Array.from(
    dropWhileIterable([2, 4, 7, 8, 10], even)
  );
  check(sameValues(lazyRest, [7, 8, 10]),
    "dropWhileIterable sai");

  // Properties trên nhiều dãy và nhiều count hợp lệ.
  const cases: readonly (readonly number[])[] = [
    [],
    [1],
    [1, 1, 2],
    [2, 4, 7, 8, 10],
    [0, -1, 3, 3, 6, 8]
  ];

  for (const values of cases) {
    for (let n = 0; n <= values.length + 3; n++) {
      const joined = [
        ...take(values, n),
        ...drop(values, n)
      ];

      check(sameValues(joined, values),
        "take ++ drop phải bảo toàn dãy");
      check(
        take(values, n).length === Math.min(n, values.length),
        "take length invariant"
      );
      check(
        drop(values, n).length
          === Math.max(0, values.length - n),
        "drop length invariant"
      );
    }

    const selected = span(values, even);

    check(
      sameValues(
        [...selected.prefix, ...selected.rest],
        values
      ),
      "span phải bảo toàn nội dung qua ghép"
    );
    check(selected.prefix.every(even),
      "Mọi phần tử trong prefix phải thỏa even");
    check(
      selected.rest.length === 0
        || !even(selected.rest[0] as number),
      "rest đầu tiên phải không thỏa even"
    );

    const groups = chunk(values, 2);
    check(sameValues(groups.flat(), values),
      "flatten(chunk) phải trả về dãy gốc");
  }

  check(
    throwsRangeError(() => take(input, -1)),
    "take(-1) phải từ chối"
  );
  check(
    throwsRangeError(() => drop(input, 1.5)),
    "drop(1.5) phải từ chối"
  );
  check(
    throwsRangeError(() => chunk(input, 0)),
    "chunk size 0 phải từ chối"
  );
  check(
    throwsRangeError(() => windows(input, 2, 0)),
    "windows step 0 phải từ chối"
  );
  check(
    throwsRangeError(() => take(input, Infinity)),
    "take(Infinity) phải từ chối"
  );

  check(sameValues(input, original),
    "Biến đổi đã sửa input");

  // Array copy nhưng phần tử object vẫn chia sẻ reference.
  const item = { id: "X" };
  const objects = [item];
  const copy = take(objects, 1);

  check(copy !== objects, "Root array phải khác");
  check(copy[0] === item,
    "slice/take giữ tham chiếu object");

  console.log(
    "PASS: count/predicate cuts, segments, lazy iterables, laws"
  );
  console.log("take(2): " + take(input, 2).join(","));
  console.log(
    "span(even): ["
    + split.prefix.join(",")
    + "] | ["
    + split.rest.join(",")
    + "]"
  );
  console.log("chunk(2): " + JSON.stringify(chunks));
  console.log("lazy after drop(5): "
    + lazyAfterDrop.join(","));
}

runDemo();
```

### 24.1. Cách chạy chương trình

Sau khi cài TypeScript compiler và Node.js tương thích, có thể biên dịch:

```bash
tsc --strict --target ES2020 --lib ES2020,DOM CollectionCutsDemo.ts
node CollectionCutsDemo.js
```

`DOM` trong `--lib` ở đây giúp TypeScript có định nghĩa kiểu cho `console` khi không cài `@types/node`. Một project Node.js có `@types/node` thường cấu hình các kiểu môi trường khác nhau; hãy điều chỉnh `tsconfig` theo dự án thật.

Đầu ra dự kiến:

```text
PASS: count/predicate cuts, segments, lazy iterables, laws
take(2): 2,4
span(even): [2,4] | [7,8,10]
chunk(2): [[1,2],[3,4],[5]]
lazy after drop(5): 6,7,8
```

### 24.2. Những thuộc tính chương trình kiểm tra

- **Count semantics:** `0`, lớn hơn độ dài, âm, phân số và vô cực.
- **Không nhầm `filter` với prefix selection** trên dãy có phần tử đúng sau điểm sai.
- **`splitAt`/`span`:** hai phần có thể nối lại đúng dãy gốc.
- **Giữ delimiter ở `breakAt.rest`**, nhưng **bỏ delimiter ở `splitWhen`** theo contract cụ thể.
- **Chunk/window:** kích thước dương, đoạn cuối lẻ và cửa sổ đầy với step.
- **Runs:** không gộp các nhóm cùng khóa nhưng không liền kề.
- **Lazy:** lấy hữu hạn từ generator vô hạn; `takeIterable(0)` không kéo nguồn; `takeWhileIterable` tiêu thụ phần tử không thỏa đầu tiên.
- **Non-interference:** input array gốc không đổi; phép copy array vẫn giữ reference object phần tử.
- **Properties:** kiểm tra nhiều count và nhiều bộ dữ liệu thay vì chỉ một ví dụ.

### 24.3. Giới hạn của bản demo

- Các phép toán Array giả định **dãy dense** và các phần tử ổn định; mảng sparse, proxy và getter có side effect cần một contract khác.
- `sameValues` dùng `Object.is` cho từng phần tử và không phải thư viện deep equality tổng quát.
- `assertCount` throw `RangeError` khi caller vi phạm hợp đồng; dữ liệu không tin cậy từ API nên được decode/validate ở boundary.
- Không giới hạn số lượng phần tử khi materialize một nguồn rất lớn; caller phải áp đặt quota.
- Không dùng network/file thật, không trình diễn cancellation hay backpressure.
- Không chứng minh chi phí CPU/heap bằng benchmark; các claim hiệu năng cần profiling.
- Khi làm việc với source generator one-shot, không được tái dùng nguồn sau khi một phép cắt đã tiêu thụ hoặc đóng nó.

## 25. Chiến lược kiểm thử: đúng biên, đúng luật và đúng thời điểm gọi

Một phép cắt dãy có thể đúng trên input “đẹp” nhưng sai ở `0`, phần tử cuối, dãy rỗng, phần tử trùng, predicate sai giữa chừng hoặc nguồn chỉ được đọc một lần.

### 25.1. Ma trận test theo số lượng

| Dãy nguồn | Count | `take` | `drop` |
| --- | ---: | --- | --- |
| `[]` | 0 | `[]` | `[]` |
| `[]` | 5 | `[]` | `[]` |
| `[A]` | 0 | `[]` | `[A]` |
| `[A]` | 1 | `[A]` | `[]` |
| `[A,B,C]` | 2 | `[A,B]` | `[C]` |
| `[A,B,C]` | 3 | `[A,B,C]` | `[]` |
| `[A,B,C]` | 7 | `[A,B,C]` | `[]` |
| `[A,A,B]` | 2 | `[A,A]` | `[B]` |

Với count không hợp lệ như `-1`, `0.5`, `NaN` và `Infinity`, test kỳ vọng **RangeError** theo contract đã chọn.

### 25.2. Ma trận test theo điều kiện

Cho `xs=[2,4,7,8]`, `p(x)` là “x chẵn”:

| Thao tác | Expected | Nhận xét |
| --- | --- | --- |
| `takeWhile(p,xs)` | `[2,4]` | Dừng trước `7` |
| `dropWhile(p,xs)` | `[7,8]` | Giữ `8` dù chẵn |
| `filter(p,xs)` | `[2,4,8]` | Xét toàn dãy |
| `span(p,xs)` | `([2,4],[7,8])` | Hai nửa theo một biên |
| `breakAt(x=>x===7,xs)` | `([2,4],[7,8])` | Phần tử `7` nằm trong hậu tố |

Bổ sung ba trường hợp: predicate sai ngay phần tử đầu, đúng trên cả dãy, và dãy rỗng.

### 25.3. Property-based testing

Với những array dense ngẫu nhiên và `n≥0` hợp lệ:

```text
take(n,xs) ++ drop(n,xs) == xs
take(n,xs).length == min(n, xs.length)
drop(n,xs).length == max(0, xs.length - n)
span(p,xs).prefix ++ span(p,xs).rest == xs
flatten(chunk(xs,size)) == xs, nếu size > 0
```

Chọn phép so theo giá trị phù hợp với từng `T`. Đối với object, kiểm tra equality theo hợp đồng miền (ID/value object) hoặc identity khi muốn xác nhận **structural sharing**, thay vì mặc định `JSON.stringify` là deep equality đáng tin trong mọi trường hợp.

### 25.4. Kiểm tra short-circuit

Có thể dùng một predicate **được instrument riêng trong test** để đếm lần gọi:

```ts
const seen: number[] = [];

const prefix = takeWhile([2, 4, 7, 8], value => {
  seen.push(value);
  return value % 2 === 0;
});

// prefix = [2,4]
// seen   = [2,4,7]
```

Đây là **side effect của mã test nhằm kiểm tra cách thực thi**; không nên đem kiểu đếm/log đó vào callback nghiệp vụ nếu muốn áp dụng luật đại số.

### 25.5. Test dãy lazy

Một generator instrument có thể báo:
- `takeIterable(0)` không kéo nguồn khi được materialize.
- `takeIterable(3)` không yêu cầu phần tử thứ tư từ nguồn.
- `takeWhileIterable(p)` có thể **kéo phần tử đầu tiên làm p sai** để phát hiện biên.
- Một generator bị đóng sớm cần chạy cleanup `finally` theo hợp đồng iterator.
- Một nguồn vô hạn chỉ được materialize **sau** khi đã cắt giới hạn hữu hạn.

Nếu test phụ thuộc chính xác số lần gọi của một iterator tùy biến, cần kiểm tra hợp đồng generator/`for...of` và cách consumer gọi `next`, `return`.

### 25.6. Test không sửa input và alias

Giữ snapshot array và các object bên trong trước khi gọi. Kiểm tra:
- Thứ tự array nguồn không đổi.
- Không thêm/xóa phần tử từ nguồn.
- Helper trả array mới theo contract.
- Các object phần tử có thể vẫn chia sẻ reference, trừ khi contract quy định clone.
- Nếu yêu cầu snapshot bất biến sâu, phải test ranh giới copy/ownership phù hợp.

### 25.7. Mutation tests

Thử cố tình tạo lỗi:
- Đổi `slice(0,n)` thành `slice(0,n+1)`.
- Đổi `takeWhile` từ `break` sang `continue`.
- Viết `dropWhile` thành `filter(!p)`.
- Dùng `slice(-n)` mà không xử lý `n=0`.
- Để `chunk(size=0)` lọt qua.
- Bỏ điều kiện `start+size <= length` trong `windows`.
- Làm `splitWhen` bỏ mất nhóm rỗng khi contract cần giữ.
- Cho `groupAdjacentBy` gộp các nhóm không liền kề.
- Dùng chung một one-shot generator để tạo hai nửa độc lập.
- Đặt `Array.from` trước `takeIterable` trên nguồn vô hạn.

Bộ test tốt cần phát hiện những thay đổi này, không chỉ kiểm tra cú pháp.

## 26. Những nhầm lẫn thường gặp

1. **“Tập hợp trong chương này luôn là `Set`.”** Không: các phép `take`/`drop` tập trung vào dãy **có thứ tự và có thể trùng**.
2. **“`take(3)` lấy ba giá trị khác nhau.”** Không: lấy ba **vị trí đầu**.
3. **“`drop(3)` bỏ mọi giá trị bằng 3.”** Không: bỏ ba vị trí đầu.
4. **“`take` là phương thức có sẵn trên mọi JS Array.”** Không: trong bài là helper do ta định nghĩa; một số thư viện có API tương tự.
5. **“`take(-1)` luôn có một ý nghĩa chung.”** Không: tùy library; contract của bài từ chối.
6. **“`slice(-2)` nghĩa là lấy hai phần tử đầu.”** Sai: thường lấy **hai phần tử cuối**.
7. **“`slice(start,end)` có bao gồm end.”** Không: end exclusive.
8. **“`slice` sửa array gốc.”** Không: `splice` mới sửa array gốc theo hợp đồng chính.
9. **“`splice` là một phép cắt bất biến.”** Không: sửa nguồn.
10. **“`slice` deep-copy object bên trong.”** Không: phần tử object thường giữ reference cũ.
11. **“`takeWhile` và `filter` tương đương.”** Sai khi predicate sai ở giữa và đúng trở lại về sau.
12. **“`dropWhile` bỏ tất cả phần tử đúng ở mọi vị trí.”** Không: chỉ bỏ **tiền tố** liên tiếp.
13. **“`takeWhile` tiếp tục kiểm tra sau phần tử sai đầu tiên.”** Không theo semantics prefix.
14. **“`dropWhile` cần kiểm tra predicate cho mọi phần tử còn lại.”** Không: sau biên có thể giữ toàn bộ hậu tố.
15. **“`span` phân dãy theo hai nhóm thỏa/không thỏa bất kể vị trí.”** Không: nó cắt theo một biên.
16. **“`partition` giữ nguyên thứ tự tổng thể nếu nối hai nhóm.”** Không nói chung: chỉ giữ thứ tự **bên trong mỗi nhóm**.
17. **“`breakAt` luôn loại phần tử delimiter.”** Không: định nghĩa trong bài giữ delimiter ở đầu `rest`.
18. **“`splitWhen` của bài giữ cả delimiter.”** Không: chúng bị loại và các đoạn rỗng được giữ.
19. **“Đoạn rỗng khi có hai delimiter liên tiếp là bug.”** Không: đó là một lựa chọn có thể mang ý nghĩa dữ liệu thiếu.
20. **“`chunk([])` và `splitWhen([])` bắt buộc trả cùng shape.”** Không: lần lượt `[]` và `[[]]` trong contract bài.
21. **“`chunk(size=0)` chỉ trả danh sách rỗng.”** Không: cách lặp thông thường có thể không tiến; phải từ chối.
22. **“`chunk` và `windows` là cùng kiểu chia đoạn.”** Không: cửa sổ có thể chồng lấn.
23. **“`windows` luôn giữ một cửa sổ cuối chưa đủ phần tử.”** Không: hàm bài chỉ trả cửa sổ đầy.
24. **“`takeRight(xs,0)` là `xs.slice(-0)`.”** Không: `slice(-0)` trả toàn dãy.
25. **“Lấy phần tử cuối một stream vô hạn là thao tác hữu hạn.”** Không: chưa có điểm kết thúc để biết cuối.
26. **“Chỉ cần `take(10)` là đã phân quyền 10 bản ghi.”** Không: quyền truy cập phải được kiểm tra độc lập.
27. **“`take(10)` trả 10 sự kiện mới nhất ở mọi nguồn.”** Không: cần bảo đảm thứ tự dữ liệu.
28. **“Offset pagination luôn không trùng/không thiếu khi DB thay đổi.”** Không: cần hiểu snapshot/cursor/keyset pagination.
29. **“Một predicate callback không thể có side effect.”** Có thể ghi global/I/O dù cú pháp là hàm.
30. **“Luật `takeWhile++dropWhile` đúng với predicate thay đổi theo mỗi lần gọi.”** Không đảm bảo: biên giữa hai phép tính có thể khác.
31. **“Mutation builder cục bộ làm mọi hàm trở thành impure.”** Không nếu trạng thái không leak và kết quả theo giá trị ổn định.
32. **“Mọi Array pipeline đều lazy.”** Không: `map/filter/slice` trên array thường eager.
33. **“`Array.from` trên Iterable vô hạn rồi `slice` lấy 5 đầu vẫn kết thúc.”** Không: `Array.from` cần đi hết nguồn trước.
34. **“`takeIterable(5)` luôn kéo cả nguồn rồi chọn 5.”** Không: generator có thể dừng sau số mục cần thiết.
35. **“`takeWhileIterable` không bao giờ đọc phần tử không được yield.”** Sai: phải đọc phần tử đầu làm predicate sai.
36. **“Một generator object có thể dùng lại từ đầu tùy ý.”** Không: nhiều generator là one-shot.
37. **“`[takeIterable(source,n),dropIterable(source,n)]` tự tạo hai nhánh độc lập.”** Sai khi source là iterator dùng một lần.
38. **“Thoát sớm khỏi generator không cần cleanup.”** Có thể cần đóng nguồn và thực hiện `finally`/`return()`.
39. **“`filter(async predicate)` tự await Promise.”** Sai: array filter đồng bộ.
40. **“`Promise.all` tự giới hạn concurrency và cancel các tác vụ khác khi reject.”** Không.
41. **“Tạo tất cả sliding windows luôn dùng bộ nhớ O(n).”** Nếu clone từng cửa sổ, chi phí có thể theo `size × số cửa sổ`.
42. **“Lấy prefix dài 10 bằng `filter(...).slice(0,10)` sẽ luôn dừng ở phần tử match thứ 10.”** Không: filter thường xét cả nguồn.
43. **“Dữ liệu sparse cũng giống dense với mọi iterator/hàm Array.”** Không: holes có semantics khác giá trị undefined.
44. **“Cắt dữ liệu thành batch tự cung cấp transaction, retry và idempotency.”** Không: chúng là trách nhiệm shell.
45. **“`groupAdjacentBy` giống một groupBy toàn cục.”** Không: chỉ gom **các runs liền kề**.
46. **“Cùng mảng kết quả nghĩa là cùng object reference với input.”** Không: so nội dung và identity phải phân biệt.
47. **“Số phần tử trong output bằng count cả khi nguồn ngắn.”** Không: `take` không pad.
48. **“Một công thức Big-O chứng minh độ trễ thực tế.”** Không: còn allocation, GC, cache, I/O và quy mô workload.

## 27. Bài tập thực hành

**Bài 1 — Dự đoán.** Với `xs=[1,1,2,3,5]`, tính `take(xs,3)` và `drop(xs,3)`. Tại sao kết quả vẫn có thể chứa giá trị trùng?

**Bài 2 — Count=0.** Tính `take(xs,0)`, `drop(xs,0)` và `splitAt(xs,0)`. Nếu `xs=[]`, các hàm trả gì?

**Bài 3 — Count vượt độ dài.** Với `xs=[10,20]`, tính `take(xs,100)`, `drop(xs,100)` và `splitAt(xs,100)`.

**Bài 4 — Count âm.** Theo contract bài, `take(xs,-1)` phải trả gì? Vì sao không truyền trực tiếp -1 vào `slice`?

**Bài 5 — Phân số và NaN.** Tại sao cần reject `1.5` và `NaN` trong một API nhận **số lượng phần tử**?

**Bài 6 — Luật nối.** Chứng minh `take(n,xs) ++ drop(n,xs) = xs` trên các vị trí với `n ≥ 0`.

**Bài 7 — `slice`/`splice`.** Viết hai đoạn: lấy vị trí 1..2 không sửa nguồn, và xóa vị trí 1..2 **có sửa** bản sao nguồn.

**Bài 8 — Prefix khác filter.** Với `[2,4,7,8,10]`, dự đoán `takeWhile(even)`, `dropWhile(even)` và `filter(even)`.

**Bài 9 — Predicate sai ngay đầu.** Với `[7,2,4]`, dự đoán `takeWhile(even)`/`dropWhile(even)`. Giải thích.

**Bài 10 — Predicate luôn đúng.** Với `[2,4,6]` và `even`, tính `span(even)`. Cần bao nhiêu lần gọi predicate nếu triển khai tìm biên một lần?

**Bài 11 — Predicate không thuần.** Viết ví dụ predicate dùng counter và trả các giá trị khác nhau theo lần gọi. Vì sao tách `takeWhile` và `dropWhile` có thể phá luật nối lại dãy?

**Bài 12 — `breakAt`.** Từ `[10,20,0,30]` và điều kiện `x===0`, cho biết prefix/rest. Phần tử `0` nằm bên nào?

**Bài 13 — Inclusive stop.** Thiết kế hàm `takeUntilInclusive(xs,p)` lấy cả phần tử đầu tiên thỏa `p`, khác `breakAt` ra sao?

**Bài 14 — `partition`.** Với `[2,4,7,8]` và predicate chẵn, tính accepted/rejected. Vì sao ghép hai nhóm không nhất thiết bằng input?

**Bài 15 — `takeRight`.** Viết hàm lấy `n` phần tử cuối có xử lý đúng `n=0`. Chỉ ra bug của `slice(-0)`.

**Bài 16 — `dropRight`.** Với `[1,2,3,4]` và `n=3`, tính output. Khi `n=5` thì sao?

**Bài 17 — `chunk`.** Tính `chunk([1,2,3,4,5],2)` và `chunk([],2)`. Size=0 phải được xử lý thế nào?

**Bài 18 — Cửa sổ trượt.** Với `[1,2,3,4,5]`, tính `windows(size=3,step=1)` và `windows(size=3,step=2)`.

**Bài 19 — Số cửa sổ.** Với m=11, size=4, step=3, có bao nhiêu cửa sổ đầy? Chỉ số bắt đầu là những vị trí nào?

**Bài 20 — `splitWhen`.** Với `[0,1,0,0]` dùng delimiter `0`, kết quả theo contract giữ đoạn rỗng là gì?

**Bài 21 — Bảo toàn delimiter.** Nếu muốn giữ dấu phân cách, có nên dùng trực tiếp `splitWhen` như bài không? Đề xuất dữ liệu output phù hợp.

**Bài 22 — Runs liền kề.** Chia `[A,A,B,B,A]` theo khóa identity. Tại sao hai nhóm A không gộp thành một?

**Bài 23 — Giá trị undefined.** Vì sao khi viết `groupAdjacentBy`, không nên dùng riêng `previousKey===undefined` để xác định đã có phần tử trước?

**Bài 24 — Lazy infinite.** Viết generator sinh `1,2,3,...` rồi lấy 5 số đầu bằng `takeIterable`. Vì sao không thể dùng `Array.from` trước khi cắt?

**Bài 25 — Lazy drop/take.** Tính `Array.from(takeIterable(dropIterable(countFrom(1),3),4))`.

**Bài 26 — Điểm dừng lazy.** Khi `takeWhileIterable([2,4,7,8],even)`, có bao nhiêu phần tử nguồn đã được đọc và phần tử nào không xuất hiện trong output dù đã được đọc?

**Bài 27 — One-shot iterator.** Giải thích vì sao hai iterable tạo từ cùng một generator không tự trở thành hai nhánh độc lập của `splitAt`.

**Bài 28 — Async predicate.** Vì sao `array.filter(async x=>await check(x))` sai? Đề xuất cách giải quyết cho mảng hữu hạn và một rủi ro của `Promise.all`.

**Bài 29 — Tối ưu pipeline.** Nếu chỉ cần 10 sản phẩm đầu tiên thỏa predicate trong một nguồn rất dài, tại sao `filter(p).slice(0,10)` có thể tốn công hơn một phép duyệt dừng sớm?

**Bài 30 — Bài tổng hợp.** Một API đọc sự kiện có thứ tự theo timestamp/ID, cần lấy 100 mục một batch và dừng khi gặp sự kiện lỗi đầu tiên. Thiết kế pipeline rõ ranh giới pure core/imperative shell, lựa chọn chunk, takeWhile/lazy take, validation và các kiểm tra cần thiết.

### Gợi ý đáp án

- **Bài 1:** `take(xs,3)=[1,1,2]`, `drop(xs,3)=[3,5]`; sequence giữ nguyên vị trí và giá trị trùng.
- **Bài 2:** `take(0)=[]`, `drop(0)=xs`, `splitAt(0)={prefix:[],rest:xs}`; với `xs=[]` cả hai nửa đều rỗng.
- **Bài 3:** `[10,20]`, `[]`, `{prefix:[10,20],rest:[]}`.
- **Bài 4:** Throw `RangeError`; `slice(-1)` có nghĩa chỉ số từ cuối, khác khái niệm số lượng âm.
- **Bài 5:** Vì số lượng là số nguyên không âm; `NaN`/phân số làm ranh giới không xác định theo contract và có thể bị runtime âm thầm chuẩn hóa.
- **Bài 6:** Cắt tại `k=min(n,length)`, prefix là các vị trí `[0,k)`, rest là `[k,length)`. Hai đoạn nối lại đúng dãy gốc.
- **Bài 7:** `const chosen=xs.slice(1,3)`; `const copy=[...xs]; const removed=copy.splice(1,2)`.
- **Bài 8:** `[2,4]`, `[7,8,10]` và `[2,4,8,10]`.
- **Bài 9:** `takeWhile=[]`; `dropWhile=[7,2,4]` vì `7` sai ngay từ đầu, không xét lại `2`/`4` để cắt.
- **Bài 10:** `{prefix:[2,4,6],rest:[]}`; predicate thường gọi ba lần, mỗi phần tử một lần.
- **Bài 11:** Predicate dựa vào `let calls=0; return ++calls<=2`; các lần gọi `takeWhile` và `dropWhile` có thể dùng các giá trị counter khác nên tìm biên khác.
- **Bài 12:** `prefix=[10,20]`, `rest=[0,30]`; delimiter `0` nằm trong rest.
- **Bài 13:** Duyệt lần lượt, thêm item vào output trước khi xét `p(item)`, dừng ngay khi đúng; vậy kết quả có chứa sentinel.
- **Bài 14:** `accepted=[2,4,8]`, `rejected=[7]`; ghép sẽ thành `[2,4,8,7]` khác input.
- **Bài 15:** `values.slice(Math.max(0,values.length-n))` sau validate count; `slice(-0)` trả toàn dãy, nên không hợp lý cho `takeRight(0)`.
- **Bài 16:** `dropRight([1,2,3,4],3)=[1]`; với 5 trả `[]`.
- **Bài 17:** `[[1,2],[3,4],[5]]` và `[]`; size=0 throw `RangeError`.
- **Bài 18:** Step=1: `[[1,2,3],[2,3,4],[3,4,5]]`. Step=2: `[[1,2,3],[3,4,5]]`.
- **Bài 19:** `floor((11-4)/3)+1=3`, vị trí bắt đầu `0,3,6`.
- **Bài 20:** `[[],[1],[],[]]`, giữ đoạn rỗng đầu/cuối và giữa hai delimiter liên tiếp.
- **Bài 21:** Không, `splitWhen` loại delimiter. Có thể trả cấu trúc `{segment,delimiterAfter}` hoặc token stream riêng nếu cần bảo toàn.
- **Bài 22:** `[[A,A],[B,B],[A]]` vì nhóm xác định theo **liền kề**, không theo mọi lần xuất hiện toàn cục.
- **Bài 23:** `undefined` có thể là khóa hợp lệ; cần thêm boolean `hasPrevious` hoặc state tagged để phân biệt “chưa có” và “đã có khóa undefined”.
- **Bài 24:** `function* countFrom(n){while(true)yield n++;}` và `Array.from(takeIterable(countFrom(1),5))`. `Array.from(countFrom(1))` không kết thúc.
- **Bài 25:** `[4,5,6,7]`.
- **Bài 26:** Thường kéo `2,4,7`: tổng 3 phần tử đã đọc, `7` không yield vì làm predicate sai. `8` không cần kéo.
- **Bài 27:** Generator object giữ con trỏ mutable, có thể bị đóng khi consumer dừng sớm; phải buffer/tee hoặc materialize theo policy.
- **Bài 28:** `filter` đồng bộ coi Promise là truthy; dùng `Promise.all(values.map(check))` rồi lọc theo flags nếu được phép chạy đồng thời. Cần concurrency limit/cancellation policy cho workload lớn.
- **Bài 29:** `filter` xét toàn bộ dãy trước khi `slice`; phép chọn đầu tiên 10 mục có thể dừng ngay khi đủ 10 match.
- **Bài 30:** Shell decode/auth, lấy ordered/cursor stream, áp quota/cancellation; core xác định cắt bằng `takeWhile` trên dữ liệu hợp lệ và chia batch bằng `chunk(100)` hoặc streaming batching. Việc chạy request, retry/idempotency, commit, timeout và log đặt ở shell; test thứ tự, stop-on-error, không bỏ/trùng record, partial batch và giới hạn bộ nhớ.

## 28. Checklist lựa chọn API và hợp đồng thiết kế

Khi đọc yêu cầu “chọn, bỏ hoặc cắt dãy”, hãy xác định theo thứ tự:

1. **Nguồn là gì?** Array dense, Iterable one-shot, AsyncIterable, query database hay một kết quả đã sort?
2. **Thứ tự có được định nghĩa không?** Nếu không, “đầu/cuối” thường không có ý nghĩa ổn định.
3. **Ranh giới là số lượng hay điều kiện?** Count → take/drop/splitAt. Predicate theo tiền tố → takeWhile/dropWhile/span.
4. **Cần chọn toàn cục hay tiền tố?** Filter/partition khác prefix cutting.
5. **Cần một đoạn hay cả hai nửa?** `span`/`splitAt` cho hai nửa có chung boundary.
6. **Delimiter được giữ hay bỏ?** Đặc biệt với parsing/stream protocol.
7. **Dữ liệu có thể vô hạn không?** Tránh materialize trước khi đặt giới hạn.
8. **Nguồn có đọc lại được không?** Không tự chia one-shot generator thành hai consumers.
9. **Có giới hạn count/size/step không?** Validate số nguyên và quota.
10. **Có rủi ro side effects trong predicate không?** Nếu có, thứ tự và số lần gọi cần hợp đồng rõ; tốt nhất chuyển side effect ra shell.
11. **Có cần non-interference hoặc snapshot bất biến sâu không?** `slice` chỉ copy array, không copy object bên trong.
12. **Có cần benchmark không?** Đo CPU, allocation, GC, throughput hoặc latency theo workload, không chỉ Big-O.

### 28.1. Bảng chọn nhanh

| Mục tiêu | Phép biến đổi thường phù hợp |
| --- | --- |
| N mục đầu | `take` |
| Bỏ N mục đầu | `drop` |
| Tách tại vị trí N | `splitAt` |
| Tiền tố liên tiếp thỏa `p` | `takeWhile` |
| Hậu tố sau tiền tố thỏa `p` | `dropWhile` |
| Tách đúng tại lần đầu `p` sai | `span` |
| Tách ngay trước lần đầu `stop` đúng | `breakAt` |
| Tất cả mục thỏa `p` ở mọi vị trí | `filter` |
| Hai nhóm thỏa/không thỏa `p` toàn cục | `partition` |
| N mục cuối của dãy hữu hạn | `takeRight` |
| Bỏ N mục cuối của dãy hữu hạn | `dropRight` |
| Các đoạn cố định không chồng lấn | `chunk` |
| Các cửa sổ có thể chồng lấn | `windows` |
| Các đoạn phân cách bởi delimiter | `splitWhen` |
| Các run liên tiếp cùng khóa | `groupAdjacentBy` |
| Cắt một stream lazy có giới hạn | `takeIterable` hoặc `takeAsync` |

### 28.2. Một quyết định thiết kế nên ghi lại

```text
Tên use case:
Thứ tự dữ liệu được bảo đảm bởi:
Nguồn Array / Iterable / AsyncIterable:
Định nghĩa ranh giới (inclusive/exclusive):
Count/size/step hợp lệ và quota:
Ý nghĩa của [] / không tìm thấy delimiter:
Cần giữ hay bỏ phần tử phân cách:
Có được phép sửa input không:
Mức độ bất biến của phần tử:
Nguồn có thể đọc lại hay chỉ một lần:
Điều kiện stop/error/cancellation:
Luật và ca biên đã test:
Tài nguyên cần đo khi production:
```

Một API cắt dãy có hợp đồng cụ thể thường hữu ích hơn nhiều helper tên giống nhau nhưng mỗi nơi tự xử lý giá trị âm, delimiter và dữ liệu rỗng một kiểu.

## Kết luận

**Chọn, bỏ và cắt dãy** là những phép biến đổi nền tảng của Functional Programming, nhưng ý nghĩa của chúng phụ thuộc vào **thứ tự, điểm dừng và hợp đồng nguồn dữ liệu**. `take`/`drop` chia theo **số lượng**; `takeWhile`/`dropWhile` chia theo **tiền tố liên tiếp thỏa điều kiện**; `filter`/`partition` chọn **trên toàn bộ dãy**. `splitAt` và `span` giúp biểu diễn rõ hai phần bổ sung nhau; `chunk`, `windows`, `splitWhen` và `groupAdjacentBy` mở rộng ý tưởng cắt thành nhiều đoạn với những semantics khác nhau.

Khi xây dựng code thực tế, cần phân biệt **copy một array** với **snapshot bất biến sâu**, phân biệt **eager Array** với **lazy Iterable** và chú ý rằng một generator có thể bị **tiêu thụ đúng một lần**. Các predicate nên thuần để những luật như `take ++ drop = xs` và `span.prefix ++ span.rest = xs` còn đáng tin. Đối với nguồn bất đồng bộ, network, quyền truy cập và lỗi hạ tầng, các hiệu ứng cần nằm ở lớp điều phối, không bị che trong callback cắt dãy.

Hãy bắt đầu từ **hợp đồng biên chính xác**, kiểm thử các trường hợp `0`, dãy rỗng, delimiter liên tiếp và predicate dừng sớm, rồi cân nhắc hiệu năng/streaming khi kích thước dữ liệu yêu cầu. Mục đích sau cùng không phải dùng nhiều tên hàm nhất, mà là **biến yêu cầu xử lý dãy thành các phép toán rõ nghĩa, có thể hợp thành, kiểm thử và thực thi an toàn với dữ liệu thật**.
