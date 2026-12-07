# Lựa chọn đánh giá sớm hay lười theo chi phí và yêu cầu rõ ràng

Khi viết chương trình, chúng ta thường hỏi **cần tính gì**. Với lập trình hàm, một câu hỏi quan trọng không kém là **nên tính vào lúc nào**. Một kết quả có thể được tạo ngay khi biểu thức xuất hiện (*đánh giá sớm*, eager evaluation), hoặc chỉ được tạo khi thật sự có người yêu cầu (*đánh giá lười*, lazy evaluation). Việc chọn sai thời điểm có thể gây tính toán thừa, độ trễ bất ngờ, sử dụng nhiều bộ nhớ, dữ liệu hết hạn hoặc thay đổi thứ tự tác dụng phụ.

Bài học thuộc chương **Đánh giá và tính lười** của module **FUNCTIONAL_PROGRAMMING**. Trọng tâm là **ra quyết định theo chi phí thực tế và hợp đồng hành vi**, dựa trên các khái niệm pure function, dữ liệu bất biến, hàm bậc cao, hợp thành, đệ quy và lazy evaluation. Các ví dụ dùng TypeScript để thể hiện cách lựa chọn trong ngôn ngữ có đánh giá đối số theo giá trị; những ý tưởng này cũng áp dụng được cho cấu trúc dữ liệu và ngôn ngữ có cơ chế tính lười tích hợp.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **đánh giá sớm**, **trì hoãn không ghi nhớ** và **trì hoãn có ghi nhớ kết quả**.
2. So sánh chi phí CPU, cấp phát bộ nhớ, độ trễ và số lần sử dụng để quyết định nên tính trước hay chỉ tính khi cần.
3. Chọn giữa giá trị đã tính, thunk, memoized thunk, generator/iterator và các API dừng sớm.
4. Giải thích cách thời điểm đánh giá ảnh hưởng đến ngoại lệ, tài nguyên, trạng thái thay đổi và tác dụng phụ.
5. Thiết kế API biểu lộ rõ chi phí, thời điểm thực thi và quy tắc tính lại; kiểm chứng lựa chọn bằng đo đạc.

## 1. Hiểu chính xác hai chiến lược

**Đánh giá sớm (eager/strict)**: phép tính được thực hiện trước khi kết quả được chuyển cho bước kế tiếp. Trong JavaScript, biểu thức đối số của lời gọi hàm thông thường được đánh giá trước khi hàm được gọi.

**Đánh giá lười (lazy/deferred)**: phép tính được biểu diễn để thực hiện về sau, khi có nhu cầu. Một cách triển khai thủ công là **thunk**, tức hàm không tham số chứa phép tính. Cấu trúc lười như generator có thể trì hoãn việc tạo **từng phần tử** của chuỗi.

~~~ts
type Thunk<T> = () => T;

function calculateDetail(): string {
  console.log("Đã tính chi tiết");
  return "Báo cáo chi tiết";
}

function showEager(show: boolean, detail: string): string {
  return show ? detail : "Tóm tắt";
}

function showLazy(show: boolean, detail: Thunk<string>): string {
  return show ? detail() : "Tóm tắt";
}

showEager(false, calculateDetail());
// calculateDetail vẫn chạy trước showEager.

showLazy(false, () => calculateDetail());
// Chưa gọi calculateDetail vì không cần kết quả.
~~~

Việc tạo hàm **() => calculateDetail()** không chạy thân hàm. **Lệnh gọi detail()** mới buộc phép tính thực hiện, thường gọi là *force*. Tuy vậy, thunk thông thường **không tự ghi nhớ** kết quả; nếu gọi hai lần thì tính hai lần.

### Phân biệt thời điểm, số lần và tính bất đồng bộ

| Cơ chế | Khi nào bắt đầu? | Lần dùng tiếp theo | Ý nghĩa |
| --- | --- | --- | --- |
| Giá trị eager | Khi biểu thức được đánh giá | Dùng giá trị đã có | Chi phí trả trước |
| Thunk không cache | Mỗi lần gọi thunk | Tính lại | Trì hoãn, không chia sẻ kết quả |
| Thunk có cache | Khi gọi lần đầu | Dùng lại kết quả đã lưu | Trì hoãn và chia sẻ |
| Generator | Khi yêu cầu từng phần tử | Tiếp tục từ trạng thái hiện tại | Sản xuất dữ liệu từng phần |
| Promise thông thường | Công việc có thể khởi động ngay lúc tạo/calling | Kết quả phụ thuộc Promise cụ thể | Cơ chế bất đồng bộ; không đồng nghĩa với lazy |

Đánh giá sớm hay lười là quyết định về **thời điểm tính**. Ghi nhớ kết quả là quyết định về **có phải tính lại không**. Bất đồng bộ là quyết định về **cách chờ kết quả**. Ba trục này độc lập về khái niệm và có thể kết hợp.

## 2. Mô hình chi phí để ra quyết định

Đừng mặc định lazy luôn nhanh hơn hoặc eager luôn đơn giản hơn. Cần xem **chi phí nào quan trọng**, **khi nào phát sinh**, và **có bao nhiêu trường hợp thật sự cần kết quả**.

Gọi:

- **C**: chi phí để tính một kết quả (thời gian CPU, I/O hoặc công việc quy đổi).
- **p**: xác suất kết quả được yêu cầu ít nhất một lần trong vòng đời đang xét, với 0 ≤ p ≤ 1.
- **D**: chi phí tạo thunk và điều phối việc gọi.
- **R**: số lần trung bình sử dụng kết quả trong một trường hợp cần nó.
- **M**: lượng bộ nhớ phải giữ nếu cache kết quả.

