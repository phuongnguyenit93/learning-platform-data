# Khởi động lại tài nguyên khi trang được khôi phục hoặc hiện lại

> **Trọng tâm bài học:** Khởi động lại đúng tài nguyên khi trang được khôi phục hoặc hiện lại, không khởi tạo lại toàn bộ thành phần. **Nguyên tắc cốt lõi:** Mỗi lượt hoạt động phải có chủ sở hữu; tạm dừng thu hồi lượt cũ, còn khởi động lại tạo quyền mới nhưng vẫn tôn trọng ý định của người dùng.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt đổi tab, phục hồi bfcache và khởi tạo document mới để chọn đúng đường xử lý.
- Thiết kế một điều kiện chạy tổng hợp từ visibility, trạng thái điều hướng, ý định người dùng và vòng đời thành phần.
- Kiểm chứng tính gọi lặp an toàn của thao tác bắt đầu và dừng tài nguyên.
- Chặn dữ liệu, lỗi và timer đến muộn bằng quyền sở hữu của lượt, kể cả khi adapter không hủy được.
- Phân biệt tạm dừng có thể tiếp tục với tháo thành phần vĩnh viễn, và giải phóng đúng tài nguyên riêng hoặc phần đăng ký dùng chung.
- Xây dựng ca kiểm thử có đầu ra quan sát được cho khôi phục, mở tài nguyên chậm và độ mới của dữ liệu.

Một bảng theo dõi đang tải dữ liệu định kỳ. Người dùng chuyển sang tab khác, mở một trang chi tiết, rồi bấm Back. Giao diện trông vẫn giống lúc họ rời đi, nhưng điều đó chưa cho biết bộ hẹn giờ, yêu cầu đang chờ và kết nối của bảng còn đúng hay không.

Sai lầm dễ gặp là coi mỗi lần quay lại như một lần chạy lại toàn bộ ứng dụng: gắn thêm listener, tạo thêm vòng polling, rồi để kết quả cũ và mới cùng sửa giao diện. Sai lầm ngược lại là cho rằng trang còn trong bộ nhớ thì mọi tài nguyên và dữ liệu của nó vẫn dùng được.

Bài này xây dựng một cách tổ chức khác: **giữ ý định và trạng thái của giao diện, nhưng cấp một lượt sở hữu mới cho công việc cần hoạt động trở lại**. Ví dụ chính là một bảng đọc dữ liệu mô phỏng, không gọi dịch vụ ngoài và không lưu dữ liệu cá nhân. Bạn cần biết `addEventListener()`, promise, `async`/`await`, bộ hẹn giờ và `AbortController` để theo dõi mã.

## 1. Ba kiểu quay lại không nên gộp thành một

| Tình huống | Cách hiểu trong ứng dụng | Điểm vào phù hợp |
| --- | --- | --- |
| Tab đang ẩn trở lại hiển thị | Có thể vẫn là cùng document và cùng bộ biến JavaScript | Đọc `document.visibilityState` khi có `visibilitychange` |
| Trang được khôi phục từ back-forward cache | Trình duyệt có thể giữ lại cả DOM và bộ nhớ JavaScript, thay vì dựng lại ứng dụng | Xử lý `pageshow`; `event.persisted === true` xác nhận lần khôi phục này |
| Trang bị loại khỏi bộ nhớ hoặc được tải lại | Đừng trông chờ biến của lượt cũ còn tồn tại | Đường khởi tạo thông thường của document mới |

