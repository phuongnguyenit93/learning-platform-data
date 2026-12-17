# Tạo và hủy hoạt ảnh với Web Animations API

> **Trọng tâm bài học:** Tạo, điều khiển và hủy một lượt hoạt ảnh bằng Web Animations API, đồng thời xử lý đúng promise và callback của lượt đó. **Nguyên tắc cốt lõi:** Trạng thái ứng dụng phải đúng dù chuyển động hoàn thành, bị hủy hay được bỏ qua; chỉ lượt còn thuộc quyền sở hữu của thành phần mới được cập nhật giao diện sau khi chờ.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Tạo hoạt ảnh bằng `Element.animate()` và lưu đối tượng `Animation` trả về.
- Phân biệt keyframe, thời lượng, trạng thái phát và ảnh hưởng lên kiểu dáng.
- Chọn đúng `pause()`, `play()`, `finish()` hoặc `cancel()`.
- Xử lý cả nhánh hoàn thành lẫn nhánh bị hủy của `animation.finished`.
- Thay lượt phát cũ bằng lượt mới mà callback cũ không ghi đè giao diện.
- Giữ kết quả nghiệp vụ khi bỏ qua chuyển động và dọn tài nguyên khi tháo thành phần.

## 1. Bối cảnh và phạm vi

Một nút “Đánh dấu đã xem” có thể cập nhật nội dung ngay rồi chạy một chuyển động nhỏ để thu hút sự chú ý. Nếu người học bấm liên tiếp, chuyển trang hoặc bật chế độ giảm chuyển động, ứng dụng phải dừng được phần trang trí mà không làm mất kết quả vừa cập nhật.

Đó là vấn đề của **vòng đời hoạt ảnh**, không chỉ của hai khung hình đẹp. Trong bài này, ta dùng Web Animations API để tạo chuyển động, giữ quyền điều khiển và hủy đúng hoạt ảnh do thành phần của mình sở hữu.

Bạn cần biết cách chọn phần tử DOM, đăng ký sự kiện, đọc giá trị biểu mẫu, dùng `Promise` và `async`/`await`. Ví dụ chạy trong trang web với DOM của trình duyệt, không phải chương trình Node.js hay mã thực thi trong Web Worker.

Phạm vi chính là hoạt ảnh hữu hạn theo thời gian của tài liệu. Các timeline gắn với cuộn, phép tổng hợp nhiều hiệu ứng và biên tập đường chuyển động chuyên sâu không phải điều kiện để hoàn thành bài này.

## 2. Hiểu đối tượng mình đang tạo

Sơ đồ dưới đây phân biệt chủ sở hữu trong mã ứng dụng với đối tượng phát, hiệu ứng và phần tử nhận kiểu dáng. Với ví dụ dùng timeline mặc định của tài liệu, các quan hệ chính là:

```mermaid
flowchart TD
    UI["Bộ điều khiển của thành phần"] -->|giữ tham chiếu và gọi lệnh| A["Animation"]
    A -->|tham chiếu nguồn thời gian| T["DocumentTimeline"]
    A -->|điều khiển phát| E["KeyframeEffect"]
    E -->|đóng góp giá trị kiểu dáng| D["Phần tử DOM"]
    UI -->|cập nhật trạng thái ổn định| D
```

Với cách viết thông dụng, bạn không cần tự tạo từng lớp:

```js
// Đoạn rút gọn: marker là một phần tử DOM đã có trong trang.
const animation = marker.animate(
  [
    { transform: "translateX(0px)", opacity: 1 },
    { transform: "translateX(24px)", opacity: 0.5 },
    { transform: "translateX(0px)", opacity: 1 },
  ],
  { duration: 900, iterations: 1, fill: "none" },
);

// Đăng ký xử lý trước khi nơi khác có thể gọi cancel().
animation.finished.catch((error) => {
  if (error.name !== "AbortError") console.error(error);
});
```

