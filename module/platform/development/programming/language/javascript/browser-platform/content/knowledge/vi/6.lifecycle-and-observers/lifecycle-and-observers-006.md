# Phản hồi thay đổi hiển thị trang bằng Page Visibility API

> **Trọng tâm bài học:** Dùng trạng thái hiển thị của tài liệu để dừng và tiếp tục công việc cập nhật giao diện theo một chính sách rõ ràng. **Nguyên tắc cốt lõi:** Visibility chỉ là một đầu vào; quyền nhận kết quả phải đồng thời tôn trọng ý định người dùng, vòng đời thành phần và tính hợp lệ của lượt bất đồng bộ.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Đọc trạng thái hiển thị ban đầu và xử lý `visibilitychange` tại `document`.
- Phân biệt visibility, focus, việc ẩn phần tử bằng CSS và tín hiệu giao nhau của một phần tử.
- Thiết kế điều kiện chạy mà không ghi đè lựa chọn tạm dừng của người dùng.
- Điều phối polling tuần tự, thu hồi tài nguyên và loại bỏ kết quả lỗi thời sau `await`.
- Kiểm chứng các nhánh chuyển tab nhanh, lỗi tải, loader không tuân thủ hủy và tháo thành phần.
- Chọn chính sách lưu nháp hoặc báo cáo nhỏ mà không nhầm tín hiệu visibility với cam kết lưu thành công.

## 1. Bài toán: trang còn mở không có nghĩa người dùng đang xem

Một bảng tổng hợp trong ứng dụng JavaScript trình duyệt có thể làm mới số liệu mỗi vài giây. Người dùng chuyển sang tab khác trong mười phút, rồi quay lại. Nếu vòng lặp cứ tiếp tục gửi yêu cầu và dựng lại DOM, ứng dụng làm nhiều việc mà người dùng không thấy. Ngược lại, nếu chỉ dừng vòng lặp mà không khởi động lại đúng cách, họ quay về một màn hình đã cũ.

Page Visibility API cung cấp tín hiệu ở cấp **tài liệu** để ứng dụng lựa chọn công việc thích hợp. Trong bài này, chính sách của bảng tổng hợp là:

- Khi trang hiển thị và người dùng cho phép: lấy một bản dữ liệu, rồi chờ trước lần lấy tiếp theo.
- Khi trang bị ẩn: hủy lịch chờ, yêu cầu hủy lần đọc đang chạy và không nhận kết quả cũ vào giao diện.
- Khi trang hiển thị trở lại: đọc bản mới ngay, không chạy bù tất cả lượt đã bỏ qua.
- Nếu người dùng đã bấm tạm dừng: việc chuyển tab rồi quay lại không được tự ý bật lại.
- Khi thành phần bị tháo khỏi ứng dụng: giải phóng listener và công việc do nó sở hữu.

Đây là **chính sách ứng dụng**, không phải mọi công việc của mọi trang đều phải dừng khi ẩn. Một trình phát nhạc mà người dùng chủ động bật có nhu cầu khác với biểu đồ chỉ phục vụ việc nhìn màn hình. Điều cần học là tách tín hiệu của trình duyệt khỏi quyết định của sản phẩm.

**Kiến thức cần có:** DOM, listener sự kiện, Promise/`async`–`await`, `setTimeout`, `AbortController`. Ví dụ chính dùng JavaScript thuần, không cần framework, tài khoản hay dịch vụ bên ngoài.

## 2. Hợp đồng API cần nắm đúng

### 2.1. Hai thuộc tính và một sự kiện

| Thành phần | Cách dùng |
|---|---|
| `document.visibilityState` | Đọc trạng thái `"visible"` hoặc `"hidden"` |
| `document.hidden` | Cách đọc dạng Boolean: `true` khi trạng thái là `"hidden"` |
| `visibilitychange` | Nghe tại `document`, rồi đọc lại thuộc tính trạng thái |

