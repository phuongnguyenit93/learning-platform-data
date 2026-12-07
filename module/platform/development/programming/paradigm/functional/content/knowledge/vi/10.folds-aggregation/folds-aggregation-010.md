# Tác dụng phụ trong hàm tích lũy và nguy cơ chia sẻ trạng thái

Trong **Functional Programming (lập trình hàm)**, *fold* là cách biến một tập hợp phần tử thành một giá trị kết quả bằng việc cập nhật trạng thái tích lũy qua từng phần tử. Chẳng hạn, từ một danh sách đơn hàng, ta có thể tính tổng tiền, xây dựng bảng thống kê, gom nhóm dữ liệu hoặc rút ra trạng thái cuối cùng của hệ thống.

Nhưng cách diễn đạt «cập nhật trạng thái» dễ dẫn đến một hiểu lầm: **trạng thái tích lũy có nhất thiết phải là một đối tượng được sửa trực tiếp hay không?** Khi hàm tích lũy thay đổi biến bên ngoài, ghi log, gọi API hoặc tái sử dụng cùng một đối tượng làm accumulator, kết quả của fold có thể phụ thuộc vào lịch sử thực thi. Thậm chí một hàm có kiểu trả về hợp lệ vẫn có thể làm thay đổi dữ liệu ở nơi khác trong chương trình.

Bài học thuộc chương **Gấp và tích lũy**, tập trung vào ranh giới giữa phép biến đổi dữ liệu thuần, phép biến đổi trạng thái cục bộ và tác dụng phụ quan sát được. Qua đó, ta thấy vì sao **pure function, bất biến dữ liệu, chữ ký hàm, hợp thành và kiểm soát tác dụng phụ** là các công cụ quan trọng khi áp dụng phong cách hàm vào thiết kế phần mềm.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích accumulator và hàm bước (*step/reducer*) trong một fold; phân biệt giá trị trạng thái được **trả về** với việc **sửa trực tiếp** một đối tượng trạng thái.
2. Nhận diện tác dụng phụ khi fold đọc/ghi trạng thái ngoài, sửa dữ liệu đầu vào, gọi I/O hoặc sử dụng thời gian, ngẫu nhiên.
3. Phân tích lỗi **tham chiếu chia sẻ (aliasing)**, trạng thái khởi tạo tái sử dụng, thứ tự xử lý và việc gọi lại cùng một fold.
4. Thiết kế fold thuần bằng dữ liệu bất biến, hoặc bao đóng sự thay đổi trạng thái cục bộ khi cần hiệu năng.
5. Xác định khi nào cần tách bước quyết định thuần khỏi bước thực hiện tác dụng phụ, đặc biệt khi có bất đồng bộ, retry hoặc xử lý song song.

## 2. Fold thực sự làm gì?

Với chuỗi đầu vào \([x_1,x_2,\dots,x_n]\), giá trị khởi tạo \(z\) và hàm bước \(s\), *left fold* tính:

\[
\begin{aligned}
a_0 &= z,\\
a_1 &= s(a_0,x_1),\\
a_2 &= s(a_1,x_2),\\
&\dots\\
a_n &= s(a_{n-1},x_n).
\end{aligned}
\]

Kết quả là \(a_n\). Ở mỗi bước, «trạng thái mới» là **giá trị do hàm bước trả về**. Công thức này không yêu cầu chương trình phải thay đổi đối tượng \(a_{i-1}\) tại chỗ.

Trong Haskell, dạng khái niệm là:

~~~haskell
foldl :: (b -> a -> b) -> b -> [a] -> b
~~~

Trong TypeScript, có thể viết một phiên bản trên mảng:

~~~ts
function foldLeft<Item, Acc>(
  items: readonly Item[],
  initial: Acc,
  step: (acc: Acc, item: Item) => Acc
): Acc {
  return items.reduce(step, initial);
}

const total = foldLeft([4, 7, 9], 0, (sum, n) => sum + n);
// total = 20
~~~

Chuỗi trạng thái ở ví dụ trên là \(0\rightarrow4\rightarrow11\rightarrow20\). Hàm bước cộng hai số mà không sửa dữ liệu đầu vào hay trạng thái bên ngoài. Có thể xem fold là một **mẫu đệ quy được đóng gói**: thay vì viết tay lời gọi đệ quy qua từng phần tử, ta cung cấp giá trị khởi tạo và quy tắc chuyển trạng thái cho thư viện.

**Ba câu hỏi khi đọc một fold:**

- **Giá trị khởi tạo đến từ đâu?** Có được tạo mới trong mỗi lần gọi không, hay là một đối tượng dùng chung?
- **Hàm bước nhận và trả về gì?** Nó tạo kết quả mới, hay sửa đối tượng rồi trả lại chính đối tượng đó?
- **Điều gì ngoài giá trị trả về bị thay đổi?** Có mảng, map, biến, bộ nhớ đệm, tệp, mạng hoặc cơ sở dữ liệu nào bị tác động không?

