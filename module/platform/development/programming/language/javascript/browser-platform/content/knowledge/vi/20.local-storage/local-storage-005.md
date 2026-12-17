# Theo dõi thay đổi Web Storage qua storage event

> **Trọng tâm bài học:** Xem thông báo thay đổi như một lý do để đồng bộ lại giao diện, không như lệnh phải ghi tiếp vào kho. **Nguyên tắc cốt lõi:** Writer cập nhật chính mình; bên nhận lọc đúng vùng, đọc lại trạng thái hợp lệ và không tạo vòng phản hồi.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Tách đường cập nhật tại writer khỏi đường tiếp nhận ở document khác.
- Lọc thông báo bằng vùng dữ liệu và khóa, bao gồm trường hợp khóa bằng `null`.
- Kiểm tra JSON theo schema trước khi đổi trạng thái giao diện.
- Giải thích vì sao đọc lại kho phù hợp với một view biểu diễn trạng thái hiện tại.
- Thiết kế xử lý lặp an toàn, không ghi dữ liệu để đáp lại mỗi lần nhận tin.
- Chứng minh cleanup, lỗi đọc/ghi và giới hạn mô phỏng bằng assertion hữu hạn.

## 1. Bài toán: hai màn hình cùng chỉnh một tùy chọn

Một ứng dụng học tập có tùy chọn mật độ trình bày: `comfortable` hoặc `compact`. Người học có thể mở hai màn hình. Nếu màn hình A đổi tùy chọn mà B không phản ánh, giao diện trông như đang lưu hai đáp án khác nhau. Ngược lại, nếu A chờ một thông báo gửi trở lại chính mình rồi mới đổi giao diện, nút vừa bấm có thể trông như không hoạt động.

Ta cần tách ba công việc:

1. Lưu một chuỗi nhỏ theo hợp đồng của ứng dụng.
2. Đồng bộ giao diện tại nơi thực hiện thao tác.
3. Tiếp nhận tín hiệu ở những nơi khác có cùng vùng dữ liệu.

Bài này xây dựng một phòng thí nghiệm **thuần RAM**. Bốn ô trên một trang đại diện cho bốn document giả định, không phải bốn tab hoặc iframe thật. Nút **Giao một thông báo** cho phép dừng giữa lúc dữ liệu đã đổi và lúc bên nhận xử lý. Nhờ vậy, ta kiểm tra được tình huống mà một thông báo cũ tới sau một lần ghi mới, không cần chạy đua với tốc độ trình duyệt.

Không có thao tác với `window.localStorage`, `window.sessionStorage`, dữ liệu người dùng, cookie hay mạng. Các đối tượng có tên `area` dưới đây đều do bài học tạo. Nút dọn vùng chỉ dọn một `Map` mô phỏng; không phải lời khuyên gọi `clear()` trên kho thật của ứng dụng.

### 1.1. Kiến thức đầu vào

Bạn cần đọc được object, closure, `Map`, `Set`, `try/catch`, `JSON.parse()` và `JSON.stringify()`. Ở phần UI có `addEventListener()`, `createElement()` và `textContent`. Không cần thư viện, máy chủ, tài khoản hay package.

Thuật ngữ **writer** chỉ document thực hiện thay đổi. **Vùng dữ liệu** là phần dữ liệu được các đầu nối của mô hình chia sẻ. **Thông báo** trong demo là một object thường nằm trong hàng đợi do bài học quản lý, không phải một `StorageEvent` native.

## 2. Cầu nối với nền tảng thật

