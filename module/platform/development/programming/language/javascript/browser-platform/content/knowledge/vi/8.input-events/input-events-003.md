# Thiết kế phím tắt và tránh xung đột với trình duyệt

> **Trọng tâm bài học:** Thiết kế phím tắt như một đường gọi lệnh có phạm vi, không phải bộ nhận bàn phím toàn trang. **Nguyên tắc cốt lõi:** Chỉ nhận và hủy một lượt phím khi đúng chủ sở hữu, đúng chính sách và có hành động hợp lệ; mọi trường hợp khác phải nhường nguyên trạng cho người dùng.

## Mục tiêu học tập

- Xác định phần tử giữ focus và chủ sở hữu được phép nhận một lệnh.
- Phân biệt ý nghĩa `key`, vị trí `code` và modifier để khớp đúng chính sách.
- Xử lý các nhánh composition, repeat, phần tử con và no-op mà không hủy nhầm.
- Thiết kế phím ký tự có cách tắt cùng đường thao tác bằng nút native.
- Kiểm chứng riêng số lần hủy mặc định và số lần thay đổi trạng thái.
- Thu hồi listener và giữ đường focus hợp lệ khi thành phần kết thúc.

## Bối cảnh và kiến thức nền

Một trang học có nút “Bài trước”, “Bài tiếp” và ô ghi chú. Thêm hai phím P/N có vẻ chỉ cần một listener `keydown` ở `document`. Nhưng nếu người học đang viết từ “Promise” trong ghi chú, listener đó có thể chuyển bài ngay khi họ nhập P. Nếu handler còn hủy mọi lần nhấn phím, Tab, thao tác nhập và các chức năng quen thuộc khác cũng bị ảnh hưởng.

Bài toán không chỉ là nhận ra một tổ hợp. Một phím tắt tốt phải có **phạm vi được phép hoạt động**, **điều kiện không xử lý**, **đường thao tác thay thế** và **điểm kết thúc**. Ta sẽ thiết kế một trình đọc thử chỉ dùng dữ liệu local: người dùng chủ động bật phím tắt, đưa focus vào vùng lệnh, rồi dùng N/P để chuyển giữa ba bài. Không nghe bàn phím toàn trang, không lưu ký tự đang gõ, không gọi mạng và không giành các tổ hợp của trình duyệt.

Kiến thức cần có là listener, `event.target`, `preventDefault()` và một ít DOM. Đây là bài thiết kế chính sách ứng dụng; không phải bảng liệt kê mọi phím trên mọi hệ điều hành.

## 1. Phím tắt là đường đi thêm, không phải giao diện duy nhất

Bắt đầu bằng hành động nghiệp vụ: chuyển sang bài kế tiếp. Người dùng phải thực hiện được hành động đó bằng nút HTML thông thường trước khi có N. Ta dùng cùng một hàm lệnh cho hai đường vào, thay vì viết hai bản logic rồi để chúng lệch nhau.

```text
Nút “Bài tiếp” ── kiểm tra điều kiện ──┐
                                     ├── lệnh next ── đổi index ── render
Phím N ── kiểm tra quyền xử lý phím ──┘
```

Phím tắt không thay thế điều hướng focus bằng Tab hoặc cách kích hoạt một nút native. Một nút `<button type="button">` vẫn là nút: không gắn thêm `keydown` để tự làm lại Enter/Space khi đã dùng hành vi kích hoạt native. Gắn cả click và một bộ xử lý phím kích hoạt riêng có thể làm cùng một ý định chạy hai lần.

Ở cấp thiết kế, ghi rõ ba câu hỏi:

| Câu hỏi | Chính sách của ví dụ |
| --- | --- |
| Lệnh nào được gọi? | `next` hoặc `previous`, không có lệnh xóa hay gửi dữ liệu |
| Focus ở đâu thì nhận? | Chính phần tử vùng lệnh; không phải một phần tử con của nó |
| Nếu không dùng được phím? | Dùng nút “Bài trước”, “Bài tiếp”, có nhãn rõ ràng |

