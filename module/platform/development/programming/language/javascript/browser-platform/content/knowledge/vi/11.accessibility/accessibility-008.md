# Đồng bộ trạng thái ARIA với trạng thái giao diện

> **Trọng tâm bài học:** Giữ trạng thái ARIA khớp với nội dung nhìn thấy và hành động thực sự ở mọi nhánh mở, đóng, chờ, thành công, lỗi và hủy. **Nguyên tắc cốt lõi:** dùng HTML gốc khi đã có cơ chế phù hợp, còn các đầu ra bổ sung phải được suy ra từ cùng một mô hình trạng thái thay vì tự đảo độc lập.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt trạng thái HTML gốc, trạng thái ARIA và hành vi mà mã ứng dụng phải thực hiện.
- Viết bất biến cho disclosure, nút bật/tắt, checkbox và vùng kết quả bận.
- Thiết kế một đường render đồng bộ mô hình với hiển thị, quan hệ ID và thuộc tính hỗ trợ.
- Xử lý lỗi, đóng, reset và callback cũ mà không để thông tin ARIA mô tả nhầm lượt công việc.
- Lựa chọn `disabled` hoặc `aria-disabled` theo yêu cầu bàn phím và triển khai đủ điều kiện chặn hành động.
- Kiểm chứng riêng logic trạng thái, tương tác trình duyệt và thông tin mà công nghệ hỗ trợ thực sự nhận được.

Một phần chi tiết đã mở trên màn hình nhưng nút điều khiển vẫn có `aria-expanded="false"`. Một nút nhìn như đang bị khóa nhưng người dùng bàn phím vẫn kích hoạt được. Một vùng kết quả đã xong nhưng `aria-busy` không bao giờ trở về `false`. Cả ba lỗi đều có cùng gốc: ứng dụng đang kể những câu chuyện khác nhau về cùng một trạng thái.

Bài này thuộc phần Khả năng tiếp cận của JavaScript trong trình duyệt. Ta tập trung vào cách tổ chức DOM, sự kiện và mã bất đồng bộ để **hình ảnh, hành vi và thông tin hỗ trợ cùng phản ánh một mô hình trạng thái**. Không cần một thư viện giao diện để làm được việc đó. Ví dụ chính chạy ngoại tuyến, dùng dữ liệu giả lập, không gửi dữ liệu, không lưu thông tin cá nhân và không cần máy chủ.

Người học nên biết cách tìm phần tử DOM, dùng `addEventListener`, cập nhật thuộc tính, đọc thuộc tính `checked` của checkbox và hiểu cơ bản về callback. Bạn chưa cần biết cách tự xây dựng tablist, combobox hay điều hướng bằng phím mũi tên.

## Hiểu đúng điều cần đồng bộ

Một điều khiển thường có ít nhất ba mặt:

| Mặt cần xem xét | Câu hỏi kiểm tra | Ví dụ với phần chi tiết |
| --- | --- | --- |
| Trình bày | Người nhìn thấy gì? | Nội dung đang xuất hiện hay được thu gọn? |
| Hành vi | Người dùng thực sự làm được gì? | Có mở, đóng và tiếp tục dùng bàn phím được không? |
| Ngữ nghĩa truy cập | Phần mềm hỗ trợ nhận được thông tin gì? | Nút có trạng thái mở rộng phù hợp không? |

