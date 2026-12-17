# Vòng đời installing, installed, activating và activated

> **Trọng tâm bài học:** Đọc vòng đời của từng phiên bản Service Worker mà không nhầm trạng thái worker với vị trí trong registration hoặc quyền điều khiển một trang. **Nguyên tắc cốt lõi:** Mỗi lời hứa trên giao diện phải dựa trên đúng bằng chứng; có bản mới đã cài không đồng nghĩa trang hiện tại đã chuyển sang bản đó.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt `installing`, `installed`, `activating`, `activated` và `redundant` qua ý nghĩa quan sát được.
2. Đọc ba vị trí `installing`, `waiting`, `active` của một registration mà không coi chúng là ba trạng thái duy nhất của worker.
3. Giải thích vì sao bản mới có thể đã cài trong khi các trang đang mở vẫn do bản cũ điều khiển.
4. Tách thất bại cài đặt, cảnh báo công việc kích hoạt và kết quả nghiệp vụ của ứng dụng.
5. Thiết kế một view quan sát vòng đời có snapshot ban đầu, cleanup và chống cập nhật từ nguồn đã bỏ.
6. Kiểm thử các đường chuyển trạng thái bằng fixture nhỏ, đồng thời nêu rõ điều mô hình RAM chưa chứng minh về trình duyệt.

## 1. Một nhãn “đã cập nhật” có thể quá sớm

Giả sử một ứng dụng học tập đang hiển thị mục lục bằng mã giao diện phiên bản A. Một bản Service Worker B được trình duyệt phát hiện và cài đặt. Ứng dụng hiện ngay thông báo **Đã cập nhật hoàn toàn**.

Thông báo này bỏ qua ba câu hỏi:

- B đang cài, đã cài và chờ, hay đã vào vị trí active?
- Trang đang nhìn có controller nào?
- Công việc riêng của ứng dụng có thật sự hoàn tất không?

Người học thường vẽ một mũi tên duy nhất từ tải script đến dùng bản mới. Cách vẽ đó che mất phần quan trọng nhất của cập nhật: trong một khoảng thời gian, nhiều phiên bản có thể cùng xuất hiện với các vai trò khác nhau.

Bài này không triển khai bộ nhớ đệm, không cài Service Worker và không chặn yêu cầu mạng. Ta xây một phòng thí nghiệm **thuần RAM** để quan sát các ranh giới. Dữ liệu chỉ gồm các nhãn `v1`, `v2`, `v3`, hai trang giả định `A`, `B` và một cờ công việc đang chờ. Không có tài khoản, tệp, endpoint, cache native hay dữ liệu người dùng.

Sản phẩm cần đạt không phải một thanh tiến độ luôn chạy đến cuối. Nó là bảng phân biệt được:

- phiên bản nào đang ở đâu;
- trang nào đang được phiên bản nào điều khiển;
- vì sao một bước hiện chưa được phép đi tiếp;
- điều gì vẫn đúng sau khi một ứng viên cài đặt thất bại;
- cảnh báo nào không được biến thành lời hứa hoàn tác.

### 1.1. Vòng đời không phải đồng hồ phần trăm

Tên trạng thái diễn tả vai trò trong một tiến trình, không phải phần trăm số byte đã tải. Không có quy tắc `installed = 50%` hoặc `activated = mọi tài nguyên đã đồng bộ`.

Trong lab, một nút **Bước kế** thực hiện một lệnh xác định. Nó giúp ta dừng đúng một checkpoint. Đây là dụng cụ giảng dạy, không phải lịch tác vụ thật của trình duyệt.

Ví dụ, lab giữ một checkpoint `installed` trước khi xét kích hoạt. Trong môi trường thật, bước này có thể rất ngắn khi không có bản active cũ. Không nên viết giao diện yêu cầu người dùng phải nhìn thấy từng nhãn trung gian mới coi là hợp lệ.

### 1.2. Phạm vi kiến thức

Ta tập trung vào đường cài mới và cập nhật bình thường, không ép chuyển quyền điều khiển, không mở rộng scope và không tự tải lại trang. Khi muốn học cách quan sát, hãy để người dùng quyết định lúc rời trang hoặc điều hướng; đừng lấy việc làm mất trạng thái đang nhập làm cách chứng minh vòng đời.

Các hàm tên `begin`, `consider`, `visit` trong bài đều là API của lab. Không có các phương thức tương ứng trên đối tượng Service Worker thật.

## 2. Ba bản đồ cần đặt cạnh nhau

### 2.1. Bản đồ một worker

Một worker có danh tính riêng. `v1` chuyển trạng thái không làm `v2` trở thành cùng object với nó. Trong phần đang học, một đường thành công đi qua:

`installing → installed → activating → activated`

