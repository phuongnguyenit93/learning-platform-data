# Kiểm tra hành vi khi cửa sổ mất tiêu điểm hoặc ứng dụng chạy nền

> Mất tiêu điểm không chỉ là một tình huống giao diện: nó thay đổi khả năng nhận đầu vào và lịch thực thi mà vòng lặp đang dựa vào. Nguyên tắc cốt lõi là quy định rõ hệ thống nào tiếp tục, hệ thống nào tạm dừng và dữ liệu nào phải được xác nhận lại khi người chơi trở về, thay vì đưa toàn bộ thời gian vắng mặt vào lần cập nhật tiếp theo.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt cửa sổ mất tiêu điểm, tài liệu bị ẩn, game bị tạm dừng và tiến trình bị đình chỉ.
- Đặc tả chính sách đầu vào, đồng hồ, mô phỏng và phản hồi cho một nguyên mẫu khi chạy nền.
- Xóa trạng thái phím giữ và thiết lập lại mốc thời gian mà không tự bỏ pause của người chơi.
- Kiểm tra thứ tự sự kiện khác nhau, callback đã hủy, nhiều lần quay lại và kết thúc phiên.
- Lập bằng chứng riêng cho kiểm tra lõi bằng lịch giả lập và thử trên trình duyệt, hệ điều hành hoặc thiết bị thật.

Các luật, thời lượng và số liệu dưới đây là ví dụ dạy học tự xây dựng. Chúng không phải chính sách mặc định của mọi trình duyệt hoặc engine. Nguyên mẫu là game một người chơi cục bộ; phần cuối bài chỉ ra những hợp đồng phải đổi khi có máy chủ hoặc cơ chế tiến triển ngoại tuyến.

## 1. Tách bốn trạng thái thường bị gọi chung là “chạy nền”

Một người đang giữ phím phải, chuyển sang cửa sổ khác và thả phím ở đó. Khi quay lại, game tiếp tục chạy sang phải dù người chơi không còn chạm bàn phím. Lỗi không nhất thiết nằm ở hàm di chuyển: game có thể đã nhận `keydown` nhưng không nhận được `keyup` tương ứng trong ngữ cảnh cũ.

Một tình huống khác: callback trước khi đổi tab có timestamp 1.000 ms, callback đầu tiên khi trở về là 16.000 ms. Nếu lấy hiệu rồi đưa nguyên 15 giây vào vật lý hoặc bộ đếm thời gian, người chơi có thể thua hoặc vượt qua cả màn ngay khi quay lại. Không thể sửa đầy đủ hai lỗi này chỉ bằng một dòng “nếu không focus thì không vẽ”.

| Trạng thái | Câu hỏi cần trả lời | Điều không được suy ra tự động |
| :--- | :--- | :--- |
| Cửa sổ mất tiêu điểm | Trang còn nhận thao tác bàn phím theo ngữ cảnh đang xét không? | Không có nghĩa tài liệu đã bị ẩn hoặc tiến trình đã ngừng |
| Tài liệu bị ẩn | Trình duyệt đang báo tài liệu không ở trạng thái hiển thị nào? | Không có nghĩa mọi tác vụ, mạng và callback đã dừng ngay lập tức |
| Game bị pause | Luật ứng dụng có cho đồng hồ và hệ thống cụ thể tiến lên không? | Không có nghĩa trình duyệt hoặc hệ điều hành đã pause toàn tiến trình |
| Tiến trình/tác vụ bị đình chỉ | Mã có được chạy trong khoảng này không? | Không có nghĩa ứng dụng luôn nhận được một sự kiện cuối để lưu |

