# Hủy yêu cầu và triển khai timeout bằng AbortController

> **Trọng tâm bài học:** Thiết kế một lượt đọc có thể hủy, có ngân sách chờ bao trùm cả metadata lẫn body, và không để kết quả lỗi thời sửa giao diện. **Nguyên tắc cốt lõi:** Tách tín hiệu dừng công việc, quyền commit kết quả và trách nhiệm dọn timer/listener; một lời gọi abort không tự thay thế hai phần còn lại.

## Mục tiêu học tập

- Phân biệt ngừng chờ bằng Promise.race, truyền yêu cầu hủy và từ chối commit của lượt cũ.
- Tạo một controller mới cho mỗi lượt, chuyển lý do hủy xuống ngân sách con mà không hủy ngược controller cha.
- Đặt và dọn timeout theo phạm vi toàn pipeline đọc đã chọn, kể cả giai đoạn response.json().
- Phân loại timeout nội bộ, hủy thủ công, lỗi HTTP và lỗi JSON theo hợp đồng truyền lỗi được kiểm chứng.
- Kiểm tra quyền sở hữu khi cập nhật kết quả, thông báo và trạng thái nút trong try/catch/finally.
- Viết ca kiểm tra bằng clock điều khiển được và tách bằng chứng đó khỏi hành vi trình duyệt, giao vận và công nghệ hỗ trợ thật.

Một trang danh mục không nên tiếp tục hiển thị kết quả của lượt tải mà người dùng đã bỏ. Tuy nhiên, “ngừng chờ”, “yêu cầu dừng công việc” và “không cho kết quả cũ sửa giao diện” là ba quyết định khác nhau.

Bài này xây dựng một trang đọc ba khóa học giả lập, có nút hủy, ngân sách chờ và khả năng thay lượt đang chạy bằng lượt mới. Toàn bộ dữ liệu nằm trong tệp HTML. Không có lời gọi mạng, tài khoản, cookie, tải xuống hay thay đổi dữ liệu bên ngoài.

## 1. Ba hợp đồng cần tách riêng

Xét một lượt đọc gồm các bước:

1. Bắt đầu chờ phản hồi.
2. Có đối tượng phản hồi và metadata.
3. Đọc hết body rồi phân tích JSON.
4. Kiểm tra cấu trúc dữ liệu.
5. Dựng kết quả lên giao diện.

Người dùng có thể hủy ở bước 1 hoặc bước 3. Một kết quả cũng có thể hoàn thành ở bước 4 nhưng không còn thuộc lượt hiện tại.

Trong ứng dụng của bài, ta chọn ba quy tắc:

| Quy tắc thiết kế của ứng dụng | Cách thực hiện |
| --- | --- |
| Người dùng có thể bỏ lượt hiện tại | Một controller riêng cho mỗi lượt |
| Mỗi lượt có ngân sách chờ hữu hạn | Timer hủy controller nội bộ; dọn timer khi xong |
| Chỉ lượt mới nhất được sửa trạng thái giao diện | So sánh danh tính đối tượng lượt, kể cả trong catch/finally |

Đây là chính sách của ví dụ, không phải mặc định tự có khi thêm một thuộc tính signal.

### Luồng quyết định của một lượt đọc

```mermaid
flowchart TD
    A["Bắt đầu lượt mới"] --> B["Yêu cầu hủy lượt cũ; tạo job và controller mới"]
    B --> C["Tạo ngân sách con; nhận signal cha"]
    C --> D{"Signal đã hủy?"}
    D -->|Có| E["Từ chối bằng reason đã chọn"]
    D -->|Không| F["Chờ metadata rồi kiểm tra HTTP"]
    F --> G{"HTTP đúng hợp đồng?"}
    G -->|Không| H["Cancel body fixture chưa dùng; giữ lỗi HTTP"]
    G -->|Có| I["Đọc JSON; kiểm tra dữ liệu và checkpoint hủy"]
    C -.-> J["Hủy thủ công hoặc callback ngân sách"]
    J -.-> E
    E --> N["Finally của readCatalog dọn timer và listener"]
    H --> N
    I --> N
    N --> K{"Job còn sở hữu UI?"}
    K -->|Không| M["Bỏ kết quả hoặc lỗi cũ; không sửa UI mới"]
    K -->|Có| O{"Đã nhận items và signal cha chưa hủy?"}
    O -->|Có| L["Commit danh sách"]
    O -->|Không| R["Báo lỗi thuộc lượt hiện tại; không commit nếu đã hủy"]
    L --> P["Finally của begin kết thúc lượt nếu còn sở hữu UI"]
    R --> P
```

Sơ đồ gộp các nhánh kiểm soát để dễ đọc; checkpoint và finally cụ thể nằm trong mã hoàn chỉnh. Một timer chỉ có cơ hội phát tín hiệu khi callback của nó được chạy, không thể ngắt ngang JavaScript đồng bộ.

### Controller phát lệnh, signal truyền trạng thái

