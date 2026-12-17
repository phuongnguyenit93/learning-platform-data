# Nâng schema, di chuyển dữ liệu và kiểm thử nâng phiên bản

> **Trọng tâm bài học:** Nâng phiên bản phải đưa cả cấu trúc lẫn dữ liệu từ một trạng thái đã biết sang một hợp đồng mới có thể đọc lại. **Nguyên tắc cốt lõi:** Chỉ công bố thành công sau đúng điểm hoàn tất, giữ nguyên bản đã chốt khi nâng cấp thất bại và không tự xóa dữ liệu để làm mất dấu lỗi.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Tách phiên bản database, schema bản ghi và phiên bản mã giao diện thành những khái niệm khác nhau.
2. Viết đường nâng theo mốc để tạo mới trực tiếp lên bản hiện tại hoặc nâng từ những bản cũ được hỗ trợ.
3. Phân biệt thêm object store/index với việc chuyển đổi giá trị của từng bản ghi.
4. Thiết kế migration bảo toàn khóa, trường còn có ý nghĩa và dữ liệu không thuộc phạm vi thay đổi.
5. Kiểm tra riêng thành công của từng bước, việc chốt giao dịch và khả năng đọc lại sau đó.
6. Xây dựng ma trận fixture cho nâng cách phiên bản, mở lại, lỗi dữ liệu, lỗi chốt và dữ liệu mới hơn ứng dụng.

## 1. Bài toán: thêm bộ lọc mà không làm mất ghi chú cũ

Một màn hình học tập có danh sách thẻ nhỏ. Bản đầu giữ mỗi thẻ dưới khóa `id`, với tiêu đề và chủ đề. Bản sau muốn tra theo chủ đề. Bản tiếp nữa bổ sung trạng thái học `new` hoặc `done` để lọc.

Đổi câu lệnh mở database từ phiên bản 1 sang 3 không tự quyết định:

- Người mới có cần tạo đủ cấu trúc của các mốc trước không?
- Người đang ở bản 1 có phải mở bản 2 một lần trước không?
- Một thẻ cũ chưa có `state` sẽ mang giá trị nào?
- Thẻ đã có `state: "done"` có bị đặt lại thành `new` không?
- Trường `hint` còn hợp lệ nhưng không nằm trong biểu mẫu mới có được giữ không?
- Một thẻ thiếu `topic` là dữ liệu cần sửa, dữ liệu được phép bỏ, hay lý do phải dừng?
- Giao diện nói gì nếu dữ liệu đã chốt nhưng thao tác đọc kiểm chứng bị lỗi?

Đó là hợp đồng của migration. Tên index và con số version chỉ là một phần.

Bài này xây dựng một phòng thí nghiệm ngoại tuyến. Toàn bộ database, object store, index, giao dịch và lỗi đều là object trong RAM. Bạn không cần đăng nhập, cấp quyền, tạo IndexedDB thật hoặc có dữ liệu từ các bài trước.

**Sản phẩm đầu ra:** một trang cho phép chạy từng checkpoint, nhìn riêng bản đã chốt và bản đang chuẩn bị, rồi kiểm tra những đường thành công/thất bại cố định. Nút “Nạp lại fixture” chỉ thay object của chính trang mô phỏng.

Không dán ví dụ vào console của một website đang có tài khoản hoặc dữ liệu thật. Không thay cổng mô phỏng bằng kho của trình duyệt để hoàn thành bài.

## 2. Bản đồ từ hợp đồng chuẩn sang quyết định ứng dụng

### 2.1. Những mốc nền tảng cần biết

