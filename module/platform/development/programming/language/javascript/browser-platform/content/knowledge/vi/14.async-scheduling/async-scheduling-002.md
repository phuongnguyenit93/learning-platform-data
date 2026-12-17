# Thứ tự Promise callback, queueMicrotask và timer

> **Trọng tâm bài học:** Dự đoán thứ tự callback bằng thời điểm nó thực sự được xếp hàng và các phụ thuộc của Promise, không bằng một bảng ưu tiên theo tên API. **Nguyên tắc cốt lõi:** Tách mã chạy ngay, microtask và timer, rồi quản lý riêng quyền ghi của từng lượt để kết quả cũ không làm hỏng giao diện mới.

## Mục tiêu học tập

- Tách phần chạy ngay của một biểu thức khỏi callback được hẹn.
- Dự đoán thứ tự các nhãn do một đoạn mã hữu hạn tạo ra.
- Phân biệt đăng ký nhiều reaction trên một Promise với nối nhiều mắt xích.
- Giải thích việc resolve một Promise đang pending ảnh hưởng đến vị trí reaction.
- Chọn Promise, `queueMicrotask()` hoặc timer theo hợp đồng của tác vụ.
- Kiểm tra ứng dụng mà không suy diễn một trace thành cam kết về paint hoặc thời gian chính xác.

## 1. Bối cảnh và phạm vi

Một màn hình JavaScript có thể lấy dữ liệu đã có trong bộ nhớ, trả một Promise và hẹn một timer trong cùng một lần xử lý. Lỗi thường xuất hiện khi người viết coi cả ba việc là “chạy sau” rồi giả định chúng có cùng thứ tự. Bài này tập trung vào cách đọc **thời điểm callback đủ điều kiện được xếp hàng**, thay vì học thuộc một danh sách ưu tiên theo tên API.

Bạn cần biết hàm, closure, mảng, Promise cơ bản và thao tác DOM bằng `textContent`.

Phạm vi thực hành là một trang HTML ngoại tuyến, một Window và các API gốc không bị thay thế. Không có mạng, lưu trữ, thư viện, công việc nặng, vòng lặp tự hẹn vô hạn, hộp thoại đồng bộ hoặc thay đổi sang một tài liệu khác. Đây không phải mô hình lịch của Node.js; không đưa `process.nextTick()`, `setImmediate()` hay các pha của một runtime khác vào bảng dự đoán trình duyệt.

Trong bài, “trace” là dãy nhãn mà chính mã của ta ghi lại. Nó không chứa mọi job nội bộ, mọi task của trình duyệt hoặc mọi hoạt động render.

## 2. Một cách đọc có thể làm bằng giấy

### 2.1. Ba câu hỏi thay cho một chữ “ưu tiên”

Khi nhìn một lệnh, hãy hỏi theo thứ tự:

1. **Phần nào đang được gọi ngay?** Ví dụ: đánh giá đối số của `then()`, gọi một hàm để lấy callback hoặc chạy executor của `new Promise()`.
2. **Có công việc nào được đưa vào hàng đợi lúc này chưa?** Một reaction trên Promise pending chưa có lý do để chạy chỉ vì đã được đăng ký.
3. **Sau này, điều gì làm công việc đó được xếp hàng?** Có thể là fulfillment của Promise tiền nhiệm hoặc việc một timer tới bước có thể gọi handler.