## 3. Tác dụng phụ và tính thuần trong hàm tích lũy

Một hàm thuần (*pure function*) có thể được suy luận từ đầu vào và kết quả của nó: cùng đầu vào cho cùng kết quả, và việc đánh giá hàm không tạo tác dụng phụ có thể quan sát được. Đây là điều kiện giúp ta thay một lời gọi bằng giá trị của nó mà không làm thay đổi ý nghĩa chương trình (*referential transparency*).

Xét hai kiểu tích lũy:

~~~ts
// Hàm bước thuần theo giá trị: trả về một số mới.
const sumStep = (acc: number, x: number): number => acc + x;

// Hàm bước có tác dụng phụ: thay đổi biến ngoài.
let observedTotal = 0;
const recordingStep = (acc: number, x: number): number => {
  observedTotal += x;
  return acc + x;
};

const input = [2, 3, 5];
input.reduce(sumStep, 0);       // 10
input.reduce(recordingStep, 0); // 10, observedTotal = 10
input.reduce(recordingStep, 0); // 10, observedTotal = 20
~~~

**Kết quả fold vẫn bằng 10 không có nghĩa hàm bước thuần.** Việc gọi thêm một lần làm biến ngoài tăng tiếp. Nếu một hệ thống thử lại công việc, chạy lại để kiểm tra, hoặc ghi lại kết quả, hiệu ứng đó có thể xảy ra nhiều lần.

Những tác dụng phụ thường gặp trong reducer:

| Hành vi trong hàm bước | Rủi ro cần xét |
|---|---|
| Tăng biến đếm, thay đổi object/map toàn cục | Lần chạy sau phụ thuộc vào lần chạy trước |
| `push` vào mảng đầu vào hoặc mảng do nơi khác giữ | Dữ liệu của người gọi bị biến đổi ngầm |
| Ghi log, phát sự kiện, gửi thông báo | Gọi lại fold có thể tạo hiệu ứng lặp |
| Đọc thời gian, số ngẫu nhiên, cấu hình thay đổi | Cùng dữ liệu đầu vào có thể cho kết quả khác |
| Truy vấn hoặc cập nhật cơ sở dữ liệu | Fold phụ thuộc môi trường, lỗi mạng, retry và thứ tự |
| Gọi hàm bất đồng bộ không kiểm soát | Công việc có thể chưa hoàn tất khi fold kết thúc |

Không phải tác dụng phụ nào cũng «sai». Ghi dữ liệu và giao tiếp với hệ thống ngoài là cần thiết. Vấn đề là **hiệu ứng ấy phải được nhận diện, đặt ở ranh giới thích hợp và có hợp đồng rõ ràng**, thay vì vô tình bị giấu trong phép tích lũy dữ liệu.

## 4. Lỗi điển hình: dùng chung accumulator qua nhiều lần gọi

Giả sử cần thống kê số tiền và mã mặt hàng:

~~~ts
type LineItem = {
  readonly code: string;
  readonly price: number;
};

type MutableSummary = {
  total: number;
  codes: string[];
};

// SAI: đối tượng khởi tạo sống ngoài hàm và được dùng chung.
const sharedSeed: MutableSummary = { total: 0, codes: [] };

function summarizeBad(items: readonly LineItem[]): MutableSummary {
  return items.reduce((acc, item) => {
    acc.total += item.price;
    acc.codes.push(item.code);
    return acc;
  }, sharedSeed);
}

const first = summarizeBad([{ code: "A", price: 10 }]);
// first.total === 10

const second = summarizeBad([{ code: "B", price: 20 }]);
// second.total === 30, mặc dù lần gọi thứ hai chỉ có 20
// first.total === 30, dù đối tượng first được tạo ở lần gọi trước
// first === second
// second === sharedSeed
~~~

### Vì sao lỗi xuất hiện?

Trong JavaScript, đối tượng và mảng được truyền qua **giá trị tham chiếu**. Biến `first`, `second` và `sharedSeed` cùng trỏ đến **một đối tượng**. Reducer không tạo trạng thái kết quả mới; nó sửa đúng đối tượng vốn được dùng làm giá trị khởi tạo.

~~~text
  Lần 1: summarizeBad([A]) ─┐
                             ├────► sharedSeed ───► { total: 30, codes: ["A", "B"] }
  Lần 2: summarizeBad([B]) ─┘            ▲
                                        │
                                 first, second
~~~

Tác hại không chỉ là cộng dồn sai: một biến được tưởng là «ảnh chụp kết quả cũ» cũng bị thay đổi sau đó. Với state quản lý giao diện, cache hoặc yêu cầu đồng thời, lỗi này rất khó truy vết.

### Khởi tạo mới cho từng lần gọi

