# Scan để giữ các kết quả tích lũy trung gian

Trong **Functional Programming**, một phép **fold** lần lượt đưa các phần tử của một tập dữ liệu vào hàm tích lũy để cho ra **một kết quả cuối cùng**. Nhưng trong nhiều bài toán, chỉ biết kết quả cuối là chưa đủ: cần biết số dư sau *mỗi* giao dịch, tồn kho sau *mỗi* biến động, tổng tiền sau *mỗi* mặt hàng hoặc trạng thái xử lý sau *mỗi* sự kiện. **Scan** giải quyết nhu cầu đó: nó dùng cùng tư duy tích lũy như fold nhưng **giữ lại dãy các trạng thái trung gian**.

Bài học thuộc chương **Gấp và tích lũy** của module **FUNCTIONAL_PROGRAMMING**. Mục tiêu không chỉ là ghi nhớ tên hàm trong một thư viện, mà còn hiểu mô hình trạng thái bất biến, cách dùng hàm bậc cao để hợp thành phép tính, hệ quả của tính thuần và những đánh đổi về bộ nhớ, thực thi lười và tác dụng phụ.

Sau bài này, bạn có thể:

- Phân biệt **map**, **fold** và **scan** bằng kiểu dữ liệu, kết quả và ý nghĩa.
- Tính tay và cài đặt **scan trái**, **scan phải**, phân biệt kết quả có/không bao gồm giá trị khởi đầu.
- Dùng scan cho tổng tiền, số dư, thống kê tích lũy và chuỗi trạng thái.
- Nhận diện lỗi do sửa chung đối tượng trạng thái, hiểu tính thuần của hàm cập nhật.
- Chọn giữa scan, fold, xử lý streaming và các phép tính tiền tố song song theo yêu cầu thực tế.

## 1. Từ fold đến scan: vì sao cần mọi trạng thái?

Giả sử tài khoản bắt đầu với **100 nghìn đồng**, sau đó phát sinh ba giao dịch lần lượt là **+40**, **−25**, **−50** (đơn vị nghìn đồng).

Một phép **fold trái** chỉ cho biết số dư cuối:

~~~text
100 --(+40)--> 140 --(-25)--> 115 --(-50)--> 65
                                                    |
                                                    +--> fold: 65
~~~

Nếu cần giải thích số dư thay đổi ra sao, phát hiện lần đầu số dư xuống dưới ngưỡng, hoặc vẽ đồ thị lịch sử, ta cần tất cả các giá trị:

~~~text
scan: [100, 140, 115, 65]
        ^     ^    ^   ^
      đầu   bước1 bước2 bước3
~~~

**Scan trái** dùng chính quy tắc cập nhật của fold trái nhưng phát ra **trạng thái ban đầu và trạng thái sau từng phần tử**.

| Phép toán | Kết quả trên [40, −25, −50], khởi đầu 100 | Ý nghĩa |
| --- | --- | --- |
| **map** với hàm nhân đôi | [80, −50, −100] | Biến đổi từng phần tử độc lập |
| **foldLeft** với phép cộng | 65 | Chỉ lấy trạng thái cuối |
| **scanLeft** với phép cộng | [100, 140, 115, 65] | Lưu mọi trạng thái từ đầu tới cuối |

Scan còn được gọi là **prefix scan**, **prefix accumulation** hoặc **prefix sum** khi toán tử tích lũy là phép cộng. Tổng tiền tố là trường hợp phổ biến, nhưng scan có thể tích lũy **bất kỳ kiểu trạng thái** nào: số, cặp thống kê, tập giá trị, bản ghi nghiệp vụ hoặc một máy trạng thái.

## 2. Định nghĩa chính xác của scan trái

Với dãy đầu vào **[x₁, x₂, …, xₙ]**, trạng thái khởi đầu **z** và hàm cập nhật **f**, đặt:

\[
s_0 = z,\qquad s_i = f(s_{i-1}, x_i)\quad (1\le i\le n).
\]

Khi đó:

\[
\operatorname{scanLeft}(f,z,[x_1,\ldots,x_n])
=[s_0,s_1,\ldots,s_n].
\]

Trong trường hợp hữu hạn, có thể xem mỗi trạng thái là kết quả fold trên một tiền tố:

\[
s_i=\operatorname{foldLeft}(f,z,[x_1,\ldots,x_i]).
\]

Vì vậy, **scan trả về toàn bộ các kết quả fold trên những tiền tố ngày càng dài**.

Với phép cộng, z = 0 và đầu vào [2, 3, 5]:

