# requestAnimationFrame và cập nhật giao diện theo khung hình

> **Trọng tâm bài học:** Điều phối phần trang trí theo timestamp rAF trong khi dữ liệu được chấp nhận ngay và không phụ thuộc số callback. **Nguyên tắc cốt lõi:** Một bộ điều khiển chỉ sở hữu tối đa một yêu cầu chờ, có điều kiện dừng và hủy rõ ràng; ghi style không phải biên nhận rằng người dùng đã thấy một khung hình.

## Mục tiêu học tập

- Tách dữ liệu mục tiêu đã chấp nhận khỏi mức hình được gán gần nhất.
- Thiết kế một yêu cầu rAF chờ duy nhất để gom các đầu vào của cùng một trạng thái.
- Tính tiến trình hữu hạn từ timestamp và kiểm chứng cả chiều tăng lẫn chiều giảm.
- Phân biệt hủy yêu cầu, tạm dừng hình, đặt lại dữ liệu và hủy vòng đời widget.
- Áp dụng chính sách tĩnh, hiện/ẩn và giảm chuyển động mà không làm mất lựa chọn.
- Ghi riêng kết quả logic mô phỏng, quan sát trình duyệt, bàn phím và công nghệ hỗ trợ.

Một giá trị đã đổi trong mô hình JavaScript không có nghĩa là người dùng đã nhìn thấy một khung hình tương ứng. Khi kéo thanh điều chỉnh, ứng dụng có thể nhận nhiều yêu cầu trước lần cập nhật hình ảnh tiếp theo. Khi một hiệu ứng đang chạy, khoảng cách giữa các callback cũng không phải chiếc đồng hồ có nhịp cố định.

Bài này xây dựng một thanh **xem trước mục tiêu học tập**. Mục tiêu số được ghi nhận ngay; chuyển động chỉ là minh họa tùy chọn. Ta dùng `requestAnimationFrame()`, viết tắt là **rAF**, để điều phối phần minh họa ấy mà không biến nó thành nguồn sự thật của dữ liệu.

## 1. Bối cảnh và kiến thức chuẩn bị

Bạn nên biết cách chọn phần tử, xử lý sự kiện, đọc giá trị của input và giữ trạng thái trong closure. Không cần thư viện, máy chủ hay tài khoản.

Phạm vi là JavaScript trong một trang trình duyệt. Hiệu ứng không gửi dữ liệu, không mô phỏng tiến độ tải thực và không thay thế CSS Animation hay Web Animations cho mọi trường hợp.

## 2. Đọc đúng lời hứa của nền tảng

### Một đăng ký, một callback

`requestAnimationFrame(callback)` đăng ký một callback và trả một mã yêu cầu. Muốn có lượt tiếp theo, ứng dụng phải đăng ký tiếp. `cancelAnimationFrame(id)` loại yêu cầu còn chờ; nó không hoàn tác các thay đổi DOM đã làm, không chạy đoạn “kết thúc” hộ bạn và không ngắt một callback đang thực thi.

