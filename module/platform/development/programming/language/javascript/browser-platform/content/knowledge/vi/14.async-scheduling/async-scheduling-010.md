# Ngăn race condition và bỏ qua kết quả bất đồng bộ đã cũ

> **Trọng tâm bài học:** Gắn mỗi ý định được nhận với một danh tính và chỉ cho chủ sở hữu hiện hành công bố dữ liệu, lỗi hoặc trạng thái chờ. **Nguyên tắc cốt lõi:** Thu hồi quyền trước khi yêu cầu dừng công việc cũ, rồi kiểm tra lại quyền tại mọi ranh giới công bố sau khi chờ.

## Mục tiêu học tập

- Phân biệt chính sách nhận ý định, thứ tự hoàn tất và quyền công bố vào một vùng giao diện.
- Thiết kế snapshot đầu vào và token theo đúng phạm vi một widget hoặc một nhóm tác vụ.
- Bảo vệ riêng các đường thành công, lỗi, trạng thái rỗng và finally của lượt cũ.
- Kiểm chứng các thứ tự A/B/C bằng fixture hữu hạn, kể cả lúc Promise đã settle nhưng continuation chưa chạy.
- Bổ sung một bước chuẩn bị bất đồng bộ mà không cho lớp dữ liệu tự ghi giao diện.
- Thiết kế destroy lặp lại an toàn và phân loại bằng chứng controller, trình duyệt, bàn phím và công nghệ hỗ trợ.

## 1. Bài toán và phạm vi

Một bảng xem trước có thể nhận yêu cầu A, rồi nhận yêu cầu B trước khi A trả kết quả. Nếu B hoàn tất trước, người dùng thấy B. Khi A hoàn tất sau đó, ứng dụng không được tự ý thay B bằng A chỉ vì callback của A chạy muộn hơn.

Bài này dùng “race condition” theo nghĩa **kết quả giao diện phụ thuộc ngoài ý muốn vào thứ tự hoàn tất**. Phạm vi là một trang JavaScript, dữ liệu hư cấu và các công việc ngoại tuyến. Không có nhiều luồng chia sẻ bộ nhớ, giao dịch máy chủ hay tác vụ gửi dữ liệu thật.

Ta sẽ xây dựng một lab cho phép bấm nút để hoàn tất từng công việc theo thứ tự mình chọn. Nhờ đó, A rồi B và B rồi A là hai kịch bản hữu hạn, có thể lặp lại. Không cần tăng tải, làm nghẽn máy hoặc đoán thời gian của timer.

Kiến thức nên có: Promise, async/await, try/catch/finally, tham chiếu đối tượng, sự kiện biểu mẫu và cách cập nhật văn bản bằng textContent. AbortController được dùng như một kênh yêu cầu dừng; lab có cả nhánh công việc hợp tác và nhánh cố ý không nghe tín hiệu để làm rõ giới hạn của kênh này.

Sau bài học, điều quan trọng không phải là thuộc một mẹo tăng biến đếm. Bạn cần chỉ ra được **ai đang sở hữu quyền công bố kết quả**, quyền ấy mất vào lúc nào, và đường thành công, đường lỗi, đường dọn dẹp kiểm tra quyền đó ra sao.

## 2. Chạy trên một luồng vẫn có thể cho kết quả sai ý định

Giả sử người dùng đã nhận hai yêu cầu sau:

| Mốc | Ý nghĩa ứng dụng | Kết quả đã có |
| --- | --- | --- |
| Nhận A | Muốn xem nhóm DOM | Chưa |
| Nhận B | Đổi ý, muốn xem nhóm sự kiện | Chưa |
| B hoàn tất | Có dữ liệu của B | B |
| A hoàn tất | Có thêm dữ liệu của A | A và B |

Không có lỗi ở chỗ A hoàn tất. Lỗi sẽ nằm ở một chính sách ngầm: “mọi kết quả đều được ghi lên cùng một vùng hiển thị”.

