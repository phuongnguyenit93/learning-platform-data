# Xác thực bất đồng bộ và hủy kết quả kiểm tra đã lỗi thời

> **Trọng tâm bài học:** Thiết kế xác thực bất đồng bộ để kết quả chỉ cập nhật đúng phiên dữ kiện và đúng instance còn hoạt động. **Nguyên tắc cốt lõi:** Debounce giảm số lượt bắt đầu, abort yêu cầu công việc hợp tác dừng, còn ticket kết hợp revision và snapshot mới quyết định callback nào được công bố.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt trách nhiệm của debounce, AbortController và kiểm tra quyền sở hữu bằng một lịch hoàn tất đảo thứ tự.
2. Thiết kế snapshot, revision và ticket để loại cả kết quả cũ lẫn kết quả của chuỗi quay về giá trị trước.
3. Cài đặt bộ kiểm tra mẫu hỗ trợ hủy, kết thúc Promise và dọn timer cùng listener ở mọi đường hoàn tất.
4. Tách trạng thái pending, invalid và error, đồng thời đồng bộ thông điệp custom với bằng chứng hiện hành.
5. Kiểm chứng cổng chốt, composition và vòng đời bằng các ca thử có đầu ra quan sát được.
6. Thiết kế phản hồi trạng thái không chiếm focus và xác định phần nào vẫn cần thử bằng trình duyệt, bộ gõ và công nghệ hỗ trợ thật.

Một trường có thể đúng định dạng ngay lúc nhập nhưng vẫn cần chờ một phép kiểm tra khác. Trong ứng dụng trình duyệt, khó khăn không chỉ là gọi một hàm `async`: người dùng có thể sửa tiếp, bắt đầu ghép chữ, thử lại hoặc rời view trước khi kết quả trở về.

Bài này dùng một bộ kiểm tra **hoàn toàn trong bộ nhớ** cho các mã kế hoạch học giả định. Không kiểm tra tài khoản, không gọi mạng, không đọc kho lưu trữ và không giữ lịch sử văn bản người dùng. Các mã mẫu, độ trễ và lỗi đều do bài tự định nghĩa. Mục tiêu là quan sát quyền cập nhật của từng lượt, không xây dựng một dịch vụ xác minh ngoài đời.

Bạn cần biết listener, Promise/`await`, timer và các ràng buộc cơ bản của control. Phần mã đầy đủ chạy độc lập; không cần một bài trước đó cung cấp biến hay máy chủ giả.

## 1. Kết quả đúng vẫn có thể thuộc sai dữ kiện

Giả sử người dùng chọn mã `cedar`, bắt đầu kiểm tra, rồi chuyển sang `meadow`:

| Lượt | Dữ kiện được chụp lúc bắt đầu | Thời gian mô phỏng | Kết quả |
| --- | --- | --- | --- |
| A | cedar | 1500 ms | Không áp dụng cho bộ mẫu |
| B | meadow | 250 ms | Áp dụng được |

Nếu B được tạo sau A nhưng hoàn thành trước, giao diện phải giữ kết luận của B. Một callback A vẫn có thể tính chính xác về cedar, nhưng không còn được phép gắn lỗi lên ô đang chứa meadow.

Đây là vấn đề **kết quả lỗi thời**, không nhất thiết là máy chủ trả sai hay Promise chạy sai. Thứ tự bắt đầu không bảo đảm thứ tự hoàn thành. Mỗi lời gọi `async` trả về Promise của riêng nó; `await` chỉ chờ trong luồng của lời gọi ấy, không tự tuần tự hóa các lần gọi khác. [MDN: async function](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Statements/async_function)

Ngay cả việc chỉ so chuỗi cũng chưa diễn đạt đầy đủ vòng đời:

1. Lượt A kiểm tra meadow.
2. Người dùng đổi sang stone.
3. Người dùng đổi lại meadow.
4. Lượt A trở về.

Chuỗi hiện tại giống chuỗi của A, nhưng người dùng đã bước qua một phiên chỉnh sửa khác. Nếu chính sách là chỉ nhận kết quả của phiên mới nhất, cần một số phiên bản hoặc danh tính lượt, không chỉ phép so `value === oldValue`.

Trong bài, mỗi lần nhận một thay đổi hay yêu cầu kiểm tra mới đều tăng `revision`. Mỗi tác vụ đang chạy còn có một object `ticket` riêng. Hai lớp này bổ sung nhau:

- Revision phân biệt các phiên dữ kiện, kể cả chuỗi quay về giá trị cũ.
- Ticket phân biệt hai lần thử cùng một phiên hay cùng một giá trị.
- Snapshot chuỗi giúp kiểm tra đầu vào chưa đổi bằng mã mà quên thông báo cho bộ điều khiển.
- Cờ `disposed` chấm dứt toàn bộ quyền của instance đã bị gỡ.

Các điều kiện trên là thiết kế của ví dụ, không phải tính năng mà một Promise tự cung cấp.

## 2. Tách ba công cụ thường bị dùng thay nhau

### Debounce giảm việc khởi động

Debounce trong bài đợi một khoảng ngừng nhập rồi mới chạy. Khi có dữ kiện mới, timer chưa chạy bị hủy và được thay bằng timer mới.

