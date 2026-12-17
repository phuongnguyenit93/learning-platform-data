# Giới hạn của beforeunload và lưu trạng thái trước khi rời trang

> **Trọng tâm bài học:** Kết hợp tự lưu trong lúc chỉnh sửa với cảnh báo rời trang có điều kiện, thay vì giao toàn bộ việc giữ bản nháp cho `beforeunload`. **Nguyên tắc cốt lõi:** Chỉ kết quả lưu thành công ở đúng đích mới thay đổi mốc đã lưu; khi lỗi, phải giữ nội dung hiện tại và cho người dùng cách lấy lại.

## Mục tiêu học tập

- Phân biệt cảnh báo rời trang, bản nháp trên thiết bị và bản được máy chủ xác nhận.
- Xác định dirty từ nội dung hiện tại và mốc lưu, kể cả hoàn tác hoặc xóa hết.
- Thiết kế debounce có đường ghi sớm khi trang bị ẩn mà không giả định timer đúng hạn.
- Gắn và gỡ listener cảnh báo theo dirty, đồng thời nêu được giới hạn của hộp thoại.
- Xử lý lỗi ghi, dữ liệu khôi phục sai cấu trúc và trang được hiện lại mà không mất văn bản đang sửa.
- Kiểm chứng các nhánh thành công, lỗi và xác nhận snapshot đến muộn bằng đầu ra quan sát được.

Một ô nhập liệu có hộp thoại “Bạn có muốn rời trang?” chưa phải là một hệ thống bảo vệ bản nháp. Hộp thoại có thể không xuất hiện; người dùng cũng có quyền chọn rời đi. Thiết kế tốt bắt đầu từ câu hỏi khác: **nếu JavaScript không được chạy thêm từ lúc này, ứng dụng còn khôi phục được những gì?**

Bài này xây dựng một trình soạn ghi chú nhỏ để phân biệt ba trách nhiệm: lưu trong lúc người dùng đang làm việc, tận dụng tín hiệu trang bị ẩn để ghi nốt bản nháp nhỏ, và chỉ đề nghị cảnh báo rời trang khi vẫn có thay đổi chưa được lưu. Ví dụ chỉ lưu văn bản thử nghiệm trên thiết bị hiện tại, không gửi mạng và không yêu cầu thư viện.

## 1. Tách “cảnh báo rời trang” khỏi “đã lưu dữ liệu”

Xét một ghi chú có nội dung ban đầu là `Học DOM`. Người dùng thêm ` và sự kiện`. Ngay sau thao tác nhập, bản trong bộ nhớ mới hơn bản đã lưu. Ta gọi phần chênh lệch này là trạng thái **dirty**, tức còn thay đổi chưa được lưu theo một đích lưu đã xác định.

Đích lưu phải được nói rõ. Trong bài này:

- **Bản đang sửa:** giá trị hiện tại của `textarea`.
- **Mốc đã lưu:** chuỗi của lần ghi `localStorage` thành công gần nhất, hoặc chuỗi đã khôi phục khi khởi tạo.
- **Dirty:** hai chuỗi khác nhau, kể cả trường hợp người dùng xóa hết nội dung.
- **Đã lưu local:** thao tác ghi vào vùng lưu của trình duyệt đã thành công; không có nghĩa đã đồng bộ tài khoản, sao lưu lên máy chủ hay lưu vĩnh viễn.

Nếu người dùng sửa rồi hoàn tác về đúng mốc đã lưu, trạng thái trở lại sạch. Không thể lấy `text.length > 0` làm điều kiện dirty: một ghi chú có sẵn nội dung chưa chắc đã bị sửa; ngược lại, xóa một ghi chú đã lưu là thay đổi cần giữ lại.

Với một ứng dụng có máy chủ, cần thêm mốc “phiên bản đã được máy chủ xác nhận”. Hai nhãn “Đã giữ bản nháp trên thiết bị” và “Đã đồng bộ tài khoản” phải độc lập. Không dùng màu xanh duy nhất để nhập nhằng hai cam kết này.

## 2. beforeunload cho phép yêu cầu cảnh báo, không cho phép giữ trang bằng mọi giá

