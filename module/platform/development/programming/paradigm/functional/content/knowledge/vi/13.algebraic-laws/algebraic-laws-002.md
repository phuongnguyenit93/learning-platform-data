# Tính đóng, kết hợp, giao hoán và lũy đẳng của phép toán

Trong **lập trình hàm (Functional Programming)**, việc viết một hàm thuần khiết chỉ là bước đầu. Khi ghép nhiều phép biến đổi, dùng `fold/reduce`, xử lý dữ liệu theo lô hoặc tính toán song song, ta còn cần biết **phép toán kết hợp dữ liệu tuân theo những quy luật nào**. Những quy luật này thuộc nền tảng đại số: **tính đóng** (*closure*), **tính kết hợp** (*associativity*), **tính giao hoán** (*commutativity*) và **tính lũy đẳng** (*idempotence*).

Ví dụ, cộng số nguyên có thể gộp theo nhiều nhóm và đảo vị trí các số hạng mà không đổi kết quả toán học. Nối chuỗi có thể đổi nhóm, nhưng đổi thứ tự sẽ làm nội dung khác đi. Hợp hai tập hợp còn có thêm đặc điểm: gộp một tập với chính nó không tạo phần tử mới. Phân biệt chính xác những tính chất này giúp ta chọn cấu trúc dữ liệu, tránh lỗi khi tối ưu chương trình và suy luận về tác dụng phụ.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phát biểu bốn tính chất dưới dạng công thức và xác định **tập dữ liệu đang xét**.
2. Đưa ra ví dụ và phản ví dụ cho từng tính chất, thay vì dựa vào trực giác hoặc tên hàm.
3. Phân biệt phép gộp **kết hợp**, **giao hoán**, **lũy đẳng** và điều kiện có **phần tử đơn vị**.
4. Áp dụng các quy luật khi thiết kế `reduce`, phép gộp trạng thái và công việc chia lô.
5. Nhận diện giới hạn của quy luật toán học trong chương trình thực tế: số dấu phẩy động, thứ tự dữ liệu, tính thuần khiết và tác dụng phụ.

## 1. Trước hết phải xác định phép toán và miền giá trị

Giả sử có một tập hợp `S` và phép toán hai ngôi `⊕`. Ta viết:

\[
\oplus : S \times S \longrightarrow S.
\]

Biểu thức `a ⊕ b` biểu thị việc kết hợp hai phần tử `a`, `b` theo một quy tắc xác định. Trong lập trình, đó có thể là hàm `combine(a, b)`.

Ví dụ:

- Với `S = \mathbb{Z}` (tập số nguyên), `⊕` có thể là phép cộng.
- Với `S` là tập các chuỗi, `⊕` có thể là phép nối chuỗi.
- Với `S` là tập các tập con của một tập nền `U`, `⊕` có thể là phép hợp `∪`.
- Với `S` là tập các số nguyên không âm, `⊕` có thể là phép lấy giá trị lớn hơn `max`.

**Tính chất luôn gắn với cả phép toán lẫn tập `S`.** Nói “phép trừ có tính đóng” mà không chỉ rõ miền giá trị là một phát biểu thiếu thông tin. Ví dụ phép trừ đóng trên `\mathbb{Z}` nhưng không đóng trên `\mathbb{N}_0 = \{0,1,2,\ldots\}`.

Để tránh nhầm lẫn, trong bài ta dùng `\mathbb{N}_0` cho tập số nguyên không âm, `\mathbb{Z}` cho tập số nguyên và `\mathcal{P}(U)` cho tập tất cả các tập con của `U`.

Khi nói hai kết quả **bằng nhau**, cũng cần xác định cách so sánh. Với số nguyên toán học, ta so sánh giá trị số. Với tập hợp, hai tập bằng nhau khi **có cùng phần tử**, bất kể thứ tự liệt kê. Với đối tượng trong chương trình, hai đối tượng có thể khác tham chiếu nhưng biểu diễn cùng dữ liệu nghiệp vụ.

## 2. Tính đóng (closure)

Một phép toán `⊕` có **tính đóng trên `S`** khi:

\[
\forall a,b \in S,\quad a \oplus b \in S.
\]

Nói cách khác: **lấy hai giá trị hợp lệ trong cùng miền, kết quả vẫn nằm trong miền đó**.

### 2.1. Ví dụ và phản ví dụ

