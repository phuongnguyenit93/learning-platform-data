# Xây dựng dialog với `dialog`, `showModal()` và khôi phục tiêu điểm

> **Trọng tâm bài học:** Xây dựng dialog native có vòng đời mở, lưu, hủy và trả tiêu điểm rõ ràng, kể cả khi nút mở biến mất. **Nguyên tắc cốt lõi:** Để trình duyệt đảm nhiệm cơ chế modal, còn ứng dụng quản lý ý nghĩa kết quả và điểm tiếp tục theo tác vụ, không giành lại focus vô điều kiện.

Một hộp thoại nhìn đúng chưa chắc hoạt động đúng. Người dùng bàn phím cần biết mình đang ở đâu, thực hiện được tác vụ, thoát ra được và trở về đúng vị trí để tiếp tục. Nếu chỉ đặt một `div` vào giữa màn hình, phần khó nhất của dialog vẫn chưa được giải quyết.

Trong module **JAVASCRIPT_BROWSER_PLATFORM**, bài này xây dựng một tác vụ DOM nhỏ: đổi tên phiên học trong hộp thoại modal. Ví dụ chạy ngay trong trình duyệt, không gọi API, không tải thư viện và không ghi dữ liệu ra ngoài. Trọng tâm là vòng đời mở, đóng và tiêu điểm, không phải hiệu ứng hiển thị.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt `<dialog>` không modal với dialog được mở bằng `showModal()`.
- Đặt tên truy cập, chọn điểm nhận tiêu điểm ban đầu và cung cấp nút đóng rõ ràng.
- Phân biệt yêu cầu hủy với thông báo đã đóng; không nhầm đóng dialog với lưu dữ liệu.
- Khôi phục tiêu điểm khi nút mở còn tồn tại và chọn điểm thay thế khi giao diện thay đổi.
- Kiểm tra lại bằng bàn phím, trình duyệt và công nghệ hỗ trợ thay vì chỉ nhìn ảnh chụp màn hình.

## 1. Bối cảnh và kiến thức chuẩn bị

Bạn cần biết `querySelector`, `addEventListener`, form HTML, thuộc tính boolean và `document.activeElement`. **Tiêu điểm** là vị trí hiện đang nhận đầu vào bàn phím; nó không đồng nghĩa với vị trí con trỏ chuột hoặc vùng văn bản đang được chọn.

## 2. Chọn đúng mức độ gián đoạn

Trong bài này, *modal* nghĩa là người dùng phải xử lý hoặc đóng hộp thoại trước khi tương tác trở lại với nội dung nền. Hãy dành nó cho tác vụ đủ rõ ràng, chẳng hạn chỉnh sửa nhanh một mục. Thông báo “đã lưu” thường chỉ cần xuất hiện ngay cạnh nội dung, không cần mở thêm một modal bắt người dùng xác nhận.

| Cách hiển thị | Vai trò trong bài | Tương tác với nội dung nền |
| --- | --- | --- |
| `dialog.show()` | Mở dialog không modal | Không bị chặn theo cơ chế modal |
| `dialog.showModal()` | Mở dialog modal | Nội dung ngoài dialog trong cùng document trở thành inert |
| `<dialog open>` | Trạng thái hiện sẵn, không phải cách khởi tạo modal | Không tự có tính modal |
| CSS đặt `display: block` | Chỉ can thiệp hiển thị | Không thay thế được vòng đời modal |