Để minh họa, giả sử C tương đối ổn định, một phép tính eager luôn chạy đúng một lần và kết quả có thể tái sử dụng. Bỏ qua các chi phí khác:

~~~text
Eager:                       E[chi phí] ≈ C
Lazy không cache:            E[chi phí] ≈ D + p × R × C
Lazy có cache (thành công):  E[chi phí] ≈ D + p × C + chi phí quản lý cache
~~~

Đây là **mô hình ước lượng**, không phải công thức hiệu năng chính xác cho mọi chương trình. Chẳng hạn, thời gian I/O, cache của hệ thống, số phần tử thật sự đi qua, GC và kích thước kết quả cũng ảnh hưởng đáng kể. Trong trường hợp không có nhu cầu dùng kết quả, lazy tiết kiệm được phần tính C nhưng vẫn có chi phí thiết lập D.

### Ví dụ về xác suất sử dụng

Một màn hình tạo chi tiết phân tích mất 40 ms CPU. Giả sử chỉ 10% lượt mở trang yêu cầu chi tiết:

~~~text
Chi phí CPU tính chi tiết trung bình khi eager ≈ 40 ms/lượt
Chi phí CPU tính chi tiết trung bình khi lazy  ≈ 0,1 × 40 = 4 ms/lượt
~~~

Nếu chưa kể overhead, lazy tiết kiệm khoảng **36 ms CPU trung bình mỗi lượt**. Nhưng người thuộc 10% cần xem chi tiết phải chờ thêm khoảng 40 ms **ngay tại thời điểm mở chi tiết**, thay vì nhận kết quả đã được tính trước. Tối ưu tổng CPU và tối ưu độ trễ của một hành động không phải lúc nào cũng giống nhau.

Nếu 100% người dùng đều mở chi tiết ngay sau khi trang tải, công việc chỉ bị dời thời điểm; lazy không loại bỏ được C. Với một phép cộng cực rẻ, chi phí tạo closure hoặc cache có thể còn lớn hơn phần tiết kiệm.

### Chi phí cần khảo sát

| Chiều đánh giá | Eager có thể tốt hơn khi | Lazy có thể tốt hơn khi |
| --- | --- | --- |
| Tổng CPU | Kết quả luôn cần, tính rẻ | Kết quả hiếm khi dùng, tính đắt |
| Độ trễ lúc sử dụng | Cần phản hồi ngay khi mở tính năng | Chấp nhận đợi lúc dùng để giảm tải ban đầu |
| Bộ nhớ | Giá trị nhỏ và dùng nhiều lần | Không muốn giữ nhiều kết quả chưa cần |
| Nhiều lượt sử dụng | Dùng lại giá trị đã tính | Có memoization hoặc nhu cầu rất ít |
| Khả năng dừng sớm | Tất cả phần tử đều phải duyệt | Chỉ cần vài phần tử hoặc điều kiện đầu tiên thỏa |
| Đọc/debug | Luồng thực thi tuyến tính, dễ dự đoán | Ranh giới force rõ và logic tính độc lập |
| Tác dụng phụ | Bắt buộc phải chạy ở thời điểm xác định | Chỉ chạy hành động nếu người dùng thật sự yêu cầu |

Không nên so sánh chỉ bằng tổng thời gian thực thi. Một thiết kế có thể giảm 80% tổng số phép tính nhưng gây giật giao diện khi lần đầu mở tab. Cần biết **mục tiêu sản phẩm** là tốc độ khởi tạo, độ trễ tương tác, thông lượng, chi phí máy chủ hay mức sử dụng bộ nhớ.

## 3. Khi nào nên đánh giá sớm?

### 3.1. Kết quả gần như chắc chắn sẽ được dùng

Nếu mỗi lần trả kết quả trang đều cần số lượng sản phẩm, tổng số tiền hay trạng thái hợp lệ, tính sớm thường có lợi: không phải mang theo thunk và không có thời điểm force bất ngờ.

~~~ts
type CartItem = Readonly<{
  price: number;
  quantity: number;
}>;

function cartTotal(items: readonly CartItem[]): number {
  return items.reduce(
    (sum, item) => sum + item.price * item.quantity,
    0,
  );
}

function renderSummary(items: readonly CartItem[]): string {
  const total = cartTotal(items); // Luôn cần cho phần tóm tắt.
  return "Tổng tiền: " + total;
}
~~~

Với các tác vụ rẻ và chắc chắn cần, sự đơn giản của eager thường là ưu điểm đáng kể. Nếu phép tính vẫn rất tốn kém, có thể cần tối ưu thuật toán hoặc cấu trúc dữ liệu thay vì chỉ đổi thời điểm đánh giá.

### 3.2. Cần xác thực và báo lỗi tại ranh giới rõ ràng

Một API nhận dữ liệu đầu vào không hợp lệ có thể cần trả lỗi **ngay khi tiếp nhận**, trước khi ghi dữ liệu hoặc gửi phản hồi thành công.

~~~ts
type Config = Readonly<{ maxItems: number }>;

function parseConfig(raw: string): Config {
  const parsed: unknown = JSON.parse(raw);
  if (
    typeof parsed !== "object" ||
    parsed === null ||
    !("maxItems" in parsed) ||
    typeof parsed.maxItems !== "number" ||
    !Number.isInteger(parsed.maxItems) ||
    parsed.maxItems < 0
  ) {
    throw new Error("Cấu hình maxItems không hợp lệ");
  }
  return { maxItems: parsed.maxItems };
}