Một yêu cầu mở với phiên bản cao hơn có thể đi qua `upgradeneeded`. Giao dịch nâng cấp có mode `versionchange` và cho phép thay cấu trúc; không tự tạo mode này bằng `db.transaction()`. Các kết nối cũ có thể khiến việc nâng phải chờ. [W3C IndexedDB: upgrade transactions](https://w3c.github.io/IndexedDB/#upgrade-transaction)

`open()` trả request, không trả ngay kết nối dùng được. Mở cùng phiên bản không chạy lại migration. Yêu cầu thấp hơn phiên bản đang có dẫn tới `VersionError`; không phải lời mời tự hạ schema. [W3C: mở một kết nối](https://w3c.github.io/IndexedDB/), [MDN: IDBFactory.open](https://developer.mozilla.org/en-US/docs/Web/API/IDBFactory/open)

Trong handler nâng cấp, `oldVersion` cho biết điểm xuất phát; khi tạo mới, đó là 0. `newVersion` cho biết đích của lần nâng. Các giá trị này giúp chọn những bước cần chạy, không thay bạn xác nhận ý nghĩa dữ liệu. [MDN: IDBVersionChangeEvent](https://developer.mozilla.org/en-US/docs/Web/API/IDBVersionChangeEvent)

Khi một giao dịch bị abort, các thay đổi của nó được hoàn tác, bao gồm nội dung và thay đổi cấu trúc trong giao dịch nâng. Abort không phải cơ chế sửa ngược một migration đã hoàn tất ở lần chạy trước. [MDN: IDBTransaction.abort](https://developer.mozilla.org/en-US/docs/Web/API/IDBTransaction/abort)

### 2.2. Ba loại phiên bản không nên dùng chung một biến

| Loại | Ví dụ trong bài | Nó trả lời |
| --- | --- | --- |
| Phiên bản database | `version: 3` | Tập thay đổi schema nào đã được chốt? |
| Hợp đồng bản ghi | Có `state` hợp lệ | Giá trị này có dùng được cho tính năng hiện tại không? |
| Phiên bản ứng dụng | Nhãn phát hành của giao diện | Mã nào đang chạy và hỗ trợ những schema nào? |

Một sửa màu nút không cần tăng phiên bản database. Ngược lại, mã giao diện mới có thể được triển khai trước khi mọi người dùng đã mở lại để nâng kho cục bộ. Không lấy việc máy phát triển đã mở bản 3 làm chứng cứ rằng mọi kho đều ở bản 3.

Trong fixture, database có đúng trường `version`. Các con số 1, 2, 3 chỉ là mốc học tập, không phải phiên bản của thư viện hay trình duyệt.

### 2.3. Tách ba câu “xong”

Trong cách đọc mã IndexedDB, cần phân biệt:

1. Code trong handler đã đăng ký xong công việc.
2. Giao dịch nâng đã hoàn tất.
3. Request mở đã thành công và ứng dụng nhận kết nối.

Đừng công bố “đã mở xong” từ việc chạy tới cuối handler. Các request dữ liệu có thể còn chờ hoặc lỗi. Trong lab, checkpoint `commit` và `readback` được tách để bạn quan sát hai loại bằng chứng; tên này là API riêng của lab, không phải sự kiện native.

Bản đọc lại sau chốt là phép kiểm thử ứng dụng. Nó không kéo dài giao dịch cũ và cũng không biến một lỗi đọc sau đó thành khả năng rollback phần đã chốt.

## 3. Thiết kế đường nâng có thể giải thích

### 3.1. Bảng mốc của catalog tổng hợp

| Mốc | Cấu trúc thêm | Dữ liệu chuyển đổi | Điều không được làm |
| --- | --- | --- | --- |
| 1 | Store `cards`, key path `id` | Không gieo dữ liệu người dùng | Không đụng store `prefs` đã có |
| 2 | Index không unique `byTopic` trên `topic` | Không sửa record | Không coi index như bản sao để UI tự ghi |
| 3 | Index không unique `byState` trên `state` | Thêm `state: "new"` nếu chưa có | Không ghi đè trạng thái hợp lệ; không đổi `id` |

Một index không tự thêm trường `state` vào value. Trong bản thiết kế này, bước dữ liệu và bước cấu trúc đều phải xong thì hợp đồng mốc 3 mới được chấp nhận.

Bài chọn **dừng và bảo toàn** nếu gặp thẻ không hợp lệ. Đó là chính sách của bài, không phải quy định IndexedDB bắt buộc ứng dụng nào cũng từ chối như vậy. Một ứng dụng khác có thể có luồng sửa dữ liệu rõ ràng, nhưng không nên lặng lẽ bỏ record rồi báo nâng thành công.

### 3.2. Điều kiện theo mốc, không phải một nhánh duy nhất

Cách lập kế hoạch đúng ý định của lab:

```text
nếu oldVersion < 1: thực hiện bước mốc 1
nếu oldVersion < 2: thực hiện bước mốc 2
nếu oldVersion < 3: thực hiện bước mốc 3
kiểm hợp đồng đích
chờ kết quả nâng
đọc kiểm chứng
```

Không dùng `if / else if / else if` khiến người tạo mới chỉ chạy bước đầu. Không yêu cầu người ở bản 1 phải cài qua bản 2. Đường 0→3 và 1→3 phải là đường được thiết kế, không phải ngoại lệ chưa nghĩ tới.

Điều đó không có nghĩa chạy migration nhiều lần trên cùng phiên bản. **Mở lại cùng phiên bản là phép kiểm không phát sinh bước nâng.** Nó khác với viết một migration tùy ý có thể lặp lại vô hạn.

### 3.3. Bảo toàn không chỉ là đếm record

Giữ số lượng bằng 2 vẫn có thể làm mất `hint` của thẻ đầu tiên. Kiểm tra sau nâng của bài gồm:

- Cùng khóa và thứ tự fixture cho hai thẻ ban đầu.
- Giữ nguyên `title`, `topic` và `hint`.
- Chỉ bổ sung `state` khi field chưa tồn tại.
- Không dùng giá trị mặc định để che `state` đã tồn tại nhưng sai.
- Store `prefs` và dữ liệu của nó byte-về-JSON không đổi.
- Bản xuất ra từ hàm quan sát là bản sao, không có quyền sửa core.

Dữ liệu bài là DTO đơn giản, không có vòng tham chiếu hoặc kiểu đặc biệt. Việc dùng JSON để so kết quả test không phải hướng dẫn dùng JSON thay structured clone cho mọi dữ liệu IndexedDB.

### 3.4. Một sơ đồ trước khi đọc code

```mermaid
flowchart TD
  A["Nạp fixture mới trong RAM"] --> B["Bắt đầu mở tới đích"]
  B --> C{"Version hiện có lớn hơn đích?"}
  C -->|Có| D["Từ chối, giữ bản cũ"]
  C -->|Không| E{"Cần nâng?"}
  E -->|Có| F["Clone bản làm việc"]
  F --> G["Chạy các mốc còn thiếu"]
  G --> H{"Record hoặc schema không hợp lệ?"}
  H -->|Có| I["Abort lab, bỏ draft"]
  H -->|Không| J["Kiểm hợp đồng đích"]
  E -->|Không| J
  J --> K{"Có thay đổi cần chốt?"}
  K -->|Có| L["Commit lab"]
  L -->|Lỗi| I
  L -->|Xong| M["Đọc lại bản đã chốt"]
  K -->|Không| M
  M -->|Đọc được| N["Opened trong mô hình"]
  M -->|Lỗi| O["Readback error, không rollback chốt cũ"]
  P["Bấm dừng trước commit"] --> I
```

## 4. Sản phẩm mẫu: phòng thí nghiệm nâng schema trong RAM

### 4.1. Cách chạy và những giới hạn cố định

Lưu nguyên khối HTML sau thành trang học tập riêng. Trang không tải thư viện, không gửi request, không mở IndexedDB, không đọc cookie, không gọi Web Storage và không dùng tệp của bạn.

Chọn một ca, bấm **Bắt đầu**, sau đó **Bước kế** để quan sát. Đừng coi một bước tương đương một task của trình duyệt: đây là lịch checkpoint do bài định nghĩa.

Giới hạn:

- Đích của lab chỉ là 1, 2 hoặc 3; giao diện dùng đích 3.
- Store thẻ có tối đa bốn record tổng hợp, khóa `c1` đến `c4`.
- Fixture mẫu chỉ dùng hai thẻ, cộng một tùy chọn chung.
- Tối đa ba bước nâng, một bước kiểm, một commit và một readback.
- Không có timer, retry nền, hàng đợi không giới hạn hay đo hiệu năng.
- “Lỗi commit” và “lỗi readback” là cờ fixture, không phải lỗi đĩa thật.

Ca phiên bản 4 chỉ dùng để chứng minh ứng dụng không hiểu version mới thì dừng. Lab không cố giải mã hay hạ dữ liệu đó.

### 4.2. HTML hoàn chỉnh

```html
<!doctype html>
<html lang="vi">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Lab migration trong RAM</title>
<style>
  body { font: 1rem/1.6 system-ui; margin: 1.5rem auto; max-width: 76rem; padding: 0 1rem; }
  button, select { font: inherit; padding: .4rem; margin: .2rem; }
  pre { background: #f3f5f8; padding: 1rem; overflow: auto; white-space: pre-wrap; }
  .panels { display: grid; grid-template-columns: repeat(auto-fit,minmax(18rem,1fr)); gap: 1rem; }
  .notice { border-left: .3rem solid #305cab; padding: .5rem 1rem; }
</style>
<h1>Nâng schema: quan sát bản đã chốt</h1>
<p class="notice">Chỉ mô phỏng trong RAM. Không database, storage, tệp hoặc mạng thật.</p>
<label for="case">Ca tổng hợp</label>
<select id="case">
  <option value="fresh">Tạo mới 0 → 3</option>
  <option value="v1">Có dữ liệu 1 → 3</option>
  <option value="v2">Có dữ liệu 2 → 3</option>
  <option value="v3">Mở lại 3 → 3</option>
  <option value="bad">Dữ liệu lỗi 1 → 3</option>
  <option value="commit-fail">Lỗi lúc chốt 1 → 3</option>
  <option value="readback-fail">Lỗi đọc sau chốt 1 → 3</option>
  <option value="future">Có version 4, ứng dụng chỉ hiểu 3</option>
</select>
<button id="reset" type="button">Nạp lại fixture</button>
<button id="begin" type="button">Bắt đầu</button>
<button id="next" type="button">Bước kế</button>
<button id="cancel" type="button">Dừng trước chốt</button>
<button id="test" type="button">Chạy kiểm tra RAM</button>
<p id="status" role="status" aria-live="polite"></p>
<p id="evidence"></p>
<div class="panels">
  <section><h2>Bản đã chốt trong mô hình</h2><pre id="stored"></pre></section>
  <section><h2>Bản đang chuẩn bị</h2><pre id="draft"></pre></section>
</div>
<h2>Lịch và kết quả</h2>
<pre id="trace"></pre>
<script>
(() => {
  "use strict";
  if (typeof structuredClone !== "function") {
    globalThis.schemaLab = { supported: false };
    return;
  }
  const copy = value => structuredClone(value);
  const own = (object, key) => Object.prototype.hasOwnProperty.call(object, key);
  const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);
  const bad = code => { throw new Error(code); };
  const topics = new Set(["dom", "events"]);
  const states = new Set(["new", "done"]);
  const baseRows = () => [
    { id: "c1", title: "Cây DOM", topic: "dom", hint: "giữ nguyên" },
    { id: "c2", title: "Nhấp chuột", topic: "events" }
  ];
  function checkRecord(row, needState) {
    if (!row || typeof row !== "object" || Array.isArray(row)) bad("ROW_TYPE");
    if (typeof row.id !== "string" || !/^c[1-4]$/.test(row.id)) bad("ROW_ID");
    if (typeof row.title !== "string" || row.title.length < 1 || row.title.length > 40) bad("ROW_TITLE");
    if (!topics.has(row.topic)) bad("ROW_TOPIC");
    if (needState && !states.has(row.state)) bad("ROW_STATE");
  }
  function toV3(row) {
    checkRecord(row, false);
    const result = copy(row);
    if (!own(result, "state")) result.state = "new";
    checkRecord(result, true);
    return result;
  }
  function descriptor(keyPath) {
    return { keyPath, unique: false };
  }
  function checkTarget(database, target) {
    if (database.version !== target) bad("VERSION_MISMATCH");
    const cards = database.stores.cards;
    if (!cards || cards.keyPath !== "id" || !Array.isArray(cards.rows)) bad("CARDS_SCHEMA");
    if (!cards.indexes || cards.rows.length > 4) bad("CARDS_LIMIT");
    if (target >= 2 && !same(cards.indexes.byTopic, descriptor("topic"))) bad("TOPIC_INDEX");
    if (target >= 3 && !same(cards.indexes.byState, descriptor("state"))) bad("STATE_INDEX");
    const ids = new Set();
    for (const row of cards.rows) {
      checkRecord(row, target >= 3);
      if (ids.has(row.id)) bad("DUPLICATE_ID");
      ids.add(row.id);
    }
    return true;
  }
  function fixture(name) {
    const allowed = ["fresh", "v1", "v2", "v3", "bad", "commit-fail", "readback-fail", "future"];
    if (!allowed.includes(name)) bad("UNKNOWN_FIXTURE");
    const old = {
      version: 1,
      stores: {
        cards: { keyPath: "id", indexes: {}, rows: baseRows() },
        prefs: { keyPath: "id", indexes: {}, rows: [{ id: "ui", density: "compact" }] }
      }
    };
    if (name === "fresh") return { database: { version: 0, stores: {} } };
    if (name === "bad") delete old.stores.cards.rows[1].topic;
    if (name === "v2" || name === "v3" || name === "future") {
      old.version = 2;
      old.stores.cards.indexes.byTopic = descriptor("topic");
      old.stores.cards.rows[0].state = "done";
    }
    if (name === "v3" || name === "future") {
      old.version = name === "future" ? 4 : 3;
      old.stores.cards.indexes.byState = descriptor("state");
      old.stores.cards.rows[1].state = "new";
    }
    return {
      database: old,
      commitFails: name === "commit-fail",
      readbackFails: name === "readback-fail"
    };
  }
  function applyMilestone(draft, version) {
    if (version === 1) {
      if (own(draft.stores, "cards")) bad("CARDS_ALREADY_EXISTS");
      draft.stores.cards = { keyPath: "id", indexes: {}, rows: [] };
      return;
    }
    const cards = draft.stores.cards;
    if (!cards || cards.keyPath !== "id" || !Array.isArray(cards.rows)) bad("CARDS_SCHEMA");
    if (!cards.indexes || cards.rows.length > 4) bad("CARDS_LIMIT");
    if (version === 2) {
      if (own(cards.indexes, "byTopic")) bad("TOPIC_ALREADY_EXISTS");
      cards.indexes.byTopic = descriptor("topic");
      return;
    }
    if (version === 3) {
      if (own(cards.indexes, "byState")) bad("STATE_ALREADY_EXISTS");
      cards.indexes.byState = descriptor("state");
      cards.rows = cards.rows.map(toV3);
      return;
    }
    bad("UNKNOWN_MILESTONE");
  }
  function createLab(name, target = 3) {
    if (!Number.isInteger(target) || target < 1 || target > 3) bad("UNSUPPORTED_TARGET");
    const input = fixture(name);
    let stored = copy(input.database);
    const before = copy(stored);
    let draft = null;
    let queue = [];
    let phase = "idle";
    let cause = null;
    let committed = false;
    let writes = 0;
    let readback = null;
    let applied = [];
    let trace = [];
    const note = text => {
      if (trace.length >= 16) bad("TRACE_LIMIT");
      trace.push(text);
    };
    const snapshot = () => copy({
      name, target, phase, cause, committed, writes,
      before, stored, draft, queue, applied, trace, readback,
      canCancel: phase === "running" && !committed
    });
    function abort(code) {
      if (phase !== "running" || committed) return false;
      cause ??= code;
      queue = [];
      draft = null;
      phase = "aborted";
      note("Bỏ draft; bản đã chốt không đổi: " + code);
      return true;
    }
    function begin() {
      if (phase !== "idle") return false;
      if (stored.version > target) {
        cause = "VERSION_TOO_NEW";
        phase = "refused";
        note("Không hạ phiên bản; không ghi");
        return true;
      }
      phase = "running";
      draft = copy(stored);
      if (stored.version < target) {
        draft.version = target;
        for (let version = stored.version + 1; version <= target; version++) {
          queue.push("m" + version);
        }
        queue.push("verify", "commit", "readback");
        note("Có draft mang version đích nhưng chưa được chốt");
      } else {
        queue.push("verify", "readback");
        note("Cùng version; không chạy mốc nâng");
      }
      return true;
    }
    function step() {
      if (phase !== "running") return false;
      const work = queue.shift();
      try {
        if (/^m[1-3]$/.test(work)) {
          const version = Number(work.slice(1));
          applyMilestone(draft, version);
          applied.push(version);
          note("Đã chuẩn bị mốc " + version);
        } else if (work === "verify") {
          checkTarget(draft, target);
          if (!same(draft.stores.prefs, before.stores.prefs)) bad("UNRELATED_STORE_CHANGED");
          note("Hợp đồng đích hợp lệ trong mô hình");
        } else if (work === "commit") {
          if (input.commitFails) bad("COMMIT_FAILED");
          stored = copy(draft);
          committed = true;
          writes++;
          draft = null;
          note("Đã chốt vào RAM; còn bước đọc kiểm chứng");
        } else if (work === "readback") {
          if (input.readbackFails) {
            cause = "READBACK_FAILED";
            phase = "readback-error";
            queue = [];
            draft = null;
            note("Đọc lại lỗi; không hoàn tác bản đã chốt");
            return true;
          }
          checkTarget(stored, target);
          readback = copy(stored);
          phase = "opened";
          draft = null;
          note(writes ? "Đã mở và đọc lại bản mới" : "Đã mở lại; không ghi");
        } else {
          bad("BAD_CHECKPOINT");
        }
      } catch (error) {
        abort(error instanceof Error ? error.message : "UNEXPECTED");
      }
      return true;
    }
    return Object.freeze({ begin, step, cancel: () => abort("USER_CANCEL"), view: snapshot });
  }
  function runAll(lab) {
    lab.begin();
    for (let count = 0; count < 8 && lab.view().phase === "running"; count++) lab.step();
    if (lab.view().phase === "running") bad("TEST_STEP_LIMIT");
    return lab.view();
  }
  function selfTest() {
    let count = 0;
    const ok = (value, label) => {
      count++;
      if (!value) throw new Error("Test " + count + ": " + label);
    };
    const eq = (a, b, label) => ok(same(a, b), label);
    const fresh = createLab("fresh");
    ok(fresh.view().phase === "idle", "fresh idle");
    ok(fresh.begin(), "begin once");
    ok(!fresh.begin(), "no second begin");
    eq(fresh.view().queue, ["m1", "m2", "m3", "verify", "commit", "readback"], "fresh plan");
    ok(fresh.view().stored.version === 0, "not committed");
    fresh.step();
    ok(fresh.view().draft.stores.cards.rows.length === 0, "m1 empty, no fake user data");
    ok(fresh.view().stored.version === 0, "m1 not publish");
    for (let i = 0; i < 3; i++) fresh.step();
    ok(fresh.view().stored.version === 0, "verified is not commit");
    fresh.step();
    ok(fresh.view().committed && fresh.view().phase === "running", "commit before readback");
    ok(!fresh.cancel(), "cannot rollback committed");
    fresh.step();
    ok(fresh.view().phase === "opened", "fresh opened");
    eq(fresh.view().applied, [1, 2, 3], "all milestones");
    ok(fresh.view().writes === 1, "one commit");
    ok(fresh.view().stored.stores.cards.rows.length === 0, "no seed data");
    ok(!fresh.step(), "finished no step");
    const from1 = runAll(createLab("v1"));
    ok(from1.phase === "opened", "v1 opened");
    eq(from1.applied, [2, 3], "skip installation m1");
    ok(from1.stored.stores.cards.rows.length === 2, "same count");
    ok(from1.stored.stores.cards.rows[0].id === "c1", "same key");
    ok(from1.stored.stores.cards.rows[0].hint === "giữ nguyên", "preserve extra field");
    ok(from1.stored.stores.cards.rows.every(row => row.state === "new"), "default only absent");
    eq(from1.stored.stores.prefs, from1.before.stores.prefs, "preserve prefs");
    ok(from1.before.version === 1, "before unchanged");
    ok(from1.readback.version === 3, "readback target");
    const from2 = runAll(createLab("v2"));
    eq(from2.applied, [3], "v2 path");
    ok(from2.stored.stores.cards.rows[0].state === "done", "preserve valid state");
    ok(from2.stored.stores.cards.rows[1].state === "new", "fill missing state");
    const again = runAll(createLab("v3"));
    ok(again.phase === "opened", "reopen");
    eq(again.applied, [], "reopen no milestones");
    ok(again.writes === 0 && !again.committed, "reopen no commit");
    eq(again.stored, again.before, "reopen unchanged");
    const broken = runAll(createLab("bad"));
    ok(broken.phase === "aborted", "invalid aborted");
    ok(broken.cause === "ROW_TOPIC", "first cause");
    eq(broken.stored, broken.before, "invalid rollback");
    ok(broken.stored.version === 1, "failed version unchanged");
    eq(broken.applied, [2], "prepared m2 not persisted");
    ok(broken.draft === null && broken.queue.length === 0, "draft discarded");
    const failed = runAll(createLab("commit-fail"));
    ok(failed.phase === "aborted" && failed.cause === "COMMIT_FAILED", "commit failure");
    eq(failed.stored, failed.before, "commit failure preserves");
    ok(failed.writes === 0, "no successful write");
    const late = runAll(createLab("readback-fail"));
    ok(late.phase === "readback-error", "readback separated");
    ok(late.committed && late.stored.version === 3, "committed remains");
    ok(late.readback === null, "not verified by readback");
    ok(late.writes === 1, "write recorded");
    const newer = runAll(createLab("future"));
    ok(newer.phase === "refused" && newer.cause === "VERSION_TOO_NEW", "future refused");
    eq(newer.stored, newer.before, "future preserved");
    ok(newer.writes === 0 && newer.applied.length === 0, "future not interpreted");
    const cancel = createLab("v1");
    cancel.begin(); cancel.step();
    ok(cancel.cancel(), "cancel before commit");
    eq(cancel.view().stored, cancel.view().before, "cancel preserves");
    ok(cancel.view().cause === "USER_CANCEL", "cancel cause");
    ok(!cancel.cancel() && !cancel.step(), "terminal no effect");
    const leak = createLab("v1");
    const external = leak.view();
    external.stored.stores.cards.rows[0].title = "changed";
    ok(leak.view().stored.stores.cards.rows[0].title === "Cây DOM", "view clone");
    const low = runAll(createLab("fresh", 1));
    eq(low.applied, [1], "target1");
    ok(low.stored.version === 1 && !own(low.stored.stores.cards.indexes, "byTopic"), "no future index");
    const mid = runAll(createLab("v1", 2));
    eq(mid.applied, [2], "target2");
    ok(!own(mid.stored.stores.cards.rows[0], "state"), "v2 no state migration");
    return count;
  }
  globalThis.schemaLab = Object.freeze({
    supported: true, fixture, createLab, runAll, toV3, checkTarget, selfTest
  });
})();
</script>
<script>
(() => {
  "use strict";
  const byId = id => document.getElementById(id);
  const api = globalThis.schemaLab;
  const status = byId("status");
  const beginButton = byId("begin");
  const nextButton = byId("next");
  const cancelButton = byId("cancel");
  const testButton = byId("test");
  if (!api || !api.supported) {
    status.textContent = "Môi trường thiếu structuredClone; không chạy lab.";
    for (const id of ["reset", "begin", "next", "cancel", "test"]) byId(id).disabled = true;
    return;
  }
  let lab;
  const labels = {
    idle: "Đã nạp fixture; chưa bắt đầu.",
    running: "Đang chạy checkpoint mô phỏng.",
    opened: "Đã mở và đọc kiểm chứng trong mô hình.",
    aborted: "Đã bỏ draft; giữ bản trước.",
    refused: "Không hiểu phiên bản mới hơn; không thay dữ liệu.",
    "readback-error": "Đã chốt nhưng chưa đọc kiểm chứng được."
  };
  function render() {
    const view = lab.view();
    status.textContent = labels[view.phase] + (view.cause ? " Mã: " + view.cause : "");
    byId("stored").textContent = JSON.stringify(view.stored, null, 2);
    byId("draft").textContent = view.draft ? JSON.stringify(view.draft, null, 2) : "Không có draft.";
    byId("trace").textContent = JSON.stringify({
      target: view.target, phase: view.phase, prepared: view.applied,
      remaining: view.queue, writesInMock: view.writes,
      committedInMock: view.committed, readback: view.readback,
      trace: view.trace
    }, null, 2);
    beginButton.disabled = view.phase !== "idle";
    nextButton.disabled = view.phase !== "running";
    cancelButton.disabled = !view.canCancel;
  }
  function load() {
    lab = api.createLab(byId("case").value);
    byId("evidence").textContent = "";
    render();
  }
  byId("reset").addEventListener("click", load);
  beginButton.addEventListener("click", () => { lab.begin(); render(); });
  nextButton.addEventListener("click", () => { lab.step(); render(); });
  cancelButton.addEventListener("click", () => { lab.cancel(); render(); });
  testButton.addEventListener("click", () => {
    try {
      byId("evidence").textContent = api.selfTest() + " assertions RAM PASS; không phải kiểm thử IDB native.";
    } catch (error) {
      byId("evidence").textContent = "FAIL: " + error.message;
    }
  });
  load();
})();
</script>
</html>
```

### 4.3. Ba quyết định thiết kế và cái giá của chúng

**Một bản làm việc tách khỏi bản đã chốt.** Mọi mốc nâng sửa `draft`. Lúc commit thành công mới thay `stored`. Vì vậy lỗi mốc 3 không làm index của mốc 2 xuất hiện ở bản đã chốt. Cái giá trong RAM là có bản sao; đây không phải mô tả cách engine IndexedDB cài đặt rollback trên đĩa.

**Tách việc chốt khỏi việc đọc kiểm chứng.** Ca `readback-fail` cố ý giữ version 3 và `writes: 1` trong khi chưa thể báo `opened`. Nó buộc UI nói đúng: đã có kết quả ghi trong mô hình, nhưng bước đọc sau đó thất bại. Cái giá là phải có một trạng thái riêng, không gom mọi lỗi về “chưa lưu”.

**Chỉ hỗ trợ những mốc có hợp đồng rõ.** Ca `future` không mở và không biến version 4 thành 3. Giới hạn này giảm khả năng vô tình làm mất dữ liệu khi mã cũ quay lại. Cái giá là ứng dụng cần thông báo cập nhật thay vì cố làm mọi tính năng tiếp tục chạy bằng suy đoán.

### 4.4. Một đường đi đầu-cuối cụ thể

Chọn `Có dữ liệu 1 → 3`:

1. Sau **Bắt đầu**, bản đã chốt vẫn có version 1. Draft mang version đích 3 nhưng chưa có đủ thay đổi.
2. Bước đầu chuẩn bị mốc 2, thêm mô tả `byTopic` trong draft.
3. Bước sau chuẩn bị mốc 3, thêm `byState` và `state` cho hai thẻ.
4. Bước kiểm hợp đồng xác nhận schema, bản ghi và store không liên quan.
5. Bước commit thay bản RAM đã chốt. Nút dừng bị vô hiệu vì không còn phần chuẩn bị để bỏ.
6. Readback tạo ảnh chụp kiểm chứng và chuyển `opened`.

Kết quả phải còn `hint: "giữ nguyên"` ở `c1`, store `prefs` như cũ, hai thẻ vẫn là `c1` và `c2`. Nếu chỉ nhìn version hoặc số lượng record, bạn chưa kiểm đủ điều bài muốn bảo vệ.

Đổi sang ca `bad` và chạy lại từ fixture mới. Sau mốc 2, mốc 3 gặp `ROW_TOPIC`. Bản đã chốt phải còn version 1, không có `byTopic` mới, không record nào có state do lượt thất bại đó thêm vào.

## 5. Đọc migration theo bất biến, không theo tên API

### 5.1. Vì sao không thay cả record bằng ba field mới?

Đoạn sau có vẻ ngắn nhưng không bảo toàn dữ liệu:

```js
// Chỉ là hàm minh họa sai, không được dùng để thay bản ghi.
function loseUnknownFields(row) {
  return { id: row.id, title: row.title, state: "new" };
}
console.assert(loseUnknownFields({ id: "c1", title: "A", topic: "dom", hint: "x" }).hint === undefined);
```

Nó làm mất `topic` và `hint`, đồng thời ghi đè trạng thái đã có. Một test chỉ đếm hàng sẽ không phát hiện.

`toV3` của lab chọn cách khác: xác nhận field bắt buộc cũ, clone DTO, chỉ thêm mặc định khi field thực sự chưa tồn tại, rồi kiểm hợp đồng mới. Nó không chọn “giá trị truthy” vì chuỗi rỗng hoặc `null` cần được xem là sai hợp đồng, không phải vắng field.

Bảo toàn field lạ trong ví dụ **không** có nghĩa lưu mọi object mà ứng dụng từng nhận. Phải xác định giới hạn, mục đích và kiểu dữ liệu trước khi lưu từ đầu. Lab chỉ dùng DTO tổng hợp nhỏ, không có dữ liệu cá nhân.

### 5.2. Bổ sung field khác với đổi khóa

Bài cố ý không đổi key path `id`. Chuyển từ một kiểu khóa sang kiểu khác không chỉ là đổi tên thuộc tính trên record: có thể cần chiến lược dữ liệu/schema khác và kiểm ánh xạ danh tính.

Đừng ghép một ca đổi khóa vào migration này rồi tiếp tục dùng bằng chứng test cũ. Phạm vi đã kiểm là bổ sung index và field không đổi danh tính. Các kế hoạch ngoài phạm vi đó cần fixture, điều kiện rollback và sự đánh giá riêng.

### 5.3. Version đích chưa phải bằng chứng chốt

Trong lab, `draft.version = target` được gán ngay lúc bắt đầu. Đây là bẫy học tập có chủ ý: nhìn thấy số 3 trên object đang chuẩn bị không cho bạn quyền đổi nhãn sang thành công.

`stored.version` là bản đã chốt của mô hình. `readback` là kết quả kiểm chứng sau đó. Ba chỗ cùng có thể hiển thị số 3 nhưng quyền kết luận khác nhau.

Không chép object của lab thành mô hình trạng thái native đầy đủ. Khi làm việc với IDB thật, đọc đúng sự kiện/transaction/request thay vì suy từ việc thuộc tính có giá trị mong muốn.

### 5.4. Nút dừng không phải API hủy open native

`cancel()` ở đây là hàm của lab. Nó chỉ bỏ draft trước checkpoint commit. Một request mở IndexedDB không tự có phương thức `cancel()` giống hàm này.

Khi người dùng rời màn hình trong ứng dụng thật, quyền nhận kết quả và quyền sở hữu kết nối vẫn phải được quản lý. Không diễn giải việc UI bỏ chờ thành bằng chứng rằng engine đã ngừng nâng. Bài không triển khai adapter đóng kết nối muộn; nếu cần, hãy tách luồng giao diện đó khỏi migration dữ liệu và kiểm thử riêng.

### 5.5. “Không tự xóa” là một đường phục hồi hợp lệ

Ca `bad` để lại dữ liệu nguyên bản nhằm cho ứng dụng có thể:

- Báo không đọc được theo hợp đồng hiện tại.
- Dừng các thao tác cần schema mới.
- Cho phép xem thông tin không nhạy cảm về nguyên nhân.
- Chuyển sang một quy trình sửa/khôi phục được thiết kế và được người dùng hiểu.

Nó không âm thầm thay bằng database rỗng. Một trải nghiệm “không còn lỗi vì dữ liệu đã biến mất” không phải thành công migration.

Trong bài không có nút xóa dữ liệu thật. Nạp lại fixture chỉ là bắt đầu một thí nghiệm độc lập với hai object mới trong RAM.

## 6. Ánh xạ sang code nâng cấp mà không mở database

Phần này cung cấp một hàm đăng ký công việc để bạn đọc hình dạng native API. **Không có lời gọi `indexedDB.open`.** Bộ kiểm thử ở mục sau chỉ đưa fake spy vào hàm; nó không truy cập cơ sở dữ liệu thật.

Hàm cần được gọi trong callback `upgradeneeded` đang hoạt động của một adapter do ứng dụng quản lý. `db` và `tx` tương ứng với kết nối và upgrade transaction của callback ấy. Adapter bên ngoài phải quan sát lỗi mở và kết quả cuối; `remember` chỉ giữ nguyên nhân, không phải một tín hiệu thành công.

```js
function installCardUpgrade(db, tx, oldVersion, remember) {
  let stopped = false;
  const fail = (code, error) => {
    if (stopped) return;
    stopped = true;
    remember({ code, name: error && error.name ? error.name : "Error" });
    try { tx.abort(); } catch { /* Lỗi cuối cùng còn do adapter ngoài quan sát. */ }
  };
  try {
    if (!Number.isInteger(oldVersion) || oldVersion < 0 || oldVersion >= 3) {
      throw new Error("Unsupported input for this upgrade handler");
    }
    if (oldVersion < 1) db.createObjectStore("cards", { keyPath: "id" });
    const cards = tx.objectStore("cards");
    if (oldVersion < 2) cards.createIndex("byTopic", "topic", { unique: false });
    if (oldVersion < 3) {
      cards.createIndex("byState", "state", { unique: false });
      const request = cards.openCursor();
      request.addEventListener("error", () => {
        remember({ code: "CURSOR_REQUEST_ERROR", name: request.error && request.error.name });
        // Không preventDefault: ví dụ không tiếp tục sau lỗi request.
      });
      request.addEventListener("success", () => {
        if (stopped) return;
        const cursor = request.result;
        if (!cursor) return;
        try {
          const value = globalThis.schemaLab.toV3(cursor.value);
          const update = cursor.update(value);
          update.addEventListener("error", () => {
            remember({ code: "UPDATE_REQUEST_ERROR", name: update.error && update.error.name });
          });
          update.addEventListener("success", () => {
            if (!stopped) cursor.continue();
          });
        } catch (error) {
          fail("ROW_MIGRATION_ERROR", error);
        }
      });
    }
  } catch (error) {
    fail("UPGRADE_REGISTRATION_ERROR", error);
  }
}
```

### 6.1. Những điều hàm này làm, và không làm

- Đường tạo mới `oldVersion = 0` đi qua các mốc cấu trúc cần thiết.
- Đường từ 1 không gọi tạo store lần nữa.
- Đường từ 2 không gọi tạo `byTopic` lần nữa.
- Việc tiếp tục cursor chỉ diễn ra sau thành công của update, trong chuỗi request liên quan.
- Giá trị trước/sau được dựng qua cùng hợp đồng `toV3` để giảm khả năng hai bản diễn giải lệch nhau.
- Không có thao tác đọc mạng, chờ timer hoặc dialog trong handler.
- Không có xóa database, xóa store, clear store hoặc thay key path.
- Không có logic gieo thẻ mẫu vào kho người dùng.

**Nó không phải adapter mở hoàn chỉnh.** Nó không giải quyết blocked, đóng kết nối cũ, giao kết nối cho caller, timeout UI, giới hạn quy mô dữ liệu thật hoặc lỗi I/O. `remember` phải là callback nhỏ, không ném lỗi và không ghi dữ liệu nhạy cảm. Để nắm lỗi cuối, adapter ngoài vẫn cần quan sát giao dịch và request mở.

Trong native, không dựa vào “mọi `await` đều được” hay “mọi `await` đều hỏng”. Phải xét vòng đời transaction và ngữ cảnh đặt request. Chuỗi callback ở đây tránh đưa một công việc không liên quan vào giữa migration; nó không phải phép chứng minh về mọi lịch microtask của mọi engine. [MDN: IDBTransaction](https://developer.mozilla.org/en-US/docs/Web/API/IDBTransaction)

### 6.2. Tại sao tạo byState trước khi cursor đi hết không phải thành công?

Đăng ký cấu trúc mới không hoàn tất việc chuyển mọi record. Cả hai nằm trong quá trình nâng. Một record lỗi ở giữa phải dẫn tới thất bại của lượt, chứ không được bỏ qua chỉ để cursor tới cuối.

Trong lab, điều này quan sát qua draft và stored. Trong native, dựa vào điểm hoàn tất đúng của giao dịch/yêu cầu, không lấy việc createIndex trả về một handle làm biên nhận chốt toàn bộ.

### 6.3. Fake chỉ chứng minh đường đăng ký

Có thể kiểm hình dạng đăng ký mà không giả vờ có engine:

```js
function checkRegistration(install) {
  let assertions = 0;
  const ok = value => {
    assertions++;
    if (!value) throw new Error("Registration check " + assertions);
  };
  for (const oldVersion of [0, 1, 2]) {
    const calls = [];
    let aborts = 0;
    const fakeRequest = { addEventListener(type) { calls.push(["listen", type]); } };
    const fakeStore = {
      createIndex(name, keyPath, options) { calls.push(["index", name, keyPath, options.unique]); },
      openCursor() { calls.push(["cursor"]); return fakeRequest; }
    };
    const fakeDb = { createObjectStore(name, options) { calls.push(["store", name, options.keyPath]); } };
    const fakeTx = {
      objectStore(name) { calls.push(["use", name]); return fakeStore; },
      abort() { aborts++; }
    };
    install(fakeDb, fakeTx, oldVersion, () => {});
    const indexNames = calls.filter(row => row[0] === "index").map(row => row[1]);
    ok(calls.filter(row => row[0] === "store").length === (oldVersion === 0 ? 1 : 0));
    ok(indexNames.includes("byTopic") === (oldVersion < 2));
    ok(indexNames.includes("byState"));
    ok(calls.filter(row => row[0] === "cursor").length === 1);
    ok(aborts === 0);
  }
  return assertions;
}
console.assert(checkRegistration(installCardUpgrade) === 15);
```

Kết quả 15 assertions của spy chỉ xác nhận lời gọi và điều kiện mốc. Fake này không chạy request, không có sự kiện IDB, không rollback và không lưu record. Test nó qua không có nghĩa migration đã được kiểm trên trình duyệt.

## 7. Ma trận kiểm thử: đầu vào cũ là một phần của sản phẩm

### 7.1. Các ca bắt buộc với lab

| Ca | Bước nâng chuẩn bị | Kết quả cuối mong đợi | Bản đã chốt |
| --- | --- | --- | --- |
| fresh | 1, 2, 3 | opened | version 3, store rỗng hợp lệ |
| v1 | 2, 3 | opened | giữ hai thẻ, thêm state |
| v2 | 3 | opened | giữ done ở c1, thêm new ở c2 |
| v3 | Không | opened | không ghi lần nào |
| bad | Chuẩn bị xong 2 rồi lỗi ở 3 | aborted | nguyên version 1 và dữ liệu cũ |
| commit-fail | 2, 3; kiểm hợp đồng xong | aborted | nguyên bản trước |
| readback-fail | 2, 3 rồi commit | readback-error | version 3 đã chốt, không giả rollback |
| future | Không | refused | nguyên version 4 |

Ngoài ra, thử nút dừng sau mốc 2 nhưng trước commit. `cancel()` phải trả true một lần, bỏ draft và không thay bản trước. Thử dừng sau commit phải trả false.

### 7.2. Vì sao đường fresh và đường v1 không thể thay nhau?

Fresh không có record cũ nên không kiểm được bảo toàn dữ liệu. V1 có dữ liệu nên không kiểm được việc tạo store lần đầu. Cả hai cần có.

Tương tự, kiểm 1→2 rồi 2→3 không thay được 1→3. Cấu trúc điều kiện sai kiểu `else if` có thể vô tình qua các test tuần tự nhưng hỏng khi người dùng bỏ qua một bản phát hành.

Trong lab, ma trận cũng có đích 1 và 2 ở self-test. Chúng chứng minh không tự chạy những mốc tương lai, thay vì chỉ có một hàm luôn ép mọi trường hợp lên 3.

### 7.3. Kiểm đúng điểm thất bại

Một test rollback cần chụp bản đã chốt **trước** nâng. Sau lỗi, so toàn bộ dữ liệu sở hữu trong fixture, không chỉ `version`.

Một test bảo toàn cần so field thực tế. Một test reopen cần xem số bước nâng và số lần ghi. Một test đọc sau chốt cần khẳng định dữ liệu vẫn đã chốt khi đọc kiểm chứng lỗi.

Nếu test gom mọi kết quả không-opened thành “không lưu”, nó sẽ kết luận sai với `readback-fail`. Chính test cần dùng mô hình trạng thái đủ rõ để bắt lỗi UI, không lặp lại lỗi UI.

### 7.4. Tách test biến đổi khỏi test tích hợp

`toV3` là hàm thuần phù hợp test nhỏ:

```js
(() => {
  const api = globalThis.schemaLab;
  const old = { id: "c1", title: "A", topic: "dom", hint: "x" };
  const next = api.toV3(old);
  console.assert(next.state === "new");
  console.assert(next.hint === "x");
  console.assert(!Object.prototype.hasOwnProperty.call(old, "state"));
  console.assert(api.toV3({ ...old, state: "done" }).state === "done");
  let failed = false;
  try { api.toV3({ ...old, state: "" }); } catch { failed = true; }
  console.assert(failed);
})();
```

Test này không kiểm versionchange transaction. Ngược lại, một test request complete không đủ phát hiện việc bỏ mất field trong mapper. Hai lớp bổ sung, không thay thế nhau.

### 7.5. Ranh giới bằng chứng

Bạn có thể kiểm ngay trong Node có structuredClone:

- Hàm chuyển đổi DTO và chính sách giữ field.
- Kế hoạch mốc, copy boundary và số lần commit RAM.
- Các fixture lỗi xác định.
- Adapter UI qua DOM shim có kiểm soát.
- Hình dạng đăng ký schema qua fake spy.

**Chưa được chứng minh bằng lab:** scheduler IDB, blocked giữa tab thật, update cursor thật, index population native, quota, lỗi đĩa, persistence qua restart, tab bị đóng bất ngờ, render CSS, thao tác bàn phím hoặc công nghệ hỗ trợ.

Một khối HTML tự chứa không tự động là một bài kiểm accessibility đã chạy. Các nhãn, trạng thái và điều khiển chỉ cho bạn đầu vào để kiểm tiếp trên môi trường phù hợp.

### 7.6. Bằng chứng chạy từ mã đã lưu

Bản soạn được kiểm bằng **Node v24.24.0**, với mã trích lại từ chính Markdown:

- Hàm công bố `selfTest()` trả **56 assertions PASS**.
- Bộ kiểm bổ sung có **175 assertions logic/biên PASS**, gồm mọi fixture, đích 1/2/3, copy boundary, field sai và cửa sổ dừng.
- Adapter đăng ký migration chạy với fake scheduler hữu hạn: **30 assertions PASS**; chỉ object RAM, không có IDB engine.
- DOM/event shim kiểm nút, trạng thái, reset fixture và thiếu API: **44 assertions PASS**.
- Cả **9 khối JavaScript**, gồm năm lời giải, thực thi PASS; **35 console.assert** của các snippet không thất bại. Spy công bố còn kiểm riêng **15 assertions đăng ký**.
- **11 đơn vị JavaScript/script** compile PASS; **12 code fences** đóng đủ.
- Các bẫy truy cập xác nhận **0 lần gọi native database/storage/cookie/network** trong phạm vi test.

Đây là bằng chứng hữu hạn cho mã và mô hình của bài, không phải chứng nhận native browser, IndexedDB, cursor, giao dịch, I/O, quota, nhiều tab, persistence, bàn phím hoặc AT đã được kiểm. Những mục đó vẫn **NOT_TESTED**.

### 7.7. Kiểm duyệt độc lập ở Phase 2

Mã được trích lại và chạy độc lập trên **Node v24.24.0**: bộ công bố vẫn trả **56 assertions PASS**; **172 assertions logic/biên**, **53 assertions adapter với fake hữu hạn** và **73 assertions DOM/event shim PASS**. Cả năm lời giải được thực thi; **35 console.assert** trong các khối JavaScript đều chuyển thành lỗi test nếu sai. **11 đơn vị JavaScript/script compile PASS**. Các đường dừng trước chốt, từ chối version mới hơn, giữ field, lỗi schema/record/update và readback sau chốt được kiểm riêng. Fake lỗi request chỉ kiểm việc ghi nhận lỗi và không tiếp tục cursor; nó không chứng minh engine tự abort.

Đối chiếu độc lập [W3C IndexedDB, các mục 2.7.3 và 5.1–5.8](https://w3c.github.io/IndexedDB/) xác nhận upgrade transaction có phạm vi riêng, thay đổi version/schema thuộc lượt nâng và đường abort khôi phục phần thay đổi chưa chốt. Quy tắc default state, bảng mốc và checkpoint readback vẫn là chính sách của lab. Liên kết mở kết nối dẫn tới đặc tả chính, mục **5.1 Opening a database connection**, thay vì dựa vào fragment không chắc chắn.

Toàn bộ **12 fenced blocks gốc giữ byte-exact**. Bẫy test ghi nhận **0 lần truy cập native DB/storage/network**. Không suy kết quả Node, fake hoặc DOM shim thành bằng chứng về IndexedDB native, task scheduling, I/O, quota, nhiều tab, rendering, bàn phím hay AT; các mục đó vẫn **NOT_TESTED**.

## Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân cần tìm | Cách sửa trong hợp đồng bài |
| --- | --- | --- |
| Tạo mới lên 3 chỉ có store, thiếu index | Dùng else-if cho những mốc đều phải chạy | Lập danh sách mọi mốc còn thiếu; test 0→3 |
| Người dùng bản 1 bị yêu cầu mở bản 2 trước | Chỉ test nâng liền kề | Thêm fixture 1→3 và xác nhận [2,3] |
| Thẻ done trở về new | Mapper ghi mặc định vô điều kiện | Chỉ mặc định khi field vắng; kiểm done được giữ |
| Đủ hai thẻ nhưng mất hint | Dựng object mới từ vài field rồi quên phần còn lại | Nêu rõ chính sách field; so giá trị bảo toàn |
| Có byState nhưng filter không ra thẻ cũ | Nhầm thêm index với thêm state trong record | Test cả schema và mapper dữ liệu |
| Thấy draft.version 3 thì báo đã xong | Lấy trạng thái chuẩn bị làm biên nhận commit | Tách draft/stored/readback và trạng thái UI |
| Lỗi record thứ hai nhưng record đầu có state mới trong bản chốt | Ghi từng phần ra ngoài phạm vi nâng | Chuyển đổi trong phạm vi có thể hủy; test toàn snapshot |
| Lỗi đọc sau commit làm UI báo chưa ghi gì | Gom mọi lỗi vào một nhánh | Có readback-error riêng, giữ thông tin commit |
| Mở bản cũ tự xóa bản mới hơn | Dùng reset như phương án tương thích | Từ chối version chưa hiểu, không tự hạ |
| Reopen mốc 3 lại chạy mapper | Nhầm kiểm hợp đồng với migration lặp | Test applied rỗng và writes bằng 0 |
| Bấm Dừng sau chốt làm UI tuyên bố đã hoàn tác | Không phân biệt bỏ chuẩn bị với đảo ngược chốt | Chặn cancel sau commit, thông báo đúng phạm vi |
| Spy qua hết nên ghi “đã test IndexedDB” | Đánh đồng API giả với engine | Báo rõ fake/Node/DOM shim và native NOT_TESTED |

Những cách sửa trong bảng đều có điều kiện quan sát được ở lab. Không cần thay bằng dữ liệu lớn hoặc chạy lên kho thật để làm bài “thực tế hơn”.

## Bài thực hành

Mỗi bài bắt đầu bằng fixture mới. Chỉ dùng API `schemaLab`, DTO nhỏ và RAM. Không tăng số record, không gọi IndexedDB thật và không thêm network. Làm phần đề trước rồi mới mở đáp án.

### Bài 1. Chứng minh nâng cách phiên bản

Viết `provePaths()` trả ba mảng `applied` cho `fresh`, `v1`, `v2` khi mở tới 3. Kèm một assertion cho từng đường và một assertion rằng fresh không tự có hai thẻ mẫu.

Tiêu chí: kết quả không được tính bằng hằng số đơn thuần; phải lấy từ core sau khi chạy.

### Bài 2. Đếm record chưa đủ

Viết `provePreserved()` chạy v1 và kiểm `id`, `title`, `topic`, `hint` của từng record gốc còn nguyên. Kiểm thêm store `prefs` nguyên vẹn và hai record có state hợp lệ.

Tiêu chí: test phải thất bại nếu mapper bị thay bằng hàm chỉ trả `id/title/state`.

### Bài 3. Một lỗi, hai loại lịch sử

Viết `compareFailures()` chạy `commit-fail` và `readback-fail`. Trả cặp `phase/version/writes`. Kiểm commit-fail còn version 1/writes0; readback-fail ở version3/writes1 và không có kết quả readback.

Tiêu chí: không chỉ kiểm cả hai đều không phải opened.

### Bài 4. Tìm cửa sổ dừng

Viết `stopAtBoundary()` với hai lab v1 mới:

- Lab A: bắt đầu, chạy mốc 2, dừng; bản chốt không đổi.
- Lab B: chạy tới ngay sau commit nhưng trước readback; dừng trả false, sau readback mở được.

Tiêu chí: giới hạn vòng lặp tối đa tám checkpoint và kiểm chính xác trạng thái trước khi thử dừng.

### Bài 5. Bản mới hơn ứng dụng

Viết `protectFuture()` xác nhận `future` bị từ chối mà không chạy bước nâng, không ghi và không thay snapshot. Sau đó thử sửa object từ `view()` và chứng minh core không bị sửa theo.

Tiêu chí: không đọc nội dung version4 để tự chuyển ngược về3.

<details>
<summary>Mở lời giải Bài 1–5 và lý do kiểm tra</summary>

Các lời giải dùng `console.assert` để ngắn. Khi đưa vào test runner, cấu hình assertion phải làm test thất bại thật; một dòng console không đỏ không thay việc kiểm exit status.

**Bài 1**

```js
function provePaths() {
  const api = globalThis.schemaLab;
  const a = api.runAll(api.createLab("fresh"));
  const b = api.runAll(api.createLab("v1"));
  const c = api.runAll(api.createLab("v2"));
  console.assert(JSON.stringify(a.applied) === "[1,2,3]");
  console.assert(JSON.stringify(b.applied) === "[2,3]");
  console.assert(JSON.stringify(c.applied) === "[3]");
  console.assert(a.stored.stores.cards.rows.length === 0);
  return [a.applied, b.applied, c.applied];
}
provePaths();
```

Fresh không có dữ liệu người dùng để chuyển nên record rỗng là đúng. Seed hai thẻ chỉ để hình ảnh đẹp sẽ trộn fixture với dữ liệu thật của sản phẩm.

**Bài 2**

```js
function provePreserved() {
  const api = globalThis.schemaLab;
  const result = api.runAll(api.createLab("v1"));
  const before = result.before.stores.cards.rows;
  const after = result.stored.stores.cards.rows;
  console.assert(before.length === after.length);
  for (let index = 0; index < before.length; index++) {
    for (const key of Object.keys(before[index])) {
      console.assert(JSON.stringify(before[index][key]) === JSON.stringify(after[index][key]));
    }
    console.assert(after[index].state === "new");
  }
  console.assert(JSON.stringify(result.before.stores.prefs) === JSON.stringify(result.stored.stores.prefs));
  return result.phase === "opened";
}
console.assert(provePreserved());
```

Vòng kiểm đi qua field gốc vì hợp đồng bài muốn giữ chúng. Nó không chỉ so danh sách field mới mà giao diện đang biết.

**Bài 3**

```js
function compareFailures() {
  const api = globalThis.schemaLab;
  const a = api.runAll(api.createLab("commit-fail"));
  const b = api.runAll(api.createLab("readback-fail"));
  console.assert(a.phase === "aborted" && a.stored.version === 1 && a.writes === 0);
  console.assert(b.phase === "readback-error" && b.stored.version === 3 && b.writes === 1);
  console.assert(b.readback === null && b.committed);
  return [a, b].map(item => [item.phase, item.stored.version, item.writes]);
}
compareFailures();
```

Đường thứ hai không được tự phục hồi bằng việc ghi bản cũ đè lên bản mới. Nó cần xử lý lỗi kiểm chứng, không giả vờ chưa xảy ra commit.

**Bài 4**

```js
function stopAtBoundary() {
  const api = globalThis.schemaLab;
  const a = api.createLab("v1");
  a.begin(); a.step();
  console.assert(a.cancel());
  console.assert(JSON.stringify(a.view().stored) === JSON.stringify(a.view().before));
  const b = api.createLab("v1");
  b.begin();
  for (let i = 0; i < 8 && !b.view().committed && b.view().phase === "running"; i++) b.step();
  console.assert(b.view().phase === "running" && b.view().committed);
  console.assert(!b.cancel());
  b.step();
  console.assert(b.view().phase === "opened" && b.view().stored.version === 3);
  return true;
}
stopAtBoundary();
```

Đây là cửa sổ của checkpoint lab, không phải API hủy request mở native.

**Bài 5**

```js
function protectFuture() {
  const api = globalThis.schemaLab;
  const lab = api.createLab("future");
  api.runAll(lab);
  const view = lab.view();
  console.assert(view.phase === "refused" && view.cause === "VERSION_TOO_NEW");
  console.assert(view.writes === 0 && view.applied.length === 0);
  console.assert(JSON.stringify(view.stored) === JSON.stringify(view.before));
  view.stored.version = 3;
  console.assert(lab.view().stored.version === 4);
  return true;
}
protectFuture();
```

Không hiểu dữ liệu mới là lý do giữ nguyên, không phải lý do thử đoán. Copy boundary ở view ngăn việc vẽ UI vô tình biến thành quyền sửa kho.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao đường 0→3 cần kiểm riêng với đường1→3, dù cuối cùng đều có version3?
2. `createIndex("byState", "state")` có tự thêm state vào các value cũ không?
3. Tại sao chỉ so số lượng record không chứng minh bảo toàn?
4. Ca readback-fail khác commit-fail ở dữ kiện nào mà giao diện phải giữ lại?
5. Vì sao mở cùng version và chạy lại migration không phải cùng một việc?
6. Fake spy xác nhận 15 assertions có đủ để kết luận cursor/update/rollback native đã chạy đúng không?

<details>
<summary>Mở đáp án Câu 1–6</summary>

1. Fresh kiểm tạo cấu trúc từ chưa có store, còn v1 kiểm giữ dữ liệu cũ và bỏ qua bước tạo store. Hai lỗi có thể độc lập.
2. Không. Index tạo đường tra theo key path; việc chuyển value cần một chính sách dữ liệu riêng. Bài thêm mặc định chỉ khi state vắng.
3. Mapper có thể giữ hai hàng nhưng làm mất hint, đổi khóa hoặc ghi đè done. Cần kiểm field và danh tính theo hợp đồng.
4. Readback-fail đã có commit RAM/version3/writes1 nhưng thiếu ảnh đọc kiểm chứng. Commit-fail còn snapshot trước/writes0. Không được báo hai đường như nhau.
5. Reopen cùng version không có những mốc nâng còn thiếu. Chạy lại mapper tùy ý có thể làm mất dữ liệu và không được chứng minh bởi test mở lại.
6. Không. Spy chỉ kiểm hình dạng lời gọi. Engine, scheduler, request, cursor, giao dịch và I/O thật đều chưa được chạy.

</details>

## Checklist trước khi xuất bản

- [ ] Phân biệt version database, hợp đồng value và version mã ứng dụng.
- [ ] Có bảng mốc nêu cấu trúc thêm, biến đổi dữ liệu và điều cần giữ.
- [ ] Đường fresh đi thẳng lên bản hiện tại có đủ mọi mốc.
- [ ] Có fixture nâng cách phiên bản, không chỉ kiểm liền kề.
- [ ] Mapper giữ khóa và field cần bảo toàn; không ghi đè trạng thái hợp lệ.
- [ ] Field vắng khác field đã có nhưng sai hợp đồng.
- [ ] Request thành công hoặc handler chạy hết không bị gắn nhãn hoàn tất toàn lượt.
- [ ] Lỗi trước chốt giữ snapshot đã chốt, gồm schema lẫn record.
- [ ] Lỗi đọc sau chốt có trạng thái riêng, không bị mô tả như rollback.
- [ ] Reopen không chạy migration và không phát sinh ghi ngoài ý định.
- [ ] Version mới hơn được bảo toàn; không tự reset để che lỗi tương thích.
- [ ] Bằng chứng test ghi rõ RAM/Node/spy/DOM shim và phần native chưa kiểm.

## 8. Tổng kết

Một migration đáng tin là một hợp đồng chuyển trạng thái, không phải một bộ lệnh tạo index. Nó biết những đầu vào cũ nào được hỗ trợ, những thay đổi nào là cần thiết, dữ liệu nào không được mất và ai có quyền nói “đã hoàn tất”.

Trong phòng thí nghiệm này, bạn có thể quan sát bản chuẩn bị riêng, bản đã chốt riêng và readback riêng. Đường nâng lỗi không làm mất bản trước; đường đọc lỗi sau chốt không xóa lịch sử đã xảy ra. Các mốc được kiểm từ fresh, từ bản cũ, từ reopen và từ version mới hơn mà ứng dụng chưa hiểu.

Mang sang sản phẩm thật là mang các bất biến và ma trận kiểm, không phải thay tên Map thành database rồi coi như đã có bằng chứng native. Cần kiểm riêng adapter và vòng đời trình duyệt trước khi đưa migration vào quy trình dữ liệu thực.

## Tài liệu tham khảo

Các nguồn sơ cấp và tài liệu API chính thức được đối chiếu ngày **17-12-2026**. IndexedDB 3.0 đang là bản thảo; trạng thái tài liệu không phải cam kết mọi engine đều hỗ trợ mọi chi tiết. Các fixture, mapper, giới hạn và scheduler trong bài là thiết kế minh họa riêng.

1. [W3C Indexed Database API: upgrade transactions](https://w3c.github.io/IndexedDB/#upgrade-transaction), đối chiếu vai trò giao dịch nâng và thay đổi cấu trúc.
2. [W3C IndexedDB: opening a database connection](https://w3c.github.io/IndexedDB/), đối chiếu thứ tự mở/nâng và kết quả yêu cầu.
3. [W3C IndexedDB: aborting an upgrade transaction](https://w3c.github.io/IndexedDB/#abort-an-upgrade-transaction), đối chiếu phần hoàn tác trong lượt nâng thất bại.
4. [MDN: IDBFactory.open](https://developer.mozilla.org/en-US/docs/Web/API/IDBFactory/open), ngữ nghĩa đối số phiên bản và request mở.
5. [MDN: upgradeneeded event](https://developer.mozilla.org/en-US/docs/Web/API/IDBOpenDBRequest/upgradeneeded_event), oldVersion/newVersion và callback nâng.
6. [MDN: IDBTransaction.abort](https://developer.mozilla.org/en-US/docs/Web/API/IDBTransaction/abort), tác động abort và giới hạn thời điểm gọi.
7. [MDN: IDBTransaction](https://developer.mozilla.org/en-US/docs/Web/API/IDBTransaction), vòng đời request/giao dịch cần kiểm khi viết adapter native.
8. [MDN: IDBVersionChangeEvent](https://developer.mozilla.org/en-US/docs/Web/API/IDBVersionChangeEvent), ý nghĩa oldVersion và newVersion trong sự kiện thay đổi phiên bản.
