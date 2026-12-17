# Xử lý phần tử không tồn tại và tham chiếu DOM đã mất hiệu lực

> **Trọng tâm:** Tách kết quả truy vấn vắng khỏi tham chiếu còn tồn tại nhưng không còn đại diện cho giao diện hiện hành. Nguyên tắc cốt lõi là kiểm tra cả vòng đời instance, phiên dữ liệu và vùng đích trước khi công bố kết quả, thay vì chỉ kiểm tra một biến còn truthy.

## Mục tiêu học tập

- Phân loại kết quả không khớp, selector sai cú pháp và phần tử bắt buộc bị thiếu bằng bằng chứng cụ thể.
- Kiểm chứng riêng danh tính đối tượng, connectivity và quan hệ sở hữu sau khi cây được thay đổi.
- Thiết kế thời điểm mount và cleanup phù hợp cho phần tử có sẵn lẫn vùng được render muộn.
- Chặn dữ liệu bất đồng bộ cũ ghi vào lựa chọn hoặc phiên giao diện mới.
- Lập ca kiểm thử cho thay vùng, đổi bài, dữ liệu lỗi và unmount mà không dùng thời gian chờ tùy ý để che lỗi.

Một selector không trả kết quả, một node bị tháo khỏi trang và một tác vụ bất đồng bộ trả dữ liệu cho phiên giao diện cũ là ba tình huống khác nhau. Nếu gom chúng thành một lỗi “DOM chưa tải xong”, ta dễ thêm timer, gắn lại listener nhiều lần hoặc cập nhật một đối tượng không còn đại diện cho giao diện hiện tại.

Bài học thuộc chương **Truy vấn DOM** của JavaScript Browser Platform. Phạm vi là đọc đúng kết quả truy vấn, xác định vòng đời của tham chiếu và giữ quyền cập nhật khi ứng dụng thay cây hoặc chờ dữ liệu. Các ví dụ chạy trong tài liệu HTML thông thường; không giả định một selector của trang có thể xuyên iframe hay Shadow DOM.

## 1. Phân loại sự vắng mặt trước khi chọn cách xử lý

`querySelector()` tìm một phần tử tại thời điểm gọi. Nếu selector hợp lệ nhưng không khớp, kết quả là `null`; nếu cú pháp không hợp lệ, nó có thể ném `SyntaxError`. Hai kết quả ấy cần bằng chứng và cách sửa khác nhau. `querySelectorAll()` không khớp thì trả danh sách rỗng, không phải `null`.

```js
const item = document.querySelector("#lesson-summary");
if (item === null) {
  console.info("Không có summary trong tài liệu đang truy vấn.");
}

const rows = document.querySelectorAll(".lesson-row");
console.log(rows.length); // 0 vẫn là một kết quả hợp lệ của truy vấn.
```

Đừng kết luận ngay nguyên nhân từ `null`. Cần ghi rõ bốn dữ kiện: **gốc truy vấn, selector, thời điểm và hợp đồng của phần tử**. Với cùng `#lesson-summary`, các tình huống có thể là:

| Tình huống | Bằng chứng cần kiểm tra | Phản ứng phù hợp |
| --- | --- | --- |
| ID trong HTML bị viết sai | Đối chiếu markup thực tế với selector cố định | Sửa hợp đồng; không giả vờ tính năng đã khởi tạo |
| Script chạy trước phần tử của HTML ban đầu | Thẻ script, `readyState`, vị trí parser đang đi tới | Chọn cách khởi tạo theo vòng đời tài liệu |
| Phần tử chỉ xuất hiện khi mở một tính năng | Trạng thái thành phần và hàm render tạo node | Truy vấn sau bước tạo hoặc để nơi tạo truyền tham chiếu |
| Không có bản ghi nên không có hàng để chọn | Model dữ liệu rỗng và thiết kế trạng thái rỗng | Hiển thị trạng thái rỗng, không gọi phương thức trên `null` |
| Truy vấn nhầm document hoặc root | URL, context DevTools, phần tử gốc | Chọn đúng root; không mở rộng ra toàn document để “tìm đại” |
| Selector sai cú pháp | Exception xảy ra ngay lúc truy vấn | Sửa selector, không chuyển exception thành dữ liệu rỗng |

Một phần tử bắt buộc để triển khai widget nên được kiểm tra **trước khi gắn bất kỳ handler nào**. Nếu cần đúng một vùng thông báo, `querySelector()` đơn lẻ không chứng minh tính duy nhất. Có thể kiểm tra số lượng và loại phần tử bằng một helper có hợp đồng rõ:

```js
function requireOne(root, selector, localName) {
  const found = root.querySelectorAll(selector);
  if (found.length !== 1 || found[0].localName !== localName) {
    throw new Error(`Cần đúng một ${localName} tại ${selector}`);
  }
  return found[0];
}
```

Selector trong helper này là cấu hình cố định của lập trình viên, không phải chuỗi nhập tùy ý. Exception là lỗi cấu trúc cần sửa, không phải thông báo bình thường “không có dữ liệu”. Khi có nhiều instance, root và hợp đồng của từng instance phải được xác định riêng.

Ngược lại, một badge được thiết kế là tùy chọn có thể được xử lý bằng nhánh vắng rõ nghĩa:

```js
const badge = root.querySelector("[data-role='optional-badge']");
if (badge) {
  badge.textContent = "Bản xem trước";
}
```

Optional chaining như `badge?.classList.add("ready")` có thể đúng với phần tử thật sự tùy chọn. Dùng nó cho nút lưu bắt buộc chỉ làm mất dấu lỗi: không có exception nhưng người học vẫn không lưu được. Cần đo thành công bằng đầu ra của tính năng, không bằng việc Console yên lặng.