Thay đổi nhỏ nhất là đưa giá trị khởi tạo vào bên trong hàm:

~~~ts
function summarizeWithFreshSeed(
  items: readonly LineItem[]
): MutableSummary {
  const seed: MutableSummary = { total: 0, codes: [] };

  return items.reduce((acc, item) => {
    acc.total += item.price;
    acc.codes.push(item.code);
    return acc;
  }, seed);
}
~~~

Mỗi lời gọi giờ có một `seed` riêng. Tuy nhiên, reducer **vẫn sửa trực tiếp** accumulator. Cách này có thể phù hợp nếu trạng thái mới được tạo cục bộ, không bị chia sẻ, và không thoát ra cho nơi khác quan sát trong quá trình fold. Nó chưa phải mẫu *reducer bất biến* để dùng tùy ý trong mọi ngữ cảnh.

## 5. Hai vấn đề khác nhau: mutation và aliasing

**Mutation (thay đổi tại chỗ)** là sửa nội dung một đối tượng. **Aliasing (tham chiếu chia sẻ)** là hai hay nhiều vị trí cùng truy cập đối tượng đó. Mutation trở nên đặc biệt nguy hiểm khi đối tượng được chia sẻ.

~~~ts
const input = ["A", "B"];
const accumulator = input; // Hai tên cùng một mảng.

const result = ["C"].reduce((acc, code) => {
  acc.push(code);
  return acc;
}, accumulator);

// input  = ["A", "B", "C"]  (dữ liệu đầu vào đã bị sửa)
// result === input         (cùng tham chiếu)
~~~

Ngay cả khi reducer không dùng biến toàn cục, nó vẫn có thể làm thay đổi dữ liệu thuộc sở hữu của người gọi nếu **accumulator chính là dữ liệu đầu vào** hoặc chứa đối tượng con được chia sẻ.

### Sao chép nông vẫn có thể chia sẻ trạng thái lồng nhau

~~~ts
const previous = {
  total: 0,
  metadata: { tags: ["new"] }
};

const next = { ...previous };
next.metadata.tags.push("processed");

// previous.metadata.tags cũng có "processed".
// previous.metadata === next.metadata
~~~

Phép trải đối tượng (`...previous`) chỉ sao chép các thuộc tính ở tầng ngoài, không sao chép sâu `metadata`. Tương tự, `Object.freeze(previous)` chỉ đóng băng chính đối tượng `previous`; các đối tượng con không tự động bị đóng băng.

Trong TypeScript, `readonly` và `Readonly<T>` chủ yếu ngăn sửa đổi thông qua hệ kiểu ở thời điểm biên dịch. Chúng **không tự động làm dữ liệu bất biến ở runtime**. Nếu dữ liệu đến từ thư viện ngoài, JSON, JS không kiểm tra kiểu, hoặc một tham chiếu mutable khác, vẫn phải xác định quyền sở hữu của đối tượng.

## 6. Thiết kế reducer thuần với accumulator bất biến

Một reducer bất biến trả về **giá trị trạng thái mới** thay vì sửa trạng thái được truyền vào:

~~~ts
type Summary = {
  readonly total: number;
  readonly codes: readonly string[];
};

function summarizePure(items: readonly LineItem[]): Summary {
  return items.reduce<Summary>(
    (acc, item) => ({
      total: acc.total + item.price,
      codes: [...acc.codes, item.code]
    }),
    { total: 0, codes: [] }
  );
}

const firstSummary = summarizePure([{ code: "A", price: 10 }]);
const secondSummary = summarizePure([{ code: "B", price: 20 }]);
// firstSummary.total === 10
// secondSummary.total === 20
// firstSummary !== secondSummary
~~~

Trong đoạn mã này:

- `acc.total + item.price` tạo một số mới; `[...acc.codes, item.code]` tạo một mảng mới.
- Reducer không sửa `acc` hoặc các `LineItem` đầu vào.
- Giá trị khởi tạo được tạo mới cho **mỗi lời gọi**.
- Mỗi lần gọi tạo một kết quả có nội dung độc lập; người gọi không thể vô tình thay đổi thống kê của lần gọi khác thông qua mảng `codes` chung.

Chú ý rằng ký hiệu `readonly` là bảo đảm ở cấp TypeScript. Nếu cần bảo vệ kết quả trước mã JavaScript không tuân thủ kiểu, phải dùng biện pháp runtime thích hợp ở ranh giới sở hữu dữ liệu.

### Sơ đồ cách fold tạo trạng thái

~~~mermaid
flowchart LR
  I["Trạng thái ban đầu a0"] --> S1["step(a0, x1)"]
  X1["x1"] --> S1
  S1 --> A1["Trạng thái mới a1"]
  A1 --> S2["step(a1, x2)"]
  X2["x2"] --> S2
  S2 --> A2["Trạng thái mới a2"]
~~~

