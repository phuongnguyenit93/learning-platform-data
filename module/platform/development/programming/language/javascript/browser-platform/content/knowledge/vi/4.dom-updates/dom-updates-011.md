# Giải phóng listener, timer và tham chiếu khi tháo giao diện

> **Trọng tâm:** Kết thúc nguồn công việc và quyền ghi của đúng instance trước khi tháo cây giao diện. Nguyên tắc cốt lõi là ghép từng lần đăng ký với cách giải phóng tương ứng, đồng thời chặn kết quả muộn thay vì coi việc node biến mất là cleanup đã hoàn tất.

## Mục tiêu học tập

- Lập bảng chủ sở hữu, handle và thao tác kết thúc cho listener, timer, frame và tác vụ đang chờ.
- Gỡ đúng đăng ký listener bằng callback/capture hoặc signal của lượt mount mà không làm hỏng vỏ trang.
- Thiết kế dispose gọi lặp an toàn và thu hồi quyền ghi trước khi hủy công việc.
- Phân biệt hủy tài nguyên với bỏ qua kết quả lỗi thời, rồi kiểm chứng cả hai bằng dữ kiện riêng.
- Tái hiện lỗi qua nhiều vòng mount/tháo và đối chiếu số callback, instance cùng các nguồn giữ tham chiếu.

Một bảng chi tiết có thể biến mất khỏi màn hình trong khi listener trên `window`, timer và tác vụ đang chờ của nó vẫn còn hoạt động. Đến lần mở lại, người học thấy một lần bấm tăng hai lần, thông báo của bản cũ ghi đè bản mới hoặc một lỗi xuất hiện sau khi trang con đã bị tháo. Đây là lỗi vòng đời, không phải bằng chứng rằng DOM cần một khoảng chờ dài hơn.

Trong chương **Cập nhật DOM** của nền tảng JavaScript trình duyệt, ta cần gọi tên hai việc riêng: **tháo node khỏi cây** và **kết thúc công việc do một instance sở hữu**. Bài này xây một giao thức `mount → sử dụng → dispose → tháo` cho thành phần nhỏ. Ví dụ không dùng framework, không gửi dữ liệu ra mạng và không lưu thông tin sau khi tải lại trang.

## 1. Xác định chủ sở hữu trước khi chọn cách dọn

Một *instance* là một lượt khởi tạo của thành phần, không chỉ là một `id` hoặc một loại widget. Hai lần mở panel giống nhau có thể có hai bộ node, listener và công việc khác nhau. Dọn instance cũ không được hủy timer của instance mới hoặc xóa trạng thái mà một widget khác sở hữu.

Lập bảng trước khi viết mã:

| Tài nguyên | Ai tạo và sở hữu? | Dấu vết cần giữ | Cách kết thúc |
| --- | --- | --- | --- |
| Listener của nút trong panel | Instance panel | Callback hoặc signal của lượt mount | Gỡ đúng listener hoặc abort signal của instance |
| Listener `resize` trên Window | Instance đăng ký để đo panel | Target, type, callback và capture, hoặc signal | Gỡ khi instance kết thúc dù Window vẫn sống |
| Interval cập nhật số đếm | Instance panel | Handle của đúng interval | `clearInterval()` và bỏ handle |
| Timeout debounce | Lượt nhập hiện hành trong instance | Handle mới nhất | Hủy khi nhập tiếp và khi dispose |
| Callback animation frame | Lượt render đang được gom | Handle frame đang chờ | `cancelAnimationFrame()` khi không còn được render |
| Tác vụ bất đồng bộ | Lượt yêu cầu cụ thể | Controller và mã phiên | Hủy nếu API hỗ trợ, đồng thời chặn kết quả lỗi thời |
| Map, mảng, tham chiếu node | Nơi lưu cache hoặc state | Quy tắc giới hạn và điểm xóa | Xóa entry hoặc bỏ tham chiếu do mình giữ |
| Listener điều khiển mở/đóng panel | Vỏ trang, không thuộc panel | Vòng đời trang | Không gỡ chỉ vì một panel kết thúc |

Điểm cuối tránh lỗi dọn quá rộng. Nếu panel tháo cả listener của nút “Tạo lại” do vỏ trang sở hữu, người học không mở được instance mới nữa. Tương tự, hai widget dùng chung một kết nối cần một nơi quản lý dùng chung; widget không tự đóng tài nguyên mà nó chỉ mượn.

### Tháo node chưa phải kết thúc instance

`element.remove()` làm thay đổi quan hệ cây. Nó không thực hiện một hàm `dispose()` do ứng dụng tự đặt tên. Một listener gắn lên `window` có thể vẫn giữ closure chứa tham chiếu panel, và một interval vẫn có thể gọi closure của nó.

Ngược lại, không phải mọi node bị tháo đều chắc chắn rò bộ nhớ. Node cùng listener chỉ trỏ vòng vào nhau nhưng không còn đường giữ từ chương trình đang sống có thể được thu gom. Rủi ro thực tế là đường giữ ngoài ý muốn và hoạt động không còn phù hợp. Không dùng câu “có vòng tham chiếu nên luôn rò” để thay cho việc tìm chủ sở hữu.

`dispose()` là hợp đồng do mã ứng dụng định nghĩa. Nó phải được gọi đúng lúc; trình duyệt không tự tìm phương thức này trên một object thông thường.

### Theo dõi hai nhánh của thao tác kết thúc

Cùng một lượt kết thúc cần xử lý cả nguồn công việc lẫn quyền công bố. Mũi tên dưới đây mô tả giao thức của ứng dụng, không phải một thứ tự garbage collection được trình duyệt bảo đảm.

