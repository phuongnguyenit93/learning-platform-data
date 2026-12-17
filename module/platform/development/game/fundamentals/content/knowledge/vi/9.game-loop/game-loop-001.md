# Luồng đọc đầu vào, cập nhật mô phỏng và dựng khung hình

> **Trọng tâm bài học:** theo dõi một ý định từ khi thiết bị gửi tới, qua bước mô phỏng, đến ảnh chụp được dựng hình. **Nguyên tắc cốt lõi:** chỉ luật chơi xác nhận thay đổi trạng thái; nhận được lệnh hoặc vẽ được một khung chưa đủ chứng minh hành động đã xảy ra, và đổi cách vẽ không được vô tình đổi luật.

## Mục tiêu học tập

- Mô tả đường đi từ sự kiện thiết bị đến ý định, trạng thái trò chơi và khung hình được yêu cầu hiển thị.
- Phân biệt callback nhận đầu vào, bước mô phỏng và lần dựng hình bằng dữ liệu mà mỗi bước được phép đọc hoặc thay đổi.
- Đặt một hàng đợi đầu vào có thứ tự, giới hạn và chính sách tiêu thụ rõ ràng cho nguyên mẫu nhỏ.
- Kiểm chứng rằng vẽ lại nhiều lần không làm nhân vật di chuyển, nhận vật phẩm hoặc mất lượt.
- Xử lý tạm dừng, đổi tiêu điểm và chơi lại mà không để ý định cũ chạy vào sai phiên.

## 1. Một vòng lặp nối ba câu hỏi khác nhau

Trong một trò chơi, có thể đồng thời tồn tại nhiều loại nhịp: thiết bị phát sự kiện, ứng dụng cập nhật dữ liệu, bộ dựng hình chuẩn bị hình ảnh và màn hình làm mới. Bài này bắt đầu từ quan hệ trách nhiệm giữa chúng, chưa yêu cầu chọn thuật toán bước thời gian hay tần suất vật lý.

Ba câu hỏi nền tảng là:

| Bước | Câu hỏi cần trả lời | Ví dụ đầu vào | Ví dụ đầu ra | Không nên tự làm |
|---|---|---|---|---|
| Đọc và chuẩn hóa đầu vào | Người chơi đang yêu cầu gì? | Phím mũi tên vừa nhấn | Lệnh `RIGHT` của phiên 3 | Tự tăng vị trí hoặc trừ lượt |
| Cập nhật mô phỏng | Với trạng thái hiện tại, yêu cầu đó tạo hệ quả nào? | Trạng thái cùng lệnh `RIGHT` | Vị trí mới, số lượt mới, lý do chấp nhận/từ chối | Vẽ nút hay chờ âm thanh hoàn tất |
| Dựng hình | Cần biểu đạt trạng thái và kết quả nào? | Một ảnh chụp trạng thái nhất quán | DOM, lệnh vẽ hoặc dữ liệu cho renderer | Tự cấp điểm hay xác nhận thắng |