Thuộc tính chỉ đọc; ứng dụng không gán `document.hidden = true` để chuyển tab. Sự kiện thông báo thay đổi chứ không mang một trường `event.visibilityState` cho bạn sử dụng. Hợp đồng hiện hành được định nghĩa trong [HTML Standard: Page visibility](https://html.spec.whatwg.org/multipage/interaction.html#page-visibility).

```js
function reportVisibility() {
  console.log(document.visibilityState);
}

document.addEventListener("visibilitychange", reportVisibility);
reportVisibility(); // Khởi tạo bằng trạng thái hiện tại.
```

Đăng ký listener **không thay thế** bước khởi tạo. Trang có thể đã nằm ở nền khi mã bắt đầu chạy. Nếu chỉ đợi sự kiện đầu tiên, bạn có thể khởi động polling không đúng trạng thái hoặc chưa bao giờ hiển thị trạng thái ban đầu.

`visible` không chứng minh con người đang đọc hay chú ý. Đây là tín hiệu do trình duyệt cung cấp, không phải phép đo ánh mắt, mức độ tham gia hay việc đã đọc nội dung. Không dùng nó làm bằng chứng chấm điểm học tập hoặc xử phạt người dùng.

### 2.2. Những câu hỏi khác nhau cần những tín hiệu khác nhau

| Bạn cần biết điều gì? | Tín hiệu thích hợp | Không nên suy ra |
|---|---|---|
| Tài liệu đang được trình duyệt xem là hiển thị hay ẩn? | Page Visibility API | Người dùng đã đọc bài |
| Cửa sổ/tài liệu có focus đầu vào? | `focus`, `blur`, `document.hasFocus()` | Mất focus đồng nghĩa bị ẩn |
| Một thẻ sản phẩm có giao với vùng quan sát? | `IntersectionObserver` | Cả trang đang ở tab tiền cảnh |
| Một phần tử bị ẩn bởi CSS? | Trạng thái giao diện và CSS của phần tử | `document.hidden` đổi theo nó |
| DOM đã sẵn sàng để truy vấn? | Thời điểm chạy script, `DOMContentLoaded` khi cần | Trang đang được người dùng xem |

Bạn có thể nhìn một cửa sổ trình duyệt nhưng đang nhập ở cửa sổ khác. Hộp công cụ phát triển cũng có thể lấy focus. Vì vậy, đừng thay `visibilitychange` bằng cặp `window.blur`/`window.focus` cho chính sách “dừng cập nhật khi chuyển tab”. Phân biệt focus và visibility được giải thích bằng mô hình trạng thái trong [Chrome: Page Lifecycle API](https://developer.chrome.com/docs/web-platform/page-lifecycle-api).

Một `div` có `display: none` không làm tài liệu bị ẩn ở cấp API này. Tương tự, với nội dung nhúng, đừng coi việc CSS của trang cha che một `iframe` là cơ chế tự động quản lý tài nguyên bên trong. Hãy có hợp đồng rõ ràng giữa thành phần và chủ sở hữu của nó.

## 3. Thiết kế một bộ điều phối trước khi viết vòng lặp

### 3.1. Hai loại “dừng” khác nhau

Ta cần giữ riêng:

```text
ý định của người dùng: cho phép / tạm dừng
trạng thái tài liệu:    visible / hidden
vòng đời thành phần:    đang gắn / đã tháo
```

Điều kiện được chạy là giao của ba điều kiện:

```text
được_chạy = chưa_tháo && người_dùng_cho_phép && tài_liệu_hiển_thị
```

Không đặt `enabled = true` mỗi lần trang trở lại `visible`. Làm vậy sẽ ghi đè nút tạm dừng của người dùng. Trạng thái “hidden” chỉ tạm ngăn thực thi, không sửa lựa chọn của họ.

### 3.2. Tài nguyên nào thuộc về bộ điều phối?

Ví dụ sẽ sở hữu một listener, tối đa một timer chờ lượt kế tiếp và một yêu cầu **hiện hành**. Mỗi lần điều kiện thay đổi, bộ điều phối tăng `generation`, hủy timer, yêu cầu hủy tác vụ cũ và tính lại việc cần làm.

```mermaid
flowchart TD
  A["Khởi tạo hoặc đổi visibility / ý định người dùng"] --> B["Tăng generation, xóa timer, abort lượt cũ"]
  B --> C{"Chưa tháo, được phép và visible?"}
  C -->|Không| D["Báo hidden / paused / disposed; không đọc"]
  C -->|Có| E["Bắt đầu một lượt đọc thuộc generation hiện tại"]
  E --> F["Lượt đọc thành công hoặc thất bại"]
  F --> G{"Generation, signal và điều kiện chạy còn hợp lệ?"}
  G -->|Không| H["Bỏ kết quả; không tạo lịch từ lượt cũ"]
  G -->|Có| I["Nhận dữ liệu hoặc báo lỗi; giữ dữ liệu cũ khi lỗi"]
  I --> J["Đặt duy nhất một timeout sau khoảng nghỉ"]
  J --> E
```

Sơ đồ mô tả chính sách của poller trong bài, không phải toàn bộ máy trạng thái của trình duyệt. Nếu trạng thái đổi khi E đang chờ, nhánh A–B thu hồi quyền của lượt đó; lần hoàn thành muộn sẽ đi G–H thay vì ghi vào view.

Tại sao vừa `abort()` vừa kiểm tra `generation`?

- `abort()` chuyển mong muốn hủy đến công việc có hỗ trợ `AbortSignal`.
- `generation` kiểm soát **quyền ghi kết quả** của một lần chạy.
- Một hàm tải do bạn viết có thể không tuân thủ signal; một bước xử lý khác có thể hoàn thành muộn. Kết quả đó không được ghi đè dữ liệu của lượt mới.

`AbortController` là giao thức phối hợp, không phải nút quay ngược mọi tác dụng. Với Fetch, việc abort tác động đến Promise/luồng đọc theo thời điểm tương ứng; nó không thu hồi một thay đổi mà máy chủ đã thực hiện. Vì thế chỉ áp dụng chính sách hủy này cho yêu cầu đọc thích hợp, không tự động hủy rồi gửi lại thao tác đặt hàng hay lưu quan trọng. Xem [Fetch Standard: Fetch methods](https://fetch.spec.whatwg.org/#fetch-method).

### 3.3. Vì sao không dùng `setInterval(async () => …)`?

```js
// Không phù hợp với mục tiêu tuần tự trong bài.
setInterval(async () => {
  await refreshMetrics();
}, 5000);
```

Timer không chờ Promise của callback trước kết thúc. Nếu một lần đọc lâu hơn khoảng cách giữa các lượt, nhiều lần đọc có thể cùng tồn tại. Chuyển tab nhiều lần rồi tạo thêm interval lại càng khó quản lý.

Ta chọn **đọc xong mới đặt timeout kế tiếp**. `5000` trong thiết kế này là khoảng nghỉ sau khi lần đọc kết thúc, không phải cam kết gửi chính xác một yêu cầu mỗi năm giây. Bản thân timer cũng không bảo đảm chạy đúng lịch khi hệ thống bận; xem [HTML Standard: Timers](https://html.spec.whatwg.org/multipage/timers-and-user-prompts.html#timers).

Ứng dụng không có nghĩa vụ trả “nợ” những lượt polling đã bỏ qua. Với bảng tổng hợp, một bản dữ liệu mới khi quay lại hữu ích hơn hàng chục yêu cầu chạy dồn. Với nghiệp vụ cần lịch sử đầy đủ, máy chủ phải lưu lịch sử; timer của tab không phải nguồn sự thật.

## 4. Ví dụ hoàn chỉnh: bảng tổng hợp chỉ làm mới khi thích hợp

### 4.1. Phạm vi và cách chạy

Tạo hai tệp `index.html` và `app.js` trong cùng thư mục. Mở `index.html` bằng trình duyệt có `AbortController`. Mã dùng script thường với `defer`, không dùng import hay Fetch trong bản chạy thử nên có thể mở trực tiếp. Bạn cũng có thể phục vụ thư mục bằng máy chủ HTTP phát triển đang có.

Nguồn dữ liệu là **mô phỏng cục bộ**: chờ 900 ms, trả bản số liệu nhỏ và cố ý báo lỗi ở mỗi lượt có mã chia hết cho năm. Đây không phải phép đo mạng, không gọi API thật, không thu thập thông tin người dùng. Sự mô phỏng giúp tập trung vào vòng đời của tác vụ. Phần sau chỉ rõ điểm thay bằng Fetch.

**Dữ kiện đầu vào:** Một phiên tải mới có `demoSequence = 0`, `received = 0`, người dùng cho phép tự làm mới; trạng thái tài liệu được đọc tại thời điểm tạo poller. Khoảng nghỉ là 5000 ms sau mỗi lượt hợp lệ kết thúc. Hai nút chỉ thay lựa chọn tạm dừng hoặc kết thúc thành phần, không thay trạng thái hiển thị của trình duyệt.

**Sản phẩm đầu ra cần đối chiếu:**

| Ca độc lập, bắt đầu từ lần tải trang mới | Đầu ra của bản demo |
|---|---|
| Trang visible; để lượt 1 kết thúc, không thao tác khác | `received` là `1`, mã lượt là `1`, số tài liệu là `21`; thời gian là lúc mẫu được tạo |
| Trang khởi tạo hidden | Chưa đọc dữ liệu; các ô dữ liệu giữ giá trị ban đầu cho đến khi được phép chạy |
| Lượt 5 báo lỗi sau bốn lượt thành công liên tục | `received` vẫn là `4`; mã lượt `4`, số tài liệu `24` và thời gian thành công cũ được giữ; có trạng thái lỗi và lịch thử tiếp |
| Bấm gỡ khi đang đợi hoặc đang đọc | Hai nút bị vô hiệu hóa; không còn lịch tự đọc hoặc quyền nhận kết quả từ lượt bị thu hồi |

Các dòng là ca riêng, không cộng dồn thao tác giữa chúng. Nếu chuyển tab hoặc hủy giữa chừng, mã lượt có thể tăng mà `received` không tăng: mã lượt đếm lần gọi loader, còn `received` đếm kết quả thực sự được chấp nhận.

### 4.2. `index.html`

```html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Bảng tổng hợp theo trạng thái hiển thị</title>
    <style>
      body {
        max-width: 48rem;
        margin: 2rem auto;
        padding: 0 1rem;
        font: 1rem/1.6 system-ui, sans-serif;
      }
      button { padding: .55rem .8rem; margin: .25rem .5rem .25rem 0; }
      dt { font-weight: 600; }
      dd { margin: 0 0 .65rem; }
      #state { min-height: 3rem; }
      code { overflow-wrap: anywhere; }
    </style>
    <script src="app.js" defer></script>
  </head>
  <body>
    <main>
      <h1>Bảng tổng hợp minh họa</h1>
      <p>Chuyển sang tab khác, chờ một lúc rồi quay lại.</p>
      <p id="state" role="status"></p>
      <dl>
        <dt>Số bản dữ liệu được nhận</dt>
        <dd id="received">0</dd>
        <dt>Mã lượt đọc gần nhất thành công</dt>
        <dd id="request-id">Chưa có</dd>
        <dt>Số tài liệu trong bộ mẫu</dt>
        <dd id="documents">Chưa có</dd>
        <dt>Thời điểm tạo bản dữ liệu</dt>
        <dd><time id="sampled-at">Chưa có</time></dd>
      </dl>
      <button id="toggle" type="button">Tạm dừng tự làm mới</button>
      <button id="dispose" type="button">Gỡ bộ theo dõi</button>
      <h2>Nhật ký tối đa 12 dòng</h2>
      <ol id="log"></ol>
      <p>Nút gỡ kết thúc bộ theo dõi. Tải lại trang để tạo phiên minh họa mới.</p>
    </main>
  </body>
</html>
```

### 4.3. `app.js`

```js
"use strict";

function createVisibilityPoller({
  load,
  onValue,
  onState,
  intervalMs = 5000,
  doc = document,
}) {
  if (!Number.isFinite(intervalMs) || intervalMs < 0) {
    throw new RangeError("intervalMs phải là số hữu hạn không âm");
  }

  const supportsVisibility = "visibilityState" in doc;
  let enabled = true;
  let disposed = false;
  let generation = 0;
  let timer = null;
  let activeController = null;

  function isVisible() {
    // Fallback cho môi trường không cung cấp Page Visibility API.
    return !supportsVisibility || doc.visibilityState === "visible";
  }

  function allowed() {
    return !disposed && enabled && isVisible();
  }

  function notify(phase, error = null) {
    onState({
      phase,
      error,
      enabled,
      disposed,
      visibility: supportsVisibility ? doc.visibilityState : "unsupported",
    });
  }

  function cancelCurrentWork() {
    generation += 1;
    if (timer !== null) {
      clearTimeout(timer);
      timer = null;
    }
    const previous = activeController;
    activeController = null;
    if (previous !== null) previous.abort();
  }

  async function tick(myGeneration) {
    if (myGeneration !== generation || !allowed()) return;
    if (activeController !== null) return;

    const controller = new AbortController();
    activeController = controller;
    notify("loading");

    try {
      const value = await load({ signal: controller.signal });
      if (
        myGeneration !== generation ||
        !allowed() ||
        controller.signal.aborted
      ) return;

      onValue(value);
      notify("ready");
    } catch (error) {
      if (
        myGeneration === generation &&
        allowed() &&
        !controller.signal.aborted
      ) {
        notify("error", error);
      }
    } finally {
      // Lượt cũ không được xóa controller của lượt mới.
      if (activeController === controller) activeController = null;

      if (myGeneration === generation && allowed()) {
        timer = setTimeout(() => {
          timer = null;
          void tick(myGeneration);
        }, intervalMs);
      }
    }
  }

  function reconcile() {
    cancelCurrentWork();
    const phase = disposed ? "disposed"
      : !enabled ? "paused"
      : !isVisible() ? "hidden"
      : "waiting";
    notify(phase);
    if (allowed()) void tick(generation);
  }

  function onVisibilityChange() {
    reconcile();
  }

  if (supportsVisibility) {
    doc.addEventListener("visibilitychange", onVisibilityChange);
  }
  reconcile(); // Không chờ sự kiện đầu tiên mới đọc trạng thái.

  return {
    setEnabled(next) {
      if (disposed) return;
      const nextValue = Boolean(next);
      if (nextValue === enabled) return;
      enabled = nextValue;
      reconcile();
    },
    dispose() {
      if (disposed) return;
      disposed = true;
      cancelCurrentWork();
      if (supportsVisibility) {
        doc.removeEventListener("visibilitychange", onVisibilityChange);
      }
      notify("disposed");
    },
  };
}

let demoSequence = 0;

function loadDemoMetrics({ signal }) {
  const requestId = ++demoSequence;
  return new Promise((resolve, reject) => {
    if (signal.aborted) {
      reject(new DOMException("Đã hủy", "AbortError"));
      return;
    }

    const timeout = setTimeout(() => {
      signal.removeEventListener("abort", onAbort);
      if (requestId % 5 === 0) {
        reject(new Error("Lỗi mô phỏng; lượt sau sẽ thử lại"));
        return;
      }
      resolve({
        requestId,
        documents: 20 + requestId,
        sampledAt: new Date().toISOString(),
      });
    }, 900);

    function onAbort() {
      clearTimeout(timeout);
      signal.removeEventListener("abort", onAbort);
      reject(new DOMException("Đã hủy", "AbortError"));
    }

    signal.addEventListener("abort", onAbort, { once: true });
  });
}

const stateNode = document.querySelector("#state");
const receivedNode = document.querySelector("#received");
const requestNode = document.querySelector("#request-id");
const documentsNode = document.querySelector("#documents");
const timeNode = document.querySelector("#sampled-at");
const logNode = document.querySelector("#log");
const toggleButton = document.querySelector("#toggle");
const disposeButton = document.querySelector("#dispose");
let received = 0;
let userEnabled = true;

function appendLog(message) {
  const item = document.createElement("li");
  item.textContent = `${new Date().toLocaleTimeString("vi-VN")}: ${message}`;
  logNode.prepend(item);
  while (logNode.children.length > 12) {
    logNode.lastElementChild.remove();
  }
}

const phaseMessages = {
  waiting: "Chuẩn bị lấy bản dữ liệu mới.",
  loading: "Đang đọc dữ liệu minh họa.",
  ready: "Đã cập nhật; đang chờ lượt tiếp theo.",
  hidden: "Trang bị ẩn: tạm ngừng làm mới.",
  paused: "Bạn đã tạm dừng tự làm mới.",
  disposed: "Đã gỡ bộ theo dõi; không tự khởi động lại.",
};

const poller = createVisibilityPoller({
  load: loadDemoMetrics,
  intervalMs: 5000,
  onValue(value) {
    received += 1;
    receivedNode.textContent = String(received);
    requestNode.textContent = String(value.requestId);
    documentsNode.textContent = String(value.documents);
    timeNode.dateTime = value.sampledAt;
    timeNode.textContent = new Date(value.sampledAt).toLocaleString("vi-VN");
  },
  onState(state) {
    userEnabled = state.enabled;
    const message = state.phase === "error"
      ? "Lần đọc thất bại; giữ dữ liệu cũ và thử lại sau khoảng nghỉ."
      : phaseMessages[state.phase];
    stateNode.textContent = `${message} Trạng thái tài liệu: ${state.visibility}.`;
    toggleButton.textContent = state.enabled
      ? "Tạm dừng tự làm mới"
      : "Tiếp tục tự làm mới";
    toggleButton.disabled = state.disposed;
    disposeButton.disabled = state.disposed;
    appendLog(`${state.phase} / ${state.visibility}`);
    if (state.error) console.warn("Lần đọc minh họa thất bại:", state.error);
  },
});

function onToggle() {
  poller.setEnabled(!userEnabled);
}

function onDispose() {
  poller.dispose();
  toggleButton.removeEventListener("click", onToggle);
  disposeButton.removeEventListener("click", onDispose);
}

toggleButton.addEventListener("click", onToggle);
disposeButton.addEventListener("click", onDispose);
```

`onValue` và `onState` trong ví dụ là callback đồng bộ do ứng dụng sở hữu, không được cố ý ném lỗi hay thay đổi vòng đời poller ngay trong callback. Với một thư viện dùng chung, bạn cần quy định riêng cách xử lý lỗi lập trình của callback. Đừng coi mọi lỗi trong callback giao diện là lỗi mạng rồi âm thầm che đi.

### 4.4. Theo dấu một tình huống dễ gây lỗi

Giả sử lượt A đang chờ dữ liệu với `generation = 1`:

1. Người dùng chuyển tab. Bộ điều phối tăng generation lên 2, bỏ timer và abort A.
2. Người dùng quay lại. Bộ điều phối tăng generation lên 3, bắt đầu B ngay.
3. Hàm tải A không hỗ trợ hủy và vẫn trả kết quả.
4. A thấy generation không còn khớp nên không gọi `onValue`.
5. `finally` của A thấy controller hiện hành là B nên không xóa nó; generation không khớp nên cũng không lập lịch mới.
6. B kết thúc hợp lệ và đặt duy nhất một lịch kế tiếp.

Với hàm mô phỏng đã cho, A thực sự bỏ timer và reject khi abort. Kịch bản “A vẫn trả dữ liệu” dùng để giải thích vì sao bộ điều phối còn lớp bảo vệ generation, không phải hành vi của hàm mô phỏng.

Khi trang ẩn, ta vẫn cập nhật **một thông báo trạng thái ngắn** trong handler để giữ mô hình/giao diện nhất quán. Ta không tiếp tục dựng bảng theo từng nhịp nền. “Không cập nhật UI ở nền” trong chính sách ở đây nhắm vào công việc lặp không cần thiết, không phải cấm mọi phép gán DOM trong handler.

Fallback `unsupported` là lựa chọn cho ví dụ: coi trang là được phép hiển thị và vẫn giữ điều kiện tạm dừng của người dùng. Nó không phát hiện được tab ẩn. Sản phẩm cần tiết kiệm tài nguyên nghiêm ngặt có thể chọn nút làm mới thủ công thay vì fallback này.

### 4.5. Ba quyết định thiết kế cần giữ khi tích hợp

1. **Một chủ sở hữu cho lịch và lượt hiện hành:** `reconcile()` luôn thu hồi tài nguyên cũ trước khi quyết định khởi động. Vì vậy, chuỗi chuyển tab nhanh không vô tình nhân thêm các chuỗi polling; kiểm tra còn phải quan sát timer, không chỉ DOM cuối.
2. **Hủy tài nguyên và thu hồi quyền ghi là hai lớp:** Abort giúp loader hợp tác dừng công việc; generation cùng signal chặn kết quả cũ. Nếu loader bỏ qua hủy, công việc vật lý cũ có thể còn chạy cùng lượt mới, nhưng chỉ lượt hiện hành được phép công bố kết quả. Không mô tả điều này thành bảo đảm không có bất kỳ hoạt động mạng đồng thời nào.
3. **Giữ dữ liệu thành công và báo chất lượng cập nhật riêng:** Lỗi không xóa bản cũ, không sửa thời gian của bản cũ và không làm tăng `received`. Người dùng vẫn có dữ liệu để tham khảo và biết nó chưa được cập nhật, thay vì nhìn một trạng thái trống hoặc một timestamp mới gây hiểu nhầm.

**Ca biên bắt buộc:** Tạm dừng trước khi chuyển tab phải giữ nguyên `enabled = false` khi quay lại; `dispose()` trong lúc loader đang chờ phải loại bỏ cả kết quả trả muộn lẫn lịch trong `finally`. Đây là hai quyền khác nhau: được tiếp tục trong tương lai và còn được tồn tại hay không.

## 5. Thay nguồn mô phỏng bằng Fetch mà không đổi chính sách

Khi đã có endpoint cùng origin, chỉ thay hàm `load`. Ví dụ bên dưới **không chạy độc lập** nếu máy chủ của bạn chưa triển khai `/api/dashboard-summary`:

```js
async function loadMetricsFromServer({ signal }) {
  const response = await fetch("/api/dashboard-summary", { signal });
  if (!response.ok) {
    throw new Error(`Không đọc được số liệu: HTTP ${response.status}`);
  }
  const body = await response.json();
  if (
    !body ||
    !Number.isSafeInteger(body.requestId) ||
    !Number.isSafeInteger(body.documents) ||
    body.documents < 0 ||
    typeof body.sampledAt !== "string" ||
    !Number.isFinite(Date.parse(body.sampledAt))
  ) {
    throw new TypeError("Dữ liệu số liệu không đúng hợp đồng");
  }
  return {
    requestId: body.requestId,
    documents: body.documents,
    sampledAt: body.sampledAt,
  };
}
```

Đổi `load: loadDemoMetrics` thành `load: loadMetricsFromServer`. `requestId` trong API thật là mã phiên bản số của bản dữ liệu theo hợp đồng ví dụ, không nhất thiết là số lần trình duyệt gửi yêu cầu. Máy chủ chịu trách nhiệm xác thực, phân quyền, hợp đồng JSON và chính sách cache.

Giữ ba trách nhiệm riêng:

- **Transport** biết endpoint, HTTP, định dạng và signal.
- **Poller** biết khi nào được chạy và kết quả nào còn hiệu lực.
- **View** biết cách đưa dữ liệu đã được kiểm tra vào DOM.

Mã không tự thay nội dung bằng HTML nhận từ máy chủ. Các số liệu được gán qua `textContent`. Khi lỗi, bản dữ liệu cũ vẫn còn, nhưng thông báo cho biết cập nhật chưa thành công. Đừng làm dữ liệu cũ trông như vừa được xác nhận mới; nhãn thời gian phải là thời gian của bản dữ liệu thành công.

Ở sản phẩm thật, cần thêm timeout cho yêu cầu, khoảng lùi khi lỗi kéo dài và giới hạn số lượt tự thử phù hợp. Page Visibility API không giải quyết những việc đó. Nếu hàm `load` không bao giờ kết thúc khi trang vẫn hiển thị, bộ điều phối tuần tự cũng sẽ chờ mãi. Không dùng `Promise.race` đơn thuần rồi quên hủy tài nguyên của nhánh thua.

Ngoài ra, nhiều tab cùng hiển thị có thể cùng polling. Visibility không phải khóa liên tab. Nếu đây là vấn đề thực tế, thiết kế cơ chế phối hợp riêng và giữ endpoint đọc có chi phí phù hợp.

## 6. Những công việc khác khi trang chuyển trạng thái

### 6.1. Hoạt ảnh, đồng hồ và dữ liệu đã cũ

Với hoạt ảnh trang trí, có thể dừng vòng vẽ theo chính sách tương tự polling. Khi tiếp tục, đặt lại mốc tính thời gian để không biến cả quãng ẩn thành một bước chuyển động lớn. Đừng giả định mỗi frame luôn cách nhau một khoảng cố định.

Với bộ đếm đến hạn, không lấy “số callback timer đã chạy” làm thời gian. Nếu hạn là một timestamp, mỗi lần hiển thị hãy tính lại từ mốc đó:

```js
const deadline = Date.now() + 60_000; // Chỉ là hạn minh họa trong phiên này.

function remainingMilliseconds() {
  return Math.max(0, deadline - Date.now());
}
```

Nếu thời hạn có ý nghĩa nghiệp vụ, máy chủ phải xác định và kiểm tra nó. Đồng hồ máy khách có thể thay đổi. Ví dụ này chỉ minh họa việc tính lại từ mốc, không xây dựng bộ đếm chống gian lận.

Với dữ liệu có cache, có hai chính sách hợp lý: luôn đọc lại khi `visible`, hoặc chỉ đọc khi bản hiện có vượt ngưỡng cũ. Hãy đặt tên rõ ngưỡng và giữ nhãn “cập nhật lúc …”. Chính sách trong ví dụ là luôn đọc lại; nó ưu tiên sự dễ hiểu hơn tối ưu số yêu cầu.

### 6.2. Lưu bản nháp: làm sớm, không cược vào lúc đóng trang

Một biểu mẫu nên lưu nháp theo thay đổi với khoảng gom phù hợp, rồi tận dụng `hidden` để cố gắng chốt phần nhỏ còn lại. Không đợi duy nhất `unload` mới bắt đầu lưu. Trình duyệt hoặc hệ điều hành có thể kết thúc tiến trình; một handler bất đồng bộ không được bảo đảm có thời gian chạy xong. Tài liệu [Chrome về vòng đời trang](https://developer.chrome.com/docs/web-platform/page-lifecycle-api#developer-recommendations-for-each-state) giải thích vì sao chuyển sang hidden là cơ hội quan trọng để lưu trạng thái.

Điều này không có nghĩa nhét một bản dữ liệu lớn vào lưu trữ đồng bộ trong handler. Tách dữ liệu cần giữ, lưu tăng dần và có giao diện cho biết trạng thái lưu. Dữ liệu nhạy cảm cần chính sách lưu trữ, thời hạn giữ và xóa phù hợp; visibility không tạo thêm quyền thu thập hoặc lưu dữ liệu.

### 6.3. Báo cáo ngắn bằng Beacon, nếu ứng dụng đã có nhu cầu và sự cho phép

Beacon phù hợp cho báo cáo nhỏ không cần xử lý response, không phải thay thế cho giao dịch cần xác nhận. Theo [W3C Beacon: sendBeacon](https://www.w3.org/TR/beacon/#sendbeacon-method), kết quả `true` nghĩa là dữ liệu đã được chấp nhận vào hàng đợi, **không phải** máy chủ xác nhận đã nhận/lưu thành công.

Ví dụ hợp đồng cho một ứng dụng đã có endpoint báo cáo và chính sách riêng tư phù hợp:

```js
function queueSmallReport(report) {
  if (typeof navigator.sendBeacon !== "function") return false;
  const body = new URLSearchParams({
    kind: "view-hidden",
    reportId: report.id,
    visibleMilliseconds: String(report.visibleMilliseconds),
  });
  return navigator.sendBeacon("/metrics/page-visibility", body);
}
```

Đoạn này không được nối vào bản demo chính và không tự gửi khi mở trang. Caller phải xác định thời điểm gọi, tạo `report.id`, giới hạn payload, xử lý `false` và có cơ chế chống trùng phía máy chủ khi thử lại. Chuyển tab nhiều lần không có nghĩa nhiều phiên người dùng mới; không tăng số phiên một cách máy móc mỗi lần `hidden`.

Không gửi nội dung biểu mẫu, token hay thông tin nhận dạng chỉ vì có sự kiện này. Không gọi API mạng đồng bộ hoặc chặn luồng chính để cố buộc báo cáo hoàn tất.

### 6.4. Tạm ẩn không phải tháo thành phần

Trong ví dụ, `dispose()` dành cho chủ sở hữu thành phần khi nó thực sự bị tháo hoặc người dùng bấm gỡ. Không gọi dispose ở mọi lần `hidden`, vì listener đã bị gỡ thì không còn ai nghe lần `visible` để tiếp tục.

Tương tự, nếu một SPA thay route rồi loại bỏ bảng tổng hợp, route phải gọi hàm dọn dẹp. Đợi trình duyệt đóng tab mới dọn listener không giải quyết rò rỉ trong phiên SPA kéo dài. Dọn dẹp nên có tính lặp an toàn: gọi `dispose()` hai lần vẫn không làm phát sinh công việc mới.

Back/forward cache có thể giữ lại tài liệu để khôi phục, không phải luôn tạo tài liệu mới. Nếu tích hợp thêm `pagehide`/`pageshow`, đừng gắn “rời trang” với “hủy vĩnh viễn” mà không có đường khôi phục. Không giả định mọi trình duyệt đều cung cấp đầy đủ các sự kiện freeze/resume như một giao kèo đa nền tảng. Xem [web.dev: Back/forward cache](https://web.dev/articles/bfcache).

## 7. Kiểm thử theo hành vi quan sát được

Không kết luận đúng chỉ vì Console có in `hidden`. Cần xem tài nguyên và quyền ghi kết quả có thay đổi theo chính sách hay không.

### 7.1. Ma trận kiểm tra thủ công cho hai tệp demo

| Thao tác | Kết quả cần quan sát |
|---|---|
| Mở trang ở tab đang xem | Có `loading`, sau khoảng trễ mô phỏng có một bản dữ liệu |
| Chuyển tab trong lúc `loading` | Có yêu cầu hủy; không có bản cũ xuất hiện muộn khi quay lại |
| Đợi ở tab khác lâu hơn một chu kỳ | Không có nhiều lượt polling chạy bù khi trở lại |
| Chuyển ra/vào nhanh vài lần | Mỗi lần hợp lệ chỉ có một yêu cầu hiện hành, không nhân nhiều chuỗi timer |
| Bấm tạm dừng rồi chuyển tab, quay lại | Vẫn tạm dừng; chỉ nút tiếp tục mới bật lại |
| Để tới lượt mô phỏng gây lỗi | Dữ liệu thành công trước đó còn nguyên, có thông báo lỗi, lượt sau vẫn được thử |
| Bấm gỡ rồi chuyển tab vài lần | Không thêm log và không có lượt đọc mới từ bộ theo dõi |
| Tải lại trang | Một bộ theo dõi mới khởi động từ trạng thái tài liệu hiện tại |

Nhật ký DOM chỉ giữ 12 dòng để tránh tăng không giới hạn. Khi cần nhìn lịch sử dài hơn trong thử nghiệm, dùng công cụ phát triển hoặc một bộ ghi thử nghiệm có giới hạn rõ ràng. Mở DevTools có thể thay đổi focus; kiểm tra chuyển tab thật thay vì chỉ nhấp vào Console rồi đoán visibility.

Không cam kết chính xác “sau 900 ms” hay “đúng 5 giây” trong kiểm thử trình duyệt. Đó là thời gian yêu cầu của timer mô phỏng, không phải giới hạn thời gian thực. Tiêu chí quan trọng là thứ tự, số lượng công việc hiện hành và việc loại bỏ kết quả không còn hợp lệ.

### 7.2. Kiểm thử tự động bằng điểm thay thế `doc` và `load`

`createVisibilityPoller` nhận `doc`, `load`, `onValue`, `onState` nên có thể kiểm tra logic không cần sửa thuộc tính readonly của `document` thật. Một tài liệu giả tối thiểu có thể là:

```js
class FakeDocument extends EventTarget {
  constructor(initialState) {
    super();
    this.visibilityState = initialState;
  }
  changeTo(nextState) {
    if (nextState === this.visibilityState) return;
    this.visibilityState = nextState;
    this.dispatchEvent(new Event("visibilitychange"));
  }
}
```

Với timer giả của công cụ kiểm thử, xác minh:

1. Khởi tạo fake ở `hidden` không gọi `load`.
2. Đổi sang `visible` gọi `load` một lần.
3. Đổi sang `hidden` khiến signal của lần đó có `aborted === true`.
4. Cho Promise cũ hoàn thành dù đã hủy: `onValue` không được gọi.
5. Quay lại visible, hoàn thành Promise mới: chỉ kết quả mới được nhận.
6. Tiến timer sau khoảng nghỉ: chỉ có một lượt mới.
7. Tạm dừng rồi đổi hidden/visible: không phát sinh lượt đọc.
8. Dispose lặp hai lần và đổi trạng thái: không có lượt mới.

Phát một sự kiện tổng hợp trên `document` thật **không** khiến trình duyệt chuyển tài liệu sang hidden. Nó chỉ gọi listener với trạng thái tài liệu vẫn đang có. Fake trên dùng cho unit test logic; kiểm tra tab thật vẫn cần bài kiểm tra tích hợp trong trình duyệt. Bài này cung cấp quy trình kiểm tra, không tuyên bố đã chạy thử trên mọi trình duyệt hoặc thiết bị.

## Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân nên kiểm tra | Hướng sửa |
|---|---|---|
| Vừa mở tab nền đã gửi yêu cầu | Không đọc trạng thái ban đầu | Reconcile ngay sau đăng ký listener |
| Polling chạy nhanh hơn sau vài lần chuyển tab | Mỗi lần visible tạo thêm interval | Giữ một chủ sở hữu và hủy lịch cũ trước khi lập lịch |
| Dữ liệu cũ đè bản mới | Chỉ abort nhưng không kiểm tra quyền ghi | Generation/token và kiểm tra sau `await` |
| Bấm tạm dừng nhưng quay lại tab lại chạy | Gộp ý định người dùng vào trạng thái visibility | Lưu hai trạng thái riêng |
| Hủy yêu cầu lại hiện lỗi đỏ | Không phân biệt hủy chủ động với lỗi còn hiệu lực | Kiểm tra signal và generation trước thông báo |
| Có trang hiển thị nhưng không được tự chạy lại | Đã dispose ở hidden | Chỉ pause ở hidden; dispose khi tháo thành phần |
| Càng đổi route càng có nhiều listener | Không trả/call cleanup của thành phần | Route cũ phải gọi dispose |
| Đếm thời gian thiếu sau khi ở nền | Cộng thêm một đơn vị mỗi callback | Tính lại từ mốc thời gian theo nghiệp vụ |
| Tưởng đã lưu server vì Beacon trả true | Nhầm xếp hàng với xác nhận | Tách giao thức có xác nhận khỏi báo cáo tốt nhất có thể |

Một cách điều tra hiệu quả là đặt log có tên trạng thái, mã lượt và generation trong bản thử nghiệm. Tách “yêu cầu được bắt đầu”, “yêu cầu hoàn thành”, “kết quả được chấp nhận” thành ba sự kiện. Chúng không phải một việc. Với backend thật, quan sát thêm Network và số yêu cầu phía máy chủ; Console phía trang không chứng minh máy chủ đã dừng xử lý.

## Bài thực hành

Mỗi bài là một ca độc lập. Các mốc thời gian ở bài 2–4 là dữ kiện của bộ kiểm thử được kiểm soát, không phải cam kết timer của trình duyệt thực chạy đúng từng mili giây.

### Bài 1. Chọn chính sách theo công việc

**Đầu vào:** Một trang có ba công việc: nhạc nền người dùng chủ động bấm phát để nghe khi làm việc ở tab khác; hiệu ứng trang trí bằng vòng vẽ; bảng tổng hợp tự đọc số liệu. Người dùng chưa tạm dừng công việc nào. Sau đó tài liệu chuyển sang hidden rồi trở lại visible.

**Yêu cầu đầu ra:** Viết bảng ba hàng nêu hành động khi hidden, khi visible và trạng thái nào phải giữ riêng. Giải thích vì sao không áp dụng một lệnh “dừng mọi thứ” cho cả ba công việc. Thêm kết quả riêng cho trường hợp bảng đã bị người dùng tạm dừng trước lúc hidden.

### Bài 2. Chứng minh kết quả lỗi thời bị bỏ

**Đầu vào:** Dùng `createVisibilityPoller`, `FakeDocument` và một loader trả Promise do test chủ động resolve. Loader này cố tình bỏ qua signal. Tài liệu khởi tạo visible, tạo lượt A. Trước khi A hoàn thành, đổi hidden rồi visible để tạo B. Resolve B bằng chuỗi `"B"`; đợi microtask chạy xong. Sau đó resolve A bằng `"A"`; đợi microtask. Không tiến timer tới lượt kế tiếp; callback `onValue` chỉ nối chuỗi nhận được vào mảng.

**Yêu cầu đầu ra:** Nêu số lần gọi loader, trạng thái signal A/B, mảng giá trị nhận được và số lịch polling còn chờ. Viết các assertion hoặc mã kiểm thử ngắn kiểm tra những kết quả đó. Cuối test phải dispose để không để lại tài nguyên.

### Bài 3. Chỉ làm mới khi bản dữ liệu đã cũ

**Đầu vào:** Thiết kế một biến thể chính sách độc lập với demo: chỉ tải lại tự động khi bản thành công gần nhất có tuổi **từ 15000 ms trở lên**. Đồng hồ thử nghiệm tăng đơn điệu; mốc được đo trong cùng phiên tài liệu. Thành công gần nhất ở `t = 0`; trang hidden tại `t = 8000`, trở lại visible tại `t = 10000` và giữ visible sau đó. Lần tải khởi động ở `t = 15000` báo lỗi ngay; quy tắc khi lỗi là đợi 5000 ms trước khi thử lại. Lần thử lại ở `t = 20000` thành công tại `t = 21000`. Không có thao tác người dùng khác.

**Yêu cầu đầu ra:** Đưa ra lịch quyết định từ `t = 10000` đến sau `t = 21000`, mốc thành công được lưu sau mỗi kết quả và điều kiện tạo/xóa timer. Không đọc lại ngay ở `t = 10000`, không mất lịch đến ngưỡng cũ và không chạy vòng thử lỗi liên tục. Chỉ thay đổi bộ điều phối; render không được tự quyết định tuổi dữ liệu.

### Bài 4. Thêm “Làm mới một lần” mà không bật lại tự động

**Đầu vào:** Thiết kế mở rộng với hợp đồng rõ ràng: nút thủ công được dùng khi visible dù tự động đang tạm dừng; chỉ một lượt hiện hành; bấm thêm lúc đang đọc thì không tạo lượt mới. Hidden hủy cả lượt thủ công; khi visible trở lại không phát lại yêu cầu thủ công đã hủy. Lượt thủ công thành công không tự bật chuỗi polling khi người dùng vẫn tạm dừng. Dispose luôn chặn mọi lượt.

Ca kiểm tra riêng: ban đầu visible và `enabled = false`; bấm nút tạo M; chuyển hidden trước khi M hoàn thành; quay lại visible; M trả muộn; bấm nút lần nữa tạo N và cho N thành công. Loader có thể bỏ qua signal.

**Yêu cầu đầu ra:** Viết bảng quyết định hoặc thuật toán cho bắt đầu lượt, quyền nhận kết quả và lập lịch sau lượt. Nêu mảng kết quả được nhận, giá trị `enabled`, số timer tự động cuối ca. Chỉ ra vì sao không thể chỉ gọi `setEnabled(true)` hoặc dùng nguyên điều kiện `allowed()` của bản demo cho lượt thủ công.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

### Đáp án bài 1

| Công việc | Khi hidden | Khi visible | Trạng thái phải giữ |
|---|---|---|---|
| Nhạc được chọn để nghe nền | Không tự dừng chỉ vì visibility đổi, theo đúng chính sách người dùng đã chọn | Không gọi phát lại một cách máy móc | Lựa chọn phát/tạm dừng của người dùng; trạng thái thực tế của media |
| Hiệu ứng trang trí | Ngừng công việc lặp không cần thiết và giữ dữ liệu mô hình cần thiết | Chỉ tiếp tục nếu còn được cho phép; đặt lại mốc tính bước chuyển động | Ý định bật/tắt hiệu ứng và mốc tính thời gian |
| Bảng tổng hợp | Hủy timer, yêu cầu hủy đọc và thu hồi quyền nhận kết quả | Đọc bản hiện tại nếu người dùng cho phép, không chạy bù | `enabled`, generation và vòng đời thành phần |

Nếu bảng đã tạm dừng thì khi quay lại vẫn không gọi loader. Visibility không được sửa `enabled`. Chính sách âm thanh trong đầu vào khác công việc nhìn màn hình; dừng mọi thứ sẽ trái ý định nghe nền đã nêu. Đây là lựa chọn sản phẩm của bài, không phải bảo đảm hệ điều hành cho phép audio tiếp tục trong mọi hoàn cảnh.

### Đáp án bài 2

Loader được gọi hai lần: A và B. Signal A đã aborted; signal B chưa aborted trước khi dispose. Mảng nhận chỉ là `["B"]`; còn một timeout từ B. A không được ghi `"A"`, không xóa tài nguyên của lượt khác và không tạo thêm lịch trong `finally` vì generation không còn hợp lệ.

Ví dụ dưới đây chạy trong môi trường JavaScript có `EventTarget`, `Event`, `AbortController` và timer. Đặt sau hai định nghĩa `createVisibilityPoller` và `FakeDocument`, trong một test riêng, không sau phần dựng DOM của `app.js`. `intervalMs` dài nhằm tránh timer tự chạy trong test ngắn; test không đo thời gian thực.

```js
async function checkStaleResult() {
  const doc = new FakeDocument("visible");
  const jobs = [];
  const received = [];
  const statePhases = [];
  const poller = createVisibilityPoller({
    doc,
    intervalMs: 60_000,
    load({ signal }) {
      return new Promise((resolve) => {
        jobs.push({ signal, resolve });
      });
    },
    onValue(value) { received.push(value); },
    onState(state) { statePhases.push(state.phase); },
  });
  const check = (condition, label) => {
    if (!condition) throw new Error(label);
  };
  try {
    check(jobs.length === 1, "A bắt đầu khi khởi tạo visible");
    doc.changeTo("hidden");
    doc.changeTo("visible");
    check(jobs.length === 2, "Chỉ tạo thêm B");
    check(jobs[0].signal.aborted, "Signal A đã bị hủy");
    check(!jobs[1].signal.aborted, "Signal B còn hợp lệ");
    jobs[1].resolve("B");
    await Promise.resolve();
    jobs[0].resolve("A");
    await Promise.resolve();
    check(JSON.stringify(received) === '["B"]', "Chỉ nhận B");
    check(statePhases.filter((p) => p === "ready").length === 1,
      "A không được báo ready muộn");
  } finally {
    poller.dispose();
  }
}
```

Gọi `checkStaleResult()` và chờ Promise hoàn tất trong test runner; một assertion sai sẽ làm Promise bị reject. Trong công cụ có timer giả, bổ sung assertion **trước dispose**: chỉ còn một timeout polling; tiến timer đúng khoảng nghỉ tạo đúng một lượt tiếp theo. Mã kiểm tra ngắn trên không tự truy cập số timer toàn cục, nên không coi việc mảng đúng là bằng chứng duy nhất về cleanup.

### Đáp án bài 3

| Mốc thử nghiệm | Quyết định | Mốc thành công lưu lại |
|---|---|---|
| `10000` | Bản mới 10 giây; không gọi load; đặt một timer cho 5000 ms còn lại | `0` |
| `15000` | Đạt ngưỡng cũ, lấy timer ra khỏi quyền sở hữu và bắt đầu một lượt | `0` |
| Lỗi ở `15000` | Giữ bản cũ, thông báo lỗi, đặt một timer thử lại sau 5000 ms | `0` |
| `20000` | Timer thử lại bắt đầu đúng một lượt; không thêm lượt khi nó còn chờ | `0` |
| Thành công ở `21000` | Nhận dữ liệu, cập nhật mốc thành công; đặt lịch đến ngưỡng tuổi tiếp theo | `21000` |
| Sau thành công | Ngưỡng tiếp theo là `36000`, nếu vẫn enabled, visible và chưa tháo | `21000` |

Quy tắc tổng quát: khi được phép chạy và chưa có lượt hiện hành, nếu bản còn mới thì đặt một timer cho `max(0, 15000 - tuổi)`; nếu đã cũ hoặc chưa có bản thành công thì đọc ngay. Khi thất bại, nhánh thử lại 5000 ms phải ưu tiên hơn nhánh “đã cũ, đọc ngay”, nếu không lỗi tạo vòng lặp nóng. Thành công cập nhật mốc tại thời điểm chấp nhận kết quả, không tại lúc bắt đầu yêu cầu hay render.

Hidden, tạm dừng hoặc dispose đều xóa timer và thu hồi generation. Khi được phép lại, tính tuổi từ mốc thành công còn giữ; không cộng dồn khoảng thời gian bằng số callback. Nếu timer đến muộn vì trình duyệt bận, tính lại tuổi hiện tại và chỉ bắt đầu một lượt. Đồng hồ thử nghiệm và hàm tính tuổi phải cùng miền đo; không trộn `Date.now()` với một mốc `performance.now()`.

### Đáp án bài 4

Tách `mode` của lượt hiện hành (`"auto"` hoặc `"manual"`) khỏi `enabled`. Cả hai dùng chung một vị trí giữ controller và token để không mở hai lượt hiện hành.

| Điểm quyết định | Điều kiện / hành động |
|---|---|
| Bắt đầu tự động | Chưa tháo, visible, enabled và không có lượt hiện hành |
| Bắt đầu thủ công | Chưa tháo, visible và không có lượt hiện hành; không sửa enabled; xóa lịch auto đang chờ nếu có |
| Bấm thêm khi đang đọc | Không tạo job; có thể vô hiệu hóa nút trong UI, nhưng guard trong controller vẫn cần |
| Sau `await` | Token hiện hành còn khớp, signal chưa aborted, chưa tháo và visible; lượt auto còn cần enabled, lượt manual không cần enabled |
| Hidden / dispose | Tăng token, xóa timer, bỏ quyền sở hữu và abort; lượt manual không được lưu thành công việc chờ phát lại |
| Kết thúc lượt còn hợp lệ | Nếu enabled, visible và chưa tháo thì đặt tối đa một lịch auto theo chính sách; nếu disabled thì không đặt lịch |
| Visible trở lại | Chỉ reconcile công việc auto theo enabled; không hồi sinh một yêu cầu manual cũ |

Trong ca đã cho, M bị bỏ dù Promise vẫn resolve; chỉ N được nhận. Mảng là `["N"]`, `enabled` vẫn `false`, cuối ca có **0 timer tự động**. Callback muộn của M cũng không được dọn controller của N hoặc tạo lịch từ M.

Gọi `setEnabled(true)` sẽ đổi lựa chọn tạm dừng và khởi động auto, trái hợp đồng. Ngược lại, điều kiện `allowed()` gốc chứa `enabled`, nên dùng nguyên nó sẽ chặn cả thao tác manual được phép trong đề. Cần sửa hợp đồng bộ điều phối nhất quán, không bỏ kiểm tra hợp lệ sau `await`. Nếu sản phẩm chọn nút thủ công cũng bị cấm khi tạm dừng thì đó là hợp đồng khác, phải ghi rõ trên giao diện và đổi tiêu chí nghiệm thu tương ứng.

</details>

## Câu hỏi tự kiểm tra

1. Tại sao handler `visibilitychange` cần đọc `document.visibilityState` thay vì lấy trạng thái mới từ event? Đăng ký handler đã đủ để biết trạng thái lúc khởi tạo chưa?
2. Tài liệu có thể visible nhưng không có focus không? Một phần tử bị `display: none` có làm `document.hidden` đổi không?
3. Trong demo, `intervalMs = 5000` đo khoảng nào? Vì sao `setInterval` với callback async không tự bảo đảm tuần tự?
4. Vì sao kiểm tra generation vẫn cần khi đã gọi `abort()`? Điều đó có chứng minh máy chủ chưa xử lý yêu cầu cũ không?
5. Vì sao gọi `dispose()` khi hidden làm mất đường tiếp tục? Việc hủy này khác tạm dừng do visibility ở đâu?
6. Khi `sendBeacon()` trả `true`, điều gì đã biết và điều gì vẫn chưa biết? Vì sao không đợi duy nhất `unload` mới lưu bản nháp?

<details>
<summary>Đáp án gợi ý cho 6 câu tự kiểm tra</summary>

1. Event chỉ báo có chuyển trạng thái; trạng thái được đọc qua thuộc tính của document. Cần đọc ngay lúc khởi tạo, vì handler không phát lại trạng thái đã tồn tại trước khi đăng ký.
2. Có, ví dụ người dùng nhìn trang nhưng nhập vào cửa sổ khác. CSS của một phần tử không đổi trạng thái visibility của toàn document; muốn quản lý công việc riêng cho phần tử cần tín hiệu/chủ sở hữu khác.
3. Đó là khoảng nghỉ sau khi lượt hợp lệ kết thúc. Timer gọi callback nhưng không chờ Promise của callback async, nên các lượt có thể chồng nhau nếu chỉ dùng interval.
4. Loader có thể bỏ qua signal hoặc kết quả cũ đã đi tới một bước xử lý muộn. Generation thu hồi quyền ghi; abort không hoàn tác tác dụng phía máy chủ và không chứng minh không còn hoạt động vật lý nào từ yêu cầu cũ.
5. Dispose tháo listener và kết thúc vòng đời, nên không còn handler để nhận lần visible sau. Hidden chỉ tạm thu hồi công việc và giữ listener cùng ý định người dùng để có thể reconcile khi trở lại.
6. Chỉ biết trình duyệt đã chấp nhận xếp dữ liệu để gửi; chưa có xác nhận máy chủ đã nhận hoặc lưu. Tiến trình có thể bị kết thúc mà không hoàn thành handler cuối, nên lưu nháp cần diễn ra tăng dần trong phiên; hidden chỉ là cơ hội bổ sung, không bảo đảm giao dịch.

</details>

## Checklist nghiệm thu

- [ ] Khởi tạo khi document hidden không gọi loader; không phải chờ một sự kiện mới để có trạng thái đúng.
- [ ] Handler nghe đúng `document` và đọc thuộc tính hiện tại; không gán trạng thái readonly hoặc dùng event tổng hợp để giả làm chuyển tab thật.
- [ ] Tách `enabled`, visibility và disposed; tạm dừng do người dùng không bị lần visible ghi đè.
- [ ] Quan sát được tối đa một timer polling đang chờ và một lượt **hiện hành** được quyền công bố kết quả.
- [ ] Hidden hoặc pause xóa timer, abort controller thuộc quyền sở hữu và thu hồi quyền của kết quả cũ.
- [ ] Loader bỏ qua abort và trả A sau B vẫn chỉ cho B cập nhật; `finally` của A không tạo lịch mới.
- [ ] Lỗi còn hợp lệ giữ bản thành công cũ và timestamp của nó, thông báo thất bại rõ, thử lại theo lịch có giới hạn phù hợp.
- [ ] Quay lại sau thời gian ẩn dài chỉ lấy bản hiện tại theo chính sách, không chạy bù mọi nhịp timer đã bỏ qua.
- [ ] Dispose lặp an toàn; sau khi tháo, đổi visibility không tạo đọc, log hoặc timer mới từ thành phần.
- [ ] Kiểm thử focus/CSS riêng với visibility và thử tab thật; không dùng visible để kết luận người dùng đã đọc hoặc chú ý.
- [ ] Bản demo không tự gửi báo cáo; khi tích hợp mạng thật đã xét hợp đồng dữ liệu, quyền riêng tư và sự khác nhau giữa xếp hàng và xác nhận lưu.

## Ghi nhớ để áp dụng

Đọc trạng thái hiện tại, giữ ý định người dùng riêng, quản lý tài nguyên theo chủ sở hữu và loại bỏ kết quả lỗi thời. Khi quay lại, đồng bộ trạng thái hiện tại thay vì chạy bù lịch cũ; với công việc khác bảng tổng hợp, quyết định trước chính sách sản phẩm thay vì áp dụng máy móc việc dừng tất cả.

## Tài liệu tham khảo

- [WHATWG HTML Standard: Page visibility](https://html.spec.whatwg.org/multipage/interaction.html#page-visibility): Tra cứu trạng thái của `Document`, các getter và cách trình duyệt cập nhật visibility.
- [MDN: Page Visibility API](https://developer.mozilla.org/en-US/docs/Web/API/Page_Visibility_API): Đối chiếu trường hợp sử dụng, khác biệt với focus, nội dung nhúng và chính sách tài nguyên của tab nền.
- [MDN: Document `visibilitychange` event](https://developer.mozilla.org/en-US/docs/Web/API/Document/visibilitychange_event): Tra target, cách đọc trạng thái khi sự kiện đến và công việc thích hợp ở chuyển trạng thái hidden.
- [Chrome for Developers: Page Lifecycle API](https://developer.chrome.com/docs/web-platform/page-lifecycle-api): Phân biệt active, passive, hidden, frozen và discarded; xem khuyến nghị lưu trạng thái trước khi tiến trình có thể kết thúc.
- [WHATWG HTML Standard: Timers](https://html.spec.whatwg.org/multipage/timers-and-user-prompts.html#timers): Tra hợp đồng lập lịch và hủy timer; không coi khoảng chờ là đồng hồ thời gian thực.
- [WHATWG Fetch Standard: Fetch methods](https://fetch.spec.whatwg.org/#fetch-method): Đối chiếu xử lý signal và hủy Fetch khi thay loader mô phỏng bằng một yêu cầu đọc thật.
- [W3C: Beacon, `sendBeacon()`](https://www.w3.org/TR/beacon/#sendbeacon-method): Tra giá trị trả về, giới hạn xếp hàng và việc API không cung cấp xác nhận giao thành công.
- [web.dev: Back/forward cache](https://web.dev/articles/bfcache): Tra tình huống tài liệu được giữ trong bộ nhớ rồi khôi phục, thay vì luôn bị tạo lại sau điều hướng.