## 2. Node bị tháo không làm biến JavaScript tự đổi thành null

Trong JavaScript thuần, “tham chiếu mất hiệu lực” thường là cách gọi ngắn cho **tham chiếu còn tồn tại nhưng không còn đúng với vai trò hiện tại**. Nó không nhất thiết là một đối tượng bị hỏng hay một con trỏ tới vùng nhớ đã giải phóng.

Thử trên một fixture riêng trong trang:

```js
const box = document.createElement("section");
const oldLabel = document.createElement("p");
oldLabel.textContent = "Bản cũ";
box.append(oldLabel);
document.body.append(box);

const freshLabel = document.createElement("p");
freshLabel.textContent = "Bản mới";
box.replaceChildren(freshLabel);

oldLabel.textContent = "Đã ghi nhưng không thấy trong box";
console.log({
  oldIsNull: oldLabel === null,
  oldConnected: oldLabel.isConnected,
  boxOwnsOld: box.contains(oldLabel),
  sameObject: oldLabel === freshLabel,
  visibleText: box.textContent,
});

box.remove();
```

Với fixture này, bốn giá trị đầu lần lượt là `false`, `false`, `false`, `false`; chữ của `box` vẫn là “Bản mới”. Phép gán cho `oldLabel` đã chạy, nhưng nó sửa một node đang tách rời. Thêm một `if (oldLabel)` không giải quyết được, vì biến vẫn giữ một đối tượng truthy.

Việc dựng một node khác với cùng `id` cũng không chuyển tham chiếu cũ sang node mới. `id` là dữ kiện truy vấn; so sánh `===` mới xác định hai biến có cùng đối tượng hay không. Tương tự, một listener gắn trên node cũ không được “kế thừa theo ID” bởi node thay thế.

Có trường hợp giữ node tách rời là chủ đích: ta xây một fragment trước khi nối vào trang, hoặc tạm tháo một panel để dùng lại. Vì vậy, `isConnected === false` không đồng nghĩa mọi thao tác trên node đều sai. Điều cần hỏi là: **hàm này đang sửa một bản nháp tách rời hay đang cam kết cập nhật giao diện hiện hành?**

Nếu giữ tham chiếu tới cây đã tháo trong một biến sống lâu, timer, callback hoặc registry, ứng dụng có thể giữ cả dữ liệu không còn cần. Không phải mọi lần tháo node đều gây rò bộ nhớ, nhưng thao tác tháo không thay cho việc quản lý các nơi còn giữ tham chiếu. Cleanup phải dựa trên những tài nguyên thành phần đã tạo.

## 3. Kiểm tra connectivity, phạm vi và định danh là ba phép kiểm tra riêng

Có thể nghĩ theo ba câu hỏi:

1. Node còn nối với một Document không?
2. Node còn thuộc root mà tính năng sở hữu không?
3. Node có phải phiên bản hiện tại mà tác vụ này được phép sửa không?

`node.isConnected` trả lời câu hỏi thứ nhất, không tự trả lời hai câu còn lại. Một node có thể bị chuyển từ bảng A sang bảng B mà vẫn nối với document. Một root cũ vẫn có thể nằm trong trang nhưng không còn là instance mà router coi là đang hoạt động.

`root.contains(node)` kiểm tra quan hệ trong cây, có tính cả chính root. Nó không chứng minh tính duy nhất của ID, trạng thái hiển thị hay quyền cập nhật dữ liệu. Với widget chỉ quản lý light DOM, đây có thể là một phần của điều kiện sở hữu; không dùng nó như phép kiểm tra xuyên mọi ranh giới shadow tree.

So sánh node hiện hành với node đã giữ giải quyết một lớp khác:

```js
const before = root.querySelector("[data-role='result']");
// Một bước của ứng dụng có thể thay vùng result ở giữa hai thời điểm.
const now = root.querySelector("[data-role='result']");
console.log({
  hasCurrentResult: now !== null,
  sameInstance: before === now,
  oldStillInRoot: before !== null && root.contains(before),
});
```

Đoạn trên minh họa các phép đọc, không tự tạo ra sự thay đổi. Muốn tái hiện việc khác đối tượng, phải thực sự gọi bước render thay node giữa hai lần truy vấn trong fixture của mình.

Không nên “cứ truy vấn lại là xong” ở mọi callback. Nếu người học đã chọn bài B mà request cho bài A mới trả về, truy vấn lại sẽ tìm vùng result của B. Ghi dữ liệu A vào node mới tìm thấy vẫn là lỗi, chỉ khác là lần này lỗi hiện ra trên màn hình.

Trong ứng dụng có iframe, tham chiếu vào document con cũ cũng cần được xem theo vòng đời điều hướng. `ownerDocument` nói node thuộc tài liệu nào, không cam kết đó là tài liệu hiện đang được iframe hiển thị. Cách xử lý hợp lệ phụ thuộc quan hệ nguồn và hợp đồng giữa các trang; không dùng truy vấn toàn cục để vượt ranh giới.

## 4. Chọn thời điểm và nơi sở hữu việc truy vấn

Với phần tử do parser tạo trong HTML ban đầu, có thể đặt entry module trong HTML hoặc dùng classic script ngoài với `defer`. Nếu một tiện ích có thể được nạp cả trước và sau `DOMContentLoaded`, dùng nhánh readiness:

```js
function start() {
  const root = document.getElementById("lesson-demo");
  if (!root) {
    throw new Error("Trang này phải có #lesson-demo khi khởi tạo.");
  }
  mountLessonDemo(root);
}

if (document.readyState === "loading") {
  document.addEventListener("DOMContentLoaded", start, { once: true });
} else {
  start();
}
```