Trên web, `window.blur` và `window.focus` mô tả mất/nhận tiêu điểm cửa sổ. Page Visibility cung cấp trạng thái hiển thị của tài liệu và sự kiện `visibilitychange`. Đây là hai loại tín hiệu khác nhau: trang có thể vẫn hiện trên màn hình nhưng không có tiêu điểm, chẳng hạn khi người dùng làm việc ở cửa sổ bên cạnh. Xem [MDN — Window: blur event](https://developer.mozilla.org/en-US/docs/Web/API/Window/blur_event) và [MDN — Page Visibility API](https://developer.mozilla.org/en-US/docs/Web/API/Page_Visibility_API).

Không dùng `document.activeElement` như một cách thay thế cho toàn bộ hợp đồng này. Nó hữu ích khi xác định phần tử nào của tài liệu đang được chọn, nhưng một nút từng được chọn trong trang không chứng minh cửa sổ hiện được phép nhận lệnh chơi.

Ở ứng dụng native, engine có callback hoặc thông báo riêng cho focus, pause và vòng đời ứng dụng. Hãy ánh xạ các thông báo đó vào chính sách đã viết của game; không dịch một-một tên callback sang ý nghĩa nghiệp vụ chỉ vì tên giống nhau.

## 2. Chọn chính sách trước khi thay đổi vòng lặp

### Một game có nhiều đồng hồ và nhiều loại công việc

Giả sử game một người có nhân vật, giao diện pause, nhạc nền và yêu cầu tải ảnh. Chọn “dừng game” vẫn chưa trả lời được những câu sau:

- Nhân vật có nhận lệnh đã xếp hàng trước lúc mất tiêu điểm không?
- Hạn bốn giây của màn chơi có tiếp tục giảm không?
- Con trỏ trong menu pause có còn hoạt động không?
- Hoạt ảnh mờ dần có tiếp tục theo thời gian giao diện không?
- Ảnh tải xong có thể được cài vào scene mới không?
- Nhạc đang phát có cần tắt hoặc giảm âm lượng không?

Cần lập bảng theo **quyền thay đổi trạng thái**, không chỉ theo số hàm được gọi.

| Hệ thống | Chính sách của một nguyên mẫu cục bộ có thể chọn | Bằng chứng cần kiểm tra |
| :--- | :--- | :--- |
| Đầu vào di chuyển | Xóa phím giữ và lệnh chưa dùng khi mất khả năng chơi | Không có chuyển động tự phát sau khi trở về |
| Mô phỏng và thời gian màn | Không tiến khi pause; không bù thời gian chạy nền | Vị trí và thời gian chơi không đổi trong khoảng bị chặn |
| Giao diện trạng thái | Cập nhật ngay khi nhận thông báo vòng đời | Có lý do pause rõ, có đường tiếp tục bằng bàn phím |
| Hiệu ứng và âm thanh | Dừng hoặc xử lý theo một hợp đồng riêng | Không phát dồn âm thanh cũ khi quay lại |
| Tải bất đồng bộ | Có thể vẫn hoàn tất; chỉ áp dụng nếu chủ sở hữu còn hiệu lực | Kết quả scene/phiên cũ không làm đổi game mới |
| Lưu tiến độ | Lưu ở những mốc nghiệp vụ thích hợp, không đợi một sự kiện cuối | Khôi phục được từ bản ghi đã xác nhận gần nhất |

Bảng là lựa chọn thiết kế, không phải lệnh mặc định phải áp dụng cho mọi game. Game nhạc, game chiến thuật theo lượt và game trực tuyến có thể cần những quyết định khác nhau. Điều bắt buộc là người học nêu được **cái gì được phép tiến** và kiểm tra đúng điều đó.

### Tự tiếp tục hay yêu cầu xác nhận?

Hai chính sách đều có thể hợp lý:

1. **Tự tiếp tục khi đủ điều kiện:** phù hợp với một số màn ít rủi ro, nhưng phải bảo vệ phím giữ và đồng hồ; không tự gỡ một pause do người chơi bật trước đó.
2. **Chờ người chơi bấm tiếp tục:** rõ hơn khi hành động cần chú ý hoặc có hạn giờ. Trang trở lại hiển thị chỉ làm nó đủ điều kiện để đề nghị tiếp tục, không làm mô phỏng chạy ngay.

Ví dụ của bài chọn chính sách thứ hai. Khi mất focus hoặc bị ẩn, quyền chạy được rút lại. Sau đó cả `visible` lẫn `focused` phải đúng và người chơi phải bấm **Tiếp tục**. Việc trở về không được tự xóa pause.

Một biến `paused` do nhiều nơi tự gán dễ gây lỗi: `focus` gán `false` có thể thắng `hidden=true` hoặc pause của menu. Nên giữ các nguyên nhân riêng, rồi suy ra điều kiện chạy. Không cần xây một framework lớn, nhưng phải biết ai có quyền bỏ từng điều kiện chặn.

## 3. Các bất biến cần bảo vệ khi rời và trở về

### Đầu vào phải được làm mới

Đối với điều khiển giữ trái/phải trong ví dụ:

- Chỉ nhận cạnh nhấn mới khi game đang chạy.
- Bỏ `keydown` lặp của hệ điều hành, không biến một phím đang giữ từ trước thành một lần nhấn mới sau pause.
- Xóa tập phím giữ khi mất focus, chuyển sang ẩn, pause, reset hoặc đóng.
- `keyup` chỉ bỏ trạng thái phím; nó không khởi động mô phỏng.
- Không tự khôi phục tập phím đã giữ trước khi rời cửa sổ.

Đối với tay cầm, cảm ứng hoặc kéo chuột, quy tắc cụ thể khác nhau. Ví dụ cần hủy thao tác kéo đang dở hoặc yêu cầu cần analog đi qua vùng trung tính trước khi nhận lại. Đây là các nhánh kiểm tra thêm, không được coi là đã được chứng minh chỉ vì bàn phím không còn bị kẹt.

### Timestamp sau khôi phục là một mốc, không phải một bước chơi

`requestAnimationFrame` nhận callback một lần; mã cần yêu cầu lần tiếp theo nếu muốn có vòng lặp. Trình duyệt thường ngừng gọi nó ở tab nền. Vì vậy callback trước và sau khi đổi tab không tạo thành một cặp đo khoảng chơi liên tục đáng tin cho chính sách pause của bài. Xem [MDN — requestAnimationFrame](https://developer.mozilla.org/en-US/docs/Web/API/Window/requestAnimationFrame).

Cách áp dụng trong nguyên mẫu:

1. Rút quyền chạy: hủy lịch vẽ còn biết, vô hiệu thế hệ callback cũ, xóa mốc trước.
2. Đủ điều kiện và người chơi xác nhận: yêu cầu một callback mới.
3. Callback đầu tiên chỉ đặt `previousTimestamp`, cập nhật hình hiện tại và có `dt = 0`.
4. Từ callback kế tiếp mới tính khoảng liên tục.

Ngoài khoảng chạy nền, một khung khi đang hoạt động vẫn có thể bị trễ. Ví dụ giới hạn mỗi bước còn 100 ms và ghi phần vượt giới hạn thành `droppedSeconds`. Đây là **chính sách mất thời gian mô phỏng** của phòng thử, không phải phép bù vật lý đúng cho mọi game. Với mô phỏng có yêu cầu bảo toàn thời gian, phải chọn bộ tích lũy/catch-up và giới hạn khác một cách tường minh.

### Hủy lịch và vô hiệu quyền là hai việc khác nhau

`cancelAnimationFrame` giúp bỏ lịch mà ứng dụng đang nắm. Tuy nhiên kiểm tra tính đúng của controller không nên dựa vào giả định “đã gọi cancel thì không thể còn đường gọi cũ”. Một callback cũ có thể đã được đưa vào phần điều phối của ứng dụng, hoặc bộ kiểm thử cố tình gọi lại nó để kiểm tra hàng rào.

Dùng một số thế hệ tăng khi dừng/reset/đóng. Callback giữ thế hệ lúc được đăng ký; nếu không còn khớp, nó không sửa trạng thái và không được xóa ID lịch mới. Cần kiểm tra cả **không cập nhật mô phỏng** lẫn **không làm mất lịch hợp lệ đang chờ**.

### Sơ đồ luồng quyền chạy

```mermaid
flowchart TD
    E["Nhận focus hoặc visibility mới"] --> S["Lưu từng trạng thái môi trường"]
    S --> B{"Có mất focus hoặc bị ẩn?"}
    B -->|"Có"| X["Rút quyền chạy và xóa phím"]
    X --> C["Hủy lịch và đổi thế hệ callback"]
    C --> W["Chờ hiển thị, focus và xác nhận"]
    B -->|"Không"| W
    W --> U{"Người chơi bấm tiếp tục hợp lệ?"}
    U -->|"Có"| T["Callback đầu chỉ đặt mốc thời gian"]
    T --> R["Nhận phím mới và cập nhật các khung sau"]
    R --> E
    U -->|"Chưa"| W
```

Sơ đồ mô tả quyền chạy của phòng thử. Nó không nói rằng hệ điều hành phải gửi focus trước visibility hoặc ngược lại.

## 4. Ví dụ hoàn chỉnh: đường thử “Mang đèn qua cửa sổ”

### Hợp đồng và đầu ra

Phòng thử không dùng mạng, thư viện, Canvas hay tài nguyên ngoài. Lưu khối dưới thành `focus-lab.html`, mở bằng trình duyệt rồi thao tác trên trang.

- Nhân vật bắt đầu tại `x = 0` trên đường `[0, 4]` mét.
- Giữ mũi tên trái/phải để di chuyển với tốc độ 2 m/s; giữ cả hai thì đứng yên.
- Chạm mốc `x >= 3` trước hoặc đúng thời điểm hết bốn giây chơi sẽ thắng, được đúng một điểm. Để bảo vệ phép tính số thực ở biên, khoảng hụt không quá `10⁻⁹` m được coi là chạm và vị trí được chốt ít nhất bằng 3 m; đây là dung sai tính toán đã chọn của mẫu.
- Nếu hết bốn giây mô phỏng mà chưa tới mốc thì thua.
- Hạn giờ chỉ dùng thời gian game thực sự nhận cho mô phỏng; không tính thời gian pause hoặc chạy nền.
- Mất focus/bị ẩn yêu cầu xác nhận lại; phím cũ không được tự giữ tiếp.
- Khi đã thắng/thua, không có cập nhật mới cho tới **Chơi lại** rồi **Tiếp tục**.
- **Đóng phòng thử** kết thúc controller và tháo listener; tải lại trang để dùng lại.

Đường hiển thị dùng chữ và số: ký tự `P` là nhân vật, `G` là đích. Nó phục vụ quan sát trạng thái, không khẳng định đo được độ trễ màn hình hoặc đánh giá đầy đủ khả năng tiếp cận.

```html
<!doctype html>
<html lang="vi">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Mang đèn qua cửa sổ</title>
<style>
  body { font: 1rem/1.6 system-ui, sans-serif; max-width: 55rem;
         margin: 2rem auto; padding: 0 1rem; }
  button { font: inherit; margin: .25rem; min-height: 2.8rem; }
  pre { white-space: pre-wrap; overflow-wrap: anywhere; background: #edf0f4;
        color: #17202a; padding: 1rem; }
</style>
<h1>Mang đèn qua cửa sổ</h1>
<p>Giữ trái/phải. Mất focus hoặc đổi tab sẽ dừng và xóa phím.
  Trở về rồi bấm Tiếp tục; cần nhấn phím mới.</p>
<button id="resume" type="button">Tiếp tục</button>
<button id="pause" type="button">Tạm dừng</button>
<button id="reset" type="button">Chơi lại</button>
<button id="close" type="button">Đóng phòng thử</button>
<p id="notice" role="status" aria-live="polite"></p>
<pre id="screen" aria-label="Trạng thái đường thử"></pre>
<pre id="events" aria-label="Nhật ký vòng đời"></pre>
<script>
"use strict";

function createLab({ requestFrame, cancelFrame, onChange = () => {} }) {
  let visible = false, focused = false, armed = false, closed = false;
  let running = false, frameId = null, epoch = 0, previous = null;
  let session = 1, x = 0, elapsed = 0, score = 0, phase = "playing";
  let baselines = 0, steps = 0, droppedSeconds = 0, badTimes = 0;
  const held = new Set();
  const LIMIT = 4, SPEED = 2, GOAL = 3, MAX_DT = 0.1, POSITION_EPS = 1e-9;

  function reasons() {
    const result = [];
    if (closed) result.push("đã đóng");
    if (!visible) result.push("tài liệu ẩn");
    if (!focused) result.push("cửa sổ không có focus");
    if (!armed) result.push("cần bấm Tiếp tục");
    if (phase !== "playing") result.push("ván đã kết thúc");
    return result;
  }
  function snapshot() {
    return Object.freeze({ session, x, elapsed, score, phase, running,
      visible, focused, armed, closed,
      held: Object.freeze([...held].sort()),
      reasons: Object.freeze(reasons()),
      stats: Object.freeze({ baselines, steps, droppedSeconds, badTimes }) });
  }
  function notify(tag) {
    // Trình bày lỗi không được tự khởi động hoặc sửa trạng thái mô phỏng.
    try { onChange(snapshot(), tag); } catch { /* không có tác dụng phụ luật */ }
  }
  function stopLoop() {
    running = false;
    epoch += 1;
    if (frameId !== null) cancelFrame(frameId);
    frameId = null;
    previous = null;
    held.clear();
  }
  function enqueue() {
    if (!running || frameId !== null) return;
    const mine = epoch;
    frameId = requestFrame(timestamp => {
      // Phải kiểm tra trước khi xóa frameId của lịch hiện hành.
      if (mine !== epoch || closed) return;
      frameId = null;
      if (!running) return;
      advance(timestamp);
      enqueue();
    });
  }
  function reconcile(tag) {
    const wanted = !closed && visible && focused && armed && phase === "playing";
    if (wanted !== running) {
      if (wanted) {
        running = true;
        previous = null;
        held.clear();
        enqueue();
      } else stopLoop();
    }
    notify(tag);
  }
  function advance(timestamp) {
    if (!Number.isFinite(timestamp) || timestamp < 0 ||
        (previous !== null && timestamp < previous)) {
      previous = null;
      badTimes += 1;
      notify("timestamp không hợp lệ");
      return;
    }
    if (previous === null) {
      previous = timestamp;
      baselines += 1;
      notify("đặt mốc");
      return;
    }
    const raw = (timestamp - previous) / 1000;
    previous = timestamp;
    const bounded = Math.min(raw, MAX_DT);
    droppedSeconds += raw - bounded;
    const dt = Math.min(bounded, LIMIT - elapsed);
    const direction = Number(held.has("ArrowRight")) -
                      Number(held.has("ArrowLeft"));
    x = Math.max(0, Math.min(4, x + direction * SPEED * dt));
    elapsed = Math.min(LIMIT, elapsed + dt);
    steps += 1;
    // Cùng bước cuối: xét tới đích trước điều kiện thua vì hết giờ.
    if (x >= GOAL - POSITION_EPS) {
      x = Math.max(x, GOAL);
      phase = "won"; score = 1;
    }
    else if (elapsed >= LIMIT) phase = "lost";
    if (phase !== "playing") reconcile("kết thúc " + phase);
    else notify("khung");
  }

  return Object.freeze({
    snapshot,
    setEnvironment(next) {
      if (closed || !next || typeof next.visible !== "boolean" ||
          typeof next.focused !== "boolean") return false;
      if (visible === next.visible && focused === next.focused) return true;
      visible = next.visible;
      focused = next.focused;
      if (!visible || !focused) {
        armed = false;
        held.clear();
        previous = null;
      }
      reconcile("môi trường");
      return true;
    },
    resume() {
      if (closed || !visible || !focused || phase !== "playing") return false;
      armed = true;
      reconcile("tiếp tục");
      return true;
    },
    pause() {
      if (closed) return false;
      armed = false;
      reconcile("tạm dừng");
      return true;
    },
    keyDown(code, repeat = false) {
      if (!running || repeat || !["ArrowLeft", "ArrowRight"].includes(code))
        return false;
      held.add(code);
      return true;
    },
    keyUp(code) {
      if (closed) return false;
      held.delete(code);
      return true;
    },
    reset() {
      if (closed) return false;
      stopLoop();
      session += 1;
      x = 0; elapsed = 0; score = 0; phase = "playing"; armed = false;
      baselines = 0; steps = 0; droppedSeconds = 0; badTimes = 0;
      notify("chơi lại");
      return true;
    },
    close() {
      if (closed) return false;
      stopLoop();
      closed = true;
      armed = false;
      notify("đóng");
      return true;
    }
  });
}

// DOM adapter: nguồn tín hiệu môi trường nằm ngoài lõi mô phỏng.
const byId = id => document.getElementById(id);
const ui = Object.fromEntries(["resume", "pause", "reset", "close",
  "notice", "screen", "events"].map(id => [id, byId(id)]));
const log = [];
let lastNotice = "";
function show(state, tag) {
  const cells = Array.from({ length: 41 }, () => "-");
  cells[30] = "G";
  cells[Math.round(state.x * 10)] = "P";
  ui.screen.textContent = cells.join("") + "\n" +
    `phiên=${state.session}, x=${state.x.toFixed(3)} m, ` +
    `thời gian chơi=${state.elapsed.toFixed(3)} s\n` +
    `kết quả=${state.phase}, điểm=${state.score}, running=${state.running}\n` +
    `mốc mới=${state.stats.baselines}, bước=${state.stats.steps}, ` +
    `giây bỏ do clamp=${state.stats.droppedSeconds.toFixed(3)}, ` +
    `timestamp sai=${state.stats.badTimes}`;
  const message = state.running ? "Đang chạy. Nhấn trái/phải mới để di chuyển." :
    "Không chạy: " + state.reasons.join("; ") + ".";
  if (message !== lastNotice) {
    ui.notice.textContent = message;
    lastNotice = message;
  }
  if (tag !== "khung") {
    log.push(`${tag}: phiên=${state.session}, x=${state.x.toFixed(3)}, ` +
      `t=${state.elapsed.toFixed(3)}, ${state.phase}`);
    if (log.length > 12) log.shift();
    ui.events.textContent = log.join("\n");
  }
  ui.resume.disabled = state.closed || !state.visible || !state.focused ||
                       state.phase !== "playing" || state.running;
  ui.pause.disabled = state.closed || !state.armed;
  ui.reset.disabled = state.closed;
  ui.close.disabled = state.closed;
}
const lab = createLab({
  requestFrame: callback => window.requestAnimationFrame(callback),
  cancelFrame: id => window.cancelAnimationFrame(id),
  onChange: show
});
const remove = [];
function listen(target, type, callback) {
  target.addEventListener(type, callback);
  remove.push(() => target.removeEventListener(type, callback));
}
function readEnvironment() {
  lab.setEnvironment({ visible: !document.hidden, focused: document.hasFocus() });
}
listen(window, "blur", readEnvironment);
listen(window, "focus", readEnvironment);
listen(document, "visibilitychange", readEnvironment);
listen(document, "keydown", event => {
  const moveKey = ["ArrowLeft", "ArrowRight"].includes(event.code);
  if (moveKey && lab.snapshot().running) event.preventDefault();
  lab.keyDown(event.code, event.repeat);
});
listen(document, "keyup", event => { lab.keyUp(event.code); });
listen(ui.resume, "click", () => { readEnvironment(); lab.resume(); });
listen(ui.pause, "click", () => { lab.pause(); });
listen(ui.reset, "click", () => { lab.reset(); readEnvironment(); });
listen(ui.close, "click", () => {
  lab.close();
  for (const release of remove.splice(0).reverse()) release();
});
readEnvironment();
show(lab.snapshot(), "khởi tạo");
</script>
</html>
```

### Năm lựa chọn thiết kế cần đọc từ mã

1. **`armed` là xác nhận chơi, không phải bản sao của focus.** Nhận focus chỉ cập nhật môi trường. Khi focus trở lại và tài liệu hiện, game vẫn chờ xác nhận. Nút pause dùng cùng việc rút quyền nhưng không ghi đè hai trạng thái môi trường.
2. **Chỉ một lịch rAF hiện hành.** `frameId !== null` chặn đăng ký lặp. `reconcile` chỉ đổi vòng chạy khi điều kiện chạy thay đổi, nên focus/visibility trùng không làm sinh vòng lặp thứ hai.
3. **Callback cũ không có quyền xóa lịch mới.** Kiểm tra `mine !== epoch` nằm trước `frameId = null`. Sau reset, một callback của phiên trước phải là thao tác không có tác dụng.
4. **Thời gian chạy nền không đi vào `raw`.** Khi dừng, `previous = null`; callback đầu sau tiếp tục chỉ đặt mốc. Clamp 100 ms là lớp riêng để hạn chế bước lớn khi đang chạy, không được dùng thay cho chính sách vòng đời.
5. **Phản hồi đọc snapshot.** Hàm `show` không có setter điểm hoặc vị trí. Ván chốt một điểm do luật, không do callback vẽ hoàn tất. Phần chữ thông báo dùng vùng live riêng và không đổi liên tục mỗi khung.

Một nhánh biên quan trọng: người chơi đã bấm **Tạm dừng**, sau đó chuyển tab và quay lại. `visible=true`, `focused=true` không đủ; `armed` vẫn sai. Một nhánh khác: game đã thắng trước lúc mất focus. Bấm **Tiếp tục** không tái kích hoạt ván đã kết thúc; phải reset thành phiên mới.

`droppedSeconds` chỉ ghi thời gian bị bỏ do giới hạn khung **trong một đoạn chạy liên tục**. Nó không phải tổng thời gian người chơi ở ứng dụng khác. Ví dụ cố ý không đếm khoảng nền; nếu cần đo khoảng nền cho báo cáo, hãy lưu riêng nó mà không dùng làm `dt` của mô phỏng.

## 5. Kiểm tra bằng dấu vết, không chỉ nhìn “có bị giật không”

### Dấu vết cốt lõi có thể dự đoán

Trong lịch thử giả lập dưới đây, timestamp tính bằng ms và mọi bước chạy sau mốc đều dài 100 ms. Không có ý nghĩa đo hiệu năng trình duyệt thật.

| Bước | Sự kiện/lệnh | Trạng thái cần thấy |
| :--- | :--- | :--- |
| 1 | Môi trường hiện/có focus; bấm tiếp tục; rAF 1.000 | `x=0`, thời gian 0, một mốc mới, chưa bước mô phỏng |
| 2 | Nhấn phải mới; rAF 1.100 | `x=0,2`, thời gian 0,1 |
| 3 | Mất focus, không gửi `keyup` | Dừng; tập phím rỗng; không còn lịch hợp lệ |
| 4 | Tài liệu bị ẩn; callback cũ bị gọi lại với 50.000 | Vị trí và thời gian vẫn như bước 2 |
| 5 | Hiện trở lại nhưng chưa focus | Không chạy; bấm tiếp tục bị từ chối |
| 6 | Có focus trở lại | Vẫn không chạy vì chưa xác nhận |
| 7 | Bấm tiếp tục; rAF 51.000; `keydown` lặp của phím cũ | Chỉ thêm mốc; phím lặp bị bỏ |
| 8 | rAF 51.100, chưa nhấn mới | `x=0,2`, thời gian 0,2; hạn giờ chạy vì đã tiếp tục |
| 9 | Nhấn phải mới; rAF 51.200 | `x=0,4`, thời gian 0,3 |

Bước 8 là chi tiết dễ bỏ sót: “không chuyển động” không có nghĩa “game vẫn pause”. Sau xác nhận, đồng hồ game đang chạy; người chơi cần nhấn mới nếu muốn di chuyển.

### Ma trận thử trên trình duyệt và thiết bị thật

| Ca | Cách tái hiện | Điều kiện đạt |
| :--- | :--- | :--- |
| Giữ phím qua mất focus | Giữ phải, chọn cửa sổ khác, thả ở đó, trở về | Không kẹt phải; cần xác nhận và một lần nhấn mới |
| Chỉ mất focus | Chuyển sang cửa sổ bên cạnh khi trang vẫn nhìn thấy | Mô phỏng dừng theo chính sách, không cần đợi trang ẩn |
| Chỉ nhận trạng thái ẩn | Đổi tab hoặc chuyển ứng dụng trên thiết bị có hành vi phù hợp | Không cần một sự kiện blur riêng để xóa input và dừng |
| Trở về theo thứ tự khác nhau | Thử hiện rồi focus, focus rồi hiện; ghi thứ tự thực tế | Chỉ đủ điều kiện chạy sau cả hai và xác nhận |
| Pause chủ động trước khi rời | Bấm pause, đổi tab, quay lại | Không tự tiếp tục |
| Nền lâu | Để tab nền một khoảng dài rồi trở lại | Không nhảy vị trí hoặc tiêu cả hạn giờ ở callback đầu |
| Khung trễ khi foreground | Làm thí nghiệm nghẽn có kiểm soát trong bản thử | Thời gian bỏ do clamp được ghi, không bị giấu như đã mô phỏng |
| Lặp nhiều lần | Lặp đổi focus/tab ít nhất 20 vòng | Không nhân đôi vòng rAF, listener hoặc điểm |
| Kết thúc và chơi lại | Thắng/thua, đổi tab, reset rồi tiếp tục | Phiên mới bắt đầu từ 0; callback cũ không cập nhật |
| Đóng khi đang chạy | Bấm đóng, sau đó nhấn phím và đổi focus | Không có cập nhật hoặc lịch mới; listener đã tháo |

Không đặt thành điều kiện đạt rằng hệ điều hành phải gửi đúng một chuỗi sự kiện cố định. Ghi chuỗi quan sát được rồi đối chiếu với hợp đồng. Nếu có hành vi không phù hợp trên một nền tảng, sửa lớp adapter hoặc chính sách, không sửa dữ kiện log để khớp sơ đồ.

### Chứng cứ nên ghi lại

Một biên bản gọn gồm phiên bản trình duyệt/engine, hệ điều hành, thiết bị đầu vào, phiên bản bản dựng, các bước thao tác, timestamp/counter và kết quả. Với game có physics hoặc audio thật, thêm dữ kiện ở lớp đó.

Ví dụ “Node gọi lịch giả lập và mọi assertion đạt” chỉ xác nhận controller với các sự kiện đã đưa vào. Nó không chứng minh trình duyệt gửi `visibilitychange` đúng lúc trên điện thoại, hoặc người chơi đã nhìn thấy lời nhắc pause rõ ràng. Ngược lại, một lần thử thủ công trông đúng không chứng minh mọi thứ tự callback đều an toàn. Hai lớp kiểm tra bổ sung cho nhau.

## 6. Những gì phải đổi khi vượt khỏi nguyên mẫu cục bộ

### Thời gian trực tuyến không phải đồng hồ của cửa sổ

Trong game có máy chủ, client có thể dừng vẽ nhưng phiên trên máy chủ vẫn tiến. Không cho client tự tuyên bố “tôi chạy nền nên thời gian trận đấu dừng”. Khi trở lại, cần đồng bộ trạng thái có thẩm quyền, xác nhận vai trò và loại bỏ lệnh quá hạn theo giao thức.

Mất focus cũng không tự hủy yêu cầu đang gửi. Callback về muộn phải được kiểm tra bằng phiên, yêu cầu hoặc thế hệ tương ứng. Lệnh nhận thưởng gửi lại không được biến thành quyền mới chỉ vì có kết nối mới. Các hợp đồng đó nằm ngoài mô phỏng một điểm cục bộ của bài.

### Tiến triển ngoại tuyến là một luật riêng

Nếu game cho trồng cây trong lúc tắt ứng dụng, không dùng hàng nghìn lần gọi update để giả vờ đã chạy từng khung nền. Hãy đặc tả điểm bắt đầu, thời gian có thẩm quyền, giới hạn được cộng, việc chống nhận trùng và cách xử lý khi dữ kiện không đủ.

Đồng hồ lịch trên máy người dùng có thể bị chỉnh. Một timestamp tăng đều trong tiến trình cũng không tự trở thành thời gian đáng tin qua mọi lần tắt/mở hoặc trên nhiều thiết bị. Chọn loại thời gian phù hợp với tính chất phần thưởng; không áp `Date.now()` như đáp án chung cho mọi trường hợp.

### Nền không bảo đảm có cơ hội dọn dẹp cuối

Ứng dụng có thể bị hệ điều hành thu hồi. Không dựa duy nhất vào callback đóng, `beforeunload` hoặc một timer cuối để bảo vệ tiến độ. Với sản phẩm thật, cần lưu trạng thái tại các mốc đã xác nhận và kiểm tra khôi phục sau kết thúc bất thường. MDN mô tả chuyển sang `hidden` như một mốc quan sát quan trọng của phiên; đó không phải cam kết rằng sau mốc ấy mọi hành động lưu bất đồng bộ đều hoàn tất. Xem [MDN — visibilitychange](https://developer.mozilla.org/en-US/docs/Web/API/Document/visibilitychange_event).

Âm thanh và rung cần một adapter riêng: suspend/stop cái gì, giữ vị trí nào, khi nào được resume và xử lý bị từ chối ra sao. Đừng thêm âm thanh vào phòng thử rồi coi việc tắt `requestAnimationFrame` đã dừng mọi nguồn phát. Việc quay lại cũng không được phát dồn các hiệu ứng không còn ý nghĩa.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả quan sát được | Cách sửa có thể kiểm tra |
| :--- | :--- | :--- |
| Dùng một cờ và để mọi callback gán `paused=false` | Focus trở lại làm bỏ pause của menu hoặc trạng thái ẩn | Lưu nguyên nhân và suy ra điều kiện chạy; thử hai nguyên nhân cùng tồn tại |
| Chỉ ngừng render | Nhân vật, timer hoặc âm thanh tiếp tục dù màn không vẽ | Lập chính sách cho từng hệ thống và kiểm tra dữ liệu nguồn |
| Chờ `keyup` để bỏ mọi phím | Mất focus giữa nhấn/thả làm kẹt di chuyển | Xóa input khi rút quyền chơi; yêu cầu nhấn mới, thử không gửi keyup |
| Dùng timestamp trước khi chạy nền | Callback đầu trở về tạo bước rất lớn | Xóa mốc và dùng callback đầu làm baseline |
| Cứ clamp mọi delta là đủ | Trở về vẫn tiêu một bước dù chưa được phép; mất thời gian không có dấu vết | Tách chính sách vòng đời khỏi giới hạn khung và ghi thời gian bỏ |
| Mỗi `focus` tạo một vòng rAF mới | Tốc độ game hoặc số callback tăng dần | Giữ một lịch hiện hành, thử focus lặp và đếm lịch |
| Chỉ gọi cancel mà không bảo vệ callback cũ | Lịch cũ sửa phiên mới hoặc xóa ID lịch mới | Kiểm tra thế hệ trước mọi thay đổi, thử gọi lại callback cũ |
| Dùng bản local quyết định kết quả trận online | Trạng thái trở về mâu thuẫn với máy chủ | Đồng bộ và phân quyền theo giao thức, không dùng pause giao diện làm quyền nghiệp vụ |

## Bài thực hành

### Bài 1. Đọc lịch mất focus không có keyup

Dùng nguyên hợp đồng của phòng thử. Môi trường ban đầu hiện và có focus; người chơi bấm tiếp tục. Đưa rAF tại 2.000 ms, nhấn phải mới, đưa rAF tại 2.100 ms. Sau đó mất focus, không gửi keyup. Khi trở lại, có focus và hiện; người chơi chưa bấm tiếp tục. Một callback cũ với timestamp 40.000 ms bị gọi lại.

Viết bảng `x`, thời gian chơi, phím giữ và quyền chạy sau từng mốc. Nêu điều phải xảy ra trước khi nhân vật có thể đi tiếp. Không giả định callback cũ đã được trình duyệt hủy thành công.

### Bài 2. Tách thời gian nền và phần clamp

Bắt đầu từ trạng thái mới: hiện/có focus, bấm tiếp tục. rAF đầu tại 1.000 ms, nhấn phải, rAF tiếp theo tại 1.350 ms. Tiếp đó pause, ẩn 20 giây, hiện và có focus trở lại, bấm tiếp tục; rAF đầu sau trở về là 21.500 ms, rAF kế là 21.550 ms. Không có lần nhấn phím mới sau trở về.

Tính `x`, thời gian chơi, `droppedSeconds` và số baseline ở cuối. Giải thích vì sao thời gian nền không được cộng vào `droppedSeconds` của mẫu, và vì sao vẫn có thời gian chơi ở khung cuối dù nhân vật không đi.

### Bài 3. Thiết kế phép thử đóng và phiên cũ

Một bộ điều phối giả giữ callback A dù ứng dụng gọi cancel. Phiên 1 đang chạy. Người chơi bấm chơi lại, bấm tiếp tục cho phiên 2, tạo lịch B. Sau đó bộ thử cố tình gọi A. B vẫn đang chờ.

Viết ba assertion về phiên, dữ liệu luật và số lịch hợp lệ. Sau đó bấm đóng và cố gọi B, keydown, focus rồi resume. Nêu đầu ra phải giữ nguyên và các nguồn đăng ký cần được tháo ở DOM adapter. Phân biệt “đối tượng controller từ chối lệnh” với “listener đã được tháo khỏi môi trường”.

### Bài 4. Đối soát thứ tự môi trường và đăng ký lặp

Tạo controller mới với cùng luật của sản phẩm mẫu: tốc độ 2 m/s, clamp 0,1 s, cần xác nhận lại sau mất focus hoặc bị ẩn. Scheduler giả có thể lưu và gọi lại callback đã cancel; chỉ callback chưa chạy và chưa cancel của thế hệ hiện tại được tính là lịch hợp lệ. Bắt đầu ở phiên 1, hiện/có focus, bấm tiếp tục rồi đưa callback tại 0 ms. Nhấn phải mới, đưa callback tại 50 ms, và giữ bản sao callback kế tiếp là A.

Thực hiện tiếp đúng thứ tự:

1. Báo môi trường `visible=false, focused=true`, sau đó `false,false`, rồi `false,true`; thử bấm tiếp tục khi tài liệu vẫn ẩn.
2. Báo `true,true` nhưng chưa bấm tiếp tục; cố gọi lại A tại 6.000 ms.
3. Bấm tiếp tục hai lần liên tiếp; đếm lịch hợp lệ. Gửi `keydown ArrowRight` với `repeat=true`. Đưa callback tại 7.000 ms rồi 7.080 ms; chưa có lần nhấn mới nào khác.
4. Gửi `keydown ArrowLeft` với `repeat=false`, đưa callback tại 7.130 ms. Giữ bản sao callback kế tiếp là C, báo `visible=true, focused=false`, rồi cố gọi C tại 90.000 ms.

Nộp bảng theo các mốc trên với `x`, thời gian chơi, tập phím giữ, `armed`, `running` và số lịch hợp lệ. Tính `baselines`, `steps`, `droppedSeconds` ở cuối. Viết bốn điều kiện hồi quy bắt lỗi “focus gỡ pause”, “tiếp tục hai lần tạo hai lịch”, “repeat hồi sinh phím cũ” và “callback nền tiêu hạn giờ”. Tách kết luận controller khỏi điều cần thử bằng cửa sổ/trình duyệt thật.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

**Bài 1.** Sau baseline: `x=0`, thời gian 0, đang chạy, phím rỗng. Sau nhấn phải và khung 2.100: `x=0,2`, thời gian 0,1, giữ phải. Sau mất focus: `x=0,2`, thời gian 0,1, phím rỗng, không chạy và đã rút xác nhận. Khi môi trường trở lại đủ, game vẫn không chạy. Callback cũ không đổi bất kỳ dữ kiện đó. Cần bấm tiếp tục và nhấn phím mới; callback đầu sau tiếp tục chỉ đặt baseline, nên chuyển động sớm nhất nằm ở callback kế tiếp. Có thể nhấn mới trước hoặc sau baseline; keydown repeat của phím cũ không đáp ứng yêu cầu cạnh nhấn mới.

**Bài 2.** Khoảng liên tục đầu dài 0,35 giây, chỉ mô phỏng 0,1 giây: `x=0,2`, thời gian 0,1, bỏ 0,25 giây. Khi pause, mốc và phím bị xóa. Khung 21.500 là baseline thứ hai, không cộng dt. Khung 21.550 mô phỏng 0,05 giây khi đã tiếp tục, nhưng hướng bằng 0. Kết quả: `x=0,2`, thời gian 0,15, `droppedSeconds=0,25`, baseline bằng 2. Khoảng vắng mặt bị loại khỏi đồng hồ game bởi chính sách pause, không phải một lần clamp của đoạn chạy liên tục.

**Bài 3.** Sau gọi A: session vẫn 2; `x`, thời gian, điểm và phase của phiên 2 không đổi; lịch B vẫn là lịch hợp lệ duy nhất đang chờ. Kiểm tra thế hệ phải ở trước dòng xóa `frameId`; nếu làm ngược, A có thể mở đường tạo thêm lịch. Sau đóng, controller giữ `closed=true`, `running=false`, không còn phím hoặc lịch mới và mọi lệnh cập nhật trả về từ chối. DOM adapter tháo listener của focus/blur, visibility, keydown/keyup và các nút. Nếu chỉ controller từ chối nhưng listener vẫn treo trên window thì chưa chứng minh việc dọn đăng ký hoàn chỉnh.


**Bài 4.** Timestamp tính bằng ms; số thập phân trong bảng là giá trị toán học để đối chiếu bằng dung sai hợp lý khi viết assertion.

| Mốc đã xử lý | x (m) | Thời gian chơi (s) | Phím giữ | armed / running | Lịch hợp lệ |
| :--- | ---: | ---: | :--- | :--- | ---: |
| Hiện/có focus, tiếp tục, callback 0 | 0 | 0 | Rỗng | true / true | 1 |
| Nhấn phải mới, callback 50 | 0,1 | 0,05 | Phải | true / true | 1 |
| Ẩn nhưng còn focus | 0,1 | 0,05 | Rỗng | false / false | 0 |
| Ẩn/mất focus rồi ẩn/có focus, thử tiếp tục | 0,1 | 0,05 | Rỗng | false / false | 0 |
| Hiện/có focus, chưa xác nhận; gọi A tại 6.000 | 0,1 | 0,05 | Rỗng | false / false | 0 |
| Bấm tiếp tục hai lần; gửi repeat | 0,1 | 0,05 | Rỗng | true / true | 1 |
| Callback 7.000 | 0,1 | 0,05 | Rỗng | true / true | 1 |
| Callback 7.080 | 0,1 | 0,13 | Rỗng | true / true | 1 |
| Nhấn trái mới, callback 7.130 | 0 | 0,18 | Trái | true / true | 1 |
| Mất focus; gọi C tại 90.000 | 0 | 0,18 | Rỗng | false / false | 0 |

Kết quả cuối: `baselines=2`, `steps=3`, `droppedSeconds=0`, `phase=playing`, `score=0`. Không khoảng liên tục được chấp nhận nào vượt 0,1 s. A/C bị chặn trước khi tính delta; 7.000 ms chỉ đặt baseline mới. Ba bước mô phỏng là 50 ms, 80 ms và 50 ms. Chỉ bước cuối giữ trái nên đi 0,1 m về lại đầu đường.

Bốn điều kiện hồi quy:

- Sau cả `false,true` lẫn `true,true` ở bước 2, `armed===false` và `running===false`; focus/hiện trở lại không cấp quyền chơi.
- Hai lần gọi `resume()` khi đủ môi trường chỉ có một callback hiện hành đang chờ, không có hai nhánh tự lên lịch song song.
- Sau repeat và callback 7.080, `held.length===0` và vị trí vẫn 0,1 m; thời gian tăng lên 0,13 s vì game đã thực sự tiếp tục.
- Gọi A/C sau khi mất quyền không đổi `x`, `elapsed`, `score`, số bước hoặc số baseline; cuối chuỗi không còn lịch hợp lệ.

Bộ thử chứng minh hợp đồng với chuỗi tín hiệu và scheduler giả đó. Cần thử thật xem từng trình duyệt/hệ điều hành báo tín hiệu theo thứ tự nào, phím có bị giữ/repeat ra sao và lời nhắc tiếp tục có thao tác được; không khẳng định mọi môi trường phát cùng chuỗi sự kiện.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao trang vẫn nhìn thấy nhưng mất focus vẫn cần một chính sách riêng?
2. Tại sao dùng callback đầu khi trở về làm baseline khác với việc clamp delta xuống 100 ms?
3. Vì sao một sự kiện `focus` không được tự xóa mọi nguyên nhân pause?
4. Trong trận đấu trực tuyến, dừng renderer client có dừng hạn giờ của máy chủ không?
5. Vì sao kiểm tra callback cũ phải nằm trước khi gán `frameId=null`?
6. Vì sao nhận `visibilitychange` sang ẩn không bảo đảm thao tác lưu bất đồng bộ cuối cùng sẽ hoàn tất?

<details>
<summary>Đáp án gợi ý tự kiểm tra</summary>

1. Vì khả năng quan sát và khả năng gửi đầu vào không phải cùng trạng thái. Người chơi có thể thả phím ở cửa sổ khác trong khi vẫn nhìn thấy game; cần kiểm tra input và quyền tiến mô phỏng độc lập.
2. Baseline không mô phỏng khoảng gián đoạn nào. Clamp vẫn cho một bước 100 ms, có thể làm đổi luật hoặc tiêu hạn giờ ngay ở lần quay lại dù chưa có đoạn chơi liên tục hợp lệ.
3. Vì còn có trạng thái ẩn, menu, kết thúc ván hoặc yêu cầu xác nhận. Chỉ bên sở hữu một nguyên nhân mới được bỏ nguyên nhân ấy; môi trường trở lại không tự hoàn tất mọi điều kiện.
4. Không. Client điều khiển lịch trình bày cục bộ, không có quyền thay đổi đồng hồ hoặc kết quả có thẩm quyền ở máy chủ. Khi trở về cần đồng bộ theo giao thức của phiên.
5. Callback cũ có thể xóa dấu vết lịch mới dù không sửa vị trí. Chặn thế hệ trước mọi thay đổi giữ được callback hiện hành; nếu xóa ID trước, một lần resume/enqueue có thể tạo thêm lịch song song.
6. Thông báo cho ứng dụng cơ hội phản ứng, không hứa rằng tiến trình tiếp tục chạy đủ lâu hoặc mọi I/O thành công. Cần checkpoint ở mốc đã xác nhận, quản lý kết quả lưu và thử khôi phục sau khi ứng dụng bị kết thúc bất thường.

</details>

## Checklist nghiệm thu mất focus và chạy nền

- [ ] Ghi riêng focus, visibility, pause và kết thúc ván; không để một callback gỡ mọi nguyên nhân chặn.
- [ ] Mất focus hoặc chuyển sang ẩn đều rút xác nhận chơi và xóa phím giữ theo chính sách mẫu.
- [ ] Trở lại hiển thị/có focus không tự tiếp tục, kể cả khi thứ tự hai tín hiệu đảo nhau.
- [ ] Sau xác nhận, callback đầu chỉ đặt baseline, không tiêu thời gian hoặc di chuyển bằng khoảng nền.
- [ ] Phần bỏ do clamp được ghi riêng, không nhầm với thời gian nền hoặc coi là đã mô phỏng.
- [ ] Keydown repeat sau trở về không phục hồi phím cũ; nhấn mới và keyup được thử riêng.
- [ ] Tín hiệu môi trường lặp hoặc bấm tiếp tục nhiều lần không tạo hơn một lịch rAF hợp lệ.
- [ ] Callback cũ bị chặn trước khi đổi dữ liệu hoặc xóa ID lịch mới; đã thử reset và close.
- [ ] Thắng/thua và cấp điểm một lần được bảo toàn khi rời/trở lại; chơi lại tạo phiên mới.
- [ ] Đóng adapter tháo listener môi trường, bàn phím và nút; kiểm tra riêng việc controller từ chối lệnh.
- [ ] Biên bản phân biệt lõi/lịch giả lập với trình duyệt, hệ điều hành, lưu tiến độ và thiết bị thật chưa được thử.

## Ghi nhớ

Điểm cần giữ là **tín hiệu môi trường không tự định nghĩa luật**. Một phép thử tốt chỉ rõ hành vi khi rời, trong lúc nền và khi trở về; bảo vệ cả input, thời gian và quyền của callback; đồng thời ghi rõ lớp nào đã được thử bằng mã, lớp nào còn cần thiết bị thật.

## Tài liệu tham khảo

- [MDN — Window: requestAnimationFrame()](https://developer.mozilla.org/en-US/docs/Web/API/Window/requestAnimationFrame): tra callback một lần, timestamp và hành vi thường gặp của lịch vẽ ở tab nền; dùng để đặt ranh giới đồng hồ, không coi nó là đồng hồ trận đấu có thẩm quyền.
- [MDN — Page Visibility API](https://developer.mozilla.org/en-US/docs/Web/API/Page_Visibility_API): tra trạng thái hiển thị và lý do cần phân biệt nó với focus; dùng để thiết kế adapter môi trường và ma trận thử.
- [MDN — Window: blur event](https://developer.mozilla.org/en-US/docs/Web/API/Window/blur_event): tra ý nghĩa mất tiêu điểm cửa sổ và quan hệ với sự kiện focus, không thay thế nó bằng trạng thái phần tử được chọn.
- [MDN — Document: visibilitychange event](https://developer.mozilla.org/en-US/docs/Web/API/Document/visibilitychange_event): tra nơi nhận sự kiện, cách đọc trạng thái mới và giới hạn suy luận khi tài liệu chuyển sang ẩn. Việc khôi phục tiến độ vẫn cần chính sách lưu và bằng chứng riêng.
