# Thiết kế trạng thái tích lũy bằng dữ liệu có ý nghĩa

Trong chương **Gấp và tích lũy** của lập trình hàm (*Functional Programming*), một phép **fold** xử lý lần lượt các phần tử và mang theo một **trạng thái tích lũy** (*accumulator*). Trạng thái này thường được gọi ngắn là `acc`. Với tổng các số, `acc` có thể chỉ là một số. Nhưng khi cần tính trung bình, lập báo cáo, phân nhóm hoặc theo dõi nhiều chỉ số, một biến số không còn diễn đạt đủ ý nghĩa.

Thiết kế tốt nghĩa là **chọn dữ liệu đại diện chính xác cho những gì đã biết sau khi xử lý một phần đầu vào**. Mỗi trường của accumulator cần có tên, kiểu, đơn vị và quy tắc cập nhật rõ ràng; các giá trị suy ra được nên để ở bước tạo kết quả cuối cùng. Khi đó phép fold trở thành một chuỗi biến đổi trạng thái có thể kiểm tra, hợp thành và suy luận.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt phần tử đầu vào, trạng thái trung gian và kết quả cuối cùng của một phép fold.
2. Thiết kế accumulator có ý nghĩa bằng kiểu dữ liệu và tên trường rõ ràng thay cho các biến hoặc vị trí mơ hồ.
3. Xác định trạng thái ban đầu, phép chuyển trạng thái, bất biến và quy tắc xử lý dữ liệu rỗng.
4. Viết phép tích lũy thuần khiết, không sửa dữ liệu cũ, và chỉ giữ thông tin cần thiết.
5. Nhận biết khi nào các accumulator có thể gộp để xử lý dữ liệu theo từng phần.

## 1. Fold là phép chuyển trạng thái có quy tắc

Một cách hình dung phép fold từ trái sang phải:

```text
Trạng thái ban đầu S₀
     │
     ├── nhận phần tử x₁ → S₁
     ├── nhận phần tử x₂ → S₂
     ├── nhận phần tử x₃ → S₃
     │                     ...
     └── nhận phần tử xₙ → Sₙ → tạo kết quả báo cáo
```

Về mặt mô hình, có một hàm chuyển:

\[
\operatorname{step}: S \times X \rightarrow S
\]

trong đó:

- `X` là kiểu một phần tử đầu vào;
- `S` là kiểu trạng thái tích lũy;
- `S_0` là trạng thái khởi tạo;
- `step` nhận trạng thái hiện tại và một phần tử, rồi trả về trạng thái tiếp theo.

Sau khi xử lý hết dữ liệu, ta có thể áp dụng thêm hàm `finalize: S \rightarrow R` để chuyển trạng thái nội bộ thành kiểu kết quả `R` dành cho người dùng. **Ba kiểu `X`, `S` và `R` có thể khác nhau**.

Trong TypeScript, phương thức `reduce` của mảng là một cách hiện thực fold:

```ts
const numbers = [4, 7, 9];

const total = numbers.reduce(
  (sum, current) => sum + current,
  0
);

// total === 20
```

Ở ví dụ này, accumulator là một số; phép chuyển là phép cộng; số `0` là trạng thái ban đầu. Nhưng nếu yêu cầu là **tính trung bình**, chỉ lưu tổng sẽ mất thông tin về số phần tử.

Điều đáng hỏi trước khi viết `reduce` là: *Sau khi đã xử lý một phần dữ liệu, ta cần ghi nhớ những gì để xử lý phần còn lại và tạo ra kết quả chính xác?*

## 2. Chọn trạng thái đủ thông tin: tổng và số lượng

Giả sử cần tính điểm trung bình của một danh sách. Một cách triển khai kém là lấy trung bình trực tiếp sau mỗi lần đọc điểm:

```ts
// SAI cho trung bình cộng thông thường.
const wrong = [10, 10, 0].reduce(
  (average, score) => (average + score) / 2,
  0
);

// wrong === 3.75; trung bình thực tế là 20 / 3.
```

