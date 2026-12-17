# Điều phối đọc và ghi layout để giảm forced reflow

> **Trọng tâm bài học:** Điều phối các phép đọc hình học và ghi DOM theo đúng phụ thuộc dữ liệu để giảm những lần đồng bộ layout không cần thiết. **Nguyên tắc cốt lõi:** Giữ nguyên ý nghĩa số đo trước hoặc sau thay đổi, gom công việc trong phạm vi mình sở hữu, rồi đối chiếu kết quả và trace thay vì mặc định rằng dùng rAF là hết forced reflow.

## Mục tiêu học tập

- Phân biệt phép đo hình học trước thay đổi với phép đo sau thay đổi và chọn thứ tự đáp ứng đúng yêu cầu.
- Nhận diện chuỗi ghi–đọc xen kẽ trong cả caller lẫn helper và chuyển thành các pha theo phụ thuộc dữ liệu.
- Thiết kế một lượt cập nhật hợp nhất ý định mới nhất bằng rAF, có xác thực đầu vào, hủy chờ và cleanup.
- Kiểm chứng cùng đầu ra của hai cách điều phối bằng mảng chiều cao, log thao tác và phép đối chứng trên fixture cố định.
- Giải thích phạm vi của User Timing và dùng trace để phân biệt chi phí layout với JavaScript, style hoặc paint.

Một bảng bài học đổi độ rộng của nhiều thẻ rồi đọc chiều cao để cập nhật báo cáo. Mã có thể trả đúng từng con số nhưng vẫn khiến một lần bấm giữ main thread lâu hơn cần thiết. Lỗi ở đây không nhất thiết nằm trong selector hoặc công thức: nó có thể nằm ở thứ tự mà chương trình yêu cầu trình duyệt sửa cây và cung cấp hình học mới.

Bài này thuộc chương **Kiểu dáng và bố cục** của nền tảng JavaScript trong trình duyệt. Ta tập trung vào luồng dữ liệu giữa DOM, CSS và các phép đo đồng bộ; không coi `requestAnimationFrame()` là một lệnh “tắt reflow”. Mục đích là giảm các điểm đồng bộ không cần thiết mà vẫn đo đúng trạng thái cần dùng. Không có dữ kiện thực hành dùng chung hay yêu cầu đặc biệt bổ sung cho bài.

## 1. Xác định hình học của thời điểm nào trước khi tối ưu

Xét ba loại công việc trong cùng một tính năng:

| Công việc | Ví dụ | Điều cần phân biệt |
| --- | --- | --- |
| Đọc model đã có | Lấy số bài trong mảng, đọc lựa chọn `compact` | Không cần hỏi layout để tính điều đã biết từ hợp đồng dữ liệu. |
| Ghi làm thay đổi trình bày | Đổi `style.width`, thêm class, thay chữ | Có thể làm các kết quả style hoặc layout đã tính không còn dùng được; mức ảnh hưởng tùy thay đổi và cây. |
| Đọc hình học hiện hành | Đọc `offsetHeight`, gọi `getBoundingClientRect()` | Trình duyệt phải trả lời theo hợp đồng của API, có thể cần cập nhật các phần đang bị invalidation trước khi trả số. |

*Invalidation* là việc đánh dấu một kết quả cần được tính lại. Nó không đồng nghĩa mọi setter lập tức chạy toàn bộ layout. Trình duyệt có thể hoãn và gom công việc. Một phép đọc yêu cầu kết quả hiện hành tạo ra điểm cần đồng bộ; nếu mã cứ thay đổi rồi đòi số mới, khả năng gom bị hạn chế.

Trước khi đổi thứ tự câu lệnh, viết rõ yêu cầu:

- Nếu cần **chiều cao cũ** để quyết định một chuyển động, đo trước khi thay style.
- Nếu cần **chiều cao sau khi đổi độ rộng**, đọc trước không thay thế được phép đo sau. Đổi thứ tự tùy tiện có thể làm mã nhanh hơn nhưng trả sai dữ kiện.
- Nếu chỉ cần **độ rộng mục tiêu đã chọn**, dùng model đó; đừng đo lại để tìm cùng một con số.
- Nếu muốn các cột bằng nhau hoặc thẻ tự giãn theo nội dung, thử diễn đạt bằng Grid/Flexbox trước khi xây một vòng đo–ghi JavaScript.

Ví dụ sau cần chiều cao trước thay đổi, nên gom đọc trước là đúng ý nghĩa:

```js
const previous = cards.map(card => card.getBoundingClientRect().height);
for (const card of cards) {
  card.classList.add("is-compact");
}
// previous là dữ kiện trước khi thêm class, không phải chiều cao mới.
```

Nếu yêu cầu đổi thành “báo chiều cao mới”, `previous` không còn đáp ứng. Tối ưu phải giữ hợp đồng thời điểm, không chỉ giữ tên biến.

## 2. Nhận diện ranh giới đồng bộ thay vì đếm getter

