# Dọn dẹp tài nguyên và kiểm thử vòng đời gắn lại component

> **Trọng tâm bài học:** Phân chia tài nguyên theo instance, phiên kết nối và yêu cầu để component tháo rồi gắn lại vẫn hoạt động đúng một lần cho mỗi tác động. **Nguyên tắc cốt lõi:** Thu hồi quyền ghi của công việc cũ trước khi giải phóng tài nguyên, rồi kiểm tra cả khả năng hoạt động trở lại lẫn giới hạn của bằng chứng kiểm thử.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Lập bảng chủ sở hữu, thời điểm acquire và thao tác release cho timer, listener, observer và yêu cầu trễ.
- Tách phần khởi tạo một lần của instance khỏi setup/cleanup có thể lặp theo phiên kết nối.
- Thiết kế guard theo phiên và revision để từ chối kết quả cũ sau reconnect hoặc thay yêu cầu.
- Kiểm chứng rollback khi setup lỗi và việc tiếp tục cleanup khi một disposer ném lỗi.
- Viết phép thử reconnect hữu hạn có dữ kiện, kỳ vọng và phép so sánh không phụ thuộc tốc độ timer.
- Phân biệt chẩn đoán do component tự báo, mock, browser, bàn phím/AT và điều tra đường giữ bộ nhớ.

## 1. Bài toán không kết thúc ở lần render đầu tiên

Một Web Component có thể được gắn vào trang, tháo ra khi chuyển màn hình rồi gắn lại bằng chính đối tượng cũ. Trong lúc đó, mã của nó có thể giữ timer, nghe sự kiện trên document, quan sát thuộc tính hoặc đợi kết quả bất đồng bộ. Xóa hình chữ nhật khỏi màn hình không tự diễn đạt được tài nguyên nào phải dừng, dữ liệu nào phải giữ và callback nào không còn quyền cập nhật giao diện.

Bài này tập trung vào câu hỏi: **sau nhiều lần tháo và gắn lại, mỗi tác vụ còn đúng một chủ sở hữu không?** Ta không xây đồng hồ chính xác, không tải dữ liệu mạng và không chứng minh không còn rò rỉ bộ nhớ bằng một con số tự báo cáo.

Bạn cần biết class kế thừa HTMLElement, callback, tham chiếu đối tượng, Promise và thao tác DOM cơ bản. Cần phân biệt được dữ liệu sống cùng instance, tài nguyên theo phiên kết nối và yêu cầu có thể bị thay thế ngay trong cùng một phiên.