Giá trị trung bình hiện tại **không tự chứa thông tin số lượng phần tử đã xử lý**. Để cập nhật đúng, có thể giữ cặp tổng và số lượng. Thay vì dùng mảng `[20, 3]`, ta đặt tên rõ ràng:

```ts
type ScoreAccumulator = Readonly<{
  count: number;
  sum: number;
}>;

const initialScoreState: ScoreAccumulator = {
  count: 0,
  sum: 0
};

function accumulateScore(
  state: ScoreAccumulator,
  score: number
): ScoreAccumulator {
  return {
    count: state.count + 1,
    sum: state.sum + score
  };
}

const scores: readonly number[] = [10, 10, 0];

const scoreState = scores.reduce<ScoreAccumulator>(
  accumulateScore,
  initialScoreState
);

// scoreState === { count: 3, sum: 20 }
```

Ở đây, `count` nói rõ số lượng phần tử; `sum` nói rõ tổng của chúng. Accumulator chỉ lưu thông tin cần cho lần xử lý tiếp theo. **Không cần lưu thêm trường `average`**, vì nó được tính từ hai trường trên.

Một bước tạo kết quả cuối cùng có thể mô hình hóa trường hợp không có dữ liệu:

```ts
type AverageResult =
  | Readonly<{ kind: "empty" }>
  | Readonly<{
      kind: "value";
      count: number;
      average: number;
    }>;

function finalizeAverage(
  state: ScoreAccumulator
): AverageResult {
  if (state.count === 0) {
    return { kind: "empty" };
  }

  return {
    kind: "value",
    count: state.count,
    average: state.sum / state.count
  };
}

const result = finalizeAverage(scoreState);
// { kind: "value", count: 3, average: 6.666666666666667 }

const emptyResult = finalizeAverage(initialScoreState);
// { kind: "empty" }
```

**Vì sao trạng thái rỗng cần được biểu diễn rõ?** Nếu trả về trung bình bằng `0` khi mảng rỗng, người đọc sẽ không phân biệt được “không có điểm” với “trung bình thật sự bằng 0”. Kiểu hợp (*discriminated union*) buộc mã sử dụng kết quả phải xét trạng thái `empty` hoặc `value`.

> **Giả định về miền dữ liệu:** Những ví dụ trên giả sử điểm đầu vào là các số hữu hạn, hợp lệ theo quy tắc nghiệp vụ. Trong JavaScript/TypeScript, kiểu `number` vẫn cho phép `NaN` và `Infinity`; nếu dữ liệu đến từ bên ngoài, cần kiểm tra trước khi đưa vào phép fold. Các số thập phân dạng dấu phẩy động cũng có sai số làm tròn.

### 2.1. Bất biến của accumulator

**Bất biến (invariant)** là điều phải đúng với trạng thái sau mọi bước. Với `ScoreAccumulator`, sau khi đọc `k` phần tử hợp lệ:

\[
\text{count} = k,\qquad
\text{sum} = \sum_{i=1}^{k} x_i.
\]

Có thể kiểm tra bất biến theo quy nạp:

1. **Khởi tạo:** trước khi đọc phần tử nào, `count = 0` và `sum = 0`.
2. **Chuyển bước:** nếu bất biến đúng sau `k` phần tử, `accumulateScore` tăng `count` thêm một và cộng phần tử thứ `k+1` vào `sum`, nên bất biến vẫn đúng.
3. **Kết thúc:** sau `n` phần tử, `sum / count` là trung bình của toàn bộ đầu vào nếu `n > 0`.

Đây là lợi ích quan trọng của một trạng thái có ý nghĩa: ta có thể **giải thích và chứng minh** tính đúng đắn thông qua ý nghĩa của trường dữ liệu, không chỉ qua việc chạy vài ví dụ.

