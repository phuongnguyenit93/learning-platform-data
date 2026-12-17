# Tùy chọn capture, once, passive và signal

> **Trọng tâm bài học:** Chọn và kiểm chứng bốn tùy chọn của `addEventListener()` theo đúng trách nhiệm của từng đăng ký. **Nguyên tắc cốt lõi:** Capture chọn lượt gọi, once giới hạn lần được gọi, passive giới hạn yêu cầu hủy và signal gắn quyền nhận sự kiện với một vòng đời; không tùy chọn nào tự quản lý thành công nghiệp vụ hay mọi công việc đến muộn.

## Mục tiêu học tập

- Dự đoán lượt capture và tại đích từ cây DOM, không nhầm capture với cờ bubbles.
- Xác định đăng ký trùng bằng type, callback và capture; thay chính sách bằng gỡ rồi thêm.
- Kiểm chứng once theo lần callback được gọi, kể cả dữ liệu bị lọc hoặc công việc chưa thành công.
- Phân biệt cancelable của Event với passive của listener và đọc đúng defaultPrevented.
- Thiết kế controller theo chủ sở hữu để đóng, mở lại hoặc kết thúc các view độc lập.
- Kiểm tra cleanup bao phủ cả đăng ký lẫn timer và quyền cập nhật sau khi view kết thúc.

Một listener không chỉ được xác định bởi đoạn mã sẽ chạy. Khi đăng ký, bạn còn phải quyết định nó tham gia lượt phân phối nào, tồn tại tới lúc nào, có được yêu cầu hủy hành vi mặc định hay không và ai chịu trách nhiệm gỡ nó.

Giả sử một bảng xem trước bài học có các nút thử sự kiện. Mở bảng hai lần không được tạo hai bộ listener. Đóng bảng phải dừng quyền nhận tương tác của phiên cũ. Một lần thử đầu tiên chỉ được ghi nhận một lần, nhưng không được nhầm việc đó với “tác vụ bất đồng bộ đã thành công”. Bốn tùy chọn của `addEventListener()` giúp diễn tả những quyết định khác nhau này; không tùy chọn nào thay thế cả ba tùy chọn còn lại.

Bài này dùng cây DOM thông thường và các sự kiện học tập do mã tạo ra. Bạn cần biết function, object, tham chiếu hàm, sự kiện nổi bọt và thao tác DOM cơ bản. Ví dụ không gửi mạng, không ghi dữ liệu người dùng và không phụ thuộc thư viện.

## 1. Đọc options như bốn hợp đồng độc lập

Dạng object thể hiện rõ ý định hơn một chuỗi đối số boolean:

```js
const target = new EventTarget();
const controller = new AbortController();

function onProbe(event) {
  console.log(event.type);
}

target.addEventListener("lesson:probe", onProbe, {
  capture: false,
  once: true,
  passive: true,
  signal: controller.signal,
});

// Phiên sở hữu không còn cần đăng ký này.
controller.abort();
```

Trong ví dụ, cả `once` lẫn `signal` có thể kết thúc cùng một đăng ký. Nếu abort trước lần gọi đầu, callback không được chạy. Nếu callback đã được gọi, listener một lần đã hết vai trò; abort sau đó không “gọi bù” hay thực hiện lại công việc.

| Tùy chọn | Câu hỏi thiết kế | Khi không truyền |
| --- | --- | --- |
| `capture` | Chọn nhóm capture hay nhóm không capture? | `false` |
| `once` | Đăng ký có tự gỡ khi được gọi lần đầu? | `false` |
| `passive` | Listener có cam kết không yêu cầu hủy hành vi mặc định? | Có quy tắc theo loại sự kiện và đích; không giả định luôn `false` |
| `signal` | Đăng ký thuộc vòng đời hủy nào? | Không gắn với một signal |

Đối số thứ ba dạng boolean chỉ thể hiện `capture`:

```js
const target = new EventTarget();
function report() {}

target.addEventListener("lesson:probe", report, true);
// Cùng ý nghĩa chọn capture với { capture: true },
// không có nghĩa once: true hoặc passive: true.
target.removeEventListener("lesson:probe", report, true);
```