| Miền `S` và phép toán | Đóng? | Vì sao? |
|---|---|---|
| `\mathbb{N}_0` với cộng `+` | Có | Tổng hai số nguyên không âm vẫn nguyên không âm |
| `\mathbb{N}_0` với trừ `-` | Không | `2 - 5 = -3` không thuộc `\mathbb{N}_0` |
| `\mathbb{Z}` với trừ `-` | Có | Hiệu hai số nguyên vẫn là số nguyên |
| `\mathbb{Z}` với chia `/` | Không | `1 / 2` không phải số nguyên; chia cho `0` còn không xác định |
| Chuỗi với nối chuỗi | Có | Nối hai chuỗi vẫn tạo chuỗi |
| `\mathcal{P}(U)` với hợp `∪` | Có | Hợp hai tập con của `U` vẫn là tập con của `U` |
| `\mathbb{N}_0` với `max` | Có | Kết quả là một trong hai số nguyên không âm |

Một nguyên nhân hay gây nhầm lẫn là **đổi miền giá trị mà quên xem lại luật**. Phép cộng đóng trên số nguyên toán học; nhưng trong kiểu `number` của JavaScript, tính toán có thể tràn thành `Infinity`, mất độ chính xác hoặc gặp `NaN`. Nếu “miền hợp lệ” của ứng dụng là **số nguyên an toàn**, thì hàm cộng thực tế không tự bảo đảm đóng trên miền ấy: hai số đầu vào an toàn có thể có tổng vượt giới hạn.

### 2.2. Tính đóng trong thiết kế kiểu dữ liệu

Khi viết hàm kết hợp, một chữ ký kiểu rõ ràng thường là:

```ts
type Combine<T> = (left: T, right: T) => T;

const combineNames: Combine<string> = (left, right) =>
  left + right;
```

Chữ ký `(T, T) => T` làm rõ **ý định đóng**: đầu vào và đầu ra cùng một kiểu. Tuy nhiên, kiểm tra kiểu TypeScript **không chứng minh mọi ràng buộc nghiệp vụ**. Ví dụ, “số nguyên không âm dưới một giới hạn”, “chuỗi không rỗng”, “số tiền hợp lệ” là các miền con có điều kiện mà kiểu `number` hay `string` thông thường chưa mô tả hết.

Để chứng minh tính đóng trên miền con đó, cần xét **quy tắc chuyển**, các tiền điều kiện và mọi trường hợp biên. Một hàm có thể trả đúng kiểu `T` nhưng vẫn tạo ra giá trị không hợp lệ theo quy định nghiệp vụ.

## 3. Tính kết hợp (associativity)

Một phép toán có **tính kết hợp** khi:

\[
\forall a,b,c \in S,\quad
(a \oplus b) \oplus c = a \oplus (b \oplus c).
\]

Tính kết hợp cho phép **đổi cách đặt ngoặc để nhóm các phép tính**, trong khi **thứ tự của `a`, `b` và `c` được giữ nguyên**.

### 3.1. Ví dụ có tính kết hợp

**Phép cộng số nguyên toán học:**

\[
(2+3)+4 = 2+(3+4) = 9.
\]

**Nối chuỗi:**

```text
("ab" + "cd") + "ef" = "abcdef"
"ab" + ("cd" + "ef") = "abcdef"
```

**Hợp tập hợp:**

\[
(A\cup B)\cup C = A\cup(B\cup C).
\]

**Hợp thành hàm:** nếu các kiểu đầu vào/đầu ra tương thích, ta cũng có:

\[
(f\circ g)\circ h = f\circ(g\circ h).
\]

Đây là lý do việc xếp nhóm những hàm thuần khiết theo một pipeline thường không làm thay đổi ý nghĩa phép hợp thành, miễn là không đổi thứ tự thực sự áp dụng các hàm.

### 3.2. Phản ví dụ: phép trừ

\[
(10-5)-2 = 3,\qquad
10-(5-2) = 7.
\]

Hai kết quả khác nhau. Do đó phép trừ **không có tính kết hợp**, kể cả khi miền giá trị là `\mathbb{Z}` và phép trừ có tính đóng.

Điều này cho thấy **tính đóng không kéo theo tính kết hợp**. Một phép toán có thể luôn tạo ra giá trị cùng miền nhưng thay cách nhóm là đổi kết quả.

### 3.3. Hệ quả khi chia lô hoặc xử lý song song

Giả sử dữ liệu theo thứ tự `[a,b,c,d]`. Nếu phép `⊕` kết hợp, về mặt toán học:

```text
(((a ⊕ b) ⊕ c) ⊕ d)
          =
((a ⊕ b) ⊕ (c ⊕ d))
```

Ta có thể tổng hợp hai **lô liên tiếp** rồi kết hợp kết quả mà vẫn giữ thứ tự phần tử. Khi các lô được trộn hoặc đổi thứ tự, cần xem xét **tính giao hoán** ở phần tiếp theo.

> **Giới hạn số dấu phẩy động:** Trên số thực toán học, phép cộng kết hợp. Nhưng với `number` của JavaScript, làm tròn số có thể làm mất tính kết hợp chính xác. Ví dụ `(1e16 + -1e16) + 1` cho `1`, còn `1e16 + (-1e16 + 1)` cho `0`. Vì thế thay đổi cách nhóm khi tính tổng số dấu phẩy động có thể thay đổi kết quả thực tế. Không mặc định được phép tối ưu phép cộng `number` như phép cộng trên số thực chính xác.

## 4. Tính giao hoán (commutativity)

Một phép toán có **tính giao hoán** khi:

\[
\forall a,b \in S,\quad
a \oplus b = b \oplus a.
\]

Tính giao hoán cho phép **đảo vị trí các toán hạng** mà không đổi kết quả.

### 4.1. Ví dụ

**Cộng số nguyên:**

\[
4+7 = 7+4.
\]

**Hợp tập hợp:**

\[
A\cup B = B\cup A.
\]

**Lấy giá trị lớn hơn:**

\[
\max(a,b) = \max(b,a).
\]

**Nối chuỗi không giao hoán:**

```text
"functional" + "programming" = "functionalprogramming"
"programming" + "functional" = "programmingfunctional"
```

Nối chuỗi **kết hợp** nhưng **không giao hoán**. Vì vậy có thể thay ngoặc khi nối nhiều chuỗi nhưng không thể đảo thứ tự đoạn văn bản. Hợp thành hàm cũng thường không giao hoán:

```ts
const double = (x: number): number => x * 2;
const plusOne = (x: number): number => x + 1;

const firstDouble = plusOne(double(3)); // 7
const firstPlusOne = double(plusOne(3)); // 8
```

### 4.2. Kết hợp và giao hoán là hai câu hỏi khác nhau

| Tính chất | Cho phép thay đổi gì? | Không tự cho phép điều gì? |
|---|---|---|
| **Kết hợp** | Cách đặt ngoặc, nhóm các phần tử | Đảo vị trí `a` và `b` |
| **Giao hoán** | Thứ tự của hai toán hạng | Đổi cách nhóm ba toán hạng nếu phép toán không kết hợp |

Trong các phép xử lý dữ liệu song song, nếu có **cả kết hợp lẫn giao hoán**, ta có nhiều tự do hơn để phân nhóm và sắp xếp thứ tự kết hợp các kết quả. Nếu chỉ có tính kết hợp, việc kết hợp kết quả từ các lô **phải bảo toàn thứ tự có ý nghĩa** của dữ liệu.

## 5. Tính lũy đẳng (idempotence)

Một phép toán hai ngôi có **tính lũy đẳng** khi:

\[
\forall a \in S,\quad a \oplus a = a.
\]

Nói cách khác, **kết hợp một giá trị với chính nó không làm tăng hay thay đổi kết quả**.

### 5.1. Những phép toán lũy đẳng

**Hợp tập hợp:**

\[
A\cup A = A.
\]

**Giao tập hợp:**

\[
A\cap A = A.
\]

**Giá trị lớn nhất và nhỏ nhất:**

\[
\max(a,a)=a,\qquad \min(a,a)=a.
\]

**Logic Boolean:**

\[
p\lor p=p,\qquad p\land p=p.
\]

### 5.2. Những phép toán không lũy đẳng

**Cộng số nguyên:**

\[
5+5 = 10 \ne 5.
\]

**Nối chuỗi:**

```text
"ha" + "ha" = "haha" ≠ "ha"
```

**Nối danh sách** cũng không lũy đẳng vì các phần tử có thể xuất hiện hai lần:

```ts
const names = ["An", "Bình"];
const doubled = [...names, ...names];
// ["An", "Bình", "An", "Bình"]
```

Nếu nhu cầu nghiệp vụ là lưu các **giá trị duy nhất**, mô hình tập hợp với phép hợp phù hợp hơn. Nếu nhu cầu là ghi nhận mọi lần xuất hiện, phép nối danh sách lại phù hợp hơn; tự ý bỏ bản ghi trùng sẽ làm mất thông tin.