function prepareJob(raw: string) {
  const config = parseConfig(raw); // Lỗi được báo tại bước chuẩn bị.
  return () => runJob(config);     // Chỉ phần chạy job được hoãn.
}
~~~

Hàm **runJob** ở đây tượng trưng cho tác vụ được triển khai ở lớp ứng dụng, không phải hàm có sẵn. Nguyên tắc là **xác thực sớm dữ kiện bắt buộc**, đồng thời có thể trì hoãn công việc tốn chi phí không phải thực hiện ngay. Với đầu vào cần an toàn kiểu dữ liệu trong thực tế, vẫn phải kiểm tra đầy đủ các trường theo hợp đồng, không dừng ở ví dụ tối giản này.

Nếu toàn bộ xác thực nằm trong thunk rồi chẳng ai gọi thunk, dữ liệu không hợp lệ có thể không được phát hiện tại thời điểm API tuyên bố đã chấp nhận yêu cầu.

### 3.3. Cần ảnh chụp dữ liệu tại thời điểm cụ thể

Nếu dữ liệu đầu vào có thể thay đổi, eager có thể ghi nhận trạng thái *ngay lúc tạo yêu cầu*:

~~~ts
let currentRate = 0.1;

const lazyRate = () => currentRate;
const snapshotRate = currentRate;

currentRate = 0.2;

console.log(lazyRate());    // 0.2
console.log(snapshotRate);  // 0.1
~~~

Nếu hợp đồng yêu cầu “dùng tỷ lệ tại lúc tạo đơn”, hãy chụp lại giá trị cần thiết (và phiên bản chính sách nếu có). Nếu hợp đồng yêu cầu “dùng tỷ lệ mới nhất tại lúc thanh toán”, đọc muộn có thể đúng hơn. **Thời điểm lấy dữ liệu là một phần của quy tắc nghiệp vụ**, không phải chỉ là thủ thuật tăng tốc.

Với đối tượng mutable, chỉ lưu tham chiếu vào một biến không tạo snapshot bất biến; phải chọn cách sao chép, cấu trúc bất biến hoặc quy tắc phiên bản phù hợp.

### 3.4. Chuẩn bị trước để đáp ứng một mốc độ trễ

Trong các hệ thống yêu cầu tương tác nhanh, một phép tính có thể cần chạy trước lúc người dùng bấm nút (nếu có đủ tài nguyên và xác suất sử dụng cao). Việc tính sớm có chủ đích có thể là **precomputation**, đôi khi thực hiện trên nền để tránh chặn giao diện.

Tuy nhiên, cần phân biệt **tính trước** với **thực hiện ngay trên luồng chính**: tính sớm một tác vụ CPU nặng trực tiếp ở luồng giao diện có thể làm chậm việc hiển thị ban đầu. Lựa chọn lịch thực thi và luồng xử lý là quyết định khác với eager/lazy.

## 4. Khi nào nên đánh giá lười?

### 4.1. Chỉ một nhánh điều kiện cần kết quả đắt đỏ

Trong giao diện hoặc quy tắc nghiệp vụ, dữ liệu chi tiết thường chỉ cần nếu điều kiện đúng. Nếu có thể đặt phép tính ngay trong nhánh, JavaScript đã có cơ chế short-circuit:

~~~ts
function buildDetails(records: readonly number[]): number[] {
  return records.map(x => x * x);
}

function buildView(
  records: readonly number[],
  showDetails: boolean,
): number[] | undefined {
  return showDetails ? buildDetails(records) : undefined;
}
~~~

Ở đây không cần tự tạo thunk: toán tử điều kiện chỉ đánh giá nhánh được chọn. Thunk phù hợp khi **phép tính phải được truyền vào API khác** và API đó quyết định có cần tính hay không.

~~~ts
type Thunk<T> = () => T;

function renderPanel(
  expanded: boolean,
  makeContent: Thunk<string>,
): string {
  return expanded ? makeContent() : "Panel đang đóng";
}

function describeRecords(records: readonly number[]): string {
  return records.map(String).join(", ");
}

const summary = renderPanel(
  false,
  () => describeRecords([2, 4, 6]),
);
// describeRecords chưa được gọi.
~~~

### 4.2. Tìm kết quả đầu tiên mà không cần tính mọi phần tử

Xét một danh sách giá trị; ta cần **điểm số đầu tiên lớn hơn 60**. Tất cả điểm số đều được tính theo công thức bình phương, nhưng không nhất thiết phải tính toàn bộ danh sách.

~~~ts
const inputs = [2, 9, 4, 12];
const score = (value: number): number => value * value;

// Eager: map tính cả 4 điểm trước khi find chạy.
const allScores = inputs.map(score); // [4, 81, 16, 144]
const eagerFirst = allScores.find(s => s > 60); // 81

// Duyệt theo nhu cầu và trả kết quả ngay khi thỏa điều kiện.
function firstScoreAbove(
  values: readonly number[],
  threshold: number,
): number | undefined {
  for (const value of values) {
    const computed = score(value);
    if (computed > threshold) return computed;
  }
  return undefined;
}

const lazyFirst = firstScoreAbove(inputs, 60); // 81
// Chỉ tính score(2) và score(9).
~~~