Theo mô hình thuần, mỗi trạng thái là một giá trị logic riêng; không có tham chiếu bí mật nào bên ngoài bị sửa. Nhờ đó có thể suy luận từng bước, lưu snapshot, kiểm thử riêng hàm bước và hợp thành những phép xử lý khác.

## 7. Đánh đổi hiệu năng: bất biến không đồng nghĩa sao chép mọi thứ

Ví dụ `summarizePure` ở trên làm rõ ý tưởng, nhưng mỗi bước `[...acc.codes, item.code]` sao chép toàn bộ danh sách mã đã tích lũy. Với \(n\) mặt hàng, số phần tử được sao chép xấp xỉ:

\[
0+1+\dots+(n-1)=\frac{n(n-1)}{2},
\]

tức có thể tốn **\(O(n^2)\)** thời gian cho phần danh sách mã, thay vì \(O(n)\). Đây là đánh đổi thật trong thiết kế lập trình hàm.

Có ba hướng cân nhắc:

| Cách làm | Khi phù hợp | Điểm cần chú ý |
|---|---|---|
| Trả trạng thái bất biến ở mỗi bước | Trạng thái nhỏ; cần snapshot, audit hoặc reducer có thể tái sử dụng | Sao chép mảng/map lớn gây chi phí |
| Cấu trúc dữ liệu bền vững (*persistent data structures*) | Có nhiều phiên bản trạng thái, cần chia sẻ cấu trúc an toàn | Thường cần thư viện hoặc cấu trúc chuyên dụng; có overhead riêng |
| Mutation cục bộ, không lộ tham chiếu | Tích lũy dữ liệu lớn, chỉ cần kết quả cuối | Phải bảo đảm đối tượng không được chia sẻ trong lúc tính |

Ví dụ một hàm bao đóng mutation cục bộ:

~~~ts
function summarizeEfficient(
  items: readonly LineItem[]
): Summary {
  let total = 0;
  const codes: string[] = [];

  for (const item of items) {
    total += item.price;
    codes.push(item.code);
  }

  return { total, codes };
}
~~~

Ở đây, `codes` được tạo mới trong mỗi lần gọi và không thể bị người khác truy cập trước khi hàm trả kết quả. Hàm không thay đổi đầu vào hoặc biến ngoài. **Xét theo nội dung dữ liệu đầu vào/đầu ra**, đây là phép tính không có tác dụng phụ ra ngoài; trạng thái mutable chỉ là chi tiết cài đặt cục bộ.

Trong JavaScript, mỗi lần gọi vẫn tạo một object mới nên phép so sánh bằng tham chiếu (`===`) có thể quan sát sự khác nhau. Khi nói đến tính thuần ở mức thiết kế, cần nêu rõ ta đang xét **kết quả theo giá trị** và quyền sở hữu tham chiếu. Nếu giá trị trả về tiếp tục bị nơi khác sửa rồi được dùng như snapshot, tính bất biến của toàn pipeline vẫn bị phá vỡ.

**Nguyên tắc thực dụng:** Có thể dùng mutation để tối ưu bên trong một phạm vi sở hữu riêng, nhưng không nên để trạng thái mutable ấy trở thành tài sản dùng chung giữa những lần tính toán.

## 8. Tác dụng phụ ẩn trong callback dù accumulator được tạo mới

Việc dùng accumulator mới **không đủ** để làm một fold thuần nếu callback còn tác động lên môi trường.

~~~ts
let processedItems = 0;

function calculateTotal(items: readonly LineItem[]): number {
  return items.reduce((sum, item) => {
    processedItems += 1; // Tác dụng phụ bên ngoài fold.
    return sum + item.price;
  }, 0);
}

calculateTotal([{ code: "A", price: 10 }]);
calculateTotal([{ code: "A", price: 10 }]);
// Giá trị trả về giống nhau, nhưng processedItems tăng thêm mỗi lần.
~~~

Một callback như vậy là nguy hiểm khi:

1. **Tính lại:** ứng dụng chạy lại phép tính vì dữ liệu thay đổi, phục hồi state hoặc yêu cầu hiển thị lại.
2. **Thử lại sau lỗi:** job được thực hiện lại; hiệu ứng có thể đã xảy ra trước khi công việc được đánh dấu hoàn tất.
3. **Tách/gộp dữ liệu:** công việc được chia thành các batch, hoặc một thuật toán tối ưu thay đổi số lần gọi reducer.
4. **Chạy đồng thời:** nhiều tác vụ cùng cập nhật biến hoặc đối tượng chia sẻ.

Nếu chỉ muốn biết số phần tử đã xử lý, hãy đưa nó vào **kết quả fold**:

~~~ts
const stats = [10, 20, 30].reduce(
  (acc, price) => ({
    count: acc.count + 1,
    total: acc.total + price
  }),
  { count: 0, total: 0 }
);
// stats = { count: 3, total: 60 }
~~~

