# Giải phóng tài nguyên khi phép tính trì hoãn kết thúc hoặc bị hủy

Trong lập trình hàm (**Functional Programming**), *lazy evaluation* cho phép trì hoãn việc tạo giá trị cho đến khi có người thực sự cần nó. Phong cách này giúp xử lý chuỗi dữ liệu lớn, biểu diễn luồng dữ liệu vô hạn và kết hợp các phép biến đổi như `map`, `filter`, `take` mà không cần tính mọi kết quả ngay từ đầu. Tuy nhiên, nếu phép tính trì hoãn phải đọc tệp, giữ kết nối mạng, duy trì con trỏ cơ sở dữ liệu hoặc chiếm một khóa, nó còn kéo theo một câu hỏi quan trọng: **ai đóng tài nguyên, và đóng vào thời điểm nào?**

Ví dụ: chương trình mở tệp log rồi đọc từng dòng khi người dùng yêu cầu. Nếu người dùng chỉ cần 10 dòng đầu, việc đọc kết thúc sớm. Nếu callback xử lý dòng thứ 7 ném lỗi, vòng lặp cũng dừng sớm. Nếu một yêu cầu HTTP bị hủy trong lúc đang đợi dữ liệu, lời gọi đọc có thể chưa hoàn tất. Ở cả ba tình huống, tài nguyên không thể được phép giữ mở vô thời hạn chỉ vì danh sách chưa được duyệt hết.

Bài thuộc chương **Đánh giá và tính lười**. Ta sẽ kết nối các khái niệm *hàm thuần*, *dữ liệu bất biến*, *hàm bậc cao*, *hợp thành*, *đệ quy* và *điều khiển tác dụng phụ* với bài toán **quản lý vòng đời tài nguyên** trong phép tính được đánh giá theo nhu cầu.

## 1. Kết quả cần đạt

Sau bài học, bạn có thể:

1. Giải thích thời điểm **khởi tạo**, **thực thi** và **giải phóng** tài nguyên khác nhau thế nào khi một phép tính bị trì hoãn.
2. Phân biệt kết thúc bình thường, dừng sớm, ném lỗi, hủy và bỏ rơi phép tính; xác định trường hợp nào cần xử lý riêng.
3. Sử dụng `try/finally`, giao thức `return()` của iterator, generator bất đồng bộ và cấu trúc *acquire–use–release* để đóng tài nguyên có chủ đích.
4. Hiểu tại sao `AbortSignal` là tín hiệu yêu cầu hủy, còn việc **ngừng I/O và đóng tài nguyên** phụ thuộc vào mã thực thi.
5. Xử lý đúng quyền sở hữu tài nguyên khi hợp thành các phép biến đổi lười, chia sẻ dữ liệu, lỗi bất đồng bộ và callback.
6. Lựa chọn giữa API dựa trên callback có phạm vi tài nguyên rõ ràng và API trả về một luồng lười cho người gọi.

## 2. Tại sao tính lười làm phức tạp vòng đời tài nguyên?

Trong phép tính *eager*, ví dụ đọc toàn bộ dữ liệu vào bộ nhớ rồi trả về mảng, thời gian mở, dùng và đóng tài nguyên thường nằm trong một lời gọi. Với phép tính *lazy*, người gọi có thể nhận một **mô tả công việc chưa chạy** và yêu cầu phần tử tiếp theo ở thời điểm khác.

~~~text
Tạo pipeline ──► Yêu cầu phần tử đầu ──► Đọc dữ liệu ──► Tạm dừng
   │                      │                                   │
   │                      └── tài nguyên có thể được mở        │
   └── chưa chắc đã mở                                        ▼
                              Yêu cầu phần tử kế tiếp / dừng / hủy
                                                 │
                                                 ▼
                                         Đóng tài nguyên
~~~

Trong JavaScript, một hàm `function*` chưa chạy thân hàm khi chỉ được **gọi để tạo generator**; nó bắt đầu chạy khi iterator được yêu cầu tiến tới phần tử đầu tiên, thường bằng `next()`. Sau khi `yield` một giá trị, thân hàm bị tạm dừng, nhưng những tài nguyên đã mở có thể **vẫn đang được giữ**.

Điểm cần phân biệt:

| Khái niệm | Ý nghĩa | Ảnh hưởng đến tài nguyên |
|---|---|---|
| Tạo iterator/generator | Tạo đối tượng đại diện quá trình duyệt | Thân generator JavaScript thường chưa chạy; cần xem có thao tác mở bên ngoài nó không |
| Đánh giá theo nhu cầu | Chỉ chạy đến giá trị cần thiết | Có thể giữ tài nguyên qua nhiều lần `next()` |
| Duyệt hết | Không còn phần tử, iterator báo hoàn tất | Có cơ hội giải phóng tài nguyên theo đường kết thúc bình thường |
| Dừng sớm | Người gọi không yêu cầu toàn bộ dữ liệu | Cần giao thức đóng hoặc phạm vi giải phóng rõ ràng |
| Hủy | Có tín hiệu yêu cầu ngừng công việc | Cần truyền tín hiệu đến thao tác đang chạy và hoàn tất cleanup |
| Bỏ rơi | Không tiếp tục duyệt và cũng không gọi đóng | Có nguy cơ giữ tài nguyên đến khi runtime/ứng dụng tự dọn, hoặc lâu hơn |

