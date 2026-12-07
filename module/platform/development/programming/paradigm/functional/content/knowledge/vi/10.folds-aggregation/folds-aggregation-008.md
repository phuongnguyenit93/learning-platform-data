# Tính kết hợp và điều kiện chia nhỏ công việc để tổng hợp

Khi cần tổng hợp hàng triệu bản ghi, một câu hỏi quan trọng là: **có thể tính kết quả trên từng phần dữ liệu rồi gộp các kết quả nhỏ thành kết quả toàn cục hay không?** Câu trả lời phụ thuộc vào quy tắc gộp, cách chia dữ liệu và ý nghĩa của kết quả — không chỉ vào việc đã dùng hàm `reduce`.

Trong chương **Gấp và tích lũy** của module **FUNCTIONAL_PROGRAMMING**, bài học này liên hệ phép gấp (*fold*) với **tính kết hợp** (*associativity*), **phần tử đơn vị** (*identity element*) và cách tổng hợp từng phần. Đó là nền tảng để suy luận về phép tính thuần, thiết kế phép tổng hợp phân tán, và xác định khi nào có thể thực thi song song mà vẫn giữ ý nghĩa chương trình.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phát biểu và kiểm tra tính kết hợp của một phép toán trên **miền giá trị xác định**.
2. Phân biệt tính kết hợp, tính giao hoán và tính lũy đẳng; xác định điều kiện cần khi đổi **cách nhóm** và khi đổi **thứ tự**.
3. Giải thích tại sao phép tổng hợp có phần tử đơn vị phù hợp có thể xử lý cả danh sách rỗng.
4. Xây dựng phép tính **chia nhóm → tính kết quả cục bộ → gộp kết quả** bằng `fold`.
5. Thiết kế trạng thái tổng hợp cho các chỉ số như trung bình, số lần chuyển trạng thái hoặc kết quả nhóm theo khóa.
6. Nhận diện các giới hạn thực tế: sai số số thực, tác dụng phụ, tương tác qua ranh giới phân đoạn, chi phí trao đổi dữ liệu và xử lý bản ghi trùng.

## 2. Fold tổng hợp danh sách bằng một phép gộp

**Fold** biến nhiều phần tử thành một kết quả tích lũy. Trong TypeScript, `Array.prototype.reduce` thực hiện một dạng **fold trái**: xử lý các phần tử theo thứ tự từ trái sang phải, cập nhật giá trị tích lũy bằng một hàm.

```ts
const values = [5, 8, 2, 9];

const total = values.reduce(
  (accumulator, value) => accumulator + value,
  0,
);

console.log(total); // 24
```

Ở ví dụ này:

- `values` là dãy dữ liệu đầu vào.
- Hàm `(accumulator, value) => accumulator + value` là **bộ gộp** (*combiner*).
- `0` là giá trị khởi đầu (*initial value*).
- Kết quả `24` là giá trị sau toàn bộ phép gấp.

Diễn tiến cụ thể:

| Bước | Giá trị tích lũy trước | Phần tử | Giá trị tích lũy sau |
| --- | ---: | ---: | ---: |
| Khởi tạo | — | — | 0 |
| 1 | 0 | 5 | 5 |
| 2 | 5 | 8 | 13 |
| 3 | 13 | 2 | 15 |
| 4 | 15 | 9 | 24 |

Dạng này **chạy tuần tự**: kết quả bước sau sử dụng kết quả bước trước. Muốn tổng hợp trên nhiều phần dữ liệu độc lập, ta cần một phép gộp có tính chất toán học phù hợp.

## 3. Tính kết hợp: được đổi cách đặt ngoặc

Một phép toán hai ngôi `⊕` trên tập giá trị `M` có **tính kết hợp** khi, với mọi `a`, `b`, `c` thuộc `M`:

\[
(a \oplus b) \oplus c = a \oplus (b \oplus c)
\]

Điều kiện này cho phép đổi **cách nhóm các phép tính** mà không đổi kết quả theo phép so sánh đang xét.

