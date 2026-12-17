# Ghi, đọc, cập nhật và xóa bản ghi bằng request

> **Trọng tâm bài học:** Phân biệt việc tạo request, nhận kết quả của một thao tác và xác nhận cả giao dịch đã hoàn tất. **Nguyên tắc cốt lõi:** Giao diện chỉ công bố kết quả đã chốt ở ranh giới giao dịch, còn dữ liệu nhận trong callback của request vẫn phải được đối chiếu với kết cục chung.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Chọn `add`, `get`, `put` hoặc `delete` theo ý định, không coi mọi thao tác ghi là tương đương.
2. Đọc `readyState`, `result` và `error` đúng thời điểm, phân biệt không tìm thấy với request thất bại.
3. Giải thích vì sao một request thành công vẫn có thể thuộc giao dịch bị hủy.
4. Thiết kế đọc–sửa–ghi trong cùng một giao dịch, bảo toàn các trường không sửa.
5. Chỉ xóa đúng khóa đã chọn, không suy ra số bản ghi bị xóa từ `delete().result`.
6. Kiểm tra kết quả, lỗi và rollback bằng fixture nhỏ, đồng thời nêu rõ điều gì chưa được thử trên IndexedDB thật.

## 1. Một thẻ học đã đổi màu nhưng đã được lưu chưa?

Giả sử giao diện có ba thẻ học tổng hợp. Mỗi thẻ có mã, nhãn và trạng thái. Người học muốn thêm một thẻ, đọc lại một thẻ, đánh dấu hoàn thành hoặc bỏ một thẻ khỏi danh sách.

Một lỗi dễ bỏ qua là đổi nhãn thành “Đã lưu” ngay khi request đầu tiên báo thành công. Nếu request thứ hai thất bại, thao tác đầu có thể bị rollback cùng giao dịch. Lúc ấy màu trên giao diện mô tả một ý định đã đi được nửa đường, không phải kết quả đã chốt.

Bài học dùng một phòng thí nghiệm hoàn toàn trong RAM. Không có `indexedDB.open`, kết nối cơ sở dữ liệu thật, tệp, cookie, Web Storage hay yêu cầu mạng. Các nút chỉ điều khiển lịch xử lý của những object JavaScript do chính trang tạo.

Dữ liệu khởi đầu:

| Khóa | Nhãn tổng hợp | Trạng thái | Ghi chú tùy chọn |
| --- | --- | --- | --- |
| `r1` | Ôn DOM | `new` | Đọc sơ đồ |
| `r2` | Ôn sự kiện | `done` | Không có trường này |
| `r3` | Ôn biểu mẫu | `new` | Không có trường này |

`r4` là khóa trống dành cho tình huống thêm mới. Bốn khóa này là toàn bộ miền dữ liệu của fixture. Chúng không định danh người dùng, không gắn với tài khoản và không được dùng để theo dõi ai.

### 1.1. Ba câu hỏi cần trả lời riêng

- **Lệnh đã được nhận chưa?** Một đối tượng request có thể vừa được tạo, nhưng thao tác chưa được xử lý.
- **Thao tác đó có kết quả chưa?** Request có thể có kết quả đọc, khóa vừa ghi hoặc lỗi.
- **Cả giao dịch kết thúc ra sao?** Chỉ lúc này ứng dụng mới có cơ sở chốt thông điệp chung.

Trong lab, bạn được dừng giữa ba mốc ấy. Tốc độ CPU không quyết định quan sát: mỗi lần bấm **Bước kế** chỉ xử lý một checkpoint đã định.

### 1.2. Hợp đồng kết quả của sản phẩm mẫu

Lab có hai vùng hiển thị:

1. **Kết quả tạm của request:** cho phép quan sát tiến trình, luôn ghi rõ chưa phải xác nhận giao dịch.
2. **Dữ liệu đã chốt của fixture:** chỉ thay khi giao dịch mô phỏng hoàn tất thành công.

Nếu bị hủy, vùng thứ nhất có thể vẫn ghi rằng một request trước đó từng thành công. Không sửa lịch sử ấy thành “chưa từng chạy”. Thay vào đó, kết cục chung là `abort` và vùng dữ liệu đã chốt không nhận thay đổi dở dang.

## 2. Nối thuật ngữ trong bài với IndexedDB

### 2.1. Bốn phương thức không phải bốn cách viết của cùng một lệnh

| Ý định | Phương thức của object store | Khi request thành công | Câu hỏi ứng dụng vẫn cần trả lời |
| --- | --- | --- | --- |
| Chỉ thêm nếu chưa có khóa | `add(value)` | `result` là khóa | Giao dịch có chốt được không? |
| Đọc một giá trị theo khóa | `get(key)` | `result` là giá trị hoặc `undefined` | Giá trị có đúng schema ứng dụng không? |
| Ghi mới hoặc thay giá trị ở khóa | `put(value)` | `result` là khóa | Có đang vô ý thay toàn bộ bản ghi không? |
| Xóa đúng khóa | `delete(key)` | `result` là `undefined` | Trước đó khóa có bản ghi không? |