| Bước | Phần tử đang xử lý | Cập nhật | Trạng thái | Dãy đầu ra đã có |
| --- | --- | --- | --- | --- |
| 0 | Chưa đọc gì | Khởi đầu | 0 | [0] |
| 1 | 2 | 0 + 2 | 2 | [0, 2] |
| 2 | 3 | 2 + 3 | 5 | [0, 2, 5] |
| 3 | 5 | 5 + 5 | 10 | [0, 2, 5, 10] |

Hai tính chất quan trọng khi **đầu vào hữu hạn**:

1. **scanLeft** với trạng thái khởi đầu có **n + 1 kết quả** khi đầu vào có n phần tử.
2. **Phần tử cuối** của scanLeft đúng bằng kết quả foldLeft cùng hàm cập nhật và cùng trạng thái ban đầu.

~~~text
scanLeft (+) 0 [2,3,5] = [0,2,5,10]
foldLeft (+) 0 [2,3,5] = 10
last (scanLeft (+) 0 [2,3,5]) = 10
~~~

Với dữ liệu rỗng, scan trái **vẫn trả về trạng thái khởi đầu**:

~~~text
scanLeft (+) 0 [] = [0]
foldLeft (+) 0 [] = 0
~~~

Lưu ý: f có thể nhận kiểu trạng thái **S** và kiểu phần tử **A** khác nhau, với chữ ký khái niệm **f: (S, A) → S**. Scan không bị giới hạn ở việc cộng các số cùng kiểu.

## 3. Viết scan bằng Haskell

Haskell cung cấp **scanl** trong thư viện chuẩn:

~~~haskell
scanl (+) 0 [2, 3, 5]
-- [0,2,5,10]

scanl (*) 1 [2, 3, 5]
-- [1,2,6,30]

scanl (\balance delta -> balance + delta) 100 [40, -25, -50]
-- [100,140,115,65]

scanl (+) 0 []
-- [0]
~~~

Chữ ký kiểu tổng quát của hàm:

~~~haskell
scanl :: (b -> a -> b) -> b -> [a] -> [b]
~~~

- **a**: kiểu phần tử đầu vào.
- **b**: kiểu trạng thái tích lũy (cũng là kiểu mỗi phần tử của kết quả).
- **b -> a -> b**: hàm cập nhật nhận trạng thái hiện tại, rồi phần tử kế tiếp, và trả trạng thái mới.
- **b** thứ hai: trạng thái khởi đầu.

Một định nghĩa đệ quy để quan sát cơ chế:

~~~haskell
myScanl :: (b -> a -> b) -> b -> [a] -> [b]
myScanl step seed [] = [seed]
myScanl step seed (x:xs) =
  seed : myScanl step (step seed x) xs
~~~

Mẫu **seed : ...** đặt trạng thái hiện tại vào đầu danh sách kết quả; lời gọi đệ quy tiếp tục với trạng thái vừa tính. Không có cập nhật biến chia sẻ từ bên ngoài. Khi đầu vào rỗng, kết quả chỉ là **[seed]**.

### 3.1. Biến thể scanl1 và câu chuyện giá trị khởi đầu

Haskell cũng có **scanl1**, dùng **phần tử đầu tiên làm trạng thái khởi đầu**:

~~~haskell
scanl1 (+) [2, 3, 5]
-- [2,5,10]

scanl1 (+) ([] :: [Integer])
-- []
~~~

**scanl1** phù hợp khi trạng thái và phần tử cùng kiểu, dãy không cần giá trị seed riêng. Tuy nhiên, nó **không biểu diễn được trạng thái trước khi xử lý phần tử đầu tiên** nếu không có giá trị khởi đầu tường minh. Ngoài ra, kiểu tổng quát của scanl linh hoạt hơn khi trạng thái tích lũy khác kiểu phần tử.

Trong ví dụ số dư, **100** là dữ liệu nghiệp vụ có ý nghĩa nên nên dùng **scanl (+) 100 ...** thay vì gán giao dịch đầu tiên làm số dư.

## 4. Tự cài đặt scan trái trong TypeScript

Các ngôn ngữ đa phong cách như TypeScript, JavaScript, Python hay Kotlin vẫn viết scan được bằng **hàm bậc cao**. Ví dụ dưới đây trả về toàn bộ trạng thái và cho phép kiểu trạng thái khác kiểu dữ liệu đầu vào:

~~~typescript
function scanLeft<A, S>(
  items: readonly A[],
  seed: S,
  step: (state: S, item: A, index: number) => S
): S[] {
  const states: S[] = [seed];
  let current = seed;

  items.forEach((item, index) => {
    current = step(current, item, index);
    states.push(current);
  });

  return states;
}