```mermaid
flowchart TD
    End["Nơi quản lý yêu cầu kết thúc instance"] --> Active["Đánh dấu instance không còn hoạt động"]
    Active --> Version["Đổi mã phiên và bỏ job hiện hành"]
    Version --> Abort["Hủy tác vụ có hỗ trợ signal"]
    Abort --> Listeners["Gỡ nhóm listener của instance"]
    Listeners --> Schedules["Hủy interval, timeout và frame đang giữ"]
    Schedules --> Refs["Bỏ tham chiếu node và handle do mình sở hữu"]
    Refs --> Remove["Nơi quản lý tháo hoặc thay cây DOM"]
    Version --> Late["Một callback cũ có thể vẫn tới"]
    Late --> Guard{"Instance và mã phiên còn hợp lệ?"}
    Guard -->|Không| Ignore["Bỏ kết quả; không ghi vào cây cũ hay mới"]
    Guard -->|Có| Publish["Chỉ lượt hiện hành được công bố"]
```

## 2. Listener: kết thúc đúng đăng ký thay vì tạo callback khác

Khi dùng `removeEventListener()`, cần cùng target, tên sự kiện, **đúng đối tượng callback** và cùng giá trị `capture` của đăng ký cần gỡ. Một hàm mới có phần thân giống hệt không phải callback cũ.

```js
function mountCounter(button, output) {
  let clicks = 0;
  function onClick() {
    clicks += 1;
    output.textContent = String(clicks);
  }

  button.addEventListener("click", onClick, { capture: false });

  return function disposeCounter() {
    button.removeEventListener("click", onClick, false);
  };
}
```

Đối số options khi gỡ không cần là chính object options từng truyền khi thêm; điểm cần khớp ở đây là capture. Nếu đã đăng ký cùng callback ở cả capture `true` và `false`, đó là hai đăng ký khác nhau, cần xử lý riêng. `once: true` chỉ có nghĩa tự gỡ sau khi listener được gọi một lần, không thay thế cleanup khi thành phần bị bỏ trước sự kiện đó.

Một nhóm listener cùng vòng đời có thể dùng signal:

```js
function mountResizeIndicator(view, output) {
  const lifetime = new view.AbortController();
  function updateWidth() {
    output.textContent = String(view.innerWidth);
  }

  view.addEventListener("resize", updateWidth, {
    signal: lifetime.signal
  });
  updateWidth();

  return () => lifetime.abort();
}
```

Abort signal này gỡ listener được đăng ký với nó. Nó không tự hủy interval, animation frame hay mọi Promise của chương trình. Controller đã abort không trở lại trạng thái hoạt động; mỗi lượt mount cần một controller mới.