Ví dụ với phép cộng các số nguyên trong phạm vi tính toán chính xác:

\[
(2 + 3) + 4 = 2 + (3 + 4) = 9
\]

Do đó, tổng của bốn phần tử có thể tính theo một cây gộp:

\[
((a+b)+(c+d))
\]

thay vì buộc phải tính theo chuỗi:

\[
(((a+b)+c)+d)
\]

### Tính kết hợp khác tính giao hoán

**Tính giao hoán** cho phép đổi chỗ hai toán hạng:

\[
a \oplus b = b \oplus a
\]

Hai tính chất trả lời **hai câu hỏi khác nhau**:

- **Kết hợp:** Có được thay đổi vị trí dấu ngoặc không?
- **Giao hoán:** Có được đổi vị trí các phần tử không?

Ghép chuỗi là ví dụ trực quan:

```ts
("A" + "B") + "C"; // "ABC"
"A" + ("B" + "C"); // "ABC"

// Đổi thứ tự phần tử lại cho kết quả khác:
"A" + "B"; // "AB"
"B" + "A"; // "BA"
```

Ghép chuỗi có tính kết hợp nhưng **không giao hoán**. Ta được nhóm `["A", "B", "C"]` theo nhiều cách, nhưng nếu muốn kết quả `"ABC"` thì **phải giữ thứ tự phần tử**.

**Tính lũy đẳng** là tính chất khác:

\[
a \oplus a = a
\]

Ví dụ, `max(a, a) = a`; trong khi `a + a` thường khác `a`. Tính kết hợp **không có nghĩa** việc gộp lại cùng một kết quả hai lần là an toàn.

| Phép gộp và miền giá trị | Kết hợp? | Giao hoán? | Lũy đẳng? | Lưu ý |
| --- | --- | --- | --- | --- |
| Cộng số nguyên chính xác | Có | Có | Không | Có thể vượt giới hạn kiểu số máy |
| Nhân số nguyên chính xác | Có | Có | Không | Phần tử đơn vị là `1` |
| Ghép chuỗi | Có | Không | Không | Phải giữ đúng thứ tự |
| `min`/`max` trên các số hợp lệ | Có | Có | Có | Cần quy định cách xử lý `NaN`, dữ liệu thiếu |
| Hợp hai tập hợp (*set union*) | Có | Có | Có | Xét theo nội dung tập hợp |
| Trừ số | Không | Không | Không | Không thể tùy ý đổi cách nhóm |
| Chia số | Không | Không | Không | Cẩn thận chia cho `0` |

Ví dụ phản chứng cho phép trừ:

```ts
(10 - 3) - 2; // 5
10 - (3 - 2); // 9
```

Vì kết quả khác nhau, không thể gộp độc lập các nhóm bằng phép trừ rồi kỳ vọng luôn có kết quả của chuỗi trừ ban đầu.

## 4. Phần tử đơn vị và monoid

Một **phần tử đơn vị** `e` đối với phép gộp `⊕` thỏa mãn cả hai phía:

\[
e \oplus x = x = x \oplus e
\]

Ví dụ:

- Cộng số: `e = 0` vì `0 + x = x = x + 0`.
- Nhân số: `e = 1`.
- Ghép chuỗi: `e = ""`.
- Hợp tập hợp: `e` là tập rỗng.
- `max` trên miền các giá trị số mở rộng phù hợp: `e = -Infinity`, với quy ước không có `NaN`.

Một tập giá trị cùng phép gộp **đóng trên tập đó**, **có tính kết hợp**, và **có phần tử đơn vị hai phía** tạo thành một **monoid**. Tên gọi giúp nhận diện cấu trúc tổng hợp có thể bắt đầu từ giá trị rỗng và gộp các phần đã tính. Không cần học thuộc thuật ngữ mới dùng được ý tưởng.

```ts
const combine = (a: string, b: string): string => a + b;
const empty = "";

const names: readonly string[] = ["An", "Bình", "Chi"];
const result = names.reduce(combine, empty);

// "AnBìnhChi"
const noNames = ([] as string[]).reduce(combine, empty);
// ""
```

