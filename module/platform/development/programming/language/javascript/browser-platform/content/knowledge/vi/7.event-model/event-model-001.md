# EventTarget, Event và quy trình phân phối sự kiện

> **Trọng tâm bài học:** Tách đối tượng nhận đăng ký, đối tượng Event và quá trình phân phối để dự đoán đúng listener nào chạy, theo thứ tự nào. **Nguyên tắc cốt lõi:** Boolean của `dispatchEvent()` chỉ phản ánh hợp đồng hủy đồng bộ, không chứng minh công việc nghiệp vụ hay công việc bất đồng bộ đã thành công.

## Mục tiêu học tập

- Phân biệt `EventTarget`, `Event` và một lần phân phối bằng ví dụ có đầu vào, đầu ra cụ thể.
- Dự đoán thứ tự capture, tại đích và bubble trong một cây DOM thông thường.
- Chụp đúng `target`, `currentTarget`, `eventPhase` và đường đi ngay trong callback.
- Kiểm chứng ảnh hưởng riêng của `bubbles`, `cancelable` và `preventDefault()`.
- Thiết kế một hàm async trả kết quả riêng, rồi phát thông báo sau khi công việc thành công.
- Thu hồi listener thuộc demo và xác nhận không còn phản ứng sau điểm kết thúc.

Một lần bấm nút có thể làm ba vùng giao diện cùng phản ứng: nút cập nhật trạng thái, khung chứa ghi nhận lựa chọn, thanh tổng hợp thay đổi số lượng. Muốn hiểu vì sao các đoạn mã đó chạy và chạy theo thứ tự nào, cần tách ba thứ thường bị gọi chung là “sự kiện”:

- **Đối tượng nhận đăng ký:** nơi có thể gắn listener, chẳng hạn một nút DOM hoặc một `EventTarget` do ứng dụng tạo.
- **Đối tượng sự kiện:** một lần phát cụ thể, có loại, đích và trạng thái của quá trình xử lý.
- **Quá trình phân phối:** nền tảng tìm đường đi, chọn các listener phù hợp rồi gọi chúng.

Bài này xây dựng mô hình cho JavaScript trong trình duyệt, sau đó dùng một trang HTML tự chứa để nhìn thấy thứ tự thực tế. Bạn cần biết hàm, object, callback và cách lấy phần tử DOM. Không cần framework, máy chủ, tài khoản hay thư viện ngoài. Ví dụ chỉ ghi thông tin trong trang, không gửi dữ liệu và không thay đổi tài nguyên bên ngoài.

## 1. EventTarget là một hợp đồng nhận và phát tín hiệu

`EventTarget` là giao diện của những đối tượng có thể nhận listener và được dùng làm đích phân phối. Các phương thức cốt lõi dùng trong bài là:

| Phương thức | Vai trò trong bài |
| --- | --- |
| `addEventListener(type, listener, options)` | Đăng ký hàm nhận một loại sự kiện |
| `removeEventListener(type, listener, options)` | Gỡ đăng ký tương ứng khi không còn cần |
| `dispatchEvent(event)` | Phân phối một object `Event` tới đích đó |