Đây là một **mẫu entry thay thế**, không chép thêm bên cạnh entry đã mount cùng widget. `once: true` chỉ giới hạn listener đó chạy một lần; nó không tự ngăn hai module khác nhau cùng gọi `start()`.

Readiness của tài liệu không bảo đảm panel tạo bởi dữ liệu sau đó đã tồn tại. Trong trường hợp đó, để hàm tạo panel gọi `mount(panel)` sau khi nối node, hoặc để nó truyền các node cần thiết trực tiếp. Tránh dùng `setTimeout(..., 1000)` làm giao thức “chắc DOM đã có”: một giây không biểu đạt quan hệ tạo node, và callback có thể chạy sau khi panel đã bị đóng.

Với widget sở hữu một vùng con:

- Có thể giữ tham chiếu tới các anchor ổn định đã kiểm tra tại lúc mount.
- Khi dựng lại một vùng động, thay tham chiếu hiện hành cùng lúc render.
- Khi dữ liệu bất đồng bộ về, kiểm tra cả tác vụ và đích hiện hành.
- Khi unmount, vô hiệu hóa tác vụ và gỡ listener mà widget đã tạo.

Event delegation giúp gắn listener ở một root ổn định thay vì gắn lại vào từng hàng sau render. Nhưng delegation không thay cho kiểm tra node thuộc đúng danh sách hoặc đúng instance. Nếu thay chính root, listener trên root cũ không tự chuyển sang root mới.

## 5. Sản phẩm mẫu: vùng chi tiết được dựng lại khi đang chờ dữ liệu

### Dữ kiện và đầu ra

Tạo hai file trong một thư mục thử nghiệm riêng, phục vụ qua máy chủ HTTP tĩnh của môi trường phát triển. Không cần API hay thư viện. Trang có ba bài: Cây DOM, Sự kiện, Biểu mẫu. “Nạp chi tiết” mô phỏng một tác vụ chờ 900 ms rồi trả bản ghi trong bộ nhớ. Khoảng chờ là dữ kiện thí nghiệm, không phải số đo mạng hay cách đợi DOM.

Người học có thể chọn bài khác, dựng lại vùng chi tiết hoặc xóa bài được chọn ngay khi tác vụ đang chờ. Kết quả cũ không được ghi vào vùng mới. Một báo cáo primitive cho biết tham chiếu trước đó còn nối với trang hay không. Công tắc lỗi dùng để thử một lần đọc thất bại mà không cần sửa hệ thống bên ngoài.