Trong môi trường không hỗ trợ hình thức đăng ký cần dùng, chọn một đường triển khai có gỡ callback tường minh và kiểm thử nó. Không chỉ bỏ options `signal` rồi vẫn để `dispose()` gọi `abort()` như thể cleanup còn hiệu lực. Hợp đồng listener và signal được mô tả trong [DOM Standard: EventTarget](https://dom.spec.whatwg.org/#interface-eventtarget).

## 3. Timer và frame: giữ handle đúng, chặn cả công việc đến muộn

Một timeout cần kết thúc có hai trạng thái bình thường: đã chạy hoặc còn đang chờ. Dùng `null` làm dấu “không giữ lịch nào” giúp phân biệt với một handle hợp lệ. Callback timeout có thể tự bỏ handle khi bắt đầu, nhưng chỉ làm vậy khi nó còn đại diện cho lượt đang giữ.

```js
function mountDebounce(view, input, output) {
  const lifetime = new view.AbortController();
  let active = true;
  let timeoutId = null;

  function onInput() {
    if (!active) return;
    if (timeoutId !== null) view.clearTimeout(timeoutId);
    timeoutId = view.setTimeout(() => {
      timeoutId = null;
      if (!active) return;
      output.textContent = input.value.trim();
    }, 250);
  }

  input.addEventListener("input", onInput, {
    signal: lifetime.signal
  });

  return function disposeDebounce() {
    if (!active) return;
    active = false;
    lifetime.abort();
    if (timeoutId !== null) view.clearTimeout(timeoutId);
    timeoutId = null;
  };
}
```

`250` ms là lựa chọn của bài thử, không phải bảo đảm callback chạy đúng thời khắc đó. Timeout không chứng minh người dùng đã nhập xong; đó là chính sách đợi yên của tính năng. Interval cũng không phải đồng hồ chính xác để đếm thời gian thực trôi qua. Khi tab bị trì hoãn hoặc máy bận, số callback và thời gian ngoài đời có thể lệch.

`requestAnimationFrame()` phù hợp để gom các lần render trong ví dụ bên dưới. Nó không làm công việc sống mãi cùng node và cũng không tự bị hủy chỉ vì node đã tháo. Hủy handle đang chờ và để callback kiểm tra instance còn được phép ghi. Nếu đang xây animation lặp tự lên lịch frame mới, cần dừng cả việc lên lịch tiếp, không chỉ hủy một handle đã chạy xong.

Không có cleanup nào quay ngược phần mã JavaScript đã thực thi. Một callback đang chạy đồng bộ không bị một controller ở lượt khác “ngắt giữa câu lệnh”. Cờ vòng đời và kiểm tra quyền công bố kết quả giúp giải quyết phần chương trình chạy tiếp về sau, không tạo ra cơ chế đa luồng tùy ý.

## 4. Tác vụ đang chờ: hủy và mất quyền công bố là hai điều kiện riêng

Hãy hỏi riêng:

1. Có thể yêu cầu công việc ngừng dùng tài nguyên không?
2. Nếu kết quả vẫn tới, instance này còn được phép dùng nó không?

Fetch có hỗ trợ signal. Một phép tính tùy chỉnh hoặc thư viện khác chỉ hủy được nếu nó thực sự xử lý giao thức đó. Bỏ qua một kết quả muộn không tự dừng request; gọi abort cũng không sửa được mọi bước ứng dụng đã hoàn thành trước đó.

Khi thay dữ kiện, có thể tăng mã phiên. Lượt cũ giữ mã của nó; trước khi ghi phải kiểm tra mã vẫn khớp. Khi dispose, cờ instance chuyển sang không hoạt động trước khi hủy các nguồn công việc. Nếu cleanup làm Promise bị reject, nhánh bắt lỗi vẫn không được sửa giao diện cũ.

Đặc biệt, không tạo một Promise chờ timer rồi chỉ `clearTimeout()` khi hủy mà không resolve hoặc reject Promise đó. Phần `await` có thể không kết thúc. Adapter tự viết cần có đường kết thúc cho cả thành công và hủy, đồng thời gỡ listener `abort` mà adapter đã thêm nếu nó hoàn tất trước khi bị hủy.

Khi triển khai bằng Fetch thật, xử lý lỗi HTTP và xác thực dữ liệu vẫn là các việc riêng. Signal không làm dữ liệu tự đúng; `response.ok` không bảo đảm JSON có cấu trúc mà giao diện cần. Sau những bước await, kiểm tra quyền công bố trước khi ghi. Xem [Fetch Standard: Fetch methods](https://fetch.spec.whatwg.org/#fetch-method).

## 5. Sản phẩm mẫu: panel có timer, debounce và lượt nạp mô phỏng

### Hợp đồng và đầu ra

Tạo **hai tệp** sau trong một thư mục thử nghiệm riêng, phục vụ bằng máy chủ HTTP tĩnh đang dùng cho môi trường học tập. Ví dụ chỉ chạy trong trang. Lượt “nạp” đợi timer rồi tạo một chuỗi từ tên bài, không gọi dịch vụ hoặc giả vờ đó là kết quả mạng thật.

Vỏ trang có nút “Tạo lại panel” và “Tháo panel”. Trong mỗi instance:

- Một nút tăng số bấm, mỗi lần bấm chỉ tăng một đơn vị.
- Một interval tăng **số nhịp callback**, không gọi đó là số giây đã trôi qua.
- Một ô tên được tóm tắt sau khoảng đợi yên 250 ms.
- Nút nạp tạo kết quả mô phỏng sau 700 ms; nạp lại hoặc sửa tên làm lượt cũ mất hiệu lực.
- Resize cập nhật chiều rộng viewport, được gom render bằng animation frame.
- Khi tháo, không còn nguồn công việc do panel cũ sở hữu và không có kết quả cũ ghi vào panel mới.

Mã yêu cầu môi trường có AbortController, options signal của listener và animation frame. Kiểm tra trên các trình duyệt mục tiêu trước khi dùng mẫu trong sản phẩm. Hai con số trễ chỉ là dữ kiện thí nghiệm.

### `index.html`

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Vòng đời panel bài học</title>
  <script src="./app.js" defer></script>
</head>
<body>
  <h1>Thử mount và tháo panel</h1>
  <p>
    <button id="mount-panel" type="button">Tạo lại panel</button>
    <button id="unmount-panel" type="button">Tháo panel</button>
  </p>
  <p id="shell-status" role="status">Chưa có panel.</p>
  <div id="panel-host"></div>

  <template id="panel-template">
    <section aria-label="Panel bài học">
      <h2>Bảng thử vòng đời</h2>
      <label>
        Tên bài
        <input data-role="name" value="Cây DOM" maxlength="60">
      </label>
      <p>
        <button data-role="count" type="button">Tăng số bấm</button>
        <button data-role="load" type="button">Nạp mô phỏng</button>
      </p>
      <p>Số bấm: <output data-role="clicks">0</output></p>
      <p>Nhịp timer: <output data-role="ticks">0</output></p>
      <p data-role="input-summary"></p>
      <p data-role="status" role="status"></p>
      <p data-role="result"></p>
      <pre data-role="report"></pre>
    </section>
  </template>
</body>
</html>
```

### `app.js`

```js
"use strict";

function waitForDemo(view, milliseconds, signal) {
  return new Promise((resolve, reject) => {
    if (signal.aborted) {
      reject(signal.reason);
      return;
    }

    let timerId = null;
    function onAbort() {
      if (timerId !== null) view.clearTimeout(timerId);
      timerId = null;
      signal.removeEventListener("abort", onAbort);
      reject(signal.reason);
    }

    timerId = view.setTimeout(() => {
      timerId = null;
      signal.removeEventListener("abort", onAbort);
      resolve();
    }, milliseconds);
    signal.addEventListener("abort", onAbort, { once: true });
  });
}

function mountLessonPanel(root, instanceNumber) {
  if (!root || !root.ownerDocument.defaultView) {
    throw new Error("Không có tài liệu hoặc Window của panel.");
  }
  const view = root.ownerDocument.defaultView;
  const container = root.parentElement;
  if (!container || !root.isConnected ||
      container.firstElementChild !== root ||
      container.childElementCount !== 1) {
    throw new Error("Panel phải là con duy nhất của vùng sở hữu.");
  }

  function one(role, tag) {
    const matches = root.querySelectorAll(`[data-role="${role}"]`);
    if (matches.length !== 1 || matches[0].localName !== tag) {
      throw new Error(`Cần đúng một ${tag} cho ${role}.`);
    }
    return matches[0];
  }

  // Kiểm tra đủ cấu trúc trước khi đăng ký bất kỳ tài nguyên nào.
  let refs = {
    name: one("name", "input"),
    count: one("count", "button"),
    load: one("load", "button"),
    clicks: one("clicks", "output"),
    ticks: one("ticks", "output"),
    inputSummary: one("input-summary", "p"),
    status: one("status", "p"),
    result: one("result", "p"),
    report: one("report", "pre")
  };
  const lifetime = new view.AbortController();
  let active = true;
  let intervalId = null;
  let debounceId = null;
  let frameId = null;
  let job = null;
  let generation = 0;
  const state = {
    clicks: 0,
    ticks: 0,
    width: view.innerWidth,
    inputSummary: "Chưa có lượt nhập mới.",
    status: "Panel đã sẵn sàng.",
    result: ""
  };

  function isCurrent() {
    return active && root !== null && root.isConnected &&
      root.parentElement === container &&
      container.firstElementChild === root &&
      container.childElementCount === 1;
  }

  function snapshot() {
    return {
      instanceNumber,
      active,
      clicks: state.clicks,
      ticks: state.ticks,
      viewportWidth: state.width,
      pendingJob: job !== null,
      pendingDebounce: debounceId !== null,
      pendingFrame: frameId !== null,
      intervalOwned: intervalId !== null
    };
  }

  function render() {
    if (!isCurrent()) return;
    refs.clicks.textContent = String(state.clicks);
    refs.ticks.textContent = String(state.ticks);
    refs.inputSummary.textContent = state.inputSummary;
    refs.status.textContent = state.status;
    refs.result.textContent = state.result;
    refs.report.textContent = JSON.stringify(snapshot(), null, 2);
  }

  function scheduleRender() {
    if (!isCurrent() || frameId !== null) return;
    frameId = view.requestAnimationFrame(() => {
      frameId = null;
      render();
    });
  }

  function cancelJob() {
    generation += 1;
    const previous = job;
    job = null;
    if (previous !== null) previous.abort();
  }

  function onCount() {
    if (!isCurrent()) return;
    state.clicks += 1;
    scheduleRender();
  }

  function onInput() {
    if (!isCurrent()) return;
    cancelJob();
    state.result = "";
    state.status = "Tên đã đổi; cần nạp lại nếu muốn có kết quả.";
    if (debounceId !== null) view.clearTimeout(debounceId);
    debounceId = view.setTimeout(() => {
      debounceId = null;
      if (!isCurrent()) return;
      const name = refs.name.value.trim();
      state.inputSummary = name.length >= 1 && name.length <= 60
        ? `Tên sau trim có ${name.length} đơn vị UTF-16.`
        : "Tên cần có 1–60 đơn vị UTF-16 sau trim.";
      scheduleRender();
    }, 250);
    scheduleRender();
  }

  async function onLoad() {
    if (!isCurrent()) return;
    const name = refs.name.value.trim();
    cancelJob();
    state.result = "";
    if (name.length < 1 || name.length > 60) {
      state.status = "Tên cần có 1–60 đơn vị UTF-16 sau trim.";
      scheduleRender();
      return;
    }

    const controller = new view.AbortController();
    const token = generation;
    job = controller;
    state.status = "Đang đợi tác vụ mô phỏng.";
    scheduleRender();
    try {
      await waitForDemo(view, 700, controller.signal);
      if (!isCurrent() || controller.signal.aborted ||
          token !== generation) return;
      state.result = `Đã chuẩn bị bản xem trước cho: ${name}`;
      state.status = "Tác vụ mô phỏng hoàn tất.";
      scheduleRender();
    } catch (error) {
      if (!isCurrent() || controller.signal.aborted ||
          token !== generation) return;
      state.status = "Tác vụ gặp lỗi; có thể thử lại.";
      view.console.error(error);
      scheduleRender();
    } finally {
      if (job === controller) job = null;
    }
  }

  function onResize() {
    if (!isCurrent()) return;
    state.width = view.innerWidth;
    scheduleRender();
  }

  function dispose() {
    if (!active) return;
    // Thu hồi quyền ghi trước khi phát tín hiệu hủy.
    active = false;
    cancelJob();
    lifetime.abort();
    if (intervalId !== null) view.clearInterval(intervalId);
    if (debounceId !== null) view.clearTimeout(debounceId);
    if (frameId !== null) view.cancelAnimationFrame(frameId);
    intervalId = null;
    debounceId = null;
    frameId = null;
    state.result = "";
    refs = null;
    root = null;
  }

  try {
    refs.count.addEventListener("click", onCount, {
      signal: lifetime.signal
    });
    refs.load.addEventListener("click", onLoad, {
      signal: lifetime.signal
    });
    refs.name.addEventListener("input", onInput, {
      signal: lifetime.signal
    });
    view.addEventListener("resize", onResize, {
      signal: lifetime.signal
    });
    intervalId = view.setInterval(() => {
      if (!isCurrent()) return;
      state.ticks += 1;
      scheduleRender();
    }, 1000);
    render();
  } catch (error) {
    dispose();
    throw error;
  }

  return { dispose, snapshot };
}

// Điểm vào của vỏ trang: các listener dưới đây sống cùng trang thử nghiệm.
(() => {
  const host = document.getElementById("panel-host");
  const template = document.getElementById("panel-template");
  const mountButton = document.getElementById("mount-panel");
  const unmountButton = document.getElementById("unmount-panel");
  const status = document.getElementById("shell-status");
  if (!host || !template || !mountButton || !unmountButton || !status ||
      template.localName !== "template") {
    throw new Error("Thiếu cấu trúc của vỏ trang.");
  }

  let instance = null;
  let serial = 0;

  function unmount() {
    if (instance !== null) {
      const previous = instance;
      instance = null;
      previous.dispose();
    }
    host.replaceChildren();
    status.textContent = "Panel đã tháo; có thể tạo một instance mới.";
  }

  function mount() {
    unmount();
    host.append(template.content.cloneNode(true));
    try {
      instance = mountLessonPanel(host.firstElementChild, ++serial);
      status.textContent = `Đang dùng instance ${serial}.`;
    } catch (error) {
      host.replaceChildren();
      status.textContent = "Không khởi tạo được panel; xem Console.";
      console.error(error);
    }
  }

  mountButton.addEventListener("click", mount);
  unmountButton.addEventListener("click", unmount);
  mount();
})();
```

### Đọc kết quả của đúng vòng đời

Khi mở trang, vỏ trang tạo instance `1`. Bấm tăng ba lần: số bấm trở thành `3`. Nhịp timer tăng theo số callback đã nhận, không theo số lần tạo lại panel. Báo cáo có `intervalOwned: true`; đó là trạng thái handle do chương trình quản lý, không phải công cụ kiểm kê bộ nhớ của trình duyệt.

Nhập tên mới liên tục. Mỗi lượt input hủy debounce trước đó, chỉ giữ lịch mới nhất. Tên hợp lệ được nạp bằng nút riêng; thao tác nhập không tự nạp. Bấm nạp rồi ngay lập tức sửa tên: trạng thái báo tên đã đổi, lượt cũ bị hủy và không công bố bản xem trước cho tên cũ.

Bấm nạp rồi bấm “Tháo panel” trước khi công việc hoàn thành. Host rỗng và thông báo của **vỏ trang** vẫn tồn tại. Không có yêu cầu nào rằng phải chờ đủ 700 ms mới tháo được. Bấm “Tạo lại panel”: instance mới có số serial mới, clicks và ticks bắt đầu lại; resize hoặc bấm nút không làm callback của instance cũ cùng cập nhật.

### Các quyết định làm cleanup kiểm chứng được

- **Cùng một nơi sở hữu mount và tháo:** vỏ trang giữ đúng một `instance`, bỏ tham chiếu đó rồi dispose instance cũ trước khi tháo node. Không lưu mọi instance vào một mảng lịch sử.
- **Một controller cho listener, một controller cho lượt nạp:** sửa tên chỉ hủy công việc hiện hành, không làm chết mọi listener của panel. Dispose kết thúc cả hai nhóm theo đúng trách nhiệm.
- **Thu hồi quyền ghi trước:** `active = false` được đặt trước abort. Nhánh catch của Promise cũ có thể chạy sau đó nhưng không được chạm vào `refs` đã giải phóng.
- **Hủy lịch và chặn kết quả cùng tồn tại:** clear timeout giải phóng lịch của demo; generation bảo vệ ý định dùng kết quả. Adapter thật có thể có cơ chế hủy khác nên không loại bỏ guard chỉ vì demo hủy được timer.
- **Bỏ các cạnh giữ node do instance quản lý:** sau cleanup, `refs` và `root` không còn trỏ vào cây panel. Snapshot trả dữ kiện primitive, không trả cả node hay callback ra ngoài.

`dispose()` gọi lặp là no-op. Nó không tự tháo host hoặc listener của nút điều khiển ngoài panel. Nếu một instance bị giữ lại ở nơi khác, object vẫn có thể tồn tại; cleanup chỉ kết thúc tài nguyên mà hợp đồng này sở hữu, không ép garbage collector chạy.

### Nhánh biên nên thử riêng

Tháo khi vừa gõ, khi đang chờ nạp và khi vừa resize. Sau đó tạo lại rồi bấm tăng đúng một lần. Bản mới phải hiển thị `1`; không có thông báo từ tên thuộc bản cũ. Không cần dựa vào việc tab “có vẻ yên” để kết luận, hãy dùng số bấm, serial và dữ kiện công việc trong đúng instance.

Trong một bản sao HTML, đổi `data-role="report"` thành tên khác. Khởi tạo phải báo thiếu `pre` và không giữ một interval mới. Sửa lại thuộc tính rồi tải lại trang sạch. Không biến vùng bắt buộc thành tùy chọn chỉ để che lỗi khởi tạo.

Nếu một đoạn mã ngoài tự tháo root mà không gọi dispose, guard chặn ghi nhưng interval vẫn được giữ cho tới khi vỏ trang gọi cleanup. Đây là giới hạn có chủ đích của hợp đồng: nơi sở hữu vòng đời phải phối hợp, không thể thay mọi trách nhiệm bằng `isConnected`.

## 6. Tài nguyên khác cũng cần cặp khởi tạo và kết thúc

Một widget thực tế có thể thêm observer, đăng ký store, kết nối hoặc Blob URL. Với mỗi nguồn, tìm đúng API giải phóng và quyết định nó là của instance hay dùng chung. [`MutationObserver.disconnect()`](https://dom.spec.whatwg.org/#dom-mutationobserver-disconnect), hàm unsubscribe của thư viện và [`URL.revokeObjectURL()`](https://w3c.github.io/FileAPI/#dfn-revokeObjectURL) không bị gọi tự động chỉ vì listener của panel đã dùng signal.

Ví dụ, nơi nhận một hàm unsubscribe có thể trả nó từ mount và gọi trong dispose. Với nhiều hàm dọn độc lập, cần cơ chế để một hàm dọn ném lỗi không ngăn các hàm còn lại; ghi nhận từng lỗi thay vì lờ đi việc giải phóng thất bại. Không tạo bộ quản lý quá tổng quát trước khi biết các tài nguyên thật; demo chỉ giữ những handle mà nó thực sự tạo.

Với Fetch, signal được truyền tới thao tác bắt đầu request, và phần đọc body cũng phải xử lý lỗi hoặc hủy. Không dùng bộ điều khiển listener đã bị abort để khởi động một request mới sau remount. Mỗi lượt mới cần một hợp đồng mới, không phải đổi lại thuộc tính của signal cũ.

Đừng dùng `WeakRef`, finalizer hay một phép kiểm tra bộ nhớ làm nơi sở hữu cleanup bắt buộc của hành vi. Nút, timer và tác vụ cần ngừng theo vòng đời ứng dụng, không chờ một thời điểm thu gom không được bảo đảm. Có thể kiểm tra retained objects bằng công cụ bộ nhớ, nhưng đó là công cụ chẩn đoán bổ sung.

## 7. Chẩn đoán bằng nguồn giữ và lượt tái hiện

Khi lỗi xuất hiện sau nhiều lần mở/đóng, ghi bốn dữ kiện: số instance đã tạo, mỗi instance đăng ký nguồn nào, cleanup nào đã được gọi và callback đến từ lượt nào. Log một nhãn primitive cho lượt thử thường rõ hơn log cả node; node bị giữ trong công cụ debug cũng có thể làm việc quan sát bộ nhớ khác với phiên bình thường.

Một trình tự thử có ích:

1. Tải lại bản gốc, bấm tăng một lần để có mốc đầu `1`.
2. Tạo lại năm lần; chỉ ở lần cuối bấm tăng một lần. Kết quả phải vẫn là `1`, không phải số lượt mount.
3. Bắt đầu nạp, tháo ngay, tạo lại. Chờ đủ để một tác vụ cũ nếu còn tồn tại có cơ hội hoàn thành; bản mới không có dữ liệu cũ.
4. Gõ và resize rồi tháo. Trong test harness, đối chiếu số handle còn thuộc instance; trong trình duyệt, quan sát log hoặc breakpoint đúng callback thay vì chỉ nhìn giao diện rỗng.
5. Nếu kiểm tra bộ nhớ, so sánh những lần lặp có cùng thao tác và chốt lý do giữ qua retaining path. Một lần tăng usage không tự chứng minh rò, cũng như số usage giảm không chứng minh cleanup hành vi đã đúng.

Không dọn bằng cách xóa một mảng bất kỳ rồi coi mọi closure đã mất tham chiếu. Hãy tìm từ nguồn sống: Window listener, timer, subscriber, cache, tác vụ và object mà manager đang giữ. Trong ví dụ, ba nơi quan trọng là listener trên `view`, interval và biến `instance` của vỏ trang.

## Lỗi thường gặp và cách sửa

Mỗi ca cần một vòng đời hoặc fixture sạch. Đối chiếu nguồn tài nguyên thật sự còn đăng ký với quyền ghi của callback; một field bằng null chưa chứng minh API hủy đã được gọi.

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa có thể kiểm chứng |
| --- | --- | --- |
| Chỉ gọi remove trên root rồi cho rằng resize và interval cũng kết thúc. | Nguồn sống nằm ngoài cây con; callback hoặc closure vẫn có thể giữ instance. | Manager gọi dispose trước khi tháo. Sau nhiều lần tạo lại, xác nhận chỉ một listener resize và một interval của panel hiện hành. |
| Gỡ listener bằng một arrow function mới có cùng thân. | Đó là đối tượng callback khác; đăng ký cũ vẫn khớp khi sự kiện tới. | Giữ callback ban đầu và đúng capture, hoặc nhóm bằng một signal mới cho lượt mount. Bấm một lần sau cleanup phải không tăng bộ đếm của lượt cũ. |
| Dùng once để thay toàn bộ cleanup. | Nếu sự kiện chưa từng xảy ra, đăng ký một-lần vẫn có thể còn sống. | Gỡ hoặc abort khi vòng đời kết thúc, kể cả chưa nhận sự kiện. Thử tháo trước lần resize đầu tiên. |
| Dùng một controller cho cả listener panel và mỗi lượt nạp. | Hủy nạp có thể gỡ luôn nút nhập; tái dùng signal đã abort không mở được vòng đời mới. | Tách lifetime controller khỏi job controller. Sửa tên khi đang nạp phải hủy job nhưng nút tăng và input của panel vẫn dùng được. |
| Chỉ clear timeout mà để Promise của adapter luôn pending. | Chuỗi await không có đường kết thúc khi hủy; finally và việc dọn tiếp theo có thể chưa chạy. | Adapter reject hoặc resolve theo giao thức hủy đã chọn, đồng thời gỡ abort listener. Trong demo, abort phải xóa timer và làm Promise reject. |
| Chỉ đặt handle bằng null, hoặc hủy frame đã chạy mà vẫn tự lên lịch frame tiếp. | Mất dấu tài nguyên không đồng nghĩa dừng nguồn; vòng tự lên lịch tiếp tục tạo công việc. | Gọi đúng clear/cancel trên handle còn sở hữu, chặn lịch mới bằng cờ vòng đời, rồi mới bỏ handle. Kiểm tra cả sổ lịch mock lẫn snapshot. |
| Callback cũ trong finally xóa job của lượt mới, hoặc catch báo lỗi của instance đã tháo. | Cleanup của một lượt ghi vào trạng thái do lượt khác sở hữu; giao diện mới bị đổi sai. | finally chỉ xóa khi job vẫn chính là controller của lượt đó; trước ghi kiểm tra active, mã phiên và vùng đích. Cho hai lượt hoàn thành ngược thứ tự để kiểm chứng. |

## Bài thực hành

Các ca sau độc lập, không cần quyền thiết bị hay dịch vụ mạng. Dùng test harness hoặc bản sao học tập có bộ lịch điều khiển được; không đòi trình duyệt phải chạy timer đúng một thời điểm thực.

1. **Khớp đăng ký.** Trên một EventTarget mới, đăng ký cùng callback onPing cho sự kiện ping ở capture false và true. Gỡ bằng một arrow function mới ở false, phát một sự kiện; sau đó gỡ đúng onPing ở false rồi phát lần nữa. Ghi số lần callback được gọi ở từng lượt và cách gỡ hết đăng ký còn lại.
2. **Cleanup gọi lặp.** Mount một panel hợp lệ với sổ lịch mock. Gõ tên để có debounce, resize để có frame chờ, bắt đầu nạp để có timer job rồi gọi dispose hai lần, chưa tháo root. Nộp snapshot, số lịch còn trong từng sổ và số callback resize còn đăng ký. Giải thích vì sao giữ root trong cây không làm instance hoạt động lại.
3. **Kết quả tới ngược thứ tự.** Trong bản sao harness, thay adapter nạp bằng hai Promise do test chủ động hoàn tất; adapter cố ý không dừng khi signal bị abort. Bắt đầu A với tên DOM, sau đó B với tên Sự kiện. Cho A hoàn tất trước, ghi trạng thái pending và kết quả; cho B hoàn tất sau rồi ghi kết quả. Nêu thêm điều kiện nếu dispose trước khi cả hai hoàn tất.
4. **Khởi tạo thất bại.** Dùng một bản sao thiếu vùng report. Ghi số listener trên Window và số interval trước mount, gọi mount rồi bắt lỗi, ghi các tổng sau. Yêu cầu đầu ra là lỗi cấu trúc rõ ràng và không thêm nguồn của panel thất bại. Không tự tạo một report ở vị trí khác để sửa test.
5. **Phân chia quyền sở hữu.** Vỏ trang có hai nút mở/đóng dùng listener sống cùng trang. Panel giữ một interval và một subscription dùng riêng; nó chỉ mượn một kết nối dùng chung do manager quản lý. Lập bảng thứ tự kết thúc khi tháo panel và nêu tài nguyên nào được giữ. Nếu unsubscribe có thể ném lỗi, đề xuất cách vẫn thử dọn các nguồn độc lập và báo lại lỗi.

<details>
<summary>Đáp án gợi ý cho bài thực hành</summary>

1. Lượt phát đầu gọi onPing hai lần: arrow mới không khớp callback nào, còn hai giá trị capture tạo hai đăng ký. Lượt sau gọi một lần vì chỉ đăng ký false đã bị gỡ. Gọi removeEventListener với onPing và true để gỡ phần còn lại; phát lần kế tiếp phải không gọi callback. Object options khi gỡ không cần trùng định danh, nhưng target, type, callback và capture phải đúng.
2. Snapshot có active false, pendingJob/pendingDebounce/pendingFrame/intervalOwned đều false; sổ timeout, interval và frame do instance sở hữu đều rỗng, không còn listener resize của panel. Phải kiểm tra sổ mock, không chỉ field báo cáo. Lần dispose thứ hai không ném và không tạo thêm lịch. Root còn nối cũng không vượt được điều kiện active, nên không có quyền ghi mới.
3. Sau A, không công bố kết quả DOM và job phải vẫn là B: signal hoặc mã phiên của A đã không còn hợp lệ, finally của A không được xóa controller B. Sau B, thông báo kết quả mang tên Sự kiện và pendingJob false. Nếu dispose trước khi hoàn tất thì cả hai đều không ghi; active false bảo vệ cả khi adapter không hợp tác. Test này chứng minh quyền công bố, không chứng minh adapter đã giải phóng tài nguyên.
4. Cần lỗi yêu cầu đúng một pre cho report; số listener resize và số interval phải bằng mức trước mount. Demo kiểm tra tất cả refs trước khi đăng ký nguồn, nên lỗi không đi qua trạng thái panel hoạt động một phần. Nếu một lỗi xảy ra sau bước đăng ký trong try, catch phải gọi dispose trước khi ném lại. Hai điểm bảo vệ khác nhau và đều cần giữ.
5. Thu hồi active và quyền công bố, hủy job của panel, gỡ listener riêng, clear interval, gọi unsubscribe riêng, bỏ tham chiếu rồi manager tháo cây. Giữ listener hai nút vỏ trang và kết nối dùng chung; một panel không được đóng thứ nó chỉ mượn. Với các disposer độc lập, gọi từng cái trong try/catch riêng, gom lỗi và báo sau khi đã thử hết; vẫn bỏ handle đã kết thúc nhưng không báo cleanup thành công nếu một nguồn chưa được xác nhận dọn. Quy tắc retry cho disposer thất bại phải theo hợp đồng của nguồn đó, không gọi lại mù quáng mọi hàm đã thành công.

</details>

## Câu hỏi tự kiểm tra

1. Root đã bị tháo khỏi DOM nhưng callback resize còn đăng ký trên Window. Vì sao việc cây con biến mất không đủ để chứng minh instance không còn được giữ?
2. once và signal giải quyết các điều kiện kết thúc khác nhau thế nào khi sự kiện chưa từng xảy ra?
3. Sau abort, có thể dùng lại chính signal ấy để đại diện cho một lượt mount mới không? Vì sao?
4. Vì sao một yêu cầu hủy tài nguyên không thay thế được guard active/mã phiên trước khi ghi kết quả?
5. Sau nhiều vòng mở/đóng, bộ đếm tăng đúng một lần nhưng memory usage có dao động. Có thể kết luận ngay là có hoặc không có rò bộ nhớ không? Cần thêm bằng chứng gì?
6. dispose của panel có cần tự xóa host và gỡ listener của vỏ trang không? Điều gì quyết định phạm vi của nó?

<details>
<summary>Đáp án gợi ý cho câu hỏi tự kiểm tra</summary>

1. Window vẫn sống và có thể giữ callback, callback lại giữ closure liên quan tới panel. Tháo node chỉ đổi quan hệ cây, không gỡ đăng ký trên một target khác; phải tìm retaining path và đối chiếu cleanup thực tế.
2. once kết thúc đăng ký khi callback được gọi một lần; signal có thể kết thúc cả nhóm trước khi có sự kiện. Một listener once chưa từng chạy vẫn cần kết thúc theo vòng đời nếu nguồn còn sống và thành phần đã bị bỏ.
3. Không. Signal đã abort giữ trạng thái đó; instance mới tạo controller mới. Đổi biến bên ngoài sang root khác không làm signal cũ hay đăng ký cũ trở lại hoạt động.
4. API hoặc adapter có thể chỉ hủy một phần, không hợp tác hoặc đã chuyển sang bước tiếp theo. Guard xác định ai còn được phép công bố; hủy giảm công việc/tài nguyên, còn guard ngăn kết quả lỗi thời, nên cần kiểm chứng riêng hai trách nhiệm.
5. Chưa thể kết luận. Số lần callback kiểm tra hành vi, không kiểm kê mọi đối tượng; memory usage cũng chịu cache, thu gom và tác động công cụ debug. Cần lượt tái hiện tương đương, các nguồn đăng ký còn sống và retaining path của đối tượng không còn cần, tránh lấy một số đo đơn lẻ làm bằng chứng.
6. Không mặc định. Trong demo, manager sở hữu host và hai nút vỏ trang, panel chỉ kết thúc nguồn của chính instance rồi bỏ tham chiếu của nó. Phạm vi được định nghĩa bởi hợp đồng sở hữu, không bởi việc các node tình cờ nằm gần nhau trên màn hình.

</details>

## Checklist nghiệm thu

- [ ] Mỗi tài nguyên có chủ sở hữu, dấu vết/handle và điểm kết thúc được ghi rõ.
- [ ] Gỡ listener bằng đúng target, type, callback và capture, hoặc bằng signal thật sự được hỗ trợ.
- [ ] Mỗi lượt mount có lifetime controller mới; mỗi lượt job có controller hoặc mã phiên riêng.
- [ ] Thu hồi quyền ghi trước khi abort để catch hoặc callback muộn không dùng refs đã giải phóng.
- [ ] Interval, debounce và frame đang giữ đều được hủy bằng API tương ứng, không chỉ gán null.
- [ ] Adapter chờ có đường kết thúc khi hủy và gỡ abort listener khi đã hoàn tất bình thường.
- [ ] finally của lượt cũ chỉ xóa trạng thái mà chính lượt đó còn sở hữu.
- [ ] dispose gọi lặp không tạo công việc mới, không ném vì refs đã null và không hủy tài nguyên dùng chung.
- [ ] Lỗi cấu trúc được chặn trước đăng ký; lỗi khởi tạo muộn có đường dọn nguồn đã đăng ký.
- [ ] Nhiều vòng tạo/tháo giữ đúng số handler của bản mới; tác vụ cũ không đổi nội dung mới.

## Ghi nhớ

Tháo giao diện là một chuyển đổi quyền sở hữu, không chỉ là một phép sửa cây. Một thiết kế dễ kiểm chứng giữ rõ handle, kết thúc nguồn công việc của instance, chặn kết quả cũ và bỏ các tham chiếu do nó quản lý. Chỉ sau đó nơi sở hữu mới tháo hoặc thay cây DOM và bắt đầu vòng đời mới.

## Tài liệu tham khảo

- [WHATWG DOM Standard: EventTarget](https://dom.spec.whatwg.org/#interface-eventtarget) — tra cách đăng ký, khớp callback/capture khi gỡ và options signal của listener.
- [WHATWG DOM Standard: Aborting ongoing activities](https://dom.spec.whatwg.org/#aborting-ongoing-activities) — tra AbortController, AbortSignal và trách nhiệm của API tích hợp cơ chế hủy.
- [WHATWG HTML Standard: Timers](https://html.spec.whatwg.org/multipage/timers-and-user-prompts.html#timers) — tra handle, hủy timer và giới hạn của việc suy thời điểm từ độ trễ đặt lịch.
- [WHATWG HTML Standard: Animation frames](https://html.spec.whatwg.org/multipage/imagebitmap-and-animations.html#animation-frames) — tra cặp requestAnimationFrame/cancelAnimationFrame.
- [WHATWG Fetch Standard: Fetch methods](https://fetch.spec.whatwg.org/#fetch-method) — tra việc signal tham gia vòng đời request và hủy lời gọi Fetch.
- [ECMAScript Language Specification: Managing memory](https://tc39.es/ecma262/multipage/managing-memory.html) — tra ranh giới của WeakRef và FinalizationRegistry, không thay cleanup hành vi bằng thời điểm thu gom.