Với bộ đo lường thực tế, việc ghi telemetry là một tác dụng phụ có chủ đích. Ta nên tổ chức nó ở lớp điều phối phù hợp và xác định rõ liệu số đếm biểu diễn **lượt gọi, lượt thử, hay các phần tử được xử lý thành công**, thay vì để một reducer vừa tính tổng vừa âm thầm thực hiện các tác vụ khác.

## 9. Thứ tự xử lý, tính kết hợp và xử lý song song

Hàm fold bên trái có thứ tự: từ phần tử đầu tiên đến phần tử cuối cùng. Khi đổi thứ tự phần tử, đổi cách nhóm hoặc chia dữ liệu thành các phần để tính song song, **kết quả không mặc nhiên giữ nguyên**.

Ví dụ trừ không có tính kết hợp:

~~~ts
const subtract = (acc: number, x: number) => acc - x;

const sequential = [10, 4].reduce(subtract, 0);
// sequential = -14

const partA = [10].reduce(subtract, 0); // -10
const partB = [4].reduce(subtract, 0);  // -4
const combined = subtract(partA, partB); // -6, khác -14
~~~

Nếu muốn fold có thể chia batch và kết hợp lại, cần xem xét phép gộp \( \oplus \) cùng phần tử đơn vị \(e\):

\[
(a\oplus b)\oplus c=a\oplus(b\oplus c),\qquad
e\oplus a=a=a\oplus e.
\]

Đó là hai tính chất **kết hợp (associativity)** và **phần tử đơn vị (identity)** của một *monoid*. Tổng số nguyên (trong mô hình không tràn số) với phép cộng và đơn vị 0 là ví dụ quen thuộc.

~~~ts
const batches = [[1, 2], [3, 4], [5]];
const partials = batches.map(batch =>
  batch.reduce((sum, n) => sum + n, 0)
);
const grandTotal = partials.reduce((sum, n) => sum + n, 0);
// grandTotal = 15
~~~

**Có phép gộp kết hợp vẫn chưa cho phép tùy tiện chạy một reducer có tác dụng phụ nhiều lần.** Tính kết hợp nói về **giá trị kết quả**, còn ghi file, cập nhật biến, phát sự kiện có thể phụ thuộc số lần gọi và thứ tự thực hiện.

Cũng cần lưu ý: số `number` trong JavaScript là số dấu phẩy động IEEE 754. Phép cộng số dấu phẩy động không hoàn toàn kết hợp do làm tròn, nên thay cách nhóm có thể tạo chênh lệch nhỏ; tiền tệ và số liệu cần độ chính xác cao phải có quy tắc biểu diễn riêng.

### Chia sẻ trạng thái với bất đồng bộ

JavaScript có event loop nhưng vẫn có thể gặp **tranh chấp logic** khi các tác vụ bất đồng bộ cùng đọc rồi ghi trạng thái:

~~~ts
let sharedBalance = 0;

async function addToBalance(amount: number): Promise<void> {
  const oldBalance = sharedBalance;
  await Promise.resolve(); // Nhường quyền cho tác vụ khác.
  sharedBalance = oldBalance + amount;
}

async function demo(): Promise<void> {
  await Promise.all([
    addToBalance(10),
    addToBalance(20)
  ]);
  // sharedBalance có thể là 20 thay vì 30 trong kịch bản này.
}
~~~

Cả hai tác vụ có thể đọc cùng giá trị cũ trước khi ghi; lần ghi sau đè lên lần trước (*lost update*). Đây là nguy cơ thường xuất hiện khi chuyển từ fold tuần tự sang nhiều tác vụ xử lý song song cùng một đối tượng tích lũy.

Các cách phòng tránh bao gồm **tích lũy trạng thái riêng theo từng tác vụ rồi gộp kết quả**, hoặc dùng cơ chế đồng bộ/transaction phù hợp khi bắt buộc chia sẻ tài nguyên. Cần đặc biệt chú ý với tổng tiền, bộ đếm nghiệp vụ và cập nhật dữ liệu lâu dài.

## 10. Phân tách quyết định thuần khỏi việc thực hiện I/O

Giả sử khi tổng hợp sự kiện đơn hàng, chương trình còn phải tạo yêu cầu gửi thông báo. Thay vì gọi dịch vụ thông báo ngay trong reducer, ta có thể **tính danh sách lệnh như dữ liệu**:

~~~ts
type Order = {
  readonly id: string;
  readonly amount: number;
};

type NotificationCommand = {
  readonly kind: "notify";
  readonly orderId: string;
};

type Decision = {
  readonly total: number;
  readonly commands: readonly NotificationCommand[];
};

function decide(orders: readonly Order[]): Decision {
  return orders.reduce<Decision>(
    (acc, order) => ({
      total: acc.total + order.amount,
      commands: [
        ...acc.commands,
        { kind: "notify", orderId: order.id }
      ]
    }),
    { total: 0, commands: [] }
  );
}
~~~

