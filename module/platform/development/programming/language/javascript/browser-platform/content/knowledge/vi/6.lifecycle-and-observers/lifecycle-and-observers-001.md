# Khởi tạo ứng dụng an toàn theo document.readyState

> **Trọng tâm bài học:** Chọn đúng nhánh khởi tạo khi script đến trước hoặc sau lúc HTML ban đầu được phân tích xong. **Nguyên tắc cốt lõi:** `document.readyState` chỉ mở cổng điều kiện tài liệu; việc xác thực cấu trúc, chờ dữ liệu và bảo đảm một chủ sở hữu mount phải được thiết kế riêng.

## Mục tiêu học tập

- Phân biệt ba giá trị `loading`, `interactive`, `complete` mà không suy rộng thành trạng thái sẵn sàng của ứng dụng.
- Viết cổng DOM có cả nhánh đăng ký `DOMContentLoaded` và nhánh chạy ngay cho mã đến muộn.
- Thiết kế một controller chia sẻ Promise để nhiều lời gọi `start()` không tạo lượt mount trùng.
- Kiểm tra cấu trúc, dữ liệu và danh tính đích trước khi gắn hành vi hoặc công bố kết quả bất đồng bộ.
- Kiểm chứng lỗi dữ liệu, dừng trong khi tải và thay root bằng các ca thử có đầu vào, đầu ra tách biệt.

Một bảng bài học có thể được nạp bằng script ở đầu trang, bằng module được import khi người dùng mở tính năng hoặc bằng mã gắn thêm sau khi trang đã tải. Cùng một hàm `mount()` nhưng thời điểm gọi khác nhau có thể tạo ba lỗi: truy vấn phần tử quá sớm, chờ một sự kiện đã qua hoặc gắn nhiều listener lên cùng giao diện.

Bài này đặt việc khởi tạo trong hợp đồng của một ứng dụng JavaScript chạy trong trình duyệt: trước tiên xác định tài liệu nào cần dùng, sau đó xác định phụ thuộc của tính năng và ai sở hữu lượt mount. `document.readyState` là một đầu vào cho quyết định đó, không phải trạng thái tổng hợp của mọi dữ liệu, ảnh, font và thành phần trên trang.

## 1. Chọn điều kiện sẵn sàng theo công việc cần làm

Giả sử tính năng cần tìm `section#lesson-app`, đọc cấu hình và gắn hành vi cho hai nút. Có ít nhất ba câu hỏi riêng:

| Câu hỏi | Bằng chứng phù hợp cho ví dụ | Không được suy ra chỉ từ bằng chứng ấy |
| --- | --- | --- |
| HTML ban đầu đã được phân tích tới cuối chưa? | Trạng thái của đúng Document hoặc mốc DOM tương ứng | JSON nghiệp vụ hợp lệ |
| Nút bắt buộc có đúng trong vùng sở hữu không? | Kiểm tra cấu trúc ở lúc mount | Cấu trúc sẽ không bao giờ bị thay |
| Dữ liệu khởi tạo đã dùng được chưa? | Promise của bộ nạp cùng bước xác thực | Mọi tài nguyên trên trang đã tải |
| Giao diện đã được mount đúng một lần chưa? | Sổ trạng thái của chủ sở hữu instance | Một sự kiện trình duyệt có `once` |
| Kết quả vừa về còn được phép ghi không? | Kiểm tra lượt hiện hành và đích hiện hành | Biến còn truthy hoặc node còn ở đâu đó trong DOM |

Đừng bắt đầu bằng câu “nên dùng sự kiện nào?”. Hãy viết điều kiện nhỏ hơn: **HTML ban đầu đã phân tích xong, cấu trúc đúng, cấu hình hợp lệ và instance chưa bị dừng**. Khi điều kiện được gọi đúng tên, lựa chọn API trở nên dễ kiểm chứng.

Các quy tắc trong bảng là thiết kế của ví dụ học tập. Chúng không đặt ra một sự kiện “ứng dụng sẵn sàng” chung cho mọi website. Ứng dụng có thể công bố Promise riêng cho từng tính năng hoặc một trạng thái quan sát được do chính nó quản lý.

## 2. Đọc readyState mà không gán thêm lời bảo đảm

Với một trang HTML tải theo luồng thông thường, ba giá trị cần phân biệt là:

- `loading`: tài liệu còn đang được phân tích. Một phần tử nằm trước script có thể đã tồn tại, nhưng không được dựa vào đó để suy mọi phần tử HTML ban đầu đều có.
- `interactive`: quá trình phân tích đã hoàn thành. Không dùng giá trị này để kết luận mọi script khác đã làm xong công việc của chúng.
- `complete`: quá trình tải tài liệu đã đi tới mốc hoàn tất tương ứng. Đây vẫn không phải kết quả của các tác vụ nghiệp vụ được ứng dụng bắt đầu về sau.

