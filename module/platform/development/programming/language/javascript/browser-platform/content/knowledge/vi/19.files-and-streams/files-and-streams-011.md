# Hủy luồng, giải phóng reader và xử lý lỗi giữa luồng

> **Trọng tâm bài học:** Phân biệt ý định dừng của ứng dụng, việc bỏ phần dữ liệu chưa đọc và việc trả khóa của reader. **Nguyên tắc cốt lõi:** Một chủ sở hữu theo dõi toàn bộ vòng đời, chờ kết quả dọn dẹp, giữ lỗi gốc riêng và chỉ công bố dữ liệu theo trạng thái đã chốt.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt đọc hết tự nhiên, cancel, release và lỗi bằng trạng thái, khóa và số lần gọi cleanup trong fixture.
- Thiết kế vòng đọc có đúng một chủ reader, gỡ listener và trả khóa trên mọi đường đã nhận sở hữu.
- Nối AbortSignal vào pending read và xử lý cả tín hiệu đã hủy trước khi bắt đầu.
- Giữ riêng lỗi nguồn hoặc consumer với lỗi cleanup, không công bố mảng chưa hợp lệ như kết quả đầy đủ.
- Kiểm chứng chính sách phân xử abort, giới hạn xem trước và kết thúc tự nhiên bằng checkpoint có kiểm soát.
- Phân tách bằng chứng Node/fixture khỏi việc kiểm thử trình duyệt, thiết bị nhập và nguồn I/O thật.

## 1. Một nút Dừng có ba trách nhiệm khác nhau

Một màn hình đọc dữ liệu theo luồng không chỉ cần vòng lặp `read()`. Nó cần trả lời: ai đang giữ quyền đọc, ai quyết định không nhận thêm dữ liệu, và ai hoàn tất việc dọn dẹp nguồn? Nếu ba câu hỏi bị gộp thành một lệnh `releaseLock()`, giao diện có thể đã báo dừng nhưng nguồn vẫn hoạt động.

Trong module `JAVASCRIPT_BROWSER_PLATFORM`, luồng có thể nối với giao diện DOM, tác vụ đọc dữ liệu hoặc phần xử lý nền. Bài này chỉ dùng ba bản ghi cố định trong bộ nhớ để học vòng đời. Không có Fetch, truy cập mạng, tệp thật của người dùng hay thao tác ghi dữ liệu ra hệ thống. Những nguyên tắc sở hữu vẫn hữu ích khi sau này tích hợp nguồn khác, nhưng hiệu quả dừng I/O phải được kiểm chứng riêng cho nguồn đó.

Tình huống xuyên suốt: một trang xem trước danh mục học tập. Người dùng có thể đọc hết ba mục, chỉ xem hai mục, dừng khi đang chờ, hoặc gặp lỗi ở mục thứ hai. Trang phải kết thúc rõ ràng, không để khóa bị giữ, không công bố kết quả lỗi thành thành công và không đánh mất lỗi ban đầu chỉ vì bước dọn dẹp cũng thất bại.

Đọc bài này theo thứ tự: phân biệt các khái niệm, xem hợp đồng của hàm đọc, chạy fixture bằng từng nút, rồi đối chiếu các ca kiểm tra. Những mảnh mã minh họa ngoài demo được ghi rõ phạm vi, không phải các đoạn phải nối tùy ý vào cùng một hàm.

## 2. Bốn khái niệm không thay thế cho nhau

| Khái niệm | Bên quyết định | Câu hỏi nó giải quyết trong bài |
| --- | --- | --- |
| Đọc hết tự nhiên | Nguồn kết thúc và consumer nhận `done` | Đã nhận đủ toàn bộ dữ liệu chưa? |
| Cancel readable | Consumer không muốn phần còn lại | Có bỏ phần chưa đọc và yêu cầu nguồn dọn dẹp không? |
| Release reader | Chủ reader trả quyền sở hữu | Reader này còn giữ khóa độc quyền không? |
| Error | Nguồn hoặc xử lý gặp lỗi | Vì sao công việc không tạo được kết quả hợp lệ? |