**Tính lười và tính thuần là hai trục độc lập.** Một generator chỉ tạo các số Fibonacci có thể thuần ở mức giá trị; một generator lười đọc socket lại phụ thuộc vào I/O. Việc trì hoãn tính toán không xóa tác dụng phụ của thao tác đọc.

## 3. Năm đường kết thúc cần xem xét

Khi thiết kế luồng dữ liệu có tài nguyên, hãy xác định tài nguyên được đóng trong các tình huống:

1. **Hoàn tất:** Đã đọc hết tệp, kết nối trả tín hiệu kết thúc hoặc pipeline hoàn thành.
2. **Dừng sớm:** Người gọi `break`, chỉ lấy vài phần tử đầu, hay trả về từ vòng lặp.
3. **Lỗi:** Bộ giải mã, callback hoặc thao tác đọc ném ngoại lệ.
4. **Yêu cầu hủy:** Tác vụ nhận `AbortSignal`, timeout hoặc một cơ chế hủy khác.
5. **Bỏ rơi:** Người gọi giữ iterator ở trạng thái tạm dừng nhưng không bao giờ tiếp tục hoặc giải phóng nó.

Các đường 1–4 **có thể** được xử lý bằng code nếu API có giao thức đóng đầy đủ. Đường 5 cần hợp đồng sở hữu và quản lý phạm vi rõ ràng vì hệ thống không luôn biết khi nào người gọi sẽ không dùng iterator nữa.

~~~mermaid
flowchart TD
  A["Tạo mô tả phép tính lười"] --> B{"Người gọi bắt đầu duyệt?"}
  B -- "Chưa" --> A0["Chưa mở tài nguyên nếu mở bên trong generator"]
  B -- "Có" --> C["Mở tài nguyên"]
  C --> D["Đọc và xử lý phần tử"]
  D --> E{"Điều gì xảy ra?"}
  E -- "Còn dữ liệu" --> D
  E -- "Đọc hết" --> F["Khối cleanup"]
  E -- "Break/return/exception" --> F
  E -- "Yêu cầu hủy" --> G["Báo hủy cho thao tác đang chờ"]
  G --> F
  F --> H["Đóng tài nguyên; kết thúc"]
  E -- "Bỏ rơi iterator" --> I["Không có bảo đảm cleanup đúng lúc"]
~~~

Sơ đồ mô tả **một thiết kế có quản lý vòng đời đúng cách**. Trong mã thực tế, việc bị hủy chỉ dẫn tới cleanup khi thao tác đang chờ có thể thoát ra hoặc bị ngắt. Một iterator tự viết mà không có phương thức đóng cũng không tự đáp ứng mọi nhánh.

## 4. Quyền sở hữu tài nguyên và bất biến vòng đời

Quy tắc thiết kế dễ duy trì là: **thành phần nào mở hoặc nhận quyền sở hữu tài nguyên phải bảo đảm có đường giải phóng tương ứng**. Quyền sở hữu có thể được chuyển giao, nhưng phải thể hiện trong hợp đồng API thay vì dựa vào một biến ngầm.

Một tài nguyên hữu hạn thường có các trạng thái:

\[
\mathrm{NotAcquired}\ \longrightarrow\ \mathrm{Open}\
\longrightarrow\ \mathrm{Closed}.
\]

Những bất biến nên hướng tới:

- **Không đọc sau khi đóng:** Hàm bước không tiếp tục gọi tài nguyên đã ở trạng thái `Closed`.
- **Không bỏ quên nhánh lỗi:** Tài nguyên đã mở được giải phóng khi có ngoại lệ, dừng sớm hoặc hủy được thực thi.
- **Cleanup có điểm kết thúc xác định:** Lời gọi hoàn tất đóng tài nguyên trước khi xác nhận công việc xong, nếu hợp đồng yêu cầu như vậy.
- **Đóng lặp được xử lý:** Thiết kế quy định đóng lần hai an toàn, bị từ chối rõ ràng, hoặc tránh đóng trùng bằng một chủ sở hữu duy nhất.
- **Tài nguyên con được đóng trước tài nguyên cha:** Với nhiều tài nguyên có quan hệ phụ thuộc, thường giải phóng theo thứ tự ngược với lúc mở.

Trong hệ kiểu có cơ chế tuyến tính (*linear*) hoặc mượn quyền (*borrowing*), một số ràng buộc sở hữu có thể được kiểm tra tĩnh. TypeScript/JavaScript nhìn chung yêu cầu thêm kỷ luật về cấu trúc và xử lý tại runtime.

## 5. Generator đồng bộ: đóng khi duyệt hết, dừng sớm hoặc lỗi

Ta định nghĩa một giao diện con trỏ đơn giản. Mỗi lần `read()` trả về một dòng hoặc `null` nếu đã hết. `close()` giải phóng tài nguyên:

~~~ts
type Cursor = {
  read(): string | null;
  close(): void;
};

function* scan(openCursor: () => Cursor): Generator<string> {
  const cursor = openCursor();

  try {
    while (true) {
      const value = cursor.read();
      if (value === null) return;
      yield value;
    }
  } finally {
    cursor.close();
  }
}
~~~

**Thời điểm mở:** Lời gọi `scan(openCursor)` chỉ tạo generator. `openCursor()` chạy khi generator tiến tới thân hàm lần đầu. **Thời điểm đóng:** Khối `finally` chạy khi điều khiển thực sự rời khỏi vùng `try` của generator.

