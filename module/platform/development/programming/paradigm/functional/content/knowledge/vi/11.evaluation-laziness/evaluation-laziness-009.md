# Giữ tham chiếu trong chuỗi lười và nguy cơ tăng bộ nhớ

**Đánh giá lười** (*lazy evaluation*) chỉ thực hiện phép tính khi một giá trị được yêu cầu. Cách này thường giúp giảm tính toán thừa và tránh tạo nhiều tập kết quả trung gian. Tuy nhiên, một chuỗi lười vẫn có thể **giữ tham chiếu đến nguồn dữ liệu lớn, những giá trị trung gian, cache hoặc tài nguyên I/O** lâu hơn dự kiến. Khi các đối tượng vẫn còn đường tham chiếu mạnh từ phần chương trình đang sống, bộ gom rác không thể thu hồi chúng chỉ vì ta “không dùng nữa”.

Bài học thuộc chương **Đánh giá và tính lười**, module **FUNCTIONAL_PROGRAMMING**. Ta tìm hiểu mối quan hệ giữa lazy evaluation, tính bất biến, closure, generator, memoization và cách đặt ranh giới tác dụng phụ. Mục tiêu là suy luận được vì sao một pipeline xử lý đúng chức năng nhưng bộ nhớ tăng, và biết thiết kế chuỗi dữ liệu với vòng đời rõ ràng.

> **Nguyên tắc:** “Chỉ tính khi cần” khác với “chỉ giữ trong RAM những gì đang cần”. Muốn đánh giá bộ nhớ phải theo dõi **đồ thị tham chiếu** và **vòng đời người tiêu thụ**, không chỉ kiểm tra có sử dụng `yield` hay không.

## 1. Phân biệt tính toán lười, cấp phát và giữ sống

Xét một tập lớn các bản ghi log. Ta muốn lọc bản ghi lỗi rồi lấy mã của chúng. Có ba câu hỏi riêng:

1. **Khi nào tính?** Phép lọc và biến đổi chạy ngay hay chỉ chạy khi có yêu cầu lấy phần tử tiếp theo?
2. **Khi nào cấp phát?** Chương trình có tạo mảng chứa mọi kết quả, hay chỉ tạo kết quả từng lượt?
3. **Cái gì còn sống?** Mảng gốc, closure, bộ đệm và các đối tượng kết quả còn được giữ bởi những tham chiếu nào?

~~~text
Một biến / đối tượng còn được sử dụng (GC root)
                         |
                         v
                   lazyIterator
                         |
                         v
             Trạng thái generator
                         |
                         v
              Mảng dữ liệu nguồn
                         |
                         v
                Các bản ghi lớn

Gọi next() một lần không loại bỏ các tham chiếu còn cần
cho lần next() tiếp theo.
~~~

Trong hệ thống quản lý bộ nhớ bằng garbage collector, một đối tượng có thể được thu hồi khi không còn truy cập được qua các đường tham chiếu mạnh cần thiết từ gốc. **Thời điểm thu hồi thực tế phụ thuộc runtime**, nên một lệnh kết thúc hoặc một phép gán `null` không bảo đảm heap giảm ngay.

## 2. Ví dụ TypeScript: generator còn treo giữ nguồn lớn

Các ví dụ dùng TypeScript và generator của JavaScript. Dữ liệu được tạo giả lập trong bộ nhớ để dễ quan sát luồng tham chiếu.

~~~ts
type EventRow = Readonly<{
  id: string;
  level: "info" | "error";
  payload: string;
}>;

function makeRows(size: number): EventRow[] {
  return Array.from({ length: size }, (_, index): EventRow => ({
    id: String(index),
    level: index % 10 === 0 ? "error" : "info",
    payload: "payload-" + index
  }));
}

function* errorIds(
  rows: readonly EventRow[]
): Generator<string, void, unknown> {
  for (const row of rows) {
    if (row.level === "error") {
      yield row.id;
    }
  }
}

let rows: EventRow[] | null = makeRows(100_000);
const ids = errorIds(rows);

console.log(ids.next()); // { value: "0", done: false }
rows = null;             // Chỉ bỏ tham chiếu ở biến của bên gọi.
~~~

Mặc dù `rows` được gán `null`, generator `ids` vẫn cần danh sách đã truyền vào để có thể tiếp tục duyệt từ vị trí đang tạm dừng. Nếu ứng dụng lưu `ids` trong trạng thái UI, cache hoặc danh sách tác vụ, nguồn lớn có thể vẫn còn sống.

