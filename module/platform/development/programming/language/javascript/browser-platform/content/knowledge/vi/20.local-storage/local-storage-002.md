# Lưu dữ liệu với localStorage và sessionStorage

> **Trọng tâm bài học:** Chọn vòng đời lưu trữ phù hợp rồi thiết kế đọc, ghi và xóa một bản ghi nhỏ có kết quả kiểm chứng được. **Nguyên tắc cốt lõi:** Kho có thể vắng, bị chặn hoặc chứa dữ liệu không hợp lệ, nên giao diện phải dùng được mà không đánh đồng mặc định với đã lưu thành công.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt nhu cầu dùng `localStorage` với `sessionStorage`.
2. Đọc, ghi và xóa đúng một khóa của tính năng.
3. Phân biệt không có dữ liệu, dữ liệu hỏng và không truy cập được kho.
4. Kiểm tra schema sau khi phân tích JSON, không tin dữ liệu vì nó “ở máy mình”.
5. Giữ giao diện hoạt động, đồng thời không báo lưu thành công khi thao tác lỗi.
6. Viết kiểm thử hữu hạn mà không chạm kho thật của trình duyệt.

Một giao diện học tập có hai nhu cầu trông giống nhau: nhớ cách hiển thị cho lần ghé sau và giữ lựa chọn tạm trong một tab. Chọn đúng nơi lưu mới chỉ là bước đầu. Phần khó hơn là ứng dụng vẫn dùng được khi không đọc được, ghi thất bại, hoặc gặp dữ liệu cũ không còn hợp lệ.

Bài này thuộc chương **Lưu trữ cục bộ** của JavaScript Browser Platform. Ta xây một lớp đọc, ghi, xóa tùy chọn nhỏ, nối với biểu mẫu DOM và kiểm thử bằng kho mô phỏng được tiêm vào. Đây là nền tảng để quyết định dữ liệu nào nên ở lại trình duyệt, không phải hướng dẫn lưu phiên đăng nhập hay thay thế cơ sở dữ liệu.

## 1. Bài toán, đầu ra và ranh giới

Tình huống hoàn toàn giả định: trang đọc bài chỉ có hai tùy chọn hiển thị:

| Trường | Giá trị được chấp nhận | Mặc định |
| --- | --- | --- |
| `theme` | `light`, `dark` | `light` |
| `density` | `comfortable`, `compact` | `comfortable` |

Không có họ tên, tài khoản, lịch sử đọc, nội dung tự do hay mã định danh người dùng. Người học cần biết object, JSON, hàm, `try/catch` và sự kiện biểu mẫu.

**Giới hạn an toàn của toàn bộ mã chạy trong bài:** chỉ dùng `Map` mới tạo trong bộ nhớ. Không đọc `window.localStorage`, `window.sessionStorage`, cookie hoặc phiên thật. Không gửi mạng, không nhập dữ liệu cá nhân, không dò dung lượng máy và không xin quyền lưu bền. Tên hai chế độ trong demo thể hiện nơi lớp ứng dụng *sẽ* được nối tới, không biến `Map` thành kho bền thật.

## 2. Mô hình cần hiểu trước khi viết mã

### 2.1. Hai API cùng hình thức, khác vòng đời