## 3. Một accumulator nhiều trường cho báo cáo nghiệp vụ

Giả sử hệ thống cần tổng hợp các đơn hàng theo hai loại `book` (sách) và `course` (khóa học). Chỉ tính đơn đã thanh toán (`paid`), đếm số đơn bị bỏ qua và cho biết doanh thu theo từng loại.

Thay vì tạo các biến rời rạc `a`, `b`, `c` hoặc mảng `[total, count, ...]`, ta mô hình hóa yêu cầu bằng các kiểu nghiệp vụ:

```ts
type Category = "book" | "course";
type OrderStatus = "paid" | "pending" | "cancelled";

type Order = Readonly<{
  id: string;
  category: Category;
  status: OrderStatus;
  amountCents: number;
}>;

type CategoryTotals = Readonly<{
  orderCount: number;
  revenueCents: number;
}>;

type SalesAccumulator = Readonly<{
  overall: CategoryTotals;
  byCategory: Readonly<Record<Category, CategoryTotals>>;
  skippedCount: number;
}>;
```

Tên `amountCents` và `revenueCents` chỉ rõ **đơn vị nhỏ nhất của tiền**; tránh nhầm giữa đồng, xu, hoặc một giá trị đã nhân hệ số. Ví dụ giả định `amountCents` là số nguyên không âm trong giới hạn an toàn của `number`. Trong ứng dụng thực, đơn vị tiền phải được định nghĩa nhất quán theo từng loại tiền tệ; với giá trị rất lớn có thể cần `bigint` hoặc thư viện decimal.

### 3.1. Khởi tạo phản ánh ý nghĩa của dữ liệu rỗng

```ts
function emptyCategoryTotals(): CategoryTotals {
  return { orderCount: 0, revenueCents: 0 };
}

function emptySales(): SalesAccumulator {
  return {
    overall: emptyCategoryTotals(),
    byCategory: {
      book: emptyCategoryTotals(),
      course: emptyCategoryTotals()
    },
    skippedCount: 0
  };
}
```

Mỗi nhóm bắt đầu với `0` đơn và `0` doanh thu. Không dùng `null` nếu ý nghĩa của nhóm rỗng chính là “chưa có đơn, tổng bằng 0”. Ngược lại, với chỉ số *trung bình* hay *giá trị nhỏ nhất*, nhóm rỗng có thể cần một trường hợp riêng vì chưa tồn tại kết quả.

### 3.2. Hàm chuyển trạng thái thuần khiết

```ts
function addPaidOrder(
  totals: CategoryTotals,
  amountCents: number
): CategoryTotals {
  return {
    orderCount: totals.orderCount + 1,
    revenueCents: totals.revenueCents + amountCents
  };
}

function accumulateOrder(
  state: SalesAccumulator,
  order: Order
): SalesAccumulator {
  if (order.status !== "paid") {
    return {
      ...state,
      skippedCount: state.skippedCount + 1
    };
  }

  return {
    overall: addPaidOrder(
      state.overall,
      order.amountCents
    ),
    byCategory: {
      ...state.byCategory,
      [order.category]: addPaidOrder(
        state.byCategory[order.category],
        order.amountCents
      )
    },
    skippedCount: state.skippedCount
  };
}

const orders: readonly Order[] = [
  { id: "O1", category: "book", status: "paid", amountCents: 12000 },
  { id: "O2", category: "course", status: "pending", amountCents: 50000 },
  { id: "O3", category: "course", status: "paid", amountCents: 30000 }
];

const sales = orders.reduce<SalesAccumulator>(
  accumulateOrder,
  emptySales()
);

// sales.overall = { orderCount: 2, revenueCents: 42000 }
// sales.byCategory.book = { orderCount: 1, revenueCents: 12000 }
// sales.byCategory.course = { orderCount: 1, revenueCents: 30000 }
// sales.skippedCount === 1
```