Nó không tự thu hồi một phép kiểm tra đã bắt đầu. Nếu A đã được gọi trước khi người dùng nhập B, chỉ `clearTimeout()` của khoảng đợi B không làm A biến mất. Ngoài ra, khoảng đợi 350 ms là chính sách lập lịch, không phải cam kết callback xuất hiện chính xác ở mili giây thứ 350. Trình duyệt có thể giao callback muộn hơn. [HTML Standard: Timers](https://html.spec.whatwg.org/multipage/timers-and-user-prompts.html#timers), [MDN: setTimeout](https://developer.mozilla.org/en-US/docs/Web/API/Window/setTimeout)

### Abort yêu cầu công việc hợp tác dừng

Chủ sở hữu tạo một AbortController cho mỗi lượt, đưa signal cho helper và gọi `abort()` khi lượt mất giá trị.

Signal không tự biết cách hủy mọi thư viện, timer hay tính toán. Hàm nhận signal phải có đường xử lý hủy; thao tác đã hoàn tất cũng không được quay ngược. Một signal đã aborted không được đặt lại để dùng cho lượt mới. [DOM Standard: Aborting ongoing activities](https://dom.spec.whatwg.org/#aborting-ongoing-activities)

### Kiểm tra quyền ngăn công bố kết quả cũ

Sau mỗi điểm chờ, callback đối chiếu ticket, revision, chuỗi và trạng thái instance trước khi ghi. Điều kiện này vẫn cần dù helper hỗ trợ abort.

Ví dụ có tùy chọn thử nghiệm **“Bộ mô phỏng bỏ qua yêu cầu hủy”**. Khi bật, các timer nhỏ của helper cũ có thể hoàn tất về mặt vật lý, nhưng kết quả không còn được công bố. Đây là một phép thử có kiểm soát trong bộ nhớ, không phải lời khuyên bỏ qua signal trong mã sản phẩm.

| Công cụ | Câu hỏi nó giải quyết | Nó không tự bảo đảm |
| --- | --- | --- |
| Debounce | Có cần bắt đầu ngay trong lúc đang nhập liên tiếp? | Việc đã bắt đầu sẽ dừng |
| AbortController | Có thể yêu cầu helper đang chạy hợp tác kết thúc? | Mọi helper đều nghe hoặc tác dụng đã xảy ra được hoàn tác |
| Ticket và revision | Callback này còn thuộc phiên được nhận kết quả? | Công việc vật lý cũ đã biến mất |
| Snapshot ở điểm chốt | Kết luận nào đã được dùng cho hành động cục bộ này? | Dữ kiện bên ngoài sẽ đúng mãi mãi |

Thiết kế tốt không phải chọn một trong ba dòng đầu. Nó dùng từng công cụ đúng trách nhiệm.

## 3. Trạng thái đang chờ không phải “đúng” cũng không phải “sai”

Một Boolean `isValid` không diễn tả được sự khác nhau giữa chưa kiểm tra, đang chờ và đã được kết luận không đạt.

Bộ điều khiển của bài có các trạng thái:

| Trạng thái | Ý nghĩa | Có chốt được không? |
| --- | --- | --- |
| idle | Chưa có kết luận hiện hành | Không |
| local-error | Chuỗi chưa đạt quy tắc cục bộ | Không |
| composing | Control đang trong phiên ghép chữ đã quan sát | Không |
| scheduled | Đang đợi hết khoảng debounce | Không |
| pending | Helper đang kiểm tra snapshot | Không |
| valid | Đã có kết luận đạt cho đúng revision và tùy chọn hiện tại | Có, nếu đối chiếu lại vẫn đúng |
| invalid | Helper đã kết luận không đạt cho đúng snapshot | Không |
| error | Không thu được kết luận đáng tin cậy từ lượt này | Không; có thể thử lại |
| suspended | Tài liệu đang qua đường pagehide của ví dụ | Không |
| disposed | Instance đã kết thúc | Không |

### Luồng nhận kết quả và thu hồi quyền

```mermaid
flowchart TD
    A["Dữ kiện đổi hoặc yêu cầu kiểm tra mới"] --> B["Tăng revision, thu hồi ticket và hủy việc cũ"]
    B --> C{"Đang ghép chữ hoặc tạm dừng?"}
    C -->|Có| D["Giữ trạng thái chờ phù hợp, không gọi helper"]
    C -->|Không| E{"Đạt quy tắc cục bộ?"}
    E -->|Không| F["local-error, không có quyền chốt"]
    E -->|Có| G["Debounce hoặc kiểm tra ngay"]
    G --> H["Chụp snapshot và tạo ticket mới"]
    H --> I["pending, gọi helper với signal riêng"]
    I --> J["Promise hoàn tất hoặc bị reject"]
    J --> K{"Ticket còn sở hữu đúng snapshot?"}
    K -->|Không| L["Bỏ kết quả cũ, không ghi giao diện lượt mới"]
    K -->|Có| M{"Có kết luận đúng hợp đồng?"}
    M -->|Không| N["error, cho phép thử lại"]
    M -->|Có| O{"Kết luận đạt?"}
    O -->|Không| P["invalid, đặt lỗi custom hiện hành"]
    O -->|Có| Q["valid, đối chiếu lại tại cổng chốt"]
```

Mũi tên hoàn tất không có nghĩa kết quả đương nhiên được nhận. Nhánh thu hồi có thể xảy ra trong lúc helper vẫn chạy; cổng quyền ở sau điểm chờ mới ngăn lượt cũ làm thay đổi UI. Sơ đồ mô tả quyết định chính; mã đầy đủ còn bảo vệ việc dọn slot trong `finally`.

Đừng biến lỗi của bộ kiểm tra thành lỗi nhập liệu. Trong mẫu, mã `fault` gây lỗi kỹ thuật giả định. Thông báo đúng là “chưa có kết luận, thử lại”, không phải “người dùng đã nhập sai”.

### Kết hợp với native validity

Control khai báo `required` và `pattern` để mô tả định dạng. Bộ điều khiển còn có hàm thuần kiểm tra cùng miền chuỗi trước khi gọi helper. Hàm này giúp đường cập nhật bằng mã và các phép thử không dựa riêng vào tương tác native.

`setCustomValidity()` chỉ được dùng khi helper trả một kết luận **không đạt hiện hành**. Khi dữ kiện đổi hoặc trước khi bắt đầu một phiên mới, bộ điều khiển xóa thông điệp custom do chính nó sở hữu. Chuỗi rỗng xóa thông điệp custom, không xóa required, pattern hay các quy tắc nghiệp vụ khác. [MDN: setCustomValidity](https://developer.mozilla.org/en-US/docs/Web/API/HTMLInputElement/setCustomValidity)

Trong các trạng thái pending và error, custom message của mẫu là rỗng. Vì vậy native `validity.valid` có thể true trong lúc ứng dụng **chưa cho chốt**. Cổng chốt phải xét thêm bằng chứng async, không chỉ màu viền hoặc native validity.

Thuộc tính `validity` phản ánh control hiện tại; giữ object đó trong một biến không tạo ra snapshot lịch sử. Snapshot được chốt ở đây chỉ chứa chuỗi mẫu, revision và số thứ tự chốt. [HTML Standard: Constraint validation API](https://html.spec.whatwg.org/multipage/form-control-infrastructure.html#the-constraint-validation-api)

## 4. Hợp đồng của bộ kiểm tra và bộ điều khiển

Helper của bài nhận một chuỗi và các tùy chọn:

```js
verifyLabel(value, {
  signal,
  ignoreAbort: false
});
```

Nó trả Promise của một object:

```js
{
  value: "meadow",
  ok: true,
  message: "Mã mẫu có thể dùng cho kế hoạch này."
}
```

Ý nghĩa các trường:

- `value`: chính chuỗi mà helper đã xét, không phải giá trị đọc lại ở cuối.
- `ok`: kết luận Boolean của bộ dữ kiện mẫu.
- `message`: thông báo công khai của chính lượt ấy.
- Promise bị reject: không có kết luận dùng được; đây là nhánh kỹ thuật riêng.

Bộ điều khiển kiểm tra hình dạng object trước khi nhận. Nó không dùng một object Promise, một chuỗi “true” hay một Boolean từ callback khác như một bằng chứng thay thế.

Trong một ứng dụng có nhiều field phụ thuộc nhau, snapshot cần chứa toàn bộ dữ kiện ảnh hưởng kết luận, chẳng hạn mã lộ trình và phiên bản bộ quy tắc. Không thêm một field vào request rồi quên thêm field đó vào điều kiện xác định kết quả còn hiện hành.

### Nguyên tắc thu hồi trước, báo hủy sau

Khi thay lượt, mẫu làm theo thứ tự:

1. Tăng revision.
2. Bỏ tham chiếu `active` của lượt cũ.
3. Hủy timer đang chờ và bỏ kết luận.
4. Xóa lỗi custom cũ do instance sở hữu.
5. Gọi abort trên controller cũ.

Đặt `active = null` trước abort quan trọng vì việc thông báo abort có thể chạy listener đồng bộ. Dù listener hoàn tất Promise ngay, continuation của lượt cũ không còn được coi là chủ sở hữu.

Khi mở lượt mới, tạo controller mới. Controller của vỏ giao diện khác controller của từng lần kiểm tra: thử lại chỉ hủy lượt, còn gỡ view mới hủy nhóm listener của cả vỏ.

## 5. Ví dụ hoàn chỉnh: mã kế hoạch cục bộ có kiểm tra chậm

### Dữ kiện và cách chạy

Tạo một file `async-validation-lab.html` chứa toàn bộ mã sau rồi mở bằng trình duyệt hiện đại. Đây là trang tĩnh tự chứa; mã không tải thư viện, không gửi request, không lưu dữ liệu.

Chỉ dùng các chuỗi mẫu công khai:

| Chuỗi | Hành vi của helper mẫu |
| --- | --- |
| meadow | Đạt, sau khoảng 250 ms |
| stone | Đạt, sau khoảng 600 ms |
| cedar | Không đạt, sau khoảng 1500 ms |
| fault | Lỗi kỹ thuật giả định, sau khoảng 500 ms |
| Chuỗi khác đúng dạng | Không đạt vì không thuộc bộ dữ kiện mẫu |
| Rỗng hoặc sai dạng | Không gọi helper |

Thời gian là dữ kiện thiết kế của bộ mô phỏng. Trong trình duyệt bận, callback có thể được thực thi muộn. Cổng nhận kết quả không dựa vào việc timer phải đúng giờ.

Nút **Chốt cục bộ** chỉ chụp một kết luận hiện hành trong bộ nhớ và hiển thị lại. Nó không gửi form, không dành mã, không tạo tài khoản và không làm thay đổi dữ liệu bên ngoài. Bản chốt cũ được giữ để đối chiếu khi người dùng sửa bản hiện tại.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Phòng thử xác thực bất đồng bộ</title>
  <style>
    body {
      max-width: 54rem;
      margin: 2rem auto;
      padding: 0 1rem;
      font: 1rem/1.6 system-ui, sans-serif;
    }
    label { display: block; margin-top: 1rem; }
    input[type="text"] { width: min(100%, 24rem); font: inherit; }
    button { margin: .5rem .4rem .3rem 0; font: inherit; }
    :focus-visible { outline: 3px solid #1b5ab8; outline-offset: 3px; }
    .error { color: #9f1717; min-height: 1.6em; }
    pre { white-space: pre-wrap; overflow-wrap: anywhere; background: #f2f4f8; padding: 1rem; }
    fieldset { margin-top: 1rem; }
  </style>
</head>
<body>
  <main>
    <h1>Xác thực mã kế hoạch mẫu</h1>
    <p>Phép thử ở trong bộ nhớ. Không nhập dữ liệu thật.</p>

    <section id="lab" aria-labelledby="lab-title">
      <h2 id="lab-title">Một trường, nhiều phiên kiểm tra</h2>

      <label for="plan-code">Mã mẫu</label>
      <input id="plan-code" data-code type="text"
        required pattern="[a-z]{3,12}" maxlength="12"
        autocomplete="off" spellcheck="false"
        aria-describedby="code-help code-error">
      <p id="code-help">
        Dùng 3–12 chữ thường a–z, không có khoảng trắng.
        Thử meadow, stone, cedar hoặc fault.
      </p>
      <p id="code-error" data-error class="error"></p>

      <fieldset>
        <legend>Các dữ kiện thử nghiệm công khai</legend>
        <button type="button" data-sample="cedar">Nạp cedar chậm</button>
        <button type="button" data-sample="meadow">Nạp meadow nhanh</button>
        <button type="button" data-sample="fault">Nạp lỗi giả định</button>
        <button type="button" data-sample="">Xóa ô mẫu</button>

        <label>
          <input type="checkbox" data-ignore>
          Bộ mô phỏng bỏ qua yêu cầu hủy, chỉ để thử kết quả đến muộn
        </label>
      </fieldset>

      <div>
        <button type="button" data-now>Kiểm tra ngay / thử lại</button>
        <button type="button" data-commit disabled>Chốt cục bộ</button>
        <button type="button" data-dispose>Gỡ bộ điều khiển</button>
      </div>

      <p data-status role="status" aria-atomic="true">Chưa kiểm tra.</p>
      <h3>Thông tin điều khiển hiện tại</h3>
      <pre data-debug></pre>
      <h3>Snapshot đã chốt gần nhất</h3>
      <pre data-accepted>Chưa chốt.</pre>
    </section>
  </main>

  <script>
    function waitForSample(ms, signal) {
      return new Promise((resolve, reject) => {
        let settled = false;
        let id = null;

        function finish(success, result) {
          if (settled) return;
          settled = true;
          if (id !== null) clearTimeout(id);
          signal?.removeEventListener("abort", onAbort);
          if (success) resolve(result);
          else reject(result);
        }

        function onAbort() {
          finish(false, signal.reason);
        }

        if (signal?.aborted) {
          reject(signal.reason);
          return;
        }

        id = setTimeout(() => finish(true), ms);
        signal?.addEventListener("abort", onAbort, { once: true });

        if (signal?.aborted) onAbort();
      });
    }

    async function verifyLabel(value, { signal, ignoreAbort }) {
      const delays = new Map([
        ["cedar", 1500],
        ["meadow", 250],
        ["stone", 600],
        ["fault", 500]
      ]);
      const ms = delays.get(value) ?? 400;

      await waitForSample(ms, ignoreAbort ? undefined : signal);

      if (!ignoreAbort) signal.throwIfAborted();

      if (value === "fault") {
        throw new Error("Bộ kiểm tra mẫu đang lỗi.");
      }

      const ok = value === "meadow" || value === "stone";

      return {
        value,
        ok,
        message: ok
          ? "Mã mẫu có thể dùng cho kế hoạch này."
          : "Mã không được chấp nhận trong bộ dữ kiện mẫu."
      };
    }

    function localIssue(value) {
      if (value === "") return "Nhập một mã mẫu trước khi kiểm tra.";
      if (!/^[a-z]{3,12}$/.test(value)) {
        return "Mã phải có 3–12 chữ thường a–z, không có khoảng trắng.";
      }
      return "";
    }

    function decodeReply(reply, expectedValue) {
      if (
        reply === null ||
        typeof reply !== "object" ||
        reply.value !== expectedValue ||
        typeof reply.ok !== "boolean" ||
        typeof reply.message !== "string" ||
        reply.message.length === 0
      ) {
        throw new Error("Kết quả mẫu không đúng hợp đồng.");
      }

      return {
        value: reply.value,
        ok: reply.ok,
        message: reply.message
      };
    }

    function mountAsyncValidation(root, {
      verify = verifyLabel,
      debounceMs = 350
    } = {}) {
      const code = root.querySelector("[data-code]");
      const ignore = root.querySelector("[data-ignore]");
      const error = root.querySelector("[data-error]");
      const status = root.querySelector("[data-status]");
      const debug = root.querySelector("[data-debug]");
      const accepted = root.querySelector("[data-accepted]");
      const now = root.querySelector("[data-now]");
      const commit = root.querySelector("[data-commit]");
      const disposeButton = root.querySelector("[data-dispose]");
      const samples = Array.from(root.querySelectorAll("[data-sample]"));

      const host = new AbortController();

      let disposed = false;
      let suspended = false;
      let composing = false;
      let revision = 0;
      let timer = null;
      let active = null;
      let verdict = null;
      let phase = "idle";
      let message = "Chưa kiểm tra. Chỉ dùng các mã mẫu được công bố.";
      let started = 0;
      let published = 0;
      let acceptedCount = 0;

      function ready() {
        return !disposed &&
          !suspended &&
          !composing &&
          phase === "valid" &&
          verdict !== null &&
          verdict.ok === true &&
          verdict.revision === revision &&
          verdict.value === code.value &&
          verdict.ignoreAbort === ignore.checked &&
          localIssue(code.value) === "" &&
          code.validity.valid;
      }

      function render() {
        if (disposed) {
          code.disabled = true;
          ignore.disabled = true;
          now.disabled = true;
          commit.disabled = true;
          disposeButton.disabled = true;
          for (const button of samples) button.disabled = true;
          code.removeAttribute("aria-busy");
          code.removeAttribute("aria-invalid");
          error.textContent = "";
          status.textContent = "Đã gỡ. Tải lại trang để tạo instance mới.";
          return;
        }

        error.textContent =
          phase === "local-error" || phase === "invalid" ? message : "";

        if (error.textContent) code.setAttribute("aria-invalid", "true");
        else code.removeAttribute("aria-invalid");

        code.setAttribute("aria-busy", String(phase === "pending"));
        status.textContent = message;

        now.disabled = suspended || composing || localIssue(code.value) !== "";
        commit.disabled = !ready();

        for (const button of samples) {
          button.disabled = suspended || composing;
        }
        ignore.disabled = suspended || composing;

        debug.textContent = JSON.stringify({
          phase,
          revision,
          started,
          published,
          hasTimer: timer !== null,
          hasActive: active !== null,
          canCommit: ready()
        }, null, 2);
      }

      function snapshotCurrent(ticket) {
        return !disposed &&
          !suspended &&
          !composing &&
          ticket.revision === revision &&
          ticket.value === code.value &&
          ticket.ignoreAbort === ignore.checked;
      }

      function owns(ticket) {
        return active === ticket &&
          !ticket.controller.signal.aborted &&
          snapshotCurrent(ticket);
      }

      function revoke() {
        const rev = ++revision;
        const previous = active;
        const previousTimer = timer;

        active = null;
        timer = null;
        verdict = null;

        if (previousTimer !== null) clearTimeout(previousTimer.id);
        code.setCustomValidity("");

        previous?.controller.abort();

        return rev;
      }

      async function run(snapshot) {
        if (!snapshotCurrent(snapshot)) return;

        const ticket = {
          ...snapshot,
          controller: new AbortController()
        };

        active = ticket;
        phase = "pending";
        message = "Đang kiểm tra mã mẫu; chưa thể chốt.";
        started += 1;
        render();

        try {
          const rawReply = await verify(ticket.value, {
            signal: ticket.controller.signal,
            ignoreAbort: ticket.ignoreAbort
          });

          if (!owns(ticket)) return;

          const reply = decodeReply(rawReply, ticket.value);

          if (!owns(ticket)) return;

          verdict = {
            ...reply,
            revision: ticket.revision,
            ignoreAbort: ticket.ignoreAbort
          };
          published += 1;

          if (reply.ok) {
            code.setCustomValidity("");
            phase = "valid";
            message = reply.message + " Có thể chốt cục bộ.";
          } else {
            code.setCustomValidity(reply.message);
            phase = "invalid";
            message = reply.message;
          }
        } catch (caught) {
          if (!owns(ticket)) return;

          verdict = null;
          code.setCustomValidity("");
          phase = "error";
          message = "Chưa có kết luận vì bộ kiểm tra mẫu gặp lỗi. Có thể thử lại.";
        } finally {
          if (!disposed && active === ticket) {
            active = null;

            if (!snapshotCurrent(ticket)) {
              verdict = null;
              code.setCustomValidity("");
              phase = "idle";
              message = "Dữ kiện đã đổi ngoài phiên này. Hãy kiểm tra lại.";
            }

            render();
          }
        }
      }

      function prepare(immediate = false) {
        if (disposed) return;

        const rev = revoke();
        if (disposed || revision !== rev) return;

        if (suspended) {
          phase = "suspended";
          message = "Đã tạm dừng kiểm tra trong đường rời tài liệu.";
          render();
          return;
        }

        if (composing) {
          phase = "composing";
          message = "Đang ghép chữ. Chưa chạy bộ kiểm tra mẫu.";
          render();
          return;
        }

        const value = code.value;
        const issue = localIssue(value);

        if (issue) {
          phase = "local-error";
          message = issue;
          render();
          return;
        }

        const snapshot = {
          revision: rev,
          value,
          ignoreAbort: ignore.checked
        };

        if (immediate) {
          void run(snapshot);
          return;
        }

        const scheduled = {
          ...snapshot,
          id: null
        };

        timer = scheduled;
        phase = "scheduled";
        message = "Đang đợi khoảng ngừng nhập; chưa có kết luận.";

        scheduled.id = setTimeout(() => {
          if (timer !== scheduled) return;
          timer = null;
          if (!snapshotCurrent(scheduled)) {
            phase = "idle";
            message = "Dữ kiện đã đổi ngoài phiên này. Hãy kiểm tra lại.";
            render();
            return;
          }
          void run(scheduled);
        }, debounceMs);

        render();
      }

      function setSample(value) {
        if (disposed || suspended || composing) return;
        if (typeof value !== "string") return;

        code.value = value;
        prepare();
      }

      function onInput(event) {
        if (disposed) return;
        if (event.isComposing) composing = true;
        prepare();
      }

      function onCompositionStart() {
        if (disposed) return;
        composing = true;
        prepare();
      }

      function onCompositionEnd() {
        if (disposed) return;
        composing = false;
        prepare();
      }

      function onCommit() {
        if (!ready()) return;

        acceptedCount += 1;

        const snapshot = Object.freeze({
          value: verdict.value,
          revision: verdict.revision,
          acceptedCount,
          scope: "Chỉ chốt trong bộ nhớ của trang mẫu"
        });

        accepted.textContent = JSON.stringify(snapshot, null, 2);
        status.textContent = "Đã chốt snapshot hiện hành trong bộ nhớ, không gửi dữ liệu.";
      }

      function onPageHide() {
        if (disposed) return;
        suspended = true;
        prepare();
      }

      function onPageShow() {
        if (disposed || !suspended) return;
        suspended = false;
        prepare();
      }

      function dispose() {
        if (disposed) return;

        disposed = true;
        revision += 1;

        const previous = active;
        const previousTimer = timer;

        active = null;
        timer = null;
        verdict = null;

        if (previousTimer !== null) clearTimeout(previousTimer.id);

        host.abort();
        previous?.controller.abort();

        code.setCustomValidity("");
        phase = "disposed";
        render();
      }

      function listen(target, type, handler) {
        target.addEventListener(type, handler, { signal: host.signal });
      }

      listen(code, "input", onInput);
      listen(code, "change", () => prepare());
      listen(code, "compositionstart", onCompositionStart);
      listen(code, "compositionend", onCompositionEnd);
      listen(ignore, "change", () => prepare());
      listen(now, "click", () => prepare(true));
      listen(commit, "click", onCommit);
      listen(disposeButton, "click", dispose);
      listen(window, "pagehide", onPageHide);
      listen(window, "pageshow", onPageShow);

      for (const button of samples) {
        listen(button, "click", () => setSample(button.dataset.sample));
      }

      code.setCustomValidity("");
      render();

      return Object.freeze({ dispose, setSample });
    }

    const lab = document.getElementById("lab");
    const controller = mountAsyncValidation(lab);
  </script>
</body>
</html>
```

### Điều gì được chụp, điều gì được đọc lại?

Chuỗi `ticket.value` được chụp trước khi gọi helper. Bộ điều khiển **không** đợi xong rồi lấy `code.value` để giả làm chuỗi đã kiểm tra.

Ngược lại, ngay trước khi nhận kết quả, nó cố ý đọc lại:

- instance có bị gỡ hoặc tạm dừng không;
- control có còn đang composition không;
- revision có còn khớp không;
- chuỗi hiện tại và tùy chọn của helper có còn bằng snapshot không;
- `active` có còn trỏ chính ticket ấy không;
- signal của ticket có bị abort không.

Snapshot trả lời “đã kiểm tra cái gì”. Đọc lại trả lời “còn được công bố ở đây không”. Không nên bỏ một trong hai rồi gọi chung là “đã xử lý race condition”.

### Vì sao finally cũng phải xét chủ sở hữu?

`finally` không chỉ chạy ở nhánh thành công. Nếu A bị hủy rồi B bắt đầu, `finally` của A vẫn có thể đến lượt sau đó.

Nếu A luôn viết `active = null` hoặc luôn mở khóa nút, nó có thể làm giao diện của B trông như đã xong. Trong mẫu, chỉ ticket đang bằng `active` mới được nhả slot và render cuối lượt.

Có một nhánh riêng cho dữ kiện bị đổi bằng mã mà không gọi `prepare()`: ticket vẫn đang giữ slot nhưng chuỗi không khớp. Nhánh cuối chỉ bỏ slot của chính nó và báo cần kiểm tra lại, không dùng câu trả lời cũ. Đây là lưới an toàn; đường cập nhật bằng mã bình thường vẫn nên gọi `setSample()` hoặc một hàm tương đương có đồng bộ revision.

### Vì sao helper tự dọn listener abort?

`waitForSample()` xử lý cả signal đã bị hủy trước lúc gọi và tín hiệu đến trong lúc đợi. Khi timer hoàn tất bình thường, nó gỡ listener abort. Chỉ dùng `{ once: true }` không dọn listener của một signal chưa từng abort. Một Promise hỗ trợ hủy cần kết thúc bằng resolve hoặc reject theo hợp đồng, không chỉ xóa timer rồi để Promise treo mãi. [MDN: Implementing an abortable API](https://developer.mozilla.org/en-US/docs/Web/API/AbortSignal#implementing_an_abortable_api)

Tùy chọn bỏ qua abort chỉ đổi helper mô phỏng, không đổi điều kiện `owns()` của ứng dụng. Nhờ vậy, có thể chứng minh hai hợp đồng độc lập: công việc hợp tác kết thúc sớm và callback không còn quyền ghi.

### Vì sao không dùng form submit trong phòng thử?

Bài tập chỉ cần chứng minh điều kiện nhận kết quả và chụp kết luận. Các nút đều là `type="button"`; mẫu không có form gửi hay endpoint. Nút Chốt cục bộ phải đối chiếu trạng thái async của chính bộ điều khiển, không mượn một Boolean từ native validation để suy ra đã kiểm tra chậm.

Khi tích hợp vào một form thật, handler của đúng form là một ranh giới nghiệp vụ khác: phải thu dữ kiện đúng lúc, kiểm tra mọi phụ thuộc và chờ một kết luận hiện hành theo chính sách rõ ràng. Không coi handler async là thứ làm trình duyệt tự chờ một Promise trước hành vi mặc định.

## 6. Thử từng đường đi bằng đầu ra quan sát được

Mỗi ca dưới đây bắt đầu bằng một lần tải lại trang, trừ khi nêu rõ tiếp tục trong cùng ca. Chỉ dùng nút và mã mẫu; không cần nhập nội dung thật.

### Ca A: đường thành công bình thường

1. Bấm Nạp meadow nhanh.
2. Trong khoảng debounce, trạng thái là scheduled; chưa chốt được.
3. Khi helper chạy, trạng thái là pending.
4. Sau khi helper hoàn tất và callback được giao, trạng thái là valid; nút chốt được mở.
5. Bấm Chốt cục bộ.

Kết quả: `started = 1`, `published = 1` và snapshot đầu tiên chứa meadow. Chuyển sang cedar sau đó không thay snapshot đã chốt này. Snapshot lịch sử và bản đang kiểm tra là hai lớp.

Nếu dùng nút Kiểm tra ngay sau khi nạp, có thể tạo revision khác và đổi số lần lập lịch; không cộng lẫn cách làm ấy vào kỳ vọng của ca A.

### Ca B: kết quả cũ trở về sau kết quả mới

1. Bật tùy chọn bộ mô phỏng bỏ qua hủy.
2. Bấm Nạp cedar chậm.
3. Đợi thông tin hiện tại báo `phase: "pending"` và `started: 1`.
4. Bấm Nạp meadow nhanh.
5. Đợi meadow đạt.
6. Tiếp tục đợi qua lúc timer cedar đã có cơ hội hoàn tất.

Kết quả: giao diện vẫn valid cho meadow; không xuất hiện lỗi cedar. `started = 2` nhưng `published = 1` vì cedar không được công bố. Cổng chốt không nhìn đơn thuần vào callback về muộn nhất.

Không đặt tiêu chí “phải chờ đúng 1500 ms theo đồng hồ”. Quan sát trạng thái và thứ tự hoàn tất; timer có thể muộn trên tab bận hoặc nền.

### Ca C: lỗi kỹ thuật không được gọi là dữ kiện sai

1. Bấm Nạp lỗi giả định.
2. Đợi helper chạy và kết thúc.
3. Quan sát trạng thái, aria-invalid và nút chốt.
4. Bấm Kiểm tra ngay / thử lại.

Kết quả của lượt đầu: phase error, không có kết luận, không chốt được. Không có custom error nghiệp vụ gắn vào field. Thử lại tạo controller và ticket mới; với bộ dữ kiện cố định này, fault tiếp tục gây lỗi. “Có nút thử lại” không phải cam kết lần thử sau chắc chắn thành công.

Bấm Nạp meadow nhanh để kiểm chứng đường phục hồi sau một lỗi kỹ thuật. Không cần tải lại toàn bộ view.

### Ca D: xóa hoặc sửa thành dữ kiện không hợp lệ

1. Bật chế độ bỏ qua hủy rồi bắt đầu cedar.
2. Khi pending, bấm Xóa ô mẫu.
3. Đợi lượt cedar cũ hoàn tất.

Kết quả: phase local-error, không gọi helper mới cho chuỗi rỗng, không được chốt. Kết quả cedar không được biến thành lỗi của ô rỗng.

Một ca độc lập khác là nhập `a!`. Đầu ra cục bộ phải yêu cầu 3–12 chữ thường; không có một yêu cầu kiểm tra chậm dành cho a!.

### Ca E: cùng chuỗi, phiên khác

Bật chế độ bỏ qua hủy. Bắt đầu meadow, khi pending đổi sang stone rồi trở lại meadow trước khi lượt đầu về. Kết luận chỉ được nhận từ ticket hiện hành. Không dùng kết quả cũ chỉ vì chuỗi cuối lại giống ban đầu.

Trong phép thử tay, khó bảo đảm đúng thứ tự ở mọi máy. Dùng helper được điều khiển trong bài thực hành để hoàn tất từng Promise theo thứ tự xác định. Đó là bằng chứng về logic ứng dụng; không phải bằng chứng về lịch timer thật.

### Ca F: ghép chữ và bản hiện tại

Mã hợp lệ của bộ mẫu chỉ là ASCII, nhưng control vẫn phải tôn trọng bộ gõ. Trong phiên composition được trình duyệt thông báo, mẫu không gọi helper mới hoặc thay `value`. Khi composition kết thúc, bộ điều khiển đọc toàn bộ giá trị hiện tại và xét lại định dạng.

Không dựng chuỗi từ `keydown` hay từ riêng dữ liệu của một composition event. `input` là tín hiệu đọc giá trị control đã được chỉnh sửa; cập nhật value bằng mã lại cần đường đồng bộ chủ động. [MDN: input event](https://developer.mozilla.org/en-US/docs/Web/API/Element/input_event), [MDN: compositionend](https://developer.mozilla.org/en-US/docs/Web/API/Element/compositionend_event)

Mục tiêu của phép thử IME ở đây là không chạy sai lúc đang ghép và không phá control, không phải làm từ tiếng Việt trở thành một mã được bộ mẫu chấp nhận.

### Ca G: gỡ giữa lúc đang chờ

1. Bật chế độ bỏ qua hủy.
2. Bắt đầu cedar và đợi pending.
3. Bấm Gỡ bộ điều khiển.
4. Đợi qua cơ hội hoàn tất của helper.

Kết quả: trạng thái gỡ được giữ, không có thông báo cũ đến muộn, nút không mở lại. HTML và snapshot chốt trước đó vẫn đọc được. Muốn thử một instance mới, tải lại trang; controller đã abort không được tái sử dụng.

Đường pagehide trong mẫu chỉ thu hồi lượt và đánh dấu suspended; đường pageshow tương ứng khởi động lại kiểm tra hiện tại. Nó không gọi toàn bộ hàm mount thêm lần nữa. Đây không phải cam kết pagehide sẽ là callback cuối trong mọi lần đóng trình duyệt.

## 7. Phản hồi tiếp cận được và không lấy mất quyền nhập

Báo đang chờ bằng chữ, không chỉ bằng spinner hoặc đổi màu. Mẫu dùng vùng `role="status"` cho thay đổi kết quả của thao tác mà không chuyển focus tới vùng ấy. Đây là hướng thiết kế phù hợp với thông báo trạng thái không nhận focus; việc đọc thực tế vẫn cần kiểm thử với tổ hợp trình duyệt và công nghệ hỗ trợ mục tiêu. [W3C WAI: Status Messages](https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html)

Các quyết định cụ thể trong mẫu:

- Không disabled ô mã trong lúc pending: người dùng vẫn sửa được, và sửa đồng nghĩa thu hồi lượt cũ.
- Chỉ nút Chốt cục bộ bị khóa vì chưa có bằng chứng hiện hành.
- Một đoạn trợ giúp nêu dữ kiện thử và định dạng, đoạn lỗi gắn qua `aria-describedby`.
- Chỉ đánh dấu `aria-invalid` khi có lỗi định dạng hoặc kết luận không đạt hiện hành; lỗi dịch vụ không kết tội dữ kiện.
- Không gọi `reportValidity()` sau mỗi phím hay ngay khi một callback cũ trở về.
- Không tự focus ô nhập trong callback async. Người dùng có thể đã chuyển sang điều khiển khác.
- Phần debug không phải live region; số revision không được đọc lại thành một chuỗi thông báo ồn ào.
- Nội dung được render bằng `textContent`. Không cần diễn giải thông báo của bộ mẫu như HTML.

Một thông báo valid phải nói rõ phạm vi: mã được bộ dữ kiện của lần kiểm tra chấp nhận. Không viết “đã lưu thành công” khi mới kiểm tra, hoặc “đã đặt mã” khi nút chỉ chụp một record trong bộ nhớ.

## 8. Khi thay helper mẫu bằng tích hợp thực tế

Phần này nói về ranh giới thiết kế; phòng thử không gửi request.

### Dữ kiện nào làm một câu trả lời hết hạn?

Đừng chỉ đưa chuỗi field vào danh tính. Có thể còn có mã loại biểu mẫu, lựa chọn phụ thuộc hoặc phiên bản quy tắc. Nếu một phụ thuộc thay đổi, thu hồi kết luận và kiểm tra lại dữ kiện hợp lệ hiện tại.

Một kết quả từng hợp lệ cũng có thể cần thời hạn. Nếu áp dụng cache, khóa cache phải mô tả đúng phụ thuộc và quy tắc; cần chính sách hết hạn. Không dùng một Map tồn tại mãi như lời bảo đảm dữ kiện bên ngoài không đổi. Mẫu cố ý không dùng cache để đường quyền sở hữu dễ quan sát.

### Lỗi hủy và lỗi thật

Signal của lượt đã bị thu hồi là thông tin về vòng đời. Đừng hiển thị một cảnh báo đỏ cho mỗi lần người dùng nhập tiếp. Tuy nhiên, cũng không được nuốt mọi lỗi bằng cách gọi chúng là abort.

Trong mẫu, nhánh catch trước hết kiểm tra quyền của ticket. Callback không còn quyền thì không sửa UI, dù lý do hoàn tất là resolve hay reject. Nếu ticket hiện hành bị lỗi, ứng dụng hiện trạng thái error riêng. Khi một tích hợp thật có thêm timeout do chính sách riêng, thông báo cần phân biệt hết thời gian với dữ kiện bị từ chối.

Không so riêng `error.name === "AbortError"` rồi suy rằng mọi việc đã ổn: API có thể reject bằng lý do khác và một abort reason có thể do caller đặt. Bản chất cần giữ là ai đã thu hồi lượt, không chỉ tên một Error. [MDN: AbortSignal](https://developer.mozilla.org/en-US/docs/Web/API/AbortSignal), [MDN: throwIfAborted](https://developer.mozilla.org/en-US/docs/Web/API/AbortSignal/throwIfAborted)

### Cổng chốt không phải cổng bảo đảm của bên nhận

Trong mẫu, valid chỉ cho phép chụp cục bộ. Ở hệ thống thật, dữ kiện có thể thay đổi sau khi kiểm tra. Phía tiếp nhận vẫn phải kiểm tra các quy tắc và quyền phù hợp tại lúc xử lý; kết luận trình duyệt chủ yếu giúp người dùng phát hiện vấn đề sớm.

Không đưa vào bản nháp, URL hay log những field không cần cho phép kiểm tra. Dữ liệu tối thiểu là một quyết định ngay khi thiết kế hợp đồng, không phải công việc dọn dẹp sau khi đã gửi dư.

### Kết quả đến sau khi thay view

Cùng một ID HTML không chứng minh đó vẫn là cùng instance. Nếu router tháo view cũ rồi tạo node mới, closure cũ vẫn có thể giữ tham chiếu. Hãy gọi dispose ở điểm kết thúc của view và tạo chủ sở hữu mới cho view mới.

Hai instance độc lập không dùng chung một biến `active` toàn cục. Nếu không, nhập ở một form có thể hủy hoặc mở khóa form khác. Bộ điều khiển của bài giữ toàn bộ trạng thái trong closure của một lần mount.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Câu hỏi cần kiểm tra | Nguyên nhân và hệ quả | Cách sửa cụ thể |
| --- | --- | --- | --- |
| Ô mới nhận lỗi của chuỗi cũ | Callback có so ticket, revision và snapshot ngay trước ghi không? | Nhận mọi Promise hoàn tất khiến cedar cũ gắn lỗi lên meadow mới. | Chụp dữ kiện trước await; gọi owns(ticket) trước nhận reply, catch và mọi cập nhật phụ thuộc kết quả. |
| Pending cũ làm nút mới mở lại | finally có vô điều kiện nhả active hoặc đổi disabled không? | Lượt A dọn trạng thái toàn cục trong khi B còn đang chạy. | Chỉ nhả slot khi active === ticket; tính lại quyền chốt từ bằng chứng thay vì bật nút vô điều kiện. |
| Gõ liên tục vẫn khởi động quá nhiều lượt | Có hủy đúng timer record chưa chạy hay chỉ hủy yêu cầu đã chạy? | Abort không thay thế việc hủy timer debounce; callback đợi cũ vẫn khởi động việc thừa. | Giữ danh tính record timer, clearTimeout(record.id), đặt timer = null và kiểm tra record trước run. |
| Helper không kết thúc khi abort | Có dọn timer và settle Promise, hay chỉ clearTimeout? | Chỉ xóa timer làm Promise chờ mãi; listener còn giữ tham chiếu không cần thiết. | Khi abort, clear timer, gỡ listener và reject bằng signal.reason; khi resolve cũng gỡ listener. |
| Lỗi kỹ thuật làm field bị đánh dấu sai | Có tách trạng thái error khỏi invalid không? | Reject không chứng minh dữ kiện bị từ chối; người dùng bị yêu cầu sửa một giá trị chưa hề có kết luận. | Dùng error riêng, không đặt custom error nghiệp vụ; khóa chốt và cho thử lại bằng ticket mới. |
| Mọi giá trị đều không đạt sau một lỗi | Custom message cũ có được xóa ở đầu phiên mới không? | Thông điệp custom không rỗng tiếp tục giữ customError dù chuỗi đã thay. | Chủ sở hữu xóa bằng setCustomValidity("") khi thu hồi; chỉ đặt lại lỗi từ kết luận không đạt còn hiện hành. |
| Giá trị đổi bằng mã nhưng nút chốt vẫn trông được mở | Đường cập nhật có gọi bộ điều khiển không, và handler chốt có đối chiếu lại không? | Gán value không tự phát input; verdict có thể mô tả chuỗi trước đó. | Đi qua setSample hoặc API cập nhật tương đương; ready() phải so lại value, phụ thuộc và revision ngay tại onCommit. |
| Không gõ được trong lúc pending | Có disabled control chỉ để tránh sửa thay vì hỗ trợ thu hồi lượt không? | Khóa control né cạnh tranh nhưng cản người dùng chỉnh dữ kiện và không giải quyết callback cũ sau thay view. | Giữ field nhập được; sửa tiếp thu hồi lượt. Chỉ khóa thao tác cần kết luận hiện hành như chốt. |
| Thông báo cũ xuất hiện sau khi đóng view | Có disposed guard và ownership guard ở cả success, catch lẫn finally không? | Closure cũ vẫn sống sau khi view bị gỡ; chỉ xóa node không thu hồi callback. | Dispose instance, tăng revision, bỏ active trước abort và hủy nhóm listener; không mount chồng vào cùng view. |
| Chạy trong test nhưng sai với IME | Test có dùng bộ gõ thật, dán và ranh giới composition hay chỉ phát event tổng hợp? | Mock không tái tạo đầy đủ chỉnh sửa native; kiểm tra giữa phiên ghép có thể phản hồi quá sớm. | Theo dõi composition, đọc toàn bộ value khi kết thúc; thêm ca thử với bộ gõ thật và ghi rõ môi trường thử. |

Tăng debounce từ 350 lên 1500 ms có thể làm lỗi khó tái hiện hơn nhưng không chứng minh nó đã được sửa. Đổi tốc độ mạng hoặc timer cũng không thay thế được hợp đồng quyền cập nhật.

Phân biệt bằng chứng:

- Kiểm tra cú pháp chứng minh script được parser chấp nhận, không chứng minh UI đúng.
- Test helper thuần chứng minh model theo dữ kiện kiểm soát.
- Mock kiểm soát thứ tự giúp chứng minh callback cũ không được ghi.
- Trình duyệt thật mới cho bằng chứng về native validity, focus, IME và thông báo tiếp cận được trong môi trường ấy.

## Bài thực hành

Các bài độc lập. Dùng bản HTML gốc mới hoặc fixture mới; không cộng dồn số lượt hay trạng thái của bài trước. Không cần máy chủ hay tài khoản.

### Bài 1. Phân biệt giảm việc với nhận đúng việc

Cho các dữ kiện lập lịch giả định:

- Debounce bằng 350 ms.
- Nhập cedar ở mốc 0.
- Timer của cedar thực sự được giao ở mốc 350 và bắt đầu helper.
- Nhập meadow ở mốc 500.
- Timer của meadow thực sự được giao ở mốc 850.
- Helper meadow hoàn tất ở mốc 1100.
- Helper cedar không nghe abort và hoàn tất ở mốc 1850.

Yêu cầu: lập bảng phase theo các mốc, số started, số published và quyền chốt cuối cùng. Giải thích vì sao clearTimeout không thể thu hồi phần cedar đã bắt đầu và điều kiện nào loại kết quả cedar.

Các mốc trên là dữ kiện của bài tính, không phải kỳ vọng timer thật luôn đúng thời gian đó.

### Bài 2. Hoàn tất Promise theo thứ tự ngược

Trong một bản thử riêng, truyền vào mount helper có Promise do test giữ:

```js
function controlledVerifier() {
  const calls = [];

  function verify(value, options) {
    return new Promise((resolve, reject) => {
      calls.push({ value, options, resolve, reject });
    });
  }

  return { calls, verify };
}
```

Dùng một root mới, gọi `mountAsyncValidation(root, { verify: fixture.verify })`. Tạo lượt A cho cedar và lượt B cho meadow bằng đường Kiểm tra ngay, rồi hoàn tất B trước A.

Yêu cầu:

1. Resolve B bằng object đúng hợp đồng, ok true.
2. Resolve A bằng object đúng hợp đồng, ok false.
3. Sau từng continuation, kiểm tra giao diện, published và quyền chốt.
4. Làm một ca độc lập nữa: reject A sau khi B đã được nhận.

Đầu ra mong muốn ở cả hai ca: kết luận của B không bị thay, không có cảnh báo kỹ thuật từ A. Helper cố ý không nghe signal; test chỉ chứng minh ownership, không chứng minh abort đã làm công việc vật lý dừng.

### Bài 3. Thử sự khác nhau giữa cùng giá trị và cùng phiên

Dùng controlledVerifier mới. Tạo A cho meadow, thay dữ kiện sang stone rồi trở lại meadow, tạo B cho meadow và hoàn tất A trước.

Yêu cầu: chứng minh A vẫn không được nhận dù cùng value. Chỉ khi B hoàn tất đúng hợp đồng thì nút chốt mới mở. Nêu các trường của bằng chứng và các phép đối chiếu cần giữ nếu thêm một select “loại kế hoạch” vào trang.

Không sửa control bằng mã rồi quên gọi đường prepare; nếu test trực tiếp API `setSample` thì mỗi lần thay đã thông báo cho bộ điều khiển.

### Bài 4. Chứng minh helper biết hủy thật sự settle

Kiểm thử `waitForSample` với timer giả có thể đếm task:

- Signal đã aborted trước lúc gọi: Promise reject theo reason, không xếp timer.
- Signal abort khi timer đang chờ: timer bị dọn, Promise reject, listener không còn.
- Timer hoàn tất bình thường: Promise resolve, listener abort được dọn.
- Gọi abort sau khi đã resolve: không tạo một kết quả UI thứ hai.
- Hủy view khi một verifier không hợp tác còn chờ: resolve hoặc reject về sau không được thay thông báo gỡ.

Tách số task vật lý còn chờ khỏi số kết quả được ứng dụng nhận. Không biến “không có thay đổi nhìn thấy” thành bằng chứng duy nhất rằng mọi listener đã được gỡ.

### Bài 5. Đặt quy tắc chốt cho cả biểu mẫu

Thiết kế bằng mã giả một form có hai field cần kiểm tra bất đồng bộ và một field đồng bộ. Nêu rõ:

- trạng thái nào cho phép nút chốt;
- dữ kiện phụ thuộc nào làm cả hai kết luận hết hạn;
- lúc nào được chụp snapshot gửi;
- field nào nhận lỗi và ai sở hữu thông điệp custom;
- việc nào bị thu hồi khi sửa tiếp hoặc rời view;
- kết luận kiểm tra trước không thay cho trách nhiệm nào của bên tiếp nhận.

Không cần thực hiện gửi mạng. Đầu ra là mô hình trạng thái, điều kiện nhận kết quả và ít nhất hai ca lỗi thời có thứ tự hoàn tất xác định.

### Đáp án gợi ý cho bài thực hành

<details>
<summary>Mở đáp án 5 bài thực hành</summary>

**Bài 1.**

Bảng dưới tính sau khi callback và continuation tương ứng đã được xử lý. Ban đầu bộ đếm bằng 0; các mốc thời gian là giả định đã cho, không phải lời bảo đảm timer thật.

| Mốc | Phase hiện hành | started | published | Chốt được? |
| --- | --- | ---: | ---: | --- |
| 0 | scheduled cho cedar | 0 | 0 | Không |
| 350 | pending cho cedar | 1 | 0 | Không |
| 500 | scheduled cho meadow; A bị thu hồi | 1 | 0 | Không |
| 850 | pending cho meadow | 2 | 0 | Không |
| 1100 | valid cho meadow | 2 | 1 | Có |
| 1850 | Vẫn valid cho meadow | 2 | 1 | Có |

Ở mốc 500, timer cedar đã chạy nên clearTimeout không thể rút lại lời gọi helper đã khởi động. Revision mới và việc thay active làm owns(A) sai; A không được công bố ở cả success, catch lẫn phần dọn trạng thái của lượt mới. Nếu có một chỉnh sửa khác sau mốc 1100, phải tính lại quyền chốt, không giữ chữ “Có” từ bảng này.

**Bài 2.**

Trong bản HTML thử riêng, thay phần khởi tạo cuối script bằng việc tạo fixture rồi truyền `fixture.verify` vào mount; không giữ thêm một lần mount gốc. Dùng `setSample("cedar")` rồi bấm Kiểm tra ngay để có A; làm tương tự với meadow để có B. Mỗi lần kiểm tra ngay hủy timer debounce của chính phiên đợi trước đó, nên sau hai lượt chỉ có hai lời gọi được khởi động.

- Sau khi A rồi B được tạo: hai records trong calls, started bằng 2, published bằng 0, phase pending cho B; signal của A đã aborted.
- Resolve B bằng `{ value: "meadow", ok: true, message: "Mã mẫu đạt." }`, rồi nhường lượt cho Promise continuation: phase valid, published bằng 1, canCommit true, custom message rỗng.
- Resolve A bằng `{ value: "cedar", ok: false, message: "Mã mẫu không đạt." }` và nhường lượt: các giá trị hiện hành trên không đổi. Field vẫn meadow và không có lỗi cedar.
- Với fixture hoàn toàn mới, lặp lại nhưng reject A bằng một Error sau khi B đã được nhận: phase vẫn valid, published vẫn 1, không có thông báo error của A.

Không chỉ kiểm tra dòng thông báo: đối chiếu thêm nút chốt, custom validity và bộ đếm để phát hiện finally cũ làm thay đổi trạng thái. Fixture không xử lý abort, vì vậy signal đã aborted không chứng minh Promise A đã dừng.

**Bài 3.**

Dùng `setSample("meadow")` rồi Kiểm tra ngay để tạo A. Sau đó `setSample("stone")`, ngay lập tức `setSample("meadow")` rồi Kiểm tra ngay để tạo B, không cho các timer stone/meadow trung gian chạy. Kết quả có hai calls, started bằng 2; revision của B lớn hơn A dù cùng value meadow.

Hoàn tất A trước bằng reply đạt đúng hợp đồng: published vẫn 0, phase vẫn pending cho B và nút chốt còn khóa. Hoàn tất B: published thành 1, phase valid và cổng chốt mở. So value đơn thuần sẽ bỏ sót lịch meadow → stone → meadow; active === ticket và revision mới loại đúng A.

Nếu thêm select loại kế hoạch, snapshot và verdict phải chứa cả loại đã chọn; thay select thu hồi lượt. Kiểm tra snapshot hiện hành và ready() cùng so select hiện tại với giá trị đã chụp, còn helper nhận đúng loại ấy. Khóa cache, nếu bổ sung, cũng phải bao gồm phụ thuộc này; không chỉ bổ sung field vào tham số gọi helper.

**Bài 4.**

Theo dõi cả trạng thái Promise, số timer và listener; gắn nhánh reject cho Promise ngay khi tạo để phép thử hủy không gây rejection không được xử lý.

| Đầu vào / thao tác | Kết quả Promise | Tài nguyên cần xác nhận |
| --- | --- | --- |
| Controller đã abort với reason mẫu trước khi gọi | Reject bằng đúng reason đó | Không tạo timer, không gắn listener mới |
| Abort khi timer đang chờ | Reject một lần bằng signal.reason | Timer bị xóa; listener abort được gỡ |
| Cho timer hoàn tất bình thường | Resolve một lần | Timer không còn; listener abort được gỡ dù chưa có abort |
| Abort sau khi Promise đã resolve | Vẫn giữ lần resolve ban đầu | Không phát sinh công việc hay công bố UI thứ hai |
| Dispose khi controlledVerifier còn chờ rồi resolve/reject nó | Promise helper có thể hoàn tất, nhưng bộ điều khiển không nhận | Trạng thái gỡ được giữ; không mở nút, không đổi thông báo hoặc snapshot chốt |

Có thể bọc signal thử để đếm add/remove listener, hoặc dùng công cụ theo dõi tương đương của test. “Promise chỉ settle một lần” chưa đủ chứng minh cleanup: listener có thể vẫn tồn tại mà không đổi kết quả Promise. Dispose thu hồi quyền UI ngay cả khi helper không chịu dừng; hai khía cạnh phải được kiểm tra riêng.

**Bài 5.**

Một mô hình hợp lệ dùng revision chung cho phiên form và ticket riêng cho từng phép kiểm tra. Ví dụ hai mã giả định `routeCode`, `materialCode` phụ thuộc select `planType`; field đồng bộ là `sessionCount`. Không thực hiện gửi mạng.

```text
Khi một dữ kiện đầu vào thay đổi:
  tăng formRevision
  thu hồi ticket đang chạy của cả hai field và xóa verdict của phiên cũ
  chỉ xóa thông điệp custom do từng bộ điều khiển sở hữu
  kiểm tra đồng bộ; nếu đạt thì lập lịch hai lượt với snapshot đầy đủ

Khi một lượt hoàn tất:
  chỉ nhận nếu instance còn sống, ticket còn sở hữu,
  formRevision còn khớp và mọi dữ kiện snapshot chưa đổi
  reply không đạt -> invalid của field tương ứng
  lỗi kỹ thuật -> error của lượt, không kết tội field
  reply đạt -> giữ verdict kèm snapshot và revision

Khi yêu cầu chốt:
  chỉ tiếp tục nếu sessionCount đạt quy tắc đồng bộ,
  cả hai verdict đạt và cùng thuộc phiên form hiện tại,
  không đang pending/composition/suspended/disposed
  đối chiếu lại toàn bộ dữ kiện rồi chụp một snapshot bất biến trong cùng lượt xử lý
  chỉ hiển thị snapshot cục bộ trong phạm vi bài tập

Khi rời view:
  kết thúc instance, thu hồi mọi ticket/timer và gỡ listener
```

Hai ca nghiệm thu độc lập:

1. Hai lượt của phiên R bắt đầu; đổi planType tạo phiên R+1. Cho cả hai lượt R+1 đạt trước, rồi một lượt R trả không đạt: chỉ giữ hai verdict R+1, không gắn lỗi cũ.
2. routeCode của phiên R đã đạt, materialCode còn pending; sửa sessionCount tạo R+1 rồi cho materialCode R đạt: không chốt, vì hai verdict không tạo thành bằng chứng cho một phiên chung.

Cách tăng revision chung có thể kiểm tra lại nhiều hơn cần thiết nhưng dễ chứng minh đúng. Nếu tối ưu theo đồ thị phụ thuộc, mỗi lần thay đổi vẫn phải thu hồi chính xác mọi verdict bị ảnh hưởng. Ở hệ thống thật, bên tiếp nhận vẫn kiểm tra quy tắc và quyền tại lúc xử lý; snapshot trình duyệt không phải sự đặt chỗ hay cam kết dữ kiện ngoài trang sẽ giữ nguyên.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao thêm await trong mỗi listener không làm các lần người dùng chỉnh sửa được xử lý tuần tự?
2. AbortController có bảo đảm helper bất kỳ ngừng chạy và hoàn tác tác dụng đã xảy ra không?
3. Vì sao field có native validity.valid bằng true nhưng vẫn không được chốt trong lúc pending?
4. Sau chuỗi meadow → stone → meadow, so chuỗi hiện tại với value của lượt đầu còn thiếu thông tin gì?
5. Vì sao finally cũ cũng phải được kiểm tra quyền sở hữu, ngay cả khi success và catch đã có guard?
6. Gán code.value bằng mã và phát sinh input do người dùng khác nhau ở điểm nào đối với revision?
7. Vì sao vùng role="status" không thay thế việc kiểm thử với trình duyệt và công nghệ hỗ trợ thật?

<details>
<summary>Mở đáp án 7 câu hỏi tự kiểm tra</summary>

1. Mỗi lần gọi hàm async có Promise và continuation riêng. await chỉ tạm dừng chính lần gọi đó; listener tiếp theo vẫn có thể bắt đầu trước khi lần trước hoàn tất, nên phải kiểm soát quyền nhận kết quả.
2. Không. Signal là cơ chế thông báo cho API hợp tác; helper phải chủ động quan sát và dọn công việc của nó. Abort không quay ngược tác dụng đã hoàn thành, vì vậy ownership vẫn cần ngay cả khi đã yêu cầu hủy.
3. Native validity chỉ phản ánh các ràng buộc native và custom message hiện có. Mẫu không dùng custom error để biểu diễn pending; ready() còn đòi verdict đạt đúng revision, snapshot và trạng thái vòng đời.
4. Thiếu danh tính phiên và lượt thử. Chuỗi quay lại giá trị cũ không làm ticket A thành ticket hiện hành; revision cùng active ticket phân biệt hai lịch sử có cùng chuỗi cuối.
5. finally luôn có thể chạy khi Promise cũ hoàn tất. Nếu nó nhả active hay mở nút vô điều kiện, nó làm hỏng trạng thái B dù không công bố reply A; chỉ chủ sở hữu slot mới được dọn slot ấy.
6. Gán value không tự tạo input. Nếu bỏ qua API cập nhật của bộ điều khiển, revision không tăng theo chỉnh sửa đó; nên đi qua setSample/đường đồng bộ chủ động và vẫn đối chiếu dữ kiện lại tại điểm chốt.
7. Role mô tả ngữ nghĩa cho công nghệ hỗ trợ, không chứng minh tổ hợp thực tế thông báo đúng lúc, đúng nội dung hoặc không gây nhiễu. Cần thử trạng thái chờ/kết quả/lỗi, chuyển focus và bộ gõ trên môi trường mục tiêu; mock chỉ hỗ trợ kiểm tra logic.

</details>

## Checklist trước khi xuất bản

- [ ] Kiểm tra sai định dạng và rỗng không gọi helper, đồng thời không giữ verdict của giá trị trước.
- [ ] Chứng minh mỗi lần thay dữ kiện hoặc thử lại đều thu hồi ticket cũ và tạo bằng chứng phiên mới.
- [ ] Hủy đúng timer debounce chưa chạy và xác nhận timer cũ không khởi động thêm một lượt.
- [ ] Thử helper không hợp tác hủy; resolve và reject cũ đều không thay UI sau khi B đã được nhận.
- [ ] Thử chuỗi quay về giá trị cũ và xác nhận revision/ticket, không chỉ value, quyết định quyền nhận.
- [ ] Xác nhận finally cũ không nhả active, xóa busy hoặc mở nút của lượt mới.
- [ ] Đối chiếu custom validity: lỗi không đạt hiện hành có thông điệp, phiên mới xóa thông điệp do mình sở hữu, error không bị gọi là invalid.
- [ ] Thử ready() ngay tại hành động chốt với đủ snapshot và phụ thuộc, kể cả cập nhật value bằng mã.
- [ ] Kiểm tra helper settle cùng cleanup timer/listener ở đường resolve, abort sớm và abort đang chờ.
- [ ] Thử composition bằng bộ gõ thật; không sửa value hoặc chạy helper giữa phiên ghép đã quan sát.
- [ ] Thử dispose cùng pagehide/pageshow; callback cũ không cập nhật view và khôi phục không mount chồng listener.
- [ ] Kiểm tra focus và thông báo bằng tổ hợp trình duyệt/công nghệ hỗ trợ mục tiêu; xác nhận phòng thử chỉ dùng mã mẫu, không request mạng, không lưu dữ liệu.

## Kết luận

Xác thực bất đồng bộ là một hợp đồng giữa dữ kiện đã chụp, công việc đang chạy và nơi còn được nhận kết quả. Debounce giảm việc bắt đầu quá sớm; abort yêu cầu công việc hợp tác dừng; ticket, revision và vòng đời quyết định callback nào được công bố.

Hãy kiểm tra cùng lúc đường thành công, lỗi kỹ thuật, dữ kiện đổi, cùng chuỗi khác phiên và view đã kết thúc. Nếu những đường đó không thể được diễn đạt rõ bằng trạng thái, thêm một `await` hoặc tăng thời gian đợi sẽ không làm thiết kế trở nên chắc chắn.

## Tài liệu tham khảo

- [DOM Standard: AbortController và AbortSignal](https://dom.spec.whatwg.org/#aborting-ongoing-activities): nền tảng chuẩn cho việc yêu cầu hủy, lý do hủy và cách API hợp tác.
- [MDN: AbortSignal](https://developer.mozilla.org/en-US/docs/Web/API/AbortSignal): tra trạng thái signal, giới hạn dùng lại và mẫu API Promise hỗ trợ hủy.
- [MDN: AbortSignal.throwIfAborted](https://developer.mozilla.org/en-US/docs/Web/API/AbortSignal/throwIfAborted): kiểm tra reason tại điểm đồng bộ trong một helper.
- [HTML Standard: Constraint validation API](https://html.spec.whatwg.org/multipage/form-control-infrastructure.html#the-constraint-validation-api): đối chiếu native validity, thông điệp custom và hành vi kiểm tra của control.
- [MDN: setCustomValidity](https://developer.mozilla.org/en-US/docs/Web/API/HTMLInputElement/setCustomValidity): cách đặt và xóa thông điệp custom mà không thay thế các ràng buộc khác.
- [MDN: HTMLInputElement.validity](https://developer.mozilla.org/en-US/docs/Web/API/HTMLInputElement/validity): đọc trạng thái native hiện tại, không coi object sống là lịch sử.
- [HTML Standard: Timers](https://html.spec.whatwg.org/multipage/timers-and-user-prompts.html#timers) và [MDN: setTimeout](https://developer.mozilla.org/en-US/docs/Web/API/Window/setTimeout): hiểu việc lập lịch và các lý do callback có thể đến muộn.
- [MDN: input event](https://developer.mozilla.org/en-US/docs/Web/API/Element/input_event): phân biệt chỉnh sửa control với gán value bằng mã.
- [MDN: compositionend](https://developer.mozilla.org/en-US/docs/Web/API/Element/compositionend_event): tra ranh giới kết thúc phiên composition khi thiết kế việc xét lại dữ kiện.
- [MDN: async function](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Statements/async_function): hợp đồng Promise của mỗi lời gọi và ý nghĩa của await.
- [W3C WAI: Understanding Status Messages](https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html): thiết kế phản hồi đang chờ/kết quả không cần chuyển focus.

