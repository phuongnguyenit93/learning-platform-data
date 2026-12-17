# Xử lý click, dblclick và hành vi kích hoạt mặc định

> **Trọng tâm bài học:** Xử lý click, dblclick và hành vi kích hoạt mặc định mà không làm lệnh ứng dụng chạy sai số lần. **Nguyên tắc cốt lõi:** Đếm tín hiệu riêng với đếm chuyển trạng thái, giữ điều khiển HTML native và coi bấm đúp là lối tắt bổ sung chứ không phải đường chức năng duy nhất.

## Mục tiêu học tập

- Dự đoán kết quả hai click rồi một dblclick trong ca con trỏ có dữ kiện xác định.
- Phân biệt số callback, số lần lựa chọn thật sự đổi và số đếm UIEvent.detail.
- Thiết kế lệnh chọn/mở gọi lặp an toàn cùng đường bàn phím tương đương.
- Kiểm chứng khác biệt giữa hủy mặc định, dừng truyền và hoàn tác cập nhật ứng dụng.
- Quan sát checkbox trong callback và sau lượt kích hoạt mà không nhầm trạng thái tạm với kết quả cuối.
- Thu hồi listener và quyền nhận kết quả bất đồng bộ khi demo kết thúc.

Một thẻ bài học có thể được chọn bằng một lần bấm, mở phần mô tả bằng nút riêng, và hỗ trợ bấm đúp như một lối tắt. Thiết kế tưởng đơn giản này dễ phát sinh ba lỗi: chọn hai lần khi bấm đúp, không dùng được bằng bàn phím, hoặc vô tình gửi một biểu mẫu vì nút thiếu `type`.

Cách tiếp cận trong bài là tách **tín hiệu đầu vào**, **lệnh của ứng dụng** và **hành vi có sẵn của phần tử HTML**. Ví dụ chỉ dùng dữ liệu học tập trên trang; không gửi mạng, không ghi lưu trữ và không thực hiện thao tác phá hủy. Bạn cần biết cách chọn phần tử DOM, đăng ký listener, đọc thuộc tính và cập nhật văn bản.

## 1. Click là ý định kích hoạt, không chỉ là một cặp thao tác chuột