`redundant` biểu thị worker đã bị loại khỏi vai trò sử dụng đó, chẳng hạn ứng viên cài thất bại hoặc bản cũ bị thay. Nó không có nghĩa “đang ngủ, lát nữa dùng lại”. Tên `parsed` cũng xuất hiện trong mô hình trạng thái của đặc tả; lab bắt đầu từ lúc ứng viên được đặt vào installing, không mô phỏng tải, phân tích và đánh giá script. [Đối chiếu thuộc tính state](https://developer.mozilla.org/en-US/docs/Web/API/ServiceWorker/state).

| Nhãn | Câu hỏi nên đặt khi đọc | Điều không được suy ra |
| --- | --- | --- |
| `installing` | Ứng viên này đang hoàn thành công việc cài đặt nào? | Đã sẵn sàng phục vụ trang |
| `installed` | Nó đang chờ điều kiện nào để được kích hoạt? | Trang hiện tại đã đổi controller |
| `activating` | Bản này đã vào vai trò active nhưng phần kích hoạt còn đang diễn ra? | Mọi chức năng ứng dụng đã khỏe |
| `activated` | Worker đã qua giai đoạn kích hoạt của nền tảng? | Cache có đủ dữ liệu, mạng tốt, nghiệp vụ thành công |
| `redundant` | Vì sao bản này bị loại, và có còn đang đọc nhầm object cũ không? | Có thể đặt lại state để tái dùng |

Bảng là khung đọc. Những kết luận về sức khỏe sản phẩm phải có dữ liệu khác. Trong lab, cột `health` được tách riêng để buộc ta giữ ranh giới đó.

### 2.2. Bản đồ một registration

Registration là nơi ta đọc các vị trí:

- `installing`: ứng viên đang cài;
- `waiting`: ứng viên đã cài và đang chờ;
- `active`: worker đang kích hoạt hoặc đã kích hoạt.

Mỗi vị trí có thể rỗng. `waiting` là tên vị trí, không phải giá trị `worker.state` để gán vào enum. Đặc biệt, `registration.active !== null` chưa đủ để kết luận `registration.active.state === "activated"`. [Đối chiếu active](https://developer.mozilla.org/en-US/docs/Web/API/ServiceWorkerRegistration/active).

Một snapshot hoàn toàn có thể trông như sau:

| Vị trí | Danh tính | State |
| --- | --- | --- |
| installing | trống | không áp dụng |
| waiting | v2 | installed |
| active | v1 | activated |

Đây không phải registration bị “nửa cập nhật” theo nghĩa lỗi. Trong kịch bản cập nhật bình thường của lab, `v1` tiếp tục là bản cũ đang phục vụ các trang đã được nó điều khiển.

### 2.3. Bản đồ một trang

Controller trả lời câu hỏi **trang này đang được worker nào điều khiển**. Nó có thể rỗng dù một registration đã có active worker. Đừng dùng việc tìm thấy active ở một registration làm bằng chứng thay cho controller của trang đang nhìn. [Đối chiếu controller](https://developer.mozilla.org/en-US/docs/Web/API/ServiceWorkerContainer/controller).

Bởi vậy giao diện quan sát nên có ba cột tách biệt, thay vì gộp thành một chuỗi `currentVersion`.

Trong lab, trang A ban đầu mở nhưng chưa có controller khi chạy ca cài mới. Kích hoạt v1 không tự gắn controller cho A. Chỉ lệnh `visit A` của mô hình mới tạo một lượt trang giả định mới và chọn active đã activated. Quy tắc “chỉ chọn sau activated” là sự đơn giản hóa bảo thủ của lab, không phải cách mô phỏng mọi checkpoint controller native.

## 3. Cài đặt, chờ và kích hoạt không có cùng hợp đồng lỗi

### 3.1. Cài thất bại phải giữ được bức tranh cũ

Khi công việc cài đặt của ứng viên thất bại, đừng đổi nhãn của bản active cũ thành lỗi theo nó. Trong mô hình bài này:

- v2 đang installing thất bại;
- v2 thành redundant;
- vị trí installing rỗng;
- v1 vẫn active, các trang cũ vẫn giữ v1;
- một waiting cũ, nếu có, không bị lab xóa bởi lần cài thất bại đó.

Đây là lý do trạng thái **ứng viên lỗi** khác với **toàn ứng dụng ngừng hoạt động**. Hướng dẫn chính thức cũng tách cài đặt thành công với việc trang gọi đăng ký đã được điều khiển. [Đọc cách diễn giải vòng đời](https://web.dev/articles/service-worker-lifecycle).

### 3.2. Đã installed nhưng còn chờ là một kết quả có ý nghĩa

Trong đường bình thường của lab, ứng viên chỉ được xét sang activating khi không còn trang do bản active cũ điều khiển và cờ công việc cũ đã được giải phóng. Ta cố ý có hai nguyên nhân chờ:

- `CLIENTS`: còn A hoặc B giữ controller cũ;
- `EVENTS`: lab đang giữ một công việc cũ.

Hai nguyên nhân cần hai cách giải thích khác nhau. Hỏi người dùng đóng một tab không giải quyết được một công việc đang chờ trong mô hình. Ghi log “có tab cũ” cũng sai nếu tất cả trang cũ đã rời.

Bài không cung cấp nút cưỡng bức hoạt hóa. Ta quan sát điều kiện, không biến sự thiếu kiên nhẫn của UI thành quyết định thay quyền điều khiển.

### 3.3. `activating` không phải giao dịch có nút rollback

Đặc tả hiện tại tách việc bước vào active/activating với công việc handler kích hoạt. Không nên thiết kế như thể một lỗi trong công việc phụ lúc này sẽ tự khôi phục active cũ. Lab vì thế cho cả hai lệnh kết thúc activation đi đến `activated`, nhưng ghi `health: "ok"` hoặc `health: "warning"` riêng. Nó không tuyên bố đã chạy một `activate` event thật. [Thuật toán Activate và Try Activate](https://w3c.github.io/ServiceWorker/#activation-algorithm).

Hệ quả thiết kế của bài: công việc thiết yếu để sử dụng được một phiên bản phải có hợp đồng bảo vệ riêng. Không để giao diện nói **bản cũ đã trở lại** khi chỉ vừa nhận một cảnh báo.

### 3.4. Thay waiting cũng có danh tính

Trong ca `replace-waiting`, v1 vẫn đang được A dùng; v2 đã cài và chờ. Một ứng viên v3 được cài thành công. Lab chuyển v2 sang redundant và đặt v3 vào waiting.

Một listener gắn với v2 không tự trở thành listener của v3. Khi viết view thật, phải theo dõi đúng object và gỡ những listener đã hết phạm vi. Trong lab ta giải quyết bằng snapshot tổng hợp sau mỗi lệnh, rồi kiểm riêng cleanup của view.

## 4. Hợp đồng phòng thí nghiệm

### 4.1. Dữ liệu và giới hạn

Mỗi world có tối đa ba worker và hai trang giả định. Log chỉ giữ 24 mục gần nhất. `pending` chỉ nhận 0 hoặc 1, không có timer. Mỗi preset có danh sách lệnh cố định và **không tự lặp**.

Một worker được biểu diễn bởi DTO `{ id, state, health }`. Registration giữ ID hoặc null, không giữ một bản sao worker khác. Bảng trang lưu `{ open, controller }`. Cấu trúc này cố ý làm lộ danh tính và các quan hệ.

Ta không giả định snapshot là transaction của nền tảng. Đây là dữ liệu sao chép của world RAM tại một lần đọc. Trạng thái native có thể tiến triển giữa các tác vụ và giữa các event được giao.

### 4.2. Các lệnh của lab

| Lệnh | Ý nghĩa trong mô hình | Điều kiện chính |
| --- | --- | --- |
| begin vN | Tạo ứng viên cài | ID mới, không có installer, active không activating |
| install vN ok/fail | Kết thúc cài ứng viên đúng ID | ID phải còn ở installing |
| consider | Kiểm điều kiện bước sang activating | Có waiting, không bị giữ bởi client/event |
| activate vN ok/warning | Kết thúc phần activation mô phỏng | Đúng active đang activating |
| leave A/B | Trang giả rời mô hình | Chỉ hai ID được cho phép |
| visit A/B | Tạo lượt trang giả mới | Controller lấy active đã activated hoặc null |
| pending 0/1 | Giữ hoặc nhả công việc giả cũ | Giá trị hữu hạn, không có tác vụ nền thật |
| unchanged | Kiểm tra mô phỏng không có ứng viên mới | Không tạo worker hoặc updatefound |

`consider` không phải lời gọi API native. Nó đặt một checkpoint quan sát tại nơi mô hình xét điều kiện. Trình duyệt có thuật toán và thời điểm riêng; không có nút `registration.consider()`.

### 4.3. Bất biến cần bảo vệ

1. Một ID không chiếm hai slot cùng lúc.
2. Installing slot, nếu có, trỏ worker installing; waiting trỏ installed; active trỏ activating hoặc activated.
3. Trang có controller chỉ trỏ active activated trong phạm vi hẹp của mô hình.
4. Lệnh cài hoặc kích hoạt dùng ID cũ trả `STALE`, không sửa worker mới.
5. View chỉ nhận world mình còn sở hữu; dispose không sửa vòng đời nền của world.
6. Cảnh báo activation không tự dựng lại bản active đã bị thay.

Những bất biến này có thể kiểm bằng assertion. Không cần đăng ký worker hoặc mở nhiều cửa sổ để kiểm chúng.

```mermaid
flowchart TD
  A[Ứng viên mới trong RAM] --> B[installing]
  B --> C{Cài hoàn tất?}
  C -->|Thất bại| D[redundant: ứng viên bị loại]
  C -->|Thành công| E[installed ở waiting]
  E --> F{Có active cũ?}
  F -->|Không| I[Bước sang activating]
  F -->|Có| G{Còn client cũ?}
  G -->|Có| H[Giữ waiting, giải thích CLIENTS]
  H --> G
  G -->|Không| J{Còn công việc cũ?}
  J -->|Có| K[Giữ waiting, giải thích EVENTS]
  K --> J
  J -->|Không| L[Bản cũ thành redundant]
  L --> I
  I --> M[active trỏ ứng viên, state activating]
  M --> N[Kết thúc phần kích hoạt mô phỏng]
  N --> O[activated và health riêng]
  O --> P[Lượt trang mới chọn controller]
```

Sơ đồ thể hiện đường bình thường của lab. Mũi tên quay lại ở hai điều kiện là cách đọc một lần xét tiếp sau một lệnh thay đổi dữ kiện, không phải vòng poll tự động.

## 5. Ví dụ hoàn chỉnh: bảng vòng đời chỉ dùng RAM

### 5.1. Cách chạy và đọc

Lưu nguyên khối HTML vào một tài liệu học tập riêng nếu muốn xem UI. Không dán vào trang tài khoản, không cần sửa thiết lập Service Worker của trình duyệt. Mã không đọc `navigator.serviceWorker`, không gọi đăng ký, không dùng cache hoặc mạng.

Chọn ca **Cập nhật bình thường**, bấm **Bước kế** và ghi lại sau mỗi bước:

- ba slot registration;
- state của v1 và v2;
- controller của A và B;
- mã kết quả của lệnh gần nhất.

Nút **Đặt lại ca** thay world RAM và gỡ listener của view cũ. Nó không có nghĩa unregister hoặc xóa bất kỳ thứ gì của trình duyệt. Nút **Kiểm tra lõi** chạy fixture mới tách khỏi world đang hiển thị.

```html
<!doctype html>
<html lang="vi">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Phòng thí nghiệm vòng đời Service Worker</title>
<style>
  :root { color-scheme: light dark; font: 16px/1.5 system-ui, sans-serif; }
  body { max-width: 72rem; margin: auto; padding: 1rem; }
  button, select { font: inherit; padding: .45rem; margin: .25rem; }
  table { border-collapse: collapse; width: 100%; margin-block: 1rem; }
  th, td { border: 1px solid #888; padding: .5rem; text-align: left; }
  pre { white-space: pre-wrap; overflow-wrap: anywhere; border: 1px solid #888; padding: .7rem; }
  .notice { border-left: .3rem solid #4479a8; padding-left: .8rem; }
</style>
<h1>Vòng đời: ba bản đồ khác nhau</h1>
<p class="notice">Mô phỏng thuần RAM. Không đăng ký Service Worker, không chạm cache, storage hoặc mạng.</p>
<label for="preset">Ca mô phỏng</label>
<select id="preset"></select>
<button id="reset" type="button">Đặt lại ca</button>
<button id="next" type="button">Bước kế</button>
<button id="test" type="button">Kiểm tra lõi</button>
<p id="status" role="status" aria-live="polite"></p>
<p id="hint"></p>
<h2>Registration: slot không phải state</h2>
<table><thead><tr><th>Slot</th><th>Worker ID</th></tr></thead><tbody id="slots"></tbody></table>
<h2>Từng worker</h2>
<table><thead><tr><th>ID</th><th>State</th><th>Health của lab</th></tr></thead><tbody id="workers"></tbody></table>
<h2>Hai trang giả định</h2>
<table><thead><tr><th>Trang</th><th>Đang mở</th><th>Controller</th></tr></thead><tbody id="pages"></tbody></table>
<h2>Snapshot và log hữu hạn</h2>
<pre id="raw"></pre>
<p id="testResult" role="status"></p>
<script>
(() => {
  "use strict";
  const IDS = Object.freeze(["v1", "v2", "v3"]);
  const PAGES = Object.freeze(["A", "B"]);
  const STATES = Object.freeze(["installing", "installed", "activating", "activated", "redundant"]);

  function world(initial = "empty") {
    if (!["empty", "old-two", "old-one", "old-idle"].includes(initial)) {
      throw new TypeError("INITIAL");
    }
    const workers = new Map();
    const slots = { installing: null, waiting: null, active: null };
    const pages = {
      A: { open: true, controller: null },
      B: { open: false, controller: null }
    };
    const listeners = new Set();
    let pending = 0, revision = 0, observerErrors = 0, disposed = false;
    let log = [], last = { code: "INITIAL", action: "initial", id: null };
    if (initial !== "empty") {
      workers.set("v1", { id: "v1", state: "activated", health: "ok" });
      slots.active = "v1";
      if (initial !== "old-idle") pages.A.controller = "v1";
      if (initial === "old-two") pages.B = { open: true, controller: "v1" };
    }
    function snapshot() {
      return {
        revision,
        slots: { ...slots },
        workers: [...workers.values()].map(row => ({ ...row })),
        pages: { A: { ...pages.A }, B: { ...pages.B } },
        pending,
        last: { ...last },
        log: log.map(row => ({ ...row })),
        observerErrors,
        disposed
      };
    }
    function invariant() {
      const used = Object.values(slots).filter(Boolean);
      if (new Set(used).size !== used.length) throw new Error("DUPLICATE_SLOT");
      const check = (slot, allowed) => {
        const id = slots[slot];
        if (id !== null && (!workers.has(id) || !allowed.includes(workers.get(id).state))) {
          throw new Error("BAD_SLOT_" + slot);
        }
      };
      check("installing", ["installing"]);
      check("waiting", ["installed"]);
      check("active", ["activating", "activated"]);
      for (const p of Object.values(pages)) {
        if (!p.open && p.controller !== null) throw new Error("CLOSED_CONTROLLER");
        if (p.controller !== null &&
            (p.controller !== slots.active || workers.get(p.controller).state !== "activated")) {
          throw new Error("BAD_CONTROLLER");
        }
      }
      if (![0, 1].includes(pending) || workers.size > 3 || log.length > 24) {
        throw new Error("BOUND");
      }
      return true;
    }
    function note(type, id = null) {
      log.push({ step: revision, type, id });
      if (log.length > 24) log.shift();
    }
    function notify() {
      for (const fn of [...listeners]) {
        if (!listeners.has(fn)) continue;
        try { fn(snapshot()); } catch { observerErrors += 1; }
      }
    }
    function send(command) {
      if (disposed) return { code: "DISPOSED", action: "none", id: null };
      if (!command || !Array.isArray(command) || command.length > 3) {
        throw new TypeError("COMMAND");
      }
      const [action, id = null, value = null] = command;
      if (!["begin", "install", "consider", "activate", "leave", "visit", "pending", "unchanged"].includes(action)) {
        throw new TypeError("ACTION");
      }
      if (["begin", "install", "activate"].includes(action) && !IDS.includes(id)) {
        throw new TypeError("WORKER_ID");
      }
      if (["leave", "visit"].includes(action) && !PAGES.includes(id)) throw new TypeError("PAGE_ID");
      if (action === "install" && !["ok", "fail"].includes(value)) throw new TypeError("INSTALL_RESULT");
      if (action === "activate" && !["ok", "warning"].includes(value)) throw new TypeError("ACTIVATE_RESULT");
      if (action === "pending" && ![0, 1].includes(id)) throw new TypeError("PENDING");
      revision += 1;
      let code;
      if (action === "begin") {
        if (slots.installing !== null) code = "BUSY_INSTALLING";
        else if (slots.active && workers.get(slots.active).state === "activating") code = "BUSY_ACTIVATING";
        else if (workers.has(id)) code = "KNOWN_ID";
        else {
          workers.set(id, { id, state: "installing", health: "unknown" });
          slots.installing = id;
          note("updatefound", id);
          note("state:installing", id);
          code = "INSTALLING";
        }
      } else if (action === "install") {
        if (slots.installing !== id) code = "STALE";
        else if (value === "fail") {
          workers.get(id).state = "redundant";
          workers.get(id).health = "install-failed";
          slots.installing = null;
          note("state:redundant", id);
          code = "INSTALL_FAILED";
        } else {
          if (slots.waiting !== null) {
            workers.get(slots.waiting).state = "redundant";
            note("state:redundant", slots.waiting);
          }
          slots.waiting = id;
          slots.installing = null;
          workers.get(id).state = "installed";
          note("state:installed", id);
          code = "WAITING";
        }
      } else if (action === "consider") {
        if (slots.waiting === null) code = "NO_WAITING";
        else if (slots.active && workers.get(slots.active).state === "activating") code = "BUSY_ACTIVATING";
        else if (slots.active && Object.values(pages).some(p => p.open && p.controller === slots.active)) code = "CLIENTS";
        else if (slots.active && pending !== 0) code = "EVENTS";
        else {
          if (slots.active !== null) {
            workers.get(slots.active).state = "redundant";
            note("state:redundant", slots.active);
          }
          slots.active = slots.waiting;
          slots.waiting = null;
          workers.get(slots.active).state = "activating";
          note("state:activating", slots.active);
          code = "ACTIVATING";
        }
      } else if (action === "activate") {
        if (slots.active !== id || workers.get(id)?.state !== "activating") code = "STALE";
        else {
          workers.get(id).state = "activated";
          workers.get(id).health = value;
          note("state:activated", id);
          code = value === "ok" ? "ACTIVATED" : "ACTIVATED_WITH_WARNING";
        }
      } else if (action === "leave") {
        const changed = pages[id].open;
        pages[id] = { open: false, controller: null };
        if (changed) note("page:left", id);
        code = changed ? "LEFT" : "ALREADY_CLOSED";
      } else if (action === "visit") {
        const active = slots.active && workers.get(slots.active);
        pages[id] = { open: true, controller: active?.state === "activated" ? active.id : null };
        note("page:new-visit", id);
        code = pages[id].controller === null ? "UNCONTROLLED" : "CONTROLLED";
      } else if (action === "pending") {
        pending = id;
        note("pending:" + pending);
        code = pending ? "HELD" : "DRAINED";
      } else {
        code = "NO_CHANGE";
        note("check:unchanged");
      }
      last = { action, id, code };
      invariant();
      notify();
      return { ...last };
    }
    function subscribe(fn) {
      if (typeof fn !== "function") throw new TypeError("LISTENER");
      if (disposed) return () => {};
      if (listeners.size >= 4) throw new RangeError("LISTENER_LIMIT");
      listeners.add(fn);
      try { fn(snapshot()); } catch { observerErrors += 1; }
      let live = true;
      return () => { if (live) { live = false; listeners.delete(fn); } };
    }
    function dispose() {
      if (disposed) return;
      disposed = true;
      listeners.clear();
    }
    invariant();
    return Object.freeze({ send, snapshot, subscribe, invariant, dispose, listenerCount: () => listeners.size });
  }

  const presets = Object.freeze([
    {
      id: "fresh", title: "Cài mới, trang đầu chưa có controller", initial: "empty",
      hint: "Sau ACTIVATED, A vẫn chưa có controller cho tới visit A của lab.",
      commands: [["begin", "v1"], ["install", "v1", "ok"], ["consider"], ["activate", "v1", "ok"], ["visit", "A"]]
    },
    {
      id: "update", title: "Cập nhật bình thường", initial: "old-two",
      hint: "Xét hai lần khi còn A/B; chỉ nhường bản cũ khi cả hai rời mô hình.",
      commands: [["begin", "v2"], ["install", "v2", "ok"], ["consider"], ["leave", "A"], ["consider"], ["leave", "B"], ["consider"], ["activate", "v2", "ok"], ["visit", "A"]]
    },
    {
      id: "install-fail", title: "Ứng viên cài thất bại", initial: "old-one",
      hint: "v2 redundant không làm v1 hoặc controller A hỏng theo.",
      commands: [["begin", "v2"], ["install", "v2", "fail"], ["consider"]]
    },
    {
      id: "replace-waiting", title: "Waiting cũ được thay bằng ứng viên mới", initial: "old-one",
      hint: "Cài v3 thành công mới thay waiting v2; active v1 chưa đổi.",
      commands: [["begin", "v2"], ["install", "v2", "ok"], ["begin", "v3"], ["install", "v3", "ok"], ["consider"]]
    },
    {
      id: "pending", title: "Hết trang cũ nhưng còn công việc giả", initial: "old-idle",
      hint: "EVENTS khác CLIENTS. pending là cờ RAM do fixture quyết định.",
      commands: [["pending", 1], ["begin", "v2"], ["install", "v2", "ok"], ["consider"], ["pending", 0], ["consider"], ["activate", "v2", "ok"]]
    },
    {
      id: "warning", title: "Activation xong nhưng health cảnh báo", initial: "empty",
      hint: "Không rollback nền tảng: activated và warning là hai trục khác nhau.",
      commands: [["begin", "v1"], ["install", "v1", "ok"], ["consider"], ["activate", "v1", "warning"], ["visit", "A"]]
    },
    {
      id: "stale", title: "Kết quả cũ không sửa installer mới", initial: "empty",
      hint: "Lệnh install v1 đến khi v2 đang cài trả STALE.",
      commands: [["begin", "v1"], ["install", "v1", "ok"], ["begin", "v2"], ["install", "v1", "fail"], ["install", "v2", "fail"], ["consider"], ["activate", "v1", "ok"]]
    },
    {
      id: "busy", title: "Single-flight là chính sách riêng của lab", initial: "empty",
      hint: "Lab từ chối begin mới khi cài hoặc activating; không mô phỏng job queue native.",
      commands: [["begin", "v1"], ["begin", "v2"], ["install", "v1", "ok"], ["consider"], ["begin", "v2"], ["activate", "v1", "ok"], ["begin", "v2"]]
    },
    {
      id: "unchanged", title: "Không đổi không tạo worker mới", initial: "old-one",
      hint: "Lệnh kiểm tra giả không tạo updatefound hoặc phiên bản mới.",
      commands: [["unchanged"], ["unchanged"]]
    },
    {
      id: "late-install-fail", title: "Cài mới lỗi vẫn giữ waiting trước", initial: "old-one",
      hint: "v3 cài thất bại không thay v2 đang waiting.",
      commands: [["begin", "v2"], ["install", "v2", "ok"], ["begin", "v3"], ["install", "v3", "fail"], ["consider"]]
    }
  ].map(p => Object.freeze({ ...p, commands: Object.freeze(p.commands.map(c => Object.freeze(c))) })));

  function createView(render) {
    if (typeof render !== "function") throw new TypeError("RENDER");
    let generation = 0, detach = () => {}, current = null, stopped = false;
    function attach(next) {
      if (stopped) return "DISPOSED";
      generation += 1;
      const own = generation;
      detach();
      current = next;
      detach = next.subscribe(s => {
        if (!stopped && own === generation && current === next) render(s);
      });
      return "ATTACHED";
    }
    function dispose() {
      if (stopped) return;
      stopped = true;
      generation += 1;
      detach();
      current = null;
    }
    return Object.freeze({ attach, dispose });
  }

  function runPublished() {
    let assertions = 0;
    function ok(value, label) {
      assertions += 1;
      if (!value) throw new Error("Assertion " + assertions + ": " + label);
    }
    const row = (w, id) => w.snapshot().workers.find(r => r.id === id);
    const run = id => {
      const p = presets.find(p => p.id === id), w = world(p.initial);
      const codes = p.commands.map(c => { const r = w.send(c); ok(w.invariant(), id + " invariant"); return r.code; });
      return { w, codes };
    };
    let r = run("fresh");
    ok(r.codes.join() === "INSTALLING,WAITING,ACTIVATING,ACTIVATED,CONTROLLED", "fresh codes");
    ok(r.w.snapshot().pages.A.controller === "v1", "fresh visit");
    r = run("update");
    ok(r.codes[2] === "CLIENTS" && r.codes[4] === "CLIENTS", "two old clients");
    ok(row(r.w, "v1").state === "redundant", "old replaced");
    ok(r.w.snapshot().pages.A.controller === "v2", "new visit");
    r = run("install-fail");
    ok(row(r.w, "v2").state === "redundant", "failed candidate");
    ok(r.w.snapshot().slots.active === "v1" && r.w.snapshot().pages.A.controller === "v1", "old retained");
    r = run("replace-waiting");
    ok(row(r.w, "v2").state === "redundant" && r.w.snapshot().slots.waiting === "v3", "waiting replaced");
    ok(r.w.snapshot().slots.active === "v1", "active unchanged");
    r = run("pending");
    ok(r.codes[3] === "EVENTS" && r.codes[5] === "ACTIVATING", "event gate");
    r = run("warning");
    ok(row(r.w, "v1").state === "activated" && row(r.w, "v1").health === "warning", "health separate");
    r = run("stale");
    ok(r.codes[3] === "STALE" && r.codes[4] === "INSTALL_FAILED", "stale id");
    ok(r.w.snapshot().slots.active === "v1", "waiting retained after fail");
    r = run("busy");
    ok(r.codes[1] === "BUSY_INSTALLING" && r.codes[4] === "BUSY_ACTIVATING", "single flight policy");
    r = run("unchanged");
    ok(r.w.snapshot().workers.length === 1, "unchanged has no candidate");
    ok(!r.w.snapshot().log.some(e => e.type === "updatefound"), "no updatefound");
    r = run("late-install-fail");
    ok(r.w.snapshot().slots.waiting === "v2" && row(r.w, "v3").state === "redundant", "failed replacement");
    const w = world();
    w.send(["begin", "v1"]);
    w.send(["install", "v1", "ok"]);
    w.send(["consider"]);
    ok(w.snapshot().slots.active === "v1" && row(w, "v1").state === "activating", "active is not activated");
    ok(w.snapshot().pages.A.controller === null, "activation does not claim");
    const s = w.snapshot();
    s.slots.active = "changed"; s.workers[0].state = "changed"; s.pages.A.open = false;
    ok(w.snapshot().slots.active === "v1" && w.invariant(), "snapshot isolation");
    let seen = 0;
    const off = w.subscribe(() => { seen += 1; });
    ok(seen === 1, "initial observation");
    off(); off();
    w.send(["activate", "v1", "ok"]);
    ok(seen === 1 && w.listenerCount() === 0, "unsubscribe idempotent");
    let paints = 0;
    const view = createView(() => { paints += 1; });
    const a = world(), b = world();
    view.attach(a); view.attach(b);
    ok(a.listenerCount() === 0 && b.listenerCount() === 1, "view handoff");
    const before = paints;
    a.send(["begin", "v1"]);
    ok(paints === before, "old world cannot render");
    view.dispose(); view.dispose();
    b.send(["begin", "v1"]);
    ok(paints === before && b.listenerCount() === 0, "view dispose");
    const boom = world();
    const stop = boom.subscribe(() => { throw new Error("observer"); });
    ok(boom.send(["begin", "v1"]).code === "INSTALLING", "observer cannot break transition");
    ok(boom.snapshot().observerErrors === 2, "observer error counted");
    stop();
    const stable = JSON.stringify(boom.snapshot());
    let threw = false;
    try { boom.send(["pending", 2]); } catch { threw = true; }
    ok(threw && JSON.stringify(boom.snapshot()) === stable, "invalid command no mutation");
    boom.dispose();
    ok(boom.send(["begin", "v2"]).code === "DISPOSED", "world disposed");
    return { assertions, scenarios: presets.length, result: "PASS" };
  }
  globalThis.swLife = Object.freeze({ world, presets, createView, runPublished, states: STATES });
})();
</script>
<script>
(() => {
  "use strict";
  const api = globalThis.swLife;
  const pick = document.querySelector("#preset");
  const status = document.querySelector("#status");
  const hint = document.querySelector("#hint");
  const next = document.querySelector("#next");
  const reset = document.querySelector("#reset");
  const test = document.querySelector("#test");
  const output = document.querySelector("#testResult");
  const raw = document.querySelector("#raw");
  const tables = ["slots", "workers", "pages"].map(id => document.querySelector("#" + id));
  if (!api || !pick || !status || !hint || !next || !reset || !test || !output || !raw || tables.some(x => !x)) return;
  function rows(target, data) {
    target.replaceChildren();
    for (const values of data) {
      const tr = document.createElement("tr");
      for (const value of values) {
        const td = document.createElement("td");
        td.textContent = String(value);
        tr.append(td);
      }
      target.append(tr);
    }
  }
  for (const p of api.presets) {
    const option = document.createElement("option");
    option.value = p.id; option.textContent = p.title; pick.append(option);
  }
  let current = null, chosen = null, cursor = 0, alive = true;
  const view = api.createView(s => {
    rows(tables[0], Object.entries(s.slots).map(([k, v]) => [k, v ?? "trống"]));
    rows(tables[1], s.workers.map(w => [w.id, w.state, w.health]));
    rows(tables[2], Object.entries(s.pages).map(([id, p]) => [id, p.open ? "có" : "không", p.controller ?? "trống"]));
    raw.textContent = JSON.stringify(s, null, 2);
    status.textContent = "Bước " + cursor + "/" + chosen.commands.length + ": " + s.last.code;
  });
  function choose() {
    if (!alive) return;
    const p = api.presets.find(p => p.id === pick.value) ?? api.presets[0];
    chosen = p; cursor = 0;
    const old = current;
    current = api.world(p.initial);
    view.attach(current);
    if (old) old.dispose();
    hint.textContent = p.hint;
    next.disabled = false;
  }
  function advance() {
    if (!alive || !current || cursor >= chosen.commands.length) return;
    const command = chosen.commands[cursor];
    cursor += 1;
    current.send(command);
    next.disabled = cursor >= chosen.commands.length;
  }
  function check() {
    try { output.textContent = JSON.stringify(api.runPublished()); }
    catch (error) { output.textContent = "FAIL: " + error.message; }
  }
  function dispose() {
    if (!alive) return;
    alive = false;
    view.dispose();
    current?.dispose();
    pick.removeEventListener("change", choose);
    reset.removeEventListener("click", choose);
    next.removeEventListener("click", advance);
    test.removeEventListener("click", check);
  }
  pick.addEventListener("change", choose);
  reset.addEventListener("click", choose);
  next.addEventListener("click", advance);
  test.addEventListener("click", check);
  choose();
  globalThis.swLifeUI = Object.freeze({ dispose });
})();
</script>
</html>
```

### 5.2. Ba quyết định thiết kế của case

**Tách worker khỏi slot.** Nếu chỉ giữ một biến `version`, ca cập nhật không thể biểu diễn v1 active và v2 waiting cùng lúc. Map giữ worker theo danh tính, slot chỉ giữ ID. Khi v2 bị v3 thay, người học vẫn thấy hàng v2 với state redundant và giải thích được nó đã đi đâu.

**Một lệnh, một checkpoint.** Cài xong không tự chạy hết activation trong cùng lời gọi. Người học có thể chụp `installed`, xét `CLIENTS`, rời A, xét lại, rồi rời B. Đổi lại, phải nói rõ đây là lịch do lab điều khiển; không dùng thời gian giữa hai nút để đo thời gian cài native.

**View sở hữu subscription, không sở hữu vòng đời nền tảng.** `createView` dùng generation và unsubscribe để ngăn world cũ vẽ vào bảng mới. Gỡ view không đổi state của worker. `world.dispose()` chỉ đóng world RAM trong demo; không có API hủy một quá trình cài native bằng cách gọi hàm này.

Đầu ra có thể tự kiểm: ở ca update, sau lệnh thứ hai ta phải thấy active v1, waiting v2 và controller A/B vẫn v1. Sau lần consider cuối, v1 redundant, active v2 activating. Chỉ sau activate mới có state activated. Lệnh visit cuối biểu diễn lượt trang mới của lab, không phải tự động điều hướng trình duyệt.

### 5.3. Tại sao UI không hiển thị “offline đã sẵn sàng”?

World không giữ một response hoặc file nào. Không có fixture tài nguyên để chứng minh khả năng offline. Vì vậy UI chỉ hiển thị mã chuyển trạng thái và các bảng đúng phạm vi.

Ngay cả khi phát triển một ứng dụng thật, state activated không tự chứng minh response đúng, dữ liệu hợp schema hoặc mọi đường tải đều được xử lý. Cần bộ bằng chứng riêng cho từng lời hứa đó. Đây là quyết định về độ trung thực của nhãn UI, không phải lý do để mở rộng demo sang network.

### 5.4. Vì sao có cả `createView.dispose()` và `world.dispose()`?

Một view hết cần theo dõi có thể rời đi trong khi tiến trình nó quan sát vẫn hợp lệ. Hàm dispose của view chỉ gỡ liên kết. Trong tests, world A tiếp tục nhận lệnh sau khi view chuyển sang B, nhưng không được render nữa.

Demo cũng dispose world A sau khi reset để không giữ listener hoặc nhận thêm lệnh ngoài phạm vi học tập. Hai trách nhiệm khác nhau được gọi tách biệt. Nếu gộp chúng thành “hủy tất cả”, người học dễ mang nhầm suy luận này sang hệ thống nền.

## 6. Đọc các đường khó qua checkpoint

### 6.1. Cài mới: active có trước controller của lượt trang đầu

Ca fresh có năm lệnh. Sau `consider`, active đã trỏ v1 và state v1 là activating. Bảng trang A còn null. Sau `activate`, health ok nhưng A vẫn null. `visit A` mới tạo trang giả mới được v1 điều khiển.

Nếu chỉ kiểm hàng worker cuối cùng, ta bỏ qua chính điểm cần học. Test nên dừng ở giữa đường:

```js
const w = swLife.world();
w.send(["begin", "v1"]);
w.send(["install", "v1", "ok"]);
w.send(["consider"]);
let s = w.snapshot();
console.assert(s.slots.active === "v1");
console.assert(s.workers[0].state === "activating");
console.assert(s.pages.A.controller === null);
w.send(["activate", "v1", "ok"]);
s = w.snapshot();
console.assert(s.workers[0].state === "activated");
console.assert(s.pages.A.controller === null);
```

Đây là kiểm chứng quan hệ trong lab. Nó không quan sát ready/controllerchange hoặc task queue native.

### 6.2. Cập nhật: chờ không phải treo

Ca update trả `CLIENTS` hai lần. Lần đầu cả A lẫn B còn giữ v1. Lần thứ hai A đã rời nhưng B chưa. Nếu ứng dụng chỉ hỏi “có người dùng đã đóng tab nào chưa?”, nó bỏ sót việc phải xét toàn bộ tập client liên quan trong mô hình.

Không lấy việc một người đã làm theo hướng dẫn làm bằng chứng điều kiện toàn hệ thống đã thỏa. Một thông báo tốt nói **còn trang cũ đang dùng phiên bản trước**, không trách người dùng hoặc tự đặt timer tải lại.

Lab chỉ có hai trang cố định. Không dùng nó để suy rằng mọi cửa sổ, iframe hoặc worker client thật đã được liệt kê. Danh sách đó thuộc một kiểm thử native riêng, ngoài phạm vi bài.

### 6.3. Hai ứng viên liên tiếp: thành công và thất bại khác nhau

So sánh hai ca:

- `replace-waiting`: v3 cài thành công, v2 chuyển redundant, waiting là v3.
- `late-install-fail`: v3 cài thất bại, v2 vẫn waiting, active vẫn v1.

Cả hai đều có begin v3. Khác biệt nằm ở kết quả cài, không ở việc ứng viên đã được tạo. Nếu UI đổi nhãn thành v3 ngay sau begin thì cả hai nhánh đều bị báo sai trong một phần tiến trình.

`known ID` không được tái dùng trong lab. Muốn chạy lại ca, tạo world mới. Điều này giữ lịch sử ngắn và không giả vờ một worker redundant có thể tự đi ngược về installing.

### 6.4. Cảnh báo activation: state và health cùng tồn tại

Ca warning cố ý trả `ACTIVATED_WITH_WARNING`. Nếu test chỉ chấp nhận `ACTIVATED`, nó đánh đồng một cảnh báo ứng dụng với việc không hề qua activation. Nếu UI chỉ nhìn state, nó có thể giấu cảnh báo đó.

Hợp đồng lab cần cả hai:

- state cho biết mốc vòng đời;
- health cho biết kết quả công việc mô phỏng riêng;
- controller cho biết quan hệ trang;
- không cột nào thay thế các cột còn lại.

Không nên đổi `health` thành `state: failed` trên object ServiceWorker native. Đó là field của DTO ứng dụng do ta tự định nghĩa.

### 6.5. Không đổi script không phải một lần installing mới

`unchanged` là kết quả giả định “không có ứng viên mới”. Test kiểm không sinh thêm worker và không có log updatefound. Nó không đọc hoặc so sánh script thật.

Câu hỏi thiết kế ở đây là: UI có chịu được một lượt kiểm tra hợp lệ nhưng không có bản cập nhật không? Nếu mỗi lần người dùng nhấn kiểm tra đều tăng một số phiên bản hoặc hiện “đang cài”, giao diện đang tự tạo câu chuyện mà nguồn chưa cung cấp.

### 6.6. Lệnh cũ phải biết mình đã hết quyền

Trong ca stale, callback giả cho install v1 đến khi v2 đang installing. `install` so ID với slot hiện tại trước khi sửa. Không khớp thì trả STALE.

Bảo vệ này không phải xác thực người dùng; ID cố định trong RAM không bảo mật gì. Nó là cổng quyền sở hữu nội bộ để một kết quả cũ không sửa lượt mới.

Tương tự, generation của view không ngăn worker native chạy. Nó chỉ ngăn một callback quan sát đã hết phạm vi cập nhật bảng UI hiện tại. Giữ đúng mức lời hứa giúp ta thiết kế cleanup thay vì tưởng mình đã hủy được mọi việc phía sau.

## 7. Quan sát event mà không chỉ chờ event

Các tên `updatefound`, `statechange`, `controllerchange` gợi ba đối tượng quan sát khác nhau. UI cần đọc snapshot lúc bắt đầu theo dõi rồi mới dùng thông báo để đọc lại. Chỉ gắn listener và chờ có thể bỏ qua tình huống worker đã ở waiting trước khi màn hình được mở.

Lab không phát EventTarget native. Nó có `subscribe`, gọi ngay một snapshot rồi gửi snapshot sau mỗi lệnh. Những dòng log `state:...` là nhật ký của model, không phải bản ghi event loop của browser.

### 7.1. Snapshot đầu tiên quan trọng ngang sự kiện sau đó

Một view kết nối muộn không được hiện trống chỉ vì chưa có lệnh mới. Bản đọc ban đầu giúp nó hiển thị waiting đang tồn tại.

```js
const w = swLife.world("old-one");
w.send(["begin", "v2"]);
w.send(["install", "v2", "ok"]);
let first = null;
const off = w.subscribe(snapshot => { if (first === null) first = snapshot; });
console.assert(first.slots.waiting === "v2");
console.assert(first.slots.active === "v1");
off();
console.assert(w.listenerCount() === 0);
```

Nếu người học thay subscribe bằng một bus không gửi giá trị ban đầu, phải thêm bước đọc riêng. Không lấy hành vi tiện lợi của model làm bảo đảm listener native sẽ “phát lại lịch sử”.

### 7.2. Kết quả đọc phải là dữ liệu, không phải tay cầm sửa world

`snapshot()` tạo các object mới cho slot, worker, page và log. Người nhận sửa bản đọc không được làm vòng đời đổi theo.

Demo dùng JSON để hiển thị và so sánh các snapshot DTO thuần dữ liệu. Đây không phải khẳng định JSON sao chép được ServiceWorker, registration hoặc một graph bất kỳ. Snapshot của world được dựng bằng các trường cụ thể, không tuần tự hóa native handle.

Tách bản đọc cũng giúp test minh bạch: nếu muốn tác động world phải gửi lệnh hợp lệ, không chọc vào `snapshot.slots.active` rồi gọi đó là kích hoạt.

### 7.3. Observer lỗi không được đảo kết quả chuyển trạng thái

Trong lab, state được đổi và kiểm invariant trước khi gọi observer. Callback observer ném lỗi được đếm ở `observerErrors`, không đổi một kết quả INSTALLING thành INSTALL_FAILED.

Đổi lại, callback render có lỗi có thể không vẽ được snapshot mới. Đó là lỗi view cần ghi nhận riêng. Không xóa bằng chứng chuyển trạng thái chỉ vì màn hình không vẽ được.

Cũng không diễn giải try/catch này là cách nền tảng xử lý mọi lỗi event native. Nó chỉ là hợp đồng của bus do ta viết cho lab. [Đối chiếu mô hình listener và event của DOM](https://dom.spec.whatwg.org/#events).

## 8. Kiểm thử đúng điều muốn khẳng định

### 8.1. Chạy bộ công bố từ bản đã lưu

Sau khi chạy script lõi của HTML trong môi trường JavaScript có `globalThis`, gọi:

```js
const result = swLife.runPublished();
console.assert(result.result === "PASS");
console.assert(result.scenarios === 10);
console.log(result);
```

Bộ kiểm tra chạy mỗi preset bằng world mới, kiểm invariant sau mỗi lệnh, rồi kiểm các đầu ra đặc biệt. Nó cũng kiểm snapshot, unsubscribe, đổi nguồn view, lỗi observer, lệnh sai và world đã dispose.

Con số assertions là số phép kiểm của mã, không phải điểm chất lượng hay tỷ lệ phủ của Service Worker native. Một thay đổi làm số assertion tăng mà bỏ checkpoint quan trọng vẫn có thể làm bài yếu đi.

### 8.2. Ma trận kiểm chứng

| Câu hỏi | Fixture/checkpoint | Dữ kiện cần đối chiếu |
| --- | --- | --- |
| Active có đồng nghĩa activated? | fresh sau consider | active v1 nhưng worker activating |
| Kích hoạt có claim trang đầu? | fresh trước visit | A.controller null |
| Một trang rời đã đủ? | update sau leave A | còn B nên CLIENTS |
| Không có client đã đủ? | pending trước drain | EVENTS |
| Cài lỗi có làm hỏng bản cũ? | install-fail | active/controller v1 giữ nguyên |
| Cài lỗi có thay waiting trước? | late-install-fail | waiting v2, v3 redundant |
| Waiting mới có cùng ID bản cũ? | replace-waiting | v2 redundant, v3 waiting |
| Cảnh báo activation có rollback? | warning | activated + warning, không dựng bản cũ |
| View cũ còn vẽ? | handoff A→B | số paint không tăng khi A đổi |
| Snapshot có sửa ngược được? | mutate snapshot | world và invariant không đổi |
| Lệnh sai có làm tăng revision? | pending 2 | ném lỗi, snapshot byte-equivalent |
| Reset có xóa native registration? | đọc mã demo | không có cổng native nào |

“Byte-equivalent snapshot” ở hàng lệnh sai là chuỗi JSON của DTO trong lab, không phải so byte nội bộ browser.

### 8.3. Kiểm chứng được và chưa được

Có thể kiểm trong Node: trạng thái Map/DTO, điều kiện chuyển của lab, giới hạn bộ nhớ logic, listener cleanup, lỗi observer, kết quả các lời giải. Có thể kiểm bằng DOM shim: các nút gọi đúng lệnh, bảng dùng textContent, reset không để listener cũ vẽ lại.

Không được suy từ đó rằng đã kiểm:

- tải/parse/evaluate script Service Worker thật;
- install/activate event, lifetime promise hay task ordering native;
- controllerchange/ready native;
- nhiều tab, điều hướng, đóng tab và khôi phục phiên thật;
- secure context, scope matching hoặc policy trình duyệt;
- cache, mạng, offline, quota hay persistence;
- crash/termination, hiệu năng, render CSS, bàn phím hoặc trình đọc màn hình.

Tài liệu chuẩn được đối chiếu để giải thích khái niệm; kiểm thử native đòi hỏi môi trường và bộ ca khác. Bài không chạy chúng.

### 8.4. Không kiểm vòng đời bằng sleep tùy ý

Một test “đợi 2 giây rồi state phải activated” đang trộn lịch môi trường với điều cần chứng minh. Lab tránh timer để người học đối chiếu nhân quả từng lệnh.

Khi đọc test native của hệ thống riêng, hãy tìm tín hiệu đúng đối tượng và kết cục cần chờ, thay vì tăng timeout đến khi hết đỏ. Bài không đưa mã thao tác native; mục tiêu là học cách đánh giá bằng chứng.

### 8.5. Bằng chứng kiểm thử bản đã lưu

Mã được trích từ chính khối HTML của bài và chạy trên **Node v24.24.0**, không gọi API Service Worker thật:

- Bộ công bố trả **84 assertions / 10 scenarios PASS**.
- **82 assertions logic/biên bổ sung PASS**: dữ liệu sai không sửa snapshot, kết quả cũ, waiting giữ lại, controller từng lượt, hai cổng chờ, snapshot tách rời, listener cap, cleanup, log hữu hạn và observer lỗi.
- **24 assertions DOM/event-shim PASS**: chọn ca, chạy từng bước, reset, bảng không giữ hàng cũ, kiểm tra lõi không sửa world UI và gỡ bốn listener khi dispose.
- Hai script HTML và tám khối JavaScript compile PASS; cả tám khối JavaScript thực thi PASS với console.assert ném lỗi nếu sai, gồm toàn bộ năm lời giải.
- Bẫy truy cập native navigator/cache/IndexedDB và primitive mạng trong môi trường test ghi nhận **0 lần truy cập**.

DOM shim chỉ cung cấp node, textContent và callback cho nút; nó không có layout, focus, accessibility tree hay vòng đời Service Worker. Kết quả trên không thay các mục native NOT_TESTED đã liệt kê. Tài liệu chuẩn được đối chiếu độc lập với fixture; số assertion không biến lịch đồng bộ của lab thành lịch trình duyệt.

### 8.6. Kiểm tra độc lập ở lượt hoàn thiện

Lượt đọc lại toàn bài giữ nguyên mười khối fenced, gồm HTML hoàn chỉnh, tám ví dụ JavaScript và sơ đồ. Trích lại mã từ Markdown trên **Node v24.24.0** cho kết quả:

- Bộ công bố: **84 assertions / 10 scenarios PASS**.
- Bộ độc lập: **278 assertions core/biên PASS**, gồm checkpoint trung gian, hai cổng chờ, kết quả cũ, waiting được giữ khi cài lỗi, snapshot tách rời, dữ liệu sai không đổi revision, log/listener hữu hạn và cleanup.
- DOM/event shim: **142 assertions PASS**, chạy đủ mười preset theo từng bước, đối chiếu snapshot với world riêng, reset, giới hạn bước cuối, kiểm tra lõi tách khỏi UI, guard thiếu node và gỡ listener.
- **10 đơn vị script compile PASS**; tám ví dụ và năm lời giải bên trong thực thi PASS với **28 console.assert** được chuyển thành lỗi khi sai.
- Bẫy network, timer, navigator, cache và storage: **0 lần truy cập**. Không tạo registration hoặc điều hướng thật.

Đối chiếu độc lập [W3C Service Workers: Install, Activate và Try Activate](https://w3c.github.io/ServiceWorker/) xác nhận: cài lỗi không thay waiting trước; active có thể đang activating; đường kích hoạt bình thường xét cả client và pending events. Công việc kích hoạt không được hiểu thành transaction có rollback. Đây là đối chiếu tài liệu, không phải phép chạy vòng đời native.

Kết quả chỉ chứng minh hợp đồng RAM và callback của shim. **Native Service Worker, network/offline, nhiều tab, task ordering, CSS/layout, bàn phím, công nghệ hỗ trợ và hiệu năng: NOT_TESTED.** Chính sách single-flight, lịch từng nút và controller của lab vẫn là các giản lược đã nêu, không trở thành cam kết về mọi checkpoint của trình duyệt.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc lựa chọn sai | Nguyên nhân và hệ quả | Cách sửa trong hợp đồng bài |
| --- | --- | --- |
| Đặt state là waiting | Trộn tên slot với enum worker | Giữ `slots.waiting` riêng, worker ở installed |
| Thấy active là báo activated | Trộn vai trò với mốc hoàn tất | Đọc đúng worker.state, kiểm fresh sau consider |
| Installed là đổi nhãn controller | Bỏ qua quan hệ từng trang | Giữ bảng pages riêng; ca update A/B vẫn v1 |
| Cài v2 lỗi làm UI nói v1 lỗi | Gộp ứng viên và bản đang phục vụ | Báo ứng viên INSTALL_FAILED, giữ active v1 |
| Rời A là tự cho v2 kích hoạt | Chỉ xét một client thuận tiện | Xét toàn bộ A/B của fixture và cờ pending |
| Hết client là bỏ qua EVENTS | Trộn người dùng với công việc đang chờ | Chạy ca pending, nhả đúng cờ trước xét lại |
| Activation warning là dựng v1 lại | Tưởng activation là transaction rollback | Giữ activated và health warning; không tự hứa phục hồi |
| Listener v2 được coi là listener v3 | Bỏ mất identity khi thay waiting | Theo dõi object/ID đúng và đọc lại slot |
| View mở muộn hiện trống | Chỉ chờ thông báo tương lai | Đọc snapshot ban đầu rồi theo dõi |
| Reset rồi world cũ còn vẽ | Không gỡ liên kết, thiếu generation | Handoff/dispose idempotent, kiểm paints |
| Render lỗi bị báo thành install lỗi | Gộp lỗi observer và lifecycle | Tách observerErrors khỏi kết quả lệnh |
| Dùng demo để hứa native/offline hoạt động | Nhầm model test với browser evidence | Ghi ranh giới NOT_TESTED, chỉ kết luận đúng cổng đã chạy |

## Bài thực hành

Mỗi bài tạo world riêng, chỉ dùng ID và preset có sẵn. Không đăng ký Service Worker thật, không mở mạng, không thêm dữ liệu tài khoản hoặc tăng số worker/trang để thử tải. Hãy dự đoán trước rồi mới mở đáp án.

### Bài 1. Cùng active, khác quyền kết luận

Viết `freshCheckpoints()` trả ba nhãn cho A ở các thời điểm: sau consider, sau activate, sau visit A. Nhãn gồm state active và controller A. Thêm assertion để chứng minh active có thể activating, và việc kết thúc activation không tự gắn controller trong lab.

<details>
<summary>Mở đáp án Bài 1</summary>

```js
function freshCheckpoints() {
  const w = swLife.world();
  const read = () => {
    const s = w.snapshot();
    const active = s.workers.find(r => r.id === s.slots.active);
    return { state: active?.state ?? null, controller: s.pages.A.controller };
  };
  w.send(["begin", "v1"]);
  w.send(["install", "v1", "ok"]);
  w.send(["consider"]);
  const a = read();
  w.send(["activate", "v1", "ok"]);
  const b = read();
  w.send(["visit", "A"]);
  const c = read();
  console.assert(a.state === "activating" && a.controller === null);
  console.assert(b.state === "activated" && b.controller === null);
  console.assert(c.state === "activated" && c.controller === "v1");
  return [a, b, c];
}
freshCheckpoints();
```

Kết quả không chỉ gồm phiên bản cuối. Hai checkpoint đầu là bằng chứng của điều rất dễ bị che bởi một nhãn “sẵn sàng”. `visit` vẫn là thao tác mô hình, không điều hướng browser.

</details>

### Bài 2. Hai cửa chờ độc lập

Từ `old-two`, cài v2 thành công. Cho A rời, kiểm còn CLIENTS. Cho B rời nhưng giữ pending1, kiểm EVENTS. Nhả pending rồi xét lại, kiểm ACTIVATING. Viết hàm trả các code đó mà không sửa snapshot trực tiếp.

<details>
<summary>Mở đáp án Bài 2</summary>

```js
function twoGates() {
  const w = swLife.world("old-two");
  w.send(["begin", "v2"]);
  w.send(["install", "v2", "ok"]);
  w.send(["leave", "A"]);
  const clients = w.send(["consider"]).code;
  w.send(["leave", "B"]);
  w.send(["pending", 1]);
  const events = w.send(["consider"]).code;
  w.send(["pending", 0]);
  const next = w.send(["consider"]).code;
  console.assert(clients === "CLIENTS");
  console.assert(events === "EVENTS");
  console.assert(next === "ACTIVATING");
  console.assert(w.snapshot().slots.active === "v2");
  return [clients, events, next];
}
twoGates();
```

Cả hai lần chờ giữ waiting. Việc một điều kiện vừa được gỡ không chứng minh điều kiện khác đã được gỡ. Đây là lý do nên báo nguyên nhân đúng dữ kiện thay vì một câu “hãy thử lại”.

</details>

### Bài 3. Không đổi waiting khi ứng viên tiếp theo thất bại

Tạo `old-one`, cài v2 thành công, rồi để v3 cài thất bại. Trả snapshot rút gọn gồm waiting, active, controller A và state v3. Thêm assertion giữ nguyên v2/v1.

<details>
<summary>Mở đáp án Bài 3</summary>

```js
function failedReplacement() {
  const w = swLife.world("old-one");
  for (const command of [["begin", "v2"], ["install", "v2", "ok"], ["begin", "v3"], ["install", "v3", "fail"]]) {
    w.send(command);
  }
  const s = w.snapshot();
  const result = {
    waiting: s.slots.waiting,
    active: s.slots.active,
    controller: s.pages.A.controller,
    v3: s.workers.find(r => r.id === "v3").state
  };
  console.assert(result.waiting === "v2");
  console.assert(result.active === "v1" && result.controller === "v1");
  console.assert(result.v3 === "redundant");
  return result;
}
failedReplacement();
```

Kết quả ứng viên v3 không phải kết quả toàn registration. Một waiting cũ vẫn có giá trị trong mô hình. Không thể kết luận giao diện phải xóa mọi nhãn bản mới chỉ vì một lượt cài mới hơn thất bại.

</details>

### Bài 4. View cũ không được vẽ vào nguồn mới

Viết `handoffCheck()` dùng createView. Gắn A, chuyển B, gửi một lệnh vào A rồi kiểm số paint không tăng. Dispose view hai lần, gửi lệnh vào B rồi kiểm không tăng nữa. Không dispose world A trước phép kiểm đầu, vì như vậy có thể che lỗi unsubscribe.

<details>
<summary>Mở đáp án Bài 4</summary>

```js
function handoffCheck() {
  const a = swLife.world(), b = swLife.world();
  const paints = [];
  const view = swLife.createView(s => paints.push(s.revision));
  view.attach(a);
  view.attach(b);
  const count = paints.length;
  console.assert(count === 2);
  console.assert(a.listenerCount() === 0 && b.listenerCount() === 1);
  a.send(["begin", "v1"]);
  console.assert(paints.length === count);
  view.dispose();
  view.dispose();
  b.send(["begin", "v1"]);
  console.assert(paints.length === count);
  console.assert(b.listenerCount() === 0);
  return { paints: paints.length, a: a.snapshot().slots.installing, b: b.snapshot().slots.installing };
}
handoffCheck();
```

Cả world A và B vẫn thay đổi được. Điều bị thu hồi là quyền cập nhật view, không phải khả năng tiến triển của đối tượng được quan sát. Đây cũng là lý do không gọi cleanup là “đã hủy mọi việc”.

</details>

### Bài 5. Cảnh báo không phải rollback

Từ `old-idle`, cài v2, xét activation và kết thúc với warning. Viết `activationWarning()` trả state v1/v2, health v2 và active ID. Chứng minh bản cũ không tự trở lại active. Sau đó mô tả một thông báo UI trung thực cho kết quả này.

<details>
<summary>Mở đáp án Bài 5</summary>

```js
function activationWarning() {
  const w = swLife.world("old-idle");
  for (const c of [["begin", "v2"], ["install", "v2", "ok"], ["consider"], ["activate", "v2", "warning"]]) {
    w.send(c);
  }
  const s = w.snapshot();
  const v1 = s.workers.find(r => r.id === "v1");
  const v2 = s.workers.find(r => r.id === "v2");
  console.assert(s.slots.active === "v2");
  console.assert(v1.state === "redundant");
  console.assert(v2.state === "activated" && v2.health === "warning");
  return { old: v1.state, current: v2.state, health: v2.health, active: s.slots.active };
}
activationWarning();
```

Một nhãn phù hợp: **Phiên bản v2 đã qua bước kích hoạt của mô hình; công việc ứng dụng còn cảnh báo.** Không dùng **đã quay về v1**, **mọi tài nguyên đã sẵn sàng** hoặc **đã offline hoàn toàn**, vì không có dữ kiện đó trong fixture.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao `waiting` xuất hiện trong registration nhưng worker tương ứng có state installed?
2. Vì sao active khác null vẫn chưa đủ để hiện activated?
3. Sau cài v2 thất bại, cần kiểm gì trước khi nói ứng dụng cũ cũng thất bại?
4. Trong lab, vì sao rời A chưa chắc cho v2 bước sang activating?
5. Dispose view có nghĩa world hoặc Service Worker native đã bị hủy không?
6. Vì sao activated và health warning không mâu thuẫn nhau?

<details>
<summary>Mở đáp án tự kiểm tra</summary>

1. Waiting mô tả vị trí của worker trong registration. Installed mô tả state của chính worker đó. Hai trục trả lời hai câu hỏi khác nhau, không thay tên lẫn nhau.
2. Active slot có thể giữ một worker đang activating. Cần xem state của đúng object, rồi vẫn tách kết quả nghiệp vụ khỏi mốc nền tảng.
3. Kiểm danh tính và trạng thái của active cũ, controller từng trang và kết quả riêng của ứng viên. Thất bại cài mới không phải bằng chứng mọi thứ đang phục vụ đã hỏng.
4. B có thể còn được v1 điều khiển; hoặc sau khi cả hai rời, cờ công việc cũ vẫn đang giữ. Mỗi điều kiện cần một kiểm tra riêng.
5. Không. View chỉ gỡ subscription và quyền render. World RAM có dispose riêng; cả hai không thao tác registration native.
6. State là mốc vòng đời, health là kết quả công việc ứng dụng do lab đặt. Cảnh báo không tự thay state và không dựng lại phiên bản đã bị thay.

</details>

## Checklist trước khi xuất bản

- [ ] Giữ ID worker riêng với tên slot và mã kết quả lệnh.
- [ ] Dự đoán được active v1/waiting v2/controller v1 cùng tồn tại ở ca update.
- [ ] Có checkpoint active đang activating, không chỉ chụp trạng thái cuối.
- [ ] Không tự đổi controller A ở ca fresh trước visit của mô hình.
- [ ] Kiểm cả CLIENTS và EVENTS, không dùng một điều kiện thay cho điều kiện kia.
- [ ] Giữ active và waiting trước đó khi ứng viên tiếp theo cài thất bại theo fixture.
- [ ] Phân biệt cảnh báo activation với install failure và rollback.
- [ ] Đọc snapshot ban đầu khi view bắt đầu theo dõi.
- [ ] Gỡ subscription idempotent và không để nguồn cũ render vào view mới.
- [ ] Observer lỗi không đổi kết quả chuyển trạng thái đã hoàn tất trong model.
- [ ] Không dùng sleep, tải lại tự động hay ép chuyển quyền để làm đẹp kết quả.
- [ ] Ghi rõ mô hình RAM/Node/shim không kiểm native lifecycle, network, tab, keyboard hoặc AT.

## Tổng kết

Vòng đời Service Worker dễ đọc hơn khi ta đặt ba bản đồ cạnh nhau: state của worker, slot của registration và controller của trang. Phần khó không phải nhớ một dãy tên, mà là giữ được danh tính và điều kiện chuyển trong lúc các phiên bản chồng lấp.

Lab cố ý để installed chờ, active còn activating, cài mới thất bại mà bản cũ vẫn dùng được, và activated đi cùng cảnh báo riêng. Một giao diện trung thực không ép mọi câu chuyện về một nhãn xanh.

Hãy mang các bất biến và cách đặt checkpoint sang việc đọc hệ thống thật. Không mang các nút lệnh, lịch đồng bộ hoặc cờ RAM sang làm lời giải thích cho scheduler native.

## Tài liệu tham khảo

Các nguồn chính thức được đối chiếu ngày **17/12/2026**. Phần giải thích là diễn giải; fixture, lệnh, giới hạn, snapshot và phép kiểm trong bài là thiết kế riêng, không phải bản sao thuật toán browser. Editor’s Draft có thể đổi và có chi tiết chưa được mọi engine triển khai.

1. [W3C Service Workers: Install, Activate, Try Activate và cập nhật state](https://w3c.github.io/ServiceWorker/#installation-algorithm): nguồn chuẩn cho các ranh giới vòng đời; đọc cùng phần thuật toán Activate và state.
2. [MDN: ServiceWorker.state](https://developer.mozilla.org/en-US/docs/Web/API/ServiceWorker/state): tra tên state và ý nghĩa quan sát ở API.
3. [MDN: ServiceWorkerRegistration.active](https://developer.mozilla.org/en-US/docs/Web/API/ServiceWorkerRegistration/active): active có thể đang activating hoặc activated.
4. [MDN: ServiceWorkerContainer.controller](https://developer.mozilla.org/en-US/docs/Web/API/ServiceWorkerContainer/controller): quan hệ điều khiển gắn với trang.
5. [web.dev: The service worker lifecycle](https://web.dev/articles/service-worker-lifecycle): cách giải thích vòng đời và tính nhất quán của client trong đường bình thường; không chạy các ví dụ native của trang này trong lab.
6. [WHATWG DOM: Events](https://dom.spec.whatwg.org/#events): đối chiếu thuật ngữ listener/event; subscribe của lab không phải bộ phát event native.
7. [W3C Service Workers: lifetime](https://w3c.github.io/ServiceWorker/#service-worker-lifetime): tách state nền tảng khỏi việc một tiến trình JavaScript luôn chạy.