Một widget phức hợp như tabs, menu hay grid có mô hình bàn phím riêng. Đừng lấy ví dụ này rồi áp N/P lên mọi widget. APG mô tả việc chọn thao tác và quy ước theo từng loại thành phần; thêm ARIA không tự sinh các hành vi bàn phím còn thiếu. [W3C APG: Developing a Keyboard Interface](https://www.w3.org/WAI/ARIA/apg/practices/keyboard-interface/)

## 2. Chọn phạm vi trước khi chọn tổ hợp

### 2.1. Ba tầng quyền sở hữu

Có thể hình dung phạm vi từ hẹp đến rộng:

1. **Một điều khiển có focus:** chỉ listener của điều khiển nhận lệnh dành riêng cho nó.
2. **Một thành phần chứa nhiều điều khiển:** cần quy tắc ưu tiên giữa vùng chứa và các phần tử con.
3. **Toàn ứng dụng:** có thể va vào nhiều vùng nhập, dialog, widget, công cụ hỗ trợ và chức năng bên ngoài trang.

Tầng rộng hơn không tự tốt hơn. Với ba bài học và hai nút, không có lý do bắt N/P ở `document`. Chọn phạm vi nhỏ khiến các trường hợp “không xử lý” trở nên dễ kiểm chứng.

Ví dụ của bài lắng nghe `keydown` trên một `section` có tên truy cập và `tabindex="0"`. Sự kiện từ nút hoặc input bên trong có thể bubble qua section, nhưng handler trả về ngay nếu `event.target !== section`. Nó còn kiểm tra `document.activeElement === section` để xác nhận vùng lệnh đang thực sự giữ focus. Đây là chủ ý của ứng dụng, không phải một quy tắc bắt buộc cho mọi component.

```js
function ownsFocusedSurface(event, surface) {
  return event.target === surface &&
    surface.ownerDocument.activeElement === surface;
}
```

Điều kiện target ở đây **không dùng `contains()`**. `contains()` sẽ chấp nhận cả ô ghi chú con, trong khi hợp đồng của ví dụ chỉ chấp nhận chính bề mặt vùng lệnh.

### 2.2. Giữ chỗ cho thành phần lồng nhau

Nếu phát triển thành bảng có trình soạn thảo, combobox hoặc widget con, có hai lựa chọn là thu hẹp như ví dụ hoặc thiết kế cơ chế phân phối rõ ràng. Không chỉ thêm một selector `input, textarea` rồi kết luận đã biết mọi nơi có thể nhập liệu.

`contenteditable` có thể được kế thừa. `HTMLElement.isContentEditable` phản ánh việc phần tử có thể chỉnh sửa; chỉ kiểm tra thuộc tính `contenteditable` ngay trên target có thể bỏ sót con nằm trong vùng chỉnh sửa. Editor tùy biến, shadow tree hoặc widget dùng phím điều hướng còn cần một hợp đồng riêng. [MDN: HTMLElement.isContentEditable](https://developer.mozilla.org/en-US/docs/Web/API/HTMLElement/isContentEditable)

Trong phạm vi demo, không cần xây bộ nhận diện editor tổng quát: **không nhận phím từ bất kỳ phần tử con nào**. Hạn chế này dễ giải thích hơn một bộ lọc trông tổng quát nhưng thiếu trường hợp.

### 2.3. Đừng dùng capture để giành quyền

Một listener capture ở tài liệu chạy trước nhiều listener con. Điều đó không phải cơ sở để nó quyết định thay cho mọi widget. Khi thành phần con hủy mặc định, listener bubble ở vùng cha có thể dùng `event.defaultPrevented` như một tín hiệu phối hợp để bỏ qua. Cờ này chỉ nói yêu cầu hủy đã xảy ra, không phải khóa độc quyền lệnh hay bằng chứng nghiệp vụ đã thành công. [MDN: Event.defaultPrevented](https://developer.mozilla.org/en-US/docs/Web/API/Event/defaultPrevented)

Không có cờ hủy cũng không có nghĩa vùng cha được làm mọi việc. Nó vẫn phải kiểm tra focus, phạm vi và chính sách của mình. Demo không gọi `stopPropagation()` để che sự kiện khỏi các bộ quan sát khác; tránh việc tạo một vùng “không thấy bàn phím” khó tích hợp.

## 3. Đọc đúng phím, modifier, lặp và nhập liệu

### 3.1. Ý nghĩa phím khác vị trí phím

`KeyboardEvent.key` là giá trị theo ngữ nghĩa bàn phím, có ảnh hưởng của bố cục và phím bổ trợ. Chữ thường/chữ hoa có thể khác nhau; `" "` là giá trị của Space, không phải chuỗi `"Space"`. Với N/P theo chữ người dùng đọc, bài dùng `key`. [MDN: KeyboardEvent.key](https://developer.mozilla.org/en-US/docs/Web/API/KeyboardEvent/key)

`code` mô tả vị trí phím theo cách nền tảng định danh, không phải ký tự được in hay được nhập theo layout hiện hành. Nếu sản phẩm thật cần vị trí vật lý, phải mô tả rõ yêu cầu đó và cách hiển thị hướng dẫn. Không đổi mọi shortcut sang `code` chỉ để “khỏi cần quan tâm ngôn ngữ”. [MDN: KeyboardEvent.code](https://developer.mozilla.org/en-US/docs/Web/API/KeyboardEvent/code)

Trong demo, `n` và `N` cùng ánh xạ sang lệnh next, nhưng mọi modifier Shift/Ctrl/Alt/Meta đang bật đều làm handler bỏ qua. Vì thế Caps Lock có thể tạo N mà vẫn hợp lệ, còn Shift+N bị bỏ qua theo chính sách đã công bố. Đây là lựa chọn cố ý để không lặng lẽ mở rộng số tổ hợp.

### 3.2. Khớp đúng modifier, không khớp “gần đúng”

Kiểm tra chỉ `event.key === "n"` sẽ nhận cả nhiều tổ hợp mà ứng dụng không dự định sở hữu. Với một tổ hợp có modifier trong sản phẩm khác, phải kiểm tra cả modifier yêu cầu lẫn modifier không được phép có. Đừng coi Ctrl và Meta luôn có thể thay nhau mà không xét nền tảng và cách người dùng hiểu nhãn.

AltGraph cũng cần được cân nhắc ở các bộ gõ/layout có dùng nó. Mẫu không chọn Ctrl+Alt làm lối tắt; nó bỏ qua các modifier và kiểm tra thêm `getModifierState("AltGraph")`. Cách biểu diễn trạng thái modifier có khác biệt theo nền tảng, nên một phép thử trên một máy không chứng minh mọi layout đều giống nhau. [MDN: KeyboardEvent.getModifierState()](https://developer.mozilla.org/en-US/docs/Web/API/KeyboardEvent/getModifierState)

### 3.3. Một lần nhấn không đồng nghĩa mọi keydown đều là lần mới

Giữ phím có thể tạo các `keydown` tiếp theo với `repeat === true`. Chuyển liên tục có thể là đúng với một bộ điều khiển nào đó, nhưng với demo ba bài ta muốn mỗi lần nhấn thực sự chỉ chuyển một bước. Handler bỏ qua các lần repeat, không thêm một timer đoán tốc độ gõ. [MDN: KeyboardEvent.repeat](https://developer.mozilla.org/en-US/docs/Web/API/KeyboardEvent/repeat)

Bỏ qua repeat không biến shortcut thành “chỉ dùng một lần trong đời view”. Sau khi thả và nhấn lại, lượt mới vẫn được xử lý nếu các điều kiện khác đúng.

### 3.4. Không biến tổ hợp đang nhập thành lệnh

`isComposing` cho biết event ở trong phiên composition được nền tảng báo cáo. Demo trả về khi cờ này bật. Nó cũng có nhánh tương thích `keyCode === 229` chỉ để tránh xử lý một số event IME ở ranh giới composition mà MDN mô tả; không dùng `keyCode` để định danh N/P hoặc xây bảng phím mới. Thuộc tính legacy này không phải một bộ phát hiện IME hoàn hảo cho mọi môi trường. [MDN: keydown và IME](https://developer.mozilla.org/en-US/docs/Web/API/Element/keydown_event#keydown_events_with_ime)

Điều kiện focus hẹp vẫn là hàng rào chính. Ô ghi chú của ví dụ không bị đọc `key` bởi bộ shortcut. Không lắp một logger toàn tài liệu để “chắc chắn đã bắt mọi phím”.

## 4. Chỉ hủy mặc định sau khi đã nhận trách nhiệm

Một đường xử lý phù hợp cho demo là:

```mermaid
flowchart TD
    A["keydown tới vùng lệnh"] --> B{"View còn sống và phím tắt đã bật?"}
    B -->|Không| X["Trả về, không hủy và không đổi bài"]
    B -->|Có| C{"target và activeElement đều là chính bề mặt?"}
    C -->|Không| X
    C -->|Có| D{"Chưa bị hủy, không IME, repeat hay modifier?"}
    D -->|Không| X
    D -->|Có| E["Ánh xạ key sang next hoặc previous"]
    E --> F{"Có lệnh, có đích trong phạm vi và cancelable?"}
    F -->|Không| X
    F -->|Có| G["Gọi preventDefault đồng bộ"]
    G --> H{"Cờ defaultPrevented đã được đặt?"}
    H -->|Không| X
    H -->|Có| I["Gọi run dùng chung với nút native"]
    I --> R{"run còn sống và có đích hợp lệ?"}
    R -->|Không| X
    R -->|Có| J["Đổi index, tăng moves và render trạng thái"]
    K["Nút Bài trước hoặc Bài tiếp"] --> I
```

Các nhánh không khớp kết thúc mà không hủy, không tăng bộ đếm và không sửa lựa chọn. Đặc biệt, nhánh đang ở bài cuối không hủy N chỉ để tỏ ra đã nhận phím. Nó không có bước chuyển hợp lệ.

`preventDefault()` không bảo đảm trang được quyền chặn mọi hành vi. Nó có hiệu lực theo hợp đồng của event, bao gồm khả năng hủy và ngữ cảnh listener; listener passive không được dùng để yêu cầu hủy. Mẫu đăng ký `passive: false`, kiểm tra `cancelable`, gọi hủy ngay trong callback rồi mới gọi hàm lệnh đồng bộ. [MDN: Event.preventDefault()](https://developer.mozilla.org/en-US/docs/Web/API/Event/preventDefault)

Không đặt `await` trước quyết định hủy. Nếu lệnh sản phẩm cần đọc API, hãy nhận trách nhiệm đồng bộ rồi khởi động tác vụ với trạng thái chờ, xử lý lỗi và vòng đời riêng. Boolean `defaultPrevented` sau callback không chứng minh dữ liệu đã tải xong.

Trình duyệt hoặc hệ điều hành có thể không giao một tổ hợp cho trang. Một số hành vi không thuộc quyền nội dung để thay thế. Khi không có event đến, cách sửa không phải thêm capture hay liên tục phát event giả; hãy giữ nút thay thế và chọn thiết kế ít xung đột hơn. UI Events mô tả mô hình sự kiện bàn phím, không cấp cho trang quyền sở hữu toàn bộ bàn phím hệ thống. [W3C UI Events: keydown](https://www.w3.org/TR/uievents/#event-type-keydown)

## 5. Ví dụ hoàn chỉnh: trình đọc thử có vùng lệnh chủ động

Tạo một file `shortcut-demo.html`, chép toàn bộ mã sau và mở trong trình duyệt hiện đại có `AbortController`. Có thể phục vụ qua máy chủ phát triển hiện có của bạn. Ví dụ không phụ thuộc thư viện, không dùng storage và không gửi dữ liệu ra ngoài; tải lại trang sẽ đặt lại ba bài và mọi bộ đếm.

Chính sách thử nghiệm:

- Ban đầu phím tắt tắt, bài hiện tại là DOM, số lần chuyển bằng lệnh là 0.
- Các nút luôn cung cấp đường chuyển bài. Tại biên, lệnh chuyển ra ngoài là no-op.
- N/P chỉ có tác dụng khi đã bật và chính vùng lệnh giữ focus.
- Tab và Shift+Tab vẫn là đường đi vào/ra. Không có focus trap.
- Ghi chú là vùng nhập riêng. Bộ shortcut không đọc nội dung hay ghi lại phím ở đó.
- “Kết thúc ví dụ” thu hồi listener; nó không xóa ghi chú đã nhập trên trang.

### Hợp đồng đầu vào và kết quả

Dữ kiện của bản gốc là mảng `["DOM", "Sự kiện", "Biểu mẫu"]`, `index = 0`, `moves = 0`, `disposed = false` và checkbox chưa bật. Sản phẩm đầu ra là một trang tự chứa: tên bài, vị trí, số lần chuyển, hướng dẫn và trạng thái đều bằng văn bản. Không có tác vụ lưu hoặc tải cần chờ để xác nhận thành công.

| Đầu vào độc lập từ trạng thái ban đầu | Kết quả lệnh | Quyết định với lượt phím |
| --- | --- | --- |
| Bấm nút Bài tiếp khi shortcut tắt | `index = 1`, `moves = 1`, tên Sự kiện | Không có handler shortcut tham gia vào click |
| Đã bật, chính vùng lệnh có focus, nhấn N không modifier | `index = 1`, `moves = 1` | Hủy keydown hợp lệ rồi gọi lệnh |
| Đã bật, chính vùng lệnh có focus, nhấn P tại bài DOM | `index = 0`, `moves = 0` | Không hủy vì không có đích trước đó |
| Đã bật nhưng focus ở ô ghi chú con | Giữ `index = 0`, `moves = 0` | Trả về trước khi đọc key; không đọc văn bản |

Ba quyết định thiết kế sẽ được đối chiếu sau mã: **nút và phím gọi cùng lệnh** để giữ một quy tắc chuyển bài; **chỉ nhận focus trên chính bề mặt và mặc định tắt** để người dùng kiểm soát phím ký tự; **controller theo tuổi thọ cùng đường đưa focus ra ngoài** để kết thúc không để lại hành vi mồ côi. Các mục 5.1–5.4 kiểm tra thêm modifier, nhấn giữ, Tab và lý do không ghi lịch sử bàn phím.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Phím tắt có phạm vi</title>
  <style>
    body {
      font: 1rem/1.6 system-ui, sans-serif;
      max-width: 52rem;
      margin: 2rem auto;
      padding: 0 1rem;
      color: #17243a;
      background: #fff;
    }
    button, input { font: inherit; }
    button { padding: .4rem .7rem; margin: .2rem; }
    input[type="text"] { width: min(100%, 30rem); }
    section { border: 2px solid #66758a; padding: 1rem; }
    :focus-visible { outline: 3px solid #8b3d00; outline-offset: 4px; }
    #surface:focus { border-color: #174bb8; }
    #status { min-height: 3em; }
  </style>
</head>
<body>
  <main>
    <h1>Trình đọc thử</h1>
    <div id="demo">
      <p>
        <label>
          <input id="enable" type="checkbox">
          Bật N/P trong vùng lệnh
        </label>
      </p>
      <p>
        <button id="focusSurface" type="button">Đưa focus vào vùng lệnh</button>
        <button id="finish" type="button">Kết thúc ví dụ</button>
      </p>

      <section id="surface" tabindex="0"
        aria-labelledby="surfaceTitle" aria-describedby="help">
        <h2 id="surfaceTitle">Vùng lệnh của trình đọc</h2>
        <p id="help"></p>
        <p>Bài hiện tại: <strong id="current"></strong></p>
        <p id="position"></p>
        <p>
          <button id="previous" type="button">Bài trước</button>
          <button id="next" type="button">Bài tiếp</button>
        </p>
        <p>
          <label for="note">Ghi chú thử, không được lưu:</label><br>
          <input id="note" type="text" autocomplete="off">
        </p>
      </section>
      <p id="status" role="status"></p>
    </div>
    <h2 id="afterTitle">Sau ví dụ</h2>
    <p><a id="afterLink" href="#afterTitle">Tiếp tục bằng điều hướng thông thường</a></p>
  </main>
  <script>
    (() => {
      const demo = document.querySelector("#demo");
      const surface = document.querySelector("#surface");
      const enable = document.querySelector("#enable");
      const focusButton = document.querySelector("#focusSurface");
      const finishButton = document.querySelector("#finish");
      const previousButton = document.querySelector("#previous");
      const nextButton = document.querySelector("#next");
      const current = document.querySelector("#current");
      const position = document.querySelector("#position");
      const help = document.querySelector("#help");
      const status = document.querySelector("#status");
      const afterLink = document.querySelector("#afterLink");
      const lessons = ["DOM", "Sự kiện", "Biểu mẫu"];
      const lifetime = new AbortController();
      let index = 0;
      let moves = 0;
      let disposed = false;

      function listen(target, type, callback, options = {}) {
        target.addEventListener(type, callback, {
          ...options,
          signal: lifetime.signal
        });
      }

      function destination(command) {
        const delta = command === "next" ? 1 :
          command === "previous" ? -1 : 0;
        if (delta === 0) return null;
        const candidate = index + delta;
        return candidate >= 0 && candidate < lessons.length ? candidate : null;
      }

      function render() {
        current.textContent = lessons[index];
        position.textContent = `Bài ${index + 1}/${lessons.length}; số lần chuyển: ${moves}.`;
      }

      function syncHelp() {
        help.textContent = enable.checked
          ? "N: bài tiếp; P: bài trước. Chỉ khi chính vùng này có focus. " +
            "Không giữ modifier. Tab để đi tiếp; ô ghi chú không dùng phím tắt."
          : "Phím tắt đang tắt. Các nút Bài trước/Bài tiếp vẫn dùng được.";
      }

      function run(command) {
        if (disposed) return false;
        const nextIndex = destination(command);
        if (nextIndex === null) return false;
        index = nextIndex;
        moves += 1;
        render();
        status.textContent = `Đã chuyển đến bài ${index + 1}: ${lessons[index]}.`;
        return true;
      }

      function commandFromKey(event) {
        if (event.key === "n" || event.key === "N") return "next";
        if (event.key === "p" || event.key === "P") return "previous";
        return null;
      }

      function onShortcut(event) {
        if (disposed || !enable.checked) return;
        if (event.target !== surface || document.activeElement !== surface) return;
        if (event.defaultPrevented) return;
        // 229 chỉ là ngoại lệ tương thích IME, không dùng để nhận diện N/P.
        if (event.isComposing || event.keyCode === 229 || event.repeat) return;
        if (event.ctrlKey || event.metaKey || event.altKey || event.shiftKey) return;
        if (event.getModifierState("AltGraph")) return;

        const command = commandFromKey(event);
        if (!command || destination(command) === null || !event.cancelable) return;
        event.preventDefault();
        if (!event.defaultPrevented) return;
        run(command);
      }

      function dispose() {
        if (disposed) return;
        disposed = true;
        lifetime.abort();
        if (demo.contains(document.activeElement)) afterLink.focus();
        enable.checked = false;
        enable.disabled = true;
        for (const button of [focusButton, finishButton, previousButton, nextButton]) {
          button.disabled = true;
        }
        surface.removeAttribute("tabindex");
        help.textContent = "Ví dụ đã kết thúc. Tải lại trang để có phiên thử mới.";
        status.textContent = "Đã gỡ listener, giữ bài hiện tại và ghi chú trên trang.";
      }

      listen(previousButton, "click", () => run("previous"));
      listen(nextButton, "click", () => run("next"));
      listen(enable, "change", () => {
        syncHelp();
        status.textContent = enable.checked
          ? "Đã bật. Dùng nút Đưa focus vào vùng lệnh hoặc Tab tới vùng đó."
          : "Đã tắt N/P; nút chuyển bài vẫn hoạt động.";
      });
      listen(focusButton, "click", () => surface.focus());
      listen(finishButton, "click", dispose);
      listen(surface, "keydown", onShortcut, { passive: false });
      render();
      syncHelp();
      status.textContent = "Bắt đầu ở DOM. Phím tắt đang tắt.";
    })();
  </script>
</body>
</html>
```

### 5.1. Thử đúng đường vào

Tải lại trang cho mỗi ca nếu cần trạng thái ban đầu độc lập:

| Ca | Cách làm | Đầu ra phải quan sát |
| --- | --- | --- |
| Nút native | Khi phím tắt tắt, bấm Bài tiếp một lần | Sự kiện, vị trí 2/3, số lần chuyển 1 |
| Chưa bật | Đưa focus vào vùng lệnh rồi nhấn N | Vẫn DOM, số lần chuyển 0 |
| Focus hợp lệ | Bật rồi đưa focus vào vùng lệnh, nhấn N | Sự kiện, số lần chuyển 1 |
| Tại biên | Từ DOM nhấn P trong vùng lệnh khi đã bật | Không đổi bài, không tăng số lần chuyển |
| Nội dung con | Focus ô ghi chú, nhập văn bản thử có N/P | Không chuyển bài; bộ phím tắt không đọc hay lưu văn bản |
| Modifier | Vùng lệnh có focus, nhấn Shift+N | Không chuyển theo chính sách của demo |
| Lặp | Giữ N khi từ DOM | Chỉ lần keydown đầu hợp lệ chuyển; các repeat không chuyển tiếp |
| Đi ra | Dùng Tab hoặc Shift+Tab từ vùng lệnh | Đi focus theo thứ tự tài liệu, không bị giữ lại |
| Kết thúc | Bấm Kết thúc ví dụ | Listener được thu hồi, nút demo vô hiệu hóa; có đường focus sang phần sau |

Không kiểm thử một tổ hợp dành cho chức năng quan trọng của trình duyệt bằng cách cố gắng chiếm nó. Demo không định nghĩa tổ hợp như vậy. Khi người dùng chủ động dùng tính năng trình duyệt, không có yêu cầu nào trong bài buộc nó phải chuyển bài.

### 5.2. Vì sao không tự focus sau khi bật?

Checkbox chỉ thay đổi chính sách, không bí mật chuyển người dùng sang một nơi khác. Nút “Đưa focus vào vùng lệnh” thể hiện ý định di chuyển focus rõ ràng. Đường Tab cũng tồn tại. Nội dung help được nối với vùng bằng `aria-describedby`, nên người dùng có thể biết luật ngay tại nơi áp dụng.

Vùng lệnh không có `role="application"`, không giả làm listbox và không tự nhận các phím mũi tên. Nó là một vùng có tên, có thể nhận focus, với hai lệnh bổ sung và các nút native bên trong. Nếu xây một listbox thật, hãy làm theo hợp đồng bàn phím của listbox thay vì đổi role của section này cho có vẻ “đầy đủ”.

### 5.3. Vì sao nút ở biên không bị disable?

Demo giữ hai nút chuyển bài trong thứ tự focus suốt phiên; lệnh ra ngoài phạm vi là no-op. Người học luôn nhìn được vị trí `1/3` hoặc `3/3`. Đây là một lựa chọn trải nghiệm để bài không phải xử lý việc vô hiệu hóa chính nút đang được focus sau mỗi bước. Nếu sản phẩm chọn disabled ở biên, cần kiểm tra lại cách thông báo trạng thái và đường focus, không chỉ đổi một thuộc tính rồi xem là xong.

### 5.4. Vì sao không ghi log mọi event?

Đầu ra của bài chỉ có tên bài và số lần lệnh thực sự đổi lựa chọn. Nó không cần chuỗi ký tự người dùng gõ, danh sách modifier qua thời gian hay tham chiếu Event giữ trong bộ nhớ. Phần ghi chú được để nguyên cho trình duyệt quản lý; không có listener `input`, `beforeinput` hoặc bàn phím nào được gắn riêng lên nó.

## 6. Tránh xung đột còn là một quyết định sản phẩm

### 6.1. Không có danh sách tổ hợp “an toàn ở mọi nơi”

Một tổ hợp có thể quen trên máy người phát triển nhưng có vai trò khác trên hệ điều hành, trình duyệt, layout hoặc công cụ hỗ trợ của người dùng. Vì vậy, “đã thử trên máy tôi” không phải tuyên bố tương thích chung. Với tính năng ít dùng, chỉ giữ nút có thể tốt hơn thêm một shortcut khó nhớ.

Khi cần mở rộng, lập sổ lệnh của chính sản phẩm: tên lệnh, phạm vi, tổ hợp, cách tắt/đổi, điều kiện không nhận và chủ sở hữu khi nhiều vùng cùng sống. Đừng chia sẻ một listener toàn cục bằng cách để mỗi view tự thêm nhánh rồi không biết ai gỡ.

Các lựa chọn thực tế của bài là: N/P mặc định tắt, chỉ chạy trong focus hẹp và không có modifier. Không coi đó là lời khuyên áp dụng N/P cho mọi sản phẩm. Hãy thử với môi trường người dùng thực tế và sẵn sàng bỏ shortcut khi chi phí xung đột lớn hơn lợi ích.

### 6.2. Phím ký tự đơn cần một đường kiểm soát

WCAG 2.1.4 nói về shortcut chỉ dùng ký tự in được như chữ, số, dấu câu hoặc ký hiệu. Các hướng đáp ứng gồm khả năng tắt, đổi sang tổ hợp có ít nhất một phím không in được, hoặc chỉ kích hoạt khi thành phần tương ứng có focus. Đây không chỉ là chuyện người gõ nhanh; nhận dạng giọng nói cũng có thể vô tình tạo chuỗi ký tự giống lệnh. [W3C: Understanding Character Key Shortcuts](https://www.w3.org/WAI/WCAG22/Understanding/character-key-shortcuts.html)

Demo dùng cả lựa chọn tắt và focus hẹp. Checkbox không làm thay đổi các nút. Nếu xây chức năng đổi phím, phải đồng bộ cả matcher, nhãn hướng dẫn và dữ liệu mô tả, đồng thời từ chối cấu hình trùng trong cùng phạm vi. Không “tự học” tổ hợp bằng cách thu mọi phím người dùng gõ trên trang.

### 6.3. Metadata không tự cài shortcut

`aria-keyshortcuts` mô tả tổ hợp đã được ứng dụng triển khai để kích hoạt hoặc đưa focus tới một phần tử; nó không tự đăng ký listener. Nhãn phải phản ánh tổ hợp và trạng thái thật, không phải kế hoạch chưa cài. Giá trị modifier có cú pháp riêng; dấu `+` trong một tổ hợp không thể tùy ý thay bằng văn bản trình bày đẹp. [WAI-ARIA 1.2: aria-keyshortcuts](https://www.w3.org/TR/wai-aria-1.2/#aria-keyshortcuts)

Bản demo dùng văn bản hướng dẫn ngay ở vùng lệnh và không thêm `aria-keyshortcuts` vào hai nút. Lý do là N/P của nó phụ thuộc **focus trên vùng**, không phải một phím tắt thường trực để kích hoạt nút từ mọi nơi. Nếu sản phẩm dùng thuộc tính này, hãy đối chiếu đúng ý nghĩa, đích và điều kiện áp dụng thay vì rải cùng một metadata lên nhiều phần tử.

`accesskey` cũng không phải giải pháp chung để né xung đột. Cách kích hoạt phụ thuộc môi trường, có thể chồng với tổ hợp hệ thống, trình duyệt hoặc công cụ hỗ trợ, và một số ký tự không tiện trên các bàn phím khác nhau. [MDN: accesskey](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Global_attributes/accesskey)

## 7. Vòng đời, nhiều view và công việc đến muộn

Bản mẫu chỉ có một phiên trong đời trang. `AbortController` gắn các listener cùng chủ sở hữu; khi kết thúc, `abort()` thu hồi chúng. Nó không xóa DOM hay tự phục hồi một phiên mới. Tải lại trang tạo controller mới trong ví dụ. [MDN: addEventListener và signal](https://developer.mozilla.org/en-US/docs/Web/API/EventTarget/addEventListener#signal)

Trong ứng dụng một trang, nên đặt đoạn khởi tạo trong hàm mount nhận root cụ thể và trả về hàm dispose. Router gọi dispose khi view kết thúc. Mỗi root có state, preference và controller riêng; một vùng không được bắt phím cho vùng còn lại chỉ vì cùng có class CSS.

Nếu lệnh next phải lấy nội dung qua Fetch, có ba câu hỏi riêng:

- Có cho nhận thêm lệnh trong lúc đang tải không? Khóa, thay lượt hay xếp hàng phải có chính sách.
- Khi đổi view hoặc hủy, kết quả cũ còn được phép render không? Cần kiểm tra lượt/phiên sau khi chờ.
- Nếu lỗi, bài hiện tại và focus được giữ thế nào để người dùng tiếp tục bằng nút?

Không đưa mạng vào demo này để tránh đánh tráo mục tiêu. Hàm `run()` đồng bộ làm rõ việc chuyển trạng thái; thành công của shortcut chỉ nghĩa lệnh local đã được nhận theo chính sách. Việc tải, lưu hoặc gửi thông tin thực tế cần hợp đồng riêng và tuyệt đối không được suy ra từ một lần hủy keydown.

Một thành phần có dialog riêng còn phải quyết định ai sở hữu Escape và khi nào các phím của nền tạm ngừng. Không thêm một listener document khác để “đóng cho chắc”. Thiết kế các lớp tương tác và kiểm tra luồng focus trước khi chọn mức lắng nghe.

## 8. Kiểm thử đúng kết luận muốn đưa ra

### 8.1. Tách matcher khỏi DOM

`commandFromKey()` chỉ nhận một record có `key` rồi trả tên lệnh hoặc null. Có thể kiểm tra bằng dữ kiện giả, không cần một bàn phím thật:

```js
function commandFromKey(event) {
  if (event.key === "n" || event.key === "N") return "next";
  if (event.key === "p" || event.key === "P") return "previous";
  return null;
}

console.assert(commandFromKey({ key: "n" }) === "next");
console.assert(commandFromKey({ key: "P" }) === "previous");
console.assert(commandFromKey({ key: "Enter" }) === null);
```

Những assert này chỉ kiểm tra hàm ánh xạ, chưa kiểm tra modifier, focus, quyền nhận hoặc chức năng trình duyệt. Một test n đúng không chứng minh Ctrl+N không bị nhận; điều kiện đó nằm ở handler khác.

### 8.2. Kiểm tra chính sách với record độc lập

Có thể gọi handler trong một harness có DOM giả, hoặc tách hàm quyết định nhận thành hàm thuần. Các ca cần dữ kiện tường minh: target nào, activeElement nào, enabled/disposed, vị trí bài, cancelable, defaultPrevented, modifiers, composition và repeat. Mỗi ca bắt đầu từ state mới; không để lần chuyển bài trước làm ca “tại biên” đổi ý nghĩa.

Cần quan sát cả hai mặt: lệnh đã chạy bao nhiêu lần **và** `preventDefault()` được gọi bao nhiêu lần. Nếu một ca bị bỏ qua không chuyển bài nhưng vẫn hủy, test chỉ nhìn index sẽ bỏ sót lỗi.

### 8.3. Kiểm tra tích hợp bằng bàn phím và công cụ hỗ trợ

Sau kiểm thử logic, chạy trang thật để kiểm chứng những điều harness không tái tạo: thứ tự Tab, focus nhìn thấy, việc click có đưa focus tới nơi bạn nghĩ không, thông báo của nhãn, IME và cách tương tác với công cụ hỗ trợ đang dùng. Kiểm tra ít nhất cấu hình sản phẩm hỗ trợ, không chỉ layout mặc định của tác giả.

`dispatchEvent(new KeyboardEvent(...))` chỉ kiểm tra một số đường của listener; nó không chứng minh một tổ hợp vật lý sẽ được hệ thống giao cho trang hoặc có đầy đủ hành vi nhập/kích hoạt native. Ghi rõ phạm vi của kết quả thử, thay vì dùng nhãn “PASS bàn phím” chung cho mọi tầng.

Khi báo lỗi, ghi hành động mong muốn, vùng focus, các bước tái hiện với văn bản giả, môi trường và đầu ra quan sát được. Không đính kèm nội dung riêng tư người dùng đã nhập chỉ để chẩn đoán một xung đột shortcut.

## Lỗi thường gặp và cách sửa

Bảng này nâng các dấu hiệu thành phép chẩn đoán và hướng sửa kiểm chứng được; không thay việc thử focus/IME thật bằng suy đoán.

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Gõ N/P trong ghi chú làm đổi bài | Dùng listener tài liệu hoặc `contains()` nên nhận cả editor con | Kiểm tra `event.target === surface` và activeElement là surface; thử ô ghi chú phải không đổi bài |
| Shift+N bị nhận dù chỉ công bố N | Chỉ khớp key mà bỏ modifier; vô tình nhận tổ hợp khác | Bỏ qua Shift/Ctrl/Alt/Meta và AltGraph theo chính sách; thử Caps Lock riêng với Shift |
| Giữ N chạy qua nhiều bài | Nhận mọi keydown mà không phân biệt repeat | Bỏ qua `event.repeat`; thử lần đầu tăng một, các lượt lặp tăng không |
| N tại bài cuối vẫn bị hủy | Gọi preventDefault trước khi kiểm tra destination; không có hành động nhưng vẫn chiếm phím | Tính đích hợp lệ trước khi hủy, nhánh null trả về; đo cả calls hủy và moves |
| Tab không đi ra khỏi vùng | Handler hủy mọi phím hoặc tự quản lý focus không cần thiết | Chỉ hủy lệnh nhận được; không định nghĩa Tab trong matcher và thử hai chiều Tab/Shift+Tab |
| Nút đúng nhưng phím cập nhật khác | Hai đường vào có hai bản logic nghiệp vụ riêng | Cho cả hai gọi `run()`; cùng trạng thái đầu vào phải ra cùng index/moves |
| Tháo/gắn view làm một lần nhấn chạy nhiều lượt | Mount trùng hoặc nhóm listener cũ còn sống | Mỗi root có một lần mount đang hoạt động và controller riêng; gọi dispose trước khi gắn phiên mới |
| Hướng dẫn không đúng lúc tắt hoặc cấu hình đổi | Preference, matcher và mô tả được sửa độc lập | Cập nhật chính sách cùng nhãn/hướng dẫn; dùng nút native làm đường thay thế và thử trạng thái tắt |

Không sửa bằng cách thêm `stopImmediatePropagation()` vào mọi handler. Thao tác đó có thể che triệu chứng ở listener sau nhưng không xác định ai thực sự sở hữu lệnh, cũng không giải quyết focus hoặc modifier.

## Bài thực hành

### Bài 1. Chứng minh phạm vi không phải vùng chứa

Dùng bản demo mới, bật shortcut. Ca 1 đưa focus vào chính vùng lệnh rồi nhấn N. Ca 2 tải lại, bật lại, đưa focus vào nút Bài tiếp nhưng chỉ nhấn chữ N, không kích hoạt nút bằng Enter/Space. Viết bảng index và số lần chuyển cho hai ca; chỉ ra phép so sánh nào làm kết quả khác nhau. Không thay handler để “cho hai ca cùng chạy”.

### Bài 2. Kiểm tra no-op không hủy

Trong một bộ kiểm thử độc lập, mỗi ca bắt đầu ở DOM/index 0, moves 0, shortcut bật và view còn sống; target/activeElement đều là surface, defaultPrevented false, cancelable true, không composition hoặc AltGraph. Mọi modifier và repeat mặc định false, trừ cờ được nêu trong từng ca P, N, N-repeat và Shift+N. Lập bảng index cuối, số lần gọi hàm hủy và số lần đổi lựa chọn cho bốn ca; đặt lại toàn bộ state trước mỗi ca. Giải thích vì sao một test chỉ đếm lệnh là chưa đủ.

### Bài 3. Thêm lệnh “Về đầu” mà không giành phím hệ thống

Chỉ thêm **nút native** Về đầu vào bản sao demo, cùng hàm lệnh có kiểm tra disposed và no-op nếu đã ở index 0. Không gán tổ hợp mới. Xác định số lần chuyển của một lượt từ Biểu mẫu về DOM, và thử cleanup sau khi thêm nút. Mục đích là chứng minh tính năng vẫn dùng được trước khi tranh luận về shortcut.

### Bài 4. Thiết kế cấu hình sản phẩm

Một ứng dụng có hai trình đọc độc lập và một ô soạn bài. Đề xuất phạm vi/phương án tắt shortcut, cách hiển thị hướng dẫn, điểm gỡ listener và chính sách khi mở dialog. Nêu những điều phải thử trên hệ điều hành/trình duyệt/công cụ hỗ trợ đích. Không đề xuất thu thập toàn bộ phím đã gõ hoặc tuyên bố có tổ hợp chắc chắn không xung đột ở mọi máy.

<details>
<summary>Đáp án gợi ý cho bốn bài thực hành</summary>

### Đáp án bài 1

| Ca độc lập | index cuối | moves cuối | Vì sao |
| --- | --- | --- | --- |
| Focus chính surface, bật rồi nhấn N | 1 | 1 | Cả target và activeElement đều đúng; đích next tồn tại |
| Focus nút Bài tiếp con, chỉ nhấn N | 0 | 0 | keydown có thể bubble nhưng target là nút, không phải surface |

Nút vẫn dùng được bằng cách kích hoạt native của nó. Không thêm handler N cho nút để sửa kết quả ca hai: đầu ra đó chính là điều kiện không nhận theo hợp đồng.

### Đáp án bài 2

Giả sử mỗi record bắt đầu từ index 0/moves 0, checkbox bật, view còn sống, target/activeElement đúng surface, defaultPrevented ban đầu false, không composition/AltGraph và các modifier không nêu đều false:

| Record của ca độc lập | Lần gọi preventDefault | Lần chuyển | index cuối |
| --- | --- | --- | --- |
| P, không repeat, cancelable true | 0 | 0 | 0 |
| N, không repeat, cancelable true | 1 | 1 | 1 |
| N, repeat true, cancelable true | 0 | 0 | 0 |
| N, shiftKey true, cancelable true | 0 | 0 | 0 |

P bị loại vì destination null; repeat và Shift bị loại trước bước hủy. Test chỉ nhìn index không thấy lỗi “không chạy lệnh nhưng vẫn hủy”, vì vậy phải giữ cả hai phép đo. Không phát một chuỗi bốn record trên state cộng dồn rồi so với bảng độc lập.

### Đáp án bài 3

Thêm nút sau vào cùng vùng chứa hai nút chuyển bài:

```html
<button id="first" type="button">Về đầu</button>
```

Trong cùng IIFE của bản sao, khai báo `const firstButton = document.querySelector("#first");` cùng các nút khác. **Thay toàn bộ hàm destination cũ**, không thêm hàm trùng tên, bằng:

```js
function destination(command) {
  if (command === "first") return index === 0 ? null : 0;
  const delta = command === "next" ? 1 :
    command === "previous" ? -1 : 0;
  if (delta === 0) return null;
  const candidate = index + delta;
  return candidate >= 0 && candidate < lessons.length ? candidate : null;
}
```

Giữ `run()` cũ vì nó đã chặn disposed, no-op và tăng moves cho đúng một lần chuyển. Thêm đăng ký `listen(firstButton, "click", () => run("first"));` cùng nhóm đăng ký nút. Trong dispose, thay mảng nút cần disabled thành `[focusButton, finishButton, previousButton, nextButton, firstButton]`. Listener nút mới dùng chung signal nên cũng được gỡ khi kết thúc. Không thêm “first” vào commandFromKey hoặc gán phím mới.

Nếu fixture bắt đầu ở Biểu mẫu/index 2 với moves 0, bấm Về đầu cho DOM/index 0, moves 1; bấm lại giữ moves 1. Nếu đi từ bản demo gốc bằng hai lần Bài tiếp, moves đã là 2 trước khi bấm Về đầu và thành 3 sau đó. Kết thúc rồi thử nút không được đổi lựa chọn; ghi chú và nội dung trang vẫn còn.

### Đáp án bài 4

Một phương án đáp ứng dữ kiện là mỗi trình đọc có root, checkbox bật/tắt, help, state và controller riêng. N/P chỉ nhận khi chính bề mặt của trình đọc đó giữ focus; ô soạn và mọi phần tử con khác bị loại trước khi đọc key. Mỗi trình đọc vẫn có nút chuyển bài, vì phím tắt không phải đường duy nhất.

Khi mở dialog, tạm ngừng nhận lệnh ở nền theo trạng thái điều phối của ứng dụng; đưa và trả focus theo hợp đồng của dialog. Khi đóng, chỉ khôi phục quyền của view còn sống và giữ lựa chọn bật/tắt trước đó; không mount lại mọi listener. Nếu dùng dialog native, kiểm thử thêm hành vi focus/inert của nền thay vì tự giả định chỉ cần cờ là đủ. Router gọi dispose đúng root khi tháo.

Hồ sơ thử cần có môi trường hỗ trợ thực tế, hai view cùng tồn tại, focus trên từng root và editor, modifier/layout/IME, nhận dạng giọng nói hoặc công cụ hỗ trợ liên quan, Tab hai chiều, đóng/mở dialog và tháo view. Chỉ dùng dữ liệu giả, ghi lệnh/đầu ra chứ không thu lịch sử phím. Không kết luận “đạt WCAG toàn trang” chỉ từ một matcher đúng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một keydown bubble qua surface chưa đủ để surface sở hữu lệnh?
2. Dùng key thay code có tự giải quyết mọi khác biệt modifier và layout không? Vì sao Caps Lock và Shift+N có thể cho quyết định khác nhau trong demo?
3. Với phím ký tự đơn, WCAG 2.1.4 đưa ra những hướng kiểm soát nào? Có bắt buộc triển khai cả ba không?
4. Nếu một event ở trong composition hoặc là repeat, nhánh không chạy có được gọi preventDefault “cho chắc” không?
5. aria-keyshortcuts có tự cài handler không? Vì sao metadata đúng vẫn không bảo đảm tổ hợp không xung đột?
6. Abort controller của view có tự xóa DOM và thu hồi mọi kết quả Fetch đã bắt đầu không?

<details>
<summary>Đáp án gợi ý cho câu hỏi tự kiểm tra</summary>

1. Bubble mô tả đường phân phối, không cấp quyền nghiệp vụ. Demo còn yêu cầu chính surface là target lẫn activeElement; event từ editor hoặc nút con bị bỏ qua dù đi ngang listener.
2. Không. key cho ý nghĩa phím nhưng vẫn cần chính sách modifier/IME. Caps Lock có thể tạo key N mà shiftKey false; Shift+N có shiftKey true nên bị loại dù matcher đọc cùng chữ N.
3. Có đường tắt shortcut, đường đổi thành tổ hợp có phím không in được, hoặc chỉ hoạt động khi thành phần tương ứng giữ focus. Tiêu chí yêu cầu ít nhất một hướng phù hợp, không bắt buộc cả ba; demo dùng tắt và focus hẹp, vẫn phải kiểm thử toàn bộ trải nghiệm.
4. Không trong chính sách này: đó là đầu vào chưa nhận trách nhiệm. Hủy dù không thực hiện lệnh có thể phá nhập liệu hoặc hành vi của thành phần khác; phải đo cả hủy và chuyển trạng thái.
5. Không; thuộc tính chỉ công bố shortcut đã triển khai cho công cụ hỗ trợ. Phạm vi, hệ điều hành, trình duyệt và công cụ hỗ trợ vẫn quyết định tương tác thực tế, nên phải kiểm thử và giữ đường thay thế.
6. Không. Signal gỡ những listener đã đăng ký với nó; DOM vẫn còn. Công việc bất đồng bộ cần nhận signal nếu có hỗ trợ và kiểm tra quyền lượt/phiên sau await trước khi render; hủy nhận phím không tự chặn mọi kết quả đến muộn.

</details>

## Checklist trước khi xuất bản

- [ ] Hai nút native chuyển bài khi shortcut tắt và gọi cùng run với đường phím.
- [ ] Chỉ target và activeElement cùng là chính surface mới được nhận N/P.
- [ ] Gõ văn bản giả trong ô con không đổi bài; không có log phím hay đọc giá trị ô đó.
- [ ] Mặc định shortcut tắt; thay checkbox cập nhật help mà không tự chuyển focus.
- [ ] Key được đối chiếu cùng modifier; thử Caps Lock, Shift và AltGraph theo môi trường hỗ trợ.
- [ ] Composition/ngoại lệ 229 và repeat bị bỏ qua mà không hủy mặc định.
- [ ] Đích null tại hai biên không tăng moves và không gọi preventDefault.
- [ ] Event không cancelable hoặc đã bị hủy không thực hiện lệnh theo handler của demo.
- [ ] Tab/Shift+Tab đi vào và ra, focus nhìn thấy và tên/hướng dẫn được liên kết đúng.
- [ ] Dispose gỡ toàn bộ listener do view sở hữu, giữ ghi chú và có đường focus ra ngoài.
- [ ] Hai root dùng state/controller riêng; thử chính sách nền khi dialog mở và khi view tháo.
- [ ] Ghi rõ môi trường đã thử và giới hạn test giả; không tuyên bố có tổ hợp an toàn mọi máy.

## Kết luận

Một handler ngắn chỉ là phần cuối của thiết kế. Quyết định đáng giữ là: lệnh có đường native, focus xác định chủ sở hữu, nhánh không thuộc phạm vi không làm gì, và mọi listener có tuổi thọ rõ ràng. Khi một phím không đến được trang hoặc xung đột với cách người dùng thao tác, hãy đổi thiết kế và giữ đường thay thế, không cố giành quyền từ trình duyệt.

## Tài liệu tham khảo

- [W3C APG: Developing a Keyboard Interface](https://www.w3.org/WAI/ARIA/apg/practices/keyboard-interface/): mô hình bàn phím theo thành phần và thảo luận xung đột; là hướng dẫn thực hành, không phải một thư viện tự cài hành vi.
- [W3C: Understanding SC 2.1.4 Character Key Shortcuts](https://www.w3.org/WAI/WCAG22/Understanding/character-key-shortcuts.html): đối chiếu phạm vi phím ký tự và ba hướng kiểm soát; tài liệu giải thích hỗ trợ đọc tiêu chí WCAG.
- [WAI-ARIA 1.2: aria-keyshortcuts](https://www.w3.org/TR/wai-aria-1.2/#aria-keyshortcuts): cú pháp và ý nghĩa metadata mô tả shortcut đã triển khai.
- [W3C UI Events: keydown](https://www.w3.org/TR/uievents/#event-type-keydown): đặc tả sự kiện và hành vi liên quan; tài liệu đang phát triển, không thay thế thử nghiệm hỗ trợ thực tế.
- [MDN: KeyboardEvent.key](https://developer.mozilla.org/en-US/docs/Web/API/KeyboardEvent/key), [KeyboardEvent.code](https://developer.mozilla.org/en-US/docs/Web/API/KeyboardEvent/code): phân biệt ngữ nghĩa với vị trí phím.
- [MDN: KeyboardEvent.getModifierState()](https://developer.mozilla.org/en-US/docs/Web/API/KeyboardEvent/getModifierState), [repeat](https://developer.mozilla.org/en-US/docs/Web/API/KeyboardEvent/repeat): đọc modifier và trạng thái nhấn lặp.
- [MDN: keydown với IME](https://developer.mozilla.org/en-US/docs/Web/API/Element/keydown_event#keydown_events_with_ime): giới hạn của isComposing và ngoại lệ legacy 229 ở ranh giới composition.
- [MDN: HTMLElement.isContentEditable](https://developer.mozilla.org/en-US/docs/Web/API/HTMLElement/isContentEditable): nhận diện khả năng chỉnh sửa được kế thừa khi thiết kế phạm vi rộng hơn.
- [MDN: preventDefault()](https://developer.mozilla.org/en-US/docs/Web/API/Event/preventDefault), [defaultPrevented](https://developer.mozilla.org/en-US/docs/Web/API/Event/defaultPrevented): tách quyết định hủy mặc định khỏi nghiệp vụ.
- [MDN: addEventListener()](https://developer.mozilla.org/en-US/docs/Web/API/EventTarget/addEventListener): options, passive và signal phục vụ quyền sở hữu listener.
- [MDN: accesskey](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Global_attributes/accesskey): khác biệt kích hoạt và giới hạn khi chọn shortcut theo môi trường.