`Element`, `Document` và `Window` là những ví dụ quen thuộc. `EventTarget` không đồng nghĩa với “phần tử HTML”; nhiều API trình duyệt không biểu diễn một thẻ nhưng vẫn dùng mô hình này. Có thể tạo một đối tượng độc lập bằng `new EventTarget()`. [MDN: EventTarget](https://developer.mozilla.org/en-US/docs/Web/API/EventTarget)

Chạy đoạn sau một lần trong console của một trang thử nghiệm:

```js
const learningSession = new EventTarget();
const seen = [];

function onReady(event) {
  seen.push(event.type);
  console.log(event.target === learningSession);
  console.log(event.currentTarget === learningSession);
}

learningSession.addEventListener("session:ready", onReady);
learningSession.dispatchEvent(new Event("session:ready"));
learningSession.removeEventListener("session:ready", onReady);
learningSession.dispatchEvent(new Event("session:ready"));

console.log(seen); // ["session:ready"]
```

Lần phát đầu gọi `onReady`; lần sau không gọi nữa. Người học có thể thay tên biến, nhưng phải giữ đúng cùng tham chiếu hàm ở bước đăng ký và gỡ. Đối số loại sự kiện là chuỗi `"session:ready"`, không phải `"onsession:ready"`. Dấu `:` là quy ước đặt tên của ví dụ, không phải cú pháp đặc biệt của nền tảng.

Một `EventTarget` mới tạo không tự trở thành node DOM, không có giao diện hiển thị, và không tham gia cây phân phối do tác giả tự nối. Gán `learningSession.parent = anotherTarget` chỉ tạo một thuộc tính JavaScript; nó không đăng ký quan hệ cha cho thuật toán sự kiện. Ngay cả khi sự kiện có `bubbles: true`, nền tảng cũng không dựa vào thuộc tính đó để truyền sang `anotherTarget`. Nếu cần một giao thức giữa các object độc lập, hãy thiết kế nó rõ ràng thay vì giả định có cây DOM ngầm. [WHATWG DOM: EventTarget và thuật toán lấy đối tượng cha](https://dom.spec.whatwg.org/#interface-eventtarget)

## 2. Event là dữ liệu và trạng thái của một lần phát

`EventTarget` trả lời “phát tại đâu”; `Event` trả lời “đây là lần phát gì”. Tạo object chưa làm listener chạy:

```js
const notification = new Event("lesson:checked", {
  bubbles: true,
  cancelable: false,
  composed: false,
});

console.log(notification.type);       // "lesson:checked"
console.log(notification.target);     // null: chưa phân phối
console.log(notification.eventPhase); // 0: không đang phân phối
```

Ba tùy chọn constructor đều mặc định là `false`. Không nên suy ra rằng một sự kiện do mình tạo sẽ nổi bọt chỉ vì sự kiện trình duyệt quen dùng có hành vi đó. [MDN: Event()](https://developer.mozilla.org/en-US/docs/Web/API/Event/Event)

| Thuộc tính | Câu hỏi nên đặt khi đọc |
| --- | --- |
| `type` | Listener nào đăng ký đúng loại này? |
| `target` | Đích của sự kiện được trình bày cho listener này là gì? |
| `currentTarget` | Hiện tại đang gọi listener đã đăng ký trên object nào? |
| `eventPhase` | Đang ở bắt giữ, tại đích, nổi bọt hay ngoài phân phối? |
| `bubbles` | Có đi theo lượt nổi bọt qua tổ tiên hay không? |
| `cancelable` | Lần phát này có cho phép hủy theo hợp đồng của nó không? |
| `defaultPrevented` | Cờ hủy đã được đặt thành công chưa? |
| `composed` | Sự kiện có thể vượt ranh giới shadow root theo mô hình nền tảng không? |

Bảng là bản đồ đọc log, không phải một object cấu hình có thể tùy ý sửa sau khi phát. Nhiều thuộc tính là chỉ đọc. Muốn một lần phát khác có tùy chọn khác, tạo object mới để ý định được nhìn thấy ngay tại chỗ gọi.

`Event` cung cấp phần chung. Những giao diện chuyên biệt như `MouseEvent`, `KeyboardEvent`, `InputEvent` bổ sung thông tin riêng. Một tên chuỗi không tự biến object thành loại chuyên biệt: `new Event("click")` không vì tên `click` mà có đầy đủ dữ liệu tọa độ của `MouseEvent`. Khi kiểm thử, hãy khớp loại object và hợp đồng thực tế mà mã đang sử dụng.

Nếu ứng dụng cần gửi một dữ kiện nhỏ kèm thông báo tự định nghĩa, `CustomEvent` có `detail`:

```js
const session = new EventTarget();

session.addEventListener("lesson:opened", (event) => {
  console.log(event.detail.lessonId); // "dom-intro"
});

session.dispatchEvent(new CustomEvent("lesson:opened", {
  detail: Object.freeze({ lessonId: "dom-intro" }),
}));
```

Ở đây `Object.freeze()` chỉ làm bất biến object phẳng của ví dụ. Nó không tự đóng băng đệ quy một cây dữ liệu. `detail` không phải kênh sao chép thông điệp giữa các luồng: người phát và listener trong ví dụ dùng chính giá trị được truyền. Hãy nêu rõ ai có quyền sửa dữ liệu, hoặc gửi một bản dữ liệu phù hợp thay vì để nhiều listener sửa chung không có hợp đồng. [MDN: CustomEvent()](https://developer.mozilla.org/en-US/docs/Web/API/CustomEvent/CustomEvent)

## 3. Từ đích phát tới các listener trên đường đi

Với cây DOM thông thường, không có Shadow DOM trong ví dụ, hãy hình dung:

```text
outer
└── inner
    └── source   ← gọi source.dispatchEvent(event)
```

Nếu ba phần tử đều có listener bắt giữ và listener thông thường, một sự kiện nổi bọt đi qua các lượt sau:

| Lượt quan sát trong cây mẫu | Listener được xét | `eventPhase` |
| --- | --- | --- |
| Đi xuống qua `outer` | Đăng ký `capture: true` tại `outer` | `CAPTURING_PHASE`, số 1 |
| Đi xuống qua `inner` | Đăng ký `capture: true` tại `inner` | `CAPTURING_PHASE`, số 1 |
| Tới `source` | Nhóm capture tại đích, rồi nhóm không capture tại đích | `AT_TARGET`, số 2 |
| Đi lên qua `inner` | Nhóm không capture tại `inner`, nếu `bubbles` là true | `BUBBLING_PHASE`, số 3 |
| Đi lên qua `outer` | Nhóm không capture tại `outer`, nếu `bubbles` là true | `BUBBLING_PHASE`, số 3 |

Các tổ tiên ngoài `outer` cũng có thể nằm trên đường đi; bảng chỉ liệt kê những nơi ví dụ đặt listener. Với phần tử đang nối vào tài liệu, đường đi không chỉ có hai lớp hiển thị ở trên. [MDN: eventPhase](https://developer.mozilla.org/en-US/docs/Web/API/Event/eventPhase)

Hai điểm cần giữ khi dự đoán đầu ra:

Sơ đồ sau mô tả một lượt `lesson:probe` hợp lệ trong cây DOM thông thường của bài, không có listener dừng truyền. Các nhánh là **lượt xử lý**, không phải sự kiện mới được phát tại mỗi node:

```mermaid
flowchart TD
    A["Tạo Event và gọi dispatch tại source"] --> B["Xác lập đường đi của lượt phát"]
    B --> C["Gọi capture tại các tổ tiên"]
    C --> D["Gọi nhóm capture tại source, phase 2"]
    D --> E["Gọi nhóm không capture tại source, phase 2"]
    E --> F{"bubbles là true?"}
    F -->|Có| G["Gọi nhóm bubble của tổ tiên từ gần ra xa"]
    F -->|Không| H["Bỏ lượt bubble của tổ tiên"]
    G --> I["Kết thúc phân phối, currentTarget null và phase 0"]
    H --> I
    I --> J["Trả boolean dựa trên cờ hủy"]
    J --> K["Caller quyết định bước nghiệp vụ tiếp theo"]
```

**Một là, `capture: true` không có nghĩa listener ở đích báo phase 1.** Cả hai nhóm tại chính `source` đều báo phase 2. Tùy chọn capture chọn lượt xét listener, còn `eventPhase` mô tả vị trí đang xử lý so với đích.

**Hai là, `bubbles: false` không xóa lượt capture của tổ tiên.** Trong cây mẫu này, hai listener capture của tổ tiên và hai listener ở đích vẫn chạy. Hai listener nổi bọt tại `inner` và `outer` không chạy. Đây là phép thử quan trọng vì nó phân biệt “không nổi bọt” với “chỉ được quan sát tại đích”.

Không mở rộng sơ đồ đơn giản thành quy tắc cho mọi Web API. Một sự kiện trên `EventTarget` độc lập không tự có tổ tiên DOM; Shadow DOM có quy tắc đường đi và điều chỉnh đích riêng. Bài này dùng cây DOM thông thường để đọc đúng mô hình cơ sở trước.

## 4. target và currentTarget giải quyết hai câu hỏi khác nhau

Trong log của cây mẫu, sự kiện được phát tại `source`. Khi listener của `outer` chạy:

- `event.target` vẫn là `source` trong phạm vi DOM thông thường đang xét.
- `event.currentTarget` là `outer` vì đó là nơi đã đăng ký listener đang được gọi.

Nhờ vậy một vùng chứa có thể nhận tín hiệu từ nhiều con nhưng vẫn biết listener của nó đang chạy. Không nên đặt tên biến `button` cho `event.target` nếu vùng chứa còn nhận sự kiện từ các phần tử khác. `target` có kiểu tổng quát là `EventTarget`, không được bảo đảm luôn có các phương thức của `Element`. [MDN: target](https://developer.mozilla.org/en-US/docs/Web/API/Event/target)

Đối với log phục vụ điều tra, lấy dữ liệu cần dùng ngay trong callback. Đừng giữ toàn bộ object rồi kỳ vọng các trường liên quan tới tiến trình luôn giữ giá trị lúc nhận:

```js
const hub = new EventTarget();
let observed;

hub.addEventListener("study:tick", (event) => {
  observed = {
    type: event.type,
    targetWasHub: event.target === hub,
    listenerWasOnHub: event.currentTarget === hub,
    phaseDuringCallback: event.eventPhase,
  };
});

const tick = new Event("study:tick");
hub.dispatchEvent(tick);

console.log(observed);
// type: "study:tick", hai cờ true, phaseDuringCallback: 2
console.log(tick.currentTarget); // null
console.log(tick.eventPhase);    // 0
```

`currentTarget` chỉ có ý nghĩa ở lúc listener đang được gọi; sau phân phối nó trở về `null`. Nếu cần receiver để tiếp tục việc bất đồng bộ, lấy một tham chiếu hoặc snapshot thích hợp trước khi nhường điều khiển. [MDN: currentTarget](https://developer.mozilla.org/en-US/docs/Web/API/Event/currentTarget)

Trong ứng dụng Web Components, `target` có thể được điều chỉnh theo ranh giới shadow tree. Đừng dùng phát biểu “target luôn là phần tử sâu nhất” làm hợp đồng chung. Khi mở rộng sang nội dung đó cần học thêm retargeting và `composedPath()`; ví dụ dưới không có shadow root nên không phụ thuộc các chi tiết ấy.

## 5. dispatchEvent chạy đồng bộ, nhưng không đợi công việc async

Quan sát hai lớp thời gian: gọi listener và hoàn tất việc mà listener khởi động.

```js
const notifier = new EventTarget();
const order = [];

notifier.addEventListener("lesson:signal", async (event) => {
  const receiver = event.currentTarget;
  order.push("listener: đầu");
  await Promise.resolve();
  order.push(`listener: sau await, receiver đúng=${receiver === notifier}`);
  console.log([...order]);
});

order.push("trước dispatch");
const result = notifier.dispatchEvent(new Event("lesson:signal"));
order.push(`sau dispatch, result=${result}`);
console.log([...order]);
```

Lần log ngay sau dispatch có ba mục:

```text
trước dispatch
listener: đầu
sau dispatch, result=true
```

Sau đó phần tiếp tục của listener thêm mục thứ tư. `dispatchEvent()` gọi listener ngay trong lượt gọi hiện tại; việc listener trả về Promise không biến phương thức này thành một API đợi Promise. Giá trị trả về cũng không phải kết quả nghiệp vụ mà listener trả ra. Nếu caller cần kết quả tải bài, lưu dữ liệu hoặc xác thực hoàn tất, một hàm async có hợp đồng trả kết quả thường rõ hơn việc phát thông báo rồi chờ đoán.

Lỗi do listener ném ra được báo theo cơ chế lỗi của môi trường, không trở thành exception truyền ra caller của `dispatchEvent()`. Vì vậy `try/catch` bao quanh lời gọi dispatch không phải cơ chế gom mọi lỗi trong listener. Xử lý lỗi nơi công việc được thực hiện, đặc biệt với Promise, và đừng coi giá trị `true` là “mọi listener đều thành công”. [MDN: dispatchEvent()](https://developer.mozilla.org/en-US/docs/Web/API/EventTarget/dispatchEvent)

Để dễ đọc log ở DevTools, nên in chuỗi hoặc bản sao như trong bảng trace của phần thực hành. Một console có thể trình bày object theo trạng thái lúc mở xem; nhìn lại một tham chiếu object không thay thế được snapshot của các trường tại đúng thời điểm callback.

## 6. Phân biệt hủy, dừng truyền và thay đổi nghiệp vụ

`preventDefault()` và việc dừng truyền không có cùng mục tiêu:

| Thao tác | Ý nghĩa cần phân biệt |
| --- | --- |
| `preventDefault()` | Yêu cầu hủy theo hợp đồng của sự kiện nếu việc hủy được phép |
| `stopPropagation()` | Ngăn tiếp tục truyền tới các đối tượng khác theo quy tắc phân phối |
| `stopImmediatePropagation()` | Dừng thêm cả những listener còn lại trên đối tượng đang xét |
| Sửa dữ liệu ứng dụng | Là công việc do mã ứng dụng thực hiện; nền tảng không tự hoàn tác nó |

Bài không dùng lệnh dừng truyền trong demo để thứ tự được nhìn thấy đầy đủ. Chỉ cần nhớ: hủy không đồng nghĩa với dừng nổi bọt. Để `preventDefault()` đặt cờ hủy, sự kiện phải `cancelable`; listener passive không được thực hiện việc hủy đó. [MDN: preventDefault()](https://developer.mozilla.org/en-US/docs/Web/API/Event/preventDefault)

Với một tín hiệu tự đặt tên, trình duyệt không biết “hành vi mặc định” nghiệp vụ của ứng dụng là gì. Nếu muốn một yêu cầu có thể bị từ chối đồng bộ, mã gọi phải chủ động đọc kết quả phân phối:

```js
const approval = new EventTarget();
let editing = true;
let closed = false;

function keepDraftOpen(event) {
  if (editing) event.preventDefault();
}

approval.addEventListener("draft:before-close", keepDraftOpen);

function requestClose() {
  const accepted = approval.dispatchEvent(new Event("draft:before-close", {
    cancelable: true,
  }));
  if (!accepted) return false;
  closed = true;
  return true;
}

console.log(requestClose(), closed); // false false
editing = false;
console.log(requestClose(), closed); // true true
approval.removeEventListener("draft:before-close", keepDraftOpen);
```

Đây là quy ước do ví dụ xây dựng: chỉ khi không bị hủy thì mới đặt `closed = true`. Nếu đặt `closed = true` trước dispatch, `preventDefault()` không tự quay biến về trạng thái cũ. Với nhiều thao tác có thể thất bại, phải thiết kế điều kiện và thứ tự thực hiện riêng, không coi sự kiện là một transaction.

Nếu listener cần `await` mới quyết định cho phép đóng, mẫu biểu quyết đồng bộ này không đủ. Hãy dùng một hàm trả Promise cho quyết định đó. Không chờ xong mạng rồi mới gọi `preventDefault()` với kỳ vọng sửa được giá trị mà caller đã nhận.

## 7. Ví dụ hoàn chỉnh: nhìn thấy một lần phân phối

Tạo một file HTML với toàn bộ nội dung dưới đây rồi mở trong trình duyệt hiện đại. Trang có ba lớp `outer`, `inner`, `source`. Nút ở trong cùng phát **sự kiện tự định nghĩa** `lesson:probe`; listener chỉ ghi loại này, không ghi sự kiện `click` dùng để điều khiển nút.

Dữ kiện thử nghiệm:

- Có đúng sáu listener trace, hai listener cho mỗi lớp.
- Ban đầu bật nổi bọt, bật cho phép hủy và không yêu cầu hủy tại đích.
- Mỗi lần bấm nút đích xóa trace cũ và ghi một lượt mới.
- Nút “Gỡ demo” gỡ toàn bộ listener đã gắn bởi demo và vô hiệu hóa các điều khiển.

**Đầu ra cần nghiệm thu:** Một trang HTML có bảng trace bằng văn bản, đường đi chụp tại callback và trạng thái bị hủy/không bị hủy. Ở cấu hình ban đầu phải có đúng sáu callback trace theo thứ tự ở bảng dưới, cộng hai dấu mốc BEFORE/AFTER. Trang không tự thực hiện một thao tác đóng, lưu hoặc tải bài nào chỉ vì boolean trả về là `true`.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Quan sát EventTarget và Event</title>
  <style>
    body {
      max-width: 60rem;
      margin: 2rem auto;
      padding: 0 1rem;
      font: 1rem/1.55 system-ui, sans-serif;
    }
    fieldset { margin-block: 1rem; }
    fieldset label { display: block; }
    #outer, #inner {
      border: 2px solid #53667a;
      padding: 1rem;
      margin-block: 1rem;
    }
    #inner { border-style: dashed; }
    button { padding: .55rem .8rem; margin: .25rem; font: inherit; }
    pre {
      white-space: pre-wrap;
      overflow-wrap: anywhere;
      border: 1px solid #aaa;
      padding: 1rem;
      min-height: 12rem;
    }
    #path { display: block; overflow-wrap: anywhere; }
  </style>
</head>
<body>
  <h1>Quan sát một lượt phân phối</h1>
  <p>Chọn tùy chọn rồi bấm nút ở lớp source. Không có dữ liệu được gửi đi.</p>

  <fieldset id="settings">
    <legend>Tùy chọn cho sự kiện lesson:probe</legend>
    <label><input id="bubbles" type="checkbox" checked> Nổi bọt</label>
    <label><input id="cancelable" type="checkbox" checked> Cho phép hủy</label>
    <label><input id="veto" type="checkbox"> Yêu cầu hủy ở listener không capture tại đích</label>
  </fieldset>

  <section id="outer" aria-label="Lớp outer">
    <strong>outer</strong>
    <div id="inner">
      <strong>inner</strong><br>
      <button id="source" type="button">Phát phép thử tại source</button>
    </div>
  </section>

  <p id="status" role="status">Chưa chạy phép thử.</p>
  <p>Đường đi được chụp trong callback tại đích:</p>
  <output id="path"></output>
  <h2>Trace của lần gần nhất</h2>
  <pre id="trace" tabindex="0" aria-label="Trace lần gần nhất"></pre>
  <button id="clear" type="button">Xóa trace</button>
  <button id="dispose" type="button">Gỡ demo</button>

  <script type="module">
    const TYPE = "lesson:probe";
    const outer = document.querySelector("#outer");
    const inner = document.querySelector("#inner");
    const source = document.querySelector("#source");
    const bubbles = document.querySelector("#bubbles");
    const cancelable = document.querySelector("#cancelable");
    const veto = document.querySelector("#veto");
    const trace = document.querySelector("#trace");
    const path = document.querySelector("#path");
    const status = document.querySelector("#status");
    const clear = document.querySelector("#clear");
    const dispose = document.querySelector("#dispose");

    const removers = [];
    const rows = [];
    let disposed = false;

    function describe(value) {
      if (value === null) return "null";
      if (value === window) return "window";
      if (value === document) return "document";
      if (value instanceof Element) return value.id || value.localName;
      return "EventTarget";
    }

    function add(text) {
      rows.push(text);
      trace.textContent = rows.join("\n");
    }

    function listen(target, type, handler, capture = false) {
      target.addEventListener(type, handler, { capture });
      removers.push(() => {
        target.removeEventListener(type, handler, { capture });
      });
    }

    function resetTrace() {
      rows.length = 0;
      trace.textContent = "";
      path.textContent = "";
    }

    function attachTrace(target, label, capture, mayVeto = false) {
      listen(target, TYPE, (event) => {
        if (mayVeto && veto.checked) event.preventDefault();
        if (mayVeto) {
          path.textContent = event.composedPath().map(describe).join(" → ");
        }
        add(`${label} | phase=${event.eventPhase}` +
          ` | target=${describe(event.target)}` +
          ` | current=${describe(event.currentTarget)}` +
          ` | canceled=${event.defaultPrevented}`);
      }, capture);
    }

    attachTrace(outer, "outer capture", true);
    attachTrace(inner, "inner capture", true);
    attachTrace(source, "source capture", true);
    attachTrace(source, "source thường", false, true);
    attachTrace(inner, "inner bubble", false);
    attachTrace(outer, "outer bubble", false);

    listen(source, "click", () => {
      if (disposed) return;
      resetTrace();
      const event = new Event(TYPE, {
        bubbles: bubbles.checked,
        cancelable: cancelable.checked,
      });
      add(`BEFORE | target=${describe(event.target)}` +
        ` | phase=${event.eventPhase}`);
      const accepted = source.dispatchEvent(event);
      add(`AFTER | accepted=${accepted}` +
        ` | current=${describe(event.currentTarget)}` +
        ` | phase=${event.eventPhase}` +
        ` | canceled=${event.defaultPrevented}`);
      status.textContent = accepted
        ? "Lần phát không bị hủy. Không có hành động nghiệp vụ tự động."
        : "Lần phát bị hủy. Các listener khác vẫn đã được quan sát.";
    });

    listen(clear, "click", () => {
      resetTrace();
      status.textContent = "Đã xóa trace; listener vẫn đang hoạt động.";
    });

    listen(dispose, "click", () => {
      if (disposed) return;
      disposed = true;
      for (const remove of removers.splice(0)) remove();
      source.disabled = true;
      clear.disabled = true;
      dispose.disabled = true;
      for (const input of [bubbles, cancelable, veto]) input.disabled = true;
      add("DISPOSED | đã gỡ listener của demo");
      status.textContent = "Demo đã dừng. Tải lại trang nếu muốn thử lại.";
    });
  </script>
</body>
</html>
```

### Đọc kết quả ở cấu hình ban đầu

Trace có tám dòng, gồm dấu mốc trước/sau và sáu lần gọi listener:

```text
BEFORE | target=null | phase=0
outer capture | phase=1 | target=source | current=outer | canceled=false
inner capture | phase=1 | target=source | current=inner | canceled=false
source capture | phase=2 | target=source | current=source | canceled=false
source thường | phase=2 | target=source | current=source | canceled=false
inner bubble | phase=3 | target=source | current=inner | canceled=false
outer bubble | phase=3 | target=source | current=outer | canceled=false
AFTER | accepted=true | current=null | phase=0 | canceled=false
```

Trường `path` chụp danh sách tại thời điểm callback. Với đúng cây HTML trên, phần đầu là `source → inner → outer`, sau đó tới `body`, `html`, `document`, `window`. Nó không phải danh sách “những object có listener”; có object nằm trên đường đi nhưng không gắn listener trace. `composedPath()` được gọi trong lúc phân phối; mẫu không giữ object sự kiện rồi mới đọc đường đi sau khi lượt đó kết thúc.

Nút đích là control HTML thực, sử dụng được bằng bàn phím. Code không dựa vào tọa độ trỏ hoặc việc người dùng bấm đúng một pixel. Vùng trace không đặt `aria-live` để không đọc liên tục cả loạt dòng; dòng trạng thái ngắn có `role="status"` để báo kết quả.

### Bốn lần thử độc lập

Mỗi hàng bắt đầu bằng cách đặt đúng tùy chọn được ghi, không mang giả định của hàng trước sang hàng sau:

| Cấu hình | Kết quả cần nhìn thấy |
| --- | --- |
| Nổi bọt bật, cho phép hủy bật, yêu cầu hủy tắt | Sáu callback; `accepted=true` |
| Nổi bọt tắt, cho phép hủy bật, yêu cầu hủy tắt | Bốn callback: hai capture tổ tiên và hai tại đích; không có hai dòng bubble |
| Nổi bọt bật, cho phép hủy bật, yêu cầu hủy bật | Sáu callback; từ `source thường` trở đi `canceled=true`; `accepted=false` |
| Nổi bọt bật, cho phép hủy tắt, yêu cầu hủy bật | Sáu callback; `canceled=false` ở tất cả; `accepted=true` |

Hàng thứ ba cho thấy cờ hủy tồn tại qua những listener tiếp theo nhưng không làm chúng biến mất. Hàng thứ tư phân biệt **đã gọi phương thức** với **yêu cầu đã có hiệu lực**. Trong cả bốn lần, sau dispatch `current=null` và `phase=0`.

### Những quyết định làm demo dễ nghiệm thu

**Tên loại riêng.** `lesson:probe` tách đối tượng đang nghiên cứu khỏi click điều khiển. Một click kích hoạt hàm phát phép thử, nhưng hai lần phân phối là hai sự kiện khác nhau. Không đếm log của chúng như cùng một dòng sự kiện.

**Không có hành vi nghiệp vụ ngầm.** `accepted` chỉ được hiển thị. Thử hủy không xóa bài, đóng trang hay lưu dữ liệu. Người đọc có thể kiểm chứng hợp đồng sự kiện mà không cần hoàn tác tài nguyên.

**Snapshot bằng chuỗi.** Từng dòng được tạo trong callback từ giá trị lúc đó; mở trace muộn không thay đổi lịch sử đã ghi. Mỗi lượt mới xóa mảng cũ nên demo không tăng bộ nhớ vô hạn qua các lần bấm.

**Có điểm kết thúc.** Hàm hỗ trợ `listen()` lưu đúng object đích, loại, hàm và chế độ capture cho việc gỡ. Gỡ demo không xóa file, không làm mất nội dung HTML; nó kết thúc các hành vi mà demo sở hữu. Nếu nhúng mẫu vào một ứng dụng một trang, điểm tháo view cần gọi logic tương đương thay vì đợi người dùng bấm nút.

## 8. Sự kiện tự tạo không phải bằng chứng của thao tác người dùng

Các sự kiện trong ví dụ được tạo bằng constructor và phát bằng script, nên `isTrusted` là `false`. Thuộc tính này mô tả nguồn phát theo nền tảng; không nên diễn dịch nó thành “dữ liệu đúng” hay “người dùng có quyền”. Một số thao tác API cũng có thể khiến trình duyệt phát sự kiện, nên không đồng nhất mọi trường hợp `true` với một lần bấm tay trực tiếp. [MDN: isTrusted](https://developer.mozilla.org/en-US/docs/Web/API/Event/isTrusted)

Về thiết kế ứng dụng, hãy đặt việc xác nhận dữ liệu, quyền và điều kiện nghiệp vụ ở nơi xử lý hành động tương ứng. Bài chỉ dùng sự kiện tự tạo để học luồng callback. Phát một thông báo tên `lesson:saved` không tự lưu bài; phát một thông báo tên `lesson:loaded` không tự tải tài nguyên.

Tương tự, không dùng việc đổi tên sự kiện thành tên chuẩn để giả lập toàn bộ trải nghiệm của người dùng. Kiểm thử hàm bằng tín hiệu tự tạo và kiểm thử tương tác thực trong trình duyệt là hai mức khác nhau. Cả hai có ích nhưng trả lời câu hỏi khác nhau.

## Lỗi thường gặp và cách sửa

Đi từ các dữ kiện nhỏ, tránh sửa đồng thời nhiều tùy chọn. Bảng này dùng cây DOM thông thường và loại `lesson:probe` của demo:

| Biểu hiện / cách làm sai | Nguyên nhân / hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Không có dòng trace nào | Script chưa chạy, selector không có kết quả hoặc tên loại phát khác tên loại đăng ký | Dùng file HTML nguyên vẹn, kiểm tra Console và phần tử tồn tại; đối chiếu chính xác chuỗi `lesson:probe`, không thêm tiền tố `on` |
| Chỉ thấy callback tại đích rồi kết luận capture bị bỏ vì `bubbles: false` | Nhầm lượt nổi bọt với lượt capture; hoặc `outer` không thực sự là tổ tiên của đích | Kiểm tra cây DOM thực và đăng ký `capture: true` tại tổ tiên; với demo phải còn hai callback capture khi tắt nổi bọt |
| Có ít dòng hơn lần đầu | Đã gỡ demo, hoặc mã tích hợp gọi lệnh dừng truyền làm phép đo không còn cùng điều kiện | Tải bản HTML gốc cho một ca mới, kiểm tra trạng thái điều khiển và tách từng thay đổi; không dùng số dòng sau cleanup để kết luận về bubbles |
| Mỗi lần gắn view lại có thêm các dòng trùng | Các closure mới là các listener khác nhau và vẫn còn đăng ký | Lưu đúng hàm đã đăng ký cùng object, loại và capture; gọi cleanup của lần gắn cũ trước khi tạo lần mới, không dùng cờ toàn cục để che log |
| Gọi `preventDefault()` nhưng `accepted` vẫn là true | Sự kiện không cho hủy, hoặc listener thực hiện yêu cầu trong chế độ passive | Kiểm tra `cancelable` và options; thử riêng hai hàng có/không cho hủy trong bảng demo, không dùng lệnh dừng truyền thay cho yêu cầu hủy |
| Dùng boolean dispatch làm kết quả tải/lưu bài | Listener async mới chạy tới `await`; true chỉ nói không có cờ hủy hiệu lực tại lúc trả về | Caller `await` hàm nghiệp vụ có hợp đồng kết quả/lỗi riêng; chỉ phát thông báo sau khi hàm thành công |
| Xem `currentTarget` sau khi dispatch rồi thấy null | Đang đọc một trường của tiến trình đã kết thúc, không phải snapshot lịch sử | Chụp receiver và các trường cần dùng ngay trong callback; sau `await` dùng tham chiếu đã giữ, không đọc lại `event.currentTarget` |
| Bao `dispatchEvent()` bằng try/catch rồi coi mọi lỗi listener đã được gom | Lỗi do listener ném ra được báo riêng; phần async còn có đường reject riêng | Bắt và xử lý lỗi trong công việc/listener tương ứng; không gán ý nghĩa “mọi listener thành công” cho kết quả true |

Nếu cần ghi trace trong dự án thật, chỉ ghi các trường cần cho câu hỏi đang điều tra. Không đưa nội dung nhập, token hay dữ liệu cá nhân vào một log sự kiện tổng quát chỉ để xem thứ tự callback. Với bài này, các nhãn node và cờ boolean là đủ.

## Bài thực hành

Bốn bài độc lập và tăng dần từ dự đoán đến thiết kế. Bài 1–2 dùng một bản HTML gốc mới cho mỗi bài; bài 3–4 chỉ dùng dữ liệu giả lập và object mới, không kế thừa listener hoặc trạng thái từ bài trước.

### Bài 1. Bỏ nổi bọt nhưng giữ bắt giữ

**Đầu vào:** Trang mẫu nguyên vẹn, tắt “Nổi bọt”, bật “Cho phép hủy” và “Yêu cầu hủy”.

**Yêu cầu đầu ra:** Trước khi bấm, ghi tên và phase của từng callback `lesson:probe`, số dòng trace tổng cộng và boolean cuối. Sau đó chạy một lượt để đối chiếu. Giải thích vì sao hủy vẫn có hiệu lực dù không nổi bọt.

### Bài 2. Chuyển đích phát lên inner

**Đầu vào:** Bản HTML gốc mới, chỉ thay `source.dispatchEvent(event)` bằng `inner.dispatchEvent(event)`. Giữ nổi bọt và cho phép hủy bật, yêu cầu hủy tắt; nút `source` vẫn là điều khiển chạy phép thử.

**Yêu cầu đầu ra:** Ghi thứ tự và phase của các callback trace, giá trị `target` trong chúng, số dòng tổng cộng và trạng thái vùng path. Chỉ ra vị trí cần chuyển phép đo nếu muốn chụp đường đi của lượt mới; không thêm listener chỉ để làm số dòng giống bản cũ.

### Bài 3. Kết quả hoàn tất khác với thông báo

**Đầu vào:** Một hàm async giả lập `openLesson(id)` chỉ chấp nhận `"dom-intro"`, trả `{ id: "dom-intro", title: "DOM nhập môn" }`; mọi id khác reject với `Error("Không có bài")`. Không có mạng hay lưu trữ. Một listener của hub độc lập ghi `notify:<id>` khi nhận `lesson:opened`.

**Yêu cầu đầu ra:** Viết `runLesson(id)` chờ hàm nghiệp vụ, ghi `opened:<id>` rồi mới phát `CustomEvent` có detail tương ứng. Nếu lỗi, ghi `error:Không có bài` và không phát thông báo thành công. Trả về mảng trace; gỡ listener ở cả hai nhánh. Chạy hai ca độc lập với `"dom-intro"` và `"missing"`, ghi mảng mong đợi của từng ca. Không dùng boolean dispatch như dữ liệu mở bài.

### Bài 4. Thiết kế một phiên yêu cầu đóng có điểm kết thúc

**Đầu vào:** Một factory mới tạo `EventTarget` riêng, ban đầu `editing=true`, `closed=false`. Một listener không passive hủy yêu cầu `draft:before-close` khi đang chỉnh sửa. API công khai gồm `requestClose()`, `setEditing(value)`, `dispose()` và `snapshot()`.

**Yêu cầu đầu ra:** Yêu cầu đóng là đồng bộ và cancelable; chỉ đặt `closed=true` sau khi dispatch được chấp nhận. Khi đã đóng hoặc disposed, `requestClose()` trả false và không phát lượt mới. Cleanup lặp lại an toàn, gỡ đúng listener; `setEditing()` không đổi trạng thái sau cleanup. Với một phiên mới: yêu cầu khi dirty → false/chưa đóng; đặt editing=false rồi yêu cầu → true/đã đóng; yêu cầu lần nữa → false; dispose hai lần không lỗi. Với phiên mới khác, dispose trước rồi yêu cầu → false/chưa đóng. Viết mã và giải thích vì sao `preventDefault()` không phải thao tác hoàn tác biến.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

### Bài 1

Thứ tự là `outer capture` phase 1, `inner capture` phase 1, `source capture` phase 2, `source thường` phase 2. Có bốn callback cộng BEFORE/AFTER, tổng sáu dòng. Callback cuối đặt cờ hủy nên AFTER báo `accepted=false`, `canceled=true`, `current=null`, `phase=0`. Không cần nổi bọt để listener tại đích yêu cầu hủy; chỉ hai callback bubble của tổ tiên bị bỏ.

### Bài 2

Thứ tự là `outer capture` phase 1, `inner capture` phase 2, `inner bubble` phase 2, `outer bubble` phase 3; nhãn “bubble” ở demo chỉ là tên đăng ký, không buộc phase tại đích thành 3. Bốn callback cùng thấy `target=inner`; cộng hai dấu mốc là sáu dòng, `accepted=true`. Listener của `source` không chạy vì source là con, không nằm trên đường đi từ inner lên tổ tiên. Vùng path rỗng vì reset đã xóa nó và điểm chụp cũ chỉ nằm trong `source thường`. Chuyển phép gán `path.textContent = event.composedPath().map(describe).join(" → ")` sang một callback trace đang chạy tại inner; đây là sửa vị trí đo, không phải sửa thuật toán đường đi.

### Bài 3

Mã dưới có một hub và một listener mới cho mỗi lần chạy. Hàm nghiệp vụ giữ trách nhiệm trả dữ liệu/lỗi; thông báo chỉ phục vụ các bên phụ trợ sau thành công:

```js
async function openLesson(id) {
  if (id !== "dom-intro") throw new Error("Không có bài");
  return { id, title: "DOM nhập môn" };
}

async function runLesson(id) {
  const hub = new EventTarget();
  const trace = [];
  function onOpened(event) {
    trace.push(`notify:${event.detail.id}`);
  }
  hub.addEventListener("lesson:opened", onOpened);
  try {
    const lesson = await openLesson(id);
    trace.push(`opened:${lesson.id}`);
    hub.dispatchEvent(new CustomEvent("lesson:opened", {
      detail: Object.freeze(lesson),
    }));
  } catch (error) {
    trace.push(`error:${error.message}`);
  } finally {
    hub.removeEventListener("lesson:opened", onOpened);
  }
  return trace;
}

async function checkOpenCases() {
  console.log(await runLesson("dom-intro"));
  console.log(await runLesson("missing"));
}
checkOpenCases().catch(console.error);
```

Đầu ra lần lượt là `["opened:dom-intro", "notify:dom-intro"]` và `["error:Không có bài"]`. Caller lấy dữ liệu từ Promise của `openLesson`; nhánh lỗi không phát `lesson:opened`. `finally` xử lý điểm kết thúc đăng ký ở cả hai nhánh. Đây không phải bộ gom lỗi của các listener tùy ý: listener mẫu chỉ ghi mảng; nếu thêm tác vụ async vào listener thì chính tác vụ đó vẫn phải có xử lý lỗi riêng.

### Bài 4

Ví dụ giữ hub riêng trong closure; chỉ API đã nêu được phép chuyển trạng thái:

```js
function createCloseSession() {
  const hub = new EventTarget();
  let editing = true;
  let closed = false;
  let disposed = false;

  function keepDraftOpen(event) {
    if (editing) event.preventDefault();
  }
  hub.addEventListener("draft:before-close", keepDraftOpen, { passive: false });

  return {
    requestClose() {
      if (disposed || closed) return false;
      const accepted = hub.dispatchEvent(new Event("draft:before-close", {
        cancelable: true,
      }));
      if (!accepted) return false;
      closed = true;
      return true;
    },
    setEditing(value) {
      if (!disposed && !closed) editing = Boolean(value);
    },
    dispose() {
      if (disposed) return;
      disposed = true;
      hub.removeEventListener("draft:before-close", keepDraftOpen);
    },
    snapshot() {
      return { editing, closed, disposed };
    },
  };
}

const first = createCloseSession();
console.log(first.requestClose(), first.snapshot().closed); // false false
first.setEditing(false);
console.log(first.requestClose(), first.snapshot().closed); // true true
console.log(first.requestClose()); // false
first.dispose();
first.dispose();

const second = createCloseSession();
second.dispose();
console.log(second.requestClose(), second.snapshot().closed); // false false
```

`closed=true` nằm sau bước kiểm tra chấp nhận. Vì thế không cần “hoàn tác” khi bị hủy; cờ hủy chỉ làm caller bỏ bước chuyển trạng thái. Điều kiện đầu phương thức ngăn phát thêm sau đóng/cleanup, còn `dispose()` không tự đổi nghiệp vụ từ chưa đóng thành đã đóng. Nếu quyết định cần mạng hoặc `await`, thay hợp đồng yêu cầu bằng một hàm async, không kéo dài biểu quyết đồng bộ này.

</details>

## Câu hỏi tự kiểm tra

1. Tạo `new Event("lesson:probe")` có tự gọi listener không? Nơi đăng ký listener và object Event khác nhau ở đâu?
2. Vì sao một listener đăng ký với capture vẫn có thể thấy `eventPhase === 2`?
3. Một EventTarget độc lập có tự có tổ tiên khi gán thuộc tính JavaScript tên `parent` không? Vì sao?
4. `preventDefault()` và `stopImmediatePropagation()` khác nhau thế nào đối với những listener tiếp theo?
5. Sau khi dispatch trả về true, có thể kết luận mọi listener đã thành công và mọi Promise đã hoàn tất không?
6. Vì sao `isTrusted` không thay thế xác nhận dữ liệu/quyền nghiệp vụ, và vì sao cần snapshot thay vì lưu Event làm lịch sử callback?

<details>
<summary>Đáp án gợi ý cho 6 câu tự kiểm tra</summary>

1. Không. Constructor chỉ tạo object chứa loại và tùy chọn của một lần phát; EventTarget giữ đăng ký và là nơi gọi dispatch. Chưa có dispatch thì chưa có quá trình gọi listener.
2. Vì capture là cách đăng ký để chọn lượt xét; khi listener nằm trên chính đích, phase là AT_TARGET. Hai nhóm tại đích không trở thành hai đích khác nhau.
3. Không. Thuộc tính tự đặt không tham gia thuật toán lấy cha của nền tảng. EventTarget độc lập không được nối vào một cây phân phối chỉ bằng phép gán object.
4. Yêu cầu hủy hiệu lực đặt cờ hủy nhưng không tự chặn listener khác; stopImmediatePropagation ngăn listener tiếp theo và việc truyền tiếp theo quy tắc phân phối, nhưng không tự đặt cờ hủy. Chọn đúng hợp đồng thay vì dùng hai thao tác thay thế nhau.
5. Không. True không phải báo cáo thành công; listener có thể khởi động công việc chưa xong hoặc có lỗi được báo riêng. Dùng Promise của hàm nghiệp vụ khi caller cần chờ dữ liệu/kết quả.
6. `isTrusted` mô tả nguồn phát theo nền tảng, không đánh giá dữ liệu hay quyền. Event còn chứa trường thay đổi theo lượt xử lý như currentTarget/phase; chụp giá trị cần thiết ngay trong callback mới giữ đúng điều đã quan sát.

</details>

## Checklist trước khi xuất bản

- [ ] Tên loại được phát và được đăng ký khớp chính xác; không nhầm click điều khiển với lesson:probe.
- [ ] Xác định đúng object nhận dispatch và quan hệ cây DOM, không suy từ tên biến.
- [ ] Cấu hình ban đầu cho sáu callback trace, tổng tám dòng gồm BEFORE/AFTER.
- [ ] Tắt bubbles vẫn còn hai capture tổ tiên và hai callback tại đích; không còn bubble tổ tiên.
- [ ] Hai nhóm listener tại source đều báo phase 2; ngoài phân phối phase trở về 0.
- [ ] Ghi snapshot và composedPath trong callback; không đọc currentTarget muộn làm lịch sử.
- [ ] Thử riêng cancelable có/không và yêu cầu hủy có/không; boolean trả về khớp cờ hủy hiệu lực.
- [ ] Không dùng boolean dispatch hoặc isTrusted như xác nhận tải/lưu/quyền nghiệp vụ.
- [ ] Công việc async có Promise và nhánh lỗi riêng; không đợi dispatch chờ phần sau await.
- [ ] Gỡ demo thu hồi đúng listener đã gắn và vô hiệu hóa điều khiển; không còn trace mới sau cleanup.
- [ ] Trace chỉ chứa nhãn và cờ cần thiết, không ghi dữ liệu cá nhân; nút thật dùng được bằng bàn phím.

## 9. Mô hình cần giữ lại

Khi gặp một đoạn xử lý sự kiện chưa hiểu, viết bốn dòng trước khi sửa code:

```text
Loại:       tên chuỗi nào được phát và đăng ký?
Đích:       object nào nhận dispatch hoặc được nền tảng chọn làm đích?
Đường đi:   đích độc lập hay thuộc cây; listener nằm ở đâu, chế độ nào?
Hợp đồng:   chỉ thông báo, cho phép hủy đồng bộ, hay cần một kết quả async riêng?
```

Sau đó chụp `type`, `target`, `currentTarget`, `eventPhase` trong callback và so sánh với dự đoán. Cách này biến hiện tượng “bấm một lần mà nhiều nơi chạy” thành một luồng có thể giải thích và kiểm thử, không cần đoán từ thứ tự các hàm trong file nguồn.

## Tài liệu tham khảo

- [WHATWG DOM Standard: EventTarget](https://dom.spec.whatwg.org/#interface-eventtarget): hợp đồng chuẩn và giới hạn cây của các EventTarget do tác giả tạo; xem thêm mục phân phối sự kiện trong cùng chuẩn.
- [MDN: EventTarget](https://developer.mozilla.org/en-US/docs/Web/API/EventTarget): các đối tượng dùng mô hình và phương thức đăng ký/phân phối cơ sở.
- [MDN: Event()](https://developer.mozilla.org/en-US/docs/Web/API/Event/Event): cách tạo sự kiện, ý nghĩa và giá trị mặc định của các tùy chọn.
- [MDN: eventPhase](https://developer.mozilla.org/en-US/docs/Web/API/Event/eventPhase): giá trị phase để đối chiếu trace của cây mẫu.
- [MDN: target](https://developer.mozilla.org/en-US/docs/Web/API/Event/target) và [MDN: currentTarget](https://developer.mozilla.org/en-US/docs/Web/API/Event/currentTarget): phân biệt đích được trình bày với nơi đăng ký listener đang chạy.
- [MDN: dispatchEvent()](https://developer.mozilla.org/en-US/docs/Web/API/EventTarget/dispatchEvent): tính đồng bộ, kết quả trả về và cách exception của listener được báo.
- [MDN: preventDefault()](https://developer.mozilla.org/en-US/docs/Web/API/Event/preventDefault): điều kiện yêu cầu hủy có hiệu lực; không nhầm với dừng truyền.
- [MDN: CustomEvent()](https://developer.mozilla.org/en-US/docs/Web/API/CustomEvent/CustomEvent): truyền dữ kiện ứng dụng qua `detail` khi cần.
- [MDN: isTrusted](https://developer.mozilla.org/en-US/docs/Web/API/Event/isTrusted): đọc đúng nguồn phát, không dùng như xác nhận nghiệp vụ.