Nếu giá trị khởi đầu **không phải** phần tử đơn vị, nó có thể bị tính lặp khi chia nhóm:

```ts
const data = [1, 2, 3, 4];
const chunks = [[1, 2], [3, 4]];

// Một lần khởi đầu từ 10:
const whole = data.reduce((sum, x) => sum + x, 10); // 20

// Mỗi nhóm đều khởi đầu từ 10, rồi cộng các nhóm:
const partials = chunks.map(
  (chunk) => chunk.reduce((sum, x) => sum + x, 10),
); // [13, 17]

const wrong = partials.reduce((sum, x) => sum + x, 0); // 30
```

`10` không phải phần tử đơn vị của phép cộng. Nếu dùng `0` cho từng nhóm và khi gộp nhóm, kết quả là `10`; sau đó mới có thể cộng thêm `10` một lần theo yêu cầu nghiệp vụ.

**Lưu ý:** Trong JavaScript/TypeScript, việc truyền `initialValue` cho `reduce` là cách thực hành nên dùng để xác định hành vi của danh sách rỗng và kiểu giá trị tích lũy.

## 5. Điều kiện toán học để chia nhỏ việc tổng hợp

Giả sử mỗi phần tử đầu vào `x` được ánh xạ thành một giá trị tổng hợp `f(x)` thuộc miền `M`; phép gộp `⊕` trên `M` có phần tử đơn vị `e`. Định nghĩa:

\[
F(xs) = \operatorname{fold}(\oplus, e, \operatorname{map}(f,xs))
\]

Khi `⊕` có tính kết hợp và `e` là đơn vị hai phía, với hai dãy `A` và `B`:

\[
F(A \mathbin{+\!\!+} B) = F(A) \oplus F(B)
\]

Trong đó `++` là phép nối dãy **giữ nguyên thứ tự**. Nói cách khác, gộp hai phần tổng hợp tương đương tổng hợp dãy đã nối.

Từ tính chất trên, có thể mở rộng cho nhiều phân đoạn liên tiếp:

\[
F(C_1 ++ C_2 ++ \cdots ++ C_k)
=
F(C_1) \oplus F(C_2) \oplus \cdots \oplus F(C_k)
\]

Ta có thể thay đổi **cách nhóm các kết quả cục bộ** — chẳng hạn gộp theo cây — miễn vẫn giữ thứ tự `C_1, C_2, ..., C_k` nếu phép gộp không giao hoán.

### Minh họa bằng tổng số nguyên

```ts
const add = (a: number, b: number): number => a + b;

const values = [12, 25, 7, 6]; // Dữ liệu nguyên nhỏ, không vượt giới hạn an toàn
const whole = values.reduce(add, 0); // 50

const chunks = [[12, 25], [7, 6]];
const partials = chunks.map((chunk) => chunk.reduce(add, 0));
// [37, 13]

const combined = partials.reduce(add, 0); // 50
```

Sơ đồ:

```text
Dãy gốc:    [12, 25, 7, 6]
               /       \
Chia phần:  [12, 25]  [7, 6]
               |        |
Fold cục bộ:  37        13
                \      /
Gộp kết quả:       50
```

Dãy trống cũng hoạt động đúng: tổng hợp phần trống cho `0`, gộp `0` vào tổng không làm thay đổi kết quả.

Một hàm tổng hợp tổng quát có thể viết:

```ts
function foldMap<T, M>(
  items: readonly T[],
  mapItem: (item: T) => M,
  empty: M,
  combine: (left: M, right: M) => M,
): M {
  return items.reduce(
    (acc, item) => combine(acc, mapItem(item)),
    empty,
  );
}

const totalLetters = foldMap(
  ["fp", "fold", "map"],
  (word) => word.length,
  0,
  (a, b) => a + b,
);

console.log(totalLetters); // 9
```