const deltas = [40, -25, -50];

const balances = scanLeft(
  deltas,
  100,
  (balance, delta) => balance + delta
);

console.log(balances); // [100, 140, 115, 65]
~~~

Hàm **scanLeft** có biến cục bộ **current** thay đổi trong lúc tính. Việc sử dụng biến tạm này **không tự làm mất tính thuần**: nếu hàm cập nhật **step** thuần, các dữ liệu đầu vào không bị sửa và không có hiệu ứng quan sát được ra ngoài, mỗi lần gọi với cùng đầu vào sẽ tạo cùng kết quả.

Điều quan trọng là **không mutate đối tượng trạng thái đang được chia sẻ**. Mỗi bước cần tạo một trạng thái mới, hoặc phải bảo đảm không có tham chiếu cũ bị sửa. Rủi ro khi dùng object sẽ được xem kỹ ở phần sau.

### 4.1. Inclusive và exclusive scan

Với dãy **[2, 3, 5]**, phép cộng và trạng thái khởi đầu **0**:

- **Đầy đủ cả seed và mọi bước:** **[0, 2, 5, 10]** — kết quả của scanLeft ở trên, dài n + 1.
- **Inclusive prefix scan:** **[2, 5, 10]** — mỗi vị trí bao gồm luôn phần tử hiện tại, dài n.
- **Exclusive prefix scan:** **[0, 2, 5]** — mỗi vị trí là kết quả *trước khi* xử lý phần tử hiện tại, dài n.

~~~typescript
const values = [2, 3, 5];
const allStates = scanLeft(values, 0, (sum, x) => sum + x);
const inclusive = allStates.slice(1);
const exclusive = allStates.slice(0, -1);

console.log(allStates); // [0, 2, 5, 10]
console.log(inclusive); // [2, 5, 10]
console.log(exclusive); // [0, 2, 5]
~~~

Đối với dãy rỗng, dạng **allStates** là **[seed]**, còn dạng inclusive/exclusive dài n đều là **[]**. Tên hàm trong từng thư viện có thể áp dụng quy ước khác nhau về việc chứa seed, vì vậy phải đọc hợp đồng API, nhất là khi so sánh thư viện dữ liệu, API GPU hoặc thuật toán song song.

## 5. Scan phải: tích lũy từ cuối dãy

**scanRight/scanr** ghi lại các trạng thái khi gấp dãy **từ bên phải**. Cho đầu vào [x₁, …, xₙ] và seed z, tính:

\[
r_n=z,\qquad r_{i-1}=f(x_i,r_i)\quad (i=n,\ldots,1).
\]

Kết quả theo **thứ tự vị trí của dãy đầu vào** là:

\[
\operatorname{scanRight}(f,z,[x_1,\ldots,x_n])
=[r_0,r_1,\ldots,r_n].
\]

Ví dụ:

~~~haskell
scanr (+) 0 [2, 3, 5]
-- [10,8,5,0]

scanr (-) 0 [1, 2, 3]
-- [2,-1,3,0]
~~~

Với phép cộng, các giá trị là **tổng của các hậu tố (suffixes)**:

| Vị trí | Hậu tố được tính | Tổng |
| --- | --- | --- |
| 0 | [2, 3, 5] | 10 |
| 1 | [3, 5] | 8 |
| 2 | [5] | 5 |
| 3 | [] | 0 |

Với phép trừ, cần chú ý hướng và thứ tự đối số:

~~~text
scanr (-) 0 [1,2,3]
= [1 - (2 - (3 - 0)), 2 - (3 - 0), 3 - 0, 0]
= [2, -1, 3, 0]

scanl (-) 0 [1,2,3]
= [0, -1, -3, -6]
~~~

Do phép trừ **không kết hợp** (*non-associative*), không thể đổi tùy ý scan trái thành scan phải hoặc đảo chiều dữ liệu rồi dùng lại nguyên cách gọi. Hai hướng gấp thể hiện **quy tắc nhóm phép tính khác nhau**.

### 5.1. Cài đặt scan phải cho mảng hữu hạn

~~~typescript
function scanRight<A, S>(
  items: readonly A[],
  seed: S,
  step: (item: A, state: S, index: number) => S
): S[] {
  const states: S[] = new Array(items.length + 1);
  let current = seed;
  states[items.length] = seed;

  for (let i = items.length - 1; i >= 0; i--) {
    current = step(items[i], current, i);
    states[i] = current;
  }

  return states;
}

console.log(scanRight([1, 2, 3], 0, (x, state) => x - state));
// [2, -1, 3, 0]
~~~

