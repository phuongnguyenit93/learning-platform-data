# Theo dõi thay đổi DOM bằng MutationObserver

> **Trọng tâm bài học:** Chọn đúng phạm vi DOM và loại thay đổi để dùng `MutationObserver` đồng bộ giao diện theo từng lô bản ghi. **Nguyên tắc cốt lõi:** Bản ghi mô tả thay đổi DOM, không thay thế trạng thái nghiệp vụ; hãy đọc trạng thái hiện tại khi tính kết quả và chủ động dọn quan sát khi view kết thúc.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Chọn loại mutation tương ứng với thay đổi cần theo dõi.
- Giải thích vì sao callback không chạy ngay trong lệnh sửa DOM.
- Phân biệt dữ liệu lịch sử trong `MutationRecord` với trạng thái hiện tại của node.
- Xử lý một lô thay đổi mà không tự tạo vòng lặp quan sát.
- Quản lý `observe()`, `takeRecords()` và `disconnect()` khi giao diện được gắn, tạm dừng hoặc tháo bỏ.
- Viết phép kiểm chứng riêng cho bản ghi đồng bộ, giao callback bất đồng bộ và các ca tạm dừng, danh sách rỗng.

## Bối cảnh và kiến thức nền

Trong ứng dụng trình duyệt, không phải vùng giao diện nào cũng do cùng một đoạn mã quản lý. Một tiện ích có thể chèn các thẻ tài liệu vào danh sách, trong khi ứng dụng bao quanh cần cập nhật số lượng tài liệu đã sẵn sàng. Khi tiện ích không cung cấp sự kiện phù hợp, `MutationObserver` giúp ứng dụng nhận biết những thay đổi **trong cây DOM** mà không phải quét lại cây bằng bộ hẹn giờ liên tục.

Bài học này tập trung vào quan sát đúng vùng, đọc đúng bản ghi và kết thúc quan sát đúng vòng đời. Các ví dụ chỉ xử lý dữ liệu minh họa trong trang, không gọi dịch vụ ngoài và không thu thập nội dung người dùng.

Bạn cần biết cách chọn phần tử, thêm/xóa node, đọc thuộc tính và đăng ký sự kiện bằng `addEventListener()`. Các ví dụ dùng JavaScript chạy trong trình duyệt; môi trường JavaScript không có DOM sẽ không tự có các API này.

## 1. Quan sát kết quả thay đổi, không suy đoán ý định