Về **mặt kiểu dữ liệu**, hàm trên có thể dùng với nhiều `M`. Nhưng khả năng chia nhỏ và gộp đúng vẫn đòi hỏi `combine` và `empty` **thực sự tuân theo các định luật**, điều mà khai báo kiểu TypeScript không tự chứng minh.

## 6. Trung bình: không gộp trung bình cục bộ một cách tùy tiện

**Trung bình cộng** là ví dụ quan trọng về phép tổng hợp cần lưu **đủ trạng thái trung gian**.

Giả sử hai nhóm:

- Nhóm A: `[10, 20]`, trung bình `15`, có `2` phần tử.
- Nhóm B: `[30, 40, 50, 60]`, trung bình `45`, có `4` phần tử.

Lấy trung bình của hai trung bình nhóm sẽ cho:

\[
(15 + 45) / 2 = 30
\]

Nhưng trung bình của cả sáu phần tử là:

\[
(10+20+30+40+50+60)/6 = 35
\]

Sai lệch xảy ra vì **hai nhóm có kích thước khác nhau**. Ta cần lưu **tổng và số phần tử**:

```ts
type Stats = Readonly<{
  sum: number;
  count: number;
}>;

const emptyStats: Stats = { sum: 0, count: 0 };

function combineStats(left: Stats, right: Stats): Stats {
  return {
    sum: left.sum + right.sum,
    count: left.count + right.count,
  };
}

function summarize(values: readonly number[]): Stats {
  return values.reduce(
    (acc, value) => combineStats(acc, { sum: value, count: 1 }),
    emptyStats,
  );
}

const groups: readonly (readonly number[])[] = [
  [10, 20],
  [30, 40, 50, 60],
];

const partials = groups.map(summarize);
// [{ sum: 30, count: 2 }, { sum: 180, count: 4 }]

const merged = partials.reduce(combineStats, emptyStats);
// { sum: 210, count: 6 }

const average = merged.count === 0
  ? null
  : merged.sum / merged.count;

// average = 35
```

Bộ gộp `combineStats` có tính kết hợp **theo phép cộng chính xác** vì từng trường đều kết hợp; `{sum: 0, count: 0}` là phần tử đơn vị. Với số thực kiểu `number`, vẫn phải xét sai số làm tròn như phần sau.

Tư tưởng tổng quát: **đừng chỉ giữ kết quả đã hoàn thiện nếu kết quả đó thiếu thông tin cần thiết để gộp**. Hãy tìm một cấu trúc tóm tắt đủ thông tin, gộp các tóm tắt trước, rồi mới chuyển sang giá trị trình bày.

Các ví dụ cùng nguyên lý:

| Chỉ số cần tính | Trạng thái cục bộ có thể gộp | Bước hoàn thiện |
| --- | --- | --- |
| `SUM` | Tổng | Dùng trực tiếp |
| `COUNT` | Số phần tử | Dùng trực tiếp |
| `AVG` | Cặp `(sum, count)` | `sum / count` khi `count > 0` |
| `MIN` / `MAX` | Giá trị cực trị và quy ước cho rỗng | Trả cực trị hoặc không có kết quả |
| `COUNT DISTINCT` chính xác | Tập các giá trị riêng biệt | Lấy kích thước tập sau khi hợp |
| Danh sách theo thứ tự | Chuỗi hoặc danh sách được nối đúng thứ tự | Xuất danh sách |

Với `COUNT DISTINCT`, lưu cả tập có thể tốn bộ nhớ đáng kể. Với các chỉ số như **trung vị chính xác**, việc chỉ giữ trung vị từng nhóm là không đủ; đôi khi phải mang nhiều thông tin hơn hoặc chấp nhận phép xấp xỉ có bảo đảm riêng. Không phải chỉ số nào cũng có bản tóm tắt nhỏ và rẻ để gộp.

## 7. Có tương tác qua ranh giới nhóm thì sao?

Một phép tổng hợp **không thể chia ngây thơ** nếu kết quả phụ thuộc vào cặp phần tử ở hai phía ranh giới. Ví dụ: đếm số lần trạng thái thay đổi trong chuỗi sự kiện:

```text
A, A, B, B, A
      ^     ^
  đổi lần 1 và lần 2
```

Nếu chia `[A, A, B]` và `[B, A]` rồi chỉ cộng số thay đổi trong từng nhóm, ta phải kiểm tra cặp **cuối nhóm trái — đầu nhóm phải**. Nếu chúng khác nhau, cộng thêm một lần thay đổi.

Ta thiết kế một tóm tắt có lưu **phần tử đầu, phần tử cuối, số phần tử và số lần đổi trạng thái**:

```ts
type Segment = Readonly<{
  length: number;
  first: string | null;
  last: string | null;
  changes: number;
}>;

const emptySegment: Segment = {
  length: 0,
  first: null,
  last: null,
  changes: 0,
};

function summarizeSegment(events: readonly string[]): Segment {
  let changes = 0;

  for (let i = 1; i < events.length; i++) {
    if (events[i] !== events[i - 1]) {
      changes += 1;
    }
  }

  return {
    length: events.length,
    first: events.length === 0 ? null : events[0],
    last: events.length === 0 ? null : events[events.length - 1],
    changes,
  };
}

function combineSegments(a: Segment, b: Segment): Segment {
  if (a.length === 0) return b;
  if (b.length === 0) return a;

  return {
    length: a.length + b.length,
    first: a.first,
    last: b.last,
    changes: a.changes + b.changes + Number(a.last !== b.first),
  };
}

const segments = [
  summarizeSegment(["A", "A", "B"]),
  summarizeSegment(["B", "A"]),
];

const whole = segments.reduce(combineSegments, emptySegment);
// { length: 5, first: "A", last: "A", changes: 2 }
```

`combineSegments` tạo tóm tắt đúng cho **nối hai dãy sự kiện liên tiếp**. Vì phép nối dãy có tính kết hợp và tóm tắt lưu đủ thông tin, gộp các tóm tắt theo bất kỳ **cách đặt ngoặc giữ thứ tự** nào đều cùng mô tả một dãy. Nhưng **đảo thứ tự nhóm có thể thay đổi kết quả**; phép gộp này không giao hoán.

Đây là bài học quan trọng: **một phép tính vốn phụ thuộc vào hàng xóm vẫn có thể chia phần nếu thiết kế đúng dữ liệu trung gian**. Cần chứng minh các phép gộp tóm tắt bảo toàn ý nghĩa của bài toán.

## 8. Những điều kiện phải kiểm tra trước khi thực thi song song

Một phép tổng hợp có thể chia phần một cách có ý nghĩa khi thỏa các điều kiện sau:

1. **Quy tắc chia dữ liệu rõ ràng.** Toàn bộ đầu vào được phủ đủ, mỗi bản ghi được tính đúng số lần dự kiến. Với phân đoạn có thứ tự, các phần phải có thứ tự ghép xác định.
2. **Phép gộp đóng trên cùng loại trạng thái tổng hợp.** Kết quả gộp hai trạng thái vẫn là một trạng thái hợp lệ để tiếp tục gộp.
3. **Phép gộp có tính kết hợp và phần tử đơn vị đúng.** Các cây gộp khác nhau phải cho kết quả tương đương theo tiêu chuẩn của bài toán.
4. **Giữ thứ tự nếu phép gộp không giao hoán.** Kết hợp cho phép đổi cách nhóm, không tự cho phép hoán vị dữ liệu.
5. **Tóm tắt giữ đủ thông tin.** Các phụ thuộc qua ranh giới phải được đưa vào quy tắc gộp, như ví dụ số lần đổi trạng thái.
6. **Tính toán cục bộ độc lập và quản lý tác dụng phụ.** Tránh việc callback phụ thuộc biến toàn cục có thể thay đổi, thứ tự ghi log hay gọi dịch vụ ngoài để xác định kết quả.
7. **Chấp nhận được sai số và hành vi lỗi của nền tảng.** Với số thực máy, tràn số, ngoại lệ hoặc bản ghi không hợp lệ, cần quy định kết quả mong muốn trước khi chia việc.
8. **Lợi ích hiệu năng vượt chi phí chia và gộp.** Tạo tác vụ, sao chép dữ liệu, truyền qua mạng, đồng bộ và lưu kết quả trung gian đều có giá.