WHATWG nêu connectedCallback có thể chạy nhiều lần; constructor không nên phụ thuộc vào các thuộc tính hay con đã có sẵn của host. Callback kết nối còn có thể được xử lý khi phần tử không còn kết nối. Vì vậy, ví dụ tạo cấu trúc nội bộ một lần và kiểm tra isConnected trước khi mở phiên. [HTML Standard: constructor và reactions](https://html.spec.whatwg.org/multipage/custom-elements.html#custom-element-conformance)

## 2. Viết sổ tài nguyên trước cleanup

Component minh họa là ô chẩn đoán học tập ngoại tuyến:

- Timer đang hoạt động làm tăng một bộ đếm nhịp.
- Một sự kiện study-pulse trên document làm tăng bộ đếm pulse.
- Thuộc tính data-note của host được phản ánh vào chữ bên trong.
- Một nút nội bộ tạo bản chụp trễ của số nhịp.
- Tháo rồi gắn lại giữ bộ đếm nhưng không nhân đôi nguồn cập nhật.

Đây là hợp đồng do bài thực hành lựa chọn, không phải chính sách bắt buộc của mọi component.

| Thứ được giữ | Chủ sở hữu | Khi tháo | Khi gắn lại |
| --- | --- | --- | --- |
| Shadow tree, nút nội bộ | Instance | Giữ cấu trúc | Dùng lại |
| Bộ đếm nhịp và pulse | Instance | Giữ dữ liệu | Tiếp tục từ giá trị cũ |
| Listener trên nút nội bộ | Instance | Giữ cùng nút | Không đăng ký thêm |
| Listener trên document | Phiên kết nối | Gỡ khỏi đúng document cũ | Đăng ký cho phiên mới |
| Interval | Phiên kết nối | Clear handle | Tạo handle mới |
| MutationObserver | Phiên kết nối | Disconnect | Tạo mới, đọc trạng thái hiện tại |
| Timeout bản chụp | Yêu cầu trong phiên | Hủy nếu đang chờ | Không tự tiếp tục |
| Continuation đã được tạo | Yêu cầu trong phiên | Thu hồi quyền ghi | Không nhập nhầm vào phiên mới |

“Chỉ tạo giao diện một lần” không đồng nghĩa “chỉ tạo timer một lần trong cả đời”. Nếu cờ initialized khóa cả hai, timer đã clear có thể không được tạo lại sau reconnect.

Ba vòng đời có điểm kết thúc khác nhau:

1. **Instance:** dữ liệu và cấu trúc cần giữ để chính đối tượng còn có nghĩa.
2. **Phiên kết nối:** tài nguyên chỉ cần khi component tham gia tài liệu.
3. **Yêu cầu:** công việc có thể bị thay thế dù component vẫn đang kết nối.

## 3. Bốn bất biến để đối chiếu

Sơ đồ sau mô tả **chính sách của lab**, không phải thứ tự đầy đủ của hàng đợi reactions trong browser. Guard của timer/observer kiểm tra phiên; yêu cầu bản chụp kiểm tra thêm revision.

```mermaid
flowchart TD
  A["Nhận connectedCallback"] --> B{"Còn kết nối?"}
  B -->|"Không"| C["Không mở phiên"]
  B -->|"Có"| D{"Đã có phiên đúng document?"}
  D -->|"Có"| E["Giữ phiên, không acquire lại"]
  D -->|"Không"| F["Đóng phiên cũ và tạo phiên mới"]
  F --> G["Acquire và ghi cleanup tương ứng"]
  G --> H{"Setup hoàn tất?"}
  H -->|"Có"| I["Đọc note hiện tại và render"]
  H -->|"Không"| J["Thu hồi quyền và thử rollback"]
  I --> K["Timer, event, observer hoặc kết quả trễ đến"]
  K --> L{"Còn quyền ghi của loại callback?"}
  L -->|"Không"| M["Bỏ cập nhật cũ"]
  L -->|"Có"| N["Cập nhật model và render"]
  O["Nhận disconnectedCallback"] --> P["Thu hồi session và tăng revision"]
  P --> Q["Thử từng cleanup, giữ dữ liệu instance"]
  Q -->|"Nếu gắn lại"| A
```

### 3.1. Mỗi instance chỉ có một phiên hiện hành

Trường session chứa đối tượng phiên hoặc null. Mở lại tạo đối tượng mới; callback giữ tham chiếu phiên đã sinh ra nó. So sánh tham chiếu này phân biệt S1 và S2 dù cả hai dùng cùng instance.

isConnected riêng lẻ là chưa đủ: sau tháo/gắn, nó lại là true nhưng kết quả đang về có thể thuộc S1.

### 3.2. Thu hồi quyền trước khi giải phóng

Khi đóng, bỏ session hiện hành và đánh dấu phiên cũ hết hiệu lực trước khi chạy cleanup. Một bước giải phóng thất bại không làm callback cũ được phép ghi trở lại.

Đây là thứ tự thiết kế của bài, không tạo cơ chế đa luồng. Nó cho mã reentrant hoặc continuation chạy sau đó một điều kiện quyền sở hữu thống nhất.

### 3.3. Acquire đi kèm release

Ngay sau khi đăng ký tài nguyên bên ngoài thành công, ghi thao tác giải phóng tương ứng. Khi đóng, thử theo thứ tự ngược lại. Nếu một disposer ném lỗi, vẫn thử các disposer còn lại và ghi lỗi.

Danh sách cleanup nhỏ bên dưới chỉ phục vụ ví dụ. Nó không miễn cho người viết trách nhiệm hiểu từng API.

### 3.4. Reconnect đọc trạng thái hiện tại

Khi component không quan sát, trang vẫn có thể sửa data-note trên đối tượng đang giữ. Mở phiên mới phải đọc lại giá trị hiện tại, không chờ observer gửi lịch sử đã bỏ lỡ.

Nếu cần lưu mọi sự kiện nghiệp vụ, hãy thiết kế nguồn dữ liệu bên ngoài. Observer của giao diện không phải nhật ký bền vững.

## 4. Dọn đúng API và đúng đối tượng

### 4.1. Listener bên ngoài

Gỡ thủ công cần đúng event type, đối tượng hàm và capture flag. Một hàm mũi tên mới không có cùng danh tính với hàm từng đăng ký. Ví dụ giữ callback trong closure cleanup cùng chính document đã đăng ký. [MDN: removeEventListener](https://developer.mozilla.org/en-US/docs/Web/API/EventTarget/removeEventListener)

Listener trên nút nội bộ có vòng đời khác: nó được gắn một lần vào nút thuộc shadow tree của chính instance. Không cần gỡ/thêm lại mỗi phiên trong hợp đồng này. Nhưng không được suy ra mọi listener trên node bị tháo đều vô hại: phải xem ai còn giữ node và handler đang giữ gì.

### 4.2. AbortController không tự dừng mọi công việc

Listener đăng ký với signal được gỡ khi signal abort. Signal đã aborted không thể coi như signal mới chưa hủy; timer hay thư viện không nhận signal cũng không tự dừng theo. [DOM Standard: EventTarget](https://dom.spec.whatwg.org/#interface-eventtarget)

Bài dùng removeEventListener thủ công để nhìn rõ các cặp. Nếu chuyển sang AbortController, mỗi phiên cần controller mới và vẫn cần dọn phần tài nguyên không tham gia hợp đồng signal.

### 4.3. Observer và bản ghi đang chờ

MutationObserver.disconnect dừng quan sát và bỏ thông báo đã phát hiện nhưng chưa giao. Nếu cần giữ chúng, phải chủ động có chính sách như takeRecords. Lab chỉ cần giá trị data-note hiện tại, nên bỏ thông báo cũ và đọc lại khi reconnect là chủ ý. [MDN: MutationObserver.disconnect](https://developer.mozilla.org/en-US/docs/Web/API/MutationObserver/disconnect)

Observer chỉ theo dõi data-note trên host. Render sửa chữ trong shadow tree, không sửa thuộc tính đang quan sát, tránh vòng tự kích hoạt.

### 4.4. Timer không phải đồng hồ chuẩn

Khoảng 1.000 ms là yêu cầu lập lịch, không bảo đảm một callback mỗi giây thực tế. clearInterval/clearTimeout hủy công việc theo handle; không dùng số nhịp làm số giây học chính xác. [HTML Standard: timers](https://html.spec.whatwg.org/multipage/timers-and-user-prompts.html#timers)

Hủy handle tránh công việc thừa; guard quyền sở hữu bảo vệ lúc nhận kết quả. Hai việc bổ sung cho nhau.

## 5. Ví dụ hoàn chỉnh: ô chẩn đoán tháo và gắn lại

### 5.1. Dữ kiện và cách chạy

Lưu toàn bộ khối sau thành tệp HTML UTF-8 rồi mở bằng trình duyệt hỗ trợ Custom Elements, Shadow DOM và MutationObserver. Không dùng mạng, tài khoản, thư viện hay lưu trữ.

Trang giữ tham chiếu card để gắn lại **chính instance cũ**. Card chưa được thu gom lúc tháo là dự kiến, không phải bằng chứng rò rỉ.

Nút ngoài điều khiển mount/unmount, phát sự kiện cục bộ, sửa note và chụp chẩn đoán. “Thử 5 vòng” chỉ lặp hữu hạn năm lần remove/append. Nút bên trong tạo bản chụp trễ khoảng 800 ms.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Cleanup và reconnect</title>
  <style>
    body {
      max-width: 58rem; margin: 2rem auto; padding: 0 1rem;
      color: #162331; background: #f6f8fa;
      font: 1rem/1.55 system-ui, sans-serif;
    }
    .tools { display: flex; flex-wrap: wrap; gap: .6rem; }
    button { padding: .55rem .8rem; font: inherit; }
    button:focus-visible { outline: 3px solid #0759ad; outline-offset: 3px; }
    .bay { border: 1px dashed #7b8997; padding: 1rem; margin-block: 1rem; }
    pre { white-space: pre-wrap; overflow-wrap: anywhere; background: white; padding: 1rem; }
  </style>
</head>
<body>
  <h1>Cleanup và gắn lại cùng một component</h1>
  <p>Số nhịp là số callback được chấp nhận, không phải số giây.</p>
  <div class="tools" role="group" aria-label="Điều khiển phòng thực hành">
    <button id="mount" type="button">Gắn vào vùng A</button>
    <button id="unmount" type="button">Tháo khỏi trang</button>
    <button id="move" type="button">Chuyển giữa A và B</button>
    <button id="pulse" type="button">Phát một pulse</button>
    <button id="note" type="button">Đổi ghi chú</button>
    <button id="cycles" type="button">Thử 5 vòng tháo và gắn</button>
    <button id="inspect" type="button">Chụp chẩn đoán</button>
  </div>
  <p id="lab-status" role="status">Sẵn sàng.</p>
  <section class="bay" aria-labelledby="bay-a-title">
    <h2 id="bay-a-title">Vùng A</h2>
    <div id="bay-a"></div>
  </section>
  <section class="bay" aria-labelledby="bay-b-title">
    <h2 id="bay-b-title">Vùng B</h2>
    <div id="bay-b"></div>
  </section>
  <h2>Ảnh chụp chẩn đoán theo yêu cầu</h2>
  <p>Đây là trạng thái mã tự báo cáo, không phải phép đo bộ nhớ của browser.</p>
  <pre id="diagnostics"></pre>

  <script>
    class SessionProbe extends HTMLElement {
      #session = null;
      #started = 0;
      #stopped = 0;
      #ticks = 0;
      #pulses = 0;
      #note = "";
      #preview = "Chưa có bản chụp trễ.";
      #message = "Chưa mở phiên.";
      #ui;

      constructor() {
        super();
        const root = this.attachShadow({ mode: "open" });
        // Chuỗi hằng của tác giả, không nội suy dữ liệu đầu vào.
        root.innerHTML = `
          <style>
            :host { display: block; }
            article { border: 2px solid #356079; padding: 1rem; background: white; }
            h3 { margin-top: 0; }
            button { padding: .5rem .8rem; font: inherit; }
            button:focus-visible { outline: 3px solid #0759ad; outline-offset: 3px; }
            dt { font-weight: 650; }
            dd { margin: 0 0 .5rem; overflow-wrap: anywhere; }
          </style>
          <article>
            <h3>Ô chẩn đoán phiên kết nối</h3>
            <dl>
              <dt>Phiên hiện hành</dt><dd data-ui="active">Không</dd>
              <dt>Số callback nhịp được nhận</dt><dd data-ui="ticks">0</dd>
              <dt>Số pulse được nhận</dt><dd data-ui="pulses">0</dd>
              <dt>Ghi chú hiện tại</dt><dd data-ui="note">Chưa đọc.</dd>
              <dt>Bản chụp trễ</dt><dd data-ui="preview">Chưa có bản chụp trễ.</dd>
            </dl>
            <button data-ui="preview-button" type="button">Tạo bản chụp trễ</button>
            <p data-ui="message" role="status">Chưa mở phiên.</p>
          </article>
        `;
        this.#ui = {};
        for (const name of [
          "active", "ticks", "pulses", "note", "preview", "preview-button", "message"
        ]) {
          this.#ui[name] = root.querySelector('[data-ui="' + name + '"]');
        }
        // Listener theo instance: chỉ gắn một lần vào đúng nút nội bộ.
        this.#ui["preview-button"].addEventListener("click", () => {
          this.#requestPreview();
        });
      }

      connectedCallback() {
        this.#openSession();
      }

      disconnectedCallback() {
        this.#closeSession();
      }

      #owns(session) {
        return session !== null
          && this.#session === session
          && session.active
          && this.isConnected
          && this.ownerDocument === session.doc;
      }

      #openSession() {
        if (!this.isConnected) return;
        const doc = this.ownerDocument;
        const win = doc.defaultView;
        if (this.#session?.doc === doc && this.#session.active) return;

        this.#closeSession();
        if (!win || typeof win.MutationObserver !== "function") {
          this.#message = "Không mở được phiên: thiếu môi trường quan sát cần thiết.";
          this.#render();
          return;
        }

        const session = {
          active: true,
          started: false,
          doc,
          win,
          cleanups: [],
          requestRevision: 0,
          previewTimer: null
        };
        this.#session = session;

        try {
          const onPulse = () => {
            if (!this.#owns(session)) return;
            this.#pulses += 1;
            this.#render();
          };
          doc.addEventListener("study-pulse", onPulse, false);
          session.cleanups.push(() => {
            doc.removeEventListener("study-pulse", onPulse, false);
          });

          const observer = new win.MutationObserver(() => {
            if (!this.#owns(session)) return;
            this.#note = this.getAttribute("data-note") ?? "(không có)";
            this.#render();
          });
          // Có đường ngắt cả khi observe ném lỗi.
          session.cleanups.push(() => observer.disconnect());
          observer.observe(this, {
            attributes: true,
            attributeFilter: ["data-note"]
          });

          const timer = win.setInterval(() => {
            if (!this.#owns(session)) return;
            this.#ticks += 1;
            this.#render();
          }, 1000);
          session.cleanups.push(() => win.clearInterval(timer));

          this.#note = this.getAttribute("data-note") ?? "(không có)";
          this.#started += 1;
          session.started = true;
          this.#message = "Đã mở một phiên. Bộ đếm cũ được giữ lại.";
          this.#render();
        } catch (error) {
          this.#closeSession();
          this.#message = "Mở phiên không thành công; đã thử dọn phần tài nguyên được tạo.";
          this.#render();
          console.error("SessionProbe setup failed", error);
        }
      }

      #closeSession() {
        const session = this.#session;
        if (!session) return;

        // Thu hồi quyền trước khi giải phóng handle.
        this.#session = null;
        session.active = false;
        session.requestRevision += 1;

        const cleanups = session.cleanups.splice(0).reverse();
        if (session.previewTimer !== null) {
          const timer = session.previewTimer;
          session.previewTimer = null;
          cleanups.unshift(() => session.win.clearTimeout(timer));
        }

        for (const cleanup of cleanups) {
          try {
            cleanup();
          } catch (error) {
            // Một lỗi không làm bỏ qua các tài nguyên còn lại.
            console.error("SessionProbe cleanup failed", error);
          }
        }

        if (session.started) this.#stopped += 1;
        this.#message = "Phiên đã đóng; không tự tiếp tục bản chụp đang chờ.";
        this.#render();
      }

      #requestPreview() {
        const session = this.#session;
        if (!this.#owns(session)) return;
        const revision = ++session.requestRevision;
        if (session.previewTimer !== null) {
          session.win.clearTimeout(session.previewTimer);
        }
        const capturedTicks = this.#ticks;
        this.#message = "Đang tạo bản chụp trễ cho yêu cầu mới nhất.";
        this.#render();

        session.previewTimer = session.win.setTimeout(() => {
          if (!this.#owns(session) || session.requestRevision !== revision) return;
          session.previewTimer = null;
          // Continuation không bị clearTimeout thu hồi.
          Promise.resolve(capturedTicks).then((value) => {
            if (!this.#owns(session) || session.requestRevision !== revision) return;
            this.#preview = "Bản chụp đã nhận: " + value + " nhịp.";
            this.#message = "Bản chụp trễ đã sẵn sàng.";
            this.#render();
          });
        }, 800);
      }

      #render() {
        this.#ui.active.textContent = this.#owns(this.#session) ? "Có" : "Không";
        this.#ui.ticks.textContent = String(this.#ticks);
        this.#ui.pulses.textContent = String(this.#pulses);
        this.#ui.note.textContent = this.#note;
        this.#ui.preview.textContent = this.#preview;
        this.#ui.message.textContent = this.#message;
      }

      snapshot() {
        const session = this.#session;
        return {
          connected: this.isConnected,
          activeSession: this.#owns(session),
          sessionsStarted: this.#started,
          sessionsStopped: this.#stopped,
          ticks: this.#ticks,
          pulses: this.#pulses,
          note: this.#note,
          preview: this.#preview,
          previewTimerPending: this.#owns(session) && session.previewTimer !== null
        };
      }
    }

    if (customElements.get("session-probe")) {
      throw new Error("Tên session-probe đã đăng ký; hãy mở một trang lab mới.");
    }
    customElements.define("session-probe", SessionProbe);

    const byId = (id) => document.getElementById(id);
    const bayA = byId("bay-a");
    const bayB = byId("bay-b");
    const labStatus = byId("lab-status");
    const diagnostics = byId("diagnostics");
    const card = document.createElement("session-probe");
    card.setAttribute("data-note", "Ghi chú ban đầu");
    let noteNumber = 0;

    function showSnapshot(message) {
      diagnostics.textContent = JSON.stringify(card.snapshot(), null, 2);
      labStatus.textContent = message;
    }

    byId("mount").addEventListener("click", () => {
      if (card.parentNode !== bayA) bayA.append(card);
      showSnapshot("Thẻ đang ở vùng A.");
    });
    byId("unmount").addEventListener("click", () => {
      card.remove();
      showSnapshot("Đã tháo thẻ; instance vẫn được trang giữ để gắn lại.");
    });
    byId("move").addEventListener("click", () => {
      const target = card.parentNode === bayA ? bayB : bayA;
      target.append(card);
      showSnapshot(target === bayA ? "Đã chuyển sang A." : "Đã chuyển sang B.");
    });
    byId("pulse").addEventListener("click", () => {
      document.dispatchEvent(new Event("study-pulse"));
      showSnapshot("Đã phát đúng một sự kiện cục bộ.");
    });
    byId("note").addEventListener("click", () => {
      card.setAttribute("data-note", "Ghi chú lần " + (++noteNumber));
      showSnapshot("Đã đổi data-note; chụp ở lượt kế tiếp để xem observer.");
    });
    byId("cycles").addEventListener("click", () => {
      for (let index = 0; index < 5; index += 1) {
        card.remove();
        bayA.append(card);
      }
      showSnapshot("Đã thử hữu hạn 5 vòng; phát một pulse để kiểm tra nhân đôi.");
    });
    byId("inspect").addEventListener("click", () => {
      showSnapshot("Đã chụp trạng thái hiện tại.");
    });

    bayA.append(card);
    showSnapshot("Lab đã gắn thẻ vào A.");
  </script>
</body>
</html>
```

### 5.2. Đọc kết quả theo hợp đồng

Lần gắn đầu có activeSession=true, sessionsStarted=1 và sessionsStopped=0. Số nhịp tăng khi callback được chấp nhận, không nhất thiết trùng số giây đếm bằng tay.

Sau một lần tháo, activeSession=false. Chụp hai lần cách nhau vài giây: ticks không tự tăng. Pulse khi đang tháo không làm pulses tăng. Note sửa lúc tháo chưa nhất thiết được phản ánh trong snapshot; model đồng bộ lúc đang quan sát hoặc lúc mở phiên kế tiếp.

Gắn lại rồi phát một pulse: pulses tăng đúng một. Phép thử này ít phụ thuộc lịch timer. Nếu tăng hai hay nhiều hơn, tìm listener nhân đôi hoặc nguồn phát khác; không thêm debounce để giấu triệu chứng.

Diagnostics ngoài trang là ảnh chụp, không tự cập nhật. Handler đổi note chụp ngay, còn observer được giao thông báo sau đó, nên ảnh có thể còn note trước. Bấm Chụp ở lượt thao tác tiếp theo để đối chiếu. Không cần biến snapshot thành hàm ép model đồng bộ.

## 6. Đọc lab bằng các quyết định thiết kế

### 6.1. Cấu trúc instance không bị dựng lại mỗi lần

Shadow tree và listener nội bộ chỉ được tạo một lần. Không mở tài nguyên ngoài trong constructor. Tháo/gắn không thêm nút, không thêm handler trên cùng nút và không xóa bộ đếm.

Setup dùng doc/win ở thời điểm mở phiên. Closure cleanup giữ chính doc/win/handle lúc acquire, không tra biến toàn cục khác khi release. Nhờ đó, đối chiếu cặp tài nguyên không lẫn hai phiên.

Lab chỉ minh họa tháo, gắn và chuyển vùng trong cùng tài liệu. Nó không phải kiểm thử adoption qua iframe, scoped registry hay thay browsing context. Mở rộng phạm vi cần test riêng, không suy ra từ A/B.

### 6.2. Guard mở phiên không khóa cả đời

Khi phiên hiện hành đã thuộc cùng doc, mở lại không tạo tài nguyên. Khi đóng, session về null; lần gắn sau có thể tạo phiên mới.

Hai điều phải đồng thời đúng:

1. Mở khi đã mở không nhân đôi.
2. Mở sau khi đã đóng thực sự hoạt động trở lại.

Chỉ kiểm tra điều đầu dễ dẫn tới “an toàn nhưng không bao giờ chạy lại”. Chỉ kiểm tra điều sau dễ dẫn tới mỗi lần gắn thêm một timer.

### 6.3. Rollback setup giữ dữ liệu nghiệp vụ

Nếu observe hoặc bước sau ném lỗi, catch thử dọn phần đã acquire. Bộ đếm không bị reset. Không dùng catch rỗng rồi báo đã kết nối như thể setup thành công.

sessionsStarted chỉ tăng sau khi các đăng ký cần thiết xong. sessionsStopped tăng khi đóng phiên từng mở xong. Setup thất bại trước mốc đó không được tính như một phiên đầy đủ đã mở rồi đóng.

Một disposer lỗi không ngăn disposer sau được thử. Tuy vậy, mã chỉ ghi lỗi console khi release thất bại. activeSession=false chứng minh đã thu hồi quyền cập nhật của thiết kế, không chứng minh mọi tài nguyên ngoài đều được giải phóng thành công. Với tài nguyên thực quan trọng cần thêm quan sát lỗi và chính sách phục hồi.

### 6.4. Session và requestRevision trả lời hai câu hỏi

Session phân biệt các lần kết nối; revision phân biệt các yêu cầu trong cùng phiên. Cần kiểm tra cả hai ca: bấm bản chụp hai lần trong một phiên, và bấm rồi tháo/gắn trước khi kết quả cũ về.

Hủy timeout tránh công việc đang chờ. Guard trong Promise bảo vệ điểm nhận kết quả. Có clearTimeout không đồng nghĩa mọi continuation cũ đã biến mất.

Trong bản chạy thường, continuation của Promise.resolve rất ngắn; khó chen thao tác người dùng vào đúng ranh giới đó. Scheduler điều khiển được phù hợp để test nhánh guard, nhưng kết quả phải gọi là logic kiểm tra với mock, không kể như một race đã quan sát bằng chuột.

### 6.5. Observer đọc trạng thái thay vì tích lũy lịch sử

Khi đang gắn, thay data-note được observer chuyển vào model. Khi tháo, observer dừng. Lần mở sau đọc giá trị hiện tại để bù khoảng không quan sát.

Không xử lý lại một hàng đợi sự kiện cũ rồi cập nhật giao diện theo thứ tự đã lỗi thời. Nếu dữ liệu cần cộng dồn mọi thay đổi, đặt yêu cầu đó ở tầng dữ liệu; component hiển thị nhận snapshot phù hợp.

### 6.6. Không đọc to từng nhịp chẩn đoán

Nhịp và pulse là chữ chẩn đoán, không là live region tự nói mỗi giây. Status dành cho mốc như nhận yêu cầu hoặc có bản chụp. Render không gọi focus.

role=status là một phần thiết kế thông báo, không tự chứng minh người dùng đã nghe bằng mọi tổ hợp browser/AT. Cần quan sát riêng khi thử công nghệ hỗ trợ. [WAI: Status Messages](https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html)

## 7. Di chuyển, ẩn và hủy vĩnh viễn

### 7.1. Đúng với thao tác di chuyển đang dùng

Lab dùng append để chuyển A/B và chấp nhận mở lại phiên. Không thêm connectedMoveCallback rỗng chỉ để tránh thấy callback kết nối lại. Nếu setup phụ thuộc ancestor, bảo toàn phiên khi chuyển còn cần cập nhật phụ thuộc đó.

HTML có connectedMoveCallback cho thao tác di chuyển bảo toàn trạng thái tương ứng. Đây là lựa chọn riêng cần kiểm tra hỗ trợ và đường move thực tế, không phải lời hứa rằng mọi append bỏ qua disconnect/connect. [HTML Standard: bảo toàn trạng thái khi di chuyển](https://html.spec.whatwg.org/multipage/custom-elements.html#preserving-custom-element-state-when-moved)

### 7.2. Ẩn không đồng nghĩa disconnect

Panel dùng display:none hoặc hidden có thể vẫn trong cây tài liệu. Nếu sản phẩm muốn dừng khi ẩn, cần thêm trạng thái hoạt động hay giao thức suspend/resume.

Ví dụ định nghĩa tài nguyên theo kết nối, không theo mức xuất hiện trong viewport. Thử ẩn panel là ca ngoài chính sách tạm dừng hiện tại. Nếu yêu cầu sản phẩm đổi, hợp đồng và test phải đổi cùng nhau.

### 7.3. Destroy cần hợp đồng mạnh hơn

Destroy vĩnh viễn có thể xóa dữ liệu và cấm dùng lại. Trước khi thêm cần trả lời: gọi lặp có được không, gắn lại sẽ báo lỗi hay tạo mới, phần nào giữ để chẩn đoán, ai bỏ tham chiếu và công việc đang chờ được kết thúc thế nào?

Không gọi destroy từ mọi disconnectedCallback nếu còn muốn reconnect. Lab không có destroy và không tuyên bố thử garbage collection.

## 8. Kiểm thử theo từng lớp bằng chứng

### 8.1. Rà soát cấu trúc và cặp tài nguyên

Trước khi chạy browser, đối chiếu từng acquire/release:

- Listener ngoài có remove cùng callback/capture và đúng target.
- Timer có handle và cặp clear.
- Observer có disconnect cả khi setup lỗi.
- Callback kiểm tra phiên hiện hành, không chỉ isConnected.
- Close thu hồi quyền trước cleanup.
- Render không sửa data-note đang quan sát.
- Snapshot trả đối tượng mới với giá trị, không lộ session hay disposer.

Rà soát chưa cho biết lifecycle thực tế được browser gọi vào lúc nào.

### 8.2. Test bằng scheduler và DOM giả

Có thể dùng doubles cho HTMLElement, timer, observer và nút. Gọi thủ công lifecycle trong harness để kiểm tra mã ứng dụng theo thứ tự kiểm soát được:

1. Mở S1 và giữ callback/continuation của nó.
2. Đóng S1.
3. Mở S2 trên cùng instance.
4. Cố ý cho callback đã giữ của S1 chạy.
5. Kiểm tra model không thay đổi.
6. Cho callback S2 chạy, kiểm tra đúng thay đổi dự kiến.

Harness này không chứng minh browser vẫn gọi một callback đã hủy theo cách test cố ý làm. Nó chứng minh mã không chấp nhận kết quả sai chủ sở hữu trong môi trường giả.

Với lỗi setup, cho observe ném sau khi listener đã đăng ký. Kiểm tra listener được gỡ, session không còn hiện hành, dữ liệu cũ giữ nguyên và lần mở sau có thể thành công. Với lỗi cleanup, cho một disposer ném rồi kiểm tra các disposer sau vẫn được thử.

### 8.3. Test tích hợp browser thật

Bảng sau là **kế hoạch chạy**, không phải kết quả đã thực hiện. Ghi browser/phiên bản, hệ điều hành, cách mở tệp, kỳ vọng, quan sát và phần chưa thử.

| Ca | Thao tác | Kết quả cần đối chiếu |
| --- | --- | --- |
| Kết nối đầu | Mở trang mới, chụp | Phiên mở, started=1, không lỗi setup |
| Một event | Chụp rồi pulse một lần | pulses tăng đúng 1 |
| Tháo | Tháo, chụp hai lần cách nhau | active=false; ticks không tự tăng |
| Pulse lúc tháo | Chụp, pulse, chụp | pulses giữ nguyên |
| Reconnect | Gắn lại rồi pulse | Dữ liệu cũ còn; pulse tăng 1 |
| Lặp hữu hạn | Thử 5 vòng rồi pulse | Không nhân đôi xử lý |
| Note đang gắn | Đổi note, chụp lượt sau | Note mới được phản ánh |
| Note lúc tháo | Tháo, đổi note, gắn | Mở phiên đọc giá trị hiện tại |
| Bản chụp xong | Bấm nội bộ, chờ | Giá trị tương ứng lúc nhận yêu cầu |
| Tháo lúc chờ | Bấm nội bộ, tháo ngay, chờ, gắn | Không tự nhận hay tiếp tục yêu cầu cũ |
| Thay yêu cầu | Bấm nội bộ hai lần nhanh | Chỉ yêu cầu mới nhất được hoàn tất |
| Chuyển vùng | Chuyển A/B rồi pulse | Một lần nhận cho một event |
| Tháo lặp | Bấm tháo hai lần | Không lỗi mới; stopped không tăng vô cớ |
| Hai instance | Tạo hai thẻ riêng cùng class | Đóng một thẻ không hủy tài nguyên thẻ kia |

Hai instance phải là hai đối tượng, không phải hai ảnh diagnostics của một đối tượng. Khi pulse phát chung trên document, mỗi thẻ đang gắn nhận một lần là đúng hợp đồng.

### 8.4. Bàn phím và công nghệ hỗ trợ

Dùng Tab/Shift+Tab tới nút ngoài và nút bản chụp. Kích hoạt theo hành vi nút HTML gốc. Timer/observer không được kéo focus khỏi tác vụ. Kiểm tra tên nút, thứ tự đọc và status bằng tổ hợp AT cần hỗ trợ.

Nếu tác nhân khác tháo card khi focus bên trong, tác nhân đó cần chính sách chuyển focus có nghĩa. Lab tránh tự động làm vậy: nút ngoài thực hiện thao tác tháo, timer không tháo nội dung.

Unit test không xác nhận native Tab, accessibility tree, việc đọc status hay tuân thủ WCAG. Một lượt thử một tổ hợp browser/AT chỉ xác nhận phạm vi đã ghi, không thay đánh giá cả sản phẩm.

### 8.5. Chẩn đoán bộ nhớ

Heap tăng sau vài thao tác chưa đủ kết luận rò rỉ; lịch garbage collection và công cụ đang mở ảnh hưởng quan sát. Ngược lại, snapshot báo inactive không chứng minh sạch mọi tham chiếu.

Khi cần điều tra, tách việc cố ý giữ card khỏi kịch bản, tìm đường tham chiếu giữ đối tượng sau khi sản phẩm không còn cần, đối chiếu tài nguyên còn sống và lặp thao tác có kiểm soát. Không lấy thời điểm thu gom hoặc FinalizationRegistry làm điều kiện để nghiệp vụ đúng.

Cleanup xác định được bằng hợp đồng là mục tiêu đầu tiên. Chẩn đoán bộ nhớ là lớp bổ sung.

## Lỗi thường gặp và cách sửa

| Triệu chứng | Nguyên nhân cần kiểm tra | Hướng sửa |
| --- | --- | --- |
| Reconnect làm một pulse tăng nhiều | Listener ngoài không gỡ | Giữ handler/target theo phiên, gỡ đúng cặp |
| Timer đứng sau reconnect | Cờ initialized khóa cả đời | Tách cấu trúc instance và phiên |
| Callback cũ sửa phiên mới | Chỉ kiểm tra isConnected | So sánh session và revision |
| Note sửa lúc tháo không hiện | Dựa hoàn toàn observer cũ | Đọc lại trạng thái lúc mở |
| Setup lỗi còn listener ngoài | Không rollback phần đã acquire | Ghi cleanup ngay sau đăng ký |
| Một cleanup lỗi bỏ bước sau | Cả chuỗi nằm trong một try | Cô lập từng disposer và ghi lỗi |
| Chuyển vùng mất dữ liệu | Nhầm disconnect với hủy vĩnh viễn | Quy định dữ liệu instance giữ lại |
| Abort nhưng interval còn | Timer không tham gia signal | Clear riêng và guard |
| Remove listener vô hiệu | Khác hàm hoặc capture | Đối chiếu danh tính và cấu hình |
| Mock PASS nhưng browser sai | Harness cho thứ tự lý tưởng | Thêm tích hợp browser thật |
| Panel ẩn vẫn chạy | Nhầm visibility với kết nối | Thêm suspend/resume nếu cần |
| Inactive được hiểu là không leak | Tin số tự báo như phép đo | Kiểm tra đường giữ và tài nguyên riêng |
| Reconnect tạo nhiều nút | Dựng shadow tree mỗi connect | Tạo một lần hoặc render có hợp đồng |
| Yêu cầu cũ tự tiếp tục | Trộn công việc ngắn với dữ liệu bền | Kết thúc yêu cầu cũ, nhận yêu cầu mới |

## Bài thực hành

Mỗi bài là nhiệm vụ độc lập dùng dữ liệu hư cấu. Nếu sửa lab, bắt đầu từ bản sao sạch; không cần thực hiện bài trước. Không ghi “browser PASS” cho bảng suy luận hay harness giả.

### Bài 1. Chia quyền hủy subscription

Có nguồn cục bộ với API `subscribe(handler)`: mỗi lần gọi trả một hàm `unsubscribe` riêng. Hai thẻ A và B cùng dùng nguồn này, không gọi mạng. Mỗi thẻ cần đếm thông báo chỉ trong lúc kết nối, giữ tổng đã đếm qua reconnect.

**Đầu ra:** bảng instance/phiên gồm dữ liệu và tài nguyên, đoạn setup/cleanup tối thiểu không nhân đôi đăng ký, cùng kết quả mong đợi khi A tháo còn B ở lại. Quy định rõ gọi cleanup lặp.

### Bài 2. Mười vòng không lấy timer làm đồng hồ

Dùng `card` và `bayA` của lab, ban đầu card đang gắn. Không có tác nhân phát pulse nào khác. Viết mã chạy đồng bộ mười lần tháo/gắn, rồi phát đúng một `study-pulse`.

**Đầu ra:** so sánh snapshot trước/sau: chênh pulse, chênh số phiên mở/đóng và trạng thái kết nối. Sau đó tháo hai lần, phát một pulse và kiểm tra riêng tính idempotent. Không yêu cầu chênh ticks bằng một giá trị thời gian nào. Ghi môi trường thực sự đã chạy.

### Bài 3. Phân loại quyền của công việc trễ

Một scheduler giả giữ được callback để test chủ động gọi. Trong S1, yêu cầu R1 chụp 4 nhịp; R2 chụp 7 nhịp thay R1. Cho timeout R2 tạo continuation nhưng harness giữ continuation đó lại. Đóng S1, mở S2 rồi tạo R3 chụp 9 nhịp. Scheduler cố ý giao lần lượt: timeout R1, continuation R2 và cuối cùng timeout cùng continuation R3.

**Đầu ra:** bảng ba hàng cho biết công việc được ghi hay bị bỏ, điều kiện khiến nó mất quyền và giá trị preview cuối. Nêu thêm ca kiểm tra R1/R2 khi **chưa** đóng S1 để chứng minh riêng revision. Đây là phân tích hoặc mock có điều khiển, không phải mô tả một thứ tự đã quan sát từ browser.

### Bài 4. Thiết kế paused không trộn với disconnected

Sản phẩm yêu cầu property boolean `paused`: node vẫn gắn, timer và bản chụp trễ phải dừng; pulse và observer vẫn hoạt động. Khi bỏ paused, timer tiếp tục nhưng yêu cầu bản chụp cũ không tự chạy lại. Khi tháo, tất cả tài nguyên theo phiên phải dọn dù paused đang là gì.

**Đầu ra:** bảng ba trạng thái “đang gắn/chạy”, “đang gắn/paused”, “đã tháo”; quy tắc setter lặp, reconnect khi paused, quyền của continuation cũ và tên trường diagnostics cần bổ sung. Không cần viết lại toàn bộ class.

### Bài 5. Setup lỗi rồi thử lại, cleanup lỗi vẫn đi tiếp

Trong harness độc lập, cho `observe` ở lần mở đầu tiên ném lỗi sau khi listener document đã được đăng ký. Lần mở kế tiếp hoạt động bình thường. Trong một ca khác, mở thành công rồi cho disposer clearInterval ghi nhận lần gọi và ném lỗi; các disposer observer/listener vẫn khả dụng.

**Đầu ra:** bảng tài nguyên và log giải phóng dự kiến cho hai ca, các assertion về phiên/dữ liệu và thủ tục thử lại. Phân biệt “đã thử release” với “đã xác nhận release thành công”, không dùng số phiên làm phép đo rò rỉ bộ nhớ.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

### Đáp án Bài 1

Dữ liệu `count` thuộc instance và giữ qua reconnect; handle hủy thuộc phiên. Nguồn dùng chung, nhưng mỗi kết quả `subscribe` là một quyền đăng ký riêng:

```javascript
function createSubscriptionSession(source, onValue) {
  let current = null;

  return {
    open() {
      if (current) return;
      const session = { active: true, unsubscribe: null };
      current = session;
      try {
        const unsubscribe = source.subscribe((value) => {
          if (current !== session || !session.active) return;
          onValue(value);
        });
        if (current === session && session.active) {
          session.unsubscribe = unsubscribe;
        } else {
          unsubscribe();
        }
      } catch (error) {
        if (current === session) current = null;
        session.active = false;
        throw error;
      }
    },
    close() {
      const session = current;
      if (!session) return;
      current = null;
      session.active = false;
      const unsubscribe = session.unsubscribe;
      session.unsubscribe = null;
      if (unsubscribe) unsubscribe();
    }
  };
}
```

Đặt controller này ở mức instance; `onValue` tăng biến đếm của đúng instance. Gọi open khi kết nối hợp lệ, close khi tháo; close lặp không gọi unsubscribe lần nữa. Đoạn bổ sung giả định source trả hàm hủy đồng bộ và nếu subscribe ném thì không để lại đăng ký âm thầm; nguồn có hợp đồng khác cần adapter khác. Guard bảo vệ cả khi nguồn còn gọi callback cũ sau hủy. Khi A tháo, chỉ hàm hủy của A được gọi; một thông báo mới làm B tăng 1, A giữ nguyên. Nếu unsubscribe ném, báo lỗi và kiểm tra release riêng; guard đã thu hồi quyền không chứng minh nguồn thực sự ngừng giữ listener.

### Đáp án Bài 2

Có thể thêm đoạn này **ở cuối script của bản sao lab**, sau lần gắn ban đầu, để dùng được các biến card/bayA đang có:

```javascript
const beforeCycles = card.snapshot();
for (let index = 0; index < 10; index += 1) {
  card.remove();
  bayA.append(card);
}
document.dispatchEvent(new Event("study-pulse"));
const afterCycles = card.snapshot();
console.assert(afterCycles.connected && afterCycles.activeSession);
console.assert(afterCycles.pulses - beforeCycles.pulses === 1);
console.assert(afterCycles.sessionsStarted - beforeCycles.sessionsStarted === 10);
console.assert(afterCycles.sessionsStopped - beforeCycles.sessionsStopped === 10);

card.remove();
const afterFirstRemove = card.snapshot();
card.remove();
document.dispatchEvent(new Event("study-pulse"));
const afterSecondRemove = card.snapshot();
console.assert(!afterSecondRemove.connected && !afterSecondRemove.activeSession);
console.assert(afterSecondRemove.sessionsStopped === afterFirstRemove.sessionsStopped);
console.assert(afterSecondRemove.pulses === afterFirstRemove.pulses);
bayA.append(card);
```

Các kỳ vọng số phiên áp dụng đường remove/append của lab và không có lỗi setup. Pulse kiểm tra nhân đôi không phải đợi timer. Nếu assertion sai, ghi snapshot và lỗi console thay vì sửa số mong đợi cho khớp. Kết quả của đoạn chạy trên browser mới là bằng chứng native cho ca này; gọi thủ công callbacks trong harness chỉ là kiểm tra logic. Việc gắn lại cuối cùng là bước trả môi trường, không thuộc snapshot afterCycles.

### Đáp án Bài 3

| Công việc được giao trong giả lập | Quyền ghi | Lý do |
| --- | --- | --- |
| Timeout R1 của S1 | Bỏ | S1 không còn là session hiện hành; R1 cũng không phải revision mới nhất của S1 |
| Continuation R2 của S1 | Bỏ | Dù R2 từng mới nhất, S1 đã bị thu hồi và S2 là phiên khác |
| Timeout rồi continuation R3 của S2 | Được ghi nếu S2 vẫn hiện hành | Cả session, kết nối/document và revision của R3 còn khớp |

Preview cuối là `Bản chụp đã nhận: 9 nhịp.`; các kết quả 4 và 7 không được hiện xen vào S2. Ca riêng trong S1: tạo R1 rồi R2, chưa đóng phiên, chủ động giao timeout/continuation R1 và kiểm tra snapshot giữ nguyên; giao R2 thì nhận 7. Ca này bắt lỗi chỉ so session mà quên revision. Với ca đã đóng S1, kiểm tra cả điểm nhận timeout lẫn điểm nhận continuation, không chỉ kiểm tra clearTimeout đã được gọi. Nếu không có harness thực chạy, trình bày bảng này là suy luận chứ không gắn nhãn PASS.

### Đáp án Bài 4

| Trạng thái | Timer | Bản chụp | Pulse/observer | Dữ liệu |
| --- | --- | --- | --- | --- |
| Gắn/chạy | Một handle theo phiên | Được nhận yêu cầu mới | Hoạt động theo phiên | Giữ |
| Gắn/paused | Không có handle | Hủy chờ, tăng revision, không nhận yêu cầu mới | Vẫn hoạt động | Giữ |
| Tháo | Đã thử clear mọi handle | Hủy chờ và thu hồi session | Gỡ/disconnect | Giữ theo hợp đồng |

Setter chỉ làm chuyển trạng thái khi giá trị hiệu lực đổi; đặt true hai lần không tăng đăng ký hay gọi hủy vô cớ. Khi chuyển sang paused: ghi trạng thái, thu hồi revision yêu cầu, clear timeout, clear timer và render. Guard timeout/continuation cần từ chối khi paused hoặc revision không khớp. Bỏ paused chỉ tạo timer nếu phiên hợp lệ và chưa có timer; không tạo lại yêu cầu cũ. Reconnect khi paused vẫn mở listener/observer và đọc note nhưng không mở timer.

Thêm diagnostics như `paused`, `timerRunning`, `previewTimerPending`; không đổi activeSession thành false chỉ vì paused, bởi phiên vẫn giữ hai loại tài nguyên. Muốn triển khai thật cần tách handle timer thành phần có thể acquire/release độc lập, tránh cleanup cũ vô tình xóa handle mới. Hidden/display:none không tự gọi setter. Đây là hợp đồng thiết kế, chưa phải một tính năng có sẵn trong class gốc.

### Đáp án Bài 5

Ca observe lỗi: tài nguyên đã acquire gồm listener và đối tượng observer; cleanup observer được ghi **trước** observe. Interval chưa được tạo. Log dọn dự kiến là `observer.disconnect`, rồi `document.removeEventListener`; không có clearInterval. Session về null, dữ liệu nhịp/pulse trước lỗi không bị reset, started/stopped không tăng cho lần mở chưa hoàn tất. Kiểm tra từng API đã được thử, listener không còn nhận callback hợp lệ và callback bị giữ không thể ghi.

Sau đó thực hiện một lần disconnect/connected hợp lệ trong harness (hoặc tháo/gắn thật ở lượt tích hợp), khi observe không còn ném. Mong đợi một listener, một observer, một interval hiện hành và một pulse tăng đúng 1. Gọi connected lặp khi phiên này đang mở không tăng tài nguyên.

Ca cleanup lỗi sau mở thành công và không có bản chụp chờ: thứ tự thử là `clearInterval` (ném), `observer.disconnect`, `document.removeEventListener`. Bắt lỗi từng bước khiến hai thao tác sau vẫn chạy. Assert activeSession=false và callback phiên cũ không ghi dù scheduler cố tình giao lại. Log phải đánh dấu clearInterval **đã thử nhưng chưa xác nhận thành công**, không báo “mọi tài nguyên đã dọn”. Nếu có timeout bản chụp thì clearTimeout được thử trước chuỗi trên. Test này không cho biết browser còn giữ bao nhiêu byte hay lúc nào GC thu gom.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao constructor chạy một lần không có nghĩa tài nguyên chỉ cần acquire một lần?
2. Sau reconnect, isConnected=true có đủ cho phép kết quả cũ cập nhật không?
3. Vì sao close thu hồi session trước khi chạy danh sách disposer?
4. Khi nào disconnect observer rồi đọc note ở lần mở mới là chưa đủ cho dữ liệu nghiệp vụ?
5. Một cờ activeSession=false và một pulse tăng đúng 1 chứng minh được gì, chưa chứng minh được gì?
6. Vì sao giữ card trong biến để gắn lại và thấy nó chưa được thu gom không tự chứng minh rò rỉ?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Cấu trúc và dữ liệu có thể sống cùng instance, nhưng tài nguyên ngoài được cấp theo phiên. Sau lần clear khi tháo, reconnect cần acquire mới; cờ khởi tạo cả đời không được chặn bước này.
2. Không. Phiên cũ S1 và phiên mới S2 đều thuộc một instance đang kết nối ở thời điểm nhận kết quả. Phải kiểm tra danh tính phiên; yêu cầu có thể bị thay trong phiên còn cần revision.
3. Để callback cũ mất quyền ngay cả khi một disposer thất bại hoặc có mã gọi lại trong quá trình giải phóng. Thu hồi quyền và xác nhận tài nguyên đã release là hai điều kiện khác nhau.
4. Khi yêu cầu là giữ mọi biến đổi hay tính tổng sự kiện trong khoảng tháo. Note hiện tại là snapshot, không phục hồi lịch sử; cần nguồn dữ liệu/nghiệp vụ có hợp đồng lưu và đối chiếu riêng.
5. Cờ mô tả quyền theo model; pulse kiểm tra đường xử lý của ca đã chạy có nhân đôi hay không. Chúng không chứng minh mọi handle đã giải phóng, không có đường giữ bộ nhớ, native Tab đúng hay AT đọc thông báo.
6. Trang vẫn chủ ý cần đối tượng và giữ tham chiếu mạnh tới nó. Điều tra rò rỉ phải xét thời điểm sản phẩm không còn cần đối tượng, đường tham chiếu còn giữ và tài nguyên tồn tại, không ép GC theo một thời hạn.

</details>

## Checklist trước khi xuất bản

- [ ] Mỗi tài nguyên có chủ sở hữu instance/phiên/yêu cầu, handle hoặc hàm hủy và điểm release rõ ràng.
- [ ] Constructor không mở timer/listener bên ngoài; cấu trúc và handler nội bộ không bị nhân đôi qua reconnect.
- [ ] Mở phiên kiểm tra kết nối hiện tại và không acquire lại khi đã có phiên hợp lệ.
- [ ] Close thu hồi session/revision trước cleanup; close lặp không tăng stopped hay hủy phiên mới.
- [ ] Cleanup giữ đúng target, callback/capture và handle của lần acquire tương ứng.
- [ ] Setup lỗi thử rollback phần đã tạo, không báo thành công sớm và không khóa lần mở kế tiếp.
- [ ] Một disposer lỗi không ngăn các disposer còn lại được thử; báo cáo phân biệt thử hủy và hủy thành công.
- [ ] Callback trễ và continuation đều kiểm tra quyền ở điểm ghi; yêu cầu bị thay và phiên cũ có ca thử riêng.
- [ ] Note đổi lúc tháo được đọc lại khi mở; không diễn giải snapshot như nhật ký mọi thay đổi.
- [ ] Reconnect hữu hạn được đối chiếu bằng một event xác định và hai instance độc lập, không lấy nhịp làm đồng hồ.
- [ ] Đã ghi riêng đường native browser, bàn phím/AT, mock, trường hợp chưa chạy và giới hạn của diagnostics/bộ nhớ.
- [ ] Chuỗi template là hằng của tác giả, dữ liệu động dùng textContent; thao tác nền không tự cướp focus hay đọc to từng nhịp.

## 9. Điểm cần mang theo

Dọn dẹp tốt bắt đầu từ quyền sở hữu. Cấu trúc có thể sống cùng instance; timer/listener/observer chỉ sống trong phiên đã định nghĩa. Một yêu cầu bất đồng bộ có quyền nhỏ hơn phiên.

Khi tháo, thu hồi quyền kết quả rồi giải phóng. Khi gắn lại, đọc trạng thái hiện tại và mở phiên mới kiểm thử được. Đối chiếu cả không nhân đôi lẫn hoạt động trở lại, cả thành công lẫn setup lỗi.

Đọc mã, mock, browser, bàn phím, AT và bộ nhớ là các lớp bằng chứng khác nhau. Kết quả tốt ở một lớp không cho phép bỏ qua các lớp còn lại.

## Tài liệu tham khảo

- [WHATWG HTML: Requirements for custom element constructors and reactions](https://html.spec.whatwg.org/multipage/custom-elements.html#custom-element-conformance): Tra giới hạn constructor, callback kết nối lặp và việc không suy diễn trạng thái hiện tại chỉ từ tên callback.
- [WHATWG DOM: EventTarget](https://dom.spec.whatwg.org/#interface-eventtarget): Tra danh tính listener, tham số capture và việc gỡ listener qua signal.
- [WHATWG HTML: Timers](https://html.spec.whatwg.org/multipage/timers-and-user-prompts.html#timers): Tra cặp lập lịch/hủy theo handle và giới hạn bảo đảm về thời gian.
- [MDN: EventTarget.removeEventListener](https://developer.mozilla.org/en-US/docs/Web/API/EventTarget/removeEventListener): Đối chiếu ví dụ gỡ đúng listener và capture khi sửa cleanup.
- [MDN: MutationObserver.disconnect](https://developer.mozilla.org/en-US/docs/Web/API/MutationObserver/disconnect): Tra hàng đợi bản ghi chưa giao và lựa chọn takeRecords nếu cần giữ chúng.
- [W3C WAI: Understanding Status Messages](https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html): Xác định mốc trạng thái cần thông báo mà không chuyển focus, thay vì phát chẩn đoán liên tục.