Khác với scan trái, việc sinh **phần tử kết quả đầu tiên** của scan phải thường cần biết toàn bộ hậu tố. Với phép cộng trên luồng dữ liệu vô hạn, tổng hậu tố đầu tiên không thể có ngay; vì vậy phải xét kỹ khả năng streaming, tính lười và dạng hàm cập nhật trước khi chọn scan phải.

## 6. Ví dụ thực tế: tồn kho sau từng sự kiện

Một hệ thống kho ghi lại thay đổi số lượng theo từng sự kiện. Số lượng ban đầu là **20 sản phẩm**, các biến động lần lượt là **+10, −15, −9, +7**. Yêu cầu nghiệp vụ: xác định chính xác **thời điểm đầu tiên tồn kho xuống dưới 10**.

~~~typescript
type StockChange = Readonly<{
  eventId: string;
  delta: number;
}>;

const changes: readonly StockChange[] = [
  { eventId: "e1", delta: 10 },
  { eventId: "e2", delta: -15 },
  { eventId: "e3", delta: -9 },
  { eventId: "e4", delta: 7 }
];

const stockTimeline = scanLeft(
  changes,
  20,
  (stock, change) => stock + change.delta
);

console.log(stockTimeline); // [20, 30, 15, 6, 13]

const firstLowIndex = stockTimeline.findIndex(
  (stock, index) => index > 0 && stock < 10
);

const triggeringEvent =
  firstLowIndex === -1 ? undefined : changes[firstLowIndex - 1];

console.log(triggeringEvent?.eventId); // "e3"
~~~

Vì **stockTimeline[0]** là trạng thái ban đầu, **stockTimeline[i + 1]** là trạng thái **sau sự kiện changes[i]**. Sự chênh lệch chỉ số này thường là nguồn lỗi off-by-one; cần thống nhất rõ quy ước khi lưu, vẽ biểu đồ hoặc hiển thị.

| Thời điểm | Sự kiện | Tồn kho sau sự kiện |
| --- | --- | --- |
| Ban đầu | — | 20 |
| 1 | e1: +10 | 30 |
| 2 | e2: −15 | 15 |
| 3 | e3: −9 | **6** |
| 4 | e4: +7 | 13 |

Nếu mục đích chỉ là **tồn kho hiện tại**, dùng fold sẽ không phải lưu các trạng thái trung gian. Nhưng nếu muốn **hiển thị lịch sử**, **phát hiện lần chạm ngưỡng**, **phân tích điểm bất thường** hoặc **kiểm tra lại chuỗi sự kiện**, scan cho đúng dạng dữ liệu cần dùng.

Trong hệ thống sản xuất, cần quyết định trước các bất biến nghiệp vụ: delta có phải số nguyên không, tồn kho có được âm không, sự kiện có bị lặp không, thứ tự sự kiện có đáng tin không. Scan **tái dựng trạng thái theo thứ tự đầu vào**; nó không tự giải quyết vấn đề nhập liệu hoặc cạnh tranh cập nhật trong cơ sở dữ liệu.

## 7. Scan với kiểu trạng thái khác kiểu đầu vào

Các bài toán thực tế thường cần nhiều hơn một số duy nhất. Ví dụ tính **trung bình chạy (running average)** của các điểm đo. Đầu vào là **number**; trạng thái tích lũy là cặp **(sum, count)**:

~~~typescript
type AverageState = Readonly<{
  sum: number;
  count: number;
}>;

const measurements = [10, 20, 15, 35];

const averageStates = scanLeft<number, AverageState>(
  measurements,
  { sum: 0, count: 0 },
  (state, value) => ({
    sum: state.sum + value,
    count: state.count + 1
  })
);

const runningAverages = averageStates
  .slice(1)
  .map(({ sum, count }) => sum / count);

console.log(runningAverages); // [10, 15, 15, 20]
~~~

Ở ví dụ này:

1. **scanLeft** tích lũy các bản ghi bất biến **{sum, count}**;
2. **slice(1)** bỏ trạng thái trước khi nhận điểm đo nào;
3. **map** biến từng trạng thái thành trung bình.

Đây là cách hợp thành **scan + map**: scan xử lý **quan hệ giữa các bước**, còn map trình bày **giá trị muốn xem ở mỗi bước**. Nếu chỉ cần trung bình cuối cùng, **fold** với cùng kiểu trạng thái tiết kiệm bộ nhớ hơn.

Với đầu vào rỗng, trạng thái ban đầu là **{sum: 0, count: 0}** và không có trung bình hợp lệ. Không được chia **0/0** để biểu diễn trung bình của tập rỗng; hãy dùng kiểu **Option/Maybe**, một kết quả có thể vắng mặt, hoặc một quy ước hiển thị rõ ràng.