~~~ts
ids.return(undefined); // Yêu cầu generator kết thúc sớm.
console.log(ids.next()); // { value: undefined, done: true }
~~~

Gọi `return()` trên generator đã bắt đầu giúp kết thúc việc duyệt. Tuy vậy, **đóng generator không đồng nghĩa với thu hồi bộ nhớ ngay**, và nguồn vẫn tồn tại nếu nơi khác còn giữ tham chiếu. Không nên dựa vào một phép đo heap tức thời để kết luận dữ liệu đã hoặc chưa được GC.

## 3. Chuỗi lười không tự giải phóng dữ liệu nguồn

Một pipeline gồm nhiều phép biến đổi lười có thể không tạo mảng kết quả trung gian, nhưng mỗi bước cần giữ iterator phía trước để tiếp tục.

~~~ts
function* lazyFilter<T>(
  source: Iterable<T>,
  predicate: (value: T) => boolean
): Generator<T, void, unknown> {
  for (const value of source) {
    if (predicate(value)) yield value;
  }
}

function* lazyMap<T, U>(
  source: Iterable<T>,
  transform: (value: T) => U
): Generator<U, void, unknown> {
  for (const value of source) {
    yield transform(value);
  }
}

const sourceRows = makeRows(100_000);

const pipeline = lazyMap(
  lazyFilter(sourceRows, row => row.level === "error"),
  row => row.id
);

console.log(pipeline.next().value); // "0"
~~~

Ta có một chuỗi phụ thuộc:

~~~text
pipeline -> lazyMap -> lazyFilter -> sourceRows -> EventRow[]
~~~

Pipeline chỉ tạo mã khi được gọi `next()`, nhưng iterator cuối vẫn cần tham chiếu đến nguồn để lấy mã tiếp theo. Trong trường hợp này, nguồn vốn là mảng đã được tải toàn bộ. **Chuyển sang generator tránh tạo mảng lọc trung gian, chứ không làm mảng nguồn tự biến mất.**

Cũng cần nhớ: `Array.prototype.filter` và `Array.prototype.map` trong JavaScript là **eager**; chúng tạo mảng ngay khi gọi. `lazyFilter`/`lazyMap` trong ví dụ là những hàm generator tự viết, không phải hành vi mặc định của phương thức mảng.

### Một pipeline giữ cả closure và biến của predicate

Giả sử phép lọc cần tập mã bị chặn:

~~~ts
function* excludeBanned(
  source: Iterable<EventRow>,
  bannedIds: ReadonlySet<string>
): Generator<EventRow, void, unknown> {
  for (const row of source) {
    if (!bannedIds.has(row.id)) yield row;
  }
}
~~~

Khi iterator đang tạm dừng, nó có thể cần cả `source` và `bannedIds`. Nếu `bannedIds` là một `Set` rất lớn, khả năng giữ tham chiếu không chỉ giới hạn ở mảng log.

## 4. Phân biệt giữ nguồn, giữ phần tử và giữ kết quả

Ba kiểu giữ bộ nhớ dưới đây khác nhau về nguyên nhân và cách giải quyết.

### 4.1. Generator cần giữ nguồn

~~~ts
const remainingIds = errorIds(makeRows(100_000));
remainingIds.next();

// remainingIds còn sống nên nguồn có thể vẫn được giữ.
~~~

Ở đây, các bản ghi đã nằm trong mảng trước khi được xử lý. Generator chỉ trì hoãn việc lựa chọn mã.

### 4.2. Mảng kết quả giữ các đối tượng được chọn

~~~ts
const all = makeRows(100_000);
const selected = all.filter(row => row.level === "error");
~~~

`filter` tạo **mảng mới**, nhưng các phần tử được chọn là tham chiếu đến đối tượng `EventRow` gốc. Nếu chỉ còn `selected` được giữ, các đối tượng được chọn vẫn sống; riêng `selected` không mặc nhiên giữ lại mảng `all` hoặc tất cả các đối tượng bị loại.

Nếu chỉ cần mã, có thể chiếu dữ liệu về dạng nhẹ hơn:

~~~ts
const selectedIds = all
  .filter(row => row.level === "error")
  .map(row => row.id);
~~~

Mảng `selectedIds` chứa chuỗi mã chứ không trực tiếp chứa các đối tượng `EventRow`. Nhưng phép `filter` và `map` vẫn eager, có thể tạo bộ đệm trung gian và bản thân biến `all` tiếp tục giữ nguồn.