### 5.3. Phân biệt phép toán lũy đẳng và hàm lũy đẳng

Trong lập trình còn có khái niệm **hàm một ngôi lũy đẳng**:

\[
f(f(x)) = f(x).
\]

Ví dụ chuẩn hóa chuỗi:

```ts
function normalizeLabel(input: string): string {
  return input.trim().toLowerCase();
}

const once = normalizeLabel("  Functional  ");
const twice = normalizeLabel(once);
// once === twice === "functional"
```

Với phép toán hai ngôi, công thức là `a ⊕ a = a`. Với phép biến đổi một ngôi, công thức là `f(f(x))=f(x)`. **Hai định nghĩa gần về tinh thần nhưng không cùng một loại đối tượng toán học**.

Trong thực tế, từ “idempotent” còn được dùng để mô tả thao tác cập nhật trạng thái lặp lại nhiều lần mà **trạng thái đích cuối cùng không đổi**. Điều đó không có nghĩa thao tác không sinh thêm log, yêu cầu mạng hay tác dụng phụ quan sát được. Khi thiết kế retry, phải xác định rõ **đối tượng nào được yêu cầu giữ nguyên**.

## 6. Bảng tổng hợp bốn tính chất

Các kết luận trong bảng sau được hiểu **trên đúng miền `S` được chỉ ra**, với phép toán và khái niệm bằng nhau như trong toán học.

| Miền và phép toán | Đóng | Kết hợp | Giao hoán | Lũy đẳng |
|---|:---:|:---:|:---:|:---:|
| `\mathbb{Z}`, cộng | Có | Có | Có | Không |
| `\mathbb{Z}`, trừ | Có | Không | Không | Không |
| `\mathbb{N}_0`, trừ | Không | Không | Không | Không |
| Chuỗi, nối chuỗi | Có | Có | Không | Không |
| `\mathcal{P}(U)`, hợp tập hợp | Có | Có | Có | Có |
| `\mathcal{P}(U)`, giao tập hợp | Có | Có | Có | Có |
| `\mathbb{N}_0`, `max` | Có | Có | Có | Có |
| Boolean, `AND` | Có | Có | Có | Có |
| Boolean, `OR` | Có | Có | Có | Có |

Đọc bảng theo **hàng**, không suy đoán tính chất từ tên phép toán. `max` trên tập số nguyên không âm có bốn tính chất; nhưng nếu hàm trong code đọc trạng thái ngoài hoặc thay đổi giá trị đầu vào, ta chưa thể đem toàn bộ phép tính đó đối chiếu trực tiếp với phép `max` toán học.

## 7. Phần tử đơn vị và những cấu trúc đại số liên quan

Bốn tính chất trên thường xuất hiện cạnh **phần tử đơn vị (identity element)**. Một giá trị `e∈S` là đơn vị hai phía của phép `⊕` nếu:

\[
\forall a\in S,\quad e\oplus a = a = a\oplus e.
\]

Ví dụ:

- Phép cộng số nguyên có phần tử đơn vị là `0`.
- Phép nhân số nguyên có phần tử đơn vị là `1`.
- Phép nối chuỗi có phần tử đơn vị là chuỗi rỗng `""`.
- Hợp tập hợp có phần tử đơn vị là tập rỗng `∅`.
- Giao các tập con của tập nền `U` có phần tử đơn vị là `U`.
- `max` trên **số nguyên không âm** có đơn vị là `0`; nếu cho phép số nguyên âm tùy ý thì `0` không còn là đơn vị của `max`.

Từ đây có một số khái niệm thường được nhắc trong lập trình hàm:

| Cấu trúc | Các điều kiện cốt lõi | Ví dụ |
|---|---|---|
| **Semigroup** (nửa nhóm) | Phép toán hai ngôi **đóng và kết hợp** trên `S` | Nối chuỗi |
| **Monoid** (vị nhóm) | Semigroup **có phần tử đơn vị** | Nối chuỗi với `""` |
| **Commutative monoid** (vị nhóm giao hoán) | Monoid **thêm giao hoán** | Cộng số nguyên với `0` |
| **Band** (dải) | Semigroup **thêm lũy đẳng** | Gộp tập hợp bằng hợp |
| **Semilattice** (nửa dàn) | Phép toán **kết hợp, giao hoán và lũy đẳng** | Hợp tập hợp, giao tập hợp |