### Một cây gộp và việc chạy song song

```mermaid
flowchart TB
  A["Dãy dữ liệu có thứ tự"] --> B["Chia thành các phân đoạn"]
  B --> C["Fold nhóm 1"]
  B --> D["Fold nhóm 2"]
  B --> E["Fold nhóm 3"]
  B --> F["Fold nhóm 4"]
  C --> G["Gộp 1 + 2"]
  D --> G
  E --> H["Gộp 3 + 4"]
  F --> H
  G --> I["Gộp các tóm tắt"]
  H --> I
  I --> J["Hoàn thiện kết quả"]
```

Sơ đồ biểu diễn **cấu trúc công việc**, chưa tự bảo đảm rằng các bước chạy song song. `Array.reduce` thông thường chạy đồng bộ theo thứ tự. Muốn thực thi trên nhiều CPU hoặc máy, chương trình cần runtime hay hệ thống phân công như worker, pipeline xử lý dữ liệu hoặc hệ thống xử lý phân tán.

Nếu có `n` phần tử và `p` phần độc lập có chi phí tương đương, tổng công việc tổng hợp thường vẫn ở mức `O(n)`; trong điều kiện lý tưởng, thời gian tính cục bộ có thể giảm theo số nguồn lực và độ sâu gộp cân bằng khoảng `O(log p)`. Thời gian thực tế còn phụ thuộc dữ liệu lệch nhóm, truyền dữ liệu, chi phí tạo tác vụ và khả năng CPU.

### Khác biệt giữa “đúng về toán học” và “đúng trên máy”

Phép cộng số thực toán học có tính kết hợp; phép cộng `number` trong JavaScript sử dụng dấu phẩy động IEEE 754, nên làm tròn có thể khiến:

```ts
const a = 1e16;
const b = -1e16;
const c = 1;

const left = (a + b) + c; // 1
const right = a + (b + c); // 0
```

Vì vậy, hai cây gộp khác nhau có thể cho **kết quả khác nhau về bit**. Tùy yêu cầu, có thể:

- Chấp nhận sai số trong ngưỡng xác định và ghi rõ cách kiểm tra.
- Dùng số nguyên chính xác khi miền giá trị cho phép; trong JavaScript, kiểm soát giới hạn `Number.MAX_SAFE_INTEGER` hoặc dùng `bigint` phù hợp.
- Quy định thứ tự gộp cố định để tăng tính tái lập.
- Dùng kỹ thuật cộng ổn định số học hoặc kiểu dữ liệu thập phân chính xác khi cần, đồng thời đánh giá lại tính chất của bộ gộp.

Không thể chỉ kiểm tra một vài ví dụ số học rồi khẳng định một bộ gộp `number` có tính kết hợp tuyệt đối trên mọi giá trị.

## 9. Tác dụng phụ, thất bại và xử lý lặp

Giả sử callback của phép gấp ghi nhật ký, thay đổi biến chia sẻ hoặc gọi API:

```ts
let processed = 0;

function countWithSideEffect(
  total: number,
  value: number,
): number {
  processed += 1; // Tác dụng phụ phụ thuộc số lần được gọi
  return total + value;
}
```

Phần tính tổng có thể trông giống phép cộng kết hợp, nhưng `processed` là trạng thái bên ngoài. Khi chia phần, gọi lại phần đã thất bại, hoặc thay đổi cách gộp, tổng giá trị và số tác dụng phụ có thể không còn quan hệ như dự kiến. Nên tách **phép biến đổi thuần** và **thao tác I/O**, đặt tác dụng phụ tại ranh giới có cơ chế kiểm soát riêng.