### 4.3. Người tiêu thụ tự lưu mọi kết quả

~~~ts
const cachedIds: string[] = [];

for (const id of errorIds(makeRows(100_000))) {
  cachedIds.push(id);
}

// cachedIds lưu tất cả mã thỏa điều kiện.
~~~

Nguồn có thể lazy nhưng người tiêu thụ vẫn xây kết quả có kích thước tăng theo số phần tử. `Array.from(iterator)` và toán tử spread `[...iterator]` cũng sẽ **vật chất hóa** toàn bộ đầu ra nếu iterator hữu hạn.

| Nguyên nhân | Đối tượng có thể còn sống | Cách suy luận |
| --- | --- | --- |
| Generator đang chờ `next()` | Nguồn và trạng thái duyệt | Còn cần gì để lấy phần tử tiếp? |
| `filter` trên mảng đối tượng | Các đối tượng đã chọn | Kết quả có giữ tham chiếu phần tử không? |
| `Array.from` trên generator | Mọi giá trị đầu ra | Người nhận có gom hết không? |
| Memoization | Những giá trị từng tính | Cache có chính sách giới hạn không? |
| Đọc theo trang và chỉ đếm | Trang hiện tại, bộ tích lũy nhỏ | Có tầng nào lưu các trang cũ không? |

## 5. Dừng sớm hoặc bỏ dở iterator có thể kéo dài vòng đời nguồn

Generator tạm dừng ở `yield` và phải giữ đủ thông tin để tiếp tục: vị trí duyệt, biến còn cần, iterator đầu vào và những tham chiếu liên quan.

~~~ts
function* matchingIds(
  input: readonly EventRow[]
): Generator<string, void, unknown> {
  for (const row of input) {
    if (row.level === "error") yield row.id;
  }
}

const pending = matchingIds(makeRows(100_000));
const oneId = pending.next().value;

// Nếu lưu pending trong cache lâu dài, dữ liệu nguồn có thể
// được giữ dù không ai gọi next() lần nữa.
~~~

Nguy cơ lớn hơn khi tích lũy nhiều iterator chưa hoàn tất:

~~~ts
const pendingIterators: Array<Generator<string, void, unknown>> = [];

for (let batch = 0; batch < 20; batch++) {
  const iterator = matchingIds(makeRows(50_000));
  iterator.next();
  pendingIterators.push(iterator);
}

// Có thể có 20 nguồn, mỗi nguồn chứa 50.000 bản ghi, còn sống.
~~~

Khi chắc chắn không cần các phần tử còn lại, nên đóng iterator và xóa các tham chiếu do ứng dụng giữ:

~~~ts
for (const iterator of pendingIterators) {
  iterator.return(undefined);
}
pendingIterators.length = 0;
~~~

`for...of` thường tự yêu cầu `return()` khi thoát sớm bằng `break`; với generator đã bắt đầu, điều này cho phép thực hiện khối `finally` trong phạm vi đang hoạt động. Tự gọi `next()` một lần rồi cất iterator không làm nó tự đóng.

### Đóng một lượt duyệt chưa chắc đã giải phóng iterable factory

~~~ts
function makeReusableErrorIds(
  input: readonly EventRow[]
): Iterable<string> {
  return {
    *[Symbol.iterator]() {
      for (const row of input) {
        if (row.level === "error") yield row.id;
      }
    }
  };
}

const reusable = makeReusableErrorIds(makeRows(100_000));

for (const id of reusable) {
  console.log(id);
  break;
}
~~~

Mặc dù vòng lặp đã dừng, đối tượng `reusable` vẫn có thể tạo một lượt duyệt mới nên closure của nó cần giữ `input`. Nếu `reusable` nằm trong một singleton hoặc biến trạng thái lâu sống, nguồn tiếp tục có đường tham chiếu mạnh.

Phân biệt hai khái niệm: **`Iterable`** có thể tạo iterator mới; **generator object** là một iterator thường dùng một lượt, giữ vị trí duyệt và không tự quay lại đầu.

## 6. Memoization và nguy cơ “space leak”

Đánh giá lười không mặc nhiên có nghĩa là ghi nhớ mọi kết quả. Generator thông thường trong JavaScript sinh giá trị từng lượt mà không tự cache toàn bộ tiền tố. Nhưng một lớp memoization có thể thêm khả năng truy cập lại và **giữ những giá trị đã tính**.

