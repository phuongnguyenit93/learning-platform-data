# Lưu trữ bền vững, thu hồi dữ liệu và chế độ duyệt riêng tư

> **Trọng tâm bài học:** Thiết kế ứng dụng vẫn trung thực và dùng được khi bản ghi cục bộ không còn, kể cả khi một lần kiểm tra trước đó từng báo persistent. **Nguyên tắc cốt lõi:** Tách bản nháp, kết quả ghi, trạng thái bảo vệ lưu trữ và bản sao phục hồi; không suy đoán chế độ duyệt của người dùng từ lỗi hoặc dung lượng.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt bốn câu hỏi: dữ liệu đang ở đâu, đã ghi xong chưa, có bảo vệ khỏi thu hồi tự động không, và có bản sao độc lập để phục hồi không.
2. Đọc kết quả boolean của `persisted()` và `persist()` đúng phạm vi, không biến một lời gọi thất bại thành chẩn đoán về người dùng.
3. Thiết kế đọc thiếu, đọc lỗi và ghi lỗi mà không làm mất bản nháp hoặc tự ghi đè dữ liệu chưa hiểu.
4. Đặt yêu cầu persistence sau một quyết định có giải thích, không gọi ngầm khi mở giao diện hay khi lưu.
5. Kiểm tra phục hồi có chủ đích, xóa đúng phạm vi và kết quả bất đồng bộ đến muộn bằng fixture nhỏ, hữu hạn.
6. Phân biệt bằng chứng của mô hình RAM với việc đã kiểm thử trình duyệt, độ bền đĩa, quyền native hoặc một bản sao lưu thật.

## 1. Một lần lưu thành công chưa trả lời đủ câu hỏi

Giả sử ứng dụng học tập cho người học ghi một dòng nhắc việc. Sau khi bấm lưu, giao diện hiện một dấu tích. Vài ngày sau, khi quay lại, dòng đó không xuất hiện. Nếu thiết kế chỉ có biến `saved = true`, bạn không biết nên hiển thị gì: tiếp tục dấu tích, báo rằng người học đã xóa, hay tự tạo lại nội dung từ một chỗ khác.

Vấn đề không nằm ở việc chọn một thông báo hay hơn. Mô hình trạng thái đang gộp các dữ kiện khác nhau:

| Dữ kiện | Câu hỏi chính xác | Ví dụ bằng chứng trong bài |
| --- | --- | --- |
| Bản nháp hiện tại | Người dùng đang nhìn và sửa giá trị nào? | Chuỗi trong controller |
| Bản ghi đã quan sát | Lần đọc gần nhất có bản ghi hợp lệ không? | Kết quả `load()` |
| Kết quả thao tác | Lần ghi được yêu cầu vừa rồi có thành công không? | `saveCode` của lần gọi |
| Trạng thái persistence | Lần kiểm tra/yêu cầu hiện tại xác nhận điều gì? | `persistent`, `not-confirmed`, `error` |
| Khả năng phục hồi | Có bản sao độc lập, đọc được và được phép dùng không? | Không được giả định từ bất kỳ cột nào trên |

Ví dụ xuyên suốt bài chỉ là một phòng thí nghiệm trong RAM. Nó không lưu lại khi tải lại trang, không xin quyền thật và không đọc dữ liệu trình duyệt. Chính giới hạn này giúp tập trung vào hợp đồng trạng thái trước khi gắn một adapter native.

**Đầu ra cần xây dựng:** giao diện cho phép chọn một ghi chú tổng hợp, đọc/lưu vào kho mô phỏng, kiểm tra hoặc yêu cầu persistence mô phỏng, tạo bản xem JSON, thử phục hồi và xóa đúng bản ghi của lab. Mỗi thông báo phải khớp với dữ kiện đang có.

**Không nằm trong bài:** dò cửa sổ riêng tư, đo dung lượng để phân loại người dùng, cố giữ dữ liệu sau khi họ xóa, làm đầy quota, truy cập tệp, gửi dữ liệu, hoặc triển khai đồng bộ máy chủ.

## 2. Các điểm chuẩn cần biết trước khi thiết kế

### 2.1. Persistence là chính sách, không phải bản sao