HTML mô tả các task và microtask, trong đó công việc liên quan đến Promise được tích hợp vào microtask queue. Điều đó giúp giải thích các lượt chạy, nhưng không tự đặt chính sách “kết quả nào còn phù hợp với người dùng” cho ứng dụng. [HTML Standard: event loops và Promise jobs](https://html.spec.whatwg.org/multipage/webappapis.html#event-loops)

Một hàm async cũng không biến toàn bộ quá trình thành một giao dịch không thể bị thay thế. Sau await, phần tiếp theo có thể chạy khi trạng thái ứng dụng đã khác. Cần kiểm tra lại quyền trước khi công bố, thay vì suy từ quyền được cấp trước lúc chờ. [ECMAScript: Await](https://tc39.es/ecma262/multipage/control-abstraction-objects.html#await)

Trong lab, ta không dự đoán toàn bộ lịch của trình duyệt. Ta chủ động cung cấp thứ tự hoàn tất đầu vào, rồi kiểm tra rằng **với mỗi thứ tự được chọn, cùng một chính sách vẫn được giữ**.

## 3. Chọn chính sách nhận yêu cầu trước khi viết handler

Ba ý tưởng thường bị gọi chung là “chống bấm nhanh”, nhưng chúng có nghĩa khác nhau:

| Chính sách | Khi đang chờ A mà người dùng yêu cầu B | Phù hợp với loại ý định |
| --- | --- | --- |
| Mới nhất thay thế | Nhận B, thu hồi quyền ghi của A | Xem trước, đổi bộ lọc, đổi mục đang xem |
| Giữ yêu cầu đang chờ | Không nhận B trong lượt đó | Tác vụ giao diện đã quy định chỉ có một lượt chờ |
| Xếp hàng | Nhận B và chờ sau A theo hợp đồng hàng đợi | Mỗi thao tác đều cần được xử lý |

“Giữ yêu cầu đang chờ” trong bài không có nghĩa là một bảo đảm gửi đúng một lần ra máy chủ. Nó chỉ quy định việc nhận ý định vào **bộ điều khiển giao diện này**. Nếu yêu cầu chứa thay đổi dữ liệu bên ngoài trang, phải có hợp đồng riêng về giao dịch, thứ tự và khả năng lặp ở bên xử lý.

Lab triển khai hai chính sách đầu. Không thêm hàng đợi ngầm. Khi chọn giữ yêu cầu đang chờ, một lần bấm bị từ chối không được biến thành công việc chờ bí mật rồi tự chạy khi A xong.

Cần thống nhất cả thời điểm **nhận ý định**. Trong lab:

- Đổi lựa chọn trong form chỉ sửa bản nháp.
- Bấm “Bắt đầu lượt” mới đề nghị nhận ý định.
- Một lượt được nhận sẽ chụp nhóm bài, loại kết quả và cách hợp tác với hủy.
- Đổi chính sách sẽ kết thúc lượt hiện tại; không đổi ngầm chính sách của một lượt đang chờ.
- Khi đủ sáu công việc chưa kết thúc, ứng dụng từ chối nhận thêm. Đây là giới hạn của lab, không phải hạn mức của Web API.

Nếu ứng dụng thực tế nhận ý định ngay khi người dùng gõ, điểm thu hồi phải chuyển về sự kiện cập nhật ý định đó. Không được chờ debounce bắt đầu công việc mới rồi mới thu hồi quyền của kết quả trước, nếu trong khoảng chờ ấy kết quả trước đã không còn được phép hiện.

## 4. Tách yêu cầu hủy khỏi quyền công bố

Hãy đặt hai câu hỏi riêng:

1. Công việc cũ có còn tiêu tốn tài nguyên không?
2. Kết quả cũ có còn được ghi vào trạng thái hiện hành không?

AbortController hỗ trợ câu hỏi thứ nhất khi bên thực hiện có hợp đồng nghe tín hiệu. Promise nói chung không có thao tác hủy tích hợp; bên nhận signal quyết định phản ứng và cách kết thúc Promise chưa settle. [DOM Standard: aborting activities](https://dom.spec.whatwg.org/#aborting-ongoing-activities)

Câu hỏi thứ hai là trách nhiệm của bộ điều khiển. Bài dùng một đối tượng lượt làm dấu nhận dạng:

```js
let activeRun = null;

function owns(run) {
  return activeRun === run && !run.controller.signal.aborted;
}
```

So sánh tham chiếu đối tượng diễn đạt “đây còn đúng lượt đang được chấp nhận không”. Nó không phụ thuộc chuỗi tìm kiếm có tình cờ giống nhau hay không. A và C cùng xem nhóm DOM vẫn có thể là hai ý định khác nhau, xen giữa là B xem nhóm sự kiện.

Một biến số tăng dần cũng dùng được khi hợp đồng tăng và phạm vi của nó rõ ràng. Tránh dùng timestamp làm mã duy nhất chỉ vì nó nhìn giống ID; nhiều lượt có thể cùng mốc thời gian quan sát. Ở đây số thứ tự chỉ phục vụ người đọc, còn quyền dựa trên danh tính đối tượng.

Khi hủy hoặc thay thế, thu hồi quyền **trước** khi gọi abort. Các listener abort có thể chạy đồng bộ; để chúng quan sát trạng thái đã thu hồi sẽ dễ giữ bất biến hơn. Không đặt code có thể gọi lại ứng dụng giữa lần kiểm tra quyền cuối cùng và chuỗi thay đổi trạng thái cần bảo vệ.

### Luồng quyết định quyền công bố

Sơ đồ mô tả bộ điều khiển của lab, không phải thuật toán ưu tiên task của trình duyệt. Nhánh lỗi và thành công đều đi qua cùng một câu hỏi về chủ sở hữu.

```mermaid
flowchart TD
  A["Đề nghị nhận ý định"] --> B{"Cấu hình, chính sách và chỗ trống cho phép?"}
  B -->|"Không"| C["Từ chối, giữ quyền của lượt đang chờ"]
  B -->|"Có"| D["Chụp input và cấp run mới"]
  D --> E["Đặt active thành run mới"]
  E --> F["Yêu cầu hủy run cũ nếu có"]
  F --> G["Chờ dữ liệu và chuẩn bị snapshot"]
  G -->|"Thành công"| H{"Run còn sở hữu vùng công bố?"}
  G -->|"Lỗi"| I{"Run còn sở hữu vùng thông báo?"}
  H -->|"Có"| J["Chấp nhận snapshot và thông báo kết quả"]
  I -->|"Có"| K["Báo lỗi hiện hành, giữ snapshot cũ theo chính sách"]
  H -->|"Không"| L["Không ghi kết quả hay thông báo hiện hành"]
  I -->|"Không"| L
  J --> M{"Finally còn đúng chủ sở hữu?"}
  K --> M
  L --> M
  M -->|"Có"| N["Xóa active rồi render busy từ state"]
  M -->|"Không"| O["Không sửa active hoặc busy của lượt khác"]
  P["Hủy, reset hoặc kết thúc view"] --> Q["Thu hồi active trước abort và dọn tài nguyên riêng"]
  Q --> H
```

## 5. Bảo vệ cả thành công, lỗi và finally

Kiểm tra trước khi ghi danh sách là chưa đủ. Ba đường cùng có thể ghi vào giao diện:

```js
async function execute(run) {
  try {
    const raw = await obtainResult(run);
    const next = validateAndCopy(raw);
    if (!owns(run)) return;
    publish(next);
  } catch (error) {
    if (!owns(run)) return;
    showCurrentError(error);
  } finally {
    if (owns(run)) {
      activeRun = null;
      render();
    }
  }
}
```

Đoạn trên là khung tư duy, không phải API hoàn chỉnh để chạy độc lập. Bản đầy đủ nằm ở phần tiếp theo.

- **Thành công cũ:** không đổi dữ liệu, thông báo hay trạng thái trống.
- **Lỗi cũ:** vẫn được catch nhưng không thay thông báo của lượt mới.
- **Finally cũ:** không được tắt busy hoặc xóa tham chiếu lượt mới.
- **Hủy sau khi Promise đã fulfilled:** không biến Promise ấy trở lại pending; guard vẫn phải chặn continuation khi nó tiếp tục chạy.
- **Nhiều bước await:** kiểm tra ở các điểm công bố sau từng bước cần thiết, không chỉ sau await đầu tiên.

Finally phù hợp để dọn tài nguyên **riêng của lượt** mà không cần sở hữu vùng dùng chung. Ngược lại, gán busy=false vào state dùng chung là một lần ghi có điều kiện. Đừng áp một quy tắc “finally luôn chạy nên luôn phải tắt loading” cho mọi loại dọn dẹp.

Nếu trong quá trình chuẩn bị kết quả có một API hoặc hook cho phép gọi lại ứng dụng đồng bộ, kiểm tra trước hook không che được thay đổi do hook gây ra. Lab chỉ dùng xử lý dữ liệu đơn giản và DOM do chính nó sở hữu; không nhận hook bên ngoài trong đoạn chuẩn bị/công bố.

## 6. Ví dụ hoàn chỉnh: bộ xem trước có thứ tự hoàn tất do người học chọn

### 6.1. Dữ kiện và đầu ra

Lưu toàn bộ khối sau thành một tệp HTML rồi mở trong trình duyệt có JavaScript. Không cần thư viện, máy chủ, mạng hay lưu trữ.

Có hai nhóm dữ liệu cố định:

- DOM: “Chọn phần tử”, “Cập nhật văn bản”.
- Sự kiện: “Lắng nghe sự kiện”, “Hủy listener”.

Mỗi lượt được nhận tạo một nút hoàn tất trong vùng công việc minh họa. Kết quả có thể là hai bài, danh sách rỗng hoặc lỗi cố định. Bạn hoàn tất các lượt bằng nút tương ứng, thay vì dùng số mili giây như một lời hứa về thứ tự.

Vùng kết quả giữ snapshot đã công bố gần nhất khi một lượt mới đang chờ hoặc lỗi. Tiêu đề ghi rõ **kết quả đã công bố của lượt nào**; dòng trạng thái ghi rõ lượt đang chờ. Không gắn dữ liệu cũ vào tên nhóm mới.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Quyền công bố kết quả ngoại tuyến</title>
  <style>
    body { max-width: 56rem; margin: 2rem auto; padding: 0 1rem;
      font: 1rem/1.6 system-ui, sans-serif; color: #172637; }
    fieldset, section { margin: 1rem 0; padding: 1rem;
      border: 1px solid #8293a3; border-radius: .5rem; }
    label { display: block; margin: .6rem 0; }
    select, button { font: inherit; }
    button { margin: .25rem .35rem .25rem 0; }
    :focus-visible { outline: 3px solid #8b3900; outline-offset: 3px; }
    #jobs li { margin: .5rem 0; }
    #trace { max-height: 18rem; overflow: auto; white-space: pre-wrap; }
    [aria-busy="true"] { border-style: dashed; }
  </style>
</head>
<body>
  <h1>Quyền công bố kết quả ngoại tuyến</h1>
  <p id="scope">Dữ liệu hư cấu, không có yêu cầu mạng. Đổi bản nháp
    chưa nhận ý định; hãy bấm Bắt đầu lượt. Tối đa sáu công việc chờ.</p>

  <form id="controls" aria-describedby="scope">
    <fieldset>
      <legend>Ý định mới</legend>
      <label for="policy">Chính sách nhận lượt</label>
      <select id="policy">
        <option value="latest">Mới nhất thay thế</option>
        <option value="first">Giữ yêu cầu đang chờ</option>
      </select>
      <label for="topic">Nhóm bài trong bản nháp</label>
      <select id="topic">
        <option value="dom">DOM</option>
        <option value="events">Sự kiện</option>
      </select>
      <label for="outcome">Kết quả minh họa của lượt mới</label>
      <select id="outcome">
        <option value="success">Có hai bài</option>
        <option value="empty">Danh sách rỗng</option>
        <option value="error">Lỗi minh họa</option>
      </select>
      <label><input id="cooperate" type="checkbox" checked>
        Công việc mới hợp tác với yêu cầu hủy</label>
      <button id="start" type="submit">Bắt đầu lượt</button>
      <button id="cancel" type="button" disabled>Hủy lượt hiện tại</button>
      <button id="reset" type="button">Đặt lại lab</button>
    </fieldset>
  </form>

  <p id="status" role="status">Chưa nhận lượt nào.</p>
  <p id="pending">Không có lượt hiện tại.</p>

  <section id="result" aria-labelledby="result-title" aria-busy="false">
    <h2 id="result-title">Chưa có kết quả đã công bố</h2>
    <ul id="rows"></ul>
    <p id="empty" hidden>Kết quả đã công bố không có bài phù hợp.</p>
  </section>

  <section aria-labelledby="jobs-title">
    <h2 id="jobs-title">Công việc minh họa chưa kết thúc</h2>
    <p>Các nút sau chỉ điều khiển fixture ngoại tuyến. Lượt đã mất quyền
      vẫn có thể còn nút nếu công việc không hợp tác với hủy.</p>
    <ul id="jobs"></ul>
    <p id="job-count">0/6 công việc đang chờ.</p>
  </section>

  <section aria-labelledby="trace-title">
    <h2 id="trace-title">Nhật ký quyết định của bộ điều khiển</h2>
    <pre id="trace"></pre>
  </section>

  <script>
    "use strict";

    function createLab(root) {
      const q = (id) => root.querySelector("#" + id);
      const ui = {
        controls: q("controls"), policy: q("policy"), topic: q("topic"),
        outcome: q("outcome"), cooperate: q("cooperate"),
        start: q("start"), cancel: q("cancel"), reset: q("reset"),
        status: q("status"), pending: q("pending"), result: q("result"),
        resultTitle: q("result-title"), rows: q("rows"), empty: q("empty"),
        jobs: q("jobs"), jobCount: q("job-count"), trace: q("trace")
      };
      const catalog = Object.freeze({
        dom: Object.freeze(["Chọn phần tử", "Cập nhật văn bản"]),
        events: Object.freeze(["Lắng nghe sự kiện", "Hủy listener"])
      });
      const titles = Object.freeze({ dom: "DOM", events: "Sự kiện" });
      const supported = typeof AbortController === "function"
        && typeof DOMException === "function" && typeof Object.hasOwn === "function";
      const state = {
        active: null, committed: null,
        message: supported ? "Chưa nhận lượt nào."
          : "Trình duyệt thiếu API cần cho lab; chưa nhận công việc.", log: []
      };
      let sequence = 0;

      function log(message) {
        state.log.push(message);
        if (state.log.length > 30) state.log.shift();
        ui.trace.textContent = state.log.join("\n");
      }

      function updateStatus(text) {
        if (ui.status.textContent !== text) ui.status.textContent = text;
      }

      function render() {
        const run = state.active;
        ui.start.disabled = !supported;
        ui.cancel.disabled = run === null;
        ui.result.setAttribute("aria-busy", String(run !== null));
        ui.pending.textContent = run
          ? "Lượt hiện tại #" + run.id + ": " + run.input.title
          : "Không có lượt hiện tại.";
        updateStatus(state.message);

        const saved = state.committed;
        ui.resultTitle.textContent = saved
          ? "Kết quả đã công bố #" + saved.id + ": " + saved.title
          : "Chưa có kết quả đã công bố";
        ui.rows.replaceChildren();
        if (saved) {
          for (const text of saved.rows) {
            const li = root.createElement("li");
            li.textContent = text;
            ui.rows.append(li);
          }
        }
        ui.empty.hidden = !saved || saved.rows.length !== 0;
      }

      // Chỉ là bộ cung cấp công việc có thể hoàn tất thủ công của lab.
      // Nó không mô phỏng mạng hay toàn bộ thuật toán lập lịch trình duyệt.
      function createFixture(onChange) {
        const jobs = new Map();
        const limit = 6;

        function remove(job) {
          jobs.delete(job.id);
          job.signal.removeEventListener("abort", job.onAbort);
        }

        function request(run) {
          const signal = run.controller.signal;
          if (signal.aborted) return Promise.reject(signal.reason);
          if (jobs.size >= limit) return Promise.reject(new Error("Fixture full"));
          return new Promise((resolve, reject) => {
            const job = {
              id: run.id, input: run.input, signal, resolve, reject,
              onAbort: null
            };
            job.onAbort = () => {
              if (!jobs.has(job.id)) return;
              remove(job);
              reject(signal.reason);
              onChange();
            };
            if (job.input.cooperate) {
              signal.addEventListener("abort", job.onAbort, { once: true });
            }
            jobs.set(job.id, job);
            onChange();
          });
        }

        function finish(id) {
          const job = jobs.get(id);
          if (!job) return false;
          remove(job);
          if (job.input.outcome === "error") {
            job.reject(new Error("Lỗi minh họa đã chọn"));
          } else {
            const rows = job.input.outcome === "empty"
              ? [] : Array.from(catalog[job.input.key]);
            job.resolve({
              key: job.input.key, title: job.input.title, rows
            });
          }
          onChange();
          return true;
        }

        function clear(reason) {
          for (const job of Array.from(jobs.values())) {
            remove(job);
            job.reject(reason);
          }
          onChange();
        }

        return Object.freeze({
          request, finish, clear,
          hasCapacity: () => jobs.size < limit,
          list: () => Array.from(jobs.values(), (job) => ({
            id: job.id, title: job.input.title,
            cooperate: job.input.cooperate, outcome: job.input.outcome
          }))
        });
      }

      const jobNodes = new Map();

      function renderJobs() {
        const jobs = fixture.list();
        const liveIds = new Set(jobs.map((item) => item.id));
        const focused = root.activeElement;
        let removedFocus = false;
        for (const [id, nodes] of jobNodes) {
          if (liveIds.has(id)) continue;
          if (focused === nodes.button) removedFocus = true;
          nodes.li.remove();
          jobNodes.delete(id);
        }
        for (const item of jobs) {
          if (jobNodes.has(item.id)) continue;
          const li = root.createElement("li");
          const button = root.createElement("button");
          button.type = "button";
          button.textContent = "Hoàn tất lượt #" + item.id;
          button.addEventListener("click", () => fixture.finish(item.id));
          const description = root.createElement("span");
          description.textContent = item.title + "; " + item.outcome
            + (item.cooperate ? "; nghe hủy" : "; không nghe hủy");
          li.append(button, description);
          ui.jobs.append(li);
          jobNodes.set(item.id, { li, button });
        }
        ui.jobCount.textContent = jobs.length + "/6 công việc đang chờ.";
        if (removedFocus) {
          const next = jobs.length ? jobNodes.get(jobs[0].id).button : ui.start;
          if (!next.disabled) next.focus();
        }
      }

      const fixture = createFixture(renderJobs);

      function owns(run) {
        return state.active === run && !run.controller.signal.aborted;
      }

      function readInput() {
        const key = ui.topic.value;
        const outcome = ui.outcome.value;
        if (!Object.hasOwn(catalog, key)) throw new TypeError("Unknown topic");
        if (!["success", "empty", "error"].includes(outcome)) {
          throw new TypeError("Unknown outcome");
        }
        return Object.freeze({
          key, title: titles[key], outcome,
          cooperate: ui.cooperate.checked
        });
      }

      function validateAndCopy(raw, input) {
        if (!raw || raw.key !== input.key || raw.title !== input.title
            || !Array.isArray(raw.rows) || raw.rows.length > 2
            || !raw.rows.every((text) => typeof text === "string")) {
          throw new TypeError("Unexpected fixture result");
        }
        return Object.freeze({
          title: input.title,
          rows: Object.freeze(Array.from(raw.rows))
        });
      }

      async function execute(run) {
        try {
          const raw = await fixture.request(run);
          const next = validateAndCopy(raw, run.input);
          if (!owns(run)) {
            log("Bỏ thành công cũ #" + run.id);
            return;
          }
          state.committed = Object.freeze({
            id: run.id, title: next.title, rows: next.rows
          });
          state.message = "Đã công bố lượt #" + run.id + ": "
            + next.title + ", " + next.rows.length + " bài.";
          log("Công bố #" + run.id);
        } catch (error) {
          if (!owns(run)) {
            log("Đã xử lý nhưng không công bố lỗi/hủy cũ #" + run.id);
            return;
          }
          state.message = "Lượt #" + run.id
            + " gặp lỗi minh họa; kết quả đã công bố trước đó được giữ nguyên.";
          log("Lỗi hiện tại #" + run.id);
        } finally {
          if (owns(run)) {
            state.active = null;
            render();
            log("Kết thúc quyền hiện tại #" + run.id);
          }
        }
      }

      function cancel(message) {
        const old = state.active;
        state.active = null; // Thu hồi quyền trước khi phát abort.
        state.message = message;
        if (old) {
          old.controller.abort(new DOMException("Lượt không còn hiện hành", "AbortError"));
          log("Thu hồi #" + old.id);
        }
        render();
      }

      function start() {
        if (!supported) return false;
        const policy = ui.policy.value;
        if (!["latest", "first"].includes(policy)) return false;
        let input;
        try {
          input = readInput();
        } catch (error) {
          state.message = "Cấu hình bản nháp không hợp lệ; chưa nhận lượt mới.";
          render();
          return false;
        }
        if (policy === "first" && state.active) {
          state.message = "Vẫn chờ lượt #" + state.active.id
            + "; yêu cầu mới chưa được nhận.";
          log("Từ chối nhận do chính sách giữ lượt");
          render();
          return false;
        }
        if (!fixture.hasCapacity()) {
          state.message = "Lab đã có sáu công việc chờ; hãy hoàn tất hoặc đặt lại.";
          log("Từ chối nhận do giới hạn fixture");
          render();
          return false;
        }
        const old = state.active;
        const run = Object.freeze({
          id: ++sequence, input, controller: new AbortController()
        });
        state.active = run; // Lượt mới có quyền trước lúc báo hủy lượt cũ.
        state.message = "Đang chờ lượt #" + run.id + ": " + input.title + ".";
        log("Nhận #" + run.id + ": " + input.title);
        render();
        if (old) {
          old.controller.abort(new DOMException("Đã nhận ý định mới", "AbortError"));
          log("Thay thế #" + old.id + " bằng #" + run.id);
        }
        void execute(run); // Chuỗi dữ liệu có catch; DOM riêng của lab phải còn nguyên.
        return true;
      }

      function reset() {
        if (!supported) return;
        cancel("Lab đã đặt lại; chưa có kết quả đã công bố.");
        fixture.clear(new DOMException("Đặt lại fixture", "AbortError"));
        state.committed = null;
        state.log.length = 0;
        log("Đặt lại. Số thứ tự không quay về 0.");
        render();
      }

      function onSubmit(event) {
        event.preventDefault();
        start();
      }
      function onCancel() {
        cancel("Đã hủy lượt hiện tại; giữ kết quả đã công bố trước đó.");
      }
      function onPolicyChange() {
        cancel("Đã đổi chính sách; bấm Bắt đầu lượt để nhận ý định mới.");
      }
      function onPageHide() {
        if (!supported) return;
        cancel("Lượt hiện tại đã kết thúc vì trang phát pagehide.");
        fixture.clear(new DOMException("Page hidden", "AbortError"));
      }

      ui.controls.addEventListener("submit", onSubmit);
      ui.cancel.addEventListener("click", onCancel);
      ui.reset.addEventListener("click", reset);
      ui.policy.addEventListener("change", onPolicyChange);
      root.defaultView.addEventListener("pagehide", onPageHide);
      render();
      renderJobs();

      return Object.freeze({
        start, cancel: onCancel, reset,
        finish: fixture.finish,
        snapshot: () => ({
          activeId: state.active ? state.active.id : null,
          committedId: state.committed ? state.committed.id : null,
          committedTitle: state.committed ? state.committed.title : null,
          rows: state.committed ? Array.from(state.committed.rows) : [],
          message: state.message, jobs: fixture.list()
        })
      });
    }

    const app = createLab(document);
  </script>
</body>
</html>
```

### 6.2. Cách chạy kịch bản B trước A

1. Giữ chính sách “Mới nhất thay thế”. Bỏ chọn hợp tác với hủy.
2. Chọn DOM, kết quả có hai bài, bấm bắt đầu. Gọi đây là A.
3. Chọn Sự kiện, vẫn có hai bài, bấm bắt đầu. Đây là B.
4. Bấm hoàn tất B trước. Vùng đã công bố phải có tên Sự kiện và hai bài của B.
5. Bấm hoàn tất A. Vùng đã công bố vẫn là B; nhật ký ghi bỏ thành công cũ.
6. Quan sát số công việc chờ về 0. Không coi chỉ việc số này về 0 là đủ để chứng minh quyền công bố đúng.

Nếu công việc A hợp tác với hủy, bước nhận B làm nút A biến mất. Đó là **một nhánh hợp tác khác**, không phải bằng chứng rằng guard thừa. Để thử guard, dùng nhánh không hợp tác.

### 6.3. Cách chạy A lỗi sau khi B thành công

Từ một lab đã đặt lại, nhận A với lỗi minh họa và không hợp tác; sau đó nhận B có hai bài. Hoàn tất B rồi A. Lỗi A phải được xử lý trong catch nhưng không đổi trạng thái của B thành lỗi. Nhật ký chỉ là chẩn đoán; thông báo hiện hành không được nói rằng lượt B thất bại.

Đổi chiều: A có hai bài, B lỗi. Hoàn tất B rồi A. Sau lỗi B, dữ liệu đã công bố từ **trước hai lượt đó**, nếu có, được giữ lại; A vẫn không được “cứu” giao diện bằng một thành công đã mất quyền.

Chính sách giữ dữ liệu trước đó là lựa chọn của lab. Ứng dụng khác có thể xóa khi bắt đầu hoặc khi lỗi. Dù chọn cách nào, kết quả cũ không được đổi tên để giả như thuộc yêu cầu mới.

### 6.4. Vì sao có giới hạn sáu công việc?

Nhánh không hợp tác giữ công việc đã thu hồi để người học có thể hoàn tất nó sau. Nếu cứ nhận mãi mà không kết thúc, fixture sẽ giữ thêm Promise và nút. Sáu là giới hạn giáo dục rõ ràng.

Khi đủ chỗ, lab từ chối **trước khi** thay active. Do đó, lượt đang được chấp nhận không mất quyền chỉ vì một đề nghị mới bị từ chối do đầy fixture. Đặt lại là thao tác chủ động xóa cả fixture cũ, không phải một đặc tính của Promise hoặc AbortController.

### 6.5. Các lựa chọn thiết kế và nhánh nghiệm thu

Các lựa chọn sau có vai trò riêng, không phải những cách viết lặp lại của cùng một guard:

1. **Chụp input tại điểm nhận:** kết quả giữ tên nhóm của chính lượt đó, dù select đã đổi. Dữ liệu và ngữ cảnh được công bố cùng snapshot, tránh tiêu đề của B ghép với hàng của A.
2. **Đổi chủ trước abort:** listener hủy chạy trong lúc ứng dụng đã có chủ mới hoặc đã thu hồi. Công việc hợp tác có thể kết thúc sớm, nhưng callback của nó không được lấy lại quyền.
3. **Guard cả finally:** busy lấy từ active chứ không từ số job nền. Một job cũ kết thúc không được làm người dùng tưởng lượt mới đã xong.
4. **Fixture hoàn tất thủ công có trần:** người học chọn được thứ tự cần thử mà không làm chậm máy hay tạo nhiều yêu cầu. Trần sáu job và nhật ký tối đa 30 dòng là hợp đồng giáo dục, không phải bảo đảm hiệu năng của nền tảng.

| Đầu vào hoặc nhánh | Đầu ra phải giữ |
| --- | --- |
| A và B không hợp tác; hoàn tất A khi B chờ | Chưa công bố A; active vẫn B; busy vẫn true |
| Hoàn tất B, sau đó A lỗi | B vẫn là kết quả; thông báo hiện hành không đổi sang lỗi A |
| Nhận B nhưng cấu hình B không hợp lệ | B không được cấp ID/job; A đang được nhận vẫn giữ quyền |
| Đủ sáu job rồi đề nghị thêm | Từ chối trước khi đổi active; không có job thứ bảy |
| Hủy khi job không nghe signal | Active rỗng và busy false; completion muộn chỉ có thể thêm chẩn đoán |
| Reset trước continuation cũ | Snapshot bị xóa theo reset; không được hồi sinh bởi continuation cũ |

Các đầu ra này là tiêu chí để đối chiếu, không phải biên bản đã thao tác bàn phím hay thử trình đọc màn hình. Chính sách giữ snapshot cũ khi chờ/lỗi phải được ghi rõ cho từng sản phẩm.

## 7. Đọc thiết kế bằng các bất biến

### 7.1. Chỉ một đối tượng có quyền công bố vào một vùng kết quả

state.active trỏ tối đa tới một run. Tất cả continuation đều giữ run của chính nó trong closure. Khi B được nhận, A vẫn tồn tại trong bộ nhớ nếu công việc chưa kết thúc, nhưng A không còn giống state.active.

Với nhiều widget độc lập, mỗi widget cần bộ điều khiển riêng. Một biến active chung cho cả trang có thể khiến tìm kiếm trong bảng bên trái vô tình thu hồi công việc của bảng bên phải.

Nếu nhiều vùng cùng phụ thuộc một ý định, có thể dùng một đối tượng phiên làm chủ cho cả nhóm. Nếu từng dòng có thể cập nhật độc lập, dùng Map khóa theo thực thể thay vì một active dùng cho tất cả. Chọn đơn vị sở hữu theo tác vụ, không theo chỗ tiện đặt biến toàn cục.

### 7.2. Snapshot đầu vào không đọc lại từ form khi kết quả về

Lượt A giữ input.title của A. Dù người dùng đã sửa bản nháp sang Sự kiện, kết quả A không lấy nhãn mới từ select.

Dữ liệu đã công bố cũng được sao chép và đóng băng ở lớp mảng. Vì dữ liệu chỉ gồm chuỗi, đây là đủ cho hợp đồng của lab. Object.freeze không tự deep-freeze mọi cấu trúc. Với record lồng nhau, cần chính sách sao chép/chuẩn hóa cụ thể, tránh đưa tham chiếu thay đổi được vào snapshot mà không nhận ra.

### 7.3. Busy được suy từ quyền hiện tại, không từ số công việc còn chạy

Có thể tồn tại ba job cũ không hợp tác và không có active sau khi hủy. Khi đó busy của vùng kết quả là false: không có ý định hiện hành đang chờ công bố.

Ngược lại, A hoàn tất muộn không được làm busy=false khi B còn active. Guard trong finally chính là chỗ bảo vệ sự khác biệt này.

Một ứng dụng muốn hiển thị số công việc nền có thể thêm chỉ báo riêng. Đừng để một boolean phải đại diện đồng thời cho “có kết quả hiện hành đang chờ”, “có tài nguyên nền” và “đang gửi giao dịch”.

### 7.4. Chuẩn bị dữ liệu trước, rồi công bố trong một đoạn ngắn

validateAndCopy không ghi UI. Khi kết quả đã được xác thực và sao chép, đoạn thay state.committed và state.message không chứa await hoặc hook bên ngoài.

Nếu thêm một bước chờ định dạng, tải phụ thuộc hoặc nhận kết quả worker, phải kiểm tra lại trước lần công bố sau bước đó. Một guard đã đúng ở tầng bên ngoài không tự truyền xuống mọi callback lồng.

Không cần biến guard thành kiểm tra trước từng dòng thuần tính toán. Cần đặt nó tại ranh giới nơi dữ liệu bắt đầu ảnh hưởng trạng thái dùng chung, và sau những điểm mà quyền có thể đã thay đổi.

## 8. Từ lab tới giao diện thực tế

### 8.1. Tách loader khỏi chính sách

Loader nên trả dữ liệu hoặc lỗi. Bộ điều khiển quyết định có còn nhận dữ liệu đó không. Nếu loader tự ghi DOM trong lúc đang đọc dữ liệu, guard đặt ở caller sau await đã quá muộn để chặn các lần ghi ấy.

Một cấu trúc dễ kiểm thử là:

- Lớp dữ liệu nhận input snapshot và có thể nhận signal.
- Lớp chuẩn hóa kiểm tra kiểu, miền và dữ liệu cần hiển thị.
- Lớp điều phối kiểm tra quyền sở hữu.
- Lớp render nhận state đã được chấp nhận.

Lab gộp các hàm vào một factory để chép chạy dễ, nhưng vẫn giữ trách nhiệm riêng. Không suy ra rằng cấu trúc này là thư viện tổng quát hoặc đã bao phủ mọi loại loader.

### 8.2. Bỏ qua kết quả không đồng nghĩa với bỏ qua mọi lỗi

Một Promise cũ bị reject vẫn cần được xử lý. Trong lab, catch của execute nhận mọi nhánh từ fixture.request và không công bố lỗi cũ lên thông báo hiện tại.

Hệ thống thực có thể ghi số liệu chẩn đoán được giới hạn, loại bỏ nội dung nhạy cảm và phân biệt lỗi nghiệp vụ với lượt bị thay thế. Không biến mỗi lần người dùng đổi lựa chọn thành một cảnh báo ồn ào. Cũng không dùng catch rỗng cho toàn bộ ứng dụng chỉ để giấu lỗi.

Nếu một hàm phụ tự tạo Promise tách rời mà không return hoặc await, nó nằm ngoài chuỗi mà catch hiện tại quan sát. Hãy giữ cấu trúc sở hữu Promise rõ ràng thay vì giả định một try/catch bao quanh handler sẽ bắt mọi công việc được tạo về sau.

### 8.3. Debounce không thay guard

Debounce giảm số lần bắt đầu; guard quản lý kết quả của những lần đã bắt đầu. Hai cơ chế giải quyết hai phần khác nhau.

Khi bản nháp mới phải làm kết quả trước mất hiệu lực ngay, handler nhận bản nháp nên thu hồi lượt cũ trước khi hẹn debounce. Sau đó, lần khởi chạy theo debounce mới lấy snapshot của ý định được chọn. Trong lab, bản nháp không tự thay ý định nên không có thu hồi khi chỉ đổi select.

Lab kết thúc lượt khi có pagehide và có thể nhận lượt mới nếu trang được phục hồi. Đây không phải handler chung cho mọi lần chuyển tab; document bị ẩn không đồng nghĩa luôn phát pagehide. Nếu sản phẩm có quy tắc hủy khi view đóng trong một trang, phải gọi đường thu hồi ở chính vòng đời view ấy.

### 8.4. Tác vụ tạo thay đổi bên ngoài trang cần hợp đồng khác

“Bỏ kết quả A” chỉ ngăn UI dùng nó. Nó không chứng minh bên xử lý chưa làm xong A, cũng không hoàn tác tác động đã diễn ra.

Với ghi dữ liệu, cần thiết kế trạng thái đang xử lý, kết quả xác nhận và cơ chế giải quyết xung đột ở nơi sở hữu dữ liệu. Không áp quy tắc mới nhất thắng của bộ xem trước để tự ý mất các thao tác mà người dùng mong được giữ. Bài này chỉ xử lý dữ liệu ngoại tuyến; không đưa ra bảo đảm giao dịch.

## 9. Kiểm thử theo đúng lớp bằng chứng

Các ca sau là **kế hoạch chạy**, không phải tuyên bố rằng trình duyệt hay công nghệ hỗ trợ đã được thử sẵn.

| Ca | Thao tác kiểm soát | Điều cần kiểm tra |
| --- | --- | --- |
| 1 | A không hợp tác, B không hợp tác, hoàn tất B rồi A | B vẫn là snapshot được công bố |
| 2 | A không hợp tác, B không hợp tác, hoàn tất A khi B đang chờ | A không xuất hiện; busy vẫn true cho B |
| 3 | A lỗi, B thành công; hoàn tất B rồi A | Không thay trạng thái B bằng lỗi A |
| 4 | A thành công, B lỗi; hoàn tất B rồi A | A không công bố sau lỗi B |
| 5 | Hủy lượt không hợp tác rồi hoàn tất nó | Không có snapshot mới; busy false |
| 6 | Hủy lượt hợp tác | Job mất khỏi fixture; Promise được xử lý |
| 7 | Giữ yêu cầu đang chờ; đề nghị B khi A chưa xong | B không có ID/job; A giữ quyền |
| 8 | Đổi chính sách khi A đang chờ | A mất quyền; không tự nhận một lượt mới |
| 9 | Nhận kết quả rỗng hiện hành | Tiêu đề đúng lượt, thông báo 0 bài, trạng thái rỗng hiện |
| 10 | Đủ sáu job không hợp tác, đề nghị thêm | Đề nghị bị từ chối, active trước đó không bị thay |
| 11 | Đặt lại khi có job và continuation đang chờ | Kết quả/thông báo/busy giữ trạng thái đặt lại; nhật ký có thể ghi dòng cũ |
| 12 | Thao tác bằng Tab, Shift+Tab và bàn phím | Form/nút dùng được; trạng thái, kết quả đọc hiểu được; không tự chuyển focus vì callback dữ liệu |

Có một ca nhỏ nên viết bằng điều khiển trực tiếp thay vì trông chờ thao tác tay đủ nhanh:

```js
// Trong một harness riêng có cùng hợp đồng như lab:
// resolve A ngay, nhưng nhận B trước khi continuation của A chạy.
app.start();
const idA = app.snapshot().activeId;
app.finish(idA);
app.start();
const idB = app.snapshot().activeId;

// Sau khi chuỗi Promise của A tiếp tục, activeId vẫn phải là idB.
// Đây là kiểm tra ứng dụng; không phải máy đo lịch hay paint trình duyệt.
```

Để chạy ca này có ý nghĩa, đặt bản nháp, chính sách và chế độ không hợp tác theo từng bước của harness, rồi thực sự chờ các Promise liên quan. Không thêm một sleep tùy ý rồi gọi nó là bằng chứng cho mọi thứ tự.

**Kiểm tra tĩnh** phát hiện ID trùng, nhãn không liên kết, guard bị thiếu hoặc một đường ghi DOM nằm trong loader. **Kiểm tra controller bằng fixture** chứng minh các bất biến với thứ tự đầu vào đã đưa. **Chạy thật trên trình duyệt** kiểm tra nút, form, focus, DOM và phản hồi thực. **Chạy với công nghệ hỗ trợ** kiểm tra thông báo có được tiếp nhận dễ hiểu, đúng ngữ cảnh và không gây lặp không.

Vùng role=status của lab tồn tại trước khi cập nhật và nằm ngoài vùng aria-busy của kết quả. Đây là thiết kế để thay đổi trạng thái có thể được nhận biết mà không phải chuyển focus. Nó vẫn cần kiểm tra trên tổ hợp trình duyệt/công nghệ hỗ trợ phù hợp; chỉ thấy thuộc tính trong DOM chưa chứng minh lời thông báo thực tế. [WAI: Understanding Status Messages](https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html)

Danh sách nút fixture giữ node theo ID thay vì dựng lại toàn bộ. Nếu đúng nút đang có focus bị gỡ khi công việc kết thúc, lab thử đưa focus tới công việc còn lại đầu tiên, hoặc nút Bắt đầu lượt khi không còn job. Nếu focus đang ở nơi khác, nó không chuyển. Đây là chính sách điểm tiếp tục sau thao tác điều khiển fixture, không phải hành vi tự đưa focus vào kết quả khi dữ liệu về. Cần kiểm tra thật bằng bàn phím, không suy từ mock. [HTML Standard: focus management APIs](https://html.spec.whatwg.org/multipage/interaction.html#focus-management-apis)

Nhật ký chẩn đoán là ngoại lệ có chủ đích: nó ghi cả completion cũ để quan sát guard. Sau Đặt lại, một continuation cũ có thể thêm dòng “đã xử lý nhưng không công bố” vào nhật ký; nó không được đổi kết quả, thông báo hiện hành hay busy. Nếu cần reset xóa luôn lịch sử như một ranh giới phiên, thêm danh tính phiên cho cả kênh chẩn đoán. Bài tập destroy còn phải chặn kênh này sau khi instance bị hủy.

## Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân cần xem | Điều chỉnh |
| --- | --- | --- |
| B đúng một lúc rồi A hiện lại | Mọi completion được quyền công bố | Kiểm tra danh tính lượt trước commit |
| Danh sách B còn đó nhưng tiêu đề mang tên A | Nhãn và dữ liệu được cập nhật riêng, không cùng snapshot | Chuẩn bị snapshot có cả ngữ cảnh |
| B đang chờ mà loading biến mất | Finally của A ghi state dùng chung | Guard finally theo đúng chủ sở hữu |
| B thành công nhưng thông báo lỗi A xuất hiện | Chỉ guard đường thành công | Guard cả catch, lỗi trống và retry |
| B đã bị hủy nhưng vẫn xuất hiện | Chỉ gọi abort, không thu hồi quyền | Hủy tài nguyên và quyền công bố là hai lớp |
| Đổi lại cùng chuỗi tìm kiếm làm A có quyền | So sánh giá trị thay vì danh tính ý định | Dùng token/đối tượng phiên |
| Nút bị vô hiệu hóa nhưng handler vẫn nhận thêm | Dựa hoàn toàn vào giao diện disabled | Chính sách nhận phải được kiểm tra trong controller |
| Chuyển màn hình rồi callback cập nhật vùng cũ | Tuổi thọ ý định không gắn tuổi thọ view | Thu hồi khi view đóng; dọn listener/công việc theo hợp đồng |
| Kết quả chỉ sai khi loader có bước thứ hai | Guard chỉ có sau await đầu tiên | Kiểm tra tại mỗi lần công bố sau ranh giới chờ |
| Promise đã resolve nên tin rằng abort sẽ đảo được kết quả | Nhầm yêu cầu hủy với trạng thái settle | Dùng guard cho continuation đã xếp chờ |
| Dữ liệu đúng khi kiểm tra nhưng đổi sau đó | Snapshot giữ tham chiếu có thể thay đổi | Sao chép/chuẩn hóa theo độ sâu hợp đồng |
| Ca thử luôn dùng A xong trước B | Chỉ thử đúng thứ tự thuận | Chủ động cung cấp ít nhất hai thứ tự và lỗi/hủy xen kẽ |

Đừng chữa những biểu hiện này bằng cách tăng thời gian chờ. Một khoảng delay lớn hơn chỉ đổi xác suất quan sát, không bổ sung hợp đồng sở hữu còn thiếu.

## Bài thực hành

Mỗi bài độc lập, dùng một bản sao mới của lab và dữ liệu hư cấu. Với các ca Promise, “sau hoàn tất” nghĩa là sau continuation tương ứng đã được quan sát, không phải sau một sleep tùy ý.

### Bài 1 — Viết bảng quyền trước khi chạy

Dùng chính sách mới nhất thay thế, kết quả thành công và cả ba lượt không hợp tác. Nhận A nhóm DOM, B nhóm Sự kiện, C nhóm DOM; hoàn tất B, rồi C, rồi A. Lập bảng sau từng lần nhận/hoàn tất gồm active, snapshot đã công bố, busy và số job; ban đầu chưa có snapshot.

**Đầu ra:** sáu hàng dữ liệu và một câu giải thích vì sao A không lấy lại quyền dù cùng nhóm DOM với C.

### Bài 2 — Tách thành công, catch và finally cũ

Tạo hai ca độc lập: (a) A lỗi, B thành công, hoàn tất B rồi A; (b) A thành công, B đang chờ, hoàn tất A. Cả A/B không hợp tác. Tạo thêm ca (c) gọi finish(A), nhận B ngay trong cùng lượt JavaScript trước khi continuation của A chạy.

**Đầu ra:** ghi snapshot, thông báo và busy tại điểm quan sát của từng ca; với (c), ghi lại activeId trước và sau continuation A. Chỉ kiểm tra rows không đủ.

### Bài 3 — Hai vùng xem trước độc lập

Tạo trái/phải từ cùng factory, mỗi vùng có control, nhãn, state, fixture và kết quả riêng. Không nhân đôi ID trong Document. Nhận trái-A, phải-A, trái-B; hoàn tất phải-A, trái-B rồi trái-A.

**Đầu ra:** phải giữ phải-A và trái giữ trái-B; trình bày cách cấp phạm vi DOM, cách tạo hai factory và phép kiểm tra ID/IDREF. Không chia sẻ active hoặc Map job giữa hai instance.

### Bài 4 — Thêm bước chuẩn bị bất đồng bộ

Sau dữ liệu fixture, thêm một bước chuẩn bị hữu hạn do harness hoàn tất thủ công. Mỗi bước có Promise, thao tác finish và thao tác cancel; tối đa sáu bước đang chờ. Nhận A, hoàn tất dữ liệu A nhưng giữ bước chuẩn bị; nhận B, rồi hoàn tất chuẩn bị A.

**Đầu ra:** mã cho cổng chuẩn bị và vị trí tích hợp trong execute; A không công bố. Trình bày hai nhánh: hủy bước chuẩn bị có hợp tác, và chỉ bỏ kết quả nếu bước đó không nghe hủy. Không cho bước chuẩn bị tự ghi DOM.

### Bài 5 — Hủy vĩnh viễn instance

Bổ sung destroy gọi hai lần an toàn. Sau destroy, start/finish từ chối; listener factory được gỡ bằng đúng tham chiếu; fixture không còn job; callback và continuation cũ không ghi kết quả, thông báo, busy hay nhật ký. Không làm hỏng instance khác.

**Đầu ra:** mã vá có thứ tự dọn rõ ràng và ma trận kiểm tra trước/sau destroy, bao gồm Promise đã resolve trước destroy. Không kết luận giải phóng bộ nhớ chỉ từ việc gỡ listener.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

### Đáp án bài 1

Ký hiệu A/B/C là danh tính lượt khác nhau; mỗi hàng “hoàn tất” dưới đây được quan sát sau continuation tương ứng.

| Sau mốc | Active | Snapshot đã công bố | Busy | Job chờ |
| --- | --- | --- | --- | --- |
| Nhận A | A | Chưa có | true | 1 |
| Nhận B | B | Chưa có | true | 2 |
| Nhận C | C | Chưa có | true | 3 |
| Hoàn tất B | C | Chưa có | true | 2 |
| Hoàn tất C | Không có | C — DOM, hai bài | false | 1 |
| Hoàn tất A | Không có | C — DOM, hai bài | false | 0 |

B và A mất quyền khi bị thay thế. So sánh chuỗi “DOM” sẽ không phân biệt A với C; so sánh danh tính run thì có. Số job không bằng số active: sau C có một job nền nhưng không còn lượt hiện hành.

### Đáp án bài 2

- **Ca (a):** sau B, snapshot là B — Sự kiện, thông báo công bố B và busy false. A lỗi sau đó được catch nhưng không đổi ba giá trị đó; nhật ký chẩn đoán có thể thêm dòng lỗi cũ.
- **Ca (b):** sau A, snapshot vẫn chưa có, active là B và busy true. Thành công A không commit; finally A không xóa B.
- **Ca (c):** finish(A) làm Promise của A fulfilled, không chạy ngay toàn bộ execute. start(B) cấp chủ mới trước continuation A; active phải còn B sau continuation A. Abort không đảo trạng thái fulfilled.

Có thể dùng đoạn kiểm tra dưới trong bản sao lab nguyên gốc. Nó đặt cấu hình rõ ràng; callback queueMicrotask chỉ là điểm quan sát sau continuation trực tiếp mà finish vừa xếp trong ca này, không phải “chờ mọi bất đồng bộ” tổng quát.

```js
async function checkResolvedBeforeReplacement(app, doc) {
  app.reset();
  doc.querySelector("#policy").value = "latest";
  doc.querySelector("#cooperate").checked = false;
  doc.querySelector("#outcome").value = "success";
  doc.querySelector("#topic").value = "dom";
  if (!app.start()) throw new Error("Không nhận A");
  const a = app.snapshot().activeId;
  app.finish(a);
  doc.querySelector("#topic").value = "events";
  if (!app.start()) throw new Error("Không nhận B");
  const b = app.snapshot().activeId;
  await new Promise((resolve) => queueMicrotask(resolve));
  const s = app.snapshot();
  if (s.activeId !== b || s.committedId !== null) {
    throw new Error("Continuation A đã thay quyền hoặc kết quả");
  }
  if (doc.querySelector("#result").getAttribute("aria-busy") !== "true") {
    throw new Error("Finally A đã tắt busy của B");
  }
  app.finish(b);
  await new Promise((resolve) => queueMicrotask(resolve));
  if (app.snapshot().committedId !== b) throw new Error("B chưa công bố");
  return { a, b, committed: app.snapshot().committedId };
}
```

Đây là kiểm tra logic controller với hợp đồng fixture đã nêu. Nếu thêm await mới vào execute, phải bổ sung tín hiệu quan sát bước đó, không tăng số lần queueMicrotask theo phỏng đoán.

### Đáp án bài 3

createLab nguyên gốc nhận một đối tượng kiểu Document vì dùng querySelector, createElement, activeElement và defaultView. Không được truyền thẳng một section rồi giả định các API đó đều có.

Một cách giữ nguyên factory trong bài là tạo **adapter nhỏ của riêng lab**, không phải triển khai Document. Đoạn sau thay dòng cuối `const app = createLab(document);` trong bản sao chưa khởi tạo. Nó clone đúng markup tĩnh do bài sở hữu, đổi ID/IDREF, rồi ánh xạ các khóa cũ của factory tới node riêng:

```js
function makeTwoLabs(doc) {
  const originals = [
    doc.querySelector("#scope"), doc.querySelector("#controls"),
    doc.querySelector("#status"), doc.querySelector("#pending"),
    doc.querySelector("#result"),
    doc.querySelector("#jobs-title").parentElement,
    doc.querySelector("#trace-title").parentElement
  ];
  const used = new Set(Array.from(doc.querySelectorAll("[id]"), (n) => n.id));

  function mount(prefix, title) {
    const section = doc.createElement("section");
    const heading = doc.createElement("h2");
    heading.textContent = title;
    heading.id = prefix + "-heading";
    if (used.has(heading.id)) throw new Error("Trùng tiền tố");
    used.add(heading.id);
    section.setAttribute("aria-labelledby", heading.id);
    section.append(heading);
    for (const source of originals) section.append(source.cloneNode(true));
    const byKey = new Map();
    for (const node of section.querySelectorAll("[id]")) {
      if (node === heading) continue;
      const key = node.id;
      const id = prefix + "-" + key;
      if (used.has(id)) throw new Error("Trùng ID");
      used.add(id);
      byKey.set("#" + key, node);
      node.id = id;
    }
    for (const node of section.querySelectorAll("[for], [aria-labelledby], [aria-describedby]")) {
      for (const attr of ["for", "aria-labelledby", "aria-describedby"]) {
        if (!node.hasAttribute(attr)) continue;
        node.setAttribute(attr, node.getAttribute(attr).split(/\s+/).map((key) => {
          const target = byKey.get("#" + key);
          if (!target) throw new Error("IDREF ngoài phạm vi");
          return target.id;
        }).join(" "));
      }
    }
    doc.body.append(section);
    const adapter = {
      querySelector: (selector) => byKey.get(selector) || null,
      createElement: (tag) => doc.createElement(tag),
      defaultView: doc.defaultView,
      get activeElement() { return doc.activeElement; }
    };
    return { section, node: (key) => byKey.get("#" + key), app: createLab(adapter) };
  }

  const left = mount("left", "Vùng trái");
  const right = mount("right", "Vùng phải");
  for (const source of originals) source.remove();
  const ids = Array.from(doc.querySelectorAll("[id]"), (n) => n.id);
  if (new Set(ids).size !== ids.length) throw new Error("ID không duy nhất");
  return { left, right };
}

const pair = makeTwoLabs(document);
```

Đường query của factory dùng đúng các khóa ID cố định đã lập Map; adapter không chuyển tiếp mọi selector tùy ý. Các node được tạo cho job/hàng không có ID nên không phát sinh ID trùng. Quy tắc CSS theo ID như `#trace` trong lab gốc cần đổi thành class hoặc selector theo section nếu muốn giữ đúng hình thức của hai bản sao; điều đó không phải kiểm tra render đã chạy.

Đặt `cooperate.checked=false`, `outcome.value="success"` và `policy.value="latest"` ở từng vùng; dùng `pair.left.node("topic")` để chọn nhóm. Mỗi lần start, lưu activeId từ **đúng app**: số 1 của trái và số 1 của phải vẫn là hai run khác nhau. Sau thứ tự đề bài, right.committedId là phải-A, left.committedId là trái-B; hoàn tất trái-A không thay cả hai. Kiểm tra bàn phím/nhãn/status trên trình duyệt vẫn là lượt kiểm tra riêng.

### Đáp án bài 4

Cổng dưới giữ tối đa sáu bước và không đụng DOM. Nó trả raw cho execute tự validate; cancel kết thúc Promise chứ không chỉ xóa nó khỏi Map.

```js
function createPreparationGate(limit = 6) {
  const pending = new Map();
  function request(id, raw) {
    if (pending.has(id) || pending.size >= limit) {
      return Promise.reject(new Error("Cổng chuẩn bị không nhận thêm"));
    }
    return new Promise((resolve, reject) => {
      pending.set(id, { raw, resolve, reject });
    });
  }
  function finish(id) {
    const step = pending.get(id);
    if (!step) return false;
    pending.delete(id);
    step.resolve(step.raw);
    return true;
  }
  function cancel(id, reason) {
    const step = pending.get(id);
    if (!step) return false;
    pending.delete(id);
    step.reject(reason);
    return true;
  }
  function clear(reason) {
    for (const id of Array.from(pending.keys())) cancel(id, reason);
  }
  return Object.freeze({ request, finish, cancel, clear, size: () => pending.size });
}
```

Tạo `const preparation = createPreparationGate();` **bên trong** createLab để không chia sẻ giữa instance. Trong execute, thay hai dòng nhận/xác thực dữ liệu bằng đoạn sau; giữ nguyên catch/finally và đoạn guard trước commit phía dưới:

```js
const raw = await fixture.request(run);
if (!owns(run)) {
  log("Bỏ dữ liệu cũ trước bước chuẩn bị #" + run.id);
  return;
}
const waiting = preparation.request(run.id, raw);
const stopPreparation = () => preparation.cancel(run.id, run.controller.signal.reason);
const cooperativePreparation = run.input.cooperate;
if (cooperativePreparation) {
  run.controller.signal.addEventListener("abort", stopPreparation, { once: true });
}
let prepared;
try {
  // Kiểm tra để giữ hợp đồng nếu cách mở cổng được đổi sau này.
  if (cooperativePreparation && run.controller.signal.aborted) stopPreparation();
  prepared = await waiting;
} finally {
  if (cooperativePreparation) {
    run.controller.signal.removeEventListener("abort", stopPreparation);
  }
}
const next = validateAndCopy(prepared, run.input);
```

Xuất `prepare: preparation.finish` và `preparing: preparation.size` trong API trả về để harness điều khiển. Trong reset và onPageHide, gọi thêm `preparation.clear(new DOMException("Kết thúc bước chuẩn bị", "AbortError"));` sau khi thu hồi active. Như vậy reset/pagehide kết thúc cả Promise đã qua bước fixture. Cờ hợp tác của lượt được dùng lại cho bước chuẩn bị **chỉ trong bài tập này**; sản phẩm thật có thể cần hai hợp đồng khác nhau.

- **Nhánh không hợp tác:** sau dữ liệu A, cổng có A; nhận B thu hồi A nhưng không xóa cổng A. Gọi prepare(A); guard sau await loại A trước commit. Hoàn tất dữ liệu B, rồi prepare(B), B mới được công bố.
- **Nhánh hợp tác:** nhận B làm abort A và reject bước chuẩn bị A; catch A thấy mất quyền nên không báo lỗi hiện hành. prepare(A) về sau trả false vì bước đã kết thúc.
- Nếu raw đã có nhưng quyền đã mất **trước khi mở cổng**, guard đầu đoạn bỏ raw luôn, không tạo một bước vô ích. Cả hai guard có vị trí riêng.
- Cổng đầy tạo rejection được execute xử lý. Trần fixture và trần chuẩn bị là hai giới hạn khác nhau; không được cộng tùy tiện thành cùng một hạn mức.

### Đáp án bài 5

Bản vá sau áp dụng độc lập lên lab nguyên gốc. Nếu kết hợp với bài 4, destroy còn phải clear cổng preparation sau khi thu hồi quyền. Không cần thay mã của bộ cung cấp fixture, nhưng phải chặn callback UI mà nó gọi.

Bên trong createLab, đặt `let destroyed = false;` **trước** các biến/hàm dùng nó. Thêm guard đầu các hàm có thể ghi UI hoặc được gọi từ bên ngoài:

- `log`, `updateStatus`, `render`, `renderJobs`, `cancel`, `reset`, `onPageHide`: `if (destroyed) return;`.
- `start`: `if (destroyed) return false;` trước kiểm tra supported.
- Thay owns bằng `return !destroyed && state.active === run && !run.controller.signal.aborted;`.
- Không xuất thẳng fixture.finish nữa; dùng wrapper bên dưới. Handler nút job cũ vẫn có thể còn closure, nhưng sau clear thì finish không tìm thấy job và không ghi gì.

```js
function finishAlive(id) {
  if (destroyed) return false;
  return fixture.finish(id);
}

function destroy() {
  if (destroyed) return false;
  destroyed = true;       // Chặn mọi callback UI trước khi abort/clear.
  const old = state.active;
  state.active = null;    // Thu hồi chủ trước listener abort đồng bộ.
  const reason = new DOMException("Instance đã hủy", "AbortError");
  ui.controls.removeEventListener("submit", onSubmit);
  ui.cancel.removeEventListener("click", onCancel);
  ui.reset.removeEventListener("click", reset);
  ui.policy.removeEventListener("change", onPolicyChange);
  root.defaultView.removeEventListener("pagehide", onPageHide);
  if (old) old.controller.abort(reason);
  fixture.clear(reason);  // Kết thúc cả job không hợp tác; renderJobs đã bị chặn.
  for (const nodes of jobNodes.values()) nodes.li.remove();
  jobNodes.clear();
  ui.start.disabled = true;
  ui.cancel.disabled = true;
  ui.reset.disabled = true;
  ui.policy.disabled = true;
  ui.topic.disabled = true;
  ui.outcome.disabled = true;
  ui.cooperate.disabled = true;
  ui.result.setAttribute("aria-busy", "false");
  ui.pending.textContent = "Instance đã hủy.";
  ui.jobCount.textContent = "0/6 công việc đang chờ.";
  ui.status.textContent = "Instance đã hủy; phần còn lại chỉ để đọc.";
  return true;
}
```

Trong API trả về, thêm `destroy` và đổi `finish: fixture.finish` thành `finish: finishAlive`. snapshot có thể giữ kết quả cuối để đọc, nhưng không cấp quyền khởi động lại. Các lần ghi trực tiếp cuối destroy là **lần công bố trạng thái đóng cuối cùng**, không phải callback muộn. Ghi nhận mốc so sánh UI sau khi destroy trả về.

| Kiểm tra | Kết quả phải có |
| --- | --- |
| Destroy lần đầu rồi lần hai | true, sau đó false; không lỗi |
| start/finish sau destroy | false; không thêm job hoặc cập nhật UI |
| Job hợp tác và không hợp tác còn chờ | Map job rỗng; các rejection đều có đường catch cũ |
| Finish A rồi destroy trước continuation A | Continuation không commit, không đổi busy/status/trace sau mốc đóng |
| Click nút job cũ đã được giữ tham chiếu | Không có job; không hồi sinh instance |
| Destroy trái trong hai instance | Phải còn nhận và hoàn tất công việc riêng |
| Kiểm tra sau khi các Promise đã tiếp tục | Toàn bộ UI kể cả trace giữ đúng mốc đóng |

Cờ sống ở owns chưa đủ nếu log cũ vẫn ghi trace, vì vậy phải chặn các kênh ghi riêng. Ngược lại, vô hiệu hóa nút không thay thế guard trong API. Ma trận này kiểm tra hợp đồng ứng dụng; cần công cụ/trình duyệt phù hợp để khảo sát giữ tham chiếu và bộ nhớ, không suy từ true/false của destroy.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao JavaScript trên một luồng vẫn cần chính sách về thứ tự kết quả UI?
2. Khi A và C có cùng input nhưng là hai ý định khác nhau, so sánh input có bảo vệ đúng quyền không?
3. Vì sao không đặt busy=false vô điều kiện trong finally?
4. Abort sau fulfilled có ngăn mọi continuation đã xếp chờ không?
5. Khi nào việc chỉ sửa select phải thu hồi lượt cũ, và khi nào chưa cần?
6. Một bảng fixture toàn PASS có đủ để kết luận focus, status và trình đọc màn hình hoạt động đúng không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Một lượt mã đồng bộ không tự làm cho toàn bộ quá trình qua nhiều await trở thành một giao dịch. Ý định mới có thể được nhận trước continuation cũ, nên cần kiểm tra quyền ở ranh giới công bố.
2. Không. Cùng dữ liệu không phải cùng danh tính; A đã bị thay thế không được sống lại vì C cũng chọn DOM. Token hay tham chiếu run phải theo từng lần nhận.
3. Finally cũ vẫn có thể chạy trong lúc B đang active. Busy của vùng là trạng thái dùng chung, nên chỉ chủ hiện hành được kết thúc nó; tài nguyên riêng của A vẫn có thể dọn riêng.
4. Không. Fulfilled không trở lại pending; đoạn tiếp theo có thể đã được lên lịch. Thu hồi active và guard chặn việc công bố dù công việc không còn hủy được.
5. Theo hợp đồng điểm nhận ý định: lab chỉ nhận khi submit nên đổi select là bản nháp. Giao diện nhận ý định ngay khi gõ phải thu hồi ngay tại cập nhật đó nếu kết quả trước không còn phù hợp, không chờ debounce.
6. Không. Fixture kiểm tra các bất biến với đầu vào/thứ tự đã chọn. Nó không chứng minh browser scheduling, native focus, lời thông báo AT hoặc tuân thủ toàn bộ WCAG; cần ghi riêng môi trường, thao tác và kết quả thực.

</details>

## Checklist trước khi xuất bản

- [ ] Ghi rõ điểm nhận ý định và hành vi của việc sửa bản nháp.
- [ ] Chọn mới nhất thay thế, giữ lượt hay hàng đợi theo tác vụ; không đổi ngầm.
- [ ] Cấp danh tính mới cho mỗi lượt được nhận, kể cả input trùng nhau.
- [ ] Snapshot gồm cả dữ liệu và ngữ cảnh hiển thị, với độ sâu sao chép được công bố.
- [ ] Thu hồi quyền trước abort và trước khi view/instance hết tuổi thọ.
- [ ] Loader/bước chuẩn bị không tự ghi vào vùng kết quả dùng chung.
- [ ] Kiểm tra quyền ở commit thành công, thông báo lỗi, trạng thái rỗng và finally.
- [ ] Có ca B trước A, A lỗi sau B, resolve trước thay thế và dữ liệu qua hai await.
- [ ] Trần job và nhật ký hữu hạn; reset/destroy kết thúc các Promise do fixture giữ.
- [ ] Chủ sở hữu cho từng widget độc lập; hai instance không chia sẻ active hay Map job.
- [ ] Kiểm tra riêng nhãn, bàn phím, điểm tiếp tục khi gỡ nút và thông báo status trên browser/AT.
- [ ] Báo rõ kết quả nào là kiểm tra tĩnh, fixture/controller, browser hoặc AT; không suy diễn bằng chứng.

## 10. Điều cần mang theo

Kết quả trả về muộn không có quyền mặc định. Chính sách của ứng dụng mới quyết định quyền ấy.

Bắt đầu bằng điểm nhận ý định và đơn vị sở hữu. Chụp đầu vào, cấp danh tính lượt, thu hồi quyền đúng lúc, chuẩn bị snapshot rồi kiểm tra trước khi công bố. Dùng signal để giảm công việc thừa khi được hỗ trợ, nhưng không giao luôn trách nhiệm bảo vệ giao diện cho signal.

Cuối cùng, đọc tất cả những gì một continuation có thể ghi: không chỉ danh sách, mà cả nhãn, thông báo, lỗi, trạng thái trống, busy và hành động tiếp theo. Một lab hoàn tất thủ công với ít công việc nhưng nhiều thứ tự được chọn rõ thường cho bằng chứng tốt hơn một ca thử dài mà không biết mình đang kiểm soát điều gì.

## Tài liệu tham khảo

- [WHATWG HTML — Event loops](https://html.spec.whatwg.org/multipage/webappapis.html#event-loops): nền tảng task/microtask; không thay chính sách nhận ý định.
- [WHATWG HTML — HostEnqueuePromiseJob](https://html.spec.whatwg.org/multipage/webappapis.html#hostenqueuepromisejob): điểm tích hợp Promise jobs vào môi trường Web.
- [WHATWG DOM — Aborting ongoing activities](https://dom.spec.whatwg.org/#aborting-ongoing-activities): hợp đồng signal và trách nhiệm của API nghe hủy.
- [ECMAScript — Await](https://tc39.es/ecma262/multipage/control-abstraction-objects.html#await): cơ chế tiếp tục công việc async.
- [ECMAScript — Promise.prototype.finally](https://tc39.es/ecma262/multipage/control-abstraction-objects.html#sec-promise.prototype.finally): đối chiếu Promise cleanup với quyền ghi state của ứng dụng.
- [W3C WAI — Understanding Status Messages](https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html): phản hồi trạng thái không tự giành focus.
- [WHATWG HTML — Focus management APIs](https://html.spec.whatwg.org/multipage/interaction.html#focus-management-apis): tra điều kiện và phạm vi focus cho điểm tiếp tục sau khi gỡ nút fixture.
