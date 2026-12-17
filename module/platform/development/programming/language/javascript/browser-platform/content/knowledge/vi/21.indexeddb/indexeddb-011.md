# Xử lý blocked, versionchange và phối hợp nhiều tab

> **Trọng tâm bài học:** Phối hợp các chủ kết nối khi một nơi cần nâng phiên bản mà không làm giao diện báo thành công sớm hoặc tự mở thêm yêu cầu. **Nguyên tắc cốt lõi:** Ngừng nhận công việc mới trước khi nhường kết nối, phân biệt bỏ chờ với hủy thao tác, và đóng mọi kết nối thành công đến sau khi chủ sở hữu đã rời đi.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Đặt `blocked` ở phía yêu cầu mở và `versionchange` ở phía kết nối đang giữ, không gắn nhầm hai vai trò.
2. Thiết kế trạng thái giao diện phân biệt đang mở, đang chờ nơi khác, đang nâng và đã có kết nối được nhận sở hữu.
3. Nhường kết nối theo quy trình ngừng việc mới → yêu cầu đóng → để công việc đã nhận kết thúc, không chặn vô hạn để hỏi lại người dùng.
4. Giữ một yêu cầu đang chờ thay vì tạo hàng đợi thử lại, đồng thời thu hồi quyền cập nhật UI khi người học bỏ chờ.
5. Giải thích vì sao kết quả mở đến muộn vẫn cần được nhận và đóng, kể cả khi màn hình không còn quan tâm.
6. Kiểm thử các lịch phối hợp nhỏ bằng mô hình RAM, đồng thời nêu rõ điều gì chưa được chứng minh trên IndexedDB và nhiều tab thật.

## 1. Hai trang cùng đúng nhưng tiến trình chung vẫn đứng

Hãy hình dung một ứng dụng học tập có ba màn hình giả định:

- **A** đang xem danh mục bằng schema 1.
- **B** đang có một bản nháp tổng hợp và có thể còn một công việc đã nhận.
- **C** vừa tải mã mới, muốn sử dụng schema 2.

Không màn hình nào nên giành quyền bằng cách xóa database, tự đóng tab của người khác hay ép trang đang nhập liệu tải lại. Bài toán là phối hợp những chủ kết nối độc lập, không phải chứng minh màn hình nào quan trọng hơn.

Kết quả mong muốn của bài là một phòng thí nghiệm chạy trong **một trang HTML**, có A/B/C chỉ là object trong RAM. Người học bấm từng bước để thấy thông báo đến, thấy B ngừng nhận việc mới, thấy C còn chờ dù `close()` đã được yêu cầu, rồi thấy kết nối mới được nhận hoặc bị đóng vì đã quá muộn.

Không có IndexedDB thật, cửa sổ thứ hai, cookie, Web Storage, mạng, thư viện ngoài hoặc dữ liệu cá nhân. Các tên tab không tương ứng với tab đang mở của bạn. Hai hàng danh mục và hai câu bản nháp đều được khai báo cố định trong mã.

### 1.1. Ba câu hỏi phải trả lời riêng

| Câu hỏi | Chủ thể trả lời | Bằng chứng trong lab |
| --- | --- | --- |
| Ai đang giữ kết nối cũ? | A và B | `connections` có `closed: false` |
| Yêu cầu mới đang ở đâu? | C | `requestPhase` và các bước còn trong queue |
| UI hiện còn muốn nhận kết nối mới không? | Chủ lượt của C | `pending`, `abandoned`, `owned` và `state` |

Một cờ `loading` không trả lời đủ. Nếu C đã bỏ chờ nhưng yêu cầu vẫn có thể trả kết nối, việc đặt `loading = false` chỉ thay đổi bề ngoài. Nếu C đã có kết nối nhưng sau đó nhận thông báo cần nhường, việc giữ nút ghi hoạt động sẽ khiến view tiếp tục dựa vào một quyền đã thu hồi.

Trong thiết kế bài này, mỗi câu hỏi có một nguồn trạng thái riêng. Chúng được ghép thành snapshot để quan sát, nhưng không thay thế nhau.

### 1.2. Bản nháp không phải lý do giữ kết nối bằng mọi giá

Bản nháp tổng hợp của B là chuỗi trong RAM, không phải transaction đang chạy. B có thể giữ chuỗi ấy khi ngừng dùng database. Đây là một lựa chọn thiết kế hữu ích: tách nội dung người dùng đang xem hoặc đang sửa khỏi đối tượng đại diện cho quyền truy cập kho.

Lab không tuyên bố đã sao lưu bản nháp, không có bản sao ngoài tiến trình, và không chứng minh dữ liệu còn sau khi đóng trang. Thông báo đúng là “bản nháp vẫn còn trong mô hình hiện tại”, không phải “mọi thay đổi đã được lưu an toàn”.

## 2. Bản đồ API thật trước khi quan sát mô hình

Các điểm dưới đây là nền tảng để đọc tình huống. Mã lab ở phần 4 là thiết kế giảng dạy riêng, không phải thuật toán triển khai hay polyfill IndexedDB.

### 2.1. Hai phía của thông báo