`AbortController` là đường truyền yêu cầu dừng của ứng dụng, không phải reader và cũng không phải phương thức tự động gắn vào mọi luồng. Với vòng đọc thủ công trong bài, ta viết cầu nối từ sự kiện abort sang `reader.cancel()`. `AbortSignal.reason` mang lý do; `throwIfAborted()` ném lý do đó khi tín hiệu đã bị hủy. Xem [DOM Standard, AbortSignal](https://dom.spec.whatwg.org/#interface-abortsignal).

Theo hợp đồng reader của chuẩn Streams: `getReader()` khóa luồng; khi đang giữ reader, hủy qua `reader.cancel()`, không qua `stream.cancel()`. Release không hủy nguồn. Release trong lúc có yêu cầu đọc chờ làm các promise đọc đó bị từ chối bằng `TypeError`; phần chưa đọc còn lại có thể được reader mới đọc. Cancel bỏ phần chưa đọc; promise cancel phản ánh cả kết quả dọn dẹp nguồn. Xem [Streams Standard, readable streams và default reader](https://streams.spec.whatwg.org/#default-reader-release-lock).

### 2.1. Đóng luồng không đồng nghĩa đã nhận đủ dữ liệu

Trong mô hình ứng dụng này, `complete` chỉ được tạo khi vòng đọc quan sát kết thúc tự nhiên mà không có yêu cầu dừng trước đó. `limited` nghĩa là đủ số mục xem trước đã thỏa thuận, không phải đã đọc toàn bộ nguồn. `cancelled` nghĩa là yêu cầu dừng đã được chấp nhận theo chính sách của tác vụ. `error` nghĩa là không thể công bố kết quả của tác vụ.

Đây là các trạng thái **ứng dụng tự định nghĩa**. Không có thuộc tính chuẩn `stream.status === "cancelled"`. `stream.locked` cũng chỉ nói về khóa, không nói bài toán đã thành công, thất bại hay nguồn đã dọn xong.

Nếu reader đang chờ và bị cancel, lần đọc có thể kết thúc với `done: true`. Vì vậy chương trình cần nhớ nguyên nhân dừng riêng; không được suy luận mọi `done: true` đều là hoàn tất nghiệp vụ.

### 2.2. Ba thao tác thường bị viết sai

Mảnh sau là phản ví dụ, **không chạy như cách triển khai chính**:

```js
// SAI về ý định: trả khóa không có nghĩa là hủy phần đọc còn lại.
async function stopByReleasingOnly(stream) {
  const reader = stream.getReader();
  try {
    return await reader.read();
  } finally {
    reader.releaseLock();
  }
}
```

Hàm này đọc tối đa một chunk rồi bàn giao luồng còn lại. Nó có thể phù hợp với giao thức bàn giao quyền sở hữu được thiết kế rõ ràng. Nó không phải một hàm “đọc một mục rồi giải phóng nguồn”. Đổi tên hàm không thay đổi hành vi.

Phản ví dụ thứ hai là gọi `stream.cancel()` trong khi chính mình giữ reader. Khi đó lệnh hủy trên stream bị từ chối vì khóa. Đừng xử lý bằng cách release trước rồi tranh lại stream với thành phần khác. Chủ reader đã có đúng công cụ: `reader.cancel(reason)`.

Phản ví dụ thứ ba là `catch` rồi tiếp tục dùng biến `rows` như kết quả hoàn chỉnh. Một mảng có hai mục không cho biết nguồn thực sự có hai mục hay mục thứ ba đã lỗi. Trạng thái hoàn tất phải đi kèm dữ liệu, không suy ra chỉ từ độ dài.

## 3. Hợp đồng sở hữu trước khi viết vòng lặp

Demo đặt ra hợp đồng nhỏ, có thể kiểm tra được:

1. Mỗi lần chạy tạo một stream mới và một controller yêu cầu dừng mới.
2. Hàm `consumeOwned` lấy đúng một reader và tự trả khóa trong `finally`.
3. Không có thành phần khác được đọc, cancel hoặc release reader đó.
4. Callback xử lý bản ghi và callback tiến độ là đồng bộ, nhỏ, không có tác dụng phụ ngoài phạm vi demo.
5. Mỗi chunk là **một chuỗi JSON hoàn chỉnh**, không phải các đoạn byte bất kỳ. Không dùng ví dụ này để giả định ranh giới chunk của mạng hay tệp là ranh giới bản ghi.
6. Fixture chỉ có ba chuỗi ngắn; giới hạn xem trước là số nguyên từ 1 đến 4.
7. Hủy và lỗi không công bố các hàng đã tích lũy. `limited` được công bố như một bản xem trước có nhãn riêng.
8. Lỗi xử lý chính và lỗi dọn dẹp được giữ ở hai ô riêng biệt.

Không truyền một stream “mượn tạm” vào hàm có hợp đồng sở hữu rồi bất ngờ cancel nó. Nếu cần đọc một phần và bàn giao tiếp, hãy viết API bàn giao riêng, mô tả rõ ai nhận lại luồng và dữ liệu nào đã bị tiêu thụ.

### 3.1. Mô hình trạng thái ứng dụng

```mermaid
flowchart TD
  A[Kiểm tra giới hạn] --> B[Lấy một reader]
  B --> C[Gắn cầu nối AbortSignal]
  C --> D{Đã có yêu cầu dừng?}
  D -- Chưa --> E[Chờ reader.read]
  E --> F{Nguồn lỗi?}
  F -- Có --> G[Ghi lỗi chính của nguồn]
  F -- Không --> H{Có yêu cầu dừng?}
  H -- Có --> J[Giữ loại dừng đầu tiên]
  H -- Không --> I{done?}
  I -- Có --> K[complete]
  I -- Không --> L[Parse và kiểm tra bản ghi]
  L --> M{Đủ giới hạn?}
  M -- Không --> E
  M -- Có --> N[limited và cancel một lần]
  L -- Lỗi xử lý --> O[error và cancel một lần]
  D -- Có --> J
  J --> P[Chờ kết quả cleanup]
  N --> P
  O --> P
  G --> P
  K --> P
  P --> Q[Gỡ listener và release reader]
  Q --> R[Trả kết quả có trạng thái]
```

Sơ đồ thể hiện logic ứng dụng, không phải sơ đồ nội bộ của chuẩn. Sau lỗi đọc từ nguồn, hàm không cố “hủy cho chắc” một stream đã lỗi. Sau lỗi parse của consumer, nguồn có thể vẫn đọc được, nên hàm yêu cầu cancel phần còn lại.

### 3.2. Quy tắc phân xử cuộc đua nhỏ

Không cố đoán thứ tự bằng khoảng chờ 10 ms. Demo sử dụng quy tắc: nếu tín hiệu dừng đã được quan sát trước khi continuation của `await reader.read()` xử lý kết quả, không nhận thêm chunk đó vào kết quả ứng dụng. Khi đã quan sát `done` tự nhiên và kết thúc vòng đọc, tín hiệu đến sau không đổi kết quả đã chốt.

Giới hạn xem trước cũng là một quyết định dừng. Nếu đã chọn `limited`, yêu cầu abort đến sau trong lúc chờ cleanup không đổi nó thành `cancelled`. Trạng thái đầu tiên được chọn bởi đường dừng thắng; một lỗi xử lý thực sự vẫn được ghi là lỗi.

Một hệ thống khác có thể chọn chính sách khác. Điều quan trọng là có quy tắc công khai và kiểm tra đúng quy tắc, thay vì để nhãn giao diện phụ thuộc vào thời điểm một promise tình cờ chạy xong.

## 4. Sản phẩm mẫu: demo hoàn chỉnh điều khiển từng chunk, không có timer

Lưu **toàn bộ** khối HTML dưới đây thành một trang thử nghiệm riêng rồi mở bằng trình duyệt có các API Web Streams và AbortController. Trang không có tài nguyên ngoài, không đọc tệp, không gửi yêu cầu mạng. Ba chuỗi chỉ tồn tại trong bộ nhớ của trang.

Chọn chế độ, bấm **Bắt đầu**, rồi dùng **Cấp một mục** để quan sát từng bước. **Kết thúc nguồn** đóng tự nhiên sau các mục đã cấp; nó không tự tạo các mục còn thiếu. Muốn nhận đủ ba mục, cấp ba lần rồi kết thúc. Bấm **Dừng** ngay sau bắt đầu để thử hủy khi `read()` đang chờ. Bấm **Gây lỗi nguồn** sau một mục để thử lỗi giữa luồng.

Ở chế độ lỗi parse, mục thứ hai là JSON hợp lệ nhưng sai cấu trúc. Ở chế độ lỗi cleanup, callback cancel của fixture trả về promise bị từ chối có kiểm soát. Hai trường hợp này không phải dữ liệu tấn công và không truy cập tài nguyên thật.

```html
<!doctype html>
<html lang="vi">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Vòng đời reader: fixture ngoại tuyến</title>
<style>
  body { font: 1rem/1.6 system-ui; max-width: 60rem; margin: 2rem auto; padding: 1rem; }
  button, select { font: inherit; margin: .3rem; padding: .45rem; }
  pre { white-space: pre-wrap; overflow-wrap: anywhere; background: #f2f3f5; padding: 1rem; }
  :focus-visible { outline: 3px solid #165dcc; outline-offset: 3px; }
</style>
<main>
  <h1>Vòng đời reader</h1>
  <p>Fixture cố định, tối đa ba mục. Không mạng, không tệp thật.</p>
  <label for="mode">Chế độ</label>
  <select id="mode">
    <option value="normal">Đọc bình thường</option>
    <option value="limited">Chỉ xem hai mục</option>
    <option value="parse-error">Mục thứ hai sai cấu trúc</option>
    <option value="cleanup-error">Dọn dẹp khi hủy bị lỗi</option>
  </select>
  <div>
    <button id="start" type="button">Bắt đầu</button>
    <button id="next" type="button" disabled>Cấp một mục</button>
    <button id="close" type="button" disabled>Kết thúc nguồn</button>
    <button id="fail" type="button" disabled>Gây lỗi nguồn</button>
    <button id="stop" type="button" disabled>Dừng</button>
    <button id="checks" type="button">Kiểm tra fixture</button>
  </div>
  <p id="status" role="status" aria-live="polite">Chưa chạy.</p>
  <h2>Kết quả đã chốt</h2>
  <pre id="output">[]</pre>
  <h2>Chẩn đoán</h2>
  <pre id="diagnostics">Không có.</pre>
</main>
<script>
"use strict";

function createFixture({ badSecond = false, cancelFails = false } = {}) {
  const chunks = [
    '{"id":1,"label":"Mục A"}',
    badSecond ? '{"id":2,"label":17}' : '{"id":2,"label":"Mục B"}',
    '{"id":3,"label":"Mục C"}'
  ];
  const cleanupFailure = new Error("FIXTURE_CLEANUP_FAILURE");
  const stats = { sent: 0, cancelCalls: 0, reason: undefined, open: true };
  let controller;
  const stream = new ReadableStream({
    start(value) { controller = value; },
    cancel(reason) {
      stats.cancelCalls += 1;
      stats.reason = reason;
      stats.open = false;
      // Mô phỏng nguồn đã ngừng cấp thêm nhưng báo lỗi dọn dẹp.
      if (cancelFails) return Promise.reject(cleanupFailure);
    }
  }, { highWaterMark: 0 });
  return {
    stream,
    stats,
    cleanupFailure,
    push() {
      if (!stats.open || stats.sent === chunks.length) return false;
      controller.enqueue(chunks[stats.sent]);
      stats.sent += 1;
      return true;
    },
    finish() {
      if (!stats.open) return false;
      stats.open = false;
      controller.close();
      return true;
    },
    fail(error) {
      if (!stats.open) return false;
      stats.open = false;
      controller.error(error);
      return true;
    }
  };
}

function parseRecord(text) {
  const value = JSON.parse(text);
  if (value === null || typeof value !== "object" || Array.isArray(value) ||
      !Number.isInteger(value.id) || value.id < 1 || value.id > 3 ||
      typeof value.label !== "string" || value.label.length > 20) {
    throw new TypeError("FIXTURE_RECORD_INVALID");
  }
  return { id: value.id, label: value.label };
}

async function consumeOwned(stream, {
  signal,
  limit = 4,
  parse = parseRecord,
  onProgress = () => {}
} = {}) {
  if (!Number.isInteger(limit) || limit < 1 || limit > 4) {
    throw new RangeError("limit phải là số nguyên từ 1 đến 4");
  }
  // getReader có thể ném trước khi hàm đã sở hữu bất kỳ reader nào.
  const reader = stream.getReader();
  const rows = [];
  let status = "error";
  let primaryError;
  let cleanupError;
  let stopKind;
  let stopReason;
  let cancelTask;
  let naturalEnd = false;
  let sourceFailed = false;
  let readCount = 0;
  let released = false;

  function requestStop(kind, reason) {
    if (stopKind !== undefined || naturalEnd || sourceFailed) return;
    stopKind = kind;
    stopReason = reason;
    // Gắn cả fulfillment và rejection ngay khi tạo promise.
    // cancelTask luôn fulfilled bằng một bản ghi kết quả cleanup.
    cancelTask = reader.cancel(reason).then(
      () => ({ ok: true }),
      error => ({ ok: false, error })
    );
  }
  const onAbort = () => requestStop("cancelled", signal.reason);

  try {
    signal?.addEventListener("abort", onAbort, { once: true });
    // once không tự phát lại sự kiện đã xảy ra trước khi gắn listener.
    if (signal?.aborted) onAbort();
    while (stopKind === undefined) {
      let packet;
      try {
        readCount += 1;
        packet = await reader.read();
      } catch (error) {
        sourceFailed = true;
        throw error;
      }
      if (stopKind !== undefined) break;
      if (packet.done) {
        naturalEnd = true;
        status = "complete";
        break;
      }
      // parse và onProgress là callback đồng bộ theo hợp đồng bài này.
      rows.push(parse(packet.value));
      onProgress(rows.length);
      if (rows.length >= limit) requestStop("limited", "preview-limit");
    }
    if (stopKind !== undefined) status = stopKind;
  } catch (error) {
    primaryError = error;
    status = "error";
    // Nguồn đã lỗi thì không cần gọi cancel để thử sửa lỗi nguồn.
    if (!sourceFailed) requestStop("error", error);
  } finally {
    signal?.removeEventListener("abort", onAbort);
    if (cancelTask !== undefined) {
      const cleanup = await cancelTask;
      if (!cleanup.ok) cleanupError = cleanup.error;
    }
    reader.releaseLock();
    released = true;
  }
  return {
    status,
    rows: status === "complete" || status === "limited" ? rows : [],
    processedCount: rows.length,
    readCount,
    primaryError,
    cleanupError,
    stopReason,
    cancelRequested: cancelTask !== undefined,
    released
  };
}

function describeReason(value) {
  if (value === undefined) return null;
  if (value instanceof Error || value instanceof DOMException) {
    return { name: value.name, message: value.message };
  }
  // Demo chỉ dùng lý do là chuỗi hoặc Error/DOMException cố định.
  return String(value);
}

async function runChecks() {
  let passed = 0;
  const assert = (condition, message) => {
    if (!condition) throw new Error("Kiểm tra thất bại: " + message);
    passed += 1;
  };
  const finishAll = fixture => {
    fixture.push(); fixture.push(); fixture.push(); fixture.finish();
  };
  {
    const f = createFixture();
    const p = consumeOwned(f.stream);
    finishAll(f);
    const r = await p;
    assert(r.status === "complete", "đọc hết tự nhiên");
    assert(r.rows.length === 3 && r.processedCount === 3, "đủ ba hàng");
    assert(r.readCount === 4, "có lần đọc done cuối");
    assert(f.stats.cancelCalls === 0, "đọc hết không cancel");
    assert(r.released && !f.stream.locked, "trả khóa sau complete");
  }
  {
    const f = createFixture();
    const p = consumeOwned(f.stream, { limit: 2 });
    finishAll(f);
    const r = await p;
    assert(r.status === "limited", "xem trước có nhãn limited");
    assert(r.rows.length === 2 && r.readCount === 2, "dừng đúng hai hàng");
    assert(f.stats.cancelCalls === 1, "cancel phần còn lại một lần");
    assert(f.stats.reason === "preview-limit", "lý do giới hạn");
    assert(!f.stream.locked && r.released, "trả khóa sau limited");
  }
  {
    const f = createFixture();
    const a = new AbortController();
    const reason = new DOMException("Dừng fixture", "AbortError");
    const p = consumeOwned(f.stream, { signal: a.signal });
    a.abort(reason);
    const r = await p;
    assert(r.status === "cancelled", "hủy pending read");
    assert(r.readCount === 1 && r.processedCount === 0, "không nhận hàng sau hủy");
    assert(r.stopReason === reason && f.stats.reason === reason, "giữ lý do gốc");
    assert(f.stats.cancelCalls === 1 && !f.stats.open, "nguồn ngừng cấp fixture");
    assert(r.rows.length === 0 && !f.stream.locked, "không công bố dữ liệu hủy");
    a.abort(new Error("bỏ qua lần hai"));
    assert(f.stats.cancelCalls === 1, "abort lần hai không cancel lại");
  }
  {
    const f = createFixture({ badSecond: true });
    const p = consumeOwned(f.stream);
    finishAll(f);
    const r = await p;
    assert(r.status === "error", "lỗi cấu trúc là lỗi ứng dụng");
    assert(r.primaryError instanceof TypeError, "giữ TypeError xử lý");
    assert(r.processedCount === 1 && r.rows.length === 0, "bỏ kết quả chưa đủ");
    assert(f.stats.cancelCalls === 1, "consumer lỗi thì cancel nguồn");
    assert(r.cleanupError === undefined && !f.stream.locked, "cleanup và release");
  }
  {
    const f = createFixture();
    let accepted;
    const firstAccepted = new Promise(resolve => { accepted = resolve; });
    const p = consumeOwned(f.stream, { onProgress: () => accepted() });
    f.push();
    await firstAccepted;
    const failure = new Error("FIXTURE_SOURCE_FAILURE");
    f.fail(failure);
    const r = await p;
    assert(r.status === "error" && r.primaryError === failure, "lỗi nguồn gốc");
    assert(r.processedCount === 1 && r.rows.length === 0, "không publish prefix lỗi");
    assert(!r.cancelRequested && f.stats.cancelCalls === 0, "không cancel nguồn đã lỗi");
    assert(r.cleanupError === undefined && !f.stream.locked, "release khi nguồn lỗi");
  }
  {
    const f = createFixture({ cancelFails: true });
    const a = new AbortController();
    const p = consumeOwned(f.stream, { signal: a.signal });
    a.abort("user-stop");
    const r = await p;
    assert(r.status === "cancelled", "cleanup lỗi không đổi lý do dừng");
    assert(r.primaryError === undefined, "không bịa lỗi xử lý chính");
    assert(r.cleanupError === f.cleanupFailure, "ghi lỗi cleanup riêng");
    assert(f.stats.cancelCalls === 1 && !f.stream.locked, "release sau cleanup reject");
  }
  {
    const f = createFixture({ badSecond: true, cancelFails: true });
    const p = consumeOwned(f.stream);
    finishAll(f);
    const r = await p;
    assert(r.status === "error" && r.primaryError instanceof TypeError, "không che lỗi parse");
    assert(r.cleanupError === f.cleanupFailure, "giữ cả lỗi dọn dẹp");
    assert(r.rows.length === 0 && !f.stream.locked, "không publish và đã release");
  }
  {
    const f = createFixture();
    const a = new AbortController();
    a.abort("already-stopped");
    const r = await consumeOwned(f.stream, { signal: a.signal });
    assert(r.status === "cancelled" && r.readCount === 0, "signal hủy sẵn");
    assert(f.stats.cancelCalls === 1 && r.released, "vẫn cleanup stream đã nhận sở hữu");
    assert(!f.stream.locked && r.rows.length === 0, "không giữ khóa pre-abort");
  }
  {
    const f = createFixture();
    const owner = f.stream.getReader();
    let rejected = false;
    try { await consumeOwned(f.stream); }
    catch (error) { rejected = error instanceof TypeError; }
    assert(rejected, "không giành reader đang có chủ");
    assert(f.stream.locked && f.stats.cancelCalls === 0, "không dọn hộ chủ khác");
    owner.releaseLock();
    await f.stream.cancel("test-owner-finished");
  }
  {
    const f = createFixture();
    const first = f.stream.getReader();
    // Gắn handler trước release, không để pending rejection bị bỏ quên.
    const rejectedRead = first.read().then(
      () => false,
      error => error instanceof TypeError
    );
    first.releaseLock();
    assert(await rejectedRead, "release làm pending read bị TypeError");
    assert(f.stats.cancelCalls === 0, "release không gọi source cancel");
    const second = f.stream.getReader();
    const next = second.read();
    f.push();
    const chunk = await next;
    assert(!chunk.done && parseRecord(chunk.value).id === 1, "reader mới đọc tiếp");
    f.finish();
    assert((await second.read()).done, "reader mới quan sát kết thúc");
    second.releaseLock();
    assert(!f.stream.locked, "trả khóa sau bàn giao thử nghiệm");
  }
  {
    let finishCleanup;
    let cancelSettled = false;
    const gate = new Promise(resolve => { finishCleanup = resolve; });
    const stream = new ReadableStream({ cancel() { return gate; } });
    const reader = stream.getReader();
    const pending = reader.read();
    const cancelled = reader.cancel("gate").then(() => { cancelSettled = true; });
    assert((await pending).done, "read đóng trước khi cleanup hoàn tất");
    assert(!cancelSettled, "chưa được báo cleanup đã xong");
    finishCleanup();
    await cancelled;
    assert(cancelSettled, "await cancel quan sát cleanup hoàn tất");
    reader.releaseLock();
    assert(!stream.locked, "release sau cleanup gate");
  }
  {
    const f = createFixture();
    f.push(); f.push();
    const failure = new Error("FIXTURE_QUEUED_FAILURE");
    f.fail(failure);
    const r = await consumeOwned(f.stream);
    assert(r.primaryError === failure, "lỗi nguồn không phát lại queue cũ");
    assert(r.processedCount === 0 && r.rows.length === 0, "không nhận queue đã lỗi");
    assert(f.stats.cancelCalls === 0 && r.released, "không cancel thừa");
  }
  {
    const f = createFixture();
    const a = new AbortController();
    const p = consumeOwned(f.stream, { signal: a.signal });
    finishAll(f);
    const r = await p;
    a.abort("too-late");
    assert(r.status === "complete", "abort sau kết quả không sửa lịch sử");
    assert(f.stats.cancelCalls === 0 && !f.stream.locked, "listener đã được gỡ");
  }
  return { passed, scenarios: 13 };
}

const elements = Object.fromEntries([
  "mode", "start", "next", "close", "fail", "stop", "checks",
  "status", "output", "diagnostics"
].map(id => [id, document.getElementById(id)]));
let current = null;
let serial = 0;

function setBusy(busy) {
  elements.start.disabled = busy;
  elements.mode.disabled = busy;
  elements.checks.disabled = busy;
  for (const id of ["next", "close", "fail", "stop"]) {
    elements[id].disabled = !busy;
  }
}

function showResult(result, fixture) {
  elements.status.textContent = "Kết thúc: " + result.status;
  elements.output.textContent = JSON.stringify(result.rows, null, 2);
  elements.diagnostics.textContent = JSON.stringify({
    processedCount: result.processedCount,
    readCount: result.readCount,
    primaryError: describeReason(result.primaryError),
    cleanupError: describeReason(result.cleanupError),
    stopReason: describeReason(result.stopReason),
    cancelCalls: fixture.stats.cancelCalls,
    released: result.released,
    locked: fixture.stream.locked
  }, null, 2);
}

elements.start.addEventListener("click", () => {
  if (current !== null) return;
  const mode = elements.mode.value;
  const fixture = createFixture({
    badSecond: mode === "parse-error",
    cancelFails: mode === "cleanup-error"
  });
  const controller = new AbortController();
  const job = { id: ++serial, fixture, controller };
  current = job;
  setBusy(true);
  elements.status.textContent = "Đang chờ mục đầu tiên.";
  elements.output.textContent = "[]";
  elements.diagnostics.textContent = "Chưa có kết quả cuối.";
  job.done = consumeOwned(fixture.stream, {
    signal: controller.signal,
    limit: mode === "limited" ? 2 : 4,
    onProgress(count) {
      if (current === job) elements.status.textContent = "Đã xử lý " + count + " mục, chưa chốt.";
    }
  }).then(result => {
    if (current === job) showResult(result, fixture);
    return result;
  }).catch(error => {
    if (current === job) {
      elements.status.textContent = "Không thể khởi tạo lượt đọc.";
      elements.diagnostics.textContent = JSON.stringify(describeReason(error));
    }
  }).finally(() => {
    if (current === job) {
      current = null;
      setBusy(false);
    }
  });
});
elements.next.addEventListener("click", () => {
  if (current && !current.fixture.push()) {
    elements.status.textContent = "Không cấp thêm: đã đủ ba mục hoặc nguồn đã đóng.";
  }
});
elements.close.addEventListener("click", () => current?.fixture.finish());
elements.fail.addEventListener("click", () => {
  current?.fixture.fail(new Error("FIXTURE_SOURCE_FAILURE"));
});
elements.stop.addEventListener("click", () => {
  current?.controller.abort(new DOMException("Người dùng dừng", "AbortError"));
});
elements.checks.addEventListener("click", async () => {
  if (current !== null) return;
  setBusy(true);
  try {
    const result = await runChecks();
    elements.status.textContent = "Fixture PASS: " + result.passed + " kiểm tra / " + result.scenarios + " ca.";
  } catch (error) {
    elements.status.textContent = "Fixture FAIL.";
    elements.diagnostics.textContent = String(error);
  } finally {
    setBusy(false);
  }
});

// Điểm truy cập cho kiểm tra ngoại tuyến từ chính mã đã xuất bản.
globalThis.streamLesson = { createFixture, parseRecord, consumeOwned, runChecks };
</script>
</html>
```

### 4.1. Điều nên quan sát trên màn hình

| Thao tác | Trạng thái cuối dự kiến | Kết quả công bố | Cancel nguồn |
| --- | --- | --- | --- |
| Bình thường: cấp 3 mục, kết thúc | `complete` | 3 hàng | 0 |
| Bình thường: kết thúc ngay | `complete` | Mảng rỗng | 0 |
| Bình thường: cấp 1 mục, kết thúc | `complete` | 1 hàng | 0 |
| Chỉ xem hai mục: cấp ít nhất 2 | `limited` | 2 hàng, không gọi là toàn bộ | 1 nếu nguồn còn phần chưa kết thúc |
| Bắt đầu rồi dừng ngay | `cancelled` | Mảng rỗng | 1 |
| Lỗi cấu trúc: cấp 2 mục | `error` | Mảng rỗng, processedCount là 1 | 1 |
| Cấp 1 mục rồi gây lỗi nguồn | `error` | Mảng rỗng, processedCount là 1 | 0 |
| Cleanup lỗi: bắt đầu rồi dừng | `cancelled` | Mảng rỗng, cleanupError có giá trị | 1 |

Ba hàng đầu cho thấy `complete` chỉ nghĩa là hết **nguồn đã được fixture đóng**, không có đảm bảo nghiệp vụ “danh mục phải có đúng ba hàng”. Nếu nghiệp vụ yêu cầu đủ ba ID thì cần bước xác thực cuối riêng trước khi công bố. Demo cho phép kết thúc sớm để tách khái niệm này ra.

Trong ca `limited`, nếu nguồn thực sự đã đóng và không còn phần cần bỏ, lời gọi cancel trên reader có thể không gọi callback cancel của nguồn. Bảng dùng điều kiện để không nhầm số lời gọi API với số lần underlying source phải dọn dẹp. Ca kiểm tra tự động cố ý còn mục thứ ba trong queue nên callback cancel được gọi đúng một lần.

### 4.2. Tại sao fixture không tự tạo timer?

Timer làm người học phải đoán “bấm Dừng đủ nhanh chưa”. Fixture đẩy từng mục để thời điểm có pending read nằm trong quyền kiểm soát. `highWaterMark: 0` ở đây kết hợp nguồn push thủ công, không phải lời hứa rằng mọi nguồn thực sẽ không giữ buffer hoặc rằng cấu hình này là một giới hạn bộ nhớ tuyệt đối.

Không tăng vô hạn số chunk để “thử sức chịu tải”. Mục tiêu là chứng minh đường đi trạng thái với dữ liệu nhỏ. Độ lớn dữ liệu, throughput và giới hạn bộ nhớ là những phép đo khác, không được suy ra từ việc 13 ca này chạy qua.

### 4.3. Ba quyết định thiết kế cần giữ khi áp dụng

1. **Nguồn ba mục được cấp thủ công:** người học tạo chính xác pending read hoặc lỗi ở mục thứ hai mà không phụ thuộc tốc độ máy; nhánh rỗng vẫn có đầu ra complete hợp lệ ở tầng nguồn.
2. **Một hàm sở hữu reader và trả outcome:** caller nhận cùng lúc trạng thái, dữ liệu được phép công bố và hai lớp lỗi; UI không tự đoán thành công từ done hay độ dài mảng.
3. **Cancel được quan sát trước khi release:** khi cleanup thất bại, khóa vẫn được trả nhưng chẩn đoán còn nguyên; nhánh lỗi không giả vờ mọi tài nguyên ngoài trang đã an toàn.

Ba quyết định này thuộc hợp đồng demo. Khi thay nguồn thực, cần kiểm chứng lại trách nhiệm cleanup và khả năng hủy của chính nguồn đó thay vì suy diễn từ fixture.

## 5. Đọc kỹ hàm consumeOwned

### 5.1. Giữ chủ sở hữu duy nhất

Lệnh lấy reader nằm trước `try` dọn dẹp. Nếu stream đang có reader khác, hàm không có reader của riêng mình để release và không nên cancel nguồn của người khác. Promise của hàm bị từ chối để caller xử lý lỗi thiết lập; các lỗi trong vòng đọc thì được trả thành bản ghi trạng thái.

Hai dạng kết thúc này được phân biệt có chủ ý:

- Không lấy được quyền sở hữu: lỗi thiết lập, hàm reject.
- Đã lấy quyền sở hữu và bắt đầu vòng đời: hàm trả outcome có trạng thái, luôn chạy finally.

Đừng bắt lỗi ở ngoài rồi ghi “đã hủy thành công” cho cả hai trường hợp. Nếu không sở hữu stream, ta chỉ biết yêu cầu của mình không chạy được.

Đây là wrapper ứng dụng trả outcome, không phải định nghĩa một phương thức Web Platform mới. Khi thiết kế API promise theo quy ước hủy của DOM, thao tác hủy được biểu diễn bằng rejection mang signal.reason; lớp UI có thể chuyển rejection đó thành outcome. Bài chọn outcome ngay trong wrapper để người học nhìn cùng lúc trạng thái và chẩn đoán, không tuyên bố đây là quy tắc trả về của API native.

### 5.2. Không đánh rơi promise dọn dẹp

`requestStop` chỉ nhận lần dừng đầu tiên. Nó lưu promise cleanup và gắn handler từ chối ngay trong cùng lượt. `finally` đợi kết quả đó trước khi release. Vì vậy đoạn xử lý sự kiện abort không ném một promise bị từ chối ra ngoài event listener.

Biến `cancelTask` không phải promise của kết quả nghiệp vụ. Nó đã được chuẩn hóa thành `{ ok: true }` hoặc `{ ok: false, error }`. Phương thức này giúp code dọn dẹp ghi nhận lỗi mà không ghi đè `primaryError`.

Nếu chỉ viết `void reader.cancel(reason)`, từ `void` không giải quyết rejection. Nó chỉ bỏ giá trị biểu thức. Nếu chỉ thêm `.catch(() => {})`, ứng dụng không còn cảnh báo unhandled nhưng cũng mất thông tin dọn dẹp thất bại. Bài giữ cả quan sát lẫn chẩn đoán.

### 5.3. Phân biệt lỗi đọc với lỗi xử lý

`sourceFailed` được đặt ở đúng `catch` bao quanh `reader.read()`. Khi đó nguồn đã không thể cung cấp kết quả đọc bình thường. Vòng ngoài ghi lỗi nguồn vào `primaryError`, không gọi thêm cancel để tạo một bản lỗi cleanup lặp lại.

Nếu `parseRecord` hoặc `onProgress` ném, vòng đọc chưa chứng minh nguồn đã lỗi. Consumer đã từ bỏ công việc của mình nên gọi cancel một lần. Sau đó source cancel cũng có thể thất bại; hai lỗi nằm ở hai trường riêng.

`parseRecord` ở đây đồng bộ. Thay nó bằng callback async mà không sửa hợp đồng sẽ đẩy Promise vào `rows`, không chờ xử lý, và khiến các kiểm tra sai ý nghĩa. Đừng truyền callback async vào bản hiện tại. Phần bài tập có một hướng nâng cấp nhỏ để thấy thêm ranh giới phải kiểm tra khi có await.

### 5.4. Không che lỗi ban đầu bằng lỗi cuối cùng

Giả sử mục thứ hai không có `label` hợp lệ. Đây là lý do dữ liệu không dùng được. Trong lúc bỏ phần còn lại, nguồn báo không hoàn tất dọn dẹp. Thông báo “lỗi dọn dẹp” một mình là không đủ vì nó giấu lý do chính; thông báo “dữ liệu lỗi, đã dọn xong” cũng sai.

Outcome giữ:

- `status: "error"` cho tác vụ.
- `primaryError` chỉ lỗi parse hoặc lỗi nguồn.
- `cleanupError` chỉ vấn đề phát sinh khi dọn phần còn lại.
- `released` xác nhận khóa reader của hàm đã được trả.

Ứng dụng thật có thể chọn báo cảnh báo cleanup ngay cả khi trạng thái chính là `cancelled` hoặc `limited`. Nếu nguồn có tài nguyên nhạy cảm, `cleanupError` phải được xử lý theo chính sách vận hành của nguồn đó; trả khóa không chứng minh mọi tài nguyên vật lý đã đóng.

### 5.5. Gỡ listener trên mọi đường đã sở hữu reader

`{ once: true }` chỉ tự gỡ khi sự kiện đã phát. Với đường đọc hết bình thường, sự kiện không phát nên `finally` vẫn gọi remove. Điều này làm quan hệ sở hữu gọn hơn và ngăn một tín hiệu cũ tác động lên reader đã kết thúc.

Nhánh `if (signal?.aborted)` xử lý tín hiệu đã bị hủy trước khi bắt đầu. Theo hợp đồng demo, hàm đã nhận trách nhiệm với stream được truyền vào nên vẫn lấy reader rồi cancel, không để fixture mở mà không chủ. Nếu muốn pre-abort không đụng tới nguồn, hãy kiểm tra signal **trước khi tạo nguồn** ở caller và mô tả đó là hợp đồng khác.

## 6. Cancel hoàn tất, reader đóng và nguồn dọn xong

Hãy phân biệt ba mốc có thể cách nhau:

1. Ứng dụng ghi nhận người dùng không muốn đọc tiếp.
2. Lần đọc đang chờ được giải quyết do luồng không còn dữ liệu cho consumer.
3. Promise từ thao tác cancel cho biết công việc cleanup đã hoàn tất hoặc thất bại.

Ca gate trong `runChecks` cố ý giữ bước 3 bằng một promise có resolver thủ công. Nó không giữ tài nguyên thật. Kiểm tra cho thấy ta có thể quan sát pending read đã đóng trong khi `cancelSettled` còn false. Do đó giao diện có thể ghi “đang dừng” trước và chỉ ghi kết quả cleanup sau khi await, thay vì suy ra cleanup từ `done`.

Bài không sử dụng timeout để bỏ qua cleanup. Nếu một nguồn thật có thể không bao giờ hoàn tất cleanup, cần thiết kế hợp đồng thời hạn, công cụ quan sát và chính sách bàn giao. Việc dùng `Promise.race` để màn hình ngừng chờ không tự làm tác vụ thua cuộc dừng lại. Đừng gọi đó là giải phóng tài nguyên thành công.

### 6.1. Release là bàn giao, không phải hoàn tác

Sau release, các chunk đã được consumer trước nhận vẫn đã bị tiêu thụ. Reader mới không quay về đầu. Demo bàn giao trong ca kiểm tra release-only được tạo trước khi có chunk nên reader thứ hai nhận được mục 1. Nếu đã đọc mục 1 trước khi release thì reader mới bắt đầu từ dữ liệu còn lại, không từ mục 1.

Không xây tính năng thử lại bằng cách giữ cùng stream rồi gọi getReader lần nữa. Muốn thử lại toàn bộ, thường cần tạo một nguồn mới theo chính sách rõ ràng. Fixture có thể tạo lại từ ba chuỗi cố định, nhưng điều đó không chứng minh mọi nguồn ngoài bộ nhớ có thể phát lại.

### 6.2. Lỗi nguồn không phải một lần close có ghi chú

Nếu muốn công bố những mục đã có trước lỗi, hãy thiết kế trạng thái riêng như “một phần, đã lỗi” và hiển thị nguyên nhân cùng phạm vi. Demo chọn không công bố chúng, vì màn hình có thể bị hiểu nhầm là danh mục đầy đủ.

Ở phía triển khai nguồn, báo controller.error không phải cách tự gọi callback cancel. Nguồn phải tự chịu trách nhiệm dừng producer và dọn tài nguyên của nó trên đường lỗi. Fixture chỉ có cờ open và các chuỗi trong bộ nhớ; hàm fail đặt open thành false trước khi báo lỗi. Với nguồn thật, cần thiết kế cleanup của nguồn riêng, không trông chờ consumer sửa bằng một lần cancel muộn.

Queue chưa được đọc không phải vùng lưu trữ có thể dựa vào sau lỗi. Ca `FIXTURE_QUEUED_FAILURE` cấp hai mục trước khi consumer lấy reader rồi làm nguồn lỗi. Kết quả không nhận lại hai mục đó. Đây là tình huống khác với hai mục đã được xử lý và lưu vào biến ứng dụng trước khi lỗi xảy ra.

## 7. Kết nối với giao diện DOM mà không tạo kết quả cũ

Demo chỉ cho một lượt chạy tại một thời điểm. Nút Bắt đầu và chọn chế độ bị vô hiệu hóa khi đang chạy. Biến `current` giữ đối tượng job đang sở hữu nguồn; mỗi callback chỉ sửa giao diện nếu đối tượng của nó vẫn là job hiện tại.

Điều kiện `current === job` không dừng nguồn. Nó chỉ là hàng rào công bố kết quả. Việc dừng thực sự vẫn đi qua AbortController và cầu nối cancel. Hai cơ chế giải hai vấn đề khác nhau:

| Cơ chế | Ngăn điều gì? | Không chứng minh điều gì? |
| --- | --- | --- |
| Disable nút bắt đầu | Người dùng tạo thêm lượt bằng nút đó | Không ngăn caller khác gọi hàm |
| So sánh current job | Kết quả lượt cũ cập nhật giao diện mới | Không dừng xử lý nền |
| AbortSignal → reader.cancel | Consumer tiếp tục nhận phần còn lại | Không chứng minh I/O bên ngoài dừng tức thì |
| finally → releaseLock | Giữ khóa reader sau khi hàm kết thúc | Không khôi phục dữ liệu đã đọc |
| textContent | Dữ liệu fixture được hiển thị như văn bản | Không thay thế xác thực cấu trúc dữ liệu |

Bài dùng thông báo tiến độ ngắn, không phát live-region cho từng byte. Các nút là phần tử button có nhãn, chế độ có label và có focus outline. Tuy vậy, việc kiểm tra logic bằng Node/DOM shim không phải kiểm tra thao tác bàn phím hoặc trình đọc màn hình. Cần thử riêng trên trình duyệt và công nghệ hỗ trợ phù hợp trước khi kết luận khả năng tiếp cận của sản phẩm.

Nếu đưa phần UI này vào một component có vòng đời mount/unmount, chủ component cần dừng job khi rời màn hình, chờ hoặc theo dõi `job.done` theo hợp đồng ứng dụng, rồi gỡ listener UI do mình gắn. Không dùng `innerHTML = ""` như một lệnh hủy tác vụ.

## 8. Ranh giới với pipeTo, async iteration và các loại stream khác

Bài tập trung vào default reader đọc thủ công. Không kết hợp nó với `pipeTo()` hoặc một vòng `for await` đồng thời trên cùng stream. Chọn một abstraction sở hữu quyền tiêu thụ, rồi xử lý vòng đời ở abstraction đó.

Ở một pipeline có writable đích, từ “abort” còn có nghĩa ở phía writable. Đừng dịch nó thành `readable.abort()` vì readable không cung cấp phương thức đó. Các tùy chọn như `preventCancel` hoặc signal của pipe thay đổi trách nhiệm lan truyền lỗi; không sao chép cơ chế listener trong bài lên một pipeline đang tự quản lý cancellation mà không thiết kế lại chủ sở hữu.

Tương tự, byte stream với BYOB reader có hợp đồng buffer riêng. Bài không chứng minh điều gì về buffer bị chuyển quyền hay view còn dùng được. Tránh thêm `{ mode: "byob" }` vào demo này rồi giữ nguyên suy luận về chuỗi JSON.

Với dữ liệu byte thực, còn các lớp khác: decoder, tách bản ghi, xác thực, cập nhật view. Lỗi giữa một ký tự nhiều byte hoặc giữa một dòng chưa hoàn chỉnh cần chính sách parser tương ứng. Cancel ở lớp stream không tự tạo phần kết của một bản ghi dang dở và không tự hoàn tác các cập nhật DOM đã làm trước đó.

## 9. Ma trận kiểm tra có mục đích

Không chỉ kiểm tra `rows.length`. Hãy kiểm tra trạng thái, lỗi gốc, số lần cancel, khóa và khả năng công bố dữ liệu. Bộ `runChecks` trong HTML chạy 13 ca, mỗi ca có dữ liệu hữu hạn và điều kiện kết thúc cụ thể.

| Ca | Điều được chứng minh trong fixture | Sai sót nó phát hiện |
| --- | --- | --- |
| Đọc hết 3 mục | Có lần đọc kết thúc và không cancel thừa | Đánh complete chỉ sau mục cuối đã biết |
| Giới hạn 2 | Có nhãn partial-preview và một lần cancel | Trả khóa nhưng để phần còn lại sống |
| Abort lúc chờ | Không nhận hàng sau yêu cầu dừng | Chỉ kiểm tra signal trước vòng lặp |
| Consumer parse lỗi | Lỗi dữ liệu giữ vai trò lỗi chính | Bỏ qua lỗi, tiếp tục công bố mảng |
| Nguồn lỗi sau 1 mục | Không công bố prefix như toàn bộ | Gộp close/error thành cùng một nhãn |
| Cleanup reject | Có chẩn đoán và trả khóa | Promise cancel bị bỏ quên |
| Hai lỗi đồng thời | Lỗi chính không bị cleanup che | Throw từ finally làm mất nguyên nhân |
| Signal hủy sẵn | Không gọi read, vẫn dọn nguồn đã nhận | Chỉ dựa vào once listener |
| Stream có reader khác | Không chiếm quyền và không dọn hộ | Thao tác trên tài nguyên không sở hữu |
| Release khi read pending | Có TypeError và reader mới tiếp tục | Coi release là cancel |
| Cleanup gate | Read đóng không đồng nghĩa cleanup xong | Báo đã giải phóng quá sớm |
| Nguồn lỗi khi queue có dữ liệu | Không dùng queue lỗi như bản sao dự phòng | Coi stream là mảng có thể đọc lại |
| Abort sau complete | Không thay đổi kết quả đã chốt | Listener giữ reader cũ quá lâu |

### 9.1. Cách chạy lại kiểm tra từ trang

Bấm **Kiểm tra fixture** khi không có lượt đọc đang chạy. Kết quả PASS chỉ nói các assertion trong bộ kiểm tra được thỏa mãn trên môi trường đó. Muốn biết số assertion chính xác, lấy số `passed` được hàm trả về, không gõ một con số cố định theo trí nhớ vào giao diện.

Có thể gọi lại từ console của trang:

```js
// Chạy trong chính trang HTML đã chứa toàn bộ mã ở mục 4.
const report = await globalThis.streamLesson.runChecks();
console.log(report);
```

Bản soạn này được kiểm tra bằng Node v24.24.0 với Web Streams/AbortController/DOMException của runtime, và một DOM shim nhỏ cho phần nối UI. Bộ xuất bản đạt 51 assertion trong 13 ca; năm hàm lời giải hoàn chỉnh được chạy lại; 37 assertion bổ sung kiểm tra đầu vào, kết thúc ngắn, lỗi callback, abort trước continuation, gỡ listener, UI shim và checkpoint async. Tám khối JavaScript cùng script trong HTML vượt kiểm tra cú pháp, với top-level await được đặt trong ngữ cảnh async khi cần. Các kiểm tra kiểm soát luồng bất đồng bộ bằng promise và thao tác cấp chunk, không chờ theo thời gian thực. Đây không phải chứng cứ thực thi trong trình duyệt native, kiểm tra CSS, thiết bị nhập, trình đọc màn hình, tệp hệ thống hay HTTP.

Lượt rà soát độc lập Phase 2 đã chạy lại đúng script xuất bản: 51 assertion / 13 ca PASS, năm lời giải PASS và 37 assertion độc lập PASS cho giới hạn, nguồn ngắn, abort trước continuation, lỗi callback kèm cleanup, thứ tự dừng, cặp gắn/gỡ listener và checkpoint async. Chín đơn vị JavaScript/script parse PASS trên Node v24.24.0; các assertion bổ sung không kiểm tra tương tác UI native và không gọi mạng.

### 9.2. Hướng kiểm tra thủ công bổ sung trên trình duyệt

- Tab tới chọn chế độ và các nút; kiểm tra focus luôn thấy được.
- Dừng ngay khi trang đang báo chờ; kết quả phải là cancelled, không complete.
- Chạy lại sau mỗi loại lỗi; lượt mới không giữ diagnostics của lượt cũ.
- Bấm Dừng hai lần nhanh; không có lỗi chưa bắt trong console.
- Kết thúc nguồn rỗng; phân biệt kết quả rỗng hợp lệ với lỗi parse.
- Kiểm tra thông báo trạng thái với trình đọc màn hình bạn thực sự hỗ trợ.

Danh sách này là công việc cần chạy ở môi trường phù hợp, không phải tuyên bố đã kiểm tra xong trên mọi trình duyệt. Không dùng fixture để kết luận về CORS, tốc độ tải, lượng RAM, khả năng hủy yêu cầu máy chủ hoặc độ bền của tài nguyên ngoài trang.

## Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân cần tìm | Cách sửa trong hợp đồng bài này |
| --- | --- | --- |
| Cannot get a reader khi chạy lại | Lượt cũ chưa release hoặc có consumer khác | Mỗi lượt nguồn mới; release đúng reader trong finally |
| stream.cancel bị TypeError | Stream đang locked | Chủ reader gọi reader.cancel, không giành lại stream |
| Bấm Dừng nhưng vẫn chờ | Chỉ đặt biến UI, không nối signal vào pending read | Listener gọi cancel, lưu và await promise cleanup |
| Hủy rồi giao diện ghi thành công | Suy ra thành công chỉ từ done | Giữ stopKind riêng, xét trước khi công bố |
| Console có unhandled rejection | Promise cancel hoặc read bị bỏ quên | Gắn handler ngay, có người await kết quả |
| Chỉ còn lỗi cleanup trong log | Lệnh throw ở finally ghi đè lỗi chính | Hai trường lỗi tách biệt, không throw lại tùy tiện |
| Mảng có Promise | Callback async truyền vào hợp đồng sync | Giữ callback sync hoặc thiết kế vòng đọc async mới |
| Hàng lỗi vẫn xuất hiện | Công bố trước khi xác thực hoặc không có commit policy | Xác thực từng hàng và chỉ chốt theo outcome |
| Abort của lượt cũ tác động lượt mới | Dùng controller chung hoặc không gỡ listener | Controller riêng mỗi job, remove trong finally |
| Dừng UI nhưng nguồn thật còn mở | Nhầm hàng rào giao diện với cleanup I/O | Theo dõi hợp đồng cancel của nguồn, báo cleanupError |

Đừng chữa tất cả lỗi bằng một `catch {}` bao quanh toàn trang. Một lỗi sở hữu cần sửa ownership; một lỗi cấu trúc cần sửa hợp đồng dữ liệu; một lỗi cleanup cần thông tin nguồn. Chúng không có cùng cách khôi phục.

## Bài thực hành

Các bài chỉ dùng fixture ba mục, không tăng tải và không thay bằng mạng hoặc tệp thật. Làm phần đề trước, mở lời giải sau. Một kết quả đúng cần có assertion cho trạng thái lẫn quyền sở hữu, không chỉ một ảnh chụp giao diện.

### Bài 1. Chứng minh release không hủy nguồn

Tạo fixture mới. Lấy reader thứ nhất, đọc mục 1 rồi release. Lấy reader thứ hai và đọc mục tiếp theo. Kết thúc nguồn, trả khóa. Kiểm tra mục thứ hai có ID 2 và số cancel của nguồn vẫn bằng 0.

Không gọi stream.cancel trong khi reader thứ hai còn giữ khóa. Nếu muốn cleanup do bài kiểm tra thất bại, hãy làm trong finally với reader mà bài kiểm tra đang sở hữu.

<details>
<summary>Lời giải bài 1</summary>

Đoạn này chạy trong trang demo hoặc trong môi trường đã khai báo các hàm của demo:

```js
async function exerciseReleaseHandoff() {
  const { createFixture, parseRecord } = globalThis.streamLesson;
  const f = createFixture();
  let reader = f.stream.getReader();
  try {
    const firstRead = reader.read();
    f.push();
    const first = parseRecord((await firstRead).value);
    if (first.id !== 1) throw new Error("Không nhận đúng mục 1");
    reader.releaseLock();
    reader = f.stream.getReader();
    const secondRead = reader.read();
    f.push();
    const second = parseRecord((await secondRead).value);
    if (second.id !== 2) throw new Error("Reader mới không tiếp tục ở mục 2");
    f.finish();
    if (!(await reader.read()).done) throw new Error("Chưa quan sát done");
    if (f.stats.cancelCalls !== 0) throw new Error("Release đã bị nhầm với cancel");
    return { first: first.id, second: second.id, cancelCalls: f.stats.cancelCalls };
  } finally {
    // Nếu một assertion ném trước khi finish, bỏ phần còn lại của fixture.
    if (f.stats.open) await reader.cancel("exercise-cleanup");
    reader.releaseLock();
  }
}
```

Hai lần đọc tạo cùng một lịch sử tiêu thụ, không phải hai bản sao dữ liệu. Kết quả mong đợi là `{ first: 1, second: 2, cancelCalls: 0 }` và stream không còn locked sau khi hàm trả về. Fixture không lỗi cleanup trong bài này.

</details>

### Bài 2. Giữ lỗi parse khi cleanup cũng thất bại

Dùng `badSecond: true` và `cancelFails: true`. Cấp đủ ba mục rồi kết thúc nguồn. Chứng minh kết quả là error, có TypeError xử lý chính, có đúng đối tượng cleanupFailure và không có hàng công bố. Kiểm tra khóa đã được trả.

<details>
<summary>Lời giải bài 2</summary>

```js
async function exerciseTwoErrors() {
  const { createFixture, consumeOwned } = globalThis.streamLesson;
  const f = createFixture({ badSecond: true, cancelFails: true });
  const pending = consumeOwned(f.stream);
  f.push(); f.push(); f.push(); f.finish();
  const result = await pending;
  const ok = result.status === "error" &&
    result.primaryError instanceof TypeError &&
    result.cleanupError === f.cleanupFailure &&
    result.rows.length === 0 && result.processedCount === 1 &&
    f.stats.cancelCalls === 1 && result.released && !f.stream.locked;
  if (!ok) throw new Error("Không giữ đúng hai lớp lỗi");
  return {
    status: result.status,
    primary: result.primaryError.message,
    cleanup: result.cleanupError.message
  };
}
```

`finish()` được gọi khi các chunk còn xếp hàng. Lỗi cấu trúc ở mục 2 khiến consumer bỏ phần chưa đọc, vì vậy callback cancel vẫn có việc để làm trong fixture. Không suy ra rằng mọi stream đã close-requested đều luôn cần gọi callback cancel.

</details>

### Bài 3. Giới hạn một mục không được gọi là đọc hết

Chạy `consumeOwned` với limit bằng 1. Sau khi đã khởi chạy, cấp ba mục và kết thúc. Chứng minh chỉ có một hàng công bố, readCount bằng 1, nhãn limited và lý do `preview-limit`. Hủy controller sau khi hàm đã trả không được đổi outcome.

<details>
<summary>Lời giải bài 3</summary>

```js
async function exercisePreviewOne() {
  const { createFixture, consumeOwned } = globalThis.streamLesson;
  const f = createFixture();
  const a = new AbortController();
  const pending = consumeOwned(f.stream, { limit: 1, signal: a.signal });
  f.push(); f.push(); f.push(); f.finish();
  const result = await pending;
  a.abort("sau-ket-qua");
  if (result.status !== "limited" || result.rows.length !== 1 ||
      result.readCount !== 1 || result.stopReason !== "preview-limit" ||
      f.stats.cancelCalls !== 1 || f.stream.locked) {
    throw new Error("Xem trước không đúng hợp đồng");
  }
  return result.rows[0];
}
```

Mục 1 là dữ liệu xem trước được phép công bố. Nó không đại diện cho danh mục đầy đủ. Trong UI thật, nhãn “1 mục xem trước” hữu ích hơn “đã tải xong tất cả”.

</details>

### Bài 4. Hủy trước khi tạo nguồn

Viết caller nhận signal. Nếu signal đã bị hủy, trả bản ghi `not-started`, không gọi factory tạo fixture. Nếu chưa hủy, tạo fixture và truyền signal vào consumeOwned. Chỉ kiểm tra nhánh hủy sẵn trong bài này, không để một fixture còn mở do bài kiểm tra quên cấp chunk.

<details>
<summary>Lời giải bài 4</summary>

```js
async function startWhenAllowed(signal, factory) {
  if (signal.aborted) {
    return { status: "not-started", reason: signal.reason };
  }
  const fixture = factory();
  // Caller của nhánh chạy phải giữ fixture để cấp/đóng theo hợp đồng.
  const done = globalThis.streamLesson.consumeOwned(fixture.stream, { signal });
  return { status: "started", fixture, done };
}

async function exercisePreAbortBeforeFactory() {
  const a = new AbortController();
  a.abort("khong-can-tao-nguon");
  let created = 0;
  const result = await startWhenAllowed(a.signal, () => {
    created += 1;
    return globalThis.streamLesson.createFixture();
  });
  if (created !== 0 || result.status !== "not-started" ||
      result.reason !== a.signal.reason) {
    throw new Error("Đã tạo nguồn dù signal hủy sẵn");
  }
  return { status: result.status, created };
}
```

Hàm này không sửa consumeOwned. Nó đặt quyết định không khởi tạo tài nguyên ở caller. Trong JavaScript đồng bộ, không có await giữa kiểm tra và factory trong đoạn này; consumeOwned vẫn xử lý signal để chịu được việc hủy khi vòng đọc đã bắt đầu.

</details>

### Bài 5. Bổ sung xác thực kết quả cuối

Nghiệp vụ mới chỉ chấp nhận **đọc hết và có đúng ba ID 1, 2, 3**, theo thứ tự. Kết quả limited không đạt. Viết hàm xác thực outcome mà không đọc stream lần nữa. Thử nguồn kết thúc sau một mục: nó complete ở mức transport fixture, nhưng không đạt mức nghiệp vụ.

<details>
<summary>Lời giải bài 5</summary>

```js
function validateCompleteCatalog(outcome) {
  if (outcome.status !== "complete") {
    return { accepted: false, code: "NOT_COMPLETE" };
  }
  const ids = outcome.rows.map(row => row.id);
  const accepted = ids.length === 3 && ids.every((id, index) => id === index + 1);
  return { accepted, code: accepted ? "OK" : "CATALOG_INCOMPLETE" };
}

async function exerciseFinalValidation() {
  const { createFixture, consumeOwned } = globalThis.streamLesson;
  const short = createFixture();
  const pending = consumeOwned(short.stream);
  short.push(); short.finish();
  const result = await pending;
  const checked = validateCompleteCatalog(result);
  if (result.status !== "complete" || checked.accepted ||
      checked.code !== "CATALOG_INCOMPLETE" || short.stream.locked) {
    throw new Error("Đã nhầm hết nguồn với đủ dữ liệu nghiệp vụ");
  }
  return { streamOutcome: result.status, catalog: checked.code };
}
```

Đây là hai tầng hợp đồng. Hết nguồn thành công là dữ kiện cần thiết nhưng chưa đủ cho danh mục mong đợi. Không cố “đọc tiếp cho đủ” sau done và không tự bịa hai hàng còn thiếu.

</details>

## 10. Nếu bước xử lý bắt buộc phải bất đồng bộ

Giả sử mỗi bản ghi phải đi qua một thao tác async hữu hạn, ngoại tuyến. Khi có `await parseAsync(value)`, signal có thể đổi trạng thái trong thời gian chờ. Cần kiểm tra lại điều kiện trước khi commit hàng, đồng thời vẫn quan sát promise của thao tác xử lý.

Khung ý tưởng, **không phải bản vá dán trực tiếp vào demo**:

```js
// Mảnh minh họa bên trong một vòng đọc đã có hợp đồng async riêng.
async function validateThenDecide(value, parseAsync, signal) {
  signal.throwIfAborted();
  const row = await parseAsync(value);
  signal.throwIfAborted();
  return row;
}
```

`throwIfAborted()` lần hai ngăn trả row sau khi signal bị hủy, nhưng không hoàn tác hoạt động của parseAsync. Nếu parseAsync có khả năng hủy, nó phải có hợp đồng nhận signal riêng; nếu nó ghi dữ liệu ở ngoài, bài toán còn cần thiết kế commit/rollback. Không gọi hàm trên “hỗ trợ hủy mọi thao tác async”.

Trong demo gốc, giữ callback đồng bộ là lựa chọn có chủ ý để chỉ học một ranh giới await: reader.read. Đừng làm bài khó hơn bằng cách đồng thời thay decoder, nguồn, pipeline, worker và trạng thái UI rồi không biết lỗi đến từ lớp nào.

## Câu hỏi tự kiểm tra

1. Sau khi nhận done: true, vì sao UI vẫn phải xét nguyên nhân dừng trước khi ghi “đọc hết thành công”?
2. Reader đã release và stream không còn locked có chứng minh tài nguyên thật của nguồn đã đóng không?
3. Vì sao source error và lỗi parse trong consumer dẫn đến hai quyết định cancel khác nhau ở demo?
4. Khi promise cancel bị từ chối, vì sao không nên ném lỗi đó từ finally để thay cho lỗi parse?
5. Tín hiệu đã aborted trước khi gắn listener có được xử lý nhờ once: true không? Caller muốn không tạo nguồn phải làm gì khác?
6. Vì sao thêm await vào callback parse làm thay đổi cả hợp đồng kiểu dữ liệu lẫn ranh giới commit?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Done chỉ là kết quả đọc, không phải nhãn nghiệp vụ.** Pending read sau cancel cũng có thể trả done; stopKind và kiểm tra trước commit cho biết đã hoàn tất tự nhiên hay đã từ bỏ phần còn lại. [Đối chiếu read và cancel trong Streams](https://streams.spec.whatwg.org/#default-reader-class).
2. **Không.** Unlocked chỉ cho biết reader không giữ khóa. Cleanup có hợp đồng riêng và có thể báo lỗi; ngay cả promise fulfilled của fixture cũng không phải chứng cứ rằng một kết nối hay thiết bị thật đã dừng.
3. **Nguồn đã error không còn cấp dữ liệu bình thường, còn consumer parse lỗi chưa chứng minh nguồn đã lỗi.** Demo giữ lỗi đọc gốc mà không cancel thừa ở nhánh thứ nhất; nhánh thứ hai yêu cầu bỏ phần còn lại của nguồn do consumer đã từ bỏ tác vụ.
4. **Lỗi cuối không được che nguyên nhân làm dữ liệu không dùng được.** Giữ primaryError và cleanupError riêng cho phép caller báo cả thất bại xử lý lẫn dọn dẹp, sau đó vẫn release reader theo hợp đồng.
5. **Không.** Once chỉ giới hạn số lần listener chạy, không phát lại sự kiện cũ. Hàm kiểm tra signal.aborted sau khi gắn listener; caller muốn không tạo nguồn kiểm tra trước factory, như bài 4.
6. **Callback async trả promise, không phải bản ghi đồng bộ.** Trong lúc await, signal có thể đổi; thiết kế mới phải chờ kết quả, quan sát rejection và kiểm tra lại trước commit. Checkpoint không tự hủy tác dụng phụ của thao tác được chờ. [Đối chiếu AbortSignal](https://dom.spec.whatwg.org/#interface-abortsignal).

</details>

## Checklist trước khi xuất bản

- [ ] Ghi rõ hàm nhận quyền sở hữu stream hay chỉ mượn để bàn giao, không cancel tài nguyên của chủ khác.
- [ ] Mỗi lượt tạo nguồn và AbortController riêng; không cho hai abstraction tiêu thụ cùng stream đồng thời.
- [ ] Đầu vào limit được kiểm tra trước khi lấy reader; lỗi lấy reader có caller quan sát rejection.
- [ ] Đường pre-abort và abort lúc pending read đều kết thúc có kiểm soát, không nhận hàng sau điểm dừng đã quan sát.
- [ ] Dùng reader.cancel khi đang sở hữu reader; không thay yêu cầu hủy bằng releaseLock.
- [ ] Gắn handler cho promise cancel ngay khi tạo và chờ kết quả cleanup trước khi trả outcome.
- [ ] Phân biệt lỗi nguồn, lỗi callback và lỗi cleanup; không đánh mất đối tượng lỗi chính.
- [ ] Gỡ listener khi đọc hết lẫn khi lỗi; trả reader trong finally trên mọi đường đã lấy quyền sở hữu.
- [ ] Chỉ công bố rows cho trạng thái được phép và ghi nhãn limited như xem trước, không như toàn bộ danh mục.
- [ ] Chạy các ca rỗng, kết thúc ngắn, hai lỗi, pre-abort, release pending và abort đến muộn với fixture hữu hạn.
- [ ] Khi nâng cấp sang callback async, xác định checkpoint sau await và hợp đồng hủy riêng của bước xử lý.
- [ ] Báo đúng giới hạn bằng chứng; chưa thử browser/keyboard/AT hay nguồn thật thì không ghi là đã nghiệm thu những phần đó.

## 11. Tổng kết để tự kiểm tra thiết kế

Một đường dừng đúng không được đo bằng việc nút đã đổi màu. Nó cần có chủ sở hữu reader, yêu cầu hủy được quan sát, lỗi cleanup không bị vứt đi, khóa được trả và quy tắc công bố kết quả rõ ràng.

Trước khi đưa vòng đọc vào sản phẩm, tự trả lời:

- Ai tạo stream và ai nhận trách nhiệm hủy phần còn lại?
- Có đúng một reader đang được quản lý không?
- Abort trong lúc pending read đi tới đâu?
- Có người theo dõi promise cancel và mọi promise đọc không?
- Lỗi nguồn khác lỗi consumer ở chỗ nào?
- Có nhầm done sau cancel với hoàn tất nghiệp vụ không?
- Lỗi cleanup có che mất lỗi gốc không?
- Listener và khóa có được trả trên mọi đường đã bắt đầu không?
- Kết quả một phần được phép công bố trong trạng thái nào?
- Những hành vi nào mới được chứng minh bằng fixture, chưa thử với nguồn thật?

Đáp án cốt lõi của bài: **cancel để từ bỏ phần còn lại, release để trả quyền reader, signal để truyền ý định dừng, và outcome để mô tả điều ứng dụng thực sự hoàn thành**. Không dùng một trong bốn thứ để thay thế tất cả các thứ còn lại.

## Tài liệu tham khảo

- [WHATWG Streams: readable stream cancel](https://streams.spec.whatwg.org/#rs-cancel): đối chiếu API hủy và hành vi khi stream có khóa.
- [WHATWG Streams: default reader releaseLock](https://streams.spec.whatwg.org/#default-reader-release-lock): đối chiếu quyền sở hữu và yêu cầu đọc đang chờ.
- [WHATWG Streams: underlying source](https://streams.spec.whatwg.org/#underlying-source-api): đối chiếu hợp đồng cleanup của nguồn.
- [WHATWG DOM: AbortSignal](https://dom.spec.whatwg.org/#interface-abortsignal): đối chiếu signal, reason và throwIfAborted.
- [WHATWG DOM: using AbortController and AbortSignal in APIs](https://dom.spec.whatwg.org/#abortcontroller-api-integration): đối chiếu trách nhiệm API nhận tín hiệu hủy.

Các liên kết là nguồn chuẩn để kiểm tra hợp đồng. Bộ fixture và chính sách outcome trong bài là ví dụ học tập tự chứa, không phải yêu cầu chuẩn về tên trạng thái hay giao diện ứng dụng.
