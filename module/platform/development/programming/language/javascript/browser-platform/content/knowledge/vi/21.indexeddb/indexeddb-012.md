# Tổ chức lớp truy cập IndexedDB và chiến lược dọn dữ liệu

> **Trọng tâm bài học:** Đặt một ranh giới nhỏ giữa giao diện, chính sách dữ liệu và cơ chế giao dịch để việc đọc, sửa và dọn dữ liệu có kết quả kiểm chứng được. **Nguyên tắc cốt lõi:** Chỉ công bố kết quả sau điểm hoàn tất, chỉ dọn đúng các bản ghi đã được xem trước và chấp thuận, đồng thời bảo toàn dữ liệu chưa hiểu hoặc không thuộc phạm vi sở hữu.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Chia trách nhiệm giữa controller, repository, adapter và nguồn dữ liệu, không để view giữ transaction hay connection.
2. Thiết kế kết quả phân biệt dữ liệu thiếu, hết hạn, xung đột, thao tác đang chờ và lỗi hoàn tất.
3. Đọc một bản ghi thành snapshot, sửa theo revision và không dùng trạng thái giao diện làm bằng chứng đã lưu.
4. Tạo kế hoạch dọn nhỏ, có hạn dùng, giữ danh sách khóa cố định và yêu cầu xác nhận riêng.
5. Kiểm tra lại owner, schema, revision và thời hạn trong cùng đơn vị thay đổi trước khi dọn.
6. Kiểm thử chính sách bằng fixture hữu hạn, nêu rõ phần chưa được chứng minh về IndexedDB thật, nhiều tab, độ bền và xóa vật lý.

## 1. Bắt đầu từ một lời hứa của giao diện

Một trang học tập giữ vài nhãn bài gần đây. Người học muốn đổi nhãn một mục còn hạn, xem trước các mục cũ và tự quyết định có dọn chúng hay không. Dữ liệu có thể được thay đổi giữa lúc xem trước và lúc xác nhận. Trang cũng có thể kết thúc lượt sử dụng trong khi một thao tác chưa có kết quả.

Nếu mỗi nút tự mở database, tự bắt lỗi và tự cập nhật bảng, các câu hỏi quan trọng sẽ nằm rải rác:

- Ai kiểm tra cấu trúc bản ghi trước khi đưa vào view?
- Ai biết một kết quả mới chỉ là kết quả request, chưa phải kết cục transaction?
- Ai giữ danh sách đã được đồng ý dọn, thay vì quét lại và dọn thêm?
- Ai chịu trách nhiệm với kết quả đến muộn sau khi view không còn dùng repository?
- Khi lỗi, có vô tình chuyển từ dọn hai khóa sang xóa cả store không?

Bài này chọn một đầu ra cụ thể: một **phòng thí nghiệm truy cập dữ liệu trong RAM**, có thể quan sát trạng thái trước và sau điểm chốt. Không có database, cookie, tệp, tài khoản hoặc mạng thật. Mọi giá trị là dữ liệu tổng hợp cố định. Nút Dọn chỉ bỏ phần tử khỏi Map riêng của trang mẫu.

Đừng coi mô hình này là polyfill IndexedDB. Nó cho phép chủ động giữ một thao tác ở trạng thái pending để học hợp đồng. Nó không tái tạo task source, lock, transaction activity hay I/O của trình duyệt. Việc đặt lớp truy cập ở đâu là thiết kế ứng dụng; việc adapter native phải tuân theo vòng đời IndexedDB là một nghĩa vụ khác.

### 1.1. Một hành trình có thể đối chiếu

1. Bấm **Đọc d3**. Repository nhận thao tác, nhưng view chưa báo đọc xong.
2. Bấm **Chốt một thao tác RAM**. Sau kết quả COMPLETE, view nhận một snapshot.
3. Chọn nhãn khác, bấm **Lưu nhãn d3**, rồi chốt. Revision tăng một, dữ liệu đã chốt mới thay đổi.
4. Bấm **Xem trước dọn**, rồi chốt. Kế hoạch chỉ chứa d1 và d2.
5. Chọn khóa muốn dọn, tích xác nhận, bấm **Dọn phần đã chọn**, rồi chốt.
6. Quan sát d3, f1, u1 và tùy chọn chung còn nguyên. Không có lệnh dọn mọi bản ghi còn lại.

Điểm đáng học không nằm ở số nút. Nó nằm ở quyền quyết định của từng tầng và bằng chứng mà một nhãn trạng thái được phép sử dụng.

## 2. Bốn tầng, bốn loại trách nhiệm

| Tầng | Nhận gì | Trả gì | Không nên sở hữu |
| --- | --- | --- | --- |
| Controller/view | Ý định người học, lựa chọn khóa, xác nhận | Trạng thái chờ và kết quả hiển thị | Connection, transaction, quy tắc quét/xóa |
| Repository | Lệnh có ý nghĩa: đọc mục, lưu nhãn, xem trước, dọn phần chọn | DTO hoặc mã kết quả của tính năng | DOM, hộp thoại quyền, thông báo tự động |
| Adapter | Một đơn vị đọc hoặc thay đổi, phạm vi và điều kiện áp dụng | Kết quả sau biên hoàn tất hoặc lỗi | Quyết định dữ liệu nào được người dùng cho phép dọn |
| Kho | Bản ghi và cơ chế nhất quán của nó | Snapshot/kết cục theo API | Ý nghĩa nhãn UI hoặc sự chấp thuận của con người |

Repository là một giao diện theo nhu cầu ứng dụng, không phải bản sao của toàn bộ object store API. `cleanupSelected(...)` diễn đạt rõ hơn `executeAnything(callback)`. View không cần biết tên store, mode hay cách tạo request để yêu cầu một thao tác hợp lệ.