Khi phải truyền nhiều lựa chọn, dùng object để người đọc không phải đoán. Các tùy chọn được đọc lúc gọi phương thức; sửa object options sau đó không phải một API cập nhật listener. Cú pháp và các lựa chọn được mô tả trong [MDN: addEventListener()](https://developer.mozilla.org/en-US/docs/Web/API/EventTarget/addEventListener).

### Nhìn một đăng ký từ lúc thêm đến lúc kết thúc

Sơ đồ mô tả một đăng ký, không phải toàn bộ thuật toán phân phối qua Shadow DOM. Nhánh trùng giữ options cũ; nhánh thêm mới mới đi tới những lần gọi sau đó.

```mermaid
flowchart TD
    A["Chọn target, type, callback và options"] --> B{"Signal đã aborted?"}
    B -->|Có| C["Không thêm đăng ký"]
    B -->|Không hoặc không truyền signal| D{"Trùng type, callback và capture?"}
    D -->|Có| E["Giữ đăng ký và options đang có"]
    D -->|Không| F["Lưu đăng ký mới"]
    F --> G["Lượt dispatch chọn nhóm capture phù hợp"]
    G --> H["Nếu once: gỡ đăng ký trước callback"]
    H --> I["Gọi callback; passive giới hạn yêu cầu hủy"]
    F --> J["Chủ sở hữu remove hoặc abort"]
    J --> K["Ngăn lần gọi sau; tự dọn công việc đã tạo"]
```

Chỉ listener đủ điều kiện được gọi mới đi tới bước tiêu thụ once. Nếu đăng ký đã bị abort trước lượt của nó, callback không chạy; nếu callback đã bắt đầu, abort không cắt ngang câu lệnh của hàm.

## 2. capture chọn lượt tham gia, không đổi đích của sự kiện

Với một cây thông thường có `outer` bao `button`, một sự kiện có `bubbles: true` phát ở button có thể đi qua:

1. Listener capture tại tổ tiên, từ phía ngoài vào.
2. Listener capture tại đích.
3. Listener không capture tại đích.
4. Listener không capture tại tổ tiên, từ phía gần ra ngoài.

Tại đích, cả hai nhóm cùng thấy `eventPhase === Event.AT_TARGET`, tức giá trị `2`. Chọn capture không buộc mọi lần gọi đều có phase `1`. Sự kiện không nổi bọt vẫn có thể đi qua capture của tổ tiên và hai nhóm ở đích; nó chỉ không có lượt bubble tại tổ tiên. Đối chiếu các phase trong [MDN: eventPhase](https://developer.mozilla.org/en-US/docs/Web/API/Event/eventPhase).

Một cách đặt trách nhiệm hợp lý cho bảng xem trước:

- Bộ quan sát ở khung ngoài dùng capture nếu cần ghi nhận trước bộ xử lý bên trong.
- Nút bên trong xử lý thao tác của chính nó.
- Bộ xử lý ủy quyền ở khung có thể dùng nhóm không capture để tìm nút phù hợp sau khi sự kiện đi từ đích lên.

Đây là lựa chọn thứ tự, không phải một cơ chế ưu tiên tuyệt đối. Mã khác có thể dừng lan truyền trước khi lượt của bạn được gọi. Capture cũng không biến một event thành cancelable và không làm event nổi bọt.

Khi ghi log, chụp giá trị ngay trong callback. `target` trả lời sự kiện phát tại đâu theo góc nhìn hiện tại; `currentTarget` trả lời callback đang được gọi tại object đăng ký nào. Không suy `currentTarget` từ tên biến options, cũng không đợi một `await` rồi mới đọc nó để mô tả lịch sử.

## 3. Danh tính đăng ký: capture khác với once, passive và signal

Trên cùng một EventTarget, bộ ba `type`, chính object callback và giá trị `capture` dùng để phân biệt một đăng ký đã có. Truyền lại cùng bộ ba không cập nhật cấu hình cũ. Muốn thay chính sách, gỡ đúng đăng ký rồi thêm lại. Thuật toán thêm, gỡ và gọi listener nằm trong [WHATWG DOM: EventTarget](https://dom.spec.whatwg.org/#interface-eventtarget).

Ví dụ độc lập dưới đây chỉ dùng một EventTarget, không có tổ tiên:

```js
const target = new EventTarget();
let calls = 0;
function count() {
  calls += 1;
}

target.addEventListener("lesson:tick", count, { once: false });
target.addEventListener("lesson:tick", count, { once: true });

// Lần đăng ký thứ hai không đổi lần đầu thành listener một lần.
target.dispatchEvent(new Event("lesson:tick"));
target.dispatchEvent(new Event("lesson:tick"));
console.log(calls); // 2

target.removeEventListener("lesson:tick", count);
```

Tạo lại một arrow function có cùng phần thân là tạo object khác. Khi đó có thể tích lũy nhiều đăng ký thật, chứ không được chống lặp nhờ nội dung giống nhau.

### Đổi options phải là một thao tác có chủ đích

```js
const target = new EventTarget();
const options = { capture: false, once: false };
let calls = 0;
function onTick() {
  calls += 1;
}

target.addEventListener("lesson:tick", onTick, options);
options.once = true; // Không cập nhật listener đã thêm.

target.dispatchEvent(new Event("lesson:tick"));
target.dispatchEvent(new Event("lesson:tick"));
console.log(calls); // 2

target.removeEventListener("lesson:tick", onTick, { capture: false });
target.addEventListener("lesson:tick", onTick, {
  capture: false,
  once: true,
});

target.dispatchEvent(new Event("lesson:tick"));
target.dispatchEvent(new Event("lesson:tick"));
console.log(calls); // 3
```

Sau khi gỡ rồi thêm, vị trí trong thứ tự đăng ký của nhóm listener cũng có thể thay đổi. Vì thế, “đổi options” không nên là một thao tác âm thầm chạy trong mỗi callback.

Khi gỡ bằng `removeEventListener()`, phải giữ đúng callback, loại và capture; không cần dùng lại cùng object options, và `once` hay `passive` không phải khóa đối chiếu của việc gỡ. Nếu đã đăng ký cả hai giá trị capture thì phải gỡ cả hai. Xem [MDN: removeEventListener()](https://developer.mozilla.org/en-US/docs/Web/API/EventTarget/removeEventListener).

## 4. once là một lần được gọi, không phải một lần thành công

`once: true` thích hợp với một thông báo thật sự chỉ cần nhận một lần cho mỗi đăng ký. Nó không phải cơ chế chống trùng nghiệp vụ và không xác nhận thao tác đã thành công.

Trong bảng xem trước, một listener có thể ghi “đã nhận lần thử đầu”. Việc này độc lập với listener khác xử lý mọi lần thử. Nếu lần thử đầu bị hủy bởi một listener khác, hoặc callback đầu tiên không có dữ liệu phù hợp, đăng ký một lần vẫn có thể đã bị tiêu thụ.

### Lọc bên trong callback có thể tiêu thụ cơ hội duy nhất

```js
const target = new EventTarget();
let accepted = 0;

target.addEventListener("lesson:item", (event) => {
  if (event.detail.kind !== "chapter") return;
  accepted += 1;
}, { once: true });

target.dispatchEvent(new CustomEvent("lesson:item", {
  detail: { kind: "note" },
}));
target.dispatchEvent(new CustomEvent("lesson:item", {
  detail: { kind: "chapter" },
}));
console.log(accepted); // 0: lần gọi với note đã dùng đăng ký once.
```

Nếu yêu cầu là “nhận một chương hợp lệ đầu tiên”, tự gỡ sau khi vượt điều kiện:

```js
const target = new EventTarget();
let accepted = 0;

function acceptFirstChapter(event) {
  if (event.detail.kind !== "chapter") return;
  target.removeEventListener("lesson:item", acceptFirstChapter);
  accepted += 1;
}

target.addEventListener("lesson:item", acceptFirstChapter);
target.dispatchEvent(new CustomEvent("lesson:item", {
  detail: { kind: "note" },
}));
target.dispatchEvent(new CustomEvent("lesson:item", {
  detail: { kind: "chapter" },
}));
console.log(accepted); // 1
```

Đây là quyết định từ hợp đồng dữ liệu của ví dụ. Nếu view có thể kết thúc trước khi chương phù hợp xuất hiện, vẫn phải có đường gỡ khi view đóng, chẳng hạn cùng một signal của phiên.

Theo thuật toán phân phối, listener `once` được gỡ trước khi gọi callback. Vì vậy, một lần phát lồng nhau dùng Event mới không gọi lại chính đăng ký một lần đó. Tuy nhiên, callback có thể tự đăng ký một listener mới; nền tảng không cấm điều đó. Xem [WHATWG DOM: inner invoke](https://dom.spec.whatwg.org/#concept-event-listener-inner-invoke).

### Không giao việc retry cho once

Giả sử callback bắt đầu một thao tác lưu bất đồng bộ. Listener không đợi promise thành công rồi mới được tính là “đã chạy”; `once` không tự đăng ký lại khi promise reject. Với nút lưu của ứng dụng, một trạng thái `saving`, xử lý lỗi và quyền thử lại thường rõ ràng hơn. Cũng cần bắt lỗi của công việc async và kiểm tra phiên còn sống trước khi nhận kết quả. Đó là logic ứng dụng, không được tự sinh ra từ một option.

## 5. passive là cam kết về preventDefault, không phải chạy nền

Một listener passive không được dùng `preventDefault()` để hủy hành vi mặc định. Khi cần quan sát một thao tác mà không can thiệp hành vi đó, `passive: true` diễn tả ý định phù hợp. Nó không trì hoãn callback, không chuyển JavaScript sang worker, không giới hạn số lần gọi và không tự làm thuật toán nặng trở nên rẻ.

Nếu một tương tác riêng thật sự cần hủy, đăng ký listener liên quan với `passive: false`, kiểm tra `event.cancelable` và quyết định hủy đồng bộ trong callback. Không hủy cuộn hay phím toàn trang chỉ để thử options. Giới hạn của phương thức hủy được mô tả trong [MDN: preventDefault()](https://developer.mozilla.org/en-US/docs/Web/API/Event/preventDefault).

Có hai điều kiện khác nhau cần giữ trong đầu:

- `event.cancelable` mô tả khả năng hủy của **event**.
- `passive` mô tả quyền yêu cầu hủy của **listener đang chạy**.

Vì vậy, thấy `cancelable === true` không đủ kết luận một listener passive có thể hủy. Một listener khác không passive vẫn có thể hủy cùng event. `defaultPrevented` là trạng thái tích lũy của event, không tự cho biết callback nào đã đặt nó. Đọc thuộc tính này theo [MDN: defaultPrevented](https://developer.mozilla.org/en-US/docs/Web/API/Event/defaultPrevented).

### Thử bằng sự kiện riêng, không làm mất khả năng cuộn trang

Dùng một sự kiện học tập có `cancelable: true`, có hai listener, cùng gọi một đoạn mã kiểm tra. Đăng ký thứ nhất passive và thứ hai không passive:

```js
const target = new EventTarget();
const trace = [];

function passiveObserver(event) {
  event.preventDefault();
  trace.push(`passive: ${event.defaultPrevented}`);
}
function activeHandler(event) {
  event.preventDefault();
  trace.push(`active: ${event.defaultPrevented}`);
}

target.addEventListener("lesson:cancel", passiveObserver, { passive: true });
target.addEventListener("lesson:cancel", activeHandler, { passive: false });

const event = new Event("lesson:cancel", { cancelable: true });
const accepted = target.dispatchEvent(event);
console.log(trace); // Trong trình duyệt: ["passive: false", "active: true"]
console.log(accepted, event.defaultPrevented); // false, true

target.removeEventListener("lesson:cancel", passiveObserver);
target.removeEventListener("lesson:cancel", activeHandler);
```

Đoạn thử chỉ xác nhận cờ hủy trong một lượt dispatch do script tạo ra. Nó không tạo thao tác cuộn thật, không đo độ mượt, cũng không chứng minh tốc độ xử lý đầu vào. Trình duyệt có thể ghi cảnh báo khi listener passive gọi `preventDefault()`; đó là lỗi cố ý để nhìn thấy ranh giới, không phải mẫu mã nên giữ trong sản phẩm.

### Không dựa vào giá trị mặc định một cách mù quáng

Quy tắc mặc định hiện hành có trường hợp đặc biệt cho `touchstart`, `touchmove`, `wheel`, `mousewheel` trên các đích mức tài liệu như Window, Document, documentElement và body. Nếu mã phụ thuộc vào việc có hoặc không hủy, ghi rõ lựa chọn thay vì suy từ “đã bỏ trống đối số”. Đối chiếu [WHATWG DOM: default passive value](https://dom.spec.whatwg.org/#default-passive-value) và kiểm tra các trình duyệt mục tiêu.

Với listener chỉ đọc dữ liệu, còn phải giảm công việc: không đo layout nhiều lần xen kẽ ghi DOM, tránh xử lý toàn bộ danh sách trong mỗi event, và chỉ cập nhật phần giao diện thực sự cần thay đổi. `passive: true` không miễn trách nhiệm này.

## 6. signal gom đăng ký theo chủ sở hữu

`AbortController` tạo ra một signal để chuyển yêu cầu hủy cho các API biết cách nhận nó. Khi dùng signal trong đăng ký listener, phiên sở hữu có thể gỡ cả nhóm mà không giữ một lệnh remove riêng cho từng cặp đích và callback.

Một controller có thể phục vụ nhiều target nếu chúng thật sự cùng vòng đời. Ngược lại, hai khung có thể đóng độc lập không nên dùng chung một controller chỉ vì cùng được tạo ở một chỗ.

```js
const first = new EventTarget();
const second = new EventTarget();
const session = new AbortController();
let calls = 0;

function count() {
  calls += 1;
}

first.addEventListener("lesson:probe", count, { signal: session.signal });
second.addEventListener("lesson:probe", count, { signal: session.signal });
first.dispatchEvent(new Event("lesson:probe"));
second.dispatchEvent(new Event("lesson:probe"));
console.log(calls); // 2

session.abort();
first.dispatchEvent(new Event("lesson:probe"));
second.dispatchEvent(new Event("lesson:probe"));
console.log(calls); // Vẫn 2.
```

Một signal đã aborted không được reset. Thêm listener với signal đã hủy không tạo ra đăng ký có thể chạy; muốn mở một phiên mới, tạo controller mới. Đây là lý do biến `controller` cần được hiểu là controller của **một phiên**, không phải một công tắc bật/tắt tái sử dụng vô hạn. Xem hợp đồng signal trong [MDN: AbortSignal](https://developer.mozilla.org/en-US/docs/Web/API/AbortSignal).

### Abort không ngắt giữa callback đang chạy

Nếu một callback đang thực hiện mã đồng bộ và gọi `abort()`, câu lệnh kế tiếp của chính callback đó vẫn chạy. Việc gỡ listener ngăn các lần gọi tiếp theo; nó không phải lệnh ngắt JavaScript ngay giữa hàm. Nếu có listener khác cùng signal chưa tới lượt trong lượt phân phối đó, đăng ký của nó đã bị gỡ thì không còn được gọi.

Nếu callback đã tạo timer, promise hoặc tác vụ khác, truyền signal vào listener không tự kết nối signal với mọi tác vụ đó. API có hỗ trợ signal thì phải nhận signal riêng; công việc tự tạo cần một đường cleanup và kiểm tra quyền ghi kết quả. Chức năng abort của controller được mô tả trong [MDN: AbortController.abort()](https://developer.mozilla.org/en-US/docs/Web/API/AbortController/abort).

### Không thể gắn hồi tố signal bằng một lần add trùng

Một view đã có listener đăng ký không signal, sau đó gọi lại `addEventListener()` cùng type/callback/capture với signal mới, không có nghĩa listener cũ đã được chuyển sang quyền sở hữu mới. Không dùng một lần add trùng để thay options. Gỡ đăng ký cũ, rồi tạo đăng ký mới với vòng đời đúng ngay từ đầu.

Với đoạn mã đang có cả nơi dùng remove thủ công lẫn nơi dùng abort, hãy tìm ai là chủ sở hữu thật. Việc gọi remove cho một đăng ký không abort cả controller, không hủy mọi đăng ký khác và không tự kết thúc yêu cầu Fetch cùng dùng signal đó.

## 7. Ví dụ hoàn chỉnh: phòng thử options có phiên mở và đóng

Tạo file `options-lab.html` với toàn bộ nội dung sau rồi mở trong trình duyệt hiện đại có hỗ trợ `signal` trong `addEventListener()`. Ví dụ dùng script thường, không import hay gọi mạng. Trong môi trường triển khai, kiểm tra khả năng của các trình duyệt cần hỗ trợ; không chỉ kiểm tra có constructor AbortController rồi suy ra mọi API đều hỗ trợ option signal.

### Dữ kiện của phòng thử

- `outer` chứa một `button` tên `source`.
- Bấm “Phát lần thử” tạo một **CustomEvent riêng**, loại `lesson:probe`, phát tại source, có `bubbles: true` và `cancelable: true`.
- Click dùng để điều khiển và `lesson:probe` là hai lượt sự kiện khác nhau. Chỉ loại sau được ghi vào trace.
- Khung đăng ký hai observer ở outer, một capture và một không capture; ở source có một observer passive, một callback xử lý và một callback `once`.
- Toàn bộ listener của một phiên dùng cùng signal. Các nút mở, đóng và phát thuộc bộ điều khiển bên ngoài phiên để vẫn kiểm tra được khi phiên đã đóng.
- Nhật ký chỉ giữ lượt thử gần nhất, không tăng vô hạn qua các lần bấm.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Phòng thử options của listener</title>
  <style>
    body { font: 1rem/1.6 system-ui, sans-serif; max-width: 60rem;
      margin: 2rem auto; padding: 0 1rem; }
    button, input { font: inherit; }
    button { margin: .25rem; padding: .45rem .7rem; }
    fieldset { margin: 1rem 0; }
    label { display: block; margin: .4rem 0; }
    #outer { border: 2px solid #345; padding: 1rem; margin: 1rem 0; }
    pre { white-space: pre-wrap; overflow-wrap: anywhere;
      background: #eef3f7; padding: 1rem; min-height: 8rem; }
  </style>
</head>
<body>
  <h1>capture, once, passive và signal</h1>
  <p>Đóng phiên không xóa nội dung; mở lại tạo một phiên listener mới.</p>
  <div>
    <button type="button" id="open">Mở phiên</button>
    <button type="button" id="close">Đóng phiên</button>
    <button type="button" id="destroy">Gỡ cả phòng thử</button>
  </div>
  <p id="status" role="status">Chưa mở phiên.</p>
  <fieldset>
    <legend>Cấu hình chỉ được lấy khi mở phiên</legend>
    <label><input id="handlerPassive" type="checkbox">
      Đăng ký callback xử lý ở source với passive: true</label>
  </fieldset>
  <fieldset>
    <legend>Đầu vào cho lần thử tiếp theo</legend>
    <label><input id="requestCancel" type="checkbox" checked>
      Callback xử lý thử gọi preventDefault()</label>
    <label><input id="abortInside" type="checkbox">
      Callback xử lý abort phiên trước lượt once</label>
  </fieldset>
  <div id="outer">
    Vùng ngoài
    <button type="button" id="source">Phát lần thử</button>
  </div>
  <h2>Nhật ký lượt gần nhất</h2>
  <pre id="trace">Chưa có lần thử.</pre>
  <script>
    "use strict";
    const openButton = document.querySelector("#open");
    const closeButton = document.querySelector("#close");
    const destroyButton = document.querySelector("#destroy");
    const source = document.querySelector("#source");
    const outer = document.querySelector("#outer");
    const status = document.querySelector("#status");
    const trace = document.querySelector("#trace");
    const handlerPassive = document.querySelector("#handlerPassive");
    const requestCancel = document.querySelector("#requestCancel");
    const abortInside = document.querySelector("#abortInside");

    const controls = new AbortController();
    const type = "lesson:probe";
    let active = null;
    let sessionNumber = 0;
    let destroyed = false;
    let lines = [];

    function log(text) {
      lines.push(text);
    }

    function describe(label, event) {
      log(`${label}: phase=${event.eventPhase}, ` +
        `canceled=${event.defaultPrevented}`);
    }

    function closeSession() {
      const session = active;
      if (!session) return;
      // Bỏ quyền sở hữu trước khi gửi tín hiệu hủy.
      active = null;
      session.controller.abort();
      status.textContent = `Đã đóng phiên ${session.number}.`;
    }

    function openSession() {
      if (destroyed || active) return;
      const session = {
        controller: new AbortController(),
        number: ++sessionNumber,
        passive: handlerPassive.checked,
      };
      const signal = session.controller.signal;
      active = session;

      outer.addEventListener(type, (event) => {
        describe("outer capture", event);
      }, { capture: true, signal });

      source.addEventListener(type, (event) => {
        // Chỉ quan sát, không cố hủy để trace không có cảnh báo thừa.
        describe("source observer passive", event);
      }, { passive: true, signal });

      source.addEventListener(type, (event) => {
        describe("source handler trước", event);
        if (event.detail.requestCancel) {
          event.preventDefault();
          log(`sau preventDefault: ${event.defaultPrevented}`);
        }
        if (event.detail.abortInside) {
          closeSession();
          log("abort trong handler; câu lệnh sau abort vẫn chạy");
        }
        describe("source handler sau", event);
      }, { passive: session.passive, signal });

      source.addEventListener(type, (event) => {
        describe("source once", event);
      }, { once: true, signal });

      outer.addEventListener(type, (event) => {
        describe("outer không capture", event);
      }, { capture: false, signal });

      status.textContent = `Đang mở phiên ${session.number}; ` +
        `handler passive=${session.passive}.`;
    }

    function emitProbe() {
      if (destroyed) return;
      lines = [];
      const number = active ? active.number : "không có";
      log(`Phiên tại lúc phát: ${number}`);
      const event = new CustomEvent(type, {
        bubbles: true,
        cancelable: true,
        detail: {
          requestCancel: requestCancel.checked,
          abortInside: abortInside.checked,
        },
      });
      const accepted = source.dispatchEvent(event);
      log(`dispatch trả ${accepted}; defaultPrevented=${event.defaultPrevented}`);
      // Đây là bộ điều khiển phòng thử, không phải tác vụ của phiên cũ.
      trace.textContent = lines.join("\n");
    }

    function destroyLab() {
      if (destroyed) return;
      closeSession();
      destroyed = true;
      controls.abort();
      for (const button of [openButton, closeButton, destroyButton, source]) {
        button.disabled = true;
      }
      for (const input of [handlerPassive, requestCancel, abortInside]) {
        input.disabled = true;
      }
      status.textContent = "Đã gỡ phòng thử. Tải lại trang để thử lại.";
    }

    openButton.addEventListener("click", openSession, {
      signal: controls.signal,
    });
    closeButton.addEventListener("click", closeSession, {
      signal: controls.signal,
    });
    source.addEventListener("click", emitProbe, {
      signal: controls.signal,
    });
    destroyButton.addEventListener("click", destroyLab, {
      signal: controls.signal,
    });
  </script>
</body>
</html>
```

### Đầu ra dùng để nghiệm thu

Mỗi hàng bắt đầu bằng một lần tải trang mới, trừ hàng ghi rõ hành động nối tiếp. Không cần xem số đăng ký nội bộ mới đọc được kết quả.

| Đầu vào / thao tác | Kết quả phải quan sát được |
| --- | --- |
| Chưa mở phiên, bấm phát | Chỉ hai dòng của bộ điều khiển; dispatch true và defaultPrevented false |
| Mở phiên với cấu hình gốc, phát lần đầu | Đúng trace chín dòng ở dưới; source once xuất hiện, dispatch false |
| Nối tiếp hàng trước, bấm Mở rồi phát lần hai | Vẫn phiên 1; không tạo thêm bộ listener, không còn source once |
| Đổi handler passive khi phiên còn mở rồi phát | Cấu hình đã chụp không đổi; phải đóng và mở lại mới dùng lựa chọn mới |
| Đóng phiên hai lần, sau đó mở lại và phát | Đóng lặp an toàn; phiên mới có đăng ký once mới |
| Gỡ cả phòng thử rồi kiểm tra giao diện | Các nút và ô chọn vô hiệu hóa; bộ điều khiển đã abort, muốn thử lại phải tải lại |

Nhánh passive và nhánh abort trong callback được thử riêng ở cuối ví dụ. Các kiểm tra này xác nhận hợp đồng của demo, không dùng CustomEvent để chứng minh hiệu năng cuộn hoặc hành vi tương tác gốc của trình duyệt.

### Lần thử đầu với cấu hình gốc

Bấm mở rồi phát. Callback xử lý không passive, đầu vào yêu cầu hủy bật, không abort trong callback. Các dòng chính theo thứ tự:

```text
Phiên tại lúc phát: 1
outer capture: phase=1, canceled=false
source observer passive: phase=2, canceled=false
source handler trước: phase=2, canceled=false
sau preventDefault: true
source handler sau: phase=2, canceled=true
source once: phase=2, canceled=true
outer không capture: phase=3, canceled=true
dispatch trả false; defaultPrevented=true
```

Một observer passive chạy trước không làm event trở thành “không thể hủy bởi mọi listener”. Callback xử lý sau đó vẫn đặt cờ hủy. Event này không có thao tác nghiệp vụ mặc định do ví dụ cài đặt, nên kết quả chỉ được hiển thị; boolean `false` không có nghĩa một bản ghi đã bị xóa hoặc một yêu cầu mạng đã thất bại.

Bấm phát lần hai trong cùng phiên: dòng `source once` không còn, các dòng khác vẫn xuất hiện. Tắt yêu cầu hủy rồi phát lần khác: một Event mới được tạo nên `defaultPrevented` bắt đầu lại từ `false`; không kế thừa cờ hủy của lần trước.

### Ba quyết định làm ví dụ có thể kiểm chứng

**Phân tách vòng đời bộ điều khiển và phiên.** `controls` giữ các nút mở/đóng/phát; `session.controller` chỉ giữ listener của phép thử. Nếu dùng chung một signal rồi abort phiên, nút mở cũng bị gỡ và phòng thử không mở lại được. Tách hai chủ sở hữu giải quyết đúng yêu cầu này.

**Chụp cấu hình tại thời điểm mở.** `session.passive` được đọc một lần. Đổi checkbox trong khi mở không âm thầm thay listener. Người học phải đóng và mở lại để thay cấu hình, từ đó quan sát ranh giới “options là dữ liệu đầu vào lúc đăng ký”. Hai checkbox của lần phát được đọc khi tạo CustomEvent, nên chúng là một hợp đồng khác.

**Không tích lũy nhiều phiên.** `openSession()` thoát sớm khi đã có `active`. Khi đóng, biến `active` được xóa trước abort. Mở lại tạo controller mới; cờ once cũng thuộc đăng ký mới, không phải một cờ vĩnh viễn của button.

### Hai nhánh biên cần thử riêng

**Nhánh passive:** Tải lại hoặc đóng phiên, bật `handler passive`, giữ yêu cầu hủy bật rồi mở lại. Listener xử lý vẫn chạy, nhưng lời gọi preventDefault của nó không đặt cờ. Dòng observer, handler, once và outer đều có thể xuất hiện; `dispatch` trả `true` nếu không listener nào khác hủy. Có thể có cảnh báo trong console. Đây là lời gọi sai có chủ đích để học giới hạn, không phải khuyến nghị để lại mã gây cảnh báo.

**Nhánh abort ngay trong callback:** Với một phiên mới, tắt handler passive, bật abort trong handler và phát lần đầu. Capture, observer và chính handler đã vào hàm vẫn ghi log. Lời gọi `closeSession()` gỡ `source once` và listener ngoài không capture trước khi tới lượt chúng, nên hai dòng đó không xuất hiện. Handler vẫn ghi được câu “sau abort” của nó. Đây là ví dụ trực tiếp cho việc gỡ listener không ngắt callback đang chạy.

Sau nhánh abort, phát lại vẫn hoạt động ở cấp bộ điều khiển, nhưng không có callback `lesson:probe` của phiên cũ. Trace chỉ có hai dòng: `Phiên tại lúc phát: không có` và `dispatch trả true; defaultPrevented=false`. Mở lại tạo một phiên mới và khôi phục các listener, bao gồm một đăng ký once mới.

## 8. Kết hợp signal với tác vụ đến muộn

Phòng thử ở trên chỉ làm việc đồng bộ. Trong một ứng dụng có Fetch, thời gian chờ hoặc xử lý nặng, việc dọn đăng ký chưa đủ để tuyên bố mọi công việc đã dừng.

Giả sử một view cần lên lịch hiển thị một ghi chú sau tương tác. Bản nhỏ dưới đây tạo phần tử riêng trên body và trả hàm cleanup. Nó không dùng `once`; mỗi lần bấm thay công việc đang chờ trước đó. Timer được gỡ thủ công, đồng thời callback kiểm tra trạng thái đã kết thúc:

```js
function mountDelayedNote() {
  const root = document.createElement("section");
  const button = document.createElement("button");
  const output = document.createElement("p");
  button.type = "button";
  button.textContent = "Hiện ghi chú sau một khoảng nghỉ";
  output.textContent = "Chưa có ghi chú.";
  root.append(button, output);
  document.body.append(root);

  const controller = new AbortController();
  let disposed = false;
  let timer = null;

  button.addEventListener("click", () => {
    if (timer !== null) clearTimeout(timer);
    timer = setTimeout(() => {
      timer = null;
      if (disposed) return;
      output.textContent = "Đã nhận thao tác của phiên còn sống.";
    }, 500);
  }, { signal: controller.signal });

  return function dispose() {
    if (disposed) return;
    disposed = true;
    controller.abort();
    if (timer !== null) {
      clearTimeout(timer);
      timer = null;
    }
    root.remove();
  };
}

const disposeNote = mountDelayedNote();
// Chủ sở hữu view gọi disposeNote() khi tháo view.
// Gọi lần nữa phải an toàn, không tạo lại listener hoặc timer.
```

`500` là khoảng nghỉ được yêu cầu, không phải cam kết callback chạy chính xác sau 500 ms. Quan trọng hơn, timer không nằm trong hợp đồng tự gỡ listener của signal. Nếu đổi sang một API không thể hủy vật lý, phải ngăn kết quả cũ công bố vào view mới bằng token phiên hoặc kiểm tra quyền sở hữu tương đương.

Đừng dùng once để ngăn mọi lần bấm tiếp theo rồi quên cung cấp retry khi tác vụ lỗi. Cũng đừng xem `abort()` là hoàn tác nghiệp vụ đã xong: gỡ listener không xóa dữ liệu đã lưu hoặc thu hồi phản hồi đã hiển thị trước đó.

## 9. Chọn options theo yêu cầu, không theo thói quen

| Yêu cầu của một thành phần | Lựa chọn để cân nhắc | Điều còn phải tự thiết kế |
| --- | --- | --- |
| Quan sát sớm một sự kiện ở vùng con | `capture: true` trên vùng sở hữu | Phạm vi, lọc đích, quan hệ với mã dừng truyền |
| Nhận đúng một thông báo bất kể dữ liệu của lần gọi đó | `once: true` | Điều gì xảy ra nếu thông báo không hợp lệ hoặc tác vụ thất bại |
| Chỉ quan sát thao tác, không xin hủy mặc định | `passive: true` | Chi phí callback và cách giảm cập nhật giao diện |
| Phải hủy một hành vi mặc định trong tương tác riêng | `passive: false`, gọi hủy đồng bộ khi thích hợp | `cancelable`, trợ năng và trải nghiệm bàn phím/chuột |
| Gỡ một nhóm handler khi view kết thúc | Một controller cho đúng vòng đời | Timer, observer, tác vụ async và quyền nhận kết quả |
| Mở lại một view đã đóng | Controller và đăng ký mới | Chống mount trùng, trạng thái nghiệp vụ được giữ hay đặt lại |

Không có cấu hình “cứ bật cả bốn là tốt”. `once: true` có thể làm nút mất tương tác sau một lần lỗi; capture ở mọi nơi làm thứ tự khó theo dõi; passive không phù hợp mã cần hủy; signal dùng chung sai phạm vi làm một view đóng kéo theo view khác ngừng hoạt động.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Truyền true rồi chờ callback tự chạy một lần | Boolean ở đối số ba chỉ chọn capture; callback tiếp tục nhận những lần phát sau | Dùng object có once true khi yêu cầu thật sự là một lần được gọi |
| Add lại cùng callback với once hoặc passive mới nhưng hành vi không đổi | Cùng type/callback/capture bị chống trùng, không cập nhật options cũ | Remove đăng ký cũ với đúng capture rồi thêm cấu hình mới; kiểm tra thứ tự mới |
| Gỡ bằng arrow mới hoặc sai capture mà callback vẫn chạy | Tham chiếu hoặc giá trị capture không khớp đăng ký | Giữ đúng callback và capture; nếu có cả hai capture thì gỡ riêng từng đăng ký |
| Lọc dữ liệu trong once rồi bỏ lỡ dữ liệu phù hợp sau đó | Lần callback với dữ liệu không hợp lệ đã tiêu thụ đăng ký | Dùng listener thường và tự gỡ sau điều kiện đạt; vẫn cleanup khi view đóng |
| cancelable true nhưng preventDefault trong passive không đặt cờ | Khả năng hủy của Event không cấp quyền hủy cho listener passive | Đăng ký không passive khi thật sự cần hủy; so sánh defaultPrevented trước/sau tại đúng callback |
| Đóng rồi mở lại với signal cũ nhưng không có phản ứng | Signal đã aborted không trở lại trạng thái hoạt động | Tạo controller mới cho phiên mới; không coi controller là công tắc reset được |
| Đóng một khung làm khung độc lập khác ngừng nhận sự kiện | Hai chủ sở hữu bị gom nhầm vào một quyền hủy | Một controller cho một vòng đời; chỉ chia sẻ khi yêu cầu thật sự là cùng kết thúc |
| Abort listener rồi timer cũ vẫn ghi vào node đã tách | Signal ở addEventListener chỉ quản lý đăng ký, không thu hồi mọi công việc của callback | Clear timer trong cleanup, đặt disposed trước thu hồi và kiểm tra quyền ghi ở callback muộn |

## Bài thực hành

Năm bài độc lập, đi từ đọc lượt gọi tới thiết kế quyền sở hữu và công việc phụ. Dùng một lần tải trang hoặc fixture mới cho từng bài; các thay đổi không được tự mang sang bài tiếp theo. Ghi dự đoán và kết quả đầu ra, không chỉ ghi “đã chạy”.

### Bài 1. Một option không sửa option khác

**Đầu vào:** Cây `outer > button`, loại `lesson:test`. Outer có hai callback khác nhau ghi nhãn `C` với capture true và `N` với capture false. Button không có listener, sự kiện có `bubbles: false`; không ai dừng truyền.

**Yêu cầu đầu ra:** Ghi trace và eventPhase của lần phát đầu. Sau đó gỡ đúng callback C với capture true, đăng ký lại chính callback đó với capture false, giữ nguyên callback N và cờ bubbles. Ghi trace lần hai và giải thích vì sao thay lựa chọn đăng ký không sửa cờ Event.

### Bài 2. Một lần hợp lệ hay một lần được gọi

**Đầu vào:** Một EventTarget mới, bộ đếm accepted bằng 0. Hợp đồng detail luôn là object có kind bằng `note` hoặc `chapter`. Dùng callback once có bộ lọc trong mục 4, lần lượt phát note, chapter, chapter.

**Yêu cầu đầu ra:** Dự đoán accepted của bản once. Viết hàm gắn mới trả cleanup, nhận đúng chapter đầu tiên, tự gỡ sau khi nhận và cũng gỡ được khi view đóng trước mọi chapter. Với fixture mới, chứng minh hai nhánh: chuỗi note–chapter–chapter cho accepted bằng 1; đóng sau note rồi phát chapter vẫn bằng 0. Cleanup gọi hai lần không lỗi.

### Bài 3. Cờ hủy có nguồn gốc

**Đầu vào:** Phòng thử mục 7, một phiên mới cho từng ca, abort trong handler luôn tắt. Ba ca lần lượt là: không yêu cầu hủy và handler không passive; có yêu cầu hủy và handler không passive; có yêu cầu hủy và handler passive.

**Yêu cầu đầu ra:** Lập bảng `dispatch trả`, `defaultPrevented` và sự xuất hiện của source once cho ba lần phát đầu. Sau đó, trong một bản riêng của ca hai, đổi duy nhất `cancelable` của CustomEvent thành false; ghi kết quả mới. Không dùng lời cảnh báo console làm kết quả duy nhất và không suy dữ liệu này thành số đo hiệu năng cuộn.

### Bài 4. Hai view độc lập

**Đầu vào:** Hai EventTarget A và B mới, mỗi bên có bộ đếm bằng 0 và được phép đóng độc lập. Callback chỉ tăng bộ đếm của chính target. Chọn type `lesson:tick`.

**Yêu cầu đầu ra:** Thiết kế controller và hàm mở/đóng chống mở trùng. Phát một lần ở mỗi bên; đóng A; phát tiếp ở cả hai; mở lại A; phát tiếp ở cả hai. Giữ các bộ đếm qua lần mở lại: các cặp kết quả phải là (1,1), (1,2), (2,3). Đóng A hai lần vẫn an toàn. Chỉ ra kết quả sai nếu dùng chung controller, và vì sao tạo lại A với signal đã aborted không sửa được lỗi.

### Bài 5. Dọn cả công việc phụ

**Đầu vào:** Bản `mountDelayedNote()` mục 8 trong trang mới hoặc bộ lập lịch mô phỏng. Khoảng chờ yêu cầu là 500 ms, mỗi lần bấm thay timer trước đó.

**Yêu cầu đầu ra:** Kiểm chứng độc lập ba ca: bấm hai lần trước khi timer chạy chỉ còn một công việc chờ; bấm rồi cleanup trước callback không có ghi chú đến muộn; cleanup hai lần không lỗi và root không còn trên body. Với bộ giả lập có thể giữ callback đã hủy, thử gọi callback đó sau cleanup: tham chiếu output cũ phải giữ văn bản cũ. Chỉ rõ điểm router/chủ sở hữu view gọi cleanup; không cần đợi đúng 500 ms trong trình duyệt thật để tuyên bố kiểm tra logic.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

### Bài 1

Lần đầu chỉ có `C` với phase 1 vì outer là tổ tiên và event không bubble. Sau khi chuyển C sang capture false, outer có hai đăng ký không capture nhưng không đăng ký capture; lần hai không có dòng nào. Cờ bubbles vẫn false. Gỡ phải dùng capture true của đăng ký cũ; chỉ thêm lại với false mà quên gỡ sẽ giữ C cũ và tạo thêm một đăng ký khác.

### Bài 2

Bản once cho accepted bằng 0: note đã gọi callback, nên đăng ký bị tiêu thụ dù nhánh lọc trả về sớm. Một cách gắn đúng, chỉ dùng cho hợp đồng dữ liệu của đề:

```js
function mountFirstChapter(target, accept) {
  const controller = new AbortController();
  let disposed = false;

  function dispose() {
    if (disposed) return;
    disposed = true;
    controller.abort();
  }

  function onItem(event) {
    if (disposed || event.detail.kind !== "chapter") return;
    dispose(); // Thu hồi trước khi gọi mã bên ngoài có thể phát lồng.
    accept(event.detail);
  }

  target.addEventListener("lesson:item", onItem, {
    signal: controller.signal,
  });
  return dispose;
}
```

Với `accept = () => { accepted += 1; }`, note không tiêu thụ đăng ký; chapter đầu gỡ trước khi tăng đếm; chapter thứ hai không gọi lại. Trên fixture mới, cleanup sau note gỡ đăng ký nên chapter sau đó không đổi bộ đếm. Không dùng once ở đây vì điều kiện là dữ liệu phù hợp, không phải lần được gọi đầu tiên.

### Bài 3

| Ca độc lập | dispatch trả | defaultPrevented | source once ở lần đầu |
| --- | --- | --- | --- |
| Không yêu cầu hủy, không passive | true | false | Có |
| Yêu cầu hủy, không passive | false | true | Có |
| Yêu cầu hủy, passive | true | false | Có |
| Yêu cầu hủy, không passive, cancelable false | true | false | Có |

Observer passive của demo không tự gọi hủy và không làm mất quyền hủy của handler khác. Lệnh hủy không dừng đường truyền nên once vẫn được gọi. Với cancelable false, handler không passive cũng không đặt được cờ hủy. Cả bốn ca dùng Event mới và phiên mới để tránh lẫn trạng thái once.

### Bài 4

Mỗi view giữ controller riêng; mở lại phải tạo controller mới. Ví dụ chủ động giữ bộ đếm bên ngoài phiên:

```js
function createCounterView(target) {
  let controller = null;
  let count = 0;
  return {
    open() {
      if (controller !== null) return;
      controller = new AbortController();
      target.addEventListener("lesson:tick", () => {
        count += 1;
      }, { signal: controller.signal });
    },
    close() {
      if (controller === null) return;
      const old = controller;
      controller = null;
      old.abort();
    },
    read() {
      return count;
    },
  };
}
```

A và B đều mở trước lượt đầu. Cặp số đúng là (1,1), (1,2), (2,3); gọi mở thêm khi đang mở không nhân đôi callback. Nếu dùng chung controller, đóng A cũng gỡ B, nên lượt hai cho (1,1), sai yêu cầu B còn hoạt động. Signal cũ đã aborted không được reset; thêm với nó không tạo đăng ký hoạt động.

### Bài 5

Ở ca bấm hai lần, lần sau clear timer trước và tạo timer mới, nên chỉ còn một timer trong hàng đợi của ứng dụng. Khi timer hợp lệ chạy, nó tự đặt tham chiếu về null và ghi một lần.

Ở ca cleanup sớm, thứ tự là disposed true, abort listener, clear timer, gỡ root. Đây là hai lớp bảo vệ khác nhau: clear ngăn công việc còn chờ, còn disposed chặn ghi nếu callback cũ vẫn được gọi trong bộ thử có kiểm soát. Chỉ nhìn root biến mất chưa chứng minh không có ghi vào node đã tách; bộ thử giữ output cũ để so sánh textContent trước/sau callback muộn. Lần cleanup hai thoát sớm, không tạo lại gì.

Trong router, hàm kết thúc view đã mount phải gọi disposeNote trước khi bỏ quyền sở hữu view. Hủy listener riêng không hủy timer đã tạo; mã cần cả hai thao tác và không dùng độ trễ thực của trình duyệt làm đồng hồ bảo đảm.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao sửa object options sau add không phải một cách cập nhật đăng ký? Những giá trị nào phân biệt đăng ký trùng trên một target?
2. Listener capture ở chính target báo phase nào? Capture có buộc sự kiện phải bubble không?
3. Callback once bắt đầu tác vụ bất đồng bộ rồi tác vụ thất bại. Nền tảng có tự thêm lại listener để retry không? Vì sao?
4. Nếu defaultPrevented đã true khi một listener passive bắt đầu chạy, có thể kết luận listener passive ấy vừa hủy sự kiện không?
5. Abort trong callback có ngăn câu lệnh tiếp theo của chính callback không? Listener cùng signal chưa tới lượt có còn được gọi không?
6. Vì sao hai view độc lập cần tách controller, và vì sao gỡ listener chưa chứng minh mọi công việc do view tạo ra đã kết thúc?

<details>
<summary>Đáp án gợi ý cho 6 câu tự kiểm tra</summary>

1. Options được đọc lúc đăng ký, không được theo dõi như object trạng thái sống. Trên cùng target, type, chính callback và capture phân biệt đăng ký; add trùng không đổi once/passive/signal. Cần gỡ đúng rồi thêm, đồng thời xem lại thứ tự mới.
2. Cả nhóm capture và không capture tại đích đều báo AT_TARGET, tức 2, trong cây thường của bài. Capture là lựa chọn đăng ký; bubbles là cờ Event. Event không bubble vẫn có thể đi qua capture của tổ tiên.
3. Không. Once được gỡ trước lần gọi callback, không chờ promise xác nhận thành công. Retry cần trạng thái và đường thao tác do ứng dụng thiết kế, thay vì trông chờ đăng ký cũ quay lại.
4. Không. Cờ hủy là trạng thái tích lũy của event; listener không passive trước đó có thể đã đặt cờ. Passive không xóa cờ hủy đã có, nhưng không được dùng preventDefault để đặt cờ từ false thành true.
5. Câu lệnh sau abort vẫn chạy vì JavaScript đồng bộ không bị ngắt giữa hàm. Những đăng ký cùng signal đã bị gỡ trước lượt gọi của chúng không được gọi tiếp, kể cả khi thuật toán đang xử lý lượt dispatch đó.
6. Controller là quyền thu hồi của một vòng đời; dùng chung sẽ làm đóng một view kéo theo view kia. Timer, observer và công việc async không tự gắn với signal của addEventListener; cần tự dọn và chặn kết quả không còn chủ sở hữu.

</details>

## Checklist trước khi xuất bản

- [ ] Mỗi đăng ký ghi rõ target, type, callback, capture và chủ sở hữu.
- [ ] Dự đoán capture/tại đích/bubble bằng cây thực, không suy từ tên biến hoặc vị trí CSS.
- [ ] Kiểm tra add trùng không được dùng để thay once, passive hoặc signal.
- [ ] Khi đổi chính sách, remove khớp callback và capture trước khi thêm lại.
- [ ] Yêu cầu “lần hợp lệ đầu” không bị nhầm thành once; có đường đóng trước khi nhận dữ liệu.
- [ ] Mã cần hủy chỉ dùng listener không passive và event cancelable; quyết định hủy đồng bộ.
- [ ] Ca passive đọc cả dispatch và defaultPrevented, không chỉ dựa vào cảnh báo console.
- [ ] Đóng phiên giữ các điều khiển cần dùng để mở lại; controller mới được tạo cho phiên mới.
- [ ] Mở và đóng lặp không tích lũy listener; hai view độc lập không dùng chung quyền hủy.
- [ ] Cleanup thu hồi cả timer và quyền ghi kết quả; thử callback cũ không làm đổi output.
- [ ] Các nút thật dùng được bằng bàn phím và không hủy cuộn/phím toàn trang chỉ để thử options.
- [ ] Ghi rõ phần đã kiểm thử bằng mô phỏng, và kiểm tra riêng khả năng signal/passive ở trình duyệt cần hỗ trợ.

## 10. Ghi nhớ khi đưa vào mã thật

Options là hợp đồng của **một đăng ký**, không phải trạng thái toàn cục của loại sự kiện. Capture chọn lượt gọi; once giới hạn lần được gọi; passive giới hạn yêu cầu hủy; signal gắn đăng ký với chủ sở hữu có thể kết thúc.

Khi đọc một đoạn mã khó đoán, hãy viết ra đích, loại, object callback, capture và vòng đời trước. Sau đó kiểm tra liệu once có thật sự phù hợp với điều kiện thành công, passive có khớp mã hủy và cleanup có bao phủ việc được callback tạo thêm hay chưa. Nếu cần đổi chính sách, làm rõ việc gỡ rồi thêm và kiểm tra thứ tự mới. Mã dễ bảo trì không chỉ có listener chạy được; nó còn có một lý do rõ ràng để listener ngừng chạy.

## Tài liệu tham khảo

- [WHATWG DOM: EventTarget](https://dom.spec.whatwg.org/#interface-eventtarget): thuật toán thêm/gỡ và cách phân biệt đăng ký; [inner invoke](https://dom.spec.whatwg.org/#concept-event-listener-inner-invoke) xác định lúc tiêu thụ once.
- [MDN: addEventListener()](https://developer.mozilla.org/en-US/docs/Web/API/EventTarget/addEventListener): cú pháp boolean/object và ý nghĩa các lựa chọn; tra phần tương thích của option cần triển khai.
- [MDN: removeEventListener()](https://developer.mozilla.org/en-US/docs/Web/API/EventTarget/removeEventListener): đối chiếu callback và capture khi gỡ thủ công.
- [MDN: eventPhase](https://developer.mozilla.org/en-US/docs/Web/API/Event/eventPhase): tra các giá trị capture, tại đích, bubble khi đọc trace.
- [MDN: preventDefault()](https://developer.mozilla.org/en-US/docs/Web/API/Event/preventDefault): điều kiện hủy và giới hạn trong listener passive.
- [MDN: defaultPrevented](https://developer.mozilla.org/en-US/docs/Web/API/Event/defaultPrevented): diễn giải đúng cờ hủy của một event.
- [MDN: AbortSignal](https://developer.mozilla.org/en-US/docs/Web/API/AbortSignal): trạng thái aborted và tính chất dùng một chiều của signal.
- [MDN: AbortController.abort()](https://developer.mozilla.org/en-US/docs/Web/API/AbortController/abort): gửi yêu cầu hủy, không suy thành lệnh hoàn tác mọi tác vụ ứng dụng.