~~~ts
declare const openCursor: () => Cursor;

// Đọc hết: thân generator hoàn tất, finally đóng cursor.
for (const line of scan(openCursor)) {
  console.log(line);
}

// Dừng sớm: for...of gọi return() trên iterator khi break.
for (const line of scan(openCursor)) {
  if (line.includes("ERROR")) break;
}

// Lỗi trong thân vòng lặp cũng làm for...of đóng iterator.
for (const line of scan(openCursor)) {
  if (line === "corrupt") {
    throw new Error("Dòng dữ liệu không hợp lệ");
  }
}
~~~

Với generator JavaScript đã bắt đầu chạy và đang tạm dừng tại `yield`, việc `for...of` thoát sớm qua `break`, `return` hoặc ngoại lệ sẽ sử dụng cơ chế **IteratorClose** để gọi `return()` nếu iterator hỗ trợ; generator nhờ đó chạy `finally`. Khi có cả lỗi xử lý và lỗi giải phóng, cần nắm rõ quy tắc ưu tiên lỗi của cơ chế đóng iterator hoặc lớp bao quanh; đừng giả định luôn nhận được cả hai lỗi.

**Giới hạn:** Nếu ta chỉ tự gọi `next()` mà không duyệt hết và không gọi `return()`, runtime không có lý do để biết đã bỏ công việc. `finally` có thể chưa chạy.

~~~ts
const iterator = scan(openCursor);

const first = iterator.next(); // Lúc này mới mở cursor.
// ... sau đó không gọi tiếp next() hoặc return().
// Cursor có thể vẫn mở vì generator đang tạm dừng.

iterator.return(undefined); // Yêu cầu generator kết thúc, kích hoạt finally.
~~~

Phương thức `return()` là cơ chế của **iterator**, còn `finally` là cách cài đặt cleanup của **generator**. Với iterator do thư viện khác tự cài đặt, phải kiểm tra hợp đồng của `return()`: không nên giả định mọi iterator đều đóng đúng tài nguyên.

## 6. Lỗi mở tài nguyên quá sớm và lỗi đóng quá sớm

### Mở trước khi người gọi thật sự sử dụng

~~~ts
function makeLazyReaderBad(openCursor: () => Cursor): Generator<string> {
  const cursor = openCursor(); // Mở ngay lúc tạo pipeline.

  return (function* () {
    try {
      while (true) {
        const value = cursor.read();
        if (value === null) return;
        yield value;
      }
    } finally {
      cursor.close();
    }
  })();
}
~~~

Nếu người gọi chỉ tạo `makeLazyReaderBad(openCursor)` rồi không bao giờ gọi `next()`, tài nguyên **đã mở** nhưng thân generator chưa chạy, vì vậy khối `finally` cũng chưa được kích hoạt. Thậm chí gọi `return()` trước `next()` trên một generator JavaScript chưa chạy cũng **không chạy thân hàm hoặc khối `finally` bên trong nó**. Đây là lý do nên đưa cả thao tác **acquire** và **release** vào cùng phạm vi thực thi của generator như ví dụ `scan`.

### Đóng trước khi dữ liệu lười được tiêu thụ

Lỗi ngược lại xuất hiện khi API quản lý tài nguyên bằng callback nhưng callback trả ra một iterator cần dùng tài nguyên **sau khi callback kết thúc**:

~~~ts
function withCursor<T>(
  openCursor: () => Cursor,
  use: (cursor: Cursor) => T
): T {
  const cursor = openCursor();
  try {
    return use(cursor);
  } finally {
    cursor.close();
  }
}

function createBrokenStream(openCursor: () => Cursor) {
  return withCursor(openCursor, cursor =>
    (function* () {
      while (true) {
        const value = cursor.read();
        if (value === null) return;
        yield value;
      }
    })()
  );
}

declare const openCursor: () => Cursor;
const stream = createBrokenStream(openCursor);
// withCursor đã đóng cursor trước khi trả stream.
// stream.next() sẽ cố đọc từ cursor vừa bị đóng.
~~~

Trong ví dụ thứ hai, callback chỉ **tạo** generator rồi trả về ngay, nên `withCursor` đóng cursor trước khi generator được duyệt. Khi dùng một factory thật, `stream.next()` về sau sẽ cố đọc tài nguyên đã đóng.

**Nguyên tắc:** Một callback có phạm vi tài nguyên nên **tiêu thụ toàn bộ công việc phụ thuộc vào tài nguyên ngay trong phạm vi ấy**. Nếu muốn trả một luồng lười ra ngoài, luồng phải tự sở hữu cơ chế mở/đóng hoặc phải trả kèm một quyền đóng tường minh.

## 7. Hợp thành các phép biến đổi lười: đóng xuyên qua pipeline

Một lợi thế của lập trình hàm là có thể hợp thành các biến đổi `map`, `filter` và `take`. Nhưng khi nguồn giữ tài nguyên, ta còn phải **truyền tín hiệu kết thúc sớm về nguồn**.

Các generator lồng nhau dùng `for...of` có thể thực hiện điều đó:

~~~ts
function* filterItems<T>(
  source: Iterable<T>,
  keep: (item: T) => boolean
): Generator<T> {
  for (const item of source) {
    if (keep(item)) yield item;
  }
}