Trường hợp này, chỉ cần vòng lặp và trả về sớm. Trong JavaScript, **Array.prototype.find** hoặc **some** cũng có khả năng dừng khi điều kiện đạt, nhưng phải viết điều kiện sao cho không tính toàn bộ dữ liệu trước:

~~~ts
const firstOriginal = inputs.find(value => score(value) > 60);
// 9, tương ứng điểm số 81; dừng sau phần tử thứ hai.
~~~

Điều quan trọng là chọn đúng hình dạng API. Việc biến **toàn bộ** dữ liệu bằng map trước khi find loại bỏ lợi ích dừng sớm.

### 4.3. Dữ liệu lớn, tạo từng phần hoặc có khả năng vô hạn

Generator có thể biểu diễn quá trình sản xuất các phần tử mà không cần vật hóa toàn bộ kết quả:

~~~ts
function* numbersFrom(start: number): Generator<number> {
  for (let value = start; ; value++) {
    yield value;
  }
}

function* squareIfEven(source: Iterable<number>): Generator<number> {
  for (const value of source) {
    if (value % 2 === 0) yield value * value;
  }
}

function take<T>(count: number, source: Iterable<T>): T[] {
  if (!Number.isSafeInteger(count) || count < 0) {
    throw new RangeError("count phải là số nguyên không âm");
  }
  const result: T[] = [];
  if (count === 0) return result;

  for (const value of source) {
    result.push(value);
    if (result.length === count) break;
  }
  return result;
}

const firstThree = take(
  3,
  squareIfEven(numbersFrom(1)),
);

console.log(firstThree); // [4, 16, 36]
~~~

Người tiêu thụ dừng sau ba số chẵn, vì vậy chỉ cần lấy các số nguồn từ 1 đến 6. Việc gọi numbersFrom(1) chỉ tạo generator object; thân generator bắt đầu chạy khi có thao tác lấy phần tử.

Hàm take kiểm tra count là số nguyên không âm để tránh trường hợp giá trị thập phân không bao giờ trùng với độ dài mảng; điều đó đặc biệt nguy hiểm nếu nguồn có khả năng vô hạn.

Nếu nguồn là vô hạn mà người tiêu thụ cứ yêu cầu hết, chương trình sẽ không kết thúc. **Lazy không có nghĩa tự dừng**. Phải có điều kiện dừng, giới hạn số lượng, thời gian hoặc cơ chế hủy thích hợp.

### 4.4. Chỉ xử lý phần dữ liệu mà người tiêu dùng thực sự yêu cầu

Với một pipeline, đánh giá lười cho phép **kết hợp từng bước mà không tạo mảng trung gian**:

~~~text
Nguồn dữ liệu
   |
   v
Lọc từng phần tử -> Biến đổi từng phần tử -> Lấy tối đa K phần tử
   |                     |                           |
Chỉ đọc khi cần       Chỉ tính khi cần           Dừng khi đủ K
~~~

Nếu nguồn có N phần tử, còn kết quả cần đầu tiên xuất hiện sau khi đã duyệt K phần tử, một pipeline lười có thể tránh xử lý N − K phần tử cuối. Tuy nhiên, khi dùng filter, muốn trả **K kết quả** có thể phải xem xét **nhiều hơn K phần tử nguồn**; không nên đồng nhất hai số lượng này.

## 5. Khi nào nên thêm ghi nhớ kết quả (memoization)?

**Lazy không cache:** tránh tính cho những người không cần, nhưng người gọi hai lần sẽ tính hai lần.

**Lazy có cache:** tránh tính cho những người không cần, và những người cần nhiều lần có thể dùng lại một kết quả. Đổi lại, cache tiêu tốn bộ nhớ, làm phức tạp quy tắc lỗi và có thể giữ dữ liệu hết hạn.

### 5.1. Ví dụ thunk có ghi nhớ giá trị thành công

~~~ts
type Thunk<T> = () => T;

function memoThunk<T>(compute: Thunk<T>): Thunk<T> {
  let ready = false;
  let cached!: T;

  return () => {
    if (!ready) {
      const value = compute();
      cached = value;
      ready = true;
    }
    return cached;
  };
}

let workCount = 0;
const once = memoThunk(() => {
  workCount += 1;
  return 0;
});

once(); // 0
once(); // 0
console.log(workCount); // 1
~~~

Sử dụng cờ **ready** thay vì kiểm tra truthy: các giá trị 0, false, chuỗi rỗng và undefined đều có thể là kết quả hợp lệ cần cache. Ví dụ chỉ lưu **giá trị của phép tính thành công**; nếu compute ném lỗi thì lần sau thử lại. Đây là một lựa chọn ngữ nghĩa, không phải quy tắc chung.

### 5.2. Ghi nhớ kết quả có thể dẫn đến dữ liệu cũ

~~~ts
let exchangeRate = 25_000;

const readOnce = memoThunk(() => exchangeRate);
console.log(readOnce()); // 25000

exchangeRate = 26_000;
console.log(readOnce()); // Vẫn 25000
~~~

Cache có thể đúng nếu hợp đồng là “chụp tỷ giá ở lần sử dụng đầu tiên”; nó sai nếu hợp đồng là “luôn dùng tỷ giá mới nhất”. Trước khi memoize, cần làm rõ:

- Giá trị có đủ **ổn định** để tái sử dụng không?
- Cache thuộc phạm vi nào: một lời gọi, một request, một phiên hay toàn bộ tiến trình?
- Khi nào cache hết hạn, được làm mới hoặc vô hiệu hóa?
- Có được dùng chung đối tượng trả về hay người gọi có thể thay đổi nó?
- Khi có lỗi, có cache lỗi không, có cho phép thử lại không?