File `index.html`:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Quan sát vòng đời tham chiếu DOM</title>
  <script type="module" src="./app.js"></script>
  <style>
    body { max-width: 54rem; margin: 2rem auto; padding: 0 1rem; font: 1rem/1.6 system-ui; }
    button { margin: .2rem; padding: .4rem .65rem; }
    button[aria-pressed="true"] { outline: .2rem solid #185abc; }
    [data-role="detail-slot"] { border: 1px solid #777; padding: 1rem; margin-top: 1rem; }
    pre { white-space: pre-wrap; background: #eee; padding: 1rem; }
  </style>
</head>
<body>
  <h1>Chi tiết của bài đang chọn</h1>
  <section id="lesson-demo" aria-label="Bảng bài học">
    <ul data-role="list"></ul>
    <button type="button" data-action="load">Nạp chi tiết</button>
    <button type="button" data-action="rebuild">Dựng lại vùng chi tiết</button>
    <button type="button" data-action="remove">Xóa bài đang chọn</button>
    <button type="button" data-action="reset">Khôi phục danh sách</button>
    <label><input type="checkbox" data-role="fail"> Mô phỏng lỗi lần đọc tiếp</label>
    <div data-role="detail-slot"></div>
    <p data-role="status" role="status"></p>
    <pre data-role="report" aria-label="Trạng thái các tham chiếu"></pre>
  </section>
</body>
</html>
```

File `app.js`:

```js
const SOURCE = new Map([
  ["dom", { title: "Cây DOM", summary: "Đọc cây, loại node và quan hệ cha–con." }],
  ["events", { title: "Sự kiện", summary: "Chọn đúng đích và quản lý listener." }],
  ["forms", { title: "Biểu mẫu", summary: "Tách giá trị hiện hành khỏi mặc định." }],
]);

function mockRead(key, shouldFail, signal) {
  return new Promise((resolve, reject) => {
    if (signal.aborted) {
      reject(signal.reason);
      return;
    }
    const onAbort = () => {
      clearTimeout(timer);
      reject(signal.reason);
    };
    const timer = setTimeout(() => {
      signal.removeEventListener("abort", onAbort);
      if (shouldFail) {
        reject(new Error("Lỗi đọc dữ liệu được mô phỏng."));
        return;
      }
      const item = SOURCE.get(key);
      if (!item) {
        reject(new Error("Không có bản ghi cho mã đã yêu cầu."));
        return;
      }
      resolve({ key, ...item });
    }, 900);
    signal.addEventListener("abort", onAbort, { once: true });
  });
}

function mountLessonDemo(root) {
  const doc = root.ownerDocument;
  const view = doc.defaultView;
  if (!view || !root.isConnected || root.id !== "lesson-demo") {
    throw new Error("Cần root #lesson-demo đang nối với tài liệu của trang.");
  }
  if (doc.querySelectorAll("#lesson-demo").length !== 1) {
    throw new Error("Root của thí nghiệm phải có ID duy nhất.");
  }
  function need(selector, name) {
    const nodes = root.querySelectorAll(selector);
    if (nodes.length !== 1 || nodes[0].localName !== name) {
      throw new Error(`Cần đúng một ${name} tại ${selector}`);
    }
    return nodes[0];
  }
  const list = need(":scope > [data-role='list']", "ul");
  const slot = need(":scope > [data-role='detail-slot']", "div");
  const status = need(":scope > [data-role='status']", "p");
  const report = need(":scope > [data-role='report']", "pre");
  const fail = need(":scope > label > [data-role='fail']", "input");
  const load = need(":scope > [data-action='load']", "button");
  const rebuild = need(":scope > [data-action='rebuild']", "button");
  const remove = need(":scope > [data-action='remove']", "button");
  const reset = need(":scope > [data-action='reset']", "button");
  if (fail.type !== "checkbox") throw new Error("Công tắc lỗi phải là checkbox.");

  const events = new AbortController();
  let records = new Map(SOURCE);
  let selected = "dom";
  let currentResult = null;
  let previousResult = null;
  let pending = null;
  let version = 0;
  let disposed = false;

  function rootIsCurrent() {
    return !disposed && root.isConnected && root.ownerDocument === doc &&
      doc.getElementById("lesson-demo") === root;
  }
  function ownsResult(node) {
    return rootIsCurrent() && slot.parentElement === root &&
      node !== null && node === currentResult && slot.contains(node);
  }
  function announce(message) {
    if (rootIsCurrent() && status.parentElement === root) {
      status.textContent = message;
    }
  }
  function snapshot() {
    const value = {
      selected,
      pending: pending !== null,
      currentConnected: currentResult?.isConnected ?? false,
      currentOwned: ownsResult(currentResult),
      previousExists: previousResult !== null,
      previousConnected: previousResult?.isConnected ?? false,
      previousInSlot: previousResult !== null && slot.contains(previousResult),
      sameObject: previousResult !== null && previousResult === currentResult,
      disposed,
    };
    if (rootIsCurrent() && report.parentElement === root) {
      report.textContent = JSON.stringify(value, null, 2);
    }
    return value;
  }
  function cancelCurrent() {
    version += 1;
    pending?.abort();
    pending = null;
  }
  function render() {
    if (!rootIsCurrent()) return;
    cancelCurrent();
    previousResult = currentResult;
    const group = doc.createDocumentFragment();
    for (const [key, record] of records) {
      const li = doc.createElement("li");
      const button = doc.createElement("button");
      button.type = "button";
      button.dataset.key = key;
      button.textContent = record.title;
      button.setAttribute("aria-pressed", String(key === selected));
      li.append(button);
      group.append(li);
    }
    list.replaceChildren(group);
    const panel = doc.createElement("article");
    const heading = doc.createElement("h2");
    const result = doc.createElement("p");
    result.dataset.role = "result";
    if (selected === null) {
      heading.textContent = "Danh sách trống";
      result.textContent = "Khôi phục danh sách để tiếp tục thử.";
      currentResult = null;
    } else {
      heading.textContent = records.get(selected).title;
      result.textContent = "Chưa nạp chi tiết của vùng này.";
      currentResult = result;
    }
    panel.append(heading, result);
    slot.replaceChildren(panel);
    load.disabled = selected === null;
    rebuild.disabled = selected === null;
    remove.disabled = selected === null;
    announce(selected === null ? "Không có bài được chọn." : "Vùng chi tiết mới đã sẵn sàng.");
    snapshot();
  }
  function stillCurrent(token, key, target) {
    return token === version && selected === key && records.has(key) && ownsResult(target);
  }
  async function readSelected() {
    if (!rootIsCurrent() || selected === null) return;
    const key = selected;
    const target = currentResult;
    if (!ownsResult(target)) {
      announce("Vùng chi tiết đã bị thay ngoài hợp đồng; cần dựng lại.");
      return;
    }
    cancelCurrent();
    const token = version;
    const request = new AbortController();
    pending = request;
    announce("Đang đọc chi tiết của bài được chọn.");
    snapshot();
    try {
      const data = await mockRead(key, fail.checked, request.signal);
      if (!stillCurrent(token, key, target)) return;
      if (data.key !== key || typeof data.summary !== "string") {
        throw new Error("Dữ liệu không khớp hợp đồng của yêu cầu.");
      }
      target.textContent = data.summary;
      announce(`Đã nạp: ${data.title}.`);
    } catch (error) {
      if (!stillCurrent(token, key, target) || request.signal.aborted) return;
      target.textContent = "Chưa có chi tiết mới; có thể thử lại.";
      console.error(error);
      announce("Lượt đọc thất bại. Bỏ công tắc lỗi rồi thử lại.");
    } finally {
      if (pending === request) pending = null;
      snapshot();
    }
  }
  function choose(event) {
    if (!rootIsCurrent() || !(event.target instanceof view.Element)) return;
    const button = event.target.closest("button[data-key]");
    if (!button || button.parentElement?.parentElement !== list) return;
    const key = button.dataset.key;
    if (!records.has(key)) return;
    selected = key;
    render();
  }
  function removeSelected() {
    if (!rootIsCurrent() || selected === null) return;
    records.delete(selected);
    selected = records.keys().next().value ?? null;
    render();
  }
  function restore() {
    if (!rootIsCurrent()) return;
    records = new Map(SOURCE);
    selected = "dom";
    render();
  }
  function dispose() {
    if (disposed) return;
    announce("Widget đã đóng; tải lại trang để bắt đầu thí nghiệm mới.");
    disposed = true;
    cancelCurrent();
    events.abort();
    currentResult = null;
    previousResult = null;
  }

  const options = { signal: events.signal };
  list.addEventListener("click", choose, options);
  load.addEventListener("click", readSelected, options);
  rebuild.addEventListener("click", render, options);
  remove.addEventListener("click", removeSelected, options);
  reset.addEventListener("click", restore, options);
  render();
  return Object.freeze({ dispose, snapshot });
}

const root = document.getElementById("lesson-demo");
if (!root) throw new Error("Không có #lesson-demo trong trang thử nghiệm.");
const demo = mountLessonDemo(root);
// Điểm kiểm thử trong Console của bản lab, không phải một API production.
globalThis.lessonDemo = demo;
```

### Những lượt thử có kết quả xác định

1. Mở trang, bấm “Nạp chi tiết”, đợi tác vụ mô phỏng hoàn thành. Vùng chi tiết phải mô tả Cây DOM; báo cáo có `currentOwned: true`, `pending: false`.
2. Bấm nạp rồi bấm “Dựng lại vùng chi tiết” trước khi 900 ms hết. Vùng mới phải giữ “Chưa nạp chi tiết của vùng này”, không bị kết quả lượt cũ điền vào. Báo cáo cho thấy có `previousResult`, nhưng nó không còn nối với trang và không thuộc slot.
3. Bấm nạp Cây DOM rồi chọn Sự kiện ngay. Đầu ra đang chọn Sự kiện phải không nhận phần mô tả Cây DOM. Bấm nạp lần nữa để nhận đúng mô tả Sự kiện.
4. Bật công tắc lỗi, bấm nạp và để nguyên vùng. Thông báo phải nói thất bại, không nói thành công chỉ vì `await` đã kết thúc. Bỏ công tắc rồi nạp lại để xác nhận khôi phục.
5. Xóa lần lượt mọi bài. Không còn bài được chọn thì ba nút thao tác bài bị khóa, có trạng thái rỗng và không có lời gọi `.textContent` trên `null`. Nút khôi phục tạo model mới và vùng mới.
6. Trong Console, gọi `lessonDemo.dispose()` khi một lượt đọc đang chờ. Callback cũ không được đổi thông báo sau đóng. `lessonDemo.snapshot()` trả `disposed: true`; các nút không còn handler của widget. Tải lại trang để bắt đầu fixture mới.

Công tắc được đọc tại lúc bắt đầu yêu cầu. Đổi nó giữa lúc chờ không đổi dữ kiện đã truyền cho lượt đó. Muốn thử trường hợp khác, bắt đầu một lượt mới.

### Vì sao thiết kế như vậy?

- **Chốt cấu trúc trước hành vi.** `need()` xác nhận các anchor trước khi gắn listener. Nếu id hay loại phần tử sai, lỗi hiện tại lúc mount, không chờ tới một cú bấm mới xuất hiện.
- **Mã bài và đối tượng DOM là hai danh tính.** `key` xác định dữ kiện cần đọc; `target` xác định vùng của lần render. Hai điều kiện đều phải còn đúng.
- **Một nơi thay vùng thì cũng đổi tham chiếu.** `render()` cập nhật `currentResult` rồi thay cây trong slot. Nó giữ tối đa một tham chiếu trước đó để phục vụ thí nghiệm, không tích lũy mọi phiên bản.
- **Hủy tác vụ và kiểm tra phiên cùng tồn tại.** Mock hợp tác với `AbortSignal`, nên hủy sẽ giải phóng timer sớm. `version` vẫn thể hiện quyền công bố kết quả: không phải mọi adapter hay bước tính toán đều hủy được ngay như mock này.
- **Root có vòng đời riêng.** `dispose()` làm handler và tác vụ mất quyền hoạt động trước khi nơi quản lý tháo root. Guard `rootIsCurrent()` còn chặn việc ghi qua tham chiếu root đã bị thay; nó không tự tìm root khác để tiếp tục.

Ứng dụng này cố ý có các anchor trực tiếp ổn định. Mã bên ngoài không được tự thay `list`, `slot`, `status` hoặc `report` trong một instance đang chạy. Thí nghiệm thay riêng nội dung slot do `render()` sở hữu. Nếu cần thay toàn root trong ứng dụng một trang, gọi `dispose()` của instance cũ rồi mount instance mới theo một giao thức riêng.

## 6. Quản lý tác vụ cũ mà không che lỗi thật

Hủy không phải quay ngược thời gian. Nếu một bước đã hoàn tất hoặc không quan sát signal, nó có thể vẫn chạy tới callback. Với Fetch, nên truyền signal cho thao tác hỗ trợ hủy, nhưng đồng thời kiểm tra xem kết quả có còn thuộc yêu cầu hiện hành trước khi render. Đọc body và xác thực dữ liệu cũng là những bước phải có chính sách lỗi.

Một cổng cập nhật có thể xét lần lượt:

```mermaid
flowchart TD
    Arrive["Kết quả của một lượt đọc về"] --> Active{"Instance còn hoạt động?"}
    Active -->|Không| Ignore["Không công bố kết quả cũ"]
    Active -->|Có| Version{"Mã phiên còn khớp?"}
    Version -->|Không| Ignore
    Version -->|Có| Key{"Bản ghi đang chọn còn khớp?"}
    Key -->|Không| Ignore
    Key -->|Có| Target{"Đích còn là vùng hiện hành được sở hữu?"}
    Target -->|Không| Ignore
    Target -->|Có| Data{"Dữ liệu đúng hợp đồng?"}
    Data -->|Không| Error["Báo lỗi của lượt hiện hành"]
    Data -->|Có| Render["Cập nhật đích và thông báo thành công"]
    Ignore --> Cleanup["Chỉ dọn cờ pending do chính request sở hữu"]
    Error --> Cleanup
    Render --> Cleanup
```

Các điều kiện cụ thể tùy kiến trúc. Không phải widget nào cũng cần mọi check ở trên, nhưng phải có một nơi chịu trách nhiệm cho lựa chọn ấy. Với một framework, dùng hợp đồng lifecycle và state của framework thay vì tự sửa cây mà framework sở hữu; vẫn cần hiểu vì sao một closure có thể giữ dữ kiện cũ.

Đừng đặt `try/catch` bao quanh toàn ứng dụng rồi `catch {}`. Điều đó làm selector sai, dữ liệu sai và lỗi lập trình biến thành “không có gì xảy ra”. Trong ví dụ, trường hợp hủy hoặc mất quyền công bố bị bỏ qua có chủ đích; lỗi đọc của lượt vẫn hiện hành được ghi Console và báo trạng thái thất bại. Lỗi cấu trúc ban đầu được để lộ để sửa fixture.

Tương tự, một `finally` của request cũ không nên tự bật/tắt giao diện thuộc request mới. Trong code, chỉ request còn là `pending` mới được xóa cờ pending. Nếu thêm `loading` hoặc khóa nút theo request, hãy áp dụng cùng điều kiện sở hữu cho nhánh cleanup đó.

## 7. Chẩn đoán bằng ảnh chụp có mốc thay vì nhìn biến truthy

Khi người học báo “đã ghi text nhưng màn hình không đổi”, lấy ảnh chụp primitive gần chỗ ghi:

```js
const result = root.querySelector("[data-role='result']");
console.log({
  rootConnected: root.isConnected,
  resultExists: result !== null,
  resultConnected: result?.isConnected ?? false,
  resultInRoot: result !== null && root.contains(result),
  documentMatches: result?.ownerDocument === document,
  textAtThisMoment: result?.textContent ?? null,
});
```

Trong snippet này, `document` là tài liệu của context Console đang chọn. Nếu root đến từ một tài liệu khác, phép so sánh có thể là `false` mà không có lỗi ở node. Vì vậy luôn ghi URL và execution context của lượt chẩn đoán.

Một log đối tượng node mở rộng sau đó không phải bản chụp bất biến của mọi property lúc log. Có thể lấy primitive hoặc ánh xạ `Array.from(nodes, node => ({ id: node.id, text: node.textContent }))` khi cần đối chiếu hai mốc. Đừng quy kết thứ tự mạng hoặc render chỉ từ thứ tự mở các log trong DevTools.

Một trình tự điều tra hiệu quả:

1. Tái hiện từ một lần tải sạch, ghi bước tạo, thay và tháo thành phần.
2. Xác nhận selector là dữ kiện cố định đúng cú pháp và root đúng instance.
3. Tách “không có node” khỏi “node cũ vẫn có nhưng không sở hữu giao diện”.
4. Đặt breakpoint ngay trước bước thay cây và trước bước công bố dữ liệu.
5. So sánh `===`, connectivity, key và số phiên ở hai thời điểm.
6. Sửa đúng hợp đồng, rồi thử cả đường thành công và đường đóng/đổi lựa chọn khi chờ.

Nếu phần tử vẫn được tìm thấy mà không nhìn thấy, kiểm tra CSS, thuộc tính `hidden`, hình học và accessibility bằng tầng công cụ phù hợp. Selector và `isConnected` không phải phép đo khả năng nhìn thấy hoặc tương tác.

## Lỗi thường gặp và cách sửa

Chốt một fixture sạch, gốc truy vấn và mốc đọc trước khi đối chiếu bảng. Một lỗi yên lặng không phải một tính năng đã thành công.

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa có thể kiểm chứng |
| --- | --- | --- |
| Đặt timer một giây sau khi selector trả `null`. | Timer không tạo ID sai hay biểu đạt quan hệ render; khi nó chạy, panel còn có thể đã đóng. | Với HTML ban đầu, dùng entry phù hợp; với panel động, mount sau bước tạo. Thử cả đường mở muộn và đóng trước callback. |
| Dùng optional chaining cho mọi anchor bắt buộc. | Widget có thể chỉ gắn một nửa hành vi rồi không xuất ra kết quả; Console yên lặng che lỗi hợp đồng. | Kiểm tra số lượng và loại anchor trước nhóm `addEventListener`. Bỏ report trong bản sao và xác nhận lỗi xuất hiện ở mount. |
| Thay node bằng node mới có cùng ID rồi dùng biến cũ. | ID không đổi danh tính đối tượng; mã sửa cây tách rời hoặc listener chỉ còn nằm trên node trước. | Nơi render cập nhật tham chiếu hiện hành; đối chiếu `===`, `isConnected` và vùng sở hữu sau bước thay. |
| Chỉ dùng `node.isConnected` để cho phép ghi. | Node chuyển sang widget khác vẫn có thể nối với trang; kết quả bị ghi sai chủ sở hữu. | Kiểm tra đúng instance và quan hệ với root, kết hợp phiên dữ liệu nếu tác vụ có độ trễ. Thử di chuyển node giữa hai root đang nối. |
| Mỗi callback truy vấn lại result rồi ghi dữ liệu ngay. | Nó tìm được node mới của B nhưng vẫn giữ phản hồi cho A. Lần này lỗi hiện ra trên màn hình thay vì bị mất trong cây cũ. | Chốt key và token của request, so sánh với lựa chọn hiện hành rồi mới công bố. Thử “nạp A → chọn B → A về”. |
| Chỉ gọi `remove()` và coi như đã unmount toàn thành phần. | Listener, timer hoặc biến do ứng dụng giữ không tự được quản lý theo ý định lifecycle. Tác vụ không hợp tác với hủy có thể vẫn hoàn tất. | Gọi cleanup của instance: vô hiệu hóa phiên, hủy phần việc hỗ trợ hủy, bỏ listener và tham chiếu không cần. Thử dispose khi đang chờ. |
| Request cũ chạy `finally` và xóa cờ chờ của request mới. | Cleanup thiếu định danh request làm giao diện báo hết chờ dù lượt mới còn chạy. | Chỉ xóa pending khi `pending === request`. Thử bắt đầu hai lượt liên tiếp; cleanup lượt đầu không được sở hữu cờ của lượt sau. |

## Bài thực hành

Mỗi bài dùng một fixture hoặc lần tải sạch riêng. Các tên, ID và khoảng chờ dưới đây chỉ là dữ kiện thử nghiệm; không chạy trên trang sản phẩm.

1. **Tham chiếu cũ và node mới.** Tạo `div#box` nối với body, chứa `p#r` có chữ “Bản đầu”. Giữ `const old = box.firstElementChild`, thay con bằng một `p#r` mới có chữ “Bản hiện hành”, rồi ghi “Đã sửa” vào old. Nộp bảng gồm `old === document.getElementById("r")`, `old.isConnected`, `box.contains(old)` và chữ hiện tại của box. Kết thúc bằng tháo box.
2. **Cấu trúc bắt buộc thiếu.** Trong bản sao sản phẩm mẫu, đổi duy nhất `data-role="report"` thành `data-role="report-missing"`. Tải lại và đặt breakpoint ở nhóm đăng ký listener. Nộp nơi phát hiện lỗi, nhóm listener có được thực thi hay không và sửa đổi tối thiểu để khôi phục. Không dùng timer hoặc optional chaining cho report.
3. **Đích mới nhưng dữ liệu cũ.** Giả định có hai bài A/B và một vùng chi tiết. Lượt A bắt đầu tại token 1; người học chọn B và ứng dụng chuyển token thành 2, dựng node mới; phản hồi A về với token 1. Viết hàm thuần `mayPublish(job, current)` trả boolean từ token, key, disposed và cờ ownsTarget. Nộp kết quả cho ba ca: A cũ/B hiện hành; B đúng nhưng ownsTarget false; B đúng và được sở hữu. Chỉ ca cuối được phép công bố.
4. **Tháo root và dispose.** Trong hai lần tải riêng của sản phẩm, bắt đầu nạp rồi: lần A chỉ gọi `detached.remove()` trên root đã giữ; lần B gọi `lessonDemo.dispose()` trước khi tháo. Nộp bảng dự đoán `disposed`, quyền cập nhật, timer mô phỏng và listener của instance sau thao tác. Dùng snapshot và breakpoint để đối chiếu; khôi phục bằng tải lại, không tiếp tục mount chồng trên instance cũ.

<details>
<summary>Đáp án gợi ý cho bài thực hành</summary>

1. Ba phép boolean lần lượt là `false`, `false`, `false`; box vẫn có chữ “Bản hiện hành”. Old còn là một đối tượng nên nhận được chữ “Đã sửa”, nhưng đối tượng ấy không còn là con của box. ID cùng giá trị không nối lại tham chiếu hoặc listener.
2. `need(":scope > [data-role='report']", "pre")` phát hiện không có đúng một report và ném lỗi tại mount. Nhóm đăng ký listener nằm sau các kiểm tra, nên không chạy. Sửa lại giá trị `data-role` cho khớp hợp đồng và tải sạch. Việc report là bắt buộc khiến lỗi này khác với badge tùy chọn.
3. Một cách diễn đạt cổng công bố là:

   ```js
   function mayPublish(job, current) {
     return !current.disposed &&
       job.token === current.token &&
       job.key === current.key &&
       current.ownsTarget;
   }
   ```

   Ba ca cho `false`, `false`, `true`. Token loại lượt trước dù callback vẫn chạy; key kiểm tra dữ kiện; ownsTarget kiểm tra vùng đích. Hàm không tự xác minh schema của dữ liệu: bước đó vẫn cần trước khi ghi.
4. Lần A: `disposed` vẫn `false`, guard không cho ghi vì root mất kết nối; riêng remove không phát signal hủy, nên timer mô phỏng có thể còn chờ tới hạn và listener vẫn gắn trên root hoặc các anchor được giữ. Lần B: `disposed` là `true`; dispose hủy request đang chờ, làm mock xóa timer, gỡ listener đã gắn qua signal và bỏ hai tham chiếu result nội bộ. Cả hai lần đều không được công bố vào giao diện. Khác biệt là lần B chủ động kết thúc tài nguyên, không chỉ làm node rời trang.

</details>

## Câu hỏi tự kiểm tra

Trả lời theo hợp đồng API hoặc quyền sở hữu tác vụ, không lấy việc Console không có lỗi làm kết luận duy nhất.

1. Selector hợp lệ không khớp cho kết quả gì với `querySelector()` và `querySelectorAll()`? Vì sao không nên quy một exception cú pháp thành cùng loại “không có dữ liệu”?
2. Thay nút bằng nút mới có cùng ID có làm listener của nút cũ tự chuyển sang nút mới không? Cần xác định thêm điều gì nếu chọn delegation?
3. Một node vừa được chuyển từ bảng A sang bảng B, cả hai đều nối với trang. Vì sao `isConnected` vẫn có thể đúng mà một tác vụ của A không được sửa nó?
4. Tài liệu đã phát `DOMContentLoaded`, nhưng panel chỉ được tạo sau một lượt tải dữ liệu. Vì sao nhánh readiness của tài liệu chưa đủ để mount panel?
5. Request thứ nhất đang chờ thì request thứ hai thay nó làm pending. Cleanup của request thứ nhất được chạy trong `finally`. Điều kiện nào ngăn nó xóa cờ của request thứ hai?
6. Trong sản phẩm, vì sao nhánh hủy hoặc mất quyền công bố có thể được bỏ qua nhưng lỗi đọc của lượt vẫn hiện hành phải được báo? Nếu gom cả hai vào `catch {}` thì người học mất bằng chứng gì?

<details>
<summary>Đáp án gợi ý cho câu hỏi tự kiểm tra</summary>

1. Lần lượt là `null` và danh sách rỗng. Selector sai cú pháp là lỗi hợp đồng truy vấn, không phải kết quả không khớp; che nó thành rỗng làm ứng dụng đưa ra trạng thái dữ liệu sai.
2. Không. Listener gắn với đối tượng EventTarget đã đăng ký, không với chuỗi ID. Delegation cần một root ổn định cùng kiểm tra target thuộc danh sách hoặc instance mà handler sở hữu; thay root thì cũng phải quản lý listener cũ.
3. Connectivity chỉ cho biết còn nối tới cây tài liệu. Cổng của A cần xác nhận quan hệ với root A và phiên mà tác vụ được phép công bố; node thuộc B không đáp ứng hợp đồng đó.
4. Readiness mô tả tiến trình tài liệu ban đầu, không xác nhận một render sau đó đã tạo panel. Nơi tạo panel phải báo hoặc gọi mount sau bước tạo và nối node, không gắn một khoảng chờ đoán trước.
5. Chỉ xóa khi `pending === request` của chính callback đang dọn. So sánh ấy giữ cờ request thứ hai; token và key vẫn cần được kiểm tra riêng trước khi cập nhật kết quả.
6. Lượt đã hủy hoặc bị thay không còn là công việc mà giao diện đang chờ, nên bỏ kết quả cũ là chính sách có chủ đích. Lỗi của lượt còn quyền phải xuất hiện bằng trạng thái thất bại và thông tin chẩn đoán; `catch {}` làm mất khác biệt giữa bị thay, lỗi dữ liệu và lỗi lập trình.

</details>

## Checklist nghiệm thu

- [ ] Mỗi truy vấn ghi rõ root, selector cố định và thời điểm mà phần tử được yêu cầu phải có.
- [ ] Phần tử bắt buộc được kiểm tra số lượng cùng loại trước khi đăng ký handler.
- [ ] Kết quả null, nhóm rỗng và exception cú pháp đi qua các nhánh xử lý khác nhau.
- [ ] Thử thay node bằng node cùng ID và kiểm chứng tham chiếu hiện hành bằng danh tính đối tượng.
- [ ] Cổng cập nhật kiểm tra đúng instance, quyền sở hữu đích và phiên dữ liệu liên quan.
- [ ] Lượt “nạp A → chọn B → A về” không ghi dữ liệu A vào vùng B.
- [ ] Dựng lại vùng khi đang chờ không cho kết quả trước đó ghi vào node mới.
- [ ] Lỗi đọc thật của lượt hiện hành có thông báo, không bị che trong catch rỗng.
- [ ] Cleanup request cũ không xóa cờ pending hoặc trạng thái chờ thuộc request mới.
- [ ] Dispose khi đang chờ hủy phần việc có hỗ trợ, gỡ listener và chặn mọi công bố về sau.

## Ghi nhớ

**Không có node**, **node không còn nằm ở vị trí mong đợi** và **tác vụ không còn quyền sửa phiên hiện hành** cần ba cách kiểm chứng. Một phép `if (node)` chỉ giải quyết lớp đầu tiên.

## Tài liệu tham khảo

- [WHATWG DOM Standard: ParentNode và truy vấn selector](https://dom.spec.whatwg.org/#interface-parentnode) — tra kết quả của `querySelector`, `querySelectorAll` và các thao tác thay con của một node.
- [WHATWG DOM Standard: Node](https://dom.spec.whatwg.org/#interface-node) — tra danh tính cây, `isConnected`, `ownerDocument`, `contains` và khác biệt giữa quan hệ với việc giữ tham chiếu.
- [WHATWG DOM Standard: EventTarget](https://dom.spec.whatwg.org/#interface-eventtarget) và [Aborting ongoing activities](https://dom.spec.whatwg.org/#aborting-ongoing-activities) — tra gỡ listener, `AbortSignal` và trách nhiệm của API khi hợp tác với hủy tác vụ.
- [WHATWG HTML Standard: Reporting document loading status](https://html.spec.whatwg.org/multipage/dom.html#current-document-readiness) — tra readiness của tài liệu để chọn entry thích hợp, không suy nó thành readiness của dữ liệu ứng dụng.
- [MDN: Node.isConnected](https://developer.mozilla.org/en-US/docs/Web/API/Node/isConnected) và [Element.remove](https://developer.mozilla.org/en-US/docs/Web/API/Element/remove) — tra mô tả API và ví dụ đối chiếu node nối/tách khỏi cây.
- [MDN: Document.querySelector](https://developer.mozilla.org/en-US/docs/Web/API/Document/querySelector) và [AbortController.abort](https://developer.mozilla.org/en-US/docs/Web/API/AbortController/abort) — tra kết quả không khớp, lỗi cú pháp selector và thao tác hủy ở phía gọi.