AbortController có signal để chuyển cho công việc chấp nhận hủy. Gọi abort(reason) chuyển signal sang trạng thái đã hủy; reason có thể là giá trị JavaScript. Hủy là một chiều: muốn chạy lại, tạo controller mới. API nhận signal phải có cách hợp tác với tín hiệu đó. [WHATWG DOM: AbortController và AbortSignal](https://dom.spec.whatwg.org/#aborting-ongoing-activities).

```javascript
const controller = new AbortController();
const signal = controller.signal;

const reason = new DOMException("Người dùng bỏ lượt đọc", "AbortError");
controller.abort(reason);

console.log(signal.aborted);          // true
console.log(signal.reason === reason); // true

try {
  signal.throwIfAborted();
} catch (error) {
  console.log(error === reason);      // true
}

// abort lần nữa không biến signal thành signal mới.
controller.abort(new Error("Lý do đến sau"));
console.log(signal.reason === reason); // true
```

Đoạn trên không khởi tạo yêu cầu nào. Nó chỉ minh họa trạng thái và lý do hủy trong cùng môi trường JavaScript.

### Hủy không phải hoàn tác

Giả sử một ứng dụng thật vừa gửi yêu cầu thay đổi dữ liệu. Việc phía trình duyệt không còn chờ kết quả không chứng minh dịch vụ chưa nhận hoặc chưa xử lý nó. Đừng từ chữ “đã hủy” trên giao diện suy ra “dữ liệu đã trở về như cũ”.

Vì vậy, lab chỉ **đọc** dữ liệu nhúng. Không thay fixture bằng URL thật để thử. Với nghiệp vụ ghi, việc đối chiếu kết quả, chống trùng lặp và hoàn tác cần hợp đồng riêng; không thuộc cơ chế hủy trong bài.

## 2. Fetch và đọc body không kết thúc cùng thời điểm

Trong Fetch API, có phản hồi không đồng nghĩa body đã được đọc hết. Hủy có thể tác động khi còn chờ phản hồi hoặc khi đang tiêu thụ body. Một Promise đã fulfilled không quay lại rejected; lỗi khi đọc body thuộc Promise đọc body. [WHATWG Fetch: fetch methods và abort](https://fetch.spec.whatwg.org/#fetch-method).

Khi tích hợp Fetch thật, signal nằm trong đối tượng tùy chọn của lời gọi: `fetch(input, { signal: controller.signal })`. `input` phải thuộc môi trường thử nghiệm mà bạn được phép dùng; dòng minh họa này không được thực thi trong lab.

Trong lab, ta giữ cách tách đó bằng hai lệnh await:

```javascript
// Đoạn này dùng các hàm trong HTML hoàn chỉnh ở mục 5.
async function readOneFixture() {
  const controller = new AbortController();

  const response = await fixtureFetch("fast", {
    signal: controller.signal
  });
  const data = await response.json();

  return data;
}
```

fixtureFetch là hàm do bài viết, không phải bí danh của fetch. Nó dựng Response bằng ReadableStream và tạo độ trễ bằng timer. Ta chủ động nối signal vào cả chờ metadata lẫn bộ phát body.

| Điểm hủy trong fixture | Kết quả mà bài thiết kế |
| --- | --- |
| Signal đã hủy trước khi bắt đầu | Từ chối trước khi tạo lượt chờ |
| Đang chờ metadata | Dọn timer metadata, Promise fixture bị từ chối |
| Response đã có, body chưa đến | Báo lỗi stream; response.json() bị từ chối |
| Body đã đọc xong | Checkpoint vẫn có thể từ chối lượt trước khi commit |
| Lượt cũ hoàn thành nhưng đã có lượt mới | Không sửa giao diện, dù transport có bỏ qua hủy |

Không dùng fixture để kết luận một trình duyệt thật đã đóng kết nối theo cách nào.

## 3. Timeout phải có phạm vi rõ ràng

“Timeout 1 giây” có thể chỉ là ngân sách chờ metadata, hoặc kéo dài tới khi đọc body xong. Lab chọn ngân sách **toàn lượt đọc**: bắt đầu trước transport, kết thúc sau đọc JSON và kiểm tra dữ liệu.

Timer không ngắt giữa một phép tính JavaScript đồng bộ dài. Vì vậy, ngân sách này không phải cam kết cưỡng chế hoàn tất phân tích JSON đúng một mốc thời gian thực. Kích thước fixture cố định và nhỏ để không che lấp vấn đề đó.

### Không chỉ đua Promise

Mẫu sau biểu diễn việc bên gọi không muốn chờ thêm, nhưng tự nó không truyền lệnh hủy cho công việc thua cuộc:

```javascript
// Ví dụ phản chứng về cấu trúc, không gọi transport.
function stopWaitingOnly(workPromise, delayPromise) {
  return Promise.race([workPromise, delayPromise]);
}
```

Nếu workPromise vẫn giữ timer, stream hoặc callback, chúng có thể còn hoạt động. Thiết kế trong lab gắn ngân sách với controller và có dispose để giải phóng phần tài nguyên do ngân sách sở hữu.

### Dọn tài nguyên là một phần của kết quả đúng

Một lượt thành công nhanh không được giữ timer timeout để vài giây sau mới phát lệnh hủy. Một lượt đã xong không nên còn listener trên signal cha. Một lỗi HTTP trong fixture cũng không cần tiếp tục chờ body không dùng.

Các callback timer không được bảo đảm chạy đúng thời điểm yêu cầu; công việc khác và trạng thái trang có thể làm chúng chạy muộn. Bài không dùng thời gian đo được để chứng nhận deadline cứng. [WHATWG HTML: Timers](https://html.spec.whatwg.org/multipage/timers-and-user-prompts.html#timers).

## 4. Phân loại kết quả theo hợp đồng của mình

Lab tạo một đối tượng TimeoutError riêng cho mỗi ngân sách. Nếu chính đối tượng đó trở thành reason của signal nội bộ, ngân sách ghi nhận loại timeout. Nếu reason đến từ controller cha, đó là hủy từ bên gọi.

Khi bắt lỗi, mã chỉ chuyển nó thành kết quả hủy nếu **lỗi trùng reason theo Object.is**. Một lỗi JSON độc lập không được đổi tên thành timeout chỉ vì nhìn thấy signal đã hủy ở một thời điểm sau.

Đây là quy ước có thể kiểm chứng vì fixture và checkpoint của lab truyền nguyên reason trong cùng môi trường. Không áp dụng phép so sánh danh tính như bảo đảm phổ quát cho mọi thư viện, phiên bản nền tảng hoặc cầu nối qua môi trường thực thi.

| Kết quả của lab | Thông báo giao diện | Có tự thử lại? |
| --- | --- | --- |
| Dữ liệu hợp lệ | Danh sách ba khóa học | Không |
| Người dùng nhấn Hủy | Đã hủy lượt đọc | Không |
| Timer ngân sách hủy lượt | Hết ngân sách chờ | Không |
| Fixture HTTP 503 | Phản hồi HTTP 503 | Không |
| Body JSON không hoàn chỉnh | Dữ liệu JSON không hợp lệ | Không |
| Lượt bị thay thế | Im lặng; lượt mới sở hữu giao diện | Không |

Hủy do thay lượt không phải lỗi cần làm người dùng đọc thêm một thông báo lỗi cũ.

## 5. Ví dụ hoàn chỉnh: đọc danh mục ngoại tuyến

**Hành trình đầu-cuối:** chọn Chậm body với ngân sách 1000 ms rồi gửi. Theo lịch callback bình thường của fixture, nhật ký đi qua chờ metadata và đọc body, sau đó báo hết ngân sách, không có khóa học nào được commit. Chuyển sang Nhanh, giữ 1000 ms và gửi lượt mới: đầu ra mong đợi là ba ID dom/events/fetch cùng tiêu đề trong CATALOG, dòng “Hoàn tất: 3 khóa học” và nút Hủy bị tắt. Mọi bước dùng cùng một tệp và dữ liệu nhúng, không có môi trường dịch vụ phải chuẩn bị.

Lưu toàn bộ khối dưới thành một tệp HTML rồi mở trong trình duyệt có AbortController, phương thức signal.throwIfAborted(), ReadableStream, Response và TextEncoder. Tệp không tải thư viện, phông chữ hay dữ liệu ngoài. Chính sách connect-src ngăn kết nối từ tài liệu; mã cũng không gọi fetch.

Các ca cố định:

- Nhanh: metadata sau 100 ms, body sau thêm 100 ms.
- Chậm metadata: chờ 2500 ms trước metadata.
- Chậm body: metadata sau 100 ms, body sau thêm 2500 ms.
- HTTP 503: lỗi trạng thái giả lập.
- JSON lỗi: body cố tình chưa hoàn chỉnh.

Những con số là tham số lập lịch của fixture, không phải dự đoán thời gian quan sát chính xác. Chọn ngân sách 1000 ms để quan sát tương quan giữa các ca trong trang đang hoạt động bình thường.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta http-equiv="Content-Security-Policy"
        content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'none'; base-uri 'none'; form-action 'none'">
  <title>Hủy lượt đọc danh mục ngoại tuyến</title>
  <style>
    body { max-width: 48rem; margin: 2rem auto; padding: 0 1rem;
           font: 1rem/1.6 system-ui, sans-serif; }
    label { display: block; margin-top: 1rem; }
    select, input, button { font: inherit; padding: .45rem; }
    button { margin: 1rem .4rem 0 0; }
    :focus-visible { outline: 3px solid #1256ad; outline-offset: 3px; }
    #status { padding: .75rem; background: #eef3fb; }
    #trace { white-space: pre-wrap; overflow-wrap: anywhere; }
  </style>
</head>
<body>
  <h1>Đọc danh mục ngoại tuyến</h1>
  <p>Chỉ dùng dữ liệu nhúng. Gửi lượt mới sẽ thay lượt đang chạy.</p>

  <form id="reader">
    <label for="scenario">Tình huống</label>
    <select id="scenario">
      <option value="fast">Nhanh</option>
      <option value="slow-head">Chậm metadata</option>
      <option value="slow-body">Chậm body</option>
      <option value="http-error">HTTP 503</option>
      <option value="bad-json">JSON lỗi</option>
    </select>

    <label for="budget">Ngân sách chờ, mili giây</label>
    <input id="budget" type="number" min="50" max="5000"
           step="1" value="1000" required>
    <div>
      <button type="submit">Đọc / thay lượt</button>
      <button id="cancel" type="button" disabled>Hủy lượt hiện tại</button>
    </div>
  </form>

  <p id="status" role="status" aria-live="polite">Chưa đọc danh mục.</p>
  <ul id="items"></ul>
  <h2>Nhật ký của lượt hiện tại</h2>
  <pre id="trace">Chưa có sự kiện.</pre>

  <script>
    "use strict";

    const CATALOG = Object.freeze([
      Object.freeze({ id: "dom", title: "Làm quen DOM" }),
      Object.freeze({ id: "events", title: "Sự kiện trong trình duyệt" }),
      Object.freeze({ id: "fetch", title: "Đọc dữ liệu với Fetch" })
    ]);

    const SPECS = Object.freeze({
      fast: Object.freeze({ head: 100, body: 100, status: 200 }),
      "slow-head": Object.freeze({ head: 2500, body: 100, status: 200 }),
      "slow-body": Object.freeze({ head: 100, body: 2500, status: 200 }),
      "http-error": Object.freeze({ head: 100, body: 2500, status: 503 }),
      "bad-json": Object.freeze({ head: 100, body: 100, status: 200 })
    });

    function getSpec(key) {
      if (typeof key !== "string" || !Object.hasOwn(SPECS, key)) {
        throw new RangeError("Tình huống không thuộc fixture");
      }
      return SPECS[key];
    }

    function abortableDelay(ms, signal, clock = globalThis) {
      return new Promise((resolve, reject) => {
        signal.throwIfAborted();
        let timer;
        const cleanup = () => {
          clock.clearTimeout(timer);
          signal.removeEventListener("abort", onAbort);
        };
        const onAbort = () => {
          cleanup();
          reject(signal.reason);
        };
        signal.addEventListener("abort", onAbort, { once: true });
        timer = clock.setTimeout(() => {
          cleanup();
          resolve();
        }, ms);
      });
    }

    async function fixtureFetch(key, { signal, clock = globalThis }) {
      const spec = getSpec(key);
      await abortableDelay(spec.head, signal, clock);
      signal.throwIfAborted();

      const text = key === "bad-json"
        ? '{"items":'
        : JSON.stringify({ items: CATALOG });
      const bytes = new TextEncoder().encode(text);
      let cancelProducer = () => {};

      const stream = new ReadableStream({
        start(controller) {
          let timer;
          let ended = false;

          function cleanup() {
            clock.clearTimeout(timer);
            signal.removeEventListener("abort", onAbort);
          }

          function onAbort() {
            if (ended) return;
            ended = true;
            cleanup();
            controller.error(signal.reason);
          }

          cancelProducer = () => {
            if (ended) return;
            ended = true;
            cleanup();
          };

          if (signal.aborted) {
            onAbort();
            return;
          }
          signal.addEventListener("abort", onAbort, { once: true });
          timer = clock.setTimeout(() => {
            if (ended) return;
            ended = true;
            cleanup();
            controller.enqueue(bytes);
            controller.close();
          }, spec.body);
        },

        cancel() {
          cancelProducer();
        }
      });

      return new Response(stream, {
        status: spec.status,
        headers: { "Content-Type": "application/json; charset=utf-8" }
      });
    }

    function makeBudget(ms, parentSignal, clock = globalThis) {
      if (!Number.isInteger(ms) || ms < 50 || ms > 5000) {
        throw new RangeError("Ngân sách phải là số nguyên từ 50 đến 5000");
      }

      const controller = new AbortController();
      const timeoutReason = new DOMException(
        "Hết ngân sách của lượt đọc", "TimeoutError"
      );
      let timer;
      let disposed = false;

      const forwardAbort = () => {
        controller.abort(parentSignal.reason);
      };

      if (parentSignal?.aborted) {
        forwardAbort();
      } else {
        parentSignal?.addEventListener("abort", forwardAbort, { once: true });
        timer = clock.setTimeout(() => {
          controller.abort(timeoutReason);
        }, ms);
      }

      return {
        signal: controller.signal,

        kind() {
          return Object.is(controller.signal.reason, timeoutReason)
            ? "timeout"
            : "abort";
        },

        dispose() {
          if (disposed) return;
          disposed = true;
          clock.clearTimeout(timer);
          parentSignal?.removeEventListener("abort", forwardAbort);
        }
      };
    }

    class OperationCancelled extends Error {
      constructor(kind, cause) {
        super(kind === "timeout" ? "Hết ngân sách chờ" : "Đã hủy lượt đọc",
              { cause });
        this.name = "OperationCancelled";
        this.kind = kind;
      }
    }

    class HttpStatusError extends Error {
      constructor(status) {
        super("Phản hồi HTTP " + status);
        this.name = "HttpStatusError";
        this.status = status;
      }
    }

    function validateCatalog(data) {
      if (!data || !Array.isArray(data.items) ||
          data.items.length !== CATALOG.length) {
        throw new TypeError("Cấu trúc danh mục không đúng hợp đồng");
      }

      const seen = new Set();
      for (const item of data.items) {
        if (!item || typeof item.id !== "string" ||
            typeof item.title !== "string" ||
            item.title.length < 1 || item.title.length > 100 ||
            !CATALOG.some(row => row.id === item.id) ||
            seen.has(item.id)) {
          throw new TypeError("Mục danh mục không hợp lệ");
        }
        seen.add(item.id);
      }
      return data.items;
    }

    async function readCatalog({
      scenario,
      signal,
      timeoutMs,
      onStage = () => {},
      clock = globalThis,
      transport = fixtureFetch
    }) {
      getSpec(scenario);
      const budget = makeBudget(timeoutMs, signal, clock);
      let response;

      try {
        budget.signal.throwIfAborted();
        onStage("Đang chờ metadata");
        response = await transport(scenario, {
          signal: budget.signal, clock
        });
        budget.signal.throwIfAborted();

        if (!response.ok) {
          // Lab không dùng body lỗi. Dừng bộ phát body của fixture.
          await response.body?.cancel();
          throw new HttpStatusError(response.status);
        }

        onStage("Đã có metadata; đang đọc body");
        const data = await response.json();
        budget.signal.throwIfAborted();

        const items = validateCatalog(data);
        budget.signal.throwIfAborted();
        return items;
      } catch (error) {
        if (budget.signal.aborted &&
            Object.is(error, budget.signal.reason)) {
          throw new OperationCancelled(budget.kind(), error);
        }
        throw error;
      } finally {
        budget.dispose();
        // Phòng trường hợp đã có Response nhưng chưa bắt đầu đọc body.
        // Với fixture này cancel là cleanup hữu hạn, không gọi dịch vụ.
        if (response?.body && !response.bodyUsed) {
          try {
            await response.body.cancel();
          } catch {
            // Stream đã lỗi vẫn không được che mất kết quả chính.
          }
        }
      }
    }

    const form = document.querySelector("#reader");
    const scenarioInput = document.querySelector("#scenario");
    const budgetInput = document.querySelector("#budget");
    const cancelButton = document.querySelector("#cancel");
    const statusNode = document.querySelector("#status");
    const itemsNode = document.querySelector("#items");
    const traceNode = document.querySelector("#trace");

    let active = null;
    let sequence = 0;

    function renderItems(items) {
      const nodes = items.map(item => {
        const li = document.createElement("li");
        li.textContent = item.id + ": " + item.title;
        return li;
      });
      itemsNode.replaceChildren(...nodes);
    }

    function messageFor(error) {
      if (error instanceof OperationCancelled) return error.message;
      if (error instanceof HttpStatusError) return error.message;
      if (error instanceof SyntaxError) return "Dữ liệu JSON không hợp lệ";
      return "Không hoàn tất lượt đọc theo hợp đồng";
    }

    async function begin(scenario, timeoutMs) {
      active?.controller.abort(
        new DOMException("Lượt mới đã thay lượt cũ", "AbortError")
      );

      const job = {
        id: ++sequence,
        controller: new AbortController(),
        trace: []
      };
      active = job;
      cancelButton.disabled = false;
      renderItems([]);

      const record = text => {
        if (active !== job) return;
        job.trace.push(text);
        traceNode.textContent = job.trace.join("\n");
        statusNode.textContent = "Lượt " + job.id + ": " + text;
      };

      try {
        record("Bắt đầu");
        const items = await readCatalog({
          scenario,
          signal: job.controller.signal,
          timeoutMs,
          onStage: record
        });

        // Quyền commit tách biệt với cơ chế tiết kiệm công việc.
        if (active !== job || job.controller.signal.aborted) return;
        renderItems(items);
        record("Hoàn tất: " + items.length + " khóa học");
      } catch (error) {
        if (active !== job) return;
        record(messageFor(error));
      } finally {
        // Lượt cũ không được tắt nút Hủy của lượt mới.
        if (active === job) {
          active = null;
          cancelButton.disabled = true;
        }
      }
    }

    form.addEventListener("submit", event => {
      event.preventDefault();
      if (!form.reportValidity()) return;

      const timeoutMs = Number(budgetInput.value);
      if (!Number.isInteger(timeoutMs) ||
          timeoutMs < 50 || timeoutMs > 5000) {
        statusNode.textContent = "Nhập số nguyên từ 50 đến 5000";
        return;
      }
      const scenario = scenarioInput.value;
      if (!Object.hasOwn(SPECS, scenario)) return;

      // begin bắt các lỗi nghiệp vụ của lượt; không bỏ Promise chưa xử lý.
      void begin(scenario, timeoutMs);
    });

    cancelButton.addEventListener("click", () => {
      active?.controller.abort(
        new DOMException("Người dùng hủy lượt hiện tại", "AbortError")
      );
    });

    addEventListener("pagehide", () => {
      active?.controller.abort(
        new DOMException("Trang không còn hoạt động cho lượt này", "AbortError")
      );
    });
  </script>
</body>
</html>
```

### 5.1. Quan sát mà không phỏng đoán

Thử mỗi hàng như một ca riêng, để trang ở phía trước và không cố bấm sát mốc timeout:

| Dữ kiện thao tác | Kết quả mong đợi theo logic lab |
| --- | --- |
| Nhanh, ngân sách 1000 | Hiện ba mục; nút Hủy trở lại disabled |
| Chậm metadata, ngân sách 1000 | Có dòng chờ metadata rồi hết ngân sách; không có danh sách |
| Chậm body, ngân sách 1000 | Có dòng “đã có metadata” trước khi hết ngân sách |
| Chậm body, ngân sách 5000 | Hiện ba mục sau khi body đến |
| Chậm metadata, nhấn Hủy sớm | Báo đã hủy; không chờ hết 2500 ms của fixture |
| HTTP 503, ngân sách 1000 | Báo HTTP 503; bộ phát body được cancel |
| JSON lỗi, ngân sách 1000 | Báo JSON không hợp lệ, không đổi thành hủy |
| Chậm body, rồi gửi lượt Nhanh | Chỉ nhật ký/kết quả của lượt Nhanh được hiện |
| Nhấn Hủy sau khi hoàn tất | Nút đã disabled; dữ liệu thành công không tự biến mất |

Nếu một timer đến muộn do môi trường, nhật ký có thể khác về thời điểm. Hãy ghi lại thứ tự sự kiện và điều kiện trang, không khẳng định đây là phép đo tốc độ mạng.

### 5.2. Tại sao cần cả abort và quyền commit?

Trong fixture hiện tại, công việc có hợp tác hủy nên lượt cũ thường dừng sớm. Nhưng begin vẫn kiểm tra active !== job sau await.

Hai cơ chế bảo vệ hai điều:

- abort yêu cầu giảm công việc không còn cần.
- active quyết định ai được sửa giao diện.

Một transport tùy biến có thể không nhận signal, nhận mà bỏ qua, hoặc hoàn thành trước khi callback hủy được xử lý. Kiểm tra quyền commit vẫn có ý nghĩa trong các trường hợp đó.

Ngay cả catch và finally cũng có thể làm hỏng lượt mới. Nếu finally của lượt cũ luôn tắt nút Hủy, người dùng sẽ mất khả năng hủy lượt đang chạy. Bởi vậy, điều kiện sở hữu không chỉ đặt trước renderItems.

### 5.3. Vì sao dispose không gọi abort?

Hoàn tất thành công và bị hủy là hai trạng thái nghiệp vụ khác nhau. dispose chỉ giải phóng timer/listener do ngân sách tạo ra. Nó không đổi một lượt thành công thành lượt bị hủy, không báo lỗi giả và có thể gọi lại mà không gây tác dụng mới.

Controller cha thuộc giao diện. Ngân sách con không gọi abort lên controller cha; timeout của một lượt không được tùy tiện hủy các công việc khác đang dùng cùng signal cha.

### 5.4. Lý do cancel body ở nhánh HTTP

HTTP 503 của fixture vẫn có stream body đang chờ timer. Vì bài chỉ cần mã trạng thái, đọc body không đem lại dữ liệu cần thiết. response.body.cancel() yêu cầu bộ phát kết thúc và dọn timer của nó.

Đây không phải lời khuyên bỏ mọi body lỗi trong sản phẩm. Một API thật có thể định nghĩa body lỗi hữu ích; hãy quyết định đọc có giới hạn hay cancel theo hợp đồng. Không đọc một body hai lần chỉ để thử các nhánh.

### 5.5. Kết quả không được chèn thành HTML

Lab tạo li và gán textContent. Nó không lấy chuỗi dữ liệu làm markup. Fixture cũng cố định danh sách mã khóa học và không nhận URL tùy ý.

role=status cùng vùng nhật ký giúp quan sát trạng thái, nhưng không chứng minh khả năng tiếp cận đã đạt yêu cầu. Cần thao tác bằng bàn phím và công nghệ hỗ trợ trong trình duyệt mục tiêu trước khi đưa thiết kế vào sử dụng thật.

## 6. AbortSignal.timeout và AbortSignal.any

Khi môi trường hỗ trợ, timeout tạo signal hết hạn; any kết hợp các nguồn hủy. Nguồn làm signal kết hợp bị hủy quyết định reason. Trước khi dùng các phương thức tĩnh, kiểm tra khả năng hỗ trợ bằng typeof, không đoán qua tên trình duyệt. [WHATWG DOM: AbortSignal](https://dom.spec.whatwg.org/#interface-abortsignal).

Đoạn thay thế sau chạy với fixtureFetch của HTML. Nó minh họa cách ghép tín hiệu, không thay toàn bộ cơ chế giao diện:

```javascript
async function readUsingStaticSignals(scenario, parentSignal) {
  if (typeof AbortSignal.timeout !== "function" ||
      typeof AbortSignal.any !== "function") {
    throw new Error("Chọn cách makeBudget của lab trong môi trường này");
  }

  const deadline = AbortSignal.timeout(1000);
  const signal = parentSignal
    ? AbortSignal.any([parentSignal, deadline])
    : deadline;
  let response;

  try {
    signal.throwIfAborted();
    response = await fixtureFetch(scenario, { signal });
    signal.throwIfAborted();

    if (!response.ok) {
      await response.body?.cancel();
      throw new HttpStatusError(response.status);
    }

    const data = await response.json();
    signal.throwIfAborted();
    return validateCatalog(data);
  } finally {
    if (response?.body && !response.bodyUsed) {
      try { await response.body.cancel(); } catch {}
    }
  }
}
```

Có ba giới hạn cần nêu rõ khi chọn phương án:

1. Đoạn thay thế không tạo controller cho signal timeout và không có API clear trực tiếp giống clearTimeout của ngân sách thủ công.
2. Không dùng một giá trị duration để hứa hẹn deadline đồng hồ cứng khi trang bị treo hoặc không hoạt động. Muốn chính sách theo thời gian lịch qua nhiều lần rời trang, phải định nghĩa thêm cách kiểm tra khi tiếp tục.
3. Ví dụ này không tự đổi lỗi thành OperationCancelled. Bên gọi phải chọn chính sách phân loại phù hợp với hợp đồng truyền lỗi mà mình đã kiểm chứng.

Không kết hợp code của hai phương án bằng cách tạo thêm một timer vô chủ. Chọn một chủ sở hữu cho ngân sách.

## 7. Tự kiểm chứng từng lớp

Đọc hết mã không tương đương đã thử trình duyệt. Ta có thể kiểm tra các hàm nền độc lập bằng các tín hiệu và bộ lập lịch do mình điều khiển.

### 7.1. Kiểm tra hợp đồng signal tối thiểu

Đặt hàm dưới trong cùng script của lab và gọi từ Console khi muốn chạy. Nó không gửi yêu cầu và không thay giao diện.

```javascript
function checkSignalBasics() {
  let passed = 0;
  const check = (condition, label) => {
    if (!condition) throw new Error("Không đạt: " + label);
    passed += 1;
  };

  const parent = new AbortController();
  const calls = new Map();
  let nextId = 0;
  const clock = {
    setTimeout(fn) {
      const id = ++nextId;
      calls.set(id, fn);
      return id;
    },
    clearTimeout(id) {
      calls.delete(id);
    }
  };

  const firstReason = { kind: "user-test" };
  const budget = makeBudget(1000, parent.signal, clock);
  check(calls.size === 1, "một timer ngân sách");
  parent.abort(firstReason);
  check(budget.signal.aborted, "chuyển hủy cha xuống con");
  check(budget.signal.reason === firstReason, "giữ đúng reason");

  budget.dispose();
  budget.dispose();
  check(calls.size === 0, "dọn timer, dispose lặp an toàn");

  const expired = makeBudget(1000, undefined, clock);
  const fire = calls.values().next().value;
  fire();
  check(expired.signal.aborted, "callback hết ngân sách");
  check(expired.kind() === "timeout", "phân loại reason nội bộ");
  expired.dispose();

  const completed = makeBudget(1000, undefined, clock);
  completed.dispose();
  check(!completed.signal.aborted, "dọn không có nghĩa hủy");
  check(calls.size === 0, "không còn timer trong clock giả");

  return { passed };
}
```

Kết quả theo hợp đồng của hàm là passed: 8. Clock giả chỉ giữ và gọi callback theo yêu cầu; nó không chứng minh độ chính xác timer của trình duyệt.

### 7.2. Kiểm tra async cần điều khiển thứ tự

Để kiểm tra chậm body, cần cho timer metadata chạy, nhường các microtask để có Response, rồi mới phát hủy trước timer body. Nếu chỉ phát tất cả timer liền một lượt, ca thử có thể bỏ qua trạng thái đang cần kiểm tra.

Một ma trận hữu ích:

| Nhóm | Cần đối chiếu |
| --- | --- |
| Signal đã hủy | Transport không bắt đầu, không giữ timer |
| Hủy trước metadata | Timer chờ bị xóa; lỗi gốc đúng reason |
| Hủy trong body | Promise json bị từ chối; bộ phát body dọn listener/timer |
| Thành công | Ba ID duy nhất; không timer chờ thừa |
| HTTP | Nhận đúng status; không cần chạy timer body lỗi |
| JSON | Lỗi cú pháp giữ loại riêng |
| Hai lượt chồng nhau | Lượt cũ không ghi danh sách, thông báo hoặc trạng thái nút |
| Dispose | Gọi hai lần không phát hủy mới, không làm hỏng cha |

### 7.3. Phần vẫn phải thử trong trình duyệt thật

- Form được kiểm tra dữ liệu đầu vào như mong đợi.
- Nhấn Enter gửi form; nút Hủy hoạt động bằng bàn phím.
- Vùng trạng thái được công nghệ hỗ trợ thông báo hợp lý, không quá ồn.
- Thay lượt liên tục không đưa focus tới chỗ bất ngờ.
- Rời và quay lại trang có hành vi phù hợp với yêu cầu sản phẩm.
- Nền tảng thật có các phương thức signal đang định sử dụng.
- Khi tích hợp transport thật được phép, phản hồi/đọc body/hủy được kiểm tra trên môi trường thử nghiệm do mình quản lý.

Các kiểm tra Node với Response hoặc DOM giả, nếu có, chỉ là bằng chứng cho phần tương ứng. Không ghi “đã kiểm thử trình duyệt” từ chúng.

## Lỗi thường gặp và cách sửa

| Biểu hiện | Chẩn đoán trong phạm vi bài | Hướng sửa |
| --- | --- | --- |
| Mọi lượt sau đều hủy ngay | Tái dùng controller đã abort | Tạo controller cho mỗi lượt |
| Timeout không dừng công việc nền | Chỉ race hai Promise | Truyền signal tới công việc và dọn tài nguyên sở hữu |
| Chỉ chờ metadata mới có timeout | Dọn ngân sách trước await json | Đặt dispose sau toàn pipeline đã chọn |
| Bấm hủy nhưng danh sách cũ vẫn xuất hiện | Không kiểm tra quyền commit | Gắn job riêng và kiểm tra active trước mỗi cập nhật |
| Lượt mới đang chạy nhưng Hủy bị disabled | finally của lượt cũ thay UI | finally chỉ sửa UI nếu còn sở hữu |
| HTTP lỗi vẫn để timer body chạy | Bỏ Response chưa đọc mà không quyết định cleanup | Đọc có chủ đích hoặc cancel theo contract |
| JSON lỗi lại hiện “hết giờ” | Phân loại chỉ qua trạng thái signal muộn | Giữ lỗi độc lập; chỉ map reason theo hợp đồng đã kiểm chứng |
| Chạy thành công vẫn nhận callback timeout | Thiếu finally/dispose | Dọn timer/listener trên mọi nhánh |
| Một nút Hủy làm dừng các phần không liên quan | Chia sẻ controller quá rộng | Nhóm vòng đời rõ; tạo ngân sách con, không hủy cha |
| Đã hủy client nên cho rằng server chưa ghi | Nhầm ngừng chờ với hoàn tác | Đối chiếu nghiệp vụ riêng; không tự thử lại thao tác ghi |

Không giải quyết lỗi bằng cách nuốt mọi catch. Một trạng thái “không hoàn tất” trung thực vẫn tốt hơn danh sách không rõ thuộc lượt nào.

## Bài thực hành

Mỗi bài bắt đầu từ một bản sao HTML gốc. Không cộng dồn sửa đổi và không nối sang dịch vụ thật.

### Bài 1. Dự đoán hai điểm hủy

Dùng ngân sách 1000 ms với hai ca Chậm metadata và Chậm body. Viết trước dòng nhật ký cuối cùng có thể xuất hiện **trước thông báo hết ngân sách**, rồi thử trên trang đang hoạt động.

Ghi kết quả dưới dạng thứ tự trạng thái, không yêu cầu mốc thời gian chính xác. Giải thích vì sao có Response chưa đủ để xóa ngân sách.

### Bài 2. Đổi lý do hủy mà không đổi cách nhận diện

Giữ ca Chậm body, ngân sách 5000 ms. Trong handler nút Hủy, thay DOMException bằng đối tượng cố định:

```javascript
const manualReason = Object.freeze({ kind: "manual", from: "cancel-button" });
```

Đặt manualReason một lần ở cùng script và dùng đúng đối tượng đó khi abort. Đầu ra cần có: thông báo “Đã hủy lượt đọc”, danh sách rỗng và nút Hủy bị tắt. Ở lớp readCatalog, xác minh lỗi là OperationCancelled với kind bằng abort và cause đúng manualReason; không gán nhầm timeout dù đối tượng không có name.

Không đổi makeBudget để so sánh chuỗi message.

### Bài 3. Kiểm tra transport bỏ qua hủy

Viết một transport thử nghiệm **không có mạng**. Nó chờ bằng một timer thường 400 ms rồi trả Response JSON hợp lệ từ CATALOG, bỏ qua signal nhận vào. Gọi readCatalog với tùy chọn transport này, scenario fast và timeoutMs bằng 100; đầu ra cần có là OperationCancelled loại timeout sau khi transport hữu hạn trả về, không phải danh sách ba mục.

Tiếp theo, xét trường hợp công việc đã trả items trước khi begin tiếp tục nhưng một lượt mới đã được tạo. Nêu điều kiện nào trong begin vẫn ngăn lượt cũ commit. Không được bỏ cả abort lẫn kiểm tra active chỉ vì fixture thường dừng đúng.

### Bài 4. Ngân sách không được hủy cha

Tạo controller cha, gọi makeBudget với clock giả trong checkSignalBasics. Kích hoạt callback timeout của ngân sách.

Chứng minh hai điều: signal con đã hủy loại timeout; parent.signal.aborted vẫn false. Dọn ngân sách và kiểm tra không còn timer. Không cần timer thật.

### Bài 5. Tiêu chí thử lại thủ công

Đổi chữ nút gửi thành “Thử lượt mới”, giữ nguyên việc mỗi lần gửi tạo một controller mới. Từ ca hết ngân sách, chọn Nhanh rồi gửi lại.

Đầu ra cần ghi nhận là job.id tăng, một controller khác được tạo, ba khóa học xuất hiện và nút Hủy trở lại disabled sau khi lượt Nhanh xong. Không đòi mốc thời gian callback chính xác. Viết ra vì sao đây là một lượt đọc mới, không phải “khôi phục” signal cũ. Nêu vì sao không suy rộng hành vi này thành tự thử lại thao tác ghi ở một ứng dụng thật.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

Các tên hàm và biến dưới đây thuộc cùng script của bản sao HTML; không dán rời chúng vào một module khác rồi giả định cùng scope. Các đoạn kiểm tra là phần bổ sung tự chọn, không tự chạy khi mở trang.


### Bài 1

Chậm metadata chưa qua await fixtureFetch nên chưa ghi dòng “Đã có metadata; đang đọc body”. Chậm body đã qua điểm đó nhưng đang đợi response.json(). Trong cả hai ca, ngân sách còn thuộc lượt cho tới finally. Nếu máy quá bận, không dùng kết quả thời gian bất thường để đảo ngược ý nghĩa hai await; kiểm tra lại thứ tự callback và điều kiện chạy.

### Bài 2

Đặt manualReason một lần trong cùng script, rồi gọi active?.controller.abort(manualReason). Một lần kiểm tra trực tiếp, dùng các hàm của HTML, có thể viết như sau:

```javascript
async function checkManualReason() {
  const parent = new AbortController();
  const manualReason = Object.freeze({ kind: "manual", from: "cancel-button" });
  const work = readCatalog({
    scenario: "slow-body", signal: parent.signal, timeoutMs: 5000
  });
  parent.abort(manualReason);
  try {
    await work;
    throw new Error("Phải từ chối lượt đã hủy");
  } catch (error) {
    if (!(error instanceof OperationCancelled) ||
        error.kind !== "abort" || error.cause !== manualReason) {
      throw error;
    }
    return { kind: error.kind, sameReason: error.cause === manualReason };
  }
}
```

Hàm kiểm tra đường truyền lý do hủy trước metadata; hành trình bấm Hủy khi chậm body vẫn cần thử riêng như đề. Forwarding giữ nguyên đối tượng reason trong lab. makeBudget chỉ coi timeout khi reason trùng đối tượng timeoutReason riêng; do đó kiểu hủy là abort. OperationCancelled không dựa vào tên thuộc tính của manualReason.

### Bài 3

Một transport tối giản trong cùng script:

```javascript
async function ignoringTransport(_scenario, _options) {
  await new Promise(resolve => setTimeout(resolve, 400));
  return new Response(JSON.stringify({ items: CATALOG }), {
    status: 200,
    headers: { "Content-Type": "application/json" }
  });
}
```

Truyền transport: ignoringTransport vào readCatalog trong bản sao đang thử. Với ngân sách 100 ms, transport vẫn giữ timer riêng tới lúc hoàn tất; hủy không tự biến nó thành hợp tác. Sau khi nó trả Response, checkpoint throwIfAborted chặn đọc/commit theo hợp đồng.

Đây là ví dụ có độ trễ dừng hữu hạn, không phải lời khuyên chấp nhận công việc bỏ qua hủy vô thời hạn. Nếu transport không bao giờ settle, pipeline vẫn không đạt finally chỉ nhờ phát signal; phải sửa contract của transport.

Ở lớp begin, điều kiện active !== job bảo vệ quyền commit ngay cả khi items đã có. Điều kiện job.controller.signal.aborted còn bảo vệ lượt hiện tại bị hủy trước khi continuation chạy. Không nhầm bảo vệ UI với việc đã tiết kiệm mọi công việc nền.

### Bài 4

```javascript
function checkChildDoesNotAbortParent() {
  const parent = new AbortController();
  const pending = new Map();
  let id = 0;
  const clock = {
    setTimeout(fn) { pending.set(++id, fn); return id; },
    clearTimeout(key) { pending.delete(key); }
  };

  const budget = makeBudget(1000, parent.signal, clock);
  pending.values().next().value();

  const result = {
    childAborted: budget.signal.aborted,
    kind: budget.kind(),
    parentAborted: parent.signal.aborted
  };
  budget.dispose();

  if (!result.childAborted || result.kind !== "timeout" ||
      result.parentAborted || pending.size !== 0) {
    throw new Error("Quan hệ sở hữu hủy không đúng");
  }
  return result;
}
```

### Bài 5

Mỗi lần gửi chạy begin và tạo đối tượng job/controller mới. Signal cũ vẫn đã hủy; không có bước reset nó. Vì lab chỉ đọc ba mục nhúng, thử lại thủ công không phát sinh giao dịch ngoài. Một thao tác ghi thật có thể đã được xử lý trước lúc client dừng chờ, nên không thể mượn kết luận an toàn đó.

</details>

## Câu hỏi tự kiểm tra

1. Signal đã hủy có thể trở lại trạng thái chưa hủy sau khi gọi dispose() không? Bắt đầu lượt khác cần tạo gì?
2. Promise nhận Response đã fulfilled. Nếu phát hủy trong khi json() đang đọc stream, Promise nào có thể thất bại và Promise nào không đổi trạng thái?
3. Vì sao nhìn thấy signal.aborted trong catch chưa đủ để đổi mọi SyntaxError thành timeout?
4. Tại sao chỉ đặt active !== job trước renderItems chưa đủ bảo vệ một giao diện có nút Hủy?
5. Một transport hoàn toàn bỏ qua signal và không bao giờ settle có tự đi tới finally khi controller.abort() được gọi không?
6. AbortSignal.any() có phải một controller để gọi abort() trên nó, và có chứng minh callback timeout chạy theo deadline đồng hồ cứng không?

<details>
<summary>Đáp án gợi ý cho 6 câu tự kiểm tra</summary>

1. Không. dispose chỉ dọn tài nguyên của ngân sách, không reset signal; lượt mới cần một job/controller mới để không kế thừa trạng thái hủy một chiều.
2. Promise đọc body có thể rejected khi stream bị báo lỗi. Promise đã fulfilled với Response không quay ngược thành rejected; hai bước await đánh dấu hai giai đoạn khác nhau.
3. Lỗi JSON có thể độc lập với việc hủy xảy ra sau. Lab chỉ map lỗi đúng reason của ngân sách bằng Object.is trong cùng môi trường, giữ lỗi không liên quan nguyên loại thay vì đoán qua cờ muộn.
4. catch có thể ghi đè thông báo và finally có thể tắt nút Hủy của lượt mới. Cần kiểm tra quyền sở hữu ở mọi điểm sửa UI, không chỉ danh sách.
5. Không. Abort là yêu cầu hợp tác; await vẫn chờ Promise không settle. Hợp đồng transport phải có đường kết thúc hữu hạn, còn việc bảo vệ UI không đồng nghĩa công việc nền đã dừng.
6. Không cho cả hai. any trả về AbortSignal phụ thuộc các nguồn, không có phương thức abort của controller; lịch callback và tình trạng môi trường vẫn ảnh hưởng thời điểm quan sát. Phương án ngân sách thủ công được chọn khi cần sở hữu timer và dispose rõ ràng.

</details>

## Checklist trước khi xuất bản

- [ ] Mỗi lần gửi tạo controller/job mới; không cố reset hoặc tái dùng signal đã hủy.
- [ ] Signal ngân sách được truyền qua chờ metadata và nguồn body; checkpoint còn tồn tại sau await và trước kết quả cuối.
- [ ] Phạm vi timeout được mô tả là toàn lượt đọc của lab, không phải chỉ thời gian nhận Response hay deadline cưỡng chế JavaScript đồng bộ.
- [ ] Ngân sách chuyển reason của cha xuống con, nhưng timeout con không gọi abort lên controller cha.
- [ ] Thành công, hủy, HTTP, JSON và các ngoại lệ đều đi qua dispose; gọi dispose hai lần không gây hủy mới.
- [ ] Body lỗi không dùng được cancel có chủ đích; không đọc cùng body hai lần để thử các nhánh.
- [ ] Phân loại lỗi chỉ dùng hợp đồng đã kiểm chứng; lỗi JSON độc lập không bị đổi thành timeout vì cờ hủy muộn.
- [ ] try/catch/finally và mọi callback ghi log đều kiểm tra quyền sở hữu để lượt cũ không sửa kết quả, thông báo hoặc nút Hủy của lượt mới.
- [ ] Đầu vào giữ 5 fixture cố định và ngân sách nguyên 50–5000; không thêm URL, credential hoặc lời gọi mạng.
- [ ] Ma trận thử có thành công, hủy trước metadata, hủy trong body, HTTP, JSON, thay lượt và transport không hợp tác hữu hạn.
- [ ] Ghi riêng bằng chứng clock/DOM giả và các mục NOT_TESTED của native browser, giao vận, bàn phím và công nghệ hỗ trợ.
- [ ] Nếu chọn phương thức tĩnh, kiểm tra đúng typeof và chọn một chủ sở hữu ngân sách; không tạo thêm timer vô chủ để ghép hai phương án.

## Kết luận

Một thiết kế hủy tốt không chỉ có lời gọi abort. Nó chỉ rõ ai sở hữu controller, ngân sách bao trùm bước nào, ai dọn tài nguyên và lượt nào còn quyền sửa giao diện.

Trong lab, controller theo lượt xử lý ý định người dùng; ngân sách con xử lý thời gian chờ; fixture hợp tác ở cả metadata lẫn body; finally dọn tài nguyên; danh tính job chặn kết quả lỗi thời. Giữ các vai trò đó tách biệt khi chuyển từ ví dụ học tập sang ứng dụng do mình quản lý.

## Tài liệu tham khảo

- [WHATWG DOM: Aborting ongoing activities](https://dom.spec.whatwg.org/#aborting-ongoing-activities): định nghĩa controller, signal, reason và các phương thức signal. Chính sách nhóm công việc trong bài là thiết kế của lab.
- [WHATWG Fetch: Fetch methods](https://fetch.spec.whatwg.org/#fetch-method): đối chiếu vòng đời fetch, phản hồi và hủy; fixture chỉ mô phỏng một phần hợp đồng, không mô phỏng giao vận.
- [WHATWG HTML: Timers](https://html.spec.whatwg.org/multipage/timers-and-user-prompts.html#timers): đối chiếu timer và lý do không hứa callback đúng hạn tuyệt đối.
