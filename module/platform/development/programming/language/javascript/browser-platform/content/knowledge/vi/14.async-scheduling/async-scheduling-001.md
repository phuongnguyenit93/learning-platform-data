# Event loop, task, microtask và cơ hội render

> **Trọng tâm bài học:** Đọc thứ tự thực thi bằng quan hệ trước/sau được bảo đảm và tách nó khỏi việc cập nhật DOM hay trình bày điểm ảnh. **Nguyên tắc cốt lõi:** Chỉ kết luận trong phạm vi giả định đã công bố; timer, microtask và callback animation frame không phải biên nhận rằng người dùng đã thấy một trạng thái giao diện.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt lời gọi đồng bộ, task, microtask checkpoint và cơ hội render trong một trang Window.
- Lập quan hệ thứ tự từng phần cho Promise reaction, microtask lồng và timer mà không tự thêm tổng thứ tự.
- Giải thích vì sao một lần gán DOM hoặc một lần callback rAF không chứng minh paint đã hoàn tất.
- Thiết kế nhật ký hữu hạn, chỉ đối chiếu các marker và quan hệ mà ứng dụng thực sự công bố.
- Bảo vệ trạng thái giao diện bằng quyền sở hữu lượt khi hủy, đặt lại hoặc thay lượt.
- Phân loại bằng chứng từ hàm thuần, controlled mock, trình duyệt, hiển thị và công nghệ hỗ trợ.

## 1. Bài toán: đã đổi DOM nhưng người dùng chưa thấy

Một nút “Tạo bản xem trước” có thể đổi chữ thành “Đang xử lý”, tính kết quả rồi đổi ngay thành “Hoàn tất”. Khi đọc mã, ta thấy ba bước. Khi nhìn màn hình, người dùng có thể chỉ thấy trạng thái cuối. Chữ trung gian đã từng tồn tại trong DOM không đồng nghĩa với việc một khung hình chứa chữ đó đã được trình bày.

Bài này xây dựng cách đọc luồng xử lý của **JavaScript chạy trong trang trình duyệt**. Mục tiêu không phải học thuộc một chuỗi từ khóa, mà trả lời được ba câu hỏi khi giao diện có DOM, sự kiện và xử lý bất đồng bộ:

- Đoạn nào đang chạy ngay trong lời gọi hiện tại?
- Công việc nào đã được hẹn lại, và nó phải chờ điều kiện gì?
- Bằng chứng nào chỉ nói về thứ tự callback, bằng chứng nào mới liên quan đến hiển thị?

Bạn cần biết hàm, closure, mảng, Promise cơ bản, `addEventListener()` và cách sửa `textContent`. Không cần máy chủ, thư viện hay dữ liệu thật. Phòng thực hành phía dưới là một tệp HTML ngoại tuyến, có số callback hữu hạn, không tự chạy lặp, không gửi mạng và không lưu dữ liệu.

Sau bài học, bạn nên có thể tự vẽ các quan hệ “phải trước”, nhận ra một thứ tự chỉ được quan sát tình cờ và tránh dùng microtask như lời hứa “trình duyệt đã vẽ”.

## 2. Bốn lớp khái niệm không nên gộp làm một

### 2.1. Hàm đang chạy và call stack

Khi một hàm gọi hàm khác, lời gọi mới nằm trong luồng đồng bộ hiện tại. Một hàm mang tên `prepareAsync` vẫn có thể làm việc đồng bộ; tên không tạo ra lịch chạy riêng.

Trong các ví dụ bình thường của bài, không có hộp thoại modal, thuật toán quay vòng lồng nhau hay lời gọi host đặc biệt. Một callback được xếp lịch sẽ không chen ngang giữa hai câu lệnh đồng bộ liền nhau chỉ vì đến hạn. Tuy vậy, mã đồng bộ **có thể gọi mã của ứng dụng khác ngay lập tức**, chẳng hạn gọi một callback được truyền vào hoặc dùng `dispatchEvent()`. “Không bị timer chen ngang” không có nghĩa là “không thể có gọi lại đồng bộ”.

Một cách đọc thực tế:

1. Theo các lời gọi trực tiếp trước.
2. Đánh dấu nơi chỉ đăng ký công việc tương lai.
3. Chỉ theo công việc tương lai khi luồng hiện tại đã nhường lại theo cơ chế tương ứng.
4. Không tự suy từ chữ “callback” rằng công việc đó là task mới.

### 2.2. Task

Task là đơn vị công việc của host trình duyệt. Khi nói “task từ timer” hoặc “task từ tương tác người dùng”, ta đang nói cả nguồn tạo công việc, không chỉ một hàm nằm trong JavaScript.

Không có một hàng FIFO toàn cục đơn giản bao trùm mọi nguồn công việc của trình duyệt. Task source và việc chọn task queue là những phần cần phân biệt. Trong bài này, từ “macrotask” chỉ là cách gọi không chính thức đôi khi bạn gặp ở tài liệu khác; thuật ngữ dùng nhất quán ở đây là **task**.

### 2.3. Microtask

Microtask được xử lý tại microtask checkpoint. Nó không phải một luồng nền. Một callback `queueMicrotask()` vẫn có thể chiếm thời gian của luồng JavaScript đang phục vụ giao diện.

Trong trình duyệt, các reaction của Promise được HTML đưa vào microtask queue. Đó là sự phối hợp giữa ngôn ngữ ECMAScript và môi trường web, không phải lý do để lấy lịch chạy của một môi trường khác làm bằng chứng cho trang HTML.

### 2.4. Cơ hội render

Cơ hội render không phải dấu phân cách bắt buộc sau mỗi callback. DOM, tính style/layout, xử lý animation frame và trình bày điểm ảnh là những việc khác nhau.