## 8. Scan và bất biến: lỗi thường khó nhận ra

**Scan phải giữ các trạng thái trung gian có ý nghĩa tại thời điểm chúng được tạo ra.** Nếu tất cả phần tử kết quả trỏ đến **cùng một đối tượng có thể sửa**, dữ liệu lịch sử sẽ bị thay đổi mỗi khi trạng thái hiện tại cập nhật.

Ví dụ sai:

~~~typescript
const shared = { total: 0 };
const wrong = scanLeft([2, 3, 5], shared, (state, value) => {
  state.total += value; // Sửa cùng một đối tượng
  return state;          // Trả lại cùng tham chiếu
});

console.log(wrong.map((state) => state.total));
// [10, 10, 10, 10] - lịch sử đã bị ghi đè
~~~

Kết quả mong muốn đáng ra là **[0, 2, 5, 10]**. Với object, sửa dữ liệu tại chỗ có thể khiến cả seed do người gọi giữ và các trạng thái đã ghi trong kết quả cùng bị biến đổi.

Sửa bằng phép biến đổi **tạo đối tượng mới**:

~~~typescript
type TotalState = Readonly<{ total: number }>;

const correct = scanLeft<number, TotalState>(
  [2, 3, 5],
  { total: 0 },
  (state, value) => ({ total: state.total + value })
);

console.log(correct.map((state) => state.total));
// [0, 2, 5, 10]
~~~

Tính thuần của scan phụ thuộc vào hàm cập nhật và các dữ liệu tham chiếu: nếu **step** đọc đồng hồ, phát log, dùng số ngẫu nhiên hoặc thay đổi bộ nhớ dùng chung, lời gọi toàn bộ có thể có hiệu ứng. **readonly** trong TypeScript hỗ trợ kiểm tra kiểu nhưng không tự đóng băng đối tượng ở runtime, đặc biệt với dữ liệu lồng nhau.

Khi cần khẳng định kết quả lịch sử thực sự bất biến, hãy lựa chọn cấu trúc dữ liệu/kiểu thích hợp, kiểm soát quyền sở hữu tham chiếu và xác định hành vi của các đối tượng lồng nhau. Với đối tượng lớn, một cấu trúc **persistent data structure** có thể giúp chia sẻ phần không đổi thay vì sao chép toàn bộ trạng thái mỗi lần.

## 9. Scan, streaming và lazy evaluation

Khi **trả về mảng toàn bộ trạng thái**, scan bắt buộc dùng bộ nhớ cho **n + 1 kết quả**. Tuy nhiên, trong nhiều ứng dụng người dùng chỉ cần **nhận tuần tự** các trạng thái để vẽ biểu đồ, thông báo, hoặc xử lý khi dữ liệu đến.

### 9.1. Sinh các trạng thái theo nhu cầu

TypeScript/JavaScript có thể dùng **generator** để không tạo sẵn một mảng kết quả:

~~~typescript
function* scanLeftStream<A, S>(
  items: Iterable<A>,
  seed: S,
  step: (state: S, item: A) => S
): Generator<S> {
  let current = seed;
  yield current;

  for (const item of items) {
    current = step(current, item);
    yield current;
  }
}

const stream = scanLeftStream([2, 3, 5], 0, (sum, x) => sum + x);
for (const prefixSum of stream) {
  console.log(prefixSum); // 0, rồi 2, rồi 5, rồi 10
}
~~~

Generator **trì hoãn** việc tính trạng thái tiếp theo cho đến khi được yêu cầu. Nếu người nhận chỉ đọc ba kết quả đầu, các bước sau đó chưa cần thực hiện. Đây là một dạng **lazy/streaming evaluation ở cấp API**, dù JavaScript là ngôn ngữ chủ yếu đánh giá eager.

Với trạng thái kích thước cố định và nguồn dữ liệu có thể duyệt tuần tự, generator duy trì bộ nhớ tính toán khoảng **O(1)** ngoài dữ liệu của nguồn và kết quả mà người tiêu thụ quyết định lưu. Nếu người tiêu thụ chuyển toàn bộ generator thành mảng, chi phí giữ lịch sử **O(n)** lại xuất hiện. Đối với nguồn rất lớn, chi phí của chính đối tượng trạng thái hoặc nội dung nó tham chiếu cũng phải được tính đến.

### 9.2. Danh sách lười trong Haskell

Haskell có thể tính các tiền tố cần dùng mà không bắt buộc đánh giá hết danh sách đầu vào:

~~~haskell
take 5 (scanl (+) 0 [1..])
-- [0,1,3,6,10]
~~~

Nguồn **[1..]** là dãy vô hạn nhưng phép **take 5** chỉ yêu cầu năm trạng thái đầu tiên. Đây là sự kết hợp tự nhiên giữa **scan** và **lazy evaluation**. Tuy nhiên, đánh giá lười không đảm bảo chi phí bộ nhớ luôn nhỏ: các phép cập nhật và biểu thức trì hoãn có thể tích tụ nếu chương trình giữ nhiều tham chiếu hoặc không ép tính toán phù hợp.

Khi cần trạng thái tích lũy nghiêm ngặt, Haskell có biến thể **scanl'** trong **Data.List**. Đánh đổi giữa **scanl** và **scanl'** phụ thuộc loại dữ liệu tích lũy, cách tiêu thụ kết quả và hiệu năng cần đo. Nếu chỉ lấy kết quả cuối trên tập hữu hạn, **foldl'** thường là lựa chọn thực tế tốt hơn việc sinh cả dãy scan.

### 9.3. Điểm khác biệt với scan phải

Với scan trái, trạng thái kế tiếp phụ thuộc vào **trạng thái trước và phần tử mới** nên phù hợp xử lý dòng sự kiện đến lần lượt. Với scan phải, trạng thái ở vị trí đầu **thường phụ thuộc vào cả những phần tử phía sau**. Cài đặt trên mảng hữu hạn có thể duyệt ngược, nhưng một luồng chỉ đi tiến, chưa biết khi nào kết thúc sẽ không đáp ứng cùng cơ chế đó cho các hàm tích lũy như phép cộng.

Không nên kết luận mọi scan phải đều bất khả thi trên dữ liệu lười: mức độ sinh kết quả còn phụ thuộc toán tử và cách dữ liệu được biểu diễn. Điều cần kiểm tra là **muốn xuất kết quả đầu tiên thì phải biết bao nhiêu phần của đầu vào?**

## 10. Chi phí và lựa chọn phù hợp

Giả sử có **n** phần tử và việc cập nhật một trạng thái có chi phí hằng số:

| Kỹ thuật | Thời gian | Bộ nhớ giữ kết quả | Dùng khi |
| --- | --- | --- | --- |
| **foldLeft** trả trạng thái cuối | O(n) | O(1) cho trạng thái kích thước cố định | Chỉ cần tổng, trạng thái hoặc thống kê cuối |
| **scanLeft** trả mảng | O(n) | O(n) trạng thái | Cần toàn bộ lịch sử tích lũy, biểu đồ, truy vết |
| **scanLeft** phát qua generator | O(n) nếu đọc hết | O(1) bổ sung nếu tiêu thụ tuần tự | Nguồn lớn hoặc xử lý dữ liệu theo dòng |
| **scanRight** trên mảng | O(n) | O(n) trạng thái | Cần hậu tố, có thể đọc dữ liệu từ cuối |

Đây là đánh giá đơn giản: nếu bản thân trạng thái tăng kích thước, chẳng hạn tích lũy một danh sách bằng cách sao chép cả danh sách tại mỗi bước, chi phí có thể vượt **O(n)** về thời gian và bộ nhớ. Tránh nối mảng/chuỗi lớn trong reducer mà không kiểm tra độ phức tạp thực tế.

**Scan song song** là một thuật toán quan trọng khi toán tử có tính **kết hợp (associative)** và có **phần tử đơn vị (identity)**, ví dụ phép cộng số nguyên chính xác trong giới hạn kiểu:

~~~text
Kết hợp:   (a ◦ b) ◦ c = a ◦ (b ◦ c)
Đơn vị e:  e ◦ a = a ◦ e = a
~~~

Khi những điều kiện này được bảo đảm, có thể chia dữ liệu thành các khối, tính tổng từng khối rồi hiệu chỉnh kết quả tiền tố để khai thác nhiều lõi CPU/GPU. Tuy nhiên:

- **Trừ và chia** nói chung không có tính kết hợp, nên đổi cách nhóm phép toán có thể đổi kết quả.
- **Phép cộng số thực dấu phẩy động** có sai số làm kết quả có thể khác khi thay thứ tự nhóm, dù phép cộng thực lý tưởng có tính kết hợp.
- Một hàm cập nhật trạng thái tùy ý **(S, A) → S** không tự động là phép toán kết hợp trên một tập cùng kiểu, do đó không mặc nhiên được song song hóa như prefix sum.
- Một scan với reducer có tác dụng phụ cũng không thể tùy tiện đổi thứ tự thực thi vì sẽ ảnh hưởng đến hành vi quan sát được.