Đây là bước **quyết định**: cùng tập đơn hàng sẽ tạo cùng tổng tiền và cùng danh sách lệnh theo nội dung. Không có email hay yêu cầu mạng nào được gửi khi gọi `decide`.

Một lớp điều phối riêng chịu trách nhiệm thực hiện:

~~~ts
declare function sendNotification(
  orderId: string
): Promise<void>;

async function execute(
  commands: readonly NotificationCommand[]
): Promise<void> {
  for (const command of commands) {
    if (command.kind === "notify") {
      await sendNotification(command.orderId);
    }
  }
}

async function processOrders(
  orders: readonly Order[]
): Promise<number> {
  const decision = decide(orders);
  await execute(decision.commands);
  return decision.total;
}
~~~

Thiết kế này giúp kiểm thử `decide` mà không cần mạng, kiểm soát rõ nơi xảy ra I/O và chủ động xử lý lỗi của lớp thực thi.

**Giới hạn quan trọng:** Tách lệnh khỏi fold **không tự bảo đảm gửi đúng một lần**. Nếu `execute` đã gửi một số thông báo rồi thất bại, retry có thể gửi lại. Với thao tác có hậu quả thực, cần cơ chế phù hợp như **idempotency key, ghi nhận tiến độ, outbox, transaction hoặc xử lý trùng lặp ở bên nhận**. Những cơ chế này phụ thuộc loại hệ thống và yêu cầu nghiệp vụ; không thể suy ra chỉ từ kiểu của reducer.

Với tập dữ liệu lớn, việc nối mảng immutable ở mỗi bước trong ví dụ `decide` cũng có chi phí sao chép như mục 7. Có thể thay bằng cấu trúc dữ liệu bền vững, xây danh sách bằng mutation cục bộ trước khi công bố hoặc thiết kế cách phát lệnh thành batch.

### Liên hệ với State, Writer và Monad

Trong lập trình hàm, phép tính mang trạng thái đôi khi được mô tả bằng kiểu khái niệm `State<S, A> = S -> (A, S)`: trạng thái đi vào và đi ra **tường minh** thay vì ẩn trong biến dùng chung. Tương tự, `Writer<W, A>` trả giá trị kèm một log `W` có phép kết hợp phù hợp, giúp **tích lũy log như dữ liệu**. `IO` hoặc `Task` thường dùng để mô tả các tác vụ có tương tác với môi trường.

Các cấu trúc phù hợp có thể hỗ trợ `map` theo ý tưởng **Functor** và `flatMap`/`bind` theo ý tưởng **Monad**: nối các bước tính toán mà vẫn giữ thông tin về trạng thái, log hoặc hiệu ứng trong cấu trúc kết quả. Đây là hướng mở rộng của cách tách «tính ra điều cần làm» khỏi «thực hiện điều ấy». Việc dùng các cấu trúc này vẫn **không tự giải quyết** vấn đề gửi trùng, giao dịch thất bại hay đồng bộ hóa tài nguyên ngoài.

## 11. Những giới hạn khác khi suy luận về fold

### Giá trị khởi tạo và mảng rỗng

~~~ts
const a = [2, 3].reduce((sum, n) => sum + n, 0); // 5
const b = [].reduce((sum, n) => sum + n, 0);    // 0

// [].reduce((sum, n) => sum + n);
// Nếu không có initialValue, mảng rỗng sẽ gây TypeError.
~~~

Giá trị khởi tạo giúp xác định hành vi trên dữ liệu rỗng và thường tương ứng với phần tử đơn vị nếu phép gộp là monoid. Nhưng «có initialValue» không đồng nghĩa «an toàn», nếu đó là object dùng chung và bị sửa.

### Không sửa chính tập hợp đang được duyệt

~~~ts
const values = [1, 2, 3];
values.reduce((sum, value) => {
  values.push(value * 10); // Thay đổi dữ liệu đầu vào đang duyệt.
  return sum + value;
}, 0);
~~~

Trong JavaScript, `Array.prototype.reduce` xác định độ dài mảng trước lúc bắt đầu duyệt; phần tử được thêm sau không tự động được duyệt trong cùng lần reduce. Đồng thời việc sửa hoặc xóa phần tử chưa duyệt có thể ảnh hưởng những giá trị được đọc sau đó. Logic vì thế trở nên phụ thuộc chi tiết duyệt mảng và khó bảo trì.

### Fold đồng bộ và thao tác bất đồng bộ

`Array.prototype.reduce` là phép duyệt **đồng bộ**; nó không tự đợi một callback `async`. Muốn nối những phép tính bất đồng bộ tuần tự, cần accumulator là `Promise` và chờ accumulator trước khi xử lý bước kế tiếp:

~~~ts
declare function loadPrice(code: string): Promise<number>;