Back-forward cache, viết tắt là **bfcache**, không phải HTTP cache. Bfcache phục hồi một trang đã sống, còn HTTP cache lưu các phản hồi tài nguyên. Vì vậy, khôi phục bfcache không phải lý do để gọi lại hàm khởi tạo toàn cục một cách vô điều kiện. Trạng thái giữ trong bộ nhớ cũng không thay thế cơ chế lưu bền cho bản nháp quan trọng. Xem phần giải thích của [web.dev về bfcache](https://web.dev/articles/bfcache).

Hai giới hạn cần giữ rõ:

- `pageshow` không đồng nghĩa với người dùng đang nhìn trang: sự kiện cũng có thể xảy ra khi trang mở ở tab nền. Muốn quyết định có chạy công việc phục vụ giao diện đang hiển thị hay không, vẫn phải xét visibility. [MDN: `pageshow`](https://developer.mozilla.org/en-US/docs/Web/API/Window/pageshow_event).
- Không có handler cuối đời nào bảo đảm chạy trước mọi lần hệ điều hành hoặc trình duyệt kết thúc trang. Không dùng `pagehide` làm điểm lưu duy nhất. [MDN: giới hạn của `pagehide`](https://developer.mozilla.org/en-US/docs/Web/API/Window/pagehide_event#usage_notes).

Trong bài, “chạy trở lại” chỉ là chính sách của một bảng cần đọc dữ liệu lúc đang hiển thị. Ứng dụng phát âm thanh do người dùng yêu cầu có thể có chính sách khác; không áp dụng quy tắc dừng mọi thứ khi ẩn một cách máy móc.

### Các tín hiệu làm nhiệm vụ khác nhau

`pagehide` báo trang đang được đưa ra khỏi đường hiển thị trong quá trình chuyển trang. `pageshow` là điểm ứng dụng có thể xét lại tài nguyên khi trang được trình bày trở lại. Cả hai được nghe trên `window`. `visibilitychange` được nghe trên `document`, và trạng thái hiện tại nằm ở `document.visibilityState`, không phải `event.visibilityState`.

Tại `pagehide`, `persisted: true` nói về ý định giữ trang của trình duyệt, không phải lời hứa rằng trang chắc chắn sẽ được phục hồi. Tại `pageshow`, `persisted: true` nhận diện một lần phục hồi từ bfcache. Không dùng cờ ở lần rời trang để dự đoán chắc chắn tương lai. Các thuật toán nền được mô tả trong [HTML Standard: vòng đời document](https://html.spec.whatwg.org/multipage/document-lifecycle.html#unloading-documents).

`load` và `DOMContentLoaded` vẫn hữu ích cho khởi tạo document mới, nhưng không phải cặp tín hiệu thay thế cho việc phục hồi cùng một document. Ngược lại, một lần đổi tab không cần có `pageshow` mới để bảng được tiếp tục.

## 2. Quyết định trạng thái trước, thao tác tài nguyên sau

Đừng để ba handler độc lập đều gọi `startPolling()`. Hãy cho chúng cập nhật đầu vào rồi đi qua một hàm điều phối chung. Với bảng mẫu, điều kiện mong muốn là:

```text
nên chạy = chưa bị tháo vĩnh viễn
        VÀ người dùng đang cho phép tự cập nhật
        VÀ không ở trạng thái đã nhận pagehide và đang chờ pageshow
        VÀ visibilityState hiện tại là visible
```

Đây là mô hình ứng dụng do bài chọn, không phải một trạng thái vòng đời mới do trình duyệt cung cấp. Cờ “đang ở ngoài trang” ngăn một tín hiệu visibility đơn lẻ mở tài nguyên khi ứng dụng đã xử lý `pagehide` và đang chờ điểm khôi phục phù hợp.

Khi điều kiện được tính lại:

| Trạng thái mong muốn | Tài nguyên đang được giữ | Hành động |
| --- | --- | --- |
| Chạy | Chưa có lượt sở hữu | Tạo đúng một lượt; đọc dữ liệu ngay |
| Chạy | Đã có lượt hợp lệ | Không tạo thêm lượt |
| Dừng | Có lượt | Thu hồi quyền, hủy timer và yêu cầu đang chờ |
| Dừng | Chưa có lượt | Không làm thêm |

Một hàm gọi lặp lại mà không tạo tác dụng phụ thừa được gọi là **idempotent** trong ngữ cảnh này. `reconcile()` có tính chất đó: nhận liên tiếp `pageshow` và `visibilitychange` không tạo hai vòng đọc nếu đầu vào cuối cùng vẫn yêu cầu một vòng.

Không cần xây dựng một chuỗi giả định kiểu “chắc chắn sự kiện A luôn là bước duy nhất đứng trước B” cho toàn bộ đời trang. Mỗi handler đọc lại điều kiện, còn thao tác bắt đầu có chốt “đã có lượt thì thôi”. Dù vậy, không nên cố tình đảo sự kiện thật của trình duyệt rồi coi kết quả mô phỏng là mô tả chuẩn nền tảng.

### Sơ đồ điều phối một lượt hoạt động

Sơ đồ sau mô tả **thiết kế của bảng mẫu**, không phải thứ tự bắt buộc của các sự kiện trong mọi trình duyệt. Cùng một điều kiện được tính lại sau mỗi tín hiệu; kết quả bất đồng bộ phải đi qua một lần kiểm tra quyền nữa.

```mermaid
flowchart TD
    A["Khởi tạo hoặc nhận tín hiệu vòng đời / lựa chọn"] --> B["Đọc visibility và các cờ của thành phần"]
    B --> C{"Đủ điều kiện chạy?"}
    C -->|Không| D["Bỏ active trước, hủy timer và yêu cầu"]
    C -->|Có| E{"Đã có session hiện hành?"}
    E -->|Có| F["Giữ nguyên session, không tạo thêm"]
    E -->|Không| G["Tạo session mới và đọc ngay"]
    G --> H["Chờ kết quả của lần đọc"]
    H --> I{"Session còn sở hữu và được phép chạy?"}
    I -->|Không| J["Bỏ kết quả, không đặt lịch"]
    I -->|Có| K["Render hoặc báo lỗi rồi đặt một lịch tiếp"]
    K -->|"Đến lịch: bắt đầu đọc tiếp"| H
```

Nhánh dừng không xóa ý định người dùng. Nhánh bỏ kết quả không tuyên bố tác vụ vật lý đã dừng; đó là hai bảo đảm khác nhau cần kiểm tra riêng.

### Ý định của người dùng không phải trạng thái tài nguyên

Nếu người dùng bấm “Tạm dừng”, sau đó rời trang rồi bấm Back, ứng dụng không nên tự bật lại chỉ vì nhận `pageshow`. Giữ riêng:

- **Ý định:** có cho tự cập nhật không?
- **Khả năng hiện tại:** trang có đang ở điều kiện được phép chạy không?
- **Tài nguyên thực tế:** lượt nào đang sở hữu timer và yêu cầu?

Với cùng một document được phục hồi, biến ý định có thể vẫn còn. Với document mới, ví dụ khởi tạo lại về mặc định; muốn giữ tùy chọn qua tải lại cần một cơ chế lưu rõ ràng, nằm ngoài phần quản lý tài nguyên này.

## 3. Phân biệt tạm dừng với tháo thành phần

Một thành phần cần hai mức kết thúc:

| Thao tác | Những gì kết thúc | Những gì còn lại |
| --- | --- | --- |
| Tạm dừng hoạt động | Timer, yêu cầu thuộc lượt đang chạy, quyền ghi kết quả của lượt đó | DOM, tùy chọn người dùng, listener vòng đời để có thể khởi động lại |
| Tháo vĩnh viễn thành phần | Toàn bộ lượt hoạt động và listener do thành phần sở hữu | Không còn đường tự bật lại của lần gắn này |

Gọi thao tác thứ hai ở mọi `pagehide` sẽ làm thành phần không còn nghe được `pageshow` khi cùng trang được phục hồi. Ngược lại, chỉ gọi `clearTimeout()` khi tháo thành phần sẽ bỏ sót yêu cầu và listener.

### Hủy tác vụ và thu hồi quyền ghi là hai việc

`AbortController` truyền yêu cầu hủy đến API có hỗ trợ signal. Nó không “xóa promise”, không hủy được mọi thư viện và không đảo ngược một thao tác mà máy chủ đã hoàn tất. Một signal đã bị abort cũng không được đặt lại thành chưa abort; lượt mới cần controller mới. Xem [DOM Standard: hủy hoạt động](https://dom.spec.whatwg.org/#aborting-ongoing-activities).

Do đó, sau `await` vẫn phải kiểm tra quyền sở hữu. Ta giữ một object đại diện cho lượt, ví dụ `session`. Khi dừng, bỏ object đó khỏi vị trí `active` **trước** khi gọi `abort()`:

```js
const previous = active;
active = null;                  // Thu hồi quyền trước.
clearTimeout(previous.timer);   // Dừng lịch đọc tiếp theo.
previous.controller?.abort();   // Yêu cầu dừng công việc đang chờ.
```

Đoạn trên chỉ minh họa thứ tự khi `previous` tồn tại; ví dụ đầy đủ bên dưới có kiểm tra null. Nếu promise cũ hoàn tất sau khi một lượt mới đã bắt đầu, phép so sánh `active === session` vẫn trả về false cho lượt cũ. Nó không được ghi dữ liệu, báo lỗi đè lên lượt mới hoặc lên lịch timer tiếp theo.

Đây là **bảo vệ kết quả đến muộn**, không phải khẳng định tác vụ vật lý cũ đã ngừng ngay lập tức. Với adapter không tôn trọng signal, tác vụ cũ có thể còn tồn tại nhưng bị mất quyền tác động lên thành phần.

## 4. Ví dụ hoàn chỉnh: bảng đọc dữ liệu có thể khởi động lại

Tạo một file `resource-demo.html` trong môi trường phát triển web của bạn, chép nguyên ví dụ sau và mở qua máy chủ phát triển HTTP/HTTPS. Mã dùng module script, không phụ thuộc thư viện. `readSnapshot()` chỉ dùng timer để mô phỏng nguồn đọc, không gửi request, không dùng storage và không yêu cầu tài khoản.

Dữ kiện của bài mẫu:

- Một lần đọc mất 400 ms hoặc 3.000 ms theo lựa chọn.
- Sau khi một lần đọc kết thúc, lượt hợp lệ chờ thêm 2.500 ms rồi đọc tiếp. Đây không phải cam kết đọc đúng mỗi 2.500 ms theo đồng hồ.
- Mỗi lần bắt đầu một lượt hoạt động mới đều đọc ngay, thay vì cố chạy bù mọi nhịp đã bỏ lỡ.
- Tạm dừng chỉ giữ lại bản xem trước cuối cùng; nội dung này không được coi là dữ liệu vừa được xác nhận lại.
- Nhật ký giữ tối đa 16 dòng để dễ quan sát, không phải hệ thống ghi log bền.

### Đầu ra cần đạt của sản phẩm

Dùng một lần tải trang mới cho mỗi hàng; thời gian dưới đây là dữ kiện mô phỏng để chọn nhánh, không phải lời hứa về tốc độ máy thật.

| Đầu vào / thao tác | Đầu ra quan sát được |
| --- | --- |
| Trang visible, mặc định cho phép cập nhật | Một dòng start cho lượt đầu; sau lần đọc 400 ms có một bản đọc thành công và đúng một lịch đọc tiếp |
| Trang khởi tạo ở tab hidden | Chưa có start hay read; khi trở lại visible mới tạo một lượt |
| Đang chờ bản đọc 3.000 ms rồi tạm dừng | Giữ bản xem trước cũ nếu có; không có render hay lịch mới thuộc lượt vừa dừng |
| Tạm dừng, nhận pagehide rồi pageshow | Không tự bật lại; phải có thao tác bật lại của người dùng và các điều kiện còn lại đều đạt |
| Tháo bảng khi đang đọc | Nút điều khiển bị vô hiệu hóa; không có kết quả muộn và các tín hiệu vòng đời không tạo lượt mới |

Bản đọc được đánh số lúc **bắt đầu**, nên một lần bị hủy có thể để lại khoảng trống trong dãy id. Điều kiện nghiệm thu là quyền cập nhật và số lượt còn hoạt động, không phải id phải liên tục.


```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Khởi động lại lượt đọc dữ liệu</title>
  <style>
    body { font: 1rem/1.55 system-ui, sans-serif; max-width: 52rem;
           margin: 2rem auto; padding: 0 1rem; }
    button, select { font: inherit; margin: .25rem; }
    #snapshot { padding: 1rem; border: 1px solid #777; }
    pre { white-space: pre-wrap; overflow-wrap: anywhere;
          padding: 1rem; background: #f2f2f2; }
  </style>
</head>
<body>
  <h1>Bảng đọc dữ liệu có vòng đời</h1>
  <p>Đổi tab rồi quay lại; hoặc điều hướng cùng tab và bấm Back.</p>
  <p>
    <label for="delay">Độ trễ mô phỏng:</label>
    <select id="delay">
      <option value="400">400 ms</option>
      <option value="3000">3.000 ms</option>
    </select>
    <button id="toggle" type="button">Tạm dừng tự cập nhật</button>
    <button id="destroy" type="button">Tháo bảng</button>
  </p>
  <p id="state" role="status">Đang khởi tạo.</p>
  <p id="snapshot">Chưa có bản đọc thành công.</p>
  <h2>Nhật ký gần nhất</h2>
  <pre id="log"></pre>

  <script type="module">
    const state = document.querySelector("#state");
    const snapshot = document.querySelector("#snapshot");
    const log = document.querySelector("#log");
    const delaySelect = document.querySelector("#delay");
    const toggle = document.querySelector("#toggle");
    const destroy = document.querySelector("#destroy");

    let enabled = true;
    let disposed = false;
    let pageAway = false;
    let active = null;
    let sessionSequence = 0;
    let readSequence = 0;
    const lines = [];

    function note(message) {
      lines.push(message);
      if (lines.length > 16) lines.shift();
      log.textContent = lines.join("\n");
    }

    function shouldRun() {
      return !disposed && enabled && !pageAway &&
        document.visibilityState === "visible";
    }

    function owns(session) {
      return active === session && shouldRun();
    }

    // Adapter mô phỏng: hỗ trợ hủy, không có mạng hay dữ liệu ngoài.
    function readSnapshot({ signal, delayMs }) {
      const id = ++readSequence;
      return new Promise((resolve, reject) => {
        if (signal.aborted) {
          reject(signal.reason);
          return;
        }

        const timer = setTimeout(() => {
          signal.removeEventListener("abort", onAbort);
          resolve({ id, sampledAt: new Date().toLocaleTimeString() });
        }, delayMs);

        function onAbort() {
          clearTimeout(timer);
          reject(signal.reason);
        }

        signal.addEventListener("abort", onAbort, { once: true });
      });
    }

    async function tick(session) {
      if (!owns(session)) return;
      session.timer = null;
      const controller = new AbortController();
      session.controller = controller;
      const delayMs = Number(delaySelect.value);
      state.textContent = `Lượt ${session.id}: đang đọc dữ liệu.`;
      note(`read: lượt ${session.id}, độ trễ ${delayMs} ms`);

      try {
        const data = await readSnapshot({
          signal: controller.signal,
          delayMs
        });
        if (!owns(session)) return;

        snapshot.textContent =
          `Bản đọc #${data.id}, nhận lúc ${data.sampledAt}.`;
        state.textContent = `Lượt ${session.id}: đang chờ lần đọc tiếp.`;
        note(`render: lượt ${session.id}, bản đọc #${data.id}`);
      } catch (error) {
        if (!owns(session) || controller.signal.aborted) return;
        state.textContent = "Đọc chưa thành công; sẽ thử lại theo lịch.";
        note(`error: lượt ${session.id}`);
      } finally {
        if (session.controller === controller) {
          session.controller = null;
        }
        if (owns(session)) {
          session.timer = setTimeout(() => {
            void tick(session);
          }, 2500);
        }
      }
    }

    function stop(reason) {
      const previous = active;
      active = null;
      if (!previous) return;

      if (previous.timer !== null) clearTimeout(previous.timer);
      previous.timer = null;
      previous.controller?.abort();
      previous.controller = null;
      note(`stop: lượt ${previous.id}; ${reason}`);
    }

    function reconcile(reason) {
      if (!shouldRun()) {
        stop(reason);
        if (disposed) {
          state.textContent = "Bảng đã tháo; cần tải lại trang để gắn mới.";
        } else if (!enabled) {
          state.textContent = "Bạn đã tạm dừng tự cập nhật.";
        } else {
          state.textContent = "Tạm ngừng vì trang không ở điều kiện chạy.";
        }
        return;
      }

      if (active) return;
      const session = {
        id: ++sessionSequence,
        timer: null,
        controller: null
      };
      active = session;
      note(`start: lượt ${session.id}; ${reason}`);
      void tick(session);
    }

    function onVisibility() {
      note(`visibility: ${document.visibilityState}`);
      reconcile("visibilitychange");
    }

    function onPageHide(event) {
      pageAway = true;
      note(`pagehide: persisted=${event.persisted}`);
      reconcile("pagehide");
    }

    function onPageShow(event) {
      pageAway = false;
      note(`pageshow: persisted=${event.persisted}`);
      reconcile("pageshow");
    }

    function onToggle() {
      enabled = !enabled;
      toggle.textContent = enabled ?
        "Tạm dừng tự cập nhật" : "Bật lại tự cập nhật";
      reconcile("thay đổi lựa chọn người dùng");
    }

    function dispose() {
      if (disposed) return;
      disposed = true;
      reconcile("tháo bảng");
      document.removeEventListener("visibilitychange", onVisibility);
      window.removeEventListener("pagehide", onPageHide);
      window.removeEventListener("pageshow", onPageShow);
      toggle.removeEventListener("click", onToggle);
      destroy.removeEventListener("click", dispose);
      toggle.disabled = true;
      destroy.disabled = true;
      delaySelect.disabled = true;
      note("dispose: đã bỏ listener của bảng");
    }

    document.addEventListener("visibilitychange", onVisibility);
    window.addEventListener("pagehide", onPageHide);
    window.addEventListener("pageshow", onPageShow);
    toggle.addEventListener("click", onToggle);
    destroy.addEventListener("click", dispose);

    // Khởi tạo cũng phải xét visibility; không chờ một thay đổi chưa xảy ra.
    // Lúc script này chạy trong document mới, chưa có pagehide của lần gắn này.
    reconcile("khởi tạo");
  </script>
</body>
</html>
```

`state` mô tả hoạt động hiện tại; `snapshot` giữ bản đọc thành công cuối cùng. Ví dụ không xóa bản xem trước lúc bị ẩn, nhưng cũng không dùng bản cũ để kết luận rằng một tác vụ mới đã thành công. Đổi lựa chọn độ trễ chỉ áp dụng cho lần đọc được bắt đầu sau đó; nó không sửa timer mô phỏng đã chạy.

### Bốn quyết định thiết kế và hai nhánh biên

1. **Một hàm điều phối thay vì nhiều lệnh start độc lập.** Các handler chỉ cập nhật đầu vào rồi gọi reconcile. Nhánh active đang tồn tại làm lần gọi lặp trở thành no-op, nên pageshow ban đầu không nhân đôi vòng đọc.
2. **Cấp quyền theo object session.** So sánh định danh không bị nhầm khi một lượt B được tạo sau lượt A. A không thể được nhận kết quả chỉ vì visibility lại thành visible; A phải còn là chính active hiện hành.
3. **Thu hồi trước, hủy sau.** stop xóa active trước khi abort, vì hủy có thể kích hoạt callback và tiếp tục promise. Mọi nhánh catch/finally của lượt mất quyền phải tránh sửa trạng thái của lượt mới.
4. **Giữ bản xem trước, không giả tạo độ mới.** snapshot không bị xóa khi tạm dừng; trạng thái hoạt động được mô tả riêng. Chỉ lần đọc thành công còn quyền mới thay dữ liệu, còn adapter thật cần chính sách xác nhận độ mới phù hợp nghiệp vụ.

**Biên 1 — tín hiệu đến khi không được phép chạy:** pageshow ở tab hidden chỉ bỏ cờ pageAway; điều kiện visibility vẫn ngăn mở lượt. Sau đó visibilitychange mới có thể tạo lượt. Ngược lại, visibility đã visible nhưng pageAway còn true thì vẫn phải chờ pageshow; không có handler nào được gọi thẳng tick bỏ qua cổng.

**Biên 2 — nguồn không hợp tác hủy:** thay riêng adapter bằng promise không nghe signal rồi dừng A và tạo B. A có thể hoàn tất về mặt vật lý, nhưng không render, không báo lỗi lên B và không tạo lịch tiếp. Muốn chứng minh giải phóng tài nguyên, phải kiểm tra riêng hợp đồng dừng của nguồn đó; chỉ thấy UI đúng là chưa đủ.

### Vì sao ví dụ không dùng setInterval?

Một `setInterval(async () => { ... })` không tự chờ promise trước khi gọi lần kế tiếp. Nếu đọc chậm hơn khoảng lặp, nhiều lần đọc có thể cùng diễn ra. Trong mẫu, chỉ nhánh `finally` của một lượt còn sở hữu mới đặt lịch cho lần tiếp theo. Trình tự là **đọc xong, chờ, đọc tiếp**, không phải liên tục kích hoạt theo lịch bất kể lần trước đã kết thúc chưa.

Thời gian chờ là khoảng tối thiểu được yêu cầu, không phải đồng hồ chính xác. Nếu công việc của bạn phụ thuộc một hạn chót thực tế, lưu mốc thời gian phù hợp rồi tính lại khi quay về; không đếm số callback timer để suy ra bao nhiêu thời gian đã trôi qua. Xem hợp đồng lập lịch trong [HTML Standard: Timers](https://html.spec.whatwg.org/multipage/timers-and-user-prompts.html#timers).

### Vì sao đăng ký listener một lần?

Listener vòng đời là bộ điều khiển của thành phần. Tài nguyên trong `active` là thứ mà bộ điều khiển bật và tắt. Khi phục hồi cùng document, listener đã gắn không cần được gắn lại bằng một closure mới. Nếu mỗi lần `pageshow` đều gọi toàn bộ hàm mount, ứng dụng có thể tích lũy bộ điều khiển thay vì chỉ khởi động lại công việc.

Trong ứng dụng nhiều thành phần, đặt các biến của mẫu trong một hàm mount và trả về `dispose`. Mỗi lần mount chỉ gọi một lần cho một vùng DOM; router hoặc chủ sở hữu vùng đó gọi `dispose` khi thật sự tháo view. “Không có hai session trong một lần mount” không tự ngăn được việc ứng dụng mount hai lần cùng một view.

## 5. Đọc các đường đi quan trọng của ví dụ

### Khởi tạo ở tab đang hiển thị

`reconcile("khởi tạo")` thấy đủ điều kiện, tạo lượt 1 và bắt đầu đọc. Khi `pageshow` của lần tải đầu đến, `active` đã tồn tại nên không có lượt 2 chỉ vì sự kiện đó. Sau mỗi lần đọc thành công, một timer chờ tiếp theo được giữ trong chính session ấy.

### Đang đọc chậm rồi đổi tab

1. Lượt A đang chờ `readSnapshot()`.
2. Visibility chuyển sang `hidden`; bộ điều phối gọi `stop()`.
3. `active` trở thành null trước khi signal bị abort.
4. Promise bị reject; nhánh catch của A không báo lỗi lên UI vì A đã mất quyền.
5. `finally` của A không đặt lịch đọc tiếp.
6. Khi trang lại `visible`, nếu vẫn bật tự cập nhật thì tạo lượt B với controller mới.

Không cần xóa bản đọc thành công cuối cùng để bảo đảm A không ghi tiếp. Quyền ghi thuộc về session chứ không thuộc về việc ô kết quả đang trống hay có chữ.

### Rời trang rồi Back, có bfcache

`pagehide` đặt `pageAway = true` và dừng lượt. Bộ điều khiển vẫn còn. Sau khi được phục hồi, `pageshow` đặt lại cờ rồi xét điều kiện. Nếu trang đang hiển thị và người dùng chưa tạm dừng, một lượt mới đọc ngay để xác nhận lại dữ liệu.

Nếu `pageshow` đến khi visibility vẫn là hidden, bảng chưa chạy. Khi tín hiệu visibility phù hợp đến sau đó, hàm điều phối xét lại và có thể bắt đầu. Nếu visibility được cập nhật trước `pageshow` trong một đường xử lý, cờ `pageAway` vẫn ngăn bắt đầu quá sớm. Đây là tác dụng của việc giữ đầu vào và điều phối chung, không phải yêu cầu tự phát sự kiện trình duyệt theo một thứ tự riêng.

Khi Back không dùng bfcache, document mới chạy đường khởi tạo bình thường. Đừng sửa ví dụ thành “chỉ cho chạy nếu `event.persisted` là true”, vì như vậy sẽ bỏ lỡ đường khởi tạo và các lần đổi tab thông thường.

### Người dùng đã tạm dừng trước khi rời trang

Sau khi phục hồi cùng document, `enabled` vẫn false. `pageshow` không được ghi đè ý định đó. Chỉ nút “Bật lại tự cập nhật” mới thay đổi đầu vào này. Khi bấm nút, ứng dụng vẫn xét visibility và `pageAway`, không gọi thẳng một hàm tạo timer bỏ qua các cổng còn lại.

### Thành phần đã bị tháo

`dispose()` đặt cờ kết thúc trước, thu hồi lượt, bỏ đúng các listener do bảng giữ, rồi vô hiệu hóa các điều khiển. Một promise cũ hoàn tất sau đó vẫn không có quyền ghi. Việc trang hiện lại không thể phục sinh lần mount đã kết thúc. Nếu cần bảng mới, chủ ứng dụng phải tạo một lần mount mới có chủ sở hữu mới.

## 6. Thay nguồn mô phỏng bằng nguồn thật

Phần điều phối không cần biết dữ liệu đến từ timer hay Fetch, nhưng adapter phải công bố rõ hợp đồng. Ví dụ dưới là **phương án thay thế** cho `readSnapshot()` trong mẫu, không phải đoạn cần chép nối thêm một định nghĩa trùng tên.

Giả sử ứng dụng của bạn đã cung cấp endpoint cùng origin `/api/learning-summary`, chỉ đọc, trả JSON như `{"id": 12}`. `id` ở đây là số phiên bản không âm của bản tổng hợp, không phải dữ liệu người dùng. Endpoint này không có sẵn trong file HTML; nếu chưa có backend phù hợp, giữ adapter mô phỏng để chạy bài.

```js
async function readSnapshot({ signal }) {
  const response = await fetch("/api/learning-summary", {
    signal,
    cache: "no-store"
  });
  if (!response.ok) {
    throw new Error(`Không đọc được bản tổng hợp: HTTP ${response.status}`);
  }

  const body = await response.json();
  if (body === null || typeof body !== "object" ||
      !Number.isSafeInteger(body.id) || body.id < 0) {
    throw new Error("Bản tổng hợp không đúng hợp đồng dữ liệu.");
  }

  return { id: body.id, sampledAt: new Date().toLocaleTimeString() };
}
```

`sampledAt` trong adapter này là thời điểm client xử lý được kết quả, không phải dấu thời gian xác nhận của máy chủ. `cache: "no-store"` là lựa chọn cho lần Fetch, không phải công tắc tắt bfcache của document. `fetch()` trả response HTTP không thành công không tự biến mọi mã 4xx/5xx thành rejection; nhánh `response.ok` là kiểm tra riêng. Hợp đồng signal và response được định nghĩa trong [Fetch Standard](https://fetch.spec.whatwg.org/#fetch-api).

Sau khi adapter trả về, `tick()` vẫn kiểm tra `owns(session)`. Đọc được JSON hợp lệ chỉ chứng minh dữ liệu đúng dạng, chưa chứng minh view này còn được phép nhận kết quả. Với dịch vụ thật, cần thêm chính sách lỗi phù hợp: giới hạn nhịp thử lại, backoff khi cần, xử lý hết phiên và hiển thị bản dữ liệu cũ có nhãn. Lỗi xác thực không nên bị biến thành một vòng thử lại vô hạn không giải thích.

Không tự động phát lại thao tác ghi như “nộp bài” hoặc “thanh toán” trong `pageshow`. Bài toán đọc lại bản tổng hợp khác với thực thi lại một hành động có tác dụng bên ngoài. Việc abort phía client không chứng minh máy chủ đã bỏ một thao tác ghi.

### Có cần làm mới toàn bộ dữ liệu mỗi lần không?

Không nhất thiết. Bảng mẫu chọn đọc ngay để dễ chứng minh tính đúng. Một ứng dụng lớn có thể giữ bản xem trước, đánh dấu “đang xác nhận lại”, so sánh phiên bản hoặc áp dụng thời hạn độ mới. Dù chọn gì, hãy tách hai câu hỏi:

1. Tài nguyên phục vụ cập nhật đã hoạt động lại chưa?
2. Dữ liệu đang hiển thị đã được xác nhận đủ mới cho tác vụ này chưa?

Một kết nối vừa mở không tự trả lời câu hỏi thứ hai. Ngược lại, có dữ liệu cũ để hiển thị không phải lý do giữ một kết nối của lượt đã mất chủ sở hữu.

## 7. Áp dụng nguyên tắc sở hữu cho các tài nguyên khác

Mẫu polling không phải một bộ quản lý chung cho tất cả API. Trước khi áp dụng, ghi rõ chủ sở hữu, chính sách dừng và cách phát hiện tài nguyên cũ cho từng loại:

| Tài nguyên | Khi tạm dừng theo chính sách của view | Khi cần hoạt động lại | Rủi ro phải giải quyết |
| --- | --- | --- | --- |
| Timer đọc định kỳ | Xóa lịch và thu hồi lượt | Tạo lịch mới sau lần đọc đầu | Lịch cũ tự tạo lịch mới trong `finally` |
| Yêu cầu đọc có signal | Abort và bỏ quyền nhận kết quả | Controller mới, request mới khi cần | Promise cũ hoàn tất sau khi view đổi trạng thái |
| Observer phục vụ một view | `disconnect()` hoặc bỏ các target theo hợp đồng cụ thể | Đăng ký lại những target hiện còn thuộc view | Ghi nhớ target đã bị thay trong DOM |
| Kênh hoặc kết nối dài hạn do view giữ | Đóng nếu chính sách chia sẻ và vòng đời yêu cầu | Mở lại và chờ trạng thái sẵn sàng | Hai kênh song song hoặc callback cũ cập nhật view mới |
| Tài nguyên dùng chung toàn ứng dụng | View bỏ phần đăng ký của mình | View đăng ký lại qua chủ quản lý chung | Một view tự đóng tài nguyên mà view khác vẫn cần |

Những hàng này là câu hỏi thiết kế cho ứng dụng, không phải tuyên bố rằng mọi API đều bắt buộc đóng mỗi lần hidden. Tài nguyên có tác động qua nhiều tab hoặc đòi hỏi điều kiện bfcache cần được đối chiếu thêm tài liệu của API và trình duyệt mục tiêu. Hướng dẫn [Chrome Page Lifecycle](https://developer.chrome.com/docs/web-platform/page-lifecycle-api) trình bày các trạng thái frozen/discarded; các hook như `freeze`/`resume` không được giả định là có trên mọi trình duyệt. Ví dụ chính không phụ thuộc chúng.

### Mở tài nguyên bất đồng bộ cũng có thể đến muộn

Một số API mở tài nguyên trả về sau khi view đã tạm dừng. Chỉ đặt `resource = null` trong stop là chưa đủ: promise mở cũ vẫn có thể trả về một tài nguyên mới. Hợp đồng thiết kế cần là:

```text
bắt đầu mở: giữ session của người yêu cầu
mở xong:
  nếu session còn sở hữu -> nhận tài nguyên
  nếu không -> đóng ngay tài nguyên vừa nhận, không gắn nó vào lượt mới
```

Chính sách “đóng ngay” chỉ áp dụng khi lượt này sở hữu riêng tài nguyên vừa mở. Nếu một tầng quản lý chia sẻ trả về tài nguyên dùng chung, phải gọi thao tác nhả đăng ký của tầng đó, không tự đóng toàn cục. Khi API có các sự kiện `close` hoặc `error`, callback của chúng cũng phải biết nó thuộc lượt nào trước khi sửa trạng thái.

### Sự kiện vòng đời không phải sự kiện của router

Điều hướng trong một ứng dụng single-page có thể chỉ đổi view của cùng document. Đừng chờ `pagehide` để cleanup view cũ trong trường hợp đó. Router hoặc chủ quản lý component phải gọi `dispose()` khi thay view. Sau này khi document thật sự bị ẩn hoặc khôi phục, chỉ các view còn được mount mới nghe sự kiện của chúng.

Cũng không dùng `focus` như bản sao của visibility: mất focus do người dùng chuyển sang thanh công cụ không nhất thiết là trang đã hidden. Chọn tín hiệu dựa trên chính sách tài nguyên, không dựa trên tên gọi có vẻ gần nhau.

## 8. Kiểm thử hành vi khôi phục, không chỉ kiểm tra có log

Hãy chạy các ca độc lập, tải lại trang trước mỗi ca nếu cần trạng thái ban đầu. Không cộng dồn số lượt giữa các ca để kết luận thất bại.

| Ca kiểm tra | Thao tác | Kết quả cần quan sát |
| --- | --- | --- |
| Khởi tạo visible | Mở trang ở tab đang hiển thị | Một `start`; `pageshow` đầu không tạo thêm một `start` nếu lượt cũ vẫn chạy |
| Đọc chậm rồi ẩn | Chọn 3.000 ms, chờ một dòng `read` mới, đổi tab trước khi đọc xong | Lượt cũ dừng; không có `render` của lượt đó sau khi đã bị thu hồi |
| Quay lại tab | Từ ca ẩn, trở lại trang | Một lượt mới đọc ngay, không phát hàng loạt lần đọc bù |
| Giữ ý định tạm dừng | Bấm tạm dừng, đổi tab rồi quay lại | Không có lượt mới cho đến khi bấm bật lại |
| Back có phục hồi | Điều hướng sang một trang HTTP/HTTPS khác cùng tab, sau đó Back | Nếu có `pageshow persisted=true`, bộ điều khiển cũ vẫn hoạt động nhưng chỉ có một lượt đọc hiện hành |
| Back không phục hồi | Thực hiện điều hướng mà trình duyệt không giữ bfcache | Document mới khởi tạo đúng; không yêu cầu phải có persisted=true |
| Tháo trong lúc chờ | Chọn đọc chậm, chờ bắt đầu rồi bấm Tháo bảng | Không render muộn, không tạo lịch mới; đổi tab và quay lại không bật lại bảng |
| Mở ở nền | Mở URL demo trong tab nền rồi mới chọn tab | Không bắt đầu polling chỉ vì trang có `pageshow`; khi visible thì xét để chạy |

Thao tác đổi độ trễ không sửa lần đọc đang chạy, nên ở ca đọc chậm hãy chờ nhật ký ghi rõ độ trễ 3.000 ms trước khi đổi tab. Số bản đọc có thể bị khuyết vì một lần đã bắt đầu nhưng bị hủy; không dùng việc số tăng không liên tục làm bằng chứng rò rỉ.

Để thử Back, dùng điều hướng cross-document thực sự, không chỉ đổi phần `#fragment` của URL. Nếu tạo một trang đi tiếp trong cùng dự án, trang đó chỉ cần một liên kết bình thường; dùng nút Back của trình duyệt để quay về demo. Bfcache phụ thuộc trình duyệt và điều kiện chạy, nên hãy ghi nhận giá trị persisted thay vì mặc định mọi lần Back đều phải dùng cache.

Tự gọi `dispatchEvent(new Event("pageshow"))` chỉ có thể chạm đến handler, không đưa document vào hoặc ra bfcache, không thực hiện việc đóng băng task và không kiểm chứng trình duyệt đã giữ trang. Có thể mô phỏng đầu vào để kiểm tra bộ điều phối trong unit test, nhưng kiểm thử tích hợp vẫn cần thao tác thật trên trình duyệt mục tiêu.

Nhật ký “stop” cũng chưa đủ để kết luận đúng. Cần kiểm tra **sau stop** không còn kết quả cũ ghi UI và không còn timer cũ tự lên lịch. Với nguồn thật, quan sát thêm request và tài nguyên tại công cụ phát triển; việc một lần render bị chặn không tự chứng minh kết nối cũ đã được giải phóng.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả thực tế | Cách sửa cụ thể |
| --- | --- | --- |
| Mỗi lần pageshow có thêm một bộ điều khiển hoặc vòng đọc | Gọi lại toàn bộ mount với closure mới thay vì chỉ tiếp tục tài nguyên | Mount một lần cho vùng DOM; handler chỉ cập nhật cờ và gọi reconcile có chốt active |
| Chỉ dừng khi pagehide.persisted là true | Lượt khi rời trang không có bfcache vẫn giữ quyền hoặc còn công việc | Dừng theo chính sách ở mọi pagehide; persisted dùng để phân loại, không là cổng cleanup duy nhất |
| Lần bật lại bị hủy ngay | Tái sử dụng signal đã abort; trạng thái đó không đặt lại được | Tạo AbortController mới cho lần đọc mới, không giữ một controller cho mọi đời lượt |
| Dữ liệu cũ đè lên dữ liệu sau khi quay lại | Chỉ gọi abort rồi tin nguồn chắc chắn dừng, hoặc chỉ kiểm tra visible sau await | Kiểm tra đúng active === session và điều kiện chạy sau await, trong catch và trước khi lên lịch |
| Đã stop nhưng vòng cũ sống lại | finally luôn đặt timeout, kể cả lúc promise bị hủy hoặc lượt bị thay | Chỉ đặt lịch nếu owns(session); dọn đúng timer của lượt trong stop |
| Người dùng tạm dừng nhưng Back lại tự bật | Handler vòng đời ghi đè enabled hoặc gộp ý định với trạng thái hidden | Giữ enabled riêng; chỉ nút của người dùng thay đổi nó, còn reconcile xét tổng hợp |
| Một view đóng kênh khiến view khác mất cập nhật | Cleanup nhầm tài nguyên chung thành tài nguyên sở hữu riêng | View nhả phần đăng ký qua tầng quản lý chung; chỉ chủ sở hữu được đóng tài nguyên riêng |
| Bản nháp mất dù đã có handler cuối | Pagehide hay sự kiện cuối khác không bảo đảm đến khi hệ điều hành kết thúc trang | Lưu thay đổi quan trọng dần theo chiến lược riêng; quản lý tài nguyên không thay thế lưu bền |

Các cách sửa không biến việc hidden thành quy tắc “tắt mọi API”. Chúng áp dụng cho chính sách của bảng này; tài nguyên khác phải có hợp đồng và chủ sở hữu riêng.

## Bài thực hành

Bốn bài là các ca **độc lập**, tăng từ kiểm tra chốt gọi lặp đến thiết kế nhận tài nguyên bất đồng bộ. Mỗi bài dùng fixture hoặc lần tải mới. Phép thử mô phỏng chỉ kiểm tra logic ứng dụng, không xác nhận trình duyệt đã dùng bfcache.

### Bài 1. Chứng minh reconcile không nhân đôi lượt

**Đầu vào:** Trang mẫu đang visible, enabled, pageAway=false, disposed=false. Trong cùng module script, giữ nguyên thuật toán và đọc sessionSequence trước/sau ba lần gọi reconcile liên tiếp, không đổi đầu vào ở giữa. Xét riêng hai fixture: đã có active và chưa có active.

**Yêu cầu đầu ra:** Cho biết số session được tạo thêm ở từng fixture, số lượt đọc có quyền và nơi cần đặt chốt để kết quả không phụ thuộc số handler đã cùng gọi reconcile. Không gọi tick thủ công để mô phỏng một sự kiện mới.

### Bài 2. Nguồn đọc không hỗ trợ hủy

**Đầu vào:** Trong một bản thử riêng, thay adapter mô phỏng bằng promise chỉ resolve qua timer, cố tình không nghe signal. Bộ kiểm thử kiểm soát thời gian: A bắt đầu ở t=0 và mất 3.000 ms; t=100 ms tạm dừng; t=200 ms bật lại tạo B mất 400 ms. B đủ điều kiện chạy trong suốt phần còn lại.

**Yêu cầu đầu ra:** Liệt kê kết quả được phép render đến hết t=3.000 ms, quyền đặt lịch của A/B và thời điểm bắt đầu lần đọc kế của B nếu lịch không bị đổi. Giải thích vì sao UI an toàn không chứng minh timer cũ đã bị hủy vật lý. Các mốc là dữ kiện test, không là bảo đảm thời gian thật.

### Bài 3. Nhãn độ mới cho bản xem trước

**Đầu vào:** Fixture đã nhận thành công một bản tại mốc T0. Sau đó tạm dừng, tiếp tục bằng lượt B; B thất bại một lần rồi thành công ở T1. Một kết quả cũ từ lượt A đã mất quyền có thể tới trong lúc B đang chờ.

**Yêu cầu đầu ra:** Thiết kế thông tin hiển thị gồm bản dữ liệu cuối, thời điểm thành công cuối và nhãn độ mới cho bốn trạng thái: tạm dừng, đang xác nhận, lỗi, thành công. Nêu nơi thay đổi từng trường và điều kiện chấp nhận kết quả. Thử riêng fixture chưa từng có bản thành công: không được tự tạo T0 hoặc giả một lần cập nhật.

### Bài 4. Tài nguyên mở xong sau khi view đã dừng

**Đầu vào:** Một adapter thử nghiệm openResource() trả promise cho một handle **sở hữu riêng**, có close() gọi một lần để giải phóng. A bắt đầu mở; A bị dừng; B bắt đầu mở; handle của A đến muộn; sau đó handle của B đến. Một lượt chỉ mở tối đa một handle. Lỗi mở cũng có thể đến sau khi A đã mất quyền.

**Yêu cầu đầu ra:** Viết hàm nhận handle có chốt quyền, hàm dừng gọi lặp an toàn và chính sách lỗi. Handle A phải được đóng đúng một lần, không được gắn vào B; handle B phải còn dùng được tới khi chính B dừng. Nêu thay đổi bắt buộc nếu adapter thật trả tài nguyên dùng chung thay vì riêng.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

### Bài 1

- Đã có active hợp lệ: tạo thêm 0 session. Chưa có active và đủ điều kiện: tạo thêm đúng 1 session ở lần reconcile đầu, hai lần sau không tạo thêm.
- Trong cả hai fixture, chỉ một session hiện hành có quyền đọc/ghi. Chốt phải nằm trong đường bắt đầu dùng chung, sau kiểm tra shouldRun và trước khi tạo session: nếu active đã tồn tại thì return.
- Có thể ghi note ở điểm tạo session và đếm chênh lệch sessionSequence; không kết luận từ tổng số lần handler chạy. Test này không kiểm chứng cơ chế đóng băng hay cache của trình duyệt.

### Bài 2

B bắt đầu ở t=200 và nhận thành công ở t=600 ms, nên chỉ kết quả B được render. Tại t=600, B đặt lịch chờ 2.500 ms: lần đọc kế bắt đầu ở t=3.100 ms nếu không có tín hiệu mới. Đến hết t=3.000 chưa có lần đọc tiếp đó.

A resolve ở t=3.000 nhưng active không còn là A; nhánh sau await bỏ dữ liệu và finally không đặt lịch. Timer vật lý của adapter A vẫn đã chạy đến lúc đó vì adapter cố tình bỏ qua signal. Chốt session đã bảo vệ giao diện nhưng muốn giải phóng công việc thật phải có cơ chế hủy được adapter hỗ trợ.

### Bài 3

| Trạng thái của fixture | Bản dữ liệu và thời điểm giữ lại | Nhãn cần thể hiện |
| --- | --- | --- |
| Tạm dừng sau T0 | Giữ bản tại T0, lastSuccess=T0 | Bản xem trước; đã tạm dừng |
| B đang đọc lại | Giữ bản tại T0 | Đang xác nhận lại |
| B lỗi | Vẫn bản tại T0, không đổi lastSuccess | Chưa xác nhận lại; lần đọc lỗi, sẽ thử lại theo chính sách |
| B thành công ở T1 | Nhận bản của B, lastSuccess=T1 | Đã cập nhật theo lần đọc thành công hiện hành |

Chỉ nhánh thành công sau owns(session) được đổi bản dữ liệu và lastSuccess. Catch hợp lệ chỉ đổi thông tin chất lượng/hoạt động, không sửa thời điểm thành công. Kết quả hoặc lỗi của A không đổi bất kỳ trường nào của B. Fixture chưa từng thành công giữ lastSuccess=null và nhãn “Chưa có dữ liệu”; có thể kèm “đang đọc” hoặc “lỗi” nhưng không gọi đó là bản đã cập nhật.

### Bài 4

Mã sau là một **bộ điều khiển riêng cho bài 4**, không chép nối các biến active vào demo chính. openResource và reportError do fixture cung cấp; reportError là callback đồng bộ không ném lỗi. Chỉ gọi begin khi chính sách của chủ sở hữu cho phép. Việc định danh active được cập nhật đồng bộ khi dừng hoặc thay lượt.

```js
function createResourceOwner(openResource, reportError) {
  let active = null;

  async function acquire(session) {
    try {
      const handle = await openResource();
      if (active !== session) {
        handle.close(); // Handle vừa mở thuộc riêng lượt đã mất quyền.
        return;
      }
      session.handle = handle;
    } catch (error) {
      if (active === session) reportError(error);
    }
  }

  function stop() {
    const previous = active;
    active = null;
    if (!previous) return;

    const handle = previous.handle;
    previous.handle = null;
    handle?.close();
  }

  function begin() {
    if (active) return;
    const session = { handle: null };
    active = session;
    void acquire(session);
  }

  return { begin, stop };
}
```

Nếu A chưa có handle lúc stop, không có gì để đóng tại đó. Khi handle A đến, phép so sánh thất bại nên acquire đóng nó, không ghi vào B. Nếu B đã có handle, stop tách handle rồi đóng; gọi stop lần hai không đóng lại. Lỗi mở của A bị bỏ khỏi UI hiện hành; lỗi của B được báo qua callback. Hợp đồng mẫu giả định close không ném; adapter có close có thể ném cần chính sách thu thập lỗi cleanup riêng, không để lỗi cũ ghi đè UI mới.

Với tài nguyên dùng chung, không được giữ nguyên lệnh close toàn cục. Adapter phải trả một phần đăng ký hoặc hàm release dành riêng cho lượt; nhánh nhận muộn nhả phần đăng ký ấy, còn tầng quản lý chung quyết định lúc nào thật sự đóng tài nguyên.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao pageshow không đủ để kết luận bảng cần chạy ngay? Khác biệt giữa khôi phục document và trở lại tab visible là gì?
2. Hai lần reconcile liên tiếp với cùng đầu vào có cần tạo hai session không? Đặc tính nào ngăn việc đó?
3. Vì sao active phải bị thu hồi trước khi gọi abort, và vì sao vẫn cần kiểm tra sau await?
4. Khi người dùng đã tạm dừng rồi trang được phục hồi từ bfcache, thành phần nào được phép thay đổi enabled?
5. Xóa timeout có giải phóng mọi tài nguyên và listener của view không? Vì sao tạm dừng khác dispose?
6. Bản dữ liệu cũ còn hiển thị hoặc một kết nối đã mở lại có chứng minh dữ liệu đủ mới không? Có nên phát lại một thao tác ghi trong pageshow không?

<details>
<summary>Đáp án gợi ý cho 6 câu tự kiểm tra</summary>

1. Pageshow có thể đến cho tab nền, nên vẫn phải đọc visibility và xét các cờ khác. Phục hồi bfcache tiếp tục document cũ; đổi tab có thể chỉ đổi visibility mà không có một pageshow mới.
2. Không. Reconcile gọi lặp an toàn: khi đủ điều kiện và active đã có, nó giữ nguyên lượt. Số lần nhận tín hiệu không phải số lần phải cấp quyền mới.
3. Abort có thể dẫn tới callback hoặc nhánh promise tiếp tục; thu hồi trước giúp chúng nhận ra lượt đã hết quyền. Adapter có thể bỏ qua signal hoặc đã hoàn tất, nên kiểm tra định danh sau await vẫn là chốt bảo vệ UI.
4. Trong bảng mẫu, chỉ thao tác chọn của người dùng ở onToggle thay đổi enabled. Pageshow chỉ cập nhật pageAway và tính lại điều kiện; không đảo ngược lựa chọn đã giữ trong document cũ.
5. Không. Timeout chỉ là một công việc; còn yêu cầu đang chờ, listener và tài nguyên khác. Tạm dừng giữ bộ điều khiển để tiếp tục, còn dispose dọn cả phần đăng ký của lần mount và không tự được phục sinh.
6. Không. Độ mới phải được xác nhận theo hợp đồng dữ liệu, riêng với việc tài nguyên hoạt động lại. Không tự phát lại thao tác ghi có tác dụng bên ngoài: khôi phục trang không là lệnh nộp lại, và abort client không chứng minh máy chủ đã bỏ thao tác trước.

</details>

## Checklist trước khi xuất bản

- [ ] Điều kiện chạy đọc đúng visibility hiện tại và tách enabled, pageAway, disposed thành các đầu vào riêng.
- [ ] Khởi tạo ở tab hidden chưa mở lượt; lần visible hợp lệ sau đó bắt đầu đúng một lượt.
- [ ] Gọi reconcile liên tiếp khi trạng thái không đổi không tăng sessionSequence.
- [ ] Mọi pagehide theo chính sách đều thu hồi lượt, không phụ thuộc persisted phải true.
- [ ] Thu hồi active trước khi hủy công việc; catch và finally của lượt cũ không sửa UI hay đặt lịch.
- [ ] Sau đọc thành công chỉ giữ một lịch tiếp; nguồn chậm không làm setInterval mở thêm nhiều lần đọc.
- [ ] Người dùng đã tạm dừng không bị pageshow hoặc visibility tự bật enabled.
- [ ] Dispose gọi lặp an toàn, gỡ đúng listener và chặn việc hiện lại tự mở lại view đã tháo.
- [ ] Handle riêng mở xong muộn được đóng; đăng ký tài nguyên chung được release qua đúng chủ quản lý.
- [ ] Lỗi không tạo timestamp thành công mới; UI phân biệt bản xem trước với dữ liệu đã xác nhận lại.
- [ ] Phép thử Back ghi nhận persisted thật và kiểm tra cả document mới; không dùng sự kiện tổng hợp để nhận là đã kiểm chứng bfcache.

## Kết luận

Khởi động lại tài nguyên không có nghĩa là khởi tạo lại tất cả. Một thiết kế dễ kiểm soát giữ bộ điều khiển sống qua những lần tạm dừng, tính lại điều kiện từ trạng thái hiện tại, tạo đúng một lượt hoạt động và thu hồi quyền của lượt cũ trước khi hủy công việc.

Khi có một điểm `await`, một timer hoặc một kết nối mở chậm, hãy tự hỏi: **kết quả này thuộc lượt nào, và lượt đó còn quyền tác động vào view không?** Câu hỏi ấy giúp cùng một thành phần hoạt động đúng cả lúc đổi tab, quay lại bằng lịch sử, lẫn lúc view thật sự bị tháo.

## Tài liệu tham khảo

- [HTML Standard: Page visibility](https://html.spec.whatwg.org/multipage/interaction.html#page-visibility): hợp đồng trạng thái `visible`/`hidden` và sự kiện cập nhật trên document.
- [HTML Standard: Unloading documents](https://html.spec.whatwg.org/multipage/document-lifecycle.html#unloading-documents): nền tảng xử lý `pagehide` và việc giữ document cho lịch sử.
- [MDN: Window pageshow event](https://developer.mozilla.org/en-US/docs/Web/API/Window/pageshow_event): các trường hợp phát sự kiện, bao gồm tab nền và phục hồi trang; phân biệt với visibility.
- [MDN: Window pagehide event](https://developer.mozilla.org/en-US/docs/Web/API/Window/pagehide_event): cách nghe sự kiện và giới hạn khi ứng dụng di động hoặc trình duyệt bị kết thúc.
- [web.dev: Back/forward cache](https://web.dev/articles/bfcache): mô hình phục hồi trang, ý nghĩa của persisted và khác biệt với HTTP cache.
- [DOM Standard: Aborting ongoing activities](https://dom.spec.whatwg.org/#aborting-ongoing-activities): hợp đồng signal/controller để xây dựng adapter có khả năng hủy.
- [Fetch Standard: Fetch API](https://fetch.spec.whatwg.org/#fetch-api): xử lý signal, response và promise trong phương án nguồn đọc thật.
- [Chrome for Developers: Page Lifecycle API](https://developer.chrome.com/docs/web-platform/page-lifecycle-api): tài liệu của trình duyệt về frozen/discarded và ranh giới hỗ trợ các hook mở rộng; không phải điều kiện bắt buộc của demo.
- [HTML Standard: Timers](https://html.spec.whatwg.org/multipage/timers-and-user-prompts.html#timers): ngữ nghĩa lập lịch và giới hạn về độ chính xác của callback.