Không phải mọi monoid đều giao hoán hay lũy đẳng. Phép nối chuỗi là một **monoid không giao hoán**, còn phép cộng số nguyên là **commutative monoid nhưng không lũy đẳng**.

Mối liên hệ giữa `fold` và monoid rất thiết thực: khi có phép gộp kết hợp và phần tử đơn vị, ta có cách tự nhiên để gấp một danh sách, kể cả danh sách rỗng. Khi phép gộp đồng thời giao hoán hoặc lũy đẳng, ta có thêm bảo đảm cho một số kiểu thay đổi thứ tự hay xử lý dữ liệu trùng.

## 8. Hiện thực phép gộp có luật trong TypeScript

Giả sử hệ thống học tập lưu các **thẻ chủ đề duy nhất** của mỗi khóa học. Ta muốn gộp các thẻ từ nhiều nguồn mà không thêm phần tử trùng. Mô hình phù hợp là **tập hợp** thay vì danh sách.

```ts
type Tag = "functional" | "typescript" | "math" | "testing";
type Tags = ReadonlySet<Tag>;

function unionTags(left: Tags, right: Tags): Tags {
  return new Set<Tag>([...left, ...right]);
}

const emptyTags: Tags = new Set<Tag>();

const first: Tags = new Set(["functional", "typescript"]);
const second: Tags = new Set(["math", "functional"]);

const merged = unionTags(first, second);
// Tập phần tử của merged:
// {"functional", "typescript", "math"}
```

Trong ví dụ này:

1. **Đóng:** hợp hai giá trị kiểu `Tags` vẫn là một tập thẻ hợp lệ.
2. **Kết hợp:** `unionTags(unionTags(a,b),c)` và `unionTags(a,unionTags(b,c))` có cùng phần tử.
3. **Giao hoán:** `unionTags(a,b)` và `unionTags(b,a)` có cùng phần tử.
4. **Lũy đẳng:** `unionTags(a,a)` có cùng phần tử với `a`.
5. **Đơn vị:** hợp với `emptyTags` không làm thay đổi tập phần tử.

Hàm `unionTags` tạo `Set` mới thay vì sửa `left` hoặc `right`. Điều này giúp phần biến đổi dễ suy luận và tái sử dụng đầu vào.

> **Hai lưu ý về JavaScript/TypeScript:** `ReadonlySet` chỉ là hợp đồng kiểu ở thời điểm kiểm tra mã; bản thân đối tượng `Set` vẫn có thể bị thay đổi thông qua tham chiếu khác tại runtime. Ngoài ra, `Set` giữ **thứ tự chèn** khi duyệt. Vì vậy các luật ở đây nói về **bằng nhau theo tập phần tử**, không bảo đảm hai phép gộp đảo thứ tự sẽ cho cùng chuỗi khi lập tức chuyển thành mảng. Nếu đầu ra yêu cầu thứ tự ổn định, hãy sắp xếp theo quy tắc rõ ràng ở bước xuất dữ liệu.

### 8.1. Dùng `reduce` với phần tử đơn vị

```ts
const tagGroups: readonly Tags[] = [
  new Set(["functional", "math"]),
  new Set(["typescript"]),
  new Set(["math", "testing"])
];

const allTags = tagGroups.reduce<Tags>(
  unionTags,
  emptyTags
);
// Tập phần tử:
// {"functional", "math", "typescript", "testing"}

const noGroups: readonly Tags[] = [];
const noTags = noGroups.reduce<Tags>(unionTags, emptyTags);
// noTags là tập rỗng.
```

Lựa chọn phần tử đơn vị đúng giúp `reduce` xử lý tập dữ liệu rỗng mà không cần giả định luôn có phần tử đầu tiên. Với phép nối chuỗi, đơn vị là `""`; với cộng số nguyên, đơn vị là `0`. **Đơn vị phải phù hợp với phép toán và miền giá trị**, không phải luôn chọn số `0`.

### 8.2. Gộp theo lô và thay đổi thứ tự

Nhờ tính kết hợp:

```ts
const leftBatch = unionTags(tagGroups[0], tagGroups[1]);
const rightBatch = tagGroups[2];

const combined = unionTags(leftBatch, rightBatch);
// Có cùng tập thẻ với allTags.
```