`beforeunload` được dùng khi tài liệu có thể sắp bị rời đi, chẳng hạn reload hoặc chuyển sang tài liệu khác. Handler có thể gọi `preventDefault()` để đề nghị trình duyệt hỏi lại. Với trường hợp tương thích cũ, có thể đặt thêm `event.returnValue` thành giá trị khác chuỗi rỗng. Đây là yêu cầu tới trình duyệt, không phải quyền quyết định cuối cùng của ứng dụng. [HTML Standard: BeforeUnloadEvent](https://html.spec.whatwg.org/multipage/nav-history-apis.html#the-beforeunloadevent-interface).

Ví dụ cấu trúc handler, chưa phải toàn bộ cơ chế lưu:

```js
function warnAboutUnsavedChanges(event) {
  if (!hasUnsavedChanges()) return;

  event.preventDefault();
  event.returnValue = true; // Nhánh tương thích cũ, không phải lời nhắn tùy biến.
}
```

`hasUnsavedChanges()` ở đây là hàm của ứng dụng, không phải API trình duyệt. Ví dụ hoàn chỉnh bên dưới sẽ định nghĩa nó bằng so sánh nội dung với mốc đã lưu.

Những giới hạn thực tế cần nhớ:

- Trình duyệt hiện đại yêu cầu tương tác người dùng phù hợp trước khi cho hiện hộp thoại; việc tự gắn listener không tạo ra tương tác đó.
- Lời nhắc do trình duyệt quyết định. Gán một câu dài vào `returnValue` không cho phép thay nội dung hộp thoại.
- Sự kiện không phải thông báo chắc chắn trước mọi lần trang biến mất, đặc biệt khi ứng dụng trình duyệt bị kết thúc trên điện thoại.
- Trả về một chuỗi từ callback truyền cho `addEventListener()` không thay thế việc hủy sự kiện. Giá trị `return` của kiểu callback này không phải giao thức cảnh báo.

Các giới hạn trên được mô tả trong [MDN: beforeunload](https://developer.mozilla.org/en-US/docs/Web/API/Window/beforeunload_event). Do đó, không thiết kế một quy trình bắt buộc hộp thoại xuất hiện mới tránh được mất dữ liệu.

Một handler `async` cũng không biến sự kiện thành giao dịch chờ được:

```js
// Phản ví dụ về kiến trúc, không dùng làm đường lưu duy nhất.
window.addEventListener("beforeunload", async () => {
  await saveToServer();
});
```

`saveToServer()` là hàm giả định trong phản ví dụ. Promise trả về không buộc cơ chế điều hướng chờ nó. Nếu chỉ đến lúc này mới bắt đầu lưu, ứng dụng đã đặt toàn bộ độ an toàn vào một cơ hội quá muộn. Việc người dùng chọn “Ở lại” cũng không phải xác nhận rằng tác vụ lưu đã xong.

## 3. Chọn tín hiệu theo đúng ý nghĩa

Không nên nghĩ vòng đời trang là một chuỗi sự kiện luôn chạy đủ và theo cùng thứ tự trong mọi trình duyệt. Dùng mỗi tín hiệu cho phần trách nhiệm phù hợp:

| Tín hiệu | Việc ứng dụng trong bài làm | Điều không được suy ra |
| --- | --- | --- |
| `input` | Đánh dấu dirty và lên lịch lưu | Người dùng đã nhập xong toàn bộ ghi chú |
| Nút “Lưu bản nháp” | Thử ghi ngay và báo kết quả | Lưu thất bại sẽ tự được giải quyết khi đóng tab |
| `visibilitychange` với trạng thái `hidden` | Thử ghi nốt bản nháp nhỏ đang dirty | Người dùng chắc chắn đã đóng tab hoặc kết thúc phiên |
| `pagehide` | Thêm một cơ hội ghi cùng bản nháp | Sự kiện này sẽ luôn chạy trên mọi thiết bị |
| `beforeunload` | Đề nghị cảnh báo khi vẫn dirty | Trình duyệt chắc chắn sẽ hiện hộp thoại hoặc chờ mạng |
| `pageshow` | Kiểm tra lại trạng thái khi trang được hiện lại | Mọi lần hiện trang đều là tải mới từ đầu |

Để biết trang bị ẩn, đọc `document.visibilityState` trong handler `visibilitychange`. Chuyển tab và chuyển ứng dụng trên điện thoại đều có thể tạo ra trạng thái `hidden`; đây không phải bằng chứng người dùng đã rời vĩnh viễn. [MDN: visibilitychange](https://developer.mozilla.org/en-US/docs/Web/API/Document/visibilitychange_event).

Một trang ẩn có thể bị tạm dừng hoặc bị loại khỏi bộ nhớ. Vì vậy không dành toàn bộ việc lưu cho một timer tương lai của tab nền. Hướng dẫn [Chrome: Page Lifecycle API](https://developer.chrome.com/docs/web-platform/page-lifecycle-api) giải thích vì sao cần chuẩn bị trạng thái trước những chuyển tiếp này. Không có kỹ thuật nào bảo đảm một callback cuối cùng sẽ chạy trước mất điện hoặc kết thúc tiến trình đột ngột.

`pagehide` là tín hiệu hữu ích khi chuyển tài liệu và tương thích với back-forward cache, nhưng vẫn không phải tín hiệu kết thúc chắc chắn. Thuộc tính `persisted` giúp phân biệt nhánh liên quan đến việc giữ trang cho lịch sử điều hướng. Bản nháp cần lưu ở cả hai nhánh, không chỉ khi `persisted === false`. [MDN: pagehide](https://developer.mozilla.org/en-US/docs/Web/API/Window/pagehide_event).

Thiết kế dưới đây cố ý không có `unload`. Cũng không dùng `blur` để kết luận “sắp thoát”: mất focus của một cửa sổ không nói được tình trạng an toàn của dữ liệu.

## 4. Chọn chiến lược lưu trong lúc làm việc

Với ghi chú ngắn, bài dùng một cơ chế đơn giản:

1. Sau mỗi thay đổi, hủy timer cũ và đặt timer mới dự kiến 600 ms.
2. Khi timer được chạy, ghi chuỗi hiện tại cùng phiên bản schema.
3. Khi trang chuyển sang `hidden`, bỏ thời gian chờ còn lại và thử ghi ngay.
4. Nếu lần ghi thất bại, giữ dirty, báo rõ trên giao diện và vẫn cho phép người dùng lấy lại văn bản.
5. Chỉ gỡ cảnh báo rời trang sau khi điều kiện dirty thật sự hết.

Đây là debounce: một đợt gõ ngắn thường dẫn đến một lần ghi sau khi ngừng nhập. Con số 600 ms là chính sách của ví dụ, **không phải hạn chót được trình duyệt bảo đảm**. Nếu người dùng gõ liên tục lâu hoặc tab bị ngừng chạy, thời gian từ thay đổi đầu tiên đến lần ghi có thể dài hơn. Ứng dụng cần giới hạn chặt khoảng mất dữ liệu nên bổ sung một chu kỳ lưu tối đa trong lúc hoạt động, thay vì chỉ kéo dài debounce.

`localStorage` lưu các cặp khóa/chuỗi và hoạt động đồng bộ. Điều này thuận tiện cho bản nháp nhỏ, nhưng không phù hợp để tuần tự hóa một tài liệu lớn ở mỗi phím gõ. Với dữ liệu lớn, cần chọn kho bất đồng bộ như IndexedDB và lưu sớm trong vòng đời làm việc. [MDN: Web Storage API](https://developer.mozilla.org/en-US/docs/Web/API/Web_Storage_API).

Dữ liệu local cũng có phạm vi và rủi ro riêng. Truy cập storage có thể bị từ chối; thao tác ghi có thể thất bại. Vì vậy cả bước lấy `window.localStorage` lẫn bước `setItem()` đều nằm trong `try...catch`. [HTML Standard: Web storage](https://html.spec.whatwg.org/multipage/webstorage.html).

Không lưu mật khẩu, mã truy cập hay dữ liệu nhạy cảm vào ví dụ bản nháp này. Khi đưa sang sản phẩm thật, cần chính sách rõ về dữ liệu nào được lưu, cách xóa khi đổi tài khoản và thời gian giữ lại.

### Luồng lưu và nhánh cảnh báo không phải cùng một việc

Sơ đồ mô tả chính sách của demo, không mô tả một thứ tự sự kiện vòng đời bắt buộc. Nút Lưu, timer, `hidden` và `pagehide` đều gọi cùng một đường ghi; `beforeunload` chỉ hỏi điều kiện cảnh báo.

```mermaid
flowchart TD
    I["Nội dung editor thay đổi"] --> D{"Khác mốc đã lưu?"}
    D -->|Không| C["Gỡ cảnh báo và hủy timer thừa"]
    D -->|Có| G["Gắn cảnh báo nếu chưa có"]
    G --> T["Lên lịch lưu sau khoảng ngừng nhập"]
    T --> K{"Lúc thử lưu còn dirty?"}
    S["Nút Lưu, hidden hoặc pagehide"] --> K
    K -->|Không| C
    K -->|Có| W["Thử ghi snapshot local"]
    W --> R{"Ghi thành công?"}
    R -->|Có| M["Cập nhật mốc bằng snapshot đã ghi"]
    M --> C
    R -->|Không| E["Giữ dirty, cảnh báo và văn bản; báo cách lấy lại"]
    B["Yêu cầu rời tài liệu"] --> U{"Hiện còn dirty?"}
    U -->|Có| Q["Đề nghị hộp thoại do trình duyệt quyết định"]
    U -->|Không| N["Không đề nghị cảnh báo"]
```

Không có mũi tên từ “đề nghị hộp thoại” sang “đã lưu”: người dùng ở lại, rời đi hoặc không được hỏi đều không tự làm thay đổi mốc lưu.

## 5. Ví dụ hoàn chỉnh: bản nháp local có lưu sớm và cảnh báo có điều kiện

### Phạm vi và dữ kiện thử

Tạo một file HTML với nội dung dưới đây và phục vụ qua môi trường phát triển HTTP hoặc HTTPS có origin ổn định. Không dùng hành vi của URL `file:` làm căn cứ cho thiết kế lưu; cách xử lý `localStorage` của URL này không được bảo đảm thống nhất. [MDN: localStorage](https://developer.mozilla.org/en-US/docs/Web/API/Window/localStorage).

Dữ kiện của demo:

- Chỉ một tab đang chỉnh bản nháp này; giới hạn 4.000 đơn vị độ dài chuỗi JavaScript.
- Khóa lưu là `browser-platform:beforeunload:draft:v1` và chỉ chứa văn bản thử nghiệm.
- Chưa có bản nháp thì ô nhập trống; nếu có bản schema 1 hợp lệ thì nạp lại chuỗi đó.
- Không có máy chủ, không có tự động đồng bộ sang thiết bị khác.
- Ô “Giả lập lỗi ghi” chỉ tạo lỗi có kiểm soát trong demo, không thay đổi quyền thật của trình duyệt.

Mở demo lần đầu, nhập `Ôn lại sự kiện DOM`, đợi trạng thái báo đã lưu trên thiết bị rồi reload. Kết quả mong đợi là đúng chuỗi cũ xuất hiện trở lại. Sau đó thử nhánh lỗi để quan sát khác biệt giữa “đã nhập” và “đã lưu”.

### Hợp đồng đầu ra và các quyết định thiết kế

Với origin thử nghiệm ổn định, storage cho phép ghi và chuỗi đầu vào `Ôn lại sự kiện DOM`, sản phẩm cần tạo bản JSON có `version: 1`, `text` đúng chuỗi đó và `savedAt` là thời điểm lưu hợp lệ. Sau thông báo lưu thành công, reload phải khôi phục đúng văn bản. Không đặt trước giá trị `savedAt` vì đây là thời điểm chạy, không phải dữ kiện cố định.

Ba quyết định cốt lõi có thể rà trực tiếp trong mã:

1. **Một mốc cho đúng đích lưu:** `savedText` chỉ nói về bản local. Nó chỉ nhận snapshot sau `setItem()` thành công, nên lỗi không tạo một lời hứa đồng bộ giả.
2. **Một đường ghi dùng chung:** timer, nút Lưu và tín hiệu vòng đời đều đi qua `saveNow()`; hàm hủy timer trước khi thử ghi, tránh giữ một lượt ghi đã không còn cần thiết.
3. **Cảnh báo độc lập với việc ghi:** `syncLeaveGuard()` đồng bộ listener ngay khi dirty đổi. Không cần chờ thất bại mới gắn cảnh báo, cũng không giữ cảnh báo sau khi nội dung đã khớp mốc.

**Nhánh biên bắt buộc:** bật giả lập lỗi sau khi đã lưu A, nhập B rồi bấm Lưu. Văn bản vẫn là B, mốc vẫn là A, trạng thái nói chưa lưu được. Bỏ chọn giả lập lỗi sẽ thử lại; chỉ nếu storage thật cũng cho phép ghi thì mốc mới thành B. Nhánh này không gửi dữ liệu đến dịch vụ nào.

**Biên khôi phục:** nếu bản cũ không đúng schema, demo không tự xóa khóa đó. Ô nhập vẫn dùng được nhưng thông báo yêu cầu kiểm tra trước khi lưu đè; đây là một giới hạn đã công bố, không phải một quy trình cứu tài liệu sản xuất hoàn chỉnh.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Bản nháp trước khi rời trang</title>
  <style>
    body {
      font-family: system-ui, sans-serif;
      max-width: 48rem;
      margin: 2rem auto;
      padding: 0 1rem;
      line-height: 1.6;
    }
    textarea {
      box-sizing: border-box;
      display: block;
      width: 100%;
      min-height: 12rem;
      margin: 0.5rem 0 1rem;
      font: inherit;
    }
    button { font: inherit; padding: 0.5rem 0.8rem; }
    #status { border-left: 0.25rem solid #666; padding-left: 0.8rem; }
  </style>
</head>
<body>
  <h1>Ghi chú thử nghiệm</h1>
  <p>Chỉ lưu trên trình duyệt này. Không nhập thông tin nhạy cảm.</p>
  <label for="draft">Nội dung ghi chú</label>
  <textarea id="draft" maxlength="4000" aria-describedby="hint"></textarea>
  <p id="hint">Tự lưu sau một khoảng ngừng nhập. Có thể bấm Lưu ngay.</p>
  <p>
    <label>
      <input id="simulate-failure" type="checkbox">
      Giả lập lỗi ghi bản nháp
    </label>
  </p>
  <button id="save" type="button">Lưu bản nháp ngay</button>
  <p id="status" role="status" aria-live="polite"></p>

  <script>
    "use strict";

    const KEY = "browser-platform:beforeunload:draft:v1";
    const SCHEMA_VERSION = 1;
    const MAX_LENGTH = 4000;
    const WAIT_MS = 600;

    const editor = document.querySelector("#draft");
    const saveButton = document.querySelector("#save");
    const simulateFailure = document.querySelector("#simulate-failure");
    const status = document.querySelector("#status");

    let savedText = "";
    let timer = null;
    let guardAttached = false;

    function announce(message) {
      status.textContent = message;
    }

    function hasUnsavedChanges() {
      return editor.value !== savedText;
    }

    function onBeforeUnload(event) {
      if (!hasUnsavedChanges()) return;
      event.preventDefault();
      event.returnValue = true;
    }

    function syncLeaveGuard() {
      const needed = hasUnsavedChanges();
      if (needed === guardAttached) return;

      if (needed) {
        window.addEventListener("beforeunload", onBeforeUnload);
      } else {
        window.removeEventListener("beforeunload", onBeforeUnload);
      }
      guardAttached = needed;
    }

    function clearPendingSave() {
      if (timer !== null) {
        window.clearTimeout(timer);
        timer = null;
      }
    }

    function restoreDraft() {
      try {
        const raw = window.localStorage.getItem(KEY);
        if (raw === null) {
          announce("Chưa có bản nháp trên thiết bị. Ô nhập đang trống.");
          return;
        }

        const record = JSON.parse(raw);
        if (
          record === null ||
          typeof record !== "object" ||
          Array.isArray(record) ||
          record.version !== SCHEMA_VERSION ||
          typeof record.text !== "string" ||
          record.text.length > MAX_LENGTH ||
          typeof record.savedAt !== "string" ||
          !Number.isFinite(Date.parse(record.savedAt))
        ) {
          throw new Error("Bản nháp không đúng cấu trúc được hỗ trợ.");
        }

        editor.value = record.text;
        savedText = record.text;
        announce("Đã khôi phục bản nháp trên thiết bị. Chưa đồng bộ máy chủ.");
      } catch (error) {
        // Không tự xóa bản cũ khi việc đọc hoặc kiểm tra dữ liệu thất bại.
        announce(
          "Không khôi phục được bản nháp: " + error.name +
          ". Chưa xóa dữ liệu cũ; hãy kiểm tra trước khi lưu đè."
        );
      }
    }

    function saveNow(reason) {
      clearPendingSave();
      if (!hasUnsavedChanges()) return true;

      const snapshot = editor.value;
      try {
        if (snapshot.length > MAX_LENGTH) {
          throw new Error("Vượt giới hạn ghi chú của demo.");
        }
        if (simulateFailure.checked) {
          throw new DOMException("Lỗi ghi giả lập.", "QuotaExceededError");
        }

        const record = {
          version: SCHEMA_VERSION,
          text: snapshot,
          savedAt: new Date().toISOString()
        };
        window.localStorage.setItem(KEY, JSON.stringify(record));

        // Chỉ cập nhật mốc sau khi thao tác ghi đồng bộ đã thành công.
        savedText = snapshot;
        syncLeaveGuard();
        announce(
          "Đã lưu bản nháp trên thiết bị (" + reason +
          "). Chưa đồng bộ máy chủ."
        );
        return true;
      } catch (error) {
        syncLeaveGuard();
        announce(
          "Chưa lưu được: " + error.name +
          ". Nội dung vẫn ở ô nhập; hãy sao chép ra nơi khác hoặc thử lại."
        );
        return false;
      }
    }

    function onInput() {
      clearPendingSave();
      syncLeaveGuard();

      if (!hasUnsavedChanges()) {
        announce("Nội dung khớp mốc đã lưu, hoặc trang mới vẫn trống.");
        return;
      }

      announce("Có thay đổi chưa lưu; đang chờ một khoảng ngừng nhập.");
      timer = window.setTimeout(() => {
        timer = null;
        saveNow("tự lưu");
      }, WAIT_MS);
    }

    editor.addEventListener("input", onInput);

    saveButton.addEventListener("click", () => {
      if (!hasUnsavedChanges()) {
        announce("Không có thay đổi mới cần lưu.");
        return;
      }
      saveNow("nút Lưu");
    });

    simulateFailure.addEventListener("change", () => {
      if (!simulateFailure.checked && hasUnsavedChanges()) {
        saveNow("thử lại sau lỗi giả lập");
      }
    });

    document.addEventListener("visibilitychange", () => {
      if (document.visibilityState === "hidden") {
        saveNow("trang bị ẩn");
      }
    });

    window.addEventListener("pagehide", () => {
      saveNow("pagehide");
    });

    window.addEventListener("pageshow", (event) => {
      // Không ghi đè ô nhập bằng storage khi một trang sống được hiện lại.
      syncLeaveGuard();
      if (event.persisted && hasUnsavedChanges()) {
        announce("Trang được hiện lại; vẫn còn nội dung chưa lưu trên thiết bị.");
      }
    });

    restoreDraft();
    syncLeaveGuard();
  </script>
</body>
</html>
```

### Đọc dòng dữ liệu thay vì chỉ nhìn hộp thoại

Trong demo, `savedText` là mốc so sánh và `editor.value` là nguồn nội dung hiện tại. Khi `setItem()` thành công, mốc mới được cập nhật rồi listener cảnh báo được gỡ. Nếu `setItem()` ném lỗi, nhánh cập nhật mốc không chạy. Cùng một cơ chế áp dụng cho lưu theo timer, nút Lưu và các tín hiệu vòng đời; không có đường phụ nào tự đánh dấu “đã lưu”.

Việc gõ một chuỗi mới tạo dirty ngay lập tức. Timer chỉ quyết định lúc thử ghi, không quyết định lúc bắt đầu có nguy cơ mất dữ liệu. Bởi vậy, handler cảnh báo được gắn ngay khi thay đổi xuất hiện, không phải đợi timer thất bại.

Một lượt `hidden` rồi `pagehide` có thể gọi `saveNow()` hai lần. Sau lần thành công đầu, lần sau thấy nội dung không dirty nên không ghi lại. Tính chất này khiến những tín hiệu bổ sung không nhân số lần ghi không cần thiết. Khi lần đầu thất bại, dirty vẫn còn và lần sau được phép thử lại.

Trên nhánh lỗi khôi phục, demo để nguyên dữ liệu cũ trong storage. Nếu người dùng sau đó gõ rồi chọn lưu, bản schema 1 mới có thể ghi đè khóa cũ. Đây là giới hạn công khai của bài thử nghiệm; một ứng dụng bảo vệ tài liệu thật nên cung cấp bước khôi phục hoặc sao chép bản cũ trước khi cho sửa tiếp, thay vì âm thầm coi dữ liệu không đọc được là dữ liệu không tồn tại.

### Vì sao không tự xóa mọi listener trong pagehide?

Trang có thể được giữ lại để quay về nhanh bằng lịch sử. Nếu gỡ toàn bộ listener trong `pagehide` nhưng không có đường khởi tạo lại, người dùng bấm Back có thể nhận một trình soạn còn hiển thị nhưng không tự lưu nữa. Demo không có kết nối dài hạn cần đóng, nên giữ các listener theo tuổi thọ tài liệu; handler lưu chỉ ghi khi cần. Khi trang sống được hiện lại, `pageshow` đồng bộ lại điều kiện cảnh báo, không nạp đè nội dung đang có.

Đây không phải hướng dẫn giữ mọi tài nguyên của mọi ứng dụng. Một view có observer, timer lặp hay kết nối riêng vẫn cần chính sách tạm dừng và khôi phục phù hợp. Bài này chỉ giữ các handler nhỏ phục vụ đúng tài liệu đang sống.

## 6. Các ca thử có đầu ra quan sát được

Thực hiện từng ca từ một trạng thái đầu vào đã biết. Nếu đã thử lỗi ở ca trước, bỏ chọn giả lập lỗi và lưu lại trước khi sang ca tiếp theo.

| Ca | Thao tác | Kết quả mong đợi |
| --- | --- | --- |
| Lưu bình thường | Nhập `Ôn DOM`, dừng gõ, chờ báo đã lưu rồi reload | Ô nhập khôi phục `Ôn DOM`; không còn thay đổi chưa lưu |
| Ghi ngay | Nhập thêm ` hôm nay`, bấm Lưu trước khi timer chạy | Lưu chuỗi mới một lần; timer cũ được hủy |
| Xóa nội dung đã lưu | Từ ghi chú có chữ, xóa hết rồi bấm Lưu | Lưu bản có `text: ""`; reload không làm chữ cũ xuất hiện lại |
| Hoàn tác đúng mốc | Bật giả lập lỗi, sửa nội dung rồi đưa về đúng chuỗi đã lưu | Dirty hết dù chưa có lần ghi mới; không còn lý do cảnh báo |
| Ghi thất bại | Bật giả lập lỗi, gõ thêm, đợi timer | Báo chưa lưu được; nội dung hiện tại vẫn còn; mốc cũ không đổi |
| Thử lại | Tiếp tục từ ca lỗi rồi bỏ chọn giả lập lỗi | Thử ghi ngay; nếu storage thật cho phép, báo đã lưu và gỡ cảnh báo |
| Chuyển tab nhanh | Nhập mới rồi chuyển tab trước lúc tự lưu | Handler `hidden` thử ghi ngay; trở lại và kiểm tra bản ghi |
| Thử rời khi dirty | Bật giả lập lỗi, nhập mới, dùng thao tác reload thông thường | Trên trình duyệt hỗ trợ và có tương tác phù hợp, có thể được hỏi; không lấy việc hiện hộp thoại làm cam kết dữ liệu |

Không dùng `dispatchEvent(new Event("beforeunload"))` để khẳng định hộp thoại thật hoạt động. Sự kiện do mã tạo không tái tạo toàn bộ điều kiện điều hướng và chính sách giao diện trình duyệt. Khi kiểm thử tự động, tách hai câu hỏi: handler có gọi hủy sự kiện khi dirty hay không, và trình duyệt mục tiêu có hiển thị hộp thoại trong một thao tác điều hướng thực hay không.

Với storage thật bị từ chối, ca “bỏ chọn giả lập lỗi” vẫn có thể thất bại. Đây là kết quả đúng: bỏ lỗi giả lập không cấp quyền lưu. Người dùng cần thấy lỗi còn tồn tại và có cách lấy lại nội dung, không bị trấn an bằng trạng thái thành công giả.

## 7. Khi cần lưu lên máy chủ

Ứng dụng có máy chủ vẫn nên lưu trong lúc người dùng làm việc. Đừng thay autosave bằng “một request cuối cùng”. Cần phân biệt ít nhất ba mốc của mỗi thay đổi: đang có trong bộ nhớ, đã giữ được bản local và đã nhận xác nhận từ máy chủ.

Một lỗi thường gặp là gửi bản A, người dùng sửa thành B, rồi phản hồi của A về và mã đặt `dirty = false`. Khi đó giao diện nói B đã lưu dù máy chủ mới có A. Cách thiết kế là gắn định danh/phiên bản cho snapshot gửi đi và chỉ cập nhật mốc tương ứng sau xác nhận. Nếu hiện tại đã là B, xác nhận A không làm B sạch. Xử lý phản hồi sai thứ tự và xung đột giữa nhiều thiết bị là trách nhiệm của giao thức lưu, không phải của `beforeunload`.

### sendBeacon không phải giấy biên nhận đã lưu

`navigator.sendBeacon()` dành cho một lượng dữ liệu nhỏ gửi bằng POST. Giá trị trả về `true` cho biết trình duyệt nhận dữ liệu vào hàng đợi gửi; `false` là không xếp được. Không có phản hồi ứng dụng để trang xác nhận bản nháp đã được chấp nhận. [MDN: sendBeacon](https://developer.mozilla.org/en-US/docs/Web/API/Navigator/sendBeacon).

Chuẩn [W3C Beacon](https://w3c.github.io/beacon/#sendbeacon-method) cũng nêu giới hạn hàng đợi và cách yêu cầu được lên lịch. Đây không phải kho lưu offline hay cơ chế thử lại vô hạn. Vì vậy, không được xóa bản nháp local chỉ vì gọi beacon thành công. Một bản ghi chẩn đoán nhỏ có thể phù hợp với beacon; giao dịch nộp bài quan trọng cần phản hồi có ý nghĩa từ hệ thống nhận.

### fetch với keepalive cũng không thay thế đường lưu chính

`fetch()` có tùy chọn `keepalive` để trình duyệt có thể tiếp tục request sau khi trang khởi tạo nó bị unload; nó linh hoạt hơn beacon về phương thức và xử lý phản hồi. Tuy nhiên, việc trang khởi tạo đã biến mất không bảo đảm callback cập nhật giao diện sẽ chạy tại đó. [MDN: Request.keepalive](https://developer.mozilla.org/en-US/docs/Web/API/Request/keepalive).

Không đưa tài liệu lớn hoặc một chuỗi thao tác phụ thuộc nhau vào “request cuối”. Mạng có thể mất, xác thực có thể hết hạn, dữ liệu có thể bị máy chủ từ chối. Nhãn “đã lưu máy chủ” chỉ hợp lệ khi giao thức đã xác nhận snapshot cụ thể. Nếu không biết kết quả, giữ trạng thái chưa xác nhận để lần mở sau đối chiếu, thay vì đoán thành công.

Trong phạm vi bài này, demo cố ý không gửi beacon hoặc fetch: không có endpoint để người đọc nhầm rằng một request mẫu đã tạo bản sao thật ở đâu đó.

## 8. Ranh giới cần giữ khi đưa vào ứng dụng

### Điều hướng bên trong một SPA

Đổi view trong cùng tài liệu không nhất thiết làm phát sinh `beforeunload`. Router có thể tháo một editor mà cửa sổ vẫn sống. Vì vậy, view cần có đường lưu/kiểm tra dirty riêng trước khi bị tháo; không trông chờ handler của cửa sổ.

Ví dụ quyết định của ứng dụng có thể là: khi người dùng bấm quay về danh sách, thử lưu ngay; nếu thất bại thì giữ nguyên editor và cho người dùng lựa chọn sao chép hoặc bỏ thay đổi. Chỉ xử lý các luồng điều hướng mà ứng dụng thực sự sở hữu, không chặn mọi tương tác của trình duyệt bằng thủ thuật.

### Nhiều tab và nhiều bản nháp

Khóa cố định trong demo dành cho một tài liệu thử. Với nhiều tài liệu, cần khóa gắn định danh tài liệu và tài khoản, đồng thời có chính sách dọn dữ liệu. Hai tab cùng sửa một khóa có thể ghi đè nhau; `localStorage` không phải hệ thống phối hợp soạn thảo.

Sự kiện `storage` thông báo thay đổi cho các tài liệu khác dùng chung vùng lưu; nó không phát trên chính cửa sổ vừa ghi. Có thể dùng nó để báo “bản lưu đã thay đổi ở tab khác”, nhưng không nên tự nạp đè ô đang dirty. [MDN: storage event](https://developer.mozilla.org/en-US/docs/Web/API/Window/storage_event).

### Giới hạn độ bền và trải nghiệm

Người dùng có thể xóa dữ liệu trang hoặc dùng môi trường không giữ storage lâu dài. Bản local không phải bản sao lưu độc lập. Nếu sản phẩm hứa giữ tài liệu quan trọng, cần một đường lưu bền phù hợp và cách xuất dữ liệu có thể kiểm chứng.

Cảnh báo nên bảo vệ công việc chưa lưu, không gây khó cho mọi lần rời trang. Với demo này, một người reload ngay sau khi gõ có thể được hỏi dù `hidden` hoặc `pagehide` sau đó cũng có cơ hội ghi; đây là lựa chọn thận trọng do mốc local chưa được cập nhật tại lúc yêu cầu rời. Một lần ghi thành công trước đó phải làm điều kiện cảnh báo hết, không duy trì listener chỉ vì người dùng từng sửa trong quá khứ.

Không tự động xóa nội dung editor trong handler vòng đời. Nếu một lần ghi lỗi và người dùng vẫn ở lại, chính chuỗi còn trong ô là cơ hội khôi phục quan trọng nhất của họ.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Chỉ lưu trong `beforeunload` | Không có cam kết callback cuối luôn chạy; nội dung mới có thể chỉ còn trong bộ nhớ | Lưu trong lúc chỉnh sửa; dùng `hidden` để thử ghi sớm và cảnh báo chỉ làm lớp phụ |
| Dùng ô nhập khác rỗng làm dirty | Bản khôi phục có chữ bị coi là chưa lưu; xóa hết bản cũ lại có thể bị coi là sạch | So sánh chuỗi hiện tại với mốc của đúng đích lưu |
| Cập nhật `savedText` trước `setItem()` | Nếu ghi lỗi, cảnh báo biến mất dù bản nháp mới chưa được giữ | Đặt cập nhật mốc trong nhánh sau khi ghi thành công; `catch` giữ mốc cũ |
| Dùng `async` handler để bắt điều hướng chờ máy chủ | Promise trả về không phải giao thức chờ của sự kiện | Lưu sớm, quản lý snapshot/phiên bản và chỉ báo đồng bộ sau xác nhận |
| Giữ listener cảnh báo từ đầu đến cuối trang | Cảnh báo không còn phản ánh công việc đang có nguy cơ mất | Gắn khi dirty đổi sang có; gỡ khi quay đúng mốc hoặc ghi thành công |
| Xem `sendBeacon() === true` là đã lưu máy chủ | Giá trị đó không phải xác nhận nghiệp vụ của bản nháp | Giữ bản local và mốc chưa xác nhận cho đến khi đối chiếu được snapshot |
| Đọc storage lại trên mọi `pageshow` rồi gán vào editor | Trang sống được khôi phục có thể đang giữ B chưa lưu; bản A trong storage sẽ đè B | Chỉ restore khi khởi tạo; khi hiện lại thì kiểm tra điều kiện, không nạp đè ô đang sửa |
| Xóa bản cũ khi parse/kiểm tra schema thất bại | Có thể phá hủy dữ liệu vẫn còn khả năng khôi phục | Giữ nguyên bản thô, báo lỗi rõ và tạo đường sao chép/khôi phục có chủ đích |

## Bài thực hành

Mỗi bài là một ca độc lập, dùng bản demo mới hoặc fixture có dữ kiện ban đầu nêu dưới đây. Chỉ dùng văn bản thử nghiệm; không phụ thuộc dữ liệu hay số lần thử của bài trước.

### Bài 1. Kiểm tra định nghĩa dirty

**Đầu vào:** storage đã giữ chuỗi `A`, editor khôi phục `A`; bật giả lập lỗi. Sửa lần lượt thành `AB`, trở về `A`, rồi xóa thành chuỗi rỗng. Không có lần ghi thành công xen giữa.

**Yêu cầu đầu ra:** lập bảng ba hàng gồm giá trị editor, mốc `savedText`, dirty và việc có cần listener cảnh báo hay không. Giải thích vì sao hoàn tác không cần một lần ghi mới nhưng xóa hết vẫn là thay đổi.

### Bài 2. Rà một nhánh ghi thất bại

**Đầu vào:** mốc local là `A`, editor ban đầu là `A`; bật giả lập lỗi, nhập `B`, đợi lượt timer được thực thi rồi chuyển tab để nhận `hidden`. Sau đó trở lại, bỏ chọn giả lập lỗi; trong ca này storage thật cho phép ghi.

**Yêu cầu đầu ra:** nêu mốc và văn bản sau mỗi lần thử; phân biệt hai lần thất bại với lần thành công. Viết một thông báo lỗi giúp người dùng lấy lại nội dung và xác định lúc listener được gỡ.

### Bài 3. Khôi phục bản không hợp lệ

**Đầu vào:** trước khi mở một fixture mới, khóa demo chứa chính xác chuỗi JSON `{"version":2,"text":"Bản cũ","savedAt":"2026-01-01T00:00:00.000Z"}`; code chỉ hỗ trợ schema 1. Không có lỗi quyền truy cập storage.

**Yêu cầu đầu ra:** dự đoán editor, mốc, thông báo và giá trị thô trong khóa sau khởi tạo; sau đó dự đoán kết quả khi nhập `Bản mới` và bấm Lưu với giả lập lỗi tắt. Nêu thêm một bước bảo vệ bản cũ phù hợp trước khi cho phép ghi đè trong sản phẩm thật.

### Bài 4. Chuyển sang hai đích lưu

**Đầu vào:** ứng dụng có editor hiện tại B, bản local đã giữ B. Máy chủ mới giữ phiên bản 1 với nội dung A. Một request cho snapshot A đang chờ và sau đó trả xác nhận thành công cho phiên bản 1; chưa có xác nhận B. Đây là bài thiết kế, không tạo endpoint hoặc gửi mạng.

**Yêu cầu đầu ra:** đặt nhãn local và máy chủ trước/sau xác nhận A; viết điều kiện chỉ cho phép hiển thị B đã đồng bộ khi nhận xác nhận đúng snapshot. Nêu dữ liệu cần giữ để lần mở sau đối chiếu, và cách không để một phản hồi cũ ghi lùi trạng thái xác nhận mới hơn.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

### Đáp án bài 1

| Editor | Mốc local | Dirty | Cần listener |
| --- | --- | --- | --- |
| `AB` | `A` | Có | Có |
| `A` | `A` | Không | Không |
| Chuỗi rỗng | `A` | Có | Có |

Dirty là quan hệ giữa hai nội dung, không phải lịch sử “đã từng gõ”. Khi hoàn tác về A, bản đã giữ đã đủ khôi phục hiện trạng nên gỡ cảnh báo. Khi xóa hết, bản local vẫn là A; phải ghi bản rỗng thành công mới có thể khôi phục thao tác xóa. Các lượt ghi lỗi không đổi cột mốc.

### Đáp án bài 2

Lượt timer thử ghi B nhưng ném lỗi: editor B, mốc A, dirty có. Khi chuyển tab, `saveNow()` thử lại và tiếp tục lỗi: editor B, mốc vẫn A. Hai lần thử không tạo hai bản đã lưu. Thông báo phù hợp là “Chưa lưu được; nội dung vẫn ở ô nhập. Hãy sao chép ra nơi khác hoặc thử lại”.

Bỏ chọn giả lập lỗi gọi đường thử lại ngay. Vì fixture quy định storage thật cho phép ghi, `setItem()` giữ được B, rồi mốc mới là B và listener được gỡ. Nếu quyền thật từ chối thì kết luận thành công này không áp dụng; nhánh lỗi phải tiếp tục giữ B trong editor.

### Đáp án bài 3

Khởi tạo nhận ra `version !== 1`, đi vào `catch`; editor và mốc vẫn là chuỗi rỗng. Trạng thái báo không khôi phục được và chưa xóa dữ liệu cũ. Chuỗi JSON version 2 trong khóa vẫn nguyên vẹn vì restore không gọi xóa hoặc ghi.

Khi nhập `Bản mới`, dirty xuất hiện. Bấm Lưu thành công ghi bản schema 1 với nội dung mới và `savedAt` lúc chạy; khóa cũ bị thay thế theo thiết kế demo, mốc thành `Bản mới`. Sản phẩm thật nên chặn ghi lên bản lỗi cho tới khi người dùng có đường xem/xuất bản thô hoặc sao lưu phiên bản; không tự coi parse lỗi là “chưa có bản nháp”.

### Đáp án bài 4

Cả trước và sau xác nhận A, nhãn hợp lệ là “Đã giữ B trên thiết bị” và “B chưa được máy chủ xác nhận”. Xác nhận A chỉ nói về snapshot A; nó không chứng minh máy chủ đang giữ B. Cần định danh tài liệu, định danh snapshot hoặc phiên bản gửi, và phiên bản server trả về để đối chiếu.

Có thể biểu diễn riêng `currentSnapshotId`, `localSnapshotId`, `confirmedSnapshotId` và một revision server đơn điệu. Chỉ khi xác nhận đúng tài liệu, đúng snapshot B và vượt qua quy tắc revision/xung đột của giao thức mới đổi nhãn hiện tại sang đã đồng bộ. Không dùng thời điểm phản hồi về làm thứ tự phiên bản; phản hồi cũ không được hạ một revision mới đã chấp nhận. Giữ B và metadata cần đối chiếu trong kho local được chọn ngay trong lúc hoạt động, không chờ callback đóng tab.

</details>

Các điểm tự đối chiếu: dirty so sánh nội dung với mốc theo đúng đích lưu; chỉ lần ghi thành công mới đổi mốc; cảnh báo có thể hỗ trợ nhưng không đảm bảo xuất hiện; tín hiệu `hidden` thúc đẩy lưu sớm chứ không chứng minh kết thúc phiên. Nếu một phương án của bạn cần “chắc chắn được chạy thêm một callback khi đóng tab”, hãy đổi kiến trúc đó.

## Câu hỏi tự kiểm tra

1. Gắn listener `beforeunload` có bảo đảm hộp thoại xuất hiện và trang được giữ lại không? Vì sao?
2. Vì sao trả về chuỗi từ callback của `addEventListener()` khác với gọi `preventDefault()`?
3. Tại sao debounce 600 ms không phải cam kết dữ liệu sẽ được ghi sau tối đa 600 ms?
4. Nếu `hidden` và `pagehide` cùng dẫn đến thử lưu, thiết kế nào tránh ghi trùng sau lần thành công đầu?
5. `sendBeacon()` trả `true` và một xác nhận lưu snapshot của máy chủ khác nhau ở điểm nào?
6. Router tháo editor nhưng vẫn ở cùng tài liệu có thể bỏ qua đường bảo vệ nào của demo, và cần bổ sung trách nhiệm gì?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Không. Trình duyệt quyết định giao diện cảnh báo và áp dụng điều kiện tương tác; một số đường kết thúc trang không giao sự kiện. Người dùng cũng có thể chọn rời đi.
2. Giá trị trả về của callback đăng ký theo cách đó không phải yêu cầu hủy sự kiện. Handler cần gọi `preventDefault()`; nhánh `returnValue` trong demo phục vụ tương thích cũ, không tùy biến lời thoại.
3. Nhập liên tục đặt lại timer và tab có thể không được thực thi đúng lúc dự kiến. Muốn chặn khoảng mất dữ liệu dài phải có chính sách lưu khi đang hoạt động, chẳng hạn thêm khoảng lưu tối đa.
4. Cả hai gọi cùng hàm, hàm kiểm tra dirty và chỉ đổi mốc sau thành công. Sau lần ghi đầu, editor khớp mốc nên lần sau không có dữ liệu mới để ghi.
5. `true` là kết quả nhận vào hàng đợi gửi, không có nghĩa ứng dụng máy chủ chấp nhận bản cụ thể. Nhãn đồng bộ cần kết quả của giao thức lưu đúng snapshot.
6. `beforeunload` của cửa sổ có thể không chạy. View/router phải sở hữu việc lưu, kiểm tra dirty và xử lý lỗi trước khi tháo editor; không dựa vào việc tài liệu sẽ unload.

</details>

## Checklist trước khi xuất bản

- [ ] Xác định rõ đích của từng mốc lưu; nhãn local không được nói thay cho máy chủ.
- [ ] Kiểm tra sửa, hoàn tác và xóa hết đều cho dirty đúng với mốc đã lưu.
- [ ] Gắn listener khi dirty và gỡ khi sạch; không gắn lặp theo từng phím.
- [ ] Chỉ cập nhật mốc sau kết quả ghi thành công; lỗi giữ nội dung hiện tại.
- [ ] Timer chờ có thể hủy; đường Lưu ngay và hidden không để lại lượt ghi thừa.
- [ ] Thử storage bị từ chối, không chỉ lỗi giả lập; thông báo không nói thành công giả.
- [ ] Khôi phục có kiểm tra schema, kiểu và giới hạn; bản lỗi không bị tự xóa.
- [ ] Dùng thử điều hướng thật trên trình duyệt mục tiêu; không coi sự kiện tổng hợp là bằng chứng có hộp thoại.
- [ ] Sau khi trang sống được hiện lại, editor dirty không bị nạp đè từ storage.
- [ ] Với SPA, đường tháo view có trách nhiệm riêng đối với thay đổi chưa lưu.
- [ ] Nội dung thử không nhạy cảm; có chính sách khóa/giữ/xóa rõ nếu mở rộng nhiều tài khoản.
- [ ] Nếu có máy chủ, xác nhận cũ không làm sạch snapshot mới và không ghi lùi revision.

## Kết luận

Giảm mất dữ liệu bằng cách làm cho bản lưu theo sát công việc, không bằng cách cố thắng cuộc đua vào lúc trang biến mất. `beforeunload` chỉ là lớp cảnh báo có điều kiện. Lưu sớm, phân biệt rõ đích lưu, giữ dirty khi lỗi, khôi phục có kiểm tra và không xóa cơ hội lấy lại nội dung mới là các quyết định làm trình soạn đáng tin hơn.

## Tài liệu tham khảo

- [WHATWG HTML: BeforeUnloadEvent](https://html.spec.whatwg.org/multipage/nav-history-apis.html#the-beforeunloadevent-interface): tra hợp đồng hủy sự kiện và thuộc tính returnValue mang tính tương thích.
- [MDN: beforeunload event](https://developer.mozilla.org/en-US/docs/Web/API/Window/beforeunload_event): tra điều kiện tương tác, hộp thoại do trình duyệt quyết định và cách chỉ gắn listener khi cần.
- [MDN: visibilitychange event](https://developer.mozilla.org/en-US/docs/Web/API/Document/visibilitychange_event) và [pagehide event](https://developer.mozilla.org/en-US/docs/Web/API/Window/pagehide_event): đối chiếu điểm thử lưu sớm với giới hạn các tín hiệu vòng đời.
- [WHATWG HTML: Web storage](https://html.spec.whatwg.org/multipage/webstorage.html): tra getter, thao tác ghi, lỗi và việc nhiều tài liệu dùng chung vùng lưu.
- [MDN: Web Storage API](https://developer.mozilla.org/en-US/docs/Web/API/Web_Storage_API) và [localStorage](https://developer.mozilla.org/en-US/docs/Web/API/Window/localStorage): tra tính đồng bộ, phạm vi origin và giới hạn khi dùng URL file.
- [Chrome for Developers: Page Lifecycle API](https://developer.chrome.com/docs/web-platform/page-lifecycle-api): đối chiếu chính sách lưu sớm khi trang có thể bị đóng băng hoặc loại khỏi bộ nhớ; lưu ý phạm vi các tính năng riêng trình duyệt.
- [W3C Beacon, Editor’s Draft](https://w3c.github.io/beacon/#sendbeacon-method) và [MDN: sendBeacon](https://developer.mozilla.org/en-US/docs/Web/API/Navigator/sendBeacon): tra giá trị trả về hàng đợi, giới hạn và việc không có callback xác nhận ứng dụng.
- [MDN: Request.keepalive](https://developer.mozilla.org/en-US/docs/Web/API/Request/keepalive) và [storage event](https://developer.mozilla.org/en-US/docs/Web/API/Window/storage_event): tra vòng đời request cùng tín hiệu cập nhật giữa các tài liệu.