`versionchange` đến kết nối đang mở khi có yêu cầu đổi cấu trúc ở nơi khác. Đó là cơ hội để ứng dụng đang giữ kết nối chuyển sang trạng thái không tiếp tục sử dụng nó. Nó không phải thông báo rằng mã giao diện cũ đã tự nâng cấp. [Tài liệu API về versionchange](https://developer.mozilla.org/en-US/docs/Web/API/IDBDatabase/versionchange_event).

`blocked` đến yêu cầu mở khi các kết nối khác còn ngăn giao dịch nâng phiên bản tiến hành. Đây không phải lỗi kết thúc; sự kiện không có cơ chế `preventDefault()` để buộc tiếp tục. Giao diện có thể giải thích đang chờ, thay vì tạo thêm yêu cầu mở. [Tài liệu API về blocked](https://developer.mozilla.org/en-US/docs/Web/API/IDBOpenDBRequest/blocked_event).

### 2.2. Yêu cầu đóng khác xác nhận đã đóng

`db.close()` trả về ngay, không trả Promise. Nó ngăn tạo transaction mới trên kết nối đó; các transaction đã tạo cần kết thúc trước khi kết nối đóng thực sự. Bởi vậy, gọi `await db.close()` không tạo ra biên nhận “mọi công việc đã xong”. [Tài liệu API về close()](https://developer.mozilla.org/en-US/docs/Web/API/IDBDatabase/close).

Sự kiện `close` biểu thị đóng bất thường, không phải callback cho mỗi lần gọi `close()` chủ động. Không thiết kế một Promise chờ sự kiện này để xác nhận việc đóng bình thường. [Tài liệu API về close event](https://developer.mozilla.org/en-US/docs/Web/API/IDBDatabase/close_event).

### 2.3. Trình tự chuẩn và chính sách của ứng dụng

Đặc tả mô tả hàng đợi kết nối theo database và storage key. Với yêu cầu nâng phiên bản, các kết nối cũ được thông báo; nếu vẫn chưa đóng thì yêu cầu mới nhận `blocked`, và việc nâng cần chờ các kết nối đó đóng. [W3C IndexedDB: opening a database connection](https://w3c.github.io/IndexedDB/#opening).

Trong lab, thứ tự được đưa thành các job có tên để bạn điều khiển. Không suy từ số lần bấm ra số task, thời gian hoặc thứ tự giữa tab trong một engine thật. Hàng đợi trong lab chỉ chứa tối đa một yêu cầu do C tạo và một số job hữu hạn của yêu cầu đó.

Một yêu cầu mở IndexedDB không có phương thức `cancel()` chung. Khi UI bỏ chờ, ứng dụng vẫn cần quản lý kết quả về sau; nếu kết nối được trả mà không còn người dùng nó, hãy đóng nó. Đây là hệ quả quản lý tài nguyên từ hợp đồng yêu cầu và kết nối, không phải tuyên bố “bỏ chờ sẽ ngăn schema thay đổi”. [W3C: open requests](https://w3c.github.io/IndexedDB/#open-requests).

### 2.4. Không suy diễn danh tính từ một cảnh báo

Thông báo blocked không cung cấp danh sách tab hay quyền thao tác lên trang khác. Danh sách A/B trong lab có được vì chính lab tạo chúng. Giao diện sản phẩm không nên viết “tab B đang giữ khóa” chỉ vì nhận một sự kiện chung.

Một thông điệp phù hợp hơn là: “Ứng dụng đang chờ một kết nối cũ nhường chỗ. Hãy hoàn tất công việc ở các cửa sổ liên quan rồi quay lại.” Đừng gọi đây là lỗi mạng hoặc mặc định quy trách nhiệm cho người dùng.

## 3. Hợp đồng phối hợp của phòng thí nghiệm

### 3.1. Các vai trò

**World** giữ version, hai hàng tổng hợp, danh sách connection, queue và bộ đếm bước. Nó không biết DOM, không đọc đồng hồ và không có đường gọi native storage.

**Peer A/B** giữ bản nháp trong RAM và quyền nhận thêm công việc. Khi nhận thông báo thay đổi phiên bản, quyền này bị thu hồi ngay. Peer có thể tự gọi đóng hoặc chờ người học bấm nút đóng B để quan sát tình huống còn giữ kết nối.

**Owner C** giữ yêu cầu đang chờ và một kết nối đã nhận nếu có. C phân biệt bỏ ý định nhận kết quả với việc yêu cầu đã thực sự kết thúc. C không được tạo thêm lần mở khi lần cũ còn pending.

**View** chỉ hiển thị snapshot, gửi các lệnh nhỏ và không thay đổi field nội bộ. Một lỗi của observer hiển thị trong lab bị ghi nhận, không được dùng để giả vờ rollback schema đã chốt.

### 3.2. Các trạng thái C

| Trạng thái | Ý nghĩa trong mô hình | Có kết nối được phép dùng? |
| --- | --- | --- |
| `idle` | Chưa tạo yêu cầu | Không |
| `opening` | Đã nhận một lần mở | Không |
| `blocked` | Đang chờ peer cũ đóng | Không |
| `upgrading` | Đang chuẩn bị bản schema ứng viên | Không |
| `ready` | Success được chủ hiện tại nhận | Có |
| `abandoned` | Chủ bỏ chờ nhưng yêu cầu chưa xong | Không |
| `discarded` | Success đến muộn đã được đóng | Không |
| `error` | Yêu cầu kết thúc lỗi | Không |
| `obsolete` | Kết nối đã nhận nay phải nhường | Không |
| `lost` | Lab phát tín hiệu mất kết nối bất thường | Không |
| `disposed` | Cả fixture RAM đã bị bỏ | Không |

`ready` không đồng nghĩa dữ liệu đã được sao lưu. `discarded` không đồng nghĩa migration chưa từng chạy. `obsolete` không nói database biến mất. Những nhãn riêng giúp view tránh hứa quá điều nó quan sát.

### 3.3. Các bất biến cần bảo vệ

1. Chỉ một yêu cầu C pending tại một thời điểm.
2. Số lần tạo yêu cầu trong một fixture không vượt quá hai.
3. Peer đã nhận thông báo không được bắt đầu công việc mới.
4. `closing` với một việc còn dở vẫn khác `closed`.
5. Chưa có success được nhận thì C không có quyền dùng kết nối.
6. Abandon không đưa C trở lại ready khi success đến muộn.
7. Migration lỗi không thay version hoặc hàng đã chốt.
8. Một kết nối bị chủ từ chối phải được đóng, không bị bỏ rơi.
9. C nhận thông báo mới phải ngừng dùng kết nối trước khi gọi đóng.
10. Reset lab chỉ bỏ các object RAM của lab, không dọn dữ liệu bên ngoài.

```mermaid
flowchart TD
  A["C tạo một yêu cầu"] --> B{"Cần phiên bản cao hơn?"}
  B -->|Không| C{"Cùng phiên bản?"}
  C -->|Không| P["Lỗi phiên bản, kết thúc yêu cầu"]
  B -->|Có| D["Thông báo các peer đang giữ kết nối"]
  D --> E["Peer ngừng nhận việc mới"]
  E --> F["Peer yêu cầu đóng"]
  F --> G{"Còn việc đã nhận?"}
  G -->|Có| H["Đóng đang chờ, C có thể blocked"]
  H --> I["Hoàn tất việc cũ"]
  I --> J["Tất cả peer đã đóng"]
  G -->|Không| J
  J --> K["Chuẩn bị và chốt migration mô phỏng"]
  K --> L["Success đến owner C"]
  C -->|Có| L
  L --> M{"Owner còn muốn nhận?"}
  M -->|Có| N["Nhận quyền và hiển thị ready"]
  M -->|Không| O["Đóng kết nối muộn, không phục hồi UI"]
```

Sơ đồ chỉ mô tả các quyết định của lab. Nhánh phiên bản thấp kết thúc lỗi; nhánh cùng phiên bản đi thẳng tới giao success mà không cần nhường peer hay chạy migration.

## 4. Ví dụ hoàn chỉnh: ba tab giả trong một trang

### 4.1. Cách chạy và đầu ra dự kiến

Lưu toàn bộ HTML dưới đây thành một trang thử riêng. Không dán vào console của một website chứa dữ liệu thật. Trang không yêu cầu máy chủ và không có tài nguyên bên ngoài.

Bắt đầu với ca **B có một việc đang dở**:

1. Bấm **Mở / thử lại C**.
2. Bấm **Chạy các job hiện có**. C đến `blocked`; B là `draining`, `closing: true`, `closed: false`.
3. Bấm **Thử nhận việc mới ở B**. Kết quả phải là từ chối.
4. Bấm **Hoàn tất việc cũ ở B**, rồi chạy các job còn lại.
5. Version thành 2, C `ready`, cả hai hàng còn và có field `reviewed`.
6. Bấm **Thông báo phiên bản kế tiếp cho C** rồi chạy job. C thành `obsolete`, không còn `owned`.

Với ca **B chờ quyết định đóng**, chạy tới blocked rồi bấm **Bỏ chờ C**. C chuyển sang `abandoned`; đừng tạo thêm yêu cầu. Sau khi bấm **Đóng B** và chạy tiếp, schema có thể lên 2 nhưng C phải là `discarded`. Đây là kết quả chủ đích của ca kiểm quyền sở hữu, không phải lỗi hiển thị.

### 4.2. Toàn bộ trang HTML

```html
<!doctype html>
<html lang="vi">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Phối hợp kết nối: mô hình RAM</title>
<style>
  body { font: 16px/1.55 system-ui, sans-serif; max-width: 74rem; margin: 2rem auto; padding: 0 1rem; }
  button, select { font: inherit; margin: .2rem; padding: .45rem; }
  pre { white-space: pre-wrap; overflow-wrap: anywhere; background: #f1f3f6; padding: 1rem; }
  .notice { border-left: .3rem solid #275dab; padding: .8rem; background: #eef5ff; }
  :focus-visible { outline: .2rem solid #8b3db5; outline-offset: .2rem; }
  fieldset { margin-block: 1rem; }
</style>
</head>
<body>
<h1>Ba tab giả, không có IndexedDB thật</h1>
<p class="notice">Mọi kết nối, việc đang dở và bản nháp dưới đây chỉ là object RAM.
Không có tab mới, storage, cookie, mạng hoặc dữ liệu người dùng.</p>
<label for="case">Ca thử</label>
<select id="case">
  <option value="busy">B có một việc đang dở</option>
  <option value="auto">A và B cùng nhường ngay</option>
  <option value="manual">B chờ quyết định đóng</option>
  <option value="rollback">Migration lỗi lần đầu</option>
  <option value="same">Mở cùng phiên bản</option>
  <option value="lower">Yêu cầu phiên bản thấp hơn</option>
</select>
<button id="reset" type="button">Tạo lại fixture RAM</button>
<fieldset>
<legend>Phía yêu cầu C</legend>
<button id="open" type="button">Mở / thử lại C</button>
<button id="abandon" type="button">Bỏ chờ C</button>
<button id="future" type="button">Thông báo phiên bản kế tiếp cho C</button>
<button id="lose" type="button">Mô phỏng C mất kết nối</button>
</fieldset>
<fieldset>
<legend>Peer B và lịch giao job</legend>
<button id="new-work" type="button">Thử nhận việc mới ở B</button>
<button id="finish" type="button">Hoàn tất việc cũ ở B</button>
<button id="close-b" type="button">Đóng B</button>
<button id="step" type="button">Một job</button>
<button id="drain" type="button">Chạy các job hiện có</button>
<button id="tests" type="button">Chạy kiểm tra RAM</button>
</fieldset>
<p id="status" role="status" aria-live="polite"></p>
<pre id="snapshot" aria-label="Snapshot của mô hình"></pre>
<pre id="checks" aria-label="Kết quả kiểm tra"></pre>
<script>
"use strict";
// CORE_BEGIN
const coordLab = (() => {
  const presets = Object.freeze({
    auto: { initial: 1, target: 2, bAuto: true, bWork: 0, failFirst: false },
    busy: { initial: 1, target: 2, bAuto: true, bWork: 1, failFirst: false },
    manual: { initial: 1, target: 2, bAuto: false, bWork: 0, failFirst: false },
    rollback: { initial: 1, target: 2, bAuto: true, bWork: 0, failFirst: true },
    same: { initial: 1, target: 1, bAuto: true, bWork: 0, failFirst: false },
    lower: { initial: 2, target: 1, bAuto: true, bWork: 0, failFirst: false }
  });
  const copy = value => JSON.parse(JSON.stringify(value));
  function create(name, observer = () => {}) {
    if (!Object.hasOwn(presets, name)) throw new TypeError("UNKNOWN_CASE");
    if (typeof observer !== "function") throw new TypeError("OBSERVER_REQUIRED");
    const plan = presets[name];
    let version = plan.initial;
    let rows = [{ id: "r1", title: "DOM" }, { id: "r2", title: "Sự kiện" }];
    if (version === 2) rows = rows.map(row => ({ ...row, reviewed: false }));
    const queue = [];
    const connections = new Map();
    const log = [];
    let disposed = false;
    let stepping = false;
    let processed = 0;
    let sequence = 0;
    let observerErrors = 0;
    let protocol = null;
    let owned = null;
    const owner = {
      state: "idle", pending: false, abandoned: false, attempts: 0,
      blockedEvents: 0, upgradeEvents: 0, lateClosed: 0, error: null
    };
    function record(message) {
      log.push(message);
      if (log.length > 40) log.shift();
    }
    function snapshot() {
      return copy({
        case: name, version, rows, disposed, processed, observerErrors,
        owner: { ...owner, owned: owned ? owned.id : null },
        requestPhase: protocol ? protocol.phase : "none",
        queue: queue.map(job => job.label),
        connections: [...connections.values()].map(c => ({
          id: c.id, version: c.version, work: c.work, allowed: c.allowed,
          closing: c.closing, closed: c.closed, notice: c.notice,
          normalCloseEvents: c.normalCloseEvents, abnormalEvents: c.abnormalEvents,
          draft: c.draft
        })),
        log
      });
    }
    function publish() {
      if (disposed) return;
      try { observer(snapshot()); }
      catch { observerErrors += 1; }
    }
    function addJob(label, run) {
      if (disposed) return false;
      if (queue.length >= 24) throw new Error("QUEUE_BOUND");
      queue.push({ label, run });
      return true;
    }
    function peersClosed(request) {
      return request.peers.every(peer => peer.closed);
    }
    function poke() {
      const request = protocol;
      if (!disposed && request && request.phase === "waiting" && peersClosed(request)) {
        scheduleUpgrade(request);
      }
    }
    function makeConnection(id, currentVersion, work, auto, draft) {
      const c = {
        id, version: currentVersion, work, auto, draft,
        allowed: true, closing: false, closed: false, notice: "ready",
        normalCloseEvents: 0, abnormalEvents: 0, onNotice: null, onLoss: null
      };
      function finishClose() {
        if (c.closing && c.work === 0 && !c.closed) {
          c.closed = true;
          c.notice = "closed";
          record(id + ":closed");
          // Không phát close event cho đường đóng chủ động.
          poke();
        }
      }
      c.close = () => {
        if (c.closed) return false;
        c.allowed = false;
        c.closing = true;
        c.notice = c.work ? "draining" : "closing";
        finishClose();
        return true;
      };
      c.begin = () => {
        if (c.closed || c.closing || !c.allowed || c.work >= 2) return false;
        c.work += 1;
        return true;
      };
      c.finish = () => {
        if (c.closed || c.work === 0) return false;
        c.work -= 1;
        finishClose();
        return true;
      };
      c.change = detail => {
        if (c.closed || c.closing) return false;
        c.allowed = false;
        c.notice = "needs-new-code";
        record(id + ":versionchange:" + detail.oldVersion + ":" + detail.newVersion);
        if (c.onNotice) c.onNotice(detail);
        if (c.auto) c.close();
        return true;
      };
      c.lose = () => {
        if (c.closed) return false;
        c.allowed = false;
        c.closing = true;
        c.closed = true;
        c.work = 0;
        c.notice = "lost";
        c.abnormalEvents += 1;
        record(id + ":abnormal-close");
        if (c.onLoss) c.onLoss();
        poke();
        return true;
      };
      connections.set(id, c);
      return c;
    }
    makeConnection("A", version, 0, true, "Bản nháp tổng hợp A");
    makeConnection("B", version, plan.bWork, plan.bAuto, "Bản nháp tổng hợp B");
    function fail(request, code) {
      request.phase = "error";
      owner.pending = false;
      owner.error = code;
      owner.state = owner.abandoned ? "discarded" : "error";
      record("C:error:" + code);
    }
    function deliverSuccess(request) {
      if (disposed || request !== protocol) return;
      request.phase = "success";
      owner.pending = false;
      const c = makeConnection("C" + request.id, version, 0, true, "");
      if (owner.abandoned) {
        c.close();
        owner.lateClosed += 1;
        owner.state = "discarded";
        record("C:late-success-closed");
        return;
      }
      // Đặt chính sách nhường/mất kết nối trước khi công bố ready.
      c.onNotice = () => {
        if (owned !== c) return;
        owned = null;
        owner.state = "obsolete";
        record("C:ownership-revoked");
      };
      c.onLoss = () => {
        if (owned !== c) return;
        owned = null;
        owner.state = "lost";
      };
      owned = c;
      owner.state = "ready";
      owner.error = null;
      record("C:accepted:" + c.id);
    }
    function scheduleUpgrade(request) {
      if (disposed || request !== protocol || request.phase === "upgrade-queued") return;
      request.phase = "upgrade-queued";
      addJob("upgrade:prepare", () => {
        request.phase = "upgrading";
        owner.upgradeEvents += 1;
        if (!owner.abandoned) owner.state = "upgrading";
        // Schema minh họa chỉ thêm field vào đúng hai record tổng hợp.
        const staged = rows.map(row => ({ ...row, reviewed: false }));
        record("C:upgrade-prepare");
        addJob("upgrade:finish", () => {
          if (plan.failFirst && request.id === 1) {
            fail(request, "UpgradeFixtureError");
            return;
          }
          rows = staged;
          version = request.target;
          request.phase = "committed";
          record("C:upgrade-committed");
          addJob("open:success", () => deliverSuccess(request));
        });
      });
    }
    function beginOpen(request) {
      if (request.target < version) { fail(request, "VersionError"); return; }
      if (request.target === version) {
        request.phase = "same-version";
        addJob("open:success", () => deliverSuccess(request));
        return;
      }
      request.phase = "notifying";
      request.peers = [...connections.values()].filter(c => !c.closed);
      for (const c of request.peers) {
        if (!c.closing) {
          addJob(c.id + ":versionchange", () => c.change({
            oldVersion: request.oldVersion, newVersion: request.target
          }));
        }
      }
      addJob("open:check-peers", () => {
        if (peersClosed(request)) { scheduleUpgrade(request); return; }
        request.phase = "waiting";
        owner.blockedEvents += 1;
        if (!owner.abandoned) owner.state = "blocked";
        record("C:blocked");
      });
    }
    function start() {
      if (disposed || owner.pending || owned || owner.attempts >= 2) return false;
      owner.attempts += 1;
      owner.pending = true;
      owner.abandoned = false;
      owner.state = "opening";
      owner.error = null;
      protocol = {
        id: ++sequence, target: plan.target, oldVersion: version,
        phase: "queued", peers: []
      };
      const request = protocol;
      record("C:open:" + request.id);
      addJob("open:begin", () => beginOpen(request));
      publish();
      return true;
    }
    function abandon() {
      if (disposed || !owner.pending || owner.abandoned) return false;
      owner.abandoned = true;
      owner.state = "abandoned";
      record("C:abandon-intent");
      publish();
      return true;
    }
    function peerAction(id, action) {
      if (disposed || (id !== "A" && id !== "B")) return false;
      const result = connections.get(id)[action]();
      record(id + ":" + action + ":" + result);
      publish();
      return result;
    }
    function step() {
      if (disposed || stepping || queue.length === 0) return false;
      if (processed >= 48) throw new Error("STEP_BOUND");
      stepping = true;
      const job = queue.shift();
      try {
        processed += 1;
        record("step:" + job.label);
        job.run();
        publish();
        return true;
      } finally { stepping = false; }
    }
    function drain() {
      let count = 0;
      while (queue.length && count < 24 && step()) count += 1;
      if (queue.length && count === 24) throw new Error("DRAIN_BOUND");
      return count;
    }
    function future() {
      if (disposed || !owned || queue.some(job => job.label === "C:future-notice")) return false;
      const captured = owned;
      addJob("C:future-notice", () => {
        captured.change({ oldVersion: captured.version, newVersion: captured.version + 1 });
      });
      publish();
      return true;
    }
    function lose() {
      if (disposed || !owned) return false;
      const result = owned.lose();
      publish();
      return result;
    }
    function dispose() {
      if (disposed) return false;
      // Reset chỉ hủy thế giới RAM, không là thuật toán đóng tab/database thật.
      disposed = true;
      queue.length = 0;
      for (const c of connections.values()) {
        c.allowed = false; c.closing = true; c.closed = true; c.work = 0;
        c.onNotice = null; c.onLoss = null;
      }
      owned = null;
      owner.pending = false;
      owner.state = "disposed";
      return true;
    }
    const api = Object.freeze({
      start, abandon, step, drain, future, lose, dispose, snapshot,
      closePeer: id => peerAction(id, "close"),
      finishPeer: id => peerAction(id, "finish"),
      beginPeer: id => peerAction(id, "begin")
    });
    publish();
    return api;
  }
  function runChecks() {
    let count = 0;
    function ok(value, label) {
      count += 1;
      if (!value) throw new Error("CHECK " + count + ": " + label);
    }
    const peer = (w, id) => w.snapshot().connections.find(c => c.id === id);
    const auto = create("auto");
    ok(auto.start(), "first start");
    ok(!auto.start(), "single flight before first job");
    auto.drain();
    ok(auto.snapshot().version === 2, "version committed");
    ok(auto.snapshot().owner.state === "ready", "success accepted");
    ok(auto.snapshot().owner.blockedEvents === 0, "cooperative peers avoid blocked");
    ok(peer(auto, "A").closed && peer(auto, "B").closed, "both old peers closed");
    ok(auto.snapshot().rows.every(r => r.reviewed === false), "additive field");
    ok(auto.snapshot().rows.map(r => r.id).join() === "r1,r2", "ids retained");
    ok(!auto.start(), "no extra open while owning");
    ok(peer(auto, "A").normalCloseEvents === 0, "no normal close event");
    const busy = create("busy");
    busy.start(); busy.drain();
    ok(busy.snapshot().owner.state === "blocked", "busy blocks");
    ok(peer(busy, "B").closing && !peer(busy, "B").closed, "closing is not closed");
    ok(peer(busy, "B").work === 1, "old work retained");
    ok(!busy.beginPeer("B"), "new work denied");
    ok(!busy.start(), "retry denied while blocked");
    ok(busy.snapshot().queue.length === 0, "waiting is not a polling loop");
    ok(busy.finishPeer("B"), "finish already accepted work");
    ok(peer(busy, "B").closed, "peer finally closed");
    busy.drain();
    ok(busy.snapshot().owner.state === "ready", "unblocked request resumes");
    ok(busy.snapshot().owner.attempts === 1, "same request resumed");
    const manual = create("manual");
    manual.start(); manual.drain();
    ok(!peer(manual, "B").allowed && !peer(manual, "B").closing, "manual peer stops new work");
    ok(manual.abandon(), "owner abandons");
    ok(!manual.start(), "abandon not terminal");
    ok(manual.snapshot().owner.pending, "request still pending");
    ok(manual.closePeer("B"), "user closes synthetic peer");
    manual.drain();
    ok(manual.snapshot().version === 2, "abandon does not imply rollback");
    ok(manual.snapshot().owner.state === "discarded", "late result not accepted");
    ok(manual.snapshot().owner.owned === null, "late result not owned");
    ok(manual.snapshot().owner.lateClosed === 1, "late handle closed");
    ok(peer(manual, "C1").closed, "late connection actually closed in model");
    ok(manual.start(), "retry only after terminal");
    manual.drain();
    ok(manual.snapshot().owner.state === "ready", "second open accepted");
    ok(manual.snapshot().owner.upgradeEvents === 1, "same-version retry no repeat migration");
    const rollback = create("rollback");
    rollback.start(); rollback.drain();
    ok(rollback.snapshot().owner.state === "error", "fixture failure terminal");
    ok(rollback.snapshot().version === 1, "failed upgrade retains version");
    ok(!Object.hasOwn(rollback.snapshot().rows[0], "reviewed"), "failed upgrade retains rows");
    ok(rollback.snapshot().owner.owned === null, "failure does not own");
    ok(rollback.start(), "manual retry accepted");
    rollback.drain();
    ok(rollback.snapshot().version === 2, "second attempt succeeds");
    const same = create("same");
    same.start(); same.drain();
    ok(same.snapshot().owner.state === "ready", "same version ready");
    ok(!peer(same, "A").closed && peer(same, "A").allowed, "same version leaves old peer");
    ok(same.snapshot().owner.upgradeEvents === 0, "no migration for same version");
    const lower = create("lower");
    lower.start(); lower.drain();
    ok(lower.snapshot().owner.error === "VersionError", "lower version fails");
    ok(peer(lower, "A").allowed, "lower failure does not revoke peers");
    ok(lower.snapshot().version === 2, "lower failure retains version");
    ok(auto.future(), "schedule notice for owned connection");
    auto.drain();
    ok(auto.snapshot().owner.state === "obsolete", "future notice revokes owner");
    ok(auto.snapshot().owner.owned === null && peer(auto, "C1").closed, "obsolete handle closed");
    ok(auto.snapshot().version === 2, "notice alone not a migration");
    ok(same.lose(), "simulate abnormal loss");
    ok(same.snapshot().owner.state === "lost", "abnormal loss reflected");
    ok(peer(same, "C1").abnormalEvents === 1, "abnormal event counted");
    ok(peer(busy, "B").draft === "Bản nháp tổng hợp B", "draft kept in RAM");
    const early = create("auto");
    early.start(); early.abandon(); early.drain();
    ok(early.snapshot().owner.state === "discarded", "abandon before first job");
    ok(early.snapshot().owner.lateClosed === 1, "early abandon cleans success");
    const snap = busy.snapshot();
    snap.rows[0].title = "changed";
    ok(busy.snapshot().rows[0].title === "DOM", "snapshot isolated");
    const brokenView = create("auto", () => { throw new Error("VIEW_FIXTURE"); });
    brokenView.start(); brokenView.drain();
    ok(brokenView.snapshot().owner.state === "ready", "view error not fake rollback");
    ok(brokenView.snapshot().observerErrors > 0, "observer failure recorded");
    ok(busy.dispose(), "dispose once");
    ok(!busy.dispose() && !busy.start() && !busy.step(), "disposed cannot resume");
    ok(busy.snapshot().connections.every(c => c.closed), "dispose releases RAM handles");
    return { assertions: count, result: "PASS", scope: "RAM model only" };
  }
  return Object.freeze({ create, runChecks, cases: Object.keys(presets) });
})();
globalThis.coordLab = coordLab;
// CORE_END
</script>
<script>
"use strict";
(() => {
  const get = id => document.getElementById(id);
  const choose = get("case");
  const status = get("status");
  const snapshot = get("snapshot");
  const checks = get("checks");
  let world;
  function render(s) {
    status.textContent = "C: " + s.owner.state + "; version mô phỏng: " + s.version;
    snapshot.textContent = JSON.stringify(s, null, 2);
    get("open").disabled = s.disposed || s.owner.pending ||
      s.owner.owned !== null || s.owner.attempts >= 2;
    get("abandon").disabled = !s.owner.pending || s.owner.abandoned;
    get("future").disabled = s.owner.owned === null;
    get("lose").disabled = s.owner.owned === null;
    get("step").disabled = s.queue.length === 0;
    get("drain").disabled = s.queue.length === 0;
  }
  function invoke(action) {
    try {
      const result = action();
      render(world.snapshot());
      checks.textContent = "Kết quả lệnh trong RAM: " + String(result);
    } catch (error) {
      checks.textContent = "Lab dừng lệnh: " + error.message;
      render(world.snapshot());
    }
  }
  function reset() {
    if (world) world.dispose();
    world = coordLab.create(choose.value, render);
    checks.textContent = "Fixture mới. Không có dữ liệu ngoài RAM bị thay đổi.";
  }
  get("reset").addEventListener("click", reset);
  get("open").addEventListener("click", () => invoke(() => world.start()));
  get("abandon").addEventListener("click", () => invoke(() => world.abandon()));
  get("future").addEventListener("click", () => invoke(() => world.future()));
  get("lose").addEventListener("click", () => invoke(() => world.lose()));
  get("new-work").addEventListener("click", () => invoke(() => world.beginPeer("B")));
  get("finish").addEventListener("click", () => invoke(() => world.finishPeer("B")));
  get("close-b").addEventListener("click", () => invoke(() => world.closePeer("B")));
  get("step").addEventListener("click", () => invoke(() => world.step()));
  get("drain").addEventListener("click", () => invoke(() => world.drain()));
  get("tests").addEventListener("click", () => {
    try { checks.textContent = JSON.stringify(coordLab.runChecks()); }
    catch (error) { checks.textContent = error.message; }
  });
  reset();
})();
</script>
</body>
</html>
```

### 4.3. Ba quyết định thiết kế đáng giữ

**Thứ nhất, quyền nhận việc mới bị thu hồi ở thông báo, không đợi closed.** Trong ca manual, B vẫn giữ kết nối nhưng `allowed` đã false. Điều này tạo cơ hội thoát khỏi trạng thái chờ: không có luồng thao tác mới liên tục kéo dài số việc đang dở. Bản nháp không bị xóa để đạt điều ấy.

**Thứ hai, yêu cầu và mong muốn của owner có vòng đời khác nhau.** `owner.pending` bám việc yêu cầu chưa terminal; `owner.abandoned` bám quyết định không nhận kết quả. Guard của `start()` dùng cả quyền sở hữu lẫn pending, nên một nút bấm lặp không biến thành hàng đợi yêu cầu mới.

**Thứ ba, success luôn đi qua một cửa nhận tài nguyên.** `deliverSuccess()` hoặc giao kết nối cho `owned`, hoặc đóng ngay và tăng `lateClosed`. Không có nhánh chỉ return vì view đã bỏ đi mà quên đóng. Các handler nhường và mất kết nối được đặt trước khi trạng thái ready được công bố.

Đây là các lựa chọn của lab, không phải yêu cầu mọi ứng dụng dùng cùng tên biến. Bạn có thể thay kiến trúc nhưng vẫn cần chỉ ra ai chịu trách nhiệm ở mỗi ranh giới tương đương.

### 4.4. Những gì lab cố tình không mô phỏng

- Không có storage key, origin hay partition native; A/B/C luôn cùng một world do lab tạo.
- Không có transaction API, lock engine hay event propagation thật; `work` chỉ là bộ đếm tối đa hai việc.
- Không có callback native `upgradeneeded`. Job chuẩn bị chỉ tạo mảng ứng viên; job finish chốt hoặc bỏ mảng ấy theo fixture.
- Không phát danh tính peer cho API thật. Snapshot biết peer vì nó là bộ quan sát nội bộ của bài.
- Không có cơ chế tìm tab, gửi yêu cầu đóng cửa sổ, reload, polling hoặc timer.
- Không thực hiện delete database hay migration phá schema.
- `dispose()` là xóa thế giới thử trong RAM, không phải thủ tục đóng cơ sở dữ liệu đang dùng ngoài trang.

Sự đơn giản có ích khi nó giúp nhìn rõ bất biến. Nó trở thành sai lầm khi số bước hay field của mô hình bị diễn giải thành bảo đảm của nền tảng.

## 5. Đọc sâu các ranh giới quyền sở hữu

### 5.1. Start không phải thao tác vô điều kiện

Guard đầu `start()` chặn bốn trường hợp khác nhau:

- world đã dispose;
- còn một yêu cầu pending;
- đang sở hữu kết nối;
- đã hết ngân sách hai lần mở của fixture.

Hai trường hợp giữa thường bị lẫn. Có thể không sở hữu kết nối nhưng vẫn đang đợi một yêu cầu. Cũng có thể yêu cầu đã xong nhưng kết nối vẫn đang phục vụ view. Một nút thử lại không nên chỉ kiểm `owned === null`.

Mức hai lần là giới hạn giảng dạy để số lượt yêu cầu cần kiểm luôn nhỏ. Nó không phải quota IndexedDB hay đề xuất cấu hình sản phẩm. Sản phẩm cần chính sách thử lại theo ý định người dùng và lỗi có thể phục hồi, không sao chép con số này làm hằng số toàn cục.

### 5.2. Vì sao không lặp mở trong blocked?

Chạy ca manual tới blocked. Queue trống nhưng `pending` vẫn true. Không có công việc tiến hành thêm vì điều kiện bên ngoài chưa thay đổi, chứ không phải vì mất timer.

Nếu `start()` tiếp tục trả true ở đây, bạn có thể tạo một nhóm yêu cầu cùng cần chờ một peer. Khi peer nhường, các yêu cầu cũ vẫn có thể trả kết quả. View mới chỉ quan tâm lần gần nhất nhưng việc dọn tài nguyên lại phải xử lý tất cả. Cách đơn giản hơn là giữ yêu cầu hiện tại và cập nhật trạng thái của nó.

`poke()` trong lab không dò liên tục. Nó được gọi khi trạng thái đóng có thay đổi. Chỉ khi phase là waiting và mọi peer đã closed, nó xếp một upgrade. Phase đổi ngay thành `upgrade-queued` trước khi job chạy nên hai lần gọi close liên tiếp không xếp hai upgrade.

### 5.3. Graceful close không có nghĩa tiếp tục nhận việc

Trong ca busy:

1. B nhận `versionchange`.
2. `allowed` thành false.
3. B tự gọi close, tạo `closing: true`.
4. `work` vẫn bằng 1 nên `closed` chưa true.
5. C đến blocked.
6. Người học cho việc đã nhận kết thúc.
7. `finishClose()` chốt closed và đánh thức điều kiện chờ.

Đầu ra quan trọng không chỉ là C cuối cùng ready. Bạn cần quan sát bước 4: cờ closing đã true nhưng C chưa đủ điều kiện đi tiếp. Nếu chỉ test kết quả cuối, một triển khai sai đóng ngay và đánh rơi công việc có thể vẫn trông giống thành công.

Lab không lưu kết quả của `work`; nó chỉ cho thấy có công việc đã nhận. Vì vậy đừng suy từ việc `finishPeer()` trả true rằng một thao tác ghi ngoài đời đã bền vững. Điểm ấy cần kết quả transaction và hợp đồng dữ liệu riêng.

### 5.4. Bỏ chờ: một điều đã thay đổi, một điều chưa thay đổi

`abandon()` thay `abandoned` và nhãn UI, không lấy job ra khỏi queue, không khôi phục schema và không trả peer về trạng thái được nhận việc mới.

Trong ca manual bỏ chờ tại blocked, C không còn mong nhận kết nối nhưng A/B vẫn đang thực hiện quy trình nhường mà yêu cầu đã khởi tạo. Khi B đóng, migration mô phỏng vẫn diễn ra. Kết nối trả về được đóng trước khi view có thể coi nó ready.

Đây là một mẫu thiết kế cần đặt tên rõ: **bỏ ý định nhận kết quả**. Nếu UI viết “đã hủy nâng cấp” trong tình huống này, thông điệp ấy mạnh hơn hành động thực tế. Nút lab dùng nhãn **Bỏ chờ C** để giữ ranh giới trung thực.

### 5.5. Success đến muộn không phải thông báo có thể bỏ qua

Một callback chứa tài nguyên không giống callback chứa một con số. Với con số, có thể bỏ qua kết quả cũ. Với connection, hành động bỏ qua cần gồm việc giải phóng connection.

`deliverSuccess()` không kiểm `owner.abandoned` rồi return trước khi tạo cổng đóng. Nó luôn có object `c`, sau đó hoặc giao cho owner, hoặc gọi `c.close()`.

Nếu bạn tách observer và resource handler trong kiến trúc khác, hãy đảm bảo handler tài nguyên vẫn sống đủ lâu để xử lý success muộn. Tháo mọi listener ngay khi view bỏ chờ có thể làm màn hình yên lặng nhưng để lại kết nối không ai quản lý.

### 5.6. Nhận phiên bản mới tiếp theo khi đã ready

Nút future chỉ xếp một thông báo cho C đang sở hữu connection. Nó không chạy một yêu cầu nâng khác và không tăng version world. Điều cần kiểm tra là phản ứng phía owner cũ:

- đặt `owned = null`;
- đổi state sang obsolete;
- connection không nhận thêm công việc;
- connection được đóng theo chính sách auto của nó.

Sau đó view không được tiếp tục dùng một biến đã capture connection cũ. Lab không đưa connection ra ngoài API public, nên người gọi chỉ thấy snapshot thay vì giữ trực tiếp handle. Đây là một lựa chọn giúp thu hẹp vùng lỗi, nhưng không thay thế việc bảo vệ tầng thao tác dữ liệu trong ứng dụng thật.

### 5.7. Lỗi observer không phải rollback

Lab bắt lỗi của hàm `observer` để kiểm rằng một lỗi render không làm protocol mất phần cleanup. Đây là chính sách của hàm publish trong bài, không phải mô phỏng quy tắc ngoại lệ của mọi event handler IndexedDB.

Migration lỗi được biểu diễn riêng bằng fixture rollback. Không ném trong observer để giả lập một upgrade transaction abort. Hai lỗi có cấp trách nhiệm khác nhau:

| Lỗi | Điều bị ảnh hưởng trong lab | Có đổi version đã chốt không? |
| --- | --- | --- |
| Observer ném | Một lần hiển thị thất bại, bộ đếm tăng | Không |
| Fixture migration thất bại | Yêu cầu kết thúc error | Không chốt version ứng viên |
| C mất kết nối giả định | Quyền owner bị thu hồi | Không suy ra version bị lùi |
| Lệnh không hợp trạng thái | Trả false | Không thay protocol |

## 6. Ma trận chạy tay và tiêu chí nghiệm thu

Mỗi ca độc lập bắt đầu bằng fixture mới. Chỉ các hàng ghi rõ “sau hàng trên”, “từ hàng trên” hoặc hành động tiếp diễn mới dùng lại cùng world; không mang state sang một preset khác.

| Ca | Trình tự ngắn | Điều bắt buộc quan sát |
| --- | --- | --- |
| Nhường ngay | auto → mở → drain | Ready ở version 2, blocked count 0 |
| Đóng còn chờ | busy → mở → drain | B closing nhưng chưa closed, C blocked |
| Chặn việc mới | Sau hàng trên → begin B | False, work không tăng |
| Giải tỏa | finish B → drain | C ready bằng chính attempt 1 |
| Nhường thủ công | manual → mở → drain → đóng B → drain | Bản nháp B vẫn còn trong RAM |
| Bỏ chờ sớm | auto → mở → abandon → drain | Discarded, C1 closed |
| Bỏ chờ tại blocked | manual → mở → drain → abandon → đóng B → drain | Version có thể lên 2, owned null |
| Migration lỗi | rollback → mở → drain | Error, version 1, không có reviewed |
| Thử lại sau lỗi | Từ hàng trên → mở → drain | Version 2, attempt 2 |
| Cùng version | same → mở → drain | A/B không bị yêu cầu nhường |
| Version thấp | lower → mở → drain | VersionError, peer không bị thu hồi |
| Có thông báo mới | auto ready → future → drain | Obsolete, không còn owned |
| Mất kết nối | same ready → lose | Lost, không tự mở lại |
| Reset RAM | Tạo fixture mới khi đang blocked | World cũ không còn job chạy |

### 6.1. Không cần một vòng lặp chờ ngoài mô hình

Hàm `drain()` chỉ chạy những job hiện có, có giới hạn 24 job cho một lượt gọi. Nó dừng tự nhiên khi đang chờ manual peer hoặc work. Một hàm kiểm thử tự lặp cho tới ready sẽ sai với ca blocked hợp lệ: không có điều kiện mới thì không có lý do để ready.

Hãy test trạng thái chờ như một đầu ra hợp lệ, rồi chủ động thay dữ kiện bằng `finishPeer` hoặc `closePeer`. Cách ấy làm bài kiểm tra ngắn và có nguyên nhân rõ ràng.

### 6.2. Trước, trong và sau điểm chốt

Có ba checkpoint hữu ích trong ca auto:

- Sau `upgrade:prepare`: ứng viên đã dựng, version world vẫn cũ.
- Sau `upgrade:finish`: version world mới nhưng success chưa được giao cho owner.
- Sau `open:success`: owner có thể ready hoặc discarded tùy ý định còn hiệu lực.

Chúng là ba checkpoint của lab, không phải ba callback native bắt buộc. Giá trị sư phạm là tách “dữ liệu đã chốt” khỏi “view đã nhận tài nguyên”. Nhờ vậy bạn kiểm được abandon sau commit mà không giả vờ có rollback.

### 6.3. Một fixture không cần mọi đặc điểm của sản phẩm thật

Bài không triển khai thông báo giữa tab bằng BroadcastChannel. Nếu một hệ thống có thêm kênh ấy, thông điệp ứng dụng vẫn không thay thế sự kiện và quyền sở hữu connection. Không dùng một message “xin đóng” như bằng chứng rằng bên kia đã đóng, cũng không tin timeout là bằng chứng nó không còn giữ tài nguyên.

Ở đây không thêm kênh vì chưa cần để chứng minh bất biến. Bổ sung nhiều cơ chế hơn có thể làm đồ thị nguyên nhân khó nhìn trước khi người học hiểu hai phía căn bản.

## 7. Kiểm thử logic và giới hạn bằng chứng

### 7.1. Bộ kiểm tra công bố

Nút **Chạy kiểm tra RAM** gọi `coordLab.runChecks()`. Hàm tạo world riêng cho từng nhóm ca; nó không dùng hay sửa world đang hiển thị.

Bạn cũng có thể chạy đoạn sau trong bản sao trang bài học sau khi core đã được nạp:

```js
const report = coordLab.runChecks();
if (report.result !== "PASS") throw new Error("UNEXPECTED_REPORT");
console.log(report);
```

Mỗi `ok()` ném ngay khi sai; không dùng `console.assert` làm điều kiện thành công. Bộ đếm của report được tăng từ các assertion thực tế, không phải số scenario nhân một hằng số.

Các nhóm kiểm bao gồm:

- Single-flight trước job đầu, ở blocked và khi đã giữ connection.
- Nhường ngay, closing còn việc cũ, từ chối việc mới và tiếp tục chính yêu cầu cũ.
- Abandon trước job đầu và tại blocked; success muộn bị đóng.
- Retry chỉ sau terminal và không lặp migration khi đã cùng version.
- Migration lỗi bảo toàn version/hàng.
- Thông báo mới, mất kết nối, snapshot tách biệt và lỗi observer.
- Dispose có tính lặp an toàn, không cho world cũ hồi sinh.

**Bằng chứng khi soạn trên Node v24.24.0:** mã được lấy lại từ chính Markdown đã lưu, không từ một bản test khác. Bộ công bố trả **61 assertions PASS**. Một lượt kiểm bổ sung chạy **147 assertions lõi/biên PASS**, gồm lịch xác định của cả sáu preset, abandon sau commit, duplicate future notice, mất kết nối trước khi giao notice, guard hai lần mở, snapshot và dispose. Lượt **DOM/event shim 37 assertions PASS** kiểm nút bị khóa, chờ B, abandon, success muộn, thử lại sau lỗi và nút chạy bộ kiểm tra không sửa world đang hiển thị.

Hai script HTML và bảy khối JavaScript được parse/thực thi, bao gồm cả năm lời giải. Các cổng native IndexedDB, Web Storage, cookie và primitive mạng được đặt bẫy trong môi trường kiểm thử; số lần chạm là **0**. Đây là bằng chứng cho logic đã nêu, không phải kết quả chạy trình duyệt, nhiều tab, giao dịch kho thật hay hỗ trợ tiếp cận. Các giới hạn ở mục 7.3 vẫn giữ nguyên.

**Kiểm duyệt độc lập Phase 2 trên Node v24.24.0:** chạy lại core lấy từ bản Markdown hiện tại, bộ công bố vẫn trả **61 assertions PASS**. Lượt kiểm riêng đạt **234 assertions PASS**, bao gồm cả sáu preset, abandon ở từng checkpoint còn pending, giữ schema đã commit, retry sau rollback, notice trùng, mất kết nối trước notice đã xếp, snapshot tách biệt, guard đầu vào và dispose. Cả bảy khối JavaScript, gồm năm lời giải, được thực thi; hai script HTML biên dịch thành công.

Lượt **DOM/event shim 47 assertions PASS** kiểm khóa nút theo pending/owned/ngân sách, chờ work cũ, abandon và đóng success muộn, retry sau lỗi, thu hồi owner, reset và việc chạy test không sửa world đang xem. Bẫy IndexedDB, Web Storage, cookie và primitive mạng ghi nhận **0 lần truy cập**. Đối chiếu độc lập [W3C IndexedDB, các mục 2.8.1–2.8.2 và 5.1–5.2](https://w3c.github.io/IndexedDB/) xác nhận vai trò các sự kiện và close-pending; đây không phải kết quả đo scheduler hay nhiều tab thật, và mọi giới hạn ở mục 7.3 vẫn áp dụng.

### 7.2. Một lịch bổ sung để kiểm abandon sau commit

Đừng chỉ kiểm abandon trước mở. Thử dừng tại một checkpoint khác:

```js
const w = coordLab.create("auto");
w.start();
for (let n = 0; n < 12 && w.snapshot().requestPhase !== "committed"; n += 1) {
  if (!w.step()) throw new Error("COMMIT_NOT_REACHED");
}
if (w.snapshot().requestPhase !== "committed") throw new Error("BOUND");
if (w.snapshot().version !== 2) throw new Error("VERSION_NOT_COMMITTED");
if (!w.abandon()) throw new Error("ABANDON_NOT_ACCEPTED");
w.drain();
const s = w.snapshot();
if (s.owner.state !== "discarded" || s.owner.owned !== null) {
  throw new Error("LATE_RESULT_ACCEPTED");
}
if (s.version !== 2 || s.owner.lateClosed !== 1) throw new Error("WRONG_CLEANUP");
```

Đầu ra đúng không phải version quay về 1. Khi bạn thay kỳ vọng thành version 1 và test thất bại, bài test đang bắt một yêu cầu rollback mà chương trình chưa hề cam kết.

### 7.3. Những phép thử không được quy thành native

Một lần Node thực thi core hoặc một DOM shim bấm được button có thể hỗ trợ kết luận về nhánh logic của fixture. Nó không chứng minh:

- Thứ tự task/microtask của IndexedDB trong Chrome, Firefox hoặc Safari.
- Độ trễ tab nền, page freeze, navigation hay back-forward cache.
- Hành vi closing khi transaction engine thật còn đang xử lý I/O.
- Durability, quota, thu hồi storage hoặc mất dữ liệu vật lý.
- Phạm vi origin/storage key/partition, hoặc kết nối trong worker.
- Trải nghiệm bàn phím, trình đọc màn hình và hình ảnh render thật.

Bài dùng `role="status"`, label và nút HTML có tên rõ để có nền tảng giao diện hợp lý. Việc có thuộc tính ấy không thay thế kiểm thử hỗ trợ tiếp cận. Không ghi “đã kiểm chứng trên trình duyệt” chỉ vì JavaScript parse thành công.

### 7.4. Khi chuyển sang kiểm chứng tích hợp

Một kế hoạch tích hợp riêng cần môi trường dùng thử do người thực hiện sở hữu, dữ liệu tổng hợp và dọn dẹp đúng tài nguyên đã tạo. Trước khi chạy, viết rõ version bắt đầu, schema kỳ vọng và nơi giữ connection. Quan sát từng phía bằng log không nhạy cảm.

Đây chỉ là ranh giới công việc tiếp theo, không phải yêu cầu bài này mở database thật. Không tìm tab của người dùng, không đóng hay reload trang họ đang làm, không dùng dữ liệu sản xuất để “thử cho chắc”.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa có thể kiểm trong lab |
| --- | --- | --- |
| Gắn blocked vào connection cũ | Nhầm phía nhận thông báo, UI mới không có trạng thái chờ | Tách owner C khỏi peer A/B; quan sát owner.blockedEvents |
| Nhận versionchange rồi vẫn nhận việc | Không thu hồi cổng thao tác, việc mới kéo dài thời gian nhường | Kiểm begin B trả false ngay sau thông báo |
| Gọi close rồi coi như closed | Nhầm yêu cầu đóng với việc đã thoát hết work | Ca busy phải còn closed false trước finish |
| `await close()` rồi báo mọi dữ liệu bền | Await một giá trị không phải biên nhận I/O | Tách transaction outcome khỏi quyền tạo việc mới |
| Chờ close event cho đường đóng thường | Dùng tín hiệu bất thường làm callback thông thường | normalCloseEvents của A/B phải là 0 |
| Blocked là tự open thêm | Thiếu single-flight, nhiều kết quả muộn không có owner | start phải false và attempts vẫn 1 khi blocked |
| Abandon là xóa mọi callback | View yên nhưng connection success không còn ai đóng | Giữ cửa deliverSuccess và kiểm lateClosed |
| Bỏ chờ rồi ghi “đã hủy migration” | Nhầm ý định UI với side effect protocol | Ca bỏ chờ sau commit vẫn giữ version 2 |
| Lỗi render làm báo rollback | Nhầm lỗi observer với lỗi migration | broken observer tăng bộ đếm nhưng không lùi version |
| Ép reload tab khác để tiến nhanh | Không tôn trọng công việc đang có và không có quyền kiểm soát | Chỉ có closePeer trên object RAM, giữ draft |
| Success là giữ connection mãi | Không có chính sách khi lại cần nhường | Future notice làm owned null và obsolete |
| Reset lab được hiểu là xóa kho | Nhầm bỏ fixture với dọn native storage | Dispose chỉ sửa object RAM, không có đường gọi API kho |

Trong báo cáo lỗi, hãy ghi checkpoint trước/sau và một bất biến bị vi phạm. “Bị treo” không đủ để phân biệt chờ hợp lệ với mất quyền nhận success. “Đã chạy hết” không đủ nếu một connection muộn còn mở.

## Bài thực hành

Mỗi bài tạo fixture mới và chỉ dùng API `coordLab`. Không thay mô hình bằng IndexedDB thật, không mở thêm tab và không tăng giới hạn dữ liệu hoặc số yêu cầu. Làm phần đề trước khi mở đáp án.

### Bài 1. Chứng minh đóng đang chờ

Tạo ca busy, mở C rồi chạy các job hiện có. Viết hàm trả một object gồm:

- state C;
- work, closing và closed của B;
- kết quả thử nhận việc mới;
- attempt sau khi thử lại C.

Kỳ vọng C blocked; B còn một work; closing true nhưng closed false; không nhận việc mới và không tạo attempt thứ hai.

### Bài 2. Bỏ chờ sau khi schema đã chốt

Không dùng `drain()` ngay từ đầu. Tiến từng bước tới requestPhase committed trong ca auto; bỏ chờ tại đó rồi chạy nốt. Viết assertion version vẫn 2, state discarded, owned null và đúng một late connection được đóng.

### Bài 3. Quyền dùng kết nối phải biến mất

Tạo ca auto và chạy đến ready. Chụp id owned; xếp future notice rồi chạy. Kiểm state obsolete, owned null và connection có id vừa chụp đã closed. Đồng thời kiểm version world chưa tăng vì nút future chỉ phát notice mô phỏng.

### Bài 4. Thử lại có biên kết thúc

Tạo ca rollback. Kiểm `start()` thứ hai trước terminal trả false. Chạy đến lỗi, giữ snapshot version/hàng, rồi thử lại một lần. Kiểm version ban đầu không đổi sau lỗi, lần thử lại thành công và attempts đúng 2. Không sửa plan hay thêm vòng lặp retry.

### Bài 5. View cũ không được giữ tài nguyên RAM

Tạo ca manual, mở đến blocked rồi dispose. Chụp snapshot. Viết assertion mọi connection đã closed, queue trống, pending false, state disposed; các lệnh step/start/closePeer tiếp theo không hồi sinh world.

<details>
<summary>Mở lời giải Bài 1–5 và giải thích</summary>

**Bài 1:** Chụp trước và sau lệnh; đừng gọi begin rồi chỉ nhìn state cuối.

```js
function inspectBusy() {
  const w = coordLab.create("busy");
  w.start(); w.drain();
  const before = w.snapshot();
  const b = before.connections.find(c => c.id === "B");
  const beginAccepted = w.beginPeer("B");
  const retryAccepted = w.start();
  const out = {
    state: before.owner.state, work: b.work, closing: b.closing,
    closed: b.closed, beginAccepted, retryAccepted,
    attempts: w.snapshot().owner.attempts
  };
  if (out.state !== "blocked" || out.work !== 1 || !out.closing || out.closed ||
      out.beginAccepted || out.retryAccepted || out.attempts !== 1) {
    throw new Error("BUSY_CONTRACT");
  }
  return out;
}
console.log(inspectBusy());
```

Một phép thử chỉ kiểm state blocked sẽ bỏ sót lỗi begin làm tăng work. Những field cùng xuất hiện trong object đầu ra biểu diễn một hợp đồng có thể đối chiếu, không phải trang trí báo cáo.

**Bài 2:** Ranh giới committed chưa giao success là cơ hội kiểm đúng sự khác nhau giữa side effect và ý định nhận kết quả.

```js
function abandonAfterCommit() {
  const w = coordLab.create("auto");
  w.start();
  for (let n = 0; n < 12 && w.snapshot().requestPhase !== "committed"; n += 1) {
    if (!w.step()) throw new Error("MISSING_COMMIT");
  }
  if (w.snapshot().requestPhase !== "committed") throw new Error("COMMIT_BOUND");
  if (!w.abandon()) throw new Error("ABANDON_GUARD");
  w.drain();
  const s = w.snapshot();
  const late = s.connections.find(c => c.id === "C1");
  if (s.version !== 2 || s.owner.state !== "discarded" ||
      s.owner.owned !== null || s.owner.lateClosed !== 1 || !late.closed) {
    throw new Error("LATE_SUCCESS_CONTRACT");
  }
  return s.owner.state;
}
console.log(abandonAfterCommit());
```

Không kỳ vọng schema lùi. Cổng tài nguyên phải dọn kết nối thay vì viết lại lịch sử dữ liệu.

**Bài 3:** Giữ lại chỉ id cho kiểm chứng, không giữ một handle có thể dùng ngoài cơ chế thu hồi.

```js
function checkRevocation() {
  const w = coordLab.create("auto");
  w.start(); w.drain();
  const id = w.snapshot().owner.owned;
  if (!id || !w.future()) throw new Error("NO_OWNER");
  w.drain();
  const s = w.snapshot();
  const old = s.connections.find(c => c.id === id);
  if (s.owner.state !== "obsolete" || s.owner.owned !== null ||
      !old.closed || old.allowed || s.version !== 2) {
    throw new Error("REVOCATION_CONTRACT");
  }
  return id;
}
console.log(checkRevocation());
```

Nếu view vẫn cho bắt đầu công việc mới trên một biến connection cũ, việc đổi nhãn sang obsolete sẽ không đủ. Lab ngăn rò handle qua API public để bài tập tập trung vào một cổng nhận quyền.

**Bài 4:** Chỉ thử lại sau khi đã phân loại một kết cục terminal, không dùng blocked như một lỗi để tự mở tiếp.

```js
function retryOneFailure() {
  const w = coordLab.create("rollback");
  if (!w.start() || w.start()) throw new Error("SINGLE_FLIGHT");
  w.drain();
  const failed = w.snapshot();
  if (failed.owner.state !== "error" || failed.version !== 1 ||
      Object.hasOwn(failed.rows[0], "reviewed")) throw new Error("ROLLBACK");
  if (!w.start()) throw new Error("RETRY_DENIED");
  w.drain();
  const done = w.snapshot();
  if (done.version !== 2 || done.owner.state !== "ready" ||
      done.owner.attempts !== 2) throw new Error("RETRY_RESULT");
  return done.owner.attempts;
}
console.log(retryOneFailure());
```

Nếu người học bỏ phần chờ terminal mà vẫn test pass, guard đầu start có thể đã bị nới sai hoặc test chưa quan sát lần mở trước.

**Bài 5:** Đây là kiểm cleanup của fixture, không phải công thức đóng database native khi còn giao dịch.

```js
function disposeWaitingWorld() {
  const w = coordLab.create("manual");
  w.start(); w.drain();
  if (!w.dispose()) throw new Error("DISPOSE_DENIED");
  const s = w.snapshot();
  if (s.owner.state !== "disposed" || s.owner.pending || s.queue.length ||
      !s.connections.every(c => c.closed)) throw new Error("DISPOSE_SNAPSHOT");
  if (w.step() || w.start() || w.closePeer("B") || w.dispose()) {
    throw new Error("DISPOSED_REVIVED");
  }
  return s.owner.state;
}
console.log(disposeWaitingWorld());
```

Đừng chuyển cách đặt work = 0 trong dispose thành cách “hủy” giao dịch ngoài đời. Reset mô hình là bỏ một bộ dữ liệu tổng hợp không có I/O; tài nguyên native cần hợp đồng đóng riêng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao blocked không phải bằng chứng rằng yêu cầu đã thất bại và có thể mở lại ngay?
2. Khi B đã gọi close nhưng còn một việc, C có được giả định đã hết kết nối cũ chưa?
3. Vì sao bỏ chờ sau committed vẫn có thể đi kèm version 2?
4. Đổi nhãn UI sang obsolete đã đủ nếu nơi khác còn giữ handle cũ không?
5. Trong lab, vì sao một lỗi observer không được dùng làm phép thử rollback migration?
6. Những kết quả Node/DOM shim nào không cho phép kết luận về nhiều tab native?

<details>
<summary>Mở đáp án Câu 1–6</summary>

1. Blocked là trạng thái yêu cầu chờ điều kiện nhường. Trong lab, pending còn true và start bị guard; giải tỏa peer tiếp tục chính attempt cũ.
2. Chưa. Ca busy giữ closing true và closed false cho tới khi work đã nhận kết thúc. Việc mới phải bị chặn trong thời gian ấy.
3. Bỏ chờ thay ý định nhận kết quả của owner, không hoàn tác điểm chốt trước đó. Kết nối success muộn phải đóng, không biến view trở lại ready.
4. Chưa. Cần thu hồi quyền ở tầng sử dụng tài nguyên; đổi nhãn không vô hiệu hóa một handle mà phần mã khác vẫn dùng. Lab hạn chế handle qua API public để dễ quan sát ranh giới ấy.
5. Observer và protocol là hai lớp khác nhau. Lab cố ý ghi nhận lỗi render riêng; rollback được kiểm bằng fixture mang tên rollback và việc không công bố mảng ứng viên.
6. Việc branch, guard, snapshot, cleanup và DOM-shim chạy đúng chỉ hỗ trợ hợp đồng mock. Nó không xác nhận scheduler engine, tab nền, transaction native, I/O, durability, quota, partition, keyboard hoặc AT.

</details>

## Checklist trước khi xuất bản

- [ ] Gọi đúng tên phía yêu cầu mới và phía giữ kết nối cũ.
- [ ] Có trạng thái đang chờ riêng, không đánh đồng blocked với error terminal.
- [ ] Cổng nhận việc mới bị thu hồi trước khi nhường connection.
- [ ] Giữ riêng bản nháp giao diện với quyền dùng database.
- [ ] Không coi close trả về là biên nhận mọi transaction đã hoàn tất.
- [ ] Không đợi close event cho đường close chủ động bình thường.
- [ ] Không tạo thêm open khi yêu cầu cũ còn pending.
- [ ] Nút bỏ chờ có tên trung thực, không hứa ngăn mọi side effect.
- [ ] Có đường đóng success muộn ngay cả khi view đã rời đi.
- [ ] Kết nối đã nhận có chính sách versionchange và mất kết nối trước khi công bố ready.
- [ ] Lỗi observer, lỗi migration và lệnh sai trạng thái có kết cục riêng.
- [ ] Báo cáo kiểm thử tách rõ RAM/Node/shim khỏi native browser, nhiều tab, I/O và hỗ trợ tiếp cận.

## Tổng kết

Phối hợp nhiều nơi không bắt đầu từ thông điệp “hãy thử lại”. Nó bắt đầu từ bản đồ quyền sở hữu: ai đang giữ connection, ai còn được nhận việc, ai đang chờ và ai chịu trách nhiệm nếu kết quả về sau khi màn hình đã bỏ đi.

Lab giữ mọi thứ đủ nhỏ để kiểm từng ranh giới. B có thể vừa closing vừa chưa closed. C có thể bỏ chờ nhưng yêu cầu vẫn pending. Schema có thể chốt nhưng UI chưa nhận success. Những cặp trạng thái tưởng mâu thuẫn ấy là nơi một giao diện trung thực khác với giao diện chỉ có cờ loading.

Giữ lại ba thói quen: ngừng nhận việc mới trước khi nhường; không mở lặp để chữa một điều kiện chờ chưa thay đổi; và xử lý kết quả muộn theo tài nguyên mà nó mang, không chỉ theo việc view còn muốn hiển thị hay không.

## Tài liệu tham khảo

Các nguồn sơ cấp và tài liệu API chính thức dưới đây được đối chiếu khi soạn ngày **17-12-2026**. IndexedDB 3.0 ở dạng bản thảo; trạng thái và hỗ trợ triển khai có thể thay đổi. Mã lab, các giới hạn, dữ liệu, nhãn và lịch job là thiết kế riêng của bài, không sao chép thuật toán trình duyệt.

1. [W3C Indexed Database API: opening a database connection](https://w3c.github.io/IndexedDB/#opening), dùng để đối chiếu vai trò của thông báo và điều kiện tiếp tục nâng phiên bản.
2. [W3C: closing a database connection](https://w3c.github.io/IndexedDB/#closing-connection), đối chiếu close-pending, giao dịch còn lại và đường đóng bất thường.
3. [W3C: open requests và connection queues](https://w3c.github.io/IndexedDB/#open-requests), phân biệt đối tượng yêu cầu với kết nối được trả về.
4. [MDN API reference: blocked event](https://developer.mozilla.org/en-US/docs/Web/API/IDBOpenDBRequest/blocked_event), tra cứu đối tượng nhận và ý nghĩa thông báo chờ.
5. [MDN API reference: versionchange event](https://developer.mozilla.org/en-US/docs/Web/API/IDBDatabase/versionchange_event), tra cứu phía kết nối đang mở.
6. [MDN API reference: IDBDatabase.close()](https://developer.mozilla.org/en-US/docs/Web/API/IDBDatabase/close), đối chiếu kiểu trả về và việc ngừng tạo transaction mới.
7. [MDN API reference: close event](https://developer.mozilla.org/en-US/docs/Web/API/IDBDatabase/close_event), phân biệt đóng bất thường với gọi close chủ động.