Hàm `accumulateOrder` không cập nhật đối tượng `state` cũ. Dấu `...` tạo bản sao ở những mức cần thay đổi, còn `addPaidOrder` trả về một đối tượng mới. Dữ liệu đầu vào `orders` vẫn giữ nguyên. Đây là cách thực hiện **cập nhật bất biến (immutable update)** khi dùng fold.

Trạng thái trên có những bất biến dễ diễn đạt:

\[
\begin{aligned}
\text{overall.orderCount}
&= \text{book.orderCount} + \text{course.orderCount},\\
\text{overall.revenueCents}
&= \text{book.revenueCents} + \text{course.revenueCents},\\
\text{overall.orderCount}+\text{skippedCount}
&= \text{số đơn đã đọc}.
\end{aligned}
\]

Nếu một bước chuyển tăng `overall` nhưng quên tăng nhóm tương ứng, hoặc nếu tăng cả `skippedCount` cho đơn đã thanh toán, bất biến bị phá vỡ. Chúng cung cấp căn cứ để viết kiểm thử có ý nghĩa.

### 3.3. Trạng thái nội bộ và báo cáo có thể khác kiểu

`SalesAccumulator` chứa cả thông tin để **tiếp tục fold** và thông tin cần xuất báo cáo. Không bắt buộc đưa toàn bộ trạng thái ra ngoài. Có thể thêm hàm `finalizeSales` để tính tỷ lệ đơn đã thanh toán:

```ts
type SalesReport = Readonly<{
  paidOrders: number;
  skippedOrders: number;
  revenueCents: number;
  paidRate: number | null;
}>;

function finalizeSales(
  state: SalesAccumulator
): SalesReport {
  const seen = state.overall.orderCount + state.skippedCount;

  return {
    paidOrders: state.overall.orderCount,
    skippedOrders: state.skippedCount,
    revenueCents: state.overall.revenueCents,
    paidRate:
      seen === 0 ? null : state.overall.orderCount / seen
  };
}
```

Ở đây `paidRate` là **giá trị suy ra** nên không cần cập nhật ở mỗi bước. Việc tách `step` và `finalize` giúp tránh lưu thừa dữ liệu, đặc biệt là các trường dễ mất đồng bộ như `count`, `sum` và `average` cùng lúc.

## 4. Những quyết định thiết kế quan trọng

### 4.1. Dùng tên trường thay cho vị trí hoặc cờ mơ hồ

So sánh:

```ts
// Mơ hồ: phần tử 0 và 1 có ý nghĩa gì?
type AmbiguousAccumulator = [number, number];

// Rõ ràng: kiểu dữ liệu nêu chính xác ý nghĩa.
type NamedAccumulator = Readonly<{
  count: number;
  sum: number;
}>;
```

Tuple vẫn hữu ích cho các cặp có ngữ nghĩa quen thuộc và phạm vi rất nhỏ, nhưng trong nghiệp vụ nhiều trường, tên rõ ràng giảm lỗi đảo vị trí và giúp mở rộng. Tên `sum` có thể vẫn quá chung: với tiền, `revenueCents` tốt hơn; với thời gian, có thể dùng `durationMs`.

Tương tự, hạn chế biến trạng thái thành tập hợp các cờ `isValid`, `hasError`, `isDone` nếu các tổ hợp cờ có thể mâu thuẫn. Khi có các trạng thái loại trừ nhau, dùng kiểu hợp có nhãn như `{ kind: "empty" } | { kind: "value"; ... }`.

### 4.2. Giữ trạng thái nhỏ nhất đủ để đáp ứng yêu cầu

Để tính tổng, số lượng hoặc trung bình, chỉ cần các đại lượng thống kê; không cần lưu nguyên danh sách:

```ts
// Không cần thiết nếu mục tiêu chỉ là tính trung bình.
type HeavyState = Readonly<{
  values: readonly number[];
}>;

// Thường phù hợp hơn.
type CompactState = Readonly<{
  sum: number;
  count: number;
}>;
```