~~~ts
function memoizeByIndex<T>(source: Iterable<T>) {
  const iterator = source[Symbol.iterator]();
  const cache: T[] = [];
  let exhausted = false;

  return {
    get(index: number): T | undefined {
      if (!Number.isInteger(index) || index < 0) {
        throw new RangeError("index phải là số nguyên không âm");
      }

      while (!exhausted && cache.length <= index) {
        const next = iterator.next();

        if (next.done) {
          exhausted = true;
        } else {
          cache.push(next.value);
        }
      }

      return cache[index];
    },
    cachedCount(): number {
      return cache.length;
    }
  };
}

const remembered = memoizeByIndex(errorIds(makeRows(100_000)));

console.log(remembered.get(0));       // "0"
console.log(remembered.get(999));     // Mã lỗi thứ 1.000.
console.log(remembered.cachedCount()); // 1000
~~~

Sau lời gọi `get(999)`, cache phải chứa một nghìn giá trị. Đổi lại, những lần hỏi lại không cần chạy lại toàn bộ tiền tố. Nếu giá trị là các đối tượng lớn, chi phí bộ nhớ có thể cao hơn đáng kể.

Ở những ngôn ngữ có **danh sách lười được ghi nhớ và chia sẻ**, chẳng hạn cấu trúc danh sách lười thông dụng trong Haskell, giữ tham chiếu tới **đầu danh sách** (*head*) có thể ngăn việc thu hồi tiền tố đã đánh giá. Hiện tượng này thường gọi là *space leak*: chương trình không sai kết quả, nhưng giữ dữ liệu không còn cần thiết cho tác vụ hiện tại. Không nên đánh đồng cơ chế đó với generator JavaScript một lượt, vì quy tắc chia sẻ và cache khác nhau.

Để kiểm soát, cần đặt câu hỏi: có cần truy cập lại kết quả không? Có thể giới hạn kích thước cache, thời gian lưu hoặc phân vùng? Có thể bỏ tham chiếu tới tiền tố đã sử dụng không? Không có chính sách cache chung đúng cho tất cả trường hợp.

## 7. Muốn giảm bộ nhớ nguồn, hãy đọc dữ liệu từng phần

Một pipeline lười trên mảng đã có sẵn không giúp giảm dung lượng **mảng nguồn**. Nếu tập bản ghi lớn, ta có thể tải từng trang. Giả sử mỗi trang chứa nhiều nhất `B` bản ghi.

~~~ts
type Page = Readonly<{
  items: readonly EventRow[];
  nextCursor: string | null;
}>;

type FetchPage = (cursor: string | null) => Promise<Page>;

async function* streamRows(
  fetchPage: FetchPage
): AsyncGenerator<EventRow, void, unknown> {
  let cursor: string | null = null;

  do {
    const page = await fetchPage(cursor);

    for (const row of page.items) {
      yield row;
    }

    cursor = page.nextCursor;
  } while (cursor !== null);
}

async function countErrors(
  source: AsyncIterable<EventRow>
): Promise<number> {
  let count = 0;

  for await (const row of source) {
    if (row.level === "error") count += 1;
  }

  return count;
}

// Giả định fetchPageFromApi đã được hiện thực ở lớp I/O.
// const total = await countErrors(streamRows(fetchPageFromApi));
~~~

Trong mỗi lần `yield`, generator giữ trang đang duyệt và trạng thái cần để đi tiếp. Nếu API không lưu các trang cũ, kích thước mỗi trang bị giới hạn, và nơi tiêu thụ không gom toàn bộ kết quả, phần dữ liệu của pipeline có thể chỉ gần **O(B)**, thay vì **O(N)** bản ghi với `N` là toàn bộ tập.

Nhưng cần kiểm tra toàn bộ chuỗi: tầng `fetchPage` có cache trang cũ không, có bao nhiêu truy vấn đồng thời, có hàng đợi không giới hạn không, và người tiêu thụ có `push` mọi bản ghi vào mảng không? Đánh giá lười chỉ là **một điều kiện hỗ trợ**, không phải cam kết giới hạn bộ nhớ.

### Giữ phép tính nghiệp vụ thuần

~~~ts
const isError = (row: EventRow): boolean =>
  row.level === "error";