**Forced synchronous layout**, thường gọi forced reflow, là tình huống mã buộc trình duyệt tính layout sớm để phục vụ một yêu cầu đồng bộ. Chuỗi nhiều lần như vậy trong một lượt làm việc thường được gọi *layout thrashing*. [Tài liệu Forced reflow của Chrome](https://developer.chrome.com/docs/performance/insights/forced-reflow) dùng phép đọc hình học sau invalidation để mô tả vấn đề và chỉ tới dấu vết trong Performance.

Không nên biến mô tả này thành một danh sách kết luận tuyệt đối:

- Không phải mọi lần đọc `offsetHeight` đều tốn một lần layout mới. Nếu dữ kiện phù hợp còn hiện hành, lần đọc có thể không cần tính lại.
- Không phải mọi thao tác DOM đều thay hình học của toàn trang theo cùng một cách.
- Một phép đọc có vẻ nhỏ trong helper vẫn là một phần của thứ tự công việc của caller.
- `getComputedStyle()` là một phép đọc khác với `element.style`; một số yêu cầu về kiểu có thể liên quan đến việc cập nhật style hoặc layout. Phải xét property và trace, không gắn cùng giá cho mọi getter.
- Thời gian một hàm JavaScript có thể bao gồm công việc trình duyệt mà hàm buộc chạy. Không chỉ tìm vòng lặp tính toán số khi call stack cho thấy một phép đo.

Đọc đoạn mã này theo chuỗi phụ thuộc:

```js
function resizeAndMeasureInterleaved(cards, width) {
  const heights = [];
  for (const card of cards) {
    card.style.width = `${width}px`;
    heights.push(card.offsetHeight);
  }
  return heights;
}
```

Ở mỗi phần tử, mã tạo thay đổi hình học rồi yêu cầu chiều cao sau thay đổi. Câu hỏi là liệu những lần đo đang khiến công việc layout bị xen vào từng vòng hay không. Không thể lấy `cards.length` làm số layout đã xảy ra: trình duyệt, phụ thuộc giữa phần tử và trạng thái trước lượt đo đều có thể khác.

Cũng không nên dùng một thao tác đọc chỉ để “xả layout” mà không biết vì sao cần nó:

```js
panel.classList.add("is-open");
const height = panel.offsetHeight;
console.log("Chiều cao mới cần dùng:", height);
```

Nếu tính năng thật sự cần số mới ngay trong lượt này, điểm đồng bộ có thể là một chi phí được chọn có chủ đích. Nếu `height` chỉ để log không ai dùng, hãy bỏ nhu cầu đó trước khi tìm cách giấu nó trong một scheduler.

## 3. Gom công việc theo phụ thuộc dữ liệu, không theo khẩu hiệu

Có ít nhất hai cấu trúc đúng, tùy số đo nào được yêu cầu.

### Đọc trạng thái hiện hành, rồi ghi thay đổi

Khi chiều rộng của một khung hiện tại là đầu vào cho nhiều phần tử, đọc một lần và chia sẻ giá trị của chính lượt đó:

```js
const width = container.clientWidth;
for (const card of cards) {
  card.style.maxWidth = `${width}px`;
}
```

Tính đúng còn phụ thuộc vào ý nghĩa hộp: `clientWidth` không phải mọi loại chiều rộng. Ví dụ chỉ hợp lý nếu hợp đồng của tính năng đã chọn chiều rộng nội dung cộng padding của container và muốn dùng con số ấy cho max-width của card. Chuyển đổi box model phải được giải quyết riêng; batching không sửa sai hệ đo.

### Ghi đầu vào của cả nhóm, đọc kết quả của cả nhóm, rồi ghi đầu ra

Khi cần chiều cao mới sau một độ rộng mục tiêu, có thể gom các setter trước, sau đó gom các phép đọc, cuối cùng cập nhật báo cáo:

```js
function resizeAndMeasureBatched(cards, width) {
  for (const card of cards) {
    card.style.width = `${width}px`;
  }
  const heights = cards.map(card => card.offsetHeight);
  return heights;
}
```

Cấu trúc này **không hứa không còn forced layout**. Lần đo đầu vẫn có thể cần hình học mới. Giá trị của việc gom là không tiếp tục làm dirty layout giữa các phép đo của chính nhóm này. [Hướng dẫn của web.dev về layout thrashing](https://web.dev/articles/avoid-large-complex-layouts-and-layout-thrashing) là nguồn để đối chiếu chiến lược tách các lượt đọc và ghi; phải giữ rõ đo trước hay sau thay đổi trong tính năng cụ thể.

```mermaid
flowchart TD
    Request["Nhận ý định đổi độ rộng"] --> Model["Xác thực mode và độ rộng mục tiêu"]
    Model --> Prepare["Giữ nhóm node do instance sở hữu"]
    Prepare --> WriteInput["Ghi độ rộng cho toàn nhóm"]
    WriteInput --> ReadAll["Đọc chiều cao mới thành mảng số"]
    ReadAll --> WriteOutput["Ghi nhãn báo cáo sau khi đã đo đủ"]
    WriteOutput --> Trace["Đối chiếu kết quả và trace"]
    Trace --> Decide["Giữ thay đổi chỉ khi đúng và hữu ích"]
```

Các nhãn trên là những pha của chương trình mẫu, không phải tên những bước nội bộ mà mọi engine phải thực thi đúng một lần. Một helper `renderLabel()` gọi `getBoundingClientRect()` bên trong sẽ phá giả định “đang chỉ ghi”, dù caller trông rất gọn. Rà cả call graph ở vùng nóng.

Một mảng số là bản chụp của lần đọc. Nó có thể cũ ngay khi viewport đổi, font thay hoặc nội dung được thay tiếp. Không giữ cache hình học qua nhiều vòng đời mà thiếu quy tắc vô hiệu hóa. Ngược lại, đừng đo lại sau mỗi setter nếu đầu ra không cần thêm phép đo.

## 4. Dùng requestAnimationFrame để hợp nhất yêu cầu, không để che quan hệ đọc–ghi

`requestAnimationFrame()` cho phép đặt callback trong cơ chế cập nhật khung hình của môi trường. Callback không phải lời xác nhận rằng browser đã vẽ xong mọi thay đổi trước đó. Một phép ghi rồi đọc layout bên trong callback vẫn có thể tạo điểm đồng bộ. [HTML Standard về animation frames](https://html.spec.whatwg.org/multipage/imagebitmap-and-animations.html#animation-frames) định nghĩa đăng ký, hủy và việc lấy nhóm callback của lượt chạy.

Một ví dụ nhỏ về **coalescing**: nhiều sự kiện chỉ yêu cầu một lần cập nhật đang chờ, lấy ý định mới nhất.

```js
let frame = null;
let latestWidth = null;

function requestWidth(width) {
  latestWidth = width;
  if (frame !== null) return;
  frame = requestAnimationFrame(() => {
    frame = null;
    const widthForThisRun = latestWidth;
    latestWidth = null;
    applyWidth(widthForThisRun);
  });
}
```

Đây mới là khung điều phối; nó chưa xác thực dữ liệu, quyền sở hữu node, xử lý lỗi hoặc cleanup. `null` là sentinel của ví dụ, không dùng phép kiểm tra truthy để suy một handle bằng 0 không hợp lệ.

Ba điều không được suy ra:

1. **Một rAF cho mỗi phần tử không phải batching.** Nếu 24 callback đều thực hiện ghi rồi đo, chúng vẫn có thể xen kẽ. Cần một đầu mối hiểu nhóm công việc và quan hệ giữa chúng.
2. **Promise microtask không phải một khung hình mới.** Chèn `await Promise.resolve()` giữa setter và getter không tạo cam kết rằng layout/paint đã xong.
3. **Hai rAF không phải API “đo sau paint” phổ quát.** Chúng có thể hữu ích cho một thiết kế theo nhiều lượt, nhưng không thay cho việc xét rendering opportunity, trạng thái tab và các writer khác. [Mô hình event loop của HTML](https://html.spec.whatwg.org/multipage/webappapis.html#event-loop-processing-model) là nguồn chuẩn để tra trình tự, không phải một đồng hồ đảm bảo độ trễ cố định.

Nếu cần giữ đáp ứng tốt, cũng cần giới hạn lượng công việc của mỗi lượt. Gom một trăm nghìn node vào một callback vẫn có thể tạo một task dài. Bài thử bên dưới dùng số phần tử cố định nhỏ để quan sát thứ tự; nó không là thư viện điều phối cho mọi ứng dụng.

## 5. Sản phẩm mẫu: so sánh hai thứ tự trên cùng một nhóm thẻ

### Hợp đồng và đầu ra

Tạo hai file trong một thư mục thử nghiệm riêng và phục vụ bằng máy chủ HTTP tĩnh của môi trường phát triển. Không có thư viện, tài khoản, font từ xa hoặc yêu cầu Fetch.

Trang có 24 thẻ. Người học chọn độ rộng 220, 280 hoặc 340 CSS px, rồi chọn một trong hai cách:

- **Xen kẽ:** ghi độ rộng, đọc chiều cao, ghi nhãn của từng thẻ trước khi sang thẻ tiếp theo.
- **Gom pha:** ghi độ rộng của cả nhóm, đọc đủ 24 chiều cao, rồi mới ghi 24 nhãn.

Cả hai phải cho cùng độ rộng đích và cùng mảng chiều cao khi chạy trên cùng fixture, font, viewport và điều kiện. Số đo thời gian không cần bằng nhau và không có ngưỡng “nhanh hơn X lần” viết sẵn. Chiều cao là `offsetHeight` của article: số nguyên theo hộp layout, không phải bounding rect sau transform. [CSSOM View](https://drafts.csswg.org/cssom-view/) định nghĩa API đo; demo không dùng transform hay animation.

### index.html

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Bàn điều phối đọc và ghi layout</title>
  <style>
    body { margin: 0; padding: 1rem; font: 16px/1.5 system-ui, sans-serif; }
    main { max-width: 70rem; margin-inline: auto; }
    .controls { display: flex; flex-wrap: wrap; align-items: center; gap: .5rem; }
    button, select { font: inherit; padding: .35rem .6rem; }
    #board { height: 34rem; overflow: auto; border: 1px solid #687086;
      padding: 1rem; list-style: none; }
    .pair { margin: 0 0 1rem; }
    .card { box-sizing: border-box; width: 340px; border: 2px solid #24558d;
      padding: 12px; margin: 0; background: #f3f7ff; color: #172439; }
    .card h2 { margin: 0 0 .5rem; font-size: 1rem; }
    .card p { margin: 0; }
    .metric { display: block; height: 1.5rem; white-space: nowrap;
      font-family: ui-monospace, monospace; }
    #report { overflow: auto; max-height: 24rem; padding: 1rem; background: #f2f2f2; }
    #status { min-height: 3rem; }
  </style>
  <script src="./app.js" defer></script>
</head>
<body>
<main id="layout-lab">
  <h1>So sánh thứ tự đọc và ghi</h1>
  <p>Chỉ thử trong trang này. Dùng trace để kiểm chứng layout;
    báo cáo không tự đếm số reflow hay thời điểm paint.</p>
  <div class="controls">
    <label>Độ rộng thẻ
      <select id="target-width">
        <option value="220">220 CSS px</option>
        <option value="280">280 CSS px</option>
        <option value="340" selected>340 CSS px</option>
      </select>
    </label>
    <button id="interleaved" type="button">Chạy xen kẽ</button>
    <button id="batched" type="button">Chạy gom pha</button>
    <button id="reset" type="button">Đặt lại 340 px</button>
    <button id="cancel" type="button">Hủy lượt đang chờ</button>
  </div>
  <p id="status" role="status">Đang khởi tạo.</p>
  <ul id="board" aria-label="Các thẻ được đo"></ul>
  <h2>Báo cáo của lượt đã chạy</h2>
  <pre id="report">Chưa có lượt đo.</pre>
</main>
</body>
</html>
```

Độ rộng cố định là một phần của fixture, không phải đề xuất cho giao diện sản phẩm. Vùng danh sách tự cuộn nếu cửa sổ hẹp. Không thêm transition vào `.card`, vì khi ấy một lần đọc giữa chuyển động trả lời một câu hỏi khác với hình học ổn định sau đổi cấu hình.

### app.js

```js
"use strict";

function performLayout(records, width, mode) {
  if (![220, 280, 340].includes(width)) {
    throw new Error("Độ rộng không thuộc hợp đồng.");
  }
  if (mode !== "interleaved" && mode !== "batched") {
    throw new Error("Mode không thuộc hợp đồng.");
  }
  const value = `${width}px`;
  const heights = [];

  if (mode === "interleaved") {
    for (const item of records) {
      item.card.style.width = value;
      const height = item.card.offsetHeight;
      heights.push(height);
      item.metric.textContent = `${height} CSS px`;
    }
  } else {
    for (const item of records) item.card.style.width = value;
    for (const item of records) heights.push(item.card.offsetHeight);
    records.forEach((item, index) => {
      item.metric.textContent = `${heights[index]} CSS px`;
    });
  }

  if (!heights.every(height => Number.isFinite(height) && height >= 0)) {
    throw new Error("Số đo không hợp lệ; không công bố báo cáo thành công.");
  }
  return heights;
}

function mountLayoutLab(doc) {
  const view = doc.defaultView;
  const roots = doc.querySelectorAll("#layout-lab");
  if (roots.length !== 1 || !view) throw new Error("Cần đúng một root và Window.");
  const root = roots[0];
  const take = (id, tag) => {
    const matches = root.querySelectorAll(`#${id}`);
    if (matches.length !== 1 || matches[0].localName !== tag) {
      throw new Error(`Cần đúng một ${tag}#${id}.`);
    }
    return matches[0];
  };
  const refs = {
    width: take("target-width", "select"),
    interleaved: take("interleaved", "button"),
    batched: take("batched", "button"),
    reset: take("reset", "button"),
    cancel: take("cancel", "button"),
    status: take("status", "p"),
    board: take("board", "ul"),
    report: take("report", "pre")
  };
  if (refs.board.parentElement !== root) throw new Error("Board sai cấp sở hữu.");

  const texts = [
    "Đọc đúng gốc và thời điểm trước khi thay đổi cây DOM.",
    "Một phép đo cần có loại hộp và mục đích rõ ràng để kết quả sử dụng được.",
    "Gom công việc không thay cho xác thực dữ liệu hoặc kiểm tra kết quả cuối."
  ];
  const records = [];
  const batch = doc.createDocumentFragment();
  for (let index = 0; index < 24; index += 1) {
    const row = doc.createElement("li");
    row.className = "pair";
    const card = doc.createElement("article");
    card.className = "card";
    const title = doc.createElement("h2");
    title.textContent = `Bài thử ${index + 1}`;
    const content = doc.createElement("p");
    content.textContent = Array(1 + index % 3).fill(texts[index % 3]).join(" ");
    const metric = doc.createElement("output");
    metric.className = "metric";
    metric.textContent = "Chưa đo";
    card.append(title, content);
    row.append(card, metric);
    batch.append(row);
    records.push({ row, card, metric });
  }
  refs.board.replaceChildren(batch);

  const perf = view.performance;
  const startMark = "layout-lab:begin";
  const endMark = "layout-lab:end";
  const measureName = "layout-lab:work";
  let active = true;
  let frame = null;
  let pending = null;
  let serial = 0;
  const subscriptions = [];

  function belongs() {
    return active && root.isConnected &&
      doc.getElementById("layout-lab") === root &&
      refs.board.parentElement === root &&
      refs.board.children.length === records.length &&
      records.every((item, index) =>
        refs.board.children[index] === item.row &&
        item.card.parentElement === item.row &&
        item.metric.parentElement === item.row);
  }

  function flush() {
    frame = null;
    const request = pending;
    pending = null;
    if (!request || !active) return;
    if (!belongs()) {
      refs.status.textContent = "Instance không còn sở hữu đủ cây; hãy tải lại fixture.";
      return;
    }
    try {
      perf.clearMarks(startMark);
      perf.clearMarks(endMark);
      perf.clearMeasures(measureName);
      perf.mark(startMark);
      const heights = performLayout(records, request.width, request.mode);
      perf.mark(endMark);
      const measurement = perf.measure(measureName, startMark, endMark);
      const report = {
        serial: request.serial,
        mode: request.mode,
        widthCssPx: request.width,
        cards: records.length,
        heightsCssPx: heights,
        workDurationMs: Number(measurement.duration.toFixed(3)),
        scope: "Đo công việc đồng bộ trong performLayout, không đo tới paint",
        layoutCount: "Chưa đo; đối chiếu trace Performance"
      };
      refs.report.textContent = JSON.stringify(report, null, 2);
      refs.status.textContent = `Đã chạy lượt ${request.serial}: ${request.mode}, ` +
        `${request.width} CSS px. Đối chiếu trace trước khi kết luận hiệu năng.`;
    } catch (error) {
      refs.status.textContent = "Lượt đo thất bại; báo cáo trước đó không là kết quả mới.";
      console.error("layout-lab", error);
    } finally {
      perf.clearMarks(startMark);
      perf.clearMarks(endMark);
    }
  }

  function queue(mode, forcedWidth) {
    if (!active) return;
    const raw = forcedWidth === undefined ? refs.width.value : String(forcedWidth);
    if (!["220", "280", "340"].includes(raw)) {
      refs.status.textContent = "Độ rộng phải là một lựa chọn cố định của fixture.";
      return;
    }
    pending = { mode, width: Number(raw), serial: ++serial };
    if (frame === null) frame = view.requestAnimationFrame(flush);
    refs.status.textContent = `Đang chờ lượt ${serial}; yêu cầu hợp lệ mới nhất được dùng.`;
  }

  function cancelPending() {
    const hadPending = pending !== null;
    pending = null;
    if (frame !== null) view.cancelAnimationFrame(frame);
    frame = null;
    if (active) refs.status.textContent = hadPending
      ? "Đã hủy lượt chưa chạy; giữ kết quả đã áp dụng trước đó."
      : "Không có lượt đang chờ; không hoàn tác kết quả đã chạy.";
  }

  function listen(node, type, handler) {
    node.addEventListener(type, handler);
    subscriptions.push([node, type, handler]);
  }
  listen(refs.interleaved, "click", () => queue("interleaved"));
  listen(refs.batched, "click", () => queue("batched"));
  listen(refs.reset, "click", () => {
    refs.width.value = "340";
    queue("batched", 340);
  });
  listen(refs.cancel, "click", cancelPending);
  refs.status.textContent = "Đã tạo 24 thẻ; chọn độ rộng và cách chạy.";

  return {
    dispose() {
      if (!active) return;
      active = false;
      cancelPending();
      for (const [node, type, handler] of subscriptions) {
        node.removeEventListener(type, handler);
      }
      subscriptions.length = 0;
    }
  };
}

const layoutLab = mountLayoutLab(document);
```

Ví dụ dùng `Performance.mark()` và `Performance.measure()` để khoanh công việc đồng bộ. [User Timing](https://www.w3.org/TR/user-timing/) quy định các mốc/đo, không tự phân loại phần thời gian nào là layout. `workDurationMs` còn gồm vòng lặp, tạo chuỗi và API DOM trong hàm; nó không gồm mọi công việc paint/composite sau đó. Không dùng số này như INP, FPS hay số reflow.

### Cách chạy một phép đối chứng

1. Tải trang qua HTTP. Xác nhận có 24 thẻ, không có lỗi khởi tạo trong Console.
2. Đặt lại 340 px, đợi lượt đó hoàn tất. Chọn 220 px và chạy xen kẽ; lưu mảng chiều cao cùng serial.
3. Đặt lại 340 px, giữ nguyên viewport và font. Chọn 220 px, chạy gom pha; đối chiếu **mảng chiều cao**, không chỉ nhãn mode.
4. Ghi một trace riêng cho mỗi nhánh bằng panel Performance, thao tác giống nhau và dừng recording sau lượt cần xem. Tìm vùng quanh measure `layout-lab:work`, rồi xem Layout, Recalculate Style và call stack.
5. Lặp lại vài lần, có cả thứ tự gom pha trước rồi xen kẽ sau. Chú ý máy nóng, DevTools, trạng thái tab và tác vụ nền có thể làm thời gian dao động.

Mảng chiều cao phải được so dưới cùng điều kiện, nhưng không có mảng pixel mẫu được bịa sẵn. Font hệ thống, mức zoom và cấu hình trình duyệt ảnh hưởng số đo. Nếu dữ liệu khác, chẩn đoán tính đúng trước khi chọn bản có số thời gian nhỏ hơn.

Không cần tăng số thẻ lên hàng trăm nghìn để ép thấy chênh lệch. Với fixture nhỏ, thời gian có thể rất ngắn và nhiễu lớn; trace về cấu trúc công việc có ích hơn một con số tốc độ hấp dẫn. Bài này không đòi người học chứng minh một số lần layout chính xác.

### Những quyết định thiết kế quan trọng

- **Cùng mục tiêu, cùng số phần tử và cùng nhóm phép đo.** Sự khác biệt chính được giữ ở thứ tự. Mỗi nhánh đọc chiều cao mới sau khi đổi độ rộng của đúng thẻ; không thay một phép đo mới bằng số cũ để tạo chiến thắng giả.
- **Chuẩn bị tham chiếu trước vùng đo.** Query và tạo thẻ diễn ra lúc mount. `belongs()` kiểm tra quan hệ cây, không dùng geometry getter để “kiểm tra cho chắc” trước mỗi phần tử.
- **Báo cáo lớn được ghi sau vùng đo.** Vùng `pre` không làm mất nội dung thẻ. Nhãn metric có chiều cao cố định trong fixture; các thay đổi của nó vẫn là ghi DOM, không được coi là miễn phí.
- **Một callback cho một ý định mới nhất.** Bấm nhiều yêu cầu hợp lệ khi còn chờ chỉ thay `pending`. Đây là chính sách giao diện; không phù hợp nếu mọi sự kiện phải được xử lý đầy đủ như một giao dịch.
- **Phân biệt hủy chờ và hoàn tác.** Nút hủy chỉ bỏ callback chưa chạy. Nó không quay ngược style đã ghi, không ngắt một hàm đồng bộ ở giữa vòng lặp và không tuyên bố rollback khi getter hay performance API gặp lỗi.

**Nhánh dữ liệu:** Trong một bản sao, thêm option width có value `225`, chọn nó rồi bấm. Trang phải từ chối trước khi tạo một yêu cầu mới. Lượt hợp lệ đã chờ trước đó, nếu có, không bị một lựa chọn sai thay thế. Thử trên fixture sạch để không nhầm báo cáo cũ với thành công của dữ liệu lỗi.

**Nhánh vòng đời:** Bấm một cách chạy rồi bấm hủy trước khi callback được phục vụ. Nếu còn pending, các độ rộng chưa bị thay bởi lượt ấy; nếu callback đã chạy xong, hủy không hoàn tác nó. Sự khác nhau phản ánh thứ tự thực tế, không là lỗi của cancel. Trong ứng dụng mount/unmount, nơi quản lý gọi `layoutLab.dispose()` trước khi bỏ instance. Giữ đối tượng trả về vẫn có thể giữ các tham chiếu qua closure; dispose giải phóng đăng ký và callback của demo, không ép garbage collector thu hồi tại một thời điểm.

**Nhánh cấu trúc:** Đổi `id="report"` trong bản sao HTML rồi tải lại. Mount phải báo thiếu đúng vùng trước khi tạo thẻ hoặc đăng ký listener. Nếu mã khác chuyển một article ra khỏi row sau mount, lượt tiếp theo phải báo mất quyền sở hữu. Không dùng một query rộng hơn để âm thầm quản luôn phần tử mới.

Demo giả định không có script khác cùng ghi các thẻ, không có custom element callback và không có nguồn tài nguyên làm chữ thay đổi giữa hai phép đối chứng. `offsetHeight` bằng 0 có thể là số đúng nếu phần tử không có hộp layout; nó không tự chứng minh node bị xóa. Không dùng kết quả của thí nghiệm này để khẳng định mọi code `write → read` đều nên bị cấm.

## 6. Đọc trace và sửa điểm nóng bằng một giả thuyết có thể bác bỏ

Một báo cáo “UI bị giật” chưa đủ để kết luận layout thrashing. Hãy thu hẹp câu hỏi theo bốn bước:

1. **Chốt tương tác.** Ghi đúng thao tác, số phần tử, độ rộng trước/sau, viewport và trạng thái tab.
2. **Đọc call stack của phép đo.** Tìm API hình học nằm sau các setter trong cùng đường gọi. Có helper hoặc thư viện nào đọc thay caller không?
3. **Đối chiếu vùng công việc.** Trong trace, Layout có lặp trong stack thao tác hay công việc lớn nằm ở JavaScript, style, paint hoặc một tác vụ khác? Tên panel và cách trình bày có thể đổi theo phiên bản công cụ.
4. **Đổi một thứ rồi đo lại.** Chỉ tách pha, giữ cùng đầu ra. Nếu trace không giảm công việc đáng kể, giả thuyết có thể sai hoặc layout không phải nút thắt chính.

Đừng lấy việc console không có warning làm completion gate. Một cảnh báo có ngưỡng và phạm vi riêng; không hiện cảnh báo không xác nhận giao diện nhanh trên thiết bị người dùng. Ngược lại, một điểm forced layout ngắn được chọn có chủ đích có thể hợp lý hơn một kiến trúc nhiều frame gây trễ hoặc dùng số đo cũ.

Nếu bài toán là hàng nghìn mục, giảm công việc phải bắt đầu từ yêu cầu hiển thị và phạm vi dữ liệu. Việc chia pha không thay việc giới hạn DOM, đơn giản hóa CSS hoặc thiết kế vòng đời. Cũng không tự thêm `will-change`, transform, containment hay worker vào mọi phần tử: mỗi lựa chọn có hợp đồng và chi phí riêng. Web Worker không có DOM của tài liệu để chuyển nguyên một phép đo layout sang đó.

## 7. Giữ kỷ luật đọc–ghi qua callback và vòng đời

Khi nhiều tính năng cùng tồn tại, một scheduler riêng lẻ chỉ biết công việc mà nó sở hữu. Hai widget đều tự rAF rồi ghi–đọc có thể vẫn tạo thứ tự không mong muốn ở mức trang. Cần một hợp đồng chung về pha, hoặc bỏ phụ thuộc đo nếu có thể, trước khi xây một hàng đợi phức tạp.

Một số ranh giới nên ghi trong thiết kế:

| Ranh giới | Quy tắc cụ thể |
| --- | --- |
| Đọc dữ kiện | Callback đọc không gọi helper gây thay class hoặc thay chữ trong vùng cần đo. |
| Ghi đầu ra | Callback ghi không lén đọc lại rect để “xác nhận” từng phần tử nếu lượt đó không cần kết quả mới. |
| Công việc sinh thêm | Quy định sẽ chạy trong lượt hiện tại hay lượt sau; không lặp vô hạn cho tới khi queue rỗng trong một frame. |
| Dữ liệu cũ | Kết quả mang phiên, root hoặc key; không ghi lên instance thay thế chỉ vì tìm thấy cùng ID. |
| Cleanup | Hủy frame đang chờ, bỏ pending và gỡ đúng listener khi nơi quản lý kết thúc vòng đời. |
| Giới hạn tải | Một callback không được nhận một lượng công việc không giới hạn chỉ vì đã được gọi là batch. |

Không ghép việc đo vào `ResizeObserver` rồi đổi lại chính kích thước đang quan sát mà không có quy tắc ổn định. Có thể tạo một vòng phản hồi hoặc lặp giao nhận thay vì cải thiện hiệu năng. Với số đo cần theo dõi lâu dài, chọn điều kiện phát hiện thay đổi, xử lý kết quả bằng giá trị và chỉ ghi khi trạng thái đích thật sự khác; đừng coi observer là cách bắt buộc layout sau mọi setter.

Nếu chỉ sửa một bug thứ tự trong vòng lặp nhỏ, bắt đầu bằng mảng dữ liệu cục bộ và vài pha rõ ràng. Không cần biến mọi thao tác thành một task scheduler. Một abstraction khó chứng minh thứ tự có thể che lỗi sâu hơn chính vòng lặp ban đầu.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Vòng lặp đổi width rồi đọc height và ghi nhãn cho từng thẻ. | Mỗi lượt lại làm dirty trước phép đo mới; có thể tạo nhiều điểm đồng bộ trong cùng thao tác. | Nếu cần chiều cao mới của cả nhóm, ghi đủ width, đọc đủ height, rồi ghi nhãn; kiểm tra helper không phá pha. |
| Đưa mọi getter lên đầu dù báo cáo yêu cầu chiều cao sau đổi width. | Đã đổi bài toán: báo cáo dùng hình học cũ nên nhanh hơn cũng chưa đúng chức năng. | Ghi rõ mốc của số đo; giữ pha đọc sau cả nhóm setter nếu cần kết quả mới. |
| Tạo một rAF cho mỗi thẻ rồi vẫn ghi–đọc trong callback đó. | Chỉ dời thời điểm chạy; thứ tự xen kẽ vẫn có thể còn nguyên. | Dùng một đầu mối sở hữu nhóm và gom pha bên trong nó; đọc trace để xác minh tác dụng. |
| Chèn Promise hoặc hai rAF và tuyên bố phép đo chắc chắn ở sau paint. | Những cơ chế ấy không phải tín hiệu xác nhận mọi layout/paint đã hoàn thành. | Mô tả đúng mốc cần đo, giữ phụ thuộc dữ liệu rõ ràng, không dùng số frame làm bằng chứng đã paint. |
| Dùng offsetHeight như chiều cao sau transform hoặc giữ mảng đo qua lần đổi font. | Sai hệ đo hoặc dùng snapshot cũ làm quyết định mới. | Chọn API theo loại hộp cần dùng; quy định khi nào phải đo lại và đối chứng dưới cùng font, viewport. |
| Hủy callback rồi báo đã rollback; unmount nhưng giữ listener và pending. | Hủy chờ không đảo các setter đã chạy; callback/listener còn sống có thể chạm cây cũ. | Tách hủy chờ khỏi hoàn tác; gọi dispose khi kết thúc instance và kiểm tra quyền sở hữu trước lúc áp dụng. |
| Lấy workDurationMs nhỏ hơn trong một lượt để kết luận ít reflow hơn hoặc INP tốt. | User Timing không đếm layout hay đo tới paint; nhiễu hoặc đầu ra khác nhau dễ tạo kết luận sai. | So mảng kết quả trước, lặp phép đối chứng độc lập và đọc Layout/call stack trong trace; ghi đúng phạm vi của duration. |

## Bài thực hành

Mỗi bài là một lượt độc lập; tải lại hoặc thiết lập lại fixture trước khi thử. Các con số trong harness là dữ kiện giả để kiểm tra logic, không phải kết quả đo được bảo đảm trên một trình duyệt.

1. **Gắn mốc cho số đo.** Một harness có một card: trước đổi width từ 340 sang 220, getter trả 80; sau đổi, getter trả 128. Tính năng A cần lưu chiều cao cũ để chuẩn bị chuyển động, tính năng B cần báo chiều cao mới. Đầu ra: hai chuỗi đọc/ghi đúng cho A và B, giá trị mỗi tính năng phải giữ, cùng lời giải thích tại sao không dùng chung một phép đọc trước thay đổi cho cả hai.
2. **Chứng minh thứ tự ba pha.** Có ba record A, B, C. Log ghi width là WA/WB/WC, đọc height là RA/RB/RC, ghi metric là OA/OB/OC. Getter giả lần lượt trả 60, 90, 120 và chỉ setter/getter đã nêu mới ghi log. Gọi performLayout với width 280 riêng cho từng mode. Đầu ra: hai chuỗi log đầy đủ và hai mảng chiều cao; phân biệt điều harness chứng minh được với điều phải dùng browser trace.
3. **Kiểm tra hợp nhất và hủy.** Bộ lịch giả giữ callback, chưa chạy frame. Trên một instance sạch, gửi lần lượt xen kẽ/220, gom pha/340, xen kẽ/280, rồi nhập lựa chọn lỗi 225. Đầu ra: số callback chờ, mode/width/serial của yêu cầu còn hiệu lực và lý do lựa chọn lỗi không thay thế nó. Sau đó xét riêng hai nhánh: (a) chạy callback; (b) hủy trước khi chạy rồi kiểm tra hàng đợi. Ghi rõ nhánh nào đổi style và có công bố lượt mới hay không.
4. **Lập phép đối chứng có thể bác bỏ.** Với trang 24 thẻ ở sản phẩm mẫu, bắt đầu mỗi lượt tại 340, đích 220, giữ font và viewport. Chạy ba cặp độc lập, đảo thứ tự nhánh ở ít nhất một cặp; ghi trace riêng cho mỗi nhánh. Đầu ra: bảng mode, điều kiện, 24 chiều cao, workDurationMs và nhận xét Layout/call stack. Kết luận phải tách tính đúng khỏi hiệu năng. Nếu một lượt gom pha chậm hơn, nêu dữ liệu nào còn thiếu trước khi kết luận. Thử đổi font trong một lượt riêng để giải thích vì sao không được so với mảng cache của cấu hình cũ.
5. **Thiết kế hàng rào vòng đời.** Instance đã nhận yêu cầu 280 nhưng chưa flush. Mã khác chuyển article đầu tiên ra ngoài row của nó; không có ý định chuyển quyền sở hữu. Đầu ra: điều kiện bảo vệ cần thất bại, log kỳ vọng cho số lần performLayout chạy và việc xuất báo cáo mới, cùng cách phục hồi không mở rộng query sang cây lạ. Trong một lượt độc lập khác, thiết kế thứ tự dispose khi unmount và nêu vì sao cancel không thể ngắt vòng lặp đồng bộ đã chạy.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. **A: đọc 80 → lưu snapshot → ghi width 220. B: ghi width 220 → đọc 128 → công bố.** A cần trạng thái trước thay đổi; B cần trạng thái sau thay đổi. Giá trị 80 không đáp ứng B dù có thể giảm công việc đồng bộ. Đây là hai ca thiết lập lại riêng, không lấy đầu ra của ca A làm đầu vào vô tình cho ca B.
2. **Xen kẽ:** WA, RA, OA, WB, RB, OB, WC, RC, OC. **Gom pha:** WA, WB, WC, RA, RB, RC, OA, OB, OC. Cả hai trả [60, 90, 120], vì getter giả quy định cùng dữ kiện sau đổi width. Log chứng minh thứ tự thao tác JavaScript; nó không đếm số layout engine thực hiện. Layout thực và chi phí của nó phải được xem trong trace, dưới cùng điều kiện.
3. **Trước khi chạy:** một callback đang chờ, pending là xen kẽ/280, serial 3. Đầu vào 225 bị từ chối trước bước tăng serial hoặc thay pending, nên yêu cầu hợp lệ thứ ba còn nguyên. Nhánh (a) chạy một lượt xen kẽ/280 và công bố serial 3 nếu không có lỗi cấu trúc; nhánh (b) xóa pending, hủy handle, không đổi width và không có báo cáo mới. Nếu harness cố gọi callback cũ ngay sau hủy mà chưa có yêu cầu khác, pending rỗng khiến nó không làm gì; điều này không có nghĩa hủy hoàn tác lượt đã chạy.
4. **Điều kiện đạt về tính đúng:** trong từng cặp, cùng 24 phần tử, cùng baseline/đích và điều kiện, hai mảng chiều cao khớp vị trí. Bảng cần ghi số đo thực, không chép một bộ pixel hoặc thời gian giả. Sau đó mới mô tả trace có hay không các lượt Layout xen trong stack; workDurationMs chỉ hỗ trợ quan sát vùng đồng bộ. Một lượt chậm hơn chưa bác bỏ chiến lược: cần kiểm tra nhiễu, baseline, đầu ra và phần việc nằm ở đâu; nếu chi phí layout không đáng kể thì chưa có bằng chứng nút thắt này đáng tối ưu. Khi font đổi, phép đo có thể đổi; phải tạo cặp đối chứng mới, không dùng cache của cấu hình cũ để kết luận sai.
5. **belongs() phải thất bại tại item.card.parentElement === item.row.** Flush bỏ lượt trước performLayout, nên log có 0 lần chạy hàm ấy, không có báo cáo thành công mới; status báo instance không còn sở hữu đủ cây. Báo cáo cũ còn hiển thị không được đọc là đầu ra mới. Phục hồi bằng tải lại fixture hoặc để nơi quản lý kết thúc instance cũ rồi mount một cây hợp lệ, không dùng selector rộng để nhận quyền quản lý article lạ. Với unmount độc lập: gọi dispose trước khi bỏ cây; nó đánh dấu inactive, bỏ pending, hủy frame và gỡ listener. JavaScript đồng bộ không bị một nút cancel phục vụ chen giữa vòng lặp; muốn hoàn tác phải có một thiết kế khôi phục riêng.

</details>

## Câu hỏi tự kiểm tra

1. Một getter hình học được gọi mười lần có bắt buộc gây mười lượt layout không? Yếu tố nào làm câu trả lời thay đổi?
2. Vì sao lần đọc đầu sau pha ghi cả nhóm vẫn có thể forced layout, và điều đó không tự phủ nhận lợi ích của batching?
3. Promise microtask hoặc callback rAF có phải tín hiệu xác nhận browser đã paint xong thay đổi trước đó không?
4. offsetHeight và getBoundingClientRect().height có thể trả lời hai câu hỏi khác nhau khi có transform như thế nào?
5. workDurationMs có thể gồm chi phí layout đồng bộ không, và vì sao nó vẫn không phải tổng thời gian render hay INP?
6. Hai widget đều dùng một rAF riêng có tự tạo được hợp đồng đọc–ghi cho toàn trang không? Cần xét thêm điều gì?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Không.** Khi kết quả layout vẫn hiện hành, các getter có thể dùng cùng dữ kiện đã có; các thay đổi xen giữa, phụ thuộc cây và yêu cầu API mới quyết định công việc cập nhật cần thiết. Đếm getter không thay được trace.
2. **Vì đầu vào đã thay đổi nhưng caller cần số mới ngay.** Lần đọc đó có thể là điểm đồng bộ cần thiết; lợi ích của gom pha là các phép đọc tiếp theo trong nhóm không tiếp tục bị chính những setter của nhóm làm dirty xen giữa. Không hứa một số layout cố định cho mọi engine.
3. **Không.** Microtask không phải một rendering opportunity mới; rAF thuộc cơ chế cập nhật khung hình, không phải thông báo đã hoàn tất paint. Ghi rồi đo trong callback vẫn phải đáp ứng số đo hiện hành và có thể cần cập nhật layout đồng bộ.
4. **offsetHeight phản ánh kích thước hộp layout theo hợp đồng của nó và không lấy transform làm chiều cao mới; bounding rect tính đến transform khi xác định hình chữ nhật bao các hộp liên quan.** Vì vậy chọn API theo câu hỏi, không thay thế lẫn nhau chỉ vì đều có chữ height; rect còn có thể mang giá trị phân số.
5. **Có thể gồm layout do getter buộc thực hiện trong hàm được khoanh.** Nhưng hai mốc chỉ bao công việc đồng bộ đã chọn, không theo dõi toàn bộ quá trình tới khung hình được trình bày hay chọn tương tác theo định nghĩa INP; đặt tên một measure không biến nó thành chỉ số ấy.
6. **Không.** Mỗi widget chỉ gom được việc mình biết; callback hoặc helper của widget khác vẫn có thể chen thêm ghi–đọc. Phải xét thứ tự các caller, quyền sở hữu và hợp đồng pha chung, hoặc loại bỏ phụ thuộc đo; không vội thêm scheduler phức tạp nếu vòng lặp nhỏ đã giải được bài toán.

</details>

## Checklist nghiệm thu

- [ ] Ghi rõ mỗi số đo thuộc trạng thái trước hay sau thay đổi; việc tối ưu không đổi hợp đồng đó.
- [ ] Chọn đúng loại hộp và API đo; không coi offsetHeight là kích thước sau transform.
- [ ] Pha đọc của nhóm không gọi helper gây ghi DOM trong vùng đang đo; pha ghi đầu ra không lén đo lại từng node.
- [ ] Chỉ độ rộng và mode trong hợp đồng được nhận; đầu vào lỗi không thay pending hợp lệ đang chờ.
- [ ] Hai mode trả cùng 24 chiều cao theo vị trí khi chạy từ cùng baseline, font, viewport và đích.
- [ ] Bộ lịch chỉ giữ một frame chờ cho ý định mới nhất; kiểm thử hủy trước flush không công bố kết quả mới.
- [ ] Kiểm tra cây còn đúng quyền sở hữu trước performLayout; nhánh sai cấu trúc không chạy hàm đo–ghi.
- [ ] Dispose được gọi khi kết thúc instance, hủy frame và gỡ listener; không mô tả hủy chờ là rollback.
- [ ] Phép đối chứng có lượt thiết lập lại độc lập và đảo thứ tự; trace ghi nhận công việc thực thay vì suy số layout từ log giả.
- [ ] Báo cáo phân biệt duration đồng bộ, layout trong trace và phản hồi hiển thị; không gọi User Timing là INP hoặc thời gian tới paint.

Khi viết kết luận, tách ba lớp: chương trình có thứ tự nào, trace ghi nhận công việc gì và người dùng nhận phản hồi ra sao. Không đổi tên một khoảng thời gian JavaScript thành “tổng render” hoặc “INP” để làm báo cáo dễ nhìn hơn.

## Tài liệu tham khảo

- [CSSOM View Module](https://drafts.csswg.org/cssom-view/) — tra hợp đồng các phép đo `offsetHeight`, rect và hệ tọa độ; đây là Editor’s Draft đang phát triển, cần đối chiếu trình duyệt mục tiêu.
- [Chrome for Developers: Forced reflow](https://developer.chrome.com/docs/performance/insights/forced-reflow) — tra cách nhận diện vấn đề và liên hệ giữa phép đo, invalidation với trace của công cụ.
- [web.dev: Avoid large, complex layouts and layout thrashing](https://web.dev/articles/avoid-large-complex-layouts-and-layout-thrashing) — tra chiến lược giảm xen kẽ các pha đọc và ghi, dùng cùng việc xác minh đúng kết quả.
- [HTML Standard: Animation frames](https://html.spec.whatwg.org/multipage/imagebitmap-and-animations.html#animation-frames) — tra đăng ký/hủy frame và tập callback của một lượt.
- [HTML Standard: Event loop processing model](https://html.spec.whatwg.org/multipage/webappapis.html#event-loop-processing-model) — tra task, microtask và việc cập nhật rendering, không suy từ một thời gian chờ cố định.
- [W3C User Timing](https://www.w3.org/TR/user-timing/) — tra mark, measure và ý nghĩa mốc đo do ứng dụng tạo; không tự coi measure là một phép đo tới paint.