### 5.3. Chi phí giữ kết quả cũng quan trọng

Giữ một số nhỏ trong bộ nhớ thường rẻ; giữ một đồ thị đối tượng lớn trong closure hoặc một chuỗi lazy đã ghi nhớ có thể khiến bộ gom rác không thể giải phóng dữ liệu khi còn tham chiếu tới cache. Vì thế **giảm CPU không luôn đồng nghĩa với giảm tổng chi phí hệ thống**.

Đối với biểu thức thuần túy có đầu vào bất biến, cache dễ suy luận hơn: cùng đầu vào cho cùng kết quả, và kết quả không bị ảnh hưởng bởi thay đổi ngoại cảnh. Tuy nhiên, vẫn cần chú ý kích thước cache, ranh giới sở hữu và vòng đời bộ nhớ.

## 6. Không nhầm lazy với bất đồng bộ, streaming và prefetch

### Lazy và async độc lập

~~~ts
// Promise được tạo và bắt đầu công việc khi gọi fetch.
const started = fetch("/api/report");

// Chỉ khi gọi hàm bên dưới mới bắt đầu fetch.
const requestLater = () => fetch("/api/report");
~~~

Hàm **requestLater** là thunk trả về Promise, nên trì hoãn thời điểm bắt đầu I/O. Một Promise đã được tạo không tự trở thành lazy chỉ vì kết quả được nhận về sau qua await.

Ví dụ gọi requestLater() nhiều lần có thể gửi nhiều yêu cầu. Nếu cần chia sẻ một yêu cầu đang chạy, phải có cơ chế cache Promise hoặc quản lý request. Chính sách retry, cache lỗi, hủy yêu cầu và thời hạn dữ liệu phải được xác định riêng.

### Streaming không bảo đảm không tích lũy bộ nhớ

Đọc theo luồng cho phép dùng dữ liệu từng phần, nhưng nếu mã tiêu thụ vẫn đẩy mọi phần tử vào một mảng, bộ nhớ vẫn tăng theo số phần tử được giữ. Tương tự, chuyển một mảng đã tải sẵn thành generator **không trả lại bộ nhớ của mảng nguồn**. Lợi ích bộ nhớ đến từ việc **không cần tạo hoặc giữ toàn bộ dữ liệu**.

Với pipeline I/O bất đồng bộ, còn có nhu cầu **backpressure**: người sản xuất không nên tạo dữ liệu nhanh hơn khả năng xử lý của người tiêu dùng nếu điều đó làm hàng đợi tăng vô hạn. Async iterator hoặc stream hỗ trợ tiêu thụ theo yêu cầu, nhưng việc triển khai đúng còn tùy nguồn và API cụ thể.

### Prefetch và đánh giá sớm có chủ đích

**Prefetch** là chủ động nạp hoặc tính trước những dữ liệu có khả năng sẽ được dùng, chẳng hạn khi người dùng sắp mở một tab. Cách này có thể giảm độ trễ tương tác nhưng cũng tiêu thụ mạng, CPU và bộ nhớ cho những dữ liệu có thể không bao giờ dùng.

Một hệ thống có thể kết hợp: dùng eager cho dữ liệu bắt buộc, prefetch cho dữ liệu có xác suất sử dụng cao, lazy cho dữ liệu tùy chọn, và memoization có vòng đời rõ ràng cho kết quả đắt và ổn định.

## 7. Tính đúng đắn: thay đổi thời điểm đánh giá có thể đổi hành vi

Trong các ví dụ thuần túy, ta thường coi tính sớm và tính muộn là hai cách đạt cùng giá trị. Nhưng điều này chỉ dễ đảm bảo nếu phép tính có **đầu vào ổn định** và không có tác dụng phụ có thể quan sát được. Trong thực tế, thời điểm cũng có thể là một phần của hợp đồng chương trình.

### 7.1. Thứ tự tác dụng phụ

~~~ts
const events: string[] = [];

const writeEvent = () => {
  events.push("Đã ghi");
  return events.length;
};

const eagerValue = writeEvent(); // events đã thay đổi ngay.
const lazyValue = () => writeEvent(); // Chưa thay đổi events.

lazyValue(); // Bây giờ events mới thay đổi lần nữa.
~~~

Hoãn biểu thức có tác dụng phụ là **hoãn tác dụng phụ**. Nếu không ai gọi thunk, tác dụng phụ không xảy ra; nếu gọi nhiều lần, nó có thể xảy ra nhiều lần. Vì vậy, không nên tự động đổi một bước bắt buộc như ghi giao dịch thành lazy chỉ nhằm tiết kiệm CPU.

**Trì hoãn không làm hàm có tác dụng phụ trở thành hàm thuần túy**. Những hoạt động như lưu dữ liệu, gửi email, đọc mạng và ghi log phải được điều phối với hợp đồng rõ ràng.

### 7.2. Thời điểm ngoại lệ và trường hợp không kết thúc

~~~ts
function parseAmount(raw: string): number {
  const amount = Number(raw);
  if (!Number.isFinite(amount)) {
    throw new Error("Số tiền không hợp lệ");
  }
  return amount;
}

// Eager: ném lỗi ngay khi parseAmount được gọi.
// const amount = parseAmount("invalid");

// Lazy: chỉ ném lỗi nếu và khi thunk được gọi.
const later = () => parseAmount("invalid");
~~~