Cả hai cung cấp giao diện `Storage`. `localStorage` thường phục vụ tùy chọn cần giữ qua lần mở sau; dữ liệu không có thời hạn hết hạn tự động do ứng dụng khai báo. Tuy vậy, người dùng hoặc trình duyệt có thể xóa/chặn dữ liệu. Không hứa “lưu vĩnh viễn”. HTTP và HTTPS không dùng chung vùng lưu. Với URL `file:`, không dựa vào hành vi để thiết kế ứng dụng. Xem [tài liệu thuộc tính localStorage](https://developer.mozilla.org/en-US/docs/Web/API/Window/localStorage).

`sessionStorage` gắn với origin và phiên trang của tab/cửa sổ cấp cao. Reload không đồng nghĩa bắt đầu phiên mới. Các frame cùng origin trong cùng tab có thể dùng chung vùng phù hợp. Một cửa sổ có opener có thể nhận bản sao ban đầu, rồi thay đổi riêng. Đóng tab kết thúc phiên thông thường; khả năng khôi phục phiên không phải cam kết xóa dữ liệu nhạy cảm. Xem [tài liệu thuộc tính sessionStorage](https://developer.mozilla.org/en-US/docs/Web/API/Window/sessionStorage).

| Quyết định thiết kế | Chọn ưu tiên | Lý do của bài toán |
| --- | --- | --- |
| Ghi nhớ giao diện cho lần sau | `localStorage`, nếu được phép | Có thể bỏ mất mà không mất công việc quan trọng |
| Lựa chọn tạm riêng cho luồng trong tab | `sessionStorage`, nếu được phép | Không muốn coi đó là tùy chọn lâu dài |
| Giá trị chỉ cần khi trang đang chạy | Biến trong bộ nhớ | Không cần tạo dấu vết lưu trữ |
| Dữ liệu quan trọng cần bảo đảm, nhiều bản ghi, truy vấn | Đánh giá giải pháp khác | Cặp chuỗi đồng bộ không đủ cho mọi nhu cầu |

Một đường dẫn như `/reader` không tạo kho riêng với `/settings` trên cùng origin. Namespace là quy ước tổ chức của ứng dụng, **không phải quyền truy cập**. Các chính sách riêng tư có thể hạn chế thêm ngữ cảnh nhúng. Bài này không tìm cách vượt các hạn chế đó. Nền tảng chuẩn là [WHATWG HTML: Web storage](https://html.spec.whatwg.org/multipage/webstorage.html).

### 2.2. Hợp đồng cơ bản: chuỗi vào, chuỗi hoặc null ra

Những tên sau là API thật; đối tượng `area` ở ví dụ và demo luôn là mock do ta tạo:

| Thao tác | Ý nghĩa cần dùng |
| --- | --- |
| `area.getItem(key)` | Lấy chuỗi; `null` nghĩa là không có khóa |
| `area.setItem(key, text)` | Thêm hoặc thay giá trị chuỗi của khóa |
| `area.removeItem(key)` | Bỏ đúng khóa; khóa vắng không phải lỗi |
| `area.length`, `area.key(index)` | Hỗ trợ liệt kê; bài không cần liệt kê kho |
| `area.clear()` | Xóa toàn vùng của đối tượng kho; không dùng cho reset tính năng |

Dùng `raw === null`, không dùng `if (!raw)`: chuỗi rỗng vẫn là một giá trị đã lưu. Dùng phương thức thay cho cú pháp thuộc tính để tránh nhầm tên khóa với tên phương thức. Xem [getItem](https://developer.mozilla.org/en-US/docs/Web/API/Storage/getItem) và [giao diện Storage trong HTML](https://html.spec.whatwg.org/multipage/webstorage.html#the-storage-interface).

`setItem` không tự giữ cấu trúc object; ứng dụng cần chọn biểu diễn rõ ràng. Ở đây là JSON có `version`. `JSON.parse` chỉ kiểm tra cú pháp JSON, không xác nhận các trường đúng nhu cầu. Chuỗi `"null"`, `"[]"` hay object có giá trị enum sai vẫn có thể là JSON hợp lệ. Tham khảo [ECMAScript: JSON.parse và JSON.stringify](https://tc39.es/ecma262/multipage/structured-data.html#sec-json-object).

### 2.3. Đồng bộ không có nghĩa là không thể lỗi

Các lệnh đọc/ghi Web Storage là đồng bộ. Không gọi chúng theo từng phím gõ cho dữ liệu lớn; `await` không đổi bản chất đó. Demo chỉ ghi khi người học chủ động bấm nút.

Truy cập thuộc tính kho có thể bị từ chối với `SecurityError`; ghi có thể gặp `QuotaExceededError`. Vì vậy, vùng `try/catch` cần bao quanh cả **lấy kho** lẫn **gọi phương thức**. Kiểm tra có tên thuộc tính trên `window` không chứng minh lần ghi sau sẽ thành công. Xem [ngoại lệ localStorage](https://developer.mozilla.org/en-US/docs/Web/API/Window/localStorage#exceptions) và [ngoại lệ setItem](https://developer.mozilla.org/en-US/docs/Web/API/Storage/setItem#exceptions).

Không coi một con số dung lượng là lời hứa áp dụng mọi thiết bị. Storage Standard có hạn mức khuyến nghị; khả năng dùng thực tế còn chịu chính sách và tình trạng môi trường. Không ghi liên tục để “thử đến khi đầy”. Demo dùng ngân sách **1.024 đơn vị UTF-16 của chính mock**, không mô phỏng cách trình duyệt tính byte. Xem [Storage Standard: storage endpoints](https://storage.spec.whatwg.org/#storage-endpoints).

## 3. Thiết kế lớp lưu trữ nhỏ nhưng rõ hợp đồng

Ta dùng hai khóa cố định:

```text
jsbp:storage-002:local:v1
jsbp:storage-002:session:v1
```

Trong mỗi vùng tương ứng chỉ có một bản ghi của tính năng. Tên `local` và `session` làm mục đích dễ kiểm tra; chúng không tạo quyền đặc biệt.

Bản ghi mẫu:

```json
{"version":1,"theme":"dark","density":"compact"}
```

Các quy tắc sau thuộc **thiết kế bài học**, không phải yêu cầu của API trình duyệt:

- Bản ghi chỉ có đúng ba trường: `version`, `theme`, `density`.
- Chỉ chấp nhận `version === 1` và hai enum trong bảng tình huống.
- Chuỗi đọc vào quá 512 đơn vị UTF-16 bị bỏ qua trước khi parse.
- Đọc không tự sửa hoặc xóa dữ liệu hỏng. Giao diện dùng mặc định và giải thích.
- Ghi dữ liệu sai bị từ chối trước khi gọi kho.
- Reset chỉ gọi `removeItem` với đúng khóa của chế độ đang chọn.
- Kết quả có `ok`, `code`; kết quả đọc luôn có `value` dùng được.
- Không đưa nội dung bản ghi hoặc thông báo ngoại lệ gốc vào nhật ký giao diện.

```mermaid
flowchart TD
    A[Thao tác của người học] --> B{Đọc / lưu / reset}
    B -->|Đọc| C[Lấy đúng một khóa]
    C --> D{Chuỗi hợp lệ?}
    D -->|Không có khóa| E[Mặc định: MISSING]
    D -->|JSON và schema đúng| F[Giá trị: LOADED]
    D -->|Không đúng| G[Mặc định kèm mã lỗi]
    B -->|Lưu| H[Kiểm tra hai enum]
    H -->|Đúng| I[Tạo JSON version 1]
    I --> J[Ghi đúng một khóa]
    J -->|Thành công| K[SAVED]
    H -->|Sai| L[INVALID_INPUT, không ghi]
    B -->|Reset| M[Xóa đúng một khóa]
    M -->|Thành công| N[RESET]
    C -->|Ngoại lệ| O[UNAVAILABLE / STORAGE_ERROR]
    J -->|Ngoại lệ| P[QUOTA / UNAVAILABLE / STORAGE_ERROR]
    M -->|Ngoại lệ| O
```

## 4. Ví dụ hoàn chỉnh: tùy chọn giả định trong hai kho mô phỏng

### 4.1. Cách chạy và điều cần quan sát

Lưu toàn bộ khối sau thành một file HTML thử nghiệm riêng rồi mở nó. Không dán mã vào trang tài khoản hay trang đang chứa dữ liệu thật. Demo không có thư viện ngoài, tài nguyên ngoài hoặc yêu cầu mạng.

1. Chọn chế độ `local`, đổi hai tùy chọn và bấm **Lưu vào mock**.
2. Đổi biểu mẫu nhưng chưa lưu, bấm **Đọc lại mock**: giá trị đã lưu được nạp lại.
3. Chuyển sang `session`: ban đầu chưa có bản ghi ở kho đó.
4. Lưu giá trị khác cho `session`, quay lại `local`: hai mock độc lập.
5. Bấm **Xóa đúng khóa đang chọn**: chỉ khóa của chế độ đó bị bỏ.
6. Bấm **Chạy kiểm thử mô hình**: bộ kiểm thử dùng các mock riêng, không đổi dữ liệu demo.

**Reload file HTML làm mất cả hai mock.** Điều đó là tính chất của chương trình mẫu dùng `Map`, không phải kết luận về vòng đời Web Storage thật. Các nút không mở tab, khôi phục phiên hoặc kiểm tra quyền trên máy người học.

### 4.2. Toàn bộ mã nguồn

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Tùy chọn giả định: Storage mock</title>
  <style>
    body { font: 1rem/1.6 system-ui, sans-serif; margin: 2rem auto;
      padding: 0 1rem; max-width: 55rem; }
    label { display: block; margin-block: .8rem; }
    select, button { font: inherit; padding: .4rem; }
    button { margin: .3rem .3rem .3rem 0; }
    pre { white-space: pre-wrap; overflow-wrap: anywhere;
      border: 1px solid currentColor; padding: 1rem; }
    :focus-visible { outline: 3px solid #795000; outline-offset: 3px; }
  </style>
</head>
<body>
  <main>
    <h1>Tùy chọn hiển thị giả định</h1>
    <p>Chỉ dùng kho bộ nhớ mô phỏng. Không đọc hoặc ghi kho trình duyệt thật.</p>
    <label for="scope">Chế độ mô hình</label>
    <select id="scope">
      <option value="local">local: mô hình riêng, không bền thật</option>
      <option value="session">session: mô hình riêng, không có phiên thật</option>
    </select>
    <form id="preferences">
      <label for="theme">Tông hiển thị</label>
      <select id="theme">
        <option value="light">Sáng</option>
        <option value="dark">Tối</option>
      </select>
      <label for="density">Mật độ</label>
      <select id="density">
        <option value="comfortable">Thoáng</option>
        <option value="compact">Gọn</option>
      </select>
      <p>Các lựa chọn là dữ liệu giả định; demo không áp dụng giao diện tối thật.</p>
      <button type="submit">Lưu vào mock</button>
      <button id="load" type="button">Đọc lại mock</button>
      <button id="reset" type="button">Xóa đúng khóa đang chọn</button>
    </form>
    <p id="message" role="status" aria-live="polite" aria-atomic="true"></p>
    <h2>Trạng thái tính năng</h2>
    <pre id="summary"></pre>
    <button id="test" type="button">Chạy kiểm thử mô hình</button>
    <pre id="test-output" aria-live="polite"></pre>
  </main>
  <script>
  "use strict";

  // Các hằng này chỉ thuộc tính năng học tập, không chứa dữ liệu riêng tư.
  const KEYS = Object.freeze({
    local: "jsbp:storage-002:local:v1",
    session: "jsbp:storage-002:session:v1"
  });
  const DEFAULTS = Object.freeze({
    theme: "light", density: "comfortable"
  });
  const MAX_RECORD_UNITS = 512;

  function defaults() {
    return { ...DEFAULTS };
  }

  function isRecord(value) {
    return value !== null && typeof value === "object"
      && !Array.isArray(value);
  }

  function exactKeys(value, names) {
    return isRecord(value)
      && Object.keys(value).length === names.length
      && names.every(name => Object.hasOwn(value, name));
  }

  function validPreference(value) {
    return exactKeys(value, ["theme", "density"])
      && ["light", "dark"].includes(value.theme)
      && ["comfortable", "compact"].includes(value.density);
  }

  function decodeRecord(raw) {
    if (raw === null) {
      return { ok: true, code: "MISSING", value: defaults() };
    }
    if (typeof raw !== "string") {
      return { ok: false, code: "BAD_RECORD", value: defaults() };
    }
    if (raw.length > MAX_RECORD_UNITS) {
      return { ok: false, code: "TOO_LARGE", value: defaults() };
    }
    let record;
    try {
      record = JSON.parse(raw);
    } catch {
      return { ok: false, code: "BAD_JSON", value: defaults() };
    }
    if (!exactKeys(record, ["version", "theme", "density"])) {
      return { ok: false, code: "BAD_RECORD", value: defaults() };
    }
    if (record.version !== 1) {
      return { ok: false, code: "UNSUPPORTED_VERSION", value: defaults() };
    }
    const value = { theme: record.theme, density: record.density };
    if (!validPreference(value)) {
      return { ok: false, code: "BAD_RECORD", value: defaults() };
    }
    return { ok: true, code: "LOADED", value };
  }

  function errorCode(error) {
    if (error?.name === "SecurityError") return "UNAVAILABLE";
    if (error?.name === "QuotaExceededError") return "QUOTA";
    return "STORAGE_ERROR";
  }

  // Provider là hàm, không phải giá trị kho đã lấy sẵn ngoài try/catch.
  function createPreferenceStore(scope, getArea) {
    if (!Object.hasOwn(KEYS, scope) || typeof getArea !== "function") {
      throw new TypeError("Cấu hình store không hợp lệ");
    }
    const key = KEYS[scope];
    return Object.freeze({
      read() {
        try {
          return decodeRecord(getArea().getItem(key));
        } catch (error) {
          return { ok: false, code: errorCode(error), value: defaults() };
        }
      },
      save(value) {
        if (!validPreference(value)) {
          return { ok: false, code: "INVALID_INPUT" };
        }
        const clean = { theme: value.theme, density: value.density };
        const text = JSON.stringify({ version: 1, ...clean });
        try {
          getArea().setItem(key, text);
          return { ok: true, code: "SAVED", value: clean };
        } catch (error) {
          return { ok: false, code: errorCode(error) };
        }
      },
      reset() {
        try {
          getArea().removeItem(key);
          return { ok: true, code: "RESET", value: defaults() };
        } catch (error) {
          return { ok: false, code: errorCode(error) };
        }
      }
    });
  }

  // Đây chỉ là một tập con dùng kiểm thử, không phải polyfill Storage.
  // Ngân sách tính bằng tổng String.length của key + value trong Map.
  function createMemoryArea({ seed = [], maxUnits = 1024, fail = {} } = {}) {
    const map = new Map(seed);
    const calls = { get: 0, set: 0, remove: 0 };
    function raise(name) {
      const error = new Error("Lỗi storage mô phỏng");
      error.name = name;
      throw error;
    }
    function sizeOf(candidate) {
      let units = 0;
      for (const [key, value] of candidate) units += key.length + value.length;
      return units;
    }
    if (!Number.isInteger(maxUnits) || maxUnits < 0
        || [...map].some(([k, v]) => typeof k !== "string" || typeof v !== "string")
        || sizeOf(map) > maxUnits) {
      throw new TypeError("Fixture kho không hợp lệ");
    }
    const storage = Object.freeze({
      getItem(key) {
        calls.get += 1;
        if (fail.get) raise(fail.get);
        const textKey = String(key);
        return map.has(textKey) ? map.get(textKey) : null;
      },
      setItem(key, value) {
        calls.set += 1;
        if (fail.set) raise(fail.set);
        const textKey = String(key);
        const textValue = String(value);
        const candidate = new Map(map);
        candidate.set(textKey, textValue);
        if (sizeOf(candidate) > maxUnits) raise("QuotaExceededError");
        // Chỉ cập nhật sau khi kiểm tra, không xóa giá trị cũ trước.
        map.set(textKey, textValue);
      },
      removeItem(key) {
        calls.remove += 1;
        if (fail.remove) raise(fail.remove);
        map.delete(String(key));
      }
    });
    return { storage, calls };
  }

  function runModelTests() {
    let count = 0;
    const labels = [];
    function check(condition, label) {
      if (!condition) throw new Error("FAIL: " + label);
      count += 1;
      labels.push(label);
    }
    const pref = { theme: "dark", density: "compact" };
    const serialized = JSON.stringify({ version: 1, ...pref });
    const area = createMemoryArea();
    const store = createPreferenceStore("local", () => area.storage);
    check(store.read().code === "MISSING", "missing is not broken JSON");
    check(store.read().value.theme === "light", "missing uses default");
    check(store.save(pref).ok, "save valid preference");
    check(store.read().code === "LOADED", "read saved record");
    check(store.read().value.density === "compact", "density round trip");
    check(area.storage.getItem(KEYS.local) === serialized, "versioned JSON");
    const loaded = store.read();
    loaded.value.theme = "light";
    check(store.read().value.theme === "dark", "returned object is detached");
    const before = area.calls.set;
    check(store.save({ ...pref, extra: true }).code === "INVALID_INPUT",
      "reject extra input field");
    check(area.calls.set === before, "invalid input does not call setItem");
    check(store.save({ theme: "blue", density: "compact" }).ok === false,
      "reject unknown theme");
    check(decodeRecord("").code === "BAD_JSON", "empty differs from missing");
    check(decodeRecord("null").code === "BAD_RECORD", "null JSON rejected");
    check(decodeRecord("[]").code === "BAD_RECORD", "array JSON rejected");
    check(decodeRecord('{"version":1}').code === "BAD_RECORD", "missing fields");
    check(decodeRecord('{"version":2,"theme":"dark","density":"compact"}')
      .code === "UNSUPPORTED_VERSION", "unknown version");
    check(decodeRecord('{"version":1,"theme":"dark","density":"wide"}')
      .code === "BAD_RECORD", "unknown density");
    check(decodeRecord(" ".repeat(513)).code === "TOO_LARGE", "bound before parse");
    check(decodeRecord(" ".repeat(512)).code === "BAD_JSON", "bound is inclusive");
    check(decodeRecord(7).code === "BAD_RECORD", "non-string mock result");
    const broken = createMemoryArea({ seed: [[KEYS.local, "{"]] });
    const brokenStore = createPreferenceStore("local", () => broken.storage);
    check(brokenStore.read().code === "BAD_JSON", "corrupt record fallback");
    check(broken.calls.remove === 0 && broken.calls.set === 0,
      "read never repairs storage silently");
    const denied = () => {
      const error = new Error("Không đưa thông báo này ra UI");
      error.name = "SecurityError";
      throw error;
    };
    const deniedStore = createPreferenceStore("local", denied);
    check(deniedStore.read().code === "UNAVAILABLE", "catch provider read error");
    check(deniedStore.save(pref).code === "UNAVAILABLE", "catch provider write error");
    check(deniedStore.reset().code === "UNAVAILABLE", "catch provider remove error");
    const noRead = createMemoryArea({ fail: { get: "SecurityError" } });
    check(createPreferenceStore("local", () => noRead.storage).read()
      .code === "UNAVAILABLE", "catch getItem error");
    const noWrite = createMemoryArea({ fail: { set: "QuotaExceededError" } });
    check(createPreferenceStore("local", () => noWrite.storage).save(pref)
      .code === "QUOTA", "classify write quota error");
    const noRemove = createMemoryArea({ fail: { remove: "Error" } });
    check(createPreferenceStore("local", () => noRemove.storage).reset()
      .code === "STORAGE_ERROR", "catch remove error");
    const small = createMemoryArea({ seed: [[KEYS.local, "old"]], maxUnits: 40 });
    const smallStore = createPreferenceStore("local", () => small.storage);
    check(smallStore.save(pref).code === "QUOTA", "mock quota rejects new record");
    check(small.storage.getItem(KEYS.local) === "old", "quota keeps old value");
    area.storage.setItem("fixture:neighbor", "fictional-only");
    check(store.reset().ok, "reset own key");
    check(store.read().code === "MISSING", "own key absent after reset");
    check(area.storage.getItem("fixture:neighbor") === "fictional-only",
      "reset preserves unrelated synthetic key");
    check(store.reset().ok, "repeat reset succeeds");
    const local = createMemoryArea();
    const session = createMemoryArea();
    const localStore = createPreferenceStore("local", () => local.storage);
    const sessionStore = createPreferenceStore("session", () => session.storage);
    localStore.save(pref);
    check(sessionStore.read().code === "MISSING", "two mock areas independent");
    sessionStore.save({ theme: "light", density: "compact" });
    sessionStore.reset();
    check(localStore.read().value.theme === "dark", "session reset preserves local");
    let badConfig = false;
    try { createPreferenceStore("other", () => area.storage); }
    catch (error) { badConfig = error instanceof TypeError; }
    check(badConfig, "unknown scope rejected");
    return { count, labels };
  }

  // Hai kho mới, chỉ tồn tại trong lần chạy tài liệu HTML này.
  const demoAreas = {
    local: createMemoryArea(), session: createMemoryArea()
  };
  const stores = Object.fromEntries(Object.keys(KEYS).map(scope => [
    scope, createPreferenceStore(scope, () => demoAreas[scope].storage)
  ]));
  const ui = Object.fromEntries([
    "scope", "preferences", "theme", "density", "load", "reset",
    "message", "summary", "test", "test-output"
  ].map(id => [id, document.getElementById(id)]));
  const MESSAGES = Object.freeze({
    MISSING: "Mock chưa có bản ghi. Đang dùng mặc định.",
    LOADED: "Đã đọc bản ghi hợp lệ từ mock.",
    SAVED: "Đã ghi vào mock bộ nhớ; không phải lưu bền trình duyệt.",
    RESET: "Đã xóa đúng khóa ở mock đang chọn. Đang dùng mặc định.",
    BAD_JSON: "Bản ghi mock không phải JSON đúng. Đang dùng mặc định.",
    BAD_RECORD: "Bản ghi mock sai cấu trúc. Đang dùng mặc định.",
    TOO_LARGE: "Bản ghi vượt giới hạn của bài. Đang dùng mặc định.",
    UNSUPPORTED_VERSION: "Phiên bản bản ghi chưa được hỗ trợ. Dùng mặc định.",
    INVALID_INPUT: "Tùy chọn không hợp lệ. Chưa lưu.",
    UNAVAILABLE: "Không truy cập được kho. Thao tác chưa được xác nhận.",
    QUOTA: "Kho từ chối ghi. Chưa lưu tùy chọn mới.",
    STORAGE_ERROR: "Thao tác kho gặp lỗi. Chưa xác nhận thay đổi."
  });
  function readForm() {
    return { theme: ui.theme.value, density: ui.density.value };
  }
  function fillForm(value) {
    ui.theme.value = value.theme;
    ui.density.value = value.density;
  }
  function announce(result) {
    ui.message.textContent = MESSAGES[result.code] ?? "Thao tác chưa được hỗ trợ.";
    ui.summary.textContent = JSON.stringify({
      mode: ui.scope.value, lastOperation: result.code,
      form: readForm(), nativeStorageUsed: false
    }, null, 2);
  }
  function loadSelected() {
    const result = stores[ui.scope.value].read();
    fillForm(result.value);
    announce(result);
  }
  ui.preferences.addEventListener("submit", event => {
    event.preventDefault();
    announce(stores[ui.scope.value].save(readForm()));
  });
  ui.load.addEventListener("click", loadSelected);
  ui.scope.addEventListener("change", loadSelected);
  ui.reset.addEventListener("click", () => {
    const result = stores[ui.scope.value].reset();
    if (result.ok) fillForm(result.value);
    announce(result);
  });
  ui.test.addEventListener("click", () => {
    try {
      const result = runModelTests();
      ui["test-output"].textContent = "PASS " + result.count
        + " kiểm tra logic với mock. Không xác nhận hành vi trình duyệt thật.";
    } catch {
      ui["test-output"].textContent = "FAIL. Kiểm tra lại bản sao mã nguồn.";
    }
  });
  loadSelected();
  </script>
</body>
</html>
```

### 4.3. Dấu hiệu chạy đúng

- Khởi đầu có thông báo `MISSING`, biểu mẫu `light / comfortable`.
- Lưu `dark / compact` ở `local`, đọc lại vẫn được `dark / compact`.
- Chuyển sang `session` chưa lưu sẽ nhận mặc định của kho đó.
- Reset ở `session` không đổi bản ghi `local`.
- Nút kiểm thử báo **PASS 36** nếu sao chép nguyên mã.
- Không có lời nhắn nào tuyên bố dữ liệu được lưu qua đóng/mở trình duyệt.

Phần `summary` phản ánh biểu mẫu ở thời điểm thao tác gần nhất. Khi đổi lựa chọn nhưng chưa bấm nút, đây không phải màn hình giám sát liên tục. Nó cũng không phải ảnh chụp toàn bộ storage.

### 4.4. Ba quyết định thiết kế và đường ngoại lệ

1. **Tách nơi lưu khỏi bản ghi:** provider được tiêm vào để cùng một store làm việc với đúng vùng được chọn, trong khi hai mock mới bảo đảm ca kiểm thử không phụ thuộc trạng thái máy. Kiểm thử tách vùng không chứng minh vòng đời tab thật; nó chứng minh ứng dụng không tự dùng chung một Map ngoài ý muốn.
2. **Đầu ra đọc luôn dùng được, trạng thái vẫn trung thực:** giá trị mặc định giúp biểu mẫu tiếp tục hoạt động, còn mã MISSING, BAD_JSON và UNAVAILABLE giữ ba nguyên nhân khác nhau. Khi JSON hỏng, nhánh đọc không sửa kho; khi provider lỗi, UI không tuyên bố rằng khóa chưa từng tồn tại.
3. **Lệnh thay đổi có phạm vi và điểm xác nhận:** lưu chỉ dựng record từ hai enum, reset chỉ bỏ khóa sở hữu, thông báo thành công chỉ xuất hiện sau kết quả ok. Ca quota mô phỏng giữ chuỗi cũ; ca reset lỗi giữ biểu mẫu, thay vì che lỗi bằng một lần xóa rộng hơn.

Đầu-cuối của kịch bản là chọn chế độ, nhập hai enum, thực hiện lệnh rồi đọc lại kết quả ở chế độ đó. Ngoại lệ không phải một trang lỗi riêng: biểu mẫu vẫn có giá trị dùng được, còn thông báo cho biết lần thao tác nào chưa được xác nhận. Đây là hợp đồng sản phẩm của demo, không phải bảo đảm về độ bền đĩa hoặc phiên trình duyệt.

## 5. Đọc sâu phần cốt lõi

### 5.1. Vì sao truyền hàm lấy kho?

Hợp đồng của `createPreferenceStore` là nhận một **hàm cung cấp kho**. Trong demo, hàm đó chỉ trả về mock mới tạo. Bởi lời gọi hàm nằm trong `try`, cả lỗi ở bước cung cấp kho lẫn lỗi phương thức đều có thể chuyển thành kết quả có kiểm soát.

Nếu truyền sẵn một biểu thức lấy kho thật từ ngoài hàm, lỗi có thể xảy ra trước khi store tồn tại. Điều này thường bị bỏ qua khi người viết chỉ bọc riêng `setItem`. Bài không cung cấp nút chuyển sang kho thật: việc tích hợp phải là một quyết định riêng cho môi trường thử nghiệm sạch, dữ liệu được phép và nhu cầu thực tế.

Hàm cung cấp không có nhiệm vụ kiểm tra quyền bằng cách dò tất cả khóa. Nó chỉ giao đối tượng mà ứng dụng đã chọn. Hai trách nhiệm được tách: **nơi lưu** do bên lắp ghép quyết định; **đọc/ghi bản ghi nào** do store giới hạn.

### 5.2. Đọc không phải thao tác sửa

Theo thứ tự của `decodeRecord`:

1. `null` tạo `MISSING`, không tạo lỗi.
2. Kiểu ngoài hợp đồng bị đánh dấu `BAD_RECORD`.
3. Chuỗi vượt giới hạn bài học bị chặn trước khi parse.
4. Lỗi cú pháp tạo `BAD_JSON`.
5. Sai tập trường tạo `BAD_RECORD`.
6. Phiên bản không hỗ trợ tạo `UNSUPPORTED_VERSION`.
7. Enum không hợp lệ tạo `BAD_RECORD`.
8. Chỉ khi qua mọi bước mới trả `LOADED`.

Đây là phân loại cho ứng dụng mẫu, không phải các tên ngoại lệ chuẩn của Storage. Đặc biệt, `TOO_LARGE` không có nghĩa thiết bị hết dung lượng; nó chỉ nói bản ghi đọc vào vượt hợp đồng 512 đơn vị của bài.

Với một bản ghi không hỗ trợ, mặc định là cách phục hồi giao diện. Xóa ngay sẽ là một thao tác khác, có thể làm mất dữ liệu mà phiên bản mới hiểu được. Vì thế `read()` không tự gọi `removeItem` hay `setItem`.

### 5.3. Vì sao kiểm tra enum cả khi đọc lẫn khi lưu?

Đường lưu nhận dữ liệu từ biểu mẫu đang điều khiển. Đường đọc nhận dữ liệu có thể do phiên bản cũ ghi trước đó. Không thể coi hai đường có cùng bảo đảm.

Ở đường lưu, `validPreference` cũng từ chối trường thừa để tránh vô tình mở rộng dữ liệu. Store dựng lại object nhỏ `clean`, sau đó mới mã hóa. Không stringify nguyên một object giao diện có thể chứa trường ngoài ý muốn.

Ở đường đọc, `JSON.parse` có thể cho ra `null`, array hoặc object khác hẳn. Hàm `exactKeys` không chỉ hỏi “có object không”, mà kiểm tra tập khóa đúng cho schema. `record.version === 1` là so sánh nghiêm ngặt; chuỗi `"1"` không được coi là số `1`.

Các kiểm tra này phục vụ dữ liệu JSON nhỏ của bài. Chúng không phải bộ xử lý tổng quát cho mọi object JavaScript tùy ý có getter, proxy hay phương thức riêng. Đầu vào lập trình của `save` trong tình huống này luôn là object thuần gồm hai chuỗi do ứng dụng tạo.

### 5.4. Lưu thành công có phạm vi nào?

`SAVED` nghĩa là lời gọi `setItem` vừa trả về bình thường. Nó không chứng minh dữ liệu:

- Đã được sao lưu hay đồng bộ sang thiết bị khác.
- Sẽ tồn tại mãi sau khi người dùng xóa dữ liệu trang.
- Chưa bị một tab khác thay đổi ngay sau đó.
- Có giá trị tương đương một giao dịch nghiệp vụ trên máy chủ.

Trong mock, `setItem` kiểm tra ứng viên trước khi cập nhật `Map`; kiểm thử xác nhận ghi vượt ngân sách không phá chuỗi cũ. Không suy từ đó ra kết quả đo hạn mức thật, cơ chế ghi đĩa hay khả năng phục hồi sau sự cố của trình duyệt.

Thông báo lưu thất bại không tự đổi biểu mẫu. Người dùng vẫn nhìn thấy lựa chọn mình vừa nhập, nhưng cần biết nó chưa được lưu. Đừng lặng lẽ cập nhật nhãn thành “Đã lưu” chỉ vì giao diện đã đổi.

### 5.5. Reset theo chủ quyền của tính năng

Store biết chính xác một khóa nên chỉ xóa khóa đó. Không liệt kê kho, không đoán tiền tố của tính năng khác và không gọi `clear()` toàn vùng.

Reset lần hai vẫn thành công trong mock vì khóa đã vắng. Nếu lệnh xóa lỗi, UI giữ nguyên giá trị biểu mẫu và báo chưa xác nhận thay đổi. “Đã xóa đúng khóa” không phải tuyên bố xóa tất cả bản sao trên mọi tab, bộ nhớ, bản sao lưu hay máy khác.

Nếu phiên bản tương lai thêm khóa thứ hai, trước hết phải có danh sách sở hữu rõ ràng và hợp đồng reset mới. Đừng giải quyết bằng cách xóa mọi thứ để “chắc sạch”.

## 6. Bảng tình huống để tự đối chiếu

Tất cả chuỗi trong bảng đều là fixture cố định, không lấy từ máy người học:

| Đầu vào hoặc thao tác | Kết quả mong đợi | Kho có bị đổi không? |
| --- | --- | --- |
| Chưa có khóa | `MISSING`, mặc định | Không |
| Chuỗi rỗng | `BAD_JSON`, mặc định | Không |
| Chuỗi `null` | `BAD_RECORD`, mặc định | Không |
| Chuỗi `[]` | `BAD_RECORD`, mặc định | Không |
| JSON thiếu `density` | `BAD_RECORD`, mặc định | Không |
| Đủ trường nhưng `version: 2` | `UNSUPPORTED_VERSION`, mặc định | Không |
| `version: 1`, hai enum đúng | `LOADED`, giá trị được kiểm tra | Không |
| 513 dấu cách | `TOO_LARGE`, mặc định | Không |
| Lưu object có trường thừa | `INVALID_INPUT` | Không gọi `setItem` |
| Provider ném lỗi tên `SecurityError` | `UNAVAILABLE` | Không xác nhận được thao tác |
| Mock từ chối ghi vì ngân sách | `QUOTA` | Giữ chuỗi trước lần ghi |
| Reset một khóa đang có | `RESET`, mặc định | Chỉ bỏ khóa đó |

Vì quy tắc kiểm tra có thứ tự, JSON với phiên bản lạ nhưng đồng thời thiếu trường được nhận `BAD_RECORD` trước. Đây không phải mâu thuẫn: mã lỗi mô tả cổng kiểm tra đầu tiên không đạt.

## 7. Đồng bộ nhiều nơi, hiệu năng và quyền riêng tư

### 7.1. Không dùng storage làm bộ đếm giao dịch

Giả sử hai tab đều đọc một bộ đếm là 4. Cả hai tự tăng thành 5 rồi ghi lại. Chuỗi kết quả có thể là 5, không phải 6. Đọc, sửa, ghi gồm nhiều bước không tự thành một giao dịch có khóa chung. HTML lưu ý tác giả không nên giả định có cơ chế khóa cho trạng thái dùng chung. Xem [phần giới thiệu Web Storage](https://html.spec.whatwg.org/multipage/webstorage.html#introduction-16).

Tùy chọn hiển thị nhỏ có thể chấp nhận chính sách “giá trị ghi sau cùng đang quan sát được”. Số dư, thứ tự đơn hàng hoặc cấp số duy nhất thì không nên dựa vào chính sách đó. Bài chỉ lưu tùy chọn độc lập, không thực hiện bộ đếm liên tab.

### 7.2. Sự kiện storage không thay thế cập nhật tại chỗ

Trong trình duyệt, thay đổi có thể thông báo tới tài liệu khác đủ điều kiện bằng sự kiện `storage`; cửa sổ thực hiện thay đổi không nhận thông báo cho chính thay đổi đó. Phạm vi `sessionStorage` còn bị giới hạn trong tab cấp cao tương ứng. Giá trị không đổi không tạo một lần broadcast mới. Xem [thuật toán Storage trong HTML](https://html.spec.whatwg.org/multipage/webstorage.html#the-storage-interface).

Demo không phát sinh hay giả lập sự kiện này. Nó cập nhật UI trực tiếp từ kết quả lệnh. Nếu xây lớp liên tab sau này, cần hợp đồng riêng cho thông báo, dữ liệu không hợp lệ và biểu mẫu đang sửa dở. Đừng để sự kiện bên ngoài âm thầm ghi đè việc người dùng chưa lưu.

### 7.3. Ngân sách nhỏ và thao tác rõ ràng

Bài chỉ lưu JSON vài trường, một lần theo nút bấm. Đây là lựa chọn thiết kế để không biến đường nhập liệu thành chuỗi công việc đồng bộ liên tục.

Với một ứng dụng khác có nhiều dữ liệu, nên đánh giá mô hình bất đồng bộ như IndexedDB và yêu cầu truy vấn/giao dịch cụ thể, thay vì chia hàng nghìn bản ghi vào vô số khóa Storage. Không chuyển mọi vấn đề hiệu năng thành một vòng thử quota.

Không báo “còn bao nhiêu byte localStorage” bằng hiệu `quota - usage` từ một API ước tính tổng quát: đó không phải xác nhận chắc chắn lần ghi của một cơ chế cụ thể. Vẫn phải xử lý lỗi tại nơi thao tác. Xem [Storage Standard: usage and quota](https://storage.spec.whatwg.org/#usage-and-quota).

### 7.4. Riêng tư là quyết định dữ liệu, không phải tên API

Giới hạn dữ liệu trong tình huống này là quyết định của sản phẩm: chỉ hai enum, không có chuỗi tự do. Không đặt mật khẩu, token đăng nhập, khóa API hoặc thông tin riêng tư vào các ví dụ. `sessionStorage` không biến nội dung thành bí mật trước JavaScript cùng origin.

Đối với máy dùng chung, một tùy chọn còn sót lại vẫn có thể làm người dùng bất ngờ. Chỉ lưu khi thật sự cần, nói rõ hành vi và cung cấp thao tác xóa có phạm vi. Không tái tạo dữ liệu sau khi người dùng đã xóa, không chuyển nó sang kênh khác để tránh chính sách trình duyệt. Xem [WHATWG HTML: privacy](https://html.spec.whatwg.org/multipage/webstorage.html#privacy).

## Lỗi thường gặp và cách sửa

| Lỗi | Vì sao sai trong tình huống này | Cách sửa cụ thể |
| --- | --- | --- |
| Dùng `if (!raw)` cho mọi trường hợp | Trộn không có khóa với có chuỗi rỗng | Kiểm tra `raw === null` trước parse |
| Ghi object trực tiếp rồi mong đọc lại object | Không có hợp đồng định dạng rõ | Dựng record JSON có `version` |
| Parse thành công là dùng ngay | JSON đúng chưa chứng minh enum đúng | Kiểm tra tập trường, phiên bản và giá trị |
| Chỉ catch quanh `setItem` | Có thể lỗi trước khi tới phương thức | Lấy kho qua provider bên trong `try` |
| Mỗi lần đọc hỏng đều tự xóa | Đọc trở thành thao tác phá dữ liệu | Fallback có thông báo; reset là lệnh riêng |
| Reset bằng `clear()` | Có thể ảnh hưởng tính năng cùng vùng | `removeItem` đúng khóa sở hữu |
| Lỗi ghi nhưng vẫn hiện “Đã lưu” | UI đưa ra bảo đảm không có thật | Chỉ xác nhận sau kết quả `ok: true` |
| Dùng mock để khẳng định browser quota | Mock có quy tắc riêng, không phải engine | Ghi rõ bằng chứng logic và phần chưa thử |
| Gọi lưu trên từng phím cho object lớn | Tăng công việc đồng bộ không cần thiết | Giữ bản nháp trong RAM; lưu theo hành động rõ |
| Coi sessionStorage là máy chủ phiên | Nhầm vòng đời trang với xác thực | Để xác thực và nghiệp vụ ở cơ chế phù hợp |

## Bài thực hành

Chỉ chạy lời giải trong bản sao demo học tập. Các mock ở bài tập đều được tạo mới. Không thay provider bằng kho trình duyệt thật.

### Bài 1. Phân biệt không có khóa và chuỗi hỏng

**Đề bài:** viết `inspectFixedFixtures()` cho bốn fixture: `null`, chuỗi rỗng, JSON `null`, JSON hợp lệ của theme tối. Trả danh sách mã kết quả và chứng minh chỉ fixture cuối có giá trị `dark`.

**Tiêu chí đạt:** không parse trực tiếp ngoài `decodeRecord`, không chạm `demoAreas`.

<details>
<summary>Lời giải và phép tự kiểm tra</summary>

```js
function inspectFixedFixtures() {
  const fixtures = [
    null,
    "",
    "null",
    '{"version":1,"theme":"dark","density":"compact"}'
  ];
  return fixtures.map(raw => decodeRecord(raw));
}
function testExercise1() {
  const rows = inspectFixedFixtures();
  const codes = rows.map(row => row.code).join(",");
  if (codes !== "MISSING,BAD_JSON,BAD_RECORD,LOADED") {
    throw new Error("Sai phân loại fixture");
  }
  if (rows.filter(row => row.value.theme === "dark").length !== 1) {
    throw new Error("Giá trị không hợp lệ đã đi qua");
  }
  return "PASS exercise 1";
}
```

Gọi `testExercise1()` sau các hàm cốt lõi của demo. Không có thay đổi storage nào.

</details>

### Bài 2. Reset có phạm vi

**Đề bài:** tạo một mock chứa khóa của bài và một khóa láng giềng giả định `fixture:neighbor`. Reset store `local`; kiểm tra khóa bài vắng nhưng khóa láng giềng còn nguyên. Không triển khai `clear()`.

**Tiêu chí đạt:** dùng đúng một lệnh `removeItem`; không quét hay sao chép toàn bộ kho.

<details>
<summary>Lời giải và phép tự kiểm tra</summary>

```js
function testExercise2() {
  const area = createMemoryArea({ seed: [
    [KEYS.local, '{"version":1,"theme":"dark","density":"compact"}'],
    ["fixture:neighbor", "fictional-only"]
  ] });
  const store = createPreferenceStore("local", () => area.storage);
  const result = store.reset();
  if (!result.ok || area.calls.remove !== 1) {
    throw new Error("Reset chưa đúng một thao tác");
  }
  if (area.storage.getItem(KEYS.local) !== null) {
    throw new Error("Khóa tính năng vẫn còn");
  }
  if (area.storage.getItem("fixture:neighbor") !== "fictional-only") {
    throw new Error("Đã ảnh hưởng khóa fixture khác");
  }
  return "PASS exercise 2";
}
```

Khóa láng giềng chỉ là chuỗi tự tạo trong mock. Lời giải không đọc dữ liệu tính năng khác của một website thật.

</details>

### Bài 3. Ghi thất bại không phá giá trị cũ

**Đề bài:** dùng mock có chuỗi cũ `old` tại khóa `local`, ngân sách 40 đơn vị. Thử lưu bản ghi hợp lệ mới. Chứng minh kết quả là `QUOTA`, đồng thời chuỗi cũ còn nguyên. Tách rõ lỗi dung lượng mô phỏng khỏi lỗi JSON khi đọc chuỗi cũ.

**Tiêu chí đạt:** không tăng quota, không xóa dữ liệu để ép ghi thành công, không lặp lại vô hạn.

<details>
<summary>Lời giải và phép tự kiểm tra</summary>

```js
function testExercise3() {
  const area = createMemoryArea({
    seed: [[KEYS.local, "old"]], maxUnits: 40
  });
  const store = createPreferenceStore("local", () => area.storage);
  const result = store.save({ theme: "dark", density: "compact" });
  if (result.ok || result.code !== "QUOTA") {
    throw new Error("Phải báo chưa lưu do quota mô phỏng");
  }
  if (area.storage.getItem(KEYS.local) !== "old") {
    throw new Error("Lần ghi lỗi đã làm mất chuỗi cũ");
  }
  if (store.read().code !== "BAD_JSON") {
    throw new Error("Chuỗi cũ không phải bản ghi JSON hợp lệ");
  }
  return "PASS exercise 3";
}
```

Một kho có thể đồng thời chứa bản ghi hỏng và không nhận được bản ghi mới. Hai vấn đề cần mã kết quả riêng, không gộp thành “chưa từng lưu”.

</details>

### Bài 4. Khác nhau giữa lỗi provider và lỗi dữ liệu

**Đề bài:** tạo provider chỉ ném lỗi mô phỏng tên `SecurityError`. Gọi đọc, lưu, reset; cả ba phải trả `UNAVAILABLE`. Không được nhầm lỗi truy cập với `BAD_JSON` hoặc `MISSING`.

**Tiêu chí đạt:** không đưa thông báo lỗi gốc hoặc dữ liệu vào UI; không tìm cách truy cập kho khác thay thế.

<details>
<summary>Lời giải và phép tự kiểm tra</summary>

```js
function testExercise4() {
  let calls = 0;
  function deniedProvider() {
    calls += 1;
    const error = new Error("Thông báo nội bộ của fixture");
    error.name = "SecurityError";
    throw error;
  }
  const store = createPreferenceStore("session", deniedProvider);
  const results = [
    store.read(),
    store.save({ theme: "light", density: "compact" }),
    store.reset()
  ];
  if (calls !== 3 || !results.every(row => !row.ok
      && row.code === "UNAVAILABLE")) {
    throw new Error("Chưa xử lý đúng lỗi provider");
  }
  if (results[0].value.theme !== "light") {
    throw new Error("Đọc thất bại vẫn cần mặc định dùng được");
  }
  return "PASS exercise 4";
}
```

Lỗi do fixture tự tạo chỉ phục vụ kiểm thử nhánh điều khiển. Nó không chứng minh trình duyệt nào sẽ từ chối thao tác trong một cấu hình cụ thể.

</details>

### Bài 5. Hai kho độc lập và đối tượng trả về độc lập

**Đề bài:** tạo hai mock; lưu `dark / compact` ở `local`, `light / compact` ở `session`. Sửa object do `read()` trả về rồi reset `session`. Xác nhận `local` vẫn là `dark / compact` và `session` trở về `MISSING`.

**Tiêu chí đạt:** không dùng chung một `Map` cho hai vùng, không coi object kết quả là tham chiếu trực tiếp vào bản ghi.

<details>
<summary>Lời giải và phép tự kiểm tra</summary>

```js
function testExercise5() {
  const left = createMemoryArea();
  const right = createMemoryArea();
  const local = createPreferenceStore("local", () => left.storage);
  const session = createPreferenceStore("session", () => right.storage);
  const a = local.save({ theme: "dark", density: "compact" });
  const b = session.save({ theme: "light", density: "compact" });
  if (!a.ok || !b.ok) throw new Error("Fixture chưa được lưu");
  const snapshot = local.read();
  snapshot.value.theme = "light";
  session.reset();
  const reread = local.read();
  if (reread.value.theme !== "dark" || reread.value.density !== "compact") {
    throw new Error("Kho local đã bị đổi ngoài ý muốn");
  }
  if (session.read().code !== "MISSING") {
    throw new Error("Kho session chưa reset");
  }
  return "PASS exercise 5";
}
```

Sự độc lập ở đây là thuộc tính của hai mock được lắp ghép. Vòng đời thật của tab và dữ liệu lưu bền cần được xác minh riêng trên môi trường trình duyệt phù hợp.

</details>

## 8. Cách kiểm thử đúng phạm vi

### 8.1. Kiểm thử logic có thể lặp lại

Nút kiểm thử mô hình chạy 36 phép kiểm tra trong `runModelTests`. Các lời giải có hàm tự kiểm tra riêng. Dữ kiện đều cố định, không dùng đồng hồ, không chờ mạng và không đọc trạng thái máy.

Ngoài kết quả PASS, hãy xem điều kiện mà mỗi kiểm tra thực sự xác nhận: default, schema, nhánh lỗi, khóa sở hữu, hoặc hai vùng mock tách biệt. Tên phép kiểm tra là mô tả hợp đồng, không phải chứng nhận nền tảng.

Nếu chạy trong Node, chỉ có thể coi đó là kiểm thử JavaScript của mô hình. Node không tự tạo một tab HTML hay tái hiện quota của browser. Một DOM shim kiểm tra được việc gắn handler và cập nhật chuỗi, không xác nhận bố cục, bàn phím hoặc trình đọc màn hình.

Trong lượt rà soát độc lập, mã được chạy trên Node 24 với 36 assertion công bố, 110 assertion bổ sung cho codec, tổ hợp enum, provider lỗi và phạm vi reset; cả năm lời giải tự kiểm tra đều qua. Một DOM shim kiểm tra thêm 15 điều kiện về handler, thông báo, đổi chế độ và giữ dữ liệu demo khi chạy test. Sáu đơn vị JavaScript/script parse hợp lệ và JSON mẫu parse hợp lệ; trap không ghi nhận lần gọi primitive mạng hoặc đọc thuộc tính storage thật. Đây là bằng chứng mô hình, không phải kết quả browser, persistence, quota, storage-event, bàn phím hoặc AT.

### 8.2. Kiểm tra thủ công trên chính demo

- Dùng chuỗi thao tác ở mục 4.1; đối chiếu thông báo với trạng thái biểu mẫu.
- Lưu ở hai chế độ khác nhau rồi reset một chế độ.
- Thử bấm nút kiểm thử sau khi có dữ liệu demo; dữ liệu demo phải không bị đổi.
- Reload trang để nhận biết rõ mock chỉ nằm trong RAM.
- Kiểm tra tab bàn phím và thông báo trợ năng nếu có môi trường phù hợp; không mặc định cho là đạt chỉ vì HTML có `label` và `role="status"`.

### 8.3. Những điều bài này không xác nhận

Demo và kiểm thử mô hình **không kiểm chứng**:

- Persistence qua khởi động lại trình duyệt, vòng đời tab và khôi phục phiên thật.
- Storage event giữa tài liệu thật, origin hoặc phân vùng trong iframe thật.
- Hạn mức, eviction, dung lượng đĩa hoặc chính sách chế độ riêng tư của browser.
- Tính nguyên tử xuyên nhiều khóa, nhiều tab hoặc khả năng phục hồi sau sự cố.
- Render CSS, tương tác bàn phím, trình đọc màn hình và hiệu năng native.

Không cần tiến hành các kiểm tra này bằng cách đọc phiên thật hoặc dò dữ liệu người dùng. Nếu sản phẩm cần xác minh, phải lập kế hoạch riêng với origin thử nghiệm, dữ liệu giả định, sự cho phép phù hợp và tiêu chí rõ ràng.

## Câu hỏi tự kiểm tra

1. Vì sao `null` từ `getItem` khác chuỗi `"null"`?
2. Vì sao hàm cung cấp kho được gọi bên trong `try`?
3. JSON hợp lệ đã đủ điều kiện điền vào UI chưa?
4. Tại sao reset bài này không dùng `clear()`?
5. Lưu thành công ở thời điểm hiện tại có bảo đảm dữ liệu còn mãi không?
6. Có thể dùng kết quả PASS của mock để khẳng định quota hoặc session lifetime thật không?

<details>
<summary>Gợi ý đối chiếu</summary>

1. `null` là dấu hiệu không có khóa; `"null"` là một chuỗi có mặt và parse thành giá trị không đúng schema.
2. Để lỗi ở bước lấy kho cũng chuyển thành kết quả kiểm soát được, không thoát ra trước lớp xử lý.
3. Chưa; cần schema, phiên bản và enum phù hợp. UI chỉ nhận dữ liệu đã kiểm tra hoặc mặc định.
4. Tính năng chỉ sở hữu một khóa; xóa toàn vùng có thể ảnh hưởng dữ liệu khác.
5. Không. Dữ liệu có thể bị đổi, xóa hoặc không còn truy cập được; thông báo phải có phạm vi.
6. Không. Mock xác minh logic riêng của ứng dụng, không xác minh hành vi engine, tab và chính sách trình duyệt.

</details>

## Checklist nghiệm thu

- [ ] Có lý do thật sự để dữ liệu cần sống lâu hơn trang hiện tại.
- [ ] Đã chọn vòng đời phù hợp giữa bộ nhớ, local và session.
- [ ] Không lưu bí mật, nội dung cá nhân hoặc mã định danh theo dõi trong ví dụ.
- [ ] Khóa có namespace và danh sách sở hữu rõ ràng.
- [ ] Phân biệt khóa vắng với chuỗi rỗng và dữ liệu hỏng.
- [ ] Kiểm tra schema sau parse, có chính sách cho phiên bản không hỗ trợ.
- [ ] Giới hạn kích thước bản ghi là hợp đồng ứng dụng, không giả làm quota trình duyệt.
- [ ] Bắt được lỗi cả khi lấy kho lẫn khi gọi phương thức.
- [ ] Không báo lưu thành công sau nhánh lỗi.
- [ ] Reset chỉ xóa khóa của tính năng và có thông báo khi thất bại.
- [ ] Kiểm thử offline không đọc kho thật, không gửi mạng.
- [ ] Báo cáo tách bằng chứng mock khỏi phần browser/keyboard/AT chưa thử.

## Tổng kết

Điểm quan trọng nhất không phải nhớ tên hai thuộc tính. Đó là thiết kế để **không lưu cũng không làm hỏng trải nghiệm**, và khi có lưu thì biết chính xác mình đã lưu gì, ở phạm vi nào, với mức bảo đảm nào.

## Tài liệu tham khảo

- [WHATWG HTML: Web storage và giao diện Storage](https://html.spec.whatwg.org/multipage/webstorage.html): nguồn chuẩn chính cho mô hình API.
- [WHATWG Storage: storage endpoints](https://storage.spec.whatwg.org/#storage-endpoints): hạ tầng và hạn mức khuyến nghị, không phải cam kết dung lượng của ứng dụng.
- [ECMAScript: JSON object](https://tc39.es/ecma262/multipage/structured-data.html#sec-json-object): cơ sở parse/stringify.
- [MDN: localStorage](https://developer.mozilla.org/en-US/docs/Web/API/Window/localStorage): tra cứu thuộc tính và giới hạn môi trường.
- [MDN: sessionStorage](https://developer.mozilla.org/en-US/docs/Web/API/Window/sessionStorage): tra cứu page session và quan hệ cửa sổ.
- [MDN: getItem](https://developer.mozilla.org/en-US/docs/Web/API/Storage/getItem): hợp đồng chuỗi hoặc `null`.
- [MDN: setItem](https://developer.mozilla.org/en-US/docs/Web/API/Storage/setItem): ghi giá trị và xử lý lỗi.