async function totalFromRemote(
  codes: readonly string[]
): Promise<number> {
  return codes.reduce<Promise<number>>(
    async (pendingTotal, code) => {
      const total = await pendingTotal;
      const price = await loadPrice(code);
      return total + price;
    },
    Promise.resolve(0)
  );
}
~~~

Cách này bảo đảm chuỗi promise được đợi tuần tự theo cấu trúc đang viết, nhưng mỗi lần `loadPrice` vẫn là I/O có thể lỗi hoặc thay đổi theo thời gian. Vì thế hàm `totalFromRemote` không thuần dù phép cộng số học bên trong là thuần. Khi muốn song song hóa yêu cầu, phải thiết kế rõ thứ tự, giới hạn tải, xử lý lỗi và quy tắc gộp kết quả.

### Đánh giá lười và thời điểm thực hiện phép tính

Trong Haskell, `foldl` là phiên bản không nghiêm ngặt ở trạng thái tích lũy: nếu hàm bước không buộc phải tính ngay accumulator, chương trình có thể tạo một chuỗi phép tính chưa đánh giá (*thunk*) lớn, gây tăng bộ nhớ khi duyệt danh sách dài. `foldl'` (trong `Data.List`) ép trạng thái tích lũy đến dạng chuẩn đầu (*weak head normal form*) sau từng bước, thường phù hợp hơn cho tích lũy số học. Nó không buộc đánh giá sâu mọi trường của một cấu trúc lồng nhau.

Điều này nhắc rằng **thứ tự duyệt phần tử** và **thời điểm thực sự đánh giá biểu thức** có thể là hai vấn đề khác nhau trong ngôn ngữ có *lazy evaluation*. Sự khác nhau ấy không biến một fold thuần thành I/O: trong Haskell, tác dụng như đọc tệp hay giao tiếp với môi trường được biểu diễn bằng kiểu và cơ chế thực thi hiệu ứng thích hợp, không tự xảy ra chỉ vì ta tính một biểu thức thuần.

### Có kiểu đúng không có nghĩa không có tác dụng phụ

Chữ ký `(acc: A, item: B) => A` chỉ mô tả **kiểu đối số và kết quả**. Trong TypeScript, nó không chứng minh reducer không có mutation, I/O, ngoại lệ hoặc không kết thúc. Một số hệ kiểu cho phép biểu diễn tác dụng trong chữ ký (ví dụ `IO` trong Haskell), nhưng vẫn cần hiểu ràng buộc thực tế của hệ thống.

## 12. Kiểm thử và rà soát reducer

Để bắt những lỗi thực tế, hãy kiểm tra cả **giá trị trả về** lẫn **những thứ lẽ ra không đổi**.

### Thử nghiệm hành vi

~~~ts
const items: readonly LineItem[] = [
  { code: "A", price: 10 },
  { code: "B", price: 20 }
];

const before = JSON.stringify(items);
const x = summarizePure(items);
const y = summarizePure(items);

console.assert(x.total === 30);
console.assert(y.total === 30);
console.assert(JSON.stringify(x) === JSON.stringify(y));
console.assert(JSON.stringify(items) === before);
console.assert(x !== y); // Hai đối tượng riêng.
console.assert(x.codes !== y.codes); // Hai mảng mã riêng.

const empty = summarizePure([]);
console.assert(empty.total === 0 && empty.codes.length === 0);
~~~

Những khẳng định này kiểm tra một số hành vi quan trọng, nhưng **không chứng minh tuyệt đối tính thuần**: một callback có thể âm thầm ghi log hay gọi mạng mà kiểm thử giá trị không phát hiện được. Đối với các cấu trúc lồng nhau, `JSON.stringify` cũng không thể thay thế việc kiểm tra bất biến đầy đủ (chẳng hạn với vòng tham chiếu, `Map` hay `undefined`).

### Các câu hỏi khi review code

| Câu hỏi | Dấu hiệu cần chú ý |
|---|---|
| Accumulator được tạo mới ở đâu? | `const seed = ...` nằm ngoài hàm; dùng lại object qua nhiều lần gọi |
| Callback có sửa đầu vào hay accumulator đang bị chia sẻ? | `push`, `splice`, `sort`, `set`, gán thuộc tính, cập nhật nested object |
| Có biến ngoài hoặc I/O nào bị thay đổi? | Counter, cache, logger, network, file, thời gian và ngẫu nhiên |
| Sau khi fold trả về, các trạng thái cũ có bị đổi? | Hai kết quả cùng trỏ đến object/array con |
| Chạy lại hoặc retry có an toàn không? | Lệnh gửi/ghi trùng, số đếm tăng thêm, cập nhật kép |
| Có thể đổi thứ tự/chia batch không? | Phép gộp không kết hợp; reducer có side effect |
| Đổi sang bất biến có chi phí thế nào? | Sao chép mảng/map lớn mỗi bước gây \(O(n^2)\) |
| Với dữ liệu rỗng và lỗi I/O, hàm làm gì? | Thiếu initialValue, ném lỗi, promise chưa được đợi |