Điều này liên hệ tới lý thuyết **Monoid** trong lập trình hàm: một tập các giá trị với phép toán kết hợp và phần tử đơn vị. Monoid cung cấp cơ sở đại số cho nhiều phép fold và scan tối ưu, nhưng **scan tổng quát** vẫn có thể hoạt động tuần tự khi hàm cập nhật không thỏa điều kiện đó. Không cần gắn nhãn Functor hay Monad cho mọi phép scan; các khái niệm này giải quyết những dạng hợp thành khác nhau trong FP.

## 11. Phân biệt scan với những kỹ thuật gần gũi

| Kỹ thuật | Câu hỏi nó trả lời | Khi nên chọn |
| --- | --- | --- |
| **map** | Mỗi phần tử trở thành giá trị gì, độc lập với các phần tử trước? | Chuyển đổi định dạng, tính giá theo từng sản phẩm |
| **filter** | Phần tử nào thỏa điều kiện? | Lọc giao dịch, lọc sự kiện |
| **fold** | Tất cả phần tử tạo ra kết quả cuối nào? | Tổng cuối, trạng thái cuối, gộp báo cáo |
| **scan** | Trạng thái tích lũy sau mỗi bước là gì? | Lịch sử số dư, tồn kho, running average |
| **windowed/rolling** | Chỉ những phần tử trong cửa sổ gần nhất tạo ra kết quả gì? | Trung bình 7 ngày gần nhất, rolling maximum |
| **mapAccum** hoặc biến thể tương đương | Vừa truyền trạng thái qua từng phần tử, vừa phát đầu ra được tạo riêng cho phần tử đó? | Phân tích cú pháp có trạng thái, đánh chỉ số hoặc biến đổi luồng |

**Scan** khác **rolling window**: tổng tiền tố tính từ điểm bắt đầu, còn tổng theo cửa sổ có thể loại bỏ dữ liệu đã cũ. Trong một số trường hợp, có thể dùng hiệu giữa hai tổng tiền tố để tính tổng cửa sổ, nhưng đó là một bước biến đổi bổ sung và cần tính đến đặc tính phép toán.

**Scan** cũng khác **event sourcing** theo nghĩa đầy đủ: event sourcing là cách lưu lại các sự kiện miền và dựng trạng thái từ chúng, trong đó scan là một công cụ tự nhiên để **tái dựng các trạng thái liên tiếp**. Bản thân scan không xử lý cơ chế lưu trữ, kiểm soát trùng sự kiện, idempotency hay thứ tự nhất quán giữa các nguồn.

## 12. Kiểm thử các bất biến của scan

Thay vì chỉ kiểm tra một kết quả cụ thể, có thể đặt ra những **bất biến (invariants)** đúng với mọi đầu vào hữu hạn:

1. Độ dài kết quả có seed bằng **độ dài đầu vào + 1**.
2. Kết quả đầu tiên bằng **seed**.
3. Mọi cặp trạng thái liên tiếp phải thỏa **states[i + 1] = step(states[i], items[i])**.
4. Kết quả cuối bằng **foldLeft** với cùng seed và step.
5. Khi reducer thuần và dữ liệu đầu vào bất biến, việc scan không được sửa dữ liệu gốc.

Ví dụ kiểm thử bằng Node.js và TypeScript:

~~~typescript
import assert from "node:assert/strict";

const items = [2, 3, 5];
const seed = 0;
const step = (sum: number, item: number) => sum + item;
const actual = scanLeft(items, seed, step);

assert.deepEqual(actual, [0, 2, 5, 10]);
assert.equal(actual.length, items.length + 1);
assert.equal(actual[0], seed);
assert.equal(actual.at(-1), items.reduce(step, seed));

for (let i = 0; i < items.length; i++) {
  assert.equal(actual[i + 1], step(actual[i], items[i]));
}

assert.deepEqual(items, [2, 3, 5]);
assert.deepEqual(scanLeft([], seed, step), [seed]);
~~~

Trong môi trường JavaScript cũ, có thể thay **actual.at(-1)** bằng **actual[actual.length - 1]**. Với trạng thái là đối tượng, kiểm thử cần so sánh **giá trị theo từng thời điểm** và phát hiện việc dùng lại tham chiếu có thể sửa; chỉ kiểm tra phần tử cuối chưa đủ.

## 13. Bài tập tự luyện có hướng giải

**Bài 1 — Tính tay.** Với đầu vào **[3, −1, 4]**, seed **2** và hàm cộng, hãy viết kết quả của foldLeft, scanLeft đầy đủ, inclusive scan và exclusive scan.