Một điều kiện khác trong hệ phân tán là **bản ghi hoặc kết quả cục bộ có thể bị gửi lại**. Tổng hợp bằng cộng không lũy đẳng:

```ts
const firstPartial = 120;
const secondPartial = 80;

const expected = firstPartial + secondPartial;             // 200
const duplicated = firstPartial + firstPartial + secondPartial; // 320
```

Tính kết hợp không bảo đảm tính đúng khi cùng một phần kết quả được áp dụng hai lần. Muốn tổng hợp tin cậy cần chính sách như xử lý đúng một lần theo định nghĩa của hệ thống, khử trùng lặp bằng mã định danh, hoặc thiết kế bộ gộp có đặc tính phù hợp với cơ chế gửi lại. **Đừng đánh đồng tính kết hợp với tính lũy đẳng.**

Nếu một nhóm thất bại, việc có thể tính lại nhóm đó phụ thuộc vào dữ liệu đầu vào ổn định, phép tính thuần và cách hệ thống quản lý kết quả gộp. Thứ tự phát sinh ngoại lệ cũng có thể thay đổi khi thực thi đồng thời; cần quy định chiến lược thất bại nếu điều này ảnh hưởng ý nghĩa nghiệp vụ.

## 10. Quy trình thiết kế một phép tổng hợp có thể chia phần

Hãy thực hiện lần lượt:

**Bước 1 — Xác định kết quả và miền dữ liệu.** Ví dụ: cần tổng doanh thu hợp lệ theo đơn hàng, dữ liệu có thể rỗng, mọi số tiền là số nguyên không âm, giới hạn số lượng đơn và tổng tiền đã biết.

**Bước 2 — Chọn trạng thái tổng hợp.** Tổng là một số; trung bình cần `{sum, count}`; số lần chuyển trạng thái cần thêm phần tử đầu/cuối.

**Bước 3 — Xác định phần tử đơn vị và bộ gộp.** Kiểm tra cả `combine(empty, x)` và `combine(x, empty)`.

**Bước 4 — Chứng minh hoặc kiểm tra có hệ thống tính kết hợp.** Đảm bảo phép gộp thật sự biểu diễn cùng một thao tác nối dữ liệu. Đừng chỉ dựa vào việc nó có tên là `merge` hay `reduce`.

**Bước 5 — Xác định quy tắc thứ tự.** Nếu kết hợp mà không giao hoán, giữ thứ tự các phân đoạn và thứ tự các phần tử trong từng phân đoạn.

**Bước 6 — Kiểm tra ranh giới, số học và tác dụng phụ.** Xem có dữ liệu liên quan qua hai nhóm, làm tròn, tràn số, ghi ra hệ ngoài hoặc xử lý lại khi lỗi không.

**Bước 7 — Đo hiệu năng.** Trước khi tăng số worker, đo chi phí gộp và vận chuyển dữ liệu; với tập nhỏ, `reduce` tuần tự đơn giản có thể nhanh và dễ kiểm soát hơn.

### Kiểm tra các định luật bằng ví dụ

Với phép gộp thống kê `combineStats`, có thể viết kiểm tra:

```ts
const a: Stats = { sum: 10, count: 1 };
const b: Stats = { sum: 20, count: 2 };
const c: Stats = { sum: 30, count: 3 };

const left = combineStats(combineStats(a, b), c);
const right = combineStats(a, combineStats(b, c));

console.log(left.sum === right.sum && left.count === right.count);
// true đối với dữ liệu nhỏ này

const sameAsA = combineStats(emptyStats, a);
console.log(sameAsA.sum === a.sum && sameAsA.count === a.count);
// true
```

Kiểm tra trên vài giá trị chỉ chứng minh **các ví dụ cụ thể**. Có thể tăng mức tự tin bằng kiểm thử dựa trên thuộc tính (*property-based testing*) với nhiều bộ ba, đặc biệt có nhóm rỗng, giá trị âm, giá trị lớn, dữ liệu trùng, số thực gần giới hạn hoặc trường hợp giáp ranh. Bằng chứng toán học vẫn cần thiết nếu hệ thống đòi hỏi kết quả chính xác theo mọi đầu vào cho phép.