function* take<T>(
  source: Iterable<T>,
  limit: number
): Generator<T> {
  if (!Number.isInteger(limit) || limit < 0) {
    throw new RangeError("limit phải là số nguyên không âm");
  }
  if (limit === 0) return;

  let emitted = 0;
  for (const item of source) {
    yield item;
    emitted++;
    if (emitted >= limit) break;
  }
}

declare const openSource: () => Cursor;

const interesting = take(
  filterItems(scan(openSource), line => line.startsWith("WARN")),
  3
);

for (const line of interesting) {
  console.log(line);
}
~~~

Khi `take` đạt giới hạn rồi tiến tới phần kết thúc của nó, `break` từ vòng `for...of` bên trong sẽ gọi `return()` của `filterItems`; bộ lọc kết thúc vòng lặp và đóng iterator của `scan`; `scan` tiếp tục đến `finally` và đóng nguồn. Như vậy **đóng được lan ngược qua pipeline**.

Cần hiểu chính xác thời điểm: vì `yield` tạm dừng generator, nếu người dùng gọi `interesting.next()` ba lần rồi bỏ đó, `take` có thể còn đang tạm dừng **trước bước kiểm tra giới hạn sau lần `yield` thứ ba**. Khi ấy cleanup chưa chắc đã xảy ra. Duyệt đến `done` hoặc gọi `interesting.return(undefined)` là cách kết thúc rõ ràng.

Với các thư viện iterator/reactive/stream khác, không thể mặc định chúng có cơ chế truyền đóng giống đoạn code trên. Hãy kiểm tra cách từng toán tử xử lý `return`, `cancel`, `unsubscribe` hoặc `dispose`.

## 8. Generator bất đồng bộ: cleanup cũng phải được chờ

Với I/O mạng hay cơ sở dữ liệu, thao tác `read()` và `close()` có thể đều bất đồng bộ:

~~~ts
type AsyncCursor = {
  read(): Promise<string | null>;
  close(): Promise<void>;
};

declare function openAsyncCursor(): Promise<AsyncCursor>;

async function* readMessages(): AsyncGenerator<string> {
  const cursor = await openAsyncCursor();

  try {
    while (true) {
      const message = await cursor.read();
      if (message === null) return;
      yield message;
    }
  } finally {
    await cursor.close();
  }
}

async function firstTwo(): Promise<string[]> {
  const collected: string[] = [];

  for await (const message of readMessages()) {
    collected.push(message);
    if (collected.length >= 2) break;
  }

  return collected;
}
~~~

`for await...of` sử dụng cơ chế đóng iterator bất đồng bộ (*AsyncIteratorClose*) khi vòng lặp dừng sớm. Với `async function*` ở trên, `return()` cho phép phần `finally` chạy và `await cursor.close()` hoàn tất trước khi vòng lặp coi việc đóng là xong.

Sự khác biệt rất quan trọng: `cursor.close()` trả về một promise, do đó **bỏ `await`** có thể khiến chương trình coi việc xử lý đã hoàn thành dù tài nguyên vẫn đang đóng hoặc thao tác đóng thất bại.

Nếu `openAsyncCursor()` thất bại trước khi trả về một tài nguyên, khối `try/finally` ở trên chưa bắt đầu và không có `cursor` nào để đóng. Nếu bản thân thao tác *mở* cấp phát một phần tài nguyên trước khi báo lỗi, **hàm mở** cần tự dọn phần đã cấp phát hoặc trả lại một quyền sở hữu có thể đóng; generator không thể đóng đối tượng mà nó chưa nhận được.

### Lưu ý khi callback tiêu thụ dữ liệu ném lỗi

~~~ts
async function readUntilInvalid(): Promise<void> {
  for await (const message of readMessages()) {
    if (message === "BAD") {
      throw new Error("Dữ liệu lỗi");
    }
  }
}
~~~

Trong trường hợp bình thường, ngoại lệ ở thân `for await` khiến vòng lặp yêu cầu đóng iterator, rồi truyền lỗi ra ngoài. Tuy nhiên, nếu chính `close()` bị lỗi, chính sách xử lý **lỗi gốc** và **lỗi cleanup** cần được thiết kế rõ; không nên giả định cả hai đều luôn đến được người gọi theo một định dạng cố định.

## 9. Yêu cầu hủy khác với giải phóng tài nguyên

Trong JavaScript, `AbortController` và `AbortSignal` phổ biến để **báo ý định hủy** một phép tính đang chờ. Nhưng gửi tín hiệu hủy **không tự động đóng tài nguyên**: mã I/O phải nhận, quan sát và thực thi tín hiệu đó.

Định nghĩa hợp đồng đọc có hỗ trợ hủy:

~~~ts
type CancelableCursor = {
  read(signal: AbortSignal): Promise<string | null>;
  close(): Promise<void>;
};

declare function openCancelableCursor(
  signal: AbortSignal
): Promise<CancelableCursor>;

async function* streamMessages(
  signal: AbortSignal
): AsyncGenerator<string> {
  if (signal.aborted) {
    throw signal.reason ?? new Error("Đã hủy");
  }

  const cursor = await openCancelableCursor(signal);
  try {
    while (true) {
      if (signal.aborted) {
        throw signal.reason ?? new Error("Đã hủy");
      }
      const message = await cursor.read(signal);
      if (message === null) return;
      yield message;
    }
  } finally {
    await cursor.close();
  }
}
~~~