Trong mô hình đơn giản, bộ điều phối làm ba việc theo thứ tự `readInput → update → render`, sau đó nhường quyền cho môi trường chạy. Trật tự đó giải thích quan hệ nhân quả: khung hình của lượt hiện tại phản ánh kết quả mô phỏng đã tính, thay vì phản ánh một phép đoán nằm trong renderer. Đây là cấu trúc tư duy của mẫu *Game Loop*, không phải yêu cầu mọi engine phải có đúng ba hàm cùng tên. [Nguồn của tác giả: Game Loop](https://github.com/munificent/game-programming-patterns/blob/master/book/game-loop.markdown).

```mermaid
flowchart LR
    A["Thiết bị hoặc giao diện"] --> B["Ghi nhận ý định đầu vào"]
    B --> C["Đọc lệnh của lượt hiện tại"]
    C --> D["Kiểm tra luật và cập nhật mô phỏng"]
    D --> E["Chụp trạng thái đã xác nhận"]
    E --> F["Dựng hình và thông báo kết quả"]
    F --> G["Nhường quyền và hẹn lần kế tiếp"]
    G --> C
    F --> H["Người chơi quan sát"]
    H --> A
```

Sơ đồ có hai vòng liên quan nhưng không đồng nhất. Vòng của ứng dụng tiếp tục có cơ hội chạy dù người chơi không nhấn gì. Vòng tương tác của người chơi chỉ có quyết định mới khi họ nhận thông tin rồi hành động. Đếm số lần dựng hình không đo được số quyết định của người chơi.

### 1.1. Một lần cập nhật không đồng nghĩa với một lần nhấn

Trong game hành động liên tục, một bước mô phỏng có thể cập nhật vật lý, kẻ địch và đồng hồ dù không có lệnh mới. Trong game theo lượt, mô phỏng có thể giữ nguyên khi không có hành động. Cả hai đều có thể dùng cùng ranh giới đầu vào–mô phỏng–hiển thị.

Nếu một nguyên mẫu tính `score += 1` ở mỗi lần vẽ, màn hình được vẽ lại nhiều hơn sẽ tạo điểm nhanh hơn. Nếu nó chỉ tăng điểm trong callback phát xong âm thanh, tắt âm có thể làm thay đổi luật. Lỗi chung không nằm ở việc thiếu một tên hàm đẹp, mà ở quyền xác nhận kết quả được đặt sai nơi.

### 1.2. “Dựng xong” chưa chắc “người chơi đã thấy”

Đối với web, sửa DOM hoặc gửi lệnh vẽ mới chỉ chuẩn bị dữ liệu trình bày. Trình duyệt còn thực hiện công việc bố cục, vẽ và kết hợp để nội dung xuất hiện trên màn hình. Trong engine có GPU, việc gửi lệnh cho renderer cũng không có nghĩa màn hình đã hiển thị ngay.

Vì vậy, một log `render called` chứng minh hàm của ứng dụng đã được gọi, không tự đo độ trễ từ thiết bị đến ánh sáng trên màn hình. Khi kiểm thử bài này, ta kiểm tra thứ tự dữ liệu và kết quả luật; đo độ trễ hiển thị thực cần phép thử riêng.

## 2. Đọc đầu vào là chọn một hợp đồng thời gian

### 2.1. Sự kiện thiết bị và lệnh gameplay

`ArrowRight` là một mã phím. `RIGHT` trong nguyên mẫu là ý định đi một ô. Trong game khác, chính phím đó có thể đổi mục menu hoặc quay camera. Lớp đầu vào chịu trách nhiệm ánh xạ theo ngữ cảnh; mô phỏng chỉ cần hiểu lệnh được giao.

Hai nút khác nhau có thể phát cùng một lệnh. Đây là lý do nút bấm trên màn hình và bàn phím trong ví dụ đều đi qua `capture(action)`, thay vì mỗi nơi có một bản sao của thuật toán di chuyển. Chỉ một lõi luật quyết định điều gì hợp lệ.

### 2.2. Trạng thái đang giữ và cạnh nhấn không thay thế nhau

| Nhu cầu | Dữ liệu thích hợp | Một lỗi nếu dùng nhầm |
|---|---|---|
| Chạy liên tục khi giữ hướng | Trạng thái hiện tại của các nút/hướng | Chỉ đọc một `keydown` rồi không biết khi nào thả |
| Nhặt một vật mỗi lần nhấn | Sự kiện nhấn mới hoặc lệnh có thứ tự | Mỗi khung còn giữ phím lại nhặt một lần |
| Gõ văn bản | Cơ chế nhập văn bản của nền tảng | Suy chữ trực tiếp từ mã phím vật lý |
| Hai thao tác phải phân biệt thứ tự | Chuỗi lệnh | Hai cờ boolean làm mất thứ tự trước–sau |

Ở mẫu theo lượt của bài, mỗi lần nhấn mới tạo tối đa một lệnh. Ta không dùng tốc độ lặp tự động của bàn phím làm luật đi bộ. `KeyboardEvent.repeat` cho biết sự kiện thuộc quá trình lặp khi giữ phím; mẫu bỏ qua loại sự kiện đó. [MDN: KeyboardEvent.repeat](https://developer.mozilla.org/en-US/docs/Web/API/KeyboardEvent/repeat).

Đối với hành động cần cả nhấn và thả trong cùng khoảng giữa hai lần cập nhật, chỉ đọc trạng thái cuối có thể bỏ lỡ thao tác ngắn. Nếu chọn hàng đợi, phải bảo toàn các cạnh cần thiết. Nếu chọn trạng thái đang giữ, cần xóa nó khi mất tiêu điểm để không suy ra người chơi vẫn giữ một phím đã thả ngoài cửa sổ. Mẫu không có chuyển động khi giữ, nhưng vẫn xóa các lệnh đang chờ khi mất tiêu điểm.

### 2.3. Chốt chính sách tiêu thụ thay vì để tốc độ máy quyết định

Giả sử trước một lượt dựng hình đã đến ba lệnh `RIGHT, PICK, RIGHT`. Có ít nhất ba chính sách hợp lệ cho những trò chơi khác nhau:

1. Chỉ đọc lệnh đầu, giữ hai lệnh còn lại cho những lần cập nhật sau.
2. Áp dụng cả ba theo thứ tự trong cùng một lượt ứng dụng.
3. Chỉ giữ ý định hướng cuối, nhưng vẫn giữ cạnh hành động đặc biệt.

Không thể đổi giữa các chính sách này mà nói rằng gameplay chắc chắn không đổi. Chính sách thứ hai có thể đi qua nhiều trạng thái trung gian trước khi người chơi thấy chúng. Chính sách thứ ba không phù hợp nếu thứ tự `PICK` giữa hai bước là dữ kiện quan trọng.

Nguyên mẫu chọn **tối đa một lệnh mỗi callback khung hình**, hàng đợi tối đa **8 lệnh**, giữ thứ tự đến. Khi đầy, từ chối lệnh mới và hiện thông báo. Đây là giới hạn minh họa, không phải cấu hình khuyến nghị chung cho game hành động. Thời gian phản hồi phụ thuộc nhịp callback và độ dài hàng đợi; các kết quả luật của cùng chuỗi đã chấp nhận không phụ thuộc việc chèn bao nhiêu lượt vẽ trống giữa chúng.

## 3. Cập nhật mô phỏng xác nhận hệ quả

Một bước cập nhật cần đọc một trạng thái nhất quán. Thứ tự điển hình cho lệnh rời rạc là:

1. Kiểm tra lệnh còn thuộc đúng phiên và đúng giai đoạn.
2. Kiểm tra loại lệnh, miền dữ liệu và điều kiện thực hiện.
3. Tính trạng thái kế tiếp bằng dữ liệu cục bộ.
4. Ghi nhận chi phí và phần thưởng theo luật.
5. Xét điều kiện kết thúc với thứ tự ưu tiên đã công bố.
6. Xuất trạng thái mới cùng lý do để lớp trình bày diễn đạt.

Bước bị từ chối không được để lại một nửa cập nhật. Ví dụ, bấm đi trái ở mép ô 0 không được trừ lượt trước rồi mới phát hiện ra ngoài bản đồ. Trong ví dụ bên dưới, `advance` trả lại đúng tham chiếu trạng thái cũ khi từ chối và tạo đối tượng mới khi chấp nhận. Điều này làm phép kiểm tra “không đổi dữ liệu” trở nên rõ ràng, nhưng không phải bắt buộc mọi engine phải dùng immutable object.

### 3.1. Dữ liệu nguồn và dữ liệu dẫn xuất

Vị trí, gói hàng đang ở đâu, lượt còn lại và kết quả phiên thuộc trạng thái luật. Chuỗi “Đã thắng”, dòng chữ ô bản đồ và màu nút là dữ liệu dẫn xuất. Khi hiển thị sai, sửa cách tạo dữ liệu dẫn xuất; không thêm một biến `uiWon` để nó có thể mâu thuẫn với `state.phase`.

Bộ đếm số callback, độ dài hàng đợi và lịch sử thông báo là chẩn đoán của bộ điều phối. Chúng giúp quan sát đường đi của lệnh, không quyết định người chơi có thắng hay không. Tạm dừng trong mẫu cũng là điều khiển luồng: nó ngăn tiêu thụ lệnh, không giả vờ tạo một nước đi trong mô phỏng.

### 3.2. Đổi giai đoạn là một phần của luật

Một lệnh có thể vừa dùng lượt cuối vừa thỏa điều kiện giao hàng. Nếu đặc tả cho phép thắng ở lượt cuối, phải kiểm tra thành công trước khi kết luận hết lượt là thua. Chuyển thứ tự hai nhánh này không phải tối ưu vô hại.

Sau kết thúc, renderer vẫn được phép vẽ bảng kết quả. Mô phỏng không nhận thêm bước đi; đầu vào gameplay bị khóa và các lệnh dư được xóa. Nút chơi lại tạo phiên mới, không sửa ngược một phiên đã kết thúc.

## 4. Dựng hình từ ảnh chụp, không từ một phép đoán

Một ảnh chụp hiển thị gom những dữ kiện cần cho một lần trình bày. Renderer không nên đọc vị trí trước cập nhật rồi đọc số lượt sau cập nhật, tạo ra một khung hình không từng tồn tại trong mô phỏng.

Trong chương trình một luồng nhỏ, ảnh chụp có thể chỉ là tham chiếu tới trạng thái bất biến. Khi dữ liệu có cấu trúc lồng, một bản sao nông không tự bảo vệ được các mảng và đối tượng con. Trong hệ đa luồng, còn cần cách chuyển giao hay đồng bộ snapshot; bài này không triển khai đa luồng.

Một phép thử đơn giản của ranh giới là gọi renderer nhiều lần với cùng ảnh chụp và kiểm tra dữ liệu luật không đổi. Hình ảnh có thể có trạng thái trình bày riêng, chẳng hạn thời gian hiệu ứng nháy, nhưng việc nháy không được tiếp tục trừ lượt hay tăng điểm.

### 4.1. Luồng điều khiển của trình duyệt

Mẫu dùng `requestAnimationFrame` để hẹn callback trước một lần trình duyệt vẽ lại. Mỗi lần hẹn chỉ gọi một lần; callback cần hẹn tiếp nếu muốn duy trì vòng. Không giả định nó luôn chạy ở 60 Hz hoặc tiếp tục đều khi tab ở nền. [MDN: requestAnimationFrame](https://developer.mozilla.org/en-US/docs/Web/API/Window/requestAnimationFrame).

Không viết một `while (true)` chạy không nhường quyền trong script của trang. Vòng đó có thể chặn chính những sự kiện đầu vào và công việc hiển thị mà chương trình đang chờ. Ở ví dụ, sau khi callback trả về, môi trường có cơ hội xử lý các công việc khác.

Khi dùng engine, engine thường sở hữu vòng chính và gọi các điểm mở rộng của game. Chẳng hạn, Godot 4.5 phân biệt callback xử lý theo khung và callback xử lý vật lý; không nên cập nhật cùng một body ở cả hai chỉ để chắc rằng nó “được chạy”. [Godot 4.5: Idle and Physics Processing](https://docs.godotengine.org/en/4.5/tutorials/scripting/idle_and_physics_processing.html). Thuật toán điều phối thời gian và vật lý cần được chọn riêng, không suy ra từ sơ đồ ba hộp của bài nhập môn.

## 5. Ví dụ hoàn chỉnh: “Một gói về trạm”

### 5.1. Hợp đồng của nguyên mẫu

Đây là trò chơi theo hành động rời rạc để quan sát đường đi dữ liệu, không phải bộ điều khiển chuyển động hay mô phỏng vật lý:

- Có năm ô đánh số 0–4, nhân vật bắt đầu ở ô 0.
- Gói hàng nằm ở ô 2; trạm nhận ở ô 4.
- Phiên có 6 lượt hành động hợp lệ.
- `LEFT`/`RIGHT` đi một ô nếu không ra ngoài đường.
- `PICK` nhặt khi ở ô 2 và gói còn trên đất.
- `DELIVER` giao khi ở ô 4 và đang cầm gói.
- Mỗi hành động được chấp nhận tiêu tốn 1 lượt. Hành động bị từ chối không mất lượt.
- Giao thành công ở lượt cuối vẫn thắng. Hết lượt mà chưa giao thì thua.
- Không có hành động chờ. Không có chuyển động tự động khi giữ phím.

Chuỗi `RIGHT, RIGHT, PICK, RIGHT, RIGHT, DELIVER` là một đường thắng đúng 6 lượt. Giữ lâu phím phải không tự tạo nhiều bước; người chơi phải thả và nhấn lại hoặc dùng các nút.

### 5.2. Bản HTML tự chứa

Lưu đoạn dưới thành `mot-goi-ve-tram.html` rồi mở bằng trình duyệt hiện đại. Không có thư viện ngoài, yêu cầu mạng, ảnh hoặc âm thanh. Bấm các nút hoặc đưa tiêu điểm vào khung trò chơi để dùng mũi tên trái/phải, **X** để nhặt và **G** để giao. Các nút HTML vẫn dùng được bằng Tab/Enter/Space theo hành vi gốc của trình duyệt.

```html
<!doctype html>
<html lang="vi">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Một gói về trạm</title>
<style>
  body { max-width: 54rem; margin: 2rem auto; padding: 0 1rem;
    font: 1rem/1.6 system-ui, sans-serif; color: #18212b; background: #f7f9fc; }
  #game { background: white; border: 2px solid #75869d; border-radius: .8rem;
    padding: 1rem; }
  #game:focus-visible, button:focus-visible { outline: 3px solid #005ac7;
    outline-offset: 3px; }
  button { font: inherit; min-height: 2.8rem; padding: .3rem .8rem;
    margin: .25rem .1rem; }
  pre { white-space: pre-wrap; overflow-wrap: anywhere; background: #eef3f9;
    padding: .7rem; font-size: .95rem; }
  #message { min-height: 3em; }
  .hint { color: #40536b; }
</style>
<h1>Một gói về trạm</h1>
<p>Đi từ ô 0 đến gói ở ô 2, nhặt, rồi giao ở trạm ô 4. Có 6 lượt hợp lệ.</p>
<section id="game" tabindex="0" aria-label="Trò chơi giao gói năm ô">
  <p class="hint">Trong khung: ← / → để đi, X để nhặt, G để giao.
    Mỗi lần nhấn mới tạo một lệnh. Có thể dùng các nút bên dưới.</p>
  <pre id="board" aria-label="Vị trí trên đường"></pre>
  <p id="world"></p>
  <div id="actions" aria-label="Hành động trong game">
    <button type="button" data-action="LEFT">Đi trái</button>
    <button type="button" data-action="RIGHT">Đi phải</button>
    <button type="button" data-action="PICK">Nhặt gói</button>
    <button type="button" data-action="DELIVER">Giao gói</button>
  </div>
  <p id="message" role="status" aria-live="polite"></p>
  <button id="pause" type="button">Tạm dừng</button>
  <button id="restart" type="button">Chơi lại</button>
  <button id="close" type="button">Đóng vòng lặp</button>
</section>
<h2>Dấu vết điều phối</h2>
<p>Đây là số liệu của ứng dụng, không phải phép đo thời điểm pixel thật xuất hiện.</p>
<pre id="diagnostics" aria-hidden="true"></pre>
<pre id="history" aria-label="Tám lệnh gần nhất"></pre>
<script>
"use strict";
// BEGIN CORE: không đọc DOM, thời gian thực hoặc hàng đợi thiết bị.
const ACTIONS = Object.freeze(["LEFT", "RIGHT", "PICK", "DELIVER"]);
function initialState(session = 1) {
  return Object.freeze({ session, x: 0, parcel: "ground",
    turns: 6, phase: "playing", revision: 0 });
}
function advance(state, command) {
  const reject = notice => ({ state, accepted: false, notice });
  if (!command || command.session !== state.session) {
    return reject("Bỏ lệnh vì không thuộc phiên hiện tại.");
  }
  if (!ACTIONS.includes(command.action)) return reject("Loại lệnh không hợp lệ.");
  if (state.phase !== "playing") return reject("Phiên đã kết thúc; hãy chơi lại.");
  let x = state.x;
  let parcel = state.parcel;
  let notice;
  switch (command.action) {
    case "LEFT":
    case "RIGHT": {
      const nextX = x + (command.action === "LEFT" ? -1 : 1);
      if (nextX < 0 || nextX > 4) return reject("Không thể đi ra ngoài ô 0–4.");
      x = nextX;
      notice = `Đã đi đến ô ${x}.`;
      break;
    }
    case "PICK":
      if (x !== 2 || parcel !== "ground") {
        return reject("Chỉ nhặt được khi ở ô 2 và gói còn trên đất.");
      }
      parcel = "held";
      notice = "Đã nhặt gói; hãy mang tới trạm ô 4.";
      break;
    case "DELIVER":
      if (x !== 4 || parcel !== "held") {
        return reject("Cần đứng ở ô 4 và cầm gói để giao.");
      }
      parcel = "delivered";
      notice = "Đã giao gói.";
      break;
  }
  const turns = state.turns - 1;
  const phase = parcel === "delivered" ? "won" : turns === 0 ? "lost" : "playing";
  if (phase === "won") notice += " Bạn thắng, kể cả khi vừa dùng lượt cuối.";
  if (phase === "lost") notice += " Đã hết lượt mà chưa giao; phiên thua.";
  return {
    state: Object.freeze({ ...state, x, parcel, turns, phase,
      revision: state.revision + 1 }),
    accepted: true,
    notice
  };
}
// END CORE

const game = document.getElementById("game");
const board = document.getElementById("board");
const world = document.getElementById("world");
const messageNode = document.getElementById("message");
const diagnostics = document.getElementById("diagnostics");
const historyNode = document.getElementById("history");
const pauseButton = document.getElementById("pause");
const restartButton = document.getElementById("restart");
const closeButton = document.getElementById("close");
const actionButtons = [...document.querySelectorAll("[data-action]")];
const listeners = new AbortController();
const options = { signal: listeners.signal };
const queue = [];
const MAX_QUEUE = 8;
let state = initialState();
let paused = false;
let stopped = false;
let frameCount = 0;
let attempts = 0;
let rafId = null;
let lastStamp = null;
let callbackGap = null;
let notice = "Sẵn sàng. Thử đi phải hai lần rồi nhặt gói.";
let commandHistory = [];

// Callback thiết bị chỉ ghi ý định, không di chuyển nhân vật.
function capture(action) {
  if (stopped) return false;
  if (paused || state.phase !== "playing") {
    notice = paused ? "Đang tạm dừng; không nhận lệnh gameplay."
      : "Phiên đã kết thúc; hãy chọn Chơi lại.";
    return false;
  }
  if (!ACTIONS.includes(action)) return false;
  if (queue.length >= MAX_QUEUE) {
    notice = "Hàng đợi đã đủ 8 lệnh; lệnh mới không được nhận.";
    return false;
  }
  queue.push(Object.freeze({ session: state.session, action }));
  return true;
}
function takeSnapshot() {
  return Object.freeze({ world: state, paused, stopped, queued: queue.length,
    frameCount, attempts, callbackGap, notice,
    history: Object.freeze([...commandHistory]) });
}
function setText(node, value) {
  if (node.textContent !== value) node.textContent = value;
}
// Renderer chỉ đọc snapshot; không gọi advance, không trừ lượt.
function render(view) {
  const s = view.world;
  const cells = Array.from({ length: 5 }, (_, i) => {
    const marks = [];
    if (i === s.x) marks.push("BẠN");
    if (i === 2 && s.parcel === "ground") marks.push("GÓI");
    if (i === 4) marks.push("TRẠM");
    return `${i}[${marks.join("+") || "trống"}]`;
  });
  setText(board, cells.join("  "));
  const parcelText = { ground: "ở ô 2", held: "đang cầm", delivered: "đã giao" };
  const phaseText = { playing: "đang chơi", won: "đã thắng", lost: "đã thua" };
  setText(world, `Phiên ${s.session}; vị trí ${s.x}; gói ${parcelText[s.parcel]}; ` +
    `còn ${s.turns} lượt; ${phaseText[s.phase]}.`);
  setText(messageNode, view.notice);
  setText(diagnostics, `Callback khung: ${view.frameCount}; thử lệnh: ${view.attempts}; ` +
    `revision luật: ${s.revision}; đang chờ: ${view.queued}/${MAX_QUEUE}\n` +
    `Khoảng callback gần nhất: ${view.callbackGap === null ? "chưa có" :
      view.callbackGap.toFixed(2) + " ms"}; ` +
    `tạm dừng: ${view.paused}; đã đóng: ${view.stopped}`);
  setText(historyNode, view.history.join("\n") || "Chưa xử lý lệnh nào.");
  for (const button of actionButtons) {
    button.disabled = view.stopped || view.paused || s.phase !== "playing";
  }
  pauseButton.disabled = view.stopped || s.phase !== "playing";
  restartButton.disabled = view.stopped;
  closeButton.disabled = view.stopped;
  setText(pauseButton, view.paused ? "Tiếp tục" : "Tạm dừng");
}
function setPaused(value, reason) {
  if (stopped || state.phase !== "playing") return;
  paused = value;
  queue.length = 0;
  lastStamp = null;
  callbackGap = null;
  notice = reason;
}
function restart() {
  if (stopped) return;
  if (!Number.isSafeInteger(state.session + 1)) {
    throw new Error("Mã phiên vượt giới hạn số nguyên an toàn.");
  }
  state = initialState(state.session + 1);
  queue.length = 0;
  paused = false;
  attempts = 0;
  lastStamp = null;
  callbackGap = null;
  commandHistory = [];
  notice = "Đã tạo phiên mới; các lệnh cũ đã bị loại.";
  // Không gọi requestAnimationFrame ở đây: chuỗi callback cũ vẫn tồn tại.
}
function closeLoop() {
  if (stopped) return;
  stopped = true;
  queue.length = 0;
  listeners.abort();
  if (rafId !== null) cancelAnimationFrame(rafId);
  rafId = null;
  notice = "Đã đóng vòng lặp và tháo bộ nhận đầu vào. Tải lại trang để mở lại.";
  render(takeSnapshot());
}
function frame(stamp) {
  if (stopped) return;
  frameCount += 1;
  callbackGap = lastStamp === null ? null : stamp - lastStamp;
  lastStamp = stamp;

  // READ INPUT: một lệnh được lấy ra đúng một lần.
  const command = paused ? null : queue.shift() || null;
  // UPDATE: không có lệnh thì luật theo lượt của mẫu giữ nguyên.
  if (command) {
    attempts += 1;
    const result = advance(state, command);
    state = result.state;
    notice = result.notice;
    commandHistory.unshift(`${attempts}. ${command.action}: ` +
      `${result.accepted ? "nhận" : "từ chối"}; ô ${state.x}; ` +
      `lượt ${state.turns}; revision ${state.revision}`);
    commandHistory = commandHistory.slice(0, 8);
    if (state.phase !== "playing") queue.length = 0;
  }
  // RENDER: dùng trạng thái sau UPDATE, kể cả lượt không có thay đổi luật.
  render(takeSnapshot());
  rafId = requestAnimationFrame(frame);
}

for (const button of actionButtons) {
  button.addEventListener("click", () => capture(button.dataset.action), options);
}
game.addEventListener("keydown", event => {
  if (event.target.closest("button,input,textarea,select,a")) return;
  if (event.altKey || event.ctrlKey || event.metaKey || event.isComposing) return;
  const action = { ArrowLeft: "LEFT", ArrowRight: "RIGHT",
    KeyX: "PICK", KeyG: "DELIVER" }[event.code];
  if (!action) return;
  event.preventDefault();
  if (!event.repeat) capture(action);
}, options);
pauseButton.addEventListener("click", () => {
  const next = !paused;
  setPaused(next, next ? "Đã tạm dừng và xóa lệnh chờ."
    : "Đã tiếp tục; hãy gửi một lệnh mới.");
}, options);
restartButton.addEventListener("click", restart, options);
closeButton.addEventListener("click", closeLoop, options);
window.addEventListener("blur", () => {
  setPaused(true, "Cửa sổ mất tiêu điểm; đã dừng nhận lệnh và xóa hàng đợi.");
}, options);
document.addEventListener("visibilitychange", () => {
  if (document.hidden) setPaused(true, "Tab bị ẩn; bấm Tiếp tục khi quay lại.");
}, options);
// API chẩn đoán có chủ đích cho bài học, không phải giao diện chống gian lận.
window.loopLab = Object.freeze({ initialState, advance,
  snapshot: takeSnapshot, send: capture, close: closeLoop });
render(takeSnapshot());
rafId = requestAnimationFrame(frame);
</script>
</html>
```

### 5.3. Đường đi của một lần nhấn

Khi người chơi nhấn phải ở ô 0:

1. `keydown` ánh xạ mã phím thành `RIGHT`; `capture` xếp `{session, action}` vào hàng đợi. Lúc đó `state.x` vẫn là 0.
2. Callback `frame` lấy lệnh ra. Lệnh không tiếp tục nằm trong hàng đợi để chạy lặp ở khung sau.
3. `advance` kiểm tra phiên, giai đoạn và mép đường. Nó trả trạng thái mới có ô 1, còn 5 lượt, `revision = 1`.
4. Bộ điều phối nhận trạng thái này làm nguồn chuẩn, ghi dấu vết, rồi tạo snapshot.
5. `render` cho thấy ô 1 và 5 lượt. Nhiều lần vẽ tiếp không có lệnh sẽ giữ nguyên các giá trị luật ấy.

Ở ứng dụng JavaScript một luồng này, các callback không chen giữa hai câu lệnh đồng bộ của `frame`. Một sự kiện chỉ được xử lý khi môi trường có cơ hội chạy callback của nó. Không suy rộng điều đó thành bảo đảm về thứ tự của mọi thiết bị, worker hoặc callback trong engine khác.

### 5.4. Vì sao có những lựa chọn thiết kế này?

- **Lõi không phụ thuộc DOM:** có thể chạy lại một chuỗi lệnh trong Node mà không cần màn hình. Điều đó kiểm tra luật, không thay cho kiểm tra giao diện thực.
- **Trạng thái bất biến và snapshot:** renderer không nhận một tập biến có thể bị sửa dở. Mẫu chỉ dùng trường scalar nên `Object.freeze` nông đã bảo vệ đủ phần dữ liệu luật này.
- **Hàng đợi một chủ sở hữu:** nút và phím chỉ thêm, `frame` là nơi tiêu thụ. Không có thêm vòng `setInterval` cùng di chuyển nhân vật.
- **Phiên được gắn vào lệnh:** `advance` có thể từ chối ý định không thuộc phiên hiện tại. Việc xóa hàng đợi lúc chơi lại là lớp bảo vệ khác, không phải lý do bỏ kiểm tra phiên.
- **Pause và đóng khác nhau:** pause giữ chuỗi callback để UI vẫn cập nhật; đóng hủy lịch, tháo listener và không tự mở lại. Chơi lại không được tạo chuỗi callback thứ hai.

Ngưỡng 8 lệnh có thể tạo độ trễ cảm nhận nếu người chơi gửi nhiều thao tác. Bài chọn nó để nhìn thấy vấn đề. Với điều khiển liên tục, thường cần một mô hình input khác, thay vì chỉ tăng vô hạn hàng đợi.

## 6. Kiểm chứng bằng dấu vết có thể dự đoán

### 6.1. Đường thắng và lượt vẽ trống

| Lệnh đã xử lý | Vị trí | Gói | Lượt còn | Revision | Kết quả |
|---|---:|---|---:|---:|---|
| Bắt đầu | 0 | Trên đất | 6 | 0 | Đang chơi |
| `RIGHT` | 1 | Trên đất | 5 | 1 | Đang chơi |
| `RIGHT` | 2 | Trên đất | 4 | 2 | Đang chơi |
| `PICK` | 2 | Đang cầm | 3 | 3 | Đang chơi |
| `RIGHT` | 3 | Đang cầm | 2 | 4 | Đang chơi |
| `RIGHT` | 4 | Đang cầm | 1 | 5 | Đang chơi |
| `DELIVER` | 4 | Đã giao | 0 | 6 | Thắng |

Dừng bấm sau lệnh thứ hai. Bộ đếm callback vẫn có thể tăng, nhưng vị trí, lượt và revision không đổi. Gửi `PICK` rồi tiếp tục đường thắng. Số callback để đạt đích có thể khác giữa hai lần thử; chuỗi trạng thái do cùng các lệnh đã chấp nhận tạo ra phải giống bảng.

Trong Console có thể gọi `loopLab.snapshot()` để đọc ảnh chụp. Không sửa trực tiếp biến nội bộ của trang để mô phỏng một thao tác; dùng nút hoặc `loopLab.send("RIGHT")`. API `send` dùng chung hàng đợi, nên lời gọi trả về `true` chỉ chứng minh lệnh đã được nhận vào hàng đợi, **chưa chứng minh luật đã chấp nhận hành động**.

### 6.2. Các nhánh cần thử ngoài đường thắng

| Thử nghiệm | Kết quả phải kiểm tra | Điều không được kết luận quá mức |
|---|---|---|
| Đi trái từ ô 0 | Thử lệnh tăng, revision/lượt/vị trí giữ nguyên; có lý do từ chối | Một nút vẫn bấm được không có nghĩa luật cho đi |
| Nhặt khi chưa ở ô 2 | Không có gói trong tay, không mất lượt | Hiện thông báo không tự chứng minh renderer không sửa luật |
| Tới ô 4 mà chưa nhặt | Giao bị từ chối | Đi tới cuối đường chưa phải hoàn thành mục tiêu |
| Thực hiện sáu bước qua lại mà không giao | Hết lượt, thua; lệnh sau không sửa phiên | Không dùng số frame làm giới hạn sáu lượt |
| Xếp lệnh rồi bấm Tạm dừng trước khi nó được xử lý | Queue về 0, trạng thái luật giữ nguyên | Đừng hứa nút luôn chen trước một callback đã chạy xong |
| Chuyển tab/cửa sổ khi đang chơi | Mẫu tạm dừng, xóa queue; trở lại phải bấm Tiếp tục | Hành vi giảm nhịp của trình duyệt không phải cơ chế pause nghiệp vụ |
| Chơi lại khi có lệnh chờ | Phiên tăng, trạng thái ban đầu, queue rỗng | Không tạo thêm một chuỗi `requestAnimationFrame` |
| Đóng vòng lặp | Không có callback tiếp, nút gameplay/điều khiển bị vô hiệu hóa | Đóng không đồng nghĩa quay về đầu của phiên hiện tại |

Các số ở bảng là dữ kiện kiểm thử của mẫu tự xây dựng. Không có khẳng định đây là thiết kế tối ưu về độ khó, trải nghiệm người chơi hoặc khả năng tiếp cận cho mọi game.

### 6.3. Kiểm tra lõi mà không cần hiển thị

Trong Console của trang, đoạn sau sử dụng đúng các hàm của mẫu; nó không can thiệp vào phiên đang hiển thị:

```js
{
const { initialState, advance } = loopLab;
let s = initialState(99);
const bad = advance(s, { session: 99, action: "LEFT" });
console.assert(bad.state === s && !bad.accepted, "Đi ngoài phải không sửa state");
for (const action of ["RIGHT", "RIGHT", "PICK", "RIGHT", "RIGHT", "DELIVER"]) {
  const result = advance(s, { session: 99, action });
  console.assert(result.accepted, action);
  s = result.state;
}
console.assert(s.phase === "won" && s.turns === 0 && s.revision === 6);
const late = advance(s, { session: 99, action: "LEFT" });
console.assert(late.state === s && !late.accepted, "Không đi sau khi kết thúc");
const next = initialState(100);
console.assert(advance(next, { session: 99, action: "RIGHT" }).state === next);
}
```

Một phép thử tự động có thể chứng minh các assertion này trên môi trường chạy đã dùng. Nó không chứng minh chữ dễ đọc ở mọi màn hình, nút nhận input tốt trên mọi thiết bị hay callback có đúng thời gian vật lý mong muốn. Để đánh giá các điều đó, cần mở bản HTML thật và ghi lại thiết bị/trình duyệt cùng thao tác đã thực hiện.

## Lỗi thường gặp và cách sửa

| Cách làm dễ sai | Hệ quả cụ thể | Cách sửa theo ranh giới |
|---|---|---|
| Sửa vị trí trong `keydown`, rồi cập nhật tiếp trong `frame` | Một lần nhấn có thể đi hai lần; hai nơi diễn giải luật khác nhau | Callback chỉ tạo ý định; `advance` duy nhất quyết định chuyển trạng thái |
| Đọc cờ “đã nhấn” mà không tiêu thụ/xóa | Một cạnh nhấn được áp dụng ở nhiều lượt cập nhật | Dùng hàng đợi lấy ra một lần hoặc snapshot cạnh có vòng đời rõ |
| Renderer cấp điểm khi thấy nhân vật ở gần vật phẩm | Vẽ nhiều lần có thể cấp nhiều lần; tắt renderer làm mất luật | Chuyển quyền nhặt/cấp vào mô phỏng; renderer đọc kết quả |
| Render trước update rồi không nói rõ độ trễ | Khung hiện trạng thái cũ dù lệnh đã nằm sẵn | Chọn và ghi lại thứ tự; ở mẫu, update trước rồi dựng snapshot |
| Chơi lại bằng cách gọi lại hàm khởi động vòng | Hai chuỗi callback cùng tiêu thụ hàng đợi | Tách reset phiên khỏi start/stop vòng; chỉ hẹn ban đầu một lần |
| Cho queue tăng không giới hạn | Người chơi tiếp tục bước theo lệnh cũ sau khi đã đổi ý | Chốt giới hạn/chính sách hủy; chọn held-state nếu bản chất là giữ hướng |
| Tạm dừng chỉ bằng việc không vẽ | Mô phỏng hoặc queue vẫn tiến; khi vẽ lại game đã đổi | Pause chặn các cập nhật được đặc tả và xử lý input tồn |
| Suy “màn 120 Hz chạy nhanh gấp đôi” chỉ từ đếm callback | Nhầm lịch dựng hình với kết quả hoặc thời gian mô phỏng | Đối chiếu trạng thái và lịch lệnh; chuyển động theo thời gian cần bước thời gian đúng |

Sơ đồ kiến trúc không tự ngăn được lỗi. Cần chọn phép kiểm tra tác động vào đúng ranh giới: thêm nhiều lần render, gửi input không hợp lệ, reset giữa lệnh chờ và đổi nguồn input nhưng giữ cùng chuỗi ý định.

## Bài thực hành

### Bài 1. Tách nhận lệnh khỏi thực hiện

Trên phiên mới của mẫu, trong cùng một lượt Console chạy:

```js
{
const before = loopLab.snapshot();
const received = loopLab.send("RIGHT");
const afterCapture = loopLab.snapshot();
console.log({ before, received, afterCapture });
}
```

Không gọi thêm gì cho tới callback tiếp. Hãy nêu `received`, vị trí/lượt/revision của `before` và `afterCapture`, rồi giá trị dự kiến sau khi callback tiêu thụ lệnh. Chỉ ra trường nào thay đổi ngay và tại sao đó chưa phải là kết quả gameplay.

### Bài 2. Đọc dấu vết từ chối và kết thúc

Dùng lõi thuần trên phiên 7, áp lần lượt `LEFT, PICK, RIGHT, RIGHT, PICK, RIGHT, RIGHT, DELIVER, LEFT`. Với từng lệnh, ghi được nhận hay từ chối, vị trí, gói, lượt, revision và giai đoạn. Dự đoán một lỗi cụ thể nếu kiểm tra hết lượt trước kiểm tra giao thành công.

### Bài 3. Đổi thiết bị mà không nhân đôi luật

Nhóm muốn thêm gamepad vào mẫu nhưng vẫn giữ mỗi lần bấm mới một hành động rời rạc. Có bốn yêu cầu:

- Nút phải của gamepad tạo đúng `RIGHT` như nút màn hình.
- Giữ nút qua ba callback không được đi ba bước.
- Rút gamepad khi có lệnh chờ không làm nhân vật tự đi sau khi cắm lại.
- Pause và đóng vẫn xử lý được mọi nguồn input.

Vẽ đường đi dữ liệu hoặc viết giả mã cho bộ chuyển gamepad. Nêu dữ liệu trạng thái thiết bị nào cần giữ, thời điểm tạo cạnh nhấn và nơi xóa dữ liệu đó. Không cần viết API gamepad hoàn chỉnh.

### Bài 4. Theo dõi hàng đợi qua pause, chơi lại và đóng

Dùng đúng chính sách của mẫu HTML, nhưng kiểm soát lịch callback để phân tích, không dự đoán thứ tự sự kiện của máy thật. Ban đầu phiên 1 ở ô 0, gói trên đất, 6 lượt, revision 0; queue rỗng, `attempts = 0`, `frameCount = 0`, chưa pause hoặc đóng. Chỉ những callback được liệt kê dưới đây mới chạy; mỗi thao tác hoàn tất trước thao tác kế tiếp.

1. Trong một lượt đồng bộ, gọi `send("RIGHT")`, `send("PICK")`, `send("RIGHT")`.
2. Callback **F1** chạy và tiêu thụ tối đa một lệnh.
3. Bấm Tạm dừng; callback **F2** chạy trong lúc đang pause.
4. Bấm Tiếp tục, rồi gửi `RIGHT` và `PICK` trước callback **F3**. Cho F3 chạy.
5. Bấm Chơi lại trước callback kế tiếp. Sau đó dùng lõi thuần để thử riêng lệnh `{session: 1, action: "RIGHT"}` với `initialState(2)`; không đưa lệnh ấy vào queue đang hiển thị.
6. Cho callback **F4** chạy khi không có lệnh mới, rồi bấm Đóng vòng lặp. Một harness còn giữ tham chiếu tới hàm callback cũ và cố gọi nó một lần sau đóng.

Lập bảng sau từng mốc, ghi phiên, ô, lượt, revision, nội dung queue theo thứ tự, `attempts`, `frameCount` và trạng thái pause/đóng. Nêu kết quả của ba lần `send` đầu, của phép thử lệnh sai phiên, và số callback đang được hẹn sau đóng. Giải thích vì sao dữ liệu mới ngay sau bấm Chơi lại chưa có nghĩa DOM đã được vẽ lại, rồi nêu ít nhất ba assertion hồi quy để phát hiện lệnh tồn hoặc vòng lặp nhân đôi. Không yêu cầu sửa API của mẫu hay suy ra rằng callback thật có thể chạy sau khi bị hủy; lời gọi cuối là phép thử phòng vệ của harness.

<details>
<summary>Đáp án gợi ý cho Bài thực hành 1–4</summary>

**Bài 1.** Giả sử trang vẫn đang chơi, không pause và queue còn chỗ, `received` là `true`. `before` có ô 0, 6 lượt, revision 0 và queue 0; `afterCapture` vẫn có ba dữ kiện luật ấy nhưng queue 1. Hai câu lệnh đồng bộ liên tiếp không nhường quyền cho callback khung chen vào. Sau khi callback lấy và áp lệnh, ô thành 1, còn 5 lượt, revision 1, queue 0. Nếu thử trên một phiên đã kết thúc hoặc queue đầy thì điều kiện ban đầu không đúng, không được giữ kết luận `true`.

**Bài 2.** Bảng dưới dùng đúng thứ tự luật của mẫu:

| Lệnh | Chấp nhận | Ô | Gói | Lượt | Revision | Giai đoạn |
|---|---|---:|---|---:|---:|---|
| `LEFT` | Không, mép đường | 0 | Trên đất | 6 | 0 | Đang chơi |
| `PICK` | Không, chưa ở ô 2 | 0 | Trên đất | 6 | 0 | Đang chơi |
| `RIGHT` | Có | 1 | Trên đất | 5 | 1 | Đang chơi |
| `RIGHT` | Có | 2 | Trên đất | 4 | 2 | Đang chơi |
| `PICK` | Có | 2 | Đang cầm | 3 | 3 | Đang chơi |
| `RIGHT` | Có | 3 | Đang cầm | 2 | 4 | Đang chơi |
| `RIGHT` | Có | 4 | Đang cầm | 1 | 5 | Đang chơi |
| `DELIVER` | Có | 4 | Đã giao | 0 | 6 | Thắng |
| `LEFT` | Không, đã kết thúc | 4 | Đã giao | 0 | 6 | Thắng |

Hai lệnh đầu không tạo revision và không tiêu hao lượt. Nếu đặt `turns === 0` ưu tiên trước `parcel === "delivered"`, bước giao cuối có thể bị gán thua trái với đặc tả.

**Bài 3.** Bộ chuyển giữ `previousPressed` cho các nút gameplay của gamepad đang được nhận và so sánh với ảnh chụp hiện tại. Chỉ khi `currentPressed && !previousPressed` mới gọi `capture("RIGHT")`, sau đó cập nhật ảnh chụp trước. Vòng xử lý thiết bị không trực tiếp sửa vị trí. Khi ngắt kết nối, pause, chơi lại hoặc đóng, xóa hàng đợi theo chính sách chung và đưa dữ liệu thiết bị về trạng thái không hoạt động. Khi cắm lại, cần chốt có chờ thả nút trước khi kích hoạt không; một chính sách an toàn cho mẫu là chờ một lần đọc đã thả rồi mới nhận cạnh mới, tránh coi nút đang giữ từ trước là lệnh mới. Khi đóng, ngừng cả polling gamepad hoặc tháo nó khỏi vòng còn chạy; không chỉ tháo listener bàn phím.

**Bài 4.** Cả ba lần `send` đầu trả `true`: queue còn chỗ, phiên đang chơi và loại lệnh được biết. Điều đó không kiểm tra trước việc `PICK` có hợp lệ ở vị trí tương lai hay không. Ký hiệu `R` là `RIGHT`, `P` là `PICK`; gói vẫn trên đất ở mọi dòng của bảng này.

| Mốc hoàn tất | Phiên | Ô | Lượt | Revision | Queue | Attempts | Frame count | Pause / đóng |
|---|---:|---:|---:|---:|---|---:|---:|---|
| Ban đầu | 1 | 0 | 6 | 0 | Rỗng | 0 | 0 | Không / không |
| Gửi ba lệnh | 1 | 0 | 6 | 0 | `R, P, R` | 0 | 0 | Không / không |
| F1 | 1 | 1 | 5 | 1 | `P, R` | 1 | 1 | Không / không |
| Bấm Tạm dừng | 1 | 1 | 5 | 1 | Rỗng | 1 | 1 | Có / không |
| F2 | 1 | 1 | 5 | 1 | Rỗng | 1 | 2 | Có / không |
| Tiếp tục rồi gửi hai lệnh | 1 | 1 | 5 | 1 | `R, P` | 1 | 2 | Không / không |
| F3 | 1 | 2 | 4 | 2 | `P` | 2 | 3 | Không / không |
| Chơi lại và thử lõi riêng | 2 | 0 | 6 | 0 | Rỗng | 0 | 3 | Không / không |
| F4 | 2 | 0 | 6 | 0 | Rỗng | 0 | 4 | Không / không |
| Đóng | 2 | 0 | 6 | 0 | Rỗng | 0 | 4 | Không / có |
| Harness gọi callback cũ | 2 | 0 | 6 | 0 | Rỗng | 0 | 4 | Không / có |

Pause xóa cả `P` lẫn `R` còn chờ sau F1; chúng không được thử nên không tăng `attempts`. Chơi lại xóa `P` chờ sau F3, tạo phiên 2 và đặt lại bộ đếm thử lệnh nhưng **không** đặt lại `frameCount`, vì đó là chẩn đoán vòng ứng dụng, không phải số lượt của phiên. Phép gọi `advance(initialState(2), {session: 1, action: "RIGHT"})` bị từ chối và trả đúng trạng thái đầu vào; nó không có tác dụng phụ lên màn đang hiển thị.

Sau đóng, callback đã hẹn bị hủy, listener bị tháo và không có callback mới được hẹn. Nếu harness chủ động gọi hàm cũ, nhánh `if (stopped) return` chặn trước cả tăng bộ đếm lẫn hẹn lại. Đây là kiểm tra tính phòng vệ của hàm, không là mô tả một race bắt buộc xảy ra trong trình duyệt.

`restart` thay nguồn trạng thái ngay nhưng không gọi `render`; DOM giữ hình trước đó cho tới F4. Ngược lại, `closeLoop` gọi `render` ngay để thông báo đã đóng. Các assertion hồi quy có thể gồm: queue rỗng sau pause và sau restart; F2 không đổi `world` hay `attempts`; `frameCount` vẫn 3 ngay sau restart; lệnh sai phiên giữ nguyên tham chiếu; F4 không nhặt gói; mỗi callback đang hoạt động chỉ để lại đúng một lần hẹn kế tiếp; đóng hai lần hoặc gọi callback cũ đều để số lần hẹn là 0. Những kiểm tra này bám vào dữ liệu điều phối thay vì suy luận từ thông báo trên màn hình.

</details>

## Câu hỏi tự kiểm tra

1. Một API trả `true` khi xếp lệnh vào queue nên được đặt tên và diễn giải ra sao để tránh nhầm với hành động đã thành công?
2. Vì sao renderer có thể giữ thời gian hiệu ứng riêng nhưng không nên tự giảm số lượt hay quyết định thắng?
3. Trong game hành động liên tục, không có input mới có luôn đồng nghĩa không cần cập nhật mô phỏng không? Nêu một ví dụ đối chứng với mẫu theo lượt.
4. Vì sao hai cờ `wantMove` và `wantPick` không đủ thay cho queue nếu luật phân biệt “đi rồi nhặt” với “nhặt rồi đi”?
5. Thêm vòng `setInterval` để “dự phòng” cho `requestAnimationFrame` có thể phá hợp đồng tiêu thụ input như thế nào, dù cả hai cùng gọi một hàm luật?
6. Một phép thử cho thấy 100 lần render không đổi snapshot. Nó chứng minh được điều gì và còn thiếu bằng chứng gì để kết luận giao diện phản hồi rõ trên máy người chơi?

<details>
<summary>Đáp án gợi ý cho Câu hỏi tự kiểm tra 1–6</summary>

1. Nên diễn giải là `queued`/“đã nhận vào hàng đợi”, không là `actionSucceeded`. Nó mới xác nhận đầu vào đủ điều kiện chờ xử lý; vị trí, giai đoạn hoặc một lệnh trước đó có thể khiến mô phỏng từ chối khi tới lượt.
2. Thời gian nháy hay nội suy là dữ liệu trình bày, có thể thay đổi mà không đổi kết quả của phiên. Lượt và thắng/thua là dữ liệu luật; nếu renderer sở hữu chúng thì tần suất vẽ hoặc việc tắt hiệu ứng sẽ làm thay đổi gameplay và phá khả năng kiểm tra lõi độc lập.
3. Không. Vật lý, nhân vật do máy điều khiển hoặc đồng hồ của game liên tục có thể vẫn tiến khi không có cạnh input mới. Mẫu của bài cố ý chỉ thay luật khi tiêu thụ một hành động rời rạc; đây là hợp đồng của mẫu, không là quy tắc chung cho mọi game.
4. Hai cờ chỉ biểu đạt cả hai ý định có mặt, không lưu ý định nào đến trước hoặc có bao nhiêu lần. Ở ô 1, `RIGHT` rồi `PICK` có thể nhặt được tại ô 2, còn `PICK` rồi `RIGHT` sẽ bị từ chối ở bước nhặt. Queue giữ thứ tự cần cho hai kết quả khác nhau ấy.
5. Hai nơi tiêu thụ làm số lệnh được xử lý giữa các lần trình bày phụ thuộc lịch của hai bộ hẹn; nếu cùng đọc mà không lấy ra nguyên tử theo hợp đồng, còn có thể xử lý trùng. Một lõi luật đúng chưa đủ: cần một chủ sở hữu điều phối, hoặc thiết kế rõ các nguồn nhịp cùng quyền tiêu thụ thay vì thêm bộ hẹn ngầm.
6. Phép thử chứng minh renderer được gọi với dữ liệu đó không sửa snapshot luật trên môi trường đã thử. Nó không chứng minh pixel đã hiển thị đúng, chữ dễ đọc, tiêu điểm bàn phím phù hợp, trình đọc màn hình nhận thông báo hay độ trễ trên thiết bị đích; những điều ấy cần thử bản thật với thao tác và môi trường được ghi lại.

</details>

## Checklist nghiệm thu luồng đầu vào–mô phỏng–dựng hình

- [ ] Mỗi nguồn input đi qua cùng một ánh xạ ý định và không tự sửa vị trí/lượt.
- [ ] Chính sách cạnh nhấn, giữ phím và thứ tự nhiều thao tác được ghi rõ, thử riêng với repeat.
- [ ] Queue có giới hạn; thử đủ 8 lệnh rồi lệnh thứ 9 và xác nhận không mất lệnh cũ âm thầm.
- [ ] Mỗi callback tiêu thụ đúng số lệnh đã đặc tả; lượt không có input không tự tạo revision trong mẫu theo lượt.
- [ ] Hành động bị từ chối giữ nguyên vị trí, gói, lượt, revision và không để cập nhật một phần.
- [ ] Chuỗi thắng sáu hành động đạt `won` ở 0 lượt; bước cuối không bị ưu tiên nhầm thành thua.
- [ ] Render cùng snapshot nhiều lần không sửa luật; thông tin đang vẽ thuộc cùng trạng thái sau cập nhật.
- [ ] Pause, mất tiêu điểm và ẩn tab xóa queue theo chính sách, không tự áp các ý định tồn khi quay lại.
- [ ] Chơi lại tăng mã phiên, đặt lại queue/attempts nhưng không tạo chuỗi callback thứ hai; lệnh phiên cũ bị từ chối.
- [ ] Đóng hủy lần hẹn, tháo mọi nguồn input và chặn callback cũ trước khi có thể hẹn tiếp.
- [ ] Báo cáo tách kết quả kiểm tra lõi/DOM giả lập khỏi thử trình duyệt, thiết bị và khả năng tiếp cận thực tế.

## Ghi nhớ khi dựng vòng đầu tiên

Hãy bắt đầu bằng một hợp đồng nhỏ: đầu vào được giữ ở đâu, khi nào được tiêu thụ, ai có quyền cập nhật luật và renderer nhìn thấy ảnh chụp nào. Lệnh được nhận vào hàng đợi, lệnh được luật chấp nhận và khung hình được yêu cầu vẽ là ba mốc khác nhau.

Mẫu đã chọn hành động rời rạc để làm rõ các mốc đó. Với game có chuyển động, vật lý hoặc hoạt ảnh theo thời gian, vẫn giữ ranh giới trách nhiệm nhưng phải bổ sung chính sách bước thời gian, nội suy và thứ tự hệ thống phù hợp. Không lấy việc mẫu không cần `delta` để kết luận mọi trò chơi đều có thể bỏ thời gian; cũng không thêm `delta` vào một lượt rời rạc chỉ vì tên hàm là `update`.

## Tài liệu tham khảo

- [Robert Nystrom — Game Loop, Game Programming Patterns](https://github.com/munificent/game-programming-patterns/blob/master/book/game-loop.markdown): nguồn của tác giả về vai trò vòng chính, đọc đầu vào không chặn, cập nhật và dựng hình; dùng để mở rộng từ sơ đồ trách nhiệm của bài.
- [MDN — Window.requestAnimationFrame()](https://developer.mozilla.org/en-US/docs/Web/API/Window/requestAnimationFrame): tra lịch callback, việc phải hẹn lại, timestamp và giới hạn khi trang không ở tiền cảnh. Mẫu không coi số callback là đồng hồ gameplay.
- [MDN — KeyboardEvent.repeat](https://developer.mozilla.org/en-US/docs/Web/API/KeyboardEvent/repeat): tra dấu hiệu lặp phím để phân biệt giữ phím với một lần nhấn mới trong chính sách đầu vào của mẫu.
- [Godot Engine 4.5 — Idle and Physics Processing](https://docs.godotengine.org/en/4.5/tutorials/scripting/idle_and_physics_processing.html): ví dụ tài liệu engine đã ghim phiên bản về hai loại callback xử lý; cần đối chiếu lịch engine trước khi ghép mô phỏng vào dự án thật.