`showModal()` đưa dialog lên **top layer**, một lớp do trình duyệt quản lý, với `::backdrop` ở phía sau. Nó không chỉ tương đương với một `z-index` rất lớn. Nếu dialog nằm trong iframe, việc chặn tương tác chỉ áp dụng cho document chứa nó, không tự khóa trang cha. [MDN: showModal()](https://developer.mozilla.org/en-US/docs/Web/API/HTMLDialogElement/showModal)

Trong ví dụ dưới đây, dùng một dialog duy nhất và không trộn `show()` với `showModal()`. Trước khi mở kiểm tra `dialog.open`; nếu dialog đang mở theo kiểu không modal, hãy đóng và quyết định lại luồng thay vì gọi `showModal()` để “nâng cấp” trực tiếp.

## 3. Đánh dấu HTML: tên, mô tả và nút thoát

Đây là cấu trúc tối thiểu để đọc trước khi xem ví dụ hoàn chỉnh:

```html
<dialog id="renameDialog"
        aria-labelledby="renameTitle"
        aria-describedby="renameHint">
  <h2 id="renameTitle">Đổi tên phiên học</h2>
  <p id="renameHint">Thay đổi chỉ được giữ trong lần mở trang này.</p>
  <form method="dialog">
    <label for="sessionName">Tên phiên học</label>
    <input id="sessionName" name="sessionName" required autofocus>
    <button type="button" id="cancelRename">Hủy</button>
    <button type="submit" value="save">Lưu tên</button>
  </form>
</dialog>
```

`aria-labelledby` liên kết hộp thoại với tiêu đề nhìn thấy được. Trong hộp ngắn này, mô tả một câu qua `aria-describedby` giúp giải thích phạm vi lưu. Với nội dung dài gồm nhiều đoạn hoặc bảng, không ép toàn bộ nội dung thành một chuỗi mô tả; nên để người dùng đọc theo cấu trúc. Dialog phải có cơ chế đóng nhìn thấy được, không phụ thuộc vào việc thiết bị có phím Escape. [WAI-ARIA APG: Modal Dialog](https://www.w3.org/WAI/ARIA/apg/patterns/dialog-modal/)

Không thêm `role="dialog"` như cách “kích hoạt” phần tử native. Không dùng riêng `aria-modal="true"` để giả lập modal: thông tin trợ năng không thực hiện thay việc mở modal, chặn nền hoặc quản lý tiêu điểm. [MDN: phần tử dialog](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/dialog)

Không đặt `tabindex` lên chính `<dialog>`. Khi cần điểm đọc ban đầu không phải điều khiển, có thể đặt `tabindex="-1"` lên một tiêu đề bên trong rồi chủ động focus tiêu đề đó sau khi mở. Thuộc tính `-1` cho phép focus bằng chương trình mà không thêm điểm Tab thường trực. [MDN: tabindex](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Global_attributes/tabindex)

## 4. Tiêu điểm là một phần của thiết kế tác vụ

### 4.1. Khi mở

Đừng chọn điểm focus bằng quy tắc “phần tử đầu tiên luôn đúng”. Với việc đổi tên, ô tên là nơi bắt đầu hợp lý, nên ví dụ dùng `autofocus` trên ô đó. Khi bố cục thay đổi, ý định vẫn rõ ràng. Với hộp dài cần đọc trước, một điểm ở đầu phần nội dung có thể phù hợp hơn; với thao tác khó hoàn tác, cân nhắc ưu tiên hành động ít phá hủy. Đây là quyết định thiết kế, không phải thêm một focus trap cho mọi trường hợp. [MDN: autofocus](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Global_attributes/autofocus), [WAI-ARIA APG: initial focus](https://www.w3.org/WAI/ARIA/apg/patterns/dialog-modal/)

Modal native đã cung cấp cơ chế làm nền inert. Không gắn thêm một listener `keydown` toàn cục để tự quấn vòng mọi phím Tab trong ví dụ này. Một danh sách phần tử focusable tự tính rất dễ sai khi điều khiển bị ẩn, bị vô hiệu hóa hoặc xuất hiện động. Việc không tự viết trap không miễn trừ kiểm thử bàn phím trên môi trường mục tiêu.

### 4.2. Khi đóng

Trình duyệt nhớ phần tử đã focus trước lúc mở và có thuật toán trả focus khi đóng. Phần tử này không luôn là nút khởi phát của ứng dụng. Vì thế, ví dụ vẫn lưu rõ `event.currentTarget`. [HTML Standard: close the dialog](https://html.spec.whatwg.org/multipage/interactive-elements.html#close-the-dialog)

Chính sách của ứng dụng mẫu:

1. Nếu native đã trả focus đúng nút mở, giữ nguyên.
2. Nếu focus đang ở một phần tử hợp lệ khác bên ngoài dialog, không giật lại.
3. Nếu focus bị rơi về body hoặc còn ở nội dung dialog đã đóng, thử nút mở.
4. Nếu nút mở đã bị gỡ hoặc không nhận focus được, chuyển đến tiêu đề khu vực phiên học.

Đây là lựa chọn cho một trang đơn giản với một modal, không phải thư viện quản lý mọi overlay. Ứng dụng có router, Shadow DOM hoặc nhiều dialog cần một chủ sở hữu tiêu điểm rõ ràng cho từng luồng.

## 5. Đóng, hủy và kết quả là ba việc khác nhau

| Cơ chế | Ý nghĩa | Cách dùng trong bài |
| --- | --- | --- |
| `dialog.close("cancel")` | Đóng trực tiếp, đặt kết quả chuỗi | Nút Hủy |
| Submit form `method="dialog"` | Đóng dialog; không gửi dữ liệu form qua mạng | Nút Lưu có `value="save"` |
| `cancel` | Có một yêu cầu đóng, ví dụ thao tác Escape theo nền tảng | Để hành vi mặc định xử lý |
| `close` | Dialog đã đóng | Đọc kết quả, cập nhật giao diện, kiểm tra focus |

`close()` không phải yêu cầu hủy có thể chặn; việc gọi nó không tự phát ra `cancel`. Listener của `close` không thể dùng `preventDefault()` để giữ hộp thoại mở. [MDN: close()](https://developer.mozilla.org/en-US/docs/Web/API/HTMLDialogElement/close), [MDN: close event](https://developer.mozilla.org/en-US/docs/Web/API/HTMLDialogElement/close_event)

Với yêu cầu đóng do nền tảng, không nên giả định `cancel` luôn có thể ngăn được. Hãy xét `event.cancelable` nếu thật sự cần ngăn hành vi mặc định; cũng không xây dựng luồng mà người dùng không có lối thoát. Bài này không chặn yêu cầu hủy và không tự bắt phím Escape. [MDN: cancel event](https://developer.mozilla.org/en-US/docs/Web/API/HTMLDialogElement/cancel_event)

`returnValue` là chuỗi kết quả, không phải đối tượng chứa toàn bộ form. Khi mở lại, phải đặt lại nó: nếu lần trước là `"save"`, lần sau đóng bằng Escape mà không tạo kết quả mới thì không được vô tình lưu tiếp. Ví dụ đặt mặc định `"cancel"` trước mỗi lần mở. [MDN: returnValue](https://developer.mozilla.org/en-US/docs/Web/API/HTMLDialogElement/returnValue)

Form `method="dialog"` vẫn có thể chịu kiểm tra ràng buộc form. Nút Hủy dùng `type="button"` và gọi `close()` để người dùng thoát được ngay cả khi ô `required` trống. Nút Lưu là submit nên một tên trống bị trình duyệt chặn trước khi đóng. Lưu ý `required` không phải quy tắc nghiệp vụ “không chỉ chứa dấu cách”; nếu cần quy tắc đó, phải bổ sung kiểm tra riêng. [MDN: form method](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/form#method)

### Sơ đồ vòng đời một phiên đổi tên

Sơ đồ tách sự kiện đã đóng khỏi ý định lưu hoặc hủy. Nhánh trả tiêu điểm chỉ quyết định sau khi DOM của kết quả đã cập nhật; nhánh lỗi mở không tạo một phiên đang chờ giả.

```mermaid
flowchart TD
  A["Kích hoạt một trong hai nút mở"] --> B{"Dialog hoặc phiên cũ còn hoạt động?"}
  B -->|"Có"| C["Bỏ qua lần mở chồng"]
  B -->|"Không"| D["Lưu nút mở, nạp tên và đặt kết quả cancel"]
  D --> E["Gọi showModal"]
  E -->|"Không mở được"| F["Xóa phiên và báo lỗi tại trang"]
  E -->|"Mở được"| G["Người dùng sửa tên trong modal"]
  G -->|"Lưu hợp lệ"| H["Form dialog đóng với kết quả save"]
  G -->|"Hủy hoặc yêu cầu đóng mặc định"| I["Đóng mà không xác nhận lưu"]
  H --> J["Nhận close và cập nhật tên"]
  I --> K["Nhận close và giữ nguyên tên"]
  J --> L{"Focus đã ở điểm ngoài hợp lệ?"}
  K --> L
  L -->|"Có"| M["Giữ nguyên điểm tiếp tục"]
  L -->|"Không"| N["Thử nút mở, rồi tiêu đề dự phòng"]
```

## 6. Ví dụ hoàn chỉnh: đổi tên và thử tình huống mất nút mở

Lưu **toàn bộ khối** sau thành `dialog-demo.html`, mở bằng trình duyệt hỗ trợ dialog native. Không cần server cho ví dụ này. Hai nút mở dùng chung một hộp thoại để dễ kiểm tra focus quay về đúng nơi.

**Dữ kiện đầu vào cụ thể:** Tên hiện hành ban đầu là “Ôn DOM”; người học có thể mở từ nút danh sách hoặc nút thanh công cụ rồi nhập “Ôn sự kiện”. **Đầu ra cần có:** Lưu đổi tên hiện hành thành “Ôn sự kiện”; Hủy hoặc Escape giữ “Ôn DOM” nếu trước đó chưa lưu; mở từ nút nào thì tiếp tục tại nút đó khi nó còn phù hợp. Nhánh biên bật checkbox chỉ gỡ nút khởi phát sau Lưu, rồi dùng tiêu đề khu vực làm điểm tiếp tục khi focus bị mất.

Checkbox mô phỏng render lại giao diện bằng cách gỡ đúng nút vừa mở hộp thoại sau khi lưu. Nó không xóa dữ liệu hay file nào; tải lại trang sẽ phục hồi giao diện mẫu. Tên chỉ nằm trong bộ nhớ trang, không tồn tại sau khi tải lại.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Thực hành dialog và tiêu điểm</title>
  <style>
    body {
      font: 1rem/1.6 system-ui, sans-serif;
      margin: 0;
      color: #17212b;
      background: #f4f6fa;
    }
    main { max-width: 46rem; margin: auto; padding: 1.5rem; }
    button, input { font: inherit; }
    button { padding: .5rem .8rem; cursor: pointer; }
    input[type="text"] { box-sizing: border-box; width: 100%; padding: .5rem; }
    :focus-visible { outline: 3px solid #165dce; outline-offset: 3px; }
    dialog {
      box-sizing: border-box;
      width: min(32rem, calc(100% - 2rem));
      max-height: calc(100dvh - 2rem);
      padding: 1.25rem;
      border: 2px solid #536275;
      border-radius: .5rem;
      overflow: auto;
      color: inherit;
      background: white;
    }
    dialog::backdrop { background: rgb(0 0 0 / 55%); }
    .actions { display: flex; flex-wrap: wrap; gap: .75rem; margin-top: 1.25rem; }
    .option { display: flex; align-items: baseline; gap: .5rem; margin-top: 1rem; }
    #result { min-height: 1.6em; }
  </style>
</head>
<body>
  <main>
    <h1 id="workspaceTitle" tabindex="-1">Phiên học của tôi</h1>
    <p>Tên hiện tại: <strong id="currentName">Ôn DOM</strong></p>
    <div class="actions">
      <button type="button" data-open>Đổi tên từ danh sách</button>
      <button type="button" data-open>Đổi tên từ thanh công cụ</button>
    </div>
    <p id="result" role="status"></p>
    <noscript>Ví dụ cần JavaScript để mở và xử lý hộp thoại.</noscript>

    <dialog id="renameDialog"
            aria-labelledby="renameTitle"
            aria-describedby="renameHint">
      <h2 id="renameTitle">Đổi tên phiên học</h2>
      <p id="renameHint">Tên chỉ được giữ đến khi bạn tải lại trang.</p>
      <form method="dialog">
        <label for="sessionName">Tên phiên học</label>
        <input id="sessionName" name="sessionName" type="text"
               required maxlength="60" autocomplete="off" autofocus>
        <label class="option">
          <input id="removeOpener" type="checkbox">
          Mô phỏng gỡ nút đã mở hộp thoại sau khi lưu
        </label>
        <div class="actions">
          <button type="button" id="cancelRename">Hủy</button>
          <button type="submit" value="save">Lưu tên</button>
        </div>
      </form>
    </dialog>
  </main>

  <script>
    "use strict";

    const dialog = document.querySelector("#renameDialog");
    const nameInput = document.querySelector("#sessionName");
    const removeOpener = document.querySelector("#removeOpener");
    const nameOutput = document.querySelector("#currentName");
    const result = document.querySelector("#result");
    const fallback = document.querySelector("#workspaceTitle");
    const openButtons = document.querySelectorAll("[data-open]");
    const cancelButton = document.querySelector("#cancelRename");

    // Giữ phiên mở đến khi close được xử lý; không mở lại giữa chừng.
    let session = null;

    function tryFocus(element) {
      if (!(element instanceof HTMLElement) || !element.isConnected) {
        return false;
      }
      if (element.matches(":disabled") || element.closest("[inert], [hidden]")) {
        return false;
      }
      element.focus({ preventScroll: true });
      return document.activeElement === element;
    }

    function restoreFocus(invoker) {
      const active = document.activeElement;
      if (active === invoker && invoker.isConnected) return;

      const lostFocus = active === null ||
        active === document.body || active === document.documentElement ||
        dialog.contains(active);

      // Một thành phần khác đã chọn điểm đến: không giành lại focus.
      if (!lostFocus) return;
      if (!tryFocus(invoker)) tryFocus(fallback);
    }

    function openRename(event) {
      if (dialog.open || session !== null) return;
      const invoker = event.currentTarget;
      nameInput.value = nameOutput.textContent;
      removeOpener.checked = false;
      dialog.returnValue = "cancel";
      session = { invoker };

      try {
        dialog.showModal();
      } catch (error) {
        session = null;
        result.textContent = "Không mở được hộp thoại. Hãy tải lại trang để thử lại.";
        console.error(error);
      }
    }

    function finishRename() {
      const finished = session;
      session = null;
      if (finished === null) return;

      if (dialog.returnValue === "save") {
        // textContent hiển thị tên như văn bản, không phân tích thành HTML.
        nameOutput.textContent = nameInput.value;
        result.textContent = "Đã cập nhật tên trong trang này.";
        if (removeOpener.checked) {
          finished.invoker.remove();
          result.textContent += " Nút mở đã được gỡ trong phép thử.";
        }
      } else {
        result.textContent = "Đã hủy, tên hiện tại không thay đổi.";
      }
      restoreFocus(finished.invoker);
    }

    if (typeof dialog.showModal !== "function") {
      openButtons.forEach((button) => { button.disabled = true; });
      result.textContent = "Trình duyệt này chưa hỗ trợ dialog modal của ví dụ.";
    } else {
      openButtons.forEach((button) => {
        button.addEventListener("click", openRename);
      });
      cancelButton.addEventListener("click", () => dialog.close("cancel"));
      dialog.addEventListener("close", finishRename);
      // Không chặn cancel; thao tác Escape dùng hành vi native.
    }
  </script>
</body>
</html>
```

### 6.1. Đọc đường đi của một lần mở

`openRename` lấy nút khởi phát từ `currentTarget`, không phải `target`. Nếu sau này thêm biểu tượng vào nút, phần tử bị bấm có thể là biểu tượng nhưng phần tử cần trở về vẫn là nút.

Mỗi lần mở, ô nhập được nạp lại từ tên đã lưu trong trang, checkbox được đặt lại và kết quả được đặt về `"cancel"`. Vì thế một bản nháp đã hủy không âm thầm trở thành dữ liệu hiện hành khi mở lại. Chỉ nhánh `returnValue === "save"` mới cập nhật tên.

Biến `session` còn giúp phân biệt “dialog đang đóng, sự kiện close chưa được xử lý” với “sẵn sàng mở phiên mới”. Sự kiện `close` được xếp lịch sau thao tác đóng; không được dùng riêng `dialog.open === false` để suy ra mọi công việc của lần mở trước đã hoàn tất. [HTML Standard: close the dialog](https://html.spec.whatwg.org/multipage/interactive-elements.html#close-the-dialog)

### 6.2. Vì sao không gọi focus vô điều kiện?

Một câu `invoker.focus()` ở cuối mọi callback có thể giành tiêu điểm từ điều khiển khác mà người dùng vừa chuyển tới. Bản mẫu chỉ can thiệp khi phát hiện focus bị mất theo chính sách đã nêu. Nó thử focus rồi so sánh `document.activeElement`, không coi việc gọi được phương thức là bằng chứng đã focus thành công.

`isConnected` chỉ cho biết phần tử còn trong document, không bảo đảm đang hiển thị hoặc có thể nhận focus. Một nút còn đó nhưng bị `disabled`, nằm trong vùng inert hoặc bị CSS ẩn cũng không phải điểm trở về thích hợp. Các kiểm tra sớm xử lý vài trường hợp rõ ràng; việc so sánh sau `focus()` là bước xác nhận cuối trong phạm vi DOM thông thường của demo.

`preventScroll: true` yêu cầu không tự cuộn khi đặt focus. Đây không phải lý do để chuyển focus đến một điều khiển nằm xa ngoài màn hình trong thiết kế thật; điểm đích vẫn cần hợp lý và dễ tìm. [MDN: focus()](https://developer.mozilla.org/en-US/docs/Web/API/HTMLElement/focus)

### 6.3. Vì sao tiêu đề được chọn làm phương án dự phòng?

Sau khi bỏ một nút mở, khu vực “Phiên học của tôi” vẫn tồn tại và cho người dùng biết họ đã quay về màn hình nào. Tiêu đề có `tabindex="-1"`, không tham gia thứ tự Tab thông thường. Trong một sản phẩm thật, điểm đến có thể là nút kế tiếp trong danh sách hoặc mục vừa tạo; chọn theo việc người dùng cần làm tiếp, không chọn ngẫu nhiên phần tử đầu trang.

Mẫu này không mở modal lồng nhau và không tự chuyển route khi đóng. Nếu thêm các hành vi đó, cần xác định lại thứ tự cập nhật DOM và thành phần nào chịu trách nhiệm chọn focus, thay vì chèn thêm `setTimeout(...focus...)` để che lỗi.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| “Đóng” bằng CSS hoặc xóa `open` thủ công | Chỉ thay hiển thị hoặc bỏ qua vòng đời mà ứng dụng dựa vào; trạng thái phiên và sự kiện có thể không được dọn đúng | Dùng `dialog.close("cancel")` cho Hủy hoặc submit form `method="dialog"` cho Lưu; không dùng xóa thuộc tính làm lối tắt |
| Dialog đã đóng vẫn lộ ra | Quy tắc vô điều kiện như `dialog { display: flex; }` ghi đè trạng thái ẩn mặc định | Đặt flex lên phần tử con như `.actions`; không thêm biến `visible` độc lập để che lệch trạng thái |
| Mỗi lần mở lại lưu nhiều lần hoặc focus nhảy nhiều lần | Gắn thêm một hàm listener mới cho `close` sau mỗi lần mở khiến nhiều callback cùng chạy | Đăng ký listener một lần; lưu dữ kiện từng lượt trong `session` |
| Người dùng bấm phông nền nhưng dialog không đóng | `::backdrop` là cách trình bày nền, không tự là lời hứa light dismiss của demo | Luôn có nút Hủy nhìn thấy được; nếu thêm light dismiss phải xác định chính sách, kiểm tra hỗ trợ và thử cả kéo từ trong ra ngoài |
| Đóng dialog rồi báo dữ liệu đã lưu lên máy chủ | Đánh đồng kết thúc giao diện với một phép lưu bền vững; demo chỉ đổi DOM | Ghi rõ tên chỉ nằm trong trang; nếu tích hợp Fetch phải tách đang gửi, thành công, lỗi và hủy, không để request cũ đóng hoặc focus phiên mới |
| Lần trước Lưu, lần sau Escape vẫn đổi tên | Dùng lại kết quả `"save"` của lần cũ | Đặt `returnValue = "cancel"` trước từng lần mở và chỉ cập nhật tên khi kết quả của lượt đã đóng là `"save"` |
| Hủy bị giữ lại vì input trống | Nút Hủy bị viết thành submit chịu validation | Dùng `type="button"` và `close("cancel")` như demo; Lưu mới là submit |
| Luôn gọi focus nút mở ở cuối callback | Nút có thể đã mất hoặc một thành phần khác đã chọn điểm tiếp tục hợp lệ | Cập nhật DOM trước, quan sát focus hiện tại, thử điểm khởi phát khi bị mất focus rồi mới dùng dự phòng; không giật focus từ điểm ngoài hợp lệ |

Đóng qua API giữ ý định và vòng đời rõ ràng:

```js
// Không dùng những dòng này thay cho đóng dialog:
// dialog.style.display = "none";
// dialog.removeAttribute("open");

// Đóng qua API để giữ đúng vòng đời:
dialog.close("cancel");
```

Xóa `open` thủ công không tương đương `close()`; đối chiếu [HTML Standard: phần tử dialog](https://html.spec.whatwg.org/multipage/interactive-elements.html#the-dialog-element). Cơ chế light dismiss và kiểu đóng cần được xem riêng trong [MDN: dialog closing mechanisms](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/dialog#closing_dialogs). Bản mẫu cố ý không thêm lưu mạng, modal lồng nhau hoặc một focus trap tự viết.

## 7. Tự kiểm tra bản chạy trong trình duyệt

Những dòng dưới đây là **ca kiểm thử cần thực hiện**, không phải tuyên bố rằng mọi trình duyệt và công nghệ hỗ trợ đã được thử thành công.

| Ca thử | Thao tác | Kết quả cần quan sát |
| --- | --- | --- |
| Mở từ nút thứ nhất | Dùng Tab tới nút, nhấn Enter | Hộp thoại mở; ô tên có focus |
| Thứ tự bàn phím | Tab và Shift+Tab qua điều khiển | Không chui vào điều khiển nền khi modal đang hoạt động; vẫn thoát được bằng Hủy |
| Hủy bằng nút | Đổi tên nháp rồi bấm Hủy | Tên chính không đổi; focus về nút mở còn tồn tại |
| Hủy bằng Escape | Mở, sửa rồi dùng Escape theo nền tảng | Dialog đóng; không lưu nhầm bản nháp |
| Giá trị cũ | Lưu một lần; mở lại và Escape | Lần hủy sau không chạy nhầm nhánh lưu |
| Đúng phần tử mở | Mở từ nút thứ hai rồi Hủy | Trở về nút thứ hai, không mặc định nút đầu |
| Ràng buộc form | Xóa hết tên rồi Lưu | Form chưa hợp lệ, dialog chưa đóng; Hủy vẫn dùng được |
| Gỡ nút khởi phát | Tích checkbox, nhập tên, Lưu | Tên đổi; nút vừa dùng bị gỡ; focus về tiêu đề khu vực |
| Mở nhiều lượt | Mở và đóng liên tục | Mỗi lần chỉ có một kết quả, không tăng số listener |
| Zoom và màn hình hẹp | Tăng zoom, thu hẹp cửa sổ | Nội dung và nút thoát vẫn tiếp cận được; không bị cắt không thể cuộn tới |

Trong DevTools Console, có thể xem `document.activeElement` sau từng bước và `document.querySelector("#renameDialog").open` để đối chiếu quan sát. Không coi việc `open` bằng `true` là bằng chứng rằng tên dialog hoặc trải nghiệm trình đọc màn hình đã đúng.

Với trình đọc màn hình, kiểm tra riêng: dialog có được thông báo cùng tên “Đổi tên phiên học” không, nhãn ô nhập có rõ không, trạng thái lưu/hủy có thể nhận biết không, và sau đóng vị trí tiếp tục có hợp lý không. Ghi lại trình duyệt, hệ điều hành và công nghệ hỗ trợ đã dùng. Kiểm tra tự động hoặc DOM giả không chứng minh được chất lượng tương tác native, phím Tab thật hay thông báo của trình đọc màn hình.

## Bài thực hành

Các bài dùng dữ liệu giả định và chạy ngoại tuyến. Mỗi bài là một thay đổi độc lập trên bản sao demo; không cần cộng dồn các yêu cầu vào cùng một trang.

1. **Đổi tên thành chọn thời lượng.** Dữ kiện: thời lượng hiện hành là 45 phút, `select` chỉ có 25, 45, 60; vẫn giữ hai nút mở. Tạo phiên bản cho phép chọn 60 rồi Lưu để hiện “60 phút”; chọn 25 rồi Hủy phải giữ giá trị đã lưu. Đầu ra gồm HTML điều khiển có nhãn, cách nạp giá trị khi mở và cách xuất kết quả; không gửi mạng.
2. **Nút mở bị vô hiệu hóa.** Từ demo gốc, thay phép thử gỡ nút bằng vô hiệu hóa đúng nút khởi phát sau Lưu. Giữ nút đó trong DOM. Đầu ra phải có chính sách xử lý cả trường hợp trình duyệt đã bỏ focus lẫn trường hợp `activeElement` còn trỏ vào nút vừa bị vô hiệu hóa, rồi chuyển về tiêu đề khi cần. Giải thích vì sao `isConnected` riêng lẻ chưa đủ.
3. **Dialog chỉ đọc.** Dữ kiện: ba đoạn ngắn mô tả phiên học “Ôn DOM”, thời lượng 45 phút, nội dung chỉ lưu trong trang. Tạo một dialog có tên rõ, một nút Đóng và điểm focus ban đầu ở tiêu đề bên trong. Đầu ra là một ví dụ HTML/JS nhỏ chạy được; không đặt `tabindex` lên chính `dialog` và không ép cả ba đoạn vào một chuỗi `aria-describedby`.
4. **Ba ca hồi quy có kỳ vọng.** Dữ kiện: tên ban đầu “Ôn DOM”, hai nút mở còn nguyên, không bật checkbox. Viết bảng Given–When–Then cho ba ca: Hủy khi input trống; mở từ nút thứ hai; Lưu “Ôn sự kiện” rồi mở lại và Escape sau khi nhập “Bản nháp”. Đầu ra phải nêu cả tên hiện hành, trạng thái mở và điểm focus dự kiến, không chỉ ghi “PASS”.
5. **Thiết kế chống mở chồng.** Dữ kiện: nút thứ nhất đã mở dialog; một đoạn kiểm thử gọi đóng rồi gọi lại `openRename` với nút thứ hai trước khi callback `close` của phiên cũ được xử lý. Không có request mạng. Viết thứ tự trạng thái `open/session` và kết quả mong đợi, chỉ ra guard nào cần giữ. Đầu ra thêm một ca kiểm tra mở lại bình thường sau `close`; không sửa bằng hẹn giờ focus tùy ý.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. **Thời lượng là một giá trị lựa chọn, không phải chuỗi có đơn vị.** Thay phần tên bằng nhãn, select và vùng xuất như sau:

   ```html
   <p>Thời lượng: <strong id="durationOutput">45 phút</strong></p>
   <label for="duration">Thời lượng phiên học</label>
   <select id="duration" name="duration" autofocus>
     <option value="25">25 phút</option>
     <option value="45">45 phút</option>
     <option value="60">60 phút</option>
   </select>
   ```

   Giữ `let savedDuration = "45"` làm giá trị hiện hành. Lấy `durationSelect` bằng `document.querySelector("#duration")` và `durationOutput` bằng `document.querySelector("#durationOutput")`. Khi mở, gán `durationSelect.value = savedDuration`; chỉ trong nhánh Lưu mới gán `savedDuration = durationSelect.value` rồi `durationOutput.textContent = savedDuration + " phút"`. Hủy không cập nhật biến. Giữ cơ chế session, hai nút và trả focus của demo, thay các tham chiếu tới ô tên bằng select tương ứng. Cách này tránh nạp chuỗi “45 phút” vào select có option `value="45"`; vẫn nên kiểm tra giá trị thuộc tập cho phép nếu sau này dữ liệu không còn do các option cố định cung cấp.

2. **Cần kiểm tra tính nhận focus, không chỉ sự tồn tại.** Thay `finished.invoker.remove()` trong nhánh mô phỏng bằng `finished.invoker.disabled = true` và sửa câu thông báo. Nếu nút đã bị trình duyệt bỏ focus, logic body → thử nút → fallback xử lý được. Nếu nút còn là `activeElement`, guard đầu của demo gốc sẽ trả về quá sớm; nâng cấp hàm riêng cho yêu cầu mới:

   ```js
   function restoreFocus(invoker) {
     const active = document.activeElement;
     const unavailable = invoker.matches(":disabled") ||
       Boolean(invoker.closest("[inert], [hidden]"));

     if (active === invoker && invoker.isConnected && !unavailable) return;

     const lostFocus = active === null ||
       active === document.body || active === document.documentElement ||
       dialog.contains(active) || (active === invoker && unavailable);

     if (!lostFocus) return;
     if (!tryFocus(invoker)) tryFocus(fallback);
   }
   ```

   Trong bài này invoker luôn là button từ listener của hai nút, nên dùng `matches` là hợp lệ. `tryFocus` có sẵn sẽ từ chối nút disabled rồi thử tiêu đề; không tái bật nút chỉ để trả focus. Những trường hợp CSS hoặc Shadow DOM phức tạp hơn cần chính sách và kiểm thử riêng, không suy từ phép thử này.

3. **Tiêu đề là điểm đọc khởi đầu, không phải một điểm Tab mới.** Ví dụ độc lập:

   ```html
   <!doctype html>
   <html lang="vi">
   <meta charset="utf-8">
   <title>Đọc thông tin phiên học</title>
   <style>
     :focus-visible { outline: 3px solid #165dce; outline-offset: 3px; }
   </style>
   <button type="button" id="readSession">Đọc thông tin phiên học</button>
   <dialog id="sessionInfo" aria-labelledby="infoTitle">
     <h2 id="infoTitle" tabindex="-1">Thông tin phiên học</h2>
     <p>Phiên học: Ôn DOM.</p>
     <p>Thời lượng: 45 phút.</p>
     <p>Nội dung chỉ được lưu trong lần mở trang này.</p>
     <form method="dialog"><button type="submit">Đóng</button></form>
   </dialog>
   <script>
     const readButton = document.querySelector("#readSession");
     const info = document.querySelector("#sessionInfo");
     const infoTitle = document.querySelector("#infoTitle");
     if (typeof info.showModal === "function") {
       readButton.addEventListener("click", () => {
         if (info.open) return;
         info.showModal();
         infoTitle.focus();
       });
     } else {
       readButton.disabled = true;
       readButton.textContent = "Trình duyệt chưa hỗ trợ ví dụ dialog";
     }
   </script>
   </html>
   ```

   Không gộp cả nội dung vào mô tả vì người đọc có thể cần duyệt từng đoạn. `tabindex="-1"` cho phép chương trình đặt focus mà không đưa tiêu đề vào vòng Tab thông thường. Ví dụ này giữ nút mở còn nguyên, không có callback thay DOM sau đóng; nếu mở rộng để gỡ nút, phải bổ sung điểm trở về thay thế như demo chính.

4. **Bảng cần chứng minh phân biệt xác nhận với bản nháp.**

   | Given | When | Then |
   | --- | --- | --- |
   | Tên “Ôn DOM”, modal mở | Xóa input rồi bấm Hủy | Dialog đóng, tên vẫn “Ôn DOM”, về nút khởi phát còn tồn tại; Hủy không bị required giữ lại |
   | Tên “Ôn DOM”, focus ở nút thứ hai | Kích hoạt mở rồi Hủy | Dialog đã mở với ô nhập nhận focus, sau đóng tên không đổi và tiếp tục ở nút thứ hai |
   | Tên “Ôn DOM”, modal mở | Lưu “Ôn sự kiện”; mở lại, gõ “Bản nháp”, Escape | Sau Lưu tên là “Ôn sự kiện”; sau Escape dialog đóng và vẫn “Ôn sự kiện”, không lưu bản nháp; tiếp tục ở nút của lượt mở cuối |

   Kỳ vọng trả nút áp dụng khi không có thành phần khác chủ động chọn focus hợp lệ. Khi chạy thật phải ghi tổ hợp trình duyệt/hệ điều hành/công nghệ hỗ trợ và kết quả quan sát. Bảng này là đặc tả kiểm thử, không phải bằng chứng đã chạy.

5. **Giữ guard theo cả phiên lẫn trạng thái native.** Khi mở thành công: `open=true, session≠null`. Ngay sau đóng nhưng trước callback: `open=false, session≠null`. Lần mở thứ hai lúc này phải bị bỏ qua bởi `session !== null`, không thay nút khởi phát hay input của phiên cũ. Khi nhận `close`, callback lấy `finished`, xóa session và xử lý đúng kết quả cũ; lúc kết thúc là `open=false, session=null`. Lượt mở bình thường sau đó từ nút hai tạo session mới, nạp tên hiện hành và đặt lại kết quả cancel. Ca kiểm tra cần xác nhận không có phiên thứ hai trước callback, có phiên thứ hai sau callback và mỗi phiên chỉ cập nhật một lần; không dùng riêng `dialog.open` làm cờ mọi công việc đã hoàn thành.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao `<dialog open>` và một `z-index` rất lớn không thay thế được `showModal()`?
2. `aria-modal="true"` có tự chặn điều khiển nền hoặc tạo nút thoát không?
3. Vì sao sự kiện `close` không thể là nơi gọi `preventDefault()` để giữ dialog mở?
4. `returnValue` khác giá trị của ô input như thế nào, và vì sao phải đặt lại nó mỗi lượt?
5. Khi nào nên chọn tiêu đề bên trong làm điểm focus ban đầu thay vì ô nhập đầu tiên?
6. Nếu một thành phần khác đã đặt focus hợp lệ ngoài dialog trước callback xử lý kết quả, vì sao không nên luôn gọi `invoker.focus()`?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. `open` đánh dấu trạng thái hiện, không tự khởi tạo modal; z-index chỉ liên quan xếp lớp CSS. `showModal()` dùng cơ chế modal của trình duyệt, gồm top layer và làm nội dung nền trong cùng document inert, nên không thể thay bằng hai thủ thuật hiển thị đó.
2. Không. ARIA mô tả ngữ nghĩa cho công nghệ hỗ trợ, không triển khai điều khiển tương tác. Cần cơ chế modal thực tế và đường thoát nhìn thấy được; không dùng thông tin trợ năng để che một giao diện nền vẫn tương tác được.
3. `close` là thông báo sau khi đã đóng và không cancelable. Nếu cần xem xét yêu cầu hủy phải xét cơ chế yêu cầu đóng và `event.cancelable` trước khi đóng; bài này để mặc định xử lý và luôn có Hủy, không cố nhốt người dùng.
4. `returnValue` là chuỗi kết quả của dialog, không tự là nội dung trường dữ liệu. Demo dùng nó làm dấu xác nhận save/cancel; input chỉ là bản nháp cho đến khi nhánh save được xử lý. Đặt lại cancel trước khi mở ngăn kết quả save cũ làm một lượt Escape sau đó lưu nhầm.
5. Khi tác vụ cần đọc cấu trúc đầu nội dung trước khi tương tác, chẳng hạn dialog có các đoạn hoặc danh sách cần theo dõi theo thứ tự. Chọn phần tử tĩnh đầu nội dung có `tabindex="-1"` và focus nó; không đặt tabindex lên dialog, không mặc định điều khiển đầu tiên luôn là điểm tốt nhất.
6. Focus là vị trí tiếp tục tác vụ của người dùng. Một lệnh focus vô điều kiện có thể giành lại vị trí đã được chọn hợp lệ; ứng dụng chỉ nên sửa khi focus bị mất theo chính sách của luồng và cần có điểm dự phòng nếu nút khởi phát không dùng được.

</details>

## Checklist trước khi xuất bản

- [ ] Dialog có tên truy cập liên kết đúng tiêu đề nhìn thấy; các ID/IDREF là duy nhất và tồn tại.
- [ ] Chỉ gán mô tả ngắn hữu ích; nội dung nhiều đoạn không bị ép thành một chuỗi mô tả dài.
- [ ] Dùng `showModal()` cho luồng modal, không giả lập bằng `open`, CSS hoặc chỉ ARIA.
- [ ] Điểm focus ban đầu phù hợp tác vụ; không đặt `tabindex` lên phần tử dialog.
- [ ] Có nút Hủy/Đóng nhìn thấy, dùng được khi input không hợp lệ; không lệ thuộc riêng Escape.
- [ ] Lưu và Hủy cho kết quả khác nhau; đặt lại `returnValue` và bản nháp trước từng lượt.
- [ ] Listener được đăng ký một lần; guard không cho ghi đè phiên khi `close` cũ chưa xử lý.
- [ ] Cập nhật DOM xong mới quyết định trả focus; không giành lại điểm ngoài đã hợp lệ.
- [ ] Đã có ca thử nút mở bị gỡ; nếu hỗ trợ vô hiệu hóa/ẩn nút, kiểm tra cả guard của trường hợp mở rộng đó.
- [ ] Tên nhập được xuất như văn bản, không phân tích HTML; không báo dữ liệu đã lưu bền vững trong demo chỉ đổi DOM.
- [ ] Thử bàn phím, zoom và màn hình hẹp; tên dialog, thứ tự đọc và trạng thái kết quả được kiểm tra bằng công nghệ hỗ trợ mục tiêu.
- [ ] Báo cáo tách kiểm tra cú pháp/DOM mô phỏng khỏi thử trình duyệt và công nghệ hỗ trợ thật, ghi rõ phần chưa thử.

## 8. Ghi nhớ

Dialog native giải quyết nhiều cơ chế mà một lớp phủ CSS không có, nhưng ứng dụng vẫn phải quyết định tên truy cập, điểm bắt đầu, ý nghĩa lưu/hủy và nơi tiếp tục. Hãy dùng `showModal()` cho modal, đóng qua API hoặc form đúng cách, đặt lại kết quả mỗi lần mở và kiểm thử cả tình huống giao diện thay đổi trong lúc đóng.

Đích đến không phải chỉ là “hộp đã biến mất”, mà là người dùng vẫn biết mình đang ở đâu và làm tiếp được việc của họ.

## Tài liệu tham khảo

- [WHATWG HTML Standard — The dialog element](https://html.spec.whatwg.org/multipage/interactive-elements.html#the-dialog-element): Tra vòng đời native, thuộc tính open, thuật toán mở modal, đóng và lịch sự kiện.
- [W3C WAI-ARIA APG — Dialog (Modal) Pattern](https://www.w3.org/WAI/ARIA/apg/patterns/dialog-modal/): Tra cách chọn điểm focus ban đầu, tên/mô tả, đường thoát và điểm tiếp tục theo tác vụ.
- [MDN — Phần tử dialog](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/dialog): Tra cách dùng phần tử, form method dialog và các cơ chế đóng; kiểm tra hỗ trợ khi mở rộng ngoài demo.
- [MDN — HTMLDialogElement.returnValue](https://developer.mozilla.org/en-US/docs/Web/API/HTMLDialogElement/returnValue): Tra chuỗi kết quả và quan hệ với nút submit trong form dialog.
- [MDN — Sự kiện cancel](https://developer.mozilla.org/en-US/docs/Web/API/HTMLDialogElement/cancel_event): Tra yêu cầu đóng, khả năng hủy sự kiện theo cách kích hoạt và việc giữ đường thoát cho người dùng.
- [MDN — HTMLElement.focus()](https://developer.mozilla.org/en-US/docs/Web/API/HTMLElement/focus): Tra đặt focus bằng chương trình và tùy chọn preventScroll; đối chiếu với kiểm thử thực tế.