Trong mô hình trình duyệt, Promise jobs được HTML ghép vào cơ chế microtask. `queueMicrotask()` cũng thêm callback vào microtask queue. Checkpoint xử lý các phần tử theo thứ tự lấy ra khỏi hàng, bao gồm công việc mới được thêm trong lúc checkpoint đang chạy. Đây là quan hệ tích hợp của HTML với ECMAScript, không phải một cuộc thi “Promise luôn thắng queueMicrotask”. [HTML: microtask checkpoint và Promise host hook](https://html.spec.whatwg.org/multipage/webappapis.html#perform-a-microtask-checkpoint)

### 2.2. Sổ ghi nhỏ

Khi trace một ví dụ, dùng ba vùng:

| Vùng ghi | Nội dung |
| --- | --- |
| Đang chạy | Các lệnh đồng bộ của lời gọi hiện tại |
| Microtask đã xếp | Chỉ callback/job thực sự đã được thêm, theo thời điểm thêm |
| Việc chưa chạy | Timer và các điều kiện còn chờ; không giả vờ chúng đã chạy |

Mỗi khi một callback ghi nhãn, thêm nhãn vào đầu ra. Nếu callback đăng ký thêm công việc, cập nhật sổ **tại điểm đó**, không đặt trước cả chuỗi vào hàng từ đầu.

Để suy luận gọn, các ví dụ đầu đều bắt đầu từ một lời gọi đồng bộ thông thường, không tự spin event loop và không bị thay đổi mã giữa chừng. Chỉ theo dõi nhãn do đoạn mã đưa ra. Những microtask khác của trang có thể xen vào lịch nhưng không tự thay đổi các phụ thuộc giữa các nhãn riêng của ví dụ.

Đừng biến cách ghi giấy này thành một bộ giả lập toàn bộ trình duyệt. Nó giúp giải thích chương trình cụ thể; không cung cấp renderer, input dispatch hay chính sách chọn task source.

### 2.3. Sơ đồ quyết định khi ghi sổ

Sơ đồ dùng cho từng lệnh của ví dụ hữu hạn, không phải bản vẽ toàn bộ event loop. Nhánh pending nhấn mạnh rằng “đã đăng ký” và “đã xếp job” là hai mốc khác nhau.

```mermaid
flowchart TD
  A["Đọc lệnh tiếp theo"] --> B{"Có lời gọi để tính đối số hoặc executor?"}
  B -->|"Có"| C["Ghi tác dụng đồng bộ trước"]
  B -->|"Không"| D{"Loại công việc được hẹn?"}
  C --> D
  D -->|"queueMicrotask"| E["Thêm callback vào cuối hàng microtask"]
  D -->|"then"| F{"Promise tiền nhiệm đã settled?"}
  F -->|"Chưa"| G["Lưu reaction và chờ tiền nhiệm"]
  G --> H["Settlement làm reaction đủ điều kiện"]
  H --> I["Xếp Promise reaction job"]
  F -->|"Rồi"| I
  D -->|"Timer"| J["Giữ điều kiện timer và ID riêng"]
  E --> K["Tiếp tục phần đồng bộ đang chạy"]
  I --> K
  J --> K
  K --> L["Khi xử lý callback, cập nhật sổ tại điểm hẹn mới"]
  L --> M{"Callback còn sở hữu lượt?"}
  M -->|"Không"| N["Bỏ tác dụng phụ của lượt cũ"]
  M -->|"Có"| O["Ghi nhãn và kiểm tra điều kiện hoàn tất"]
```

## 3. Gọi ngay không đồng nghĩa với callback chạy ngay

### 3.1. Executor chạy trong lúc tạo Promise

Chạy đoạn sau trong một lời gọi thông thường trên trang thử độc lập:

```javascript
const labels = [];
const mark = (label) => labels.push(label);

mark("S");
const ready = new Promise((resolve) => {
  mark("X");
  resolve("đã có");
});
ready.then(() => mark("P"));
queueMicrotask(() => mark("Q"));
mark("E");

setTimeout(() => {
  mark("T");
  console.log(labels.join(" → "));
}, 0);
```

Dãy nhãn dự kiến của chính ví dụ là:

```text
S → X → E → P → Q → T
```

`X` không chứng minh executor là một microtask. Nó xuất hiện ngay khi `new Promise(...)` gọi executor. Tới `ready.then(...)`, Promise gốc đã fulfilled nên reaction `P` được hẹn; nó vẫn không chạy chen vào giữa hai lệnh đồng bộ `then()` và `queueMicrotask()`. Sau đó `Q` được xếp, còn `E` là lệnh đồng bộ.

`resolve("đã có")` trong ví dụ đưa vào một chuỗi nguyên thủy. Nếu đổi đối số thành một thenable do ứng dụng định nghĩa, đường giải quyết có thêm công việc liên quan đến thenable. Vì vậy, không dùng trace này để khẳng định mọi cách gọi `resolve(x)` đều tạo cùng số job. [ECMAScript: Promise constructor và reaction jobs](https://tc39.es/ecma262/2026/multipage/control-abstraction-objects.html#sec-promise-executor)

### 3.2. Cẩn thận với đối số của then

Hai cách sau khác nhau về ý nghĩa:

```javascript
function buildHandler() {
  console.log("đang tạo handler");
  return () => console.log("handler được gọi");
}

Promise.resolve().then(buildHandler());
console.log("sau đăng ký");
```

`buildHandler()` là một lời gọi để tính đối số. Dòng “đang tạo handler” thuộc phần chạy ngay. Hàm nó trả về mới là fulfillment handler.

Ngược lại, với `then(buildHandler)`, chính `buildHandler` được đăng ký làm handler. Khi reaction chạy, giá trị nó trả về trở thành một phần kết quả của Promise do `then()` trả về; hàm được trả về không tự nhiên trở thành một handler thứ hai.

Một bài toán thứ tự có thể bắt đầu từ lỗi đánh giá biểu thức, chưa cần tới hàng đợi. Đánh dấu lời gọi ngay trước khi vẽ bất kỳ hàng nào.

## 4. Reaction độc lập và chuỗi phụ thuộc

### 4.1. Cùng một Promise đã fulfilled

```javascript
const out = [];
const p = Promise.resolve("có sẵn");

p.then(() => out.push("A"));
queueMicrotask(() => out.push("Q"));
p.then(() => out.push("B"));

setTimeout(() => console.log(out.join(" → ")), 0);
```

Các reaction của cùng Promise ở đây được đăng ký trong thứ tự A rồi B; `Q` được hẹn giữa hai lần đăng ký. Dãy nhãn là `A → Q → B`.

Đây không phải vì “A là Promise đầu tiên trong trang”. Đổi vị trí lệnh `queueMicrotask()` lên đầu thì ta đã đổi thời điểm thêm Q. Dự đoán phải đi theo mã mới.

### 4.2. Mắt xích sau chưa đủ điều kiện từ đầu

```javascript
const out = [];

Promise.resolve()
  .then(() => out.push("A1"))
  .then(() => out.push("A2"));

queueMicrotask(() => out.push("Q"));
Promise.resolve().then(() => out.push("B1"));

setTimeout(() => console.log(out.join(" → ")), 0);
```

Dãy nhãn là:

```text
A1 → Q → B1 → A2
```

Ở cuối phần đồng bộ, reaction A1 đã được xếp; Q và B1 cũng đã được xếp sau nó. A2 phụ thuộc vào Promise mà lần `then()` thứ nhất trả về. Khi A1 chạy xong bình thường, kết quả đó mới có thể cho phép reaction A2 được xếp. A2 đi sau Q và B1 đang chờ, không có quyền chen lên chỉ vì nó viết liền sau A1 trên màn hình.

Lập bảng cho riêng đoạn này:

| Mốc | Các nhãn microtask đang chờ, bỏ qua job không ghi nhãn |
| --- | --- |
| Phần đồng bộ kết thúc | A1, Q, B1 |
| A1 chạy xong | Q, B1, A2 |
| Q chạy xong | B1, A2 |
| B1 chạy xong | A2 |

Trong ví dụ, `out.push()` trả một số, không trả một Promise hoặc thenable khác. Nếu handler trả một Promise còn pending, mắt xích tiếp theo phải chờ đường giải quyết của giá trị đó. Cũng không nên đếm mọi dấu chấm `.then` là một “lượt task”; chúng là những quan hệ Promise, không phải từng lượt nhường quyền cho input hay paint.

Khi cần tác vụ B sử dụng kết quả của A, hãy biểu diễn phụ thuộc bằng Promise được trả về. Không dùng “B là timer 0, chắc A sẽ xong” để thay thế một phụ thuộc dữ liệu.

## 5. Pending Promise: đăng ký sớm chưa có nghĩa là được xếp sớm

Ví dụ sau cố ý giữ một hàm resolve trong cùng phạm vi. Nó chỉ minh họa thời điểm fulfillment, không phải mẫu quản lý dữ liệu toàn ứng dụng:

```javascript
const out = [];
let release;

const pending = new Promise((resolve) => {
  release = resolve;
});

pending.then(() => out.push("P"));
queueMicrotask(() => out.push("Q1"));
release("xong");
queueMicrotask(() => out.push("Q2"));
out.push("E");

setTimeout(() => console.log(out.join(" → ")), 0);
```

Kết quả nhãn dự kiến:

```text
E → Q1 → P → Q2
```

Ta đã đăng ký P trước Q1, nhưng khi ấy Promise còn pending. Đến lúc `release("xong")`, reaction P mới có thể được hẹn. Q1 đã ở trước nó; Q2 được hẹn sau nó. E vẫn chạy đồng bộ trước các nhãn microtask.

[ECMAScript: PerformPromiseThen](https://tc39.es/ecma262/2026/multipage/control-abstraction-objects.html#sec-performpromisethen) phân biệt nhánh pending với fulfilled/rejected. Đây là điểm tra cứu khi một câu giải thích “then được gặp trước nên luôn chạy trước” không đúng.

Nếu chuyển `release` vào timer, Q1 và Q2 không cần chờ timer ấy để chạy. Khi timer gọi release, P mới đủ điều kiện đi tiếp. Không được thay đổi mã theo cách đó rồi giữ nguyên bảng kết quả của bản cũ.

Trong chức năng lấy dữ liệu, cache có sẵn và dữ liệu chờ là hai nhánh có thời điểm sẵn sàng khác nhau. Muốn API của bên dùng nhất quán, hãy chuẩn hóa hợp đồng trả kết quả. Đừng bắt bên dùng suy ra thời điểm callback từ việc hôm nay dữ liệu có trong cache hay không.

## 6. Công việc được hẹn trong một microtask hoặc timer

### 6.1. Thêm vào cuối chứ không chồng lên đầu

```javascript
const out = [];

queueMicrotask(() => {
  out.push("Q1");
  queueMicrotask(() => out.push("Q2"));
});
Promise.resolve().then(() => out.push("P1"));

setTimeout(() => console.log(out.join(" → ")), 0);
```

Dãy nhãn là `Q1 → P1 → Q2`. Khi Q1 đang chạy, P1 đã ở hàng. Q2 mới được thêm nên đứng sau P1. Câu “microtask chạy tới hết” không có nghĩa Q1 được độc quyền chạy toàn bộ hậu duệ của nó trước mọi microtask khác.

Thực hành chỉ dùng một lớp hẹn thêm có số lượng biết trước. Không tạo vòng tự hẹn để chứng minh một cảnh báo. Trong mã thật, nếu lượng công việc lớn hoặc không có giới hạn nhỏ, đổi chiến lược chia việc; không dùng nhiều microtask như một cách giả định đã nhường UI.

### 6.2. Checkpoint giữa hai callback timer

```javascript
const out = ["S"];

setTimeout(() => {
  out.push("T1-start");
  queueMicrotask(() => out.push("Q"));
  Promise.resolve().then(() => out.push("P"));
  out.push("T1-end");

  setTimeout(() => {
    out.push("T2");
    console.log(out.join(" → "));
  }, 0);
}, 0);

out.push("E");
```

Dãy nhãn dự kiến:

```text
S → E → T1-start → T1-end → Q → P → T2
```

T2 được hẹn bên trong T1 nên còn có phụ thuộc trực tiếp vào việc T1 đã chạy tới lệnh hẹn đó. Q và P không cắt đôi phần đồng bộ T1-start/T1-end. Chúng được xử lý trước lúc callback T2 có cơ hội ghi nhãn trong tình huống hữu hạn này.

`0` là đối số của timer, không phải lời hứa “ngay bây giờ” hoặc “sau đúng 0 ms”. Timer không phải một cách gọi hàm ở vị trí dòng tiếp theo. HTML mô tả timer cùng các điều kiện chờ và không cam kết thời gian thực thi chính xác. [HTML: Timers](https://html.spec.whatwg.org/multipage/timers-and-user-prompts.html#timers)

## 7. Chọn API bằng hợp đồng và đường lỗi

| Nhu cầu | Lựa chọn hợp lý | Điều không được suy ra |
| --- | --- | --- |
| Trả một kết quả bất đồng bộ có thể thành công hoặc lỗi | Promise và chuỗi xử lý kết quả | Không tự đảm bảo một khung hình được vẽ giữa các mắt xích |
| Hẹn một bước đồng bộ hóa nhỏ sau phần hiện tại, không cần trả kết quả | queueMicrotask với đường xử lý lỗi rõ ràng | Không phải tác vụ nền hoặc cơ chế nhường cho input |
| Hẹn callback timer, có thể thu hồi bằng ID trước lúc chạy | setTimeout/clearTimeout | Không có giờ chạy chính xác, không đại diện việc mạng hay render đã hoàn thành |
| Chờ một phụ thuộc thật | Promise của chính phụ thuộc đó | Không thay được bằng một khoảng chờ đoán chừng |

Hai khác biệt thực dụng:

- Callback được đưa vào `queueMicrotask()` không có Promise trả về để người gọi nối `.catch()`.
- Nếu handler của `then()` ném lỗi, Promise kết quả bị reject. Bắt lỗi đồng bộ quanh câu lệnh đăng ký `then()` không bắt được một lỗi mà handler sẽ ném về sau. [ECMAScript: NewPromiseReactionJob](https://tc39.es/ecma262/2026/multipage/control-abstraction-objects.html#sec-newpromisereactionjob)

Ở ví dụ có chủ đích thất bại, phải gắn đường nhận lỗi của riêng nó ngay từ lúc xây chuỗi. Không cần gây lỗi toàn trang để học thứ tự. Lab bên dưới bọc các bước thử có chủ đích để thông báo tại chỗ và thu hồi lượt, thay vì tạo unhandled rejection như một dấu mốc quan sát.

Cũng cần phân biệt **thu hồi quyền ghi** với **hủy lịch**. Timer có ID để thử thu hồi. Microtask và Promise reaction đã hẹn không có API chung cho phép lấy chúng ra khỏi hàng theo ý ứng dụng. Một mã lượt giúp callback cũ tự dừng trước khi ghi kết quả, không chứng minh callback ấy chưa bao giờ được gọi.

## 8. Ví dụ hoàn chỉnh: bảng quan sát bốn ca thứ tự

### 8.1. Hợp đồng của trang thử

Lưu toàn bộ khối sau vào một tệp HTML, mở bằng trình duyệt rồi chọn một ca. Dữ liệu chỉ là nhãn chữ do bài định nghĩa. Có hai mức trễ timer là 0 ms và 400 ms; mức 400 ms giúp bạn có thời gian bấm Hủy trong lúc chờ. Không có phép đo “độ nhanh của trình duyệt”.

Trang có các quy tắc:

1. Chỉ một lượt được quyền ghi log tại một thời điểm.
2. Một lượt tạo tối đa hai timer và số microtask/reaction cố định, không phụ thuộc độ dài đầu vào.
3. Nút Hủy và Đặt lại thu hồi quyền ghi của lượt; timer còn giữ được ID sẽ được clear.
4. Log ghi bằng `textContent`, không diễn giải dữ liệu thành HTML.
5. Mỗi ca có một mảng nhãn dự kiến. Chỉ so sánh nhãn, không so sánh số mili giây.
6. PASS chỉ có nghĩa dãy nhãn của ca đã khớp trong lượt này. Không phải kết luận về khả năng tiếp cận, paint hay toàn bộ event loop.
7. Đổi lựa chọn trong lúc chạy không đổi cấu hình mà lượt đó đã chụp.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Quan sát thứ tự callback</title>
  <style>
    body { max-width: 58rem; margin: 2rem auto; padding: 0 1rem;
      font: 1rem/1.6 system-ui, sans-serif; color: #17233a; }
    label { display: block; margin-top: 1rem; font-weight: 650; }
    select, button { font: inherit; padding: .5rem .7rem; margin: .3rem .4rem .3rem 0; }
    button:focus-visible, select:focus-visible { outline: 3px solid #255dc8;
      outline-offset: 3px; }
    pre { white-space: pre-wrap; overflow-wrap: anywhere; background: #f0f3f8;
      padding: 1rem; border: 1px solid #b9c6d9; min-height: 3rem; }
    .hint { color: #374b69; }
  </style>
</head>
<body>
  <h1>Quan sát thứ tự callback</h1>
  <p>Chỉ dùng nhãn ngoại tuyến. Thời gian trong log là quan sát, không là ngưỡng PASS.</p>

  <label for="case">Ca thử</label>
  <select id="case" aria-describedby="case-help">
    <option value="mixed">Promise và queueMicrotask đan xen</option>
    <option value="chain">Hai mắt xích và reaction độc lập</option>
    <option value="pending">Đăng ký trước khi resolve</option>
    <option value="timer">Microtask phát sinh trong timer</option>
  </select>
  <p id="case-help" class="hint">Cấu hình được chụp khi bấm Chạy. Mỗi ca có số bước hữu hạn.</p>

  <label for="delay">Đối số độ trễ của timer</label>
  <select id="delay">
    <option value="0">0 ms</option>
    <option value="400">400 ms, thuận tiện để thử Hủy</option>
  </select>

  <div>
    <button id="run" type="button">Chạy</button>
    <button id="cancel" type="button" disabled>Hủy lượt</button>
    <button id="reset" type="button">Đặt lại</button>
  </div>

  <p id="status" role="status">Chưa có lượt thử.</p>
  <h2>Dãy dự kiến của lượt</h2>
  <pre id="expected">Chưa chọn lượt.</pre>
  <h2>Nhật ký của lượt</h2>
  <pre id="trace">Chưa có nhãn.</pre>
  <h2>Kết quả đối chiếu</h2>
  <p id="result">Chưa đối chiếu.</p>

  <script>
    "use strict";

    const ui = {
      case: document.getElementById("case"),
      delay: document.getElementById("delay"),
      run: document.getElementById("run"),
      cancel: document.getElementById("cancel"),
      reset: document.getElementById("reset"),
      status: document.getElementById("status"),
      expected: document.getElementById("expected"),
      trace: document.getElementById("trace"),
      result: document.getElementById("result")
    };

    const expected = new Map([
      ["mixed", ["S", "E", "P", "Q", "Q-from-P", "P-from-Q", "T"]],
      ["chain", ["S", "E", "A1", "Q", "B1", "A2", "T"]],
      ["pending", ["S", "X", "E", "Q1", "P", "Q2", "T"]],
      ["timer", ["S", "E", "T1-start", "T1-end", "Q", "P", "T2"]]
    ]);

    let serial = 0;
    let current = null;

    function owns(run) {
      return current === run;
    }

    function renderControls() {
      ui.run.disabled = current !== null;
      ui.cancel.disabled = current === null;
    }

    function clearTimers(run) {
      for (const id of run.timers) {
        clearTimeout(id);
      }
      run.timers.clear();
    }

    function stopCurrent(message) {
      const old = current;
      current = null;
      if (old !== null) {
        clearTimers(old);
      }
      renderControls();
      if (message !== null) {
        ui.status.textContent = message;
      }
    }

    function fail(run, error) {
      if (!owns(run)) return;
      const message = error instanceof Error ? error.message : "Lỗi không xác định";
      stopCurrent("Lượt đã dừng vì lỗi trong mã thử.");
      ui.result.textContent = "ERROR: " + message;
    }

    function step(run, callback) {
      return () => {
        if (!owns(run)) return;
        try {
          callback();
        } catch (error) {
          fail(run, error);
        }
      };
    }

    function mark(run, label) {
      if (!owns(run)) return;
      if (run.rows.length >= 32) {
        throw new Error("Vượt giới hạn 32 nhãn của lab.");
      }
      const elapsed = performance.now() - run.startedAt;
      run.rows.push({ label, elapsed });
      ui.trace.textContent = run.rows.map((row, index) =>
        String(index + 1).padStart(2, "0") + ". " +
        row.label + "  [" + row.elapsed.toFixed(1) + " ms]"
      ).join("\n");
    }

    function micro(run, callback) {
      queueMicrotask(step(run, callback));
    }

    function reaction(run, callback) {
      // step luôn bắt lỗi đồng bộ và không trả thenable.
      return Promise.resolve().then(step(run, callback));
    }

    function later(run, callback) {
      const id = setTimeout(() => {
        run.timers.delete(id);
        step(run, callback)();
      }, run.delay);
      run.timers.add(id);
    }

    function finish(run) {
      if (!owns(run)) return;
      const actual = run.rows.map((row) => row.label);
      const wanted = expected.get(run.caseId);
      const matches = actual.length === wanted.length &&
        actual.every((label, index) => label === wanted[index]);
      stopCurrent("Lượt " + run.id + " đã hoàn tất.");
      ui.result.textContent = matches
        ? "PASS: dãy nhãn khớp ca đã chọn trong lượt này."
        : "MISMATCH: giữ log và kiểm tra lại mã, môi trường và giả định.";
    }

    function runMixed(run) {
      mark(run, "S");
      later(run, () => {
        mark(run, "T");
        finish(run);
      });
      reaction(run, () => {
        mark(run, "P");
        micro(run, () => mark(run, "Q-from-P"));
      });
      micro(run, () => {
        mark(run, "Q");
        reaction(run, () => mark(run, "P-from-Q"));
      });
      mark(run, "E");
    }

    function runChain(run) {
      mark(run, "S");
      reaction(run, () => mark(run, "A1"))
        .then(step(run, () => mark(run, "A2")));
      micro(run, () => mark(run, "Q"));
      reaction(run, () => mark(run, "B1"));
      mark(run, "E");
      later(run, () => {
        mark(run, "T");
        finish(run);
      });
    }

    function runPending(run) {
      mark(run, "S");
      let release;
      const pending = new Promise((resolve) => {
        release = resolve;
        mark(run, "X");
      });
      pending.then(step(run, () => mark(run, "P")));
      micro(run, () => mark(run, "Q1"));
      release("giá trị nguyên thủy");
      micro(run, () => mark(run, "Q2"));
      mark(run, "E");
      later(run, () => {
        mark(run, "T");
        finish(run);
      });
    }

    function runTimer(run) {
      mark(run, "S");
      later(run, () => {
        mark(run, "T1-start");
        micro(run, () => mark(run, "Q"));
        reaction(run, () => mark(run, "P"));
        mark(run, "T1-end");
        later(run, () => {
          mark(run, "T2");
          finish(run);
        });
      });
      mark(run, "E");
    }

    const cases = new Map([
      ["mixed", runMixed], ["chain", runChain],
      ["pending", runPending], ["timer", runTimer]
    ]);

    function start() {
      if (current !== null) return;
      const caseId = ui.case.value;
      const delay = Number(ui.delay.value);

      if (!cases.has(caseId) || ![0, 400].includes(delay)) {
        ui.status.textContent = "Cấu hình không thuộc các lựa chọn của lab.";
        return;
      }
      if (typeof queueMicrotask !== "function" ||
          typeof Promise !== "function" ||
          typeof performance.now !== "function") {
        ui.status.textContent = "Môi trường thiếu API cần cho lab; không thay bằng lịch giả.";
        return;
      }

      const run = {
        id: ++serial, caseId, delay,
        rows: [], timers: new Set(), startedAt: performance.now()
      };
      current = run;
      ui.expected.textContent = expected.get(caseId).join(" → ");
      ui.trace.textContent = "Đang khởi tạo lượt.";
      ui.result.textContent = "Chưa đối chiếu.";
      ui.status.textContent = "Đang chạy lượt " + run.id + ".";
      renderControls();
      step(run, () => cases.get(caseId)(run))();
    }

    ui.run.addEventListener("click", start);
    ui.cancel.addEventListener("click", () => {
      if (current === null) return;
      stopCurrent("Đã hủy quyền ghi của lượt; giữ log để xem.");
      ui.result.textContent = "CANCELED: không đánh giá PASS/MISMATCH.";
    });
    ui.reset.addEventListener("click", () => {
      stopCurrent("Đã đặt lại.");
      ui.expected.textContent = "Chưa chọn lượt.";
      ui.trace.textContent = "Chưa có nhãn.";
      ui.result.textContent = "Chưa đối chiếu.";
    });
    window.addEventListener("pagehide", () => {
      stopCurrent(null);
    });
    renderControls();
  </script>
</body>
</html>
```

### 8.2. Đọc luồng mixed mà không bỏ qua lúc thêm công việc

Cuối phần đồng bộ, log có S và E. Reaction ghi P đã được hẹn trước callback ghi Q. Timer T còn là công việc sẽ được xử lý sau phần hiện tại và checkpoint có liên quan.

Khi P chạy, nó hẹn Q-from-P. Q đã có từ trước nên vẫn chạy trước Q-from-P. Khi Q chạy, nó đăng ký một reaction đã đủ điều kiện ghi P-from-Q; reaction này đứng sau Q-from-P.

Mảng nhãn khớp không phải do helper có một lịch tự chế. `micro()` gọi `queueMicrotask()` thật và `reaction()` dùng Promise gốc. Helper chỉ thêm quyền ghi và xử lý lỗi. Nếu bạn thay các helper bằng hàm gọi callback ngay, trang có thể vẫn chạy JavaScript hợp lệ nhưng bài toán thứ tự đã bị thay đổi hoàn toàn.

### 8.3. Vì sao step không trả giá trị callback?

Bản lab chỉ cần callback ghi nhãn và hẹn một lượng việc hữu hạn. Nó không cần truyền dữ liệu qua `reaction()`. `step()` cố ý bỏ giá trị callback trả về; do đó Promise mà `reaction()` trả về không vô tình nhận một thenable được đưa thêm trong một bài sửa.

Đây là hợp đồng **của helper trong lab**, không phải tính chất chung của `Promise.prototype.then()`. Nếu ứng dụng cần truyền kết quả, không sao chép helper này rồi kỳ vọng giá trị tự đi qua. Hãy thiết kế lại phần trả kết quả và đường lỗi, đồng thời dự đoán lại thứ tự.

### 8.4. Hủy không sửa lịch sử và không phải hủy mọi callback

`stopCurrent()` đặt current thành null trước khi clear timer. Một callback cũ còn được gọi phải đi qua `owns(run)`; nó không ghi tiếp. Khác với cờ boolean toàn cục, so sánh đúng đối tượng lượt còn chặn được callback của lượt trước sau khi một lượt mới đã bắt đầu.

Log đã ghi trước khi hủy vẫn là quan sát thật của phần đã chạy. Trang giữ log đó nhưng ghi CANCELED, không so một trace thiếu với mảng hoàn tất rồi báo MISMATCH.

Trong ca delay 400, microtask thường hoàn thành trước khi người dùng có thể gửi thao tác Hủy kế tiếp. Mục đích nút Hủy không phải chen vào giữa hai lệnh đồng bộ hoặc giữa các microtask bằng một cú click. Nó giúp kiểm tra phần chờ timer và quyền ghi của lượt.

### 8.5. Tại sao chốt bằng nhãn cuối, không chờ một khoảng “đủ lâu”?

Mỗi ca biết công việc cuối có nghĩa của nó: T hoặc T2. Khi callback ấy tới nhãn cuối, ta đối chiếu. Không có timer phụ “sau 1 giây chắc mọi thứ xong”.

Nếu sửa ca để có thêm phụ thuộc chưa được chờ, phải sửa điều kiện hoàn tất. Ví dụ, một Promise pending chưa resolve không thể được xem là hoàn tất chỉ vì T đã chạy. Một chức năng thật nên trả tín hiệu hoàn tất của chính nó; lab không dạy dùng timer quan sát làm cơ chế đồng bộ chung.

### 8.6. Ba lựa chọn thiết kế và các đầu ra biên

**Tách dữ kiện ca khỏi cơ chế chạy.** `cases` chọn đúng hàm, còn `expected` giữ dãy nhãn bất biến của bốn chương trình cố định. Đổi ca phải đổi cả chương trình lẫn lập luận; không sửa expected để che một lỗi controller. Cấu hình được chụp vào đối tượng lượt nên select đổi giữa lúc chờ không viết lại lịch sử.

**Dùng danh tính lượt làm quyền ghi.** `current === run` bảo vệ cả log, trạng thái hoàn tất và đường lỗi. Timer còn giữ ID được clear để giảm công việc không cần thiết; reaction/microtask vẫn phải tự kiểm tra quyền trước tác dụng phụ. Chọn cả hai cơ chế giải quyết hai bài toán khác nhau, không phải mã lặp thừa.

**Hoàn tất theo công việc có nghĩa, không theo đồng hồ quan sát.** Trong bốn chương trình này, T hoặc T2 là nhãn cuối do chính ca thiết kế. Khi thêm một phụ thuộc mới, người sửa phải nối tín hiệu hoàn tất mới vào ca, thay vì chờ thêm một giây. Vì thế PASS có phạm vi hẹp, còn ERROR, CANCELED và MISMATCH là các đầu ra riêng.

| Đầu vào / nhánh | Đầu ra cần đối chiếu |
| --- | --- |
| mixed nguyên bản, delay 0 hoặc 400 | S → E → P → Q → Q-from-P → P-from-Q → T |
| chain nguyên bản | S → E → A1 → Q → B1 → A2 → T |
| pending nguyên bản | S → X → E → Q1 → P → Q2 → T |
| timer nguyên bản | S → E → T1-start → T1-end → Q → P → T2 |
| Hủy trong thời gian chờ timer | Giữ phần log đã có, ghi CANCELED, không đối chiếu như một lượt hoàn tất |
| Reset rồi chạy ca khác | Log chỉ thuộc lượt mới; callback cũ bị từ chối dù current lại khác null |
| Cấu hình ngoài tập ca hoặc delay cho phép | Báo cấu hình không hợp lệ, không nhận lượt và không hẹn việc |
| API bắt buộc không có | Báo thiếu API; không thay bằng scheduler giả rồi gọi đó là quan sát native |

## 9. Từ một trace tới một kết luận có giới hạn

### 9.1. Không dùng timestamp để thay quan hệ nhân quả

Hai dòng có thể hiển thị cùng một giá trị ms vì cách làm tròn. Điều đó không làm chúng chạy đồng thời. Ngược lại, cách nhau vài ms không tự chứng minh chúng nằm ở hai task khác nhau.

Trong lab, số thứ tự và vị trí nhãn thể hiện thứ tự ghi. Dấu thời gian chỉ để quan sát một lượt. Không dùng một ngưỡng cố định để đánh trượt thiết bị chậm, tab nền hoặc trình duyệt có độ phân giải thời gian khác.

### 9.2. Không có nhãn “đã paint” trong lab

Thay đổi DOM là một hành động của mã. Người dùng đã thấy điểm ảnh tương ứng hay chưa là câu hỏi khác. Không gắn câu “UI đã vẽ xong” cho E, cho callback Promise cuối hoặc cho timer T.

Ngay cả việc có hai timer cũng không tạo hợp đồng “đã paint đúng một lần ở giữa”. Khi chức năng liên quan hoạt ảnh hoặc đo hiệu năng tương tác, phải chọn công cụ quan sát phù hợp và ghi rõ môi trường. Bảng thứ tự nhãn này không thay thế các phép quan sát đó.

### 9.3. Bối cảnh chạy phải được ghi

Để báo một kết quả có thể đọc lại, lưu ít nhất: tên và phiên bản trình duyệt, hệ điều hành, tệp lab hoặc bản nội dung đang dùng, ca, cấu hình delay, tab đang hiện hay nền, trace và việc có sửa mã hay không.

Console có thể là nơi thực thi thuận tiện nhưng cũng có môi trường riêng của công cụ phát triển. Một đoạn top-level module có `await`, một hàm được gọi từ microtask khác hoặc API đã bị thay thế không phải cùng tiền đề với tệp lab cố định. Nếu kết quả khác, trước tiên giảm về đúng trang thử và ghi lại điều kiện, không kết luận trình duyệt sai bằng một ảnh console.

## 10. Kiểm thử theo từng lớp bằng chứng

| Lớp | Có thể kiểm tra | Chưa chứng minh được |
| --- | --- | --- |
| Đọc mã và đối chiếu đặc tả | Chỗ hẹn, phụ thuộc Promise, số bước hữu hạn, đường hủy | Kết quả của một lượt trên trình duyệt cụ thể |
| Kiểm thử helper bằng scheduler/DOM giả có kiểm soát | Lượt cũ không ghi, reset thu hồi timer, so sánh nhãn đúng, giới hạn log | Microtask checkpoint, timer scheduling, paint hoặc hành vi bàn phím thật |
| Chạy toàn bộ tệp trên trình duyệt | Trace và thao tác thực tế trong môi trường đã ghi | Cam kết cho mọi trình duyệt, mọi API hoặc mọi môi trường tương lai |
| Kiểm thử bàn phím/công nghệ hỗ trợ | Nhãn điều khiển, đường Tab, thông báo kết quả và sử dụng độc lập | Không suy ra từ việc mảng nhãn đã PASS |

Một test gọi thẳng `runMixed()` rồi cho scheduler giả chạy “microtasks trước timer” chỉ xác nhận mã tuân theo thứ tự mà test đã tự chọn. Nó có ích để kiểm tra controller nhưng không độc lập xác minh cơ chế lịch của trình duyệt.

Các kịch bản sau là **kế hoạch kiểm tra bản chạy**, không phải tuyên bố đã quan sát trình duyệt hoặc trình đọc màn hình trong bài:

| Ca | Thao tác | Kỳ vọng cần ghi nhận |
| --- | --- | --- |
| Mixed, delay 0 | Chạy một lượt | Nhãn đúng mảng mixed, không dùng timestamp làm điều kiện |
| Chain, delay 0 | Chạy rồi xem log | A2 sau Q và B1; không gộp cả chuỗi thành một phần tử có sẵn |
| Pending, delay 0 | Chạy và đối chiếu | X đồng bộ; Q1 trước P, P trước Q2 |
| Timer, delay 0 | Chạy | T1-start và T1-end trước Q/P, T2 sau Q/P |
| Mọi ca, delay 400 | Chạy lần lượt | Nhãn giữ cùng quan hệ; độ trễ quan sát không cần bằng đúng 400 |
| Hủy lượt đang chờ | Chạy delay 400 rồi Hủy | CANCELED, giữ log; không có nhãn mới từ lượt bị thu hồi |
| Đặt lại khi đang chờ | Chạy delay 400 rồi Đặt lại | Về nội dung trống, callback cũ không làm log xuất hiện trở lại |
| Lượt mới sau reset | Reset rồi chạy ca khác | Dãy mới chỉ có nhãn của lượt mới |
| Đổi lựa chọn khi đang chờ | Chọn ca khác trước lúc timer cũ tới | Lượt cũ vẫn so với cấu hình đã chụp, không với select hiện tại |
| Thử bàn phím | Dùng Tab, Shift+Tab và thao tác select/button | Focus nhìn thấy; không có script tự chuyển focus trong quá trình log |
| Công nghệ hỗ trợ | Chạy và hủy các ca riêng | Nhãn điều khiển rõ; status có ích; log không bị đọc lại từng dòng một cách ép buộc |
| Đi khỏi trang | Bắt đầu delay 400 rồi rời trang | Không cần giữ công việc của lượt; quay lại không tự khẳng định lượt đã hoàn tất |

Với kiểm thử tự động, mảng nhãn nên so bằng chuỗi bất biến, không dựa vào ảnh console có thể mở rộng đối tượng ở thời điểm khác. Nếu cần kiểm tra một biến thể mới, ghi rõ mảng nhãn mới và lý do cho từng cạnh trước khi chạy.

## Lỗi thường gặp và cách sửa

| Cách hiểu hoặc cách làm | Hệ quả | Hướng sửa |
| --- | --- | --- |
| “Promise luôn ưu tiên hơn queueMicrotask” | Đoán sai khi đảo vị trí đăng ký | Ghi thời điểm enqueue, không phân loại thắng/thua theo API |
| “Gặp then trước là handler luôn vào trước” | Bỏ qua Promise pending | Xác định trạng thái tiền nhiệm và thời điểm settlement |
| Đặt A1 và A2 vào hàng ngay từ lúc viết chuỗi | Không giải thích được Q/B1 xen giữa | Chỉ thêm mắt xích sau khi tiền nhiệm cho phép |
| Gọi executor là callback microtask | Đoán sai X và E | Tách constructor gọi executor khỏi reaction |
| Viết `then(fn())` nhưng nghĩ đã đăng ký fn | Gọi fn ngay hoặc đăng ký nhầm giá trị | Kiểm tra biểu thức đối số, dùng đúng hàm cần gọi sau |
| Dùng timer 0 để chờ một Promise bất kỳ | Lỗi theo tốc độ dữ liệu | Nối đúng Promise hoặc tín hiệu hoàn tất của tác vụ |
| Dùng một mốc ms để quyết định đúng/sai thứ tự | Test không ổn định | So vị trí nhãn, tách phép đo thời gian khỏi kiểm tra quan hệ |
| Coi callback timer là bằng chứng paint | Tuyên bố UX không có dữ liệu | Đo/quan sát render bằng công cụ thích hợp, không gắn nhãn giả |
| Hủy timer nhưng cho reaction cũ tiếp tục ghi | Lượt mới nhận log cũ | Kiểm tra danh tính lượt ngay trước tác dụng phụ |
| Dùng cờ running chung cho mọi lượt | Callback cũ thấy true của lượt mới | Dùng token/đối tượng lượt thay vì chỉ boolean |
| Thêm nhiều microtask để “nhường UI” | Lựa chọn cơ chế sai với mục tiêu | Giữ phần nhỏ hữu hạn; dùng chiến lược chia việc phù hợp với tác vụ lớn |
| Dùng mock tự đặt thứ tự để tuyên bố browser PASS | Bằng chứng vòng tròn | Báo rõ controller-mock, rồi chạy native để quan sát lịch thật |

Một log không như dự kiến cần được giữ lại cùng tiền đề. Trước tiên xem có thay handler trả giá trị, thêm thenable, chuyển release, tạo callback trùng hoặc chốt trước phụ thuộc không. Không sửa mảng expected chỉ để test xanh mà chưa giải thích được chương trình mới.

## Bài thực hành

Mỗi bài độc lập, dùng nhãn hư cấu và số callback hữu hạn. Với yêu cầu chạy native, ghi môi trường cùng trace thực tế; nếu chỉ dùng fixture hoặc Node để kiểm tra logic, ghi đúng loại bằng chứng đó.

### Bài 1. Đảo một vị trí đăng ký

Đầu vào là một Promise gốc đã fulfilled, hai reaction ghi A/B và một microtask ghi Q. Đặt lệnh hẹn Q trước cả hai lần đăng ký reaction. Không thay nội dung callback và không đưa thenable vào kết quả.

Đầu ra: đoạn mã nhỏ chạy trên trang thử, dãy nhãn dự đoán và bảng ba mốc enqueue. Chốt việc in nhãn bằng một timer quan sát sau phần đăng ký, chỉ cho ví dụ hữu hạn này; không tuyên bố timer đó đo paint.

### Bài 2. Chuyển điểm resolve

Đầu vào là Promise pending có hàm `release`, reaction ghi P, hai microtask Q1/Q2 và nhãn đồng bộ E. Đăng ký P trước Q1, nhưng chuyển `release("xong")` vào một timer 0 được hẹn trong phần đồng bộ; Q1/Q2 cũng được hẹn trong phần đó.

Đầu ra: mã hoàn chỉnh tạo dãy nhãn, quan hệ giữa E/Q1/Q2/P và tín hiệu hoàn tất thật sự chờ handler P. Không dùng một timer phụ “đủ lâu” để chốt. Gắn đường nhận lỗi vào chuỗi quan sát.

### Bài 3. Thêm một nhãn nhưng không đổi ý nghĩa PASS

Đầu vào là ca chain của lab: S/E đồng bộ, reaction A1 nối A2, microtask Q, reaction B1 và timer T. Trong thân A1, sau nhãn A1, hẹn đúng một microtask mới ghi `Q-after-A1`. Các helper giữ nguyên hợp đồng: `step` không trả thenable.

Đầu ra: thay riêng `runChain` và expected cho chain, giải thích vị trí nhãn mới so với Q/B1/A2. Giữ các ca khác và đường hủy nguyên vẹn; không thêm timer để quan sát phụ.

### Bài 4. Kiểm tra quyền ghi của lượt

Đầu vào là controller tối giản có `current`, một Map callback timer được kiểm soát và log của từng đối tượng lượt. Chạy lượt cũ, lưu callback của nó, reset rồi mở lượt mới. Sau đó cố ý gọi lại callback cũ đã lưu ngay cả khi ID đã clear.

Đầu ra: test chạy được chứng minh callback cũ không ghi, timer ID đã được thu hồi, callback mới vẫn ghi được. Nêu cách áp dụng cùng ca kiểm tra vào `owns/step/stopCurrent` của lab. Không gọi đây là bằng chứng timer hoặc checkpoint native.

### Bài 5. Đánh giá một đề xuất sửa

Đầu vào là đề xuất thay mọi `reaction(run, callback)` bằng `setTimeout(callback, 0)` vì “đều bất đồng bộ”. Viết nhận xét theo ba ý: thứ tự nào bị đổi, hợp đồng kết quả/lỗi/quyền ghi nào không tương đương, và bằng chứng phải có trước khi đổi ứng dụng.

Đầu ra: một quyết định chấp nhận hoặc từ chối đề xuất nguyên trạng và một hướng sửa có điều kiện. Không tạo tải nặng hoặc vòng vô hạn để minh họa.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

**Bài 1.** Dãy nhãn là Q → A → B, vì lệnh hẹn Q chạy trước hai lần `then` trên Promise đã fulfilled:

```javascript
const out = [];
const p = Promise.resolve("có sẵn");
queueMicrotask(() => out.push("Q"));
p.then(() => out.push("A"));
p.then(() => out.push("B"));
setTimeout(() => console.log(out.join(" → ")), 0);
```

| Mốc đồng bộ | Nhãn đã được hẹn vào hàng microtask |
| --- | --- |
| Sau queueMicrotask | Q |
| Sau then thứ nhất | Q, A |
| Sau then thứ hai | Q, A, B |

Đảo vị trí đăng ký đã đổi thứ tự; không có quy tắc mới “Q luôn thắng Promise”. Thời điểm timer được gọi không biến nó thành công cụ xác nhận paint.

**Bài 2.** Một lời giải chốt theo Promise mà handler P trả kết quả:

```javascript
const out = [];
let release;
const pending = new Promise((resolve) => {
  release = resolve;
});
const completed = pending.then((value) => {
  out.push("P");
  return value;
});
queueMicrotask(() => out.push("Q1"));
setTimeout(() => release("xong"), 0);
queueMicrotask(() => out.push("Q2"));
out.push("E");
completed.then(() => {
  console.log(out.join(" → "));
}).catch((error) => {
  console.error("Không hoàn tất lượt quan sát:", error);
});
```

Đầu ra nhãn của ví dụ là E → Q1 → Q2 → P. P đăng ký sớm nhưng vẫn chờ release trong timer; lệnh in nối từ `completed` nên phải đi sau handler P, không đoán bằng một độ trễ bổ sung. Nếu phụ thuộc có thể thất bại, phải reject hoặc truyền lỗi theo hợp đồng thay vì để Promise pending mãi.

**Bài 3.** Thay hàm và mảng tương ứng trong cùng script của lab:

```javascript
function runChain(run) {
  mark(run, "S");
  reaction(run, () => {
    mark(run, "A1");
    micro(run, () => mark(run, "Q-after-A1"));
  }).then(step(run, () => mark(run, "A2")));
  micro(run, () => mark(run, "Q"));
  reaction(run, () => mark(run, "B1"));
  mark(run, "E");
  later(run, () => {
    mark(run, "T");
    finish(run);
  });
}
expected.set("chain", [
  "S", "E", "A1", "Q", "B1", "Q-after-A1", "A2", "T"
]);
```

Q và B1 đã chờ trước lúc A1 chạy. Trong thân A1, Q-after-A1 được hẹn trước khi handler kết thúc và trước khi Promise tiền nhiệm cho A2 fulfilled. Vì vậy nhãn mới sau Q/B1 nhưng trước A2. T vẫn là nhãn kết thúc của ca đã sửa; các callback thêm vẫn đi qua helper kiểm tra quyền lượt.

**Bài 4.** Fixture sau chỉ kiểm tra hợp đồng ứng dụng, không cài đặt cơ chế lịch trình duyệt:

```javascript
const waiting = new Map();
const cleared = [];
let nextId = 0;
let current = null;

function guarded(run, callback) {
  return () => {
    if (current === run) callback();
  };
}
function begin(label) {
  const run = { rows: [], id: ++nextId };
  current = run;
  waiting.set(run.id, guarded(run, () => run.rows.push(label)));
  return run;
}
function reset() {
  const old = current;
  current = null;
  if (old !== null) {
    waiting.delete(old.id);
    cleared.push(old.id);
  }
}
const old = begin("OLD");
const stale = waiting.get(old.id);
reset();
const fresh = begin("NEW");
stale();
console.assert(old.rows.length === 0, "Lượt cũ không được ghi");
console.assert(fresh.rows.length === 0, "Không đẩy nhãn cũ sang lượt mới");
console.assert(!waiting.has(old.id), "ID cũ đã được thu hồi");
console.assert(cleared.includes(old.id), "Đã yêu cầu clear ID cũ");
waiting.get(fresh.id)();
console.assert(fresh.rows.join() === "NEW", "Lượt mới vẫn hoạt động");
```

Điểm quyết định là `current === run`, không phải `current !== null`. Khi kiểm tra lab thật, nạp script vào harness DOM/timer có kiểm soát, lưu callback timer cũ, kích hoạt reset và chạy ca mới, rồi gọi lại callback cũ; so trace/status/result trước và sau. Kết quả xác nhận controller từ chối tác dụng phụ cũ, không xác nhận callback native sẽ được chọn lúc nào.

**Bài 5.** Từ chối thay nguyên trạng. Reaction Promise không phải timer task; ca chain/mixed có thể đổi dãy nhãn và quan hệ phụ thuộc. Raw `setTimeout` trả ID, không trả Promise như helper `reaction`; lỗi phát sinh khi callback timer chạy không tự reject một Promise kết quả. Đề xuất còn bỏ lớp `step` nên có thể mất kiểm tra quyền lượt và đường báo lỗi cục bộ.

Nếu nhu cầu thực là tạo ranh giới task, hãy thiết kế một helper khác với hợp đồng riêng: kết quả hay chỉ tín hiệu, cách nhận lỗi, thu hồi ID và quyền ghi. Đặt tên khác, cập nhật ca kiểm tra theo yêu cầu chức năng rồi thử trong trình duyệt mục tiêu. Không thay expected để hợp thức hóa một API mới khi chưa phân tích phụ thuộc.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao `then(buildHandler())` có thể tạo một dòng log đồng bộ dù handler cuối cùng chạy sau?
2. Một reaction được đăng ký trước Q1 nhưng Promise vẫn pending. Thông tin nào còn thiếu để dự đoán vị trí reaction?
3. Điều gì thay đổi khi handler A1 trả một Promise pending thay vì số hoặc undefined?
4. Vì sao không thể gọi `.catch()` trên giá trị trả về của `queueMicrotask()` để nhận lỗi callback?
5. Clear ID timer và kiểm tra danh tính lượt có đang giải quyết cùng một điều không?
6. Trace khớp expected và timestamp tăng dần cho phép kết luận gì, và chưa cho phép kết luận gì về paint?

<details>
<summary>Đáp án gợi ý cho 6 câu tự kiểm tra</summary>

1. Biểu thức đối số được đánh giá khi gọi then: `buildHandler()` chạy ngay để trả về hàm. Hàm được trả về mới là handler; truyền `buildHandler` không có ngoặc là một chương trình khác.
2. Cần biết thời điểm settlement làm reaction đủ điều kiện được xếp và công việc đã được hẹn trước thời điểm đó. Thứ tự đăng ký khi pending không tự đặt reaction trước Q1.
3. Promise của mắt xích sau phải theo đường giải quyết của kết quả đó; A2 có thể chưa được hẹn cho đến khi phụ thuộc được giải quyết. Không giữ bảng cũ nếu thay loại giá trị trả về.
4. API không trả một Promise kết quả. Thiết kế xử lý lỗi trong callback hoặc chọn chuỗi Promise khi cần hợp đồng kết quả/lỗi; một try/catch chỉ quanh câu đăng ký không kéo dài tới callback chạy sau.
5. Clear ID cố thu hồi công việc timer còn có thể hủy; danh tính lượt từ chối tác dụng phụ của callback không còn quyền. Reaction/microtask đã hẹn vẫn cần guard, và callback cũ không được nhận quyền chỉ vì lượt mới đang chạy.
6. Trace xác nhận thứ tự ghi nhãn của lượt và mã đã thử. Timestamp là quan sát có độ phân giải hữu hạn; cả hai không chứng minh điểm ảnh đã xuất hiện, số lần render hoặc mọi trình duyệt đều có cùng mọi hoạt động nội bộ.

</details>

## Checklist trước khi xuất bản

- [ ] Mỗi ví dụ nêu rõ chạy trong Window với API gốc và phần đồng bộ bắt đầu ở đâu.
- [ ] Đánh dấu executor, đối số hàm và nhãn đồng bộ trước khi dự đoán các callback.
- [ ] Phân biệt đăng ký reaction pending với thời điểm reaction được xếp.
- [ ] Handler trả primitive, Promise hay thenable đều có giả định được viết rõ.
- [ ] Expected được suy ra từ chương trình cố định, không sửa chỉ để hết MISMATCH.
- [ ] Ca mới có tín hiệu hoàn tất chờ đủ phụ thuộc, không dùng một timer quan sát đoán chừng.
- [ ] Số timer/microtask, lượng log và số lần hẹn thêm đều hữu hạn trong lab.
- [ ] Hủy/reset thu hồi timer còn giữ ID và callback cũ kiểm tra đúng danh tính lượt.
- [ ] ERROR, CANCELED và MISMATCH không bị báo như PASS của lượt hoàn tất.
- [ ] Log/nhãn động dùng textContent, không chuyển nhãn thành HTML hoặc tự giành focus.
- [ ] Kết quả controller/Node/mock được tách khỏi lượt chạy trình duyệt, bàn phím và AT thực tế.
- [ ] Báo cáo trace kèm mã, ca, delay và môi trường; không gắn timestamp/timer với kết luận paint.

## 11. Điều cần mang theo

Khi đọc một đoạn mã có Promise callback, queueMicrotask và timer, đừng bắt đầu từ “cái nào nhanh hơn”. Hãy khoanh phần chạy ngay, đánh dấu công việc thực sự đã được hẹn, và nối các cạnh phụ thuộc.

Một bảng dự đoán tốt giải thích được vì sao A2 chưa có mặt ở đầu hàng và vì sao reaction P đăng ký sớm vẫn có thể đứng sau Q1. Một phép thử tốt giữ được tiền đề, không đếm mili giây để thay cho quan hệ, và không dùng mock để tự xác nhận cơ chế lịch mà nó đã giả định.

Trong giao diện, quản lý danh tính lượt và thời điểm được phép ghi kết quả quan trọng không kém việc đọc đúng hàng đợi. Biết callback nào sẽ chạy trước không thay thế việc thiết kế hủy, hoàn tất và xử lý lỗi.

## Tài liệu tham khảo

- [WHATWG HTML — Microtask queuing](https://html.spec.whatwg.org/multipage/timers-and-user-prompts.html#microtask-queuing): API queueMicrotask và phạm vi sử dụng.
- [WHATWG HTML — Timers](https://html.spec.whatwg.org/multipage/timers-and-user-prompts.html#timers): điều kiện timer, ID và khác biệt với lời gọi ngay.
- [WHATWG HTML — Perform a microtask checkpoint](https://html.spec.whatwg.org/multipage/webappapis.html#perform-a-microtask-checkpoint): xử lý hàng microtask và công việc được thêm trong checkpoint.
- [WHATWG HTML — HostEnqueuePromiseJob](https://html.spec.whatwg.org/multipage/webappapis.html#hostenqueuepromisejob): cầu nối Promise jobs của ngôn ngữ với trình duyệt.
- [ECMAScript 2026 — PerformPromiseThen](https://tc39.es/ecma262/2026/multipage/control-abstraction-objects.html#sec-performpromisethen): sự khác nhau giữa đăng ký reaction cho Promise pending và Promise đã settled.
- [ECMAScript 2026 — NewPromiseReactionJob](https://tc39.es/ecma262/2026/multipage/control-abstraction-objects.html#sec-newpromisereactionjob): kết quả hoặc lỗi từ handler đi vào Promise kế tiếp như thế nào.