`Element.animate()` tạo hoạt ảnh và bắt đầu phát; nó trả về `Animation`, không trả về phần tử DOM và cũng không trả về `Promise`. Muốn điều khiển lượt phát đó, giữ `animation`. Gọi `marker.animate(...)` lần nữa tạo một hoạt ảnh khác, không tự biến thành thao tác “phát lại đối tượng cũ”. Xem [tài liệu `Element.animate()`](https://developer.mozilla.org/en-US/docs/Web/API/Element/animate).

Đừng bỏ qua giá trị trả về nếu yêu cầu của giao diện có “dừng”, “thay lượt”, “hủy khi đóng” hoặc “tiếp tục”. Không giữ tham chiếu khiến việc xác định đúng chủ sở hữu khó hơn nhiều.

## 3. Khung hình nói gì, thời gian nói gì?

### 3.1. Keyframe là mốc giá trị, không phải từng khung hình hiển thị

Mỗi object trong mảng mô tả những giá trị mà hiệu ứng đi qua. Trình duyệt tính các giá trị trung gian; bạn không viết vòng lặp đổi `style` theo từng mili giây.

```js
const keyframes = [
  { offset: 0, transform: "translateX(0px)", opacity: 1 },
  { offset: 0.35, transform: "translateX(28px)", opacity: 0.55 },
  { offset: 1, transform: "translateX(0px)", opacity: 1 },
];
```

`offset` nằm trong khoảng `0` đến `1`, theo thứ tự không giảm. Nó là vị trí chuẩn hóa trong một chu kỳ, không phải số mili giây. Với `easing: "linear"`, mốc `0.35` ứng với 35% thời lượng chu kỳ. Nếu đặt easing cho toàn hiệu ứng, quan hệ giữa thời gian thực đã trôi qua và vị trí keyframe không còn tuyến tính. Khi bỏ `offset`, các mốc chưa chỉ định được phân bố theo quy tắc của API. Xem [định dạng keyframe](https://developer.mozilla.org/en-US/docs/Web/API/Web_Animations_API/Keyframe_Formats).

Giữ cùng dạng `transform` ở các mốc giúp ví dụ dễ đọc: đều dùng `translateX(...)`, thay vì trộn xoay, tịnh tiến và ma trận ngay từ đầu. Đây là lựa chọn thiết kế bài tập, không phải yêu cầu rằng mọi hoạt ảnh đều phải dùng một dạng biến đổi.

### 3.2. Timing là cách đi qua các mốc

| Tùy chọn | Ý nghĩa cần nhớ | Lựa chọn trong ví dụ |
| --- | --- | --- |
| `duration` | Thời lượng một chu kỳ, đơn vị mili giây | Số nguyên từ 200 đến 3000 |
| `delay` | Khoảng chờ trước khi bắt đầu phần hoạt động | Không thêm độ trễ |
| `iterations` | Số chu kỳ | `1` |
| `easing` | Cách tiến triển trong một chu kỳ | `"ease-out"` |
| `direction` | Hướng phát trong chu kỳ | Mặc định `"normal"` |
| `fill` | Hiệu ứng có đóng góp kiểu dáng ngoài khoảng hoạt động hay không | `"none"` |

`duration: 900` nghĩa là 900 ms, không phải 900 giây. Thời lượng một chu kỳ cũng không mặc nhiên là toàn bộ thời gian có tính cả độ trễ và nhiều lần lặp. Với một chu kỳ, không độ trễ và tốc độ phát mặc định, ví dụ gần với mô hình đơn giản “phát trong khoảng 900 ms”. Tham khảo [các tùy chọn timing của `KeyframeEffect`](https://developer.mozilla.org/en-US/docs/Web/API/KeyframeEffect/KeyframeEffect).

Bài học chủ động dùng thời lượng hữu hạn và không thay `playbackRate`. Điều này giúp người học quan sát rõ một lượt bắt đầu và kết thúc. Không đổi sang `iterations: Infinity` rồi vẫn kỳ vọng `finished` tự hoàn thành sau một chu kỳ.

### 3.3. CSS ổn định và hiệu ứng tạm thời nên có ranh giới

Một dấu chấm trang trí có thể nằm yên nhờ CSS:

```css
.marker {
  transform: translateX(0px);
  opacity: 1;
}
```

Hoạt ảnh làm nó dịch đi rồi trở lại. Khung cuối trùng với CSS ổn định nên khi hiệu ứng ngừng đóng góp, dấu chấm không nhảy sang một vị trí ngoài ý muốn.

Đây là quyết định quan trọng hơn việc chọn `ease-out` hay `linear`: **trang vẫn đúng và dùng được khi hoàn toàn không có chuyển động**.

## 4. Tạm dừng, hoàn thành và hủy không giống nhau

| Thao tác | Ý định | Điều không nên suy ra |
| --- | --- | --- |
| `pause()` | Giữ hoạt ảnh ở vị trí hiện tại để có thể tiếp tục | Không có nghĩa là hủy hiệu ứng |
| `play()` | Bắt đầu hoặc tiếp tục phát đối tượng đó | Không nhất thiết tạo đối tượng mới |
| `finish()` | Đi tới điểm kết thúc theo hướng phát hiện tại | Không đồng nghĩa với `cancel()` |
| `cancel()` | Hủy phát và loại đóng góp của hiệu ứng đó | Không xóa DOM, không hoàn tác dữ liệu ứng dụng |

Một hoạt ảnh sau khi bị `cancel()` không phải một object JavaScript đã bị phá hủy. Nếu mã vẫn giữ tham chiếu, mã có thể gọi `play()` lại. Trong ứng dụng, ta thường chủ động bỏ tham chiếu của lượt đã hủy để biểu diễn rằng thành phần không còn quản lý lượt đó.

### 4.1. `playState` là trạng thái của hoạt ảnh

Các giá trị thường gặp:

- `idle`: thời gian hiện tại chưa xác định và không có tác vụ phát/dừng đang chờ.
- `running`: hoạt ảnh đang chạy.
- `paused`: hoạt ảnh đang tạm dừng.
- `finished`: hoạt ảnh đã tới một biên kết thúc.

`pending` là thuộc tính boolean riêng. Không kiểm tra `animation.playState === "pending"`. Ngay sau yêu cầu phát hoặc tạm dừng, một thao tác đồng bộ hóa nội bộ có thể chưa hoàn tất. Đọc thêm [trạng thái phát](https://developer.mozilla.org/en-US/docs/Web/API/Animation/playState) và [thuộc tính `pending`](https://developer.mozilla.org/en-US/docs/Web/API/Animation/pending).

```text
Tạo bằng animate() → chạy → hoàn thành
                       ↕
                    tạm dừng

Từ một lượt đang hoạt động:
    cancel() → idle, bỏ đóng góp của hiệu ứng
```

Sơ đồ là mô hình quan sát cho bài tập, không thay thế toàn bộ thuật toán trạng thái của đặc tả. Đặc biệt, có trạng thái chờ xử lý không được biểu diễn thành một nút riêng trong sơ đồ.

### 4.2. Đừng dùng `finish()` như “hủy nhưng nhanh hơn”

`finish()` đưa thời gian phát tới điểm kết thúc phù hợp với hướng hiện tại. Nó có thể hoàn tất cả một hoạt ảnh đang tạm dừng. Với cấu hình như tốc độ hiệu dụng bằng `0`, hoặc phát tiến tới điểm cuối vô hạn, thao tác có thể ném `DOMException` tên `InvalidStateError`. Đó không phải lý do để bắt lỗi rồi gọi API vô điều kiện ở mọi nơi. Hãy thiết kế timing phù hợp với thao tác mà giao diện cung cấp. Các điều kiện cụ thể được quy định trong [thuật toán hoàn thành hoạt ảnh](https://drafts.csswg.org/web-animations-1/#finishing-an-animation).

Trong bài này, nút “Tới cuối” có nghĩa là người dùng muốn kết thúc ngay phần trang trí. Nút “Hủy chuyển động” có nghĩa là bỏ phần trang trí đang chạy. Hai nút không làm thay đổi dấu “Đã xem”.

## 5. `finished` cần cả hai nhánh kết quả

`animation.finished` là một `Promise` hoàn thành khi lượt hoạt ảnh đạt trạng thái kết thúc. Khi hoạt ảnh rời trạng thái `finished` để phát tiếp một lượt mới, thuộc tính này cung cấp promise mới. Vì vậy, đừng giữ một promise đã hoàn thành từ lượt trước rồi dùng nó để chờ mọi lượt sau. Xem [thuộc tính `Animation.finished`](https://developer.mozilla.org/en-US/docs/Web/API/Animation/finished).

Hủy một lượt còn đang chờ hoàn thành có thể làm promise đó bị reject với `AbortError`. Sau `cancel()`, `currentTime` và `startTime` trở thành `null`. Đây là hành vi dự kiến của API, không tự động là lỗi nghiệp vụ. Xem [phương thức `Animation.cancel()`](https://developer.mozilla.org/en-US/docs/Web/API/Animation/cancel).

Mẫu tối thiểu để hiểu hai nhánh:

```js
async function waitForAnimation(animation) {
  try {
    await animation.finished;
    return "finished";
  } catch (error) {
    if (error.name === "AbortError") return "cancelled";
    throw error;
  }
}
```

Đây chỉ là hàm chờ, chưa giải quyết quyền sở hữu DOM. Nếu gọi hàm này, nơi gọi vẫn phải xử lý lỗi ngoài `AbortError`. Ví dụ hoàn chỉnh bên dưới đưa việc chờ vào bộ điều khiển để kiểm tra cả lượt hiện hành trước khi ghi giao diện.

Không dùng `setTimeout(..., duration)` để giả lập “đã hoàn thành”. Người dùng có thể tạm dừng, hủy hoặc yêu cầu tới cuối trước hạn; hẹn giờ đó không phản ánh vòng đời hoạt ảnh nữa.

## 6. Ví dụ hoàn chỉnh: đánh dấu đã xem, điều khiển và hủy phần trang trí

Tạo một file HTML với toàn bộ nội dung sau, mở bằng trình duyệt hiện đại trong môi trường phát triển web của bạn. Ví dụ không tải thư viện, không gọi mạng và không lưu dữ liệu. Tải lại trang sẽ trở về “Chưa xem”.

Dữ kiện đầu vào ban đầu là `seen = false`, chưa giữ hoạt ảnh nào, thời lượng `900` ms và dấu chấm ở `translateX(0px)`, `opacity: 1`. Đầu ra cần kiểm chứng: nhập thời lượng hợp lệ rồi bấm đánh dấu sẽ hiện “Đã xem” ngay; hoàn thành hoặc hủy chỉ đưa dấu chấm về tư thế CSS ổn định, không đưa bài về “Chưa xem”.

Kịch bản thiết kế:

1. “Đánh dấu và phát” cập nhật dấu đã xem, rồi tạo một lượt trang trí.
2. Bấm lại thay lượt cũ, không chồng thêm nhiều hoạt ảnh.
3. “Tạm dừng”, “Tiếp tục” và “Tới cuối” điều khiển lượt đang giữ.
4. “Hủy chuyển động” không hoàn tác dấu đã xem.
5. “Đặt lại bài” mới là thao tác đưa dữ liệu ví dụ về “Chưa xem”.
6. Nếu người dùng yêu cầu giảm chuyển động, vẫn đánh dấu nhưng không phát phần trang trí.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Điều khiển Web Animations API</title>
  <style>
    * { box-sizing: border-box; }
    body {
      margin: 0;
      padding: 1.5rem;
      font: 1rem/1.6 system-ui, sans-serif;
      color: #17263c;
      background: #f3f6fb;
    }
    main { max-width: 46rem; margin-inline: auto; }
    .card {
      padding: 1.25rem;
      border: 2px solid #697c97;
      border-radius: 0.8rem;
      background: white;
    }
    .card[data-seen="true"] { border-color: #176741; }
    .track {
      min-height: 2rem;
      padding-block: 0.4rem;
      padding-inline-end: 2rem;
    }
    .marker {
      display: block;
      width: 1rem;
      height: 1rem;
      border-radius: 50%;
      background: #205fbd;
      transform: translateX(0px);
      opacity: 1;
    }
    .controls { display: flex; flex-wrap: wrap; gap: 0.5rem; }
    button, input { font: inherit; }
    button { padding: 0.45rem 0.7rem; cursor: pointer; }
    button:disabled { cursor: default; }
    button:focus-visible, input:focus-visible {
      outline: 3px solid #805500;
      outline-offset: 3px;
    }
    input { width: 7rem; }
    output { display: block; min-height: 3.2rem; margin-top: 0.75rem; }
  </style>
</head>
<body>
  <main>
    <h1>Một lượt hoạt ảnh do một thành phần sở hữu</h1>
    <section id="lesson-demo" class="card" data-seen="false"
             aria-labelledby="lesson-title">
      <h2 id="lesson-title">Bài thực hành DOM</h2>
      <p>Trạng thái bài: <strong id="seen-state">Chưa xem</strong></p>
      <div class="track" aria-hidden="true">
        <span id="marker" class="marker"></span>
      </div>
      <p>
        <label for="duration">Thời lượng một lượt (ms):</label>
        <input id="duration" type="number" min="200" max="3000"
               step="1" value="900" required>
      </p>
      <div class="controls">
        <button id="start" type="button">Đánh dấu và phát</button>
        <button id="pause" type="button" disabled>Tạm dừng</button>
        <button id="resume" type="button" disabled>Tiếp tục</button>
        <button id="finish" type="button" disabled>Tới cuối</button>
        <button id="cancel" type="button" disabled>Hủy chuyển động</button>
        <button id="inspect" type="button" disabled>Đọc trạng thái</button>
        <button id="reset" type="button">Đặt lại bài</button>
      </div>
      <output id="animation-state" aria-live="polite">Chưa có lượt phát.</output>
    </section>
  </main>

  <script type="module">
    function mountLessonDemo(root) {
      if (!(root instanceof HTMLElement)) {
        throw new TypeError("Không tìm thấy gốc của demo.");
      }

      const get = (id) => {
        const node = root.querySelector(`#${id}`);
        if (!node) throw new Error(`Thiếu phần tử #${id}.`);
        return node;
      };

      const ui = {
        marker: get("marker"),
        seen: get("seen-state"),
        duration: get("duration"),
        start: get("start"),
        pause: get("pause"),
        resume: get("resume"),
        finish: get("finish"),
        cancel: get("cancel"),
        inspect: get("inspect"),
        reset: get("reset"),
        state: get("animation-state"),
      };
      const motion = window.matchMedia("(prefers-reduced-motion: reduce)");
      const canAnimate = typeof ui.marker.animate === "function";
      const subscriptions = [];
      const playbackButtons = [
        ui.pause, ui.resume, ui.finish, ui.cancel, ui.inspect,
      ];

      let seen = false;
      let active = null;
      let generation = 0;
      let disposed = false;

      function listen(target, type, handler) {
        target.addEventListener(type, handler);
        subscriptions.push([target, type, handler]);
      }

      function announce(message) {
        ui.state.textContent = message;
      }

      function render() {
        root.dataset.seen = String(seen);
        ui.seen.textContent = seen ? "Đã xem" : "Chưa xem";
        ui.start.disabled = disposed;
        ui.reset.disabled = disposed;
        ui.duration.disabled = disposed;
        for (const button of playbackButtons) {
          button.disabled = disposed || active === null;
        }
      }

      function invalidateCurrent() {
        // Thu hồi quyền ghi của callback cũ trước khi hủy hoạt ảnh cũ.
        generation += 1;
        const previous = active;
        active = null;
        if (previous) previous.cancel();
        render();
      }

      function owns(animation, ticket) {
        return !disposed && ticket === generation && active === animation;
      }

      function describe(animation) {
        return `${animation.playState}; pending=${animation.pending}`;
      }

      async function observe(animation, ticket) {
        try {
          await animation.finished;
        } catch (error) {
          if (!owns(animation, ticket)) return;
          active = null;
          animation.cancel();
          render();
          if (error.name === "AbortError") {
            announce("Lượt hiện hành đã bị hủy; dấu đã xem không đổi.");
          } else {
            console.error(error);
            announce("Không theo dõi được hoạt ảnh; dấu đã xem không đổi.");
          }
          return;
        }

        if (!owns(animation, ticket)) return;
        active = null;
        // CSS đã mô tả tư thế cuối ổn định; không giữ hiệu ứng tồn dư.
        animation.cancel();
        render();
        announce("Hoạt ảnh kết thúc; dấu đã xem được giữ.");
      }

      function start() {
        if (disposed) return;
        const duration = Number(ui.duration.value);
        if (!ui.duration.checkValidity() || !Number.isFinite(duration)
            || !Number.isInteger(duration)) {
          ui.duration.reportValidity();
          announce("Nhập số nguyên từ 200 đến 3000 ms; lượt cũ không đổi.");
          return;
        }

        invalidateCurrent();
        seen = true;
        render();

        if (motion.matches) {
          announce("Đã xem. Bỏ qua chuyển động theo tùy chọn giảm chuyển động.");
          return;
        }
        if (!canAnimate) {
          announce("Đã xem. Trình duyệt không cung cấp Element.animate().");
          return;
        }

        let animation;
        try {
          animation = ui.marker.animate(
            [
              { offset: 0, transform: "translateX(0px)", opacity: 1 },
              { offset: 0.35, transform: "translateX(28px)", opacity: 0.55 },
              { offset: 1, transform: "translateX(0px)", opacity: 1 },
            ],
            { duration, iterations: 1, easing: "ease-out", fill: "none" },
          );
        } catch (error) {
          console.error(error);
          announce("Đã xem, nhưng không tạo được phần trang trí.");
          return;
        }

        active = animation;
        void observe(animation, generation);
        render();
        announce(`Đã yêu cầu phát: ${describe(animation)}.`);
      }

      function control(action, label) {
        if (disposed || !active) return;
        const animation = active;
        try {
          action(animation);
          render();
          announce(`${label}: ${describe(animation)}.`);
        } catch (error) {
          console.error(error);
          announce("Không thực hiện được lệnh điều khiển hoạt ảnh.");
        }
      }

      function cancel() {
        if (disposed) return;
        invalidateCurrent();
        announce("Đã hủy chuyển động; dấu đã xem không đổi.");
      }

      function reset() {
        if (disposed) return;
        invalidateCurrent();
        seen = false;
        render();
        announce("Đã đặt lại bài về Chưa xem.");
      }

      function onMotionChange() {
        if (disposed || !motion.matches || !active) return;
        invalidateCurrent();
        announce("Đã dừng chuyển động theo tùy chọn mới; dấu đã xem không đổi.");
      }

      function dispose() {
        if (disposed) return;
        invalidateCurrent();
        disposed = true;
        for (const [target, type, handler] of subscriptions) {
          target.removeEventListener(type, handler);
        }
        subscriptions.length = 0;
        render();
        announce("Bộ điều khiển đã được tháo.");
      }

      listen(ui.start, "click", start);
      listen(ui.pause, "click", () => control((a) => a.pause(), "Yêu cầu tạm dừng"));
      listen(ui.resume, "click", () => control((a) => a.play(), "Yêu cầu tiếp tục"));
      listen(ui.finish, "click", () => control((a) => a.finish(), "Yêu cầu tới cuối"));
      listen(ui.cancel, "click", cancel);
      listen(ui.inspect, "click", () => {
        if (!disposed && active) announce(`Ảnh chụp trạng thái: ${describe(active)}.`);
      });
      listen(ui.reset, "click", reset);
      listen(motion, "change", onMotionChange);
      render();

      return { start, cancel, reset, dispose };
    }

    const lessonDemo = mountLessonDemo(document.querySelector("#lesson-demo"));
    // Khi tích hợp vào màn hình/component, nơi sở hữu gọi:
    // lessonDemo.dispose();
    // trước khi tháo màn hình/component đó.
  </script>
</body>
</html>
```

Ví dụ giả định các API DOM hiện đại và `MediaQueryList.addEventListener()` có sẵn. Nó kiểm tra riêng khả năng `Element.animate()` vì thiếu phần nâng cấp hình ảnh này không nên chặn nút đánh dấu. Nếu hỗ trợ trình duyệt cũ là yêu cầu thật, cần xác định ma trận hỗ trợ và bổ sung tương thích cho từng API được dùng, không coi một kiểm tra `animate` là kiểm tra toàn bộ nền tảng.

Ba quyết định thiết kế cần đối chiếu khi chạy sản phẩm mẫu:

1. **Cập nhật dữ liệu trước chuyển động:** `seen = true` và `render()` chạy trước nhánh giảm chuyển động hoặc nhánh thiếu API. Kết quả chính không phụ thuộc vào khả năng phát hiệu ứng.
2. **Thay lượt có chủ sở hữu:** `generation` và tham chiếu `active` cùng xác định quyền ghi sau `await`. Lượt bị thay không được thông báo đè lên lượt mới, dù nó bị reject hay đã fulfilled.
3. **Trả về CSS thay vì giữ hiệu ứng:** Khung cuối trùng tư thế nghỉ, `fill: "none"` và cleanup chỉ tác động đúng object đang giữ. Không cần dùng inline style để lưu dấu đã xem.

Nhánh biên có thể kiểm chứng riêng: khi đang có một lượt hợp lệ, đổi ô thời lượng thành `100` rồi bấm đánh dấu. Trang phải báo nhập số nguyên từ 200 đến 3000 ms và giữ nguyên lượt đang chạy; kiểm tra đầu vào diễn ra trước mọi thao tác thay lượt. Khi tùy chọn giảm chuyển động được bật giữa lượt, hiệu ứng bị hủy nhưng “Đã xem” vẫn còn.

## 7. Đọc luồng xử lý thay vì chỉ đọc hiệu ứng

### 7.1. Kiểm tra dữ liệu trước khi thay lượt

Thời lượng phải đáp ứng ràng buộc của `<input>` và là số nguyên hữu hạn. Kiểm tra thất bại thì không hủy lượt cũ, không đặt dấu đã xem và không tạo hoạt ảnh mới.

Đổi giá trị ô nhập trong khi hoạt ảnh đang chạy cũng không tự cập nhật timing của lượt đó. Trong ví dụ, giá trị mới chỉ được đọc khi bấm “Đánh dấu và phát” lần tiếp theo. Điều này tránh một giao diện ngầm có nhiều nguồn điều khiển thời gian.

### 7.2. Trạng thái bài và trạng thái hoạt ảnh là hai thứ

`seen` trả lời “bài đã được đánh dấu chưa?”. `active` trả lời “bộ điều khiển đang sở hữu hoạt ảnh nào?”. Không dùng `active !== null` để suy ra đã xem, cũng không dùng `playState === "finished"` làm bằng chứng dữ liệu đã được lưu.

```text
Bấm Đánh dấu và phát
    ↓
Xác thực thời lượng
    ↓
Thay lượt cũ → seen = true → cập nhật DOM
                              ↓
                Có thể phát phần trang trí không?
                     /                  \
                   có                    không
                   ↓                       ↓
            tạo Animation             dừng tại đây
```

Khi ứng dụng thật cần gửi dữ liệu bằng Fetch, trạng thái “đã lưu thành công” phải đến từ luồng dữ liệu của ứng dụng, không đến từ `animation.finished`. Hoạt ảnh kết thúc không chứng minh máy chủ đã nhận bản ghi.

### 7.3. Một chủ sở hữu, tối đa một lượt hiện hành

`invalidateCurrent()` tăng `generation`, tách `active` ra rồi mới gọi `cancel()` trên lượt trước. Thứ tự này quan trọng: trước khi nhánh chờ cũ có cơ hội chạy, bộ điều khiển đã công bố rằng lượt cũ không còn quyền cập nhật giao diện.

Giả sử có hai lượt A và B:

```text
A được tạo, observe(A, 1) đang chờ
Người dùng bấm lại
    generation thành 2
    A bị hủy
    B được tạo, active = B
Nhánh chờ của A được tiếp tục
    ticket 1 khác generation 2 → return
B vẫn là lượt hiện hành
```

Kiểm tra `owns()` còn so sánh đúng object `Animation`. Đây là cách diễn đạt quyền sở hữu trực tiếp, không phụ thuộc vào việc một thông báo sự kiện đến sớm hay muộn.

Chỉ kiểm tra `AbortError` chưa đủ. Một promise của lượt cũ có thể đã fulfilled, nhưng callback chưa chạy thì người dùng hoặc mã khác đã thay trạng thái. Kiểm tra quyền sở hữu phải có cả ở nhánh thành công lẫn nhánh lỗi.

### 7.4. Vì sao hoàn thành rồi vẫn gọi `cancel()`?

Trong demo, “hoàn thành” đã được quan sát trước. Sau đó, bộ điều khiển bỏ tham chiếu và dọn hiệu ứng. CSS mô tả đúng tư thế nghỉ nên không cần giữ một lớp hiệu ứng để ép dấu chấm đứng yên.

Lời gọi dọn này không biến kết quả đã fulfilled của promise vừa chờ thành một lần thất bại. Promise không đổi từ fulfilled sang rejected. Tuy vậy, mã không gọi `cancel()` rồi mới bắt đầu chờ với kỳ vọng nhận thông báo hoàn thành bình thường.

### 7.5. Văn bản trạng thái là ảnh chụp, không phải đồng hồ trực tiếp

Thông báo “Đã yêu cầu phát” hoặc “Yêu cầu tạm dừng” đọc `playState` và `pending` tại thời điểm xử lý nút. Sau khi trình duyệt hoàn tất tác vụ đang chờ, văn bản cũ không tự đổi. Nút “Đọc trạng thái” lấy một ảnh chụp mới.

Không cần một vòng `requestAnimationFrame()` cập nhật live region từng khung hình chỉ để thể hiện `currentTime`. Người dùng công nghệ hỗ trợ cần thông báo có ý nghĩa, không phải hàng chục thông báo thời gian mỗi giây.

## 8. `fill` không phải lưu trạng thái ứng dụng

Một hiểu lầm phổ biến là thêm `fill: "forwards"` sẽ “ghi luôn kiểu dáng cuối vào CSS”. Thực tế, đó là lựa chọn về thời gian hiệu ứng còn đóng góp giá trị. Nó không tự sửa stylesheet, không ghi dữ liệu và không mặc nhiên thay `element.style` bằng khung cuối.

Có ba chiến lược khác nhau:

| Chiến lược | Khi phù hợp | Trách nhiệm còn lại |
| --- | --- | --- |
| CSS/class mô tả trạng thái ổn định, hoạt ảnh chỉ là phần chuyển tiếp | Thành phần có trạng thái mở/đóng, đã chọn/chưa chọn hoặc phần trang trí ngắn | Cập nhật trạng thái và dọn đúng lượt |
| Giữ hiệu ứng với `fill: "forwards"` | Thử nghiệm hoặc trường hợp thật sự cần hiệu ứng tiếp tục đóng góp | Quản lý hiệu ứng còn giữ, tránh cản kiểu dáng về sau |
| `commitStyles()` rồi hủy hiệu ứng | Cần chụp các giá trị hiện tại thành inline style có chủ đích | Quản lý inline style và đường đặt lại |

`commitStyles()` ghi các giá trị tính toán của hiệu ứng vào thuộc tính `style` của phần tử đích. Đây là một thay đổi lâu dài hơn việc chỉ hiển thị hiệu ứng. Tài liệu có ví dụ kết hợp chờ hoàn thành, commit và hủy tại [phương thức `Animation.commitStyles()`](https://developer.mozilla.org/en-US/docs/Web/API/Animation/commitStyles).

Trước khi chọn chiến lược commit, hãy trả lời:

- Thành phần có thực sự muốn sở hữu các inline style đó không?
- Khi đặt lại, cần khôi phục giá trị trước hay xóa những thuộc tính nào do mình tạo?
- Trong lúc chờ, thành phần có còn được render và còn sở hữu lượt phát không?
- Nhánh bị hủy hoặc commit thất bại sẽ để giao diện ở trạng thái nào?

Không dùng `element.removeAttribute("style")` như cách dọn mặc định: nó có thể xóa cả kiểu dáng do phần khác quản lý. Cũng không dùng `commitStyles()` để che lỗi thiết kế trạng thái. Demo đã có CSS ổn định nên không cần commit.

## 9. Giảm chuyển động phải giữ nguyên kết quả

`prefers-reduced-motion: reduce` cho biết người dùng yêu cầu giảm chuyển động không thiết yếu. Nó không có nghĩa là ứng dụng được phép bỏ qua thao tác chính. Ví dụ chọn bỏ hẳn chuyển động dấu chấm, nhưng vẫn cập nhật văn bản “Đã xem”. Ý nghĩa của media feature được mô tả trong [Media Queries Level 5, mục reduced motion](https://www.w3.org/TR/mediaqueries-5/#prefers-reduced-motion).

Có hai thời điểm phải nghĩ tới:

1. **Trước khi tạo lượt mới:** kiểm tra `motion.matches`; nếu đang yêu cầu giảm, không tạo lượt trang trí.
2. **Khi tùy chọn thay đổi:** listener `change` hủy lượt hiện hành nếu người dùng vừa bật giảm chuyển động.

Khi tùy chọn trở lại bình thường, demo không tự phát lại chuyển động cũ. Một thay đổi cài đặt không phải thao tác “Đánh dấu và phát” mới của người dùng.

Việc có `@media (prefers-reduced-motion: reduce)` trong stylesheet không tự hủy mọi hoạt ảnh được tạo bằng JavaScript. Trong kiến trúc của demo, mã tạo hoạt ảnh cũng chịu trách nhiệm đọc tùy chọn và dừng object mà nó sở hữu.

Dấu chấm được đặt trong vùng `aria-hidden="true"` vì chỉ là trang trí. Nội dung quan trọng nằm ở văn bản trạng thái. Nút dùng phần tử `<button>` thật và giữ kiểu focus; không yêu cầu người dùng phải nhắm trúng một phần tử đang di chuyển để hoàn tất tác vụ.

## 10. Dọn khi tháo thành phần, không dọn cả trang

`dispose()` trong demo có ba trách nhiệm:

1. Thu hồi quyền của callback đang chờ và hủy hoạt ảnh đang giữ.
2. Gỡ những listener mà bộ điều khiển đã đăng ký, kể cả listener media query.
3. Đánh dấu đã tháo để các lời gọi giữ lại từ bên ngoài không khởi động lượt mới.

Nơi sở hữu màn hình phải gọi `lessonDemo.dispose()` trong cùng phạm vi module trước khi tháo màn hình. Demo không giả vờ biết lifecycle của mọi framework. Với Web Component, có thể đặt lời gọi dọn trong lifecycle tháo kết nối phù hợp, đồng thời thiết kế rõ cách mount lại khi phần tử được kết nối lại.

Không thay việc sở hữu rõ ràng bằng lệnh như sau:

```js
// Không dùng làm cleanup mặc định của một component.
document.getAnimations().forEach((animation) => animation.cancel());
```

Lệnh đó có thể tác động đến hoạt ảnh của những thành phần không thuộc mình. Ngay cả `element.getAnimations()` cũng cần được dùng với hiểu biết về các hiệu ứng có thể cùng tồn tại trên phần tử. Trong ví dụ, giữ trực tiếp một tham chiếu là đủ và ít gây bất ngờ hơn.

Cũng không đồng nhất việc hủy hoạt ảnh với hủy yêu cầu mạng: `Animation.cancel()` điều khiển hoạt ảnh; Fetch cần cơ chế hủy riêng như `AbortController` nếu luồng dữ liệu của ứng dụng yêu cầu. Một thao tác đóng màn hình có thể cần dọn cả hai, nhưng mỗi tài nguyên phải được dọn qua chủ sở hữu và API tương ứng.

## 11. Chọn thuộc tính và quan sát hiệu năng có chủ đích

Demo chỉ tác động `transform` và `opacity` của một dấu nhỏ. Mục tiêu thiết kế là không đổi kích thước hoặc vị trí bố cục của đoạn văn mỗi khi dấu chuyển động. Điều đó không phải lời bảo đảm mọi hoạt ảnh `transform` đều miễn phí, luôn chạy trên một luồng riêng hoặc luôn được đưa lên GPU.

Khi áp dụng cho màn hình thật:

- Đo trên trang thật với số lượng phần tử thật, thay vì suy luận từ một dấu chấm.
- Tránh vừa ghi kiểu dáng vừa đọc layout trong vòng lặp từng khung hình nếu không cần.
- Không thêm `will-change` cho hàng trăm phần tử chỉ vì chúng có thể được animate.
- Kiểm tra nội dung có chồng lên nhau hoặc bị cắt khi dịch chuyển, nhất là trên màn hình hẹp.
- Không để hoạt ảnh trì hoãn thao tác chính như nhập biểu mẫu, đọc nội dung hay đóng hộp thoại.

Nếu hai chức năng đều cần sửa `transform` của cùng một phần tử, hãy làm rõ chủ sở hữu. Một cách dễ hiểu là dùng phần tử bọc cho bố cục hoặc biến đổi của chức năng thứ nhất, và phần tử con riêng cho chuyển động trang trí. Không vội bật các phép cộng hiệu ứng khi chưa biết hai nguồn giá trị sẽ kết hợp thế nào.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Bấm nhiều lần làm chuyển động chồng chất | Mỗi lần `animate()` tạo object mới nhưng lượt trước vẫn chạy | Giữ `active`; khi thay lượt, thu hồi token và `cancel()` đúng object trước khi tạo lượt mới |
| Console báo promise rejection sau khi hủy | Chỉ xử lý nhánh fulfilled của `finished`, bỏ lọt hủy dự kiến | Đặt `await animation.finished` trong `try/catch`; nhận diện `AbortError`, ghi nhận lỗi khác thay vì nuốt mọi lỗi |
| Callback cũ sửa thông báo của lượt mới | Lượt không còn sở hữu DOM vẫn tiếp tục sau `await`, khiến giao diện báo sai | Kiểm tra cả token và `active === animation` ở hai nhánh thành công/lỗi trước khi ghi DOM |
| Hủy xong bài bị mất dấu đã xem | Trộn trạng thái dữ liệu với trạng thái phát nên cleanup hoàn tác tác vụ chính | Giữ `seen` độc lập với `active`; chỉ hàm `reset()` đổi `seen` về `false` |
| Hẹn “xong sau 900 ms” nhưng người dùng đã tạm dừng | `setTimeout` không phản ánh pause, finish sớm hoặc cancel | Chờ `finished` của lượt hiện hành; không dùng đồng hồ riêng để suy ra kết quả phát |
| Kết thúc rồi kiểu dáng nhảy bất ngờ | CSS ổn định không khớp khung cuối; dừng đóng góp hiệu ứng làm lộ tư thế ngoài ý định | Thiết kế CSS trạng thái đích trước; với trang trí quay về gốc, dùng khung cuối trùng CSS và `fill: "none"` |
| Class mới không thể hiện như dự kiến | Hiệu ứng còn đóng góp cùng thuộc tính, không phải class đã được lưu sai | Xác định và dọn hiệu ứng thuộc mình; chỉ dùng `commitStyles()` khi có kế hoạch sở hữu và đặt lại inline style |
| Chuyển trang rồi vẫn có xử lý cũ | Không gỡ listener và không thu hồi lượt đang chờ nên component đã tháo vẫn phản ứng | Gọi `dispose()` trong lifecycle nơi sở hữu; hủy lượt được giữ, gỡ listener và chặn khởi động lại, không hủy hoạt ảnh toàn trang |

## Bài thực hành

Mỗi bài dùng một lần tải trang mới hoặc một trạng thái đầu vào được nêu rõ; không cộng dồn kết quả giữa các bài. Bốn bài đi từ quan sát trạng thái đến kiểm soát callback và thiết kế thành phần mới.

### Bài 1. Phân biệt hủy và đặt lại

**Đầu vào:** Demo vừa tải, chưa bật giảm chuyển động, thời lượng `2500` ms. Thực hiện:

1. Đặt thời lượng 2500 ms, bấm “Đánh dấu và phát”.
2. Bấm “Tạm dừng” khi dấu đang dịch chuyển.
3. Đọc trạng thái, rồi bấm “Hủy chuyển động”.
4. Cuối cùng bấm “Đặt lại bài”.

**Đầu ra:** Lập bảng tại ba mốc “sau tạm dừng”, “sau hủy”, “sau đặt lại”, gồm `seen`, bộ điều khiển còn giữ `active` hay không và trạng thái văn bản bài. Giải thích vì sao sau bước 3 bài vẫn là “Đã xem”, còn sau bước 4 mới là “Chưa xem”; không dùng trạng thái phát thay cho dữ liệu bài.

### Bài 2. Thay lượt trong lúc đang chờ

**Đầu vào:** `generation = 0`, chưa có lượt hiện hành, thời lượng `3000` ms. Tạo lần lượt A, B, C bằng ba lần gọi `start()` hợp lệ trước khi lượt trước kết thúc. Giả sử callback chờ của A và B chỉ tiếp tục sau khi C đã được gán vào `active`.

**Đầu ra:** Vẽ bảng ba cột: lượt, `ticket`, còn quyền ghi DOM sau khi C được tạo hay không. Ghi thêm giá trị `generation` và `active` tại thời điểm đó, rồi mô tả kết quả khi callback cũ của A/B tiếp tục. Xét thêm trường hợp A đã fulfilled nhưng callback của nó chưa chạy khi bị thay; không giải bằng cách tăng độ trễ của `setTimeout`.

### Bài 3. Bỏ phần trang trí nhưng không bỏ tác vụ

**Đầu vào:** Demo có hỗ trợ `Element.animate()`, thời lượng `900` ms. Dùng mô phỏng `prefers-reduced-motion` trong công cụ phát triển hoặc tùy chọn tương ứng của hệ điều hành. Hai ca độc lập, mỗi ca bắt đầu từ trang mới:

- Ca A: bật `reduce` trước, sau đó bấm đánh dấu.
- Ca B: ban đầu không giảm chuyển động; bấm đánh dấu, bật `reduce` khi lượt còn chạy, sau đó tắt `reduce` nhưng không bấm nút nào nữa.

**Đầu ra:** Lập bảng hai hàng cho biết có tạo hoạt ảnh lúc bấm không, kết quả “Đã xem”, kết quả xử lý lượt hiện hành khi bật `reduce`, và có tự phát lại khi tắt không. Chỉ ra hai vị trí kiểm tra tùy chọn trong mã tạo nên kết quả đó.

### Bài 4. Thiết kế thẻ chi tiết mở ngay

**Đầu vào:** Một nút `<button aria-expanded="false" aria-controls="detail-panel">Chi tiết</button>`, một vùng `<section id="detail-panel" hidden>` và dấu trang trí riêng bên trong vùng đó. Yêu cầu: mở/đóng nội dung ngay; khi mở có thể chạy hoạt ảnh dấu trang trí dài `400` ms; đóng thì bỏ hiệu ứng, không chờ hoạt ảnh thoát. Các ca phải xét là mở bình thường, mở rồi đóng trước khi kết thúc, mở khi `reduce`, và tháo component giữa lượt.

**Đầu ra:** Viết quy trình xử lý mở/đóng/cleanup và một bảng nghiệm thu cho cả bốn ca, chỉ rõ `hidden`, `aria-expanded`, quyền sở hữu lượt và listener còn đăng ký hay không. Xác định ai gọi hàm dọn. Không dùng “hoạt ảnh chạy xong” làm điều kiện để nội dung trở nên truy cập được.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

**Bài 1.** Kết quả mong đợi:

| Mốc | `seen` | Có giữ `active`? | Văn bản bài |
| --- | --- | --- | --- |
| Sau tạm dừng trước khi lượt hết | `true` | Có, vẫn cùng object | Đã xem |
| Sau hủy | `true` | Không | Đã xem |
| Sau đặt lại | `false` | Không | Chưa xem |

`pause()` chỉ dừng tiến triển thời gian; `cancel()` thu hồi lượt trang trí; riêng `reset()` đổi `seen`. Văn bản thông báo sau yêu cầu pause có thể còn `pending=true`; khi tác vụ pause hoàn tất, `playState` là `paused`. Điều này không đổi cột dữ liệu bài.

**Bài 2.** Sau ba lần bắt đầu hợp lệ, `generation = 3` và `active = C`:

| Lượt | `ticket` | Còn quyền ghi DOM sau khi tạo C? |
| --- | --- | --- |
| A | `1` | Không |
| B | `2` | Không |
| C | `3` | Có, nếu thành phần chưa bị tháo |

Callback A/B gặp `owns() === false` và trở về, không xóa `active` hay ghi thông báo của C. Quy tắc vẫn đúng nếu promise của A đã fulfilled: nhánh thành công cũng kiểm tra quyền, không chỉ nhánh `AbortError`. Khi C tự hoàn thành và vẫn có quyền, callback của C bỏ tham chiếu, dọn hiệu ứng và thông báo kết thúc; `seen` vẫn `true`.

**Bài 3.** Ma trận kết quả:

| Ca | Tạo hoạt ảnh lúc bấm? | Văn bản bài | Khi `reduce` đang bật | Tắt `reduce` có tự phát? |
| --- | --- | --- | --- | --- |
| A | Không | Đã xem | Không có lượt để hủy | Không |
| B | Có | Đã xem | Hủy lượt còn chạy, `active = null` | Không |

Nhánh `motion.matches` trong `start()` xử lý ca A sau khi đã cập nhật `seen`. Listener `change` gọi `onMotionChange()` xử lý ca B và thu hồi quyền callback cũ. Khi tắt `reduce`, hàm này trở về vì `motion.matches` là `false`; cài đặt thay đổi không được hiểu là lệnh phát lại.

**Bài 4.** Quy trình phù hợp là giữ `open` tách khỏi `active`, cùng token lượt và cờ `disposed`. Mỗi lần mở hoặc đóng, trước hết thu hồi token và hủy đúng lượt cũ. Sau đó cập nhật ngay `panel.hidden = !open` và `button.setAttribute("aria-expanded", String(open))`. Chỉ khi mở, chưa dispose, không giảm chuyển động và có API mới tạo lượt trang trí 400 ms, lưu object rồi quan sát cả hai nhánh `finished` với kiểm tra quyền. Không để callback hoạt ảnh đổi `open` hoặc quyết định thời điểm bỏ `hidden`.

| Ca | `hidden` / `aria-expanded` | Quyền lượt | Listener |
| --- | --- | --- | --- |
| Mở bình thường | `false` / `"true"` ngay | Lượt mới có quyền; hết lượt thì dọn riêng nó | Còn đăng ký |
| Mở rồi đóng sớm | `true` / `"false"` ngay khi đóng | Lượt mở bị thu hồi và hủy; callback không mở lại nội dung | Còn đăng ký |
| Mở khi `reduce` | `false` / `"true"` ngay | Không tạo lượt trang trí | Còn đăng ký |
| Tháo component giữa lượt mở | Trước khi tháo vẫn `false` / `"true"`; sau tháo không còn UI kết nối | Token bị thu hồi, lượt bị hủy, lời gọi mới bị chặn | Được gỡ |

Nơi quản lý màn hình gọi `dispose()` trước khi tháo component. Listener đổi tùy chọn chuyển động hủy lượt đang chạy khi bật `reduce`, nhưng không đổi `open`. Vì hoạt ảnh chỉ tác động dấu trang trí, không cần trì hoãn việc hiển thị, ẩn hay truy cập nội dung chính.

</details>

## Câu hỏi tự kiểm tra

1. `Element.animate()` trả về gì? Vì sao giữ kết quả đó khác với giữ phần tử DOM?
2. Có nên kiểm tra `animation.playState === "pending"` để biết yêu cầu pause đã xong chưa? Vì sao?
3. Nếu hủy một lượt còn chờ hoàn thành, `animation.finished` có thể nhận kết quả nào? Promise đã fulfilled của lượt trước có phù hợp để chờ lượt phát lại không?
4. `fill: "forwards"` có tự sửa stylesheet hoặc lưu trạng thái “Đã xem” không? Khi nào cần cân nhắc riêng `commitStyles()`?
5. Tại sao chỉ kiểm tra giảm chuyển động lúc mount, hoặc chỉ thêm media query trong CSS, chưa đủ cho demo này?
6. Vì sao cleanup của một component không nên gọi `document.getAnimations().forEach(...)` để hủy mọi lượt? Ngoài hoạt ảnh, cần dọn gì trong demo?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. **Trả về `Animation`.** Nó có lệnh phát, tạm dừng, hủy và promise của chính lượt đó. Phần tử DOM có thể nhận nhiều hoạt ảnh nên chỉ giữ phần tử không xác định duy nhất object cần điều khiển.
2. **Không.** `playState` dùng các giá trị `idle`, `running`, `paused`, `finished`; tác vụ phát/pause đang chờ được biểu diễn bằng thuộc tính boolean `pending`. Đọc thông báo ngay sau lệnh chỉ là ảnh chụp tại thời điểm yêu cầu.
3. **Có thể reject với `AbortError` khi lượt đang chờ bị hủy.** Phải xử lý nhánh đó như một kết quả dự kiến, nhưng vẫn nhận diện lỗi khác. Khi hoạt ảnh rời `finished` để phát lại, thuộc tính `finished` cung cấp promise mới; giữ promise cũ đã fulfilled sẽ khiến mã tưởng lượt mới xong ngay.
4. **Không.** Fill điều khiển thời gian hiệu ứng đóng góp kiểu dáng, không thay dữ liệu hay stylesheet. `commitStyles()` chỉ phù hợp khi chủ đích ghi giá trị hiệu ứng thành inline style và có kế hoạch đặt lại những thuộc tính do mình quản lý; demo này dùng CSS ổn định nên không cần.
5. **Tùy chọn có thể đổi sau mount, còn hoạt ảnh được tạo từ JavaScript.** Cần kiểm tra `motion.matches` trước mỗi lượt và nghe `change` để hủy lượt đang sở hữu khi bật giảm chuyển động. Cả hai nhánh vẫn phải giữ kết quả tác vụ chính và không tự phát lại khi tắt tùy chọn.
6. **Phạm vi đó rộng hơn quyền sở hữu của component.** Nó có thể làm dừng hiệu ứng của thành phần khác. Demo chỉ hủy object đang giữ, thu hồi token callback, gỡ listener nút và media query, đồng thời chặn lời gọi khởi động sau dispose.

</details>

## Checklist trước khi xuất bản

- [ ] Giữ đối tượng `Animation` trả về và xác định rõ thành phần nào được phép điều khiển nó.
- [ ] Kiểm tra nhập `100`, để trống hoặc nhập số thập phân: báo không hợp lệ và không thay lượt cũ hay dữ liệu bài.
- [ ] Bấm liên tiếp tạo lượt mới: tối đa một lượt hiện hành; callback cũ không sửa thông báo hoặc tham chiếu mới.
- [ ] Thử pause, resume, finish và cancel riêng: hành vi đúng ý nghĩa từng nút; hủy không hoàn tác dấu đã xem.
- [ ] Kiểm tra cả hai nhánh `finished`, không có rejection `AbortError` chưa được xử lý khi hủy hoặc thay lượt.
- [ ] Bật `reduce` trước khi phát: tác vụ chính hoàn tất, không tạo chuyển động trang trí.
- [ ] Bật `reduce` giữa lượt rồi tắt: lượt cũ dừng, dữ liệu giữ nguyên và không tự phát lại.
- [ ] Khi hoàn thành/hủy, dấu chấm trở về CSS ổn định, không có fill hay inline style tồn dư ngoài thiết kế.
- [ ] Gọi `dispose()` hai lần rồi thử `start()`: không chạy lại; listener được gỡ và hoạt ảnh của thành phần khác không bị hủy.
- [ ] Dùng bàn phím thao tác được các nút, nhìn thấy focus và đọc được kết quả bằng văn bản; live region không cập nhật mỗi khung hình.

## 12. Điều cần giữ lại

Một hoạt ảnh tốt có thể bị bỏ qua mà tác vụ vẫn đúng. Giữ `Animation` để biết mình điều khiển gì; tách dữ liệu khỏi chuyển động; xử lý cả hoàn thành lẫn hủy; sau mỗi lần chờ hãy xác nhận lượt đó còn quyền ghi giao diện.

Với những nguyên tắc này, Web Animations API trở thành một phần có vòng đời rõ ràng của ứng dụng JavaScript trong trình duyệt, thay vì một hiệu ứng chạy rồi để lại callback và kiểu dáng không ai sở hữu.

## Tài liệu tham khảo

- [MDN: `Element.animate()`](https://developer.mozilla.org/en-US/docs/Web/API/Element/animate): tra giá trị trả về `Animation`, cú pháp tạo lượt và timeline mặc định.
- [MDN: Định dạng keyframe](https://developer.mozilla.org/en-US/docs/Web/API/Web_Animations_API/Keyframe_Formats): tra cách viết mảng keyframe, `offset` và easing giữa các mốc.
- [MDN: Timing của `KeyframeEffect`](https://developer.mozilla.org/en-US/docs/Web/API/KeyframeEffect/KeyframeEffect): đối chiếu `duration`, `iterations`, `direction` và các chế độ fill.
- [MDN: `Animation.playState`](https://developer.mozilla.org/en-US/docs/Web/API/Animation/playState) và [`Animation.pending`](https://developer.mozilla.org/en-US/docs/Web/API/Animation/pending): phân biệt trạng thái phát với tác vụ phát/tạm dừng đang chờ.
- [MDN: `Animation.finished`](https://developer.mozilla.org/en-US/docs/Web/API/Animation/finished) và [`Animation.cancel()`](https://developer.mozilla.org/en-US/docs/Web/API/Animation/cancel): tra vòng đời promise, nhánh hủy `AbortError` và thời gian bị đặt lại.
- [MDN: `Animation.commitStyles()`](https://developer.mozilla.org/en-US/docs/Web/API/Animation/commitStyles): tra việc ghi giá trị hiệu ứng vào style và trách nhiệm dọn sau khi lưu kiểu dáng.
- [CSSWG: Web Animations Level 1](https://drafts.csswg.org/web-animations-1/): đối chiếu thuật toán trạng thái và [điều kiện của `finish()`](https://drafts.csswg.org/web-animations-1/#finishing-an-animation), nhất là tốc độ bằng 0 hoặc điểm cuối vô hạn.
- [W3C: `prefers-reduced-motion`](https://www.w3.org/TR/mediaqueries-5/#prefers-reduced-motion): tra ý nghĩa yêu cầu giảm chuyển động không thiết yếu để thiết kế nhánh bỏ qua hoạt ảnh.