Đổi màu mũi tên mới giải quyết mặt trình bày. Gán ARIA chỉ giải quyết thông tin ngữ nghĩa, không tự viết hành vi còn thiếu. Theo hướng dẫn mở đầu của WAI-ARIA APG, một role tùy biến đòi hỏi tác giả thực hiện những tương tác mà role đó hứa hẹn; thêm `role="button"` không làm một `div` tự trở thành nút HTML về hành vi bàn phím. Vì thế bài này dùng `<button>` thật thay vì dựng nút từ `div`. [WAI-ARIA APG: Read Me First](https://www.w3.org/WAI/ARIA/apg/practices/read-me-first/)

Yêu cầu không dừng ở việc “có thuộc tính ARIA”. Tên, vai trò và giá trị/trạng thái của thành phần cần có thể được xác định bằng chương trình, kể cả khi chúng thay đổi. Đây là mối liên hệ của bài với tiêu chí WCAG về Name, Role, Value; kiểm tra vài thuộc tính của ví dụ không đồng nghĩa chứng nhận cả trang đạt WCAG. [W3C: Understanding 4.1.2](https://www.w3.org/WAI/WCAG22/Understanding/name-role-value.html)

### Đồng bộ là một bất biến, không phải thao tác cuối cùng

Thay vì viết yêu cầu mơ hồ “khi bấm thì sửa ARIA”, hãy diễn đạt các điều luôn phải đúng:

- Khi phần chi tiết đóng, nội dung không hiển thị và nút điều khiển có `aria-expanded="false"`.
- Khi mở, nội dung hiển thị và nút đó có `aria-expanded="true"`.
- Khi ghim, nút ghim ở trạng thái nhấn, đồng thời dòng chữ nhìn thấy xác nhận đã ghim.
- Khi đang tạo bản xem trước, vùng bản xem trước có trạng thái bận và hành động tạo không được chạy lặp.
- Khi kết thúc, lỗi hoặc hủy tác vụ, vùng đó không còn bận.
- Một kết quả cũ không được khôi phục trạng thái đã bị người dùng hủy hoặc thay đổi.

Các bất biến này là hợp đồng của **ví dụ trong bài**, không phải một bộ thuộc tính áp dụng máy móc cho mọi widget. Một thanh trượt, một checkbox và một disclosure có mô hình tương tác khác nhau.

## Chọn cơ chế đúng trước khi viết bộ đồng bộ

### Ưu tiên trạng thái HTML gốc khi đã có

Checkbox HTML có trạng thái hiện tại qua thuộc tính DOM `checked`. Với checkbox chuẩn, không tạo thêm một biến `aria-checked` độc lập. Tương tự, nếu dùng vô hiệu hóa gốc của một nút, cập nhật `button.disabled` thay vì chỉ làm nó trông mờ. Các quy tắc ARIA in HTML giúp xác định khi nào một thuộc tính bổ sung được phép, không cần thiết hoặc xung đột với ngữ nghĩa gốc. [W3C: ARIA in HTML](https://www.w3.org/TR/html-aria/)

```html
<label>
  <input id="read-lesson" type="checkbox">
  Tôi đã đọc bài
</label>
```

```js
const readLesson = document.getElementById("read-lesson");
readLesson.checked = true; // Thay đổi trạng thái hiện tại của checkbox gốc.
```

Đừng dùng `getAttribute("checked")` để đọc trạng thái hiện tại sau mỗi lần người dùng tích/bỏ tích. Thuộc tính nội dung ban đầu và trạng thái DOM hiện tại không phải lúc nào cũng là một. Trong trình xử lý `change`, `event.currentTarget.checked` là dữ liệu đầu vào phù hợp cho mô hình của ứng dụng.

Nếu chỉ cần mở/đóng một phần nội dung đơn giản, hãy cân nhắc `<details>` và `<summary>` trước khi viết disclosure bằng JavaScript. Ví dụ tùy biến bên dưới được chọn để học cách đồng bộ nhiều loại trạng thái, không phải để khẳng định mọi phần mở rộng đều cần mã riêng.

### Chọn ý nghĩa, không chọn thuộc tính theo vẻ ngoài

| Nhu cầu | Cơ chế dùng trong bài | Điều không được suy ra |
| --- | --- | --- |
| Mở/đóng một phần nội dung | `aria-expanded` trên nút; trạng thái hiển thị trên phần được điều khiển | Gán expanded không tự ẩn/hiện phần đó |
| Một nút bật/tắt việc ghim | `aria-pressed` trên nút ghim | Không dùng pressed chỉ vì nút đang có focus |
| Nội dung đang được cập nhật | `aria-busy` trên vùng bản xem trước | Busy không tự khóa các nút |
| Đã đọc/chưa đọc | `checked` của checkbox HTML | Không cần sao chép thành aria-checked |
| Một hành động tạm không khả dụng nhưng còn trong thứ tự tab | `aria-disabled` cộng với chặn xử lý hành động | ARIA không tự ngăn callback chạy |

Với disclosure, APG mô tả `aria-expanded` phản ánh việc nội dung được mở hay thu gọn; `aria-controls` có thể nối nút với phần nội dung được điều khiển. Giá trị ID đó không phải lệnh gọi mở/đóng. [WAI-ARIA APG: Disclosure](https://www.w3.org/WAI/ARIA/apg/patterns/disclosure/)

Với nút bật/tắt, giữ tên nút ổn định để trạng thái nhấn cung cấp phần thông tin còn lại. Ví dụ dùng tên “Ghim kế hoạch” ở cả hai trạng thái, không đổi qua lại thành hai hành động có tên khác nhưng vẫn giữ cùng mô hình pressed. [WAI-ARIA APG: Button](https://www.w3.org/WAI/ARIA/apg/patterns/button/)

### Phân biệt chuỗi ARIA và thuộc tính HTML

Lỗi sau dễ bị bỏ sót vì mã không ném ngoại lệ:

```js
const expandedText = button.getAttribute("aria-expanded");
const wrongExpanded = Boolean(expandedText); // "false" vẫn là chuỗi khác rỗng.
const expandedFromDOM = expandedText === "true";
```

Đây là đoạn minh họa khi `button` đã là tham chiếu tới một nút. Ứng dụng chính sẽ không đọc ARIA để quyết định trạng thái tiếp theo; nó đọc mô hình trạng thái, sau đó viết ARIA như một đầu ra.

Cũng đừng áp dụng quy tắc chuỗi ARIA cho thuộc tính HTML `disabled`. `disabled="false"` vẫn là sự hiện diện của thuộc tính boolean. Nếu chọn cơ chế gốc, cách dễ đọc là `button.disabled = false`. HTML quy định rõ hành vi của điều khiển disabled, khác với một thuộc tính chỉ mô tả ngữ nghĩa. [WHATWG HTML: Enabling and disabling form controls](https://html.spec.whatwg.org/multipage/form-control-infrastructure.html#enabling-and-disabling-form-controls:-the-disabled-attribute)

## Một nguồn trạng thái và một đường render

Một cách triển khai dễ lệch là để mỗi sự kiện tự đảo vài đầu ra:

```js
// Phản ví dụ: chưa đủ một giao dịch trạng thái.
button.addEventListener("click", () => {
  button.classList.toggle("is-open");
  // Một nhánh khác có thể quên cập nhật panel hoặc aria-expanded.
});
```

Khi thêm nút đóng bên trong phần chi tiết, nút làm lại và kết quả bất đồng bộ, số đường cập nhật tăng nhanh. Thay vì yêu cầu từng đường nhớ cùng một danh sách thao tác, ta chọn kiến trúc sau:

1. Sự kiện được chuyển thành một thay đổi có ý nghĩa của mô hình.
2. Mô hình quyết định toàn bộ đầu ra liên quan.
3. `render()` ghi cả trạng thái nhìn thấy lẫn thuộc tính hỗ trợ.
4. Những tác dụng phụ như đặt focus hoặc hủy công việc được xử lý có chủ đích tại chuyển trạng thái.

Trong ví dụ, mô hình có `open`, `pinned`, `done`, `failNext`, `phase`, `preview`, `notice` và `run`. Không tạo thêm ba boolean `isBusy`, `isLoading`, `requestPending` cùng mô tả một việc. Trạng thái bận được suy ra từ `phase === "loading"`.

| Giá trị `phase` | Ý nghĩa trong ví dụ | Vùng đang bận? | Có thể bắt đầu lượt mới? |
| --- | --- | --- | --- |
| `idle` | Chưa có bản xem trước cho lựa chọn hiện tại | Không | Có, nếu phần chi tiết mở |
| `loading` | Đang chờ bộ hẹn giờ giả lập | Có | Không |
| `ready` | Có kết quả cho lựa chọn hiện tại | Không | Có |
| `error` | Lượt giả lập báo lỗi | Không | Có |

Lưu ý “không thể bắt đầu lượt mới” phải được thực thi ở hàm xử lý, không chỉ thể hiện bằng màu sắc hay `aria-disabled`. Tương tự, `run` là số hiệu phiên công việc; nó không phải tiến độ phần trăm và không được gán cho `aria-valuenow`.


### Sơ đồ quyền cập nhật và các đầu ra

Sơ đồ mô tả hợp đồng của ví dụ, không mô tả thứ tự phát âm của trình đọc màn hình. Nhánh callback cũ kết thúc trước khi có quyền sửa bất kỳ đầu ra nào.

```mermaid
flowchart TD
  A["Sự kiện người dùng"] --> B{"Bắt đầu tạo?"}
  B -->|"Có"| C{"Panel mở và chưa loading?"}
  C -->|"Không"| D["Không thay mô hình hoặc tạo lượt mới"]
  C -->|"Có"| E["Tăng run, chụp đầu vào và đặt loading"]
  B -->|"Không"| F["Đổi mô hình; nếu đóng hoặc đổi đầu vào thì vô hiệu lượt cũ"]
  E --> G["Render hiển thị, expanded, pressed, checked và busy"]
  F --> G
  G --> H["Kết quả giả lập tới"]
  H --> I{"Run còn hiện hành và panel còn mở?"}
  I -->|"Không"| J["Bỏ callback; giữ nguyên lượt mới"]
  I -->|"Có"| K["Ghi ready hoặc error rồi render"]
  K --> L["Cập nhật nội dung trước khi bỏ busy; không tự chuyển focus"]
```

Nhánh ghim không hủy bản xem trước vì dữ kiện dùng tạo bản xem trước không đổi. Ngược lại, đổi checkbox đầu vào phải đi qua nhánh vô hiệu hóa; “chỉ render lại cho đẹp” sẽ không giải quyết quyền ghi của callback cũ.

## Ví dụ hoàn chỉnh: thẻ kế hoạch có bản xem trước ngoại tuyến

### Phạm vi và dữ kiện

Trang có một kế hoạch học hư cấu. Người dùng có thể mở chi tiết, ghim kế hoạch, tích đã hoàn thành và tạo một câu tóm tắt. Tác vụ tạo dùng `setTimeout` khoảng 700 ms để minh họa trạng thái chờ, không gọi Fetch hoặc dịch vụ ngoài.

Quy ước riêng của ví dụ:

- Đóng phần chi tiết sẽ hủy lượt tạo đang chờ và bỏ bản xem trước cũ.
- Đổi lựa chọn hoàn thành hoặc mô phỏng lỗi làm kết quả cũ không còn hợp lệ.
- Ghim chỉ ảnh hưởng trạng thái ghim, không ảnh hưởng nội dung bản xem trước.
- Nút tạo dùng `aria-disabled` trong khi chờ để giữ một vị trí bàn phím ổn định; callback có điều kiện chặn tương ứng.
- Nút đóng bên trong đưa focus về nút mở trước khi ẩn phần đang chứa focus.
- Thông báo trạng thái không tự đưa focus sang kết quả. Đây không phải dialog và không có bẫy focus.

Chép **toàn bộ** tài liệu sau vào một tệp HTML và mở bằng trình duyệt để tự kiểm tra. Mã không chứng minh sẵn một tổ hợp trình duyệt/trình đọc màn hình đã hoạt động đúng; các bước xác nhận nằm ở phần kiểm thử.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Đồng bộ trạng thái kế hoạch học</title>
  <style>
    body { font: 1rem/1.6 system-ui, sans-serif; margin: 2rem auto;
      max-width: 48rem; padding: 0 1rem; color: #172033; background: #fff; }
    button, input { font: inherit; }
    button { padding: .5rem .8rem; margin: .25rem .25rem .25rem 0; }
    button:focus-visible, input:focus-visible {
      outline: 3px solid #174db5; outline-offset: 3px;
    }
    button[aria-pressed="true"] { border: 3px solid #174f38; }
    button[aria-disabled="true"] { border-style: dashed; color: #374151; }
    .card { border: 1px solid #677286; padding: 1rem; border-radius: .5rem; }
    .field { display: block; margin: .75rem 0; }
    .preview { border-left: 4px solid #677286; padding-left: 1rem; }
    #notice { min-height: 1.6em; }
    [hidden] { display: none !important; }
  </style>
</head>
<body>
  <main>
    <h1>Kế hoạch: ôn tập DOM</h1>
    <p>Ví dụ chỉ dùng dữ liệu hư cấu trong trang. Không gửi hay lưu dữ liệu.</p>
    <noscript><p>Cần bật JavaScript để chạy phần thực hành tương tác này.</p></noscript>
    <article class="card" aria-labelledby="plan-title">
      <h2 id="plan-title">Buổi học thử</h2>
      <button id="pin" type="button" aria-pressed="false">Ghim kế hoạch</button>
      <p id="pin-state">Chưa ghim kế hoạch.</p>
      <button id="disclosure" type="button" aria-expanded="false"
        aria-controls="detail-panel">Chi tiết kế hoạch</button>
      <section id="detail-panel" aria-labelledby="detail-title" hidden>
        <h3 id="detail-title">Lựa chọn cho bản xem trước</h3>
        <label class="field">
          <input id="done" type="checkbox"> Đã hoàn thành buổi học thử
        </label>
        <label class="field">
          <input id="fail-next" type="checkbox"> Mô phỏng lỗi khi tạo bản xem trước
        </label>
        <p id="create-help">Nút tạo tạm không khả dụng trong lúc đang xử lý.
          Bạn vẫn có thể đổi lựa chọn hoặc đóng chi tiết để hủy lượt đó.</p>
        <button id="create" type="button" aria-disabled="false"
          aria-describedby="create-help">Tạo bản xem trước</button>
        <button id="close" type="button">Đóng phần chi tiết</button>
        <section id="preview-region" class="preview" aria-labelledby="preview-title"
          aria-busy="false">
          <h4 id="preview-title">Bản xem trước</h4>
          <p id="preview">Chưa tạo bản xem trước.</p>
        </section>
      </section>
      <button id="reset" type="button">Làm lại ví dụ</button>
    </article>
    <p id="notice" role="status"></p>
    <p>Hãy kiểm tra bằng chuột, bàn phím và công cụ hỗ trợ bạn đang dùng.</p>
  </main>
  <script>
    "use strict";

    const byId = (id) => document.getElementById(id);
    const ui = {
      pin: byId("pin"), pinState: byId("pin-state"),
      disclosure: byId("disclosure"), panel: byId("detail-panel"),
      done: byId("done"), failNext: byId("fail-next"),
      create: byId("create"), close: byId("close"), reset: byId("reset"),
      previewRegion: byId("preview-region"), preview: byId("preview"),
      notice: byId("notice")
    };
    const state = {
      open: false, pinned: false, done: false, failNext: false,
      phase: "idle", preview: "", notice: "", run: 0
    };
    let timer = null;

    function canCreate() {
      return state.open && state.phase !== "loading";
    }

    function render() {
      const busy = state.phase === "loading";
      // Khi bắt đầu: đặt busy trước khi thay nội dung của vùng.
      if (busy) ui.previewRegion.setAttribute("aria-busy", "true");

      ui.disclosure.setAttribute("aria-expanded", String(state.open));
      ui.panel.hidden = !state.open;
      ui.pin.setAttribute("aria-pressed", String(state.pinned));
      ui.pinState.textContent = state.pinned
        ? "Đã ghim kế hoạch." : "Chưa ghim kế hoạch.";
      ui.done.checked = state.done;
      ui.failNext.checked = state.failNext;
      ui.create.setAttribute("aria-disabled", String(!canCreate()));
      ui.preview.textContent = busy
        ? "Đang tạo bản xem trước từ dữ liệu giả lập…"
        : (state.preview || "Chưa tạo bản xem trước.");

      // Khi kết thúc: nội dung đã hoàn chỉnh rồi mới bỏ busy.
      ui.previewRegion.setAttribute("aria-busy", String(busy));
      // Không ghi lại cùng một chuỗi sau mọi lần render không liên quan.
      if (ui.notice.textContent !== state.notice) {
        ui.notice.textContent = state.notice;
      }
    }

    function invalidatePreview() {
      // Số hiệu vô hiệu hóa cả callback cũ nếu nó vẫn tới muộn.
      state.run += 1;
      if (timer !== null) clearTimeout(timer);
      timer = null;
      state.phase = "idle";
      state.preview = "";
    }

    function returnFocusBeforeHiding() {
      if (ui.panel.contains(document.activeElement)) {
        ui.disclosure.focus();
      }
    }

    function setOpen(nextOpen) {
      if (nextOpen === state.open) return;
      if (!nextOpen) {
        const wasLoading = state.phase === "loading";
        returnFocusBeforeHiding();
        invalidatePreview();
        state.notice = wasLoading ? "Đã hủy lượt tạo bản xem trước." : "";
      } else {
        state.notice = "";
      }
      state.open = nextOpen;
      render();
    }

    function changeInput(key, checked) {
      const hadPreview = state.phase !== "idle";
      invalidatePreview();
      state[key] = checked;
      state.notice = hadPreview
        ? "Lựa chọn đã đổi. Hãy tạo lại bản xem trước." : "";
      render();
    }

    function createPreview() {
      // Dùng cùng điều kiện với aria-disabled; không tin màu sắc hay ARIA.
      if (!canCreate()) return;
      const run = ++state.run;
      const doneForRun = state.done;
      const failForRun = state.failNext;
      state.phase = "loading";
      state.preview = "";
      state.notice = "Đang tạo bản xem trước.";
      render();

      timer = setTimeout(() => {
        // Callback không còn quyền cập nhật khi trạng thái đầu vào đã đổi.
        if (run !== state.run || !state.open) return;
        timer = null;
        if (failForRun) {
          state.phase = "error";
          state.preview = "Không tạo được bản xem trước trong lượt mô phỏng này.";
          state.notice = "Mô phỏng lỗi đã kết thúc. Bỏ chọn mô phỏng lỗi để thử lại.";
        } else {
          state.phase = "ready";
          state.preview = doneForRun
            ? "Buổi học DOM đã hoàn thành. Có thể chuyển sang bài luyện tiếp theo."
            : "Buổi học DOM chưa hoàn thành. Hãy tiếp tục phần luyện tập hiện tại.";
          state.notice = "Đã tạo bản xem trước cho lựa chọn hiện tại.";
        }
        render();
      }, 700);
    }

    function resetExample() {
      returnFocusBeforeHiding();
      invalidatePreview();
      state.open = false;
      state.pinned = false;
      state.done = false;
      state.failNext = false;
      state.notice = "Đã đặt lại ví dụ.";
      render();
    }

    ui.disclosure.addEventListener("click", () => setOpen(!state.open));
    ui.close.addEventListener("click", () => setOpen(false));
    ui.pin.addEventListener("click", () => {
      state.pinned = !state.pinned;
      render();
    });
    ui.done.addEventListener("change", (event) => {
      changeInput("done", event.currentTarget.checked);
    });
    ui.failNext.addEventListener("change", (event) => {
      changeInput("failNext", event.currentTarget.checked);
    });
    ui.create.addEventListener("click", createPreview);
    ui.reset.addEventListener("click", resetExample);
    render();
  </script>
</body>
</html>
```

### Vì sao chia trách nhiệm như vậy?

**Quyết định thứ nhất: mô hình giữ ý nghĩa, render giữ đầu ra.** `state.open` là quyết định mở/đóng; `hidden` và `aria-expanded` được tính từ cùng một quyết định. Không có một biến `panelVisible` riêng có thể quên đổi. Mọi nút đóng đều đi qua `setOpen(false)`, nên việc trả focus và hủy bản xem trước không phụ thuộc người dùng chọn nút nào.

**Quyết định thứ hai: giữ tham chiếu DOM ổn định.** Ví dụ không thay toàn bộ `article` bằng `innerHTML` sau mỗi thao tác. Nút đang được focus, quan hệ ID và vùng thông báo đã có sẵn vẫn tồn tại. Nội dung thay đổi là văn bản nên được ghi bằng `textContent`; không có nhu cầu diễn giải dữ liệu thành HTML. Nếu chuyển sang một framework, nguyên tắc tương đương là giữ key và danh tính thành phần thích hợp, không tạo lại cả widget chỉ để đổi trạng thái.

**Quyết định thứ ba: tách quyền cập nhật của mỗi lượt công việc.** `run` tăng khi tạo hoặc vô hiệu hóa bản xem trước. Một callback giữ số hiệu cũ không được ghi kết quả lên lựa chọn mới. `clearTimeout` tiết kiệm công việc trong demo, còn kiểm tra số hiệu bảo vệ tính đúng của đầu ra. Khi thay bằng một thao tác thật có cơ chế hủy, vẫn cần xem xét kết quả đến muộn ở ranh giới cập nhật giao diện.

Hai nhánh biên quan trọng nằm ngay trong mã: đóng lúc đang chờ và đổi checkbox lúc đang chờ. Cả hai phải làm vùng không còn bận, xóa kết quả hết hiệu lực và ngăn callback cũ “sống lại”. Thêm `aria-busy="false"` ở riêng nhánh thành công không giải quyết được hai nhánh này.

### `aria-busy` mô tả việc cập nhật, không hứa thời điểm được đọc

WAI-ARIA mô tả busy là tín hiệu phần tử đang được sửa đổi; công nghệ hỗ trợ **có thể** đợi hoặc gộp việc phơi bày các thay đổi cho tới khi việc sửa đổi kết thúc. Nó không bảo đảm mọi trình đọc màn hình sẽ phát một câu “đang tải”, cũng không vô hiệu hóa tương tác. Trong mã, vùng kết quả được đánh dấu bận trước thay đổi và được bỏ bận sau nội dung cuối cùng của mỗi chuyển trạng thái. [W3C WAI-ARIA 1.2: aria-busy](https://www.w3.org/TR/wai-aria-1.2/#aria-busy)

Thông báo ngắn ở `#notice` nằm **ngoài** vùng bận. Nếu đặt thông báo “đang tạo” vào chính cây con đang yêu cầu trì hoãn cập nhật, bạn có thể tự làm khó mục tiêu thông báo kịp thời. Dù tách vùng, vẫn cần thử thực tế; không sử dụng thời gian 700 ms như một mẹo bảo đảm phát âm.

Thông báo “đã tạo bản xem trước” cung cấp kết quả của hành động mà không chuyển focus. Phần nội dung bản xem trước vẫn để người dùng tự đọc. Không cần thêm một live region nói “đã mở” ở mỗi lần disclosure đổi trạng thái; trạng thái của điều khiển và thông báo quá trình là hai nhu cầu khác nhau. [W3C: Understanding 4.1.3 Status Messages](https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html)

## Kiểm tra từng chuyển trạng thái, không chỉ ảnh chụp cuối

Sau đây là dữ kiện dự kiến của **mã ví dụ**, dùng để đối chiếu. `true`/`false` trong cột ARIA là chuỗi thuộc tính; `hidden` và `checked` là giá trị DOM của phần tử HTML.

| Thao tác | Kết quả nhìn thấy/hành vi | Đầu ra cần khớp |
| --- | --- | --- |
| Vừa mở trang | Chi tiết đóng, kế hoạch chưa ghim | expanded `false`, panel.hidden `true`, pressed `false` |
| Mở chi tiết | Hai checkbox và vùng bản xem trước xuất hiện | expanded `true`, panel.hidden `false` |
| Ghim kế hoạch | Dòng chữ xác nhận đã ghim; tên nút không đổi | pressed `true` |
| Tạo bản xem trước | Có chữ đang tạo; kích hoạt lặp không tạo thêm lượt | busy `true`, aria-disabled của nút tạo `true` |
| Tạo thành công | Hiện câu đúng với lựa chọn đã hoàn thành hay chưa | busy `false`, aria-disabled `false` |
| Chọn mô phỏng lỗi rồi tạo | Hiện kết quả lỗi hư cấu và đường thử lại | phase error, busy `false`, nút tạo khả dụng lại |
| Đóng khi đang chờ | Phần chi tiết đóng; kết quả không xuất hiện trở lại | expanded `false`, busy `false`; số hiệu lượt cũ hết hiệu lực |
| Đổi checkbox khi đang chờ | Lượt cũ bị bỏ; yêu cầu tạo lại | checked khớp lựa chọn, busy `false`, preview cũ bị xóa |
| Làm lại | Trở về mặc định; thông báo đặt lại | đóng, chưa ghim, checkbox bỏ tích, không busy |

### Kiểm tra tự động được điều gì?

Đọc thuộc tính và mô hình sau một chuỗi thao tác có thể bắt lỗi hồi quy về tính nhất quán. Chẳng hạn sau khi mở trang ví dụ, chạy đoạn sau trong Console của **đúng trang demo bạn vừa tạo** để kiểm tra một phần của hợp đồng DOM:

```js
function assertDemoDOM() {
  const toggle = document.getElementById("disclosure");
  const panel = document.getElementById("detail-panel");
  const pin = document.getElementById("pin");
  const pinText = document.getElementById("pin-state");
  const busyText = document.getElementById("preview-region").getAttribute("aria-busy");
  const create = document.getElementById("create");
  const expanded = toggle.getAttribute("aria-expanded");
  console.assert(expanded === "true" || expanded === "false", "Expanded hợp lệ");
  console.assert((expanded === "true") === !panel.hidden, "Mở/đóng khớp");
  const pressed = pin.getAttribute("aria-pressed");
  console.assert(pressed === "true" || pressed === "false", "Pressed hợp lệ");
  console.assert(pinText.textContent === (pressed === "true"
    ? "Đã ghim kế hoạch." : "Chưa ghim kế hoạch."), "Ghim khớp dòng chữ");
  console.assert(busyText === "true" || busyText === "false", "Busy hợp lệ");
  console.assert(create.getAttribute("aria-disabled")
    === String(panel.hidden || busyText === "true"), "Điều kiện tạo khớp");
}
assertDemoDOM();
```

Gọi lại sau những thao tác trong bảng. Đoạn này chỉ đối chiếu vài đầu ra DOM, không chứng minh callback cũ bị chặn, không chứng minh nút hoạt động bằng bàn phím và không đọc được trải nghiệm thực của trình đọc màn hình. Nếu hai đầu ra cùng sai theo một cách thì so sánh chúng với nhau vẫn có thể bỏ sót lỗi; cần thêm kết quả mong đợi độc lập cho từng hành trình.

Một bộ kiểm thử logic đầy đủ hơn cần giữ callback cũ để chủ động gọi lại sau thao tác hủy; như vậy mới kiểm tra điều kiện số hiệu lượt, thay vì chỉ hy vọng `clearTimeout` luôn xử lý mọi tình huống. Kiểm thử có bộ hẹn giờ điều khiển được cũng không phải bằng chứng về sự kiện từ thiết bị thật.

### Kiểm tra trên trình duyệt và công nghệ hỗ trợ

Thực hiện ít nhất các lượt sau và ghi rõ môi trường kiểm tra:

1. Dùng Tab/Shift+Tab từ đầu trang. Khi đóng, các điều khiển trong chi tiết không nằm trong hành trình tab. Khi mở, thứ tự đi theo cấu trúc tài liệu.
2. Dùng Enter và Space trên các nút. Mỗi kích hoạt chỉ thực hiện một thay đổi. Không thêm `keydown` tự gọi `click()` trên nút HTML chỉ để làm lại hành vi gốc.
3. Đặt focus ở nút đóng bên trong rồi đóng. Kiểm tra focus nhìn thấy quay về nút mở, không mất ở một phần tử bị ẩn.
4. Tạo bản xem trước rồi tiếp tục Tab trong lúc chờ. Không bị kéo focus sang kết quả khi hết thời gian giả lập.
5. Thử tạo liên tiếp bằng chuột và bàn phím. Nút vẫn có thể được focus trong thiết kế này, nhưng không được bắt đầu nhiều lượt khi đang bận.
6. Dùng trình đọc màn hình để kiểm tra tên và trạng thái disclosure, nút ghim, checkbox và nút tạm không khả dụng. Ghi ý nghĩa nhận được, không yêu cầu một câu phát âm cố định.
7. Kiểm tra thông báo thành công, lỗi mô phỏng và hủy có dễ hiểu, không chen quá nhiều, không bị đọc lặp vô ích. Việc đổi pressed không cần thêm một thông báo trạng thái giống hệt.
8. Thử phóng to và chế độ màu/tương phản mà người dùng của bạn cần. Chữ “Đã ghim” và viền focus giúp không phụ thuộc riêng vào màu.

Phân biệt ba mức bằng chứng: **thuộc tính DOM đúng**, **tương tác trình duyệt đúng**, **thông tin hỗ trợ hữu ích trong tổ hợp đã thử**. Không đổi tên một bài test mock thành “đã kiểm thử khả năng tiếp cận toàn diện”. Việc phát âm, hàng đợi thông báo và cách trình bày trạng thái có thể khác giữa công nghệ hỗ trợ, trình duyệt và cấu hình người dùng.

## Lỗi thường gặp và cách sửa

Bảng sau là bản chẩn đoán nhanh; các phần giải thích ngay dưới chỉ rõ cách áp dụng vào ví dụ.

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Nút báo thu gọn nhưng panel còn hiện | Handler chỉ sửa `aria-expanded`; thông tin mô tả không khớp nội dung | Từ `state.open`, render cả `panel.hidden` và expanded; kiểm tra CSS ẩn |
| Panel vẫn có thể nhận focus nhưng bị `aria-hidden` | Ẩn thông tin hỗ trợ mà không thu gọn đường tương tác | Dùng cơ chế `hidden` đã chọn cho panel; không thêm bản sao aria-hidden |
| Tab đến nút ghim thì tự báo đã nhấn | Nhầm focus với trạng thái ghim, khiến pressed mô tả sai | Chỉ đổi `pinned` từ hành động bật/tắt; render pressed từ pinned |
| Nút trông bị khóa nhưng vẫn chạy từ bàn phím | CSS hoặc aria-disabled không tự chặn mã xử lý | Mọi đường kích hoạt gọi hàm có kiểm tra `canCreate()` |
| Lượt A tới muộn làm lượt B hết bận | Callback A sửa phase trước khi kiểm tra quyền sở hữu | Kiểm tra run và panel ngay đầu callback, trước cả việc sửa timer |
| Ghim kế hoạch làm thông báo cũ được ghi lại | Render ghi vùng status cả khi nội dung không đổi | Chỉ đổi textContent khi chuỗi khác; không dùng mẹo xóa/thêm để ép phát âm |


### Chỉ sửa ARIA mà không sửa phần hiển thị

`button.setAttribute("aria-expanded", "false")` không thu gọn phần nội dung. Ngược lại, đổi mỗi `panel.hidden` cũng không sửa expanded trên nút. Đặt hai đầu ra cùng một hàm render là biện pháp tổ chức mã của bài, không phải một cơ chế tự động của ARIA.

Với `hidden` thông thường, cần kiểm tra CSS không vô tình ghi đè việc ẩn phần tử. Ví dụ dùng quy tắc `[hidden]` riêng và không dùng biến thể `until-found`; cơ chế tự hiển lộ do tìm kiếm trang là một bài toán khác, cần được đưa vào mô hình nếu ứng dụng lựa chọn dùng. [WHATWG HTML: The hidden attribute](https://html.spec.whatwg.org/multipage/interaction.html#the-hidden-attribute)

### Dùng `aria-hidden` thay cho đóng một vùng tương tác

Không thêm `aria-hidden="true"` vào một vùng vẫn nhìn thấy và vẫn chứa nút có thể focus để làm thao tác “thu gọn”. Bạn có thể tạo ra khác biệt giữa đường tương tác và thông tin mà công nghệ hỗ trợ nhận được. Trong ví dụ không cần sao chép trạng thái panel sang `aria-hidden`; `hidden` đã là cơ chế hiển thị được lựa chọn. Thêm một đầu ra thừa chỉ tạo thêm nơi có thể bị quên cập nhật.

### Đồng nhất “đang focus”, “được chọn” và “được nhấn”

Người dùng Tab đến nút ghim không có nghĩa kế hoạch được ghim. Tương tự, trạng thái lựa chọn của một widget phức hợp không được suy ra đơn giản từ phần tử hiện có focus. Hãy đặt tên biến theo ý nghĩa nghiệp vụ (`pinned`) thay vì theo một lớp CSS dùng chung (`active`) rồi gán nó cho mọi thuộc tính.

### Chỉ chặn chuột hoặc chỉ chặn bằng CSS

`pointer-events: none` không phải điều kiện bảo vệ hàm xử lý của ứng dụng. Nếu chọn `aria-disabled`, các đường kích hoạt đều phải đi qua cùng kiểm tra khả dụng. Ví dụ dùng `canCreate()` cho cả render và xử lý `click`; nút HTML chuyển kích hoạt bàn phím thông thường thành click. Nếu bổ sung phím tắt, phím tắt cũng phải gọi hàm đã có kiểm tra đó.

Khi không có nhu cầu giữ điều khiển trong thứ tự tab, cơ chế `disabled` gốc có thể đơn giản hơn. Đó là lựa chọn thiết kế phải giải thích, không phải quy tắc “luôn dùng aria-disabled”. Trong một form thật, còn phải xét tác động của disabled tới dữ liệu gửi và validation.

### Để tác vụ cũ kết thúc trạng thái mới

Giả sử A đang chờ, người dùng đổi đầu vào rồi bắt đầu B. Nếu callback A cứ đặt busy về false, nó có thể báo hết bận trong lúc B còn chạy. Vì thế kiểm tra quyền sở hữu lượt phải xảy ra **trước** mọi thay đổi kết quả hoặc phase, không chỉ trước câu gán nội dung.

Trong demo, callback cũ bị từ chối ngay đầu hàm, kể cả trước khi sửa biến `timer`. Điều này tránh callback A làm mất tham chiếu bộ hẹn giờ của B. Tính nhất quán truy cập ở đây phụ thuộc trực tiếp vào tính đúng của vòng đời công việc, không phải vào số thuộc tính ARIA đã gắn.

### Ghi lại vùng thông báo sau mọi thay đổi không liên quan

Một render do ghim kế hoạch không có lý do để gán lại cùng thông báo “đã tạo bản xem trước”. Mã kiểm tra khác chuỗi trước khi ghi. Đây không phải cơ chế bảo đảm mọi thông báo sẽ được đọc đúng một lần; nó chỉ tránh tạo cập nhật DOM thừa do chính ứng dụng gây ra. Đừng xóa rồi thêm lại cùng câu bằng một bộ hẹn giờ tùy ý để cố ép mọi trình đọc màn hình nói giống nhau.

## Khi áp dụng vào ứng dụng lớn hơn

- **Mỗi thành phần có chủ sở hữu trạng thái rõ ràng.** Không để plugin tự đổi class trong khi framework khác giữ expanded trong một nguồn riêng. Nếu có tích hợp bên ngoài, xác định đường sự kiện và nơi ghi duy nhất.
- **Đưa các nhánh khôi phục vào thiết kế từ đầu.** Reset, hủy, lỗi, rời màn hình và thay dữ liệu đều có thể làm đầu ra ARIA hết đúng, dù nhánh thành công hoàn hảo.
- **Giữ ID và quan hệ ổn định.** Khi có nhiều thẻ, mỗi `aria-controls`, `aria-labelledby` và `aria-describedby` phải trỏ tới đúng phần tử của thẻ đó. Đừng nhân bản toàn bộ demo mà giữ nguyên ID.
- **Không dùng MutationObserver để che một mô hình bị chia đôi.** Có thể cần quan sát thay đổi trong một tích hợp cụ thể, nhưng việc quan sát rồi đảo thuộc tính ngược lại dễ tạo vòng lặp. Sửa đường ghi gốc thường dễ lập luận hơn.
- **Với thành phần gốc, nghe đúng sự kiện của nó.** Một mô hình dùng `<details>` nên xem xét sự kiện `toggle` và trạng thái `open`, thay vì chỉ giả định mọi thay đổi đều đến từ một handler click của bạn.
- **Không nhầm trạng thái giao diện với dữ liệu đã lưu.** “Đã ghim” trong demo chỉ có hiệu lực trong trang đang mở. Nếu sau này ghi lên máy chủ, phải mô tả rõ đang lưu, lưu xong hoặc lưu lỗi; không tuyên bố lưu thành công chỉ vì pressed đã đổi.

## Bài thực hành

Các bài dùng dữ liệu hư cấu và trang ngoại tuyến của bài. Khi đề yêu cầu kiểm tra trình duyệt hoặc công nghệ hỗ trợ, hãy ghi kết quả đã quan sát và môi trường, không điền kết quả mong đợi như thể đã thử.

1. **Viết hợp đồng khi đóng.** Đầu vào: panel đang mở, `phase = "loading"`, focus ở nút đóng bên trong và callback A chưa tới. Người dùng đóng panel. Viết bảng kết quả cho expanded, hidden, busy, khả dụng của nút tạo, preview, focus và quyền callback A. Thêm một hàng so sánh nếu lệnh đóng xảy ra khi focus đang ở ngoài panel.
2. **Tìm sai khác boolean.** Cho ba giá trị đọc từ `getAttribute("aria-pressed")`: `null`, `"false"`, `"true"`. Viết ba kết quả của `Boolean(value)` và ba kết quả của phép so sánh chính xác với `"true"`. Giải thích vì sao trong demo vẫn đọc `state.pinned` để quyết định lần bật/tắt tiếp theo, thay vì đọc ngược ARIA.
3. **Thêm một đường đóng khác.** Trong panel, thêm nút HTML “Hoàn tất xem chi tiết” với một ID mới. Viết phần HTML và handler cần thêm để chỉ đóng chi tiết, không đánh dấu hoàn thành buổi học. Nêu kết quả dự kiến khi dùng nút mới trong lúc đang tạo và điều kiện cần kiểm tra riêng bằng bàn phím.
4. **Kiểm tra lượt cũ đến muộn.** Đầu vào: panel đã mở, done false, chưa có tác vụ. Vẽ bảng theo chuỗi A bắt đầu → đổi done thành true → B bắt đầu → callback A vẫn chạy → callback B chạy thành công. Với mỗi bước, ghi lượt nào còn quyền, phase, busy và kết quả được phép xuất hiện. Không giả định clearTimeout luôn ngăn được callback A.
5. **So sánh hai thiết kế khả dụng.** Một nút “Tạo báo cáo thử” dùng tác vụ giả lập, không gửi dữ liệu: thiết kế X yêu cầu giữ vị trí Tab trong lúc chờ; thiết kế Y không có yêu cầu đó. Chọn native disabled hoặc aria-disabled cho từng thiết kế, rồi lập hợp đồng cho bắt đầu, lỗi và thử lại. Đầu ra phải chỉ rõ đường chặn hành động, nguồn trạng thái duy nhất, thông báo, focus và giới hạn của bài test DOM.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

### Bài 1

| Đầu ra sau đóng | Giá trị / điều kiện mong đợi |
| --- | --- |
| Nút mở và panel | expanded là chuỗi false; panel.hidden là true |
| Vùng kết quả | busy là chuỗi false vì phase trở về idle |
| Hành động tạo | canCreate() false do panel đóng; aria-disabled true |
| Preview | Mô hình preview rỗng; DOM trở về câu “Chưa tạo bản xem trước.” bên trong panel đang ẩn |
| Focus ở trong panel trước đóng | Chuyển về nút disclosure còn hiện trước khi panel bị ẩn |
| Lượt A | run đã tăng; callback A không được sửa nội dung, phase, timer hoặc thông báo |
| Nếu focus vốn ở ngoài panel | Không gọi focus chỉ để kéo người dùng về nút mở |

Đóng là chuyển trạng thái đầy đủ, không chỉ thay expanded. Tham chiếu callback cũ còn tồn tại cũng không được quyền “mở lại” kết quả vì kiểm tra run diễn ra trước mọi ghi.

### Bài 2

| Giá trị | Boolean(value) | value === "true" |
| --- | --- | --- |
| null | false | false |
| "false" | true | false |
| "true" | true | true |

Chuỗi không rỗng là truthy, kể cả chuỗi viết chữ false. Với trạng thái hai giá trị của demo, phép so sánh chính xác diễn đạt đúng việc cần đọc. Không suy rộng rằng thuộc tính thiếu luôn có cùng ý nghĩa với false trong mọi vai trò ARIA; ngữ nghĩa mặc định tùy thuộc tính và thành phần.

Đường cập nhật chính vẫn là `state.pinned = !state.pinned; render();`. Như vậy pressed và dòng chữ nhìn thấy cùng là đầu ra của một quyết định; đọc một đầu ra đã lệch để quyết định lần kế tiếp chỉ làm sai khác lan tiếp.

### Bài 3

Thêm HTML bên trong detail-panel, chẳng hạn ngay sau nút đóng hiện có:

```html
<button id="finish-detail" type="button">Hoàn tất xem chi tiết</button>
```

Sau khi các hàm của demo đã được khai báo, nối sự kiện:

```js
document.getElementById("finish-detail").addEventListener("click", () => {
  setOpen(false);
});
```

ID phải duy nhất. Handler không gán done, không đảo hidden hoặc expanded riêng. Khi đang tạo, setOpen hủy lượt hiện hành, xóa preview hết hiệu lực và render trạng thái đóng. Nếu focus nằm trên nút mới, hàm trả focus chạy trước khi ẩn panel. Kiểm tra Enter/Space kích hoạt đúng một lần và focus nhìn thấy về nút mở trong trình duyệt; kết quả mock không thay thế lượt kiểm tra này.

### Bài 4

Gọi số hiệu được A chụp là a, và số hiệu mới hơn được B chụp là b; không cần dựa vào một con số cụ thể.

| Bước | Quyền ghi và phase | Busy / đầu ra được phép |
| --- | --- | --- |
| A bắt đầu | A giữ run hiện hành, loading | true; chỉ chữ đang tạo |
| Đổi done thành true | run tăng; A hết quyền, idle | false; preview cũ rỗng, yêu cầu tạo lại |
| B bắt đầu | B giữ run b, loading | true; B chụp done true |
| Callback A chạy | a khác run hiện hành; trả về ngay | Giữ true và giữ nguyên timer/notice/phase của B |
| Callback B thành công | b còn hiện hành, panel vẫn mở; ready | Nội dung buổi học đã hoàn thành được ghi, rồi busy false |

Nếu callback A đặt busy false trước khi kiểm tra a, giao diện sẽ báo sai trong lúc B còn chạy. Lỗi đó không được sửa chỉ bằng việc chặn A ghi chuỗi kết quả.

### Bài 5

Một lựa chọn hợp lý là X dùng aria-disabled để điều khiển vẫn nằm trong hành trình Tab, Y dùng disabled gốc cho nút HTML nếu việc bỏ nó khỏi hành trình là chủ đích. Đây là lựa chọn theo yêu cầu, không phải bảng xếp hạng hai kỹ thuật.

- **Một nguồn:** giữ phase idle/loading/ready/error, suy ra bận từ loading. Không giữ isDisabled độc lập rồi hy vọng nó luôn khớp.
- **Bắt đầu:** hàm hành động kiểm tra phase trước mọi tạo tác vụ; đặt loading, cập nhật chữ và busy. X render aria-disabled true và giữ guard chung cho click cùng mọi phím tắt nếu có. Y render thuộc tính DOM disabled true; guard của hàm nghiệp vụ vẫn ngăn lời gọi trùng từ các đường khác.
- **Lỗi:** chỉ lượt hiện hành được ghi error; cập nhật nội dung lỗi, bỏ busy và khôi phục khả dụng từ phase. Không thông báo “đã lưu” vì đây chỉ là báo cáo giả lập.
- **Thử lại:** bắt đầu một lượt mới từ error với cùng đường kiểm tra, không dùng handler khác quên reset lỗi. Nếu cho đổi dữ kiện hoặc hủy, vô hiệu hóa quyền của lượt cũ.
- **Focus:** không đẩy focus tới báo cáo chỉ vì callback kết thúc. Với Y, phải quan sát hệ quả khi nút đang focus trở thành disabled và thiết kế đường tiếp tục hợp lý; không mặc định mọi trình duyệt sẽ xử lý như nhau hoặc tự trả focus khi nút khả dụng lại.
- **Bằng chứng:** đối chiếu DOM có thể kiểm tra phase/thuộc tính và guard, nhưng vẫn phải thử Tab, kích hoạt phím và thông tin hỗ trợ trên tổ hợp thực tế.

Không dùng riêng màu xám, aria-busy hoặc CSS để thay cho chặn hành động. Thông báo ngắn có vùng status ổn định, tách khỏi vùng bận nếu muốn nó không nằm trong cây con đang được trì hoãn cập nhật.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao thêm aria-expanded không đủ để có một disclosure hoạt động?
2. aria-busy true khác aria-disabled true ở trách nhiệm nào? Có thuộc tính nào tự làm công việc thay mã ứng dụng không?
3. Tại sao focus trên “Ghim kế hoạch” không được quyết định pressed, và vì sao tên nút ghim được giữ ổn định?
4. Sau khi người dùng tích checkbox, vì sao getAttribute("checked") có thể không phản ánh trạng thái hiện tại?
5. Vì sao một render do ghim kế hoạch không nên ghi lại nguyên thông báo thành công cũ? So sánh chuỗi có bảo đảm trình đọc màn hình phát âm đúng một lần không?
6. Nếu kiểm tra expanded/hidden và busy đều qua, có thể kết luận khả năng tiếp cận của cả trang đã đạt không? Còn thiếu bằng chứng nào?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Expanded mô tả trạng thái, không tự thay hiển thị hay nối handler. Cần điều khiển kích hoạt được, nội dung mở/đóng thật và quan hệ giữa chúng; demo suy ra hidden cùng expanded từ open.
2. Busy mô tả vùng đang được cập nhật; disabled mô tả điều khiển không khả dụng. Busy không tự chặn nút, còn aria-disabled không tự chặn hàm của ứng dụng. Hành vi phải được thực hiện bằng cơ chế gốc hoặc mã thích hợp.
3. Focus chỉ là vị trí tương tác; pinned là lựa chọn có ý nghĩa khác. Tên ổn định cùng pressed giúp mô tả một nút bật/tắt nhất quán, thay vì vừa đổi tên hành động vừa giữ trạng thái nhấn khiến ý nghĩa khó theo dõi.
4. Thuộc tính nội dung checked liên quan trạng thái mặc định, còn thuộc tính DOM checked phản ánh checkedness hiện tại. Đọc event.currentTarget.checked trong change để đưa lựa chọn mới vào mô hình.
5. Ghim không tạo một kết quả mới cho tác vụ xem trước; ghi lại vùng status gây cập nhật không cần thiết. So sánh chuỗi chỉ giảm thay đổi DOM thừa, không điều khiển hàng đợi hoặc cách phát âm của công nghệ hỗ trợ.
6. Không. Hai đầu ra có thể cùng sai hoặc test bỏ sót nhánh lỗi/hủy. Cần kết quả mong đợi độc lập, thử vòng đời callback, bàn phím/focus trên trình duyệt và thông tin hữu ích trong tổ hợp công nghệ hỗ trợ đã ghi rõ; không suy ra chứng nhận toàn trang từ vài assertion.

</details>

## Checklist trước khi xuất bản

- [ ] Phân loại từng trạng thái: dùng checked/disabled gốc khi phù hợp, không thêm bản sao ARIA xung đột.
- [ ] Mỗi ý nghĩa có một nguồn dữ liệu; handler không tự đảo class, hidden và ARIA theo các quyết định khác nhau.
- [ ] Expanded đúng với panel hiển thị sau cả mở, đóng và làm lại; quan hệ controls trỏ đúng ID duy nhất.
- [ ] Pressed chỉ phản ánh pinned; tên nút không đổi giữa hai trạng thái và có dấu hiệu nhìn thấy ngoài màu.
- [ ] Checkbox phản ánh state qua thuộc tính DOM checked, không qua chuỗi nội dung checked.
- [ ] Guard và trạng thái khả dụng dùng cùng điều kiện; kích hoạt lặp không tạo thêm lượt.
- [ ] Vùng kết quả được đặt busy trước thay đổi và bỏ busy sau khi nội dung kết thúc, kể cả nhánh lỗi/hủy.
- [ ] Đổi đầu vào, đóng và reset vô hiệu hóa callback cũ trước khi nó có thể sửa lượt mới.
- [ ] Đóng khi focus trong panel trả về đích còn hiển thị trước khi ẩn; focus ngoài panel không bị kéo đi.
- [ ] Vùng status ổn định, tránh ghi cùng chuỗi ở render không liên quan; không hứa một câu phát âm cố định.
- [ ] Các hành trình thành công, lỗi giả lập, đóng lúc chờ và callback tới muộn có đầu ra mong đợi độc lập để đối chiếu.
- [ ] Ghi rõ phạm vi bằng chứng: test logic/DOM, bàn phím trình duyệt và công nghệ hỗ trợ; phần chưa thử được đánh dấu chưa thử.

## Điểm cần mang theo

Đồng bộ ARIA là giữ lời mô tả của giao diện khớp với điều ứng dụng đang làm. Bắt đầu bằng HTML phù hợp, xác định trạng thái có ý nghĩa, rồi tạo một đường render cho những đầu ra liên quan. Kiểm soát cả nhánh thành công lẫn hủy, lỗi và kết quả cũ đến muộn.

Một cách tự rà soát hữu ích là hỏi: “Nếu người dùng không nhìn thấy màu sắc này, hoặc không nhận được thông báo tự động, họ còn hiểu và điều khiển được quá trình không?” Sau đó đối chiếu mô hình, DOM, bàn phím và công nghệ hỗ trợ bằng những bằng chứng riêng. Không một thuộc tính hoặc một lần chạy test nào thay thế được toàn bộ bốn góc nhìn đó.

## Tài liệu tham khảo

- [W3C — WAI-ARIA 1.2](https://www.w3.org/TR/wai-aria-1.2/): Tra định nghĩa expanded, pressed, disabled, busy và vai trò status; phân biệt ngữ nghĩa với hành vi ứng dụng.
- [W3C — ARIA in HTML](https://www.w3.org/TR/html-aria/): Đối chiếu thuộc tính/role được phép và quan hệ với ngữ nghĩa HTML gốc trước khi bổ sung ARIA.
- [WAI-ARIA APG — Disclosure Pattern](https://www.w3.org/WAI/ARIA/apg/patterns/disclosure/): Tra quan hệ nút–nội dung, expanded và tương tác Enter/Space của disclosure.
- [WAI-ARIA APG — Button Pattern](https://www.w3.org/WAI/ARIA/apg/patterns/button/): Tra nút hành động, nút bật/tắt, tên ổn định và định hướng focus sau hành động.
- [WHATWG HTML — User interaction](https://html.spec.whatwg.org/multipage/interaction.html): Tra hidden và quản lý focus; tách việc không hiển thị khỏi việc chỉ mô tả trạng thái.
- [W3C WCAG 2.2 — Understanding Name, Role, Value](https://www.w3.org/WAI/WCAG22/Understanding/name-role-value.html): Đọc mục đích của thông tin tên/vai trò/giá trị có thể xác định bằng chương trình; dùng như hướng dẫn, không thay bằng chứng thử nghiệm.