## 13. Bài tập vận dụng

**Bài 1 — Tìm lỗi chia sẻ trạng thái.** Cho mã:

~~~ts
const seed = { count: 0 };
function countValues(xs: readonly number[]) {
  return xs.reduce((s, _x) => {
    s.count++;
    return s;
  }, seed);
}

const a = countValues([1, 2]);
const b = countValues([3]);
~~~

Hỏi `a.count`, `b.count` là bao nhiêu sau cả hai lời gọi? Vì sao? Hãy viết lại theo reducer bất biến.

**Bài 2 — Nhận diện tác dụng phụ.** Một callback tính doanh thu bằng cách cộng tiền vào accumulator nhưng đồng thời gọi `sendAnalyticsEvent(item)`. Nếu xử lý lại toàn bộ batch vì lỗi mạng ở bước cuối, điều gì có thể xảy ra? Hãy đề xuất cách tổ chức lại.

**Bài 3 — Phân biệt mutation cục bộ và chia sẻ.** So sánh hai hàm: (a) dùng mảng mới tạo bên trong hàm để gom mã rồi trả kết quả; (b) dùng mảng cache toàn cục để gom mã và trả cache ấy. Hàm nào có thể được thiết kế để không làm thay đổi trạng thái bên ngoài qua các lời gọi độc lập?

**Bài 4 — Kiểm tra việc gộp batch.** Vì sao không thể tính phép trừ của danh sách bằng cách trừ riêng từng batch rồi trừ các kết quả? Điều kiện đại số nào cần có để gộp batch?

**Bài 5 — Đánh đổi hiệu năng.** Nêu chi phí của `codes: [...acc.codes, item.code]` khi có 100.000 phần tử. Đề xuất một phương án bảo toàn quyền sở hữu dữ liệu, không làm lộ trạng thái dùng chung.

### Gợi ý đáp án

1. Cả `a.count` và `b.count` cuối cùng đều là `3` vì cùng trỏ `seed`. Có thể viết `xs.reduce((count, _x) => count + 1, 0)` và trả một số, hoặc trả object mới mỗi bước: `xs.reduce((s, _x) => ({ count: s.count + 1 }), { count: 0 })`.
2. Analytics có thể được gửi hai lần nếu batch được chạy lại. Có thể tính danh sách sự kiện cần gửi như dữ liệu trong fold, rồi xử lý ở lớp điều phối với cơ chế chống trùng thích hợp cho nghiệp vụ.
3. (a) có thể giới hạn mutation trong một vùng sở hữu cục bộ, tạo kết quả mới cho mỗi lần gọi; (b) thay đổi state dùng chung và có thể khiến kết quả trước đó đổi theo.
4. Phép trừ không kết hợp; cách nhóm thay đổi kết quả. Muốn chia batch rồi gộp theo cùng một phép toán và giá trị đơn vị, phép toán cần kết hợp và có phần tử đơn vị phù hợp.
5. Sao chép phần mảng đang lớn dần có thể dẫn tới \(O(n^2)\) thời gian. Có thể dùng cấu trúc dữ liệu bền vững, hoặc gom vào mảng mới được tạo riêng trong hàm (mutation cục bộ), rồi công bố kết quả cuối cùng mà không chia sẻ mảng ấy với trạng thái cũ.

## 14. Những nguyên tắc cần ghi nhớ

- Trong fold, **accumulator là giá trị trạng thái**, không bắt buộc là đối tượng được sửa tại chỗ. Reducer thuần trả trạng thái mới mà không tạo tác dụng phụ quan sát được.
- **Aliasing kết hợp với mutation** là nguồn gốc của nhiều lỗi: kết quả cũ thay đổi, lần chạy sau bị nhiễm trạng thái trước, người gọi mất quyền kiểm soát dữ liệu.
- **Không tái sử dụng accumulator mutable nằm ngoài hàm** nếu fold được kỳ vọng độc lập giữa các lời gọi.
- **Tách quyết định và I/O:** trước tiên có thể tính kết quả và lệnh như dữ liệu; sau đó thực hiện hiệu ứng ở ranh giới rõ ràng, có xử lý lỗi và retry.
- **Cân bằng bất biến và hiệu năng:** sao chép toàn bộ collection mỗi bước có thể đắt; mutation cục bộ trong phạm vi sở hữu riêng hoặc cấu trúc persistent là những phương án cần cân nhắc.
- **Đừng suy ra tính thuần chỉ từ chữ ký hàm.** Cần xem quyền sở hữu dữ liệu, khả năng bị gọi lại, thứ tự xử lý, tác dụng phụ và khả năng không kết thúc, nhất là khi mở rộng fold sang bất đồng bộ hoặc chạy song song.