Đây là cách dùng hẹp theo khóa cụ thể. Những phương thức nhận query còn có thể làm việc với key range trong API thật; bài không đưa range vào lab. Đặc biệt, không thay một thao tác xóa theo khóa bằng lệnh xóa toàn store. [W3C: object store API](https://www.w3.org/TR/IndexedDB-3/#idbobjectstore).

`add` diễn đạt ý định “tạo mới”, nên va chạm khóa là dữ kiện cần xử lý. `put` chấp nhận cả tạo lẫn thay thế. Chọn `put` chỉ để tránh lỗi trùng có thể che một lỗi nghiệp vụ: màn hình đang tạo mới nhưng lại sửa thẻ đã có. [Tham chiếu add](https://developer.mozilla.org/en-US/docs/Web/API/IDBObjectStore/add), [tham chiếu put](https://developer.mozilla.org/en-US/docs/Web/API/IDBObjectStore/put).

### 2.2. Một request không phải Promise

Các phương thức trên trả `IDBRequest`, không trực tiếp trả bản ghi và không tự trở thành Promise. `readyState` đi từ `pending` sang `done`; đọc `result` hoặc `error` quá sớm có thể ném `InvalidStateError`. Kết quả được nhận qua sự kiện tương ứng. [W3C: IDBRequest](https://www.w3.org/TR/IndexedDB-3/#request-api).

Vì vậy, đặt `await` trước một request không tự biến vòng đời sự kiện thành đợi kết quả. Trong lab không có Promise, timer hoặc tác vụ I/O; lịch chạy bằng tay giúp bạn nhìn thấy chính khoảng cách thường bị một abstraction che đi.

### 2.3. Không có bản ghi không đồng nghĩa với lỗi

Với `get`, `undefined` có thể là kết quả hợp lệ. Trong schema của lab, mọi bản ghi đều là object có ba trường bắt buộc, nên `undefined` được diễn giải là không tìm thấy. API thật còn cho phép những mô hình giá trị khác; nếu cần phân biệt “không có record” với “record có giá trị undefined”, cần dùng cách kiểm tra tồn tại phù hợp, chẳng hạn cursor. [Tham chiếu get](https://developer.mozilla.org/en-US/docs/Web/API/IDBObjectStore/get).

Với `delete`, `undefined` là kết quả thành công bình thường, không phải số hàng. Trong ca cần biết có một thẻ để bỏ hay không, lab đọc trước rồi xóa trong cùng giao dịch. Ca xóa khóa vắng cố ý không đưa ra thông báo “đã xóa một bản ghi”. [Tham chiếu delete](https://developer.mozilla.org/en-US/docs/Web/API/IDBObjectStore/delete).

### 2.4. Ranh giới hoàn tất

Một request có thể thành công rồi giao dịch vẫn bị hủy. Trong API thật, `complete` là sự kiện hoàn tất giao dịch; lỗi request không được xử lý thích hợp có thể dẫn tới abort. [W3C: vòng đời giao dịch](https://www.w3.org/TR/IndexedDB-3/#transaction-lifecycle).

Lab chọn chính sách đơn giản: request lỗi là hủy cả lượt, không có cơ chế tiếp tục bằng cách ngăn hành vi mặc định của sự kiện lỗi. Đây là chính sách của fixture, không phải khẳng định API thật không có lựa chọn khác.

## 3. Quyền sở hữu và thứ tự quan sát

### 3.1. Một lượt có một chủ

`makeCase` sở hữu một database RAM và một giao dịch. Không có hai giao dịch cùng hoạt động trên fixture ấy. Nhờ vậy, bảng dữ liệu đã chốt không bị một lượt khác thay giữa hai bước bấm.

Đây là giới hạn học tập, không phải bộ mô phỏng lịch chạy đồng thời của trình duyệt. Không dùng kết quả lab để kết luận về tranh chấp giữa tab, process hay kết nối IndexedDB.

### 3.2. Giao dịch sống không có nghĩa có thể enqueue ở mọi nơi

Lab chỉ cho thêm request khi đang dựng giao dịch hoặc đang chạy callback thành công. Bấm một nút khác giữa hai checkpoint không mở lại quyền enqueue.

Trong API thật cũng phải quan tâm trạng thái active/inactive của giao dịch. Đừng tạo giao dịch rồi đi chờ công việc bên ngoài, sau đó giả định object store cũ còn nhận lệnh. Chuẩn bị dữ liệu độc lập trước; thao tác phụ thuộc kết quả đọc cần được sắp xếp trong vòng đời giao dịch thích hợp. [W3C: transaction lifecycle](https://w3c.github.io/IndexedDB/#transaction-lifecycle).

Quy tắc lab còn hẹp hơn nền tảng: callback phải đồng bộ, không có mục tiêu mô phỏng microtask, event bubbling hay toàn bộ thuật toán tự commit.

### 3.3. Sơ đồ một lượt

```mermaid
flowchart TD
  A[Chọn một ca cố định] --> B[Tạo fixture RAM mới]
  B --> C[Dựng giao dịch và request]
  C --> D{Có lỗi đồng bộ?}
  D -->|Có| E[Chuẩn bị abort]
  D -->|Không| F[Chờ Bước kế]
  F --> G{Còn request?}
  G -->|Có| H[Xử lý một request]
  H --> I{Thành công?}
  I -->|Có| J[Callback nhận kết quả tạm]
  J --> K{Callback thêm request?}
  K -->|Có hoặc không| F
  I -->|Không| E
  G -->|Không| L{Checkpoint chốt có lỗi?}
  L -->|Không| M[Chốt toàn bộ RAM làm việc]
  M --> N[complete và thông báo đã chốt]
  L -->|Có| E
  E --> O[Đánh dấu request còn chờ là AbortError]
  O --> P[abort và giữ dữ liệu đã chốt cũ]
```

Sơ đồ có nhánh lỗi ở cuối dù mọi request trước đó đã thành công. Không cần gây đầy kho hoặc lỗi đĩa thật để thực hành nhánh này: một cờ fixture phát lỗi xác định.

## 4. Ví dụ hoàn chỉnh: request lab chỉ dùng RAM

### 4.1. Cách dùng và tiêu chí quan sát

Lưu nguyên khối HTML dưới đây thành trang học tập riêng. Nó không nhập thư viện, không tải tài nguyên ngoài, không đọc dữ liệu của một website có sẵn. Phần lõi gắn vào `globalThis.RequestLab` để các bộ kiểm thử ở dưới dùng lại được.

Thử ca **Thêm r4**:

1. Sau **Bắt đầu**, request còn `pending`; bảng đã chốt vẫn có ba dòng.
2. Bấm **Bước kế** một lần: request đã thành công với khóa `r4`, nhưng bảng đã chốt vẫn có ba dòng.
3. Bấm tiếp: kết cục `complete`, bảng có thêm `r4`.

Thử **Ghi rồi trùng khóa**: sau thành công của request đầu, bước sau lỗi. Tiếp tục đến `abort`, kiểm tra `r1` vẫn có trạng thái `new` và ghi chú cũ còn nguyên.

### 4.2. Toàn bộ trang

```html
<!doctype html>
<html lang="vi">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Request lab trong RAM</title>
<style>
  body { font: 1rem/1.55 system-ui; max-width: 70rem; margin: 2rem auto;
         padding: 0 1rem; color: #172033; background: #f7f9fc; }
  fieldset, section { border: 1px solid #aab6c9; padding: 1rem;
                     margin: 1rem 0; background: white; }
  button, select { font: inherit; padding: .45rem; margin: .2rem; }
  button:focus-visible, select:focus-visible { outline: 3px solid #065ac1;
                                              outline-offset: 3px; }
  pre { white-space: pre-wrap; overflow-wrap: anywhere; }
  .notice { border-left: .35rem solid #065ac1; padding-left: 1rem; }
</style>
</head>
<body>
<h1>Request lab trong RAM</h1>
<p class="notice">Mô phỏng hữu hạn. Không mở IndexedDB, không lưu qua lần tải
lại, không đọc dữ liệu người dùng và không dùng mạng.</p>
<fieldset>
  <legend>Điều khiển một lượt</legend>
  <label for="case">Tình huống:</label>
  <select id="case">
    <option value="add">Thêm r4</option>
    <option value="duplicate">Thêm trùng r1</option>
    <option value="get">Đọc r2</option>
    <option value="missing">Đọc r4 đang vắng</option>
    <option value="put">Put thay toàn bộ r1</option>
    <option value="update">Đọc rồi đổi trạng thái r1</option>
    <option value="delete">Đọc rồi xóa đúng r2</option>
    <option value="delete-missing">Xóa khóa r4 đang vắng</option>
    <option value="rollback">Ghi rồi trùng khóa</option>
    <option value="commit-fail">Request thành công, chốt lỗi giả</option>
    <option value="sync-error">Ghi qua giao dịch readonly</option>
    <option value="handler-error">Callback cố ý ném lỗi</option>
  </select>
  <button id="start" type="button">Bắt đầu</button>
  <button id="step" type="button" disabled>Bước kế</button>
  <button id="stop" type="button" disabled>Dừng giao dịch</button>
  <button id="reset" type="button">Đặt lại lab</button>
</fieldset>
<p id="status" role="status" aria-live="polite">Chưa có lượt.</p>
<section aria-labelledby="requests-title">
  <h2 id="requests-title">Kết quả tạm của request</h2>
  <pre id="requests">Chưa có.</pre>
</section>
<section aria-labelledby="rows-title">
  <h2 id="rows-title">Dữ liệu đã chốt của fixture</h2>
  <pre id="rows">Chưa có fixture.</pre>
</section>
<section aria-labelledby="trace-title">
  <h2 id="trace-title">Nhật ký hữu hạn</h2>
  <pre id="trace">Chưa có.</pre>
</section>
<script>
"use strict";
globalThis.RequestLab = (() => {
  const KEYS = Object.freeze(["r1", "r2", "r3", "r4"]);
  const CASES = Object.freeze([
    "add", "duplicate", "get", "missing", "put", "update",
    "delete", "delete-missing", "rollback", "commit-fail",
    "sync-error", "handler-error"
  ]);
  const SEED = Object.freeze([
    Object.freeze({ id: "r1", title: "Ôn DOM", state: "new",
                    note: "Đọc sơ đồ" }),
    Object.freeze({ id: "r2", title: "Ôn sự kiện", state: "done" }),
    Object.freeze({ id: "r3", title: "Ôn biểu mẫu", state: "new" })
  ]);
  function fault(name, message) {
    const e = new Error(message);
    e.name = name;
    return e;
  }
  function key(value) {
    if (typeof value !== "string" || !KEYS.includes(value)) {
      throw new RangeError("Chỉ nhận khóa r1, r2, r3, r4 của fixture");
    }
    return value;
  }
  function row(value) {
    if (!value || Object.getPrototypeOf(value) !== Object.prototype) {
      throw new TypeError("Bản ghi phải là object dữ liệu thông thường");
    }
    const names = Reflect.ownKeys(value);
    const allowed = ["id", "title", "state", "note"];
    if (names.some(n => typeof n !== "string" || !allowed.includes(n))) {
      throw new TypeError("Có trường ngoài schema của lab");
    }
    const d = Object.getOwnPropertyDescriptors(value);
    if (names.some(n => !Object.hasOwn(d[n], "value"))) {
      throw new TypeError("Lab không nhận accessor");
    }
    const id = key(d.id && d.id.value);
    const title = d.title && d.title.value;
    const state = d.state && d.state.value;
    if (typeof title !== "string" || title.length > 40 ||
        title.trim().length === 0 || !["new", "done"].includes(state)) {
      throw new TypeError("Sai title hoặc state");
    }
    const out = { id, title, state };
    if (Object.hasOwn(d, "note")) {
      if (typeof d.note.value !== "string" || d.note.value.length > 40) {
        throw new TypeError("Sai note");
      }
      out.note = d.note.value;
    }
    return out;
  }
  const copy = value => value === undefined ? undefined : { ...value };
  const mapCopy = source =>
    new Map([...source].map(([k, v]) => [k, copy(v)]));
  function requestModel(label) {
    let done = false, result, error = null;
    const view = {
      label, onsuccess: null, onerror: null,
      get readyState() { return done ? "done" : "pending"; },
      get result() {
        if (!done) throw fault("InvalidStateError", "Request chưa xong");
        return result;
      },
      get error() {
        if (!done) throw fault("InvalidStateError", "Request chưa xong");
        return error;
      }
    };
    return {
      view,
      settle(value, reason = null) {
        if (done) throw new Error("Request được settle hai lần");
        done = true;
        error = reason;
        result = reason ? undefined : value;
      }
    };
  }
  // Chỉ là lời gọi callback của fixture, không phải DOM Event.
  function emit(fn, type, target) {
    if (typeof fn === "function") {
      fn(Object.freeze({ type, target, currentTarget: target }));
    }
  }
  function create() {
    let committed = new Map(SEED.map(v => [v.id, copy(v)]));
    let owner = null, stepping = false;
    function rows() {
      return KEYS.filter(k => committed.has(k)).map(k => copy(committed.get(k)));
    }
    function begin(mode, build, options = {}) {
      if (owner) throw fault("BusyError", "Lab chỉ cho một giao dịch");
      if (!["readonly", "readwrite"].includes(mode)) {
        throw new TypeError("Sai mode");
      }
      if (typeof build !== "function" ||
          (options.failCommit !== undefined &&
           typeof options.failCommit !== "boolean")) {
        throw new TypeError("Sai hợp đồng dựng fixture");
      }
      const t = {
        phase: "building", outcome: "pending", reason: null,
        setupError: null, handlerError: null, list: [], queue: [],
        work: mapCopy(committed), failCommit: options.failCommit === true
      };
      function abortWith(reason) {
        if (t.phase === "finished" || t.phase === "aborting") return;
        t.reason = reason;
        t.phase = "aborting";
        t.queue.length = 0;
      }
      const tx = {
        mode, oncomplete: null, onabort: null,
        get phase() { return t.phase; },
        get outcome() { return t.outcome; },
        get reason() { return t.reason; },
        get setupError() { return t.setupError; },
        get handlerError() { return t.handlerError; },
        get requests() { return t.list.map(x => x.view); },
        abort() {
          if (t.phase === "finished") {
            throw fault("InvalidStateError", "Lượt đã kết thúc");
          }
          abortWith(fault("AbortError", "Người học dừng lượt"));
        }
      };
      function ensure(write) {
        if (!["building", "callback"].includes(t.phase)) {
          throw fault("TransactionInactiveError", "Không ở cửa sổ enqueue");
        }
        if (write && mode !== "readwrite") {
          throw fault("ReadOnlyError", "Lượt này chỉ được đọc");
        }
        if (t.list.length >= 6) {
          throw new RangeError("Lab giới hạn sáu request một lượt");
        }
      }
      function enqueue(label, operation) {
        const r = requestModel(label);
        t.list.push(r);
        t.queue.push({ r, operation });
        return r.view;
      }
      const store = Object.freeze({
        add(value) {
          ensure(true);
          const data = row(value);
          return enqueue("add " + data.id, work => {
            if (work.has(data.id)) {
              throw fault("ConstraintError", "Khóa đã tồn tại");
            }
            work.set(data.id, copy(data));
            return data.id;
          });
        },
        put(value) {
          ensure(true);
          const data = row(value);
          return enqueue("put " + data.id, work => {
            work.set(data.id, copy(data));
            return data.id;
          });
        },
        get(value) {
          ensure(false);
          const k = key(value);
          return enqueue("get " + k, work => copy(work.get(k)));
        },
        delete(value) {
          ensure(true);
          const k = key(value);
          return enqueue("delete " + k, work => {
            work.delete(k);
            return undefined;
          });
        }
      });
      function rememberObserverError(e) {
        if (!t.handlerError) t.handlerError = e;
      }
      function next() {
        if (t.phase === "finished") return false;
        if (t.phase === "aborting") {
          const waiting = t.list.find(r => r.view.readyState === "pending");
          if (waiting) {
            waiting.settle(undefined, fault("AbortError", "Lượt bị hủy"));
            try { emit(waiting.view.onerror, "error", waiting.view); }
            catch (e) { rememberObserverError(e); }
            return true;
          }
          t.phase = "finished";
          t.outcome = "abort";
          owner = null;
          try { emit(tx.onabort, "abort", tx); }
          catch (e) { rememberObserverError(e); }
          return true;
        }
        const task = t.queue.shift();
        if (!task) {
          if (t.failCommit && mode === "readwrite") {
            abortWith(fault("QuotaExceededError", "Lỗi chốt cố định của fixture"));
            return true;
          }
          if (mode === "readwrite") committed = mapCopy(t.work);
          t.phase = "finished";
          t.outcome = "complete";
          owner = null;
          // Lỗi observer sau complete không thể rollback phần đã chốt.
          try { emit(tx.oncomplete, "complete", tx); }
          catch (e) { rememberObserverError(e); }
          return true;
        }
        let result;
        try {
          result = task.operation(t.work);
        } catch (e) {
          task.r.settle(undefined, e);
          abortWith(e); // Chính sách lab: request lỗi thì hủy cả lượt.
          try { emit(task.r.view.onerror, "error", task.r.view); }
          catch (observerError) { rememberObserverError(observerError); }
          return true;
        }
        task.r.settle(result);
        t.phase = "callback";
        try {
          emit(task.r.view.onsuccess, "success", task.r.view);
        } catch (e) {
          rememberObserverError(e);
          abortWith(fault("AbortError", "Callback của fixture ném lỗi"));
        }
        if (t.phase === "callback") t.phase = "waiting";
        return true;
      }
      owner = { next, phase: () => t.phase };
      try {
        const returned = build(store, tx);
        if (returned && typeof returned.then === "function") {
          throw new TypeError("Builder của lab phải đồng bộ");
        }
      } catch (e) {
        t.setupError = e;
        abortWith(e); // Adapter không để batch dựng dở tự commit.
      }
      if (t.phase === "building") t.phase = "waiting";
      return tx;
    }
    return Object.freeze({
      begin, rows,
      get busy() { return owner !== null; },
      step() {
        if (!owner) return false;
        if (stepping || !["waiting", "aborting"].includes(owner.phase())) {
          throw fault("InvalidStateError", "Không lồng checkpoint của fixture");
        }
        stepping = true;
        try { return owner.next(); }
        finally { stepping = false; }
      }
    });
  }
  function drain(db) {
    let steps = 0;
    while (db.busy && steps < 12) {
      db.step();
      steps++;
    }
    if (db.busy) throw new Error("Vượt ngân sách bước hữu hạn");
    return steps;
  }
  function display(value) {
    if (value === undefined) return "undefined";
    return JSON.stringify(value);
  }
  function makeCase(name) {
    if (!CASES.includes(name)) throw new RangeError("Không có ca này");
    const db = create();
    const log = [];
    let candidate, foundBefore = null;
    let message = "Đang chờ; chưa xác nhận giao dịch.";
    function watch(r, label, after) {
      r.onsuccess = () => {
        candidate = r.result;
        log.push(label + " success: " + display(r.result));
        if (after) after(r.result);
      };
      r.onerror = () => log.push(label + " error: " + r.error.name);
      return r;
    }
    const mode = ["get", "missing", "sync-error"].includes(name)
      ? "readonly" : "readwrite";
    const tx = db.begin(mode, (store) => {
      if (name === "add" || name === "commit-fail") {
        watch(store.add({ id: "r4", title: "Ôn Fetch", state: "new" }), "add");
      } else if (name === "duplicate") {
        watch(store.add({ id: "r1", title: "Nhãn mới", state: "new" }), "add");
      } else if (name === "get" || name === "missing") {
        watch(store.get(name === "get" ? "r2" : "r4"), "get");
      } else if (name === "put") {
        watch(store.put({ id: "r1", title: "DOM mới", state: "done" }), "put");
      } else if (name === "update") {
        watch(store.get("r1"), "get", old => {
          if (!old) throw new Error("Fixture phải có r1");
          watch(store.put({ ...old, state: "done" }), "put");
        });
      } else if (name === "delete") {
        watch(store.get("r2"), "get", old => {
          foundBefore = old !== undefined;
          if (foundBefore) watch(store.delete("r2"), "delete");
        });
      } else if (name === "delete-missing") {
        watch(store.delete("r4"), "delete");
      } else if (name === "rollback") {
        watch(store.put({ id: "r1", title: "Chưa được chốt", state: "done" }), "put");
        watch(store.add({ id: "r2", title: "Trùng", state: "new" }), "add");
        watch(store.get("r3"), "get-sau");
      } else if (name === "sync-error") {
        store.put({ id: "r1", title: "Không được ghi", state: "done" });
      } else if (name === "handler-error") {
        watch(store.get("r1"), "get", () => {
          throw new Error("Lỗi diễn giải cố định");
        });
      }
    }, { failCommit: name === "commit-fail" });
    if (tx.setupError) log.push("setup throw: " + tx.setupError.name);
    tx.oncomplete = () => {
      message = "complete: lượt RAM đã chốt; không phải lưu đĩa hay sao lưu.";
      log.push("transaction complete");
    };
    tx.onabort = () => {
      message = "abort: không chốt thay đổi; lý do " + tx.reason.name + ".";
      log.push("transaction abort: " + tx.reason.name);
    };
    function snapshot() {
      return {
        name, phase: tx.phase, outcome: tx.outcome, message,
        candidate: candidate && typeof candidate === "object"
          ? copy(candidate) : candidate,
        foundBefore,
        reason: tx.reason ? tx.reason.name : null,
        handlerError: tx.handlerError ? tx.handlerError.name : null,
        requests: tx.requests.map(r => ({
          label: r.label, readyState: r.readyState,
          result: r.readyState === "done" ? display(r.result) : "(chưa đọc)",
          error: r.readyState === "done" && r.error ? r.error.name : null
        })),
        rows: db.rows(), log: log.slice()
      };
    }
    return Object.freeze({
      snapshot, step: () => db.step(),
      abort() { if (db.busy) tx.abort(); },
      drain: () => drain(db)
    });
  }
  function mount(root) {
    const pick = root.getElementById("case");
    const start = root.getElementById("start");
    const step = root.getElementById("step");
    const stop = root.getElementById("stop");
    const reset = root.getElementById("reset");
    const status = root.getElementById("status");
    const requests = root.getElementById("requests");
    const rows = root.getElementById("rows");
    const trace = root.getElementById("trace");
    let run = null, disposed = false;
    function render() {
      const s = run && run.snapshot();
      step.disabled = !s || s.outcome !== "pending";
      stop.disabled = !s || s.outcome !== "pending" || s.phase === "aborting";
      status.textContent = s
        ? s.message + " Pha fixture: " + s.phase + "."
        : "Chưa có lượt.";
      requests.textContent = s ? JSON.stringify(s.requests, null, 2) : "Chưa có.";
      rows.textContent = s ? JSON.stringify(s.rows, null, 2) : "Chưa có fixture.";
      trace.textContent = s && s.log.length ? s.log.join("\n") : "Chưa có.";
    }
    function retire() {
      if (run) {
        run.abort();
        run.drain();
      }
      run = null;
    }
    function onStart() {
      if (disposed) return;
      retire();
      run = makeCase(pick.value);
      render();
    }
    function onStep() {
      if (disposed) return;
      if (run) run.step();
      render();
    }
    function onStop() {
      if (disposed) return;
      if (run) run.abort();
      render();
    }
    function onReset() {
      if (disposed) return;
      retire();
      render();
    }
    start.addEventListener("click", onStart);
    step.addEventListener("click", onStep);
    stop.addEventListener("click", onStop);
    reset.addEventListener("click", onReset);
    render();
    return Object.freeze({
      dispose() {
        if (disposed) return;
        disposed = true;
        retire();
        start.removeEventListener("click", onStart);
        step.removeEventListener("click", onStep);
        stop.removeEventListener("click", onStop);
        reset.removeEventListener("click", onReset);
        render();
      }
    });
  }
  return Object.freeze({
    create, drain, makeCase, mount, cases: CASES,
    seed: () => SEED.map(copy)
  });
})();
</script>
<script>
"use strict";
globalThis.requestLabView = RequestLab.mount(document);
</script>
</body>
</html>
```

### 4.3. Ba quyết định thiết kế cần giữ khi đọc code

1. **Snapshot trước khi xử lý:** `row(value)` tạo bản ghi mới ngay khi gọi add/put. Sửa object đầu vào sau đó không thay payload đang xếp hàng. `rows()` và kết quả get cũng không trả trực tiếp object nằm trong kho đã chốt.
2. **Vùng làm việc riêng:** request chỉ thao tác trên `t.work`. Chỉ checkpoint complete mới thay `committed`. Nhờ đó ca rollback diễn đạt rõ khác biệt giữa kết quả request và kết quả giao dịch mà không dùng dữ liệu thật.
3. **Một chính sách lỗi bảo thủ:** builder dựng dở, request lỗi hoặc callback đang xử lý ném lỗi đều dẫn đến abort. Không có retry âm thầm, không biến lỗi thành thông báo đã lưu và không mở rộng phạm vi xóa.

Các giới hạn bốn khóa, sáu request, 40 code unit cho nhãn/ghi chú và 12 bước drain là hợp đồng riêng của bài. Chúng không phải hạn mức IndexedDB, kích thước lưu trữ thật hoặc benchmark.

Validator còn cố ý chỉ nhận object dữ liệu có prototype Object.prototype của cùng realm với lõi, không có accessor hoặc field lạ. Object từ realm khác không thuộc hợp đồng fixture; đây không phải giới hạn kiểu dữ liệu của IndexedDB. Guard step từ chối checkpoint chạy lồng để một lần bấm không bị callback tự biến thành nhiều bước; guard ấy cũng là thiết kế của lab.

### 4.4. Điều gì đã được mô hình hóa, điều gì không?

| Có trong fixture | Không có trong fixture |
| --- | --- |
| Request pending/done và hai callback | DOM Event thật, bubbling, cancelable và default action |
| Snapshot object ba/bốn trường | Toàn bộ structured serialization của IndexedDB |
| Thứ tự request trong một lượt | Lịch chạy nhiều connection/tab/worker |
| Callback có thể enqueue request phụ thuộc | Toàn bộ thuật toán active/inactive và microtask của trình duyệt |
| Chốt hoặc bỏ vùng RAM làm việc | I/O đĩa, durability, quota thật, eviction và khôi phục sau restart |
| Một lỗi chốt định trước | Cách tái tạo sự cố thiết bị hoặc dò hạn mức |
| Xóa chính xác r1/r2/r3/r4 | Key range, clear, deleteDatabase và schema upgrade |

`phase`, `outcome`, `reason`, `setupError` và `handlerError` là trường do lab tự thiết kế, không phải bộ thuộc tính gắn thêm vào một `IDBTransaction` thật. Các Error có tên quen thuộc cũng không biến chúng thành DOMException của engine.

## 5. Đọc từng thao tác qua đầu ra quan sát được

### 5.1. Add: lỗi trùng khóa mang ý nghĩa sản phẩm

Ca `add` cố thêm `r4`. Trước checkpoint complete, không dùng ứng viên `"r4"` làm bằng chứng danh sách đã lưu có bốn thẻ. Ứng viên chỉ cho biết request này đã xử lý thành công trong lượt đang mở.

Ca `duplicate` cố thêm `r1` đã tồn tại. Lỗi `ConstraintError` là một kết cục hợp lệ của ý định tạo mới. Không tự chuyển nó thành `put`, bởi làm vậy thay đổi ý nghĩa từ “tạo thẻ mới” thành “thay thẻ cũ”.

Một giao diện tạo mới nên có nhãn sửa được như “Mã này đã có, hãy xem lại mục đang chọn”, không chỉ có một dòng “Lỗi không rõ”. Trong lab, mã là fixture cố định, nên cách xử lý là chọn ca khác hoặc đặt lại, không sinh thêm khóa vô hạn để tránh va chạm.

### 5.2. Get: không tìm thấy không phải error

Ca `missing` có request `get r4` thành công với `undefined`. Nó kết thúc `complete` chứ không `abort`. Đó là khác biệt có thể kiểm bằng cả outcome và request.error.

Thông điệp sản phẩm có thể là “Không có thẻ ở mã này”. Nếu giao diện có mặc định để tiếp tục sử dụng, hãy giữ mặc định trong RAM; đừng tự ghi một thẻ mới chỉ vì thao tác đọc trả vắng.

Bản ghi đọc được là dữ liệu đầu vào cho ứng dụng, không phải lệnh. Trong schema lab, dữ liệu được dựng và kiểm soát hoàn toàn, nên đường đọc không cần chạy lại toàn bộ validator. Khi thiết kế adapter cho nguồn dữ liệu khác, cần xác định ai chịu trách nhiệm kiểm schema trước khi render hoặc dùng vào nghiệp vụ.

Đừng thay `value === undefined` bằng `!value` như một quy tắc tổng quát. Nếu hợp đồng giá trị cho phép số zero, boolean false hoặc chuỗi rỗng, kiểm truthy sẽ làm mất phân biệt. Lab cố tình dùng object để miền diễn giải gọn và không trộn thêm kiểu.

### 5.3. Put: thay giá trị, không tự vá trường

Ca `put` ghi bản mới của `r1` chỉ có `id`, `title` và `state`. Sau complete, trường `note` cũ không còn. Đây không phải lỗi clone, cũng không phải mất một trường ngẫu nhiên: payload thay thế không chứa nó.

Muốn đổi riêng trạng thái, ca `update`:

1. Enqueue `get("r1")`.
2. Trong callback, kiểm giá trị có tồn tại.
3. Tạo object mới từ giá trị cũ, thay đúng `state`.
4. Enqueue `put` trong cửa sổ callback của cùng lượt.
5. Chờ complete để chốt thông báo.

Nếu sửa trực tiếp `old.state` rồi không gọi put, bạn chỉ sửa object vừa nhận. Không có cơ chế tự theo dõi object JavaScript để ghi thay bạn. Nếu gọi put với chỉ một phần dữ liệu, ứng dụng đang chọn thay thế bằng phần đó chứ không chọn một phép PATCH.

Không cần đưa một phép tải tài nguyên vào giữa bước 2 và bước 4 để hiểu cơ chế. Dữ liệu bất đồng bộ không phụ thuộc vào kết quả đọc nên được chuẩn bị trước; nếu phụ thuộc, cần thiết kế lại ranh giới công việc và kiểm thử vòng đời native riêng.

### 5.4. Delete: chính xác một khóa và một lời hứa vừa đủ

Ca `delete` đọc `r2` trước. Nếu có, callback enqueue delete cùng khóa. Sau complete, lab biết cả hai điều trong hợp đồng lượt: trước đó đọc thấy thẻ và sau đó lệnh xóa đúng khóa đã được chốt.

Ca `delete-missing` chỉ gửi delete tới `r4` đang vắng. Request vẫn thành công với `undefined`; dữ liệu đã chốt không đổi. Nó không tạo ra số đếm bằng một, cũng không cần abort.

Sự khác biệt này quan trọng cho câu chữ:

- “Lệnh bỏ mã r4 đã hoàn tất” không khẳng định trước đó có bản ghi.
- “Đã bỏ thẻ vừa đọc thấy ở r2” cần bằng chứng đọc trước trong cùng hợp đồng thao tác.
- “Đã xóa tất cả dữ liệu liên quan” vượt phạm vi lab và không được suy ra từ một lệnh theo khóa.

Không dùng `clear` để sửa tình huống “không tìm thấy đúng thẻ”. Phạm vi xóa lớn hơn không làm bằng chứng về khóa cần xóa trở nên tốt hơn.

## 6. Thành công cục bộ và thất bại toàn lượt

### 6.1. Trace của ca ghi rồi trùng

| Bước | Request/transaction | Dữ liệu đã chốt | Cách hiểu đúng |
| --- | --- | --- | --- |
| Vừa bắt đầu | Ba request pending | Ba dòng ban đầu | Chưa có kết quả |
| Bước 1 | Put r1 success, hai request còn chờ | Vẫn ban đầu | Có thay đổi trong vùng làm việc |
| Bước 2 | Add r2 lỗi ConstraintError | Vẫn ban đầu | Lượt chuyển sang aborting |
| Bước 3 | Get r3 nhận AbortError | Vẫn ban đầu | Request chờ không được chạy tiếp bình thường |
| Bước 4 | Transaction abort | Vẫn ban đầu | Không công bố ứng viên put như dữ liệu đã lưu |

Ở bước cuối, request put vẫn có `readyState: "done"` và `error: null`. Nó đã thành công ở cấp thao tác. Điều bị phủ định là kết luận “mọi thay đổi của giao dịch đã được chốt”, không phải sự kiện quá khứ.

Nếu chỉ kiểm request đầu, test sẽ bỏ qua chính lỗi sản phẩm cần ngăn. Assertion quan trọng là dữ liệu đã chốt của `r1` vẫn như trước lượt và outcome chung bằng `abort`.

### 6.2. Lỗi khi chốt, không gây đầy kho thật

Ca `commit-fail` xử lý add r4 thành công. Bước tiếp theo phát `QuotaExceededError` cố định của fixture; bước sau mới công bố abort. Toàn bộ ba dòng ban đầu vẫn giữ nguyên.

Ca này chỉ kiểm hợp đồng ứng dụng khi thao tác cuối không xác nhận được. Nó không chứng minh engine IndexedDB cụ thể sẽ ném cùng lỗi ở cùng checkpoint, không đo dung lượng trống, không tạo tải và không yêu cầu tăng dữ liệu.

Không tự retry để cố đổi kết quả. Nếu sản phẩm thực có chiến lược retry, nó cần điều kiện rõ, ngân sách hữu hạn, nhận diện việc đã chốt hay chưa và chính sách bảo toàn dữ liệu. Lab không giả vờ đã giải bài toán đó.

### 6.3. Lỗi đồng bộ khác lỗi request

Ca `sync-error` gọi put khi mode là readonly. Không có request put được tạo. Adapter dựng lượt bắt lỗi đồng bộ rồi chuyển sang abort; điều này tránh một batch dựng dở vô tình đi đến complete.

Trong lab, `setupError` lưu lỗi dựng, `reason` diễn đạt lý do abort. Tách hai thông tin giúp chẩn đoán mà không làm UI báo “request put error” cho một request chưa từng tồn tại.

Có thể tự quan sát:

- `requests.length` bằng zero;
- `phase` là aborting ngay sau start;
- sau checkpoint cuối, outcome là abort;
- rows vẫn bằng seed.

Đừng chỉ gắn onerror lên một biến request rồi tin rằng nó bắt được mọi lỗi trước khi phép gán tạo ra biến ấy.

### 6.4. Callback cũng là code có thể lỗi

Ca `handler-error` đọc r1 thành công, sau đó callback cố ý ném một Error thông thường. Lab ghi `handlerError` để không mất nguồn chẩn đoán, rồi hủy lượt với `AbortError`.

Ngược lại, nếu observer complete của fixture ném lỗi sau khi vùng RAM đã chốt, lab không rollback. Kiểm thử ở dưới phân biệt hai thời điểm này. Một lỗi render sau hoàn tất không có quyền viết lại lịch sử giao dịch.

Các callback lab đều đồng bộ và nhỏ. Không gắn callback async hoặc trả Promise từ builder rồi kỳ vọng drain bằng tay sẽ quan sát tất cả tác vụ của bạn. Cổng builder từ chối kết quả thenable, nhưng nó không phải sandbox có khả năng ngăn mọi side effect bên trong một hàm tùy ý. Chỉ dùng code fixture được cung cấp và dữ liệu tổng hợp.

### 6.5. Dừng và đặt lại

**Dừng giao dịch** thể hiện ý định abort. Nếu request còn chờ, tiếp tục bấm Bước kế để thấy chúng nhận AbortError rồi lượt kết thúc. Không gọi đây là hoàn tác một giao dịch đã complete.

**Đặt lại lab** thu hồi lượt hiện tại, drain hữu hạn phần abort rồi bỏ fixture. Lần bắt đầu kế tiếp tạo seed mới. Đây là khởi tạo một thí nghiệm độc lập, không phải chức năng khôi phục dữ liệu đã xóa trên thiết bị.

## 7. Một adapter giao diện nên giữ gì?

### 7.1. Tách ứng viên khỏi kết quả xác nhận

`candidate` là dữ liệu tạm phục vụ quan sát. `outcome` là kết cục chung. `rows` là dữ liệu đã chốt của fixture.

Ba trường này không nên được ép thành một boolean `saved`. Nếu làm thế, ca get vắng, request trùng và commit lỗi dễ bị hiển thị giống nhau, hoặc một request success khiến nút Lưu biến mất sớm.

Một cấu trúc UI rõ hơn có ba câu:

- “Đang xử lý” khi chưa có outcome cuối;
- “Lượt đã chốt” khi complete;
- “Không chốt thay đổi” khi abort, kèm lý do vừa đủ.

Chữ “chốt” trong trang luôn được giới hạn bằng “RAM”. Đừng đổi thành “đã sao lưu” hoặc “sẽ còn ở lần mở sau”: lab không tạo một bản sao độc lập, không kiểm engine đĩa và mất dữ liệu khi trang bị tải lại.

### 7.2. Render không tham gia sửa kho

Hàm `render` chỉ đọc snapshot và gán `textContent`. Nó không gọi add, put hoặc delete. Vì vậy, render lại không tạo một request mới, không retry ngầm và không tự sửa record khi đọc lỗi.

Điều này cũng giúp kiểm bằng DOM shim: có thể gọi render qua các nút nhiều lần mà dữ liệu chỉ đổi khi bước lõi cho phép.

Đầu vào của select là tập cố định. Nếu ứng dụng thay nó bằng giá trị tùy ý từ nơi khác, cần có lớp xác thực tương ứng. `makeCase` hiện từ chối tên ca ngoài danh sách, thay vì chọn một ca gần giống hoặc mặc định thành thao tác ghi.

### 7.3. Vòng đời listener và lượt cũ

`mount` trả `dispose` để tháo đúng bốn listener và thu hồi lượt của chính view đó. Một lần gọi dispose nữa không làm thêm việc.

Lab không có tác vụ tương lai tự chạy: không timer, Promise hay I/O. Retire lượt cũ vẫn có ích vì nó kết thúc hợp đồng sở hữu một cách rõ ràng trước khi giao diện quên object đó. Đừng khái quát việc “không có callback muộn trong fixture” thành bằng chứng đã xử lý hết callback muộn của IndexedDB native.

### 7.4. Snapshot không phải toàn bộ structured cloning

Payload trong lab được tạo lại bằng validator và phép copy object nông, vì tất cả field được cho phép đều là chuỗi. `copy` như vậy đủ cho schema này, không đủ cho cây object lồng sâu.

IndexedDB dùng cơ chế serialize/clone riêng của nền tảng. Không thay nó bằng JSON stringify/parse rồi giả định mọi kiểu được bảo toàn. Ngay cả `structuredClone` cũng không phải phép kiểm thay thế toàn bộ ràng buộc lưu trữ của một API khác. [HTML: structured data](https://html.spec.whatwg.org/multipage/structured-data.html#structuredserializeforstorage).

Đổi schema lab để chứa object lồng mà giữ nguyên `copy` sẽ phá lời hứa snapshot. Đó là thay hợp đồng cần test mới, không phải mở rộng miễn phí.

## 8. Bộ kiểm thử công bố: kiểm cả thời điểm và dữ liệu

Chạy đoạn dưới sau phần lõi của HTML, trong trang lab riêng hoặc môi trường JavaScript có `RequestLab`. Nó chỉ tạo object RAM và in kết quả. Không gọi primitive mạng hay kho native.

Bộ test không chỉ kiểm trạng thái cuối. Nó cố dừng ở checkpoint request đầu để bắt kiểu sửa sai “cứ success là chốt”.

```js
(() => {
  const L = RequestLab;
  let checks = 0;
  const ok = (value, label) => {
    checks++;
    if (!value) throw new Error("FAIL: " + label);
  };
  const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);
  const throwsName = (fn, name) => {
    try { fn(); } catch (e) { return e.name === name; }
    return false;
  };
  const find = (rows, id) => rows.find(r => r.id === id);
  const seed = L.seed();

  let run = L.makeCase("add");
  ok(run.snapshot().outcome === "pending", "add còn pending");
  ok(run.snapshot().requests[0].readyState === "pending", "request pending");
  run.step();
  ok(run.snapshot().requests[0].result === '"r4"', "add trả khóa");
  ok(run.snapshot().rows.length === 3, "success chưa chốt");
  run.step();
  ok(run.snapshot().outcome === "complete", "add complete");
  ok(run.snapshot().rows.length === 4, "r4 đã chốt");

  run = L.makeCase("duplicate");
  run.drain();
  ok(run.snapshot().outcome === "abort", "trùng khóa abort");
  ok(run.snapshot().reason === "ConstraintError", "đúng lỗi trùng");
  ok(same(run.snapshot().rows, seed), "trùng giữ seed");

  run = L.makeCase("missing");
  run.drain();
  ok(run.snapshot().outcome === "complete", "vắng vẫn complete");
  ok(run.snapshot().candidate === undefined, "vắng trả undefined");
  ok(run.snapshot().requests[0].error === null, "vắng không phải error");

  run = L.makeCase("get");
  run.drain();
  ok(run.snapshot().candidate.id === "r2", "đọc đúng r2");
  ok(run.snapshot().candidate.state === "done", "đọc đúng giá trị");
  const detached = run.snapshot().candidate;
  detached.title = "Chỉ sửa snapshot";
  ok(find(run.snapshot().rows, "r2").title === "Ôn sự kiện", "get không alias");

  run = L.makeCase("put");
  run.drain();
  ok(find(run.snapshot().rows, "r1").state === "done", "put đổi state");
  ok(!Object.hasOwn(find(run.snapshot().rows, "r1"), "note"), "put không patch");

  run = L.makeCase("update");
  run.step();
  ok(run.snapshot().requests.length === 2, "get callback enqueue put");
  ok(find(run.snapshot().rows, "r1").state === "new", "đọc chưa đổi kho");
  run.drain();
  ok(find(run.snapshot().rows, "r1").state === "done", "update chốt state");
  ok(find(run.snapshot().rows, "r1").note === "Đọc sơ đồ", "update giữ note");

  run = L.makeCase("delete");
  run.drain();
  ok(run.snapshot().foundBefore === true, "đọc thấy trước khi xóa");
  ok(run.snapshot().rows.length === 2, "xóa đúng một dòng");
  ok(!find(run.snapshot().rows, "r2"), "r2 vắng");
  ok(Boolean(find(run.snapshot().rows, "r1")), "r1 còn");
  ok(run.snapshot().requests[1].result === "undefined", "delete không trả count");

  run = L.makeCase("delete-missing");
  run.drain();
  ok(run.snapshot().outcome === "complete", "delete vắng complete");
  ok(same(run.snapshot().rows, seed), "delete vắng giữ mọi dòng");

  run = L.makeCase("rollback");
  run.step();
  ok(run.snapshot().requests[0].error === null, "put từng thành công");
  ok(same(run.snapshot().rows, seed), "put tạm chưa thay seed");
  run.drain();
  ok(run.snapshot().outcome === "abort", "batch bị abort");
  ok(run.snapshot().requests[0].error === null, "không sửa lịch sử success");
  ok(run.snapshot().requests[2].error === "AbortError", "request chờ bị hủy");
  ok(same(run.snapshot().rows, seed), "rollback đủ cả lượt");

  run = L.makeCase("commit-fail");
  run.step();
  ok(run.snapshot().requests[0].error === null, "request trước chốt thành công");
  run.drain();
  ok(run.snapshot().reason === "QuotaExceededError", "lỗi chốt cố định");
  ok(run.snapshot().outcome === "abort", "chốt lỗi dẫn abort");
  ok(same(run.snapshot().rows, seed), "chốt lỗi không nhận r4");

  run = L.makeCase("sync-error");
  ok(run.snapshot().requests.length === 0, "throw trước khi có request");
  run.drain();
  ok(run.snapshot().reason === "ReadOnlyError", "lỗi mode");
  ok(same(run.snapshot().rows, seed), "readonly giữ kho");

  run = L.makeCase("handler-error");
  run.drain();
  ok(run.snapshot().requests[0].error === null, "get vẫn từng success");
  ok(run.snapshot().handlerError === "Error", "giữ lỗi callback");
  ok(run.snapshot().outcome === "abort", "callback lỗi hủy lượt");

  run = L.makeCase("add");
  run.abort();
  run.drain();
  ok(run.snapshot().requests[0].error === "AbortError", "dừng request pending");
  ok(same(run.snapshot().rows, seed), "dừng không thêm r4");

  let db = L.create(), capturedStore, request;
  const value = { id: "r4", title: "Snapshot", state: "new" };
  const tx = db.begin("readwrite", store => {
    capturedStore = store;
    request = store.add(value);
  });
  ok(throwsName(() => request.result, "InvalidStateError"), "result quá sớm");
  ok(throwsName(() => request.error, "InvalidStateError"), "error quá sớm");
  value.title = "Sửa sau enqueue";
  ok(throwsName(() => capturedStore.get("r1"), "TransactionInactiveError"),
     "không enqueue giữa checkpoint");
  L.drain(db);
  ok(find(db.rows(), "r4").title === "Snapshot", "snapshot payload");
  ok(throwsName(() => tx.abort(), "InvalidStateError"), "không abort sau complete");

  db = L.create();
  let observed = false;
  const finalTx = db.begin("readwrite", store => {
    store.put({ id: "r1", title: "Đã chốt", state: "done" });
  });
  finalTx.oncomplete = () => {
    observed = true;
    throw new Error("Observer sau complete lỗi");
  };
  L.drain(db);
  ok(observed, "observer complete đã chạy");
  ok(finalTx.outcome === "complete", "observer không rollback");
  ok(find(db.rows(), "r1").title === "Đã chốt", "dữ liệu vẫn đã chốt");

  db = L.create();
  const setupTx = db.begin("readwrite", store => {
    store.put({ id: "r1", title: "Dựng dở", state: "done" });
    store.put({ id: "r4", title: "", state: "new" });
  });
  L.drain(db);
  ok(setupTx.setupError.name === "TypeError", "giữ lỗi validation đồng bộ");
  ok(same(db.rows(), seed), "builder dở không commit phần đầu");

  ok(L.cases.length === 12, "đúng 12 ca hữu hạn");
  console.log("PASS " + checks + " assertions");
})();
```

Đừng chỉ dựa vào một dòng PASS nếu đã thay code. Đọc tên assertion, cố ý đối chiếu checkpoint và xem assertion nào sẽ bắt một cách sửa sai. Chẳng hạn, nếu chuyển phép gán `committed` lên lúc request success, các test “success chưa chốt”, rollback và chốt lỗi sẽ phải thất bại.

### 8.1. Ma trận chạy tay ngắn

| Ca | Điều nên nhìn giữa lượt | Điều nên nhìn cuối lượt |
| --- | --- | --- |
| Add r4 | Request done nhưng rows vẫn 3 | Complete, rows 4 |
| Get r4 | Done với undefined, không error | Complete, rows giữ 3 |
| Put r1 | Khóa ứng viên là r1 | Note không còn do payload thay thế |
| Update r1 | Callback get tạo thêm một request | State done, note còn |
| Delete r2 | Có kết quả đọc trước | Chỉ r2 vắng |
| Rollback | Put đầu success | Abort, seed giữ nguyên |
| Commit lỗi giả | Add đầu success | Abort, không có r4 |
| Dừng | Request chờ lần lượt nhận AbortError | Không chốt |
| Callback lỗi | Get thành công trước lỗi diễn giải | Abort và có handlerError |

Đây là quan sát hợp đồng sản phẩm mẫu. Màu sắc, tốc độ, bộ nhớ sử dụng hay trải nghiệm trình đọc màn hình không được suy ra từ các assertion logic này.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc lựa chọn sai | Nguyên nhân cần kiểm tra | Cách sửa trong hợp đồng bài |
| --- | --- | --- |
| Báo đã lưu ngay sau lời gọi add | Nhầm việc tạo request với xử lý xong | Hiện pending; đợi complete để chốt |
| Request đầu success làm đóng form | Trộn kết quả thao tác với toàn giao dịch | Giữ candidate riêng; xét outcome cuối |
| Đọc result ngay sau tạo request | Chưa có kết quả khả dụng | Chỉ đọc trong cửa sổ nhận kết quả phù hợp |
| Get vắng bị gắn nhãn lỗi hệ thống | Không phân biệt undefined với error | Tách trạng thái không tìm thấy khỏi abort |
| Thêm mới lại sửa bản cũ | Dùng put để lờ đi trùng khóa | Dùng add theo ý định tạo và xử lý va chạm |
| Đổi state làm mất note | Tưởng put là patch | Đọc, dựng record đầy đủ và put lại |
| Sửa object đọc được nhưng kho không đổi | Chỉ đổi bản sao trong bộ nhớ ứng dụng | Gửi lệnh ghi rõ, chờ complete |
| Xóa xong luôn báo “1 bản ghi” | Tưởng delete.result là số đếm | Không suy count; đọc trước nếu hợp đồng cần |
| Một lỗi readonly không vào onerror | Lời gọi ném trước khi có request | Bắt lỗi dựng và thu hồi giao dịch dựng dở |
| Builder dở vẫn để lượt hoàn tất | Bỏ qua lỗi sau khi đã queue một phần | Adapter lab abort để không nhận batch một nửa |
| Đặt lại tạo thông điệp cũ chen vào | Quên chủ sở hữu lượt hoặc listener | Retire lượt cũ, dispose đúng view |
| Copy nông được coi là clone tổng quát | Mở rộng schema mà không đổi hợp đồng | Giữ schema chuỗi hoặc thiết kế clone/test mới |

Bảng này không yêu cầu tái tạo sự cố trên kho thật. Mỗi sai lầm đều có một fixture nhỏ hoặc assertion trong bài để tự đối chiếu.

## Bài thực hành

Mỗi bài dùng fixture mới, chỉ các khóa cố định. Không đưa dữ liệu cá nhân, API IndexedDB native, tác vụ mạng hoặc lệnh xóa diện rộng vào lời giải.

### Bài 1. Viết hai câu trạng thái cho ca thêm mới

Tạo ca `add`, chạy đúng một step rồi ghi:

- request đã biết gì;
- dữ liệu đã chốt đã biết gì.

Viết hàm trả object có `requestDone`, `transactionDone` và `committedCount` ở checkpoint này. Sau đó drain và trả snapshot cuối. Không dùng độ dài log để đoán complete.

### Bài 2. Upsert không đồng nghĩa update-only

Tạo fixture mới, dùng put ghi `r4` chưa có. Chứng minh thao tác tạo bản mới sau complete. Sau đó viết một lượt khác chỉ đổi trạng thái `r1` khi get có kết quả; giữ nguyên note.

Giải thích tại sao thay toàn bộ bài bằng một put không đọc trước không đáp ứng ý định “chỉ sửa thẻ có sẵn”.

### Bài 3. Xóa không được làm mất khóa bên cạnh

Trong fixture mới, đọc r3 rồi xóa đúng r3. Trả về `foundBefore` và số dòng cuối. Kiểm r1/r2 giữ nguyên từng field.

Làm thêm ca xóa r4 đang vắng. Kết quả delete giống nhau ở điểm nào? Bằng chứng tồn tại khác nhau ở đâu?

### Bài 4. Request đầu thành công nhưng lượt không chốt

Dùng ca `rollback`. Sau step đầu, giữ lại kết quả của request put. Drain đến cuối. Hàm trả về phải chứa cả:

- `firstRequestSucceeded`;
- `transactionOutcome`;
- `rowsUnchanged`.

Ba field phải mô tả được lịch sử mà không tự mâu thuẫn. Không sửa request đầu thành error chỉ để làm các field “trông giống nhau”.

### Bài 5. Lỗi sau complete không viết lại kết cục

Tạo fixture mới, put thay r1 bằng một record đầy đủ. Trong observer complete, ném Error tổng hợp. Chứng minh:

- outcome vẫn complete;
- record mới vẫn ở rows;
- handlerError lưu lỗi observer.

Nêu một thông điệp UI phù hợp: phần lưu mô phỏng đã chốt nhưng phần hiển thị gặp lỗi. Không tự gửi lại put để che lỗi render.

<details>
<summary>Mở lời giải và giải thích cho Bài 1–5</summary>

### Lời giải Bài 1

```js
function answer1(L) {
  const run = L.makeCase("add");
  run.step();
  const s = run.snapshot();
  const checkpoint = {
    requestDone: s.requests[0].readyState === "done",
    transactionDone: s.outcome !== "pending",
    committedCount: s.rows.length
  };
  if (!checkpoint.requestDone || checkpoint.transactionDone ||
      checkpoint.committedCount !== 3) {
    throw new Error("Sai checkpoint");
  }
  run.drain();
  const final = run.snapshot();
  if (final.outcome !== "complete" || final.rows.length !== 4) {
    throw new Error("Sai kết cục add");
  }
  return { checkpoint, final };
}
answer1(RequestLab);
```

Câu thứ nhất là “request add đã trả khóa r4”. Câu thứ hai là “lượt vẫn pending, dữ liệu đã chốt còn ba dòng”. Chỉ sau drain mới đổi câu thứ hai thành xác nhận complete.

### Lời giải Bài 2

```js
function answer2(L) {
  const db = L.create();
  let firstKey;
  const first = db.begin("readwrite", store => {
    const r = store.put({ id: "r4", title: "Thẻ tổng hợp", state: "new" });
    r.onsuccess = () => { firstKey = r.result; };
  });
  L.drain(db);
  if (first.outcome !== "complete" || firstKey !== "r4" ||
      db.rows().length !== 4) throw new Error("Put chưa tạo r4");

  let found = false;
  const second = db.begin("readwrite", store => {
    const r = store.get("r1");
    r.onsuccess = () => {
      const old = r.result;
      found = old !== undefined;
      if (found) store.put({ ...old, state: "done" });
    };
  });
  L.drain(db);
  const r1 = db.rows().find(r => r.id === "r1");
  if (!found || second.outcome !== "complete" ||
      r1.state !== "done" || r1.note !== "Đọc sơ đồ") {
    throw new Error("Update không bảo toàn record");
  }
  return { firstKey, found, r1 };
}
answer2(RequestLab);
```

Put là lựa chọn tạo-hoặc-thay. Chính get cùng nhánh kiểm tồn tại mới giới hạn ý định update-only trong hợp đồng ví dụ. Nếu old vắng, không dựng một record mặc định rồi put mà không báo đó là hành vi tạo mới.

### Lời giải Bài 3

```js
function answer3(L) {
  const db = L.create();
  const before = db.rows();
  let foundBefore = false, deleteResult = "chưa có";
  const tx = db.begin("readwrite", store => {
    const r = store.get("r3");
    r.onsuccess = () => {
      foundBefore = r.result !== undefined;
      if (foundBefore) {
        const d = store.delete("r3");
        d.onsuccess = () => { deleteResult = d.result; };
      }
    };
  });
  L.drain(db);
  const after = db.rows();
  if (tx.outcome !== "complete" || !foundBefore ||
      deleteResult !== undefined || after.length !== 2 ||
      JSON.stringify(after) !== JSON.stringify(before.slice(0, 2))) {
    throw new Error("Sai phạm vi xóa");
  }
  const absent = L.makeCase("delete-missing");
  absent.drain();
  if (absent.snapshot().requests[0].result !== "undefined" ||
      absent.snapshot().rows.length !== 3) {
    throw new Error("Sai diễn giải khóa vắng");
  }
  return { foundBefore, committedCount: after.length, deleteResult };
}
answer3(RequestLab);
```

Cả hai delete đều có result undefined. Khác biệt “đã đọc thấy r3” đến từ get trong lượt đầu, không nằm trong giá trị trả về của delete. Lời giải không tự đưa ra một API đếm xóa mà nền tảng không cấp ở result ấy.

### Lời giải Bài 4

```js
function answer4(L) {
  const run = L.makeCase("rollback");
  run.step();
  const firstRequestSucceeded = run.snapshot().requests[0].error === null &&
    run.snapshot().requests[0].readyState === "done";
  run.drain();
  const s = run.snapshot();
  const result = {
    firstRequestSucceeded,
    transactionOutcome: s.outcome,
    rowsUnchanged: JSON.stringify(s.rows) === JSON.stringify(L.seed())
  };
  if (!result.firstRequestSucceeded || result.transactionOutcome !== "abort" ||
      !result.rowsUnchanged) throw new Error("Sai mô tả rollback");
  return result;
}
answer4(RequestLab);
```

Một thao tác từng thành công và một giao dịch cuối cùng bị hủy là hai phát biểu về hai ranh giới. Không cần phủ định phát biểu đầu để giữ đúng phát biểu sau.

### Lời giải Bài 5

```js
function answer5(L) {
  const db = L.create();
  const tx = db.begin("readwrite", store => {
    store.put({
      id: "r1", title: "Ôn DOM", state: "done", note: "Đọc sơ đồ"
    });
  });
  tx.oncomplete = () => { throw new Error("Observer tổng hợp bị lỗi"); };
  L.drain(db);
  const r1 = db.rows().find(r => r.id === "r1");
  if (tx.outcome !== "complete" || r1.state !== "done" ||
      !tx.handlerError || tx.handlerError.name !== "Error") {
    throw new Error("Sai ranh giới observer");
  }
  return {
    outcome: tx.outcome, state: r1.state,
    uiMessage: "Lượt RAM đã chốt; cần vẽ lại phần hiển thị."
  };
}
answer5(RequestLab);
```

Đây là hành vi observer của lab, không phải mô hình đầy đủ cho cách trình duyệt báo exception từ event handler. Điểm cần mang theo là lỗi hiển thị xảy ra sau một ranh giới đã chốt không cho phép ứng dụng giả vờ giao dịch chưa hề hoàn tất.

</details>

## Câu hỏi tự kiểm tra

1. Sau request add success nhưng trước complete, có được chốt thông báo “đã lưu cả lượt” không? Vì sao?
2. Vì sao get trả undefined và delete trả undefined phải được diễn giải theo hai ý định khác nhau?
3. Ca put r1 làm mất note, còn ca update r1 giữ note. Dòng quyết định khác biệt nằm ở đâu?
4. Nếu lời gọi put ném trước khi trả request, onerror của request có giải quyết đủ tình huống không?
5. Vì sao snapshot object trong bài không phải bằng chứng đã tái hiện structured cloning của IndexedDB?
6. Một test chạy PASS trên Node với scheduler RAM chưa kiểm chứng được những phần nào của trình duyệt?

<details>
<summary>Mở đáp án tự kiểm tra</summary>

1. Không. Success là dữ kiện về request; các request sau hoặc checkpoint chốt vẫn có thể làm lượt abort. Dùng outcome của giao dịch để chốt lời hứa chung.
2. Get cần trả lời có giá trị để dùng không; trong schema lab, undefined nghĩa vắng. Delete dùng undefined cho thành công bình thường dù trước đó có record hay không. Không lấy result đó làm số đếm.
3. Payload của put đầu không có note. Update đọc old rồi dựng `{ ...old, state: "done" }` nên giữ trường cũ. Nền tảng không tự đoán ý định patch.
4. Không. Cần xử lý lỗi đồng bộ khi dựng lệnh và thu hồi giao dịch dựng dở theo hợp đồng. Lab lưu setupError, không tạo request giả để gắn lỗi.
5. Lab chỉ nhận vài field chuỗi, copy nông đủ cho miền đó. Nó không thử kiểu lồng, nền tảng serialize-for-storage, các lỗi clone hay toàn bộ key semantics.
6. Chưa kiểm lifecycle/scheduling native, actual IDBRequest/IDBTransaction events, default action/bubbling, I/O, durability, quota, nhiều connection/tab, rendering, keyboard hay AT. Bằng chứng chỉ áp dụng cho core/shim đã chạy.

</details>

## Checklist trước khi xuất bản

- [ ] Chọn add cho ý định tạo mới và put cho tạo-hoặc-thay theo đúng yêu cầu.
- [ ] Không đọc result/error khi request còn pending.
- [ ] Giữ ứng viên request riêng với kết cục transaction.
- [ ] Ca add sau một step có request success nhưng rows vẫn ba dòng.
- [ ] Ca get vắng complete với error null, không bị gắn nhãn lỗi hệ thống.
- [ ] Ca put chứng minh thay toàn bộ record; ca update bảo toàn note.
- [ ] Delete chỉ dùng đúng khóa, không suy số đếm từ undefined.
- [ ] Ca rollback giữ mọi dòng đã chốt như seed dù request đầu success.
- [ ] Lỗi dựng dở được thu hồi, không lặng lẽ commit phần lệnh đã queue.
- [ ] Callback/render không tự retry hay ghi dữ liệu khi chỉ quan sát.
- [ ] Mỗi view có đường dispose, mỗi lượt có chủ sở hữu và ngân sách bước hữu hạn.
- [ ] Tách bằng chứng RAM/Node/shim khỏi kiểm chứng IndexedDB và trình duyệt thật.

## 9. Phạm vi kiểm chứng của bài

Khi soạn, mã lưu trong Markdown đã được chạy với **Node v24.24.0**: **57 assertions công bố**, **129 assertions core/biên bổ sung** và **140 assertions DOM/event-shim** đều PASS. Hai script HTML cùng sáu khối JavaScript compile PASS; cả năm lời giải thực thi PASS. Các bẫy truy cập primitive ghi nhận **0 lần đọc/gọi kho native và mạng**. Đây là kiểm thử Node/shim, không phải phiên trình duyệt thật.

Rà soát độc lập Phase 2 chạy lại từ chính mã đã lưu với Node v24.24.0: **57 assertions công bố**, **120 assertions logic/biên** và **98 assertions DOM/event-shim** đều PASS. Tám đơn vị JavaScript/script compile PASS; cả năm lời giải thực thi PASS. Bộ kiểm riêng đối chiếu snapshot đầu vào/kết quả, lỗi trước khi có request, abort sau success, giới hạn enqueue, observer ném lỗi, giải phóng chủ sở hữu và tháo listener. Các bẫy truy cập ghi nhận **0 lần đụng IndexedDB, Web Storage hoặc primitive mạng**. Đây vẫn chỉ là bằng chứng mô hình RAM và shim, không thay thế test engine trình duyệt.

Đối chiếu độc lập [W3C IndexedDB](https://www.w3.org/TR/IndexedDB-3/) xác nhận các phân biệt request/giao dịch và kết quả bốn thao tác; [WHATWG HTML](https://html.spec.whatwg.org/multipage/structured-data.html#structuredserializeforstorage) được dùng để giữ rõ giới hạn copy hẹp của fixture. Không dùng các kiểm tra RAM để tuyên bố đã kiểm durability, lịch sự kiện hay serialization native.

Bộ test công bố sử dụng lại lõi lưu trong HTML, không viết một bản thuật toán khác chỉ để test bản ấy. Dữ liệu ở mọi ca đều nhỏ và cố định; lỗi quota trong ca chốt là một nhánh mô phỏng được bật bằng cờ, không phải kết quả thử làm đầy kho.

Kiểm thử bổ sung của người soạn cần đối chiếu cả:

- tính tách rời của object đầu vào, result và snapshot;
- quyền enqueue chỉ trong các cửa sổ fixture cho phép;
- callback thêm request phụ thuộc kết quả;
- request chờ nhận AbortError khi abort;
- observer sau complete không đổi dữ liệu đã chốt;
- các lần dispose và đặt lại không giữ listener của view đã bỏ.

**Chưa kiểm thử native:** engine IndexedDB, request/transaction DOM events thật, isolation/scheduling giữa kết nối, round-trip qua đĩa, khôi phục sau restart, quota, eviction, CSS rendering, bàn phím và công nghệ hỗ trợ. Không được ghi “đã chạy trên trình duyệt” chỉ vì JavaScript chạy trong Node hoặc DOM shim.

Các liên kết tiêu chuẩn ở cuối là nguồn để đối chiếu khái niệm. Chúng không biến các phase tùy chỉnh `building/callback/waiting/aborting/finished` thành một API tiêu chuẩn hay cam kết tương thích engine.

## Tổng kết

Bốn động từ add/get/put/delete chỉ là điểm bắt đầu. Một luồng thao tác đáng tin còn phải nói rõ ai sở hữu giao dịch, kết quả nào đang tạm thời, lỗi phát sinh ở đâu và khi nào giao diện được phép công bố đã chốt.

Trong lab, request có thể thành công mà cả lượt không thay đổi dữ liệu đã chốt. Đọc rồi put giữ đủ record khác với ghi một payload thay thế. Delete thành công không tự cung cấp số hàng. Những phân biệt ấy có thể luyện bằng vài record tổng hợp mà không cần chạm vào bất kỳ kho thật nào.

## Tài liệu tham khảo

Nguồn được đối chiếu ngày **17-12-2026**. IndexedDB 3.0 là bản thảo ở thời điểm đối chiếu; bài không suy diễn mọi chi tiết mới của bản thảo đã được mọi trình duyệt triển khai.

1. [W3C Indexed Database API 3.0: object store interface](https://www.w3.org/TR/IndexedDB-3/#idbobjectstore): hợp đồng bốn thao tác và ranh giới request.
2. [W3C IndexedDB Editor’s Draft: transaction lifecycle](https://w3c.github.io/IndexedDB/#transaction-lifecycle): active/inactive, hoàn tất và abort; không đồng nhất với lịch bấm bằng tay.
3. [W3C IndexedDB: IDBRequest](https://www.w3.org/TR/IndexedDB-3/#request-api): trạng thái, result và error.
4. [WHATWG HTML: structured data](https://html.spec.whatwg.org/multipage/structured-data.html#structuredserializeforstorage): hạ tầng serialization; đối chiếu vì sao copy nông trong schema hẹp không là clone tổng quát.
5. [MDN Web API reference: add](https://developer.mozilla.org/en-US/docs/Web/API/IDBObjectStore/add) và [put](https://developer.mozilla.org/en-US/docs/Web/API/IDBObjectStore/put): tra cứu nhanh ý định thêm mới so với thay thế.
6. [MDN Web API reference: get](https://developer.mozilla.org/en-US/docs/Web/API/IDBObjectStore/get): diễn giải kết quả không tìm thấy.
7. [MDN Web API reference: delete](https://developer.mozilla.org/en-US/docs/Web/API/IDBObjectStore/delete): result của thao tác xóa, không phải số đếm.