Với `CompactState`, lượng bộ nhớ cho trạng thái là hằng số `O(1)`, không phụ thuộc độ dài danh sách. Trái lại, nếu phải xuất đúng toàn bộ phần tử, tính trung vị chính xác từ dữ liệu bất kỳ hoặc giữ lịch sử chi tiết, trạng thái cần nhiều thông tin hơn. **Đừng tối giản đến mức không thể tạo kết quả đúng.**

### 4.3. Chọn chính sách khi dữ liệu không hợp lệ

Một đầu vào có giá trị `amountCents = -300` là gì: khoản hoàn tiền hợp lệ, lỗi nhập liệu hay điều chỉnh sổ sách? Không có câu trả lời chung. Kiểu và hàm chuyển phải phản ánh chính sách nghiệp vụ:

- **Từ chối trước fold:** kiểm tra dữ liệu ở bước đầu vào; fold chỉ nhận dữ liệu hợp lệ.
- **Bỏ qua và đếm:** dùng trường có ý nghĩa như `skippedCount` nếu báo cáo cần biết số lượng bị bỏ qua.
- **Ghi nhận lỗi:** dùng trạng thái có kiểu cho lỗi, chẳng hạn danh sách `{ rowId, reason }`, nếu cần báo cáo từng dòng.
- **Phân loại giao dịch:** dùng một kiểu `credit`/`debit` hoặc `sale`/`refund` với quy tắc riêng nếu giá trị âm là một nghiệp vụ hợp pháp.

Không nên âm thầm xem dữ liệu lỗi là `0`, vì kết quả vẫn “có vẻ hợp lệ” trong khi thông tin lỗi đã mất. Nếu mỗi bước sao chép toàn bộ danh sách lỗi bằng `[...oldErrors, newError]`, chi phí có thể tăng mạnh; với dữ liệu lớn, cân nhắc cấu trúc dữ liệu phù hợp hoặc dùng bộ dựng có kiểm soát bên trong một ranh giới rõ ràng.

### 4.4. Bảo toàn tính thuần khiết và dữ liệu bất biến

Một hàm chuyển lý tưởng có chữ ký `(state, item) => nextState` và không đọc/ghi trạng thái ẩn, gọi mạng hay ghi log như một phần của phép tính. Cùng trạng thái và cùng phần tử hợp lệ phải tạo cùng trạng thái tiếp theo.

`Readonly<T>` trong TypeScript giúp chặn nhiều phép gán thông qua hệ thống kiểu, nhưng **không đóng băng đối tượng tại runtime** và bản thân nó không bảo đảm bất biến sâu cho mọi cấu trúc lồng nhau. Khi cần bảo đảm nghiêm ngặt, phải kiểm soát tham chiếu chia sẻ, việc cập nhật lồng nhau và cơ chế bất biến tại thời điểm chạy.

Các thao tác xuất báo cáo, ghi cơ sở dữ liệu hoặc phát sự kiện nên được đặt ở ranh giới tác dụng phụ; kết quả từ fold có thể được truyền vào bước đó. Nhờ vậy phép tổng hợp vẫn dễ kiểm thử riêng.

## 5. Khi nào có thể gộp hai trạng thái tích lũy?

Fold không chỉ dùng cho một danh sách duy nhất. Một hệ thống có thể tổng hợp các lô dữ liệu riêng rồi muốn **gộp kết quả của chúng**. Điều này chỉ an toàn khi accumulator có phép gộp đáp ứng các quy tắc phù hợp.

Với thống kê điểm, hai trạng thái có thể gộp bằng cách cộng `sum` và `count`:

```ts
function mergeScores(
  left: ScoreAccumulator,
  right: ScoreAccumulator
): ScoreAccumulator {
  return {
    count: left.count + right.count,
    sum: left.sum + right.sum
  };
}

const partA = [10, 10].reduce<ScoreAccumulator>(
  accumulateScore,
  initialScoreState
);

const partB = [0].reduce<ScoreAccumulator>(
  accumulateScore,
  initialScoreState
);

const combined = mergeScores(partA, partB);
// { count: 3, sum: 20 }
```