Ở ví dụ này, `read(signal)` được **giả định** có hỗ trợ ngắt khi tín hiệu đổi sang `aborted`. Nếu hiện thực của `read` phớt lờ tín hiệu, việc gọi `abort()` khi một `read()` đang treo sẽ không bảo đảm nó thoát ra ngay; `finally` có thể chưa chạy vì generator còn chờ.

~~~ts
async function runCancelable(): Promise<void> {
  const controller = new AbortController();

  try {
    for await (const message of streamMessages(controller.signal)) {
      console.log(message);
      if (message === "STOP") {
        controller.abort(new Error("Đủ dữ liệu"));
        break;
      }
    }
  } finally {
    // Với break khỏi for-await, iterator có cơ hội chạy finally.
    // Tác vụ đang chờ và việc đóng tài nguyên phải có hợp đồng riêng.
  }
}
~~~

Trong ví dụ này `break` chủ động khởi động đóng iterator. `abort()` phát tín hiệu cho thao tác bên dưới. Hai hành động **bổ sung cho nhau**: một cái đề nghị ngừng công việc đang chạy, một cái đi theo giao thức đóng của luồng.

### Điều gì xảy ra nếu `next()` đang chờ?

Giả sử một lời gọi `await iterator.next()` đang đợi `cursor.read()` và không trả kết quả. Chỉ gọi `iterator.return(undefined)` có thể **không ngắt ngay thao tác đọc đang chờ**: yêu cầu `return()` của async generator có thể phải đợi lời gọi `next()` hiện tại hoàn tất. Vì vậy, một API cần hủy kịp thời nên có **đường ngắt I/O độc lập** (ví dụ `AbortSignal` được hỗ trợ thực sự hoặc một phương thức đóng/ngắt thích hợp của driver).

Một timeout chỉ có ý nghĩa khi nó kích hoạt cơ chế ngắt thực tế. Dùng `Promise.race` để trả về sớm trong khi lời gọi đọc vẫn chạy ngầm **không tự dừng I/O**, và còn có nguy cơ giữ tài nguyên nếu không có cleanup riêng.

## 10. Mẫu acquire–use–release (*bracket*)

Đối với công việc có phạm vi rõ ràng, thiết kế đáng tin cậy là:

\[
\operatorname{bracket}(\operatorname{acquire},\operatorname{use},\operatorname{release}).
\]

Phép tính lấy tài nguyên, sử dụng nó bên trong một phạm vi, rồi giải phóng dù `use` trả về bình thường hay ném lỗi.

~~~ts
async function withResource<R, T>(
  acquire: () => Promise<R>,
  use: (resource: R) => Promise<T>,
  release: (resource: R) => Promise<void>
): Promise<T> {
  const resource = await acquire();
  try {
    return await use(resource);
  } finally {
    await release(resource);
  }
}
~~~

**Vì sao `return await use(resource)`?** Bên trong `try/finally` bất đồng bộ, phải chờ `use` hoàn tất hoặc báo lỗi **trước khi** vào `finally`. Nếu viết `return use(resource)`, phần `finally` có thể giải phóng tài nguyên trước khi promise trả về từ `use` hoàn tất.

Một cách dùng phù hợp:

~~~ts
declare function openAsyncCursor(): Promise<AsyncCursor>;

const count = withResource(
  openAsyncCursor,
  async cursor => {
    let result = 0;
    while (true) {
      const message = await cursor.read();
      if (message === null) return result;
      result += 1;
    }
  },
  cursor => cursor.close()
);
~~~

Với cách này, callback **tiêu thụ dữ liệu ngay trong phạm vi sở hữu**. Khi `withResource` hoàn tất hoặc từ chối promise, nó đã chạy nhánh giải phóng.

### Không trả iterator lười từ một phạm vi đã đóng

~~~ts
async function invalidScope(): Promise<AsyncGenerator<string>> {
  return withResource(
    openAsyncCursor,
    async cursor => {
      async function* values(): AsyncGenerator<string> {
        while (true) {
          const item = await cursor.read();
          if (item === null) return;
          yield item;
        }
      }
      return values(); // Chỉ tạo iterator; chưa đọc.
    },
    cursor => cursor.close()
  );
}
~~~

`withResource` sẽ đóng `cursor` ngay khi callback trả generator. Khi người gọi duyệt iterator về sau, `read()` có thể chạy trên tài nguyên đã đóng. Nếu API cần trả một luồng, hãy **đưa `acquire` và `release` vào chính generator** (như mục 8), hoặc trả một đối tượng **stream + dispose** với hợp đồng vòng đời tường minh.

### Liên hệ Haskell

Trong Haskell, `bracket` của `Control.Exception` là mẫu quản lý tài nguyên quen thuộc:

~~~haskell
import Control.Exception (bracket)
import System.IO (openFile, hClose, IOMode(ReadMode), hGetLine)

readFirstLine :: FilePath -> IO String
readFirstLine path =
  bracket (openFile path ReadMode) hClose hGetLine
~~~