## 11. Bài tập ứng dụng

### Bài tập 1 — Phân biệt kết hợp và giao hoán

Cho các kết quả nhóm `"X"`, `"Y"`, `"Z"`, gộp bằng phép nối chuỗi.

1. So sánh `("X" + "Y") + "Z"` và `"X" + ("Y" + "Z")`.
2. So sánh `"X" + "Y"` và `"Y" + "X"`.
3. Có được gộp các nhóm theo thứ tự hoàn thành bất kỳ không?

**Gợi ý đáp án:** Hai cách đặt ngoặc ở câu 1 đều cho `"XYZ"`; câu 2 cho `"XY"` và `"YX"`; câu 3 không được nếu thứ tự là một phần yêu cầu đầu ra.

### Bài tập 2 — Tìm phần tử đơn vị

Xác định phần tử đơn vị cho phép nhân số nguyên, phép nối danh sách và phép hợp tập hợp. Giải thích vai trò của phần tử đơn vị khi một phân đoạn không có dữ liệu.

**Gợi ý đáp án:** Lần lượt là `1`, danh sách rỗng `[]` và tập rỗng. Gộp kết quả của phần trống không làm thay đổi các phần khác.

### Bài tập 3 — Tổng hợp điểm trung bình

Một phân đoạn có `sum = 180, count = 4`; phân đoạn kia có `sum = 90, count = 2`. Tính trung bình toàn cục bằng trạng thái gộp được. Vì sao không được giả định “lấy trung bình các trung bình” là đúng cho mọi trường hợp?

**Gợi ý đáp án:** `sum = 270`, `count = 6`, trung bình bằng `45`. Trung bình của các trung bình nhóm chỉ tình cờ đúng khi cách phân nhóm có trọng số phù hợp; với kích thước nhóm khác nhau cần dùng tổng và số lượng.

### Bài tập 4 — Dữ liệu ranh giới

Cho chuỗi `["A", "B", "B", "C", "C"]` chia thành `["A", "B"]` và `["B", "C", "C"]`. Tính số lần đổi trạng thái bằng `summarizeSegment` và `combineSegments`, rồi giải thích vai trò của `first` và `last`.

**Gợi ý đáp án:** Nhóm trái có một lần đổi, nhóm phải có một lần đổi, cặp ranh giới `"B"`–`"B"` không tăng thêm. Tổng là `2`. `first` và `last` giúp kiểm tra cặp nằm giữa hai nhóm; nếu bỏ chúng, không thể xác định điều chỉnh ranh giới từ các bộ đếm riêng lẻ.

### Bài tập 5 — Hệ thống xử lý lại nhóm

Một dịch vụ đã cộng doanh thu từ nhóm `C1` rồi nhận lại cùng kết quả `C1` do cơ chế gửi lại. Có thể viện dẫn tính kết hợp của phép cộng để khẳng định tổng vẫn đúng không? Cần bổ sung điều gì?

**Gợi ý đáp án:** Không. Phép cộng không lũy đẳng; cần cơ chế theo dõi nhóm đã áp dụng hoặc xử lý trùng theo mã định danh, cùng chính sách xác nhận kết quả và phục hồi lỗi.

## 12. Ghi nhớ

**Tính kết hợp cho phép thay đổi cách nhóm; tính giao hoán mới cho phép đổi thứ tự.** Để chia nhỏ phép tổng hợp an toàn, cần một **trạng thái trung gian gộp được**, một **phần tử đơn vị đúng**, cùng quy tắc bảo toàn ý nghĩa của dữ liệu gốc. Fold là cách biểu đạt phép tổng hợp; nó chỉ trở thành cơ sở cho phân tán hoặc song song khi các điều kiện đó thực sự thỏa mãn. Trong thực tế, hãy kiểm tra thêm sai số số thực, phụ thuộc qua ranh giới, tác dụng phụ, xử lý lặp và chi phí vận hành trước khi triển khai.