`MutationObserver` nhận callback, sau đó được đăng ký vào một hoặc nhiều node bằng `observe()`. Callback nhận một mảng bản ghi thay đổi phù hợp với cấu hình. API được thiết kế để thay thế nhóm Mutation Events cũ; không dùng các sự kiện như `DOMNodeInserted` để xây dựng chức năng mới. [Tài liệu MutationObserver của MDN](https://developer.mozilla.org/en-US/docs/Web/API/MutationObserver).

Hãy đặt câu hỏi trước khi sử dụng: **Mình cần biết hành động nghiệp vụ hay cần biết DOM đã đổi?**

| Nhu cầu trong ứng dụng | Cách tiếp cận nên ưu tiên |
|---|---|
| Người dùng sửa ô nhập | Sự kiện `input` hoặc `change` phù hợp với nghiệp vụ |
| Mã do mình quản lý vừa thêm tài liệu | Cập nhật trạng thái và giao diện ngay trong luồng thao tác đó |
| Thư viện công bố callback khi render xong | Dùng hợp đồng callback của thư viện |
| Một vùng DOM được mã khác thay đổi, không có hợp đồng thông báo | Cân nhắc `MutationObserver` trên vùng đó |
| Muốn biết dữ liệu phía máy chủ đã mới chưa | Xử lý trong luồng Fetch hoặc cơ chế đồng bộ dữ liệu, không suy ra từ DOM |

Một node bị thêm không chứng minh người dùng vừa bấm nút nào. Một node bị xóa không chứng minh tài liệu nghiệp vụ đã bị xóa vĩnh viễn. Nó có thể được di chuyển, thay thế khi render lại hoặc tồn tại trong một vùng chưa gắn vào trang. Vì vậy observer phù hợp cho việc đồng bộ **trạng thái phụ thuộc DOM**, không nên trở thành nguồn sự thật duy nhất của dữ liệu ứng dụng.

### Ví dụ khởi động không phụ thuộc HTML có sẵn

Chạy đoạn sau trong Console của một trang thử nghiệm:

```js
const box = document.createElement("section");
document.body.append(box);

const observer = new MutationObserver((records, currentObserver) => {
  console.log("Một lô thông báo:", records.length);
  console.log("Các loại:", records.map((record) => record.type));
  currentObserver.disconnect();
  box.remove();
});

observer.observe(box, { childList: true });
box.append(document.createElement("p"));
box.append(document.createElement("p"));
console.log("Đã hoàn tất hai lệnh append");
```

Trong đoạn mã liền mạch này, dòng log đồng bộ xuất hiện trước callback. Callback nhận hai bản ghi `childList` trong cùng một lần giao thông báo. Đăng ký quan sát không phát lại lịch sử trước đó: việc `box` được thêm vào `body` xảy ra trước `observe()` và cũng không thuộc phạm vi quan sát các con của `box`.

## 2. Cấu hình theo loại thay đổi và phạm vi cây

Ba nhóm chính là thêm/xóa node con, đổi thuộc tính và đổi dữ liệu ký tự. `subtree` mở rộng phạm vi xuống các node hậu duệ; nó không tự chọn một nhóm thay đổi. Tối thiểu một trong `childList`, `attributes`, `characterData` phải được bật sau khi áp dụng các giá trị mặc định. [Tham chiếu observe()](https://developer.mozilla.org/en-US/docs/Web/API/MutationObserver/observe).

| Tùy chọn | Ý nghĩa thực hành |
|---|---|
| `childList: true` | Theo dõi danh sách node con trực tiếp của target |
| `attributes: true` | Theo dõi thuộc tính của phần tử target |
| `characterData: true` | Theo dõi dữ liệu của node như `Text` hoặc `Comment` |
| `subtree: true` | Áp dụng các loại đã chọn cho cả hậu duệ của target |
| `attributeFilter: ["data-state"]` | Chỉ nhận thay đổi của các tên thuộc tính được liệt kê |
| `attributeOldValue: true` | Giữ giá trị thuộc tính trước thay đổi |
| `characterDataOldValue: true` | Giữ dữ liệu ký tự trước thay đổi |

Ví dụ cấu hình theo dõi việc thêm/xóa thẻ và thuộc tính trạng thái của thẻ bên trong vùng tài liệu:

```js
const options = {
  childList: true,
  attributes: true,
  attributeFilter: ["data-state"],
  subtree: true,
};
```

`attributeFilter` dùng tên thuộc tính DOM, ví dụ `data-state`, không phải tên property JavaScript `dataset.state`, cũng không phải CSS selector. Khi đã lọc như trên, đổi `class` không phải tín hiệu của observer này.

Một cấu hình rõ ràng dễ kiểm tra hơn việc dựa vào mặc định ngầm. Nếu bỏ `attributes` nhưng có `attributeFilter` hoặc có khai báo `attributeOldValue`, API suy ra quan sát thuộc tính. `characterDataOldValue` có quy tắc tương tự với `characterData`. Viết tường minh các cờ trong mã ứng dụng giúp người đọc không phải nhớ sự suy ra đó.

### Những cấu hình lỗi cần nhận ra

Đoạn sau là minh họa lỗi, không phải mã khởi tạo nên sao chép vào ứng dụng:

```js
const probe = document.createElement("div");
const probeObserver = new MutationObserver(() => {});

for (const invalidOptions of [
  {},
  { subtree: true },
  { attributes: false, attributeFilter: ["class"] },
  { attributes: false, attributeOldValue: true },
  { characterData: false, characterDataOldValue: true },
]) {
  try {
    probeObserver.observe(probe, invalidOptions);
    console.error("Không mong đợi: cấu hình được chấp nhận");
  } catch (error) {
    console.log(error.name); // TypeError
  }
}
probeObserver.disconnect();
```

Ngoài cấu hình, phải kiểm tra target. Kết quả `document.querySelector("#missing")` có thể là `null`; hãy giải quyết thời điểm khởi tạo hoặc báo lỗi rõ ràng thay vì truyền `null` vào `observe()` rồi tìm lỗi ở callback.

## 3. Đọc MutationRecord: target thay đổi tùy theo type

Không phải bản ghi nào cũng trỏ đến phần tử vừa được thêm. `target` chỉ ra node **chịu loại thay đổi tương ứng**. Với `childList`, đó là node cha có danh sách con thay đổi. `addedNodes` và `removedNodes` là các danh sách node, không chỉ gồm `Element`; có thể gặp cả node văn bản. [Cấu trúc MutationRecord](https://developer.mozilla.org/en-US/docs/Web/API/MutationRecord).

| `record.type` | `record.target` | Trường thường cần đọc |
|---|---|---|
| `childList` | Node có danh sách con thay đổi | `addedNodes`, `removedNodes`, `previousSibling`, `nextSibling` |
| `attributes` | Phần tử có thuộc tính thay đổi | `attributeName`, `attributeNamespace`, `oldValue` |
| `characterData` | Node dữ liệu ký tự bị sửa | `oldValue`, dữ liệu hiện tại trên target |

Ví dụ chỉ xử lý phần tử được thêm trực tiếp:

```js
function describeAddedElements(records) {
  for (const record of records) {
    if (record.type !== "childList") continue;

    for (const node of record.addedNodes) {
      if (node.nodeType !== Node.ELEMENT_NODE) continue;
      console.log("Phần tử được thêm:", node.localName);
    }
  }
}
```

Nếu thêm cả một cây `<div><article>Tài liệu</article></div>`, `addedNodes` có thể chỉ chứa `div`. Không được giả định mỗi hậu duệ mới đều có một bản ghi riêng. Khi cần tìm mọi `article` trong cây mới, kiểm tra chính node được thêm rồi mới truy vấn các hậu duệ của nó. Tránh quét lại toàn bộ `document` cho từng node.

### Giá trị cũ không đồng nghĩa có đầy đủ lịch sử giá trị mới

`oldValue` chỉ có dữ liệu khi bật tùy chọn lưu giá trị cũ tương ứng; với bản ghi `childList`, giá trị này là `null`. Đối với thuộc tính chưa tồn tại trước thay đổi, giá trị cũ cũng có thể là `null`. [Tham chiếu oldValue](https://developer.mozilla.org/en-US/docs/Web/API/MutationRecord/oldValue).

Tự chạy ví dụ này để thấy sự khác nhau giữa lịch sử và hiện tại:

```js
const item = document.createElement("li");
item.setAttribute("data-state", "draft");

const stateObserver = new MutationObserver((records) => {
  for (const record of records) {
    console.log({
      before: record.oldValue,
      now: record.target.getAttribute(record.attributeName),
    });
  }
  stateObserver.disconnect();
});

stateObserver.observe(item, {
  attributes: true,
  attributeFilter: ["data-state"],
  attributeOldValue: true,
});

item.setAttribute("data-state", "loading");
item.setAttribute("data-state", "ready");
```

Kết quả mong đợi của ví dụ:

```text
{ before: "draft",   now: "ready" }
{ before: "loading", now: "ready" }
```

`MutationRecord` không có trường `newValue`. Khi callback đọc `getAttribute()`, nó đọc node đang tồn tại lúc đó, không đọc ảnh chụp của từng thời điểm. Tương tự, giữ `record.target` hay một node trong `removedNodes` là giữ tham chiếu đến đối tượng DOM, không phải bản sao bất biến của toàn bộ cây.

Nếu chỉ cần số thẻ đang sẵn sàng, hãy tính theo trạng thái hiện tại sau cả lô. Nếu cần nhật ký nghiệp vụ chính xác từng bước, ghi nhật ký ngay tại nguồn thao tác với dữ liệu; đừng cố khôi phục tất cả ý nghĩa nghiệp vụ từ bản ghi DOM.

## 4. Thời điểm callback: thông báo theo microtask

Thay đổi DOM diễn ra trong lệnh đồng bộ. Việc giao bản ghi cho observer được xếp qua microtask; các bản ghi đang chờ của observer được lấy ra thành một lô khi giao thông báo. Vì vậy, “bất đồng bộ” ở đây không có nghĩa callback chạy trên Web Worker hay một luồng nền. [DOM Standard: Mutation observers](https://dom.spec.whatwg.org/#mutation-observers).

```js
const marker = document.createElement("div");
const order = [];

const timingObserver = new MutationObserver((records) => {
  order.push(`observer:${records.length}`);
  timingObserver.disconnect();
});
timingObserver.observe(marker, { attributes: true });

Promise.resolve().then(() => order.push("promise-trước"));
marker.setAttribute("data-a", "1");
marker.setAttribute("data-b", "2");
Promise.resolve().then(() => order.push("promise-sau"));
order.push("đồng-bộ");

setTimeout(() => console.log(order), 0);
```

Trong ví dụ độc lập này, thứ tự mong đợi là:

```text
["đồng-bộ", "promise-trước", "observer:2", "promise-sau"]
```

Promise đầu được xếp trước thông báo mutation; Promise sau được xếp sau. Không suy rộng thành quy tắc “observer luôn trước Promise” hay “luôn sau Promise”. Thứ tự phụ thuộc lúc công việc được đưa vào hàng đợi. Microtask checkpoint xử lý hàng đợi cho đến khi rỗng, kể cả công việc mới được xếp trong quá trình xử lý. [HTML Standard: Microtask checkpoint](https://html.spec.whatwg.org/multipage/webappapis.html#perform-a-microtask-checkpoint).

Hai hệ quả quan trọng khi thiết kế:

1. Callback không phải thông báo rằng người dùng đã nhìn thấy một khung hình được vẽ. Đừng dùng nó làm tín hiệu “render lên màn hình xong”.
2. Nếu callback liên tục sửa chính thứ mình đang theo dõi, nó có thể làm phát sinh thêm thông báo và kéo dài việc xử lý microtask. Trang vẫn có thể chậm hoặc mất khả năng tương tác dù bạn không dùng vòng lặp `while`.

Cũng không có hợp đồng rằng mọi thao tác trong một lần bấm nút luôn gộp đúng thành một callback: các thao tác bất đồng bộ, callback khác hoặc thay đổi do observer tạo thêm đều có thể tạo những lô tiếp theo. Viết bộ xử lý chấp nhận nhiều bản ghi và nhiều lần gọi.

Sơ đồ sau thể hiện luồng cập nhật thống kê trong ví dụ của bài. Nhánh không liên quan không tính lại; nhánh có thay đổi liên quan chỉ đọc DOM một lần cho cả lô.

```mermaid
flowchart TD
  A["Mã thành phần sửa DOM đã được đăng ký"] --> B["Bản ghi phù hợp được đưa vào hàng đợi"]
  B --> C["Xếp thông báo mutation qua microtask nếu chưa có"]
  C --> D["Đến lượt thông báo: lấy lô và làm rỗng hàng đợi"]
  D --> E{"Lô có thay đổi liên quan?"}
  E -->|Có| F["Đọc danh sách và trạng thái DOM hiện tại"]
  F --> G["Ghi thống kê ngoài vùng được quan sát"]
  E -->|Không| H["Kết thúc, không tính lại thống kê"]
  G --> H
```

Sơ đồ mô tả luồng thông báo thông thường, không phải cam kết rằng callback sẽ luôn chạy: gọi `takeRecords()` hoặc `disconnect()` trước lúc giao có thể lấy đi hoặc bỏ các bản ghi đang chờ. Microtask cũng không phải một luồng xử lý nền.

## 5. Bẫy thường gặp: đổi văn bản không chỉ có characterData

Một phần tử và node văn bản nằm bên trong nó là hai node khác nhau. Gán `textContent` cho phần tử thay thế các node con bằng nội dung văn bản mới; sửa `.data` của node `Text` hiện có thay đổi dữ liệu ký tự của chính node đó. [Giải thích textContent](https://developer.mozilla.org/en-US/docs/Web/API/Node/textContent).

```js
const paragraph = document.createElement("p");
const text = document.createTextNode("Bản nháp");
paragraph.append(text);

const textObserver = new MutationObserver((records) => {
  console.log(records.map((record) => ({
    type: record.type,
    targetName: record.target.nodeName,
    oldValue: record.oldValue,
  })));
  textObserver.disconnect();
});

textObserver.observe(paragraph, {
  subtree: true,
  childList: true,
  characterData: true,
  characterDataOldValue: true,
});

text.data = "Đã sửa";
paragraph.textContent = "Bản xuất bản";
```

Trong ví dụ này, lô thông báo gồm một bản ghi `characterData` có target là `#text`, sau đó một bản ghi `childList` có target là `P`. Node `text` ban đầu đã bị thay thế sau lệnh thứ hai; biến `text` vẫn trỏ đến node cũ, không tự chuyển sang node văn bản mới.

Nếu yêu cầu là theo dõi nội dung một vùng mà bên viết có thể thay node hoặc sửa dữ liệu node văn bản, cấu hình thường cần cả `childList`, `characterData` và `subtree`. Ngược lại, nếu chỉ đếm thẻ tài liệu, theo dõi từng thay đổi văn bản trong mọi hậu duệ có thể không cần thiết.

## 6. Ví dụ hoàn chỉnh: đồng bộ thống kê từ một vùng DOM

Tình huống: một danh sách tài liệu được một thành phần bên ngoài quản lý. Phần bao quanh cần hiển thị số tài liệu và số tài liệu có `data-state="ready"`. Các nút trong ví dụ đóng vai thành phần bên ngoài. Trong ứng dụng thật, nếu chính bạn sở hữu toàn bộ luồng thay đổi, có thể cập nhật thống kê trực tiếp thay vì dùng observer.

Lưu đoạn sau thành một trang HTML thử nghiệm và mở bằng trình duyệt. Không cần thư viện, máy chủ hay kết nối mạng.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Thống kê tài liệu bằng MutationObserver</title>
  <style>
    body { max-width: 48rem; margin: 2rem auto; padding: 0 1rem;
      font: 1rem/1.6 system-ui, sans-serif; }
    button { margin: .25rem; padding: .4rem .7rem; }
    li[data-state="ready"] { color: #126035; }
    #summary { font-weight: 600; }
    #trace { white-space: pre-wrap; background: #f3f4f6; padding: 1rem; }
  </style>
</head>
<body>
  <main>
    <h1>Danh sách tài liệu</h1>
    <div id="controls">
      <button type="button" id="add">Thêm 3 tài liệu</button>
      <button type="button" id="toggle">Đổi trạng thái tài liệu đầu</button>
      <button type="button" id="remove">Bỏ tài liệu đầu</button>
      <button type="button" id="pause">Tạm dừng quan sát</button>
      <button type="button" id="resume">Quan sát lại</button>
      <button type="button" id="destroy">Hủy demo</button>
    </div>

    <p id="status" role="status"></p>
    <!-- Đầu ra của observer nằm ngoài cây đang quan sát. -->
    <p id="summary" aria-live="polite"></p>
    <ul id="resources">
      <li data-resource="1" data-state="ready">Tài liệu 1: sẵn sàng</li>
      <li data-resource="2" data-state="draft">Tài liệu 2: bản nháp</li>
    </ul>
    <pre id="trace" aria-label="Lô thông báo gần nhất"></pre>
  </main>

  <script>
    (() => {
      "use strict";

      const resources = document.querySelector("#resources");
      const summary = document.querySelector("#summary");
      const status = document.querySelector("#status");
      const trace = document.querySelector("#trace");
      const controls = document.querySelector("#controls");
      const listeners = new AbortController();
      let nextId = 3;
      let active = false;
      let destroyed = false;
      let deliveryCount = 0;

      const options = {
        childList: true,
        attributes: true,
        attributeFilter: ["data-state"],
        subtree: true,
      };

      function readItems() {
        return Array.from(resources.children)
          .filter((node) => node.matches("li[data-resource]"));
      }

      function renderSummary() {
        const items = readItems();
        const ready = items.filter(
          (item) => item.dataset.state === "ready"
        ).length;
        const text = `${items.length} tài liệu; ${ready} sẵn sàng.`;
        if (summary.textContent !== text) summary.textContent = text;
      }

      function affectsSummary(record) {
        if (record.type === "childList") {
          return record.target === resources;
        }
        return record.type === "attributes"
          && record.target.parentElement === resources
          && record.target.matches("li[data-resource]");
      }

      function processRecords(records, reason) {
        if (records.length === 0) return;
        deliveryCount += 1;
        trace.textContent = [
          `Lần xử lý ${deliveryCount}: ${reason}`,
          `Số bản ghi trong lô: ${records.length}`,
          `Các loại: ${records.map((record) => record.type).join(", ")}`,
        ].join("\n");
        if (records.some(affectsSummary)) renderSummary();
      }

      const observer = new MutationObserver((records) => {
        processRecords(records, "callback");
      });

      function start() {
        if (destroyed || active) return;
        observer.observe(resources, options);
        active = true;
        // Quan sát không tự gửi thông báo cho DOM đã tồn tại.
        renderSummary();
        status.textContent = "Đang quan sát.";
      }

      function stop() {
        if (!active) return;
        const pending = observer.takeRecords();
        observer.disconnect();
        active = false;
        processRecords(pending, "xử lý hàng đợi trước khi dừng");
        status.textContent = "Đã dừng; thống kê chưa theo các thay đổi mới.";
      }

      function bind(id, handler) {
        document.getElementById(id).addEventListener("click", handler, {
          signal: listeners.signal,
        });
      }

      bind("add", () => {
        const fragment = document.createDocumentFragment();
        for (let count = 0; count < 3; count += 1) {
          const item = document.createElement("li");
          const id = nextId++;
          item.dataset.resource = String(id);
          item.dataset.state = "draft";
          item.textContent = `Tài liệu ${id}: bản nháp`;
          fragment.append(item);
        }
        resources.append(fragment);
      });

      bind("toggle", () => {
        const first = readItems()[0];
        if (!first) return;
        const ready = first.dataset.state !== "ready";
        first.dataset.state = ready ? "ready" : "draft";
        first.textContent = `Tài liệu ${first.dataset.resource}: `
          + (ready ? "sẵn sàng" : "bản nháp");
      });

      bind("remove", () => readItems()[0]?.remove());
      bind("pause", stop);
      bind("resume", start);
      bind("destroy", () => {
        stop();
        destroyed = true;
        listeners.abort();
        for (const button of controls.querySelectorAll("button")) {
          button.disabled = true;
        }
        status.textContent = "Đã hủy demo và gỡ các bộ lắng nghe.";
      });

      start();
    })();
  </script>
</body>
</html>
```

### Vì sao ví dụ được tổ chức như vậy?

- **Đọc trạng thái ban đầu ngay:** `renderSummary()` chạy trong `start()`, không chờ một mutation tình cờ xảy ra.
- **Một root quan sát nhỏ:** observer chỉ theo dõi `#resources`. Các nút, trạng thái và thống kê không thuộc root này.
- **Lọc ngay tại đăng ký:** chỉ thuộc tính `data-state` được theo dõi. Chức năng minh họa giữ nguyên dấu hiệu `data-resource` và loại phần tử của mỗi thẻ trong suốt vòng đời.
- **Một lần tính lại cho cả lô:** callback kiểm tra sự liên quan rồi đọc danh sách hiện tại, không tính lại theo từng bản ghi.
- **Không cộng/trừ mù:** nếu một thẻ được thêm rồi xóa trước callback, kết quả cuối cùng vẫn được tính đúng từ DOM hiện tại.
- **Tạm dừng có chủ đích:** trong lúc dừng, nút thêm/xóa vẫn hoạt động và thống kê có thể cũ. `start()` đọc lại DOM để bắt kịp, không giả định observer sẽ phát lại khoảng trống đó.
- **Dọn hai loại tài nguyên riêng:** `disconnect()` dừng quan sát; `listeners.abort()` gỡ các event listener đã đăng ký bằng signal. Hai thao tác không thay thế nhau.

Trong hệ thống có thể thêm/bỏ chính thuộc tính `data-resource`, hợp đồng ở ví dụ không còn đủ. Khi đó cần mở rộng `attributeFilter` và điều kiện liên quan cho thuộc tính đó, hoặc chọn cách đọc trạng thái khác. Cấu hình observer phải theo các dạng thay đổi thật sự được phép xảy ra, không chỉ theo một lần chạy mẫu.

### Quan sát kết quả

| Thao tác | Kết quả cần thấy |
|---|---|
| Mở trang | `2 tài liệu; 1 sẵn sàng.` dù chưa có callback |
| Bấm thêm một lần | `5 tài liệu; 1 sẵn sàng.` sau khi callback được giao |
| Đổi trạng thái tài liệu đầu | Số sẵn sàng giảm từ 1 xuống 0 |
| Bỏ tài liệu đầu sau hai bước trên | Còn 4 tài liệu, không có tài liệu sẵn sàng |
| Dừng, thêm 3 tài liệu | Danh sách tăng nhưng thống kê giữ giá trị trước đó |
| Quan sát lại | Thống kê cập nhật theo danh sách hiện tại |
| Hủy demo | Các nút bị vô hiệu hóa, không còn observer hoạt động |

Nút đổi trạng thái cập nhật cả thuộc tính và nhãn văn bản để người đọc không phải dựa vào màu. Thay nhãn tạo thêm thay đổi ở node con của thẻ; bộ lọc trong `affectsSummary()` bỏ qua thay đổi đó, nhưng vẫn nhận bản ghi thuộc tính trạng thái. Thống kê chỉ được tính lại một lần cho cả lô.

**Các ca biên cần thử riêng:** Mở lại trang rồi bấm bỏ hai lần để danh sách rỗng: đầu ra phải là `0 tài liệu; 0 sẵn sàng.`; nút đổi trạng thái và nút bỏ tiếp theo không ném lỗi. Sau đó dừng quan sát, thêm một lượt và quan sát lại: đầu ra chuyển thành `3 tài liệu; 0 sẵn sàng.` nhờ lần đọc ban đầu trong `start()`, không phải nhờ phát lại lịch sử. Với mã tích hợp thêm rồi bỏ cùng một thẻ trong một đoạn đồng bộ, thống kê sau lô phải bằng trước thao tác vì DOM cuối không đổi.

## 7. Vòng đời: giữ hay bỏ bản ghi đang chờ?

`disconnect()` ngừng mọi đăng ký của **observer đó**, đồng thời loại bỏ các bản ghi chưa được giao. Có thể dùng lại cùng đối tượng bằng `observe()`. Nó không có phương thức `unobserve(target)` như một số API observer khác; nếu cần dừng độc lập từng vùng, cân nhắc các observer riêng hoặc đăng ký lại các vùng còn cần sau khi ngắt. [Tham chiếu disconnect()](https://developer.mozilla.org/en-US/docs/Web/API/MutationObserver/disconnect).

`takeRecords()` lấy và làm rỗng hàng đợi hiện có một cách đồng bộ. Nó không tự gọi callback và không dừng quan sát. Vì vậy, mã gọi phải tự quyết định xử lý mảng trả về hay bỏ đi. [Tham chiếu takeRecords()](https://developer.mozilla.org/en-US/docs/Web/API/MutationObserver/takeRecords).

Hai chính sách kết thúc khác nhau:

```js
// Chính sách A: view đã bị hủy, kết quả đang chờ không còn giá trị.
observer.disconnect();

// Chính sách B: cần xử lý nốt trước khi kết thúc.
// Dùng thay A, không phải chạy sau A.
const pending = observer.takeRecords();
observer.disconnect();
if (pending.length > 0) {
  processPendingWithoutChangingObservedDOM(pending);
}
```

Tên hàm cuối là hợp đồng cần bạn tự triển khai theo ứng dụng, không phải một API có sẵn. Thứ tự lấy hàng đợi, ngắt, rồi xử lý giúp bước xử lý cuối không tạo thêm mutation cho observer vừa kết thúc. Nếu đã ngắt trước rồi mới lấy hàng đợi, các bản ghi cũ đã bị bỏ.

Một số điểm quản lý quyền sở hữu:

- View gắn vào trang thì bắt đầu quan sát; view bị tháo hoặc không còn dùng thì gọi hàm cleanup do chính view sở hữu.
- Không chỉ dựa vào việc node bị xóa để suy ra toàn bộ listener, timer hay tham chiếu do ứng dụng giữ đã được dọn.
- Nếu observer đã xếp một tác vụ khác, như `requestAnimationFrame()`, phải hủy tác vụ đó riêng khi cleanup. `disconnect()` không tự hủy công việc bạn đã xếp ở nơi khác.
- Nếu thay toàn bộ root bằng một phần tử mới cùng `id`, observer vẫn gắn với đối tượng node cũ. Muốn theo root mới, cần đăng ký lại đúng node hoặc quan sát một tổ tiên ổn định phù hợp.

Gọi lại `observe()` trên cùng observer và cùng target cập nhật cấu hình của đăng ký đó. Gọi trên target khác thêm một vùng theo dõi nữa. Đây không phải cơ chế tự động bám theo selector khi DOM được render lại.

### Node bị bỏ ra và node bị di chuyển

Với `subtree: true`, thay đổi trong một nhánh vừa bị tách vẫn có thể được báo trước khi thông báo loại bỏ nhánh được giao. Sau mốc đó, nhánh tách không còn được theo dõi qua đăng ký ở tổ tiên cũ. Không diễn giải “đã có mặt trong `removedNodes`” thành “mọi bản ghi sau nó đều vô nghĩa”. [DOM Standard: đăng ký quan sát tạm thời](https://dom.spec.whatwg.org/#mutation-observers).

Khi callback cần xử lý **trạng thái cuối cùng trong vùng**, dùng quan hệ hiện tại như `root.contains(node)` để xác định node còn thuộc vùng hay không. `node.isConnected` chỉ giúp biết node có kết nối với một document hay không; nó không chứng minh node vẫn nằm trong root cần quản lý. Một node chuyển sang vùng khác trên cùng trang vẫn có thể được kết nối.

Quan sát một host với `subtree: true` không xuyên vào cây Shadow DOM của host. Một `ShadowRoot` truy cập được cần đăng ký riêng nếu bạn sở hữu và thực sự cần theo dõi cây đó. Các node trong DOM nhẹ được phân phối qua slot cũng không biến thành con DOM của `<slot>`; đừng dùng hình ảnh bố cục để suy luận phạm vi cây được quan sát. [DOM Standard: Shadow trees](https://dom.spec.whatwg.org/#shadow-trees).

## 8. Tránh vòng lặp phản hồi và chi phí không cần thiết

Giả sử callback theo dõi `attributes` rồi luôn gọi `target.setAttribute("data-count", value)` trên cùng target. Dù bạn nghĩ giá trị “không đổi”, không nên lấy suy đoán đó làm cơ chế chống vòng lặp. Thiết kế tốt hơn là tách đầu ra ra ngoài vùng, lọc bỏ thuộc tính đầu ra hoặc kiểm tra tính cần thiết trước khi ghi.

Mẫu cờ sau **không giải quyết** phản hồi bất đồng bộ:

```js
let writing = false;

const badObserver = new MutationObserver(() => {
  if (writing) return;
  writing = true;
  // Nếu sửa thứ đang theo dõi ở đây, thông báo mới được giao về sau.
  writing = false;
});
```

Đến lần callback tiếp theo, `writing` đã về `false`. Cờ chỉ bao quanh đoạn đồng bộ không đánh dấu được nguồn gốc của thông báo sẽ đến sau.

Các lựa chọn tốt hơn theo thứ tự nên cân nhắc:

1. Không ghi lại vào dữ liệu đầu vào đang quan sát.
2. Chỉ đăng ký loại mutation và thuộc tính thực sự cần.
3. Làm thao tác cập nhật có tính lặp an toàn: nếu trạng thái đích đã đúng, không ghi thêm.
4. Nếu buộc phải ngắt trong lúc cập nhật, xác định rõ các thay đổi nào sẽ không được ghi nhận và cách đồng bộ lại sau đó. Không dùng `disconnect()` như mẹo mặc định để che vòng lặp.

Với cây lớn, tăng hiệu quả bằng cách giảm công việc do ứng dụng tự làm:

- Tránh đặt observer toàn bộ `document` nếu chỉ cần một widget.
- Không lưu mọi `MutationRecord` vào một mảng không giới hạn. Chúng chứa tham chiếu node; nhật ký dài có thể giữ nhiều dữ liệu và cây đã tách.
- Không truy vấn toàn cây trong từng vòng lặp bản ghi. Gom thành một cờ cần tính lại hoặc một tập node liên quan.
- Không giả định callback là chỗ miễn phí để đọc kích thước rồi ghi style lặp đi lặp lại. Với công việc trực quan nặng, có thể gom một lần sang `requestAnimationFrame()`, và hủy frame đang chờ khi cleanup.
- Khi trì hoãn xử lý, đọc lại trạng thái hiện tại; node có thể đã di chuyển hoặc bị bỏ trước lúc công việc chạy.

Quét lại một danh sách nhỏ mỗi lô như bài thực hành là lựa chọn dễ kiểm chứng. Với hàng chục nghìn node, cần đo bằng dữ liệu đại diện rồi mới quyết định chuyển sang chỉ cập nhật những vùng bị ảnh hưởng. Đừng đổi tính đúng đắn lấy một bộ đếm tăng/giảm dễ sai chỉ vì muốn tránh mọi lần truy vấn.

## 9. Tự kiểm thử hành vi, không chỉ nhìn giao diện

Tách hai loại kiểm tra:

- **Kiểm tra bản ghi đồng bộ:** dùng `takeRecords()` để xem mutation nào đã được xếp vào hàng đợi.
- **Kiểm tra giao callback:** đợi chính callback giải quyết một Promise có thời hạn; không dùng độ trễ tùy ý để suy ra API đã chạy đúng.

### Kiểm tra loại bản ghi và oldValue

Đoạn tự kiểm tra dưới đây không cần gắn root vào document:

```js
(() => {
  const root = document.createElement("div");
  const text = document.createTextNode("a");
  root.append(text);

  const observer = new MutationObserver(() => {});
  observer.observe(root, {
    childList: true,
    attributes: true,
    attributeFilter: ["data-state"],
    attributeOldValue: true,
    characterData: true,
    characterDataOldValue: true,
    subtree: true,
  });

  root.setAttribute("class", "ignored");
  root.setAttribute("data-state", "draft");
  text.data = "b";
  root.append(document.createElement("span"));

  const records = observer.takeRecords();
  console.assert(records.length === 3, "Chỉ ba thay đổi cần theo dõi");
  console.assert(records[0].type === "attributes");
  console.assert(records[0].oldValue === null);
  console.assert(records[1].type === "characterData");
  console.assert(records[1].oldValue === "a");
  console.assert(records[2].type === "childList");
  console.assert(records[2].target === root);
  console.assert(records[2].addedNodes[0].localName === "span");
  console.assert(observer.takeRecords().length === 0, "Hàng đợi đã rỗng");
  observer.disconnect();
})();
```

`console.assert()` chỉ in lỗi khi điều kiện sai; không có lỗi không phải bằng chứng rằng mọi trường hợp của ứng dụng đã được bao phủ. Đoạn này cố ý lấy hàng đợi trước khi callback được giao, nên nó kiểm tra bản ghi chứ không kiểm tra thứ tự callback.

### Kiểm tra callback được giao bất đồng bộ

```js
async function verifyAsyncDelivery() {
  const root = document.createElement("div");
  let synchronous = true;

  const result = await new Promise((resolve, reject) => {
    const observer = new MutationObserver((records) => {
      clearTimeout(timeoutId);
      observer.disconnect();
      resolve({ synchronous, count: records.length });
    });
    const timeoutId = setTimeout(() => {
      observer.disconnect();
      reject(new Error("Không nhận được callback trong thời hạn kiểm thử"));
    }, 1000);

    observer.observe(root, { childList: true });
    root.append(document.createElement("i"));
    root.append(document.createElement("b"));
    synchronous = false;
  });

  console.assert(result.synchronous === false, "Không gọi trong lệnh append");
  console.assert(result.count === 2, "Hai bản ghi trong lô độc lập này");
  return result;
}

verifyAsyncDelivery().then(console.log).catch(console.error);
```

Một giây ở đây là **giới hạn phát hiện kiểm thử bị treo**, không phải thời gian API cần để giao thông báo. Đoạn kiểm tra không đo tốc độ, không chứng minh trang đã vẽ và không thay thế kiểm thử tích hợp cho view thật.

Khi kiểm thử ứng dụng, bổ sung các ca: danh sách rỗng, thêm rồi xóa trong cùng lượt, node chuyển vùng, tạm dừng rồi tiếp tục, root bị thay thế và cleanup trước khi callback được giao. Xác định trước ca nào cần giữ bản ghi đang chờ, ca nào cần bỏ.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Dùng `{ subtree: true }` rồi chờ callback | Chưa bật loại mutation nào; `observe()` ném `TypeError` | Bật loại cần dùng, chẳng hạn `{ childList: true, subtree: true }`; không đặt `attributes: false` cùng `attributeFilter` |
| Quan sát `characterData` nhưng không thấy khi gán `element.textContent` | Gán cho phần tử thường thay danh sách node con, không sửa dữ liệu của một node `Text` cũ | Dùng `childList` cho thay node; nếu cần cả hai kiểu sửa văn bản thì thêm `characterData` và `subtree` |
| Đọc `record.target` như phần tử mới được thêm | Với `childList`, target là node cha; mã xử lý nhầm phần tử hoặc bỏ sót cây mới | Duyệt `addedNodes`, lọc theo `nodeType`, kiểm tra cả node được thêm và hậu duệ cần thiết |
| Xem `getAttribute()` trong từng bản ghi là giá trị mới ở từng thời điểm | Node là tham chiếu sống; các lần đọc có thể đều thấy trạng thái cuối | Dùng `oldValue` đúng cấu hình để biết giá trị cũ; tính thống kê từ DOM hiện tại, ghi nhật ký nghiệp vụ tại nguồn thay đổi |
| Callback ghi thuộc tính đang theo dõi, chỉ chặn bằng cờ `writing` đồng bộ | Thông báo mới đến khi cờ đã hạ; có thể lặp microtask và làm trang chậm | Đưa đầu ra ra ngoài root hoặc loại thuộc tính đầu ra khỏi bộ lọc; chỉ ghi khi giá trị đích thật sự khác |
| Thống kê trống khi mở trang hoặc cũ sau khi tiếp tục | `observe()` không phát lại DOM ban đầu hay thay đổi trong thời gian ngắt | Trong hàm bắt đầu, đăng ký đúng root rồi đọc và render trạng thái hiện tại |
| Gọi `disconnect()` trước `takeRecords()` dù cần giữ thay đổi cuối | Ngắt quan sát đã bỏ hàng đợi chưa giao; không thể lấy lại bằng lần gọi sau | Nếu cần giữ, lấy mảng trước, ngắt rồi xử lý mảng; nếu view đã đóng và không cần dữ liệu cuối thì bỏ có chủ đích |
| Dùng `isConnected` để lọc node thuộc widget, hoặc cho rằng cùng `id` là cùng root | Node có thể sang widget khác vẫn kết nối; root mới là đối tượng khác | Kiểm tra `root.contains(node)` hoặc `parentElement` theo hợp đồng; khi thay root, dọn đăng ký cũ và quan sát đối tượng mới |

## Bài thực hành

Làm mỗi bài trong một vùng DOM thử nghiệm độc lập. Không cần dịch vụ ngoài; các phần tử đầu vào đều do bạn tạo hoặc do trang thử nghiệm cung cấp.

### Bài 1: Chọn cấu hình nhỏ nhất

**Đầu vào:** Một vùng `root` có một phần tử `article` con trực tiếp. Ứng dụng chỉ cần biết lúc thêm hoặc bỏ con trực tiếp, không cần theo dõi nội dung bên trong.

**Yêu cầu đầu ra:** Viết cấu hình nhỏ nhất và phép thử đồng bộ bằng `takeRecords()`: sửa thuộc tính của `article`, thêm một `span` trong `article`, thêm rồi bỏ một `article` khác ở `root`. Phép thử phải nhận đúng hai bản ghi của hai thao tác cuối, rồi ngắt observer. Giải thích có cần `subtree` không.

### Bài 2: Đọc giá trị hiện tại

**Đầu vào:** Một phần tử có `data-state="a"`. Sau khi đăng ký chỉ theo dõi thuộc tính này với `attributeOldValue: true`, mã đồng bộ đổi thành `b` rồi `c`, không có thay đổi khác xen vào.

**Yêu cầu đầu ra:** Viết callback tạo mảng các cặp `{ before, now }`, dự đoán chính xác mảng thu được và ngắt sau lô đầu. Nêu giới hạn của việc dựng nhật ký từ kết quả đó; không thêm một trường `newValue` giả vào bản ghi.

### Bài 3: Sửa lỗi khởi tạo

**Đầu vào:** `root` có ba thẻ con trực tiếp; `output` nằm ngoài `root`. Thống kê hiện tại luôn trống cho đến lúc thêm thẻ đầu tiên vì chỉ render trong callback.

**Yêu cầu đầu ra:** Viết `mountCount(root, output)` để `output` hiện `3 thẻ` ngay khi hàm trả về, sau khi thêm một thẻ và callback được giao thì hiện `4 thẻ`. Hàm trả về cleanup để ngắt quan sát. Xác định nguyên nhân thiết kế và vị trí cần đọc trạng thái ban đầu; chỉ cần đếm con là phần tử, không đếm node văn bản thụt dòng.

### Bài 4: Xử lý tháo view và frame đang chờ

**Đầu vào:** Một view đếm các thẻ con trực tiếp của `root`, ghi vào `output` nằm ngoài root. Để gom thay đổi trực quan, callback chỉ xếp tối đa một `requestAnimationFrame()` đọc lại số lượng. Khi đóng view, dữ liệu đang chờ không còn giá trị.

**Yêu cầu đầu ra:** Viết `mountDeferredCount(root, output)` trả về cleanup gọi được hai lần an toàn. Khi cleanup chạy (a) trước khi callback mutation được giao hoặc (b) sau callback nhưng trước frame, không có lần ghi `output` mới do view đã đóng. Giải thích có cần render nốt trước khi `disconnect()` không và cách hủy frame riêng. Hàm vẫn phải đọc trạng thái ban đầu lúc gắn view.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

### Đáp án bài 1

`{ childList: true }` đủ cho danh sách con trực tiếp. `subtree` mở rộng xuống hậu duệ nên không cần cho yêu cầu này; không bật thêm `attributes` vì đổi thuộc tính không liên quan.

```js
(() => {
  const root = document.createElement("section");
  const article = document.createElement("article");
  root.append(article);
  const observer = new MutationObserver(() => {});
  observer.observe(root, { childList: true });

  article.setAttribute("data-state", "ready");
  article.append(document.createElement("span"));
  const another = document.createElement("article");
  root.append(another);
  another.remove();

  const records = observer.takeRecords();
  console.assert(records.length === 2);
  console.assert(records.every((record) => record.target === root));
  console.assert(records[0].addedNodes[0] === another);
  console.assert(records[1].removedNodes[0] === another);
  observer.disconnect();
})();
```

Mặc dù node cuối không còn trong root, hai thao tác vẫn tạo hai bản ghi. Đếm số bản ghi không tương đương đếm số phần tử hiện tại.

### Đáp án bài 2

```js
(() => {
  const item = document.createElement("div");
  item.setAttribute("data-state", "a");
  const observer = new MutationObserver((records) => {
    const pairs = records.map((record) => ({
      before: record.oldValue,
      now: record.target.getAttribute("data-state"),
    }));
    console.log(pairs);
    observer.disconnect();
  });
  observer.observe(item, {
    attributes: true,
    attributeFilter: ["data-state"],
    attributeOldValue: true,
  });
  item.setAttribute("data-state", "b");
  item.setAttribute("data-state", "c");
})();
```

Mảng kết quả là `[{ before: "a", now: "c" }, { before: "b", now: "c" }]`. Hai giá trị cũ là `a`, `b`; cả hai lần đọc giá trị hiện tại đều là `c` trong đoạn mã này. Bản ghi không có trường giá trị mới của từng bước và không mang sẵn ý nghĩa nghiệp vụ. Nếu cần ghi ai đã đổi trạng thái và lý do, phải ghi ở nguồn thao tác chứ không suy ra từ mảng này.

### Đáp án bài 3

```js
function mountCount(root, output) {
  function render() {
    output.textContent = `${root.children.length} thẻ`;
  }
  const observer = new MutationObserver(render);
  observer.observe(root, { childList: true });
  render();
  return () => observer.disconnect();
}
```

Đăng ký observer không khởi tạo thống kê. Gọi `render()` khi gắn view giúp có `3 thẻ` ngay, còn callback xử lý thay đổi tiếp theo thành `4 thẻ`. `children` chỉ gồm phần tử nên không đếm khoảng trắng trong HTML. Đầu ra ngoài root không tự tạo phản hồi cho observer này; cleanup bỏ các bản ghi chưa giao theo chính sách kết thúc view.

### Đáp án bài 4

```js
function mountDeferredCount(root, output) {
  let disposed = false;
  let frameId = null;

  function render() {
    if (!disposed) output.textContent = `${root.children.length} thẻ`;
  }

  const observer = new MutationObserver(() => {
    if (disposed || frameId !== null) return;
    frameId = requestAnimationFrame(() => {
      frameId = null;
      render();
    });
  });

  observer.observe(root, { childList: true });
  render();

  return function cleanup() {
    if (disposed) return;
    disposed = true;
    observer.disconnect();
    if (frameId !== null) {
      cancelAnimationFrame(frameId);
      frameId = null;
    }
  };
}
```

Không render lại một view không còn dùng. Trường hợp (a), `disconnect()` bỏ bản ghi chưa giao nên không xếp frame từ lô đó. Trường hợp (b), frame đã thuộc hàng đợi khác nên cần `cancelAnimationFrame()` riêng. Cờ `disposed` bảo vệ việc ghi của hàm render và giúp cleanup lặp an toàn; nó không được dùng làm mẹo ngăn vòng lặp mutation. Chỉ xử lý nốt bản ghi nếu có yêu cầu dữ liệu độc lập với view và đã chọn chính sách giữ hàng đợi. Nếu view còn sở hữu listener hoặc timer, phải dọn chúng riêng nữa.

</details>

## Câu hỏi tự kiểm tra

1. Nếu bạn sở hữu mã xử lý `input` và dữ liệu biểu mẫu, vì sao không nên dùng observer làm nguồn thông báo chính cho mọi lần người dùng nhập?
2. Với bản ghi `childList`, `target` là node nào? Khi thêm một cây con, vì sao không thể chỉ tìm `article` ở các node đứng trực tiếp trong `addedNodes`?
3. Gán `paragraph.textContent` và sửa `paragraph.firstChild.data` khác nhau thế nào về loại mutation nếu node con đầu là `Text`?
4. Một thẻ vừa được chuyển khỏi widget nhưng vẫn nằm trong document. Vì sao `isConnected === true` chưa đủ để đưa thẻ vào thống kê của widget cũ?
5. Thay root bằng node mới cùng `id` có tự chuyển đăng ký sang root mới không? Quan sát host với `subtree: true` có tự quan sát cây Shadow DOM không?
6. Có thể khẳng định callback observer luôn chạy trước mọi callback Promise, hoặc callback đã chạy nghĩa là giao diện đã được vẽ không? Vì sao?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Ưu tiên sự kiện `input`/`change` và luồng cập nhật trạng thái do bạn quản lý. Thay đổi giá trị hiện tại của ô nhập không nhất thiết đổi thuộc tính DOM được observer theo dõi; bản ghi DOM cũng không diễn đạt đầy đủ ý định nhập liệu. Observer phù hợp hơn khi cần thích nghi với vùng DOM do mã khác đổi mà không có hợp đồng thông báo.
2. `target` là node cha có danh sách con thay đổi. Nếu chèn một `div` chứa `article`, node được thêm có thể chỉ là `div`; vì vậy cần kiểm tra chính node đó rồi truy vấn các hậu duệ phù hợp, thay vì chờ một bản ghi cho từng hậu duệ.
3. Gán `textContent` cho phần tử thay các node con nên cần `childList`; sửa `.data` của một node `Text` hiện có tạo `characterData`. Muốn nhận cả hai dạng trong hậu duệ thì phải chọn cả hai loại cùng phạm vi `subtree` thích hợp.
4. `isConnected` kiểm tra kết nối với document, không kiểm tra quyền thuộc một widget cụ thể. Dùng `root.contains(node)` cho hậu duệ bất kỳ, hoặc `node.parentElement === root` nếu hợp đồng chỉ tính con trực tiếp; quan hệ hiện tại mới phù hợp với thống kê trạng thái cuối.
5. Cả hai đều không tự xảy ra. Đăng ký gắn với đối tượng node chứ không bám selector hoặc `id`; root mới cần đăng ký lại. Cây Shadow DOM là cây riêng; muốn quan sát một `ShadowRoot` truy cập được và thuộc quyền quản lý thì đăng ký riêng vào nó.
6. Không. Thứ tự phụ thuộc lúc mỗi microtask được xếp; ví dụ trong bài có Promise trước và sau thông báo observer. Callback chỉ báo mutation phù hợp, không phải xác nhận một frame đã được vẽ; ngay cả công việc xếp qua `requestAnimationFrame()` cũng là công việc trước bước vẽ tương ứng, không phải biên nhận người dùng đã nhìn thấy nó.

</details>

## Checklist nghiệm thu

- [ ] Chứng minh nhu cầu là đồng bộ theo DOM; ưu tiên sự kiện hoặc trạng thái trực tiếp nếu đã có hợp đồng phù hợp.
- [ ] Chọn đúng đối tượng root tồn tại và chỉ quan sát phạm vi cần cho widget.
- [ ] Bật tối thiểu một loại mutation hợp lệ; kiểm tra `attributeFilter` dùng tên thuộc tính DOM.
- [ ] Kiểm chứng `childList`, `attributes`, `characterData` trên đúng loại node với phép thử cụ thể.
- [ ] Đọc trạng thái ban đầu khi gắn hoặc tiếp tục view, không chờ mutation đầu tiên.
- [ ] Kiểm tra thêm rồi bỏ trong cùng lượt vẫn cho thống kê đúng theo DOM cuối.
- [ ] Đặt đầu ra ngoài cây đầu vào hoặc chứng minh cập nhật lặp an toàn không tạo phản hồi vô hạn.
- [ ] Thử danh sách rỗng, node chuyển vùng và root mới cùng `id`; đối chiếu với phạm vi đăng ký mong muốn.
- [ ] Chọn rõ giữ hay bỏ hàng đợi lúc kết thúc; nếu giữ, lấy bằng `takeRecords()` trước `disconnect()`.
- [ ] Dọn riêng frame, timer và listener do view sở hữu; gọi cleanup lặp không ghi lại view đã đóng.
- [ ] Tách phép kiểm tra bản ghi bằng `takeRecords()` khỏi phép kiểm tra giao callback; không xem callback là bằng chứng đã vẽ màn hình.

## Ghi nhớ để áp dụng

Dùng `MutationObserver` như một cơ chế thích nghi với **thay đổi DOM ngoài luồng trực tiếp của bạn**, không như hệ thống quản lý mọi trạng thái. Chọn root nhỏ, chọn đúng loại mutation, xử lý theo lô và tách đầu ra khỏi cây đầu vào. Khi kết thúc vòng đời, quyết định rõ bản ghi nào còn giá trị rồi dọn cả observer lẫn công việc phụ đã đăng ký.

## Tài liệu tham khảo

- [WHATWG DOM Standard — Mutation observers](https://dom.spec.whatwg.org/#mutation-observers): Tra cứu thuật toán xếp thông báo, hàng đợi bản ghi và đăng ký tạm thời khi tách nhánh.
- [MDN — MutationObserver.observe()](https://developer.mozilla.org/en-US/docs/Web/API/MutationObserver/observe): Đối chiếu tùy chọn quan sát, giá trị mặc định và các cấu hình gây `TypeError`.
- [MDN — MutationRecord](https://developer.mozilla.org/en-US/docs/Web/API/MutationRecord): Tra cứu ý nghĩa của `target`, danh sách node và các trường dành cho từng loại bản ghi.
- [MDN — MutationObserver.takeRecords()](https://developer.mozilla.org/en-US/docs/Web/API/MutationObserver/takeRecords): Kiểm tra cách lấy đồng bộ và làm rỗng hàng đợi mà không dừng đăng ký.
- [MDN — MutationObserver.disconnect()](https://developer.mozilla.org/en-US/docs/Web/API/MutationObserver/disconnect): Đối chiếu việc dừng đăng ký và loại bỏ các bản ghi chưa giao.
- [WHATWG HTML Standard — Perform a microtask checkpoint](https://html.spec.whatwg.org/multipage/webappapis.html#perform-a-microtask-checkpoint): Tra cứu cách event loop xử lý microtask, tránh suy diễn thứ tự cứng giữa observer và Promise.