`bracket` bảo đảm hành động giải phóng được gọi khi hành động sử dụng kết thúc, kể cả khi ném ngoại lệ; triển khai của nó còn xử lý vấn đề ngoại lệ bất đồng bộ quanh các bước acquire/release theo ngữ nghĩa của Haskell. Nhưng nếu `use` **trả ra một giá trị lazy vẫn cần đọc handle sau khi phạm vi kết thúc**, người dùng vẫn có thể gặp lỗi đọc tài nguyên đã đóng. `bracket` bảo vệ **phạm vi thực thi của `use`**, không tự làm mọi giá trị lazy phụ thuộc tài nguyên trở nên độc lập.

## 11. Xử lý lỗi trong lúc giải phóng

Cleanup bản thân có thể thất bại: flush tệp lỗi, cơ sở dữ liệu từ chối rollback, socket đóng không thành công. Vì vậy:

~~~ts
try {
  await doWork();
} finally {
  await closeResource();
}
~~~

là nền tảng tốt nhưng chưa xác định đầy đủ chính sách báo lỗi. Nếu **cả `doWork()` và `closeResource()` đều từ chối**, lỗi cleanup có thể che khuất lỗi ban đầu. Muốn giữ cả hai, có thể chủ động thu thập chúng và báo bằng `AggregateError` hoặc cấu trúc kết quả riêng. Tùy hệ thống, cũng có thể ưu tiên lỗi nghiệp vụ và ghi lại lỗi cleanup vào telemetry, nhưng phải xác định rõ vì đó là thông tin liên quan đến độ tin cậy và khả năng rò rỉ tài nguyên.

### Giải phóng nhiều tài nguyên theo thứ tự ngược

~~~ts
type Resource = { close(): Promise<void> };
declare function openOuter(): Promise<Resource>;
declare function openInner(outer: Resource): Promise<Resource>;
declare function perform(outer: Resource, inner: Resource): Promise<void>;

async function nestedScope(): Promise<void> {
  const outer = await openOuter();
  try {
    const inner = await openInner(outer);
    try {
      await perform(outer, inner);
    } finally {
      await inner.close();
    }
  } finally {
    await outer.close();
  }
}
~~~

Khi `perform` kết thúc hay lỗi, `inner` được yêu cầu đóng trước `outer`. Nếu `openInner` thất bại, khối `finally` ngoài vẫn có cơ hội đóng `outer`. Với nhiều tài nguyên hơn, một *disposal stack* hoặc cơ chế quản lý phạm vi có thể tránh lồng nhau quá sâu.

Trong JavaScript hiện đại có cú pháp quản lý tài nguyên theo phạm vi như `using` và `await using` với giao thức `Symbol.dispose` / `Symbol.asyncDispose`, nhưng **mức hỗ trợ còn phụ thuộc runtime, trình biên dịch, target và thư viện**. `try/finally` vẫn là nền tảng dễ hiểu và áp dụng rộng.

## 12. Garbage collection không thay thế cleanup có chủ đích

**Garbage collection (GC)** giải phóng bộ nhớ của đối tượng khi bộ thu gom quyết định nó không còn được truy cập. GC không phải cam kết rằng handle của tệp, socket, cursor hoặc lock sẽ được đóng vào đúng lúc ứng dụng cần.

Ví dụ:

~~~ts
declare const openCursor: () => Cursor;

const abandoned = scan(openCursor);
abandoned.next(); // Có thể mở tài nguyên và tạm dừng sau yield.

// Không đọc hết, không gọi return(), không giải phóng tường minh.
// Không thể dựa vào thời điểm GC để đóng tài nguyên đúng hạn.
~~~

`FinalizationRegistry` hoặc cơ chế destructor phụ thuộc GC, nếu có, cũng không phải nền tảng cho việc đóng tài nguyên đúng thời điểm: callback dọn dẹp không có bảo đảm chạy sớm, thậm chí có thể không chạy trước khi tiến trình kết thúc. Với **giao dịch, lock, kết nối và giới hạn file descriptor**, ưu tiên cleanup có phạm vi và bảo đảm rõ ràng.

Nếu API trao quyền sở hữu tài nguyên cho người gọi, tài liệu cần xác định:

- Người gọi phải duyệt hết, gọi `return()`, `close()` hay `dispose()`?
- Việc đóng là đồng bộ hay cần `await`?
- Khi hủy giữa một I/O, phương thức nào làm thao tác đang chờ thoát?
- Đóng có được phép gọi lặp và có ảnh hưởng đến những iterator chia sẻ nguồn không?

## 13. Tái sử dụng, chia sẻ và cache luồng lười

Một **iterable** có thể tạo iterator mới cho mỗi lần duyệt, còn một **iterator** có trạng thái tiến trình và thường chỉ đi tới phía trước.

~~~ts
function* numbers(): Generator<number> {
  yield 1;
  yield 2;
}

const oneShot = numbers();
console.log([...oneShot]); // [1, 2]
console.log([...oneShot]); // []

const reusable = { [Symbol.iterator]: numbers };
console.log([...reusable]); // [1, 2]
console.log([...reusable]); // [1, 2]
~~~

Với nguồn có tài nguyên, câu hỏi về **nhiều người tiêu thụ** trở nên quan trọng hơn:

- Nếu hai người cùng gọi `next()` trên **một iterator**, họ thường cùng tiêu thụ một trạng thái duy nhất; một người có thể lấy phần tử mà người kia đang chờ.
- Nếu mỗi lần duyệt tạo **iterator mới**, có thể mỗi lần cần một tệp/connection/cursor riêng. Phải tính đến giới hạn tài nguyên và chính sách đóng của từng lượt.
- Nếu một wrapper **cache kết quả**, cache có thể giữ tham chiếu đến tài nguyên hoặc giữ giá trị lấy từ nguồn. Cần phân biệt cache **dữ liệu đã tách khỏi tài nguyên** với cache một iterator còn sống.
- Nếu một người gọi `return()` trên nguồn dùng chung, những người khác có thể mất nguồn. Khi đó cần một cơ chế sở hữu tập trung, đếm tham chiếu hoặc thiết kế *multicast* có chính sách dừng riêng.

Không nên giả định phép biến đổi lười có thể tự do lặp lại như một hàm thuần trên danh sách bất biến. Với I/O, lần duyệt sau có thể đọc dữ liệu khác; nguồn có thể đã bị đóng; hoặc một stream có thể chỉ hỗ trợ duyệt một lần.

## 14. Chọn giữa API callback và API luồng lười

| Tiêu chí | API callback có phạm vi tài nguyên | API trả luồng lười sở hữu tài nguyên |
|---|---|---|
| Dạng quen thuộc | `withResource(open, use, close)` | `scan(openCursor)` hoặc `readMessages()` |
| Ai quyết định thời gian sử dụng? | Callback và hàm bao phạm vi | Người gọi yêu cầu phần tử và đóng luồng |
| Lợi thế | Dễ biết khi nào tài nguyên được đóng | Chỉ đọc dữ liệu cần dùng; hợp thành filter/take |
| Rủi ro điển hình | Callback trả iterator còn phụ thuộc tài nguyên sau khi callback kết thúc | Người gọi bỏ iterator khi chưa duyệt hết |
| Khi hủy | Hủy công việc trong `use`, sau đó nhánh `finally` đóng | Cần cả hủy thao tác đang chờ và giao thức đóng iterator |
| Phù hợp | Truy vấn ngắn, transaction, cập nhật có điểm hoàn tất rõ | Đọc luồng lớn, streaming, tiêu thụ từng phần |

API callback là lựa chọn tốt nếu công việc cần tài nguyên có **phạm vi ngắn và dễ xác định**. API luồng lười hữu ích khi tiết kiệm bộ nhớ và xử lý dần là quan trọng, nhưng đặt thêm nghĩa vụ về việc kết thúc và hủy lên người tiêu thụ.

**Đánh đổi về thiết kế:** Càng cho phép người gọi trì hoãn, chia nhỏ, hủy hoặc truyền luồng qua nhiều tầng, giao thức sở hữu và cleanup càng phải rõ. Tính lười giúp giảm lượng tính toán chưa cần thiết, nhưng không làm chi phí giữ tài nguyên biến mất.

## 15. Kiểm tra vòng đời tài nguyên bằng phép thử có quan sát

Để kiểm tra giải phóng tài nguyên, có thể tạo một cursor giả ghi lại các sự kiện mở/đóng:

~~~ts
function trackedCursor(
  values: readonly string[],
  events: string[]
): Cursor {
  events.push("open");
  let index = 0;
  let closed = false;

  return {
    read() {
      if (closed) throw new Error("Đọc sau khi đóng");
      return index < values.length ? values[index++] : null;
    },
    close() {
      if (!closed) {
        closed = true;
        events.push("close");
      }
    }
  };
}

const events: string[] = [];
const source = scan(() => trackedCursor(["a", "b"], events));

console.assert(events.length === 0); // Lazy: chưa mở.
console.assert(source.next().value === "a");
console.assert(events.join(",") === "open");

source.return(undefined); // Đóng sớm.
console.assert(events.join(",") === "open,close");
~~~

Ta có thể thay thế nguồn bằng cursor giả ném lỗi ở lần đọc thứ hai để xác nhận `finally` vẫn gọi `close()`. Với async generator, thay `close()` bằng promise có quan sát và kiểm tra rằng lời gọi `return()` được **await** trước khi khẳng định quá trình đóng đã hoàn tất.

Một ma trận kiểm thử nên bao phủ:

| Kịch bản | Điều nên xác minh |
|---|---|
| Chỉ tạo generator, chưa `next()` | Không có tài nguyên bị mở sớm |
| Duyệt đến hết | Tài nguyên được đóng |
| `break` hoặc `return()` | Đóng dù không đọc hết |
| Lỗi khi đọc | Đóng rồi báo lỗi |
| Lỗi tại callback xử lý | Vòng lặp yêu cầu đóng iterator |
| Abort trước khi mở | Không mở tài nguyên nếu không cần |
| Abort trong lúc `read()` chờ | Thao tác I/O có thể thoát và cleanup thực sự hoàn tất |
| `close()` báo lỗi | Lỗi cleanup được báo theo chính sách |
| Hai người dùng chung một nguồn | Không đóng nhầm hoặc cùng tiêu thụ trái hợp đồng |
| Consumer chỉ gọi `next()` rồi bỏ | Tài liệu/API có cách đóng tường minh, không giả định GC xử lý |

## 16. Bài tập vận dụng

**Bài 1 — Phân tích vòng đời.** Có một generator mở cursor trong thân generator, dùng `try/finally` để đóng, và `yield` 100 phần tử. Người gọi chạy `for...of` nhưng `break` sau phần tử thứ ba. Tài nguyên có được yêu cầu đóng không? Trường hợp người gọi tự gọi `next()` ba lần rồi bỏ đó khác thế nào?