`readystatechange` phản ánh lần chuyển trạng thái; nó không phát lại toàn bộ lịch sử cho listener đến muộn. Đọc `doc.readyState` tại lúc mã thực sự chạy rồi chọn đường đi sẽ khác với chỉ đăng ký một sự kiện. Nguồn định nghĩa là [HTML Standard: Reporting document loading status](https://html.spec.whatwg.org/multipage/dom.html#current-document-readiness).

Một đoạn quan sát nhỏ:

```javascript
console.log({
  url: document.URL,
  readyState: document.readyState,
  rootPresent: document.getElementById("lesson-app") !== null
});
```

Ba trường trả lời ba câu hỏi khác nhau. `rootPresent: true` khi `loading` không chứng minh phần cuối của root đã xuất hiện. `readyState: "complete"` cùng `rootPresent: false` cũng không nhất thiết là lỗi chờ: có thể script đang chạy trong iframe khác, ID đã đổi hoặc root do một renderer khác tạo sau đó.

Nếu root được router chèn vào lúc chuyển màn hình, dùng tín hiệu hoàn thành của router hoặc gọi `mount(root)` sau thao tác chèn. Readiness của tài liệu không thay hợp đồng đó. Không đặt vòng lặp chờ ID mãi mãi để biến lỗi cấu trúc thành một trang im lặng.

## 3. Nhánh đến sớm và nhánh đến muộn cần cùng một điểm vào

Khi chỉ cần cây HTML ban đầu, mẫu thường dùng là:

```javascript
function whenInitialDOMIsParsed(doc, callback) {
  if (doc.readyState === "loading") {
    doc.addEventListener("DOMContentLoaded", callback, { once: true });
  } else {
    callback();
  }
}
```

Mã nạp sớm đăng ký mốc phù hợp. Mã nạp khi tài liệu không còn `loading` không chờ lại một lần tải mới. Trong quá trình tải HTML bình thường, `DOMContentLoaded` được lập lịch sau bước kết thúc phân tích và xử lý nhóm script tương ứng; `load` có điều kiện khác. Đối chiếu thuật toán tại [HTML Standard: The end](https://html.spec.whatwg.org/multipage/parsing.html#the-end).

### Vì sao không có khoảng hở “kiểm tra xong rồi lỡ mất sự kiện”?

Trong đoạn đồng bộ trên, mã không nhường quyền điều khiển giữa đọc trạng thái và đăng ký listener. Một task khác không chen ngang để phát mốc tải tự nhiên vào giữa hai câu lệnh ấy. Đây là lý do dùng nhánh đồng bộ nhỏ, thay vì `await` hoặc hẹn một timer trước khi gắn listener. Mô hình task của nền tảng được mô tả trong [HTML Standard: Event loops](https://html.spec.whatwg.org/multipage/webappapis.html#event-loops).

Bảo đảm đó không có nghĩa mọi đoạn mã đồng bộ bất kỳ đều là một giao dịch không có tác dụng phụ. Ví dụ không gọi callback do bên ngoài cung cấp ở giữa bước kiểm tra và đăng ký; không dùng một getter tự viết có hành vi riêng để mô phỏng Document thật. Cũng không tự `dispatchEvent()` một `DOMContentLoaded` giả để “làm tài liệu sẵn sàng”: sự kiện tổng hợp không làm parser hoàn tất và có thể đánh thức mã khác vào lúc sai.

### Điều mà nhánh else không khẳng định

`interactive` có thể được quan sát trước khi `DOMContentLoaded` phát. Nếu tính năng chỉ cần những node HTML ban đầu, chạy ở nhánh này là có chủ đích. Nếu nó cần một thư viện hoặc bước cấu hình khác, phải biểu đạt phụ thuộc ấy riêng. Không diễn giải nhánh `else` thành “mọi listener DOMContentLoaded khác đã chạy”.

Cũng không dùng `if (doc.readyState === "complete")` làm điều kiện duy nhất rồi đăng ký `DOMContentLoaded` ở nhánh còn lại: khi đang `interactive` và sự kiện đã qua, cách đó có thể chờ vô ích.

## 4. Tách cổng tài liệu khỏi quyền khởi tạo một instance

`{ once: true }` chỉ giới hạn **một đăng ký listener**. Hai lần gọi hàm bọc có thể tạo hai đăng ký riêng, hoặc cả hai đều gọi callback ngay ở nhánh đến muộn. Vì vậy nó không giải quyết mount trùng.

Hãy định nghĩa một chủ sở hữu bootstrap cho cùng vùng giao diện:

```mermaid
stateDiagram-v2
  state "idle: chưa bắt đầu" as idle
  state "waiting-dom: chờ cổng DOM" as waiting
  state "loading-data: chờ cấu hình" as loading
  state "ready: đã mount" as ready
  state "failed: lượt thử thất bại" as failed
  state "stopped: controller kết thúc" as stopped
  [*] --> idle
  idle --> waiting: start
  waiting --> loading: DOM qua cổng và cấu trúc hợp lệ
  waiting --> failed: lỗi cấu trúc
  loading --> ready: dữ liệu hợp lệ và đích còn hiện hành
  loading --> failed: lỗi dữ liệu hoặc đích bị thay
  failed --> waiting: start tạo lượt thử mới
  ready --> ready: start trả Promise cũ
  idle --> stopped: stop
  waiting --> stopped: stop
  loading --> stopped: stop
  failed --> stopped: stop
  ready --> stopped: stop và gỡ handler
```

Sáu trạng thái là chính sách của controller, không phải các giá trị bổ sung cho `readyState`. Một lời gọi `start()` lúc đang chờ cũng dùng lại Promise; sơ đồ không thêm một lượt tải dữ liệu cho lời gọi ấy. `stopped` không có đường trở lại: sau khi dừng phải tạo controller mới cho vòng đời mới.

Trong thiết kế của bài này:

- Khi đang chờ, `start()` trả cùng một Promise, không bắt đầu bộ nạp thứ hai.
- Khi đã `ready`, `start()` vẫn trả kết quả của lượt thành công ấy.
- Khi lỗi, chủ sở hữu cho phép thử lại bằng một lượt mới.
- Khi `stop()` được gọi, controller kết thúc vĩnh viễn; muốn mount lại phải tạo controller mới.
- Một request cũ không được công bố sau khi bị dừng, kể cả adapter của nó bỏ qua tín hiệu hủy.

Đây là chính sách minh họa, không phải API vòng đời mặc định của trình duyệt. Với nhiều widget, giữ controller theo từng root, chẳng hạn trong sổ instance của router. Không dùng một boolean toàn trang cho những vùng có vòng đời độc lập.

Một Promise chung cũng không làm mọi việc thành công. Nó giúp các bên quan sát cùng một kết quả; lỗi vẫn cần được xử lý ở nơi gọi. Đừng chuyển mọi lỗi thành `null` rồi báo “đã khởi tạo” chỉ vì không có exception thoát ra ngoài.

## 5. Sản phẩm mẫu: panel khởi tạo được khi script đến sớm hoặc muộn

### Dữ kiện, cấu trúc và đầu ra

Tạo ba file trong một thư mục thử nghiệm riêng, phục vụ qua máy chủ HTTP tĩnh của môi trường học tập. JSON và mã cùng nguồn với trang; không có tài khoản, lưu trữ hay dịch vụ ngoài.

- Cấu hình gồm tiêu đề `Ôn vòng đời DOM` và giới hạn `3` lượt ghi nhận.
- Khi cấu hình hợp lệ, panel hiển thị `0/3`; mỗi lần bấm tăng đúng một.
- Ở `3/3`, nút tăng bị khóa; đặt lại đưa về `0/3`.
- Bộ nạp không được chạy hai lần chỉ vì có nhiều nơi gọi `start()`.
- Nếu JSON sai hoặc thiếu node, controller báo lỗi. Nếu đã dừng, kết quả cũ không được gắn handler.

File `index.html`:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Khởi tạo theo readiness</title>
  <script src="./app.js" async></script>
</head>
<body>
  <main>
    <h1>Thử khởi tạo panel bài học</h1>
    <section id="lesson-app" aria-labelledby="lesson-title">
      <h2 id="lesson-title" data-role="title">Đang chuẩn bị</h2>
      <p data-role="count">Chưa có cấu hình</p>
      <button type="button" data-role="add" disabled>Ghi nhận</button>
      <button type="button" data-role="reset" disabled>Đặt lại</button>
      <p data-role="status" role="status">Chờ khởi tạo</p>
    </section>
  </main>
</body>
</html>
```

`async` được dùng để phép thử không dựa vào việc script luôn chạy sau parser. Không nên thêm `async` vào mọi script của sản phẩm theo thói quen: cần chọn thuộc tính nạp theo quan hệ phụ thuộc. [HTML Standard: The script element](https://html.spec.whatwg.org/multipage/scripting.html#the-script-element) quy định các chế độ đó. Dù file đến sớm hay muộn, cổng khởi tạo dưới đây quyết định lúc đọc vùng HTML ban đầu.

File `lesson-config.json`:

```json
{
  "title": "Ôn vòng đời DOM",
  "maxClicks": 3
}
```

File `app.js`:

```javascript
(() => {
  "use strict";

  function waitForInitialDOM(doc, signal) {
    return new Promise((resolve, reject) => {
      const clean = () => {
        doc.removeEventListener("DOMContentLoaded", onReady);
        signal.removeEventListener("abort", onAbort);
      };
      const onReady = () => {
        clean();
        resolve();
      };
      const onAbort = () => {
        clean();
        reject(new DOMException("Bootstrap đã dừng", "AbortError"));
      };

      if (signal.aborted) {
        onAbort();
      } else if (doc.readyState !== "loading") {
        resolve();
      } else {
        doc.addEventListener("DOMContentLoaded", onReady, { once: true });
        signal.addEventListener("abort", onAbort, { once: true });
      }
    });
  }

  function readPanel(doc, view) {
    const roots = doc.querySelectorAll("#lesson-app");
    if (roots.length !== 1 || !(roots[0] instanceof view.HTMLElement)) {
      throw new Error("Cần đúng một HTMLElement #lesson-app");
    }
    const root = roots[0];
    const schema = {
      title: "h2", count: "p", add: "button", reset: "button", status: "p"
    };
    const refs = {};
    for (const [role, tag] of Object.entries(schema)) {
      const matches = root.querySelectorAll(`[data-role="${role}"]`);
      if (matches.length !== 1 || !matches[0].matches(tag)) {
        throw new Error(`Cấu trúc không hợp lệ: ${role}`);
      }
      refs[role] = matches[0];
    }
    return { root, refs };
  }

  function panelIsCurrent(doc, panel) {
    if (!panel || !panel.root.isConnected ||
        panel.root.ownerDocument !== doc ||
        doc.getElementById("lesson-app") !== panel.root) return false;
    return Object.entries(panel.refs).every(([role, node]) => {
      const found = panel.root.querySelectorAll(`[data-role="${role}"]`);
      return found.length === 1 && found[0] === node;
    });
  }

  function validateConfig(value) {
    if (!value || typeof value !== "object" || Array.isArray(value) ||
        typeof value.title !== "string" ||
        value.title.trim().length < 1 || value.title.trim().length > 80 ||
        !Number.isInteger(value.maxClicks) ||
        value.maxClicks < 1 || value.maxClicks > 20) {
      throw new Error("Cấu hình cần title 1–80 đơn vị UTF-16 và maxClicks 1–20");
    }
    return Object.freeze({ title: value.title.trim(), maxClicks: value.maxClicks });
  }

  function mountPanel(doc, panel, config) {
    const { refs } = panel;
    let active = true;
    let count = 0;
    const canWrite = () => active && panelIsCurrent(doc, panel);
    const render = () => {
      refs.count.textContent = `${count}/${config.maxClicks}`;
      refs.add.disabled = count >= config.maxClicks;
      refs.reset.disabled = false;
    };
    const onAdd = () => {
      if (!canWrite() || count >= config.maxClicks) return;
      count += 1;
      render();
      refs.status.textContent = "Đã ghi nhận một lượt";
    };
    const onReset = () => {
      if (!canWrite()) return;
      count = 0;
      render();
      refs.status.textContent = "Đã đặt lại";
    };
    refs.title.textContent = config.title;
    render();
    refs.add.addEventListener("click", onAdd);
    refs.reset.addEventListener("click", onReset);
    refs.status.textContent = "Panel đã sẵn sàng";

    return Object.freeze({
      readCount: () => count,
      dispose() {
        if (!active) return;
        active = false;
        refs.add.removeEventListener("click", onAdd);
        refs.reset.removeEventListener("click", onReset);
        if (panelIsCurrent(doc, panel)) {
          refs.add.disabled = true;
          refs.reset.disabled = true;
        }
      }
    });
  }

  function createLessonBoot(doc, view, loadConfig) {
    let phase = "idle";
    let promise = null;
    let lifetime = null;
    let mounted = null;
    let panel = null;
    let version = 0;
    let attempts = 0;

    const assertCurrent = (ticket) => {
      if (phase === "stopped" || ticket !== version) {
        throw new DOMException("Lượt khởi tạo không còn hiệu lực", "AbortError");
      }
    };

    async function run(ticket, signal) {
      try {
        await waitForInitialDOM(doc, signal);
        assertCurrent(ticket);
        panel = readPanel(doc, view);
        if (!panelIsCurrent(doc, panel)) throw new Error("Panel không thuộc tài liệu hiện hành");
        phase = "loading-data";
        panel.refs.status.textContent = "DOM đúng; đang đọc cấu hình";
        const config = validateConfig(await loadConfig(signal));
        assertCurrent(ticket);
        if (!panelIsCurrent(doc, panel)) throw new Error("Panel đã bị thay khi chờ dữ liệu");
        mounted = mountPanel(doc, panel, config);
        phase = "ready";
        return mounted;
      } catch (error) {
        if (ticket === version && phase !== "stopped") {
          phase = "failed";
          promise = null;
          if (panelIsCurrent(doc, panel)) {
            panel.refs.status.textContent = `Khởi tạo thất bại: ${error.message}`;
          }
        }
        throw error;
      }
    }

    return Object.freeze({
      start() {
        if (phase === "stopped") {
          return Promise.reject(new Error("Controller đã kết thúc; không dùng lại"));
        }
        if (promise) return promise;
        attempts += 1;
        phase = "waiting-dom";
        lifetime = new view.AbortController();
        const ticket = ++version;
        promise = run(ticket, lifetime.signal);
        return promise;
      },
      stop() {
        if (phase === "stopped") return;
        phase = "stopped";
        version += 1;
        lifetime?.abort();
        mounted?.dispose();
        mounted = null;
        if (panelIsCurrent(doc, panel)) panel.refs.status.textContent = "Panel đã dừng";
      },
      snapshot() {
        return { phase, attempts, documentState: doc.readyState,
          targetCurrent: panelIsCurrent(doc, panel) };
      }
    });
  }

  async function loadConfig(signal) {
    const response = await fetch("./lesson-config.json", { signal });
    if (!response.ok) throw new Error(`HTTP ${response.status} khi đọc cấu hình`);
    return response.json();
  }

  const boot = createLessonBoot(document, window, loadConfig);
  window.lessonReadinessDemo = boot;
  boot.start().catch((error) => console.error("Bootstrap:", error));
})();
```

### Quan sát một lượt thành công

Tải trang bằng HTTP rồi mở Console và Network. Khi bộ nạp cấu hình đã hoàn tất, panel phải hiển thị tiêu đề, `0/3` và hai nút dùng được. Bấm ghi nhận ba lần: kết quả lần lượt `1/3`, `2/3`, `3/3`; nút tăng bị khóa ở mốc cuối. Đặt lại rồi bấm một lần phải cho `1/3`, không nhảy thành `2/3`.

Quan sát controller:

```javascript
console.table(window.lessonReadinessDemo.snapshot());
const first = window.lessonReadinessDemo.start();
const second = window.lessonReadinessDemo.start();
console.log(first === second);
Promise.all([first, second]).then(([a, b]) => {
  console.log(a === b, a.readCount());
}).catch(console.error);
```

Hai phép so sánh đều phải cho `true` đối với cùng controller không bị dừng. Chúng kiểm chứng quyền sở hữu lượt khởi tạo, không đo tốc độ mạng. Trong Network, không được có một yêu cầu cấu hình mới chỉ vì gọi `start()` thêm khi đã sẵn sàng.

### Các quyết định thiết kế của ví dụ

1. **Cổng DOM đồng bộ nhỏ, việc mount đi qua một Promise.** Dù cổng phân tích được mở ngay, phần tiếp tục sau `await` chạy theo cơ chế Promise. Người gọi dùng `.then()` hoặc `await start()` thay vì mong một biến đã được cập nhật ngay ở câu lệnh sau.
2. **Cấu trúc được kiểm tra trước tải dữ liệu.** Nếu vùng HTML sai, chương trình không gửi một request không cần thiết rồi mới phát hiện thiếu nút. Đúng một root và đúng một vị trí cho mỗi vai trò là hợp đồng riêng của bản thử nghiệm.
3. **Dùng lại Promise của cùng lượt.** Nhiều nơi xin bắt đầu chia sẻ một kết quả. `{ once: true }` vẫn hữu ích cho listener cổng DOM, nhưng không bị nhầm thành cơ chế chống mount trùng.
4. **Hủy và kiểm tra phiên cùng tồn tại.** AbortController giúp bộ nạp hợp tác dừng. `version` cùng kiểm tra đích vẫn chặn kết quả đến muộn khi adapter không hủy ngay.
5. **Dữ liệu được chuẩn hóa trước công bố.** Tên được trim, giới hạn theo đơn vị UTF-16; giới hạn số bấm là số nguyên trong miền đã nêu. Các số này thuộc bài thử, không phải hạn mức DOM hay quy tắc chung cho tên thật.
6. **Dừng controller không tái tạo cây.** `dispose()` gỡ hai handler. Khi tháo toàn vùng hoặc chuyển màn hình, nơi quản lý phải gọi `stop()` trước. Tạo controller mới chỉ khi có vòng đời mới thực sự, không phải mỗi lần người dùng bấm nút.

Các đăng ký và thao tác gỡ dựa trên hợp đồng [DOM Standard: EventTarget](https://dom.spec.whatwg.org/#interface-eventtarget). Mã không ghi đè `window.onload` hay `document.onreadystatechange`, nên không chiếm một property handler mà phần khác đang dùng.

### Nhánh lỗi và giới hạn cần nhìn thấy

Trong bản sao, đổi `maxClicks` thành chuỗi `"3"`, tải lại trang. Response JSON có thể đọc được, nhưng xác thực phải báo lỗi cấu hình; hai nút vẫn bị khóa và snapshot có `phase: "failed"`. Khôi phục số `3` rồi gọi:

```javascript
window.lessonReadinessDemo.start().catch(console.error);
```

Lượt thử mới được phép chạy, `attempts` tăng lên `2` và mount một lần sau thành công. Thay file trên đĩa không bảo đảm cache đã dùng bản mới; đối chiếu Response của đúng request, hoặc tải lại bản thử sạch.

Ở bản sao khác, đổi `data-role="count"` thành tên không khớp. Sau tải lại, Console phải chỉ ra lỗi cấu trúc và không có request cấu hình từ lượt bootstrap ấy. Thêm thời gian chờ không sửa một tên đã sai.

Để kiểm tra dừng khi đang tải, dùng Network throttling trong bản thử rồi gọi `stop()` trước khi cấu hình hoàn tất. Sau đó không được có lượt mount thành công hoặc handler mới. Muốn thử lại từ đầu, tải lại trang. Nếu đã sẵn sàng rồi mới dừng, hai nút bị khóa; một lần gọi `stop()` nữa không thay đổi kết quả. `start()` sau dừng bị từ chối theo hợp đồng của controller.

Bản mẫu chỉ quản một cây HTML ổn định. Nó không phải thư viện tự phục hồi trước mọi đoạn mã cùng trang sửa cấu trúc giữa một chuỗi DOM API; không mount custom elements hoặc shadow tree; không giữ kết quả qua lần điều hướng tạo Document mới. Nếu một phần khác muốn thay root, hai bên cần giao thức tháo rồi mount mới. Kiểm tra `isConnected` là một hàng rào sử dụng, không phải thay thế cho giao thức sở hữu.

## 6. Biểu đạt phụ thuộc thật thay vì chờ “muộn hơn một chút”

### Cấu hình hoặc thư viện phải có tín hiệu riêng

Nếu `mount()` cần hàm từ một module khác, import phụ thuộc hoặc truyền hàm ấy vào bootstrap. Nếu cần cấu hình, chờ Promise của bộ nạp. Trong sản phẩm mẫu, tín hiệu là `loadConfig(signal)`, không phải “đã tới trạng thái complete”.

Ví dụ tích hợp một bộ nạp được nơi quản lý cung cấp:

```javascript
async function prepareAndMount(waitForDOM, configReady, mount) {
  const [, config] = await Promise.all([waitForDOM(), configReady]);
  return mount(config);
}
```

Mẫu ghép này chỉ diễn đạt hai phụ thuộc; ứng dụng vẫn phải xử lý thất bại, hủy và mount trùng. Đừng chép nó vào cạnh controller hiện có để vô tình tạo chủ sở hữu thứ hai. Một phép kiểm tra có ích là bộ nạp giả chậm: khi tài liệu đã hoàn tất tải nhưng Promise cấu hình còn chờ, trạng thái tính năng phải vẫn nói đang chuẩn bị, không cho thao tác dùng dữ liệu chưa có.

### `interactive` không là tín hiệu hoàn thành script nghiệp vụ khác

Một thư viện có thể bắt đầu tác vụ bất đồng bộ trong code cấp cao nhất. Việc script được đánh giá không có nghĩa tác vụ đó đã hoàn thành. Các phụ thuộc như “danh mục đã giải mã và hợp lệ” cần Promise hoặc API của chính thư viện, không nên suy từ readiness của Document.

Tương tự, `load` của trang không đại diện cho mọi tài nguyên do người dùng bắt đầu về sau. Nếu tính năng phải đo một ảnh được nạp động, hãy xử lý readiness của ảnh và lỗi của ảnh tại chỗ dùng. Không giữ toàn panel chờ mọi hình trên toàn trang khi nó chỉ cần gắn một nút văn bản.

### Không dùng timer để chữa lỗi điều kiện

`setTimeout(start, 1000)` vừa có thể chậm hơn cần thiết vừa có thể sớm hơn phụ thuộc thật. Thời gian trôi không chứng minh JSON hợp lệ, node hiện hành hoặc quyền mount. Timer chỉ hợp lý khi chính sản phẩm có quy tắc thời gian, không phải để đoán parser đã làm xong hay chưa.

## 7. Chẩn đoán lỗi khởi tạo bằng một lượt bằng chứng

Ghi lại URL, execution context, readiness tại lúc entry chạy, phase bootstrap và mốc xác thực cấu trúc. Với iframe, `document` là tài liệu của context đang chạy; chọn đúng context trong DevTools trước khi đưa ra kết luận.

| Biểu hiện | Câu hỏi tiếp theo | Bằng chứng mong đợi |
| --- | --- | --- |
| Không có snapshot controller | File JS có được nhận và thực thi không? | Network của `app.js`, Console lỗi cú pháp/entry |
| `waiting-dom` kéo dài | Đây là tải thật còn chờ hay mock không phát tín hiệu? | Readiness của cùng Document, đường kiểm thử |
| `failed`, báo thiếu role | HTML ban đầu có đúng schema không? | Elements của đúng root, giá trị `data-role` |
| `loading-data` sau khi trang đã complete | Request cấu hình đang thế nào? | Request URL, status, Response, phase tính năng |
| Một lần bấm tăng hai | Có hai controller hoặc hai entry cùng gắn không? | Danh sách script, nơi tạo controller, đếm lượt mount |
| Dữ liệu về nhưng panel cũ không cập nhật | Controller đã dừng hoặc root đã thay chưa? | Version/phase và danh tính node, không chỉ ID |

Console object có thể được mở sau khi trạng thái đã đổi. Snapshot trong ví dụ chép primitive tại lúc gọi, giúp giữ một mốc rõ hơn việc chỉ log đối tượng controller. Tuy vậy snapshot không chứng minh mọi CSS hoặc tương tác bàn phím đã đúng; kiểm thử đầu-cuối vẫn phải dùng trình duyệt mục tiêu.

Đừng biến lỗi mount bắt buộc thành một fallback im lặng. Nếu panel không có trên một loại trang hợp lệ, entry của loại trang đó nên không yêu cầu panel, hoặc khai báo tính năng tùy chọn rõ ràng. Còn nếu contract yêu cầu panel, báo lỗi ở bước đầu sẽ dễ sửa hơn việc không gắn hành vi và để người dùng nghĩ nút bị hỏng ngẫu nhiên.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân / hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Chỉ đăng ký `DOMContentLoaded` mỗi khi file được import | Nếu mốc đã qua, listener đến muộn không nhận lại lịch sử; panel không mount | Đọc readiness ngay: `loading` thì đăng ký, còn lại gọi cùng điểm vào ngay |
| Chỉ chạy ngay khi `readyState === "complete"`, nhánh khác lại chờ `DOMContentLoaded` | Có lúc tài liệu còn `interactive` nhưng sự kiện đã qua; nhánh chờ không tiến triển | Với nhu cầu cây HTML ban đầu, kiểm tra `!== "loading"`; phụ thuộc khác có tín hiệu riêng |
| Dùng `{ once: true }` rồi tạo controller mới ở mỗi nơi gọi | `once` giới hạn listener ấy, không hợp nhất nhiều controller hoặc các callback khác nhau; một lần bấm có thể tăng hai | Giữ một controller cho một root; dùng lại Promise của lượt đang chạy và kiểm tra một lần bấm chỉ tăng một |
| Thêm `setTimeout(start, 1000)` khi thấy truy vấn trả `null` | Timer không chứng minh parser xong, đúng Document hoặc đúng selector; lỗi chỉ đổi theo tốc độ máy | Chọn cổng DOM phù hợp rồi xác thực đúng root/role; nếu thiếu bắt buộc thì báo lỗi thay vì chờ đoán |
| Thấy trang `complete` nên bật nút dùng cấu hình ngay | Request nghiệp vụ có thể còn chờ hoặc dữ liệu không hợp lệ; UI dùng giá trị chưa có | Chờ Promise của bộ nạp, kiểm tra HTTP và schema rồi mới mount; giữ nút khóa khi chuẩn bị hoặc thất bại |
| Giữ node cũ và chỉ so ID sau khi router thay vùng | Hai đối tượng khác nhau có thể có cùng ID; kết quả cũ ghi vào cây không còn thuộc instance hiện hành | Kiểm tra Document, kết nối và danh tính root cùng các role; nơi thay vùng gọi `stop()` trước rồi tạo vòng đời mới |
| Chỉ gọi `abort()` và cho rằng mọi callback đã vô hiệu | Adapter có thể không hủy công việc; handler đã mount cũng không tự bị gỡ chỉ vì request bị hủy | Kết hợp tín hiệu hủy với guard phiên/phase, kiểm tra đích trước công bố và `dispose()` gỡ đúng handler |

## Bài thực hành

Mỗi ca dưới đây bắt đầu từ bản sao hoặc lần tải sạch. Không dispatch mốc tải tổng hợp vào trang sản phẩm và không dùng dữ liệu tài khoản thật.

1. **Đến sớm và đến muộn.** Đầu vào là ba file mẫu với cấu hình hợp lệ `maxClicks: 3`. Giữ cùng HTML, lần lượt thử `async` và `defer` trên script ngoài; ghi readiness ngay tại đầu entry. Để kiểm tra nhánh `loading` có chủ đích, thử thêm script classic ở `head` không có hai thuộc tính ấy. Để kiểm tra entry đến sau `load`, dùng bản trang bỏ thẻ script ban đầu, rồi chèn `app.js` vào trang từ Console sau khi trang đã tải. Mỗi bản chỉ có một entry. Khi panel sẵn sàng, gọi thêm hai lần `start()`. Đầu ra: bảng readiness quan sát được, `attempts`, số request cấu hình và số tăng sau một lần bấm; giải thích vì sao không buộc mọi lần `async` phải có cùng readiness.
2. **Lỗi dữ liệu khác lỗi mạng.** Hai đầu vào độc lập: (a) HTTP thành công với JSON có `maxClicks: "3"`; (b) JSON hợp lệ ở bản gốc nhưng URL Fetch được đổi sang file chắc chắn không tồn tại. Ghi phase, lỗi và trạng thái hai nút ở mỗi ca. Sau đó khôi phục đầu vào đúng, kiểm tra một lần thử lại bằng `start()` ở ca (a). Đầu ra: phân loại đúng lớp lỗi, bằng chứng Network/Console và số `attempts` sau thử lại; không nới bước xác thực số để chữa lỗi URL.
3. **Chặn kết quả muộn.** Đầu vào là trang mẫu sạch đã phân tích xong và một adapter bỏ qua `signal`, trả Promise do bạn điều khiển. Trong bản kiểm thử riêng, thay phần entry cuối `app.js` bằng harness ngay trong IIFE để dùng được `createLessonBoot`; không chạy entry gốc cùng lúc. Bắt đầu, xác nhận adapter đã được gọi, dừng controller, rồi resolve cấu hình hợp lệ. Đầu ra: Promise `start()` bị từ chối với `AbortError`, phase vẫn `stopped`, bộ đếm chưa được render và không gắn handler. Kiểm tra thêm `stop()` lần hai không đổi kết quả và `start()` sau dừng bị từ chối. Không dùng timer để đoán đã tới bước tải dữ liệu.
4. **Sai vòng đời đích.** Đầu vào là một bản thử sạch khác, entry kiểm thử đặt trong IIFE như ca 3 và adapter điều khiển được. Giữ root cũ, đợi adapter bắt đầu rồi thay root bằng bản `cloneNode(true)` có cùng ID trước khi resolve dữ liệu hợp lệ; không gọi `stop()` trước ở ca này vì đang chủ động thử hàng rào phát hiện lỗi. Đầu ra: Promise bị từ chối, phase `failed`, không render bộ đếm hoặc gắn handler lên root cũ hay root thay thế. Đề xuất thứ tự thao tác đúng cho router thật khi nó muốn thay vùng.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. **Hợp đồng đầu ra giống nhau, mốc entry có thể khác.** Script classic ở `head` chạy khi parser còn `loading`; bản chèn sau `load` quan sát `complete`. `defer` chạy sau khi phân tích xong; `async` phụ thuộc lúc file sẵn có nên phải ghi thực tế, không gán cứng một giá trị. Mỗi bản có một request cấu hình từ bootstrap, `attempts: 1`, hai lời gọi thêm trả cùng Promise và một lần bấm cho `1/3`. Đây là bằng chứng chống mount trùng; riêng `async` không chứng minh đã thử được cả hai nhánh trong một lần tải.
2. **Cả hai ca đều `failed` và hai nút vẫn khóa, nhưng nguyên nhân khác.** Ca (a) có response HTTP thành công, sau đó `validateConfig` từ chối chuỗi; ca (b) thất bại tại kiểm tra `response.ok`, thường là HTTP 404 ở máy chủ tĩnh. Nếu máy chủ trả fallback HTML cùng HTTP 200, bằng chứng sẽ là lỗi đọc JSON chứ không phải tự gán là 404. Ở ca (a), khôi phục số `3`, đối chiếu Response để tránh cache cũ rồi gọi `start()` với xử lý rejection: lượt mới thành công có `attempts: 2`, một lần bấm tăng một. Mỗi lớp lỗi cần sửa đúng đầu vào của lớp ấy.
3. **Dừng tước quyền công bố, không chỉ gửi yêu cầu hủy.** Ví dụ harness dưới đây thay toàn bộ phần entry cuối trong một bản `app.js` riêng. Trang dùng `defer` để HTML ban đầu đã có; các hàm định nghĩa phía trên được giữ nguyên.

   ```javascript
   (async () => {
     let releaseConfig;
     let markEntered;
     const pendingConfig = new Promise((resolve) => { releaseConfig = resolve; });
     const entered = new Promise((resolve) => { markEntered = resolve; });
     const local = createLessonBoot(document, window, () => {
       markEntered();
       return pendingConfig; // Adapter cố ý không hủy để thử guard.
     });
     const outcome = local.start().then(
       () => ({ ok: true }),
       (error) => ({ ok: false, error })
     );
     await entered;
     local.stop();
     releaseConfig({ title: "Ôn vòng đời DOM", maxClicks: 3 });
     const result = await outcome;
     console.assert(!result.ok && result.error.name === "AbortError");
     console.assert(local.snapshot().phase === "stopped");
     console.assert(document.querySelector('[data-role="count"]').textContent ===
       "Chưa có cấu hình");
     console.assert(document.querySelector('[data-role="add"]').disabled);
     console.assert(document.querySelector('[data-role="reset"]').disabled);
     local.stop();
     console.assert(local.snapshot().phase === "stopped");
     const restart = await local.start().then(() => true, () => false);
     console.assert(restart === false);
   })().catch(console.error);
   ```

   Promise `entered` xác nhận đã thực sự tới adapter, không phỏng đoán bằng thời gian chờ. `stop()` tăng phiên và đổi phase; sau khi adapter resolve, `assertCurrent()` từ chối lượt cũ trước `mountPanel`. Bộ đếm và nút chưa đổi là bằng chứng quan sát; trong harness có spy, số gọi `mountPanel`/đăng ký handler phải bằng 0. Không coi riêng một assertion giao diện là phép đếm listener đầy đủ.

4. **Cùng ID không đủ giữ quyền sở hữu.** Trong bản thử độc lập, tạo hai Promise điều khiển như ca 3, gắn xử lý rejection cho `start()` ngay, rồi chờ tín hiệu adapter đã bắt đầu. Lưu `oldRoot`, tạo `newRoot = oldRoot.cloneNode(true)` và gọi `oldRoot.replaceWith(newRoot)`. Sau khi resolve cấu hình, `assertCurrent()` vẫn qua vì chưa dừng, nhưng `panelIsCurrent()` thất bại do root cũ mất kết nối và không còn là root hiện hành. Kết quả phải là `failed` với lỗi đích bị thay; bộ đếm của cả hai cây vẫn là `Chưa có cấu hình`, nút còn khóa, không có lần mount. Router đúng phải `stop()` controller cũ → thay cây → tạo controller mới cho cây mới → `start()` và xử lý lỗi. Ca thử cố tình bỏ bước dừng chỉ để kiểm chứng hàng rào, không phải mẫu tích hợp cần sao chép.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao `rootPresent: true` trong lúc `loading` chưa đủ để truy vấn toàn bộ các role bên trong root?
2. `interactive` có bảo đảm mọi callback `DOMContentLoaded` đã chạy xong không? Khi nào nhánh chạy ngay vẫn đúng?
3. Nếu thêm `await` giữa kiểm tra `loading` và đăng ký listener, lập luận không bỏ lỡ mốc tải còn nguyên không?
4. `{ once: true }` bảo đảm điều gì, và vì sao không thay cho một chủ sở hữu bootstrap duy nhất?
5. Với controller mẫu, vì sao gọi `start()` sau thành công và gọi `start()` sau `stop()` có kết quả khác nhau?
6. Nếu trang đã `complete` nhưng Promise cấu hình chưa settle, có được báo panel đã sẵn sàng không? Nên quan sát tín hiệu nào?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Parser có thể đã tạo phần mở đầu của root nhưng chưa tới các node con ở phía sau. Cần chờ điều kiện cây HTML ban đầu rồi kiểm tra schema, không suy từ sự tồn tại của một node ra toàn bộ cấu trúc.
2. Không. Trạng thái được chuyển sang `interactive` trước mốc phát `DOMContentLoaded` trong luồng tải thông thường. Nhánh chạy ngay đúng khi hợp đồng chỉ cần HTML ban đầu đã phân tích xong; thư viện hoặc cấu hình riêng vẫn phải có phụ thuộc tường minh.
3. Không được mang nguyên lập luận đồng bộ sang mã có điểm nhường quyền. Một `await` có thể đợi công việc đủ lâu để mốc đã phát trước khi đăng ký; tránh điểm nhường ở giữa, hoặc kiểm tra lại trạng thái sau điểm chờ. Không phải mọi `await` đều chắc chắn làm mất sự kiện, nhưng mẫu mới cần lập luận riêng.
4. Nó tự gỡ một listener sau lần gọi đầu tiên. Các callback khác nhau hoặc các nhánh chạy ngay vẫn có thể mount nhiều lần; cùng controller và cùng Promise mới thể hiện chính sách một lượt khởi tạo trong ví dụ.
5. Sau thành công, Promise được giữ lại để người gọi dùng cùng instance. Sau dừng, controller kết thúc vĩnh viễn, gỡ handler và từ chối `start()`; muốn một instance mới phải tạo controller mới theo hợp đồng đã chọn.
6. Chưa được. `complete` thuộc vòng đời Document, không xác nhận cấu hình nghiệp vụ. Chờ kết quả bộ nạp, bước xác thực dữ liệu và kết quả `start()`/phase `ready` của đúng controller; vẫn phải xử lý rejection.

</details>

## Checklist nghiệm thu

- [ ] Đọc readiness của đúng Document tại entry và có cả nhánh `loading` lẫn nhánh không còn `loading`.
- [ ] Kiểm thử script đến sớm và entry đến sau `load` mà không phát sự kiện tải tổng hợp vào trang thật.
- [ ] Không suy `interactive` hoặc `complete` thành hoàn tất thư viện, cấu hình hay tác vụ nghiệp vụ khác.
- [ ] Xác thực đúng một root, đủ và đúng role trước khi gửi request cấu hình.
- [ ] Gọi `start()` đồng thời hoặc sau thành công dùng cùng Promise, không thêm request hoặc handler cho cùng controller.
- [ ] Phân biệt lỗi HTTP, lỗi đọc JSON và lỗi schema bằng bằng chứng; ca thất bại không bật nút thao tác.
- [ ] Dừng khi adapter còn chờ vẫn chặn kết quả muộn; gọi dừng lặp lại an toàn và thử lại sau dừng bị từ chối.
- [ ] Thay root cùng ID khi đang tải bị phát hiện; luồng router bình thường dừng instance cũ trước khi thay vùng.
- [ ] Dữ liệu hiển thị dùng `textContent`, giới hạn cấu hình được xác thực và handler được gỡ bằng đúng tham chiếu khi dispose.
- [ ] Chạy trong trình duyệt mục tiêu: một lần bấm tăng một, chạm giới hạn khóa nút, đặt lại hoạt động và thông báo trạng thái quan sát được.

## Ghi nhớ

Điểm cần mang sang công việc thực tế là một chuỗi quyết định: **đúng tài liệu → đúng điều kiện DOM → đúng cấu trúc → đúng phụ thuộc dữ liệu → đúng quyền mount → kiểm chứng đầu ra**. `readyState` giải quyết một đoạn trong chuỗi ấy. Phần còn lại là trách nhiệm có thể thiết kế và kiểm thử của ứng dụng.

## Tài liệu tham khảo

- [HTML Standard: Reporting document loading status](https://html.spec.whatwg.org/multipage/dom.html#current-document-readiness) — nguồn chuẩn cho `readyState` và `readystatechange`.
- [HTML Standard: The end](https://html.spec.whatwg.org/multipage/parsing.html#the-end) — đối chiếu các bước sau khi parser kết thúc và mốc `DOMContentLoaded`/`load`.
- [HTML Standard: Event loops](https://html.spec.whatwg.org/multipage/webappapis.html#event-loops) — tra task, microtask và việc thực thi callback trong môi trường web.
- [HTML Standard: The script element](https://html.spec.whatwg.org/multipage/scripting.html#the-script-element) — tra lựa chọn nạp script và các quan hệ thực thi cần phân biệt với readiness ứng dụng.
- [DOM Standard: EventTarget](https://dom.spec.whatwg.org/#interface-eventtarget) — tra listener, tùy chọn `once` và cách khớp đăng ký khi gỡ.
- [DOM Standard: AbortController và AbortSignal](https://dom.spec.whatwg.org/#aborting-ongoing-activities) — tra cơ chế phát tín hiệu hủy; việc một API hợp tác hủy vẫn phụ thuộc hợp đồng API đó.
