# Sử dụng clone khi lưu và trả về cùng một Response

> **Trọng tâm bài học:** Chia quyền đọc body cho hai bên trước khi một bên bắt đầu tiêu thụ dữ liệu. **Nguyên tắc cốt lõi:** Trả phản hồi cho caller và ghi bản sao vào cache là hai công việc có kết quả riêng; không dùng thành công của việc này để suy ra thành công của việc kia.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt hai biến cùng trỏ một Response với hai Response được tạo bằng clone.
2. Giải thích vì sao bodyUsed bằng false chưa đủ để kết luận body có thể được clone.
3. Đặt điểm clone trước điểm bàn giao cho consumer, và mô tả bên nào sở hữu từng nhánh.
4. Tổ chức ghi cache tùy chọn mà không trì hoãn việc caller bắt đầu đọc phản hồi.
5. Kiểm chứng trường hợp cache chậm, cache từ chối và nguồn body lỗi bằng fixture hữu hạn.
6. Nêu giới hạn bộ nhớ, vòng đời và bằng chứng khi chuyển từ mô hình RAM sang ứng dụng trình duyệt.

## 1. Một giá trị được trả về, hai nhu cầu đọc

Một trang hiển thị bản tin công khai. Caller cần đọc body để vẽ nội dung ngay. Một thành phần khác muốn giữ bản tin cho lần dùng sau. Hai nhu cầu này có thể cùng bắt đầu từ một Response, nhưng không được xem body như một chuỗi đã nằm sẵn trong một thuộc tính để đọc đi đọc lại.

Trong tình huống đó, câu hỏi “có gọi clone không?” chưa đủ. Cần trả lời bốn câu cụ thể hơn:

- Ai nhận Response gốc?
- Ai nhận nhánh dành cho lưu trữ?
- Nhánh lưu có bắt buộc thành công thì caller mới được tiếp tục không?
- Nếu một bên thất bại, hệ thống còn biết bên kia đã làm gì không?

Bài này dựng một phòng thí nghiệm hoàn toàn offline. Tất cả bản tin đều là chuỗi tổng hợp nhỏ. Cổng ghi cache chỉ là một object lưu giá trị trong RAM. Nó không mở CacheStorage, không gửi yêu cầu HTTP, không đọc cookie, không chạm dữ liệu của website khác. URL dưới đuôi .invalid chỉ là khóa giả định để gắn nhãn bản ghi, không phải địa chỉ cần truy cập.

Đầu ra cần đạt không phải một màn hình luôn hiện “thành công”. Đầu ra là màn hình nói đúng từng kết quả: caller đọc được gì, nhánh lưu trả gì, bản cũ trong kho mô phỏng có bị thay không.

### 1.1. Hai cách viết trông gần nhau nhưng mang hợp đồng khác nhau

Đoạn thứ nhất chỉ tạo thêm một tên biến:

```js
const original = new Response("Bản tin mẫu");
const anotherName = original;
console.assert(anotherName === original);
```

Không có một consumer mới với body riêng. Nếu dùng anotherName để đọc, đó vẫn là việc đọc body của original.

Đoạn thứ hai tạo một Response khác:

```js
const original = new Response("Bản tin mẫu");
const forCache = original.clone();
console.assert(forCache !== original);
const texts = await Promise.all([original.text(), forCache.text()]);
console.assert(texts[0] === texts[1]);
```

Ở ví dụ hữu hạn này, cả hai nhánh đọc được cùng nội dung. Chúng không phải hai lượt tải tài nguyên. Không có mạng trong hai đoạn mã.