Nếu một phép tính có thể ném ngoại lệ hoặc không kết thúc, trì hoãn có thể **tránh hoàn toàn** lỗi đó khi kết quả không dùng, hoặc làm lỗi xuất hiện xa chỗ tạo biểu thức. Do đó, muốn chuyển đổi eager/lazy một cách an toàn cần xét cả hành vi lỗi và yêu cầu xác thực.

### 7.3. Phụ thuộc ẩn và giá trị mutable

~~~ts
const settings = { multiplier: 2 };

const deferred = () => 10 * settings.multiplier;
const fixedValue = 10 * settings.multiplier;

settings.multiplier = 3;

console.log(deferred());   // 30
console.log(fixedValue);   // 20
~~~

Closure trong deferred giữ tham chiếu tới settings. Lập trình hàm thường khuyến khích **dữ liệu bất biến** và **đầu vào tường minh** để phép tính trì hoãn dễ suy luận hơn. Nếu cần snapshot, phải tạo dữ liệu ổn định tại thời điểm thích hợp; chỉ sử dụng const với một đối tượng mutable là chưa đủ.

### 7.4. Tính sớm không thay thế quản lý giao dịch

Đối với tồn kho, hạn mức hay giao dịch tài chính, chụp dữ liệu sớm không bảo đảm dữ liệu vẫn hợp lệ ở thời điểm ghi. Việc cập nhật đồng thời vẫn có thể cần giao dịch, thao tác nguyên tử hoặc kiểm tra phiên bản. Chọn eager/lazy giúp xác định **khi nào đọc và tính**, còn bảo đảm tính nhất quán của cập nhật là vấn đề riêng.

## 8. Bài toán tổng hợp: báo cáo với phần thông tin tùy chọn

Giả sử một dashboard luôn hiển thị tổng doanh thu và số giao dịch, nhưng chỉ đôi khi hiển thị danh sách các khoản lớn. Phần tóm tắt là dữ liệu bắt buộc; danh sách chi tiết có thể được tính muộn.

~~~ts
type Transaction = Readonly<{
  id: string;
  amount: number;
}>;

type Summary = Readonly<{
  count: number;
  total: number;
}>;

function summarize(rows: readonly Transaction[]): Summary {
  return rows.reduce<Summary>(
    (acc, row) => ({
      count: acc.count + 1,
      total: acc.total + row.amount,
    }),
    { count: 0, total: 0 },
  );
}

function highValueDetails(
  rows: readonly Transaction[],
  minAmount: number,
): string[] {
  return rows
    .filter(row => row.amount >= minAmount)
    .map(row => row.id + ": " + row.amount);
}

type DashboardData = Readonly<{
  summary: Summary;
  details: () => readonly string[];
}>;

function buildDashboard(
  rows: readonly Transaction[],
): DashboardData {
  return {
    summary: summarize(rows), // Eager: luôn được hiển thị.
    details: memoThunk(() => highValueDetails(rows, 1000)),
    // Lazy + cache: chỉ tạo một lần khi mở phần chi tiết.
  };
}

const rows: readonly Transaction[] = [
  { id: "A", amount: 700 },
  { id: "B", amount: 1800 },
  { id: "C", amount: 1300 },
];

const dashboard = buildDashboard(rows);
console.log(dashboard.summary); // { count: 3, total: 3800 }
console.log(dashboard.details()); // ["B: 1800", "C: 1300"]
~~~

Thiết kế này có ưu điểm là **tóm tắt có ngay**, còn chi tiết chỉ được tạo khi cần. Tuy nhiên, nó đúng theo ý định **chỉ nếu** rows ổn định trong vòng đời dashboard. Nếu rows bị sửa sau khi buildDashboard, summary có thể phản ánh dữ liệu cũ còn details lần đầu lại phản ánh dữ liệu mới. Hợp đồng của hàm cần quy định đầu vào bất biến hoặc dùng snapshot; đôi khi tốt hơn là tính cả hai từ một ảnh chụp dữ liệu tại cùng phiên bản.

Nếu phần chi tiết quá lớn, memoize nguyên mảng có thể không phù hợp. Có thể thay bằng hàm truy vấn theo trang, iterator hoặc nguồn dữ liệu lazy. Nếu phần chi tiết rất nhỏ hoặc luôn được mở, tính eager có thể đơn giản và hiệu quả hơn.

## 9. Cây quyết định thực hành

~~~mermaid
flowchart TD
    A["Có cần kết quả ở mọi lượt không?"] -->|Có| B["Tính sớm và đo độ trễ"]
    A -->|Không| C["Có thể bỏ qua công việc nếu chưa cần?"]
    C -->|Có| D["Trì hoãn phép tính"]
    C -->|Không| B
    D --> E["Cần nhiều phần tử hay một kết quả?"]
    E -->|Một kết quả| F["Thunk hoặc nhánh điều kiện"]
    E -->|Nhiều phần tử| G["Iterator/generator/stream"]
    F --> H["Có dùng lại nhiều lần và dữ liệu ổn định?"]
    H -->|Có| I["Cân nhắc memoization"]
    H -->|Không| J["Tính theo mỗi lần dùng"]
    G --> K["Đặt giới hạn, dừng sớm, quản lý tài nguyên"]
~~~

Bảng lựa chọn nhanh:

| Tình huống | Lựa chọn thường phù hợp | Điều cần kiểm tra |
| --- | --- | --- |
| Giá trị nhỏ, dùng mọi lần | Eager | Dễ hiểu, không tạo closure thừa |
| Phép tính đắt, ít khi cần | Thunk hoặc nhánh điều kiện | Độ trễ khi lần đầu sử dụng |
| Kết quả đắt, được dùng lại và ổn định | Memoized thunk | Vòng đời cache, dữ liệu hết hạn |
| Chỉ cần vài phần tử đầu tiên | Iterator/generator + dừng sớm | Không tính toàn bộ trước, không quên giới hạn |
| Dữ liệu luôn cần nhưng muốn giảm thời gian chờ | Precompute/prefetch có kiểm soát | Tài nguyên và mức ưu tiên công việc |
| Tác dụng phụ bắt buộc xảy ra | Thực thi tại ranh giới quy định | Không trì hoãn làm mất hành vi bắt buộc |
| I/O tốn kém chỉ ở nhánh tùy chọn | Thunk trả Promise hoặc cơ chế lazy I/O | Retry, hủy, cache, đóng tài nguyên |
| Kết quả phải theo snapshot phiên bản | Tính từ snapshot bất biến, có thể eager hoặc lazy | Phiên bản dữ liệu và thời điểm chụp |

**Không nhất thiết chọn chỉ một chiến lược cho cả hệ thống.** Trong cùng một chức năng, có thể vừa tính eager những chỉ số bắt buộc, vừa trì hoãn những phần chi tiết ít dùng, vừa stream dữ liệu lớn và cache kết quả có vòng đời ngắn.

## 10. Kiểm chứng lựa chọn bằng đo đạc

Các phép tính chi phí ở mục 2 giúp hình thành giả thuyết. Để quyết định triển khai, cần đo trên **mẫu dữ liệu và hành vi sử dụng đại diện**:

1. **Tỷ lệ thật sự cần kết quả:** 5%, 50% hay 100% lượt sử dụng?
2. **Chi phí tổng:** số lần gọi hàm đắt, thời gian CPU, I/O và cấp phát bộ nhớ.
3. **Độ trễ cảm nhận:** thời gian khởi tạo và thời gian người dùng phải chờ khi force.
4. **Tài nguyên được giữ:** kích thước cache, closure giữ tham chiếu, con trỏ hoặc kết nối.
5. **Đặc tính đường đi xấu nhất:** người dùng cần toàn bộ dữ liệu, dữ liệu không có phần tử thỏa điều kiện hoặc API lỗi.
6. **Tính đúng đắn:** kết quả phản ánh cùng phiên bản dữ liệu không, lỗi xảy ra ở ranh giới mong đợi không, tác dụng phụ có chạy đúng số lần không?

Một đoạn đo đơn giản trong môi trường hỗ trợ performance.now():

~~~ts
function measure<T>(
  label: string,
  operation: () => T,
): T {
  const startedAt = performance.now();
  const value = operation();
  const elapsedMs = performance.now() - startedAt;
  console.log(label, elapsedMs);
  return value;
}

const answer = measure("Tính báo cáo", () =>
  summarize(rows),
);
~~~

Với phép tính **đồng bộ**, đoạn đo trên phản ánh thời gian của lời gọi. Nó **không đo đúng thời gian hoàn tất tác vụ bất đồng bộ** nếu operation chỉ trả Promise; trường hợp đó phải đợi Promise hoàn thành mới đo thời gian toàn phần. Các phép đo rất nhỏ dễ bị nhiễu do JIT, GC, làm nóng bộ nhớ đệm và hoạt động hệ thống; hãy chạy nhiều lần với tải thực tế và dùng số liệu quan sát phù hợp thay vì kết luận từ một lần gọi.

Trong môi trường sản xuất, kết hợp đo hiệu năng với số liệu sử dụng sẽ cho câu trả lời tốt hơn một quy tắc như “mặc định lazy” hoặc “mặc định eager”.

## 11. Lỗi thiết kế thường gặp

**Lazy mọi thứ.** Việc bọc cả phép tính rẻ, luôn cần trong thunk làm mã dài hơn, thêm điểm force và chi phí điều phối. Cần lý do rõ ràng để trì hoãn.

**Tính trước tất cả để tiện truy cập.** Nếu dữ liệu có hàng triệu phần tử nhưng người dùng chỉ xem vài phần tử, việc tạo toàn bộ mảng có thể gây tốn CPU, RAM và kéo dài thời gian khởi động.

**Dùng lazy nhưng force ngay lập tức.** Tạo thunk rồi gọi ngay tại cùng nơi thường không tránh được công việc; chỉ thêm lớp bọc nếu nó không phục vụ mục tiêu tổ chức API.

**Gọi lại thunk đắt nhiều lần.** Trì hoãn không đồng nghĩa với cache. Khi một kết quả ổn định được dùng nhiều lần, cần xem xét ghi nhớ kết quả hoặc tính eager một lần.

**Cache dữ liệu biến động không có quy tắc.** Điều này có thể gây hiển thị dữ liệu cũ. Phải xác định vòng đời và điều kiện vô hiệu hóa.

**Đảo thứ tự lỗi hoặc hiệu ứng mà không kiểm tra hợp đồng.** Lazy có thể làm phép ghi không chạy, lỗi xuất hiện muộn hoặc giá trị phụ thuộc vào trạng thái mới. Cần thiết kế thời điểm force rõ ràng.

**Giữ chuỗi lazy vô hạn trong bộ nhớ.** Lazy stream có memoization có thể giữ các phần tử trước đó qua tham chiếu gốc. Chỉ tính theo nhu cầu không tự bảo đảm mức nhớ hằng số.