Tóm tắt nền tảng: thông báo `storage` hướng tới `Window` khác đủ điều kiện chia sẻ vùng lưu trữ; writer không tự nhận lại. `localStorage` và `sessionStorage` có phạm vi khác nhau; với session còn có giới hạn theo top-level context. Việc gửi thông báo được xếp thành task, không phải callback đồng bộ trong `setItem()`. Ghi lại cùng chuỗi, xóa khóa không có hoặc dọn vùng vốn rỗng không tạo thay đổi tương ứng. Thông báo mang `key`, `oldValue`, `newValue`, `url`, `storageArea`; dọn vùng có khóa `null`. Các chi tiết và điều kiện chính xác được định nghĩa trong [HTML Standard, Web storage](https://html.spec.whatwg.org/multipage/webstorage.html#the-storage-interface).

Trong phần còn lại, mọi con số, nhãn A/B/F/X, hàng đợi, giới hạn và chính sách xử lý đều thuộc **thiết kế ứng dụng mẫu**, không phải yêu cầu của tiêu chuẩn. Ta không dùng mô hình này để suy ra hỗ trợ iframe, third-party storage, phân vùng hoặc thời gian giao tin của một trình duyệt cụ thể.

### 2.1. Đừng biến tín hiệu thành giao thức giao dịch

Ta chọn mục tiêu rất hẹp: bốn view cuối cùng hiển thị tùy chọn hợp lệ đang có trong vùng RAM của chúng. Không đếm thao tác người dùng, không ghi nhật ký kiểm toán, không phát lại từng thay đổi và không chuyển tiền hay cộng số lượng.

Giả sử trong một lần mô phỏng:

- A ghi `compact`.
- Trước khi giao thông báo thứ nhất, A ghi `comfortable`.
- B nhận thông báo của lần ghi đầu.

Có hai cách hiểu khác nhau:

| Câu hỏi của ứng dụng | Chiến lược phù hợp trong bài |
| --- | --- |
| Hiện tại nên vẽ mật độ nào? | Đọc lại giá trị hiện tại rồi xác thực |
| Người dùng đã thực hiện những hành động nào? | Không suy ra từ demo này; cần thiết kế lịch sử riêng |
| Có bao nhiêu lần ghi thành công? | Chỉ bộ đếm mô phỏng biết; không đếm số callback để trả lời |
| Một thao tác ghép nhiều bước có nguyên tử không? | Bài không cung cấp giao dịch, khóa hay compare-and-swap |

Không có trường `timestamp` hoặc `revision` tự tăng trong ví dụ. Một số tăng bằng chuỗi đọc-sửa-ghi ở nhiều document không tự trở thành thứ tự toàn cục. Không thêm UUID, fingerprint hay mã nhận diện người dùng để giải quyết một bài toán chỉ cần đồng bộ hai giá trị lựa chọn.

### 2.2. Vì sao có `storageArea` mà còn phải kiểm tra khóa?

Trong mô hình, `storageArea` là object của **phía nhận**. Đúng object chưa có nghĩa mọi khóa trong vùng đều thuộc component này. Ngược lại, đúng tên khóa nhưng sai vùng cũng không được áp dụng.

Quy tắc lọc của controller là:

1. Bỏ qua nếu controller đã tháo.
2. Lấy đầu nối hiện tại trong `try/catch`.
3. Chỉ nhận object `storageArea` bằng đúng đầu nối đó.
4. Chỉ quan tâm khóa `lesson:display:v1` hoặc `null`.
5. Đọc lại khóa của component, giải mã và áp dụng nếu hợp lệ.

Tên khóa có namespace giúp tránh nhầm ý nghĩa, không phải cơ chế phân quyền. Giá trị nhận được cũng không đáng tin chỉ vì nó đến từ một thông báo có hình dạng quen thuộc.

## 3. Hợp đồng nhỏ để kiểm thử được

### 3.1. Dữ liệu

Ứng dụng mẫu chỉ chấp nhận object đúng hai field:

```json
{"v":1,"density":"compact"}
```

`v` là phiên bản schema của **ứng dụng**, không phải phiên bản Web Storage. `density` có đúng hai giá trị. Thiếu khóa nghĩa là dùng mặc định `comfortable`; chuỗi rỗng không được tự coi là thiếu khóa. JSON sai hoặc schema sai không xóa trạng thái hợp lệ đã có, không tự sửa dữ liệu lưu và không phát sinh một lần ghi bù.

Giới hạn 160 code unit ở hàm giải mã là giới hạn riêng cho fixture rất nhỏ này. Nó không phải quota trình duyệt và không đo byte UTF-8. Giới hạn của vùng mô phỏng là bốn khóa, mỗi chuỗi tối đa 160 code unit và tối đa 64 thông báo đang chờ. Các lỗi giới hạn là `Error` thường có thông điệp của bài, không giả làm `QuotaExceededError` native.

### 3.2. Bốn document giả định

| ID | Nhãn | Origin giả định | Top-level giả định |
| --- | --- | --- | --- |
| A | Màn hình A | `https://lesson.example` | `top-1` |
| B | Màn hình B | `https://lesson.example` | `top-2` |
| F | Khung F trong A | `https://lesson.example` | `top-1` |
| X | Màn hình X khác origin | `https://other.example` | `top-3` |

Ở chế độ `local`, A/B/F chia sẻ một vùng RAM; X có vùng riêng. Ở chế độ `session`, A/F chia sẻ; B và X có vùng riêng. Đây là topology được **khai báo sẵn cho bài tập**, giả định các chính sách lưu trữ cho phép truy cập. Không có thao tác mở tab, không có iframe, không mô phỏng opener-copy, BFCache, document inactive hay phân vùng third-party.

### 3.3. Những bất biến ta thực sự muốn bảo vệ

- Một lần ghi thành công tại A có thể đổi view A ngay, dù chưa giao thông báo nào.
- Bên nhận không gọi `setItem()` hay `removeItem()` chỉ vì nhận tín hiệu.
- Controller không dùng `event.newValue` để ghi đè view hiện tại.
- Lặp lại cùng việc đồng bộ không tăng số lần **đổi giá trị có ý nghĩa**.
- Dữ liệu không hợp lệ không lọt vào state và không tự bị xóa.
- Khi một view bị tháo, thông báo đang chờ không cập nhật nó nữa.
- Lỗi sau khi ghi phải được mô tả khác với lỗi khiến chưa ghi được.

Số lần callback và số lần đổi view có thể khác nhau. Trong code, `checks` là số lần đọc lại đã được yêu cầu, `applied` là số lần giá trị miền thực sự đổi. Callback `onView` vẫn nhận thông tin chẩn đoán mới khi giá trị không đổi; UI có thể cần đổi nhãn lỗi hoặc bộ đếm, nhưng không cần dựng lại phần nội dung tốn kém.

```mermaid
flowchart TD
    A[Thao tác tại writer] --> B[Kiểm tra lựa chọn]
    B --> C[Ghi vùng RAM]
    C -->|Thành công| D[Writer tự đọc lại]
    C -->|Thất bại| E[Giữ state và báo lỗi ghi]
    C --> F[Xếp thông báo cho bên khác]
    F --> G[Bấm giao một thông báo]
    G --> H{Đúng vùng và khóa?}
    H -->|Không| I[Bỏ qua]
    H -->|Có| J[Đọc lại khóa hiện tại]
    D --> K{Dữ liệu hợp lệ?}
    J --> K
    K -->|Không| L[Giữ state hợp lệ cũ và báo lỗi]
    K -->|Có| M{Giá trị có đổi?}
    M -->|Có| N[Áp dụng giá trị và tăng applied]
    M -->|Không| O[Không đổi giá trị miền]
    N --> P[Cập nhật thông tin view]
    O --> P
```

## 4. Ví dụ hoàn chỉnh: giao thông báo bằng tay

Lưu toàn bộ HTML dưới đây thành một trang học tập riêng nếu muốn xem giao diện. Trang không tải tài nguyên ngoài. Chỉ có tên origin tổng hợp được đưa vào chuỗi mô tả; không có điều hướng hoặc yêu cầu HTTP.

Cách đọc kết quả:

1. Chọn chế độ `local`, bấm **Dựng lại mô hình RAM**.
2. Tại A, bấm **Ghi compact**. A đổi ngay; B/F còn mặc định; có hai thông báo đang chờ.
3. Bấm **Giao một thông báo**. B đổi; F chưa đổi vì chưa tới lượt.
4. Bấm **Giao hết**. A/B/F hội tụ; X không đổi.
5. Bấm lại **Ghi compact** tại A. Không có thay đổi vùng mới, không có thông báo mới.
6. Bấm **Ghi JSON sai mẫu tại A**, rồi giao hết. View hợp lệ cũ được giữ, nhãn lỗi xuất hiện; dữ liệu RAM sai không bị controller tự sửa.
7. Bấm **Xóa đúng khóa tại A**, rồi giao hết. Các view cùng vùng trở về mặc định.
8. Thử lại ở `session`: chỉ F được thông báo khi A đổi.

Nút **Dọn vùng RAM của A** chỉ phục vụ ca `key === null`. Trong sản phẩm, nút “đặt lại tùy chọn của tôi” nên chỉ xóa khóa mình sở hữu như `resetOwn()` trong controller, không dọn toàn vùng dùng chung.

```html
<!doctype html>
<html lang="vi">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Phòng thí nghiệm storage event trong RAM</title>
<style>
  body { font: 1rem/1.55 system-ui, sans-serif; margin: 1.5rem; max-width: 76rem; }
  button, select { font: inherit; margin: .25rem; padding: .45rem .65rem; }
  button:focus-visible, select:focus-visible { outline: 3px solid #7040bd; outline-offset: 2px; }
  #cards { display: grid; grid-template-columns: repeat(auto-fit, minmax(16rem, 1fr)); gap: 1rem; }
  article { border: 1px solid #777; padding: 1rem; border-radius: .5rem; }
  .preview { border-left: .35rem solid #246; padding: .75rem; }
  .preview[data-density="compact"] { padding: .2rem .75rem; }
  .notice { background: #f2f4f6; padding: .75rem; }
  pre { white-space: pre-wrap; overflow-wrap: anywhere; background: #f2f4f6; padding: .75rem; }
</style>
</head>
<body>
<h1>Theo dõi thay đổi, chỉ mô phỏng trong RAM</h1>
<p class="notice">Bốn ô là bốn document giả định. Không đọc hoặc ghi Web Storage thật, không mạng.</p>
<label>Topology giả định
  <select id="kind"><option value="local">local: A, B, F chung vùng</option>
    <option value="session">session: chỉ A, F chung vùng</option></select>
</label>
<button id="restart" type="button">Dựng lại mô hình RAM</button>
<button id="step" type="button">Giao một thông báo</button>
<button id="drain" type="button">Giao hết</button>
<button id="bad" type="button">Ghi JSON sai mẫu tại A</button>
<button id="clear-demo" type="button">Dọn vùng RAM của A</button>
<p id="summary" role="status" aria-live="polite"></p>
<div id="cards"></div>
<h2>Thông báo đang chờ, tối đa 8 mục hiển thị</h2>
<pre id="queue"></pre>
<script>
(() => {
  "use strict";
  const KEY = "lesson:display:v1";
  const DEFAULT = "comfortable";
  const LIMIT = 160;
  const SPECS = Object.freeze([
    { id: "A", origin: "https://lesson.example", top: "top-1" },
    { id: "B", origin: "https://lesson.example", top: "top-2" },
    { id: "F", origin: "https://lesson.example", top: "top-1" },
    { id: "X", origin: "https://other.example", top: "top-3" }
  ].map(Object.freeze));

  function isDensity(value) {
    return value === "comfortable" || value === "compact";
  }
  function encode(density) {
    if (!isDensity(density)) throw new TypeError("density không hợp lệ");
    return JSON.stringify({ v: 1, density });
  }
  function decode(raw) {
    if (raw === null) return { ok: true, value: DEFAULT, missing: true };
    if (typeof raw !== "string" || raw.length > LIMIT) {
      return { ok: false, issue: "size-or-type" };
    }
    let data;
    try { data = JSON.parse(raw); }
    catch { return { ok: false, issue: "json" }; }
    if (data === null || typeof data !== "object" || Array.isArray(data)) {
      return { ok: false, issue: "schema" };
    }
    const keys = Object.keys(data).sort();
    if (keys.join(",") !== "density,v" || data.v !== 1 || !isDensity(data.density)) {
      return { ok: false, issue: "schema" };
    }
    return { ok: true, value: data.density, missing: false };
  }

  // Bus nội bộ: không phải Window hoặc EventTarget native.
  function createBus() {
    const listeners = new Set();
    return Object.freeze({
      addEventListener(type, fn) { if (type === "storage") listeners.add(fn); },
      removeEventListener(type, fn) { if (type === "storage") listeners.delete(fn); },
      emit(event) { for (const fn of [...listeners]) fn(event); },
      count() { return listeners.size; }
    });
  }

  function createWorld(kind = "local") {
    if (kind !== "local" && kind !== "session") throw new TypeError("kind");
    const maps = new Map();
    const endpoints = new Map();
    const queue = [];
    let mutations = 0;
    function areaId(spec) {
      return kind + "|" + spec.origin + (kind === "session" ? "|" + spec.top : "");
    }
    for (const spec of SPECS) {
      const id = areaId(spec);
      if (!maps.has(id)) maps.set(id, new Map());
      endpoints.set(spec.id, { spec, id, map: maps.get(id), events: createBus(), area: null });
    }
    function endpoint(id) {
      const value = endpoints.get(id);
      if (!value) throw new TypeError("id document giả định");
      return value;
    }
    function peers(writer) {
      return [...endpoints.values()].filter(e => e !== writer && e.id === writer.id);
    }
    function broadcast(writer, key, oldValue, newValue, targets) {
      for (const target of targets) {
        const event = Object.freeze({
          key, oldValue, newValue,
          url: writer.spec.origin + "/demo-" + writer.spec.id.toLowerCase(),
          storageArea: target.area
        });
        queue.push({ target, event });
      }
    }
    function mutate(writer, key, next) {
      if (typeof key !== "string" || key.length > 40) throw new TypeError("khóa fixture");
      if (next !== null && (typeof next !== "string" || next.length > LIMIT)) {
        throw new RangeError("chuỗi fixture quá giới hạn");
      }
      const old = writer.map.has(key) ? writer.map.get(key) : null;
      if (old === next) return false;
      const targets = peers(writer);
      if (queue.length + targets.length > 64) throw new Error("hàng đợi fixture đầy");
      if (next !== null && !writer.map.has(key) && writer.map.size >= 4) {
        throw new Error("vùng fixture đủ bốn khóa");
      }
      if (next === null) writer.map.delete(key); else writer.map.set(key, next);
      mutations += 1;
      broadcast(writer, key, old, next, targets);
      return true;
    }
    for (const item of endpoints.values()) {
      item.area = Object.freeze({
        getItem(key) { return item.map.has(key) ? item.map.get(key) : null; },
        setItem(key, value) { return mutate(item, key, value); },
        removeItem(key) { return mutate(item, key, null); }
      });
    }
    function deliverOne() {
      const entry = queue.shift();
      if (!entry) return null;
      entry.target.events.emit(entry.event);
      return Object.freeze({ to: entry.target.spec.id, event: entry.event });
    }
    return Object.freeze({
      kind, endpoint,
      pending() { return queue.length; },
      stats() { return Object.freeze({ mutations, pending: queue.length }); },
      describeQueue() {
        return queue.slice(0, 8).map(({ target, event }) => ({
          to: target.spec.id, key: event.key, oldValue: event.oldValue, newValue: event.newValue
        }));
      },
      deliverOne,
      drain() {
        let delivered = 0;
        while (queue.length && delivered < 64) { deliverOne(); delivered += 1; }
        if (queue.length) throw new Error("fixture vượt giới hạn giao");
        return delivered;
      },
      clearDemoArea(id) {
        const writer = endpoint(id);
        if (!writer.map.size) return false;
        const targets = peers(writer);
        if (queue.length + targets.length > 64) throw new Error("hàng đợi fixture đầy");
        writer.map.clear();
        mutations += 1;
        broadcast(writer, null, null, null, targets);
        return true;
      }
    });
  }

  function createPreferences({ getArea, events, onView = () => {} }) {
    let disposed = false;
    let value = DEFAULT;
    let issue = null;
    let checks = 0;
    let applied = 0;
    let source = "init";
    function snapshot() {
      return Object.freeze({ value, issue, checks, applied, source, disposed });
    }
    function notify(changed = false) { onView(snapshot(), changed); }
    function refresh(reason) {
      if (disposed) return { ok: false, issue: "disposed" };
      checks += 1;
      source = reason;
      let raw;
      try { raw = getArea().getItem(KEY); }
      catch {
        issue = "read-error";
        notify();
        return { ok: false, issue };
      }
      const result = decode(raw);
      if (!result.ok) {
        issue = result.issue;
        notify();
        return result;
      }
      const changed = value !== result.value;
      value = result.value;
      issue = null;
      if (changed) applied += 1;
      notify(changed);
      return { ok: true, changed, missing: result.missing };
    }
    function onStorage(event) {
      if (disposed) return;
      let area;
      try { area = getArea(); }
      catch {
        issue = "read-error";
        source = "remote";
        notify();
        return;
      }
      if (event.storageArea !== area) return;
      if (event.key !== KEY && event.key !== null) return;
      // Đọc trạng thái hiện tại; không áp dụng snapshot newValue của thông báo.
      refresh("remote");
    }
    function perform(write) {
      if (disposed) return { ok: false, saved: false, issue: "disposed" };
      try { write(getArea()); }
      catch {
        issue = "write-error";
        source = "self";
        notify();
        return { ok: false, saved: false, issue };
      }
      const sync = refresh("self");
      return { ok: sync.ok, saved: true, reconciled: sync.ok, issue: sync.issue || null };
    }
    events.addEventListener("storage", onStorage);
    refresh("init");
    return Object.freeze({
      snapshot, refresh,
      save(density) {
        if (!isDensity(density)) return { ok: false, saved: false, issue: "choice" };
        return perform(area => area.setItem(KEY, encode(density)));
      },
      resetOwn() { return perform(area => area.removeItem(KEY)); },
      dispose() {
        if (disposed) return;
        disposed = true;
        events.removeEventListener("storage", onStorage);
      }
    });
  }
  globalThis.StorageEventLesson = Object.freeze({
    KEY, DEFAULT, LIMIT, SPECS, encode, decode, createWorld, createPreferences
  });
})();
</script>
<script>
(() => {
  "use strict";
  const api = globalThis.StorageEventLesson;
  const get = id => document.getElementById(id);
  const cards = get("cards");
  let world;
  let models = new Map();
  let message = "";
  function showSummary() {
    const stats = world.stats();
    get("summary").textContent = message + " | Biến đổi vùng RAM: " + stats.mutations
      + "; thông báo chờ: " + stats.pending;
    get("queue").textContent = JSON.stringify(world.describeQueue(), null, 2);
  }
  function button(label, action, parent) {
    const node = document.createElement("button");
    node.type = "button";
    node.textContent = label;
    node.addEventListener("click", () => {
      try { action(); }
      catch (error) { message = "Lỗi fixture: " + error.message; }
      showSummary();
    });
    parent.append(node);
    return node;
  }
  function mount() {
    for (const model of models.values()) model.dispose();
    models = new Map();
    cards.replaceChildren();
    world = api.createWorld(get("kind").value);
    for (const spec of api.SPECS) {
      const article = document.createElement("article");
      const heading = document.createElement("h2");
      heading.textContent = "Document giả định " + spec.id;
      const preview = document.createElement("p");
      preview.className = "preview";
      preview.textContent = "Dòng nội dung mẫu, không phải dữ liệu người dùng.";
      const info = document.createElement("p");
      article.append(heading, preview, info);
      const end = world.endpoint(spec.id);
      const model = api.createPreferences({
        getArea: () => end.area, events: end.events,
        onView(state, changed) {
          if (changed || !preview.dataset.density) preview.dataset.density = state.value;
          info.textContent = "density=" + state.value + "; lỗi=" + (state.issue || "không")
            + "; checks=" + state.checks + "; applied=" + state.applied
            + "; đường=" + state.source;
        }
      });
      models.set(spec.id, model);
      for (const density of ["compact", "comfortable"]) {
        button("Ghi " + density, () => {
          const result = model.save(density);
          message = spec.id + ": " + JSON.stringify(result);
        }, article);
      }
      button("Xóa đúng khóa", () => {
        message = spec.id + ": " + JSON.stringify(model.resetOwn());
      }, article);
      const stop = button("Tháo view", () => {
        model.dispose();
        info.textContent += "; đã tháo, không nhận thông báo tiếp";
        for (const node of article.querySelectorAll("button")) node.disabled = true;
      }, article);
      stop.setAttribute("aria-label", "Tháo view " + spec.id);
      cards.append(article);
    }
    message = "Đã tạo mô hình " + world.kind + "; mọi dữ liệu chỉ ở RAM";
    showSummary();
  }
  get("restart").addEventListener("click", mount);
  get("step").addEventListener("click", () => {
    const entry = world.deliverOne();
    message = entry ? "Đã giao tới " + entry.to : "Không có thông báo chờ";
    showSummary();
  });
  get("drain").addEventListener("click", () => {
    message = "Đã giao " + world.drain() + " thông báo";
    showSummary();
  });
  function fixture(action, label) {
    try {
      action();
      const result = models.get("A").refresh("fixture-self");
      message = label + "; đồng bộ A: " + JSON.stringify(result);
    } catch (error) { message = "Lỗi fixture: " + error.message; }
    showSummary();
  }
  get("bad").addEventListener("click", () => fixture(
    () => world.endpoint("A").area.setItem(api.KEY, "{mau"), "Đã ghi chuỗi sai tổng hợp"
  ));
  get("clear-demo").addEventListener("click", () => fixture(
    () => world.clearDemoArea("A"), "Đã dọn duy nhất Map RAM của A"
  ));
  mount();
})();
</script>
</body>
</html>
```

### 4.1. Vì sao core dùng bus riêng thay vì dựng StorageEvent?

Mục tiêu là kiểm tra controller, không thuyết phục trình duyệt rằng đã xảy ra thay đổi native. Việc dựng và dispatch một event bằng script không tự ghi vào kho. Cơ chế dựng/phát event thuộc [DOM Standard, events](https://dom.spec.whatwg.org/#concept-event-dispatch); code của bài thậm chí không dùng constructor `StorageEvent`.

Bus chỉ giữ một `Set` listener cho từng document giả định. `deliverOne()` lấy một entry rồi gọi listener ngay trong bước thủ công đó. Việc này **không mô phỏng lịch task thực**. Mọi thứ trước và sau một lần bấm đều do JavaScript của demo chạy tuần tự. Khi cần chứng minh điều kiện native, phải kiểm thử trong môi trường trình duyệt được kiểm soát và báo riêng bằng chứng đó.

### 4.2. Vì sao mỗi endpoint có area object riêng?

A và B có thể cùng tham chiếu tới một `Map` dữ liệu nhưng vẫn có hai wrapper khác nhau. Khi xếp thông báo tới B, code gắn `storageArea: target.area`. Controller B so sánh với wrapper B lấy từ provider của chính nó. Nó không so với `area` của A.

Đây là một cách khiến test phát hiện lỗi nhầm hai khái niệm:

- Đồng nhất **dữ liệu phía sau**.
- Đồng nhất **object đầu nối ở từng bên**.

Nếu thay bằng một object duy nhất cho tất cả document, một test sai vẫn có thể qua vì so nhầm object writer và receiver mà không nhìn thấy khác biệt. Mock có ích nhất khi nó giữ được sự khác biệt cần kiểm tra, không phải khi nó có thật nhiều method.

### 4.3. Writer cập nhật theo đường nào?

`save()` gọi `perform()`. Chỉ khi thao tác ghi không ném lỗi, controller mới gọi `refresh("self")`. Không tự dựng một event có type `storage`, không gọi handler ở phía nhận, không chờ queue.

Sự phân tách này cho phép dùng cùng đường áp dụng dữ liệu hợp lệ ở cả ba tình huống:

- Nạp state ban đầu: `refresh("init")`.
- Hoàn tất thao tác tại chỗ: `refresh("self")`.
- Nhận tín hiệu liên quan: `refresh("remote")`.

Một controller có thể chia sẻ hàm đọc và áp dụng mà không cần giả rằng mọi nguồn cập nhật đều là một event native. Nhãn `source` là chẩn đoán của bài, không phải dữ liệu lưu.

### 4.4. Ghi thành công nhưng đọc lại thất bại

`perform()` không gộp mọi lỗi thành “chưa lưu”. Khi `setItem()` của adapter đã trả về nhưng `getItem()` sau đó thất bại, kết quả là:

```json
{"ok":false,"saved":true,"reconciled":false,"issue":"read-error"}
```

Trường hợp này không được mô tả bằng nhãn “ghi thất bại” rồi tự retry ghi liên tục. UI nên nói rõ đã hoàn tất lời gọi ghi nhưng chưa xác nhận được view từ lần đọc lại. Trong fixture mặc định các method đọc không ném lỗi; bài kiểm thử ở dưới tiêm một adapter nhỏ để tái hiện nhánh đó.

Không suy ra từ `saved: true` rằng dữ liệu đã được sao lưu ra máy chủ, đã xuống đĩa vật lý hoặc sẽ còn mãi. Đây chỉ là kết quả lời gọi adapter trong hợp đồng bài học.

### 4.5. Ba quyết định thiết kế của sản phẩm mẫu

1. **Một khóa, một giá trị miền.** Đây là lựa chọn cố ý. Nếu lưu cả object lớn rồi merge mọi field khi nhận thông báo, người học phải giải một bài toán xung đột rộng hơn nhiều. Hai giá trị lựa chọn đủ để chứng minh dữ liệu cũ, no-op và hội tụ view.

2. **Đọc lại thay vì phát lại snapshot.** Nó phù hợp với view chỉ hỏi trạng thái hiện tại. Cái giá là không quan sát đầy đủ các giá trị trung gian. Vì thế không dùng mô hình này cho log sự kiện hoặc đếm thao tác.

3. **Tách mutation khỏi notification.** Core có thể được test mà không cần DOM; UI chỉ gọi method và hiển thị state. Nút giao tin là một công cụ giảng dạy có nhãn rõ, không phải adapter giấu chi tiết quan trọng.

Đầu ra cần kiểm chứng là A đổi ngay, B/F hội tụ sau khi giao đúng thông báo và X không đổi. Ca JSON sai giữ lựa chọn hợp lệ cũ cùng lỗi có tên; ca ghi xong nhưng đọc lại thất bại giữ riêng hai dữ kiện `saved` và `reconciled`, thay vì hứa rằng mọi thao tác đều thành công.

## 5. Các nhánh khó cần đọc chậm

### 5.1. Chấp nhận khóa `null` nhưng không dọn toàn vùng

Một tín hiệu dọn vùng có thể liên quan tới khóa của component dù không mang tên khóa đó. Controller phản ứng bằng việc **đọc lại khóa mình sở hữu**. Nó không đáp lại bằng cách dọn vùng lần nữa.

Sự khác biệt quan trọng nằm ở quyền sở hữu:

- `resetOwn()` là hành động của người dùng trên một khóa do component quản lý.
- `clearDemoArea()` là nút dành riêng cho phòng thí nghiệm, chỉ tác động RAM.
- `onStorage()` không phải nơi quyết định xóa các khóa khác.

Trong một origin có nhiều phần ứng dụng, một component tùy chọn hiển thị không được tự coi toàn bộ vùng lưu trữ là của mình. Dữ liệu đăng nhập, bản nháp, lịch sử hay dữ liệu cá nhân không thuộc demo và không được đưa vào fixture để thử cho “thực tế hơn”.

### 5.2. `null`, chuỗi rỗng và JSON null không giống nhau

Hàm `decode()` có ba đầu vào khác nhau:

| Đầu vào | Kết quả ứng dụng mẫu |
| --- | --- |
| Giá trị JavaScript `null` | Khóa không có, dùng `comfortable` |
| Chuỗi rỗng `""` | JSON không hợp lệ, giữ state cũ |
| Chuỗi `"null"` | JSON hợp lệ nhưng schema sai, giữ state cũ |

`JSON.parse()` giải quyết cú pháp, không chứng nhận kiểu miền của ứng dụng; xem [ECMAScript, JSON.parse](https://tc39.es/ecma262/multipage/structured-data.html#sec-json.parse). Sau bước parse, ta còn kiểm tra object, hai field, phiên bản và tập giá trị. Không dùng ép kiểu như `Boolean(data.density)` để biến một dữ liệu chưa biết thành lựa chọn hợp lệ.

### 5.3. Đọc lại có làm mất snapshot sự kiện không?

Có, theo nghĩa ta cố ý **không dùng snapshot đó làm state UI**. `oldValue/newValue` vẫn hữu ích để giải thích chuỗi thao tác trong hàng đợi. Nhưng view của bài biểu diễn trạng thái hiện tại.

Trong ca A ghi nhanh hai lần, B xử lý thông báo thứ nhất sẽ thấy dữ liệu của lần thứ hai. Vì vậy B có thể không bao giờ render giá trị trung gian `compact`. Đó là kết quả mong muốn của sản phẩm mẫu, không phải bug cần sửa bằng cách ép render mọi snapshot.

Nếu một hệ thống cần giữ mọi sự kiện nghiệp vụ, cần một thiết kế khác có định danh nghiệp vụ, xác nhận, lưu trữ lịch sử và xử lý xung đột thích hợp. Chỉ thêm listener không cung cấp các bảo đảm đó. Bài không xây dựng kênh theo dõi hành vi giữa các trang.

### 5.4. Idempotent không có nghĩa “không callback”

Giả sử B đang có `compact`. Hai tín hiệu liên quan làm B đọc lại cùng chuỗi hợp lệ. `checks` có thể tăng hai lần, `onView` có thể chạy hai lần để cập nhật chẩn đoán, nhưng `applied` không tăng và phần preview không bị đổi lại.

Ta không dùng biến `lastEventKey` để bỏ mọi event tiếp theo của cùng khóa. Làm vậy sẽ bỏ cả những thay đổi hợp lệ trong tương lai. Điều cần so sánh là **giá trị miền đã giải mã**, không phải chỉ tên khóa hay số callback đã thấy.

Nếu chuỗi JSON đổi thứ tự field hoặc thêm khoảng trắng nhưng vẫn cùng schema và lựa chọn, miền `density` không đổi. Controller vẫn coi đó là một lần đọc không tạo thay đổi có ý nghĩa. Đây là so sánh ngữ nghĩa nhỏ, không cần hash toàn bộ payload.

### 5.5. Vì sao handler không tự chữa JSON sai?

Nếu A và B đều thấy JSON hỏng rồi cùng ghi mặc định, việc xử lý thông báo có thể tạo thêm thay đổi. Bài muốn đường nhận **không có side effect ghi**. Nó chỉ giữ view hợp lệ cũ và báo `json` hoặc `schema`.

Người dùng có thể chọn lại một tùy chọn hoặc xóa đúng khóa bằng nút rõ ràng. Hành động đó đi qua đường writer, được báo kết quả riêng. Không tự ghi lại dữ liệu bị người dùng xóa để “phục hồi tính nhất quán”, không dùng một kho khác làm bản sao bí mật.

### 5.6. Đăng ký rồi mới đọc ban đầu

Trong controller, listener được gắn trước `refresh("init")`. Cách tổ chức này làm rõ vòng đời: khi bắt đầu lấy snapshot, component đã chuẩn bị nhận tín hiệu sau đó. Tuy nhiên, không coi hai dòng này là transaction giữa nhiều document hoặc biện pháp khóa. Bài không chứng minh tính tuyến tính của các lần đọc/ghi ở những agent khác nhau.

Sau `dispose()`, listener bị gỡ và các method cập nhật trả lỗi `disposed`. `dispose()` được gọi lần hai vẫn an toàn. Queue có thể còn entry cho document giả định, nhưng khi giao entry đó, bus không còn listener của controller đã tháo.

### 5.7. Giới hạn hàng đợi và lỗi trước commit

Vùng mô phỏng kiểm tra số entry dự kiến trước khi thay `Map`. Nếu hàng đợi sẽ quá 64, `setItem()` ném lỗi mà chưa đổi dữ liệu. Đây là hợp đồng của fixture để bài không tạo hàng đợi vô hạn khi người học bấm liên tục mà không giao tin.

Không có thông điệp “quota trình duyệt đầy” trong trường hợp này. Dòng UI ghi **Lỗi fixture** hoặc `write-error`, vì lỗi thuộc mô hình. Khi đem một controller tương tự vào sản phẩm thật, phải phân loại lỗi adapter theo môi trường thực thay vì giữ nguyên thông điệp giả lập.

## 6. Bộ kiểm thử lõi có thể chạy lại

Để kiểm thử bằng Node, lấy **script đầu tiên** của HTML, thực thi nó trước, rồi chạy khối dưới. Không thực thi script UI trong Node thuần. Khối kiểm thử chỉ dùng API `StorageEventLesson` do script đầu xuất ra. Nó không gọi native storage hay mạng.

Mỗi ca tạo một world riêng. Không cộng dồn bốn vùng dữ liệu từ nhiều ca để suy ra giới hạn của một vùng. Hàm `check()` đếm assertion thành công; nếu sai sẽ ném lỗi tại nhãn đầu tiên.

```js
(() => {
  "use strict";
  const { KEY, encode, decode, createWorld, createPreferences } = globalThis.StorageEventLesson;
  let passed = 0;
  function check(condition, label) {
    if (!condition) throw new Error("FAIL: " + label);
    passed += 1;
  }
  function setup(kind = "local") {
    const world = createWorld(kind);
    const models = new Map();
    for (const id of ["A", "B", "F", "X"]) {
      const end = world.endpoint(id);
      models.set(id, createPreferences({ getArea: () => end.area, events: end.events }));
    }
    return { world, model: id => models.get(id), end: id => world.endpoint(id) };
  }
  const a = setup();
  check(a.model("A").snapshot().value === "comfortable", "mặc định");
  check(a.world.pending() === 0, "không broadcast khi khởi tạo");
  const save = a.model("A").save("compact");
  check(save.saved && save.reconciled, "ghi và đồng bộ tại writer");
  check(a.model("A").snapshot().value === "compact", "writer đổi ngay");
  check(a.model("B").snapshot().value === "comfortable", "B chưa nhận");
  check(a.world.pending() === 2, "chỉ B/F xếp hàng");
  const first = a.world.deliverOne();
  check(first.to === "B", "thứ tự fixture khai báo");
  check(first.event.storageArea === a.end("B").area, "area của receiver");
  check(first.event.storageArea !== a.end("A").area, "không dùng area của writer");
  check(first.event.oldValue === null, "snapshot giá trị cũ");
  check(first.event.newValue === encode("compact"), "snapshot giá trị mới");
  check(a.model("B").snapshot().value === "compact", "B đã đồng bộ");
  a.world.drain();
  check(a.model("F").snapshot().value === "compact", "F cùng vùng");
  check(a.model("X").snapshot().value === "comfortable", "X không liên quan");
  check(a.world.stats().mutations === 1, "receiver không ghi ngược");
  const previous = a.model("A").snapshot().applied;
  a.model("A").save("compact");
  check(a.world.pending() === 0, "ghi cùng chuỗi không xếp tin mới");
  check(a.model("A").snapshot().applied === previous, "giá trị không áp dụng lần nữa");
  const beforeChecks = a.model("B").snapshot().checks;
  a.end("B").events.emit({ key: "khac", storageArea: a.end("B").area });
  check(a.model("B").snapshot().checks === beforeChecks, "lọc khóa khác");
  a.end("B").events.emit({ key: KEY, storageArea: a.end("X").area });
  check(a.model("B").snapshot().checks === beforeChecks, "lọc sai vùng");
  a.end("A").area.setItem(KEY, "{mau");
  a.model("A").refresh("fixture");
  a.world.drain();
  check(a.model("B").snapshot().issue === "json", "JSON sai được báo");
  check(a.model("B").snapshot().value === "compact", "giữ state hợp lệ cũ");
  check(a.end("A").area.getItem(KEY) === "{mau", "không tự sửa dữ liệu hỏng");
  a.model("A").resetOwn(); a.world.drain();
  check(a.model("A").snapshot().value === "comfortable", "reset tại writer");
  check(a.model("B").snapshot().value === "comfortable", "reset phía nhận");
  check(a.model("B").snapshot().issue === null, "hết lỗi khi khóa không có");

  const stale = setup();
  stale.model("A").save("compact");
  stale.model("A").save("comfortable");
  const event = stale.world.deliverOne();
  check(event.event.newValue === encode("compact"), "thông báo giữ snapshot cũ");
  check(stale.model("B").snapshot().value === "comfortable", "view đọc giá trị hiện tại");
  check(stale.model("B").snapshot().applied === 0, "không render giá trị trung gian");
  stale.world.drain();
  check(stale.world.stats().mutations === 2, "không vòng phản hồi");

  const session = setup("session");
  session.model("A").save("compact");
  check(session.world.pending() === 1, "session chỉ F nhận");
  check(session.world.deliverOne().to === "F", "đúng peer session");
  check(session.model("B").snapshot().value === "comfortable", "B khác top giả định");

  const clear = setup();
  clear.model("A").save("compact"); clear.world.drain();
  check(clear.world.clearDemoArea("A"), "dọn Map có dữ liệu");
  clear.model("A").refresh("fixture-self");
  const cleared = clear.world.deliverOne();
  check(cleared.event.key === null, "clear có key null");
  check(cleared.event.oldValue === null && cleared.event.newValue === null, "clear không mang từng cặp");
  check(clear.model("B").snapshot().value === "comfortable", "clear làm receiver đọc lại");
  clear.world.drain();
  check(!clear.world.clearDemoArea("A"), "dọn Map rỗng là no-op");

  const disposed = setup();
  disposed.model("A").save("compact");
  disposed.model("B").dispose(); disposed.model("B").dispose();
  check(disposed.end("B").events.count() === 0, "gỡ listener idempotent");
  disposed.world.drain();
  check(disposed.model("B").snapshot().value === "comfortable", "không áp dụng khi đã tháo");
  check(disposed.model("B").save("compact").issue === "disposed", "không ghi sau dispose");

  check(decode(null).ok && decode(null).missing, "null là thiếu khóa");
  check(decode("").issue === "json", "chuỗi rỗng không phải thiếu khóa");
  check(decode("null").issue === "schema", "JSON null sai schema");
  check(decode('{"v":2,"density":"compact"}').issue === "schema", "phiên bản khác");
  check(decode('{"v":1,"density":"compact","extra":0}').issue === "schema", "field thừa");
  check(decode("x".repeat(161)).issue === "size-or-type", "giới hạn fixture");
  check(!setup().model("A").save("large").saved, "lựa chọn sai không ghi");
  console.log("PASS", passed, "assertions; chỉ RAM, không native storage/network");
})();
```

### 6.1. Các test trên chứng minh gì?

Chúng chứng minh các nhánh của **code đã công bố**, trên những fixture cố định. Chẳng hạn, ca stale kiểm tra rằng B không lấy `event.newValue` để render. Nó không chứng minh trình duyệt giao tin theo thứ tự A/B/F như mảng `SPECS`. Thứ tự đó là công cụ giúp bài có kết quả dự đoán được.

Test `mutations === 2` sau ca hai lần ghi đặc biệt hữu ích: chỉ nhìn UI hội tụ chưa đủ. Một controller lỗi có thể ghi thêm nhiều lần mà vẫn kết thúc ở cùng lựa chọn. Bộ đếm giúp nhìn thấy side effect không mong muốn trong phạm vi mô hình.

`applied === 0` ở B trong ca stale cũng có ý nghĩa: B bắt đầu ở `comfortable`, và lần đọc đầu đã thấy trạng thái cuối `comfortable`. Không có yêu cầu phải render `compact` trước để chứng minh “đã nhận đúng tin”.

### 6.2. Lỗi đọc và lỗi ghi là hai ca độc lập

Adapter của controller được tiêm qua `getArea()`, nên có thể kiểm tra mà không chạm vào storage thật. Khối sau cũng chạy sau script core; dùng bus đơn giản riêng để giữ ca lỗi độc lập với topology bốn document.

```js
(() => {
  const { KEY, encode, createPreferences } = globalThis.StorageEventLesson;
  let passed = 0;
  function check(x, label) { if (!x) throw new Error(label); passed += 1; }
  function eventSource() {
    const list = new Set();
    return {
      addEventListener(type, fn) { if (type === "storage") list.add(fn); },
      removeEventListener(type, fn) { if (type === "storage") list.delete(fn); },
      count() { return list.size; }
    };
  }
  const events = eventSource();
  let raw = encode("comfortable");
  let denyWrite = false;
  let denyRead = false;
  let calls = 0;
  const area = {
    getItem(key) { if (denyRead) throw new Error("read fixture"); return key === KEY ? raw : null; },
    setItem(key, value) {
      if (denyWrite) throw new Error("write fixture");
      if (key === KEY) { raw = value; calls += 1; }
    },
    removeItem(key) { if (denyWrite) throw new Error("remove fixture"); if (key === KEY) raw = null; }
  };
  const model = createPreferences({ getArea: () => area, events });
  denyWrite = true;
  const failed = model.save("compact");
  check(!failed.saved, "không nói đã ghi khi set ném lỗi");
  check(calls === 0 && raw === encode("comfortable"), "không commit khi lỗi ghi");
  check(model.snapshot().issue === "write-error", "nhãn lỗi ghi");
  denyWrite = false; denyRead = true;
  const partial = model.save("compact");
  check(partial.saved && !partial.reconciled, "phân biệt đã ghi và chưa đọc lại");
  check(calls === 1 && raw === encode("compact"), "lời gọi ghi đã thành công");
  check(model.snapshot().value === "comfortable", "không đoán view khi đọc lỗi");
  check(model.snapshot().issue === "read-error", "nhãn lỗi đọc");
  denyRead = false;
  model.refresh("retry-read-only");
  check(model.snapshot().value === "compact", "đọc lại sau khi phục hồi");
  check(calls === 1, "thử đọc không ghi lại");
  model.dispose();
  check(events.count() === 0, "gỡ listener ca lỗi");
  console.log("PASS", passed, "assertions lỗi adapter");
})();
```

Trong adapter thật, provider cũng cần nằm trong `try/catch`, chứ không chỉ bọc `setItem()`. Ví dụ `getArea: () => mộtĐầuNốiDoỨngDụngCấp` cho phép kiểm soát điểm truy cập. Bài không mở provider native để thử trên dữ liệu cá nhân. Cách cấp và vòng đời dữ liệu thực phải tuân theo quyền riêng tư và chính sách môi trường; [Storage Standard](https://storage.spec.whatwg.org/#storage-keys) là nguồn để phân biệt mô hình storage của nền tảng với `Map` minh họa.

## 7. Phân tích thiết kế và các giới hạn

### 7.1. Mô hình không chứa những gì?

| Không mô phỏng | Vì sao phải nói rõ |
| --- | --- |
| Đọc/ghi đĩa và độ bền dữ liệu | `Map` mất khi dựng lại; không đo persistence |
| Chính sách partition của từng trình duyệt | Topology được khai báo bằng nhãn tĩnh |
| Task source, microtask, process scheduling thật | Queue được người học điều khiển |
| Document inactive và BFCache | Controller chỉ có trạng thái sống hoặc đã dispose |
| Quota, `SecurityError`, chặn storage native | Ca lỗi là lỗi adapter được tiêm |
| Giao dịch nhiều writer | Không có khóa, transaction hay kiểm soát xung đột |
| Đồng bộ giữa thiết bị hoặc tài khoản | Không có server hoặc mạng |
| Hiệu năng, bộ nhớ thực và tải lớn | Dữ liệu cố định nhỏ, không benchmark |

Không cần lấp mọi khoảng trống bằng việc gọi thêm API. Một bài học kiểm thử tốt có thể cố ý giữ phạm vi nhỏ, miễn là phần giải thích không gán cho nó các bảo đảm nó chưa kiểm tra.

### 7.2. Đưa tư duy này vào ứng dụng mà không sao chép mù quáng

Các phần đáng mang theo là hợp đồng: provider có thể lỗi, dữ liệu phải xác thực, cập nhật writer có đường riêng, cleanup có chủ sở hữu và xử lý thông báo không âm thầm ghi ngược.

Không mang nguyên `createWorld()` vào làm polyfill Web Storage. Nó không chuyển kiểu đối số như Web IDL, không triển khai đầy đủ `Storage`, không có event tin cậy native, không thực thi origin policy và không liên quan đến cơ chế lưu đĩa. Các method trả boolean phục vụ test, không nhằm sao chép kiểu trả về native.

Nếu sản phẩm có chỉnh sửa đồng thời phức tạp, nên xác định một nguồn dữ liệu có thẩm quyền và chính sách xung đột trước. Với một tùy chọn riêng tư nhỏ, có thể chấp nhận giá trị đọc hiện tại. Với một bản nháp đang chỉnh dở, tự thay view ngay có thể làm mất sự tập trung của người dùng; cần một yêu cầu UX khác, chẳng hạn thông báo có phiên bản mới và để họ quyết định. Đây là quyết định sản phẩm, không phải điều kiện mặc định của `storage`.

### 7.3. Không coi event là ranh giới tin cậy

Code của demo nhận plain object từ bus. Bất cứ test nào giữ bus đều có thể `emit()` một object khác. Các guard vùng/khóa/schema giúp tránh áp dụng nhầm, nhưng không phải hệ thống xác thực người gửi. Trường `url` trong fixture chỉ là chẩn đoán tổng hợp, không phải chứng chỉ quyền hạn.

Không log payload thật, URL có thông tin cá nhân hoặc giá trị khóa nhạy cảm để “debug đồng bộ”. Demo chỉ in tên khóa và lựa chọn tổng hợp. Trong sản phẩm, giữ log tối thiểu và tôn trọng thao tác xóa dữ liệu của người dùng. Không tạo kênh sao chép dữ liệu sang origin khác hoặc lách phân vùng để view “đồng bộ bằng mọi giá”.

## Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân cần kiểm tra | Cách sửa theo hợp đồng bài |
| --- | --- | --- |
| A bấm nhưng A không đổi, B lại đổi | Writer chờ event quay lại | Gọi đường đồng bộ tại chỗ sau thao tác thành công |
| Đổi tùy chọn ở một vùng làm view vùng khác đổi | Chỉ lọc tên khóa | Kiểm tra cả identity đầu nối nhận và khóa |
| Dọn vùng nhưng view vẫn giữ cũ | Bỏ qua `key === null` | Coi đó là lý do đọc lại khóa mình sở hữu |
| View nhảy về giá trị cũ dù kho đã có giá trị mới | Áp dụng trực tiếp snapshot `newValue` | Với view trạng thái hiện tại, đọc lại và xác thực |
| Số mutation tăng khi chỉ giao tin | Handler tự ghi mặc định hoặc ghi phản hồi | Đường nhận chỉ đọc và cập nhật state |
| JSON hỏng làm cả UI dừng | Parse không nằm trong nhánh lỗi | Trả lỗi dữ liệu có tên; giữ state hợp lệ cũ |
| Chuỗi `"null"` bị coi là khóa không có | Trộn giá trị JavaScript với nội dung chuỗi | Xét `raw === null` trước parse, sau parse kiểm schema |
| Cùng giá trị nhưng nội dung bị dựng lại liên tục | So số event thay vì giá trị miền | So `density`, chỉ đổi phần nặng khi `changed` |
| Đã dispose mà view vẫn đổi | Không gỡ đúng listener hoặc còn callback khác | Giữ hàm handler ổn định, remove đúng, có guard disposed |
| Lỗi đọc lại bị báo “chưa lưu gì” | Gộp commit và reconcile | Trả `saved` và `reconciled` riêng |
| Mọi bài test đều qua nhưng native khác | Mock bị coi là trình duyệt thật | Ghi rõ giới hạn; kiểm môi trường thực riêng khi được yêu cầu |
| Bấm nhiều lần khiến lỗi khó giải thích | Queue fixture đầy nhưng nhãn như quota thật | Giao tin hoặc dựng lại RAM; giữ thông điệp thuộc fixture |

## Bài thực hành

Mỗi bài dùng world mới, bốn document tổng hợp cố định và chuỗi rất nhỏ. Không thay mock bằng dữ liệu thật để làm bài “khó hơn”. Đọc đề trước, sau đó mới mở lời giải.

### Bài 1. Hai lần ghi trước một lần giao

Tạo world `local`, chỉ gắn controller A và B. A ghi `compact`, rồi `comfortable`, chưa giao tin. Giao đúng một entry. Dự đoán `newValue` của entry, giá trị B và số lần B đổi giá trị miền. Chứng minh bằng ba assertion.

### Bài 2. Lặp tín hiệu không tạo vòng ghi

Tạo A/B trên world `local`, A ghi `compact` và giao hết. Phát lại cùng một object thông báo liên quan ở bus B hai lần. Chứng minh `checks` tăng, `applied` không tăng và số mutation không đổi. Không thêm field định danh hay timestamp.

### Bài 3. Dọn vùng khác với xóa khóa riêng

Tạo một khóa `unrelated` tổng hợp trong vùng A, rồi gọi `resetOwn()` ở A. Chứng minh khóa kia còn nguyên. Trong world **khác**, ghi tùy chọn rồi gọi `clearDemoArea("A")`; chứng minh entry tới B có `key === null` và B đọc mặc định sau khi giao. Không gọi `clear()` trên storage native.

### Bài 4. Có thông báo chờ nhưng view đã tháo

Tạo controller B và dùng đầu nối A ghi `compact`. Trước khi giao tin, dispose B hai lần. Giao hết, rồi thử `B.save("compact")`. Chứng minh không có listener B, state B không bị áp dụng và kết quả save là disposed.

### Bài 5. JSON đúng cú pháp nhưng sai hợp đồng

Trong world mới, cho B đã áp dụng `compact`. A ghi chuỗi JSON có `v: 2`, rồi giao hết. Chứng minh B giữ lựa chọn cũ, báo `schema`, và vùng vẫn giữ chuỗi sai phiên bản. Không tự migrate hay xóa dữ liệu trong handler; sau đó dùng hành động rõ ràng ở A để sửa về `comfortable` và kiểm tra B phục hồi.

<details>
<summary>Mở lời giải Bài 1–5</summary>

Các khối dưới chạy sau script core. Hàm `assert()` được khai báo lại cho từng bài để các bài độc lập, không phụ thuộc thứ tự chạy. Đây là lời giải của mô hình, không phải code kiểm thử trình duyệt native.

**Bài 1.**

```js
(() => {
  const api = globalThis.StorageEventLesson;
  const world = api.createWorld("local");
  const make = id => {
    const end = world.endpoint(id);
    return api.createPreferences({ getArea: () => end.area, events: end.events });
  };
  const a = make("A"), b = make("B");
  const assert = (x, m) => { if (!x) throw new Error(m); };
  a.save("compact"); a.save("comfortable");
  const first = world.deliverOne();
  assert(first.event.newValue === api.encode("compact"), "snapshot của lần ghi đầu");
  assert(b.snapshot().value === "comfortable", "đọc trạng thái hiện tại");
  assert(b.snapshot().applied === 0, "không buộc render trung gian");
  a.dispose(); b.dispose();
})();
```

Việc không gắn controller F không thay đổi topology. Entry cho F vẫn có thể tồn tại; nó không có listener để xử lý. Một document giả định không có component này vẫn là một endpoint của mô hình.

**Bài 2.**

```js
(() => {
  const api = globalThis.StorageEventLesson, world = api.createWorld();
  const endA = world.endpoint("A"), endB = world.endpoint("B");
  const a = api.createPreferences({ getArea: () => endA.area, events: endA.events });
  const b = api.createPreferences({ getArea: () => endB.area, events: endB.events });
  const assert = (x, m) => { if (!x) throw new Error(m); };
  a.save("compact"); world.drain();
  const before = b.snapshot(), mutations = world.stats().mutations;
  const notice = { key: api.KEY, storageArea: endB.area, newValue: api.encode("comfortable") };
  endB.events.emit(notice); endB.events.emit(notice);
  assert(b.snapshot().checks === before.checks + 2, "đã xử lý hai tín hiệu");
  assert(b.snapshot().applied === before.applied, "không đổi giá trị miền");
  assert(world.stats().mutations === mutations, "không ghi phản hồi");
  assert(b.snapshot().value === "compact", "không tin snapshot giả định cũ");
  a.dispose(); b.dispose();
})();
```

Replay ở đây là công cụ test idempotence, không khẳng định nền tảng luôn giao trùng. Ta chủ động làm khó controller bằng dữ liệu tổng hợp mà không gây hoạt động bên ngoài.

**Bài 3.**

```js
(() => {
  const api = globalThis.StorageEventLesson;
  const assert = (x, m) => { if (!x) throw new Error(m); };
  const first = api.createWorld(), aEnd = first.endpoint("A");
  const a = api.createPreferences({ getArea: () => aEnd.area, events: aEnd.events });
  aEnd.area.setItem("unrelated", "mau");
  a.save("compact"); first.drain();
  a.resetOwn();
  assert(aEnd.area.getItem("unrelated") === "mau", "không xóa khóa khác");
  assert(aEnd.area.getItem(api.KEY) === null, "xóa đúng khóa");
  a.dispose();
  const second = api.createWorld(), bEnd = second.endpoint("B");
  const b = api.createPreferences({ getArea: () => bEnd.area, events: bEnd.events });
  second.endpoint("A").area.setItem(api.KEY, api.encode("compact")); second.drain();
  second.clearDemoArea("A");
  const event = second.deliverOne();
  assert(event.event.key === null, "tín hiệu dọn Map");
  assert(b.snapshot().value === "comfortable", "receiver đọc khóa vắng");
  b.dispose();
})();
```

Hai world riêng tránh việc ca “xóa một khóa” bị lẫn với ca “dọn vùng”. Lời giải không đổi quy tắc `resetOwn()` chỉ vì fixture có method dọn Map.

**Bài 4.**

```js
(() => {
  const api = globalThis.StorageEventLesson, world = api.createWorld();
  const end = world.endpoint("B");
  const b = api.createPreferences({ getArea: () => end.area, events: end.events });
  const assert = (x, m) => { if (!x) throw new Error(m); };
  world.endpoint("A").area.setItem(api.KEY, api.encode("compact"));
  b.dispose(); b.dispose(); world.drain();
  assert(end.events.count() === 0, "listener đã gỡ");
  assert(b.snapshot().value === "comfortable" && b.snapshot().applied === 0, "không áp dụng");
  assert(b.save("compact").issue === "disposed", "không còn quyền ghi qua controller");
})();
```

`dispose()` không xóa dữ liệu vùng và không xóa tất cả listener của document. Nó chỉ gỡ listener của chính controller này. Nếu một component khác dùng cùng bus, nó vẫn có vòng đời riêng.

**Bài 5.**

```js
(() => {
  const api = globalThis.StorageEventLesson, world = api.createWorld();
  const aEnd = world.endpoint("A"), bEnd = world.endpoint("B");
  const a = api.createPreferences({ getArea: () => aEnd.area, events: aEnd.events });
  const b = api.createPreferences({ getArea: () => bEnd.area, events: bEnd.events });
  const assert = (x, m) => { if (!x) throw new Error(m); };
  a.save("compact"); world.drain();
  const unsupported = '{"v":2,"density":"comfortable"}';
  aEnd.area.setItem(api.KEY, unsupported); world.drain();
  assert(b.snapshot().value === "compact", "giữ state cũ");
  assert(b.snapshot().issue === "schema", "phát hiện hợp đồng khác");
  assert(aEnd.area.getItem(api.KEY) === unsupported, "không tự chữa kho");
  a.save("comfortable"); world.drain();
  assert(b.snapshot().value === "comfortable" && b.snapshot().issue === null, "phục hồi hợp lệ");
  a.dispose(); b.dispose();
})();
```

Quyết định không migrate là giới hạn của bài này. Nếu một ứng dụng cần migration, nó phải có đường thao tác và chính sách lỗi riêng, không chèn âm thầm vào mọi callback nhận tin.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao A cần tự cập nhật sau khi ghi, dù B có thể nhận thông báo?
2. Vì sao `event.key` đúng vẫn chưa đủ để áp dụng?
3. Khi nhận một thông báo có `newValue` cũ nhưng kho đã mới, controller mẫu chọn gì?
4. `checks` tăng mà `applied` không tăng có phải lỗi không?
5. Sau lỗi JSON, vì sao controller không tự ghi mặc định?
6. `saved: true, reconciled: false` nói gì và không nói gì?

<details>
<summary>Mở đáp án tự kiểm tra</summary>

1. Trong thiết kế mẫu, đường writer độc lập với đường nhận. Nó đọc lại sau thao tác ghi thành công, không chờ tín hiệu quay về.
2. Khóa chỉ có ý nghĩa trong đúng vùng. Controller so cả `storageArea` của phía nhận và khóa của component.
3. Nó đọc lại, kiểm schema và áp dụng giá trị hiện tại. Snapshot trong tin chỉ mô tả một thay đổi trước đó; view này không phải log phát lại.
4. Không. Một lần kiểm tra có thể thấy cùng giá trị. `applied` chỉ tăng khi miền `density` đổi, trong khi nhãn chẩn đoán vẫn có thể cần cập nhật.
5. Đường nhận chỉ đọc, tránh side effect ghi và vòng phản hồi. Việc sửa hoặc reset đi qua hành động rõ ràng của người dùng.
6. Lời gọi ghi qua adapter đã xong nhưng lần đọc lại không xác nhận được view. Nó không chứng minh dữ liệu đã được đồng bộ server, lưu đĩa bền vững hoặc sẽ tồn tại mãi.

</details>

## Checklist trước khi xuất bản

- [ ] Sau `A.save("compact")`, A đã đổi trước khi giao bất kỳ entry nào; B chưa đổi.
- [ ] Kiểm tra cả khóa và identity vùng nhận; object area của writer không qua guard receiver.
- [ ] Bỏ qua khóa không liên quan nhưng vẫn xét khóa `null`.
- [ ] Đọc và xác thực dữ liệu trước khi áp dụng view trạng thái hiện tại.
- [ ] Phân biệt khóa vắng, chuỗi rỗng và JSON `null`.
- [ ] Không ghi, xóa hoặc migrate trong handler chỉ vì vừa nhận tín hiệu.
- [ ] Phân biệt ghi lại cùng chuỗi không xếp tin với JSON khác hình thức nhưng cùng `density` không tăng `applied`.
- [ ] Giữ lỗi dữ liệu có thể quan sát được mà không lộ dữ liệu cá nhân.
- [ ] Phân biệt thao tác ghi thất bại với đồng bộ sau ghi thất bại.
- [ ] Gỡ đúng listener, kiểm tra gọi dispose lặp và thông báo đang chờ.
- [ ] Không dùng `clear()` vùng thật để reset một tùy chọn riêng.
- [ ] Báo riêng kiểm thử mô hình và mọi thứ native còn chưa kiểm chứng.

## 8. Tổng kết và phạm vi bằng chứng

Khi soạn bài, phần code đã lưu được chạy lại trên Node v24.24.0: 47 assertion công bố cho topology/controller và 10 assertion công bố cho lỗi adapter đều PASS. Có 61 assertion logic bổ sung và 22 assertion UI/event-shim PASS; cả năm lời giải thực thi PASS. Hai script HTML, bảy khối JavaScript và hai khối JSON kiểm tra cú pháp PASS. Các getter storage và primitive mạng được chặn trong harness; số lần chạm chúng bằng 0. Đây là kiểm thử Node và shim được kiểm soát, không phải kiểm thử trình duyệt native.

Trong rà soát Phase 2, bộ kiểm thử công bố được chạy độc lập lại: 47 + 10 assertion PASS, cả năm lời giải chạy PASS. Thêm 59 assertion core kiểm tra các biên schema, no-op, topology, giá trị hiện tại, cleanup và lỗi provider; 22 assertion DOM/event-shim kiểm tra các nút, writer cập nhật ngay, receiver cập nhật sau bước giao, tháo view và dựng lại. Cả hai script HTML, bảy khối JavaScript và hai JSON vẫn parse PASS; các điểm truy cập storage/mạng bị chặn trong harness và không bị gọi. Đây là bằng chứng của mã đã lưu trong Node v24.24.0 và shim, không thay thế kiểm chứng native.

Cốt lõi của bài là một vòng lặp có chủ sở hữu rõ: ghi qua hành động tại chỗ, đồng bộ writer, nhận tín hiệu đã lọc, đọc lại dữ liệu hợp lệ và cập nhật view không ghi ngược. Quy tắc này dễ kiểm chứng hơn việc để mọi callback vừa đọc, vừa ghi, vừa đoán trạng thái người gửi.

Mọi fixture đều hữu hạn, tổng hợp và ở RAM. Bộ kiểm thử công bố kiểm tra logic core, không phải bằng chứng đã chạy nhiều tab thực, native `StorageEvent`, native storage, partition policy, quota, persistence, keyboard, assistive technology, CSS rendering hay hiệu năng. Khi triển khai thực, giữ các giới hạn đó hiển thị trong báo cáo kiểm thử thay vì biến một màn hình demo chạy được thành lời bảo đảm toàn nền tảng.

## Tài liệu tham khảo

Các nguồn sơ cấp được đối chiếu khi soạn bài. Thuật toán mẫu, topology và bộ kiểm thử là thiết kế minh họa riêng; không sao chép chúng thành polyfill nền tảng.

- [HTML Standard: Storage interface và broadcast](https://html.spec.whatwg.org/multipage/webstorage.html#the-storage-interface), điều kiện thông báo và các thao tác vùng dữ liệu.
- [HTML Standard: StorageEvent interface](https://html.spec.whatwg.org/multipage/webstorage.html#the-storageevent-interface), các thuộc tính sự kiện.
- [Storage Standard: storage keys](https://storage.spec.whatwg.org/#storage-keys), ngữ cảnh mô hình lưu trữ nền tảng, không phải `areaId()` của demo.
- [DOM Standard: event dispatch](https://dom.spec.whatwg.org/#concept-event-dispatch), phân biệt phát event với thao tác thay đổi dữ liệu.
- [ECMAScript: JSON.parse](https://tc39.es/ecma262/multipage/structured-data.html#sec-json.parse), parse cú pháp khác với validation của ứng dụng.
- [ECMAScript: JSON.stringify](https://tc39.es/ecma262/multipage/structured-data.html#sec-json.stringify), tạo chuỗi từ envelope đơn giản mà ứng dụng kiểm soát.