Nhờ tính giao hoán, ta còn có thể đổi vị trí các lô mà **tập phần tử** không đổi. Nhờ tính lũy đẳng, nếu cùng một **nhóm thẻ** bị gộp hai lần thì tập kết quả vẫn như cũ. Nhưng các thuộc tính đó chỉ đúng với **giá trị tập hợp** được nêu trong mô hình; chúng không tự động bảo đảm mọi thao tác ngoại vi cũng an toàn khi chạy lặp hoặc chạy song song.

### 8.3. Tính trung bình: đừng gộp trực tiếp các số trung bình

Giả sử có hai nhóm điểm:

```text
Nhóm A: [8, 10]  → average = 9, count = 2
Nhóm B: [3]      → average = 3, count = 1
```

Lấy trung bình của hai trung bình sẽ sai:

\[
\frac{9+3}{2}=6
\quad\ne\quad
\frac{8+10+3}{3}=7.
\]

Một accumulator tốt phải giữ **tổng và số lượng**. Khi đó phép gộp hai trạng thái là:

```ts
type Stats = Readonly<{
  sum: bigint;
  count: bigint;
}>;

const emptyStats: Stats = { sum: 0n, count: 0n };

function combineStats(a: Stats, b: Stats): Stats {
  return {
    sum: a.sum + b.sum,
    count: a.count + b.count
  };
}

const groupA: Stats = { sum: 18n, count: 2n };
const groupB: Stats = { sum: 3n, count: 1n };
const totalStats = combineStats(groupA, groupB);
// { sum: 21n, count: 3n }

const average = Number(totalStats.sum) / Number(totalStats.count);
// 7
```

Ta dùng `bigint` để minh họa phép cộng số nguyên chính xác trong quá trình tích lũy. Phép gộp `combineStats` **đóng, kết hợp, giao hoán và có đơn vị `emptyStats`** trên miền các trạng thái `sum` nguyên, `count` nguyên không âm. Nó **không lũy đẳng**: gộp một trạng thái với chính nó làm cả tổng và số lượng tăng gấp đôi. Vì vậy loại accumulator này phù hợp cho phân nhóm và gộp lô **không trùng**, nhưng không thể tự chống đếm trùng.

Ở bước cuối, chuyển một `bigint` quá lớn sang `number` có thể làm mất độ chính xác; ứng dụng thực cần chiến lược chia/làm tròn phù hợp với miền dữ liệu. Không được tính trung bình khi `count = 0n` nếu chưa có chính sách biểu diễn dữ liệu rỗng.

## 9. Hệ quả với tối ưu hóa, song song và xử lý lại

Các luật đại số trả lời những câu hỏi khác nhau trong thiết kế:

| Nhu cầu | Luật quan trọng | Giới hạn cần nhớ |
|---|---|---|
| Gộp kết quả thành các nhóm/lô khác nhau | **Kết hợp** | Nếu không giao hoán, vẫn phải giữ thứ tự các lô |
| Cho phép thay đổi thứ tự xử lý | **Giao hoán** và thường **kết hợp** | Đúng theo quan hệ bằng nhau đã chọn |
| Xử lý dữ liệu rỗng bằng `reduce` | **Phần tử đơn vị** | Cần chứng minh đơn vị cho đúng miền |
| Gộp cùng một giá trị hai lần mà không đổi kết quả | **Lũy đẳng** | Chỉ áp dụng với giá trị và phép gộp đã xét |
| Tiếp tục gộp sau mỗi bước mà không ra khỏi kiểu hợp lệ | **Đóng** | Kiểu dữ liệu chưa đủ để chứng minh bất biến nghiệp vụ |

Một tình huống thực tế là tổng hợp các quyền truy cập. Nếu quyền được biểu diễn như tập hợp tên quyền, phép hợp có tính kết hợp, giao hoán và lũy đẳng; cùng quyền xuất hiện trong hai nguồn không tạo ra hai quyền khác nhau.

Một tình huống khác là tính tổng doanh thu: phép cộng các giá trị tiền chính xác có thể kết hợp và giao hoán, nhưng **không lũy đẳng**. Nếu hệ thống nhận cùng giao dịch hai lần, tổng sẽ bị cộng hai lần. Muốn xử lý lặp, cần **danh tính giao dịch** và cơ chế loại bản ghi trùng theo chính sách rõ ràng; luật của phép cộng không thay thế cơ chế đó.

### 9.1. Idempotence không đồng nghĩa “thực hiện đúng một lần”