Với một nút HTML có sẵn hành vi kích hoạt, `click` là điểm vào phù hợp cho lệnh “chọn bài”. Nó có thể đến từ chuột, chạm, bàn phím hoặc cơ chế tương tác mà công nghệ hỗ trợ cung cấp. Vì vậy không nên bắt người dùng đi qua `mousedown` rồi `mouseup` mới cho phép lệnh chạy. [MDN: click event](https://developer.mozilla.org/en-US/docs/Web/API/Element/click_event)

Ví dụ độc lập dưới đây có đúng một lệnh ứng dụng:

```html
<button type="button" id="choose">Chọn bài DOM</button>
<p id="result" role="status">Chưa chọn bài.</p>
<script>
  const choose = document.querySelector("#choose");
  const result = document.querySelector("#result");

  function selectLesson(id) {
    result.textContent = `Đang chọn: ${id}`;
  }

  choose.addEventListener("click", () => {
    selectLesson("dom-01");
  });
</script>
```

Để thử đường bàn phím, dùng Tab tới nút rồi kích hoạt bằng phím tương ứng của nút trong trình duyệt. Không thêm một listener `keydown` gọi lại `selectLesson()` chỉ để “hỗ trợ Enter”: phần tử native đã làm phần việc kích hoạt, còn listener bổ sung có thể khiến cùng một ý định đi qua hai đường nghiệp vụ.

Điều này không có nghĩa gắn `tabindex="0"` vào một `div` sẽ biến nó thành nút. Khả năng nhận focus và hợp đồng kích hoạt là hai việc khác nhau. Với lệnh thông thường, bắt đầu bằng `<button>`; với đích điều hướng, bắt đầu bằng `<a href="#reference">`. HTML quy định đường kích hoạt không dùng chuột của phần tử có activation behavior cũng đi qua sự kiện click. [HTML Standard: Activation behavior](https://html.spec.whatwg.org/multipage/interaction.html#activation-behavior)

Trong mã ứng dụng, ưu tiên đọc các trường cần cho quyết định thay vì kiểm tra cứng tên constructor. Tài liệu nền tảng hiện mô tả click bằng `PointerEvent`, kế thừa `MouseEvent`; một số môi trường cũ dùng `MouseEvent`. Không cần chặn lệnh chỉ vì môi trường không có kiểu object mà phép kiểm tra `instanceof` của bạn mong đợi. [MDN: kiểu của click](https://developer.mozilla.org/en-US/docs/Web/API/Element/click_event#event_type)

Với một nút có cả chữ và biểu tượng, `event.target` có thể là phần con được bấm. Listener đăng ký trực tiếp trên nút có thể dùng `event.currentTarget` để lấy điều khiển sở hữu hành vi. Ví dụ chính của bài giữ tham chiếu nút ngay từ lúc khởi tạo nên không cần suy ra lệnh từ vị trí phần tử con.

## 2. Bấm đúp không thay thế hai sự kiện click đã xảy ra

Trong ca chuột chính đơn giản, con trỏ giữ trên cùng vùng, không có mã thay DOM giữa chừng, chuỗi quan sát thường là:

```text
mousedown
mouseup
click       detail = 1
mousedown
mouseup
click       detail = 2
dblclick    detail = 2
```

Đây là ca học tập để đọc thứ tự, không phải hợp đồng rằng mọi thiết bị đều sinh mọi dòng giống nhau. Định nghĩa bấm đúp phụ thuộc cấu hình môi trường; không được khẳng định một hằng số như 250 ms là ngưỡng của mọi máy. `dblclick` đến sau các click liên quan, nên handler bấm đúp không quay ngược thời gian để bỏ hai lần xử lý trước. Hủy click cũng không ngăn nền tảng phát dblclick. [Pointer Events: dblclick và chuỗi sự kiện chuột](https://w3c.github.io/pointerevents/#dblclick)

`UIEvent.detail` cho biết số click trong chuỗi đối với click hoặc dblclick, không phải tổng số lần thực hiện nghiệp vụ từ khi mở trang. Số này phải được đọc theo loại sự kiện. Nó cũng không phải trường `detail` chứa payload tùy ý như ở `CustomEvent`. [MDN: UIEvent.detail](https://developer.mozilla.org/en-US/docs/Web/API/UIEvent/detail)

Hệ quả thiết kế quan trọng nhất là:

- Nếu một click nghĩa là “chọn”, hãy đặt trạng thái lựa chọn, không bật/tắt lựa chọn một cách mù quáng.
- Nếu bấm đúp nghĩa là “xem chi tiết của bài đang chọn”, mở chi tiết theo cách gọi lặp vẫn an toàn.
- Cung cấp nút “Xem chi tiết” riêng. Bấm đúp là lối tắt, không phải đường truy cập duy nhất.
- Không đặt hai lệnh đối nghịch, khó hoàn tác trên cùng một vùng chỉ vì chúng có tên sự kiện khác nhau.

So sánh hai cách cập nhật trạng thái do ứng dụng tự định nghĩa:

```js
// Hai click đưa selected trở lại trạng thái ban đầu.
let selected = false;
function toggleSelection() {
  selected = !selected;
}

// Gọi nhiều lần cùng một id vẫn biểu diễn cùng một lựa chọn.
let selectedId = null;
function chooseById(id) {
  if (selectedId === id) return false;
  selectedId = id;
  return true;
}
```

Hai hàm không có cùng hợp đồng. `return false` ở `chooseById()` là dữ liệu trả về cho caller của hàm này, không phải cơ chế hủy Event. Trong demo, giá trị đó giúp đếm số **lần trạng thái thật sự thay đổi**, tách khỏi số callback click.

### Từ tín hiệu tới trạng thái quan sát được

Sơ đồ mô tả các lệnh của demo, không hứa một nhịp bấm đúp cố định. Hai đường mở dùng chung một hàm; đường đọc trạng thái checkbox không tự chọn bài.

```mermaid
flowchart TD
    A["Kích hoạt nút Chọn bài"] --> B["Callback click tăng bộ đếm đầu vào"]
    B --> C{"Id đã được chọn?"}
    C -->|Chưa| D["Đặt id và tăng đúng một lần đổi lựa chọn"]
    C -->|Rồi| E["Giữ nguyên lựa chọn"]
    D --> F["Render bộ đếm và phản hồi"]
    E --> F
    G["Môi trường phát dblclick sau các click"] --> H["Tăng bộ đếm dblclick"]
    H --> I["Mở chi tiết theo phép đặt trạng thái"]
    J["Kích hoạt nút Xem chi tiết riêng"] --> I
    I --> K["Chọn id nếu cần, hidden false và aria-expanded true"]
    L["Chủ sở hữu gỡ demo"] --> M["Abort nhóm listener, vô hiệu hóa nút lệnh"]
    M --> N["Giữ nội dung và mặc định HTML không còn bị handler hủy"]
```

### Nếu thật sự cần “một lần hoặc hai lần, chỉ chọn một”

Ở thời điểm click đầu tiên, ứng dụng chưa biết người dùng có bấm lần nữa hay không. Một timer có thể trì hoãn lệnh một lần; handler dblclick có thể xóa timer chưa chạy. Tuy nhiên timer của bạn không biết chắc ngưỡng bấm đúp mà hệ điều hành và trình duyệt đang dùng. Nếu lệnh đã chạy, xóa timer sau đó không hoàn tác nó.

Vì vậy bài này không dùng trì hoãn để bảo đảm hai hành động loại trừ. Với một sản phẩm buộc phải dùng cách đó, cần nêu rõ độ trễ là chính sách riêng, giới hạn thao tác ở một preview có thể đảo ngược, có đường thay thế không đòi hỏi tốc độ, và kiểm tra các cấu hình người dùng. Với “chọn rồi mở chi tiết”, thiết kế tương thích ở trên đơn giản hơn và phản hồi nhanh hơn.

## 3. Hành vi mặc định thuộc phần tử, không thuộc tên hàm của bạn

Một listener JavaScript không tự thay toàn bộ ngữ nghĩa HTML. Những ví dụ sau cho thấy vì sao phải chọn phần tử trước khi thêm sự kiện:

| Phần tử và mục đích | Điều cần kiểm tra khi thiết kế |
| --- | --- |
| `<button type="button">` cho một lệnh nội bộ | Không gửi form chỉ vì được kích hoạt; ứng dụng thực hiện lệnh của mình |
| Nút gửi trong một form | Việc gửi là hợp đồng của form; đặt `type` rõ ràng và xử lý ý định gửi ở cấp form khi cần |
| `<a href="#reference">` | Liên kết có đích thực; không chặn điều hướng nếu ứng dụng không nhận trách nhiệm thay nó |
| `<input type="checkbox">` có label | Trình duyệt quản lý trạng thái đánh dấu; đọc kết quả thay vì luôn tự đảo `checked` lần nữa |
| Văn bản thông thường | Việc chọn văn bản bằng thao tác con trỏ có thể là hành vi hữu ích, không nên xóa trên toàn trang để phục vụ một lối tắt |

`button` có các trạng thái type cho gửi, đặt lại và nút thường. Trong một form thông thường, bỏ type có thể làm nút tham gia gửi form. Nút chỉ mở chi tiết nên ghi `type="button"` ngay trong HTML; không dựa vào một handler hủy để che một ngữ nghĩa sai. [HTML Standard: button](https://html.spec.whatwg.org/multipage/form-elements.html#the-button-element)

Khi cần thay một mặc định có thể hủy, dùng `event.preventDefault()` trong phần xử lý đồng bộ. Phương thức không thay cho `stopPropagation()`, không xóa các cập nhật JavaScript bạn đã làm và không có hiệu lực trong listener passive. Luôn xác định chính xác việc gì đang được thay, thay vì hủy tất cả click ở `document`. [MDN: preventDefault()](https://developer.mozilla.org/en-US/docs/Web/API/Event/preventDefault)

Một ví dụ nhỏ, độc lập với demo phía sau:

```html
<label>
  <input id="locked-check" type="checkbox">
  Ô thử có chính sách giữ nguyên trạng thái
</label>
<p id="locked-message" role="status"></p>
<script>
  const lockedCheck = document.querySelector("#locked-check");
  const lockedMessage = document.querySelector("#locked-message");

  lockedCheck.addEventListener("click", (event) => {
    if (event.cancelable) {
      event.preventDefault();
      lockedMessage.textContent = "Lượt thay đổi này đã được hủy.";
    }
  });
</script>
```

Điểm dễ nhầm: giá trị `checked` nhìn thấy **trong** callback click của checkbox không nhất thiết là trạng thái cuối cùng khi lượt kích hoạt đã kết thúc. HTML có bước đổi trạng thái trước khi phân phối và bước khôi phục khi lượt bị hủy. Demo chính có nút đọc trạng thái riêng để không trộn quan sát trong lượt với kết quả sau lượt. Trong mã sản phẩm chỉ cần phản ứng với thay đổi đã chấp nhận, handler `change` thường rõ nghĩa hơn việc suy đoán từ click. [HTML Standard: input activation](https://html.spec.whatwg.org/multipage/input.html#the-input-element)

Cũng không nên đồng nhất `element.click()` với toàn bộ thao tác vật lý. Phương thức phát click theo quy tắc HTML và có thể kích hoạt hành vi liên quan của phần tử, nhưng không phải một bộ phát lại toàn bộ chuỗi nhấn/thả, vị trí con trỏ và tương tác thật. Trong bài, nó chỉ thích hợp cho phép thử cục bộ có phạm vi được nêu rõ. [MDN: HTMLElement.click()](https://developer.mozilla.org/en-US/docs/Web/API/HTMLElement/click)

## 4. Ví dụ hoàn chỉnh: chọn bài, xem chi tiết và quan sát mặc định

### Phạm vi và cách chạy

Tạo một file `index.html`, chép toàn bộ mã dưới đây, rồi mở bằng trình duyệt hiện đại trong môi trường phát triển của bạn. Ví dụ dùng script thường đặt cuối body, không có import, Fetch hay tài nguyên ngoài.

Dữ kiện ban đầu:

- Có đúng một bài với id `dom-01`.
- Chưa có lựa chọn; chi tiết đang ẩn.
- Hai bộ đếm đầu vào click và dblclick đều bằng 0.
- Bộ đếm đổi lựa chọn bằng 0; việc chọn lại cùng id không tăng bộ đếm này.
- Checkbox “Đã xem” chưa được đánh dấu.
- Hai tùy chọn hủy mặc định đều tắt.

Các kết quả chính cần quan sát là lựa chọn hiện tại, trạng thái chi tiết, ba bộ đếm riêng và trạng thái checkbox đọc ở một lượt sau. Nhật ký chỉ phục vụ chẩn đoán; nó không quyết định trạng thái nghiệp vụ.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Phòng thử click và dblclick</title>
  <style>
    body {
      max-width: 54rem;
      margin: 2rem auto;
      padding: 0 1rem;
      font: 1rem/1.55 system-ui, sans-serif;
    }
    section, aside {
      padding: 1rem;
      border: 1px solid #64748b;
      border-radius: .6rem;
      margin-block: 1rem;
    }
    button { font: inherit; padding: .5rem .75rem; }
    button:focus-visible, a:focus-visible, input:focus-visible {
      outline: 3px solid #7c3aed;
      outline-offset: 3px;
    }
    .row { display: flex; flex-wrap: wrap; gap: .75rem; align-items: center; }
    label { display: block; margin-block: .6rem; }
    pre {
      white-space: pre-wrap;
      overflow-wrap: anywhere;
      min-height: 7rem;
      max-height: 22rem;
      overflow: auto;
      background: #f1f5f9;
      color: #0f172a;
      padding: 1rem;
    }
  </style>
</head>
<body>
  <h1>Chọn một bài học</h1>
  <p>
    Bấm nút Chọn bài bằng chuột hoặc bàn phím.
    Bấm đúp là lối tắt mở chi tiết; luôn có nút riêng cho cùng chức năng.
  </p>

  <section id="lab" aria-labelledby="lab-title">
    <h2 id="lab-title">Bài DOM</h2>
    <div class="row">
      <button id="choose" type="button">
        <span id="choose-label">Chọn bài DOM</span>
      </button>
      <button id="more" type="button"
              aria-controls="lesson-detail" aria-expanded="false">
        Xem chi tiết
      </button>
      <button id="close-detail" type="button">Ẩn chi tiết</button>
    </div>

    <p id="selection">Chưa chọn bài.</p>
    <p id="counts">click=0; dblclick=0; đổi lựa chọn=0</p>
    <aside id="lesson-detail" hidden>
      <h3>DOM và việc cập nhật trang</h3>
      <p>Nội dung mẫu: đọc cây, chọn phần tử và cập nhật văn bản.</p>
    </aside>

    <label>
      <input id="done" type="checkbox">
      Đã xem bài này
    </label>
    <label>
      <input id="freeze-done" type="checkbox">
      Thử hủy mặc định của click trên ô Đã xem
    </label>
    <button id="read-state" type="button">Đọc trạng thái ô Đã xem</button>
    <p id="check-result">Trạng thái đầu: chưa đánh dấu.</p>

    <p><a id="jump" href="#reference">Tới phần tham khảo trong trang</a></p>
    <label>
      <input id="keep-here" type="checkbox">
      Thử giữ liên kết ở chỗ hiện tại bằng preventDefault
    </label>
  </section>

  <p id="status" role="status">Demo đang hoạt động.</p>
  <p><button id="stop" type="button">Gỡ hành vi của demo</button></p>
  <h2>Nhật ký tối đa 50 dòng</h2>
  <p>Nhật ký không được đọc tự động liên tục; chỉ trạng thái ngắn có role=status.</p>
  <pre id="log" aria-label="Nhật ký sự kiện"></pre>

  <h2 id="reference" tabindex="-1">Tham khảo trong trang</h2>
  <p>
    Đây là đích liên kết nội bộ để thử hành vi điều hướng fragment.
    Không có yêu cầu mạng do mã JavaScript của demo tạo ra.
  </p>

  <script>
    "use strict";

    const lab = document.querySelector("#lab");
    const choose = document.querySelector("#choose");
    const more = document.querySelector("#more");
    const closeDetail = document.querySelector("#close-detail");
    const detail = document.querySelector("#lesson-detail");
    const selection = document.querySelector("#selection");
    const counts = document.querySelector("#counts");
    const done = document.querySelector("#done");
    const freezeDone = document.querySelector("#freeze-done");
    const readState = document.querySelector("#read-state");
    const checkResult = document.querySelector("#check-result");
    const jump = document.querySelector("#jump");
    const keepHere = document.querySelector("#keep-here");
    const status = document.querySelector("#status");
    const stop = document.querySelector("#stop");
    const log = document.querySelector("#log");

    const controller = new AbortController();
    const lines = [];
    const model = {
      selectedId: null,
      clicks: 0,
      doubleClicks: 0,
      selectionChanges: 0
    };
    let disposed = false;
    let sequence = 0;

    function listen(target, type, callback) {
      target.addEventListener(type, callback, {
        signal: controller.signal
      });
    }

    function writeLog(text) {
      lines.push(`${++sequence}. ${text}`);
      if (lines.length > 50) lines.shift();
      log.textContent = lines.join("\n");
    }

    function nameOf(node) {
      if (!(node instanceof Element)) return "không phải Element";
      return node.id ? `${node.localName}#${node.id}` : node.localName;
    }

    function renderCounts() {
      counts.textContent =
        `click=${model.clicks}; dblclick=${model.doubleClicks}; ` +
        `đổi lựa chọn=${model.selectionChanges}`;
    }

    function selectLesson(id) {
      if (disposed || model.selectedId === id) return false;
      model.selectedId = id;
      model.selectionChanges += 1;
      selection.textContent = `Đang chọn: ${id}`;
      renderCounts();
      return true;
    }

    function openDetails() {
      if (disposed) return;
      selectLesson("dom-01");
      detail.hidden = false;
      more.setAttribute("aria-expanded", "true");
      status.textContent = "Đã mở chi tiết bài DOM.";
    }

    function hideDetails() {
      if (disposed) return;
      detail.hidden = true;
      more.setAttribute("aria-expanded", "false");
      status.textContent = "Đã ẩn chi tiết; lựa chọn vẫn giữ nguyên.";
    }

    listen(choose, "click", () => {
      if (disposed) return;
      model.clicks += 1;
      const changed = selectLesson("dom-01");
      renderCounts();
      status.textContent = changed
        ? "Đã chọn bài DOM."
        : "Bài DOM đã được chọn; không tạo thêm lần đổi lựa chọn.";
    });

    listen(choose, "dblclick", () => {
      if (disposed) return;
      model.doubleClicks += 1;
      openDetails();
      renderCounts();
    });

    listen(more, "click", openDetails);
    listen(closeDetail, "click", hideDetails);

    listen(done, "click", (event) => {
      writeLog(`trong click của done: checked=${done.checked}`);
      if (freezeDone.checked && event.cancelable) {
        event.preventDefault();
        status.textContent = "Đã yêu cầu hủy lượt đổi ô; hãy đọc trạng thái sau lượt.";
      }
    });

    listen(done, "change", () => {
      checkResult.textContent = `change: checked=${done.checked}`;
      writeLog(`change của done: checked=${done.checked}`);
    });

    listen(readState, "click", () => {
      checkResult.textContent = `Đọc ở lượt mới: checked=${done.checked}`;
      status.textContent = "Đã đọc trạng thái hiện tại của ô Đã xem.";
    });

    listen(jump, "click", (event) => {
      if (keepHere.checked && event.cancelable) {
        event.preventDefault();
        status.textContent = "Đã giữ liên kết tại chỗ theo tùy chọn thử nghiệm.";
      }
    });

    for (const type of ["mousedown", "mouseup", "click", "dblclick"]) {
      listen(lab, type, (event) => {
        // Chụp dữ kiện ngay trong callback, không cất Event vào lines.
        const record = {
          type: event.type,
          target: nameOf(event.target),
          current: nameOf(event.currentTarget),
          detail: typeof event.detail === "number" ? event.detail : "n/a",
          cancelable: event.cancelable,
          canceled: event.defaultPrevented
        };
        writeLog(
          `${record.type}; target=${record.target}; current=${record.current}; ` +
          `detail=${record.detail}; cancelable=${record.cancelable}; ` +
          `defaultPrevented=${record.canceled}`
        );
      });
    }

    function dispose() {
      if (disposed) return;
      disposed = true;
      controller.abort();
      stop.removeEventListener("click", dispose);
      choose.disabled = true;
      more.disabled = true;
      closeDetail.disabled = true;
      readState.disabled = true;
      freezeDone.checked = false;
      freezeDone.disabled = true;
      keepHere.checked = false;
      keepHere.disabled = true;
      stop.disabled = true;
      status.textContent =
        "Đã gỡ JavaScript của demo. Checkbox và liên kết vẫn giữ hành vi HTML.";
    }

    stop.addEventListener("click", dispose, { once: true });
    renderCounts();
  </script>
</body>
</html>
```

### Đọc thiết kế thay vì chỉ nhìn bộ đếm

**Đầu vào và lệnh ứng dụng không dùng chung bộ đếm.** Hai callback click làm `model.clicks` tăng hai, nhưng `selectLesson("dom-01")` chỉ chuyển trạng thái một lần. Sự phân biệt này giúp chẩn đoán đúng: hai click trong một bấm đúp không phải bằng chứng trình duyệt “gọi trùng listener”.

**Mở chi tiết là thao tác đặt trạng thái.** `openDetails()` không đảo `hidden`. Nếu cả lối tắt và nút riêng đi vào cùng hàm thì kết quả vẫn là chi tiết đang mở, không phải mở rồi đóng. Một sản phẩm muốn nút bật/tắt có thể đặt một lệnh khác, nhưng không nên vô tình đưa ý nghĩa bật/tắt vào đường bấm đúp.

**Dữ liệu log được chụp tại thời điểm nhận.** Nhật ký lưu chuỗi, không lưu object Event hay mảng node. `current` trong trace root là `section#lab`, trong khi target có thể là `span#choose-label`. Không dùng tên phần tử con như một mã nghiệp vụ; model giữ id bài rõ ràng.

**Không chặn mặc định của toàn bộ phòng thử.** Handler liên kết chỉ hủy chính liên kết thử khi tùy chọn bật; checkbox thử chỉ hủy chính lượt đổi của nó. Những input dùng để chọn chính sách vẫn hoạt động native. Việc giữ các phạm vi riêng giúp người học biết lựa chọn nào tạo ra đầu ra nào.

**Listener và nội dung HTML có vòng đời khác nhau.** Gỡ demo kết thúc các listener đã đăng ký bằng controller. Checkbox “Đã xem” và liên kết nội bộ vẫn tồn tại, vẫn có ngữ nghĩa của chúng; không còn nhật ký hay handler hủy riêng. Các nút lệnh JavaScript được disabled vì không còn lệnh phía sau. Muốn trở về trạng thái đầu, tải lại trang.

## 5. Thử từng ca độc lập và giải thích đầu ra

Trước mỗi ca dưới đây, tải lại file để các bộ đếm và tùy chọn trở về dữ kiện đầu. Khi kiểm tra chuột, bấm đúng cùng phần chữ của nút chọn; việc bấm label checkbox là một phép thử khác với bấm trực tiếp ô vuông.

| Ca thử | Thao tác | Kết quả cần đối chiếu |
| --- | --- | --- |
| Một lần chọn | Bấm nút Chọn bài một lần | Chọn dom-01, click=1, dblclick=0, đổi lựa chọn=1, chi tiết còn ẩn |
| Chọn lặp | Bấm chọn hai lần đủ chậm để không tạo dblclick | click=2, đổi lựa chọn vẫn 1, chi tiết còn ẩn |
| Bấm đúp | Bấm đúp bằng nút chính tại cùng vị trí | Trong ca được môi trường nhận là dblclick: click=2, dblclick=1, đổi lựa chọn=1, chi tiết mở |
| Đường chức năng rõ ràng | Bấm Xem chi tiết, rồi Ẩn chi tiết | Bài được chọn một lần; các bộ đếm chỉ dành cho nút Chọn bài vẫn bằng 0; chi tiết đóng ở cuối |
| Bàn phím | Tab đến Chọn bài rồi kích hoạt; Tab đến Xem chi tiết rồi kích hoạt | Cùng lựa chọn và chi tiết như lệnh tương ứng; không đòi hỏi dblclick hoặc phải bấm hai phím thật nhanh |
| Checkbox bình thường | Bấm trực tiếp ô Đã xem, sau đó Đọc trạng thái | Kết quả cuối checked=true, có change, không tự đảo lại bằng mã ứng dụng |
| Checkbox bị hủy | Bật tùy chọn hủy ô, bấm ô Đã xem, rồi Đọc trạng thái | Cuối ca checked=false; log trong callback có thể thể hiện giá trị tạm, không được dùng nó làm kết luận cuối |
| Liên kết bình thường | Không bật giữ liên kết, bấm liên kết nội bộ | Đi tới fragment reference; mã ứng dụng không hủy click |
| Liên kết bị hủy | Bật giữ liên kết rồi bấm liên kết | Không thực hiện điều hướng fragment do lượt click này; trace root vẫn nhận click và thấy cờ hủy đã đặt |
| Gỡ demo | Bấm Gỡ hành vi, sau đó dùng checkbox và liên kết | Các nút lệnh đã disabled; checkbox và liên kết còn hành vi native; nhật ký không thêm dòng mới |

Đừng dùng tổng số dòng của cả trang làm số lượng click của nút chọn. Cùng một ca có thể tạo log từ nút điều khiển, input chính sách hoặc label. Bộ đếm `model.clicks` chỉ tăng trong listener của `choose`; bảng thử dựa trên phạm vi đó.

Với ca bàn phím, không yêu cầu trace phải có `mousedown` và `mouseup`. Bảng này kiểm tra chức năng và số lần đổi trạng thái; thứ tự phím cụ thể để kích hoạt từng loại control thuộc hợp đồng của control và môi trường. Cũng không dùng `detail === 1` như điều kiện bắt buộc mới cho một click chạy lệnh, vì đường kích hoạt không dùng con trỏ không nhất thiết mang cùng số đếm.

Hai nhánh biên nên thử thêm:

1. **Bấm phần nền trong section.** Root có thể ghi sự kiện, nhưng bộ đếm và lựa chọn của nút không đổi. Đây là tín hiệu sự kiện có đi qua vùng quan sát, không phải yêu cầu chọn bài.
2. **Mở chi tiết nhiều lần rồi ẩn một lần.** `aria-expanded` của nút Xem chi tiết và `hidden` của vùng chi tiết phải tương ứng. Idempotence của mở không đồng nghĩa thao tác ẩn bị vô hiệu hóa.

Không có phép thử tổng hợp nào ở đây thay thế việc thao tác thật bằng bàn phím, con trỏ và công nghệ hỗ trợ. Kiểm thử hàm có thể xác nhận `selectLesson()` không tăng đếm khi id không đổi; chỉ phép thử trình duyệt mới xác nhận đường đầu vào, mặc định HTML và trạng thái focus thực tế của giao diện.

## 6. Thay đổi cách tương tác mà không làm mất khả năng truy cập

Bấm đúp đòi hỏi nhịp thao tác và không phải lựa chọn tự nhiên trên mọi thiết bị. Một trang học không nên buộc người dùng thực hiện động tác đó mới xem được mô tả. Trong demo, nút Xem chi tiết luôn hiển thị, là nút HTML thật và đi vào cùng lệnh `openDetails()`.

W3C giải thích yêu cầu thao tác được qua bàn phím mà không đòi hỏi thời điểm đặc thù của từng phím. Áp dụng ở đây là giữ đường chức năng riêng, có tên, nhận focus, thay vì tự thiết kế một “bấm đúp bằng Enter” có giới hạn thời gian. [W3C WAI: Keyboard](https://www.w3.org/WAI/WCAG22/Understanding/keyboard.html)

Các lựa chọn cụ thể trong demo là quyết định thiết kế của bài, không phải một mẫu đáp ứng mọi giao diện:

- Giữ viền focus nhìn rõ; không xóa outline chỉ vì giao diện có chuột.
- Phần chi tiết mở ngay dưới vùng điều khiển, không tự cướp focus khỏi nút.
- Chỉ thông báo trạng thái ngắn qua `role="status"`; không biến mọi dòng mouseup/click thành thông báo liên tục.
- Không cần `role="button"` trên một button đã có ngữ nghĩa đúng.
- Không dùng toàn bộ card làm vùng click nếu card chứa các điều khiển khác mà chưa có chính sách phân chia trách nhiệm.

Nếu chuyển thiết kế thành danh sách nhiều bài, cần xác định rõ root quản lý, tìm đúng nút lệnh, giữ mã bài theo dữ liệu và bỏ qua sự kiện của widget lồng. Đừng thêm listener click vào card rồi thêm một listener khác cùng thực hiện lệnh ở button con mà không có quy tắc, vì một lượt bubble có thể làm nghiệp vụ chạy hai lần do chính mã ứng dụng.

## 7. Từ cập nhật cục bộ tới công việc bất đồng bộ

Trong demo, chọn và mở chỉ là cập nhật DOM đồng bộ. Nếu đổi mở chi tiết thành tải dữ liệu, hai yêu cầu sau cần được thiết kế riêng:

1. Một ý định lặp lại có tạo lượt tải mới hay dùng lại dữ liệu/lượt đang có?
2. Khi đổi bài hoặc tháo view, lượt cũ còn được ghi giao diện không?

Một bộ đếm click hoặc `preventDefault()` không trả lời được hai câu hỏi này. Mô hình ứng dụng phải quản lý trạng thái đang chờ và quyền sở hữu kết quả. Ví dụ độc lập sau chỉ mô tả chính sách **chỉ nhận kết quả của lựa chọn mới nhất**; caller cung cấp hàm `load` và `render`, không giả định một API ngoài tồn tại:

```js
function createDetailLoader(load, render) {
  let generation = 0;
  let disposed = false;
  let controller = null;

  async function open(id) {
    if (disposed) return;
    const ticket = ++generation;
    controller?.abort();
    const ownController = new AbortController();
    controller = ownController;

    try {
      const data = await load(id, ownController.signal);
      if (disposed || ticket !== generation || ownController.signal.aborted) {
        return;
      }
      render({ kind: "ready", id, data });
    } catch (error) {
      if (disposed || ticket !== generation || ownController.signal.aborted) {
        return;
      }
      render({ kind: "error", id, message: "Không đọc được chi tiết." });
    } finally {
      if (controller === ownController) controller = null;
    }
  }

  function dispose() {
    if (disposed) return;
    disposed = true;
    generation += 1;
    controller?.abort();
    controller = null;
  }

  return { open, dispose };
}
```

Đây là chính sách của ví dụ, không phải hệ quả tự động của Event. `open("a")` rồi `open("a")` vẫn thay lượt đọc; muốn gộp cùng id cần thêm hợp đồng cache hoặc lượt đang chờ. Việc abort có dừng công việc vật lý hay không phụ thuộc `load` có hợp tác; so sánh generation là hàng rào không nhận kết quả cũ. Với hai id khác nhau, kiểm tra trạng thái “ready” phải dựa vào ticket và id được chụp từ lúc gọi, không đọc lại một Event cũ sau await.

Không đặt `event.preventDefault()` sau await rồi mong hủy được hành vi điều hướng đã xảy ra. Nếu handler nhận trách nhiệm thay một mặc định, quyết định đó phải được đưa ra trong lượt đồng bộ; tiến trình tải sau đó có đường báo lỗi và hồi phục riêng.

## Lỗi thường gặp và cách sửa

Các hàng dưới thay cho cách chữa bằng chặn mọi sự kiện. Đầu tiên xác định tín hiệu, nơi chạy lệnh và mặc định thật sự liên quan; mỗi hàng có một cách kiểm chứng cụ thể.

| Biểu hiện / cách làm sai | Nguyên nhân / hệ quả thực tế | Cách sửa cụ thể |
| --- | --- | --- |
| Một lần dùng bàn phím chạy lệnh hai lần | Nút native vừa có click handler vừa có keydown handler gọi cùng lệnh; hai đường do ứng dụng tạo ra | Giữ click làm điểm vào lệnh của nút native, bỏ keydown gọi lệnh trùng; đếm nơi đổi model và thử lại bằng Tab/kích hoạt |
| Bấm đúp làm lựa chọn trở về ban đầu | Click handler đảo boolean hai lần thay vì đặt id cần chọn | Dùng phép đặt id như selectLesson; ca hai click phải cho click=2 nhưng đổi lựa chọn=1 |
| Đã hủy dblclick mà tác vụ click vẫn chạy | Click đã đi trước; preventDefault không hoàn tác JavaScript của lượt khác | Cho hai lệnh tương thích hoặc dùng điều khiển riêng; không dùng hủy dblclick như cơ chế rollback |
| Nút mở chi tiết vô tình gửi form | HTML thiếu type rõ ràng hoặc có form owner ngoài dự kiến | Đặt type="button" cho lệnh nội bộ, kiểm tra form owner; không hủy mọi click trên body để che cấu trúc sai |
| Log checkbox khác trạng thái nhìn thấy cuối lượt | Click của checkbox có bước đổi trước phân phối rồi có thể khôi phục khi bị hủy | Thử trực tiếp ô vuông ở fixture mới; so sánh log trong click, sự kiện change và nút đọc ở lượt mới, không đảo checked thêm lần nữa |
| Không mở được chi tiết trên thiết bị không thuận tiện bấm đúp | Chức năng đặt duy nhất trong dblclick; hợp đồng tương tác thiếu đường thay thế | Giữ nút Xem chi tiết có tên và ngữ nghĩa button, dùng chung openDetails; thử đầy đủ bằng bàn phím |
| View đã gỡ vẫn hiện chi tiết cũ | Gỡ listener chỉ ngăn đầu vào tiếp theo, không thu hồi tác vụ đã bắt đầu | Abort công việc nếu loader hỗ trợ, tăng generation và chặn render của lượt cũ; thử dispose trước resolve và trước reject |
| Trace đổi khó giải thích khi mousedown sửa DOM | Dùng dự đoán của cây ổn định cho chuỗi đang thay target hoặc cấu trúc giữa chừng | Bắt đầu bằng fixture không đổi; tách ca sửa DOM riêng, chụp type/target/currentTarget và đối chiếu target thực tế thay vì thêm stopPropagation |

## Bài thực hành

Các bài sau độc lập. Dùng một bản demo mới cho từng bài; không cộng dồn bộ đếm hoặc giữ tùy chọn của bài trước.

### Bài 1. Đếm tín hiệu khác với đếm chuyển trạng thái

Đầu vào là ca bấm đúp nút chọn của demo được môi trường nhận thành hai click và một dblclick. Trước khi thao tác, viết dự đoán ba bộ đếm và trạng thái chi tiết. Sau đó thay riêng `selectLesson()` thành một phép đảo boolean trong bản thử khác và giải thích vì sao hai mô hình cho kết quả khác. Không thay đồng thời listener và kiểu phần tử.

### Bài 2. Một lệnh dùng chung cho các đường kích hoạt

Bắt đầu bằng bản demo gốc. Bỏ listener dblclick, giữ nút Xem chi tiết. Chỉ dùng Tab và các phím kích hoạt native để chọn, xem và ẩn. Ghi trạng thái cuối, vị trí focus và số lần đổi lựa chọn; giải thích tại sao mất lối tắt chuột không được làm mất chức năng.

### Bài 3. Kiểm tra mặc định mà không hủy đường truyền

Đầu vào là checkbox chưa đánh dấu, tùy chọn hủy ô đã bật. Bấm trực tiếp ô Đã xem, sau đó bấm Đọc trạng thái. Lập hai cột “trong callback” và “ở lượt đọc mới”. Tìm dòng click ở root và giải thích vì sao nó vẫn tồn tại khi defaultPrevented là true. Không dùng stopPropagation trong bài này.

### Bài 4. Kết quả đến muộn không còn chủ sở hữu

Dùng riêng `createDetailLoader()`, một load giả lập có hai Promise do bộ thử điều khiển và render chỉ ghi vào một mảng. Gọi open cho a rồi b; hoàn tất b trước a. Đầu ra mong đợi là chỉ có ready của b. Trong ca độc lập khác, gọi open rồi dispose trước khi hoàn tất; không có ready hoặc error nào được công bố. Phân biệt điều đã kiểm tra ở logic ứng dụng với điều chưa kiểm tra về click thật trong trình duyệt.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

### Đáp án bài 1

Với đúng đầu vào đã cho, kết quả là `click=2; dblclick=1; đổi lựa chọn=1`, id được chọn là `dom-01` và chi tiết mở. Hai click đều đến listener của choose, nhưng lần selectLesson thứ hai nhận cùng id nên không tăng selectionChanges. Dblclick tăng bộ đếm riêng rồi gọi openDetails; chọn lại cùng id vẫn không tăng thêm.

Mô hình boolean thay thế cần xét trong bản thử độc lập: bắt đầu `selected=false`, hai phép `selected = !selected` đưa nó qua true rồi về false. Đó là hợp đồng khác với đặt id, không phải bằng chứng listener bị gắn trùng. Khi thay mô hình, không được giữ nguyên kỳ vọng bộ đếm của selectLesson mà không định nghĩa lại thế nào là “đổi lựa chọn”.

### Đáp án bài 2

Chỉ bỏ đăng ký `listen(choose, "dblclick", ...)` dành cho lối tắt, không bỏ click của choose hoặc more. Kích hoạt Chọn bài, Xem chi tiết rồi Ẩn chi tiết bằng bàn phím cho id dom-01, chi tiết ẩn ở cuối, `click=1; dblclick=0; đổi lựa chọn=1`. Nút more có aria-expanded false sau khi ẩn.

Mã không chủ động chuyển focus; khi dùng đường Tab và kích hoạt nút thông thường, đối chiếu focus tại nút Ẩn chi tiết vừa kích hoạt, không tự nhảy vào vùng đã hidden. Kiểm tra focus thực tế trong trình duyệt và công nghệ hỗ trợ đang dùng. Mất lối tắt không làm mất chức năng vì nút riêng vẫn gọi cùng openDetails, không đòi nhịp phím đặc biệt.

### Đáp án bài 3

Đối với lần bấm trực tiếp checkbox từ checked=false:

| Thời điểm | Quan sát cần giải thích |
| --- | --- |
| Trong callback click của done | checked thường là true do bước trước kích hoạt; handler đặt cờ hủy khi tùy chọn bật |
| Trong callback click tại lab | Lượt vẫn bubble, defaultPrevented là true vì preventDefault không dừng truyền |
| Sau khi lượt kích hoạt bị hủy | checked được khôi phục về false; ca này không có thay đổi đã chấp nhận để sinh change |
| Khi bấm nút Đọc trạng thái ở lượt mới | Văn bản báo checked=false, đây mới là kết quả cuối cần nghiệm thu |

Lọc các dòng có target là input#done khi đối chiếu; thao tác bật tùy chọn hoặc bấm nút đọc cũng có thể tạo log của chính nó. Không dùng tất cả dòng click của root như thể chúng đều thuộc checkbox. Giải thích và phép thử dựa trên hợp đồng HTML; mock không tự xác nhận trình duyệt đã làm bước khôi phục.

### Đáp án bài 4

Một bộ thử độc lập có thể điều khiển Promise mà không dùng mạng hay phát click:

```js
async function verifyLatestAndDispose(createLoader) {
  function deferred() {
    let resolve;
    let reject;
    const promise = new Promise((res, rej) => {
      resolve = res;
      reject = rej;
    });
    return { promise, resolve, reject };
  }

  const pending = new Map();
  const received = [];
  const loader = createLoader(
    (id) => {
      const slot = deferred();
      pending.set(id, slot);
      return slot.promise; // Cố ý không hợp tác abort để thử hàng rào nhận kết quả.
    },
    (record) => received.push(record)
  );
  const first = loader.open("a");
  const second = loader.open("b");
  pending.get("b").resolve({ title: "B" });
  await second;
  pending.get("a").resolve({ title: "A" });
  await first;
  if (received.length !== 1 ||
      received[0].kind !== "ready" ||
      received[0].id !== "b") {
    throw new Error("Đã nhận kết quả cũ hoặc thiếu kết quả mới.");
  }
  loader.dispose();

  // Fixture mới cho từng nhánh: không dùng lại loader đã dispose.
  for (const outcome of ["resolve", "reject"]) {
    const slot = deferred();
    const afterClose = [];
    const closed = createLoader(
      () => slot.promise,
      (record) => afterClose.push(record)
    );
    const run = closed.open("x");
    closed.dispose();
    if (outcome === "resolve") slot.resolve({ title: "X" });
    else slot.reject(new Error("Lỗi thử nghiệm cục bộ"));
    await run;
    if (afterClose.length !== 0) {
      throw new Error("Lượt đã đóng vẫn công bố kết quả.");
    }
  }
  return "PASS: chỉ nhận b; dispose chặn cả thành công và lỗi muộn.";
}

// Đặt cùng script với định nghĩa createDetailLoader ở phần 7.
verifyLatestAndDispose(createDetailLoader).then(console.log);
```

Ở ca đầu, open b đã tăng generation và abort signal của a. Dù Promise a vẫn hoàn tất, nó không còn quyền render. Ở hai ca đóng, disposed và generation loại cả nhánh thành công lẫn catch. Bộ thử xác nhận chính sách logic, không xác nhận thứ tự mouse events, kích hoạt native, focus, điều hướng fragment hay ngưỡng dblclick của trình duyệt.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao không thể đòi mọi click phải có một cặp mousedown/mouseup mà vẫn hỗ trợ đầy đủ nút native?
2. UIEvent.detail và selectionChanges khác nhau ở phạm vi đo nào? Có nên dùng detail làm mã bài không?
3. Tại sao gọi preventDefault trong dblclick không hủy ngược hai cập nhật JavaScript do click đã làm?
4. Checkbox hiện checked=true trong click nhưng false ở lượt đọc sau có nhất thiết là lỗi render không?
5. Vì sao các nút mở/ẩn cần type rõ ràng ngay cả khi hiện tại demo không đặt chúng trong form?
6. Abort listener đã đủ ngăn Promise cũ render sau khi tháo view chưa? Cần kiểm tra quyền nào nữa?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Click có thể là kết quả kích hoạt không dùng con trỏ. Dùng click cho lệnh của button native giữ đường tương đương; yêu cầu chuỗi chuột có thể loại người dùng bàn phím hoặc công nghệ hỗ trợ.
2. Detail mô tả số click của chuỗi sự kiện phù hợp, còn selectionChanges là quy tắc ứng dụng chỉ tăng khi id lựa chọn đổi. Không trường nào tự xác định mã bài; lấy mã từ hợp đồng dữ liệu của điều khiển.
3. Hủy mặc định chỉ tác động hợp đồng của lượt có thể hủy đang được xử lý, không thực hiện rollback lịch sử lệnh. Thiết kế chọn/mở tương thích hoặc tách nút mới giải quyết được xung đột này.
4. Không nhất thiết. Checkbox có thể được đổi trước khi click được phân phối rồi khôi phục khi sự kiện bị hủy; phải đối chiếu kết quả sau lượt và change, không kết luận từ một log tạm.
5. Type là hợp đồng của phần tử khi được tái sử dụng hoặc gắn với form owner. Ghi type="button" cho lệnh nội bộ tránh dựa vào handler hoặc vị trí hiện tại để chống gửi form ngoài ý định.
6. Chưa đủ. Callback trước đó đã có thể tạo Promise riêng; signal chỉ hủy được công việc có hợp tác. Cần disposed, generation hoặc danh tính lượt hiện hành để thu hồi quyền nhận cả kết quả thành công lẫn lỗi đến muộn.

</details>

## Checklist trước khi xuất bản

- [ ] Lệnh nút native đi qua click, không có keydown gọi trùng cùng lệnh.
- [ ] Ca hai click và một dblclick có bộ đếm đầu vào riêng, đổi lựa chọn đúng một lần.
- [ ] Chọn cùng id và mở chi tiết nhiều lần không đảo trạng thái ngoài ý định.
- [ ] Có nút Xem chi tiết dùng được bằng bàn phím, không bắt buộc tốc độ bấm/phím.
- [ ] Mọi nút lệnh nội bộ có type="button"; liên kết thật vẫn có href phù hợp.
- [ ] Chỉ hủy đúng mặc định đã nhận trách nhiệm thay; không chặn mọi click của tài liệu.
- [ ] Ca checkbox bị hủy được đọc lại ở lượt mới; không đồng nhất checked tạm với kết quả cuối.
- [ ] Root vẫn quan sát được lượt đã hủy mặc định, trừ khi có chính sách dừng truyền riêng được nêu rõ.
- [ ] Nhật ký lưu snapshot văn bản tối đa 50 dòng, không giữ Event hay phát aria-live cho mọi dòng.
- [ ] hidden và aria-expanded khớp sau các đường mở/ẩn; focus và chức năng được thử thật bằng bàn phím.
- [ ] Gỡ demo kết thúc listener của nó nhưng giữ HTML; có kiểm thử riêng cho kết quả bất đồng bộ muộn.
- [ ] Báo rõ giới hạn phép thử: logic/mocks không thay thế activation, checkbox, điều hướng và focus trong trình duyệt.

## Kết luận

`click` là điểm vào của một ý định kích hoạt, `dblclick` là tín hiệu bổ sung chứ không xóa những click trước, và phần tử HTML vẫn có hợp đồng của nó. Một cách thiết kế vững là dùng điều khiển native, đặt lệnh theo ý nghĩa dữ liệu, để lối tắt bổ sung không đối nghịch lệnh chính, chỉ hủy mặc định ở đúng phạm vi, và có điểm kết thúc rõ ràng cho công việc đã khởi động.

## Tài liệu tham khảo

- [MDN: click event](https://developer.mozilla.org/en-US/docs/Web/API/Element/click_event): phạm vi thiết bị, kiểu Event và dữ kiện của click.
- [MDN: dblclick event](https://developer.mozilla.org/en-US/docs/Web/API/Element/dblclick_event): đối chiếu thứ tự hai click trước dblclick và giới hạn tương tác con trỏ.
- [Pointer Events: dblclick](https://w3c.github.io/pointerevents/#dblclick): nguồn chuẩn về môi trường nhận bấm đúp, chuỗi và quan hệ với việc hủy click.
- [MDN: UIEvent.detail](https://developer.mozilla.org/en-US/docs/Web/API/UIEvent/detail): đọc số đếm theo từng loại sự kiện, không dùng như bộ đếm nghiệp vụ.
- [HTML Standard: Activation behavior](https://html.spec.whatwg.org/multipage/interaction.html#activation-behavior): nền tảng kích hoạt phần tử, kể cả khi không dùng chuột.
- [HTML Standard: button](https://html.spec.whatwg.org/multipage/form-elements.html#the-button-element): trạng thái type và hành vi liên quan tới form.
- [HTML Standard: input](https://html.spec.whatwg.org/multipage/input.html#the-input-element): bước trước kích hoạt và khôi phục khi hủy đối với checkbox.
- [MDN: preventDefault()](https://developer.mozilla.org/en-US/docs/Web/API/Event/preventDefault): hợp đồng hủy, passive và phân biệt với đường truyền sự kiện.
- [MDN: HTMLElement.click()](https://developer.mozilla.org/en-US/docs/Web/API/HTMLElement/click): phương thức kích hoạt bằng mã và phạm vi của nó.
- [W3C WAI: Keyboard](https://www.w3.org/WAI/WCAG22/Understanding/keyboard.html): cơ sở cho đường chức năng không phụ thuộc nhịp bấm đúp.