Theo [mô hình event loop của HTML](https://html.spec.whatwg.org/multipage/webappapis.html#event-loop-processing-model), trình duyệt chọn task có thể chạy, thực hiện checkpoint, đồng thời điều phối công việc render theo cơ hội phù hợp. Bản Living Standard được đối chiếu cho bài mô tả việc xếp task từ rendering task source. Vì vậy, sơ đồ cố định “một task, hết microtask, luôn vẽ một frame” không phải mô hình chính xác.

Checkpoint lấy microtask theo thứ tự hàng đợi; công việc mới được thêm trong checkpoint còn có thể được xử lý trong chính checkpoint đó. Promise job được HTML nối vào cơ chế này. Cơ hội render phụ thuộc điều kiện trang và trình duyệt; không suy được số lần trình bày từ số lần gán DOM. Các quy tắc đó đủ để xây dựng quan hệ trước/sau của lab, nhưng không cho một tổng thứ tự giữa timer và animation frame.

> Cách dùng mô hình: xem task, checkpoint và render như các **điểm điều phối có điều kiện**, không như chiếc đồng hồ có ba kim luôn quay theo nhịp cố định.

## 3. Đăng ký công việc không phải thực hiện công việc

Xét ví dụ hữu hạn sau, chạy một lần trong script của trang:

```js
const trace = [];

trace.push("A");

const ready = new Promise((resolve) => {
  trace.push("executor");
  resolve("xong");
});

ready.then(() => {
  trace.push("reaction");
  console.log(trace.join(" → "));
});

trace.push("B");
```

Kết quả dự kiến của dòng log:

```text
A → executor → B → reaction
```

Lập luận:

- Việc gọi constructor Promise bao gồm gọi executor. Phần `trace.push("executor")` không được chuyển sang luồng nền.
- `resolve("xong")` không gọi ngay handler mà sau này bạn đưa cho `.then()`.
- `ready.then(...)` đăng ký reaction cho Promise đã fulfilled.
- `trace.push("B")` vẫn thuộc luồng đồng bộ đang chạy.
- Reaction đọc mảng sau những bước đó.

Đối chiếu [thuật toán Promise constructor và Promise reactions của ECMAScript](https://tc39.es/ecma262/multipage/control-abstraction-objects.html#sec-promise-constructor). Sự khác nhau giữa executor và reaction quan trọng hơn câu nói chung chung “Promise chạy sau”.

Không lấy ví dụ này để kết luận mọi Promise callback trên trang đều chạy ngay sau `B`. Một Promise pending phải có kết quả trước khi reaction tương ứng được đưa đi chạy; Promise liên quan đến thenable còn có bước trung gian. Ví dụ chỉ dùng một giá trị chuỗi và một Promise thường, không có các điều kiện đó.

### Một bảng dự đoán trước khi chạy

| Đoạn mã | Ngay trong luồng hiện tại? | Điều cần chờ |
| --- | --- | --- |
| Gọi hàm thông thường | Có | Theo chính các lời gọi của hàm |
| Executor của `new Promise(executor)` | Có | Constructor gọi nó |
| Handler của `fulfilledPromise.then(handler)` | Không gọi ngay tại dòng đăng ký | Promise reaction được điều phối |
| Callback `queueMicrotask(handler)` | Không gọi ngay tại dòng đăng ký | Checkpoint thích hợp |
| Callback `setTimeout(handler, 0)` | Không gọi ngay tại dòng đăng ký | Cơ chế timer và task được chạy |
| Callback `requestAnimationFrame(handler)` | Không gọi ngay tại dòng đăng ký | Lượt xử lý animation frame phù hợp |

Bảng phân loại **cơ chế gọi**, không đo độ trễ. Chữ “không ngay” không có nghĩa là “sẽ chậm một số mili giây cố định”.

## 4. Dùng quan hệ trước/sau thay vì đoán một hàng log duy nhất

Trong giao diện thực tế, một kết quả hợp lệ thường là **partial order**, tức một tập quan hệ thứ tự từng phần. Ta có thể biết `A` phải trước `B`, nhưng chưa có cơ sở để chọn `C` trước hay sau `D`.

Ví dụ một lần xử lý:

```js
function makeTrace(write) {
  write("S1");

  queueMicrotask(() => {
    write("M1");
    queueMicrotask(() => write("M2"));
  });

  Promise.resolve().then(() => write("P1"));

  setTimeout(() => write("T1"), 0);

  requestAnimationFrame(() => write("R1"));

  write("S2");
}
```

Giả định cho ví dụ:

- Gọi `makeTrace` từ một handler bình thường trong trang đang hoạt động.
- `write` chỉ ghi dữ liệu/DOM, không mở hộp thoại, không chạy thuật toán lồng nhau.
- API không bị thay thế, callback không ném lỗi, không hủy lượt.
- Promise ở đây là Promise gốc đã fulfilled bằng `undefined`, không phải thenable từ bên ngoài.

Quan hệ có thể suy ra trong phạm vi đó:

```text
S1 → S2 → M1 → P1 → M2
                         ├→ T1
                         └→ R1
```

Vì sao `P1` lại trước `M2`? Khi `M1` bắt đầu, `P1` đã được xếp. `M1` chỉ lúc ấy mới thêm `M2` vào cuối microtask queue. “Microtask sinh từ microtask” không có quyền nhảy lên đầu.

Điều sơ đồ **không** kết luận:

- `T1` luôn trước `R1`.
- `R1` luôn trước `T1`.
- Có một frame đã hiển thị giữa `M2` và callback tiếp theo.
- Tất cả trạng thái do `write` tạo ra đều xuất hiện trên màn hình.

Một test tự chốt `S1,S2,M1,P1,M2,T1,R1` làm đáp án duy nhất đã áp thêm điều kiện mà ví dụ không công bố. Đổi test không có nghĩa là nới lỏng chất lượng: test phải chặt với điều được bảo đảm, và im lặng về điều chưa được bảo đảm.

### Sơ đồ ra quyết định của bộ quan sát

Sơ đồ sau mô tả **chính sách của lab**, không mô phỏng toàn bộ event loop. Các nhánh timer/frame không bị buộc vào một thứ tự tương đối; cạnh đi vào bước đối chiếu chỉ nói rằng lab cần đủ hai cờ hoàn tất.

```mermaid
flowchart TD
  A["Bấm chạy lượt mới"] --> B["Thu hồi quyền lượt cũ và xóa trace"]
  B --> C{"Đủ API của lab?"}
  C -->|"Không"| D["Báo chưa chạy, không tạo lịch giả"]
  C -->|"Có"| E["Tạo run riêng và ghi phần đồng bộ"]
  E --> F["Xếp microtask, timer và frame hữu hạn"]
  F --> G["Callback được gọi"]
  G --> H{"Run còn là chủ sở hữu?"}
  H -->|"Không"| I["Bỏ qua, không sửa giao diện"]
  H -->|"Có"| J["Ghi marker và trạng thái riêng của lượt"]
  J --> K{"Đã có cả timer tail và frame?"}
  K -->|"Chưa"| L["Tiếp tục chờ, vẫn cho hủy hoặc đặt lại"]
  L --> G
  K -->|"Rồi"| M["Đối chiếu tập marker và các cạnh đã khai báo"]
  M --> N["Báo kết quả callback, không chứng nhận paint"]
  L -->|"Người dùng hủy"| O["Thu hồi quyền, dọn handle và giữ trace dở"]
  O --> P["Báo hủy, không nghiệm thu lượt dở"]
```

## 5. Render: sửa dữ liệu, sửa DOM và thấy điểm ảnh là ba kết luận

### 5.1. Giá trị DOM có thể đọc được trước khi người dùng nhìn thấy

Giả sử trong cùng một handler:

```js
message.textContent = "Đang chuẩn bị";
message.textContent = "Đã chuẩn bị";
```

Sau câu lệnh thứ hai, đọc `message.textContent` cho giá trị cuối. Điều này không ghi lại một bằng chứng rằng trạng thái đầu từng được trình bày. Nhật ký có thể lưu cả hai lần gán, nhưng người dùng không đọc nhật ký JavaScript ở tốc độ của callback.

Từ đó có hai yêu cầu thiết kế khác nhau:

- Nếu chỉ cần giữ dữ liệu đúng, một cập nhật cuối có thể là đủ.
- Nếu sản phẩm cần người dùng nhận biết tiến trình, phải thiết kế tác vụ và phép đo phù hợp. Không thêm `Promise.resolve()` rồi tuyên bố chữ “Đang chuẩn bị” đã được nhìn thấy.

### 5.2. Timer không phải lời hẹn đúng giờ

`setTimeout(fn, 0)` không tương đương `fn()`, cũng không bảo đảm trễ đúng 0 ms hay bảo đảm paint trước `fn`. Timer có thể bị trì hoãn. Các quy tắc timer lồng nhau còn có giới hạn độ trễ tối thiểu riêng.

Trong lab, timer chỉ tạo một nguồn callback khác để quan sát. Không dùng thời điểm của nó làm deadline nghiệp vụ, không lấy timer làm dụng cụ đo tần số màn hình. Xem [HTML Timers](https://html.spec.whatwg.org/multipage/timers-and-user-prompts.html#timers).

### 5.3. requestAnimationFrame không có nghĩa “đã paint xong”

`requestAnimationFrame()` đăng ký callback cho việc xử lý animation frame. Nó là điểm phù hợp để chuẩn bị một cập nhật hình ảnh theo nhịp render, không phải biên nhận xác nhận người dùng đã nhìn thấy frame.

Callback rAF vẫn cần ngắn. Công việc nặng đặt trong callback đó không tự rời main thread. Việc gọi rAF lồng nhau cũng không biến thành bảo đảm rằng hai ảnh khác nhau chắc chắn đã tới mắt người dùng.

Lab chỉ đăng ký **một** callback rAF cho một lượt. Không có animation vô hạn hay phép đếm FPS. Khi trang bị ẩn hoặc bị giới hạn hoạt động, callback có thể tới muộn; nút hủy và đặt lại không phải chờ rAF. Xem [HTML Animation frames](https://html.spec.whatwg.org/multipage/imagebitmap-and-animations.html#animation-frames).

### 5.4. Đừng biến mô hình học tập thành bộ lập lịch tự viết

Không cần mô phỏng toàn bộ trình duyệt để kiểm tra bộ kiểm thứ tự của mình. Ngược lại, một microtask queue giả chỉ chứng minh test harness của bạn chạy theo lịch bạn cho nó. Nó không chứng minh trình duyệt triển khai giống harness, không đo style/layout, không đo paint và không đo khả năng đáp ứng.

Cách làm gọn hơn là kiểm tra riêng:

- Hàm thuần: có nhận đúng các trace hợp lệ và loại trace sai không?
- Bộ điều khiển: có từ chối callback của lượt đã hủy không?
- Trình duyệt: trace thật và trạng thái hiển thị có khớp giới hạn đã công bố không?
- Công nghệ hỗ trợ: thông báo có được tiếp nhận rõ ràng không?

## 6. Ví dụ hoàn chỉnh: ghi thứ tự callback mà không giả làm máy đo paint

### 6.1. Dữ kiện và hợp đồng

Bạn tạo một trang với ba nút:

- **Chạy lượt mới:** bỏ quyền của lượt cũ, xóa trace và tạo một lượt có tám marker.
- **Hủy lượt:** bỏ callback timer/rAF còn có thể hủy; các microtask đã xếp chỉ được phép tự bỏ qua.
- **Đặt lại:** hủy quyền cập nhật, xóa trace và đưa trang về trạng thái ban đầu.

Tám marker của một lượt hoàn tất:

| Marker | Nơi ghi |
| --- | --- |
| `S1` | Đầu handler chạy lượt |
| `S2` | Cuối phần đồng bộ của handler |
| `M1` | Microtask đăng ký trực tiếp |
| `P1` | Reaction của Promise đã fulfilled |
| `M2` | Microtask được `M1` xếp thêm |
| `T1` | Callback timer |
| `TM` | Microtask được callback timer xếp |
| `R1` | Callback animation frame |

Đầu ra gồm nhật ký thứ tự, ô “giá trị DOM mới nhất” và kết quả đối chiếu quan hệ. Ô DOM mới nhất chỉ là một chuỗi được thay tại mỗi marker, **không phải ảnh chụp từng frame**.

Lượt chỉ báo hoàn tất khi đã đi qua cả `TM` và `R1`. Nếu rAF chưa tới, trang chờ nhưng không chạy thêm công việc lặp. Người dùng có thể hủy hoặc đặt lại. Không tự kết luận lỗi sau một số mili giây tùy ý.

### 6.2. Tệp HTML đầy đủ

Lưu toàn bộ khối sau thành `event-loop-lab.html`, mở bằng trình duyệt hiện đại và để tab hiện ra trong lượt đầu. Đây là dữ liệu minh họa ngoại tuyến. Không thêm vòng lặp làm nghẽn trang để “thấy rõ hơn”.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Quan sát task và microtask</title>
  <style>
    body {
      margin: 2rem auto;
      padding: 0 1rem;
      max-width: 52rem;
      font: 1rem/1.6 system-ui, sans-serif;
      color: #172033;
      background: #f7f8fa;
    }
    button { font: inherit; padding: .5rem .8rem; margin: .2rem; }
    button:focus-visible { outline: 3px solid #1859b3; outline-offset: 3px; }
    section { margin-block: 1.5rem; }
    .box { border: 1px solid #59677d; padding: 1rem; background: white; }
    code { overflow-wrap: anywhere; }
    li { margin-block: .2rem; }
  </style>
</head>
<body>
  <h1>Quan sát callback, không suy đoán paint</h1>
  <p id="help">
    Mỗi lượt có tám marker hữu hạn. Đổi DOM không có nghĩa mỗi giá trị
    đã được hiển thị thành một frame. Không có gửi mạng hay lưu dữ liệu.
  </p>

  <div aria-describedby="help">
    <button type="button" id="run">Chạy lượt mới</button>
    <button type="button" id="cancel">Hủy lượt</button>
    <button type="button" id="reset">Đặt lại</button>
  </div>

  <p id="status" role="status" aria-atomic="true">Chưa có lượt chạy.</p>

  <section aria-labelledby="preview-title">
    <h2 id="preview-title">Giá trị DOM mới nhất</h2>
    <p class="box" id="preview">Chưa có marker.</p>
  </section>

  <section aria-labelledby="trace-title">
    <h2 id="trace-title">Nhật ký callback</h2>
    <p>Thứ tự số là thứ tự ghi. Danh sách không phải live region.</p>
    <ol id="trace"></ol>
  </section>

  <section aria-labelledby="report-title">
    <h2 id="report-title">Đối chiếu quan hệ trước/sau</h2>
    <p class="box" id="report">Chưa có kết quả.</p>
  </section>

  <script>
    "use strict";

    const runButton = document.getElementById("run");
    const cancelButton = document.getElementById("cancel");
    const resetButton = document.getElementById("reset");
    const status = document.getElementById("status");
    const preview = document.getElementById("preview");
    const trace = document.getElementById("trace");
    const report = document.getElementById("report");

    const required = ["S1", "S2", "M1", "P1", "M2", "T1", "TM", "R1"];
    const edges = [
      ["S1", "S2"],
      ["S2", "M1"],
      ["M1", "P1"],
      ["P1", "M2"],
      ["M2", "T1"],
      ["M2", "R1"],
      ["T1", "TM"]
    ];

    let active = null;
    let nextId = 1;

    function checkTrace(labels) {
      if (labels.length !== required.length ||
          new Set(labels).size !== required.length ||
          !required.every((label) => labels.includes(label))) {
        return { ok: false, text: "Thiếu, lặp hoặc có marker ngoài hợp đồng." };
      }

      const index = new Map(labels.map((label, i) => [label, i]));
      const broken = edges.filter(([a, b]) => index.get(a) >= index.get(b));

      if (broken.length > 0) {
        return {
          ok: false,
          text: "Quan hệ chưa đúng: " +
            broken.map(([a, b]) => a + " trước " + b).join("; ")
        };
      }

      return {
        ok: true,
        text: "Các quan hệ đã khai báo đều đúng. Không kiểm thứ tự T1 với R1."
      };
    }

    function invalidate() {
      const old = active;
      active = null;

      if (!old) return;

      if (old.timerId !== null) {
        clearTimeout(old.timerId);
        old.timerId = null;
      }
      if (old.frameId !== null) {
        cancelAnimationFrame(old.frameId);
        old.frameId = null;
      }
    }

    function mark(run, label, detail) {
      if (active !== run) return false;

      run.labels.push(label);
      const item = document.createElement("li");
      item.textContent = label + " — " + detail;
      trace.append(item);
      preview.textContent = label + " của lượt " + run.id;
      return true;
    }

    function finishIfReady(run) {
      if (active !== run || !run.timerTailDone || !run.frameDone) return;

      const result = checkTrace(run.labels);
      report.textContent = result.text +
        " Đây là đối chiếu callback, không phải chứng nhận paint.";
      status.textContent = "Lượt " + run.id + " đã ghi đủ marker. " +
        (result.ok ? "Đối chiếu quan hệ đạt." : "Cần xem lại trace.");
      active = null;
    }

    function start() {
      invalidate();
      trace.replaceChildren();
      preview.textContent = "Chưa có marker.";
      report.textContent = "Đang chờ đủ callback của lượt mới.";

      const supported =
        typeof queueMicrotask === "function" &&
        typeof requestAnimationFrame === "function" &&
        typeof cancelAnimationFrame === "function" &&
        typeof Promise === "function";

      if (!supported) {
        status.textContent = "Thiếu API cần cho lab. Không thay bằng lịch giả.";
        report.textContent = "Chưa chạy: môi trường thiếu API.";
        return;
      }

      const run = {
        id: nextId++,
        labels: [],
        timerId: null,
        frameId: null,
        timerTailDone: false,
        frameDone: false
      };
      active = run;
      status.textContent = "Đang chạy lượt " + run.id +
        ". Có thể hủy hoặc đặt lại nếu callback frame chưa tới.";

      mark(run, "S1", "bắt đầu phần đồng bộ");

      queueMicrotask(() => {
        if (!mark(run, "M1", "microtask đăng ký trực tiếp")) return;

        queueMicrotask(() => {
          mark(run, "M2", "microtask được M1 xếp thêm");
        });
      });

      Promise.resolve().then(() => {
        mark(run, "P1", "reaction của Promise đã fulfilled");
      });

      run.timerId = setTimeout(() => {
        if (active !== run) return;
        run.timerId = null;
        mark(run, "T1", "callback timer, không đo độ trễ");

        queueMicrotask(() => {
          if (!mark(run, "TM", "microtask từ callback timer")) return;
          run.timerTailDone = true;
          finishIfReady(run);
        });
      }, 0);

      run.frameId = requestAnimationFrame(() => {
        if (active !== run) return;
        run.frameId = null;
        mark(run, "R1", "callback animation frame, không phải sau paint");
        run.frameDone = true;
        finishIfReady(run);
      });

      mark(run, "S2", "kết thúc phần đồng bộ");
    }

    runButton.addEventListener("click", start);

    cancelButton.addEventListener("click", () => {
      const hadActive = active !== null;
      invalidate();
      status.textContent = hadActive
        ? "Đã hủy quyền cập nhật của lượt đang chạy."
        : "Hiện không có lượt đang chạy.";
      if (hadActive) {
        report.textContent = "Lượt bị hủy: không kết luận thiếu callback là lỗi.";
      }
    });

    resetButton.addEventListener("click", () => {
      invalidate();
      trace.replaceChildren();
      preview.textContent = "Chưa có marker.";
      report.textContent = "Chưa có kết quả.";
      status.textContent = "Đã đặt lại. Chưa có lượt chạy.";
    });

    document.addEventListener("visibilitychange", () => {
      if (active === null) return;
      status.textContent = "Lượt " + active.id + " chưa đủ callback. " +
        (document.hidden
          ? "Trang đang ẩn; không suy thời hạn từ callback còn thiếu."
          : "Trang đang hiện; có thể tiếp tục chờ, hủy hoặc đặt lại.");
    });

    window.addEventListener("pagehide", invalidate);
  </script>
</body>
</html>
```

### 6.3. Vì sao bộ kiểm không chọn T1 hay R1 làm người thắng?

Hãy so hai trace giả định:

```text
S1 S2 M1 P1 M2 T1 TM R1
S1 S2 M1 P1 M2 R1 T1 TM
```

Cả hai đều đáp ứng bộ quan hệ của lab. Nếu lần mở trang của bạn chỉ cho trace đầu, dữ liệu đó vẫn không biến trace đầu thành quy luật toàn web.

Trong ví dụ này, `TM` được xếp từ timer. Bộ kiểm chỉ yêu cầu `T1` trước `TM`, không dùng bộ kiểm làm mô phỏng đầy đủ tất cả lịch hợp lệ của trình duyệt. Một bộ kiểm theo điều kiện cần có thể chấp nhận dữ liệu giả mà môi trường thật không tạo ra; đó là lý do ta gọi nó **bộ đối chiếu các quan hệ đã khai báo**, không gọi là trình xác minh mọi event loop.

Giá trị cuối trong ô DOM mới nhất thường tương ứng marker cuối của trace hoàn tất. Bạn có thể tự đọc bằng Console sau khi lượt xong. Phép đọc này chứng minh giá trị DOM tại thời điểm đọc, không chứng minh số frame đã paint trước đó.

### 6.4. Quyền cập nhật khác quyền hủy công việc

`invalidate()` đặt `active = null` **trước** khi dọn handle. Mọi callback của lượt giữ cùng đối tượng `run`. Điều kiện `active !== run` làm nó mất quyền sửa giao diện khi người dùng bắt đầu lượt khác, hủy hoặc đặt lại.

Không có API chung trong lab để lấy lại một Promise reaction hoặc microtask đã xếp. Vì vậy:

- Timer/rAF chưa chạy được hủy bằng handle khi còn phù hợp.
- Microtask cũ vẫn có thể được gọi, nhưng nó kiểm tra quyền rồi bỏ qua.
- Không dùng riêng việc xóa trace để coi callback cũ đã biến mất.
- Không dùng chung mảng `labels` cho các lượt.

Trong thao tác người dùng thông thường, một lần bấm Hủy ở task sau thường không kịp xen vào chuỗi microtask đầu. Điều đó không làm guard thừa: guard diễn đạt hợp đồng sở hữu, bảo vệ cả trường hợp ứng dụng gọi đặt lại đồng bộ và ngăn callback timer/frame của lượt cũ ghi đè lượt mới.

### 6.5. Trạng thái tác vụ không phụ thuộc việc paint đủ tám giá trị

`finishIfReady()` dựa trên các callback và bộ quan hệ. Nó không đọc màu, không đếm frame và không dùng số dòng nhật ký làm “tốc độ render”.

Một lượt hoàn tất chỉ ghi tám `li`; lượt mới xóa danh sách cũ. Không có chuỗi microtask tự nuôi vô hạn. Nút Chạy luôn tạo lượt mới thay vì chồng nhiều chủ sở hữu lên một vùng báo cáo.

Vùng `role="status"` chỉ báo mốc tác vụ. Nhật ký không phải live region để tránh yêu cầu trình đọc màn hình thông báo tám dòng kỹ thuật. Cách tiếp nhận thực tế vẫn cần kiểm tra bằng trình đọc màn hình; thuộc tính ARIA không phải bằng chứng rằng thử nghiệm đó đã chạy.

### 6.6. Ba lựa chọn thiết kế và các nhánh nghiệm thu

1. **Lưu chuỗi marker thay vì giữ object DOM sống.** Bộ kiểm nhận mảng nhãn và kiểm số lượng, tính duy nhất cùng các cạnh. Nhờ vậy, dữ liệu thiếu/lặp có lý do không đạt cụ thể; không cần nhìn screenshot hoặc tin vào thời điểm mở rộng object trong Console.
2. **Tách điều kiện hoàn tất khỏi thời gian chờ.** Hai cờ `timerTailDone`/`frameDone` phù hợp với sản phẩm đầu ra là trace của tám callback. Nếu trang ẩn làm frame chưa tới, trạng thái đúng là “chưa đủ callback” và cho hủy, không tự gán một timeout tùy ý thành kết luận trình duyệt sai.
3. **Thu hồi quyền trước khi dọn handle.** Danh tính `active`/`run` bảo vệ phần Promise/microtask không có handle hủy trong lab, đồng thời tránh lượt cũ ghi đè lượt mới. Dọn timer/frame và guard là hai lớp phục vụ hai mục tiêu khác nhau.

Các điều kiện đầu ra cần đối chiếu độc lập:

| Đầu vào / chuyển trạng thái | Đầu ra ứng dụng cần có | Giới hạn kết luận |
| --- | --- | --- |
| Đủ tám marker, đúng các cạnh | Báo quan hệ đã khai báo đạt | Không xác minh mọi lịch native có thể có |
| Một marker bị lặp trong dữ liệu kiểm thuần | Bộ kiểm trả không đạt dù vài cạnh vẫn đúng | Không tự suy browser đã tạo trace này |
| Thiếu API trước khi nhận lượt | Báo chưa chạy, không báo hoàn tất | Không thay rAF bằng timeout rồi gọi kết quả tương đương |
| Hủy hoặc thay lượt trước callback cũ | Callback cũ không thay trace/report của lượt hiện tại | Không khẳng định Promise/microtask đã bị lấy khỏi queue |
| rAF chưa đến ở trang ẩn | Giữ chờ hữu hạn về số công việc, có đường hủy | Không có deadline hoặc bảo đảm paint |

## 7. Chọn microtask cho việc gì, không cho việc gì?

### 7.1. Một lần chốt dữ liệu ngắn sau nhiều lời gọi đồng bộ

Ví dụ sau chỉ gom một vài lần đổi cấu hình cục bộ. `commit` là hàm do trang sở hữu, nhận một bản sao nông của dữ liệu đơn giản:

```js
function createDraftCommitter(commit) {
  let draft = { title: "", level: "cơ bản" };
  let queued = false;

  function flush() {
    queued = false;
    commit({ ...draft });
  }

  return function update(patch) {
    draft = { ...draft, ...patch };
    if (!queued) {
      queued = true;
      queueMicrotask(flush);
    }
  };
}

const snapshots = [];
const update = createDraftCommitter((snapshot) => snapshots.push(snapshot));

update({ title: "DOM" });
update({ level: "ôn tập" });
update({ title: "DOM và sự kiện" });
```

Sau khi microtask đã chạy, dữ liệu mong đợi là một snapshot có `title: "DOM và sự kiện"` và `level: "ôn tập"`. Ví dụ được viết với ba lời gọi đồng bộ xác định; nó không hứa gom tất cả thay đổi ở mọi microtask, mọi task hay toàn bộ một frame.

Phạm vi cố ý nhỏ:

- Hàm không có đọc mạng, ghi storage hay cập nhật giao diện tự động.
- Các giá trị là chuỗi; bản sao nông không được quảng cáo là sao chép sâu.
- `commit` phải ngắn và trong ví dụ không gọi lại `update`.
- Nếu `commit` ném lỗi, ví dụ không có cơ chế retry. Một ứng dụng thật phải định nghĩa chính sách lỗi, không tự thêm vòng xếp lại vô hạn.
- Một lần `commit` không tương đương một lần paint.

Bài toán “gom thay đổi” khác bài toán “cho người dùng cơ hội tương tác”. Dùng cùng một công cụ cho hai mục tiêu mà không đổi hợp đồng thường tạo ra lỗi khó nhận biết.

### 7.2. await không phải máy chuyển công việc sang nền

Với `await Promise.resolve()`, phần tiếp diễn của hàm async được tiếp tục theo cơ chế Promise. Nó không tự tạo một task thường mới và không bảo đảm trình duyệt đã trình bày giao diện trước phần tiếp diễn.

Không thử chứng minh bằng một vòng lặp rất lớn. Chỉ cần hỏi: sau điểm `await` là công việc gì, nó chạy trên agent nào, và điều kiện nào cho phép hệ thống xử lý đầu vào hoặc render? Nếu câu trả lời chỉ là “đã thêm async”, thiết kế chưa đủ rõ.

Với tác vụ CPU thực sự lớn, cần chiến lược chia nhỏ và ngân sách công việc hoặc worker phù hợp. Bài này không xây bộ lập lịch cho tải lớn; lab cố ý nhỏ để quan sát thứ tự chứ không gây nghẽn.

### 7.3. Không tạo chuỗi microtask không có điểm dừng

Một microtask có thể xếp microtask khác. Vì thế tính ngắn của từng callback chưa đủ nếu toàn chuỗi cứ tiếp tục phát sinh công việc. Chính **khối lượng tổng trước khi trả lại quyền điều phối** mới ảnh hưởng trải nghiệm.

Ở bài này, các nhánh đều hữu hạn:

- Lượt lab: một microtask trực tiếp, một reaction Promise, một microtask con và một microtask từ timer.
- Bộ gom dữ liệu: một lần flush cho nhóm ba cập nhật đồng bộ đã cho.
- Không polling bằng Promise, không timer tự gọi mãi, không thử nghiệm làm đông trang.

Khi đánh giá một thư viện, tìm điều kiện kết thúc và quyền hủy, không chỉ tìm từ khóa `queueMicrotask`.

## 8. Tự kiểm tra trên trình duyệt bằng đúng loại bằng chứng

### 8.1. Ma trận thử nghiệm cho lab

Bảng dưới là **kế hoạch thử**, không phải kết quả đã quan sát trên máy của người đọc.

| Ca | Thao tác có kiểm soát | Điều đối chiếu | Không kết luận |
| --- | --- | --- | --- |
| Lượt cơ bản | Mở tab hiện, bấm Chạy | Có đủ tám marker, quan hệ đạt | Mỗi marker đã paint |
| Thứ tự microtask | Xem nhóm sau S2 | M1, P1, M2 theo hợp đồng | Mọi Promise khác có cùng vị trí |
| Hai nguồn callback | So T1 với R1 qua vài lượt | Cả hai nằm sau M2; ghi điều đã thấy | Thứ tự quan sát là bắt buộc |
| Timer tail | Xem T1 và TM | T1 đứng trước TM | Timer chạy đúng 0 ms |
| Lượt mới | Bấm Chạy lại khi còn chờ | Nhật ký thuộc một lượt mới | Callback cũ đã bị tháo khỏi mọi queue |
| Hủy | Hủy khi còn chờ callback | Không còn cập nhật từ lượt đã hủy | Phải thấy hủy xen được vào microtask đầu |
| Đặt lại | Đặt lại rồi đợi | Trace rỗng, ô xem trước không bị lượt cũ sửa | Mọi tài nguyên trình duyệt đã được giải phóng |
| Trang ẩn | Chuyển tab sau khi chạy, quay lại | Trạng thái và trace vẫn đúng quyền sở hữu | Có deadline rAF khi trang ẩn |
| Bàn phím | Tab đến nút rồi Enter/Space | Nút vận hành theo hành vi native, focus dễ thấy | Mock click chứng minh bàn phím |
| Trình đọc màn hình | Đọc cấu trúc và chạy một lượt | Nghe mốc tác vụ, chủ động đọc trace | Sự hiện diện role đã chứng minh lời đọc |

Không yêu cầu phải quan sát được cả hai thứ tự giữa timer và frame. Không thấy một thứ tự trong nhiều lần chạy không chứng minh thứ tự đó không thể xảy ra; ngược lại, ghi nhận một trace lạ cần giữ lại môi trường và điều kiện trước khi sửa code.

### 8.2. Ghi bằng chứng có thể tái hiện

Một bản ghi hữu ích gồm:

- Trình duyệt/phiên bản và hệ điều hành đã dùng.
- Tab có hiện không, có DevTools breakpoint hay điều kiện làm tạm dừng không.
- Cách kích hoạt: thao tác bàn phím thật, chuột thật hay lời gọi script.
- Trace dạng văn bản và trạng thái báo cáo.
- Kỳ vọng cụ thể bị vi phạm: thiếu marker, lặp marker hay cạnh trước/sau nào sai.
- Phần chưa kiểm tra: paint, màn hình, công nghệ hỗ trợ.

Console có thể cung cấp văn bản, nhưng mở rộng một object được log từ trước dễ khiến bạn nhìn giá trị tại lúc mở. Với thông tin thứ tự, chụp các chuỗi hoặc bản sao giá trị vào lúc ghi sẽ dễ đọc hơn một object tiếp tục bị sửa.

DevTools Performance có thể giúp đối chiếu task và công việc render trong một lần chạy. Công cụ đó cũng có chi phí và cách hiển thị riêng. Bằng chứng “trace có S1 rồi M1” và bằng chứng “có hoạt động render giữa hai mốc” phải được ghi riêng, không đổi tên một loại thành loại kia.

### 8.3. Kiểm thử logic không thay thế trình duyệt

Với `checkTrace()`, có thể truyền trực tiếp các mảng giả:

- Hai trace minh họa ở mục 6.3 phải đạt.
- Thiếu `R1`, lặp `M1` hoặc có marker lạ phải không đạt.
- Đưa `P1` trước `M1` phải không đạt trong hợp đồng của lab.
- Đưa `T1` trước `M2` phải không đạt.
- Đưa `TM` trước `T1` phải không đạt.

Đó là test hàm thuần, hoàn toàn không cần giả vờ triển khai event loop.

Có thể kiểm tra guard sở hữu bằng cách tự gọi callback đã lưu sau khi đặt lại, với bộ DOM giả cho ứng dụng. Kết quả chỉ chứng minh guard và các lệnh cập nhật của ứng dụng. Nếu bạn cấp cho harness thứ tự M1, P1, M2 rồi harness trả đúng thứ tự ấy, đó không phải phép kiểm thuật toán microtask native.

Tương tự, chạy phần JavaScript với Node có ích cho cú pháp và một số logic thuần. Node không cung cấp bằng chứng về task render, DOM của Window, rAF hay lời đọc của công nghệ hỗ trợ trong trình duyệt.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách hiểu sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
| --- | --- | --- |
| Đã gán loading nhưng mắt chỉ thấy kết quả cuối | Đồng nhất một lần gán DOM với một ảnh đã trình bày; trace không chứa bằng chứng paint | Ghi riêng các lần đổi DOM và quan sát hiển thị; không thêm Promise như bảo đảm paint |
| Cho rằng setTimeout 0 gọi ngay | Nhầm đăng ký timer với lời gọi trực tiếp; test áp deadline không có trong hợp đồng | Dự đoán thứ tự phần đồng bộ trước; chỉ dùng timer như nguồn callback bất đồng bộ |
| Test rAF/timer chập chờn | Test cố định thứ tự giữa hai cơ chế mà ví dụ không bảo đảm | Chỉ assert các cạnh của lab; lưu thứ tự quan sát cùng điều kiện tab |
| Đoán M2 trước P1 vì M2 viết trong M1 | Theo vị trí mã thay vì thời điểm enqueue; bỏ qua P1 đã có trong queue | Vẽ queue trước và sau lúc M1 thêm M2; giữ P1 trước M2 trong đúng giả định |
| Bọc CPU trong Promise mà trang vẫn chậm | Executor gọi đồng bộ và reaction không chuyển CPU sang agent khác | Xác định đoạn công việc chạy ở đâu rồi thiết kế chia nhỏ/worker phù hợp; lab không tạo tải lớn để chứng minh |
| Dùng await để “đợi paint” | Promise fulfillment chỉ là điều kiện tiếp diễn, không là xác nhận trình bày | Đặt tên đúng điều kiện chờ và đo trải nghiệm bằng phép quan sát riêng |
| Callback cũ ghi đè lượt mới | Chỉ xóa danh sách hoặc dùng chung mảng nhãn; mất ranh giới chủ sở hữu | Mỗi lượt có run object/mảng riêng và kiểm active trước mọi lệnh sửa |
| Cho rằng gọi hủy handle là hủy mọi callback | Promise/microtask không có handle hủy trong lab; callback được giữ trong harness vẫn gọi được | Kết hợp dọn timer/rAF với guard; kiểm riêng hành vi bỏ quyền bằng callback lưu sẵn |
| Trình đọc màn hình nhận quá nhiều dòng kỹ thuật | Biến toàn bộ logger thành live region; phản hồi tác vụ bị lẫn dữ liệu thô | Chỉ báo mốc ở status, để người học chủ động đọc trace rồi thử bằng AT thật |
| Trang ẩn chưa đủ callback bị báo lỗi thời gian | Dùng một mốc mili giây làm deadline rAF; ứng dụng báo lỗi sai loại | Hiện trạng thái chờ, cho hủy/đặt lại và không busy-wait |
| Khẳng định mỗi tab có event loop riêng | Suy kiến trúc agent/queue từ hình thức giao diện tab | Giới hạn kết luận vào Window/agent đang xét, đối chiếu định nghĩa host khi cần |
| Mock PASS được gọi là browser PASS | Harness nhận lịch chọn trước nên chỉ kiểm logic theo fixture, không có render native | Ghi tách test hàm thuần, controller mock, browser/hiển thị và AT; đánh dấu phần chưa chạy |

Không cần sửa tất cả vấn đề bằng một primitive. Timer, microtask, rAF và worker phục vụ các hợp đồng khác nhau. Chọn bằng yêu cầu tác vụ, không bằng primitive “nhanh nhất”.

## Bài thực hành

Mỗi bài là một nhiệm vụ độc lập trên dữ liệu hư cấu hoặc bản sao lab. Không làm tăng tải bằng vòng lặp lớn. Ghi dự đoán trước, kết quả sau và chỉ kết luận trong phạm vi đã thử.

### Bài 1. Vẽ queue của một lượt không bị hủy

**Đầu vào:** đúng `makeTrace` ở mục 4, gọi từ handler bình thường với API nguyên gốc và `write` không gây gọi lồng. Sau phần đồng bộ, M1 và P1 đã được đăng ký; timer và frame chưa được gọi.

**Yêu cầu:** viết queue ngay trước M1, queue còn chờ ngay sau M1 thêm M2, và chuỗi năm marker đầu. Giải thích tại sao P1 không bị M2 vượt; nêu một điều chưa được bảo đảm về T1/R1.

**Đầu ra:** hai mảng queue, một chuỗi marker và lời giải thích giới hạn. Không cần thực thi trình duyệt để lập luận.

### Bài 2. Kiểm bộ quan hệ, không kiểm screenshot

**Đầu vào:** hàm `checkTrace` và tập tám marker/các cạnh trong HTML lab. Viết năm ca độc lập: hai trace đạt khác thứ tự timer/frame và ba trace không đạt vì thiếu marker, lặp marker, sai quan hệ.

**Đầu ra:** năm mảng cụ thể, boolean mong đợi và lý do riêng cho từng ca. Bổ sung nhận xét: “đạt các cạnh” có chứng minh trace giả là một lịch native khả dĩ không?

### Bài 3. Phân tích callback đã mất quyền

**Đầu vào controlled harness:** bắt đầu A, giữ riêng các callback mà A đăng ký và chưa chạy chúng; gọi `start()` cho B ngay trong cùng lượt điều khiển của harness. Tại thời điểm đó B mới ghi `S1,S2`. Sau đó harness cố ý gọi microtask, Promise reaction, timer và rAF đã giữ của A trước khi chạy callback của B. Hàm hủy giả chỉ ghi nhận handle, không xóa tham chiếu callback mà test đang giữ.

**Yêu cầu:** ghi snapshot trace/report của B trước và sau các callback cũ; chỉ rõ vì sao mỗi đường của A không có quyền sửa. Phân loại guard và dọn handle theo tác dụng, đồng thời chỉ ra phần nào không có API hủy trực tiếp trong lab.

**Đầu ra:** hai snapshot, bảng đường callback/điều kiện chặn và một giới hạn của harness. Không coi lịch do harness cấp là hành vi browser thật.

### Bài 4. Phân loại báo cáo “loading không hiện”

**Đầu vào:** báo cáo “Console có ba lần cập nhật text, mắt chỉ thấy Hoàn tất”, chưa có phiên bản trình duyệt, trạng thái tab hay Performance recording.

**Yêu cầu:** viết ba giả thuyết không mặc định DOM lỗi; tách điều cần biết về thứ tự cập nhật khỏi điều cần biết về hiển thị. Đề xuất hai loại bằng chứng và một cách ghi lại thao tác bàn phím.

**Đầu ra:** ba giả thuyết có thể kiểm, dữ kiện còn thiếu, hai phép đo khác loại và điều Console không chứng minh. Không dùng `await Promise.resolve()` làm câu trả lời chắc chắn.

### Bài 5. Đổi hợp đồng của bộ gom dữ liệu

**Đầu vào:** `createDraftCommitter` nhận ba thay đổi chuỗi đồng bộ; yêu cầu mới là “mỗi thao tác người dùng phải có phản hồi nhìn thấy”. Chưa có deadline sản phẩm được phê duyệt hay số đo trên thiết bị đích.

**Yêu cầu:** viết hợp đồng mới bằng ngôn ngữ tác vụ, không chỉ đổi tên `commit` thành `render`. Nêu chủ sở hữu, chính sách hủy/thay lượt, dữ kiện hiệu năng cần đo và kế hoạch thử bàn phím/trang ẩn.

**Đầu ra:** bảng tối thiểu bốn điều kiện nghiệm thu, phần chưa đủ dữ kiện và lựa chọn nào còn phải thử trước khi cam kết. Không cần viết bộ lập lịch CPU.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

### Đáp án bài 1

- Ngay trước M1: `[M1, P1]`.
- Sau khi M1 đã được lấy ra để chạy và xếp M2: `[P1, M2]`.
- Năm marker đầu: `S1 → S2 → M1 → P1 → M2`.

P1 đã được xếp bởi `Promise.resolve().then(...)` khi phần đồng bộ chạy. M2 chỉ được thêm vào cuối queue trong M1. Vì thế quan hệ P1 trước M2 đến từ thứ tự enqueue, không phải một ưu tiên riêng cho Promise. Cả T1 lẫn R1 đứng sau M2 trong ví dụ có giả định đã nêu, nhưng không chọn được một thứ tự bắt buộc giữa chúng và không suy paint đã xảy ra.

### Đáp án bài 2

Các mảng sau là dữ liệu cho hàm thuần, không phải kết quả browser đã đo:

```js
const traceCases = [
  {
    labels: ["S1", "S2", "M1", "P1", "M2", "T1", "TM", "R1"],
    expected: true,
    reason: "Đủ marker duy nhất và đúng các cạnh đã khai báo."
  },
  {
    labels: ["S1", "S2", "M1", "P1", "M2", "R1", "T1", "TM"],
    expected: true,
    reason: "Đổi vị trí frame/timer không phá cạnh nào của bộ kiểm."
  },
  {
    labels: ["S1", "S2", "M1", "P1", "M2", "T1", "TM"],
    expected: false,
    reason: "Thiếu R1 nên chưa đủ hợp đồng hoàn tất."
  },
  {
    labels: ["S1", "S2", "M1", "P1", "M2", "T1", "TM", "R1", "M1"],
    expected: false,
    reason: "Lặp M1; không thể dùng số dòng lớn hơn để bù lỗi."
  },
  {
    labels: ["S1", "S2", "P1", "M1", "M2", "T1", "TM", "R1"],
    expected: false,
    reason: "Đủ marker duy nhất nhưng vi phạm M1 trước P1."
  }
];

// Đặt đoạn này trong bản sao cùng script của lab, sau khai báo checkTrace.
for (const test of traceCases) {
  const actual = checkTrace(test.labels).ok;
  if (actual !== test.expected) {
    throw new Error(test.reason);
  }
}
```

Bộ kiểm chỉ xác nhận những điều kiện cần đã mã hóa. Nó không có mô hình đầy đủ của các task source, checkpoint hoặc quá trình render, nên một mảng đạt không trở thành bằng chứng rằng lịch đó thực sự được browser sinh ra. Một test bổ sung hữu ích là thay R1 bằng `UNKNOWN` để kiểm nhánh marker ngoài hợp đồng.

### Đáp án bài 3

Snapshot trước callback A: trace `["S1", "S2"]` của B; report `"Đang chờ đủ callback của lượt mới."`. Snapshot sau tất cả callback A vẫn y nguyên hai giá trị đó. Status/preview của B cũng không bị A sửa. Số ID của B không quan trọng bằng việc B là object khác A.

| Đường cũ của A | Cổng ngăn sửa B | Vì sao đủ trong lab |
| --- | --- | --- |
| M1, P1 hoặc M2 đã được harness giữ | `mark(A, ...)` trả false khi `active !== A` | Không thêm nhãn, không tạo li và không gán preview |
| M1 chưa chạy trước lúc mất quyền | `mark` false rồi return | Không xếp thêm M2 từ M1 cũ |
| Timer A | Guard đầu callback thấy `active !== A` rồi return | Không ghi T1 và không xếp TM |
| TM A nếu đã xếp từ trước | `mark` false rồi return | Không đặt timerTailDone hoặc hoàn tất lượt A |
| Frame A | Guard đầu callback thấy khác chủ sở hữu rồi return | Không ghi R1 hoặc thay cờ frameDone |
| Gọi trực tiếp finishIfReady với A | Guard `active !== A` | Không thay report/status và không xóa active B |

Dọn handle yêu cầu host bỏ timer/frame chưa chạy khi phù hợp. Guard yêu cầu callback không còn quyền sửa ngay cả khi test vẫn cầm nó. Promise reaction và microtask không có API lấy lại trực tiếp trong lab. Việc harness cố gọi tham chiếu cũ không chứng minh browser gọi một timer đã hủy thành công; test chỉ cố tình thử cổng sở hữu.

### Đáp án bài 4

Ba giả thuyết hợp lý:

1. Ba lần gán diễn ra trong cùng phần xử lý trước cơ hội trình bày phù hợp, nên chỉ trạng thái cuối được thấy. Kiểm vị trí gán và callback liên quan, không suy số frame từ số log.
2. Mã đã dùng Promise/microtask để tách cú pháp nhưng không tạo điều kiện trải nghiệm như người viết nghĩ. Đối chiếu nguồn enqueue và công việc thực hiện sau mỗi điểm chờ; không tăng tải để thử.
3. Tab bị ẩn/giới hạn hoạt động hoặc điều kiện hiển thị/đo thay đổi giữa các mốc. Ghi trạng thái tab, phiên bản, breakpoint và quan sát thật. Đây là giả thuyết cần dữ kiện, không phải lý do mặc định.

**Bằng chứng cập nhật:** chụp chuỗi nhãn và giá trị DOM tại lúc gán, kèm ID lượt để không trộn kết quả cũ. **Bằng chứng hiển thị:** chạy tác vụ trên tab hiện và ghi Performance/quan sát hình ảnh theo công cụ phù hợp; ghi giới hạn của công cụ, không gọi log DOM là ảnh frame. Khi thử bàn phím, ghi Tab tới nút nào, Enter/Space kích hoạt một lượt ra sao và focus có còn nhìn thấy không. Console không chứng minh trạng thái trung gian tới mắt người dùng hay được AT tiếp nhận.

### Đáp án bài 5

Một hợp đồng khởi đầu có thể là:

| Điều kiện | Phản hồi / tiêu chí | Cách kiểm |
| --- | --- | --- |
| Người dùng gửi thay đổi hợp lệ | Trang ghi nhận thao tác, mô hình có dữ liệu mới; phản hồi bằng chữ không chỉ màu | Đối chiếu dữ liệu và quan sát trên thiết bị đích |
| Có lượt B thay A | Chỉ B được cập nhật vùng trạng thái và kết quả hiện hành | Giữ callback A trong controller mock để kiểm guard; thử tích hợp riêng |
| Người dùng hủy khi còn chờ | Không còn cập nhật kết quả của lượt bị hủy; vẫn báo hủy rõ ràng | Thử giữa các callback phù hợp, không hứa xen vào ba lệnh đồng bộ |
| Thao tác bàn phím | Nút native vận hành, focus nhìn thấy và không bị tự chuyển ngoài ý muốn | Kiểm bằng bàn phím thật; AT là lượt riêng |
| Tab ẩn hoặc frame chưa tới | Có chính sách giữ/hủy/chờ công khai, không tự báo paint đã xong | Thử tab ẩn/quay lại và ghi quan sát |

Chưa thể gán deadline mili giây nếu sản phẩm chưa quyết định mức phản hồi hoặc chưa đo công việc/thiết bị đích. Cần đo thời gian phần đồng bộ, tổng công việc, hành trình tương tác và cách phản hồi được quan sát. Có thể giữ microtask để gom vài thay đổi dữ liệu ngắn; không lấy một lần flush làm tiêu chí hiển thị. Nếu công việc thực tế lớn, lựa chọn chia nhỏ hoặc worker phải được đánh giá riêng. Điều kiện hoàn tất nghiệp vụ và điều kiện người dùng thấy phản hồi vẫn là hai dòng nghiệm thu khác nhau.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao executor và handler `then` của một Promise không được gọi theo cùng một cách?
2. Task source khác gì với một hàng FIFO chung duy nhất cho toàn trình duyệt?
3. Microtask được thêm trong M1 có mặc nhiên chạy trước một reaction đã ở trong queue không? Vì sao?
4. Một lần đọc `preview.textContent` đúng có chứng minh trạng thái đó đã paint không? Cần phân biệt bằng chứng gì?
5. Khi xóa timer/rAF handle, vì sao vẫn cần kiểm chủ sở hữu của callback trong thiết kế này?
6. Nếu rAF chưa đến khi trang ẩn, vì sao lab không tự báo lỗi sau một thời hạn cố định? Mock PASS cho biết được phần nào?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Promise constructor gọi executor trong lúc dựng Promise. Handler `then` được xử lý qua reaction/job khi điều kiện Promise cho phép; HTML đưa job liên quan vào microtask queue. Giải quyết Promise không đồng nghĩa với gọi handler ngay tại dòng resolve.
2. Task source phân loại nguồn và ràng buộc việc xếp công việc; host có nhiều queue và quyền chọn queue theo mô hình. Vì thế không lấy một thứ tự quan sát giữa các nguồn khác nhau làm FIFO toàn cục.
3. Không. Trong ví dụ M1, P1 đã ở queue trước khi M1 thêm M2; M2 thêm vào cuối. Cần xét lúc enqueue và các giả định của ví dụ, không chỉ vị trí viết mã.
4. Không. Đó là bằng chứng DOM tại thời điểm đọc. Trace cập nhật, hoạt động render trong một recording và ảnh thật đã trình bày là các phép nhìn khác nhau; khả năng AT tiếp nhận còn cần thử riêng.
5. Handle phục vụ yêu cầu hủy lịch cụ thể; guard phục vụ quyền sửa trạng thái. Microtask/Promise không có handle hủy trong lab và test có thể cố giữ callback cũ. Thu hồi active trước giúp mọi đường cập nhật từ lượt cũ bị từ chối.
6. Callback frame không là deadline; trang có thể chưa tới lượt xử lý phù hợp. Lab chọn chờ với đường hủy thay vì bịa kết luận lỗi. Mock PASS chỉ nói bộ kiểm và controller đúng với input/callback do harness cấp; không chứng minh lịch native, paint hay lời đọc AT.

</details>

## Checklist trước khi xuất bản

- [ ] Công bố môi trường Window, cách gọi và giả định callback không tạo vòng xử lý lồng.
- [ ] Tách lời gọi trực tiếp/executor khỏi reaction và callback được đăng ký.
- [ ] Vẽ đúng thứ tự enqueue M1, P1, M2 trong ví dụ cụ thể.
- [ ] Chỉ assert các cạnh bắt buộc; không áp người thắng giữa timer và frame.
- [ ] Bộ kiểm từ chối marker thiếu, lặp, ngoài tập và sai quan hệ.
- [ ] Mỗi lượt có mảng nhãn riêng; callback kiểm active trước mọi lệnh sửa giao diện.
- [ ] Hủy/đặt lại thu hồi quyền trước, sau đó dọn đúng timer/rAF handle.
- [ ] Đường thiếu API báo chưa chạy và không giả lập cơ chế khác dưới cùng nhãn.
- [ ] Số callback/marker của lab hữu hạn, không thêm polling hoặc vòng làm nghẽn.
- [ ] Status chỉ báo mốc tác vụ; trace đọc chủ động, không tự suy lời đọc AT.
- [ ] Kế hoạch tích hợp có tab hiện/ẩn, lượt mới, hủy, đặt lại và thao tác bàn phím.
- [ ] Báo riêng test thuần/mock, browser, hiển thị và AT; phần chưa chạy ghi rõ chưa chạy.

## 9. Điều cần mang theo

Một trace tốt không chỉ ghi thứ tự, nó còn ghi giới hạn của điều mình biết.

- Theo lời gọi đồng bộ trước, rồi mới theo công việc đã xếp.
- Đọc microtask bằng thời điểm enqueue và checkpoint, không bằng độ thụt lề.
- Giữ riêng quan hệ được bảo đảm và thứ tự chỉ thấy trong một lần chạy.
- Không xem timer, microtask hay rAF là biên nhận paint.
- Thiết kế quyền cập nhật và đường hủy ngay cả khi công việc minh họa rất nhỏ.
- Ghi kết quả test hàm thuần, mock, browser và công nghệ hỗ trợ thành các lớp riêng.

Khi chuyển sang Fetch, lưu trữ cục bộ, xử lý nền hoặc đo hiệu năng tương tác, cách phân biệt này vẫn hữu ích: kết quả bất đồng bộ tới là một sự kiện của hệ thống, còn việc nó có được phép sửa giao diện lúc đó hay không là hợp đồng của ứng dụng.

## Tài liệu tham khảo

- [WHATWG HTML — Event loops](https://html.spec.whatwg.org/multipage/webappapis.html#event-loops): định nghĩa task source/queue, checkpoint và điều phối render; đọc cùng mô hình xử lý hiện hành, không học một vòng lặp giả cứng.
- [WHATWG HTML — Microtask queuing](https://html.spec.whatwg.org/multipage/timers-and-user-prompts.html#microtask-queuing): hợp đồng `queueMicrotask()`; dùng cho nhóm cập nhật ngắn, không diễn giải thành yield để paint.
- [WHATWG HTML — Timers](https://html.spec.whatwg.org/multipage/timers-and-user-prompts.html#timers): đăng ký/hủy timer và lý do độ trễ không phải lịch thực hiện chính xác.
- [WHATWG HTML — Animation frames](https://html.spec.whatwg.org/multipage/imagebitmap-and-animations.html#animation-frames): đăng ký/hủy callback frame; phân biệt callback với việc đã trình bày điểm ảnh.
- [ECMAScript — Jobs and host operations](https://tc39.es/ecma262/multipage/executable-code-and-execution-contexts.html#sec-jobs): ranh giới giữa ngôn ngữ JavaScript và công việc do host điều phối.
- [ECMAScript — Promise objects](https://tc39.es/ecma262/multipage/control-abstraction-objects.html#sec-promise-objects): executor, trạng thái Promise và reaction; dùng khi cần đọc chính xác chỗ nào gọi ngay, chỗ nào được lên lịch.