Theo [Fetch Standard về clone](https://fetch.spec.whatwg.org/#dom-response-clone), clone tạo phản hồi mới; body không dùng được sẽ làm thao tác ném TypeError. Không nên diễn giải việc tạo object mới thành một lời hứa đã sao chép toàn bộ byte vào hai vùng RAM độc lập ngay lập tức.

### 1.2. Hợp đồng của bài

Bài dùng chính sách hẹp:

- Chỉ nguồn do cổng tạo fixture của bài cấp mới được nhận vào đường clone.
- Nguồn text tối đa 128 byte UTF-8, biết từ lúc dựng trong RAM.
- Chỉ status 200 của fixture được đưa vào nhánh ghi.
- Mỗi lượt chỉ có một nhánh caller và tối đa một nhánh cache.
- Không lặp clone để phục hồi một body đã tiêu thụ.
- Không tự lặp ghi khi cổng cache thất bại.
- Bản cũ chỉ thay khi cổng RAM hoàn tất điểm commit của nó.

Các giới hạn này phục vụ việc học có thể kiểm chứng. 128 byte không phải ngưỡng do Cache API đặt ra; status 200 cũng là chính sách riêng của demo, không phải phát biểu rằng put chỉ nhận được 200.

## 2. Body, trạng thái đọc và điểm chia nhánh

### 2.1. Response không đồng nghĩa body đã đọc xong

Một Response gồm những dữ kiện như status, headers và body. Nhận được object chưa có nghĩa toàn bộ nội dung đã được consumer đọc thành công.

Hãy tách ba thời điểm trong bài:

| Thời điểm | Đã biết | Chưa được kết luận |
| --- | --- | --- |
| Cổng nguồn dựng xong Response | Có object để bàn giao | Caller đã đọc được text |
| Clone trả về | Có thêm nhánh theo hợp đồng | Nhánh lưu đã ghi xong |
| Promise đọc hoặc ghi hoàn tất | Kết quả của công việc tương ứng | Mọi bản sao đã bền vững qua khởi động lại |

Nếu đặt một dòng log giữa hai thời điểm rồi đặt tên “saved”, log đó làm mất thông tin quan trọng. Tên trạng thái cần gắn với một điểm xác nhận, không gắn với việc mã đã chạy đến một dòng nhìn có vẻ thuận lợi.

### 2.2. Body đã đọc và body đang có reader không phải cùng một trạng thái

Fetch gọi body không dùng được khi stream của nó đã disturbed hoặc đang locked. Getter bodyUsed phản ánh disturbed, không thay thế câu hỏi về khóa. Đó là lý do clone có thể thất bại dù bodyUsed vẫn false. [Đối chiếu Body mixin](https://fetch.spec.whatwg.org/#body-mixin).

Trong fixture sau, reader mới được lấy nhưng chưa yêu cầu byte:

```js
const response = new Response("Khóa chưa đọc");
const reader = response.body.getReader();
console.assert(response.bodyUsed === false);
console.assert(response.body.locked === true);
let threw = false;
try {
  response.clone();
} catch (error) {
  threw = error instanceof TypeError;
}
console.assert(threw);
reader.releaseLock();
console.assert(await response.text() === "Khóa chưa đọc");
```

Điểm học được không phải “releaseLock là cách sửa mọi lỗi body”. Nó chỉ trả khóa mà reader này đang giữ. Trong ca cụ thể, chưa có lần đọc nào làm thay đổi lịch sử tiêu thụ. Nếu đã đọc body trước đó, trả khóa không tua nội dung về đầu.

Tài liệu [ReadableStream.locked của MDN](https://developer.mozilla.org/en-US/docs/Web/API/ReadableStream/locked) mô tả khóa gắn với việc có reader. Vì vậy, thành phần không sở hữu reader không nên tự tìm cách lấy thêm một reader khác để “xem thử”, cũng không được thu hồi reader của bên khác.

### 2.3. Không lấy bodyUsed làm thước đo byte hoặc thành công

bodyUsed không trả số byte đã nhận, không cho phần trăm tiến độ, không cho biết dữ liệu hợp lệ hay kho đã commit. Trong lab, bạn sẽ thấy body đọc lỗi cũng có thể đã được consumer bắt đầu dùng.

Tài liệu [Response.bodyUsed](https://developer.mozilla.org/en-US/docs/Web/API/Response/bodyUsed) mô tả nó như cờ cho biết body đã được dùng hay chưa. Trong thiết kế bài, cờ đó chỉ tham gia quyết định có được thử chia nhánh; nó không tham gia quyết định bản tin đã lưu.

Một nhánh khác cần xử lý là body null. Ví dụ 204 dựng với null có thể clone mà không có stream để tiêu thụ. Không được ép mọi phản hồi vào câu “mỗi lần text là một lần tiêu hết stream” mà quên trường hợp không có body. Demo chính chủ động nhận text 200, kể cả chuỗi rỗng, để tránh trộn ca này với bài toán nullable body.

### 2.4. Chia nhánh không phải tạo hai nguồn độc lập

[Streams Standard](https://streams.spec.whatwg.org/#rs-tee) mô tả tee thành hai nhánh có thể được tiêu thụ riêng. Các nhánh vẫn liên quan tới cùng nguồn. Một lỗi nguồn có thể đến cả hai; clone không sửa một nguồn body đã lỗi.

Từ đó, sản phẩm mẫu cần hai trục kết quả:

| Caller | Nhánh cache | Kết luận trong bài |
| --- | --- | --- |
| Đọc được | Cổng hoàn tất | Hiện nội dung; mô hình RAM đã ghi |
| Đọc được | Cổng thất bại | Hiện nội dung; chưa xác nhận ghi |
| Đọc lỗi | Cổng thất bại | Không có nội dung đọc thành công; không thay bản cũ |
| Đọc được | Chính sách bỏ qua | Hiện nội dung; không cố ghi |
| Đọc lỗi vì đầu vào đã dùng | Không tạo nhánh | Đầu vào không còn đáp ứng quyền đọc |

Không nên nén bảng này thành một boolean ok chung.

## 3. Vẽ quyền sở hữu trước khi viết handler

### 3.1. Một owner cho từng nhánh

Trong bài, prepare không đọc Response gốc. Nó quyết định có tạo nhánh cache hay không rồi trả ngay một object bàn giao:

- response là đúng object caller phải nhận.
- cloned cho biết có tạo nhánh trong lượt này không.
- cacheDone là Promise chứa kết quả nhánh tùy chọn, kể cả khi bỏ qua.

Tên cacheDone cố ý không là saved. Nó có thể trả DISABLED, NO_PORT, PORT_FAILED hoặc PORT_FULFILLED. Mỗi giá trị đều là một kết quả đã phân loại, không phải thành công mặc định.

Nhánh gốc thuộc caller sau điểm bàn giao. Nhánh clone thuộc công việc ghi khi cổng chấp nhận nó. Khi cổng từ chối trước lúc đọc, helper của lab thu hồi byte của nhánh còn chưa dùng bằng cách đọc hết fixture nhỏ. Nó không lấy lại body gốc để bù cho lỗi cache.

### 3.2. Sơ đồ đường đi

```mermaid
flowchart TD
    A[Response từ fixture nhỏ] --> B{Có bật lưu?}
    B -- Không --> C[Trả gốc và DISABLED]
    B -- Có --> D{Đúng nguồn và chính sách?}
    D -- Không --> E[Trả gốc và trạng thái bỏ qua]
    D -- Có --> F{Body đang dùng hoặc khóa?}
    F -- Có --> G[Không clone]
    F -- Không --> H{Có cổng ghi?}
    H -- Không --> I[Trả gốc và NO_PORT]
    H -- Có --> J[Clone trước bàn giao]
    J --> K[Caller sở hữu gốc]
    J --> L[Cổng ghi sở hữu nhánh cache]
    K --> M[READ_OK hoặc READ_FAILED]
    L --> N{Cổng ghi hoàn tất?}
    N -- Có --> O[PORT_FULFILLED]
    N -- Không --> P[PORT_FAILED và mô tả cleanup]
    M --> Q[UI giữ hai kết quả riêng]
    O --> Q
    P --> Q
```

Đường đi từ K sang M không phải chờ O. Ngược lại, có M cũng không tự tạo O.

## 4. Sản phẩm mẫu: hai kết quả trên một màn hình

### 4.1. Chạy đúng phạm vi

Lưu toàn bộ HTML dưới đây vào một tài liệu thử riêng. Nó không có tài nguyên ngoài và không cài service worker. Không dán vào DevTools của một website đang có dữ liệu thật.

Chọn “Caller xong, cache còn chờ”, bấm Bắt đầu ca mới, chờ màn hình hiện READ_OK. Bản cũ trong RAM vẫn phải còn. Bấm Cho nhánh cache chốt kết quả, lúc đó PORT_FULFILLED mới xuất hiện.

Nếu không có Response, ReadableStream hoặc TextEncoder, trang hiện thông báo thiếu API và không chạy lab. Đây là kiểm tra khả năng tối thiểu để thử mã, không phải xác nhận browser triển khai mọi chi tiết trong đặc tả.

Nút bắt đầu bị khóa khi một lượt chưa kết thúc. Ở hai ca có gate, người học phải bấm nút chốt. Đây là single-flight của UI mẫu, không phải bộ hẹn giờ hoặc cơ chế hủy thao tác trình duyệt.

### 4.2. HTML hoàn chỉnh

```html
<!doctype html>
<html lang="vi">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Hai người nhận, một body</title>
<style>
body { font: 1rem/1.6 system-ui,sans-serif; max-width: 56rem; margin: 2rem auto; padding: 0 1rem; }
label, button, select { font: inherit; }
button, select { margin: .3rem; padding: .4rem .6rem; }
pre { white-space: pre-wrap; overflow-wrap: anywhere; border: 1px solid #777; padding: 1rem; }
.notice { border-left: .3rem solid #777; padding-left: 1rem; }
</style>
<h1>Hai người nhận, một body</h1>
<p class="notice">Chỉ dữ liệu mẫu trong RAM. Không gọi mạng hoặc CacheStorage thật.</p>
<label for="case">Tình huống</label>
<select id="case"></select>
<button id="start" type="button">Bắt đầu ca mới</button>
<button id="release" type="button" disabled>Cho nhánh cache chốt kết quả</button>
<p>Ở ca chờ, caller có thể đọc xong trước. Bấm nút chốt để kết thúc nhánh cache.</p>
<pre id="out" role="status" aria-live="polite"></pre>
<script>
if (["Response", "ReadableStream", "TextEncoder"].every(
  (name) => typeof globalThis[name] === "function"
)) {
(() => {
  "use strict";
  const KEY = "https://lesson.invalid/public/notice.txt";
  const TEXT = "Bản tin mẫu: buổi học bắt đầu lúc 9 giờ.";
  const OLD = "Bản cũ trong RAM";
  const LIMIT = 128;
  const admitted = new WeakMap();
  const encoder = new TextEncoder();

  function source(text = TEXT, status = 200) {
    if (typeof text !== "string") throw new TypeError("text");
    const bytes = encoder.encode(text).byteLength;
    if (bytes > LIMIT) throw new RangeError("fixture too large");
    const response = new Response(text, {
      status,
      headers: { "Content-Type": "text/plain;charset=UTF-8" }
    });
    admitted.set(response, { bytes });
    return response;
  }

  function erroredSource() {
    const stream = new ReadableStream({
      start(controller) {
        controller.error(new Error("body-error-in-fixture"));
      }
    });
    const response = new Response(stream, {
      headers: { "Content-Type": "text/plain;charset=UTF-8" }
    });
    admitted.set(response, { bytes: 0 });
    return response;
  }

  function result(code, cleanup = "not-created") {
    return Object.freeze({ code, cleanup });
  }

  async function retireFixture(branch) {
    if (branch.body === null) return "no-body";
    if (branch.bodyUsed || branch.body.locked) return "port-or-read-owned";
    try {
      await branch.arrayBuffer();
      return "drained-small-fixture";
    } catch {
      return "fixture-drain-failed";
    }
  }

  function prepare(response, getCache, enabled = true) {
    const skip = (code) => ({
      response,
      cloned: false,
      cacheDone: Promise.resolve(result(code))
    });
    if (!(response instanceof Response)) throw new TypeError("Response required");
    if (!enabled) return skip("DISABLED");
    if (!admitted.has(response)) return skip("OUTSIDE_FIXTURE");
    if (response.status !== 200) return skip("POLICY_SKIP");
    if (response.bodyUsed || response.body?.locked) return skip("BODY_UNAVAILABLE");

    let cache;
    let put;
    try {
      cache = getCache();
      put = cache?.put;
      if (typeof put !== "function") return skip("NO_PORT");
    } catch {
      return skip("NO_PORT");
    }

    let branch;
    try {
      branch = response.clone();
    } catch {
      return skip("CLONE_FAILED");
    }
    const cacheDone = (async () => {
      try {
        await put.call(cache, KEY, branch);
        return result("PORT_FULFILLED", "port-owned");
      } catch {
        const cleanup = await retireFixture(branch);
        return result("PORT_FAILED", cleanup);
      }
    })();
    return { response, cloned: true, cacheDone };
  }

  function gate() {
    let opened = false;
    let resolve;
    const promise = new Promise((done) => { resolve = done; });
    return {
      promise,
      open() {
        if (opened) return false;
        opened = true;
        resolve();
        return true;
      }
    };
  }

  function memoryPort(mode = "ok") {
    const allowed = ["ok", "hold", "fail-after-read", "throw-before-read", "hold-fail"];
    if (!allowed.includes(mode)) throw new RangeError("port mode");
    const commitGate = gate();
    const entered = gate();
    let value = OLD;
    let attempts = 0;
    let reads = 0;
    let commits = 0;
    return {
      entered: entered.promise,
      release: () => commitGate.open(),
      snapshot: () => ({ value, attempts, reads, commits }),
      async put(key, branch) {
        attempts += 1;
        if (key !== KEY) throw new TypeError("key outside fixture");
        if (mode === "throw-before-read") throw new Error("port rejected early");
        const text = await branch.text();
        reads += 1;
        entered.open();
        if (encoder.encode(text).byteLength > LIMIT) throw new RangeError("fixture");
        if (mode === "hold" || mode === "hold-fail") await commitGate.promise;
        if (mode === "fail-after-read" || mode === "hold-fail") {
          throw new Error("port rejected after read");
        }
        value = text;
        commits += 1;
      }
    };
  }

  const CASES = Object.freeze({
    ok: "Hai bên đọc được",
    hold: "Caller xong, cache còn chờ",
    fail: "Cache lỗi sau đọc",
    early: "Cache lỗi trước đọc",
    disabled: "Chủ động không lưu",
    unavailable: "Provider không có",
    used: "Body đã đọc trước",
    locked: "Reader đang giữ khóa",
    empty: "Text rỗng, không phải null body",
    status: "Status ngoài chính sách",
    outside: "Response ngoài fixture",
    bodyError: "Nguồn body lỗi",
    holdFail: "Chờ rồi ghi thất bại"
  });

  async function world(id) {
    if (!Object.hasOwn(CASES, id)) throw new RangeError("case");
    const modes = {
      hold: "hold", fail: "fail-after-read",
      early: "throw-before-read", holdFail: "hold-fail"
    };
    const port = memoryPort(modes[id] || "ok");
    let response = id === "bodyError" ? erroredSource()
      : id === "empty" ? source("")
      : id === "status" ? source("Tạm không có bản tin", 503)
      : id === "outside" ? new Response("Ngoài cổng tạo fixture")
      : source();
    let reader = null;
    if (id === "used") await response.text();
    if (id === "locked") reader = response.body.getReader();
    const provider = id === "unavailable"
      ? () => { throw new Error("provider unavailable"); }
      : () => port;
    const delivery = prepare(response, provider, id !== "disabled");
    return {
      delivery,
      port,
      snapshot: () => port.snapshot(),
      release: () => port.release(),
      releaseReader() {
        if (reader !== null) {
          reader.releaseLock();
          reader = null;
        }
      }
    };
  }

  async function readCaller(response) {
    try {
      const text = await response.text();
      return Object.freeze({ code: "READ_OK", text });
    } catch {
      return Object.freeze({ code: "READ_FAILED", text: null });
    }
  }

  globalThis.cloneLesson = Object.freeze({
    KEY, TEXT, OLD, LIMIT, CASES, source, erroredSource,
    prepare, memoryPort, world, readCaller
  });
})();
}
</script>
<script>
function mountCloneLab(doc, L) {
  const choose = doc.getElementById("case");
  const startButton = doc.getElementById("start");
  const releaseButton = doc.getElementById("release");
  const out = doc.getElementById("out");
  let busy = false;
  let current = null;
  let state = { phase: "idle", caller: null, cache: null };
  for (const [value, label] of Object.entries(L.CASES)) {
    const option = doc.createElement("option");
    option.value = value;
    option.textContent = label;
    choose.append(option);
  }
  function render() {
    out.textContent = JSON.stringify({
      ...state,
      port: current ? current.snapshot() : null
    }, null, 2);
  }
  async function start(id = choose.value) {
    if (busy) return false;
    busy = true;
    current = null;
    state = { phase: "starting", caller: null, cache: null };
    choose.disabled = true;
    startButton.disabled = true;
    releaseButton.disabled = true;
    render();
    try {
      current = await L.world(id);
      state.phase = "reading";
      state.cloned = current.delivery.cloned;
      releaseButton.disabled = !["hold", "holdFail"].includes(id);
      render();
      const callerJob = L.readCaller(current.delivery.response).then((value) => {
        state.caller = value;
        render();
      });
      const cacheJob = current.delivery.cacheDone.then((value) => {
        state.cache = value;
        render();
      });
      await Promise.all([callerJob, cacheJob]);
      state.phase = "settled";
      render();
      return true;
    } catch {
      state.phase = "unexpected-lab-error";
      render();
      return false;
    } finally {
      current?.releaseReader();
      busy = false;
      choose.disabled = false;
      startButton.disabled = false;
      releaseButton.disabled = true;
    }
  }
  function release() {
    if (!current) return false;
    const changed = current.release();
    releaseButton.disabled = true;
    return changed;
  }
  startButton.addEventListener("click", () => { void start(); });
  releaseButton.addEventListener("click", release);
  render();
  return {
    start, release,
    current: () => current,
    state: () => ({ ...state,
      caller: state.caller ? { ...state.caller } : null,
      cache: state.cache ? { ...state.cache } : null
    })
  };
}
if (globalThis.cloneLesson) {
  globalThis.cloneLabUI = mountCloneLab(document, globalThis.cloneLesson);
} else {
  document.getElementById("out").textContent =
    "Môi trường thiếu Response, ReadableStream hoặc TextEncoder. Không chạy lab.";
  document.getElementById("start").disabled = true;
  document.getElementById("release").disabled = true;
}
</script>
</html>
```


### 4.3. Những giá trị đáng quan sát

Màn hình trả JSON vì mục đích học là nhìn thấy trạng thái, không phải trang trí một thanh tiến độ:

| Field | Ý nghĩa trong sản phẩm mẫu |
| --- | --- |
| phase | UI chưa chạy, đang dựng lượt, đang đọc hoặc đã nhận đủ kết quả |
| cloned | Đã tạo một nhánh cache trong lượt này |
| caller.code | Lần đọc mà UI thực hiện thành công hay thất bại |
| caller.text | Chuỗi đọc được, kể cả chuỗi rỗng |
| cache.code | Kết quả của chính sách và cổng ghi tùy chọn |
| cache.cleanup | Cách helper đối xử với nhánh sau lỗi, không phải biên nhận xóa tài nguyên native |
| port.value | Một chuỗi duy nhất đang được mô hình RAM giữ |
| port.attempts | Số lần gọi put trên cổng mô phỏng |
| port.reads | Số lần cổng đã đọc xong text |
| port.commits | Số lần thay giá trị đã chốt trong RAM |

Không có counter nào ở đây là số lần ghi đĩa. Không có lời gọi native cache nào trong trang.

Một chi tiết quan trọng: giao diện có thể chuyển sang reading và caller xong trong khi cache chưa có kết quả. Đó là đầu ra đúng, không phải lỗi hiển thị. Nút chốt được đặt tên theo đúng hành động mà nó làm: giải phóng gate của nhánh cache.

### 4.4. Dự đoán ba lượt đầu tiên

Lượt ok: cả hai bên có dữ liệu đọc được, port ghi một lần, giá trị cuối bằng bản tin tổng hợp. Không nên yêu cầu cache.code phải xuất hiện trước caller.code hoặc ngược lại; UI không xây hợp đồng trên thứ tự microtask quan sát tình cờ.

Lượt hold: caller được phép READ_OK khi port.commits vẫn bằng zero. Sau khi nhấn chốt, commits lên một và cache.code thành PORT_FULFILLED. Điều cần chứng minh là có checkpoint trung gian, không phải nhánh nào “nhanh hơn” theo đồng hồ.

Lượt fail: caller vẫn READ_OK, port.reads bằng một, commits bằng zero, value giữ bản cũ. Ba field này kể một câu chuyện đầy đủ: cổng đã có nội dung để xử lý nhưng không xác nhận ghi; app không được dùng reads như một biên nhận commit.

### 4.5. Ba quyết định thiết kế của case

**Một: chứng minh giới hạn từ nơi sinh dữ liệu.** Cổng source tính byte UTF-8 của chuỗi trước khi dựng Response. WeakMap riêng nhớ Response nào thuộc fixture. Không tin Content-Length hay một field do caller tự gắn. Trường hợp outside cố tình dựng Response ngoài cổng để chứng minh đường cache không tự nhận nguồn không có bằng chứng.

**Hai: tách tốc độ dùng khỏi tốc độ ghi.** Cổng hold đọc nhánh cache vào một chuỗi nhỏ rồi dừng trước commit. Caller vẫn đọc xong nhánh gốc. Nút chốt chỉ giải phóng một gate Promise trong RAM, không mô phỏng thời gian mạng bằng sleep.

**Ba: lỗi nhánh phụ không được biến thành lỗi chính giả.** Cache lỗi sau đọc vẫn giữ kết quả READ_OK của caller. Ngược lại, một đầu vào đã bị dùng trước không được gắn nhãn “caller vẫn ổn” chỉ vì prepare trả về object. readCaller tự quan sát việc đọc và trả kết quả thực.

Những quyết định này cố ý có thể bị kiểm bằng assertion. Bạn có thể dừng trước gate, xem bản cũ, tiếp tục rồi xem điểm thay đổi. Không cần tăng kích thước body, làm đầy quota hoặc gọi dịch vụ thật để tạo bằng chứng.

## 5. Đọc core theo điểm bàn giao

### 5.1. source là cổng dữ liệu, không phải hàm tải tài nguyên

Cổng source nhận chuỗi đã tồn tại trong RAM. Nó kiểm kiểu, đếm byte rồi mới tạo Response. WeakMap admitted chỉ nằm bên trong closure. Người gọi có thể giữ Response nhưng không tự sửa bản ghi metadata bằng cách gán thuộc tính bên ngoài.

Điều đó không làm Response thành “đối tượng đáng tin” trong mọi ứng dụng. Nó chỉ tạo một bằng chứng nhỏ: luồng text thông thường sinh từ chuỗi hữu hạn đã biết; ca bodyError riêng phát lỗi cố định trước khi cấp byte. Giới hạn này khiến bài kiểm thử clone không vô tình biến thành bài đo tài nguyên.

Một thành phần nhận Response từ nguồn khác sẽ gặp OUTSIDE_FIXTURE và không ghi. Caller vẫn nhận đúng đầu vào để tự xử lý. Đây là lựa chọn fail-closed của đường cache, không phải kiểm tra bảo mật đầy đủ cho nội dung tùy ý.

Không nên bỏ WeakMap rồi thay bằng việc kiểm response.headers.get("Content-Length") nhỏ hơn 128. Header không phải bằng chứng rằng helper đã tự dựng và giới hạn nguồn; demo cũng không dùng header đó để cấp quyền đọc.

### 5.2. Chính sách trước clone

prepare xét những lý do rõ ràng để không cần chia nhánh:

1. Chủ động tắt nhánh lưu.
2. Response không thuộc fixture đã nhận.
3. Status không nằm trong chính sách.
4. Body đã dùng hoặc đang khóa.
5. Không lấy được cổng ghi hợp lệ.

Chỉ sau các bước này nó mới thử clone. Thứ tự giúp tránh tạo nhánh rồi bỏ quên chỉ vì ngay từ đầu đã biết không định lưu.

Điểm kiểm body không dùng để “sửa chữa” body. Với ca used, prepare trả BODY_UNAVAILABLE và không đọc thêm. Caller sau đó thử đọc sẽ nhận READ_FAILED. Việc nhánh cache bỏ qua không thể làm đầu vào trở lại chưa dùng.

Cổng provider nằm trong try vì truy cập một khả năng tùy chọn cũng có thể thất bại. Không chỉ bản thân put mới là điểm có thể lỗi. Trong bài, unavailable ném một Error cố định để xác nhận nhánh đó mà không cần thay chính sách của browser thật.

### 5.3. Bắt cả lỗi đồng bộ và Promise reject

Trong công việc async cacheDone, put.call có thể ném trước khi trả một Promise, hoặc trả Promise rồi reject. Cả hai cùng đi vào catch. Call được dùng để giữ this của cổng, không tách method rồi làm mất receiver.

Không có catch nào thay đổi response gốc. Không có nhánh tự gọi lại prepare bằng chính Response đã tiêu thụ.

Vì cacheDone phân loại các lỗi của công việc ghi thành một object kết quả, caller có một chỗ để quan sát trạng thái nhánh phụ. Tuy nhiên, việc cacheDone được thiết kế để fulfill ở các ca dự kiến không có nghĩa tất cả code UI cũng không thể lỗi. render, mã mở rộng hoặc hợp đồng cổng bị thay đổi vẫn cần kênh xử lý lỗi của ứng dụng.

Mã demo xử lý một lớp lỗi không dự kiến bằng unexpected-lab-error. Nó không báo “lưu thành công” trong catch tổng. Nhánh finally chỉ trả khóa reader do chính world tạo, rồi mở lại các control.

### 5.4. Vì sao không await ghi trước khi trả Response?

prepare là hàm đồng bộ trả object bàn giao. Công việc cache đã được bắt đầu nhưng chưa cần hoàn tất.

Nếu đổi nó thành một hàm await put xong mới trả, bạn vẫn có thể dùng clone đúng nhưng đã đổi yêu cầu sản phẩm: caller bị giữ lại vì tác vụ phụ. Ca hold sẽ cho thấy caller không có cơ hội đọc cho đến khi nhấn chốt. Đó không phải lựa chọn mặc định trong bài này.

Ngược lại, bỏ hẳn việc quan sát công việc cache cũng không đúng. “Không chặn caller” khác “không ai chịu trách nhiệm”. cacheDone cần được nối vào kênh báo kết quả hoặc cơ chế vòng đời thích hợp của môi trường chứa.

Một trang bình thường cũng không có lời hứa công việc trong RAM sẽ chạy tiếp qua việc đóng trang. Mã này không chạy trong service worker; nó không xác minh thời gian sống của worker. Khi chuyển môi trường, phải thiết kế cách giữ công việc được quan sát trong vòng đời hợp lệ, không chỉ đổi tên hàm.

### 5.5. Port fulfilled không tự đồng nghĩa dữ liệu bền vững

Trong mô hình, put chỉ thay value sau khi đọc xong và vượt qua gate cùng điều kiện lỗi. Vì vậy PORT_FULFILLED được diễn giải thành “cổng mô phỏng hoàn tất theo hợp đồng”.

Đặc tả [Cache.put](https://w3c.github.io/ServiceWorker/#cache-put) quy định công việc với request/response và body tại cổng native. Bài không tái tạo toàn bộ thuật toán, quota, lưu trữ vật lý hay cache matching. Cổng RAM không phải polyfill.

Việc thuật toán put native có bước clone nội bộ không cấp lại quyền đọc cho caller. Thuật toán còn lấy reader và đọc body của Response truyền vào. Vì vậy, ứng dụng vẫn phải phân định nhánh giao cho put và nhánh giao cho caller; đừng bỏ điểm chia nhánh chỉ vì gặp từ clone trong đặc tả.

Khi triển khai thực, caller nhận Response không thay thế việc phân loại outcome của cache; outcome cache cũng không tự chứng minh phục hồi sau mọi sự cố. Nếu sản phẩm cần dữ liệu bền hơn hoặc bắt buộc lưu trước khi dùng, đó là một hợp đồng khác, cần ranh giới xác nhận khác.

## 6. Nhánh chưa dùng, nhánh chậm và bộ nhớ

### 6.1. Không coi clone là một bản copy rẻ vô điều kiện

Tài liệu [Response.clone của MDN](https://developer.mozilla.org/en-US/docs/Web/API/Response/clone) lưu ý dữ liệu có thể tích lại ở nhánh được đọc chậm hơn. Nếu chỉ đọc một nhánh trong khi nguồn tiếp tục cấp dữ liệu, chi phí không tự bị giới hạn theo điều người viết mã tưởng tượng từ một lời gọi clone.

Bởi vậy, mô hình bài không chứng minh “luôn clone rồi tính sau”. Nó có nguồn text giới hạn, một nhánh cache, một lần đọc cho mỗi bên và không mở rộng tải để đo bộ nhớ.

Cần phân biệt hai lời nói:

- “Fixture này không sinh quá 128 byte text đầu vào” là một giới hạn kiểm được từ source.
- “Ứng dụng chỉ dùng 128 byte RAM” là một kết luận sai. Object, chuỗi, hàng đợi, metadata và triển khai runtime còn có chi phí khác.

Số byte fixture cũng không phải số byte được Cache API tính vào quota. Chúng là hai mô hình đo khác nhau.

### 6.2. Tại sao ca early đọc hết nhánh bị từ chối?

Cổng early từ chối trước khi gọi branch.text. Nếu helper bỏ reference mà không có chính sách nào cho nhánh, bài sẽ che mất trách nhiệm đối với một nhánh đã tạo.

retireFixture chỉ đọc hết khi body của clone chưa bị dùng và không có khóa. Nó chỉ được dùng ở đây vì nguồn đã được kiểm nhỏ từ cổng sinh. Kết quả drained-small-fixture nói rằng helper đã đọc xong nhánh hữu hạn này.

Không sao chép lựa chọn đó sang nguồn không rõ kích thước. Một ứng dụng streaming cần chiến lược bỏ nhánh phù hợp nguồn và người sở hữu, không nên đọc hết một nguồn tùy ý chỉ để đạt một nhãn cleanup đẹp.

Bài cũng không đợi cleanup trước khi cho caller đọc. cacheDone và nhánh caller chạy riêng. Đây là điểm tránh khóa vòng đời nhánh chính vì việc thu hồi nhánh phụ.

### 6.3. port-or-read-owned không có nghĩa “đã dọn sạch”

Sau khi cổng đã bắt đầu đọc, bodyUsed có thể đúng. Helper không giành reader hoặc thử đọc lần thứ hai. Nhãn port-or-read-owned chỉ nói helper không nhận thêm quyền tiêu thụ trong nhánh cleanup này.

Ở ca fail, text của clone đã được đọc xong rồi cổng mô phỏng mới từ chối. Ở ca bodyError, việc tiêu thụ thất bại vì nguồn lỗi. Cùng một nhãn cleanup không làm hai nguyên nhân đó thành giống nhau; cần đọc cache.code, trạng thái caller và fixture đang chạy.

Nếu thay port bằng adapter khác, adapter phải có hợp đồng sở hữu rõ ràng, kể cả khi reject. Không thể từ một cờ JavaScript suy ra mọi tài nguyên nền của adapter đã hoàn tất.

### 6.4. Hủy một nhánh cần được thiết kế như công việc bất đồng bộ

Theo phần [tee của Streams Standard](https://streams.spec.whatwg.org/#rs-tee), việc hủy nguồn và các nhánh có quan hệ với nhau. Không nên chờ vô điều kiện một lời hủy nhánh rồi mới cho nhánh còn lại tiến lên mà không kiểm mô hình nguồn.

Bài chọn nguồn text nhỏ và đọc hết nhánh early, vì muốn phép kiểm không phụ thuộc lịch mạng hoặc một nguồn không kết thúc. Đây là lựa chọn của fixture, không phải công thức chuẩn cho mọi ứng dụng.

Trong một thiết kế khác, hãy viết rõ:

- Ai có quyền hủy nhánh nào?
- Có tác vụ đang chờ đọc hoặc ghi không?
- Bên nào quan sát Promise cleanup?
- Nhánh chính có bị giữ lại chờ nhánh phụ không?
- Có giới hạn tự nhiên cho dữ liệu đang được giữ không?

Một lời gọi cancel không phải bằng chứng rằng Response đã được lưu. Một lời gọi clone cũng không phải quyền hủy mọi consumer có liên quan.

## 7. Ma trận quan sát và kiểm thử công bố

### 7.1. Chạy từng ca trên một world mới

Mỗi lần bấm bắt đầu tạo port mới với bản cũ riêng. Ca sau không kế thừa commit từ ca trước. Điều này giúp kết quả kiểm thử độc lập và dễ giải thích.

| Ca | Caller dự kiến | Cache dự kiến | Giá trị cuối |
| --- | --- | --- | --- |
| ok | READ_OK | PORT_FULFILLED | Bản tin mới |
| hold | READ_OK trước giải phóng gate | PORT_FULFILLED sau gate | Bản tin mới |
| fail | READ_OK | PORT_FAILED | Bản cũ |
| early | READ_OK | PORT_FAILED | Bản cũ |
| disabled | READ_OK | DISABLED | Bản cũ |
| unavailable | READ_OK | NO_PORT | Bản cũ |
| used | READ_FAILED | BODY_UNAVAILABLE | Bản cũ |
| locked | READ_FAILED trong lần đọc khi còn khóa | BODY_UNAVAILABLE | Bản cũ |
| empty | READ_OK với chuỗi rỗng | PORT_FULFILLED | Chuỗi rỗng |
| status | READ_OK | POLICY_SKIP | Bản cũ |
| outside | READ_OK | OUTSIDE_FIXTURE | Bản cũ |
| bodyError | READ_FAILED | PORT_FAILED | Bản cũ |
| holdFail | READ_OK trước giải phóng gate | PORT_FAILED sau gate | Bản cũ |

“Giá trị cuối” là port.value trong RAM. Không có suy luận về cache native hoặc HTTP từ bảng này.

### 7.2. Đọc test theo điều nó phủ định

Test hold kiểm caller đã đọc xong nhưng commits vẫn zero trước khi mở gate. Nó phủ định việc công bố cache thành công quá sớm.

Test early kiểm nhánh clone chưa dùng được xử lý theo chính sách hữu hạn của helper. Nó phủ định việc quên một nhánh vừa tạo khi cổng từ chối trước đọc.

Test used và locked kiểm rằng bỏ qua cache không biến đầu vào lỗi thành một phản hồi có thể dùng. Chúng phủ định giả định “tất cả trường hợp fail nhánh phụ thì nhánh chính đều thành công”.

Test bodyError cho cả hai consumer thất bại vì nguồn chung. Nó phủ định suy nghĩ clone tạo cách ly lỗi nguồn.

### 7.3. Bộ kiểm thử từ core đã nạp

Sau khi mở trang demo, chạy hàm sau trong môi trường thử của riêng bạn với cloneLesson. Trong Node, nạp core của chính bài rồi nạp hàm; không cần package hoặc cache native. Không thay thế nguồn bằng fetch.

```js
async function verifyPublished(L) {
  let checks = 0;
  const check = (condition, name) => {
    if (!condition) throw new Error(name);
    checks += 1;
  };
  const cases = [
    ["ok", "READ_OK", "PORT_FULFILLED", true, 1],
    ["hold", "READ_OK", "PORT_FULFILLED", true, 1],
    ["fail", "READ_OK", "PORT_FAILED", true, 0],
    ["early", "READ_OK", "PORT_FAILED", true, 0],
    ["disabled", "READ_OK", "DISABLED", false, 0],
    ["unavailable", "READ_OK", "NO_PORT", false, 0],
    ["used", "READ_FAILED", "BODY_UNAVAILABLE", false, 0],
    ["locked", "READ_FAILED", "BODY_UNAVAILABLE", false, 0],
    ["empty", "READ_OK", "PORT_FULFILLED", true, 1],
    ["status", "READ_OK", "POLICY_SKIP", false, 0],
    ["outside", "READ_OK", "OUTSIDE_FIXTURE", false, 0],
    ["bodyError", "READ_FAILED", "PORT_FAILED", true, 0],
    ["holdFail", "READ_OK", "PORT_FAILED", true, 0]
  ];
  for (const [id, readCode, cacheCode, cloned, commits] of cases) {
    const w = await L.world(id);
    const original = w.delivery.response;
    const caller = await L.readCaller(original);
    check(caller.code === readCode, id + ": caller");
    if (id === "hold" || id === "holdFail") {
      await w.port.entered;
      check(w.snapshot().value === L.OLD, id + ": no commit before release");
      check(w.snapshot().commits === 0, id + ": commit count pending");
      check(w.release() === true, id + ": release once");
      check(w.release() === false, id + ": idempotent release");
    }
    const stored = await w.delivery.cacheDone;
    check(stored.code === cacheCode, id + ": cache outcome");
    check(w.delivery.cloned === cloned, id + ": clone decision");
    check(w.snapshot().commits === commits, id + ": commits");
    check(
      w.snapshot().value === (commits === 1 ? caller.text : L.OLD),
      id + ": retained or committed"
    );
    if (id === "early") {
      check(stored.cleanup === "drained-small-fixture", "early clone retired");
    }
    if (id === "empty") check(caller.text === "", "empty string kept");
    w.releaseReader();
  }
  const original = L.source("Một bản tin riêng");
  const copy = original.clone();
  check(copy !== original, "different object");
  check(original.bodyUsed === false && copy.bodyUsed === false, "not consumed");
  check(await copy.text() === "Một bản tin riêng", "copy read");
  check(original.bodyUsed === false, "original remains unread");
  check(await original.text() === "Một bản tin riêng", "original read");
  let lateCloneFailed = false;
  try { original.clone(); } catch (e) { lateCloneFailed = e instanceof TypeError; }
  check(lateCloneFailed, "clone after consume fails");
  const locked = L.source("Khóa chưa đọc");
  const reader = locked.body.getReader();
  check(locked.bodyUsed === false, "lock is not disturbed");
  check(locked.body.locked === true, "reader locks body");
  let lockedCloneFailed = false;
  try { locked.clone(); } catch (e) { lockedCloneFailed = e instanceof TypeError; }
  check(lockedCloneFailed, "clone while locked fails");
  reader.releaseLock();
  check(await locked.text() === "Khóa chưa đọc", "release unread lock");
  return { assertions: checks, scenarios: cases.length };
}
```


Chạy bằng:

```js
const report = await verifyPublished(cloneLesson);
console.assert(report.assertions === 85);
console.assert(report.scenarios === 13);
console.log(report);
```

Một assertion thất bại cần được đọc theo tên ca. Không sửa expected chỉ để mọi thứ xanh. Nếu khác biệt đến từ runtime, giữ báo cáo đúng phạm vi và điều tra bằng fixture nhỏ, không chuyển sang website thật để “thử lại”.

### 7.4. Bằng chứng đã có và chưa có

Mã lưu của bài được kiểm với Node v24.24.0, Response/ReadableStream của runtime và DOM/event shim điều khiển được. Bộ công bố có 85 assertions trên 13 ca; toàn bộ lời giải được chạy lại với fixture mới. Kiểm thêm 90 assertions lõi/biên và 73 assertions UI/event-shim đều qua; mười khối JS cùng hai script HTML được kiểm cú pháp, các snippet và năm lời giải thực thi đúng đầu ra. Ba ca thiếu API dừng đúng guard; chạy lại bộ công bố với bẫy fetch/cache/storage native ghi nhận zero lượt chạm.

Các phép kiểm đó chứng minh logic của bài trên môi trường đã nêu. Chúng không phải kiểm thử CacheStorage của browser, HTTP, CORS, quota, lưu qua khởi động lại, service worker, CSS/layout, tương tác bàn phím hoặc trình đọc màn hình.

Việc các liên kết nguồn đã được đối chiếu cũng không thay thế chạy thử native. Đặc tả giúp kiểm ý nghĩa và ranh giới; fixture giúp kiểm bất biến sản phẩm; hai loại bằng chứng cần được ghi riêng.

### 7.5. Kiểm chứng độc lập ở Phase 2

Lượt rà soát độc lập chạy lại bộ công bố từ Markdown với Node v24.24.0: 85 assertions trên 13 ca đều qua. Kiểm thêm 150 assertions lõi/biên và 163 assertions DOM/event-shim, gồm cả guard thiếu API, đều qua; mười khối JavaScript và hai script HTML biên dịch được, năm lời giải cùng 33 assertions trong snippet thực thi đúng. Các ca thêm kiểm giới hạn UTF-8, provider/method lỗi, receiver của put, clone thất bại, reader do port giữ sau khi từ chối, disturbed sau trả khóa và body null. Bẫy truy cập cache, storage và primitive mạng native ghi nhận zero lượt chạm.

Ý nghĩa bodyUsed/unusable/clone được đối chiếu với Fetch; khóa reader và quan hệ tee với Streams; việc put nhận quyền đọc body với bản thảo Service Workers. Đây là đối chiếu đặc tả và kiểm logic bằng Node/shim, không xác nhận CacheStorage, service worker, HTTP, bộ nhớ, quota, khả năng phục hồi hoặc tương tác browser/bàn phím/AT thật. Các khối mã gốc được giữ nguyên byte-exact.

## Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân cần tìm | Cách sửa trong hợp đồng bài |
| --- | --- | --- |
| Caller báo body đã dùng sau khi lưu | Đưa cùng một Response cho hai consumer | Clone trước khi cổng ghi bắt đầu tiêu thụ, trả gốc cho caller |
| Dùng biến khác nhưng lỗi không đổi | Chỉ alias object, không chia body | Kiểm identity object; tạo nhánh thật khi nguồn còn dùng được |
| bodyUsed false nhưng clone ném lỗi | Có reader đang giữ khóa | Không giành quyền; xác định owner của reader hoặc đổi điểm bàn giao |
| Clone sau await text thất bại | Đặt điểm chia sau điểm tiêu thụ | Quyết định hai consumer trước lần đọc đầu |
| Caller bị treo ở ca hold | Đợi nhánh cache trước khi trả phản hồi | Trả object bàn giao ngay, quan sát cacheDone riêng |
| Nhánh cache lỗi làm mất nội dung UI | Gộp hai kết quả vào một boolean | Giữ caller.code và cache.code riêng |
| Cache nhận đủ text nên báo đã lưu | Nhầm reads với commits | Chỉ nhận PORT_FULFILLED tại điểm cổng hoàn tất |
| Hiện bản tin lỗi HTTP như đã cache | Không có chính sách chọn phản hồi | Giữ điều kiện status hẹp và kiểm số lần gọi port |
| Chuỗi rỗng bị thay bằng bản cũ | Dùng truthiness thay cho trạng thái đọc | READ_OK và text rỗng vẫn là một kết quả hợp lệ |
| Cổng từ chối sớm để lại nhánh vô chủ | Tạo clone rồi không có đường kết thúc | Định nghĩa trách nhiệm nhánh; lab đọc hết chỉ vì nguồn nhỏ đã chứng minh |
| Tạo thêm clone mỗi lần cần log | Không tính số consumer và hàng đợi | Log metadata; không thêm consumer chỉ để tiện quan sát |
| Hứa an toàn bộ nhớ vì LIMIT bằng 128 | Nhầm giới hạn dữ liệu với tổng RAM | Nêu đơn vị, phạm vi và chi phí ngoài payload; không suy diễn phép đo |

Bảng không phải một danh sách thông báo lỗi browser cố định. Tên lỗi, scheduling và cách cổng native xử lý tài nguyên cần được kiểm trong môi trường triển khai cụ thể.

### Khi thay đổi yêu cầu sản phẩm thì phải đổi hợp đồng, không chỉ đổi await

Nếu nội dung chỉ được phép xuất hiện sau khi có bản lưu, nhánh cache không còn “tùy chọn”. Khi đó caller có thể phải chờ một xác nhận, và UI cần diễn giải trạng thái pending/failure phù hợp.

Nếu nội dung là stream dài, giới hạn từ source của bài không còn đúng. Không nên giữ nguyên clone strategy rồi chỉ tăng LIMIT.

Nếu dữ liệu không công khai hoặc không được phép giữ, giải pháp không phải clone kỹ hơn. Cần loại bỏ nhu cầu lưu ngay từ chính sách dữ liệu. Bài chỉ dùng bản tin tổng hợp công khai.

Nếu có nhiều nơi cần đọc, hãy đếm consumer thực sự. Parser, logger, cache writer và view đều có thể vô tình trở thành consumer. Không dùng số biến hoặc số hàm để suy ra số nhánh cần thiết.

## Bài thực hành

Mỗi bài dùng dữ liệu tổng hợp nhỏ và một fixture mới. Không thay cổng RAM bằng CacheStorage, không bật mạng, không nhập dữ liệu cá nhân và không tăng kích thước để thử sức chịu tải. Viết dự đoán trước khi mở đáp án.

### Bài 1. Hai kết quả, một câu cho người dùng

Viết hàm describe(caller, cache) trả một thông điệp ngắn cho ba ca:

1. Caller READ_OK, cache PORT_FULFILLED.
2. Caller READ_OK, cache PORT_FAILED.
3. Caller READ_FAILED, cache BODY_UNAVAILABLE.

Thông điệp phải giữ cả tình trạng nội dung lẫn tình trạng ghi. Không được dùng chung “thành công” cho cả ba.

Tiêu chí tự kiểm: thông điệp ca hai vẫn nói có nội dung; ca ba không tuyên bố nội dung được đọc thành công; không nhắc đến ghi đĩa.

<details>
<summary>Mở lời giải Bài 1</summary>

```js
function describe(caller, cache) {
  if (caller.code !== "READ_OK") {
    return "Chưa đọc được nội dung; không có xác nhận ghi trong lượt này.";
  }
  if (cache.code === "PORT_FULFILLED") {
    return "Đã đọc nội dung; cổng RAM xác nhận ghi.";
  }
  if (cache.code === "PORT_FAILED") {
    return "Đã đọc nội dung; nhánh ghi RAM thất bại.";
  }
  return "Đã đọc nội dung; nhánh ghi RAM không thực hiện.";
}
console.assert(describe({ code: "READ_OK" }, { code: "PORT_FAILED" })
  === "Đã đọc nội dung; nhánh ghi RAM thất bại.");
console.assert(describe({ code: "READ_OK" }, { code: "PORT_FULFILLED" })
  === "Đã đọc nội dung; cổng RAM xác nhận ghi.");
console.assert(describe({ code: "READ_FAILED" }, { code: "BODY_UNAVAILABLE" })
  === "Chưa đọc được nội dung; không có xác nhận ghi trong lượt này.");
```

Hàm này không cố suy toàn bộ nguyên nhân lỗi từ cặp mã. Nó chỉ làm việc với hợp đồng nhỏ đã yêu cầu. Trong UI lớn hơn, bạn có thể giữ mã chẩn đoán riêng thay vì đưa mọi chi tiết kỹ thuật vào thông báo.

Một cách sai là nếu cache.code khác PORT_FAILED thì luôn nói đã lưu. Các ca NO_PORT, DISABLED và POLICY_SKIP không phải thành công ghi.

</details>

### Bài 2. False chưa đủ

Viết probeLock() chứng minh bốn điều trên cùng Response nhỏ do source tạo:

- Lấy reader mà chưa đọc có thể giữ bodyUsed bằng false.
- Body có khóa trong lúc reader còn sở hữu.
- Clone khi đó thất bại.
- Sau releaseLock mà chưa từng đọc bằng reader, caller vẫn đọc được nội dung.

Dùng try/finally để không bỏ quên khóa nếu assertion trong phần thử có vấn đề. Không gọi reader.cancel để làm lẫn hủy với trả khóa.

<details>
<summary>Mở lời giải Bài 2</summary>

```js
async function probeLock(L) {
  const response = L.source("Bản tin ngắn");
  const reader = response.body.getReader();
  let snapshot;
  try {
    let cloneFailed = false;
    try {
      response.clone();
    } catch (error) {
      cloneFailed = error instanceof TypeError;
    }
    snapshot = {
      used: response.bodyUsed,
      locked: response.body.locked,
      cloneFailed
    };
  } finally {
    reader.releaseLock();
  }
  const text = await response.text();
  return { ...snapshot, text };
}
const lockReport = await probeLock(cloneLesson);
console.assert(lockReport.used === false);
console.assert(lockReport.locked === true);
console.assert(lockReport.cloneFailed === true);
console.assert(lockReport.text === "Bản tin ngắn");
```

Ca này trả khóa của đúng reader do nó tạo. Không mở rộng kết luận sang reader của thành phần khác. Nếu chèn một lần read đã tiêu thụ dữ liệu trước release, bạn đã đổi ca thử và cần expected khác.

Điều cần sửa trong ứng dụng không nhất thiết là “bổ sung release”. Có thể điểm clone đã đặt sai sau khi một consumer khác bắt đầu dùng body. Khi đó nên sửa luồng sở hữu, thay vì xử lý exception ở cuối.

</details>

### Bài 3. Caller xong trước nhưng cache chưa chốt

Dùng world("holdFail"). Viết hàm trả kết quả caller, snapshot trước khi giải phóng gate, kết quả cache sau gate và snapshot cuối.

Không dùng setTimeout, sleep, vòng lặp chờ hoặc giả định một số microtask cố định. Dùng tín hiệu entered của cổng.

Tiêu chí: caller READ_OK; trước chốt commits zero; cuối cùng PORT_FAILED và value vẫn bản cũ.

<details>
<summary>Mở lời giải Bài 3</summary>

```js
async function probeDelayedFailure(L) {
  const w = await L.world("holdFail");
  try {
    const caller = await L.readCaller(w.delivery.response);
    await w.port.entered;
    const before = w.snapshot();
    w.release();
    const cache = await w.delivery.cacheDone;
    const after = w.snapshot();
    return { caller, before, cache, after };
  } finally {
    w.release();
    w.releaseReader();
  }
}
const delayedReport = await probeDelayedFailure(cloneLesson);
console.assert(delayedReport.caller.code === "READ_OK");
console.assert(delayedReport.before.commits === 0);
console.assert(delayedReport.before.value === cloneLesson.OLD);
console.assert(delayedReport.cache.code === "PORT_FAILED");
console.assert(delayedReport.after.commits === 0);
console.assert(delayedReport.after.value === cloneLesson.OLD);
```

entered là tín hiệu của fixture: cổng đã đọc text và đến vùng chờ. Nó không mô phỏng một sự kiện Cache API native. Nhờ đặt tín hiệu có ý nghĩa, test không phụ thuộc việc máy nhanh hay chậm.

finally mở gate một lần nữa là an toàn vì gate idempotent. Việc đó tránh để một công việc mô phỏng bị giữ mãi nếu một bước kiểm tra bên ngoài ném lỗi. Nó không phải retry ghi.

</details>

### Bài 4. Không tạo consumer khi không định lưu

Viết inspectSkipped() cho ba ca disabled, status và outside. Thu kết quả đọc caller, mã cache, cloned và attempts.

Tiêu chí: cả ba caller đọc được; không clone; không có lần gọi put. Mã bỏ qua của ba ca phải khác nhau theo hợp đồng.

<details>
<summary>Mở lời giải Bài 4</summary>

```js
async function inspectSkipped(L) {
  const reports = [];
  for (const id of ["disabled", "status", "outside"]) {
    const w = await L.world(id);
    try {
      const caller = await L.readCaller(w.delivery.response);
      const cache = await w.delivery.cacheDone;
      reports.push({
        id, caller: caller.code, code: cache.code,
        cloned: w.delivery.cloned, attempts: w.snapshot().attempts
      });
    } finally {
      w.releaseReader();
    }
  }
  return reports;
}
const skippedReports = await inspectSkipped(cloneLesson);
console.assert(skippedReports.map((x) => x.code).join(",")
  === "DISABLED,POLICY_SKIP,OUTSIDE_FIXTURE");
console.assert(skippedReports.every((x) => x.caller === "READ_OK"));
console.assert(skippedReports.every((x) => x.cloned === false));
console.assert(skippedReports.every((x) => x.attempts === 0));
```

Cả ba trường hợp đều không ghi nhưng có lý do khác nhau. Giữ mã riêng giúp tránh câu chẩn đoán sai, chẳng hạn báo cache bị cấm trong khi người dùng đã chủ động tắt tính năng.

Test không chứng minh put native nhận hay từ chối status cụ thể. Nó chỉ chứng minh chính sách của helper không gọi port ở ca status của lab.

</details>

### Bài 5. Một cổng ném lỗi đồng bộ

memoryPort dùng method async. Hãy tạo một port nhỏ có put ném lỗi ngay, không trả Promise. Kiểm rằng prepare vẫn bàn giao đúng Response gốc, caller đọc được, cacheDone trả PORT_FAILED và nhánh chưa đọc được xử lý theo chính sách fixture.

Không thêm try/catch ở caller để đổi READ_FAILED thành READ_OK. Nội dung phải thực sự được đọc.

<details>
<summary>Mở lời giải Bài 5</summary>

```js
async function probeSynchronousPort(L) {
  const response = L.source("Lỗi cổng không mất bản tin");
  let calls = 0;
  const port = {
    put(key, branch) {
      calls += 1;
      console.assert(key === L.KEY);
      console.assert(branch !== response);
      throw new Error("fixed synchronous port error");
    }
  };
  const delivery = L.prepare(response, () => port);
  const same = delivery.response === response;
  const caller = await L.readCaller(delivery.response);
  const cache = await delivery.cacheDone;
  return { calls, same, caller, cache };
}
const syncReport = await probeSynchronousPort(cloneLesson);
console.assert(syncReport.calls === 1);
console.assert(syncReport.same === true);
console.assert(syncReport.caller.text === "Lỗi cổng không mất bản tin");
console.assert(syncReport.cache.code === "PORT_FAILED");
console.assert(syncReport.cache.cleanup === "drained-small-fixture");
```

Lời giải thử một đường lỗi khác với fail-after-read. Cổng chưa đọc body clone. Helper không biết lỗi đó có ý nghĩa gì với một cơ sở lưu trữ thật; trong bài nó chỉ phân loại PORT_FAILED rồi kết thúc nhánh hữu hạn đang còn quyền đọc.

Nếu thay cổng bằng một adapter giữ reader sau khi reject, hợp đồng ownership của adapter đã khác. Không được giành khóa đó bằng cách thử thêm một reader. Cần sửa hoặc làm rõ adapter.

</details>

## Câu hỏi tự kiểm tra

1. Gán forCache = response có tạo thêm quyền đọc độc lập cho body không?
2. bodyUsed false có bảo đảm response.clone không ném TypeError không?
3. Ở ca hold, caller READ_OK và commits zero có mâu thuẫn không?
4. Khi cacheDone trả PORT_FAILED, caller đã đọc được text có phải bỏ nội dung không?
5. Vì sao source của bài dùng giới hạn byte và WeakMap thay vì chỉ tin một header?
6. Tại sao clone không phải lựa chọn mặc định cho mọi stream dài hoặc nguồn không có giới hạn?

<details>
<summary>Mở đáp án tự kiểm tra</summary>

1. Không. Đó là alias của cùng object. Một lần tiêu thụ qua một tên vẫn tác động body mà tên còn lại tham chiếu.
2. Không. Body có thể đang locked dù chưa disturbed. Cần đọc mô hình ownership; thao tác clone vẫn phải được xử lý đúng khi thất bại.
3. Không. Caller và cache có điểm hoàn tất riêng. Trong mô hình, gate giữ trước commit, không giữ việc caller bắt đầu đọc.
4. Không trong hợp đồng tùy chọn này. UI giữ nội dung và báo nhánh lưu chưa thành công. Nhưng đừng suy điều ngược: không phải mọi đầu vào lỗi đều có caller thành công.
5. Vì cổng sinh dữ liệu là nơi bài biết chắc chuỗi hữu hạn nào đã được tạo. Header không thay thế bằng chứng đó; con số payload cũng không đo tổng bộ nhớ.
6. Hai nhánh có thể tiêu thụ lệch nhau và giữ dữ liệu chờ. Cần xét kích thước, số consumer, vòng đời và đường bỏ nhánh; fixture nhỏ của bài không chứng minh an toàn tài nguyên cho nguồn tùy ý.

</details>

## Checklist trước khi xuất bản

- [ ] Viết được bên nhận Response gốc và bên nhận clone trước khi gọi consumer.
- [ ] Không dùng alias object thay cho việc chia nhánh body.
- [ ] Điểm clone nằm trước lần đọc đầu và trước khi bàn giao cho thành phần khác.
- [ ] Phân biệt cờ bodyUsed với khóa của stream.
- [ ] Nhánh không định lưu bị bỏ qua trước khi tạo clone.
- [ ] Mọi kết quả ghi tùy chọn đều có người quan sát, kể cả bỏ qua và thất bại.
- [ ] Không lấy đọc xong body làm xác nhận cổng ghi đã commit.
- [ ] Có checkpoint caller xong trong khi cache còn pending.
- [ ] Cache lỗi không xóa kết quả caller đã đọc thành công trong hợp đồng này.
- [ ] Nhánh tạo ra rồi bị từ chối có chính sách ownership/cleanup, không chỉ bỏ reference.
- [ ] Giới hạn fixture được gọi đúng là byte đầu vào, không là tổng RAM hay quota.
- [ ] Phân biệt rõ kiểm thử Node/shim của bài với native CacheStorage, lifecycle và khả năng phục hồi thực tế.

## Tổng kết

clone giải quyết một ranh giới rất cụ thể: cho hai consumer hai nhánh body khi nguồn còn đủ điều kiện chia. Nó không sửa đầu vào đã tiêu thụ, không biến lỗi nguồn thành thành công và không tự quản lý công việc nền cho ứng dụng.

Mẫu thiết kế đáng giữ lại là việc tách lời hứa. Caller nhận phản hồi ở một điểm, cổng lưu nhận một nhánh ở điểm khác, UI quan sát hai kết quả mà không làm giả sự chắc chắn. Khi thay fixture bằng adapter native, hãy giữ sự rõ ràng đó và kiểm lại những giả định mà RAM lab không thể chứng minh.

## Tài liệu tham khảo

Các nguồn sau được đối chiếu khi soạn ngày **17/12/2026**. Living Standard, Editor’s Draft và tài liệu API có thể cập nhật. Mã, fixture 128 byte, gate, outcome và bài tập là thiết kế riêng của bài.

1. [WHATWG Fetch: Response.clone](https://fetch.spec.whatwg.org/#dom-response-clone), hợp đồng clone và trường hợp body không dùng được.
2. [WHATWG Fetch: Body mixin](https://fetch.spec.whatwg.org/#body-mixin), cách đọc trạng thái và tiêu thụ body.
3. [WHATWG Streams: tee](https://streams.spec.whatwg.org/#rs-tee), quan hệ các nhánh, quyền đọc và vòng đời.
4. [W3C Service Workers: Cache.put](https://w3c.github.io/ServiceWorker/#cache-put), điểm nối sang cổng cache native, không phải mô tả port RAM.
5. [MDN Response.clone](https://developer.mozilla.org/en-US/docs/Web/API/Response/clone), tài liệu API và cảnh báo chi phí nhánh chậm.
6. [MDN Response.bodyUsed](https://developer.mozilla.org/en-US/docs/Web/API/Response/bodyUsed), ý nghĩa của cờ đã dùng.
7. [MDN ReadableStream.locked](https://developer.mozilla.org/en-US/docs/Web/API/ReadableStream/locked), trạng thái khóa khi có reader.