Trong thuật toán chạy callback, tập khóa được lấy trước lượt duyệt. Một yêu cầu đăng ký từ callback không được thêm ngược vào tập khóa của lượt đó. Đây là cơ sở cho mẫu tự đăng ký tiếp, không phải phép đệ quy đồng bộ. Xem hợp đồng và thuật toán chính thức tại [WHATWG: Animation frames](https://html.spec.whatwg.org/multipage/imagebitmap-and-animations.html#animation-frames).

Mã trả về chỉ là một tay cầm hủy. Đừng dùng `if (id)` để xác định còn việc chờ; dùng `null` làm giá trị “không có yêu cầu”, rồi so sánh rõ ràng. Không suy ra số khung hình, tuổi hiệu ứng hay thứ tự nghiệp vụ từ con số này.

### Cơ hội render không phải biên nhận đã hiển thị

rAF được tích hợp vào việc cập nhật render. Trình duyệt quyết định cơ hội này theo điều kiện hiển thị, tải và chính sách của nó; không phải sau mỗi task đều có một lần paint. Mô hình HTML hiện tại có việc xếp công việc cập nhật render vào nguồn task render khi có cơ hội phù hợp. Đừng rút nó thành công thức cứng “task → microtask → paint” cho mọi vòng.

Trong quá trình đó, callback rAF xảy ra trước những bước cập nhật style/layout tiếp theo được thuật toán quy định. Tuy nhiên, việc callback kết thúc không phải bằng chứng một pixel đã được trình bày trên màn hình. [WHATWG: Processing model và update the rendering](https://html.spec.whatwg.org/multipage/webappapis.html#event-loop-processing-model) là nguồn để đối chiếu mô hình, không phải cam kết về lịch của một máy cụ thể.

Vì vậy:

- Đúng: “đã ghi `transform` trong callback”.
- Chưa đủ bằng chứng: “người dùng đã thấy trạng thái này”.
- Sai: “rAF luôn chạy đúng 60 lần mỗi giây”.
- Sai: “đặt rAF sau thao tác lưu sẽ bảo đảm thao tác lưu hoàn tất”.

Số lần màn hình quét, số lần callback chạy, số lần ghi style và số khung thực sự được trình bày là các đại lượng khác nhau. Lab chỉ đếm những việc mã của nó tự quan sát được.

### Timestamp dùng để tính tiến trình

Callback nhận một `DOMHighResTimeStamp`, theo đơn vị mili giây. Đừng trộn nó với epoch của `Date.now()`. High Resolution Time mô tả thời gian tương đối và đặc tính đồng hồ đơn điệu; độ phân giải thực còn bị điều chỉnh vì quyền riêng tư. [High Resolution Time: DOMHighResTimeStamp và monotonic clock](https://www.w3.org/TR/hr-time-3/#dom-domhighrestimestamp).

Đối với một chuyển động độc lập, đặt mốc tại callback đầu tiên giúp tránh tính cả thời gian chờ trước khi hiệu ứng bắt đầu được xử lý. MDN còn mô tả việc nhiều callback trong cùng lượt nhận cùng timestamp; nó không có nghĩa mọi callback tiêu tốn bằng không thời gian. [MDN: requestAnimationFrame, timestamp và mã yêu cầu](https://developer.mozilla.org/en-US/docs/Web/API/Window/requestAnimationFrame).

## 3. Bắt đầu từ hợp đồng dữ liệu, không từ vòng lặp

Giả sử người học chọn mục tiêu 75. Có hai câu hỏi:

1. **Dữ liệu đã chọn là bao nhiêu?** Câu trả lời phải là 75 ngay khi ứng dụng chấp nhận đầu vào.
2. **Thanh minh họa đang được gán mức nào?** Nó có thể đang đi từ 40 tới 75.

Nếu đợi hiệu ứng chạy xong mới lưu mục tiêu, người dùng bấm tạm dừng có thể vô tình làm mất lựa chọn. Nếu lấy chiều rộng DOM làm dữ liệu thật, đổi theme hoặc tắt chuyển động có thể ảnh hưởng nghiệp vụ.

Lab giữ hai giá trị và hai trạng thái điều phối:

| Giá trị | Ý nghĩa | Ai được thay đổi? |
| --- | --- | --- |
| `target` | Mục tiêu đã được chấp nhận, số nguyên 0–100 | Handler đầu vào hợp lệ hoặc nút đặt lại |
| `shown` | Mức gần nhất lab đã gán cho thanh minh họa | Hàm render tĩnh hoặc callback hiệu ứng |
| `tween` | Một chuyển tiếp có điểm đầu, điểm cuối, mốc và thời lượng | Bộ điều khiển của lab |
| `pending` | Danh tính của đúng một yêu cầu rAF còn chờ | Hàm lên lịch và hàm hủy |

Tên `shown` là quy ước nội bộ, **không phải phép đo hình ảnh đã hiện ra**. Trong báo cáo chính xác hơn, có thể gọi nó là `lastAssignedValue`.

Chuyển động được cho phép chỉ khi đồng thời:

- Có cả API yêu cầu và API hủy.
- Trang đang hiển thị.
- Người dùng tích ô cho phép chuyển động trong lab.
- Truy vấn `prefers-reduced-motion: no-preference` đang khớp và có thể theo dõi thay đổi.

Dùng điều kiện “đã biết không yêu cầu giảm chuyển động” giúp nhánh không hỗ trợ rơi về tĩnh. `no-preference` cũng không phải giấy phép phát mọi hiệu ứng. Ở đây vẫn cần thao tác người dùng và một chuyển tiếp hữu hạn. Ý nghĩa hai giá trị được định nghĩa tại [CSSWG: prefers-reduced-motion](https://www.w3.org/TR/mediaqueries-5/#prefers-reduced-motion).

### Sơ đồ quyền sở hữu của một lần cập nhật

```mermaid
flowchart TD
  A["Nhận mục tiêu hợp lệ"] --> B["Giữ target và cập nhật chữ số ngay"]
  B --> C{"Cho phép chuyển động?"}
  C -->|"Không"| D["Hủy yêu cầu và gán hình tĩnh tại target"]
  C -->|"Có"| E{"shown đã bằng target?"}
  E -->|"Có"| F["Bỏ tween và không tạo vòng lặp"]
  E -->|"Chưa"| G["Thay tween bằng đích mới nhất"]
  G --> H{"Đã có pending?"}
  H -->|"Có"| I["Giữ đúng một yêu cầu chờ"]
  H -->|"Chưa"| J["Đăng ký một job rAF"]
  I --> K["Nhận callback với timestamp"]
  J --> K
  K --> L{"Job còn sở hữu pending và đúng thế hệ?"}
  L -->|"Không"| M["Thoát mà không xóa pending mới"]
  L -->|"Có"| N["Kiểm tra chính sách và timestamp rồi tính tiến trình"]
  N -->|"Không còn phù hợp"| D
  N -->|"Đạt đích"| F
  N -->|"Còn đoạn"| J
  O["Pause, reset hoặc trang ẩn"] --> P["Tăng thế hệ và hủy yêu cầu đang sở hữu"]
  P --> M
```

Đây là sơ đồ điều phối của ứng dụng, không phải sơ đồ lịch render của trình duyệt. Nhánh “còn đoạn” đăng ký một yêu cầu mới sau khi callback hiện tại đã giải phóng pending; không gọi đệ quy đồng bộ. Nhánh đạt đích trong mã vẫn gán mức cuối trước khi bỏ tween.

## 4. Tính theo thời gian và chọn chính sách khi bị gián đoạn

Với chuyển tiếp tuyến tính:

```js
function interpolate(from, to, startTime, now, duration) {
  const elapsed = Math.max(0, now - startTime);
  const progress = Math.min(1, elapsed / duration);
  return from + (to - from) * progress;
}
```

Trong bài này `duration` luôn là hằng số dương. Nếu biến nó thành API công khai, cần kiểm tra hữu hạn và lớn hơn 0 trước khi thay trạng thái.

Ví dụ do ta tự chọn: từ 40 tới 80 trong 1.200 ms.

- Ở mốc bắt đầu: 40.
- Sau 300 ms trên cùng trục thời gian: 50.
- Sau 900 ms: 70.
- Sau 1.200 ms trở lên: chặn ở 80.

Hai callback cách nhau 8 ms hay 27 ms chỉ cung cấp hai điểm lấy mẫu khác nhau. Không cần giả định có đúng 72 callback để đạt đích. Ngược lại, `shown += 1` mỗi lượt sẽ làm thời gian hoàn thành phụ thuộc số lượt được gọi.

### Không có một chính sách khoảng trống đúng cho mọi sản phẩm

Có ít nhất ba lựa chọn:

| Chính sách ứng dụng | Đặc điểm | Phù hợp khi |
| --- | --- | --- |
| Theo thời gian đã trôi | Callback đến muộn có thể nhảy gần đích hoặc tới đích | Minh họa chuyển trạng thái đơn giản |
| Chỉ cộng thời gian đang hoạt động | Phải quản lý pause/resume và mốc mới | Trình xem có điều khiển tạm dừng |
| Chặn delta để bảo vệ bước mô phỏng | Chuyển động có thể chậm hơn thời gian thật | Một số mô phỏng có bước tích phân riêng |

Chặn delta không phải cách sửa chung cho rAF. Nó thay đổi ý nghĩa đồng hồ của ứng dụng. Mô phỏng vật lý còn cần một thiết kế riêng, không được suy từ thanh minh họa này.

Lab chọn: **ẩn trang thì dừng, không tự phát tiếp khi quay lại**. Bấm “Xem đến mục tiêu” tạo chuyển tiếp mới từ mức đã gán gần nhất, với mốc đầu mới. Nếu tùy chọn giảm chuyển động bật lên, lab hủy và đặt hình ở mục tiêu ngay. Đây là quyết định sản phẩm của ví dụ, không phải hành vi tự có của rAF.

## 5. Ví dụ hoàn chỉnh: thanh xem trước mục tiêu ngoại tuyến

### Dữ kiện và cách chạy

Lưu toàn bộ khối sau thành một tệp HTML và mở bằng trình duyệt. Lab bắt đầu ở mục tiêu 40; chuyển động mặc định tắt. Thanh này **không phải tiến độ của tác vụ nền**.

- Kéo mục tiêu khi chuyển động tắt: số và hình đổi ngay.
- Tích ô cho phép, rồi đổi mục tiêu: hình đi từ mức được gán gần nhất tới mục tiêu mới.
- Khi đang chạy, nhiều lần đổi mục tiêu thay `tween` hiện tại nhưng không tạo nhiều yêu cầu rAF song song.
- “Tạm dừng hình” giữ hình tại mức đã gán; mục tiêu vẫn còn.
- “Xem đến mục tiêu” tiếp tục bằng một chuyển tiếp mới nếu các điều kiện cho phép.
- “Đọc chẩn đoán” lấy ảnh trạng thái logic; không đo FPS, paint hay mức sử dụng GPU.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Lab requestAnimationFrame hữu hạn</title>
  <style>
    :root { color-scheme: light dark; }
    body {
      max-width: 48rem;
      margin: 2rem auto;
      padding: 0 1rem;
      font: 1rem/1.6 system-ui, sans-serif;
    }
    button, input { font: inherit; }
    button { margin: .3rem .3rem .3rem 0; padding: .45rem .7rem; }
    input[type="range"] { width: min(100%, 30rem); }
    :focus-visible { outline: 3px solid #986400; outline-offset: 4px; }
    .track {
      height: 1.5rem;
      border: 2px solid currentColor;
      margin: 1rem 0;
      overflow: hidden;
    }
    .fill {
      height: 100%;
      background: #3476b5;
      transform-origin: left center;
      transform: scaleX(.4);
    }
    pre {
      white-space: pre-wrap;
      overflow-wrap: anywhere;
      padding: .8rem;
      border: 1px solid currentColor;
    }
    .note { border-inline-start: .25rem solid currentColor; padding-inline-start: 1rem; }
  </style>
</head>
<body>
  <h1>Thanh xem trước mục tiêu</h1>
  <p class="note">
    Chỉ minh họa một lựa chọn cục bộ. Không tải dữ liệu, không tự phát,
    không lưu thông tin và không có tác vụ nền cần chờ.
  </p>

  <p>
    <label for="target">Mục tiêu từ 0 đến 100</label><br>
    <input id="target" type="range" min="0" max="100" step="1" value="40">
  </p>
  <p>Mục tiêu đã chọn: <strong id="target-number">40</strong>.</p>

  <p>
    <label>
      <input id="motion" type="checkbox">
      Cho phép chuyển động khi đổi mục tiêu
    </label>
  </p>
  <p id="policy">Đang xác định chính sách minh họa.</p>

  <div class="track" aria-hidden="true"><div id="fill" class="fill"></div></div>
  <p>Thanh màu chỉ là minh họa; số mục tiêu phía trên là lựa chọn được giữ lại.</p>

  <div>
    <button id="pause" type="button">Tạm dừng hình</button>
    <button id="play" type="button">Xem đến mục tiêu</button>
    <button id="reset" type="button">Đặt lại về 40</button>
    <button id="inspect" type="button">Đọc chẩn đoán</button>
  </div>

  <p id="status" role="status" aria-atomic="true"></p>
  <pre id="diagnostics">Bấm Đọc chẩn đoán để lấy trạng thái logic hiện tại.</pre>

  <script>
    (() => {
      "use strict";

      const input = document.getElementById("target");
      const number = document.getElementById("target-number");
      const motion = document.getElementById("motion");
      const fill = document.getElementById("fill");
      const policy = document.getElementById("policy");
      const status = document.getElementById("status");
      const diagnostics = document.getElementById("diagnostics");
      const duration = 1200;
      const hasFrames =
        typeof window.requestAnimationFrame === "function" &&
        typeof window.cancelAnimationFrame === "function";

      let media = null;
      try {
        const candidate = typeof window.matchMedia === "function"
          ? window.matchMedia("(prefers-reduced-motion: no-preference)")
          : null;
        if (candidate &&
            typeof candidate.addEventListener === "function" &&
            typeof candidate.removeEventListener === "function") {
          media = candidate;
        }
      } catch {
        media = null;
      }

      let target = 40;
      let shown = 40;
      let tween = null;
      let pending = null;
      let generation = 0;
      const counts = { callbacks: 0, writes: 0, lastTime: null, delta: null };

      function allowMotion() {
        return hasFrames &&
          document.visibilityState === "visible" &&
          motion.checked &&
          media !== null &&
          media.matches;
      }

      function policyText() {
        if (!hasFrames) return "Không đủ API rAF/hủy: dùng minh họa tĩnh.";
        if (media === null) return "Không theo dõi được lựa chọn hệ thống: dùng tĩnh.";
        if (!media.matches) return "Hệ thống không cho nhánh no-preference: dùng tĩnh.";
        if (!motion.checked) return "Chưa cho phép chuyển động trong lab: dùng tĩnh.";
        if (document.visibilityState !== "visible") return "Trang không hiển thị: không chạy hình.";
        return "Có thể minh họa; không tự chạy khi chỉ bật lựa chọn.";
      }

      function updatePolicy() {
        policy.textContent = policyText();
      }

      function render(value) {
        shown = Math.min(100, Math.max(0, value));
        fill.style.transform = "scaleX(" + (shown / 100) + ")";
        counts.writes += 1;
      }

      function cancelPending() {
        generation += 1;
        const old = pending;
        pending = null;
        if (old !== null && hasFrames) {
          window.cancelAnimationFrame(old.id);
        }
      }

      function pause(message) {
        cancelPending();
        tween = null;
        counts.lastTime = null;
        status.textContent = message;
      }

      function snap(message) {
        pause(message);
        render(target);
      }

      function requestOne() {
        if (pending !== null || tween === null) return;

        const job = { id: null, generation };
        pending = job;
        try {
          job.id = window.requestAnimationFrame((time) => {
            if (pending !== job || job.generation !== generation) return;
            pending = null;
            step(time);
          });
        } catch {
          if (pending === job) pending = null;
          snap("Không lên lịch được; hình đã được gán thẳng về mục tiêu.");
        }
      }

      function step(time) {
        if (!allowMotion()) {
          snap("Điều kiện chuyển động không còn phù hợp; đã dùng hình tĩnh.");
          return;
        }
        if (tween === null) return;
        if (!Number.isFinite(time)) {
          snap("Timestamp không hợp lệ; đã dừng minh họa.");
          return;
        }

        const current = tween;
        if (current.start === null) current.start = time;
        const elapsed = Math.max(0, time - current.start);
        const progress = Math.min(1, elapsed / duration);

        if (counts.lastTime !== null) {
          counts.delta = Math.max(0, time - counts.lastTime);
        }
        counts.lastTime = time;
        counts.callbacks += 1;

        render(current.from + (current.to - current.from) * progress);

        if (progress >= 1) {
          tween = null;
          counts.lastTime = null;
          status.textContent = "Đã gán hình tại mục tiêu " + target + ".";
          return;
        }
        requestOne();
      }

      function start(message) {
        updatePolicy();
        if (!allowMotion()) {
          snap(message + " Hình được cập nhật tĩnh.");
          return;
        }
        if (shown === target) {
          pause("Hình đã ở mục tiêu; không tạo vòng lặp.");
          return;
        }

        tween = { from: shown, to: target, start: null };
        counts.lastTime = null;
        counts.delta = null;
        status.textContent = message + " Đang minh họa.";
        requestOne();
      }

      input.addEventListener("input", () => {
        const value = Number(input.value);
        if (!Number.isInteger(value) || value < 0 || value > 100) {
          input.value = String(target);
          status.textContent = "Giữ mục tiêu cũ vì giá trị không hợp lệ.";
          return;
        }
        target = value;
        number.textContent = String(target);
        start("Đã nhận mục tiêu " + target + ".");
      });

      motion.addEventListener("change", () => {
        updatePolicy();
        if (!motion.checked) {
          snap("Đã tắt chuyển động; mục tiêu được giữ và hình về đích.");
        } else {
          status.textContent = "Đã bật lựa chọn. Đổi mục tiêu hoặc bấm Xem đến mục tiêu.";
        }
      });

      document.getElementById("pause").addEventListener("click", () => {
        pause("Đã dừng hình tại " + shown.toFixed(1) +
          "; mục tiêu vẫn là " + target + ".");
      });

      document.getElementById("play").addEventListener("click", () => {
        start("Đang xem mục tiêu " + target + ".");
      });

      document.getElementById("reset").addEventListener("click", () => {
        target = 40;
        input.value = "40";
        number.textContent = "40";
        snap("Đã đặt mục tiêu và hình về 40.");
        updatePolicy();
      });

      document.getElementById("inspect").addEventListener("click", () => {
        diagnostics.textContent = [
          "target đã nhận: " + target,
          "mức gán hình gần nhất: " + shown.toFixed(2),
          "có chuyển tiếp: " + (tween !== null),
          "có yêu cầu chờ: " + (pending !== null),
          "số callback hợp lệ đã xử lý: " + counts.callbacks,
          "số lần gán transform: " + counts.writes,
          "delta timestamp gần nhất (ms): " +
            (counts.delta === null ? "chưa có" : counts.delta.toFixed(2)),
          "Không phải số khung đã paint hay phép đo FPS."
        ].join("\n");
      });

      function onPreferenceChange() {
        updatePolicy();
        if (!allowMotion()) {
          snap("Chính sách chuyển động đổi; hình về mục tiêu mà không chạy tiếp.");
        } else {
          status.textContent = "Chính sách đã đổi; không tự phát tiếp hiệu ứng.";
        }
      }

      if (media !== null) {
        media.addEventListener("change", onPreferenceChange);
      }

      document.addEventListener("visibilitychange", () => {
        updatePolicy();
        if (document.visibilityState !== "visible") {
          pause("Trang bị ẩn: đã dừng hình, giữ nguyên mục tiêu.");
        } else {
          status.textContent = "Trang đã hiện; bấm Xem đến mục tiêu nếu muốn chạy tiếp.";
        }
      });

      window.addEventListener("pagehide", () => {
        pause("Đã dừng hình khi rời trang.");
      });

      render(target);
      updatePolicy();
      status.textContent = "Sẵn sàng ở mục tiêu 40. Chuyển động mặc định tắt.";
    })();
  </script>
</body>
</html>
```

### Đầu ra để nghiệm thu ví dụ

Mỗi dòng là một ca độc lập, bắt đầu ở mức 40; không cộng dồn các ca.

| Đầu vào và điều kiện | Dữ liệu/chữ số phải giữ | Phần hình và công việc chờ |
| --- | --- | --- |
| Chọn 75 khi chưa bật chuyển động | target và chữ số là 75 ngay | transform được gán scaleX(0.75), không pending |
| Cho phép chuyển động, chọn 80; harness cấp timestamp đầu 5.000 rồi 5.600 | target và chữ số là 80 suốt lượt | mức gán lần lượt 40 và 60; sau mỗi callback chưa kết thúc chỉ còn một yêu cầu |
| Đang đi tới 80 thì bấm tạm dừng ở mức gán 60 | target vẫn 80 | giữ mức gán 60, bỏ tween và pending |
| Trong ca riêng, có việc chờ rồi bấm đặt lại | target và chữ số là 40 | mức gán 40; callback cũ không được ghi hoặc xóa yêu cầu mới |
| Request ném lỗi trong harness | giữ mục tiêu đã chấp nhận | nhánh tĩnh tại target, không thử lại vô hạn |

Các con số từ timestamp cấp tay là đầu ra toán và bộ điều khiển. Chúng không dự đoán thời điểm máy thật gọi callback, số lần paint hay trạng thái AT.

### Đọc luồng của lab

**Lựa chọn thật đi trước hiệu ứng.** Handler nhận input đặt `target` và chữ số trước khi gọi `start()`. Dù nhánh tĩnh, API lỗi hay nút tạm dừng được dùng, giá trị đã chấp nhận không bị suy ra ngược từ hình.

**Chỉ có một yêu cầu chờ.** `requestOne()` không đăng ký thêm khi `pending` còn khác `null`. Nếu mục tiêu đổi ba lần trước callback, biến `tween` chứa lần mới nhất; callback đọc giá trị hiện hành khi nó chạy. Đây là chính sách “đầu vào mới nhất thắng”, không phải xếp hàng phát lại mọi vị trí trung gian.

**Mã yêu cầu và danh tính công việc là hai việc khác nhau.** `job.id` dùng hủy với trình duyệt. So sánh `pending !== job` và số thế hệ bảo vệ trạng thái ứng dụng nếu một callback cũ được đưa tới trong bài kiểm thử hoặc một bộ điều phối khác. Callback cũ thoát trước cả thao tác đặt `pending = null`, nên không xóa dấu vết của yêu cầu mới. Lớp này không khẳng định trình duyệt sẽ gọi lại một yêu cầu đã hủy thành công.

**Đặt mốc tại lần callback đầu của chuyển tiếp.** Nếu cần chờ trước khi callback đầu đến, hình chưa tiến không bị coi là đã đi một quãng vô hình. Khi đổi mục tiêu giữa chừng, lab khởi tạo lại mốc và dùng `shown` gần nhất làm điểm đầu. Hướng có thể đổi ngay; tốc độ không được bảo toàn. Đây là tween đơn giản, không phải lò xo.

**Đích được chặn và việc tự đăng ký kết thúc.** Khi tỉ lệ tới 1, không gọi `requestOne()` nữa. “Kết thúc” nghĩa là trạng thái/DOM được gán tới đích và không còn chuỗi callback của hiệu ứng, không có nghĩa đo được lần hiển thị cuối.

**Thông báo không theo từng callback.** Thanh trang trí có `aria-hidden`, còn lựa chọn vẫn là range gốc và chữ số. Vùng status chỉ được cập nhật khi có lệnh, chính sách đổi hoặc chuyển tiếp kết thúc; thông tin chẩn đoán chỉ đổi theo nút riêng. Người học không phải nghe một dòng báo mới ở mọi lượt hình.

MediaQueryList phát `change` khi trạng thái khớp truy vấn đổi; lab theo dõi để hủy ngay nhánh đang chạy khi nhận thay đổi chính sách. Nó cũng kiểm tra lại `media.matches` trong callback, thay vì chỉ chụp một lần lúc tải. [CSSOM View: MediaQueryList](https://drafts.csswg.org/cssom-view/#the-mediaquerylist-interface).

## 6. Các quyết định thiết kế cần giữ khi sửa lab

### Dừng không đồng nghĩa đặt lại

“Tạm dừng hình” giữ `shown` và `target` khác nhau. “Đặt lại về 40” đổi cả dữ liệu lẫn hình. Nếu gom cả hai vào một hàm xóa mọi giá trị, sẽ không còn khả năng tiếp tục từ chỗ dở.

Nút “Xem đến mục tiêu” tạo một tween mới dài 1.200 ms cho đoạn còn lại. Vì vậy nếu chỉ còn 2 đơn vị, nó vẫn dùng cùng thời lượng danh nghĩa. Nếu muốn tốc độ gần cố định, hãy tính thời lượng mới từ quãng còn lại với giới hạn tối thiểu/tối đa rõ ràng, rồi kiểm thử riêng.

### Không tự chạy lại sau khi trang hiện

Mã không dựa vào việc rAF có thể được trình duyệt giảm nhịp hoặc ngừng gọi khi tài liệu không hiển thị. Lab chủ động hủy yêu cầu và bỏ tween khi nhận sự kiện ẩn trang. Khi quay lại, không tái khởi tạo chuyển động nếu chưa có thao tác mới.

Nếu một sản phẩm cần tiến trình thời gian thật khi quay lại, hãy tính lại từ nguồn thời gian nghiệp vụ của nó; đừng cố phát bù hàng nghìn bước hình. Thanh xem trước trong bài không có nguồn thời gian nghiệp vụ như vậy.

Sự kiện `pagehide` cũng dừng công việc. Nếu tài liệu được giữ trong back-forward cache, các lựa chọn vẫn có thể còn đó nhưng không có hiệu ứng tự tiếp tục. Lab không xóa listener trong trường hợp này; chúng thuộc vòng đời của trang. Khi chuyển thành widget tháo lắp trong SPA, cần thêm hàm hủy có trách nhiệm gỡ đúng các listener và bỏ callback đang sở hữu. Không gọi toàn bộ phần khởi tạo lặp lại trên cùng DOM.

### Thiếu hỗ trợ thì giữ chức năng, không giả nhịp

Lab không thay rAF bằng `setInterval(..., 16)`. Khi thiếu API hoặc thiếu khả năng theo dõi lựa chọn hệ thống, mục tiêu vẫn chọn được và hình cập nhật tĩnh.

Nhánh dự phòng không cần bắt chước một chiếc màn hình. Nó chỉ cần giữ được giá trị, điều khiển và phản hồi quan trọng.

### Lỗi lên lịch không hủy dữ liệu

Nếu lời gọi yêu cầu ném lỗi, lab bỏ công việc chờ và cập nhật hình tĩnh. Không trả mục tiêu về 40, không sửa lựa chọn checkbox và không tự thử lại vô hạn. Mã nguồn có quyền sở hữu riêng với phần tử và API đã chọn trong phạm vi trang; nó không thiết kế để chống việc mã khác tùy ý thay API trong lúc đang chạy.

## 7. Gom cập nhật và tránh tạo công việc thừa

### Đừng tạo một vòng rAF cho mỗi sự kiện

Một handler gọi rAF vô điều kiện trên mọi `input` có thể để nhiều callback chờ cùng làm những lần ghi gần giống nhau. Vấn đề không phải rAF “chậm” mà là ứng dụng không quản lý phần việc của mình.

Mẫu trong lab tách:

- Handler cập nhật dữ liệu cần giữ.
- Một yêu cầu chờ đại diện cho nhu cầu hiển thị.
- Callback đọc trạng thái mới nhất, ghi phần trang trí và quyết định có cần lượt tiếp hay không.

Không áp dụng “bỏ qua đầu vào trung gian” cho mọi dữ liệu. Một nét vẽ có thể cần các điểm đã nhận; một lệnh tài chính hay thao tác thêm mục không thể chỉ giữ lệnh cuối. Ở lab này, vị trí mục tiêu là một trạng thái, không phải nhật ký lệnh.

### Một callback không có ngân sách cố định của riêng ứng dụng

Không nên nói “mỗi rAF có 16 ms để dùng”. Trang còn JavaScript khác, cập nhật style/layout, công việc của trình duyệt và điều kiện phần cứng. Một callback đắt vẫn có thể trì hoãn khả năng đáp ứng. Bọc công việc nặng trong rAF không làm nó rẻ hơn và không chuyển nó sang worker.

Hãy đưa dữ liệu sẵn sàng tới callback. Không chờ mạng rồi mới quyết định một cập nhật hình nhỏ trong cùng đường điều khiển. Không tạo chuỗi Promise nặng chỉ để “chờ render”.

### Gom đọc trước, ghi sau khi thật sự cần đo

Lab chỉ tính từ hai số và gán `transform`; không cần đọc kích thước mỗi lượt. Nếu phiên bản khác cần đo, phân định pha đọc và ghi thay vì xen kẽ thay style rồi đo layout lặp lại. Việc đọc hình học có thể yêu cầu trình duyệt giải quyết style/layout để trả kết quả phù hợp; rAF không miễn trừ điều này.

Chọn `transform` cho thanh minh họa không bảo đảm trình duyệt sẽ dùng một lớp compositor riêng hay GPU. Đó là điều cần đo trong môi trường đích, không phải thuộc tính có thể xác nhận bằng việc nhìn thấy tên CSS. Mô hình transform được định nghĩa tại [CSS Transforms Level 1](https://www.w3.org/TR/css-transforms-1/#transform-rendering).

Nếu hiệu ứng chỉ có vài keyframe và không cần đọc mô hình JavaScript từng lượt, hãy cân nhắc CSS hoặc Web Animations. rAF có ích khi bạn thật sự cần tự điều phối giá trị theo thời gian hoặc gom cập nhật.

## 8. Ma trận tự kiểm tra có đầu vào và kết quả rõ ràng

Dùng dữ liệu giả định trong lab. Bắt đầu lại từ một trang mới hoặc bấm đặt lại giữa các ca không liên quan.

| Ca | Thao tác | Điều phải đối chiếu |
| --- | --- | --- |
| Mặc định tĩnh | Mở trang, kéo từ 40 tới 70 | Số mục tiêu là 70; hình được gán thẳng tới 70; không còn yêu cầu chờ |
| Hệ thống giảm chuyển động | Giữ tùy chọn giảm chuyển động của hệ thống, tích ô rồi đổi mục tiêu | Chữ và điều khiển còn dùng được; nhánh tĩnh không tạo chuỗi rAF |
| Chỉ bật checkbox | Ở trạng thái đứng yên, tích ô khi hệ thống cho phép | Không tự chạy một hiệu ứng chỉ vì bật quyền |
| Chuyển tiếp thường | Cho phép chuyển động, đổi từ 40 tới 80 | Mục tiêu thành 80 ngay; hình bắt đầu từ mức đã gán và kết thúc ở đích |
| Đổi đích nhanh | Khi đang chạy, kéo qua 20, 90 rồi 55 | Mục tiêu cuối 55; callback sau dùng đích mới nhất; không để nhiều yêu cầu cùng sở hữu pending |
| Tạm dừng | Bấm tạm dừng trước đích | Không tự chạy tiếp; mục tiêu không đổi; đọc chẩn đoán cho thấy không có yêu cầu chờ |
| Tiếp tục | Bấm xem đến mục tiêu sau tạm dừng | Tạo mốc mới từ mức gán cũ; không lấy lại thời gian của tween đã bỏ |
| Tắt chuyển động giữa chừng | Bỏ chọn checkbox | Hủy yêu cầu, hình về mục tiêu; không đổi dữ liệu đã chọn |
| Đổi lựa chọn hệ thống | Đang chạy thì bật giảm chuyển động | Nhận thay đổi chính sách, dừng và đặt hình tĩnh; bật lại không tự phát |
| Ẩn rồi hiện | Chạy, chuyển tab, quay lại | Dừng theo chính sách lab; không tự tiếp tục; không diễn giải khoảng trống thành mất dữ liệu |
| Đặt lại khi còn việc chờ | Đổi đích rồi bấm đặt lại | Số và hình là 40; callback thuộc thế hệ cũ không được ghi đè |
| Đích bằng mức hiện tại | Ở trạng thái ổn định, bấm xem | Không tạo vòng lặp chỉ để vẽ lại mãi |
| Thiếu API | Trong bộ kiểm thử, cung cấp nhánh không có rAF hoặc MQL listener | Vẫn giữ chọn mục tiêu và hình tĩnh; không thay bằng timer giả màn hình |
| Lỗi yêu cầu | Mock hàm request ném lỗi | Bỏ pending, dữ liệu còn nguyên, hình tĩnh và thông báo phù hợp |

Khi ghi kết quả chạy thật, ghi cả trình duyệt/phiên bản, hệ điều hành, cài đặt giảm chuyển động, trạng thái tab và bước tái hiện. Không chép nguyên bảng thành “đã kiểm thử” nếu mới chỉ đọc mã.

### Những kiểm tra có thể tự động hóa mà không dựng trình duyệt

Một harness điều khiển được hàm request/hủy và phát timestamp giả có thể đối chiếu:

1. Mã yêu cầu bằng 0 vẫn bị hủy đúng.
2. Nhiều input trước lần phát callback chỉ để lại một yêu cầu chờ.
3. Timestamp đầu cho tiến trình 0; sau 300/900/1.200 ms cho các giá trị tuyến tính đã tính.
4. Khi đặt lại, callback cũ bị bỏ qua trước khi đụng pending của yêu cầu mới.
5. Không tự đăng ký thêm sau khi đạt đích.
6. Tắt chuyển động và thiếu hỗ trợ đi vào nhánh tĩnh.
7. Lệnh tạm dừng không đổi target.
8. Trạng thái ẩn không tự chạy lại khi hiện.
9. Chuỗi chẩn đoán không gắn tên “FPS” cho bộ đếm callback.

Harness đó chứng minh logic bộ điều khiển dưới timestamp và sự kiện được cấp. Nó **không chứng minh** trình duyệt thật sẽ phát callback theo lịch giả, CSS đã được paint, phím mũi tên trên range hoạt động hay trình đọc màn hình thông báo đúng.

### Kiểm tra người dùng vẫn hoàn thành việc chọn mục tiêu

Đi hết bằng Tab, Shift+Tab, phím của range và Enter/Space trên nút. Đối chiếu nhãn, dấu focus, thứ tự thao tác và việc không giành tiêu điểm khi hiệu ứng kết thúc. Thử zoom và tùy chọn giảm chuyển động. Nếu kiểm tra với công nghệ hỗ trợ, ghi riêng tổ hợp trình duyệt/AT cùng quan sát thực, thay vì suy kết quả từ `role="status"`.

Thanh trang trí không thể là kênh thông tin duy nhất. Nếu thay dữ liệu thật vào ví dụ, phải xác định nội dung số/trạng thái nào người dùng cần tiếp cận, không chỉ đổi màu của `.fill`.

## Lỗi thường gặp và cách sửa

| Lỗi hoặc giả định | Vấn đề | Hướng sửa |
| --- | --- | --- |
| Cộng một đơn vị mỗi callback | Tốc độ phụ thuộc số lượt, không phải thời gian đã trôi | Tính từ timestamp và một hợp đồng thời gian rõ ràng |
| Tạo một yêu cầu cho mọi input | Nhiều callback tranh ghi cùng hình | Một pending, mô hình mới nhất, quyền sở hữu rõ |
| Dùng 0 làm “không có mã” | Có thể bỏ sót thao tác hủy | Sentinel null và so sánh tường minh |
| Chỉ hủy mã đầu tiên | Những lần đăng ký mới vẫn còn | Lưu đúng yêu cầu đang chờ hiện tại |
| Nghĩ hủy sẽ khôi phục DOM | Hình đã gán vẫn ở đó | Tách pause, snap và reset |
| Đặt dữ liệu nghiệp vụ trong nhánh hoàn tất tween | Tắt chuyển động làm mất hoặc trì hoãn dữ liệu | Chấp nhận dữ liệu trước, hiệu ứng là phần phụ |
| Đặt mốc mới ở mọi callback | Tiến trình luôn gần 0 | Chỉ khởi tạo mốc đầu của đúng chuyển tiếp |
| Không có điều kiện dừng | Hiệu ứng tiếp tục tạo công việc dù đã tới đích | Chặn tỉ lệ và không đăng ký lượt mới ở trạng thái cuối |
| Chỉ đọc giảm chuyển động lúc tải | Lựa chọn hệ thống đổi nhưng hình vẫn chạy | Theo dõi thay đổi và kiểm tra lại điều kiện |
| Bật lại trang thì tự phát bù mọi bước | Hành vi bất ngờ, trạng thái khó giải thích | Chọn chính sách hiện/ẩn trước khi viết handler |
| Ghi status mỗi callback | Nhiễu thông báo và công việc DOM không cần thiết | Chỉ thông báo chuyển trạng thái có ý nghĩa |
| Gọi callback thủ công rồi báo “paint pass” | Trộn bằng chứng logic với hiển thị | Ghi rõ mock, kiểm thử native và quan sát hình ảnh riêng |

## Bài thực hành

Các bài độc lập, tăng từ tính toán tới thiết kế vòng đời. Dùng bản sao tệp và dữ liệu hư cấu; phần có harness là ca mô phỏng, không được đổi nhãn thành kiểm thử trình duyệt.

### Bài 1: Tính đúng trước khi nhìn hình

Chuyển từ 20 tới 80 trong 1.200 ms, timestamp đầu 5.000. Tính mức gán tại 5.000, 5.300, 5.900 và 6.500. Làm lại với chiều từ 80 xuống 20. Đầu ra gồm hai dãy số, mốc tiến trình đạt 1 và lý do không cần biết màn hình bao nhiêu Hz.

### Bài 2: Quan sát việc gom đích

Trong harness, đặt mức đầu 40, các điều kiện chuyển động đều cho phép. Phát ba input 60, 85, 30 nhưng chưa phát callback nào; sau đó cấp callback đầu ở timestamp 1.000. Đầu ra: target/chữ số sau từng input, số yêu cầu chờ trước callback, điểm đầu/đích tween hiện hành, mức gán sau callback và số yêu cầu tiếp theo.

### Bài 3: Chứng minh callback cũ không xóa pending mới

Lưu callback của yêu cầu A khi target là 80. Bấm tạm dừng trước khi A được phát, nhận mục tiêu 20 để có yêu cầu B, cố ý gọi A trong harness, rồi phát B ở timestamp 4.000. Đầu ra là các assertion cho target, transform, bộ đếm hợp lệ, danh tính pending và yêu cầu tiếp theo. Nêu rõ vì sao ca này không chứng minh trình duyệt gọi lại yêu cầu đã hủy.

### Bài 4: Thời lượng theo quãng còn lại

Đổi chính sách thành tốc độ danh nghĩa 40 đơn vị/giây, chặn thời lượng từng đoạn trong 150–1.500 ms. Giữ nguyên target khi tính. Đầu ra: thời lượng cho quãng 2, 20, 90; mã lưu thời lượng trong tween và dùng nó trong step; ca target bằng shown, đổi đích giữa chừng và pause rồi tiếp tục.

### Bài 5: Đóng gói thành widget có thể hủy

Từ bản sao lab, tạo factory nhận một vùng root và trả destroy(). Hai vùng có ID toàn trang khác nhau, nhưng cùng bộ khóa data-ref cho các điều khiển tương ứng. Sau destroy, sự kiện và callback cũ không được ghi DOM của vùng ấy. Đầu ra: bảng tài nguyên, cách tích hợp factory, hủy hai lần, phát callback trễ, và kiểm tra instance B vẫn dùng được khi A bị hủy.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

### Đáp án bài 1

Đặt progress bằng min(1, max(0, now - 5000) / 1200). Chiều tăng cho **20, 35, 65, 80**; chiều giảm cho **80, 65, 35, 20**. Mốc toán học đạt đích là 6.200; callback ở 6.500 chỉ gán đích đã chặn, không vượt quá. Nếu không có callback tại 6.200 thì mã không tự chạy vào mốc ấy; lần callback hợp lệ kế tiếp mới xử lý kết thúc. Số callback không nằm trong công thức, nên không cần suy tốc độ từ tần số màn hình.

### Đáp án bài 2

Sau ba input, target/chữ số lần lượt là 60, 85, 30. Chỉ request đầu tạo pending; hai input tiếp thay tween trong khi request đó còn sở hữu pending. Ngay trước callback, tween là from=40, to=30, start=null và chỉ có **một** yêu cầu chờ. Callback tại 1.000 đặt mốc 1.000, progress=0 và gán 40; sau đó đăng ký đúng một yêu cầu mới vì chưa đạt 30. Các đích 60 và 85 đã bị thay, không được phát lại. Đây là gom một trạng thái mục tiêu, không phải quy tắc được phép bỏ các lệnh độc lập.

### Đáp án bài 3

Chưa phát A nên mức gán vẫn 40. Pause tăng generation, đặt pending=null, hủy mã A và bỏ tween; mục tiêu 80 chưa bị xóa. Input mới đặt target=20 và tạo B với tween từ 40 tới 20. Trước khi gọi A, chụp transform, counts.callbacks và đối tượng B. Khi gọi A cố ý, cả ba phải không đổi và pending vẫn là B, vì guard chạy trước pending=null. Phát B tại 4.000 gán 40, tăng bộ đếm hợp lệ một lần và đăng ký công việc kế tiếp của tween mới. Harness phải lưu được callback đã hủy để ép nhánh cũ; đó là dữ kiện thử do ta cấp, không phải kết luận về lịch native.

### Đáp án bài 4

Thời lượng chưa chặn là quãng / 40 × 1000. Với quãng **2, 20, 90**, kết quả sau chặn là **150, 500, 1.500 ms**. Hai mức chặn làm tốc độ không còn đúng 40 đơn vị/giây ở quãng rất ngắn hoặc rất dài; đây là tốc độ danh nghĩa.

Thêm helper sau hằng duration của bản sao lab:

```js
function durationForDistance(from, to) {
  if (!Number.isFinite(from) || !Number.isFinite(to)) {
    throw new TypeError("Điểm đầu và cuối phải hữu hạn.");
  }
  const distance = Math.abs(to - from);
  if (distance === 0) return 0;
  return Math.min(1500, Math.max(150, distance / 40 * 1000));
}
```

Giữ nhánh shown === target trong start ở trước khi tạo tween. Thay dòng gán tween bằng khối sau; đây là đoạn đặt trong start, không phải một script chạy độc lập:

```js
const segmentDuration = durationForDistance(shown, target);
tween = {
  from: shown,
  to: target,
  start: null,
  duration: segmentDuration
};
```

Trong step, thay mẫu số duration bằng current.duration. Có thể bỏ hằng duration cũ nếu không dùng nữa; không đổi target trong helper. Đổi đích khi đang ở mức 50 tới 70 tạo đoạn mới 500 ms, mốc null và from=50; request đang chờ được dùng lại. Pause rồi play tính lại từ shown gần nhất. Khi shown bằng target, nhánh sẵn có thoát mà không tạo tween có duration=0, nên không chia cho 0 hoặc tạo hiệu ứng tối thiểu thừa. Kiểm thử cả chiều giảm vì helper dùng trị tuyệt đối còn phép nội suy giữ dấu của to - from.

### Đáp án bài 5

Một cách chuyển đầy đủ mà không viết lại toán chuyển tiếp là giữ thân script và sửa đúng các điểm sở hữu sau. Làm trên bản sao, **không chạy đồng thời IIFE nguyên gốc** trên cùng điều khiển.

1. Thay dòng mở IIFE bằng hàm createPreviewWidget(root), thay dòng kết IIFE bằng dấu đóng hàm. Ở đầu hàm lấy document từ root.ownerDocument và window từ document.defaultView; nếu không có window thì ném lỗi trước khi đăng ký listener.
2. Thêm data-ref cho đủ 11 node có ID của lab: target, target-number, motion, fill, policy, status, diagnostics, pause, play, reset, inspect. ID và for vẫn phải duy nhất trên toàn trang, chẳng hạn a-target/for=a-target và b-target/for=b-target; data-ref giống nhau chỉ là khóa truy vấn trong root. Thay mọi document.getElementById của script bằng findRef.
3. Đặt helper dưới đây ở trong factory, trước các đăng ký. Mỗi lần đăng ký hiện có x.addEventListener(type, handler) đổi thành listen(x, type, handler), kể cả media, document và window. Không thay phép kiểm tra hỗ trợ candidate.addEventListener/removeEventListener vì đó không phải lời gọi đăng ký.

```js
let destroyed = false;
const releases = [];

function findRef(name) {
  const node = root.querySelector('[data-ref="' + name + '"]');
  if (node === null) throw new Error("Thiếu điều khiển " + name);
  return node;
}

function listen(target, type, handler) {
  const guarded = (event) => {
    if (!destroyed) handler(event);
  };
  target.addEventListener(type, guarded);
  releases.push(() => target.removeEventListener(type, guarded));
}
```

4. Thêm điều kiện destroyed vào đầu guard của callback rAF: nếu destroyed hoặc pending !== job hoặc job.generation !== generation thì return. Thêm guard tương tự ở đầu requestOne để không nhận đăng ký mới sau khi hủy. Cờ vòng đời và generation giải quyết hai trách nhiệm: instance đã chấm dứt, và job còn thuộc đúng lượt.
5. Sau phần khởi tạo render/status nhưng trước dấu đóng factory, trả đối tượng dưới đây. Nó không sửa status/transform của widget đã hủy:

```js
return Object.freeze({
  destroy() {
    if (destroyed) return;
    destroyed = true;
    cancelPending();
    tween = null;
    counts.lastTime = null;
    for (const release of releases.splice(0)) release();
  }
});
```

Bản lab giả định các API chuẩn đã chọn không bị mã ngoài thay thế lúc chạy; nếu thêm plugin có cleanup có thể ném lỗi, phải thiết kế thu gom lỗi riêng để vẫn thử hết các release. Không dùng destroy này như một bộ gỡ listener của toàn trang.

| Tài nguyên | Chủ sở hữu | Khi destroy |
| --- | --- | --- |
| target/shown/tween/generation | Closure của một factory | Bỏ tween, vô hiệu hóa generation và không nhận sự kiện mới |
| Một job rAF chờ | pending của instance | Hủy đúng job.id, kể cả 0; callback lưu trong harness cũng bị guard |
| Handler input/nút | Đúng root của instance | Gỡ đúng guarded function đã thêm |
| MQL, visibilitychange, pagehide | Đăng ký của instance trên đối tượng ngoài root | Gỡ đúng handler của instance; không gỡ đăng ký của B |

Tạo A và B bằng hai lần gọi factory với hai root khác nhau. Cho cả hai nhận mục tiêu, lưu callback A, gọi A.destroy hai lần: lần hai không phát sinh thao tác gỡ mới. Phát callback A đã lưu và tự gọi guarded handler cũ trong harness: target/transform/bộ đếm A không đổi. Sau đó thao tác B, B vẫn cập nhật và giữ đúng một pending của nó; tạo A mới chỉ khi chủ cũ đã bị hủy và không khởi tạo đè cùng DOM. Kiểm thử bàn phím, media/visibility thật và bộ nhớ là các lượt khác; số release về 0 không chứng minh GC đã thu hồi.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một lần gọi requestAnimationFrame không tự tạo một vòng lặp? Hủy mã cũ có hoàn tác transform đã ghi không?
2. Hai callback nhận cùng timestamp có đồng nghĩa chúng chạy đồng thời hoặc không tốn thời gian không?
3. Vì sao lab ghi target trước khi bắt đầu tween? Tạm dừng hình cần giữ giá trị nào?
4. Nếu một callback tới rất muộn, có phải phát bù từng bước đã lỡ để giữ đúng mục tiêu không?
5. Khi no-preference khớp, ứng dụng có nên tự bật chuyển động không? Điều gì xảy ra khi không theo dõi được MQL?
6. Kiểm thử cấp timestamp giả và kiểm tra style.transform chứng minh điều gì, và chưa chứng minh điều gì?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Mỗi đăng ký chỉ thêm một callback vào tập chờ. Muốn tiếp diễn phải đăng ký yêu cầu mới và tự quyết định điều kiện dừng. Hủy chỉ xử lý yêu cầu còn chờ, không đảo ngược DOM, nên pause/snap/reset có hợp đồng riêng.
2. Không. Timestamp là đầu vào thời gian cho lượt xử lý, không phải phép đo chi phí từng hàm hoặc bằng chứng chạy song song. Callback vẫn có thể tiêu tốn thời gian; không dùng sự bằng nhau của timestamp để suy “miễn phí”.
3. target là lựa chọn thật; tween chỉ là phần trang trí có thể tắt hoặc thất bại. Pause giữ target lẫn mức gán shown gần nhất, bỏ công việc hiệu ứng; reset mới đổi target về 40.
4. Không trong chính sách lab. Tiến trình tính từ mốc và thời gian được cấp, bị chặn tại 1; khi trang ẩn lab chủ động pause và chỉ tạo đoạn mới sau lệnh. Nhu cầu thời gian nghiệp vụ thật phải có nguồn và hợp đồng riêng, không phát bù các callback tưởng tượng.
5. Không. Nó chỉ cho biết không có lựa chọn giảm chuyển động được hệ thống biểu lộ, không phải sự đồng ý cho mọi hiệu ứng. Lab còn yêu cầu checkbox và thao tác mới; thiếu MQL hoặc listener phù hợp thì đi nhánh tĩnh mà vẫn giữ chức năng.
6. Nó kiểm tra phép tính, quyền sở hữu, số yêu cầu và giá trị ghi DOM trong điều kiện harness cung cấp. Nó chưa chứng minh lịch rAF native, CSS/paint, tần số màn hình, hiệu năng, bàn phím hoặc AT; các kết luận đó cần môi trường và quan sát tương ứng.

</details>

## Checklist trước khi xuất bản

- [ ] Dữ liệu target và chữ số cập nhật ngay khi đầu vào hợp lệ, độc lập với hiệu ứng.
- [ ] shown được mô tả là giá trị đã gán, không phải một phép đo pixel đã hiện.
- [ ] Mỗi bộ điều khiển giữ nhiều nhất một yêu cầu chờ và không làm mất ID 0.
- [ ] Callback cũ kiểm tra quyền sở hữu trước khi xóa pending hoặc ghi DOM.
- [ ] Mốc thời gian chỉ đặt ở callback đầu của từng tween; tỉ lệ được chặn và có nhánh kết thúc.
- [ ] Pause, snap, reset và destroy có kết quả riêng, không vô tình xóa lựa chọn.
- [ ] Mặc định tĩnh; thiếu hỗ trợ hoặc yêu cầu giảm chuyển động vẫn chọn mục tiêu được.
- [ ] Đổi chính sách hệ thống và ẩn/hiện không tự phát lại chuyển động khi chưa có lệnh.
- [ ] Không cập nhật live status từng callback và không đưa phần trang trí thành nguồn dữ liệu duy nhất.
- [ ] Các bài mở rộng có dữ kiện/đầu ra/đáp án khớp và không chạy hai bộ điều khiển trên cùng DOM.
- [ ] Báo cáo tách kiểm thử logic mô phỏng khỏi native rAF, CSS/paint, bàn phím và AT.
- [ ] Nguồn về rAF, timestamp và giảm chuyển động là tài liệu chính thức; không tuyên bố nhịp cố định, GPU hoặc paint đã được xác nhận.

## 9. Điều cần giữ lại

rAF không phải timer chính xác, không tự tạo một animation và không phải tín hiệu “đã paint”. Giá trị của nó nằm ở một hợp đồng điều phối hình ảnh phù hợp với phần việc render của trình duyệt.

Thiết kế vững gồm ba lớp:

1. **Mô hình đúng:** lựa chọn dữ liệu được chấp nhận độc lập với hiệu ứng.
2. **Quyền sở hữu rõ:** tối đa một việc chờ, có điều kiện kết thúc, hủy và callback cũ không ghi đè.
3. **Bằng chứng trung thực:** timestamp/mocks giúp kiểm tra toán và luồng; native browser, hình ảnh, bàn phím và AT cần được quan sát ở môi trường tương ứng.

Ưu tiên điều khiển còn dùng được và kết quả còn đọc được khi không có chuyển động. Một giao diện tĩnh đúng và dễ hiểu có giá trị hơn một vòng lặp mượt trên máy thử nhưng làm mất lựa chọn của người dùng.

## Tài liệu tham khảo

- [WHATWG HTML: Animation frames](https://html.spec.whatwg.org/multipage/imagebitmap-and-animations.html#animation-frames): hợp đồng đăng ký, hủy và duyệt callback.
- [WHATWG HTML: Event loop processing model](https://html.spec.whatwg.org/multipage/webappapis.html#event-loop-processing-model): bối cảnh cập nhật render, không dùng để suy lịch paint cố định.
- [High Resolution Time Level 3](https://www.w3.org/TR/hr-time-3/): đơn vị và mô hình đồng hồ cho thời gian độ phân giải cao.
- [MDN: Window.requestAnimationFrame](https://developer.mozilla.org/en-US/docs/Web/API/Window/requestAnimationFrame): tham số timestamp, sử dụng mã yêu cầu và cách đọc API.
- [CSSWG Media Queries Level 5: prefers-reduced-motion](https://www.w3.org/TR/mediaqueries-5/#prefers-reduced-motion): định nghĩa lựa chọn giảm chuyển động; bản được đối chiếu là Working Draft.
- [CSSOM View: MediaQueryList](https://drafts.csswg.org/cssom-view/#the-mediaquerylist-interface): theo dõi việc truy vấn media đổi trạng thái khớp.
- [CSS Transforms Level 1](https://www.w3.org/TR/css-transforms-1/#transform-rendering): mô hình transform; không phải lời hứa tự động tăng tốc phần cứng.