**Bỏ quên đóng tài nguyên.** Khi generator hoặc stream đọc nguồn bên ngoài và người tiêu dùng dừng sớm, cần một cơ chế đóng, hủy hoặc giải phóng thích hợp theo hợp đồng API. Đối với generator do chính mình triển khai, try/finally là một công cụ hữu ích; cần xác định hành vi đóng của nguồn đang dùng.

## 12. Bài tập thực hành

### Bài 1: Chọn chiến lược theo xác suất sử dụng

Một hàm tạo biểu đồ có chi phí 120 ms CPU và chỉ 20% lượt xem cần biểu đồ. Bỏ qua overhead, hãy tính chi phí CPU trung bình cho eager và lazy không cache, giả sử khi cần thì chỉ gọi đúng một lần. Nếu yêu cầu người xem biểu đồ phải thấy kết quả ngay, lợi ích tổng CPU có đủ để quyết định không?

### Bài 2: Dự đoán thời điểm chạy

~~~ts
let count = 0;
const compute = () => {
  count += 1;
  return count * 10;
};

const eager = compute();
const lazy = () => compute();
const cached = memoThunk(() => compute());

const first = lazy();
const second = cached();
const third = cached();
~~~

Giá trị cuối của count, eager, first, second và third là bao nhiêu? Nếu cached không bao giờ được gọi thì count thay đổi thế nào?

### Bài 3: Tính dữ liệu sớm và dừng sớm

Với mảng [2, 9, 4, 12] và phép bình phương, hãy so sánh số lần gọi score khi:

- Tạo tất cả điểm số bằng map rồi find điểm đầu tiên lớn hơn 60.
- Dùng vòng lặp và trả về ngay khi tìm thấy điểm lớn hơn 60.

Hai cách có cho cùng kết quả không? Vì sao chi phí khác nhau?

### Bài 4: Yêu cầu snapshot

Một dashboard luôn tính tổng tiền ngay nhưng trì hoãn chi tiết đến lúc người dùng mở panel. Dữ liệu đầu vào lại là mảng mutable mà một tác vụ khác có thể cập nhật. Hãy mô tả một trường hợp summary và details mâu thuẫn, rồi đề xuất cách dùng ảnh chụp dữ liệu hoặc phiên bản hóa.

### Bài 5: Dữ liệu lớn và bộ nhớ

Một chức năng tìm bản ghi đầu tiên phù hợp trong tệp rất lớn. Người dùng không cần xem toàn bộ bản ghi. Bạn sẽ đọc toàn bộ tệp vào mảng, dùng iterator đọc từng phần, hay cache toàn bộ nội dung? Giải thích theo độ trễ, CPU, bộ nhớ, điều kiện dừng và việc đóng tài nguyên khi tìm thấy sớm.

### Gợi ý đối chiếu

- **Bài 1:** Eager khoảng 120 ms CPU/lượt, lazy khoảng 0,2 × 120 = 24 ms CPU/lượt; tiết kiệm khoảng 96 ms CPU/lượt trung bình. Tuy nhiên, người thuộc 20% cần biểu đồ sẽ chịu thời gian tính tại lúc dùng; nếu độ trễ đó không chấp nhận được, cân nhắc tính trước có điều kiện hoặc prefetch.
- **Bài 2:** eager = 10, first = 20, second = 30, third = 30, count = 3. Nếu không gọi cached, sau eager và lazy, count = 2; việc tạo cached không thực thi compute.
- **Bài 3:** map tính 4 điểm trước khi find; vòng lặp chỉ tính 2 điểm rồi dừng. Cả hai trả điểm 81.
- **Bài 4:** Summary tính trên mảng cũ, còn details bị force sau khi mảng đã bị thay đổi. Một snapshot dữ liệu bất biến dùng chung cho cả hai bảo đảm tính toán nhất quán hơn.
- **Bài 5:** Iterator/stream giúp duyệt tới khi tìm thấy rồi dừng, không phải giữ toàn bộ bản ghi. Cần kiểm tra cách xử lý lỗi, giới hạn và đóng nguồn đọc theo API thực tế.

## Ghi nhớ

- Chọn eager hay lazy dựa vào **xác suất sử dụng**, **chi phí tính**, **độ trễ mong muốn**, **bộ nhớ** và **yêu cầu về hành vi**, thay vì theo một nguyên tắc tuyệt đối.
- **Eager** phù hợp với giá trị rẻ, bắt buộc, hoặc cần xác thực/snapshot ở thời điểm xác định. **Lazy** hữu ích cho công việc đắt, tùy chọn, có thể dừng sớm hoặc cần tạo từng phần.
- **Memoization** là một quyết định bổ sung: tiết kiệm tính lặp lại nhưng phải trả chi phí bộ nhớ và quản lý dữ liệu cũ, lỗi hoặc retry.
- Việc đánh giá muộn có thể làm **thay đổi thời điểm tác dụng phụ, ngoại lệ và dữ kiện được đọc**. Pure function và dữ liệu bất biến giúp việc suy luận đơn giản hơn.
- Chọn đúng API dừng sớm và đo **cả chi phí tổng lẫn độ trễ tại thời điểm sử dụng**. Với I/O và luồng dữ liệu, còn phải quản lý nguồn và việc đóng tài nguyên.

Một thiết kế tốt không tìm cách “làm lười” mọi phép tính. Nó diễn đạt rõ **kết quả nào cần ngay, kết quả nào có thể đợi, kết quả nào được phép dùng lại và ai chịu trách nhiệm kích hoạt phép tính**.