**Đáp án:** foldLeft = **8**; scanLeft đầy đủ = **[2, 5, 4, 8]**; inclusive = **[5, 4, 8]**; exclusive = **[2, 5, 4]**. Lưu ý các kết quả inclusive/exclusive ở đây dùng **seed = 2**; thuật ngữ inclusive không mặc nhiên có nghĩa bắt đầu từ số 0.

**Bài 2 — Hướng tích lũy.** Tính hai biểu thức sau và giải thích tại sao kết quả khác nhau:

~~~haskell
scanl (-) 0 [1, 2, 3]
scanr (-) 0 [1, 2, 3]
~~~

**Đáp án:** lần lượt **[0, −1, −3, −6]** và **[2, −1, 3, 0]**. Khác biệt đến từ vị trí seed, hướng xét phần tử và thứ tự kết hợp các phép trừ.

**Bài 3 — Phát hiện trạng thái lỗi.** Từ tồn kho 20 và các delta **[10, −15, −9, 7]**, hãy tìm sự kiện đầu tiên khiến tồn kho dưới 10.

**Đáp án:** scan được **[20, 30, 15, 6, 13]**; sự kiện thứ ba (**−9**) gây ra trạng thái **6**. Nếu lấy chỉ số trên mảng trạng thái có seed ở đầu, phải trừ 1 để tìm chỉ số trên mảng sự kiện.

**Bài 4 — Đánh giá lựa chọn.** Một dịch vụ nhận 10 triệu sự kiện, chỉ cần tổng cuối; một bảng điều khiển cần phát ra tổng chạy sau từng sự kiện. Nên dùng gì?

**Gợi ý:** dịch vụ chỉ cần tổng cuối dùng **fold**; bảng điều khiển dùng **scan** hoặc **scan streaming** nếu không cần giữ toàn bộ lịch sử trong RAM. Dữ liệu theo thời gian có thể dùng nguồn streaming với kiểm soát backpressure, batch và lưu trữ tùy nền tảng.

**Bài 5 — Trạng thái phức hợp.** Đầu vào **[4, −2, 7]**. Hãy dùng scan giữ cặp **{sum, maximumPrefixSum}** sao cho mỗi kết quả ghi nhận tổng hiện tại và giá trị tổng lớn nhất từng thấy, với seed **{sum: 0, maximumPrefixSum: 0}**.

~~~typescript
type PeakState = Readonly<{
  sum: number;
  maximumPrefixSum: number;
}>;

const peaks = scanLeft<number, PeakState>(
  [4, -2, 7],
  { sum: 0, maximumPrefixSum: 0 },
  (state, delta) => {
    const sum = state.sum + delta;
    return {
      sum,
      maximumPrefixSum: Math.max(state.maximumPrefixSum, sum)
    };
  }
);

// [
//   {sum: 0, maximumPrefixSum: 0},
//   {sum: 4, maximumPrefixSum: 4},
//   {sum: 2, maximumPrefixSum: 4},
//   {sum: 9, maximumPrefixSum: 9}
// ]
~~~

Bài 5 cho thấy **scan là phép chuyển trạng thái tổng quát**, không chỉ là tổng tích lũy. Nó giữ đủ lịch sử để trả lời *tại từng bước hệ thống biết gì*, trong khi hàm cập nhật vẫn có thể được viết thuần, dùng dữ liệu bất biến và được kiểm thử độc lập.

## 14. Câu hỏi nên tự hỏi khi thiết kế

Trước khi chọn scan, hãy xác định **người dùng kết quả cần gì**: chỉ trạng thái cuối, mọi trạng thái, hay một luồng trạng thái theo thời gian? Sau đó xác định **seed** có ý nghĩa nghiệp vụ gì, **mỗi phần tử đầu vào làm thay đổi trạng thái ra sao**, **kết quả có cần giữ vĩnh viễn không**, và **reducer có tác dụng phụ hoặc sửa dữ liệu dùng chung không**. Nếu muốn đổi thứ tự hoặc song song hóa, cần chứng minh tính kết hợp của phép toán thay vì dựa vào tên gọi scan.

Tư duy cốt lõi của Functional Programming ở đây là **diễn tả sự tiến triển của trạng thái bằng chuỗi phép biến đổi giá trị**. **Fold** lấy điểm kết thúc của chuỗi ấy; **scan** giữ các mốc trên đường đi. Khi chọn đúng hình thức, ta có thể vừa suy luận rõ ràng về kết quả, vừa tạo được lịch sử phục vụ giải thích, kiểm thử, cảnh báo và hiển thị.