**Bài 2 — Tìm lỗi.** Xét:

~~~ts
function makeStream(open: () => Cursor) {
  const cursor = open();
  return (function* () {
    try {
      yield cursor.read();
    } finally {
      cursor.close();
    }
  })();
}
~~~

Nếu người gọi chỉ lấy iterator rồi không chạy, điều gì xảy ra? Chỉnh vị trí `open()` để tránh mở tài nguyên không cần thiết.

**Bài 3 — Async cleanup.** Vì sao đoạn sau có nguy cơ sai dù trông có `finally`?

~~~ts
async function process(cursor: AsyncCursor): Promise<void> {
  try {
    await cursor.read();
  } finally {
    cursor.close(); // Không await.
  }
}
~~~

**Bài 4 — Hủy và timeout.** Một hàm `cursor.read()` không nhận `AbortSignal` và có thể chờ mãi. Người gọi gọi `controller.abort()` rồi `iterator.return()`. Có thể kết luận chắc chắn tài nguyên đóng ngay không? Hãy đề xuất hợp đồng hủy tốt hơn.

**Bài 5 — Vấn đề phạm vi.** Tại sao `withResource` ở mục 10 không nên trả ra một iterator lười còn dùng tài nguyên? Có hai cách thiết kế API để giải quyết vấn đề nào?

**Bài 6 — Lỗi kép.** Nếu `use()` ném lỗi A và `release()` ném lỗi B, nên ghi nhận và trình bày lỗi thế nào để người vận hành không mất thông tin?

### Gợi ý đáp án

1. `for...of` có cơ chế gọi `return()` khi `break`, nên với generator đang hoạt động, khối `finally` chạy và đóng. Gọi `next()` ba lần rồi bỏ không có tín hiệu đóng rõ ràng, vì vậy tài nguyên có thể còn mở.
2. `open()` chạy ngay khi gọi `makeStream`, nhưng generator có thể không chạy nên `finally` không được gọi. Chuyển `const cursor = open()` vào **thân hàm generator**, đặt trước khối `try` và đóng trong `finally`.
3. `close()` là bất đồng bộ; không `await` có thể khiến `process()` hoàn tất trong khi tài nguyên chưa đóng, đồng thời lỗi đóng có thể bị bỏ qua. Sửa thành `await cursor.close()`.
4. Không. `abort()` chỉ phát tín hiệu, và `return()` có thể phải chờ `next()` đang thực thi. Cần driver hỗ trợ `read(signal)` hoặc một cách ngắt I/O độc lập, đồng thời chờ kết quả cleanup và xác định timeout.
5. Vì `withResource` đóng tài nguyên khi callback trả về, trước khi luồng lười được duyệt. Có thể (a) tiêu thụ mọi dữ liệu trong callback rồi chỉ trả **giá trị đã tách khỏi tài nguyên**, hoặc (b) cho generator tự quản lý acquire/release và yêu cầu consumer đóng luồng.
6. Ghi nhận cả **A là lỗi xử lý** và **B là lỗi cleanup** bằng cấu trúc lỗi tổng hợp hoặc cơ chế telemetry có liên kết, theo chính sách được xác định trước; không âm thầm nuốt mất lỗi tài nguyên.

## 17. Checklist thiết kế trước khi đưa vào hệ thống

1. **Acquisition:** Tài nguyên được mở khi pipeline được tạo hay khi lần đầu thật sự cần dữ liệu? Ai chịu trách nhiệm nếu mở thất bại giữa chừng?
2. **Ownership:** Ai sở hữu và có quyền đóng tài nguyên? Luồng có thể được chia sẻ hoặc tiêu thụ nhiều lần không?
3. **Completion:** Khi đọc hết, `finally` hay cơ chế tương đương có chạy và được chờ không?
4. **Early exit:** `take`, `break`, ngoại lệ và các toán tử trung gian có truyền yêu cầu đóng về tận nguồn không?
5. **Cancellation:** Tín hiệu hủy có ngắt được `read()` đang chờ hay chỉ được kiểm tra sau lần đọc tiếp theo?
6. **Cleanup failure:** Lỗi giải phóng có được phát hiện, ghi nhận và xử lý mà không làm mất thông tin lỗi ban đầu không?
7. **Scope:** Có giá trị lazy nào thoát khỏi phạm vi tài nguyên mà vẫn cần tiếp tục dùng tài nguyên ấy không?
8. **Verification:** Đã kiểm tra đường duyệt hết, dừng sớm, lỗi, hủy và bỏ rơi với nguồn giả có theo dõi open/close chưa?

Khi làm việc với tính lười, **một kết quả chưa được tính hết không đồng nghĩa tài nguyên chưa được dùng**, và **việc không còn cần dữ liệu không tự động làm tài nguyên được giải phóng**. Thiết kế vững chắc phải gắn quyền sử dụng luồng với một đường kết thúc rõ ràng, ưu tiên `try/finally` hoặc *bracket* để đóng có chủ đích, và dùng cơ chế hủy có thể tác động tới I/O thật sự. Khi đó, lợi ích hợp thành và xử lý theo nhu cầu của lập trình hàm mới đi cùng với khả năng quản lý tài nguyên đáng tin cậy.