Adapter native giữ connection riêng, tạo transaction ngắn theo từng đơn vị việc. Kết quả request có thể là ứng viên; xác nhận thành công của transaction dựa vào complete, vì transaction còn có thể thất bại sau success của request. Thay đổi trong transaction bị abort không được xem là đã chốt. Đây là các ranh giới cần giữ khi nối hợp đồng mẫu sang nền tảng thật. [W3C IndexedDB: lifecycle và transaction](https://w3c.github.io/IndexedDB/#transaction-lifecycle).

Không truyền transaction ra view để người gọi giữ và tiếp tục dùng tùy ý. Một handle JavaScript còn tồn tại không có nghĩa transaction vẫn nhận request. Hỏi người dùng, chuẩn bị dữ liệu ngoài kho và dựng kế hoạch trước; không kéo dài transaction chỉ để chờ một quyết định giao diện.

### 2.1. Một hợp đồng kết quả, không phải một boolean

Repository mẫu trả object theo một trong hai dạng:

- `{ ok: true, code: "COMPLETE", value: ... }`: đơn vị việc của adapter đã chốt theo hợp đồng mock.
- `{ ok: false, code: "CONFLICT" }` hoặc một mã khác: không được hiển thị thành công.

Trong đó `value` của đọc có thể là `{ kind: "missing" }`, `{ kind: "expired" }` hoặc `{ kind: "found", row }`. Thiếu và hết hạn không làm chương trình vỡ, nhưng cũng không phải cùng một dữ kiện. Đọc mục hết hạn không tự động dọn nó.

`COMPLETE` trong demo không có nghĩa đã ghi đĩa, đã đồng bộ máy khác hoặc dữ liệu sẽ tồn tại mãi. Đây là nhãn được cố ý giới hạn vào adapter RAM. Mọi tầng phải giữ nguyên phạm vi này khi diễn giải kết quả.

## 3. Hợp đồng dữ liệu và kế hoạch dọn

### 3.1. Fixture cố định

Đồng hồ mô phỏng bắt đầu ở 100 đơn vị logic. Không quy đổi thành giây thực hay dùng thời gian hệ thống.

| id | owner | version | rev | expiresAt | Nhãn | Vai trò |
| --- | --- | --- | --- | --- | --- | --- |
| d1 | A | 1 | 1 | 80 | DOM | Hết hạn trước mốc xem trước |
| d2 | A | 1 | 1 | 100 | Events | Hết hạn đúng biên |
| d3 | A | 1 | 1 | 130 | Forms | Còn hạn |
| f1 | B | 1 | 1 | 10 | Khác lượt | Không thuộc owner A |
| u1 | A | 2 | 1 | 20 | Chưa hiểu | Schema chưa được bài hỗ trợ |

Ngoài Map `notes` còn có Map tùy chọn chung với khóa `density`. Repository chỉ có quyền thao tác trên `notes`; phần tùy chọn được đưa vào debug snapshot để chứng minh nó không đổi. Owner A/B chỉ là token fixture, **không phải danh tính đã xác thực hay ranh giới bảo mật**.

Hợp đồng version 1 cho phép đúng sáu field: id, owner, version, rev, expiresAt, label. Label tối đa 24 code unit trong bài; revision là số nguyên an toàn dương; expiresAt là số nguyên an toàn không âm. Giới hạn này là lựa chọn của lab, không phải giới hạn của IndexedDB.

### 3.2. Ba mốc thời gian khác nhau

- `expiresAt`: thời điểm bản ghi không còn được tính năng dùng như dữ liệu mới.
- `createdAt`: mốc chụp của kế hoạch dọn.
- Thời hạn kế hoạch: tối đa 20 đơn vị từ `createdAt`, nhằm không dùng một quyết định cũ quá lâu.

Một record vừa hết hạn sau lúc xem trước **không tự gia nhập kế hoạch**. Người dùng mới chỉ nhìn và chọn từ danh sách cũ. Khi cần dọn record mới, phải xem trước lại.

Nếu đồng hồ lùi về trước mốc kế hoạch, bài từ chối kế hoạch. Đây là chính sách xác định của demo. Trong ứng dụng thật, lựa chọn đồng hồ, timezone, đồng bộ thời gian và cách xử lý sai lệch phải được thiết kế riêng. Thời hạn không thay thế việc kiểm tra lại bản ghi hiện tại.

### 3.3. Kế hoạch giữ ở đâu?

Repository giữ bản kế hoạch riêng trong RAM. View chỉ nhận summary có id, mốc, khóa và revision để hiển thị. Sửa summary không sửa được kế hoạch nội bộ. Lệnh dọn chỉ nhận id kế hoạch, tập khóa đã chọn và boolean xác nhận.

Đây không phải token chống tấn công, không phải sự chấp thuận pháp lý, cũng không phải API phân quyền. Nó là cách giới hạn một ý định giao diện vào đúng danh sách mà repository đã chuẩn bị.

```mermaid
flowchart TD
  A[Ý định từ view] --> B{Repository còn nhận việc?}
  B -- Không --> C[CLOSED]
  B -- Có --> D{Đang có việc pending?}
  D -- Có --> E[BUSY]
  D -- Không --> F{Đọc hay thay đổi?}
  F -- Xem trước --> G[Đọc fixture nhỏ và lọc đúng owner/schema/hạn]
  G --> H[Chốt đọc rồi tạo kế hoạch riêng trong RAM]
  H --> I[Người học chọn khóa và xác nhận]
  I --> J[Kiểm id, tuổi và tập con của kế hoạch]
  J --> K[Đơn vị thay đổi kiểm lại mọi bản ghi đã chọn]
  K --> L{Mọi điều kiện còn đúng?}
  L -- Không --> M[CONFLICT và không dọn phần nào]
  L -- Có --> N[Chuẩn bị dọn đúng khóa]
  N --> O{Adapter chốt thành công?}
  O -- Không --> P[Giữ trạng thái đã chốt trước]
  O -- Có --> Q[COMPLETE và báo số mục]
  F -- Đọc mục --> R[Snapshot hoặc missing/expired/unsupported]
  R --> O
```

## 4. Ví dụ hoàn chỉnh: repository lab chỉ dùng RAM

### 4.1. Cách chạy và giới hạn

Lưu nguyên khối HTML dưới đây vào một tài liệu học tập riêng rồi mở bằng trình duyệt có JavaScript. Trang không cần thư viện hay máy chủ, không tải tài nguyên bên ngoài, không đọc storage của trang khác. Không dán mã vào DevTools của trang đang có dữ liệu thật.

Để đối chiếu lỗi commit, chọn **Lỗi chốt thay đổi** rồi bấm **Tạo fixture mới**. Đọc và xem trước vẫn dùng được; chỉ đơn vị readwrite bị chặn tại điểm chốt. Chọn **Lỗi đọc mock** để thấy kế hoạch không được dựng khi việc đọc chưa thành công.

**Thay d1 ngoài repository** là thao tác fixture, chỉ được phép khi port đang rảnh. Nó tăng revision, minh họa dữ liệu thay đổi sau preview; nó không mô phỏng một write chen vào giữa cùng transaction. Không dùng nó để suy luận về isolation native.

```html
<!doctype html>
<html lang="vi">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Repository và dọn dữ liệu: RAM lab</title>
<style>
  body { font: 1rem/1.5 system-ui, sans-serif; max-width: 68rem; margin: 1.5rem auto; padding: 0 1rem; }
  h1 { font-size: 1.6rem; }
  fieldset { margin: 1rem 0; padding: .8rem; }
  button, select { font: inherit; margin: .25rem; }
  label { display: inline-block; margin: .3rem .7rem .3rem 0; }
  pre { overflow: auto; padding: .8rem; background: #f0f2f4; border: 1px solid #68717a; }
  #status { min-height: 2rem; font-weight: 600; }
  .notice { border-left: .3rem solid #315d80; padding: .7rem; }
</style>
<h1>Lớp truy cập và dọn đúng phần đã chọn</h1>
<p class="notice">Mô phỏng RAM, không có IndexedDB, cookie, dữ liệu cá nhân hay mạng thật.</p>
<fieldset>
  <legend>1. Tạo một fixture độc lập</legend>
  <label>Chế độ
    <select id="fault">
      <option value="none">Bình thường</option>
      <option value="commit">Lỗi chốt thay đổi</option>
      <option value="read">Lỗi đọc mock</option>
    </select>
  </label>
  <button id="reset" type="button">Tạo fixture mới</button>
</fieldset>
<fieldset>
  <legend>2. Đọc và sửa nhãn còn hạn</legend>
  <button id="load" type="button">Đọc d3</button>
  <label>Nhãn mới
    <select id="label">
      <option>DOM</option><option>Events</option><option>Forms</option>
    </select>
  </label>
  <button id="save" type="button">Lưu nhãn d3</button>
</fieldset>
<fieldset>
  <legend>3. Xem trước, chọn và xác nhận dọn trong RAM</legend>
  <button id="preview" type="button">Xem trước dọn</button>
  <label><input id="d1" type="checkbox">Chọn d1</label>
  <label><input id="d2" type="checkbox">Chọn d2</label>
  <label><input id="consent" type="checkbox">Tôi xác nhận dọn đúng phần đã chọn trong fixture</label>
  <button id="clean" type="button">Dọn phần đã chọn</button>
</fieldset>
<fieldset>
  <legend>4. Điều khiển điểm chốt và tình huống biên</legend>
  <button id="finish" type="button">Chốt một thao tác RAM</button>
  <button id="edit" type="button">Thay d1 ngoài repository</button>
  <button id="time" type="button">Đưa clock tới 121</button>
  <button id="end" type="button">Kết thúc dùng repository</button>
  <button id="test" type="button">Chạy kiểm thử core</button>
</fieldset>
<p id="status" role="status" aria-live="polite"></p>
<h2>Hợp đồng repository</h2><pre id="view"></pre>
<h2>Debug fixture, không phải API của ứng dụng</h2><pre id="raw"></pre>
<script>
"use strict";
(() => {
  const KEYS = Object.freeze(["d1", "d2", "d3", "f1", "u1"]);
  const LABELS = Object.freeze(["DOM", "Events", "Forms"]);
  const copy = value => value === undefined ? undefined : JSON.parse(JSON.stringify(value));
  class LabError extends Error {
    constructor(code) { super(code); this.code = code; }
  }
  const fail = code => { throw new LabError(code); };
  const safeInt = n => Number.isSafeInteger(n) && n >= 0;
  function known(row) {
    return row !== null && typeof row === "object" && !Array.isArray(row) &&
      Object.keys(row).sort().join(",") === "expiresAt,id,label,owner,rev,version" &&
      KEYS.includes(row.id) && ["A", "B"].includes(row.owner) && row.version === 1 &&
      Number.isSafeInteger(row.rev) && row.rev >= 1 && safeInt(row.expiresAt) &&
      typeof row.label === "string" && row.label.length <= 24;
  }
  function seededRows() {
    return [
      { id: "d1", owner: "A", version: 1, rev: 1, expiresAt: 80, label: "DOM" },
      { id: "d2", owner: "A", version: 1, rev: 1, expiresAt: 100, label: "Events" },
      { id: "d3", owner: "A", version: 1, rev: 1, expiresAt: 130, label: "Forms" },
      { id: "f1", owner: "B", version: 1, rev: 1, expiresAt: 10, label: "Khác lượt" },
      { id: "u1", owner: "A", version: 2, rev: 1, expiresAt: 20, label: "Chưa hiểu" }
    ];
  }
  function makePort(fault = "none") {
    if (!["none", "read", "commit"].includes(fault)) fail("BAD_FIXTURE");
    let rows = new Map(seededRows().map(row => [row.id, copy(row)]));
    const preferences = new Map([["density", "comfortable"]]);
    let pending = null;
    let closed = false;
    const stats = { started: 0, staged: 0, committed: 0, aborted: 0 };
    function run(mode, job, current) {
      if (closed) return Promise.reject(new LabError("PORT_CLOSED"));
      if (pending) return Promise.reject(new LabError("PORT_BUSY"));
      if (!["readonly", "readwrite"].includes(mode)) return Promise.reject(new LabError("BAD_MODE"));
      const working = new Map([...rows].map(([k, v]) => [k, copy(v)]));
      stats.started += 1;
      const readGuard = () => { if (fault === "read") fail("READ_FAILED"); };
      const writeGuard = () => { if (mode !== "readwrite") fail("READONLY"); };
      let result;
      try {
        result = job(Object.freeze({
          get(key) { readGuard(); return copy(working.get(key)); },
          list() { readGuard(); return [...working.values()].map(copy); },
          put(row) { writeGuard(); working.set(row.id, copy(row)); stats.staged += 1; },
          remove(key) { writeGuard(); working.delete(key); stats.staged += 1; }
        }));
        if (result && typeof result.then === "function") fail("ASYNC_JOB");
      } catch (error) {
        stats.aborted += 1;
        return Promise.reject(error);
      }
      return new Promise((resolve, reject) => {
        pending = { mode, working, result: copy(result), current, resolve, reject };
      });
    }
    function finish() {
      if (!pending) return false;
      const job = pending;
      pending = null;
      try {
        if (!job.current()) fail("REVOKED");
        if (job.mode === "readwrite" && fault === "commit") fail("COMMIT_FAILED");
        if (job.mode === "readwrite") rows = job.working;
        stats.committed += 1;
        job.resolve(copy(job.result));
      } catch (error) {
        stats.aborted += 1;
        job.reject(error);
      }
      return true;
    }
    return Object.freeze({
      run, finish,
      close() { closed = true; },
      pending: () => pending !== null,
      inspect: () => ({ notes: [...rows.values()].map(copy), preferences: [...preferences], stats: { ...stats } }),
      changeD1() {
        if (pending || closed) return false;
        const row = rows.get("d1");
        if (!row || row.rev >= 3) return false;
        rows.set("d1", { ...row, rev: row.rev + 1, label: "Đã đổi" });
        return true;
      }
    });
  }
  function makeRepository(port, clock) {
    let active = true;
    let generation = 1;
    let busy = false;
    let plan = null;
    let nextPlan = 1;
    const owner = "A";
    const codeOf = error => error instanceof LabError ? error.code : "INTERNAL";
    const now = () => { const n = clock(); if (!safeInt(n)) fail("BAD_CLOCK"); return n; };
    const no = code => ({ ok: false, code });
    const current = ticket => active && ticket === generation;
    async function operate(mode, work) {
      if (!active) return no("CLOSED");
      if (busy) return no("BUSY");
      const ticket = generation;
      busy = true;
      try {
        const value = await port.run(mode, work, () => current(ticket));
        // Không biến kết quả tới muộn thành dữ liệu của view mới.
        if (!current(ticket)) return no("OUTDATED");
        return { ok: true, code: "COMPLETE", value };
      } catch (error) {
        return no(codeOf(error));
      } finally {
        busy = false;
      }
    }
    function readKind(row, at) {
      if (row === undefined) return { kind: "missing" };
      if (!known(row)) return { kind: "unsupported" };
      if (row.owner !== owner) return { kind: "not-owned" };
      if (row.expiresAt <= at) return { kind: "expired" };
      return { kind: "found", row: copy(row) };
    }
    async function load(id) {
      if (!KEYS.includes(id)) return no("BAD_KEY");
      return operate("readonly", tx => readKind(tx.get(id), now()));
    }
    async function saveLabel(id, label, revision) {
      if (!KEYS.includes(id) || !LABELS.includes(label) || !Number.isSafeInteger(revision) || revision < 1) {
        return no("BAD_INPUT");
      }
      return operate("readwrite", tx => {
        const row = tx.get(id);
        const state = readKind(row, now());
        if (state.kind !== "found") fail("NOT_EDITABLE");
        if (row.rev !== revision) fail("CONFLICT");
        if (row.rev === Number.MAX_SAFE_INTEGER) fail("REV_LIMIT");
        const next = { ...row, label, rev: row.rev + 1 };
        tx.put(next);
        return { kind: "found", row: next };
      });
    }
    async function preview() {
      const result = await operate("readonly", tx => {
        const at = now();
        const candidates = tx.list().filter(row => known(row) && row.owner === owner && row.expiresAt <= at);
        if (candidates.length > 2) fail("BATCH_LIMIT");
        return { at, entries: candidates.map(({ id, rev, expiresAt }) => ({ id, rev, expiresAt })) };
      });
      if (!result.ok) return result;
      // Recheck sau await: end() có thể chạy trước continuation này.
      if (!active) return no("OUTDATED");
      plan = { id: nextPlan++, generation, createdAt: result.value.at, entries: copy(result.value.entries) };
      return { ok: true, code: "COMPLETE", value: { kind: "plan", ...copy(plan) } };
    }
    async function cleanupSelected(planId, selectedKeys, confirmed) {
      if (!active) return no("CLOSED");
      if (busy) return no("BUSY");
      if (confirmed !== true) return no("NEED_CONFIRMATION");
      if (!plan || plan.id !== planId || plan.generation !== generation) return no("NO_PLAN");
      if (!Array.isArray(selectedKeys) || selectedKeys.length < 1 || selectedKeys.length > 2 ||
          new Set(selectedKeys).size !== selectedKeys.length ||
          selectedKeys.some(key => !plan.entries.some(entry => entry.id === key))) return no("BAD_SELECTION");
      let at;
      try { at = now(); } catch (error) { return no(codeOf(error)); }
      if (at < plan.createdAt || at - plan.createdAt > 20) { plan = null; return no("PLAN_EXPIRED"); }
      const chosen = copy(plan.entries.filter(entry => selectedKeys.includes(entry.id)));
      const cutoff = plan.createdAt;
      plan = null; // Một kế hoạch được tiêu thụ bởi một lần thử hợp lệ.
      return operate("readwrite", tx => {
        for (const entry of chosen) {
          const row = tx.get(entry.id);
          if (!known(row) || row.owner !== owner || row.rev !== entry.rev ||
              row.expiresAt !== entry.expiresAt || row.expiresAt > cutoff) fail("CONFLICT");
        }
        for (const entry of chosen) tx.remove(entry.id);
        return { kind: "cleaned", removed: chosen.map(entry => entry.id) };
      });
    }
    return Object.freeze({
      load, saveLabel, preview, cleanupSelected,
      state: () => ({ active, busy, owner, generation, plan: copy(plan) }),
      end() {
        if (!active) return false;
        active = false;
        generation += 1;
        plan = null;
        port.close();
        return true;
      }
    });
  }
  function makeLab(fault = "none") {
    let time = 100;
    const port = makePort(fault);
    const repo = makeRepository(port, () => time);
    return Object.freeze({
      repo, port, time: () => time,
      advance() { time = 121; },
      async settle(promise) { port.finish(); return await promise; }
    });
  }
  async function publishedTests() {
    let count = 0;
    const check = (condition, name) => { count += 1; if (!condition) throw new Error(name); };
    const keys = lab => lab.port.inspect().notes.map(row => row.id).join(",");
    let lab = makeLab();
    const reading = lab.repo.load("d3");
    check(lab.repo.state().busy, "load pending");
    check(lab.port.pending(), "port pending");
    check((await lab.repo.preview()).code === "BUSY", "single flight");
    const found = await lab.settle(reading);
    check(found.value.kind === "found", "loaded");
    found.value.row.label = "chỉ sửa snapshot";
    check(lab.port.inspect().notes[2].label === "Forms", "copy boundary");
    check(!lab.repo.state().busy, "busy released");
    const saving = lab.repo.saveLabel("d3", "DOM", 1);
    check(lab.port.inspect().notes[2].rev === 1, "no early commit");
    const saved = await lab.settle(saving);
    check(saved.ok && saved.value.row.rev === 2, "save complete");
    check(lab.port.inspect().notes[2].label === "DOM", "committed label");
    check((await lab.repo.saveLabel("d3", "Events", 1)).code === "CONFLICT", "revision check");
    check((await lab.repo.load("other")).code === "BAD_KEY", "key allowlist");
    check((await lab.repo.saveLabel("d3", "other", 2)).code === "BAD_INPUT", "label allowlist");
    const planned = await lab.settle(lab.repo.preview());
    check(planned.value.entries.map(e => e.id).join(",") === "d1,d2", "fixed candidates");
    check(planned.value.createdAt === 100, "cutoff");
    const planId = planned.value.id;
    planned.value.entries[0].rev = 999;
    check(lab.repo.state().plan.entries[0].rev === 1, "private plan copy");
    check((await lab.repo.cleanupSelected(planId, ["d1"], false)).code === "NEED_CONFIRMATION", "consent");
    check((await lab.repo.cleanupSelected(planId, ["d3"], true)).code === "BAD_SELECTION", "subset only");
    check((await lab.repo.cleanupSelected(planId, ["d1", "d1"], true)).code === "BAD_SELECTION", "unique keys");
    const cleaning = lab.repo.cleanupSelected(planId, ["d2"], true);
    check(keys(lab) === "d1,d2,d3,f1,u1", "pending keeps committed");
    const cleaned = await lab.settle(cleaning);
    check(cleaned.value.removed.join(",") === "d2", "selected only");
    check(keys(lab) === "d1,d3,f1,u1", "preserve other records");
    check(lab.port.inspect().preferences[0][1] === "comfortable", "preserve other store");
    check((await lab.repo.cleanupSelected(planId, ["d1"], true)).code === "NO_PLAN", "one shot");
    lab = makeLab();
    const conflictPlan = await lab.settle(lab.repo.preview());
    check(lab.port.changeD1(), "fixture external edit");
    check((await lab.repo.cleanupSelected(conflictPlan.value.id, ["d1", "d2"], true)).code === "CONFLICT", "recheck");
    check(keys(lab) === "d1,d2,d3,f1,u1", "no partial cleanup");
    check(lab.port.inspect().notes[0].rev === 2, "preserve new revision");
    check(!lab.port.pending(), "error did not leave pending");
    lab = makeLab("commit");
    const failingPlan = await lab.settle(lab.repo.preview());
    const failing = lab.repo.cleanupSelected(failingPlan.value.id, ["d1", "d2"], true);
    check(lab.port.inspect().stats.staged === 2, "staged both");
    check((await lab.settle(failing)).code === "COMMIT_FAILED", "commit failure");
    check(keys(lab) === "d1,d2,d3,f1,u1", "rollback mock");
    check(!lab.repo.state().busy, "failure releases busy");
    lab = makeLab("read");
    check((await lab.repo.preview()).code === "READ_FAILED", "read failure");
    check(lab.repo.state().plan === null, "no plan from failed read");
    check(!lab.port.pending(), "no pending after read fault");
    lab = makeLab();
    const aged = await lab.settle(lab.repo.preview());
    lab.advance();
    check((await lab.repo.cleanupSelected(aged.value.id, ["d1"], true)).code === "PLAN_EXPIRED", "plan expiry");
    check(keys(lab) === "d1,d2,d3,f1,u1", "expiry not cleanup");
    lab = makeLab();
    const revocablePlan = await lab.settle(lab.repo.preview());
    const revoked = lab.repo.cleanupSelected(revocablePlan.value.id, ["d1"], true);
    check(lab.repo.end(), "end once");
    check(!lab.repo.end(), "end idempotent");
    check((await lab.settle(revoked)).code === "REVOKED", "mock gate revokes");
    check(keys(lab) === "d1,d2,d3,f1,u1", "revoked keeps rows in mock");
    check((await lab.repo.load("d3")).code === "CLOSED", "no new work");
    check(lab.repo.state().plan === null, "end drops plan");
    lab = makeLab();
    check((await lab.settle(lab.repo.load("d1"))).value.kind === "expired", "expired visible kind");
    check((await lab.settle(lab.repo.load("f1"))).value.kind === "not-owned", "owner");
    check((await lab.settle(lab.repo.load("u1"))).value.kind === "unsupported", "schema preservation");
    check(keys(lab) === "d1,d2,d3,f1,u1", "reads never clean");
    check(!lab.port.finish(), "empty finish harmless");
    return { passed: count };
  }
  globalThis.repoLesson = Object.freeze({ makeLab, makeRepository, known, LabError, publishedTests });
})();
</script>
<script>
"use strict";
(() => {
  const $ = id => document.getElementById(id);
  let lab;
  let uiGeneration = 0;
  let loaded = null;
  let last = null;
  let consentPlan = null;
  const message = text => { $("status").textContent = text; };
  function render() {
    $("view").textContent = JSON.stringify({ time: lab.time(), state: lab.repo.state(), loaded, last }, null, 2);
    $("raw").textContent = JSON.stringify(lab.port.inspect(), null, 2);
    const state = lab.repo.state();
    for (const id of ["load", "preview", "clean", "save"]) $(id).disabled = !state.active || state.busy;
    $("save").disabled = $("save").disabled || !loaded;
    $("finish").disabled = !lab.port.pending();
    $("edit").disabled = !state.active || state.busy;
    $("end").disabled = !state.active;
  }
  function clearConsent() {
    $("consent").checked = false;
    consentPlan = null;
  }
  function reset() {
    if (lab) {
      lab.repo.end();
      lab.port.finish();
    }
    uiGeneration += 1;
    lab = repoLesson.makeLab($("fault").value);
    loaded = null;
    last = null;
    $("d1").checked = false;
    $("d2").checked = false;
    clearConsent();
    render();
    message("Fixture mới. Mọi thao tác chỉ trong RAM.");
  }
  async function perform(method) {
    const ticket = uiGeneration;
    const ownLab = lab;
    const promise = method(ownLab);
    render();
    message(ownLab.port.pending() ? "Đang chờ điểm chốt RAM, chưa công bố thành công." : "Đang phân loại kết quả.");
    const result = await promise;
    if (ticket !== uiGeneration || ownLab !== lab) return;
    last = result;
    if (result.ok && result.value.kind === "found") loaded = result.value.row;
    if (result.ok && result.value.kind === "plan") clearConsent();
    if (!lab.repo.state().active) loaded = null;
    render();
    message(result.ok ? "COMPLETE trong mock. Xem dữ liệu và phạm vi kết quả bên dưới." : "Không hoàn tất: " + result.code);
  }
  $("reset").addEventListener("click", reset);
  $("load").addEventListener("click", () => { void perform(x => x.repo.load("d3")); });
  $("save").addEventListener("click", () => {
    const row = loaded;
    if (!row) { message("Hãy đọc và chốt d3 trước."); return; }
    void perform(x => x.repo.saveLabel("d3", $("label").value, row.rev));
  });
  $("preview").addEventListener("click", () => { clearConsent(); void perform(x => x.repo.preview()); });
  for (const id of ["d1", "d2"]) $(id).addEventListener("change", clearConsent);
  $("consent").addEventListener("change", () => {
    const p = lab.repo.state().plan;
    consentPlan = $("consent").checked && p ? p.id : null;
  });
  $("clean").addEventListener("click", () => {
    const p = lab.repo.state().plan;
    const selected = ["d1", "d2"].filter(id => $(id).checked);
    const confirmed = $("consent").checked && p !== null && consentPlan === p.id;
    clearConsent();
    void perform(x => x.repo.cleanupSelected(p ? p.id : -1, selected, confirmed));
  });
  $("finish").addEventListener("click", () => { lab.port.finish(); render(); });
  $("edit").addEventListener("click", () => {
    message(lab.port.changeD1() ? "Fixture d1 đổi revision. Kế hoạch cũ phải được kiểm lại." : "Không thay đổi fixture lúc này.");
    render();
  });
  $("time").addEventListener("click", () => { lab.advance(); render(); message("Clock mô phỏng là 121; không tự dọn dữ liệu."); });
  $("end").addEventListener("click", () => {
    lab.repo.end(); loaded = null; clearConsent(); render();
    message("Đã ngừng nhận việc. Nếu có pending, chốt để quan sát kết cục mock.");
  });
  $("test").addEventListener("click", async () => {
    $("test").disabled = true;
    try { message(JSON.stringify(await repoLesson.publishedTests())); }
    catch (error) { message("Kiểm thử thất bại: " + error.message); }
    finally { $("test").disabled = false; }
  });
  reset();
})();
</script>
</html>
```

### 4.2. Ba quyết định thiết kế cần giữ khi áp dụng

1. **Policy ở repository, cơ chế chốt ở port.** View không tự lặp `delete` và không truyền một callback tùy ý xuống kho. Nó gửi id kế hoạch và một tập con. Core có thể kiểm cả danh sách trước khi chuẩn bị thay đổi; lỗi ở một mục không trở thành “đã dọn một ít mà UI không biết”.
2. **Kế hoạch riêng, snapshot công khai.** View được phép sửa object nhận được để hiển thị hoặc dựng form, nhưng không sở hữu quyền mở rộng tập dọn. Dữ liệu version 2 được bảo toàn dù expiresAt nhỏ; không hiểu schema là lý do dừng dùng nó, không phải lý do xóa nó.
3. **Điểm chốt được điều khiển để thấy ngoại lệ.** Sau khi hai lệnh remove đã làm việc trên bản nháp, debug vẫn có đủ năm mục. Commit-fail giữ nguyên bản đã chốt. Đánh đổi là mô hình đơn giản hơn native rất nhiều; nó không chứng minh tất cả tình huống hủy giao dịch thật sẽ có cùng lịch và kết cục.

Một thiết kế có thể chọn batch độc lập theo từng mục thay vì tất cả-hoặc-không cho hai khóa. Khi đó hợp đồng phải trả kết quả từng mục, UI hiển thị phần thành công và phần chưa làm. Không đổi ngầm giữa hai chính sách chỉ vì một nhánh catch muốn trả `true`.

## 5. Đọc core theo những ranh giới quan trọng

### 5.1. `operate` sở hữu một lượt, không sở hữu mọi việc trong ứng dụng

`busy` ngăn hai lệnh đi qua cùng repository trong lúc port đang giữ pending. Nó giúp UI và policy dễ hiểu hơn. Nó **không phải lock liên tab**, không ngăn script khác truy cập database và không bảo vệ dữ liệu giữa hai instance repository.

`try/finally` trả trạng thái nhận việc về bình thường sau cả thành công lẫn lỗi. Nếu quên `finally`, một lỗi validation từ callback có thể khiến nút bị khóa vĩnh viễn. Nếu chỉ reset busy ở thành công, commit-fail sẽ biến thành tình huống “đã thử lại nhưng không bao giờ chạy”.

Repository chuẩn hóa lỗi có mã được biết; lỗi không thuộc `LabError` thành INTERNAL, không đưa toàn bộ object lỗi hoặc raw data lên status. Ứng dụng thật cần log có chủ đích, không log mọi bản ghi để gỡ lỗi nhanh.

Single-flight cũng không tự giải quyết trạng thái GUI mới sau await. Controller có `uiGeneration` và so sánh lab đang sở hữu kết quả. Một kết quả từ fixture cũ không được chép lên fixture vừa tạo. Repository có trách nhiệm miền dữ liệu; controller có trách nhiệm tuổi thọ view. Hai lớp này bổ sung nhau, không thay thế nhau.

### 5.2. Copy boundary không phải clone tổng quát

Helper `copy` dùng JSON vì fixture chỉ gồm DTO JSON rất nhỏ. Nó không phải lời khuyên clone Blob, Date, Map, cyclic graph hay typed array bằng JSON. Kết quả công khai và Map làm việc tách nhau đủ cho hình dạng được cho phép ở bài này.

Khi dùng IndexedDB native, cách chuyển giá trị phải tuân theo cơ chế serialize-for-storage của nền tảng. Không suy từ việc JSON copy chạy qua rằng mọi object đều lưu được. Giữ DTO ở ranh giới repository là cách làm cho kiểm thử và thông báo lỗi rõ hơn. [WHATWG HTML: structured data](https://html.spec.whatwg.org/multipage/structured-data.html#structuredserializeforstorage).

### 5.3. Revision phục vụ điều kiện thay đổi, không phải phép đo thời gian

Đọc d3 ở rev 1, chốt một lần sửa rồi cố lưu tiếp với rev 1 sẽ nhận CONFLICT. Người dùng cần đọc lại, xem giá trị mới và quyết định sửa tiếp. Tự retry cùng label với revision mới có thể che mất lựa chọn của người khác.

So sánh revision chỉ có ý nghĩa nếu mọi writer tuân theo cùng quy tắc thay bản ghi. Nếu một đường ghi khác sửa label nhưng giữ rev, điều kiện không còn phát hiện được thay đổi đó. Trong demo, `changeD1` là writer fixture duy nhất ngoài repository và cũng tăng rev. Trong ứng dụng thật, quy tắc này phải được giữ ở mọi adapter/writer, kể cả worker hoặc phiên bản ứng dụng khác.

`row.rev === Number.MAX_SAFE_INTEGER` được chặn trước phép cộng. Không dùng một số vượt miền nguyên an toàn làm revision vì so sánh và bước tăng không còn giữ nghĩa dự kiến. Đây là giới hạn số của JavaScript, không phải số bản ghi tối đa của kho. [ECMAScript: Number.MAX_SAFE_INTEGER](https://tc39.es/ecma262/multipage/numbers-and-dates.html#sec-number.max_safe_integer).

### 5.4. Dọn theo snapshot nhưng kiểm lại ở đâu?

Preview là readonly, sau đó người dùng có thời gian xem và xác nhận. Cleanup là readwrite mới. Từng mục được đọc và so lại với kế hoạch: id qua danh sách chọn, owner A, version hiểu được, revision khớp, expiresAt khớp và không vượt cutoff đã xem trước.

Trong port RAM, callback kiểm mọi mục rồi mới remove. Trong adapter native, việc kiểm lại và dọn các khóa đã chọn phải nằm trong cùng transaction đúng phạm vi. Không tách “đọc kiểm tra” và “xóa” thành hai transaction rồi gọi đó là một thao tác nguyên tử. Cách ánh xạ cụ thể phụ thuộc API callback/request, không thể thay thẳng `tx.get()` đồng bộ của mock bằng `await store.get()`.

Mô hình cũng không bảo vệ trước writer tùy ý bỏ qua policy. Tầng truy cập là cách tổ chức mã có kỷ luật, không phải sandbox ngăn mã cùng quyền hoặc cơ chế xác thực owner.

### 5.5. Vì sao tiêu thụ kế hoạch trước khi thử dọn?

Một lần thử hợp lệ xóa `plan` khỏi RAM trước khi port bắt đầu. Nếu gặp CONFLICT hoặc COMMIT_FAILED, người dùng cần preview lại. Cách này giảm nguy cơ một click lặp về sau tái dùng quyết định cũ.

Không tiêu thụ plan khi thiếu xác nhận hoặc lựa chọn không hợp lệ. Người dùng có thể điều chỉnh lựa chọn, tích xác nhận rồi thử lại mà chưa phải đọc kho lần nữa. Đây là chi tiết UX riêng của bài, phải được kiểm thử như mọi policy khác.

Khi batch rỗng, `cleanupSelected` trả BAD_SELECTION. Nó không chuyển nghĩa sang “dọn tất cả”. Sau khi dọn hết hai mục hợp lệ, preview mới vẫn có thể trả kế hoạch rỗng; UI nên giải thích không có mục phù hợp thay vì gợi ý xóa thứ khác.

## 6. Nối hợp đồng sang IndexedDB mà không đánh tráo bằng chứng

### 6.1. Bảng ánh xạ cần có trước khi viết adapter native

| Hợp đồng của port RAM | Việc adapter native phải thiết kế | Điều không được suy diễn |
| --- | --- | --- |
| Callback đồng bộ đọc trực tiếp Map | Request/callback và thời điểm transaction active | `await get()` nào cũng giữ transaction sống |
| `finish()` thay working vào committed | Quan sát complete hoặc abort của transaction | Một nút bấm tương đương event loop native |
| `current()` được xét ngay ở cổng chốt | Ngừng nhận việc, xử lý hủy nếu còn được phép, bỏ kết quả view cũ | Có thể hoàn tác mọi commit đã bắt đầu |
| `close()` chặn lời gọi mới | Quản lý connection, versionchange và đóng bình thường/bất thường | Gọi close lập tức hủy mọi transaction |
| `list()` có đúng năm DTO | Truy vấn/index/cursor có giới hạn và policy phân lô | Quét toàn bộ kho thật để tìm hai mục luôn là thiết kế tốt |
| Debug đọc Map không qua repository | Công cụ chẩn đoán riêng, không lộ raw data | View production được quyền nhìn cả store khác |

Đóng connection bình thường không phải lệnh hủy tức thì: connection chờ các transaction đang có hoàn tất; nó không nhận transaction mới sau khi bắt đầu đóng. Vì vậy `end()` của ứng dụng cần một hợp đồng riêng cho công việc đang chạy, không mượn tên close để hứa rollback. [W3C IndexedDB: closing a connection](https://w3c.github.io/IndexedDB/#close-a-database-connection).

### 6.2. Quan sát transaction bằng một Promise có ranh giới rõ

Helper dưới đây chỉ nhận một transaction đã có. Nó không mở database, không tạo request và không chạy trong demo HTML. Khi dùng thật, gắn observer trước khi đưa công việc vào transaction. Mục đích là cho thấy Promise cuối đại diện cho **kết cục transaction**, không đại diện cho mọi request riêng.

```javascript
function observeTransaction(tx) {
  let settled = false;
  let resolveDone;
  let rejectDone;
  const done = new Promise((resolve, reject) => {
    resolveDone = resolve;
    rejectDone = reject;
  });
  function cleanup() {
    tx.removeEventListener("complete", onComplete);
    tx.removeEventListener("abort", onAbort);
  }
  function settle(ok, value) {
    if (settled) return;
    settled = true;
    cleanup();
    if (ok) resolveDone(value);
    else rejectDone(value);
  }
  function onComplete(event) {
    if (event.target !== tx) return;
    settle(true, { kind: "transaction-complete" });
  }
  function onAbort(event) {
    if (event.target !== tx) return;
    settle(false, tx.error || new Error("TRANSACTION_ABORTED_WITHOUT_ERROR_OBJECT"));
  }
  tx.addEventListener("complete", onComplete);
  tx.addEventListener("abort", onAbort);
  return done;
}
```

`error` ở request hoặc transaction có thể phục vụ chẩn đoán, nhưng helper không coi một error đơn lẻ là kết cục cuối. Policy của thao tác phải quyết định có xử lý lỗi request để tiếp tục hay không. `abort` mới là kết cục hỏng trong hợp đồng observer này. Không tự gọi `preventDefault()` trên mọi error chỉ để Promise ít reject hơn.

`tx.error` có thể rỗng ở một đường abort chủ động, nên helper vẫn có lỗi dự phòng. Helper không diễn giải lỗi dự phòng thành nguyên nhân gốc. Nếu lệnh tự từ chối một record theo policy, repository nên giữ mã policy riêng và ghép nó với outcome của adapter, không chờ trình duyệt đoán hộ.

Các request đọc và delete của batch được tạo theo danh sách khóa nhỏ đã chuẩn bị. Adapter không chờ click xác nhận ở giữa transaction. Khi cần kết quả từ request trước để tạo request sau, đặt logic đúng lúc API cho phép; chỉ trả DTO sau khi kết cục cuối được quan sát.

### 6.3. Chính sách không được giấu trong helper Promise

Một helper `requestToPromise()` có thể hữu ích, nhưng không trả lời được:

- Record đã hết hạn theo định nghĩa nào?
- Người dùng đã xem và chọn tập khóa nào?
- Schema lạ được giữ hay được di chuyển?
- Khi owner kết thúc, phần nào bị ngừng sử dụng, phần nào đã chốt?
- Một batch lỗi có được phép báo thành công một phần không?

Đó là lý do repository không chỉ là một file gom vài hàm `get`, `put`, `delete`. Nó đóng gói một hợp đồng ổn định mà view và test đều có thể sử dụng. Adapter có thể được thay, còn nghĩa của một lệnh không được tự trôi theo chi tiết triển khai.

## 7. Dọn dữ liệu là một thao tác có phạm vi, không phải chế độ chữa lỗi

### 7.1. Hết hạn không có nghĩa đã biến mất

Tính năng từ chối dùng d1 như dữ liệu còn mới ngay ở bước đọc. Nó chưa cần xóa d1 để làm điều đó. Cleanup sau đó là một ý định riêng, có xem trước và xác nhận.

Việc tách hai bước hữu ích khi cần giữ bản nháp, cho người dùng xem một số mục cũ hoặc tránh thay đổi kho ngay lúc render. Nhưng cũng có đánh đổi: dữ liệu hết hạn còn chiếm chỗ cho tới khi chính sách dọn chạy. Ứng dụng thật cần giới hạn dữ liệu được giữ, lịch dọn hợp lý và UI trung thực, không giữ mãi chỉ vì đã có một câu “có thể dọn sau”.

### 7.2. Không mở rộng phạm vi khi gặp lỗi

READ_FAILED không dẫn tới dọn store. CONFLICT không dẫn tới bỏ điều kiện revision. COMMIT_FAILED không dẫn tới thử xóa từng khóa ngoài transaction để “cứu một phần”. PORT_CLOSED không dẫn tới âm thầm tạo connection khác rồi tiếp tục một lệnh cũ.

Mỗi phương án phục hồi sẽ tạo một ý định mới. Nếu muốn người dùng đọc lại và thử lại, hãy nói vậy và dựng một kế hoạch mới. Không biến một nhánh lỗi thành quyền mới rộng hơn nhánh thành công.

### 7.3. Giới hạn batch và công việc lặp

Lab có tối đa hai ứng viên trong kế hoạch, năm record và một thao tác pending. Chúng ta không tăng fixture để đo throughput. Trong ứng dụng nhiều dữ liệu, có thể chia batch theo index và con trỏ tiếp tục. Khi đó cần thêm:

- Định nghĩa thứ tự ổn định và checkpoint không bỏ sót/nhân đôi theo policy.
- Kết quả từng batch và khả năng dừng giữa batch.
- Ranh giới giữa điều đã được đồng ý dọn và record mới xuất hiện.
- Không giữ một transaction qua thời gian người dùng đọc hộp thoại.
- Không lặp vô hạn để dọn hết cho bằng được.

Đây là phần thiết kế tiếp theo, không phải khả năng mà `list()` của mock chứng minh. Bài cố ý không đưa công cụ quét hay lệnh clear cho kho thật.

### 7.4. Dọn trong API khác xóa vật lý

`removed: ["d1"]` cho biết theo outcome của đơn vị việc, record đó không còn trong mô hình/đường đọc đã áp dụng. Nó không chứng minh mọi cache, backup, tab khác, log hoặc byte trên thiết bị đã được xóa vật lý.

Không trình bày nhãn “đã xóa vĩnh viễn” chỉ từ một request thành công. Nếu tính năng thật xử lý thông tin nhạy cảm, cần thiết kế vòng đời dữ liệu và bản sao từ đầu, rồi mô tả chính xác phạm vi hành động. Bài này không dùng dữ liệu nhạy cảm và không thực hiện hành động xóa ngoài RAM. Nguyên tắc chỉ giữ dữ liệu cần cho mục đích giúp giảm cả lượng cần bảo vệ lẫn lượng phải dọn. [W3C Privacy Principles: data minimization](https://www.w3.org/TR/privacy-principles/#data-minimization).

## 8. Ma trận thực hành và kiểm chứng

### 8.1. Chạy tay có expected outcome

Mỗi hàng bắt đầu bằng **Tạo fixture mới**, trừ khi hàng nói rõ dùng kế hoạch vừa có. Không cộng dồn dữ liệu giữa các ca.

| Ca | Chuỗi hành động hữu hạn | Kết quả cần thấy |
| --- | --- | --- |
| Đọc và sửa | Đọc d3 → chốt → lưu DOM → quan sát trước chốt → chốt | Trước chốt rev vẫn 1; sau chốt rev 2 |
| Chọn một mục | Preview → chốt → chọn d2 → xác nhận → dọn → chốt | Chỉ d2 biến mất |
| Thiếu xác nhận | Preview → chốt → chọn d1 → dọn | NEED_CONFIRMATION, Map không đổi |
| Kế hoạch cũ | Preview → chốt → thay d1 → chọn d1,d2 → xác nhận → dọn | CONFLICT, cả d1 và d2 còn |
| Chốt thất bại | Chế độ commit → fixture mới → preview/chốt → chọn hai mục/xác nhận → dọn/chốt | COMMIT_FAILED, đủ năm mục còn |
| Hết tuổi kế hoạch | Preview/chốt → clock121 → chọn d1/xác nhận → dọn | PLAN_EXPIRED; không tự dọn |
| Kết thúc lúc pending | Preview/chốt → chọn d1/xác nhận → dọn → end → chốt | REVOKED ở cổng mock, không nhận lệnh mới |
| Thay fixture lúc pending | Đọc d3 → tạo fixture mới | Kết quả cũ không hiện ở fixture mới |
| Lỗi đọc | Chế độ read → fixture mới → preview | READ_FAILED, không có kế hoạch |

Checkbox xác nhận bị bỏ khi thay lựa chọn hoặc nhận kế hoạch mới. Một lần đồng ý không phải sự đồng ý cho mọi tập dọn về sau. Đây là policy UX trong UI mẫu; core vẫn đòi `confirmed === true` và chỉ nhận tập con hợp lệ.

### 8.2. Chạy bộ kiểm thử đã công bố

Nút **Chạy kiểm thử core** tạo các lab độc lập, không dùng fixture đang hiển thị. Nó chạy hàm `repoLesson.publishedTests()` ở script đầu và trả số assertion đã qua. Nếu chạy bằng Node hoặc một VM để học, chỉ trích script core; không cần giả tạo database hay bật mạng.

Bộ kiểm tra có ba loại quan sát:

1. **Trước chốt:** committed rows còn nguyên dù đã chuẩn bị thay đổi.
2. **Sau chốt:** kết quả lệnh và snapshot trùng nhau trong phạm vi mock.
3. **Sau lỗi:** busy/pending được trả, kế hoạch được xử lý theo policy, không có thay đổi ngoài danh sách.

Một assertion chỉ kiểm `result.ok === false` còn yếu. Phải kiểm thêm mã lỗi và record cần bảo toàn. Nếu đổi nhầm owner hoặc dùng revision sai, “đã thất bại” không đủ cho biết ta có vô tình dọn một phần trước khi thất bại không.

### 8.3. Kiểm observer bằng transaction giả, không cần DB

Đoạn dưới dùng `EventTarget` giả lập kênh thông báo. Nó không kiểm IndexedDB event propagation hay task timing. Sau khi khai báo `observeTransaction` ở phần 6, có thể dùng nó để kiểm ba thuộc tính của helper: chốt một lần, gỡ listener và không lấy error đơn lẻ làm kết cục.

```javascript
async function testObserver() {
  let checks = 0;
  const check = (condition, name) => { checks += 1; if (!condition) throw new Error(name); };
  class FakeTransaction extends EventTarget {
    constructor() { super(); this.error = null; this.listeners = new Map(); }
    addEventListener(type, fn) {
      super.addEventListener(type, fn);
      const set = this.listeners.get(type) || new Set();
      set.add(fn); this.listeners.set(type, set);
    }
    removeEventListener(type, fn) {
      super.removeEventListener(type, fn);
      this.listeners.get(type)?.delete(fn);
    }
    count() { return [...this.listeners.values()].reduce((sum, set) => sum + set.size, 0); }
  }
  const first = new FakeTransaction();
  const success = observeTransaction(first);
  check(first.count() === 2, "attached");
  first.dispatchEvent(new Event("error"));
  check(first.count() === 2, "error is not terminal in helper");
  first.dispatchEvent(new Event("complete"));
  check((await success).kind === "transaction-complete", "complete");
  check(first.count() === 0, "detached");
  first.dispatchEvent(new Event("abort"));
  check((await success).kind === "transaction-complete", "once");
  const second = new FakeTransaction();
  const failure = observeTransaction(second).then(() => null, error => error);
  const original = new Error("fixture-only");
  second.error = original;
  second.dispatchEvent(new Event("abort"));
  check(await failure === original, "preserve cause object");
  check(second.count() === 0, "abort detached");
  const third = new FakeTransaction();
  const fallback = observeTransaction(third).then(() => null, error => error);
  third.dispatchEvent(new Event("abort"));
  check((await fallback).message === "TRANSACTION_ABORTED_WITHOUT_ERROR_OBJECT", "fallback");
  check(third.count() === 0, "fallback detached");
  return { passed: checks };
}
```

### 8.4. Điều chưa được kiểm chứng

Mã mẫu không mở `indexedDB`, không tạo native transaction, không đo quota, không thử crash hoặc I/O. Kiểm thử Node/shim có thể kiểm hợp đồng của code và một số API JavaScript, không thay thế kiểm thử trên trình duyệt thực.

Cần kiểm riêng khi viết adapter production: các error đồng bộ và bất đồng bộ; active/inactive quanh callback; complete/abort; versionchange và abnormal close; late success khi view đã bỏ; isolation giữa tab; structured serialization; quota; dữ liệu mất/không có kho; keyboard, focus và công nghệ hỗ trợ của UI.

Đừng mang câu “REVOKED trước chốt thì Map không đổi” sang native như một bảo đảm hủy commit. Ở engine thật, có thể đã qua thời điểm abort cho phép; UI vẫn phải bỏ kết quả cũ và không dùng dữ liệu của owner cũ cho lượt mới. Trạng thái đã chốt ở kho cần được báo đúng, không được sửa lại lịch sử bằng một cờ generation ở RAM.

### 8.5. Bằng chứng từ bản mã đã lưu

Khi soạn, các khối mã trong Markdown đã được trích ra và chạy bằng **Node v24.24.0** với fixture hữu hạn. Kết quả không thay cho xác nhận trên browser:

- Bộ công bố trong HTML: **48 assertions PASS**; mỗi nhóm dùng lab độc lập.
- Kiểm tra bổ sung: **113 assertions PASS** về schema, lựa chọn, xác nhận, copy boundary, tuổi kế hoạch đúng biên 20, đồng hồ không hợp lệ/lùi, recheck dữ liệu đổi và kết quả quá tuổi view.
- Controller qua DOM/event shim: **53 assertions PASS**, gồm thiếu xác nhận sau đổi lựa chọn, lỗi đọc/chốt, tạo fixture mới lúc pending, end khi pending và nút chạy test không đổi fixture đang hiển thị.
- Observer với EventTarget giả: **9 assertions PASS** về settlement, nguyên nhân và gỡ listener.
- Cả **5 lời giải** thực thi PASS; **7 JavaScript fences và 2 HTML scripts** compile PASS.
- Bẫy truy cập native IndexedDB/storage/cookie/network trong phiên kiểm controller: **0 lần truy cập**.

Shim chỉ cung cấp những property/event mà controller cần. Nó không kiểm layout, focus thật, thao tác bàn phím, screen reader, CSS engine, propagation native IDB hoặc scheduling của browser. Bản kiểm shim dùng số lượt microtask hữu hạn để chờ kết quả JavaScript; số lượt ấy không được dùng làm thời hạn trong sản phẩm.

### 8.6. Kiểm chứng độc lập và cách đọc kết quả

Lượt rà soát độc lập chạy lại đúng code đã lưu bằng **Node v24.24.0**, không nối adapter native. Kết quả thu được:

- Bộ công bố **48 assertions PASS**; **211 assertions logic/biên bổ sung PASS**, gồm xác nhận phải là boolean true, lựa chọn phải là tập con duy nhất, hạn kế hoạch đúng biên 20 và clock không hợp lệ.
- Kiểm riêng việc đổi owner, schema, revision, expiresAt hoặc bỏ một mục sau preview: cả batch bị từ chối, mục được chọn còn lại và dữ liệu ngoài phạm vi được giữ. Bộ kiểm tra quan sát cả số lệnh stage, không chỉ mã CONFLICT.
- Controller qua DOM/event shim: **55 assertions PASS**; observer qua EventTarget giả: **9 assertions PASS**. Cả **năm lời giải** thực thi đúng đầu ra; **chín đơn vị JavaScript/script** compile PASS. Bẫy truy cập IndexedDB, storage, cookie và primitive mạng ghi nhận **0 lần**.

Một ca biên đáng chú ý gọi finish trước rồi end trước continuation của repository. Kết quả trả về là OUTDATED để view không nhận DTO cũ, nhưng thay đổi đã chốt trong RAM vẫn còn. Ngược lại, end trước finish nhận REVOKED và giữ bản cũ theo cổng mock. Hai lịch này kiểm hai hợp đồng khác nhau; không dùng một nhãn OUTDATED làm chứng cứ rollback.

Đối chiếu độc lập [vòng đời và kết cục transaction](https://w3c.github.io/IndexedDB/#transaction-lifecycle) cùng [đóng connection](https://w3c.github.io/IndexedDB/#close-a-database-connection) xác nhận cần giữ riêng outcome giao dịch với tuổi thọ view. Không có phép thử browser, IDB native, I/O, nhiều tab, keyboard hoặc công nghệ hỗ trợ trong các kết quả trên.

## Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân cần tìm | Cách sửa trong hợp đồng bài |
| --- | --- | --- |
| Bảng hiện “đã lưu” nhưng ca commit-fail giữ bản cũ | View dùng kết quả request/việc chuẩn bị làm biên chốt | Chỉ công bố DTO sau outcome cuối của adapter |
| Click dọn lần nữa nhận kết quả không rõ | Một kế hoạch bị tái dùng sau lần thử hợp lệ | Tiêu thụ plan, giải thích cần preview lại |
| d3 vừa hết hạn cũng bị dọn dù không hiện ở preview | Lệnh xác nhận quét lại toàn bộ và mở rộng tập | Chỉ nhận tập con của danh sách đã chụp |
| u1 bị bỏ vì không parse được version 2 | Nhầm không hiểu với không cần giữ | Bảo toàn và báo unsupported; không dọn mặc định |
| f1 bị dọn cùng d1 | Owner chỉ được lọc ở view | Lọc ở preview và kiểm lại trong đơn vị thay đổi |
| d1 đã đổi vẫn bị bỏ | Chỉ so id hoặc so revision ở một lần đọc trước transaction | Kiểm lại rev/expiry/owner/schema cùng phạm vi thay đổi |
| d2 đã bị bỏ trước khi phát hiện d1 xung đột | Policy kiểm và chốt từng mục nhưng UI hứa tất cả-hoặc-không | Kiểm mọi mục rồi áp dụng theo ranh giới nguyên tử đã chọn |
| UI khóa vĩnh viễn sau lỗi đọc | Reset busy chỉ có trong nhánh thành công | Dọn trạng thái nhận việc ở finally |
| Snapshot bị sửa làm Map đổi luôn | Lộ object tham chiếu của kho | Dựng DTO/snapshot tại ranh giới, kiểm copy boundary |
| Kết thúc view rồi kết quả cũ hiện lại | Thiếu kiểm tuổi thọ ở controller | So generation/lab instance trước khi render |
| Gọi close rồi hứa mọi write đã bị hủy | Trộn vòng đời connection với kết cục transaction | Nêu hợp đồng công việc đang chạy, không hứa rollback muộn |
| Gặp quota/lỗi đọc thì chuyển sang clear | Nhánh phục hồi tự tăng phạm vi xóa | Giữ dữ liệu, trả lỗi rõ, yêu cầu một ý định mới có phạm vi |

## Bài thực hành

Các bài độc lập, chỉ dùng `repoLesson` và fixture RAM. Không nối adapter native, không thêm dữ liệu cá nhân, không mở mạng, không đổi giới hạn record hay thử làm đầy quota. Mỗi bài bắt đầu bằng lab mới.

### Bài 1. Đọc snapshot, không cầm quyền sửa kho

Viết `snapshotEvidence()` thực hiện đọc d3, chốt, sửa label trên object nhận được rồi đọc lại bằng repository. Trả hai nhãn để chứng minh chỉnh snapshot không chỉnh kho. Kiểm thêm việc đọc u1 không làm nó biến mất.

<details>
<summary>Mở lời giải Bài 1</summary>

```javascript
async function snapshotEvidence() {
  const lab = repoLesson.makeLab();
  const first = await lab.settle(lab.repo.load("d3"));
  if (!first.ok || first.value.kind !== "found") throw new Error("expected found");
  first.value.row.label = "chỉ là bản sao";
  const second = await lab.settle(lab.repo.load("d3"));
  const unknown = await lab.settle(lab.repo.load("u1"));
  if (second.value.row.label !== "Forms") throw new Error("copy boundary");
  if (unknown.value.kind !== "unsupported") throw new Error("schema boundary");
  if (!lab.port.inspect().notes.some(row => row.id === "u1")) throw new Error("preservation");
  return [first.value.row.label, second.value.row.label];
}
```

Kết quả là `['chỉ là bản sao', 'Forms']`. Cả hai read đều hoàn tất, nhưng chỉ thao tác save mới có quyền thay đổi store theo hợp đồng. Unsupported là kết quả đọc an toàn, không phải lệnh sửa schema.

</details>

### Bài 2. Quyết định dọn không được rộng thêm theo clock

Preview ở mốc 100, đưa clock tới 121 rồi thử dọn d1 với xác nhận. Chứng minh kế hoạch hết tuổi chứ không phải d1 tự được dọn. Giải thích vì sao không tự nhận thêm record hết hạn mới vào kế hoạch cũ.

<details>
<summary>Mở lời giải Bài 2</summary>

```javascript
async function expiredPlanEvidence() {
  const lab = repoLesson.makeLab();
  const plan = await lab.settle(lab.repo.preview());
  lab.advance();
  const result = await lab.repo.cleanupSelected(plan.value.id, ["d1"], true);
  if (result.code !== "PLAN_EXPIRED") throw new Error("expected plan expiry");
  if (lab.port.pending()) throw new Error("must reject before port");
  const ids = lab.port.inspect().notes.map(row => row.id);
  if (ids.join(",") !== "d1,d2,d3,f1,u1") throw new Error("no implicit cleanup");
  if (lab.repo.state().plan !== null) throw new Error("drop aged plan");
  return result.code;
}
```

20 là thời hạn kế hoạch của bài, không phải TTL mọi bản ghi. Ở mốc 121, d3 vẫn còn hạn đến 130; ngay cả nếu một bản ghi mới đã hết hạn, tập được phép dọn vẫn không được tự tăng. Kế hoạch mới là một lần xem và chấp thuận mới.

</details>

### Bài 3. Một record đổi, cả batch không được dọn dở

Preview, thay d1 qua thao tác fixture, rồi yêu cầu dọn d1 và d2. Kiểm mã lỗi, số lần chuẩn bị remove và dữ liệu d2. Tại sao chỉ kiểm `!result.ok` là thiếu?

<details>
<summary>Mở lời giải Bài 3</summary>

```javascript
async function conflictEvidence() {
  const lab = repoLesson.makeLab();
  const plan = await lab.settle(lab.repo.preview());
  if (!lab.port.changeD1()) throw new Error("edit fixture");
  const result = await lab.repo.cleanupSelected(plan.value.id, ["d1", "d2"], true);
  const state = lab.port.inspect();
  if (result.code !== "CONFLICT") throw new Error("expected conflict");
  if (state.stats.staged !== 0) throw new Error("do not stage half a batch");
  if (!state.notes.some(row => row.id === "d2")) throw new Error("preserve d2");
  if (state.notes.find(row => row.id === "d1").rev !== 2) throw new Error("preserve newer row");
  if (lab.repo.state().plan !== null) throw new Error("consume attempted plan");
  return state.notes.length;
}
```

Hàm trả 5. Một code có thể dọn d2, phát hiện d1 lỗi rồi trả thất bại; assertion boolean vẫn qua nhưng hợp đồng tất cả-hoặc-không đã hỏng. Ở mẫu, mọi điều kiện được kiểm trước khi stage remove, rồi outcome chốt vẫn là một biên riêng.

</details>

### Bài 4. Chuẩn bị đủ chưa có nghĩa đã chốt

Dùng fixture commit-fail. Preview/chốt, yêu cầu dọn cả hai khóa, đọc debug trước khi finish, sau đó finish. Trả số lệnh stage và số record còn lại. Không dùng kết quả debug để thay thế API trong ứng dụng thật.

<details>
<summary>Mở lời giải Bài 4</summary>

```javascript
async function commitEvidence() {
  const lab = repoLesson.makeLab("commit");
  const plan = await lab.settle(lab.repo.preview());
  const pending = lab.repo.cleanupSelected(plan.value.id, ["d1", "d2"], true);
  const before = lab.port.inspect();
  if (before.stats.staged !== 2 || before.notes.length !== 5) throw new Error("staged is not committed");
  const result = await lab.settle(pending);
  const after = lab.port.inspect();
  if (result.code !== "COMMIT_FAILED") throw new Error("commit outcome");
  if (after.notes.length !== 5) throw new Error("mock rollback");
  if (lab.repo.state().busy || lab.port.pending()) throw new Error("release pending");
  return { staged: before.stats.staged, remaining: after.notes.length };
}
```

Kết quả `{ staged: 2, remaining: 5 }`. `stats.staged` là công cụ học tập đo công việc chuẩn bị; nó không phải biên nhận cho người dùng. Trong native, success request cũng không thay thế kết cục transaction.

</details>

### Bài 5. Kết thúc repository khi còn công việc

Preview/chốt, bắt đầu dọn d1 rồi gọi end trước finish. Chứng minh không nhận lệnh mới và kế hoạch bị bỏ. Nêu hai điều kiểm thử này **không** chứng minh về IndexedDB thật.

<details>
<summary>Mở lời giải Bài 5</summary>

```javascript
async function endedEvidence() {
  const lab = repoLesson.makeLab();
  const plan = await lab.settle(lab.repo.preview());
  const pending = lab.repo.cleanupSelected(plan.value.id, ["d1"], true);
  lab.repo.end();
  const next = await lab.repo.load("d3");
  if (next.code !== "CLOSED") throw new Error("no new work");
  if (lab.repo.state().plan !== null) throw new Error("plan revoked");
  const result = await lab.settle(pending);
  if (result.code !== "REVOKED") throw new Error("mock gate");
  if (lab.port.inspect().notes.length !== 5) throw new Error("RAM state preserved");
  if (lab.repo.state().busy) throw new Error("busy released");
  return result.code;
}
```

Nó không chứng minh `db.close()` native hủy transaction, và không chứng minh một write đã ở committing có thể bị rollback theo generation của view. Kết quả chỉ thuộc cổng chốt của port RAM. Thiết kế native phải tách việc không dùng kết quả cũ khỏi việc dữ liệu đã thực sự chốt hay chưa.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao repository không trả transaction để view giữ trong lúc người dùng đọc hộp xác nhận?
2. Đọc ra expired và cleanup trả removed có cùng ý nghĩa không?
3. Vì sao kế hoạch công khai bị sửa revision không làm thay đổi điều kiện dọn nội bộ?
4. Trong batch d1,d2, d1 đã đổi revision. Vì sao bài chọn không dọn d2 dù d2 vẫn hợp lệ?
5. Sau end, generation đã đổi. Có được khẳng định mọi thay đổi native đang chạy đã được hoàn tác không?
6. Nếu commit-fail xảy ra, vì sao không chuyển sang clear để đạt mục tiêu “giải phóng chỗ”?

<details>
<summary>Mở đáp án tự kiểm tra và giải thích</summary>

1. View có tuổi thọ và nhịp chờ của UI; transaction có vòng đời API riêng. Giữ handle qua hộp thoại làm rò cơ chế và dễ nhầm quyền nhận request. Chuẩn bị/chấp thuận trước, mở đơn vị thay đổi ngắn sau.
2. Không. Expired là quyết định không dùng bản ghi như còn mới ở một thời điểm. Removed là kết quả thay đổi trong phạm vi adapter đã hoàn tất. Đọc hết hạn không tự xóa.
3. Repository lưu plan riêng, view nhận bản sao. Cleanup kiểm id và tập con rồi dùng dữ liệu kế hoạch nội bộ; nó không tin các điều kiện do view gửi lại.
4. Đó là hợp đồng tất cả-hoặc-không cho batch đã chọn. Policy khác có thể cho thành công một phần, nhưng phải trả và hiển thị kết quả từng mục rõ ràng, không lén đổi trong catch.
5. Không. Generation kiểm tuổi thọ ý định/kết quả trong RAM. Engine native có điểm commit/abort riêng; phải quan sát outcome thực và không hứa rollback sau thời điểm đã không thể hủy.
6. Lỗi không cấp thêm quyền. Clear mở rộng sang dữ liệu chưa được chọn, có thể gồm owner khác/schema lạ/tùy chọn chung. Cần giữ dữ liệu, báo kết quả và tạo ý định mới có phạm vi nếu người dùng muốn thử lại.

</details>

## Checklist trước khi xuất bản

- [ ] Chỉ ra được controller, repository, port và fixture; view không giữ database hoặc transaction.
- [ ] DTO có allowlist, revision và quy tắc expiry rõ; owner fixture không bị gọi là cơ chế xác thực.
- [ ] Kết quả đọc phân biệt missing, expired, unsupported và not-owned; đọc không ngầm dọn.
- [ ] Lưu d3 với revision cũ trả CONFLICT, không tự retry ghi đè.
- [ ] Plan giữ riêng trong RAM; sửa summary không đổi điều kiện nội bộ.
- [ ] Xác nhận gắn với kế hoạch và lựa chọn hiện tại, không được dùng lại ngầm.
- [ ] Cleanup chỉ nhận tập con duy nhất, hữu hạn; không có empty-means-all hay clear.
- [ ] Kiểm lại owner/schema/revision/expiry cùng ranh giới thay đổi; khóa khác và store khác được giữ.
- [ ] Không báo thành công trước cổng complete của adapter; commit-fail giữ bản đã chốt.
- [ ] Busy/pending được trả trên các nhánh lỗi; kết quả fixture cũ không cập nhật UI mới.
- [ ] End/close/generation không bị diễn giải thành bảo đảm hủy native commit hoặc xóa vật lý.
- [ ] Báo rõ phạm vi RAM/Node/shim và các phần native browser/IDB/keyboard/AT chưa kiểm thử.

## Tổng kết

Một lớp truy cập tốt không cố giấu mọi chi tiết IndexedDB. Nó giữ các chi tiết đó ở đúng ranh giới, đồng thời công khai những điều ứng dụng phải quyết định: dữ liệu nào được dùng, điều kiện sửa là gì, lúc nào được nói đã chốt và danh sách nào được phép dọn.

Ở lab, view chỉ gửi ý định; repository giữ policy và kế hoạch; port sở hữu đơn vị việc; fixture cho thấy bản chuẩn bị khác bản đã chốt. Tập dọn không tự lớn lên sau preview, schema lạ không bị coi là rác, và lỗi không trở thành quyền xóa rộng hơn. Khi viết adapter thật, giữ những bất biến sản phẩm này nhưng kiểm lại toàn bộ phần phụ thuộc vòng đời và hành vi native.

## Tài liệu tham khảo

Nguồn được đối chiếu khi soạn ngày **17-12-2026**. IndexedDB 3.0 là Editor’s Draft 30-10-2026; Living Standard và bản nháp có thể đổi. Các giới hạn, DTO, clock, plan, mã lỗi và thuật toán RAM là thiết kế minh họa của bài, không phải thuật toán triển khai browser.

1. [W3C IndexedDB: transaction lifecycle](https://w3c.github.io/IndexedDB/#transaction-lifecycle): ranh giới request và kết cục giao dịch.
2. [W3C IndexedDB: transaction interface](https://w3c.github.io/IndexedDB/#transaction-interface): complete, abort và giao diện transaction.
3. [W3C IndexedDB: closing a database connection](https://w3c.github.io/IndexedDB/#close-a-database-connection): giới hạn của close và công việc đang chạy.
4. [WHATWG HTML: safe passing of structured data](https://html.spec.whatwg.org/multipage/structured-data.html): đối chiếu phạm vi serialization; JSON copy trong bài không thay cơ chế lưu nền tảng.
5. [WHATWG Storage: storage model](https://storage.spec.whatwg.org/#model): bối cảnh lưu trữ và quản lý dữ liệu, không phải một lời hứa backup.
6. [ECMAScript: Number.MAX_SAFE_INTEGER](https://tc39.es/ecma262/multipage/numbers-and-dates.html#sec-number.max_safe_integer): miền số nguyên an toàn cho revision/clock của fixture.
7. [W3C Privacy Principles: data minimization](https://www.w3.org/TR/privacy-principles/#data-minimization): cơ sở cho việc chỉ giữ dữ liệu cần cho mục đích, không dùng làm chứng cứ về một lần xóa cụ thể.