Không nên gộp bằng cách lấy trung bình của hai số trung bình:

\[
\frac{10 + 0}{2} = 5
\]

vì lô đầu có hai điểm còn lô thứ hai có một điểm. Kết quả đúng là:

\[
\frac{20 + 0}{2 + 1} = \frac{20}{3}.
\]

Nếu gộp trạng thái theo cách này, **trạng thái rỗng** `{ count: 0, sum: 0 }` là phần tử đơn vị (*identity*): gộp với nó giữ nguyên trạng thái còn lại. Phép gộp còn có tính **kết hợp (associative)** trong mô hình số học chính xác:

\[
\operatorname{merge}(\operatorname{merge}(a,b),c)
= \operatorname{merge}(a,\operatorname{merge}(b,c)).
\]

Một tập các trạng thái với phép gộp kết hợp và phần tử đơn vị là cấu trúc thường gọi là **monoid**. Đây là kết nối quan trọng giữa fold và mô hình đại số trong lập trình hàm: ta có thể chia dữ liệu thành các lô, fold mỗi lô rồi gộp các trạng thái theo cấu trúc đó.

**Giới hạn thực tế:** Phép cộng số dấu phẩy động của máy tính có thể không kết hợp chính xác do làm tròn; phép cộng số nguyên kiểu `number` cần nằm trong giới hạn an toàn. Hơn nữa, **không phải bất kỳ hàm `step` nào cũng cho phép gộp trạng thái tùy ý**. Nếu fold phụ thuộc thứ tự sự kiện (chẳng hạn theo dõi trạng thái cuối cùng của một giao dịch theo thời gian), phép gộp có thể cần giữ thêm thông tin hoặc phải tôn trọng thứ tự các lô.

## 6. Quy trình thiết kế từ yêu cầu đến accumulator

Khi gặp một yêu cầu tổng hợp mới, có thể theo trình tự:

1. **Định nghĩa kết quả:** cần tổng, trung bình, bảng phân nhóm, tỷ lệ, thông báo lỗi hay chuỗi biến cố?
2. **Chọn thông tin tối thiểu phải giữ:** để tính trung bình cần `sum` và `count`; để tính tỷ lệ cần tử số và mẫu số; để biết giá trị nhỏ nhất cần biết đã có phần tử nào hay chưa.
3. **Đặt tên và kiểu có ngữ nghĩa:** nêu rõ đơn vị đo, nhóm nghiệp vụ và trường hợp không có dữ liệu. Dùng kiểu hợp nếu có nhiều trạng thái loại trừ nhau.
4. **Định nghĩa trạng thái ban đầu:** nó phải đại diện đúng cho việc chưa đọc phần tử nào và có thể dùng với đầu vào rỗng.
5. **Viết hàm chuyển:** từ trạng thái hợp lệ và một phần tử hợp lệ phải tạo trạng thái hợp lệ mới; tránh sửa dữ liệu cũ.
6. **Phát biểu bất biến:** sau mỗi bước, các trường có ý nghĩa gì? Chúng có nhất quán với nhau không?
7. **Tách bước tạo kết quả và cân nhắc phép gộp:** tính các trường dẫn xuất ở cuối; nếu cần chia lô, xác định phép gộp và chứng minh các tính chất cần thiết.

### Một phép tự kiểm tra ngắn

Hãy thiết kế trạng thái cho bài toán: “Trong danh sách nhiệt độ hợp lệ, tính nhiệt độ nhỏ nhất, lớn nhất và trung bình; nếu danh sách rỗng, trả về `empty`.”

Một accumulator có ý nghĩa là:

```ts
type TemperatureAccumulator = Readonly<{
  count: number;
  sumCelsius: number;
  minCelsius: number | null;
  maxCelsius: number | null;
}>;

const emptyTemperature: TemperatureAccumulator = {
  count: 0,
  sumCelsius: 0,
  minCelsius: null,
  maxCelsius: null
};

function accumulateTemperature(
  state: TemperatureAccumulator,
  valueCelsius: number
): TemperatureAccumulator {
  return {
    count: state.count + 1,
    sumCelsius: state.sumCelsius + valueCelsius,
    minCelsius:
      state.minCelsius === null
        ? valueCelsius
        : Math.min(state.minCelsius, valueCelsius),
    maxCelsius:
      state.maxCelsius === null
        ? valueCelsius
        : Math.max(state.maxCelsius, valueCelsius)
  };
}
```

`null` diễn đạt “chưa có nhiệt độ nào” tốt hơn một con số giả như `0`, vì nhiệt độ hợp lệ có thể bằng 0 hoặc âm. Đối với tổng, `0` lại là trạng thái ban đầu đúng. Từ `count`, `sumCelsius`, `minCelsius` và `maxCelsius`, ta tạo được đủ ba chỉ số; không cần lưu toàn bộ danh sách.

## 7. Câu hỏi ôn tập

**Câu 1.** Tại sao accumulator chỉ chứa `average` thường không đủ để gộp kết quả của các lô có số phần tử khác nhau?

**Câu 2.** Trong ví dụ `SalesAccumulator`, hãy nêu ít nhất hai bất biến có thể kiểm tra sau mọi bước fold.

**Câu 3.** Vì sao lưu cả `sum`, `count` và `average` trong trạng thái có thể gây vấn đề?

**Câu 4.** Nếu một nhóm dữ liệu không có phần tử nào, nên khởi tạo `min` bằng `0` hay bằng `null`? Vì sao?

**Câu 5.** Tại sao thao tác `mergeScores` có thể dùng cho thống kê theo lô, còn một reducer phụ thuộc thứ tự cập nhật trạng thái không thể mặc nhiên gộp các trạng thái theo cách tương tự?

<details>
<summary>Đáp án gợi ý</summary>

1. Vì thiếu trọng số là số phần tử trong mỗi lô; trung bình của các trung bình có thể sai.
2. Tổng số đơn đã thanh toán bằng tổng số đơn của từng nhóm; tổng doanh thu bằng tổng doanh thu từng nhóm; tổng số đơn đã đọc bằng số đơn đã thanh toán cộng số đơn bị bỏ qua.
3. `average` là dữ liệu suy ra. Nếu một bước sửa `sum` hoặc `count` nhưng quên sửa `average`, trạng thái sẽ mâu thuẫn.
4. `null`, vì chưa có giá trị nhỏ nhất. `0` là một giá trị nhiệt độ có nghĩa và có thể làm sai kết quả nếu mọi nhiệt độ dương.
5. `mergeScores` lưu đúng thông tin có thể cộng và có phần tử đơn vị; reducer phụ thuộc thứ tự có thể mất ngữ cảnh hoặc không có phép gộp kết hợp phù hợp.

</details>

## Ghi nhớ

- Accumulator tốt là một **mô hình dữ liệu của tiến trình tổng hợp**, có ý nghĩa ngay cả khi mới xử lý một phần đầu vào.
- Phân biệt rõ **đầu vào `X`, trạng thái `S` và kết quả `R`**; chúng không nhất thiết cùng kiểu.
- Đặt tên trường theo nghiệp vụ và đơn vị; chỉ giữ thông tin cần thiết, tính các chỉ số dẫn xuất ở bước cuối.
- Xây dựng trạng thái ban đầu và hàm chuyển sao cho **bất biến luôn đúng**, kể cả với đầu vào rỗng.
- Ưu tiên hàm chuyển thuần khiết và dữ liệu bất biến; chỉ gộp các trạng thái theo lô khi đã xác định được phép gộp đúng về ngữ nghĩa.