Storage Standard phân biệt bucket local `best-effort` và `persistent`; `persisted()` kiểm tra trạng thái, còn `persist()` yêu cầu persistence. Các phương thức trả Promise boolean và có thể reject. `persist()` chỉ được expose ở Window; API StorageManager thuộc secure context. `false` không đủ để kết luận người dùng vừa bấm từ chối. [WHATWG Storage](https://storage.spec.whatwg.org/#api).

Đặc tả không cho user agent tự xóa bucket persistent nếu thiếu sự tham gia của origin hoặc người dùng. Sự bảo vệ đó không cấm người dùng xóa dữ liệu, không biến RAM thành dữ liệu lâu dài và không kéo dài session storage thành local storage. Đây không phải một bản sao trên thiết bị khác; vẫn cần đường xử lý ghi lỗi. [WHATWG Storage: persistence permission](https://storage.spec.whatwg.org/#persistence).

Đối với bài này, suy luận thiết kế là: một kết quả kiểm tra chính sách không được dùng thay cho kết quả ghi một bản ghi. Vì thế nút yêu cầu persistence không gọi hàm lưu, và hàm lưu không gọi hàm yêu cầu persistence.

Trong hướng dẫn của nhóm Chrome, persistence được đặt trong một thời điểm người dùng hiểu vì sao cần giữ dữ liệu; không hỏi ngay lúc khởi động và không hỏi dồn sau một kết quả không được cấp. Đây là cơ sở để lab chọn quy tắc **mỗi cảnh chỉ thử yêu cầu một lần**, thay vì tự lặp. Quy tắc của lab không phải giới hạn số lần do API quy định. [Hướng dẫn persistent storage của web.dev, xuất bản năm 2020](https://web.dev/articles/persistent-storage).

### 2.2. Thu hồi tự động không đồng nghĩa xóa theo yêu cầu

WebKit dùng từ eviction cho việc tự động thu hồi dữ liệu website, và mô tả các điều kiện cùng chính sách riêng của engine. Chính tài liệu cũng phân biệt chính sách lưu trữ với việc ứng dụng phải xử lý ghi lỗi. Không dùng tỷ lệ quota hay lịch thu hồi của một engine làm hằng số chung cho Web. [WebKit: Updates to Storage Policy, 2023](https://webkit.org/blog/14403/updates-to-storage-policy/).

Ứng dụng của bài chỉ nhận kết quả đọc `missing`. Nó không nhận một bằng chứng về nguyên nhân. Nút mô phỏng làm bản ghi vắng là thiết bị tạo fixture, **không phải thuật toán eviction**. Khi cố ý xóa bản ghi của lab, người học đang tạo một ca mất dữ liệu để kiểm tra UI, không đo chính sách trình duyệt.

Hãy tách ít nhất ba loại tác động khi viết yêu cầu sản phẩm:

- Một tác nhân ngoài ứng dụng làm dữ liệu không còn khi ứng dụng mở lại.
- Người dùng chủ động yêu cầu xóa dữ liệu mà ứng dụng đang quản lý.
- Ứng dụng thay đổi schema và không hiểu chuỗi cũ.

Cả ba có thể dẫn đến việc màn hình không có một giá trị dùng được, nhưng không nên dùng chung một cách sửa tự động. Bài chọn không tự ghi đè ở nhánh schema chưa hiểu, và không tự phục hồi sau lệnh xóa.

### 2.3. Riêng tư là ràng buộc thiết kế, không phải bài toán nhận diện

Mozilla giải thích Private Browsing như một cách hạn chế dấu vết được giữ trong phiên, đồng thời nhắc rằng nó không tạo tính ẩn danh trên Internet. Chi tiết vòng đời thuộc sản phẩm và phiên bản; không nên biến hành vi của một trình duyệt thành lời hứa chung cho tất cả. [Mozilla: Private Browsing](https://support.mozilla.org/en-US/kb/private-browsing-use-firefox-without-history).

Trong kiến trúc bài học, lựa chọn đúng là giữ chức năng đọc và sửa bản nháp khi kho vắng hoặc lỗi. Không cần biết người dùng đang ở chế độ nào. Các trạng thái `missing`, `unsupported`, `error` mô tả thao tác; chúng không phải nhãn về người sử dụng thiết bị.

Nguyên tắc giảm thiểu dữ liệu và quyền tự quyết trong [W3C Privacy Principles](https://www.w3.org/TR/privacy-principles/#data-minimization) dẫn tới hai lựa chọn của lab: dùng nội dung tổng hợp thay vì nội dung cá nhân, và không tạo định danh hoặc log đo khả năng lưu trữ. Nút xóa phải có ý nghĩa thực, không kích hoạt một cơ chế âm thầm tạo lại bản ghi.

## 3. Hợp đồng của phòng thí nghiệm

### 3.1. Một bản ghi, một khóa, hai lớp trạng thái

Kho mô phỏng có đúng một khóa do tính năng này sở hữu:

```json
{"v":1,"text":"Ôn DOM"}
```

Chuỗi JSON không phải một bộ hồ sơ. Nó chỉ mang phiên bản `v` và một ghi chú tổng hợp `text`. Lab giới hạn nội dung ở 64 đơn vị mã UTF-16, cấm ký tự điều khiển, giới hạn chuỗi JSON nhận vào ở 256 đơn vị mã. Đây là giới hạn sư phạm, không phải quota trình duyệt hay số byte UTF-8.

Bên cạnh khóa của lab có một khóa sentinel `other-feature:keep`. Nó giúp test chứng minh lệnh xóa không dùng cách quét hoặc xóa rộng. Không có API `clear()` trong adapter được tiêm vào.

Controller giữ `draft`, `saved`, `readCode`, `saveCode`, `persistence` và `preview`. Trong đó:

- `draft` luôn có thể tồn tại mà không cần kho.
- `saved` là snapshot được đọc/ghi thành công trong mô hình hiện tại, hoặc `null` khi chưa có snapshot hợp lệ.
- `readCode` phân biệt chưa đọc, hợp lệ, vắng, không hợp lệ và không đọc được.
- `persistence` độc lập với các giá trị dữ liệu.
- `preview` là JSON đang xem trong cùng RAM, **không được gọi là bản sao lưu độc lập**.

`dirty === false` cũng chưa đủ để kết luận đã có bản ghi: khi chưa có gì và draft rỗng, không có khác biệt cần hiển thị, nhưng `saved` vẫn là `null`. Giao diện cần trình bày cả sự có mặt của snapshot, không chỉ một cờ so sánh.

### 3.2. Các ca cố định, không dò môi trường

| Fixture | Dữ liệu/kết quả được cấu hình trước | Điều cần quan sát |
| --- | --- | --- |
| `best` | Có bản ghi; kiểm tra trả false; yêu cầu trả true | Kiểm tra chưa xác nhận không ngăn lưu |
| `persistent` | Có bản ghi; kiểm tra trả true | Không tự có bản sao lưu |
| `refused` | Yêu cầu trả false | Không gắn nhãn nguyên nhân hay hỏi lại tự động |
| `missing` | Khóa của lab vắng ngay từ đầu | Draft vẫn sửa được |
| `invalid` | Có JSON phiên bản chưa hỗ trợ | Không tự sửa hoặc ghi đè |
| `blocked` | Provider mô phỏng ném lỗi | Không suy đoán chế độ duyệt |
| `quota` | Ghi ném lỗi mô phỏng | Draft mới và bản ghi cũ tách biệt |
| `write-blocked` | Đọc được nhưng ghi ném lỗi | Đọc được không phải bảo đảm ghi được |
| `no-manager` | Không có manager | Chức năng ghi chú vẫn độc lập |
| `query-error` | Lời gọi kiểm tra reject | Thông báo lỗi thao tác, không lỗi dữ liệu |
| `request-error` | Lời gọi yêu cầu reject | Không tự thử lại |
| `bad-result` | Mock cố ý trả sai kiểu | Adapter vi phạm hợp đồng phải bị phát hiện |

Mỗi fixture là một ca riêng. Không cộng dung lượng, dữ liệu hay kết quả giữa các ca. Chọn ca mới sẽ dispose controller cũ và tạo RAM mới, không đại diện cho việc mở một profile trình duyệt.

### 3.3. Đường đi chính và đường ngoại lệ

```mermaid
flowchart TD
  A[Chọn một fixture cố định] --> B[Đọc đúng khóa của lab]
  B --> C{Kết quả đọc}
  C -->|Hợp lệ| D[Giữ snapshot đã quan sát]
  C -->|Vắng| E[Cho sửa draft, không đoán nguyên nhân]
  C -->|Sai schema hoặc lỗi| F[Giữ draft và chặn ghi đè mù]
  D --> G[Người học chọn draft tổng hợp]
  E --> G
  F --> G
  G --> H{Quyết định rõ ràng}
  H -->|Lưu| I[Ghi snapshot và xử lý lỗi]
  H -->|Tạo bản xem| J[JSON trong RAM, chưa phải backup]
  H -->|Kiểm tra| K[Quan sát persisted mô phỏng]
  H -->|Yêu cầu có xác nhận| L[Một lần persist mô phỏng]
  I --> M[View tách dữ liệu và chính sách]
  J --> M
  K --> M
  L --> M
  M --> N[Không suy đoán private mode]
```

## 4. Ví dụ hoàn chỉnh: ghi chú mô phỏng không chạm kho thật

### 4.1. Chạy và kiểm tra bằng mắt

Lưu nguyên khối HTML dưới đây thành một trang học tập riêng. Trang không có tài nguyên ngoài. Chỉ dùng các ghi chú cố định có sẵn; không nhập thông tin cá nhân hoặc thay provider bằng API của một trang thật.

Thử ca `best`: đọc snapshot, dùng nó làm draft, chọn một ghi chú khác và lưu. Tiếp theo tạo bản xem JSON, bấm làm bản ghi vắng rồi đọc lại. Bản nháp vẫn còn; trạng thái đọc phải là `missing`. Có thể đưa bản xem vào draft bằng hành động riêng, nhưng bản xem ấy cũng mất nếu tải lại trang.

Ở ca `invalid`, nút lưu không được tự ghi đè JSON phiên bản lạ. Ở ca `blocked`, draft vẫn sửa được. Ở ca `refused`, yêu cầu đầu tiên trả `not-confirmed`; lần bấm tiếp theo trong cùng cảnh phải không làm tăng bộ đếm request.

```html
<!doctype html>
<html lang="vi">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Lab persistence và phục hồi trong RAM</title>
<style>
  body { font: 1rem/1.55 system-ui,sans-serif; max-width: 60rem; margin: auto; padding: 1rem; }
  fieldset,pre,textarea { box-sizing: border-box; width: 100%; margin: .7rem 0; }
  button,select { font: inherit; margin: .25rem; max-width: 100%; }
  button { padding: .35rem .65rem; }
  pre { white-space: pre-wrap; overflow-wrap: anywhere; padding: 1rem; background: #f1f4f8; }
  textarea { min-height: 5rem; font: .95rem/1.4 monospace; }
  .notice { padding: .7rem; border: 2px solid #475a76; }
  :focus-visible { outline: 3px solid #1259b0; outline-offset: 3px; }
</style>
<h1>Ghi chú mô phỏng</h1>
<p class="notice">Mọi dữ liệu chỉ ở RAM. Không dùng navigator.storage,
localStorage, IndexedDB, tệp, clipboard hay mạng. Tải lại trang sẽ mất lab.
JSON bên dưới chưa phải bản sao lưu độc lập.</p>
<label for="scene">Ca cố định</label>
<select id="scene"></select>
<fieldset>
  <legend>Ghi chú tổng hợp</legend>
  <label for="draft">Chọn nội dung draft</label>
  <select id="draft"></select>
  <div>
    <button id="load" type="button">Đọc lại snapshot</button>
    <button id="use" type="button">Dùng snapshot làm draft</button>
    <button id="save" type="button">Lưu vào mock</button>
    <button id="loss" type="button">Mô phỏng bản ghi vắng</button>
  </div>
</fieldset>
<fieldset>
  <legend>Chính sách lưu trữ mô phỏng</legend>
  <p>Kiểm tra không yêu cầu quyền. Yêu cầu không lưu ghi chú và chỉ thử một lần mỗi cảnh.</p>
  <label><input id="intent" type="checkbox"> Tôi hiểu mục đích và muốn thử yêu cầu mô phỏng.</label>
  <div>
    <button id="inspect" type="button">Kiểm tra mô phỏng</button>
    <button id="request" type="button">Yêu cầu mô phỏng</button>
  </div>
</fieldset>
<fieldset>
  <legend>Bản xem và xóa đúng phạm vi</legend>
  <button id="preview" type="button">Tạo bản xem JSON</button>
  <button id="restore" type="button">Đưa bản xem vào draft</button>
  <label for="json">Bản xem trong RAM, không tự ghi tệp</label>
  <textarea id="json" readonly></textarea>
  <label><input id="forget-intent" type="checkbox"> Tôi muốn xóa bản ghi và draft của lab này.</label>
  <button id="forget" type="button">Xóa đúng bản ghi lab</button>
</fieldset>
<p id="message" role="status" aria-live="polite"></p>
<h2>Trạng thái có thể đối chiếu</h2>
<pre id="state"></pre>
<button id="checks" type="button">Chạy tự kiểm tra offline</button>
<pre id="test-result" aria-live="polite"></pre>
<script>
"use strict";
globalThis.PersistenceLab = (() => {
  const KEY = "lesson:persistence-note:v1";
  const OTHER = "other-feature:keep";
  const NOTES = Object.freeze(["", "Ôn DOM", "Ôn sự kiện", "Đọc lại bài Fetch"]);
  const SCENES = Object.freeze([
    "best", "persistent", "refused", "missing", "invalid", "blocked",
    "quota", "write-blocked", "no-manager", "query-error", "request-error", "bad-result"
  ]);
  const isText = value => typeof value === "string" && value.length <= 64 &&
    !/[\u0000-\u001f\u007f]/u.test(value);
  const encode = text => {
    if (!isText(text)) throw new TypeError("INVALID_TEXT");
    return JSON.stringify({ v: 1, text });
  };
  const decode = raw => {
    if (raw === null) return { ok: false, code: "missing" };
    if (typeof raw !== "string" || raw.length > 256) {
      return { ok: false, code: "invalid" };
    }
    let record;
    try { record = JSON.parse(raw); }
    catch { return { ok: false, code: "invalid" }; }
    if (!record || Array.isArray(record) || typeof record !== "object" ||
        Object.keys(record).length !== 2 || !Object.hasOwn(record, "v") ||
        !Object.hasOwn(record, "text") || record.v !== 1 || !isText(record.text)) {
      return { ok: false, code: "invalid" };
    }
    return { ok: true, code: "loaded", text: record.text };
  };
  const namedError = name => Object.assign(new Error(name), { name });

  function makeFixture(name) {
    if (!SCENES.includes(name)) throw new TypeError("UNKNOWN_SCENE");
    const map = new Map([[KEY, encode(NOTES[1])], [OTHER, "giữ nguyên"]]);
    if (name === "missing") map.delete(KEY);
    if (name === "invalid") map.set(KEY, '{"v":9,"text":"Ôn DOM"}');
    let persistent = name === "persistent";
    const calls = { storeProviders: 0, managerProviders: 0, reads: 0, writes: 0,
      removes: 0, queries: 0, requests: 0 };
    function checkKey(key) {
      if (key !== KEY) throw new TypeError("WRONG_KEY");
    }
    const store = Object.freeze({
      getItem(key) {
        checkKey(key); calls.reads++;
        return map.has(key) ? map.get(key) : null;
      },
      setItem(key, raw) {
        checkKey(key); calls.writes++;
        if (name === "quota") throw namedError("QuotaExceededError");
        if (name === "write-blocked") throw namedError("SecurityError");
        if (typeof raw !== "string" || raw.length > 256) throw new TypeError("RAW_LIMIT");
        map.set(key, raw);
      },
      removeItem(key) { checkKey(key); calls.removes++; map.delete(key); }
    });
    const manager = Object.freeze({
      async persisted() {
        calls.queries++;
        if (name === "query-error") throw namedError("TypeError");
        if (name === "bad-result") return "yes";
        return persistent;
      },
      async persist() {
        calls.requests++;
        if (name === "request-error") throw namedError("TypeError");
        if (name === "bad-result") return 1;
        if (name === "refused") return false;
        persistent = true;
        return true;
      }
    });
    return Object.freeze({
      getStore() {
        calls.storeProviders++;
        if (name === "blocked") throw namedError("SecurityError");
        return store;
      },
      getManager() {
        calls.managerProviders++;
        if (name === "blocked") throw namedError("TypeError");
        return name === "no-manager" ? null : manager;
      },
      makeOwnedRecordAbsent() { map.delete(KEY); },
      peekOwned() { return map.has(KEY) ? map.get(KEY) : null; },
      peekOther() { return map.get(OTHER); },
      counts() { return { ...calls }; }
    });
  }

  function createNotebook({ getStore, getManager }) {
    let active = true;
    let generation = 0;
    const state = {
      draft: "", saved: null, readCode: "unchecked", saveCode: "idle",
      persistence: "unknown", persistenceBusy: false, requestAttempted: false,
      preview: null, message: "Chưa đọc bản ghi.",
      policyMessage: "Chưa kiểm tra chính sách mô phỏng."
    };
    function snapshot() {
      return {
        ...state,
        dirty: state.saved === null ? state.draft !== "" : state.draft !== state.saved,
        hasStoredSnapshot: state.saved !== null,
        previewMatchesDraft: state.preview !== null && state.preview === encode(state.draft),
        backupConfirmed: false
      };
    }
    const stopped = () => ({ ok: false, code: "disposed" });
    function setDraft(text) {
      if (!active) return stopped();
      if (!isText(text)) return { ok: false, code: "invalid-input" };
      state.draft = text;
      state.saveCode = "idle";
      state.message = "Đã đổi draft; chưa xác nhận một lần ghi mới.";
      return { ok: true, code: "edited" };
    }
    function load() {
      if (!active) return stopped();
      let result;
      try { result = decode(getStore().getItem(KEY)); }
      catch { result = { ok: false, code: "unavailable" }; }
      state.readCode = result.code;
      state.saved = result.ok ? result.text : null;
      state.saveCode = "idle";
      state.message = result.ok ? "Đã đọc snapshot hợp lệ; draft không bị thay." :
        result.code === "missing" ? "Không thấy bản ghi; chưa biết nguyên nhân." :
        result.code === "invalid" ? "Bản ghi chưa được hiểu; không tự sửa hoặc ghi đè." :
        "Chưa đọc được kho; draft vẫn dùng được.";
      return result;
    }
    function useStored() {
      if (!active) return stopped();
      if (state.saved === null) return { ok: false, code: "no-snapshot" };
      return setDraft(state.saved);
    }
    function save() {
      if (!active) return stopped();
      if (!["loaded", "missing"].includes(state.readCode)) {
        state.saveCode = "needs-read";
        state.message = "Cần đọc được bản ghi hoặc xác nhận nó vắng trước khi ghi.";
        return { ok: false, code: "needs-read" };
      }
      const text = state.draft;
      try {
        const raw = encode(text);
        getStore().setItem(KEY, raw);
        state.saved = text;
        state.readCode = "loaded";
        state.saveCode = "saved";
        state.message = "Mock đã nhận snapshot; đây không phải xác nhận backup hay độ bền đĩa.";
        return { ok: true, code: "saved" };
      } catch (error) {
        state.saveCode = error && error.name === "QuotaExceededError" ? "quota" : "write-error";
        state.message = "Chưa xác nhận ghi mới; giữ draft và snapshot đã quan sát trước đó.";
        return { ok: false, code: state.saveCode };
      }
    }
    function makePreview() {
      if (!active) return stopped();
      state.preview = encode(state.draft);
      state.message = "Đã tạo bản xem trong RAM; chưa có bản sao độc lập.";
      return { ok: true, code: "preview", raw: state.preview };
    }
    function restorePreview() {
      if (!active) return stopped();
      const result = decode(state.preview);
      if (!result.ok) return { ok: false, code: "no-preview" };
      setDraft(result.text);
      state.message = "Đã đưa bản xem vào draft; chưa ghi kho.";
      return { ok: true, code: "restored-draft" };
    }
    function forget(confirmed) {
      if (!active) return stopped();
      if (confirmed !== true) return { ok: false, code: "needs-confirmation" };
      try { getStore().removeItem(KEY); }
      catch {
        state.message = "Chưa xác nhận xóa; không xóa RAM để che lỗi.";
        return { ok: false, code: "remove-error" };
      }
      state.draft = "";
      state.saved = null;
      state.preview = null;
      state.readCode = "missing";
      state.saveCode = "removed";
      state.message = "Đã xóa đúng bản ghi mock và draft của lab; không tự tạo lại.";
      return { ok: true, code: "removed" };
    }
    async function policy(kind, confirmed) {
      if (!active) return stopped();
      if (state.persistenceBusy) return { ok: false, code: "busy" };
      if (kind === "request" && confirmed !== true) {
        state.policyMessage = "Chưa có xác nhận; không gọi yêu cầu.";
        return { ok: false, code: "needs-confirmation" };
      }
      if (kind === "request" && state.requestAttempted) {
        state.policyMessage = "Cảnh này đã thử yêu cầu; không hỏi lặp.";
        return { ok: false, code: "already-requested" };
      }
      if (kind === "request") state.requestAttempted = true;
      const token = ++generation;
      state.persistenceBusy = true;
      state.policyMessage = "Đang chờ adapter mô phỏng.";
      let result;
      try {
        const manager = getManager();
        const method = kind === "request" ? "persist" : "persisted";
        if (!manager || typeof manager[method] !== "function") {
          result = { ok: false, code: "unsupported" };
        } else {
          const value = await manager[method]();
          result = typeof value !== "boolean" ? { ok: false, code: "bad-result" } :
            { ok: true, code: value ? "persistent" : "not-confirmed" };
        }
      } catch {
        result = { ok: false, code: "error" };
      }
      if (!active || token !== generation) return { ok: false, code: "stale" };
      state.persistenceBusy = false;
      state.persistence = result.code;
      state.policyMessage = result.code === "persistent" ?
        "Adapter xác nhận persistent tại lần này; không phải backup." :
        result.code === "not-confirmed" ?
        "Chưa xác nhận persistent; không kết luận người dùng hoặc chế độ duyệt." :
        "Không xác nhận được chính sách ở thao tác này; dữ liệu và draft là trạng thái riêng.";
      return result;
    }
    return Object.freeze({
      snapshot, setDraft, load, useStored, save, makePreview, restorePreview, forget,
      inspect: () => policy("inspect"), request: confirmed => policy("request", confirmed),
      isActive: () => active,
      dispose() { active = false; generation++; }
    });
  }

  async function runChecks() {
    let count = 0;
    function eq(actual, expected, label) {
      if (!Object.is(actual, expected)) throw new Error(label + ": " + JSON.stringify(actual));
      count++;
    }
    function setup(name) {
      const fixture = makeFixture(name);
      return { fixture, model: createNotebook(fixture) };
    }
    eq(decode(null).code, "missing", "missing");
    eq(decode("").code, "invalid", "empty raw");
    eq(decode("null").code, "invalid", "null JSON");
    eq(decode('{"v":9,"text":"x"}').code, "invalid", "future version");
    eq(decode(encode("")).text, "", "empty text is valid");
    eq(decode(encode("Ôn DOM")).text, "Ôn DOM", "round trip");
    {
      const { fixture:f, model:m } = setup("best");
      eq(m.save().code, "needs-read", "read before write");
      eq(f.counts().writes, 0, "no premature write");
      eq(m.load().code, "loaded", "load");
      eq(m.snapshot().draft, "", "load preserves draft");
      eq(m.useStored().code, "edited", "explicit use");
      eq(m.snapshot().draft, NOTES[1], "use snapshot");
      m.setDraft(NOTES[2]);
      eq(m.snapshot().dirty, true, "dirty before write");
      eq(m.save().code, "saved", "save");
      eq(m.snapshot().dirty, false, "clean compared snapshot");
      eq(f.counts().requests, 0, "save does not request policy");
      eq((await m.inspect()).code, "not-confirmed", "false is not diagnosis");
      eq((await m.request(false)).code, "needs-confirmation", "consent gate");
      eq(f.counts().requests, 0, "consent prevents call");
      eq((await m.request(true)).code, "persistent", "explicit request");
      eq(f.counts().requests, 1, "one call");
      eq((await m.request(true)).code, "already-requested", "no repeat");
      eq(f.counts().requests, 1, "still one call");
      eq(m.snapshot().backupConfirmed, false, "not a backup");
      m.makePreview(); f.makeOwnedRecordAbsent();
      eq(m.load().code, "missing", "later absence");
      eq(m.snapshot().draft, NOTES[2], "absence preserves draft");
      eq(m.snapshot().saved, null, "absence clears observed snapshot");
      eq(m.restorePreview().code, "restored-draft", "explicit recovery");
      eq(f.peekOwned(), null, "recovery not auto save");
      eq(m.save().code, "saved", "explicit new save");
      eq(m.forget(false).code, "needs-confirmation", "delete gate");
      eq(f.counts().removes, 0, "no delete yet");
      eq(m.forget(true).code, "removed", "scoped remove");
      eq(f.peekOther(), "giữ nguyên", "other key preserved");
      eq(m.snapshot().preview, null, "preview forgotten");
      eq(m.restorePreview().code, "no-preview", "no resurrection");
      eq(f.peekOwned(), null, "remains absent");
    }
    {
      const {fixture:f, model:m} = setup("quota");
      m.load(); const old = f.peekOwned(); m.setDraft(NOTES[3]);
      eq(m.save().code, "quota", "quota handled");
      eq(f.peekOwned(), old, "old bytes retained in mock");
      eq(m.snapshot().draft, NOTES[3], "draft retained");
      eq(m.snapshot().saved, NOTES[1], "old snapshot retained");
    }
    {
      const {fixture:f, model:m} = setup("invalid");
      eq(m.load().code, "invalid", "invalid record");
      eq(m.save().code, "needs-read", "no blind replacement");
      eq(f.counts().writes, 0, "invalid untouched");
    }
    {
      const {fixture:f, model:m} = setup("blocked");
      eq(m.load().code, "unavailable", "provider can throw");
      eq(m.setDraft(NOTES[2]).code, "edited", "memory usable");
      eq((await m.inspect()).code, "error", "policy error isolated");
      eq(f.counts().requests, 0, "no hidden request");
    }
    for (const [scene, expected] of [
      ["persistent", "persistent"], ["no-manager", "unsupported"],
      ["query-error", "error"], ["bad-result", "bad-result"]
    ]) {
      const {model:m} = setup(scene);
      eq((await m.inspect()).code, expected, "query " + scene);
    }
    for (const [scene, expected] of [["refused", "not-confirmed"], ["request-error", "error"]]) {
      const {fixture:f,model:m} = setup(scene);
      eq((await m.request(true)).code, expected, "request " + scene);
      eq(f.counts().writes, 0, "policy does not write");
    }
    {
      let release;
      const getManager = () => ({ persisted: () => new Promise(resolve => { release = resolve; }) });
      const f = makeFixture("best");
      const m = createNotebook({ getStore:f.getStore, getManager });
      const pending = m.inspect();
      eq(m.snapshot().persistenceBusy, true, "pending visible");
      eq((await m.inspect()).code, "busy", "duplicate in-flight guarded");
      m.dispose(); release(true);
      eq((await pending).code, "stale", "disposed result ignored");
      eq(m.snapshot().persistence, "unknown", "no stale policy commit");
      eq(m.setDraft(NOTES[1]).code, "disposed", "disposed edits blocked");
    }
    return { ok:true, assertions:count, scope:"offline logic, no native storage" };
  }
  return Object.freeze({ KEY, NOTES, SCENES, encode, decode, makeFixture, createNotebook, runChecks });
})();
</script>
<script>
"use strict";
(() => {
  const L = globalThis.PersistenceLab;
  const byId = id => document.getElementById(id);
  const scene = byId("scene"), draft = byId("draft");
  for (const name of L.SCENES) {
    const option = document.createElement("option"); option.value=name; option.textContent=name;
    scene.append(option);
  }
  for (const text of L.NOTES) {
    const option = document.createElement("option"); option.value=text; option.textContent=text || "Ghi chú rỗng";
    draft.append(option);
  }
  let fixture, model;
  function render() {
    const s = model.snapshot();
    draft.value = s.draft;
    byId("json").value = s.preview === null ? "" : s.preview;
    byId("message").textContent = s.message + " " + s.policyMessage;
    byId("state").textContent = JSON.stringify({ ...s, calls:fixture.counts() }, null, 2);
    byId("inspect").disabled = s.persistenceBusy;
    byId("request").disabled = s.persistenceBusy || s.requestAttempted;
    byId("use").disabled = s.saved === null;
    byId("restore").disabled = s.preview === null;
    byId("save").disabled = !["loaded", "missing"].includes(s.readCode);
  }
  function start() {
    if (model) model.dispose();
    fixture = L.makeFixture(scene.value);
    model = L.createNotebook(fixture);
    byId("intent").checked=false; byId("forget-intent").checked=false;
    model.load(); render();
  }
  function action(id, fn) {
    byId(id).addEventListener("click", () => { fn(); render(); });
  }
  async function policyAction(request) {
    const current=model;
    const promise=request ? current.request(byId("intent").checked) : current.inspect();
    render();
    await promise;
    if (model===current && current.isActive()) render();
  }
  scene.addEventListener("change", start);
  draft.addEventListener("change", () => { model.setDraft(draft.value); render(); });
  action("load", () => model.load());
  action("use", () => model.useStored());
  action("save", () => model.save());
  action("loss", () => { fixture.makeOwnedRecordAbsent(); model.load(); });
  action("preview", () => model.makePreview());
  action("restore", () => model.restorePreview());
  action("forget", () => {
    const result=model.forget(byId("forget-intent").checked);
    if (result.ok) byId("forget-intent").checked=false;
    else if (result.code==="needs-confirmation") byId("test-result").textContent="Chưa xác nhận xóa.";
  });
  byId("inspect").addEventListener("click", () => { void policyAction(false); });
  byId("request").addEventListener("click", () => { void policyAction(true); });
  byId("checks").addEventListener("click", async () => {
    try { byId("test-result").textContent=JSON.stringify(await L.runChecks(),null,2); }
    catch(error) { byId("test-result").textContent="FAIL: "+String(error.message); }
  });
  start();
})();
</script>
</html>
```

### 4.2. Những gì demo cố ý không làm

Trong khối trên, tên `persisted` và `persist` nằm trên object do `makeFixture()` tạo. Chúng không chuyển tiếp sang `navigator.storage`. Tương tự, `getItem`, `setItem` và `removeItem` thao tác trên một `Map` cục bộ. Tên giống một API không làm fixture trở thành bản triển khai của đặc tả đó.

Lab cũng không ghi bản xem ra tệp hay gọi clipboard. Chuỗi được hiện trong một textarea readonly để đối chiếu. Tạo được chuỗi chỉ chứng minh bước tuần tự hóa, không chứng minh người dùng đã đặt bản sao ở nơi khác, nơi đó còn tồn tại hoặc có thể đọc lại.

Nếu một sản phẩm cần sao lưu thật, yêu cầu sản phẩm phải xác định nơi nhận, quyền truy cập, nội dung, thời điểm, sự đồng ý và cách xác minh phục hồi. Không tự thêm upload, tài khoản hay một vị trí lưu mới chỉ để biến dấu tích thành màu xanh.

### 4.3. Ba quyết định thiết kế của kịch bản

Ba quyết định thiết kế quan trọng:

1. **Không gộp quyền với lưu dữ liệu.** Ca `no-manager` vẫn đọc/ghi mock được; ca `persistent` vẫn có thể được đặt sang fixture ghi lỗi ở một cảnh khác. Hai mối quan tâm được kiểm tra riêng.
2. **Không làm mất draft khi đọc lại.** `load()` chỉ quan sát snapshot. Muốn thay draft bằng snapshot phải bấm một nút riêng. Nhờ vậy thao tác kiểm tra không xóa nội dung đang sửa.
3. **Không giữ kết quả bất đồng bộ của view đã bỏ.** Dispose tăng số thế hệ. Một kết quả Promise cũ vẫn có thể hoàn tất ở adapter, nhưng controller không commit nó vào view hiện tại.

Đó là hợp đồng của sản phẩm mẫu, không phải yêu cầu rằng mọi ứng dụng phải có cùng các nút.

## 5. Đọc code như các bất biến

### 5.1. Phải có đường đi không cần kho

`setDraft()` không gọi `getStore()`. Vì thế ở ca `blocked`, đổi ghi chú vẫn thành công. Đây không phải kỹ thuật lách quyết định chặn lưu trữ: dữ liệu chỉ đang ở RAM của lần hiển thị hiện tại. Thông báo phải cho người dùng biết hạn chế ấy thay vì lặng lẽ chuyển nó sang một cơ chế lưu khác.

Khi `load()` thất bại, nó không thay draft. Nó chỉ bỏ snapshot không còn được xác nhận trong lần quan sát này và đặt mã lỗi. Nhờ thế UI không nói rằng nội dung đang sửa đã nằm trong kho.

Trong HTML Web Storage, ngay cả getter của kho cũng có thể ném `SecurityError` do origin hoặc quyết định chính sách. Đó là lý do provider nằm **bên trong** `try`, không phải được lấy một lần ở đầu module rồi coi là chắc chắn. Không dùng tên lỗi để kết luận chế độ duyệt. [HTML Standard: Web Storage](https://html.spec.whatwg.org/multipage/webstorage.html#the-localstorage-attribute).

### 5.2. Kiểm tra quyền và ghi dữ liệu không có quan hệ kéo theo

Xét hai phép thử độc lập:

```javascript
const L = globalThis.PersistenceLab;
const f = L.makeFixture("no-manager");
const m = L.createNotebook(f);
m.load();
m.setDraft("Ôn sự kiện");
console.assert(m.save().code === "saved");
console.assert((await m.inspect()).code === "unsupported");
console.assert(f.counts().requests === 0);
console.assert(m.snapshot().backupConfirmed === false);
```

Đoạn này chạy trong console hỗ trợ top-level await hoặc trong một hàm async; nó chỉ chạm mock. Trên Node, bọc bằng async function khi dùng ngữ cảnh script thông thường. Kết quả cho thấy chính controller của bài không buộc lưu dữ liệu phải đi qua yêu cầu persistence.

Ngược lại, request thành công không sửa `draft`, `saved` hoặc `preview`. Khi cần kiểm tra bất biến đó, chụp ba trường trước và sau Promise. Đừng chỉ kiểm tra kết quả trả về của request.

Trong sản phẩm thực, quyết định giữ dữ liệu quan trọng và chính sách xin phép cần được thiết kế cùng trải nghiệm. Bài tách code để không tạo lời gọi ngoài ý định, không để giả vờ hai vấn đề không liên quan về mặt sản phẩm.

### 5.3. Không coi `false` là một câu chuyện về người dùng

Controller ánh xạ boolean false thành `not-confirmed`. Mã này được chọn để không gán nguyên nhân cụ thể. `unsupported` cũng được giữ riêng với `error`: không tìm thấy một method khác với đã gọi nhưng thất bại.

Đây là các câu có thể hiển thị trong lab:

| Trạng thái | Câu phù hợp | Câu không được suy ra |
| --- | --- | --- |
| `persistent` | Adapter xác nhận persistent ở lần này | Có bản sao ngoài thiết bị |
| `not-confirmed` | Chưa xác nhận persistent | Bạn đã từ chối hoặc đang dùng chế độ riêng tư |
| `unsupported` | Adapter hiện tại không có phương thức cần dùng | Trình duyệt của bạn không cho lưu bất kỳ thứ gì |
| `error` | Không xác nhận được ở thao tác này | Ghi chú chắc chắn đã mất |
| `bad-result` | Adapter trả sai hợp đồng của lab | Nên ép truthy để tiếp tục |

Trạng thái chính sách là một bằng chứng có thời điểm, không phải nhãn danh tính. Bài không có trường `privateMode` và không thêm phép đo để tạo ra nó.

### 5.4. Snapshot cũ không chứng nhận chuỗi mới

Ca `quota` bắt đầu với `Ôn DOM`. Sau khi đổi draft thành `Đọc lại bài Fetch`, `save()` mô phỏng thất bại. Khi đó:

| Trường | Giá trị mong đợi |
| --- | --- |
| `draft` | `Đọc lại bài Fetch` |
| `saved` | `Ôn DOM` |
| `saveCode` | `quota` |
| `dirty` | `true` |
| Chuỗi trong Map | Vẫn là JSON ban đầu |

Map của fixture được viết sao cho ném lỗi trước khi cập nhật. Kết quả test này chứng minh bất biến **của fixture đó**, không chứng minh nguyên tử hoặc durability của một adapter cơ sở dữ liệu thật. Bài giả định một chủ ghi trên mỗi Map; việc đã đọc trước đó không tạo khóa, compare-and-swap hoặc bảo vệ khỏi một tác nhân khác sửa bản ghi. Cần hợp đồng riêng nếu thêm nhiều cửa sổ hoặc nhiều chủ ghi.

Nếu thay tầng lưu bằng IndexedDB, phải thiết kế theo giao dịch và tín hiệu hoàn tất của chính nó, không chuyển nguyên kết luận từ `Map.set`. [Indexed Database API 3.0, phần giao dịch và commit](https://www.w3.org/TR/IndexedDB/#transaction-lifecycle) là điểm xuất phát để đọc hợp đồng native. Bài hiện tại không mở database hoặc chạy transaction.

### 5.5. Một kết quả đến muộn không được sống lại view cũ

Hàm `policy()` lấy một token thế hệ trước khi chờ. `dispose()` đổi thế hệ và đánh dấu controller không hoạt động. Nếu Promise hoàn tất sau đó, hàm trả `stale`, không cập nhật trạng thái chính sách.

Điều này **không hủy công việc tại adapter**. Trong triển khai thật, một yêu cầu đã gửi tới nền tảng có thể vẫn hoàn tất dù view đã bỏ. Kiểm tra thế hệ chỉ ngăn UI commit kết quả không còn thuộc nó. Không hứa rằng dispose thu hồi một quyền đã cấp hay hoàn tác một thao tác đã xảy ra.

UI còn giữ identity `current` để một Promise của cảnh A không gọi render cho cảnh B. Đây là hai ranh giới khác nhau: controller bảo vệ state; view bảo vệ nơi trình bày.

### 5.6. Không tự sửa dữ liệu khi chưa hiểu schema

`decode()` kiểm tra kiểu, giới hạn, cú pháp JSON, phiên bản và các field. Bản ghi phiên bản 9 là JSON hợp lệ nhưng không thuộc hợp đồng của lab. Khi đọc nó, controller chặn `save()` bằng `needs-read` thay vì tự biến nó thành phiên bản 1.

ECMAScript quy định `JSON.parse` dựng giá trị từ văn bản JSON; nó không biết schema ghi chú do ứng dụng đặt ra. Sự phân chia parse và kiểm tra hợp đồng là trách nhiệm của code này. [ECMAScript: JSON.parse](https://tc39.es/ecma262/multipage/structured-data.html#sec-json.parse).

Muốn thay bản ghi chưa hiểu trong lab, người học phải dùng thao tác xóa được xác nhận, rồi mới lưu nội dung tổng hợp mới. Không đưa tính năng tự migration vào nhánh phục hồi chỉ để mọi ca đều hiện thành công.

## 6. Mất dữ liệu, phục hồi và xóa là ba câu chuyện khác nhau

### 6.1. Đọc vắng phải giữ sự không chắc chắn

Sau `makeOwnedRecordAbsent()`, lần `load()` chỉ biết khóa đang vắng. Nó không có một sự kiện chứng thực ai đã xóa, khi nào hay vì sao. Phần giao diện có thể nói đây là ca mô phỏng do người học vừa chọn, nhưng tầng ứng dụng không biến `missing` thành một kết luận về chính sách thật.

Một đường suy luận thường gặp nhưng sai là: lần trước đã lưu, lần này thiếu, vậy đây chắc là eviction. Bạn còn thiếu rất nhiều bằng chứng: có đang đọc cùng phạm vi dữ liệu không, có thay key hoặc schema không, người dùng có chủ động xóa không, thao tác trước có thật sự hoàn tất không. Lab không cố đo các yếu tố ấy; nó chọn giao diện không cần chẩn đoán nguyên nhân để tiếp tục sửa draft.

### 6.2. Phục hồi nên là bước có chủ đích

Đường phục hồi của bài có ba cổng:

1. Có một `preview` do lab đã tạo trước đó.
2. Chuỗi ấy phải qua cùng kiểm tra schema.
3. `restorePreview()` chỉ đặt draft, chưa gọi `save()`.

Vì thế người học có cơ hội quan sát nội dung trước khi yêu cầu ghi mới. Nếu kho đang chứa phiên bản chưa hiểu, restore không tự vượt qua hàng rào ghi đè. `readCode` vẫn là `invalid` cho tới khi người học giải quyết tình huống bằng hành động phù hợp.

Đây là phục hồi **mô phỏng trong cùng phiên RAM**, không phải bài chứng minh backup. Một phép thử sao lưu thực phải có nguồn độc lập với miền mất mát đang thử, nội dung có thể xác thực và một quy trình phục hồi được người dùng cho phép. Tải lại trang này sẽ làm cả Map lẫn preview mất cùng nhau.

### 6.3. Xóa là kết quả cần tôn trọng

`forget(true)` xóa đúng khóa và chỉ sau khi adapter trả thành công mới bỏ draft, snapshot và preview. Không có timer ghi lại, không khôi phục từ một kho thứ hai và không đổi key để tiếp tục giữ thông tin.

Nếu adapter ném lỗi, controller giữ RAM và báo chưa xác nhận xóa. Đây là tránh thông báo sai, không phải cố níu dữ liệu. Sản phẩm thực phải giải thích rõ trạng thái và cho người dùng đường xử lý tiếp theo, không âm thầm chuyển dữ liệu sang nơi khác.

Lệnh xóa lab không có quyền xóa bản sao mà người học tự tạo bên ngoài. Vì demo không tạo bản sao ngoài, nó cũng không giả vờ có thể kiểm soát bản sao ấy. Phạm vi hành động phải khớp phạm vi thông báo.

### 6.4. Chế độ riêng tư không phải một lỗi cần khắc phục

Một ứng dụng dùng được khi không giữ trạng thái lâu dài phục vụ nhiều tình huống: người dùng không muốn lưu, môi trường hạn chế, quyền thay đổi, hoặc đơn giản là một bản ghi không còn. Tính năng không cần phân loại các tình huống đó theo danh tính hay chế độ trình duyệt.

Chính sách của lab là không có logic tự động chuyển dữ liệu sang cookie, một origin khác, tệp hoặc mạng khi kho không khả dụng. Không lưu thêm một cờ để ghi nhớ rằng người dùng đã xóa. Giao diện chỉ nói khả năng đang có và tiếp tục chức năng cần ít dữ liệu nhất.

## 7. Kiểm thử theo điều cần chứng minh

### 7.1. Bộ kiểm tra công bố

Nút **Chạy tự kiểm tra offline** gọi `PersistenceLab.runChecks()`. Mỗi lần gọi dựng fixture mới; không mượn kho đang dùng trên UI. Bạn cũng có thể gọi hàm trong console của chính trang lab:

```javascript
(async () => {
  const result = await globalThis.PersistenceLab.runChecks();
  console.log(result);
})();
```

Một kết quả pass cần có số assertion và scope. Không được đổi scope thành native chỉ vì hàm này chạy trong một tab trình duyệt: nó vẫn đang kiểm thử mock thuần RAM.

Các nhóm kiểm tra có chủ đích:

| Nhóm | Điều được chứng minh trong fixture | Điều không được chứng minh |
| --- | --- | --- |
| Decode | Missing khác JSON hỏng, phiên bản và chuỗi rỗng | Mọi định dạng backup đều được hỗ trợ |
| Đọc/ghi | Không ghi trước đọc, không thay draft khi load | Độ bền đĩa hoặc giao dịch native |
| Request | Cổng xác nhận, một lần gọi, không ghi dữ liệu | Dialog thật hay tiêu chí cấp quyền |
| Lỗi | Giữ draft/snapshot theo hợp đồng mock | Nguyên nhân của lỗi trên máy người dùng |
| Phục hồi | Chỉ đổi draft và cần lưu riêng | Có bản sao độc lập sau tải lại |
| Xóa | Đúng khóa, giữ sentinel, không tạo lại | Xóa được mọi bản sao ngoài ứng dụng |
| Dispose | Không commit kết quả policy cũ | Hủy được yêu cầu tại nền tảng |

### 7.2. Ca bổ sung: kiểm tra policy không thay dữ liệu

```javascript
(async () => {
  const L = globalThis.PersistenceLab;
  const f = L.makeFixture("best");
  const m = L.createNotebook(f);
  m.load(); m.useStored(); m.makePreview();
  const pick = s => JSON.stringify([s.draft, s.saved, s.preview]);
  const before = pick(m.snapshot());
  const rawBefore = f.peekOwned();
  await m.inspect();
  await m.request(true);
  console.assert(pick(m.snapshot()) === before, "policy không sửa dữ liệu");
  console.assert(f.peekOwned() === rawBefore, "chuỗi kho không đổi");
  console.assert(f.counts().writes === 0, "không gọi ghi ngầm");
  console.assert(m.snapshot().backupConfirmed === false, "không xác nhận backup giả");
})();
```

Bốn assertion trên kiểm tra trường dữ liệu, byte logic của chuỗi và bộ đếm. Nếu chỉ kiểm tra request trả true, bạn sẽ bỏ sót một implementation đã lén gọi save để làm giao diện trông tiện hơn.

### 7.3. Đầu vào giới hạn, không cần tạo tải lớn

Giới hạn 64/256 giúp kiểm tra biên bằng vài chuỗi nhỏ. Với decode, hãy thử mảng, số, field dư, phiên bản khác, ký tự điều khiển và chuỗi dài 257 đơn vị mã. Với draft, thử đúng 64 và 65. Không tạo dữ liệu megabyte, không điền quota và không lặp theo thời gian để gây áp lực bộ nhớ.

Khi kiểm tra `snapshot()`, sửa object trả về rồi gọi lại; state nội bộ không được thay. Các trường snapshot hiện đều là primitive, nên spread là đủ cho hợp đồng này. Nếu sau này thêm mảng hay object lồng, phải sửa cả phép sao chép và test, không coi shallow copy tự nhiên thành deep copy.

### 7.4. Bằng chứng thực hiện và ranh giới

Bản bài được kiểm tra từ chính các khối mã đã lưu trên **Node v24.24.0**: bộ công bố **61 assertions PASS**, **90 assertions bổ sung PASS** cho schema, xóa, request, snapshot và kết quả đến muộn; cả năm lời giải chạy PASS. Hai HTML script và tám khối JavaScript parse PASS, khối JSON parse PASS; 11 fenced blocks đóng đủ. Một DOM/event shim có **32 assertions PASS** cho render, nút xác nhận, chuyển cảnh, nhánh lỗi và nút chạy tự kiểm tra. Các primitive mạng và storage native được chặn trong shim, số lần gọi bằng **0**; không có yêu cầu persistence thật.

Ở vòng rà soát độc lập Phase 2, bộ công bố **61 assertions** được chạy lại từ Markdown đã lưu. Thêm **139 assertions logic/biên**, **44 assertions DOM/event-shim** và **32 assertions trong toàn bộ snippet, gồm năm lời giải**, đều PASS; 10 đơn vị JavaScript/script compile và JSON parse PASS. Các ca bổ sung kiểm cổng xác nhận chặt, không lặp sau false/lỗi, thất bại xóa giữ RAM, schema lạ không bị vượt qua bằng restore, resolve/reject sau dispose và cảnh mới không nhận render cũ. Bẫy truy cập storage/mạng native trong shim có số lần gọi **0**. Toàn bộ 11 fenced blocks của Phase 1 được giữ nguyên byte; đây vẫn chỉ là bằng chứng offline.

Các mục sau **chưa được kiểm thử native**: hành vi dialog, cấp/thu hồi quyền, secure context của một deployment, eviction, persistence qua khởi động, private browsing, quota thật, trình bày CSS, bàn phím và công nghệ hỗ trợ. Không dùng kết quả Node hay DOM shim để đổi những mục đó thành pass.

Khi kiểm tra trình duyệt thật ở một giai đoạn riêng, hãy dùng profile và dữ liệu học tập được phép, ghi rõ phiên bản và từng thao tác. Việc không thấy dữ liệu sau một hành động chỉ là một quan sát của ca thử, không đủ để xây bộ dò chế độ duyệt. Bài này không cung cấp hoặc chạy quy trình nhận diện ấy.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc quyết định sai | Nguyên nhân và hệ quả | Cách sửa kiểm chứng được |
| --- | --- | --- |
| Hiện “đã sao lưu” sau request trả true | Trộn chính sách bucket với một bản sao dữ liệu độc lập | Giữ `backupConfirmed` riêng; test request không tạo preview hay ghi dữ liệu |
| Load tự thay draft | Coi thao tác quan sát là ý định bỏ chỉnh sửa | Tách `load()` và `useStored()`; test draft vẫn là chuỗi mới sau đọc |
| Gắn nhãn riêng tư khi có lỗi | Suy nguyên nhân từ một tín hiệu nhiều nghĩa | Trả `unavailable` hoặc `error`; không tạo trường phân loại người dùng |
| Gọi provider ngoài try | Lỗi khi lấy đối tượng vượt khỏi đường xử lý | Tiêm provider, gọi bên trong try; fixture `blocked` phải không làm vỡ UI |
| Dùng `if (value)` cho kết quả adapter | Mock sai kiểu vẫn được coi là thành công | Kiểm tra `typeof value === "boolean"`; fixture `bad-result` phải bị chặn |
| Request mỗi lần lưu | Một thao tác dữ liệu kéo theo hành động quyền ngoài ý định | Lưu không gọi manager; kiểm tra request counter bằng 0 sau save |
| Lặp request tới khi true | Thiết kế chỉ chấp nhận một kết quả mong muốn | Ghi lại lần thử trong cảnh; false vẫn là kết quả hoàn chỉnh |
| Ghi đè JSON lạ bằng mặc định | Nhầm parse/validate thất bại với không có bản ghi | Giữ `invalid`; chặn save và giữ nguyên chuỗi cũ |
| Xóa mọi khóa để phục hồi | Adapter có quá nhiều quyền và không biết phạm vi | Chỉ expose đúng lệnh trên KEY; sentinel phải còn sau forget |
| Xóa rồi tự phục hồi preview | Hành vi tiện lợi phủ định yêu cầu xóa | Bỏ cả preview của lab; test restore trả `no-preview` |
| Render cảnh mới bằng Promise cũ | Thiếu ownership của kết quả bất đồng bộ | Token thế hệ trong model và identity trong view |
| Test mock pass nên tuyên bố persistence native pass | Trộn môi trường với ý nghĩa bằng chứng | Ghi rõ scope logic; giữ native quota/eviction/private mode là NOT_TESTED |

Các lỗi trên là những quyết định có thể phát hiện bằng test, không chỉ là các câu nên tránh trong tài liệu. Khi một thay đổi code phá một bất biến, thêm ca hồi quy nhỏ đúng chỗ thay vì tăng kích thước fixture.

## Bài thực hành

Mỗi bài dùng một fixture mới với dữ liệu tổng hợp. Không nối adapter native, không thêm dữ liệu cá nhân và không tạo mạng, tệp hoặc đo dung lượng. Chạy phần đề trước khi mở lời giải.

### Bài 1. Một trạng thái true, bốn điều chưa biết

Tạo ca `persistent`, gọi inspect nhưng chưa gọi load hoặc save. Liệt kê bốn điều chưa được xác nhận về ghi chú và backup. Viết assertion cho kết quả policy, việc không gọi ghi, snapshot chưa có và backup chưa được xác nhận.

### Bài 2. Ghi lỗi phải giữ hai phiên bản rõ ràng

Tạo ca `write-blocked`, đọc kho, đổi draft thành `Ôn sự kiện` rồi lưu. Kiểm tra mã lỗi, draft mới, snapshot cũ và chuỗi kho cũ. Không yêu cầu persistence để chữa lỗi trong ca này.

### Bài 3. Không tự tạo lại sau xóa

Tạo ca `best`, đọc, dùng snapshot làm draft và tạo preview. Xóa có xác nhận. Chứng minh đúng khóa đã mất, sentinel còn, preview mất, restore thất bại và không có lần ghi phát sinh.

### Bài 4. Promise đến muộn sau khi view kết thúc

Tiêm manager có `persist()` chờ một Promise do bạn điều khiển. Bắt đầu request có xác nhận, dispose controller rồi cho Promise trả true. Kiểm tra kết quả trả `stale`, state policy không thành `persistent` và không có thao tác ghi. Không dùng timer hoặc API quyền thật.

### Bài 5. Đọc thiếu không được xóa draft hoặc tự gán nguyên nhân

Tạo ca `missing`, đặt draft `Đọc lại bài Fetch`, load và kiểm tra draft không đổi, readCode là `missing`, snapshot là null, bộ đếm request bằng 0. Giải thích vì sao câu “trình duyệt đã thu hồi vì bạn dùng chế độ riêng tư” không được chứng minh.

<details>
<summary>Mở lời giải Bài 1–5</summary>

**Bài 1.** Kết quả policy không chứng minh hiện có một bản ghi hợp lệ, đã có lần ghi mới, bản nháp đang được bảo vệ ngoài RAM, hoặc có bản sao phục hồi độc lập. Trong hợp đồng lab, có thể kiểm tra như sau:

```javascript
(async () => {
  const L = globalThis.PersistenceLab;
  const f = L.makeFixture("persistent"), m = L.createNotebook(f);
  console.assert((await m.inspect()).code === "persistent");
  console.assert(f.counts().writes === 0);
  console.assert(m.snapshot().saved === null);
  console.assert(m.snapshot().backupConfirmed === false);
})();
```

`readCode` còn `unchecked`; `saved === null` ở đây là chưa quan sát snapshot, không phải bằng chứng Map thực sự vắng.

**Bài 2.** Ghi không được xác nhận, nhưng việc sửa draft là một thao tác khác đã thành công:

```javascript
(() => {
  const L = globalThis.PersistenceLab;
  const f = L.makeFixture("write-blocked"), m = L.createNotebook(f);
  m.load();
  const rawBefore = f.peekOwned();
  m.setDraft("Ôn sự kiện");
  console.assert(m.save().code === "write-error");
  console.assert(m.snapshot().draft === "Ôn sự kiện");
  console.assert(m.snapshot().saved === "Ôn DOM");
  console.assert(f.peekOwned() === rawBefore);
  console.assert(f.counts().requests === 0);
})();
```

Đổi request thành true không phải cách sửa cho fixture cố định này. Tách phép thử giúp tránh xây đường xin quyền không liên quan.

**Bài 3.** Đừng chỉ test remove được gọi. Cần kiểm tra hậu điều kiện và không có đường tự viết lại:

```javascript
(() => {
  const L = globalThis.PersistenceLab;
  const f = L.makeFixture("best"), m = L.createNotebook(f);
  m.load(); m.useStored(); m.makePreview();
  console.assert(m.forget(true).code === "removed");
  console.assert(f.peekOwned() === null);
  console.assert(f.peekOther() === "giữ nguyên");
  console.assert(m.snapshot().preview === null);
  console.assert(m.restorePreview().code === "no-preview");
  console.assert(f.counts().writes === 0);
})();
```

Lệnh xóa chỉ thuộc lab; nó không tuyên bố điều khiển mọi vị trí mà người khác có thể đã sao chép.

**Bài 4.** Gate nhỏ giúp xác định thứ tự mà không đợi thời gian thực:

```javascript
(async () => {
  const L = globalThis.PersistenceLab;
  const f = L.makeFixture("best");
  let finish;
  const manager = { persist: () => new Promise(resolve => { finish = resolve; }) };
  const m = L.createNotebook({ getStore:f.getStore, getManager:() => manager });
  const pending = m.request(true);
  console.assert(m.snapshot().persistenceBusy === true);
  m.dispose();
  finish(true);
  console.assert((await pending).code === "stale");
  console.assert(m.snapshot().persistence === "unknown");
  console.assert(f.counts().writes === 0);
})();
```

Promise tại manager vẫn resolve. Điều được chặn là commit vào controller đã bỏ, không phải tác động của một API quyền thật.

**Bài 5.** Thiếu bản ghi là kết quả đọc, không phải nguyên nhân:

```javascript
(() => {
  const L = globalThis.PersistenceLab;
  const f = L.makeFixture("missing"), m = L.createNotebook(f);
  m.setDraft("Đọc lại bài Fetch");
  console.assert(m.load().code === "missing");
  console.assert(m.snapshot().draft === "Đọc lại bài Fetch");
  console.assert(m.snapshot().saved === null);
  console.assert(m.snapshot().readCode === "missing");
  console.assert(f.counts().requests === 0);
})();
```

Trong fixture, chính người viết đã cấu hình khóa vắng. Ứng dụng chỉ nhận null; không có thêm dữ kiện nào để kết luận về chế độ duyệt hoặc chính sách thu hồi.

</details>

## Câu hỏi tự kiểm tra

1. `persisted()` và `persist()` khác nhau ở ý định gọi như thế nào?
2. Tại sao `saved === null` khi chưa load khác với `readCode === "missing"`?
3. Nếu tạo preview rồi đổi draft, preview có còn đại diện nội dung mới không?
4. Vì sao không chuyển dữ liệu sang một kho khác khi người dùng yêu cầu xóa?
5. Node chạy đúng tất cả assertion của lab có chứng minh dialog quyền hoạt động trên trình duyệt không?
6. Khi request cũ resolve true sau dispose, điều gì có thể vẫn xảy ra tại adapter và điều gì không được xảy ra trong controller?

<details>
<summary>Mở đáp án Câu 1–6</summary>

1. Kiểm tra là quan sát; yêu cầu là một hành động có thể xin hoặc được xem xét quyền. Trong lab, hai nút được tách và chỉ request đi qua xác nhận rõ ràng.
2. Trường đầu có thể chỉ là chưa có bằng chứng. Trường sau nói một lần đọc đã trả vắng. Cả hai vẫn không tự xác định nguyên nhân hoặc chế độ duyệt.
3. Không. Preview giữ snapshot lúc tạo. `previewMatchesDraft` so sánh với draft hiện tại để tránh gọi một bản xem cũ là bản mới; cả hai vẫn cùng ở RAM.
4. Hành động đó phủ định phạm vi và ý định xóa. Lab bỏ preview và không tự ghi lại; sản phẩm phải tôn trọng lựa chọn thay vì thay đường lưu để giữ thông tin.
5. Không. Những assertion ấy kiểm tra object mô phỏng, Promise và logic controller. Dialog, quyền, native storage, quota, rendering, bàn phím và AT là bằng chứng khác chưa có trong bài.
6. Công việc ở adapter có thể vẫn hoàn tất vì dispose không phải cơ chế thu hồi tác động nền tảng. Controller cũ không được đổi trạng thái policy hoặc render kết quả vào cảnh mới; nó trả `stale`.

</details>

## Checklist trước khi xuất bản

- [ ] Tách được bản nháp, snapshot, kết quả ghi, policy và khả năng phục hồi.
- [ ] Không gọi request quyền khi tải trang, khi load hoặc khi save trong demo.
- [ ] Có cổng xác nhận rõ cho request và không tự lặp để đạt true.
- [ ] Provider nằm trong try; thiếu method khác với lời gọi reject.
- [ ] Kết quả policy phải là boolean, không ép truthy.
- [ ] Missing, invalid và unavailable không bị gộp thành một nguyên nhân.
- [ ] Load không tự xóa draft; dùng snapshot là hành động riêng.
- [ ] Ghi lỗi giữ draft và snapshot cũ theo hợp đồng mock.
- [ ] JSON chưa hiểu không bị ghi đè bằng mặc định.
- [ ] Xóa chỉ đúng KEY, giữ sentinel và không tự phục hồi preview.
- [ ] Dispose và view identity chặn kết quả policy đến muộn.
- [ ] Báo cáo kiểm thử nói rõ mock/RAM/Node và những phần native chưa thử.

## Tổng kết

Chất lượng của tính năng lưu trữ không chỉ nằm ở nhánh thành công. Ở lab này, kết quả quan trọng nhất là có thể chỉ vào từng trạng thái và nói đúng nó chứng minh điều gì, đặc biệt khi kho vắng, ghi lỗi hoặc người dùng muốn xóa.

Một thiết kế tốt không cần biết người dùng đang duyệt theo chế độ nào để cho họ tiếp tục sửa một bản nháp. Nó cũng không gọi một bản xem JSON trong cùng RAM là sao lưu, không dùng persistence thay cho kết quả ghi, và không lấy test mock thay cho bằng chứng native. Giữ những ranh giới đó rõ ngay trong model sẽ giúp giao diện tránh hứa quá mức khi gắn một adapter thật sau này.

## Tài liệu tham khảo

Các nguồn sơ cấp và tài liệu chính thức dưới đây được đối chiếu ngày **17-12-2026**. Chính sách engine và hỗ trợ phương thức có thể thay đổi; bài không đóng đinh quota, lịch eviction hay bảng hành vi private mode.

1. [WHATWG Storage Standard: API, persistence permission và mô hình bucket](https://storage.spec.whatwg.org/#api): tra kiểu trả về, phạm vi expose và giới hạn bảo vệ của persistence.
2. [WHATWG HTML Standard: Web Storage và các getter có thể thất bại](https://html.spec.whatwg.org/multipage/webstorage.html): tra kết quả đọc vắng và lỗi lấy kho, không suy nguyên nhân từ fixture.
3. [WebKit: Updates to Storage Policy, 2023](https://webkit.org/blog/14403/updates-to-storage-policy/). Đây là chính sách được công bố cho engine, không phải hằng số chung của Web.
4. [Mozilla: Private Browsing](https://support.mozilla.org/en-US/kb/private-browsing-use-firefox-without-history). Tài liệu sản phẩm về kỳ vọng của người dùng, không dùng để viết bộ dò.
5. [W3C Privacy Principles](https://www.w3.org/TR/privacy-principles/#data-minimization): cơ sở cho giảm thiểu dữ liệu và quyền tự quyết.
6. [ECMAScript: JSON.parse](https://tc39.es/ecma262/multipage/structured-data.html#sec-json.parse): cú pháp và phép dựng giá trị, không phải schema ghi chú.
7. [W3C Indexed Database API 3.0: transaction lifecycle](https://www.w3.org/TR/IndexedDB/#transaction-lifecycle): hợp đồng cần đọc nếu thay mock bằng tầng giao dịch; bài không triển khai tầng đó.
8. [web.dev: Persistent storage, 2020](https://web.dev/articles/persistent-storage): hướng dẫn thiết kế thời điểm xin persistence; không dùng các chi tiết triển khai cũ làm bảng tương thích hiện tại.