Giả sử thao tác cập nhật “đặt trạng thái đơn hàng thành `paid`” được áp dụng nhiều lần và **trạng thái cuối** luôn là `paid`. Phép cập nhật trạng thái có thể lũy đẳng theo khía cạnh này. Nhưng nếu mỗi lần gọi còn gửi email, ghi log có tính phí hoặc trừ tiền, những **tác dụng phụ** đó vẫn có thể lặp.

Do đó, với retry và hệ thống phân tán, hãy xác định cụ thể:

- **Cái gì cần lũy đẳng?** Giá trị hợp nhất, trạng thái lưu, hay toàn bộ tác dụng quan sát được?
- **Hai bản ghi được coi là trùng khi nào?** Cùng mã giao dịch, cùng phiên bản hay chỉ trùng nội dung?
- **Có yêu cầu thứ tự không?** Với lịch sử sự kiện, nối danh sách có thể đúng hơn hợp tập hợp.

Thiết kế theo phong cách hàm giúp tách **phép gộp dữ liệu thuần khiết** khỏi bước ghi cơ sở dữ liệu hoặc gửi yêu cầu mạng, làm cho việc kiểm tra luật của phần tính toán rõ ràng hơn.

### 9.2. Không suy ra quyền tối ưu từ tên hàm

Một hàm đặt tên `merge`, `sum` hoặc `union` không mặc nhiên sở hữu các luật tương ứng. Ví dụ:

```ts
type RecordValue = Readonly<{ id: string; value: string }>;

function chooseLast(
  _left: RecordValue,
  right: RecordValue
): RecordValue {
  return right;
}
```

Trên tập các `RecordValue`, `chooseLast` đóng, **kết hợp** và **lũy đẳng** (về giá trị được chọn), nhưng **không giao hoán** khi hai bản ghi khác nhau. Nó phù hợp với ý tưởng “giá trị phía phải ghi đè phía trái” trong một số tình huống, nhưng **đổi thứ tự dữ liệu sẽ đổi kết quả**.

Đây là phản ví dụ hữu ích cho việc nhầm “gộp” với “không phụ thuộc thứ tự”. Chọn luật cần thiết theo yêu cầu thực tế trước khi chọn cấu trúc tối ưu hóa.

## 10. Kiểm tra các quy luật bằng ví dụ và property-based testing

Một phép toán có tính chất đại số khi công thức đúng **với mọi giá trị hợp lệ** trong miền. Chạy vài ví dụ không tạo thành chứng minh tổng quát, nhưng có thể phát hiện lỗi cài đặt. Với một miền nhỏ có thể liệt kê đầy đủ, ta kiểm tra trực tiếp tất cả trường hợp; với miền lớn, dùng **property-based testing** để sinh nhiều dữ liệu và các trường hợp biên.

Ví dụ tự kiểm tra phép hợp tập hợp trong TypeScript:

```ts
function sameMembers<T>(
  left: ReadonlySet<T>,
  right: ReadonlySet<T>
): boolean {
  return (
    left.size === right.size &&
    [...left].every(value => right.has(value))
  );
}

function union<T>(
  left: ReadonlySet<T>,
  right: ReadonlySet<T>
): ReadonlySet<T> {
  return new Set([...left, ...right]);
}

const samples: ReadonlyArray<ReadonlySet<number>> = [
  new Set(),
  new Set([1]),
  new Set([2]),
  new Set([1, 2]),
  new Set([2, 3])
];

for (const a of samples) {
  // Lũy đẳng
  if (!sameMembers(union(a, a), a)) {
    throw new Error("Idempotence failed");
  }

  // Đơn vị
  if (!sameMembers(union(a, new Set()), a)) {
    throw new Error("Identity failed");
  }

  for (const b of samples) {
    // Giao hoán
    if (!sameMembers(union(a, b), union(b, a))) {
      throw new Error("Commutativity failed");
    }

    for (const c of samples) {
      // Kết hợp
      const left = union(union(a, b), c);
      const right = union(a, union(b, c));

      if (!sameMembers(left, right)) {
        throw new Error("Associativity failed");
      }
    }
  }
}
```

Đoạn mã **kiểm tra hữu hạn** các tập trong `samples`, không phải chứng minh toán học cho mọi tập có thể có. Hàm `sameMembers` cũng phù hợp với ví dụ `number` nguyên nhỏ ở trên; với phần tử là đối tượng, `Set.has` dựa trên danh tính tham chiếu chứ không tự thực hiện so sánh sâu theo nghiệp vụ.

Một hướng kiểm thử mạnh hơn là sinh đầu vào tự động theo miền hợp lệ và kiểm tra:

```text
closure:       combine(a, b) luôn thuộc miền S
associative:   combine(combine(a, b), c) = combine(a, combine(b, c))
commutative:   combine(a, b) = combine(b, a)
idempotent:    combine(a, a) = a
identity:      combine(e, a) = a = combine(a, e)
```

Khi kiểm thử bằng số dấu phẩy động, cần xác định **loại bằng nhau** và chính sách sai số; dùng một phép so sánh gần đúng không tự động khôi phục tính kết hợp cho mọi phép toán `number`. Với code có tác dụng phụ, không được chỉ kiểm tra giá trị trả về rồi kết luận rằng đổi thứ tự hay chạy lặp là an toàn.

## 11. Bài tập áp dụng

**Câu 1.** Phép trừ trên tập số nguyên có tính đóng không? Có tính kết hợp không? Hãy đưa một phản ví dụ cho tính chất không đúng.

**Câu 2.** Phép nối chuỗi có tính kết hợp nhưng không giao hoán. Điều đó cho phép tối ưu kiểu chia lô nào khi tạo một văn bản dài?

**Câu 3.** Vì sao `Set` với phép hợp phù hợp để gộp thẻ duy nhất, nhưng không phù hợp nếu yêu cầu ghi lại **mọi lần xuất hiện** của cùng một sự kiện?

**Câu 4.** Xét phép `chooseLast(a, b) = b` trên tập giá trị bất kỳ. Nó có đóng, kết hợp, giao hoán và lũy đẳng không? Giả sử tập có ít nhất hai giá trị khác nhau.

**Câu 5.** Hai lô điểm có trung bình lần lượt là `10` (10 phần tử) và `0` (1 phần tử). Trung bình chung có bằng `5` không? Hãy đề xuất kiểu accumulator phù hợp.

**Câu 6.** Một thao tác API ghi trạng thái `complete` là lũy đẳng theo giá trị trạng thái. Tại sao điều đó chưa đủ để khẳng định việc gửi cùng yêu cầu hai lần sẽ không sinh tác dụng phụ lặp?

<details>
<summary>Đáp án gợi ý</summary>

1. Phép trừ **đóng** trên `\mathbb{Z}` nhưng **không kết hợp**: `(10-5)-2=3`, còn `10-(5-2)=7`.
2. Có thể **đổi cách nhóm** các đoạn liên tiếp để nối theo lô, miễn là **không đổi thứ tự** các đoạn và không thêm/bớt nội dung.
3. Phép hợp **lũy đẳng**, nên gộp cùng sự kiện lần thứ hai không thêm thông tin; nếu mọi lần xuất hiện đều quan trọng, dùng danh sách hoặc cấu trúc có số lần xuất hiện.
4. **Đóng:** có; **kết hợp:** có vì cả hai cách đặt ngoặc đều lấy đối số cuối; **giao hoán:** không nếu hai giá trị khác nhau; **lũy đẳng:** có vì `chooseLast(a,a)=a`.
5. Không. Trung bình chung là `(10×10+0×1)/(10+1)=100/11`. Accumulator nên chứa `sum` và `count`, có phép gộp cộng từng trường.
6. Vì thao tác có thể còn gửi thông báo, trừ phí hoặc ghi nhật ký mỗi lần gọi. Cần bảo đảm idempotence tại **ranh giới tác dụng phụ** và xử lý trùng theo khóa thích hợp.

</details>

## Ghi nhớ

- **Tính đóng:** `a,b∈S ⇒ a⊕b∈S` — kết quả vẫn thuộc miền giá trị đã chọn.
- **Tính kết hợp:** `(a⊕b)⊕c = a⊕(b⊕c)` — có thể thay cách nhóm, giữ thứ tự.
- **Tính giao hoán:** `a⊕b = b⊕a` — có thể đổi thứ tự hai toán hạng.
- **Tính lũy đẳng:** `a⊕a = a` — gộp trùng một giá trị không đổi kết quả.
- **Phần tử đơn vị** cùng tính kết hợp tạo nền tảng của **monoid**; ba luật kết hợp, giao hoán và lũy đẳng mô tả một phép gộp kiểu **semilattice**.
- Trong lập trình hàm, quy luật đại số giúp lựa chọn `fold`, phép hợp thành và cách chia lô; khi áp dụng vào mã thật, phải xét **miền dữ liệu, cách so sánh, sai số số học, thứ tự và tác dụng phụ**.