async function countMatching(
  source: AsyncIterable<EventRow>,
  predicate: (row: EventRow) => boolean
): Promise<number> {
  let count = 0;

  for await (const row of source) {
    if (predicate(row)) count += 1;
  }

  return count;
}
~~~

`isError` là hàm thuần: cùng đầu vào cho cùng kết quả, không sửa dữ liệu. Việc đọc qua `AsyncIterable` là quá trình có trạng thái và có thể có I/O; tách predicate giúp kiểm thử phần nghiệp vụ độc lập với nguồn dữ liệu.

## 8. Dừng sớm phải kết hợp với đóng tài nguyên

Một chuỗi lười có thể giữ file handle, connection hoặc luồng mạng, không chỉ đối tượng trong heap. Khi không cần đọc tiếp, cần giải phóng các tài nguyên đó.

~~~ts
type RowReader = {
  read(): Promise<EventRow | null>;
  close(): Promise<void>;
};

async function* rowsFromReader(
  open: () => Promise<RowReader>
): AsyncGenerator<EventRow, void, unknown> {
  const reader = await open();

  try {
    while (true) {
      const row = await reader.read();
      if (row === null) return;

      yield row;
    }
  } finally {
    await reader.close();
  }
}

async function firstErrorId(
  open: () => Promise<RowReader>
): Promise<string | null> {
  for await (const row of rowsFromReader(open)) {
    if (isError(row)) {
      return row.id;
    }
  }

  return null;
}
~~~

Nếu `for await...of` dừng sớm, nó yêu cầu đóng iterator đang duyệt; với generator đã mở reader, khối `finally` được thực thi. Một số lưu ý:

- Nếu generator chưa bắt đầu thì chưa có reader nào được mở; không nên giả định `finally` đã chạy.
- Nếu người gọi chỉ gọi `next()` một lần rồi giữ iterator trong cache, mã đóng tài nguyên có thể chưa được chạy.
- Gọi `return()` không tự bảo đảm một I/O đang treo sẽ bị hủy ngay; có thể cần `AbortSignal` hoặc cơ chế hủy chuyên biệt của API.
- Đóng tài nguyên bên ngoài và thu hồi đối tượng trong heap là hai việc khác nhau.

## 9. Bảng so sánh rủi ro bộ nhớ

Giả sử `N` là tổng bản ghi, `M` là số bản ghi thỏa điều kiện, `B` là kích thước trang.

| Thiết kế | Dữ liệu lớn có thể còn sống | Đánh đổi |
| --- | --- | --- |
| Tải toàn bộ `N` bản ghi rồi dùng generator | O(N) nguồn trong lúc còn cần | Đơn giản, ít bộ đệm biến đổi |
| `all.filter(predicate)` | O(N) nguồn và O(M) tham chiếu kết quả khi cùng sống | Kết quả eager |
| Generator trên mảng lớn | O(N) nguồn trong khi iterator còn phụ thuộc vào nguồn | Không phải stream dữ liệu nguồn |
| Stream theo trang và chỉ đếm | Thường O(B) dữ liệu + O(1) bộ đếm | Phụ thuộc cache, số luồng và API |
| Stream nhưng gom mọi phần tử | O(M) kết quả | Lợi ích về bộ nhớ bị giới hạn bởi đầu ra |
| Lazy sequence có memoization | Tăng theo số phần tử đã cache | Truy cập lại nhanh nhưng giữ tiền tố |

Các ký hiệu O mô tả xu hướng lượng dữ liệu theo quy mô, không đại diện cho số byte chính xác; payload từng bản ghi và biểu diễn runtime ảnh hưởng rất nhiều.

### Các hiểu nhầm phổ biến

- **“Có `yield` là O(1) bộ nhớ.”** Không đúng nếu generator còn giữ mảng nguồn O(N), closure lớn hoặc cache.
- **“`rows = null` sẽ làm nguồn biến mất ngay.”** Không đúng nếu iterator hoặc nơi khác còn giữ tham chiếu.
- **“Thoát vòng lặp xong là giải phóng tất cả.”** Không đúng nếu iterable factory còn sống hoặc kết quả đã được giữ ở nơi khác.
- **“Generator JavaScript luôn lưu các giá trị đã đi qua.”** Không đúng; memoization cần được thêm riêng.
- **“Hàm thuần không có space leak.”** Không đúng; closure thuần hoặc cấu trúc lười bất biến vẫn có thể giữ dữ liệu.
- **“Heap không giảm tức là vẫn còn leak.”** Chưa đủ căn cứ; runtime có thể giữ vùng đã cấp phát để tái sử dụng, phải kiểm tra đối tượng thực sự còn sống và chuỗi tham chiếu.

Để điều tra, ưu tiên xem **heap snapshot, retaining paths, số iterator còn treo, kích thước cache và mảng đầu ra**. So sánh ở những giai đoạn xử lý tương đương thay vì suy luận từ một phép đo tức thời hoặc giả định GC chạy ngay.

## 10. Quy trình thiết kế chuỗi lười an toàn bộ nhớ

1. **Xác định nguồn:** mảng đã tải toàn bộ hay stream cung cấp từng phần? Nếu nguồn đã nằm hết trong RAM, tính lười không xóa chi phí nền của nó.
2. **Xác định chủ sở hữu:** ai tạo và giữ iterator/iterable, ai phải gọi tiếp hoặc đóng, và khi nào được bỏ tham chiếu?
3. **Theo dõi closure:** predicate, transform hoặc factory có bắt giữ cấu trúc lớn nào không?
4. **Giới hạn cache, prefetch và hàng đợi:** tránh tích lũy không giới hạn chỉ vì các bước xử lý phía sau chậm.
5. **Chiếu dữ liệu khi phù hợp:** chỉ cần mã hoặc số lượng thì đừng giữ cả đối tượng lớn trong kết quả.
6. **Giải phóng tài nguyên có chủ đích:** dùng `try/finally`, đóng iterator khi dừng sớm và cơ chế hủy khi API yêu cầu.
7. **Đo trên tải thực tế:** theo dõi khả năng truy cập được của đối tượng và bộ nhớ đỉnh, kiểm tra nhiều luồng đồng thời và điều kiện lỗi.

## 11. Bài tập tự kiểm tra

**Bài 1 — tìm đường giữ tham chiếu.** Đoạn mã sau có thể tiếp tục giữ mảng lớn sau `break` không? Đối tượng nào là chủ sở hữu?

~~~ts
const names = makeReusableErrorIds(makeRows(100_000));

for (const name of names) {
  console.log(name);
  break;
}
~~~

**Bài 2 — nguồn lười, nơi nhận eager.** Một `async generator` cung cấp từng bản ghi từ API, nhưng người gọi `push` mọi bản ghi vào `results`. Bộ nhớ thay đổi thế nào theo số bản ghi? Nếu chỉ cần đếm, nên sửa ra sao?

**Bài 3 — memoization.** Một chuỗi lưu mọi phần tử đã tính và cho phép truy cập lại theo chỉ số. Sau khi đã đọc 50.000 phần tử, vì sao giữ đối tượng chuỗi trong cache toàn cục có thể ngăn thu hồi tiền tố?

**Bài 4 — dữ liệu theo trang.** Viết `sumAmounts` duyệt `AsyncIterable` các giao dịch bằng `for await...of` và chỉ dùng một biến tổng. Nếu mỗi trang có nhiều nhất 500 giao dịch, những điều kiện nào khiến bộ nhớ thường gần với O(500) bản ghi thay vì O(N)?

**Bài 5 — đóng reader.** So sánh trường hợp `for await...of` rồi `break` với trường hợp gọi một lần `iterator.next()` rồi lưu iterator vào mảng. Trường hợp nào có thể kéo dài thời gian mở reader?

**Gợi ý đối chiếu:** bài 1: `names` giữ closure cần nguồn để tạo lượt lặp khác; bỏ tham chiếu đến `names` khi không dùng và kiểm tra nơi giữ khác. Bài 2: `results` tăng theo số bản ghi, nên dùng biến đếm. Bài 3: cache giữ các giá trị tiền tố đã tính. Bài 4: không cache toàn bộ trang, không gom mọi phần tử, giữ số luồng đồng thời có kiểm soát. Bài 5: iterator được lưu chưa hoàn tất có thể giữ reader, còn vòng lặp dừng sớm sẽ yêu cầu đóng iterator.

---

**Ghi nhớ:** tính lười giúp quyết định **khi nào chạy phép biến đổi**, còn mức dùng bộ nhớ phụ thuộc vào **đối tượng nào vẫn còn được tham chiếu**. Hãy nhìn từ nơi giữ iterator qua closure, nguồn, cache đến kết quả; giới hạn dữ liệu trung gian, quản lý vòng đời tài nguyên và đo đạc trên dữ liệu thực tế.
